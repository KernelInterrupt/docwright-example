from __future__ import annotations

import ctypes
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

from pydantic import BaseModel, Field

from docwright_document.ingest.source import DocumentSource
from docwright_document.ir.models import JsonScalar


class PdfPageAsset(BaseModel):
    page_no: int
    image_path: str
    text_layer: str | None = None
    width: float | None = None
    height: float | None = None


class PdfInternalLink(BaseModel):
    link_id: str
    source_page: int
    source_bbox: tuple[float, float, float, float]
    source_text: str | None = None
    target_page: int | None = None
    target_bbox: tuple[float, float, float, float] | None = None
    target_text: str | None = None
    provenance: dict[str, JsonScalar] = Field(default_factory=dict)


class PdfPageExtractResult(BaseModel):
    document_id: str
    metadata: dict[str, JsonScalar] = Field(default_factory=dict)
    pages: list[PdfPageAsset] = Field(default_factory=list)
    internal_links: list[PdfInternalLink] = Field(default_factory=list)


class PdfPageExtractor(ABC):
    @abstractmethod
    def extract(self, source: DocumentSource) -> PdfPageExtractResult: ...


class PdfiumPageExtractor(PdfPageExtractor):
    def __init__(self, *, scale: float = 2.0, output_dir: str | None = None) -> None:
        self.scale = scale
        self.output_dir = Path(output_dir) if output_dir else None

    def extract(self, source: DocumentSource) -> PdfPageExtractResult:
        if not source.path:
            raise ValueError("PDF extraction currently requires a filesystem path.")

        try:
            import pypdfium2 as pdfium
        except ImportError as exc:
            raise RuntimeError(
                "pypdfium2 is required for PDF page rendering. Install project PDF dependencies."
            ) from exc

        pdf = pdfium.PdfDocument(source.path)
        target_dir = self.output_dir or Path(tempfile.mkdtemp(prefix="docwright_pdf_pages_"))
        target_dir.mkdir(parents=True, exist_ok=True)

        pages: list[PdfPageAsset] = []
        for index in range(len(pdf)):
            page = pdf[index]
            width, height = page.get_size()
            bitmap = page.render(scale=self.scale)
            image_path = target_dir / f"page_{index + 1:04d}.png"
            bitmap.to_pil().save(image_path)

            text_layer: str | None = None
            try:
                text_page = page.get_textpage()
                text_layer = text_page.get_text_range()
            except Exception:
                text_layer = None

            pages.append(
                PdfPageAsset(
                    page_no=index + 1,
                    image_path=str(image_path),
                    text_layer=text_layer,
                    width=width,
                    height=height,
                )
            )

        internal_links = _extract_internal_links(pdf, pages)

        return PdfPageExtractResult(
            document_id=source.filename or Path(source.path).stem,
            metadata={
                "backend": "pdfium_page_extractor",
                "page_count": len(pages),
                "internal_link_count": len(internal_links),
            },
            pages=pages,
            internal_links=internal_links,
        )


def _extract_internal_links(pdf, pages: list[PdfPageAsset]) -> list[PdfInternalLink]:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return []

    raw = pdfium.raw
    links: list[PdfInternalLink] = []
    for page_asset in pages:
        page = pdf[page_asset.page_no - 1]
        try:
            text_page = page.get_textpage()
        except Exception:
            text_page = None

        start_pos = ctypes.c_int(0)
        link_index = 0
        while True:
            link = raw.FPDF_LINK()
            ok = raw.FPDFLink_Enumerate(page.raw, ctypes.byref(start_pos), ctypes.byref(link))
            if not ok:
                break

            rect = raw.FS_RECTF()
            if not raw.FPDFLink_GetAnnotRect(link, ctypes.byref(rect)):
                continue

            target_page, target_bbox = _resolve_link_destination(pdf, link)
            if target_page is None:
                continue

            link_index += 1
            source_text = _extract_text_in_rect(text_page, rect)
            target_text = _extract_target_text(pdf, target_page, target_bbox)
            links.append(
                PdfInternalLink(
                    link_id=f"pdf_link_{page_asset.page_no:04d}_{link_index:04d}",
                    source_page=page_asset.page_no,
                    source_bbox=(rect.left, rect.top, rect.right, rect.bottom),
                    source_text=source_text or None,
                    target_page=target_page,
                    target_bbox=target_bbox,
                    target_text=target_text or None,
                    provenance={
                        "backend": "pdfium_native_links",
                        "action_kind": "internal",
                    },
                )
            )
    return _dedupe_internal_links(links)


def _resolve_link_destination(
    pdf,
    link,
) -> tuple[int | None, tuple[float, float, float, float] | None]:
    import pypdfium2 as pdfium

    raw = pdfium.raw
    dest = raw.FPDFLink_GetDest(pdf.raw, link)
    if not dest:
        action = raw.FPDFLink_GetAction(link)
        if action:
            action_type = raw.FPDFAction_GetType(action)
            if action_type in {raw.PDFACTION_GOTO, raw.PDFACTION_EMBEDDEDGOTO}:
                dest = raw.FPDFAction_GetDest(pdf.raw, action)
    if not dest:
        return None, None

    page_index = raw.FPDFDest_GetDestPageIndex(pdf.raw, dest)
    if page_index < 0:
        return None, None

    target_bbox = _dest_anchor_to_bbox(pdf, page_index, dest)
    return page_index + 1, target_bbox


def _dest_anchor_to_bbox(
    pdf,
    page_index: int,
    dest,
) -> tuple[float, float, float, float] | None:
    import pypdfium2 as pdfium

    raw = pdfium.raw
    has_x = ctypes.c_int(0)
    has_y = ctypes.c_int(0)
    has_zoom = ctypes.c_int(0)
    x = ctypes.c_float(0.0)
    y = ctypes.c_float(0.0)
    zoom = ctypes.c_float(0.0)
    ok = raw.FPDFDest_GetLocationInPage(
        dest,
        ctypes.byref(has_x),
        ctypes.byref(has_y),
        ctypes.byref(has_zoom),
        ctypes.byref(x),
        ctypes.byref(y),
        ctypes.byref(zoom),
    )
    if not ok:
        return None

    page = pdf[page_index]
    width, height = page.get_size()
    anchor_x = x.value if has_x.value else width / 2.0
    anchor_y = y.value if has_y.value else height
    half_width = max(width * 0.04, 12.0)
    half_height = max(height * 0.03, 12.0)
    left = max(0.0, anchor_x - half_width)
    right = min(width, anchor_x + half_width)
    top = min(height, anchor_y + half_height)
    bottom = max(0.0, anchor_y - half_height)
    return (left, top, right, bottom)


def _extract_text_in_rect(text_page, rect) -> str:
    if text_page is None:
        return ""
    try:
        return text_page.get_text_bounded(
            left=rect.left,
            bottom=rect.bottom,
            right=rect.right,
            top=rect.top,
        ).strip()
    except Exception:
        return ""


def _extract_target_text(
    pdf,
    target_page: int,
    target_bbox: tuple[float, float, float, float] | None,
) -> str:
    if target_bbox is None:
        return ""
    try:
        page = pdf[target_page - 1]
        text_page = page.get_textpage()
    except Exception:
        return ""
    left, top, right, bottom = target_bbox
    try:
        return text_page.get_text_bounded(
            left=left,
            bottom=bottom,
            right=right,
            top=top,
        ).strip()
    except Exception:
        return ""


def _dedupe_internal_links(links: list[PdfInternalLink]) -> list[PdfInternalLink]:
    deduped: list[PdfInternalLink] = []
    seen: set[tuple[int, tuple[int, int, int, int], int | None]] = set()
    for link in links:
        key = (
            link.source_page,
            tuple(int(round(v)) for v in link.source_bbox),
            link.target_page,
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(link)
    return deduped
