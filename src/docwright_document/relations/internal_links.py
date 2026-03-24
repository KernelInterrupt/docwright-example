from __future__ import annotations

import re
from dataclasses import dataclass
from math import sqrt

from docwright_document.ingest.parsed_document import ParsedBlock, ParsedPage, ParsedRelation
from docwright_document.pdf.extractor import PdfInternalLink

_DOCTAG_GRID_SIZE = 500.0
_CITATION_RE = re.compile(
    r"^\s*(\[(?:\d+|\d+\s*[,-]\s*\d+|\d+(?:\s*,\s*\d+)*)\]"
    r"|\(.*?\d{4}.*?\))\s*$"
)


@dataclass(frozen=True)
class _PageContext:
    page: ParsedPage
    primary_blocks: tuple[ParsedBlock, ...]
    evidence_blocks: tuple[ParsedBlock, ...]
    evidence_to_primary: dict[str, str]


@dataclass(frozen=True)
class _Candidate:
    block_id: str
    score: float
    strategy: str


def align_internal_links_v1(
    links: list[PdfInternalLink],
    pages: list[ParsedPage],
) -> list[ParsedRelation]:
    page_contexts = {page.page_no: _build_page_context(page) for page in pages}
    relations: list[ParsedRelation] = []
    for index, link in enumerate(links, start=1):
        source_ctx = page_contexts.get(link.source_page)
        if source_ctx is None:
            continue
        source_match = _resolve_source_candidate(link, source_ctx)
        if source_match is None or source_match.score < 0.35:
            continue

        target_match = _resolve_target_candidate(link, page_contexts)
        if target_match is None or target_match.score < 0.2:
            continue

        link_role = _infer_link_role(link.source_text)
        relations.append(
            ParsedRelation(
                relation_id=f"rel_link_{index:04d}",
                kind="internal_link_to",
                source_block_id=source_match.block_id,
                target_block_id=target_match.block_id,
                score=round((source_match.score + target_match.score) / 2.0, 4),
                provenance={
                    "strategy": "pdf_native_link_v1",
                    "source_strategy": source_match.strategy,
                    "target_strategy": target_match.strategy,
                    "source_page": link.source_page,
                    "target_page": link.target_page,
                    "link_role": link_role,
                    "source_text": _truncate(link.source_text),
                    "target_text": _truncate(link.target_text),
                },
            )
        )
    return relations


def _build_page_context(page: ParsedPage) -> _PageContext:
    evidence_to_primary: dict[str, str] = {}
    for relation in page.relations:
        if relation.kind == "localized_evidence_for_block":
            evidence_to_primary[relation.source_block_id] = relation.target_block_id
    return _PageContext(
        page=page,
        primary_blocks=tuple(sorted(page.blocks, key=lambda block: block.reading_order)),
        evidence_blocks=tuple(
            sorted(page.localized_evidence, key=lambda block: block.reading_order)
        ),
        evidence_to_primary=evidence_to_primary,
    )


def _resolve_source_candidate(link: PdfInternalLink, ctx: _PageContext) -> _Candidate | None:
    bbox_match = _best_evidence_bbox_match(link.source_bbox, ctx)
    if bbox_match is not None and bbox_match.score >= 0.55:
        return bbox_match

    text_match = _best_text_block_match(link.source_text, ctx.primary_blocks)
    if bbox_match is None:
        return text_match
    if text_match is None:
        return bbox_match
    return text_match if text_match.score > bbox_match.score else bbox_match


def _resolve_target_candidate(
    link: PdfInternalLink,
    page_contexts: dict[int, _PageContext],
) -> _Candidate | None:
    if link.target_page is None:
        return None
    ctx = page_contexts.get(link.target_page)
    if ctx is None:
        return None

    bbox_match = None
    if link.target_bbox is not None:
        bbox_match = _best_target_bbox_match(link.target_bbox, ctx)
        if bbox_match is not None and bbox_match.score >= 0.5:
            return bbox_match

    text_match = _best_text_block_match(link.target_text, ctx.primary_blocks, prefer_heading=True)
    if text_match is not None and text_match.score >= 0.45:
        return text_match

    top_block = _top_of_page_primary_block(ctx)
    if top_block is not None:
        return _Candidate(
            block_id=top_block.block_id,
            score=0.35,
            strategy="page_top_primary_bias",
        )

    return bbox_match


def _best_evidence_bbox_match(
    source_bbox: tuple[float, float, float, float],
    ctx: _PageContext,
) -> _Candidate | None:
    page = ctx.page
    link_rect = _normalize_pdf_rect(source_bbox, width=page.width, height=page.height)
    if link_rect is None:
        return None

    best: _Candidate | None = None
    for block in ctx.evidence_blocks:
        if block.bbox is None:
            continue
        evidence_rect = _normalize_block_rect(block, width=page.width, height=page.height)
        if evidence_rect is None:
            continue
        overlap = _rect_overlap_score(link_rect, evidence_rect)
        containment = _rect_containment_score(link_rect, evidence_rect)
        distance = _distance_score(link_rect, evidence_rect)
        score = 0.55 * overlap + 0.25 * containment + 0.20 * distance
        if best is None or score > best.score:
            best = _Candidate(
                block_id=block.block_id,
                score=score,
                strategy="bbox_overlap_to_evidence",
            )
    return best


def _best_target_bbox_match(
    target_bbox: tuple[float, float, float, float],
    ctx: _PageContext,
) -> _Candidate | None:
    page = ctx.page
    target_rect = _normalize_pdf_rect(target_bbox, width=page.width, height=page.height)
    if target_rect is None:
        return None

    best: _Candidate | None = None
    for evidence in ctx.evidence_blocks:
        if evidence.bbox is None:
            continue
        evidence_rect = _normalize_block_rect(evidence, width=page.width, height=page.height)
        if evidence_rect is None:
            continue
        overlap = _rect_overlap_score(target_rect, evidence_rect)
        containment = _rect_containment_score(target_rect, evidence_rect)
        distance = _distance_score(target_rect, evidence_rect)
        heading_bonus = 0.0
        primary_target = ctx.evidence_to_primary.get(evidence.block_id)
        if primary_target is not None:
            primary_block = _block_by_id(ctx.primary_blocks, primary_target)
            if primary_block is not None and primary_block.kind == "heading":
                heading_bonus = 0.08
        score = 0.45 * overlap + 0.20 * containment + 0.20 * distance + heading_bonus
        if best is None or score > best.score:
            best_block_id = primary_target or evidence.block_id
            best = _Candidate(
                block_id=best_block_id,
                score=score,
                strategy="target_bbox_via_evidence",
            )
    return best


def _best_text_block_match(
    text: str | None,
    blocks: tuple[ParsedBlock, ...],
    *,
    prefer_heading: bool = False,
) -> _Candidate | None:
    normalized = _normalize_text(text)
    if not normalized:
        return None

    best: _Candidate | None = None
    for block in blocks:
        score = _text_similarity_score(normalized, _normalize_text(block.text))
        if prefer_heading and block.kind == "heading":
            score += 0.1
        if best is None or score > best.score:
            best = _Candidate(
                block_id=block.block_id,
                score=score,
                strategy="text_similarity",
            )
    return best


def _top_of_page_primary_block(ctx: _PageContext) -> ParsedBlock | None:
    for block in ctx.primary_blocks:
        if block.kind == "heading":
            return block
    if ctx.primary_blocks:
        return ctx.primary_blocks[0]
    return None


def _block_by_id(blocks: tuple[ParsedBlock, ...], block_id: str) -> ParsedBlock | None:
    for block in blocks:
        if block.block_id == block_id:
            return block
    return None


def _normalize_pdf_rect(
    bbox: tuple[float, float, float, float] | None,
    *,
    width: float | None,
    height: float | None,
) -> tuple[float, float, float, float] | None:
    if bbox is None or not width or not height:
        return None
    left, top, right, bottom = bbox
    x0 = max(0.0, min(1.0, left / width))
    x1 = max(0.0, min(1.0, right / width))
    y0 = max(0.0, min(1.0, 1.0 - (top / height)))
    y1 = max(0.0, min(1.0, 1.0 - (bottom / height)))
    return _sorted_rect((x0, y0, x1, y1))


def _normalize_block_rect(
    block: ParsedBlock,
    *,
    width: float | None,
    height: float | None,
) -> tuple[float, float, float, float] | None:
    bbox = block.bbox
    if bbox is None:
        return None
    x0, y0, x1, y1 = bbox
    max_coord = max(abs(x0), abs(y0), abs(x1), abs(y1))
    provenance = block.provenance or {}
    rationale = str(provenance.get("rationale", ""))

    if max_coord <= 1.5:
        return _sorted_rect((x0, y0, x1, y1))

    if rationale == "derived_from_doctag":
        return _sorted_rect(
            (
                x0 / _DOCTAG_GRID_SIZE,
                y0 / _DOCTAG_GRID_SIZE,
                x1 / _DOCTAG_GRID_SIZE,
                y1 / _DOCTAG_GRID_SIZE,
            )
        )

    if width and height and (x1 > width * 0.8 or y1 > height * 0.8):
        return _sorted_rect((x0 / width, y0 / height, x1 / width, y1 / height))

    if max_coord <= _DOCTAG_GRID_SIZE + 32:
        return _sorted_rect(
            (
                x0 / _DOCTAG_GRID_SIZE,
                y0 / _DOCTAG_GRID_SIZE,
                x1 / _DOCTAG_GRID_SIZE,
                y1 / _DOCTAG_GRID_SIZE,
            )
        )

    if width and height:
        return _sorted_rect((x0 / width, y0 / height, x1 / width, y1 / height))
    return None


def _sorted_rect(rect: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = rect
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def _rect_overlap_score(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> float:
    x0 = max(left[0], right[0])
    y0 = max(left[1], right[1])
    x1 = min(left[2], right[2])
    y1 = min(left[3], right[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    inter = (x1 - x0) * (y1 - y0)
    left_area = max(0.0, (left[2] - left[0]) * (left[3] - left[1]))
    right_area = max(0.0, (right[2] - right[0]) * (right[3] - right[1]))
    union = left_area + right_area - inter
    if union <= 0:
        return 0.0
    return inter / union


def _rect_containment_score(
    outer: tuple[float, float, float, float],
    inner: tuple[float, float, float, float],
) -> float:
    x0 = max(outer[0], inner[0])
    y0 = max(outer[1], inner[1])
    x1 = min(outer[2], inner[2])
    y1 = min(outer[3], inner[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    overlap = (x1 - x0) * (y1 - y0)
    inner_area = max(0.0, (inner[2] - inner[0]) * (inner[3] - inner[1]))
    if inner_area <= 0:
        return 0.0
    return overlap / inner_area


def _distance_score(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> float:
    left_cx = (left[0] + left[2]) / 2.0
    left_cy = (left[1] + left[3]) / 2.0
    right_cx = (right[0] + right[2]) / 2.0
    right_cy = (right[1] + right[3]) / 2.0
    dist = sqrt((left_cx - right_cx) ** 2 + (left_cy - right_cy) ** 2)
    return max(0.0, 1.0 - min(dist / 1.5, 1.0))


def _text_similarity_score(left: str, right: str) -> float:
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    if left in right or right in left:
        shorter = min(len(left), len(right))
        longer = max(len(left), len(right))
        return shorter / max(longer, 1)
    left_tokens = set(left.split())
    right_tokens = set(right.split())
    if not left_tokens or not right_tokens:
        return 0.0
    overlap = len(left_tokens & right_tokens)
    return overlap / max(len(left_tokens), len(right_tokens))


def _normalize_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip().casefold()


def _infer_link_role(source_text: str | None) -> str:
    normalized = _normalize_text(source_text)
    if not normalized:
        return "generic"
    if _CITATION_RE.match(source_text or ""):
        return "citation"
    if ". ." in normalized or "....." in normalized or re.search(r"\bcontents\b", normalized):
        return "toc"
    if normalized.startswith(("section ", "fig.", "figure ", "table ", "appendix ")):
        return "cross_reference"
    return "generic"


def _truncate(text: str | None, limit: int = 160) -> str | None:
    if text is None:
        return None
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"
