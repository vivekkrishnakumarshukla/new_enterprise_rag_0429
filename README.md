# Enterprise Playwright RAG (v4)

Python-based enterprise RAG system for generating Playwright JavaScript automation from functional testcases.

## What changed in v4

This version adds a **framework preparation phase** before test generation:

1. Index the existing framework.
2. Scan the live site DOM headlessly with Playwright.
3. Produce a locator report for every discovered route.
4. Patch incomplete vibe-coded pageObject methods using live DOM locator candidates.
5. Generate Playwright specs that reuse those methods first.

This fixes the earlier problem where tests could be generated before page/pageObject completion.

## Core flow

- `index-framework` builds the semantic index and framework manifest.
- `scan-dom` crawls same-origin routes and writes:
  - `workspace/dom/dom_inventory.json`
  - `workspace/dom/locator_report.json`
  - `workspace/dom/locator_report.yaml`
  - `workspace/dom/locator_report.md`
- `prepare-framework` completes incomplete pageObject methods and writes a preparation report.
- `generate-tests` runs `prepare-framework` automatically, then writes the spec and traceability reports.

## Installation

```bash
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
playwright install
```

For the sample JS framework:

```bash
cd examples/sample_framework
npm install
npx playwright install
cd ../..
```

## OpenAI vs Azure OpenAI

Use `.env` values to switch providers.

### OpenAI

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-5
OPENAI_EMBEDDING_MODEL=text-embedding-3-large
```

### Azure OpenAI

```env
LLM_PROVIDER=azure_openai
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_BASE_URL=https://YOUR-RESOURCE.openai.azure.com/openai/v1/
AZURE_OPENAI_MODEL=YOUR_DEPLOYMENT_NAME
AZURE_OPENAI_EMBEDDING_MODEL=YOUR_EMBEDDING_DEPLOYMENT_NAME
```

## Recommended run sequence

### 1) Index the framework

```bash
python -m enterprise_rag_playwright.cli index-framework --framework-dir examples/sample_framework --workspace workspace
```

### 2) Scan the live application DOM

Without auth:

```bash
python -m enterprise_rag_playwright.cli scan-dom --base-url https://www.saucedemo.com/ --workspace workspace
```

With auth state:

mkdir playwright\.auth

npx playwright codegen https://www.saucedemo.com/ --save-storage=playwright/.auth/storageState.json

```bash
python -m enterprise_rag_playwright.cli scan-dom --base-url https://www.saucedemo.com/ --storage-state playwright/.auth/storageState.json --workspace workspace
```
Once scan-dom succeeds, your expected enterprise flow should be:
python -m enterprise_rag_playwright.cli index-framework --framework-dir examples/sample_framework --workspace workspace
python -m enterprise_rag_playwright.cli scan-dom --base-url https://www.saucedemo.com/ --storage-state playwright/.auth/storageState.json --workspace workspace
python -m enterprise_rag_playwright.cli prepare-framework --framework-dir examples/sample_framework --workspace workspace --output-dir output/generated
python -m enterprise_rag_playwright.cli generate-tests --framework-dir examples/sample_framework --testcase-file examples/functional_testcases/login_and_new_button.md --workspace workspace --output-dir output/generated

### 3) Prepare the framework first

```bash
python -m enterprise_rag_playwright.cli prepare-framework --framework-dir examples/sample_framework --workspace workspace --output-dir output/generated
```

### 4) Generate tests

```bash
python -m enterprise_rag_playwright.cli generate-tests --framework-dir examples/sample_framework --testcase-file examples/functional_testcases/login_and_new_button.md --workspace workspace --output-dir output/generated
```

## Why locators may still be missing

If a button or field is only visible **after login or after navigation**, it must exist in the DOM inventory collected by `scan-dom`. That means you may need an authenticated `storageState.json` so the crawler can see those elements.

## Important files

- `src/enterprise_rag_playwright/generation/framework_preparer.py`
- `src/enterprise_rag_playwright/generation/page_object_completer.py`
- `src/enterprise_rag_playwright/generation/test_generator.py`
- `src/enterprise_rag_playwright/dom/crawler.py`
- `src/enterprise_rag_playwright/reporting/locator_report.py`

## Output files

- `workspace/dom/dom_inventory.json`
- `workspace/dom/locator_report.json`
- `output/generated/framework_prepare_report.json`
- `output/generated/tests/*.spec.js`
- `output/generated/traceability.json`
- `output/generated/coverage_summary.json`
- `output/generated/unmapped_steps.md`
