"""文档入库相关 DTO（灌数段 1-3）。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ImportResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    document_id: int = Field(alias="documentId")
    version_id: int = Field(alias="versionId")
    idempotent: bool = False
    title: str
    file_hash: str = Field(alias="fileHash")
    page_count: int | None = Field(alias="pageCount", default=None)


class DocumentData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    title: str
    doc_no: str | None = Field(alias="docNo", default=None)
    classification: int
    classification_label: str = Field(alias="classificationLabel", default="")
    fmt: str
    page_count: int | None = Field(alias="pageCount", default=None)
    version_id: int | None = Field(alias="versionId", default=None)
    translation_count: int = Field(alias="translationCount", default=0)
    created_at: str = Field(alias="createdAt")


class DocumentPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    items: list[DocumentData]
    total: int
    page: int
    limit: int


class ParseResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    version_id: int = Field(alias="versionId")
    paragraph_count: int = Field(alias="paragraphCount")
    structure_node_count: int = Field(alias="structureNodeCount")
    pages_covered: int = Field(alias="pagesCovered")
    warnings: list[str] = Field(default_factory=list)


class ProfileData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    version_id: int = Field(alias="versionId")
    doc_no: str | None = Field(alias="docNo", default=None)
    revision_no: str | None = Field(alias="revisionNo", default=None)
    issuing_org: str | None = Field(alias="issuingOrg", default=None)
    effective_from: str | None = Field(alias="effectiveFrom", default=None)
    effective_to: str | None = Field(alias="effectiveTo", default=None)
    domain_tags: list[str] = Field(alias="domainTags", default_factory=list)
    business_types: list[str] = Field(alias="businessTypes", default_factory=list)
    level_tags: list[str] = Field(alias="levelTags", default_factory=list)
    classification: int
    profile_status: str = Field(alias="profileStatus")
    meta: dict[str, Any] = Field(default_factory=dict)


class ProfileUpsert(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    doc_no: str | None = Field(alias="docNo", default=None)
    revision_no: str | None = Field(alias="revisionNo", default=None)
    issuing_org: str | None = Field(alias="issuingOrg", default=None)
    effective_from: str | None = Field(alias="effectiveFrom", default=None)
    effective_to: str | None = Field(alias="effectiveTo", default=None)
    domain_tags: list[str] = Field(alias="domainTags", default_factory=list)
    business_types: list[str] = Field(alias="businessTypes", default_factory=list)
    level_tags: list[str] = Field(alias="levelTags", default_factory=list)
    classification: int = Field(ge=0, le=3)
    confirm: bool = False  # True 则置 confirmed
