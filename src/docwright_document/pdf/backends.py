from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod

from docwright_document.adapters.vlm.base import DocumentAnalyzer, PageAnalysisRequest
from docwright_document.adapters.vlm.models import VlmPageAnalysis
from docwright_document.ingest.parsed_document import ParsedDocument, ParsedPage, ParsedRelation
from docwright_document.ingest.source import DocumentSource
from docwright_document.ir.models import DocumentIR
from docwright_document.normalize.normalizer import ParsedDocumentNormalizer
from docwright_document.pdf.extractor import PdfPageExtractor, PdfiumPageExtractor
from docwright_document.relations.internal_links import align_internal_links_v1
from docwright_document.relations.page_relations import (
    build_page_relations,
    fallback_blocks_from_text_layer,
    split_blocks_by_layer,
)


class PdfIrBackend(ABC):
    name: str

    @abstractmethod
    async def parse_pdf_to_ir(
        self,
        source: DocumentSource,
        *,
        goal: str | None = None,
    ) -> DocumentIR: ...


class PdfVlmBackend(PdfIrBackend):
    name = "pdf_vlm"

    def __init__(
        self,
        analyzer: DocumentAnalyzer,
        *,
        extractor: PdfPageExtractor | None = None,
        normalizer: ParsedDocumentNormalizer | None = None,
    ) -> None:
        self.analyzer = analyzer
        self.extractor = extractor or PdfiumPageExtractor()
        self.normalizer = normalizer or ParsedDocumentNormalizer()

    def sniff(self, source: DocumentSource) -> bool:
        return (source.media_type or "") == "application/pdf"

    def ingest(self, source: DocumentSource, *, goal: str | None = None) -> ParsedDocument:
        return asyncio.run(self.aingest(source, goal=goal))

    async def aingest(
        self,
        source: DocumentSource,
        *,
        goal: str | None = None,
    ) -> ParsedDocument:
        extracted = self.extractor.extract(source)
        pages: list[ParsedPage] = []
        for asset in extracted.pages:
            analysis_error: str | None = None
            try:
                analysis = await self.analyzer.analyze_page(
                    PageAnalysisRequest(
                        document_id=extracted.document_id,
                        page_no=asset.page_no,
                        image_path=asset.image_path,
                        text_layer=asset.text_layer,
                        goal=goal,
                        metadata=extracted.metadata,
                    )
                )
            except Exception as exc:
                analysis = VlmPageAnalysis(
                    page_no=asset.page_no,
                    notes=[f"analyzer_error: {exc}"],
                )
                analysis_error = str(exc)

            primary_blocks, localized_evidence = split_blocks_by_layer(
                asset.page_no,
                analysis.blocks,
                backend_name=self.name,
                analyzer_name=self.analyzer.name,
            )
            relations = build_page_relations(asset.page_no, primary_blocks, localized_evidence)
            page = ParsedPage(
                page_no=asset.page_no,
                width=asset.width,
                height=asset.height,
                image_path=asset.image_path,
                text_layer=asset.text_layer,
                blocks=primary_blocks,
                localized_evidence=localized_evidence,
                relations=relations,
            )
            if not page.blocks and asset.text_layer and asset.text_layer.strip():
                page.blocks = fallback_blocks_from_text_layer(asset.page_no, asset.text_layer)
                if analysis_error:
                    for block in page.blocks:
                        block.provenance["analyzer_error"] = analysis_error
            pages.append(page)

        link_relations = align_internal_links_v1(extracted.internal_links, pages)
        if link_relations:
            _append_cross_page_relations(pages, link_relations)

        localized_evidence_count = sum(len(page.localized_evidence) for page in pages)
        relation_count = sum(len(page.relations) for page in pages)
        return ParsedDocument(
            document_id=extracted.document_id,
            source_kind="pdf",
            metadata={
                **extracted.metadata,
                "backend": self.name,
                "analyzer": self.analyzer.name,
                "localized_evidence_count": localized_evidence_count,
                "relation_count": relation_count,
            },
            pages=pages,
        )

    async def parse_pdf_to_ir(
        self,
        source: DocumentSource,
        *,
        goal: str | None = None,
    ) -> DocumentIR:
        parsed = await self.aingest(source, goal=goal)
        return self.normalizer.normalize(parsed)


def _append_cross_page_relations(
    pages: list[ParsedPage],
    relations: list[ParsedRelation],
) -> None:
    relations_by_page: dict[int, list[ParsedRelation]] = {page.page_no: [] for page in pages}
    block_to_page = {
        block.block_id: page.page_no
        for page in pages
        for block in [*page.blocks, *page.localized_evidence]
    }
    for relation in relations:
        page_no = block_to_page.get(relation.source_block_id)
        if page_no is None:
            page_no = block_to_page.get(relation.target_block_id)
        if page_no is None:
            continue
        relations_by_page.setdefault(page_no, []).append(relation)
    for page in pages:
        page.relations.extend(relations_by_page.get(page.page_no, []))
