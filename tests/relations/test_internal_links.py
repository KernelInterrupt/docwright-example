from __future__ import annotations

from docwright_document.ingest.parsed_document import ParsedBlock, ParsedPage, ParsedRelation
from docwright_document.pdf.extractor import PdfInternalLink
from docwright_document.relations.internal_links import align_internal_links_v1


def test_align_internal_links_v1_maps_toc_style_links_via_doctag_bbox() -> None:
    pages = [
        ParsedPage(
            page_no=1,
            width=1000,
            height=1000,
            blocks=[
                ParsedBlock(
                    block_id="p0001_b0001",
                    kind="heading",
                    text="Contents",
                    page_no=1,
                    reading_order=10001,
                ),
                ParsedBlock(
                    block_id="p0001_b0002",
                    kind="paragraph",
                    text="Introduction ..... 2",
                    page_no=1,
                    reading_order=10002,
                ),
            ],
            localized_evidence=[
                ParsedBlock(
                    block_id="p0001_b0003",
                    kind="paragraph",
                    text="Introduction ..... 2",
                    page_no=1,
                    bbox=(40.0, 40.0, 300.0, 160.0),
                    reading_order=10003,
                    provenance={"rationale": "derived_from_doctag", "layer": "supporting"},
                )
            ],
            relations=[
                ParsedRelation(
                    relation_id="rel_0001_0001_evidence",
                    kind="localized_evidence_for_block",
                    source_block_id="p0001_b0003",
                    target_block_id="p0001_b0002",
                    score=1.0,
                    provenance={"strategy": "text_overlap"},
                )
            ],
        ),
        ParsedPage(
            page_no=2,
            width=1000,
            height=1000,
            blocks=[
                ParsedBlock(
                    block_id="p0002_b0001",
                    kind="heading",
                    text="Introduction",
                    page_no=2,
                    reading_order=20001,
                ),
                ParsedBlock(
                    block_id="p0002_b0002",
                    kind="paragraph",
                    text="The core idea lives here.",
                    page_no=2,
                    reading_order=20002,
                ),
            ],
            localized_evidence=[],
            relations=[],
        ),
    ]
    links = [
        PdfInternalLink(
            link_id="pdf_link_0001_0001",
            source_page=1,
            source_bbox=(80.0, 920.0, 600.0, 680.0),
            source_text="Introduction ..... 2",
            target_page=2,
        )
    ]

    relations = align_internal_links_v1(links, pages)

    assert len(relations) == 1
    relation = relations[0]
    assert relation.source_block_id == "p0001_b0003"
    assert relation.target_block_id == "p0002_b0001"
    assert relation.provenance["link_role"] == "toc"
    assert relation.provenance["source_strategy"] == "bbox_overlap_to_evidence"


def test_align_internal_links_v1_marks_citation_style_links() -> None:
    pages = [
        ParsedPage(
            page_no=1,
            width=1000,
            height=1000,
            blocks=[
                ParsedBlock(
                    block_id="p0001_b0001",
                    kind="paragraph",
                    text="See [12] for details.",
                    page_no=1,
                    reading_order=10001,
                )
            ],
            localized_evidence=[
                ParsedBlock(
                    block_id="p0001_b0002",
                    kind="paragraph",
                    text="[12]",
                    page_no=1,
                    bbox=(40.0, 40.0, 110.0, 80.0),
                    reading_order=10002,
                    provenance={"rationale": "derived_from_doctag", "layer": "supporting"},
                )
            ],
            relations=[
                ParsedRelation(
                    relation_id="rel_0001_0001_evidence",
                    kind="localized_evidence_for_block",
                    source_block_id="p0001_b0002",
                    target_block_id="p0001_b0001",
                    score=0.9,
                    provenance={"strategy": "text_overlap"},
                )
            ],
        ),
        ParsedPage(
            page_no=2,
            width=1000,
            height=1000,
            blocks=[
                ParsedBlock(
                    block_id="p0002_b0001",
                    kind="paragraph",
                    text="[12] Reference entry.",
                    page_no=2,
                    reading_order=20001,
                )
            ],
            localized_evidence=[],
            relations=[],
        ),
    ]
    links = [
        PdfInternalLink(
            link_id="pdf_link_0001_0001",
            source_page=1,
            source_bbox=(80.0, 920.0, 220.0, 840.0),
            source_text="[12]",
            target_page=2,
            target_text="[12] Reference entry.",
        )
    ]

    relations = align_internal_links_v1(links, pages)

    assert len(relations) == 1
    relation = relations[0]
    assert relation.source_block_id == "p0001_b0002"
    assert relation.target_block_id == "p0002_b0001"
    assert relation.provenance["link_role"] == "citation"
    assert relation.provenance["target_strategy"] == "text_similarity"
