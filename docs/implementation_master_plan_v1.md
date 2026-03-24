# DocWright Document Implementation Master Plan v1

This document is the from-zero build guide for `docwright-document`.

## 1. Product thesis

DocWright Document should own the transformation from raw document inputs into a stable `DocumentIR`.

The output should be rich enough that downstream systems do not need to repeatedly reinterpret raw PDFs.

## 2. Core layers

### 2.1 Source layer
- source descriptors
- input sniffing
- filesystem/bytes abstractions

### 2.2 PDF extraction layer
- page rendering
- text layer extraction
- native link/bookmark/destination extraction

### 2.3 Page analysis layer
- VLM-backed page analysis
- doctag parsing
- text-layer fallback/chunking

### 2.4 Parsed intermediate layer
- parsed blocks
- parsed evidence
- parsed relations
- parsed document/page models

### 2.5 Normalization layer
- convert parsed structures into `DocumentIR`
- preserve provenance and stable IDs

### 2.6 Relation/alignment layer
- evidence-to-block alignment
- caption/nearby relations
- internal-link alignment
- later: outline/bookmark/citation-link enrichment

## 3. Non-goals

This repo should not initially own:
- reading runtime behavior
- annotation workspace behavior
- agent adapters
- frontend transport behavior

## 4. Build order

1. define `DocumentIR` and parsed-document contracts
2. define source/PDF extraction interfaces
3. define relation/alignment interfaces
4. bring over normalizer and tests
5. bring over PDF extraction and tests
6. bring over page-analysis bridge and tests
7. bring over internal-link and relation enrichment logic

## 5. Immediate next implementation tasks

1. define core document models in this repo
2. define parsed-document intermediate models
3. define source and extractor interfaces
4. add execution tests using the Attention fixture or smaller synthetic fixtures
5. only then begin selective migration from the prototype
