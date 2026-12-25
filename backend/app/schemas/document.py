"""文档入库相关 DTO（灌数段 1-3）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from typing import Any  # 引入 typing：提供本模块所需的基础能力

from pydantic import BaseModel, ConfigDict, Field  # 引入 pydantic：模型配置、请求/响应模型、字段约束


class ImportResult(BaseModel):  # 定义类 ImportResult：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    document_id: int = Field(alias="documentId")  # 设定 文档归属：文档标识、别名、字段约束
    version_id: int = Field(alias="versionId")  # 设定 版本归属：版本标识、别名、字段约束
    idempotent: bool = False # 接口入参 idempotent，由调用方按契约传入
    title: str  # 处理标题
    file_hash: str = Field(alias="fileHash")  # 设定 file_hash: str：别名、字段约束
    page_count: int | None = Field(alias="pageCount", default=None) # 接口入参 page_count，由调用方按契约传入
    profile: dict[str, Any] | None = Field(default=None)  # 上传即抽画像的摘要与证据锚点
    pipeline: dict[str, Any] | None = Field(default=None)  # 上传即全链路自动加工的统计摘要


class DocumentData(BaseModel):  # 定义类 DocumentData：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    id: int  # 处理id: int
    title: str  # 处理标题
    doc_no: str | None = Field(alias="docNo", default=None) # 接口入参 doc_no，由调用方按契约传入
    classification: int  # 处理密级
    classification_label: str = Field(alias="classificationLabel", default="") # 接口入参 classification_label，由调用方按契约传入
    fmt: str # 字段 fmt，定义数据结构契约
    page_count: int | None = Field(alias="pageCount", default=None) # 接口入参 page_count，由调用方按契约传入
    version_id: int | None = Field(alias="versionId", default=None)  # 设定 版本归属：版本标识、别名、字段约束
    profile_status: str | None = Field(alias="profileStatus", default=None)  # 最新版本的画像状态
    translation_count: int = Field(alias="translationCount", default=0) # 接口入参 translation_count，由调用方按契约传入
    created_at: str = Field(alias="createdAt")  # 设定 创建时间：别名、字段约束


class DocumentPage(BaseModel):  # 定义类 DocumentPage：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    items: list[DocumentData]  # 处理数据条目
    total: int  # 处理总条数
    page: int  # 处理页码
    limit: int  # 处理分页上限


class ParseResult(BaseModel):  # 定义类 ParseResult：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    version_id: int = Field(alias="versionId")  # 设定 版本归属：版本标识、别名、字段约束
    paragraph_count: int = Field(alias="paragraphCount") # 接口入参 paragraph_count，由调用方按契约传入
    structure_node_count: int = Field(alias="structureNodeCount") # 接口入参 structure_node_count，由调用方按契约传入
    pages_covered: int = Field(alias="pagesCovered") # 接口入参 pages_covered，由调用方按契约传入
    warnings: list[str] = Field(default_factory=list) # 接口入参 warnings，由调用方按契约传入


class ProfileData(BaseModel):  # 定义类 ProfileData：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    version_id: int = Field(alias="versionId")  # 设定 版本归属：版本标识、别名、字段约束
    doc_no: str | None = Field(alias="docNo", default=None) # 接口入参 doc_no，由调用方按契约传入
    revision_no: str | None = Field(alias="revisionNo", default=None)  # 设定 版本号：别名、字段约束
    issuing_org: str | None = Field(alias="issuingOrg", default=None) # 接口入参 issuing_org，由调用方按契约传入
    effective_from: str | None = Field(alias="effectiveFrom", default=None) # 接口入参 effective_from，由调用方按契约传入
    effective_to: str | None = Field(alias="effectiveTo", default=None) # 接口入参 effective_to，由调用方按契约传入
    domain_tags: list[str] = Field(alias="domainTags", default_factory=list) # 接口入参 domain_tags，由调用方按契约传入
    business_types: list[str] = Field(alias="businessTypes", default_factory=list) # 接口入参 business_types，由调用方按契约传入
    level_tags: list[str] = Field(alias="levelTags", default_factory=list) # 接口入参 level_tags，由调用方按契约传入
    classification: int  # 处理密级
    profile_status: str = Field(alias="profileStatus") # 接口入参 profile_status，由调用方按契约传入
    meta: dict[str, Any] = Field(default_factory=dict) # 接口入参 meta，由调用方按契约传入


class ProfileUpsert(BaseModel):  # 定义类 ProfileUpsert：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    doc_no: str | None = Field(alias="docNo", default=None) # 接口入参 doc_no，由调用方按契约传入
    revision_no: str | None = Field(alias="revisionNo", default=None)  # 设定 版本号：别名、字段约束
    issuing_org: str | None = Field(alias="issuingOrg", default=None) # 接口入参 issuing_org，由调用方按契约传入
    effective_from: str | None = Field(alias="effectiveFrom", default=None) # 接口入参 effective_from，由调用方按契约传入
    effective_to: str | None = Field(alias="effectiveTo", default=None) # 接口入参 effective_to，由调用方按契约传入
    domain_tags: list[str] = Field(alias="domainTags", default_factory=list) # 接口入参 domain_tags，由调用方按契约传入
    business_types: list[str] = Field(alias="businessTypes", default_factory=list) # 接口入参 business_types，由调用方按契约传入
    level_tags: list[str] = Field(alias="levelTags", default_factory=list) # 接口入参 level_tags，由调用方按契约传入
    classification: int = Field(ge=0, le=3)  # 设定 密级：字段约束
    confirm: bool = False  # True 则置 confirmed
