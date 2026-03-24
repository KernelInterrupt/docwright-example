from pathlib import Path

from docwright_document.ingest import DocumentSource, ParsedBlock, ParsedDocument, ParsedPage


def test_document_source_from_text() -> None:
    source = DocumentSource.from_text('hello', filename='note.txt')

    assert source.text == 'hello'
    assert source.filename == 'note.txt'
    assert source.media_type == 'text/plain'


def test_document_source_from_path_reads_text(tmp_path: Path) -> None:
    path = tmp_path / 'sample.txt'
    path.write_text('sample body', encoding='utf-8')

    source = DocumentSource.from_path(path)

    assert source.text == 'sample body'
    assert source.media_type == 'text/plain'
    assert source.filename == 'sample.txt'


def test_parsed_document_flattens_blocks_evidence_and_relations() -> None:
    parsed = ParsedDocument(
        document_id='doc_pdf',
        source_kind='pdf',
        pages=[
            ParsedPage(
                page_no=1,
                blocks=[
                    ParsedBlock(
                        block_id='b1',
                        kind='paragraph',
                        text='Paragraph',
                        reading_order=1,
                    )
                ],
                localized_evidence=[
                    ParsedBlock(
                        block_id='e1',
                        kind='figure',
                        text='Figure 1',
                        reading_order=2,
                    )
                ],
            )
        ],
    )

    assert [block.block_id for block in parsed.blocks] == ['b1']
    assert [block.block_id for block in parsed.localized_evidence] == ['e1']
    assert parsed.relations == []
