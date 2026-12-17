"""M6 查询裁剪与影响分析 DTO（对外 camelCase）。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Camel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class SubsetFilter(_Camel):
    viewCodes: list[str] = Field(default_factory=list)
    nodeIds: list[int] = Field(default_factory=list)
    taskCodes: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    # 算法六步完整输入（OpenAPI 之外的可选增强项）
    domainTags: list[str] = Field(default_factory=list)
    businessTypes: list[str] = Field(default_factory=list)
    levelTags: list[str] = Field(default_factory=list)
    knowledgeStatus: str | None = None
    evidenceStrength: str | None = None
    timeRange: dict | None = None
    spaceTokens: list[str] = Field(default_factory=list)
    documentSources: list[int] = Field(default_factory=list)
    includeOntologyClosure: bool = True
    maxClearance: int = Field(default=3, ge=0, le=3)


class SubsetCreate(SubsetFilter):
    name: str = "未命名裁剪包"
    publish: bool = False


class SubsetPreview(_Camel):
    instanceCount: int = 0
    viewCount: int = 0
    termCount: int = 0
    evidenceCount: int = 0
    warnings: list[str] = Field(default_factory=list)


class SubsetData(_Camel):
    id: int
    name: str
    status: str
    classification: int
    completeness: int
    createdAt: str | None = None


class ImpactRequest(_Camel):
    targetType: str = Field(alias="targetType")
    targetId: int = Field(alias="targetId")
    depth: int = Field(default=1, ge=1, le=5)
