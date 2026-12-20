"""M9 能力扩展 DTO：译文 / 术语进本体 / 术语抽取 / 语义网。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AttributesPatch(BaseModel):
    """文档管理属性补丁（document 表自身元数据）。"""
    model_config = ConfigDict(populate_by_name=True)

    title: str | None = None
    doc_no: str | None = Field(alias="docNo", default=None)
    revision_no: str | None = Field(alias="revisionNo", default=None)
    issuing_org: str | None = Field(alias="issuingOrg", default=None)
    effective_from: str | None = Field(alias="effectiveFrom", default=None)
    effective_to: str | None = Field(alias="effectiveTo", default=None)
    language: str | None = None
    classification: int | None = None
    domain_tags: list[str] | None = Field(alias="domainTags", default=None)
    business_types: list[str] | None = Field(alias="businessTypes", default=None)
    level_tags: list[str] | None = Field(alias="levelTags", default=None)


class TranslationGenerate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    version_id: int | None = Field(alias="versionId", default=None)
    target_lang: str = Field(alias="targetLang", default="zh")
    method: str = "auto"  # auto(三级降级链) | rule(强制离线规则)
    limit: int = 500


class TranslationUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    translated_text: str = Field(alias="translatedText")
    status: str | None = None  # draft | approved


class ToTermsBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    result_ids: list[int] | None = Field(alias="resultIds", default=None)
    all: bool = False


class TermCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    canonical: str
    language: str = "en"
    definition: str | None = None
    domain: str | None = None
    classification: int = 0
    alts: list[str] = Field(default_factory=list)


class TermUpdate(BaseModel):
    """人工编辑术语候选：中文主名称 + 英文详情。"""
    model_config = ConfigDict(populate_by_name=True)

    canonical: str | None = None
    label_en: str | None = Field(alias="labelEn", default=None)
    definition: str | None = None
    domain: str | None = None


class ViewEditsBody(BaseModel):
    nodes: list[dict] = []
    edges: list[dict] = []


class NodeBindingBody(BaseModel):
    """把视图节点绑定到知识库对象（instance/ontology/term）。"""
    nodeId: str
    objectType: str
    objectId: int


class BatchOntologyBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    term_ids: list[int] | None = Field(alias="termIds", default=None)
    all: bool = False


class TermExtractionCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    document_id: int = Field(alias="documentId")
    version_id: int = Field(alias="versionId")
    terms: list[str] = Field(default_factory=list)  # 空 = 用术语库全量


class ToInstancesBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    result_ids: list[int] | None = Field(alias="resultIds", default=None)
    all: bool = False
    classification: int | None = None


class GraphQuery(BaseModel):
    """语义网裁剪条件（也可走 GET query 参数）。"""
    model_config = ConfigDict(populate_by_name=True)

    domain: str | None = None
    view_code: str | None = Field(alias="viewCode", default=None)
    layer: str | None = None
    keyword: str | None = None
    max_nodes: int = 400
