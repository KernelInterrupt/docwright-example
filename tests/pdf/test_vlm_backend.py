from __future__ import annotations

import asyncio

from docwright_document.adapters.vlm.base import DocumentAnalyzer, PageAnalysisRequest
from docwright_document.adapters.vlm.models import VlmPageAnalysis, VlmPageBlock
from docwright_document.ingest.source import DocumentSource
from docwright_document.pdf.backends import PdfVlmBackend
from docwright_document.pdf.extractor import (
    PdfInternalLink,
    PdfPageAsset,
    PdfPageExtractResult,
    PdfPageExtractor,
)


class LinkExtractor(PdfPageExtractor):
    def extract(self, source: DocumentSource) -> PdfPageExtractResult:
        return PdfPageExtractResult(
            document_id="linked_sample",
            metadata={"title": "Linked PDF", "page_count": 2},
            pages=[
                PdfPageAsset(
                    page_no=1,
                    image_path="/tmp/page1.png",
                    text_layer="Contents\n\nIntroduction ..... 2",
                    width=1000,
                    height=1000,
                ),
                PdfPageAsset(
                    page_no=2,
                    image_path="/tmp/page2.png",
                    text_layer="Introduction\n\nThe core idea lives here.",
                    width=1000,
                    height=1000,
                ),
            ],
            internal_links=[
                PdfInternalLink(
                    link_id="pdf_link_0001_0001",
                    source_page=1,
                    source_bbox=(80.0, 920.0, 600.0, 680.0),
                    source_text="Introduction ..... 2",
                    target_page=2,
                    provenance={"backend": "fake_pdf_links"},
                )
            ],
        )


class LinkAnalyzer(DocumentAnalyzer):
    @property
    def name(self) -> str:
        return "link_analyzer"

    async def analyze_page(self, request: PageAnalysisRequest) -> VlmPageAnalysis:
        if request.page_no == 1:
            return VlmPageAnalysis(
                page_no=1,
                blocks=[
                    VlmPageBlock(
                        kind="heading",
                        layer="primary",
                        text="Contents",
                        reading_order=1,
                    ),
                    VlmPageBlock(
                        kind="paragraph",
                        layer="primary",
                        text="Introduction ..... 2",
                        reading_order=2,
                    ),
                    VlmPageBlock(
                        kind="paragraph",
                        layer="supporting",
                        text="Introduction ..... 2",
                        bbox=(40.0, 40.0, 300.0, 160.0),
                        reading_order=3,
                        rationale="derived_from_doctag",
                    ),
                ],
            )
        return VlmPageAnalysis(
            page_no=2,
            blocks=[
                VlmPageBlock(
                    kind="heading",
                    layer="primary",
                    text="Introduction",
                    reading_order=1,
                ),
                VlmPageBlock(
                    kind="paragraph",
                    layer="primary",
                    text="The core idea lives here.",
                    reading_order=2,
                ),
            ],
        )


class RelationExtractor(PdfPageExtractor):
    def extract(self, source: DocumentSource) -> PdfPageExtractResult:
        return PdfPageExtractResult(
            document_id="relation_sample",
            metadata={"title": "Relation PDF", "page_count": 1},
            pages=[
                PdfPageAsset(
                    page_no=1,
                    image_path="/tmp/page1.png",
                    text_layer="Methods\n\nFigure 1. The system overview.",
                    width=1000,
                    height=1000,
                )
            ],
        )


class RelationAnalyzer(DocumentAnalyzer):
    @property
    def name(self) -> str:
        return "relation_analyzer"

    async def analyze_page(self, request: PageAnalysisRequest) -> VlmPageAnalysis:
        return VlmPageAnalysis(
            page_no=request.page_no,
            blocks=[
                VlmPageBlock(kind="heading", text="Methods", reading_order=1),
                VlmPageBlock(
                    kind="paragraph",
                    text="This section introduces the system.",
                    reading_order=2,
                ),
                VlmPageBlock(
                    kind="figure",
                    layer="supporting",
                    text="Figure 1. The system overview.",
                    bbox=(10.0, 20.0, 110.0, 160.0),
                    reading_order=3,
                    rationale="derived_from_doctag",
                ),
                VlmPageBlock(
                    kind="paragraph",
                    text="Figure 1. The system overview.",
                    reading_order=4,
                ),
            ],
        )


class EmptyAnalyzer(DocumentAnalyzer):
    @property
    def name(self) -> str:
        return "empty"

    async def analyze_page(self, request: PageAnalysisRequest) -> VlmPageAnalysis:
        return VlmPageAnalysis(page_no=request.page_no)


class TextOnlyExtractor(PdfPageExtractor):
    def extract(self, source: DocumentSource) -> PdfPageExtractResult:
        return PdfPageExtractResult(
            document_id="fallback_sample",
            metadata={"title": "Fallback PDF", "page_count": 1},
            pages=[
                PdfPageAsset(
                    page_no=1,
                    image_path="/tmp/page1.png",
                    text_layer="Introduction\n\nThis is the first paragraph.",
                    width=100,
                    height=200,
                )
            ],
        )


def test_pdf_vlm_backend_converts_pdf_into_document_ir_with_internal_links() -> None:
    backend = PdfVlmBackend(LinkAnalyzer(), extractor=LinkExtractor())
    source = DocumentSource(
        path="/tmp/linked_sample.pdf",
        filename="linked_sample.pdf",
        media_type="application/pdf",
    )

    document = asyncio.run(backend.parse_pdf_to_ir(source, goal="读目录并跳转"))

    assert document.metadata.source_kind == "pdf"
    assert document.metadata.page_count == 2
    assert document.metadata.localized_evidence_count == 1
    assert document.metadata.relation_count == 2
    assert document.reading_order[:2] == ["sec_0001", "para_0001"]
    internal_links = [r for r in document.relations if r.kind == "internal_link_to"]
    assert len(internal_links) == 1
    assert internal_links[0].source_id.startswith("evi_")
    assert internal_links[0].target_id == "sec_0002"
    assert internal_links[0].provenance["link_role"] == "toc"


def test_pdf_vlm_backend_preserves_evidence_and_relation_counts() -> None:
    backend = PdfVlmBackend(RelationAnalyzer(), extractor=RelationExtractor())
    source = DocumentSource(
        path="/tmp/relation_sample.pdf",
        filename="relation_sample.pdf",
        media_type="application/pdf",
    )

    parsed = asyncio.run(backend.aingest(source, goal="关注图文关系"))

    assert parsed.metadata["localized_evidence_count"] == 1
    assert parsed.metadata["relation_count"] == 3
    assert {relation.kind for relation in parsed.relations} == {
        "localized_evidence_for_block",
        "caption_of_figure",
        "nearby_paragraph_for_figure",
    }

    document = backend.normalizer.normalize(parsed)
    assert len(document.localized_evidence) == 1
    assert len(document.relations) == 3


def test_pdf_vlm_backend_falls_back_to_text_layer_when_analysis_empty() -> None:
    backend = PdfVlmBackend(EmptyAnalyzer(), extractor=TextOnlyExtractor())
    source = DocumentSource(
        path="/tmp/fallback_sample.pdf",
        filename="fallback_sample.pdf",
        media_type="application/pdf",
    )

    parsed = asyncio.run(backend.aingest(source))

    assert parsed.pages[0].blocks
    assert parsed.pages[0].blocks[0].text.startswith("Introduction")
    assert parsed.pages[0].blocks[0].provenance["backend"] == "text_layer_fallback"
