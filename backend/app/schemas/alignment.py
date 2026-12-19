"""术语对齐相关 DTO（灌数段4）。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class AlignmentItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    para_id: int = Field(alias="paraId")
    page_no: int | None = Field(alias="pageNo", default=None)
    surface: str
    match_type: str = Field(alias="matchType")
    target_term_id: int | None = Field(alias="targetTermId", default=None)
    target_canonical: str | None = Field(alias="targetCanonical", default=None)
    target_definition: str | None = Field(alias="targetDefinition", default=None)
    target_label_en: str | None = Field(alias="targetLabelEn", default=None)
    confidence: float | None = None
    needs_review: bool = Field(alias="needsReview", default=False)
    decision: str


class AlignmentPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    items: list[AlignmentItem]
    total: int
    page: int
    limit: int


class AlignmentAnalyzeResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    document_id: int = Field(alias="documentId")
    version_id: int = Field(alias="versionId")
    total: int
    inserted: int
    distribution: dict[str, int]
    term_dict_size: int = Field(alias="termDictSize")
    idempotent: bool = False
