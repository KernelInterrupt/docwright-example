from __future__ import annotations

import re

from docwright_document.ingest.parsed_document import ParsedBlock, ParsedRelation
from docwright_document.ir.models import JsonScalar


def split_blocks_by_layer(
    page_no: int,
    blocks: list[object],
    *,
    backend_name: str,
    analyzer_name: str,
) -> tuple[list[ParsedBlock], list[ParsedBlock]]:
    from docwright_document.adapters.vlm.models import VlmPageBlock

    primary: list[ParsedBlock] = []
    localized_evidence: list[ParsedBlock] = []
    for block in blocks:
        if not isinstance(block, VlmPageBlock):
            raise TypeError("split_blocks_by_layer expects VlmPageBlock instances")
        parsed = ParsedBlock(
            block_id=f"p{page_no:04d}_b{block.reading_order:04d}",
            kind=block.kind,
            text=block.text,
            page_no=page_no,
            bbox=block.bbox,
            reading_order=_global_reading_order(page_no, block.reading_order),
            provenance=_block_provenance(block, backend_name=backend_name, analyzer_name=analyzer_name),
        )
        if block.layer == "supporting":
            localized_evidence.append(parsed)
        else:
            primary.append(parsed)
    return primary, localized_evidence


def build_page_relations(
    page_no: int,
    primary_blocks: list[ParsedBlock],
    localized_evidence: list[ParsedBlock],
) -> list[ParsedRelation]:
    relations: list[ParsedRelation] = []
    primary_text_blocks = [
        block for block in primary_blocks if block.kind in {"heading", "paragraph"}
    ]
    primary_paragraphs = [block for block in primary_blocks if block.kind == "paragraph"]

    for index, evidence in enumerate(localized_evidence, start=1):
        target = _match_evidence_to_primary_block(evidence, primary_text_blocks)
        if target is not None:
            relations.append(
                ParsedRelation(
                    relation_id=f"rel_{page_no:04d}_{index:04d}_evidence",
                    kind="localized_evidence_for_block",
                    source_block_id=evidence.block_id,
                    target_block_id=target.block_id,
                    score=_text_overlap_score(evidence.text, target.text),
                    provenance={"strategy": "text_overlap"},
                )
            )

        if evidence.kind not in {"figure", "table", "equation"}:
            continue

        caption_target = _find_caption_candidate(evidence, primary_paragraphs)
        relation_kind = {
            "figure": "caption_of_figure",
            "table": "caption_of_table",
            "equation": "caption_of_equation",
        }[evidence.kind]
        if caption_target is not None:
            relations.append(
                ParsedRelation(
                    relation_id=f"rel_{page_no:04d}_{index:04d}_caption",
                    kind=relation_kind,
                    source_block_id=caption_target.block_id,
                    target_block_id=evidence.block_id,
                    score=_reading_distance_score(evidence.reading_order, caption_target.reading_order),
                    provenance={"strategy": "caption_candidate"},
                )
            )

        nearby_paragraph = _nearest_paragraph(evidence, primary_paragraphs)
        nearby_kind = {
            "figure": "nearby_paragraph_for_figure",
            "table": "nearby_paragraph_for_table",
            "equation": "nearby_paragraph_for_equation",
        }[evidence.kind]
        if nearby_paragraph is not None:
            relations.append(
                ParsedRelation(
                    relation_id=f"rel_{page_no:04d}_{index:04d}_nearby",
                    kind=nearby_kind,
                    source_block_id=evidence.block_id,
                    target_block_id=nearby_paragraph.block_id,
                    score=_reading_distance_score(evidence.reading_order, nearby_paragraph.reading_order),
                    provenance={"strategy": "nearest_paragraph"},
                )
            )

    return relations


def _global_reading_order(page_no: int, local_order: int) -> int:
    return page_no * 10_000 + local_order


def _block_provenance(
    block: object,
    *,
    backend_name: str,
    analyzer_name: str,
) -> dict[str, JsonScalar]:
    from docwright_document.adapters.vlm.models import VlmPageBlock

    if not isinstance(block, VlmPageBlock):
        raise TypeError("_block_provenance expects VlmPageBlock instances")
    provenance: dict[str, JsonScalar] = {
        "backend": backend_name,
        "analyzer": analyzer_name,
        "rationale": block.rationale,
        "layer": block.layer,
    }
    if block.metadata:
        provenance.update(block.metadata)
    return provenance


def fallback_blocks_from_text_layer(page_no: int, text_layer: str) -> list[ParsedBlock]:
    chunks = [chunk.strip() for chunk in text_layer.split("\n\n") if chunk.strip()]
    if not chunks:
        chunks = [line.strip() for line in text_layer.splitlines() if line.strip()]
    return [
        ParsedBlock(
            block_id=f"p{page_no:04d}_fallback_{index:04d}",
            kind="paragraph",
            text=chunk,
            page_no=page_no,
            reading_order=_global_reading_order(page_no, index),
            provenance={"backend": "text_layer_fallback", "fallback": True},
        )
        for index, chunk in enumerate(chunks, start=1)
    ]


def _match_evidence_to_primary_block(
    evidence: ParsedBlock,
    primary_blocks: list[ParsedBlock],
) -> ParsedBlock | None:
    evidence_norm = _normalize_text(evidence.text)
    if not evidence_norm:
        return None

    best: ParsedBlock | None = None
    best_score = 0.0
    for block in primary_blocks:
        score = _text_overlap_score(evidence.text, block.text)
        if score > best_score:
            best = block
            best_score = score
    return best if best_score >= 0.35 else None


def _find_caption_candidate(
    evidence: ParsedBlock,
    primary_paragraphs: list[ParsedBlock],
) -> ParsedBlock | None:
    candidates: list[ParsedBlock] = []
    for paragraph in primary_paragraphs:
        norm = _normalize_text(paragraph.text)
        if not norm:
            continue
        if paragraph.reading_order < evidence.reading_order:
            continue
        if _looks_like_caption(paragraph.text):
            candidates.append(paragraph)
    if candidates:
        return min(candidates, key=lambda block: block.reading_order - evidence.reading_order)
    return None


def _nearest_paragraph(
    evidence: ParsedBlock,
    primary_paragraphs: list[ParsedBlock],
) -> ParsedBlock | None:
    if not primary_paragraphs:
        return None
    return min(
        primary_paragraphs,
        key=lambda block: abs(block.reading_order - evidence.reading_order),
    )


def _looks_like_caption(text: str) -> bool:
    norm = _normalize_text(text)
    return norm.startswith("figure ") or norm.startswith("fig. ") or norm.startswith("table ")


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _text_overlap_score(a: str, b: str) -> float:
    a_norm = _normalize_text(a)
    b_norm = _normalize_text(b)
    if not a_norm or not b_norm:
        return 0.0
    if a_norm in b_norm:
        return min(1.0, len(a_norm) / max(1, len(b_norm)))
    if b_norm in a_norm:
        return min(1.0, len(b_norm) / max(1, len(a_norm)))
    a_tokens = set(a_norm.split())
    b_tokens = set(b_norm.split())
    if not a_tokens or not b_tokens:
        return 0.0
    overlap = len(a_tokens & b_tokens)
    return overlap / max(1, min(len(a_tokens), len(b_tokens)))


def _reading_distance_score(a: int, b: int) -> float:
    return 1.0 / (1 + abs(a - b))
