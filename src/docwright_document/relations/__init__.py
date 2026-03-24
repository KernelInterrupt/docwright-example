"""Relation building and alignment logic."""

from .internal_links import align_internal_links_v1
from .page_relations import build_page_relations, fallback_blocks_from_text_layer, split_blocks_by_layer

__all__ = [
    "align_internal_links_v1",
    "build_page_relations",
    "fallback_blocks_from_text_layer",
    "split_blocks_by_layer",
]
