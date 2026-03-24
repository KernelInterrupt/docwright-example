# Public API Integration Checklist v1

This checklist covers the first stable public-entrypoint integration between
`docwright-document` and the unified `docwright.document` facade.

Scope:
- expose stable backend API entrypoints from this repo
- make downstream `docwright-core` lazy facade expectations concrete
- keep this repo focused on `DocumentIR` production rather than runtime/session logic

Rules:
- do not introduce Core/runtime/session behavior into this repo
- keep the public API centered on source -> `DocumentIR`
- prefer small stable entrypoints over backend-specific details

---

## A1. Public entrypoints
- [x] A1.1 add stable public API module for downstream imports
- [x] A1.2 expose a source-coercion helper for path/source inputs
- [x] A1.3 expose a synchronous `ir_converter(...)` compatible with `docwright.document`
- [x] A1.4 support stable output modes for `DocumentIR` model vs plain payload
- [x] A1.5 export entrypoints from package `__init__`

## A2. Backend integration behavior
- [x] A2.1 support injected backend for tests/advanced integrations
- [x] A2.2 support analyzer-driven default PDF backend construction
- [x] A2.3 fail clearly for unsupported source kinds or missing defaults
- [x] A2.4 document the public API for downstream DocWright consumption
- [x] A2.5 add focused tests for the new public surface
