from __future__ import annotations

from collections import deque
from pathlib import Path
from urllib.parse import urljoin, urlparse

import orjson
from playwright.async_api import async_playwright

from enterprise_rag_playwright.logging_utils import get_logger
from enterprise_rag_playwright.models.domain import DOMElement, RouteSnapshot
from enterprise_rag_playwright.dom.inventory import snapshot_page

logger = get_logger(__name__)


async def crawl_same_origin(
    base_url: str,
    storage_state: str | None,
    max_pages: int,
    max_elements_per_page: int,
    timeout_ms: int,
) -> list[RouteSnapshot]:
    parsed = urlparse(base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    queue = deque([base_url])
    visited: set[str] = set()
    snapshots: list[RouteSnapshot] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context_kwargs = {}
        if storage_state:
            context_kwargs["storage_state"] = storage_state
        context = await browser.new_context(**context_kwargs)
        page = await context.new_page()
        page.set_default_timeout(timeout_ms)

        while queue and len(visited) < max_pages:
            url = queue.popleft()
            if url in visited:
                continue
            visited.add(url)
            try:
                logger.info("Scanning route: %s", url)
                await page.goto(url, wait_until="domcontentloaded")
                try:
                    await page.wait_for_load_state("networkidle", timeout=min(timeout_ms, 8000))
                except Exception:
                    pass
                snap = await snapshot_page(page, url, max_elements_per_page)
                snapshots.append(snap)
                for href in snap.discovered_links:
                    next_url = urljoin(origin, href)
                    if next_url.startswith(origin) and next_url not in visited:
                        queue.append(next_url)
            except Exception as exc:
                logger.warning("Failed to scan route %s: %s", url, exc)

        await context.close()
        await browser.close()
    return snapshots


def save_dom_inventory(snapshots, workspace_dir: Path) -> Path:
    target = workspace_dir / "dom" / "dom_inventory.json"
    target.write_bytes(orjson.dumps([s.to_dict() for s in snapshots], option=orjson.OPT_INDENT_2))
    return target


def load_dom_inventory(workspace_dir: Path) -> list[RouteSnapshot]:
    path = workspace_dir / "dom" / "dom_inventory.json"
    if not path.exists():
        return []
    payload = orjson.loads(path.read_bytes())
    snapshots: list[RouteSnapshot] = []
    for snap in payload:
        elements = [DOMElement(**element) for element in snap.get("elements", [])]
        snapshots.append(RouteSnapshot(
            url=snap["url"],
            title=snap.get("title", ""),
            discovered_links=snap.get("discovered_links", []),
            elements=elements,
        ))
    return snapshots
