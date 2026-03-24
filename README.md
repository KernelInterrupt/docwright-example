# DocWright Document

DocWright Document is the **document-perception and PDF→IR layer** for the DocWright ecosystem.

It is responsible for turning source documents into a structured, queryable `DocumentIR` that can later be consumed by **DocWright Core**.

This repository owns:
- source ingestion
- PDF/text/LaTeX entrypoints
- page extraction
- native PDF structure extraction
- VLM-assisted page analysis
- block/evidence normalization
- relation building
- `DocumentIR` production

It does **not** own:
- guided reading policy
- runtime guardrails for reading workflows
- workspace editing sessions
- agent runtime integration

## Current implemented surface

The v1 milestone already includes:
- `DocumentSource` and parsed-document models
- `DocumentIR` models and normalizer
- `PdfiumPageExtractor` for page images/text/native internal links
- relation builders for localized evidence, caption, nearby-paragraph, and internal links
- VLM page-analysis contracts
- Granite/Docling doctag bridge
- optional Granite/Docling OpenAI-compatible analyzer adapter
- `PdfVlmBackend` end-to-end PDF→IR pipeline

## Intended ecosystem split

```text
docwright-document   -> document ingestion + PDF->IR + selectors/relations
       |
       v
docwright-core       -> runtime, workspace sessions, guardrails, events
       |
       v
agent adapters       -> codex, openclaw, custom runtimes
       |
       v
docwright-app        -> UI / frontend
```

## Optional runtime dependencies

Core tests in this repo run without heavyweight extras.

For real integrations you will typically want:
- `pypdfium2` for PDF rendering/extraction
- `openai` + `httpx` for OpenAI-compatible VLM endpoints


## Stable public API

This repo now exposes a small stable downstream-facing API:

```python
from docwright_document import ir_converter

payload = ir_converter("paper.pdf")
```

Current behavior:
- `ir_converter(...)` is the public entrypoint expected by `docwright.document`
- default output is a plain Python payload (`dict`)
- use `output="model"` to receive the `DocumentIR` object directly
- the current stable public path is PDF-only
- advanced callers may inject a backend or analyzer explicitly

## Development

```bash
python -m pytest -q
```

## Bootstrap docs

- `docs/bootstrap_status_v1.md`
- `docs/document_scope_v1.md`
- `docs/pdf_ir_split_plan_v1.md`
- `docs/implementation_master_plan_v1.md`
- `docs/execution_checklist_v1.md`

## Working rule

When resuming work here after context compression, read in order:

1. `docs/bootstrap_status_v1.md`
2. `docs/implementation_master_plan_v1.md`
3. `docs/execution_checklist_v1.md`
4. then either verify v1 is complete or start the next checklist
