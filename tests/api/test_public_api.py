from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from docwright_document.api import coerce_document_source, ir_converter, parse_pdf_to_ir
from docwright_document.ingest.source import DocumentSource
from docwright_document.ir.models import DocumentIR, DocumentMetadata


@dataclass(slots=True)
class FakeBackend:
    payload: DocumentIR

    async def parse_pdf_to_ir(self, source: DocumentSource, *, goal: str | None = None) -> DocumentIR:
        assert source.media_type == "application/pdf"
        assert goal == "review"
        return self.payload


def make_ir() -> DocumentIR:
    return DocumentIR(
        document_id="paper.pdf",
        root_id="doc_root",
        metadata=DocumentMetadata(source_kind="pdf", page_count=1),
        nodes={
            "doc_root": {
                "id": "doc_root",
                "kind": "document",
                "order_index": 0,
                "children": ["para_0001"],
                "title": "Paper",
            },
            "para_0001": {
                "id": "para_0001",
                "kind": "paragraph",
                "order_index": 1,
                "parent_id": "doc_root",
                "text": "hello",
            },
        },
        reading_order=["para_0001"],
        created_at="2026-03-25T00:00:00Z",
    )


def test_coerce_document_source_accepts_path(tmp_path: Path) -> None:
    pdf_path = tmp_path / "paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    source = coerce_document_source(pdf_path)

    assert source.path == str(pdf_path)
    assert source.media_type == "application/pdf"


def test_ir_converter_returns_plain_payload_by_default(tmp_path: Path) -> None:
    pdf_path = tmp_path / "paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    payload = ir_converter(pdf_path, backend=FakeBackend(make_ir()), goal="review")

    assert payload["document_id"] == "paper.pdf"
    assert payload["reading_order"] == ["para_0001"]


def test_ir_converter_can_return_model_output(tmp_path: Path) -> None:
    pdf_path = tmp_path / "paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    ir = ir_converter(pdf_path, backend=FakeBackend(make_ir()), goal="review", output="model")

    assert isinstance(ir, DocumentIR)
    assert ir.document_id == "paper.pdf"


def test_parse_pdf_to_ir_rejects_backend_and_analyzer_together(tmp_path: Path) -> None:
    pdf_path = tmp_path / "paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    with pytest.raises(ValueError, match="either backend or analyzer"):
        parse_pdf_to_ir(pdf_path, backend=FakeBackend(make_ir()), analyzer=object(), goal="review")


def test_parse_pdf_to_ir_rejects_unsupported_source_kind(tmp_path: Path) -> None:
    text_path = tmp_path / "paper.txt"
    text_path.write_text("hello", encoding="utf-8")

    with pytest.raises(NotImplementedError, match="PDF sources only"):
        parse_pdf_to_ir(text_path, backend=FakeBackend(make_ir()), goal="review")
