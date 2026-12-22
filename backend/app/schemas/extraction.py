"""要素抽取相关 DTO。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractionJobRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    document_id: int = Field(alias="documentId")
    version_id: int = Field(alias="versionId")
    ontology_scope: dict[str, Any] | None = Field(default=None, alias="ontologyScope")


class ExtractionJobData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    document_id: int = Field(alias="documentId")
    version_id: int = Field(alias="versionId")
    status: str
    channel_used: str | None = Field(alias="channelUsed", default=None)
    degraded_from: list[str] = Field(alias="degradedFrom", default_factory=list)
    progress: dict[str, Any] = Field(default_factory=dict)
    error: dict[str, Any] | None = None
    ontology_scope: dict[str, Any] | None = Field(default=None, alias="ontologyScope")


class ResultItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    para_id: int | None = Field(alias="paraId", default=None)
    page_no: int | None = Field(alias="pageNo", default=None)
    source_channel: str = Field(alias="sourceChannel")
    provider: str | None = None
    confidence: float | None = None
    conforms: bool
    violations: list[dict] = Field(default_factory=list)
    review_status: str = Field(alias="reviewStatus")
    payload: dict = Field(alias="payload", default_factory=dict)
    evidence: dict | None = None


class ResultPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    items: list[ResultItem]
    total: int
    page: int
    limit: int
    conforms_count: int = Field(alias="conformsCount", default=0)
