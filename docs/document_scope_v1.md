# Document Scope v1

## Principle

DocWright Document is the **document perception layer**.

Its job is to make a document:
- stable
- addressable
- structurally queryable
- rich enough for later runtime use

## In scope

- `DocumentSource`
- parsed page/block/evidence models
- PDF page/image/text extraction
- native PDF links/bookmarks/destinations extraction
- VLM-backed structure extraction
- text-layer and doctag bridging
- block chunking and heading detection
- evidence alignment
- relation building
- `DocumentIR` creation

## Out of scope

- highlight decisions
- annotation policy
- runtime stepping
- workspace compile/submit loops
- agent runtime integration

## Relationship to DocWright Core

`docwright-document` should export a stable `DocumentIR` contract and related document-side helpers.

`docwright-core` should consume that contract rather than reimplement parsing.
