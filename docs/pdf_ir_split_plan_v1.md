# PDF->IR Split Plan v1

This document records how the existing PDF->IR logic should be extracted from the current prototype into `docwright-document`.

## Current source of truth

The existing prototype currently contains the working PDF->IR path.

Important module families in the old repo include:
- PDF extractors
- VLM adapters
- doctag/text-layer bridge
- parsed document models
- normalizer
- relation builders
- internal-link alignment

## Target outcome

After extraction, `docwright-document` should become the canonical home for:
- PDF extraction
- parsed document intermediate representation
- relation construction
- `DocumentIR` models and normalization
- document-only navigation helpers if they remain pure

## Suggested migration order

1. move pure document models first
2. move parsed intermediate models second
3. move normalizer third
4. move PDF extractors and source interfaces fourth
5. move relation builders and aligners fifth
6. move VLM adapters and bridges after interfaces are stable
7. move tests incrementally with each slice

## Important warning

Do **not** move runtime-specific code into this repo.

Examples that belong elsewhere:
- run controllers
- tool executors
- reading permissions/guardrails
- workspace editing lifecycle
- agent/provider orchestration
