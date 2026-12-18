"""复核与生命周期相关 DTO。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ReviewQueueItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    targetType: str = Field(alias="targetType")
    targetId: int = Field(alias="targetId")
    priority: int
    status: str
    classification: int
    createdAt: str | None = Field(alias="createdAt", default=None)
    # 候选摘要（业务人员据此决策，无需点开原始记录）
    label: str | None = Field(default=None, alias="label")
    evidenceQuote: str | None = Field(default=None, alias="evidenceQuote")
    pageNo: int | None = Field(default=None, alias="pageNo")
    confidence: float | None = Field(default=None, alias="confidence")
    conforms: bool | None = Field(default=None, alias="conforms")
    evidenceCount: int = Field(default=0, alias="evidenceCount")
    taskCode: str | None = Field(default=None, alias="taskCode")
    domainCoverage: float | None = Field(default=None, alias="domainCoverage")
    missingRoles: list[str] = Field(default_factory=list, alias="missingRoles")


class ReviewQueuePage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    items: list[ReviewQueueItem]
    total: int
    page: int
    limit: int


class ConflictItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    conflictType: str = Field(alias="conflictType")
    subject: str
    status: str
    difference: str | None = None
    suggestion: str | None = None
    classification: int


class ConflictPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    items: list[ConflictItem]
    total: int
    page: int
    limit: int


class LifecycleUpsert(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    targetType: str = Field(alias="targetType")
    targetId: int = Field(alias="targetId")
    knowledgeStatus: str = Field(alias="knowledgeStatus")
    relationType: str | None = Field(alias="relationType", default=None)
    relatedId: int | None = Field(alias="relatedId", default=None)
    effectiveFrom: str | None = Field(alias="effectiveFrom", default=None)
    effectiveTo: str | None = Field(alias="effectiveTo", default=None)


class LifecycleData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    targetType: str = Field(alias="targetType")
    targetId: int = Field(alias="targetId")
    knowledgeStatus: str = Field(alias="knowledgeStatus")
    relationType: str | None = Field(alias="relationType", default=None)
    relatedId: int | None = Field(alias="relatedId", default=None)
    effectiveFrom: str | None = Field(alias="effectiveFrom", default=None)
    effectiveTo: str | None = Field(alias="effectiveTo", default=None)
    publishedAt: str | None = Field(alias="publishedAt", default=None)
    metaJson: str = Field(alias="metaJson", default="{}")
