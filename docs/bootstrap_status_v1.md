# Bootstrap Status v1

This document exists so work can continue in this repository after context compression.

## Repository purpose

This repo is the clean extraction target for the **document layer** of the DocWright ecosystem.

It owns the path from:

```text
source document -> parsed pages/blocks/evidence -> relations -> DocumentIR
```

It should not drift into Core/runtime/agent responsibilities.

## Current state

The v1 migration target is now implemented for the initial PDF->IR milestone.

Implemented in this repo:
- `DocumentIR` contracts and parsed-document intermediates
- source descriptors and normalization
- PDF page rendering + text-layer extraction
- native PDF internal-link extraction
- page relation builders (evidence/caption/nearby)
- internal-link alignment v1
- VLM page-analysis contracts
- Granite/Docling doctag bridge + optional analyzer adapter
- end-to-end `PdfVlmBackend` that normalizes into `DocumentIR`
- focused unit/integration tests for the migrated path
- stable public API entrypoints for downstream `docwright.document` integration

## Progress snapshot

Completed so far:
- D1 core document contracts
- D2 normalization layer
- D3 PDF extraction layer
- D4 relation/alignment layer
- D5 page analysis / VLM bridge
- D6 first PDF->IR milestone

Current verification status:
- `python -m pytest -q`
- latest result: all tests passing

## Recommended next work

After this checkpoint, likely next steps are:
1. add real-PDF fixture coverage beyond synthetic tests
2. migrate outlines/bookmarks/destination enrichment if needed
3. add packaging/optional dependency docs for pdf/vlm extras
4. broaden supported source kinds behind the new public API when ready

## Immediate restart rule

When resuming work:
1. read `docs/implementation_master_plan_v1.md`
2. read `docs/execution_checklist_v1.md`
3. confirm v1 checklist is complete
4. start a new checklist/doc for the next milestone instead of reopening completed items

## Additional completed checklist

- `docs/public_api_integration_checklist_v1.md`
