"""Stable public surface for DocWright Document."""

from docwright_document.api import build_default_pdf_backend, coerce_document_source, ir_converter, parse_pdf_to_ir
from docwright_document.ingest.source import DocumentSource
from docwright_document.ir.models import DocumentIR

__all__ = [
    "DocumentIR",
    "DocumentSource",
    "build_default_pdf_backend",
    "coerce_document_source",
    "ir_converter",
    "parse_pdf_to_ir",
]
