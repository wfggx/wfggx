"""M9 能力扩展 DTO：译文 / 术语进本体 / 术语抽取 / 语义网。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from typing import Any  # 引入 typing：提供本模块所需的基础能力

from pydantic import BaseModel, ConfigDict, Field  # 引入 pydantic：模型配置、请求/响应模型、字段约束


class AttributesPatch(BaseModel):  # 定义类 AttributesPatch：请求/响应模型
    """文档管理属性补丁（document 表自身元数据）。"""
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    title: str | None = None  # 设定 标题：标题
    doc_no: str | None = Field(alias="docNo", default=None) # 接口入参 doc_no，由调用方按契约传入
    revision_no: str | None = Field(alias="revisionNo", default=None)  # 设定 版本号：别名、字段约束
    issuing_org: str | None = Field(alias="issuingOrg", default=None) # 接口入参 issuing_org，由调用方按契约传入
    effective_from: str | None = Field(alias="effectiveFrom", default=None) # 接口入参 effective_from，由调用方按契约传入
    effective_to: str | None = Field(alias="effectiveTo", default=None) # 接口入参 effective_to，由调用方按契约传入
    language: str | None = None # 接口入参 language，由调用方按契约传入
    classification: int | None = None  # 设定 密级：密级
    domain_tags: list[str] | None = Field(alias="domainTags", default=None) # 接口入参 domain_tags，由调用方按契约传入
    business_types: list[str] | None = Field(alias="businessTypes", default=None) # 接口入参 business_types，由调用方按契约传入
    level_tags: list[str] | None = Field(alias="levelTags", default=None) # 接口入参 level_tags，由调用方按契约传入


class TranslationGenerate(BaseModel):  # 定义类 TranslationGenerate：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    version_id: int | None = Field(alias="versionId", default=None)  # 设定 版本归属：版本标识、别名、字段约束
    target_lang: str = Field(alias="targetLang", default="zh") # 接口入参 target_lang，由调用方按契约传入
    method: str = "auto"  # auto(三级降级链) | rule(强制离线规则)
    limit: int = 500  # 设定 分页上限：分页上限


class TranslationUpdate(BaseModel):  # 定义类 TranslationUpdate：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    translated_text: str = Field(alias="translatedText") # 接口入参 translated_text，由调用方按契约传入
    status: str | None = None  # draft | approved


class ToTermsBody(BaseModel):  # 定义类 ToTermsBody：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    result_ids: list[int] | None = Field(alias="resultIds", default=None) # 接口入参 result_ids，由调用方按契约传入
    all: bool = False # 接口入参 all，由调用方按契约传入


class TermCreate(BaseModel):  # 定义类 TermCreate：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    canonical: str # 字段 canonical，定义数据结构契约
    language: str = "en" # 接口入参 language，由调用方按契约传入
    definition: str | None = None  # 设定 权威定义：权威定义
    domain: str | None = None  # 设定 领域来源：领域来源
    classification: int = 0  # 设定 密级：密级
    alts: list[str] = Field(default_factory=list)  # 设定 alts: list[str]：字段约束


class TermUpdate(BaseModel):  # 定义类 TermUpdate：请求/响应模型
    """人工编辑术语候选：中文主名称 + 英文详情。"""
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    canonical: str | None = None # 接口入参 canonical，由调用方按契约传入
    label_en: str | None = Field(alias="labelEn", default=None)  # 设定 英文标签：英文标签、别名、字段约束
    definition: str | None = None  # 设定 权威定义：权威定义
    domain: str | None = None  # 设定 领域来源：领域来源


class ViewEditsBody(BaseModel):  # 定义类 ViewEditsBody：请求/响应模型
    nodes: list[dict] = [] # 接口入参 nodes，由调用方按契约传入
    edges: list[dict] = [] # 接口入参 edges，由调用方按契约传入


class NodeBindingBody(BaseModel):  # 定义类 NodeBindingBody：请求/响应模型
    """把视图节点绑定到知识库对象（instance/ontology/term）。"""
    nodeId: str # 字段 nodeId，定义数据结构契约
    objectType: str # 字段 objectType，定义数据结构契约
    objectId: int # 字段 objectId，定义数据结构契约


class BatchOntologyBody(BaseModel):  # 定义类 BatchOntologyBody：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    term_ids: list[int] | None = Field(alias="termIds", default=None) # 接口入参 term_ids，由调用方按契约传入
    all: bool = False # 接口入参 all，由调用方按契约传入


class TermExtractionCreate(BaseModel):  # 定义类 TermExtractionCreate：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    document_id: int = Field(alias="documentId")  # 设定 文档归属：文档标识、别名、字段约束
    version_id: int = Field(alias="versionId")  # 设定 版本归属：版本标识、别名、字段约束
    terms: list[str] = Field(default_factory=list)  # 空 = 用术语库全量


class ToInstancesBody(BaseModel):  # 定义类 ToInstancesBody：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    result_ids: list[int] | None = Field(alias="resultIds", default=None) # 接口入参 result_ids，由调用方按契约传入
    all: bool = False # 接口入参 all，由调用方按契约传入
    classification: int | None = None  # 设定 密级：密级


class GraphQuery(BaseModel):  # 定义类 GraphQuery：请求/响应模型
    """语义网裁剪条件（也可走 GET query 参数）。"""
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置

    domain: str | None = None  # 设定 领域来源：领域来源
    view_code: str | None = Field(alias="viewCode", default=None)  # 设定 DoDAF 视图码：别名、字段约束
    layer: str | None = None  # 设定 本体层级：本体层级
    keyword: str | None = None # 接口入参 keyword，由调用方按契约传入
    max_nodes: int = 400 # 接口入参 max_nodes，由调用方按契约传入
