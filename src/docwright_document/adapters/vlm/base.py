from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

from docwright_document.ir.models import JsonScalar
from docwright_document.adapters.vlm.models import VlmPageAnalysis


class PageAnalysisRequest(BaseModel):
    document_id: str
    page_no: int
    image_path: str
    text_layer: str | None = None
    goal: str | None = None
    metadata: dict[str, JsonScalar] = Field(default_factory=dict)


class DocumentAnalyzer(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def analyze_page(self, request: PageAnalysisRequest) -> VlmPageAnalysis: ...
