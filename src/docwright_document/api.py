from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Literal

from docwright_document.adapters.vlm.base import DocumentAnalyzer
from docwright_document.adapters.vlm.granite_docling import GraniteDoclingAnalyzer
from docwright_document.ingest.source import DocumentSource
from docwright_document.ir.models import DocumentIR
from docwright_document.pdf.backends import PdfIrBackend, PdfVlmBackend

DocumentIrOutput = Literal["dict", "model"]


def coerce_document_source(
    source: str | Path | DocumentSource,
    *,
    media_type: str | None = None,
) -> DocumentSource:
    """Coerce a path-like or existing source object into ``DocumentSource``."""

    if isinstance(source, DocumentSource):
        return source
    if isinstance(source, (str, Path)):
        return DocumentSource.from_path(source, media_type=media_type)
    raise TypeError(f"unsupported document source type: {type(source)!r}")


def build_default_pdf_backend(*, analyzer: DocumentAnalyzer | None = None) -> PdfIrBackend:
    """Create the default PDF->IR backend for public API callers."""

    resolved_analyzer = analyzer or GraniteDoclingAnalyzer()
    return PdfVlmBackend(resolved_analyzer)


def parse_pdf_to_ir(
    source: str | Path | DocumentSource,
    *,
    goal: str | None = None,
    analyzer: DocumentAnalyzer | None = None,
    backend: PdfIrBackend | None = None,
    media_type: str | None = None,
) -> DocumentIR:
    """Synchronously parse one PDF source into ``DocumentIR``."""

    resolved_source = coerce_document_source(source, media_type=media_type)
    if (resolved_source.media_type or "") != "application/pdf":
        raise NotImplementedError(
            "The current public ir_converter() path supports PDF sources only. "
            "Text/LaTeX entrypoints have not been wired into the stable API yet."
        )
    if backend is not None and analyzer is not None:
        raise ValueError("pass either backend or analyzer, not both")

    resolved_backend = backend or build_default_pdf_backend(analyzer=analyzer)
    return asyncio.run(resolved_backend.parse_pdf_to_ir(resolved_source, goal=goal))


def ir_converter(
    source: str | Path | DocumentSource,
    *,
    goal: str | None = None,
    analyzer: DocumentAnalyzer | None = None,
    backend: PdfIrBackend | None = None,
    media_type: str | None = None,
    output: DocumentIrOutput = "dict",
) -> DocumentIR | dict[str, Any]:
    """Stable public conversion API expected by ``docwright.document``.

    By default this returns a plain payload dictionary so downstream callers do
    not need to depend on Pydantic model semantics. Use ``output="model"`` when
    direct access to the ``DocumentIR`` object is preferred.
    """

    ir = parse_pdf_to_ir(
        source,
        goal=goal,
        analyzer=analyzer,
        backend=backend,
        media_type=media_type,
    )
    if output == "model":
        return ir
    if output == "dict":
        return ir.model_dump(mode="python")
    raise ValueError(f"unsupported output mode: {output}")
