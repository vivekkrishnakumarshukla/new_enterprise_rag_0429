from __future__ import annotations

import re
from pathlib import Path

import orjson

from enterprise_rag_playwright.dom.crawler import load_dom_inventory
from enterprise_rag_playwright.dom.resolver import resolve_locator_candidates
from enterprise_rag_playwright.framework.analyzer import analyze_framework, write_manifest
from enterprise_rag_playwright.framework.patcher import ensure_locator_file
from enterprise_rag_playwright.generation.page_object_completer import complete_or_create_method
from enterprise_rag_playwright.models.domain import PageObjectMethod, StepAction
from enterprise_rag_playwright.providers.base import LLMProvider


def _humanize(name: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    text = re.sub(r"[_\-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def _guess_action(method: PageObjectMethod, hint_text: str) -> str:
    name = method.method_name.lower()
    text = hint_text.lower()
    if name.startswith(("open", "navigate", "goto")) or "pass the url" in text:
        return "navigate"
    if name.startswith(("click", "tap", "press")):
        return "click"
    if name.startswith(("enter", "type", "fill", "set")):
        return "fill"
    if name.startswith(("select", "choose")):
        return "select"
    if name.startswith(("verify", "assert", "expect")):
        return "assert_text"
    if name.startswith("wait"):
        return "wait"
    return "unknown"


def _guess_target(method: PageObjectMethod, class_name: str, hint_text: str) -> str:
    text = hint_text.strip() or _humanize(method.method_name)
    name_text = _humanize(method.method_name)
    for prefix in ["click ", "enter ", "type ", "fill ", "select ", "choose ", "verify ", "assert ", "open ", "navigate ", "goto ", "wait for "]:
        if name_text.startswith(prefix):
            name_text = name_text[len(prefix):]
            break
    combined = (text + " " + name_text).strip()
    base = combined or name_text or class_name.replace("Page", "")
    base = re.sub(r"\b(?:async|method|locator|add|write|the|of|to|for|verify|click|enter|fill|select|open|page)\b", " ", base, flags=re.IGNORECASE)
    base = re.sub(r"\s+", " ", base).strip()
    if not base:
        base = class_name.replace("Page", "")
    return base


def _infer_step_from_method(method: PageObjectMethod) -> StepAction:
    comment_text = " ".join(method.comments)
    action = _guess_action(method, comment_text)
    class_hint = method.class_name.replace("Page", "")
    target = _guess_target(method, method.class_name, comment_text)
    expected = target if action == "assert_text" else ""
    raw_text = comment_text.strip() or _humanize(method.method_name)
    if action == "navigate":
        raw_text = raw_text or f"open {class_hint} page"
        target = class_hint or target
    return StepAction(
        index=0,
        raw_text=raw_text,
        action=action,
        target=target,
        value="",
        expected=expected,
        page_hint=class_hint,
        data_key="",
    )


def _choose_locator_file(framework_dir: Path, manifest, page_object_file: Path) -> Path:
    base_name = page_object_file.stem.lower().replace("page", "")
    for locator_file in manifest.locator_files:
        locator_stem = Path(locator_file).stem.lower()
        if base_name and base_name in locator_stem:
            return Path(locator_file)
    target = framework_dir / "pages" / f"{page_object_file.stem[0].lower() + page_object_file.stem[1:]}.locators.js"
    ensure_locator_file(target)
    return target


def prepare_framework(provider: LLMProvider, framework_dir: Path, workspace_dir: Path, report_dir: Path | None = None) -> tuple[Path, list[dict]]:
    manifest = analyze_framework(framework_dir)
    snapshots = load_dom_inventory(workspace_dir)
    decisions: list[dict] = []

    for method in manifest.methods:
        if not method.is_incomplete:
            continue
        step = _infer_step_from_method(method)
        page_object_file = Path(method.file_path)
        locator_file = _choose_locator_file(framework_dir, manifest, page_object_file)
        candidates = resolve_locator_candidates(step, snapshots, top_k=8)
        status = "patched"
        reason = ""
        try:
            payload = complete_or_create_method(
                provider=provider,
                step=step,
                class_name=method.class_name,
                page_object_file=page_object_file,
                locator_file=locator_file,
                existing_method=method,
                locator_candidates=candidates,
            )
            reason = payload.get("explanation", "")
        except Exception as exc:
            status = "skipped"
            reason = str(exc)
            payload = {}
        decisions.append(
            {
                "class_name": method.class_name,
                "method_name": method.method_name,
                "status": status,
                "step": step.to_dict(),
                "candidate_count": len(candidates),
                "locator_value": payload.get("locator_value", ""),
                "reason": reason,
            }
        )

    refreshed = analyze_framework(framework_dir)
    manifest_path = write_manifest(refreshed, workspace_dir)
    if report_dir:
        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / "framework_prepare_report.json").write_bytes(
            orjson.dumps(decisions, option=orjson.OPT_INDENT_2)
        )
    return manifest_path, decisions
