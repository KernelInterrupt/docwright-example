from __future__ import annotations

from docwright_document.ingest import DocumentSource
from docwright_document.pdf.extractor import (
    PdfInternalLink,
    PdfPageAsset,
    PdfPageExtractResult,
    PdfiumPageExtractor,
    _dedupe_internal_links,
)


def test_pdf_page_extract_result_carries_pages_and_internal_links() -> None:
    result = PdfPageExtractResult(
        document_id='sample.pdf',
        pages=[PdfPageAsset(page_no=1, image_path='/tmp/page_0001.png')],
        internal_links=[
            PdfInternalLink(
                link_id='pdf_link_0001_0001',
                source_page=1,
                source_bbox=(1.0, 2.0, 3.0, 4.0),
                target_page=2,
            )
        ],
    )

    assert result.document_id == 'sample.pdf'
    assert result.pages[0].page_no == 1
    assert result.internal_links[0].target_page == 2


def test_dedupe_internal_links_merges_same_source_rect_and_target() -> None:
    links = [
        PdfInternalLink(
            link_id='l1',
            source_page=1,
            source_bbox=(10.2, 20.1, 30.4, 40.3),
            target_page=2,
        ),
        PdfInternalLink(
            link_id='l2',
            source_page=1,
            source_bbox=(10.4, 20.4, 30.2, 40.2),
            target_page=2,
        ),
        PdfInternalLink(
            link_id='l3',
            source_page=1,
            source_bbox=(10.2, 20.1, 30.4, 40.3),
            target_page=3,
        ),
    ]

    deduped = _dedupe_internal_links(links)

    assert [link.link_id for link in deduped] == ['l1', 'l3']


def test_pdfium_extractor_requires_filesystem_path_before_pdfium_import() -> None:
    extractor = PdfiumPageExtractor()
    source = DocumentSource(filename='memory.pdf', media_type='application/pdf')

    try:
        extractor.extract(source)
    except ValueError as exc:
        assert 'filesystem path' in str(exc)
    else:
        raise AssertionError('Expected ValueError for missing source path.')
