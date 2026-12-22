"""要素抽取相关 DTO。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from typing import Any  # 引入 typing：提供本模块所需的基础能力

from pydantic import BaseModel, ConfigDict, Field  # 引入 pydantic：模型配置、请求/响应模型、字段约束


class ExtractionJobRequest(BaseModel):  # 定义类 ExtractionJobRequest：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    document_id: int = Field(alias="documentId")  # 设定 文档归属：文档标识、别名、字段约束
    version_id: int = Field(alias="versionId")  # 设定 版本归属：版本标识、别名、字段约束
    ontology_scope: dict[str, Any] | None = Field(default=None, alias="ontologyScope") # 接口入参 ontology_scope，由调用方按契约传入


class ExtractionJobData(BaseModel):  # 定义类 ExtractionJobData：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    id: int  # 处理id: int
    document_id: int = Field(alias="documentId")  # 设定 文档归属：文档标识、别名、字段约束
    version_id: int = Field(alias="versionId")  # 设定 版本归属：版本标识、别名、字段约束
    status: str  # 处理状态
    channel_used: str | None = Field(alias="channelUsed", default=None) # 接口入参 channel_used，由调用方按契约传入
    degraded_from: list[str] = Field(alias="degradedFrom", default_factory=list) # 接口入参 degraded_from，由调用方按契约传入
    progress: dict[str, Any] = Field(default_factory=dict) # 接口入参 progress，由调用方按契约传入
    error: dict[str, Any] | None = None # 接口入参 error，由调用方按契约传入
    ontology_scope: dict[str, Any] | None = Field(default=None, alias="ontologyScope") # 接口入参 ontology_scope，由调用方按契约传入


class ResultItem(BaseModel):  # 定义类 ResultItem：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    id: int  # 处理id: int
    para_id: int | None = Field(alias="paraId", default=None) # 接口入参 para_id，由调用方按契约传入
    page_no: int | None = Field(alias="pageNo", default=None) # 接口入参 page_no，由调用方按契约传入
    source_channel: str = Field(alias="sourceChannel")  # 设定 抽取通道：别名、字段约束
    provider: str | None = None # 接口入参 provider，由调用方按契约传入
    confidence: float | None = None  # 设定 置信度：置信度
    conforms: bool  # 处理七要素合规校验
    violations: list[dict] = Field(default_factory=list)  # 设定 校核违规项：字段约束
    review_status: str = Field(alias="reviewStatus")  # 设定 复核状态：复核状态、别名、字段约束
    payload: dict = Field(alias="payload", default_factory=dict)  # 设定 结构化载荷：结构化载荷、别名、字段约束
    evidence: dict | None = None  # 设定 证据锚点：证据锚点


class ResultPage(BaseModel):  # 定义类 ResultPage：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    items: list[ResultItem]  # 处理数据条目
    total: int  # 处理总条数
    page: int  # 处理页码
    limit: int  # 处理分页上限
    conforms_count: int = Field(alias="conformsCount", default=0) # 接口入参 conforms_count，由调用方按契约传入
