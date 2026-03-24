# Execution Checklist v1

Follow `docs/implementation_master_plan_v1.md`.

## D1. Core document contracts
- [x] D1.1 create `src/docwright_document/ir/models.py`
- [x] D1.2 create `src/docwright_document/ingest/source.py`
- [x] D1.3 create `src/docwright_document/ingest/parsed_document.py`
- [x] D1.4 add tests for basic model validation/imports

## D2. Normalization layer
- [x] D2.1 create `src/docwright_document/normalize/normalizer.py`
- [x] D2.2 migrate `DocumentIR` normalization logic
- [x] D2.3 add tests preserving evidence and relations

## D3. PDF extraction layer
- [x] D3.1 create `src/docwright_document/pdf/extractor.py`
- [x] D3.2 migrate page rendering/text layer extraction
- [x] D3.3 migrate native internal-link extraction
- [x] D3.4 add focused extraction tests

## D4. Relation/alignment layer
- [x] D4.1 create `src/docwright_document/relations/internal_links.py`
- [x] D4.2 migrate evidence/caption/nearby relation helpers
- [x] D4.3 migrate internal-link alignment v1
- [x] D4.4 add tests for TOC-style and citation-style links

## D5. Page analysis / VLM bridge
- [x] D5.1 create `src/docwright_document/adapters/vlm/`
- [x] D5.2 migrate doctag bridge logic
- [x] D5.3 migrate granite/docling adapter interfaces carefully
- [x] D5.4 add tests for text-layer + doctag interaction

## D6. First milestone
- [x] D6.1 one PDF fixture can be parsed into `DocumentIR`
- [x] D6.2 evidence and relation counts are preserved
- [x] D6.3 internal links survive into IR relations
- [x] D6.4 repo docs reflect implemented state
