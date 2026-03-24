from docwright_document.ir import DocumentIR, DocumentMetadata, DocumentNode, ParagraphNode


def test_document_ir_models_roundtrip_basic_shape() -> None:
    ir = DocumentIR(
        document_id='doc_1',
        root_id='doc_root',
        metadata=DocumentMetadata(source_kind='pdf', page_count=2),
        nodes={
            'doc_root': DocumentNode(id='doc_root', order_index=0),
            'para_0001': ParagraphNode(
                id='para_0001',
                parent_id='doc_root',
                order_index=1,
                text='Core idea.',
            ),
        },
        reading_order=['para_0001'],
        created_at='2026-03-24T00:00:00Z',
    )

    assert ir.metadata.source_kind == 'pdf'
    assert ir.reading_order == ['para_0001']
    assert ir.nodes['para_0001'].kind == 'paragraph'
