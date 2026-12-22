"""术语对齐相关 DTO（灌数段4）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from pydantic import BaseModel, ConfigDict, Field  # 引入 pydantic：模型配置、请求/响应模型、字段约束


class AlignmentItem(BaseModel):  # 定义类 AlignmentItem：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    id: int  # 处理id: int
    para_id: int = Field(alias="paraId")  # 设定 para_id: int：别名、字段约束
    page_no: int | None = Field(alias="pageNo", default=None) # 接口入参 page_no，由调用方按契约传入
    surface: str # 字段 surface，定义数据结构契约
    match_type: str = Field(alias="matchType")  # 设定 match_type: str：别名、字段约束
    target_term_id: int | None = Field(alias="targetTermId", default=None) # 接口入参 target_term_id，由调用方按契约传入
    target_canonical: str | None = Field(alias="targetCanonical", default=None) # 接口入参 target_canonical，由调用方按契约传入
    target_definition: str | None = Field(alias="targetDefinition", default=None) # 接口入参 target_definition，由调用方按契约传入
    target_label_en: str | None = Field(alias="targetLabelEn", default=None) # 接口入参 target_label_en，由调用方按契约传入
    confidence: float | None = None  # 设定 置信度：置信度
    needs_review: bool = Field(alias="needsReview", default=False) # 接口入参 needs_review，由调用方按契约传入
    decision: str # 字段 decision，定义数据结构契约


class AlignmentPage(BaseModel):  # 定义类 AlignmentPage：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    items: list[AlignmentItem]  # 处理数据条目
    total: int  # 处理总条数
    page: int  # 处理页码
    limit: int  # 处理分页上限


class AlignmentAnalyzeResult(BaseModel):  # 定义类 AlignmentAnalyzeResult：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    document_id: int = Field(alias="documentId")  # 设定 文档归属：文档标识、别名、字段约束
    version_id: int = Field(alias="versionId")  # 设定 版本归属：版本标识、别名、字段约束
    total: int  # 处理总条数
    inserted: int # 字段 inserted，定义数据结构契约
    distribution: dict[str, int] # 字段 distribution，定义数据结构契约
    term_dict_size: int = Field(alias="termDictSize") # 接口入参 term_dict_size，由调用方按契约传入
    idempotent: bool = False # 接口入参 idempotent，由调用方按契约传入
