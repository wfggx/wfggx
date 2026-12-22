"""复核与生命周期相关 DTO。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from pydantic import BaseModel, ConfigDict, Field  # 引入 pydantic：模型配置、请求/响应模型、字段约束


class ReviewQueueItem(BaseModel):  # 定义类 ReviewQueueItem：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    id: int  # 处理id: int
    targetType: str = Field(alias="targetType")  # 设定 targetType: str：别名、字段约束
    targetId: int = Field(alias="targetId")  # 设定 targetId: int：别名、字段约束
    priority: int # 字段 priority，定义数据结构契约
    status: str  # 处理状态
    classification: int  # 处理密级
    createdAt: str | None = Field(alias="createdAt", default=None) # 接口入参 createdAt，由调用方按契约传入
    # 候选摘要（业务人员据此决策，无需点开原始记录）
    label: str | None = Field(default=None, alias="label")
    evidenceQuote: str | None = Field(default=None, alias="evidenceQuote") # 接口入参 evidenceQuote，由调用方按契约传入
    pageNo: int | None = Field(default=None, alias="pageNo") # 接口入参 pageNo，由调用方按契约传入
    confidence: float | None = Field(default=None, alias="confidence")  # 设定 置信度：置信度、别名、字段约束
    conforms: bool | None = Field(default=None, alias="conforms")  # 设定 七要素合规校验：七要素合规校验、别名、字段约束
    evidenceCount: int = Field(default=0, alias="evidenceCount") # 接口入参 evidenceCount，由调用方按契约传入
    taskCode: str | None = Field(default=None, alias="taskCode") # 接口入参 taskCode，由调用方按契约传入
    domainCoverage: float | None = Field(default=None, alias="domainCoverage") # 接口入参 domainCoverage，由调用方按契约传入
    missingRoles: list[str] = Field(default_factory=list, alias="missingRoles") # 接口入参 missingRoles，由调用方按契约传入


class ReviewQueuePage(BaseModel):  # 定义类 ReviewQueuePage：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    items: list[ReviewQueueItem]  # 处理数据条目
    total: int  # 处理总条数
    page: int  # 处理页码
    limit: int  # 处理分页上限


class ConflictItem(BaseModel):  # 定义类 ConflictItem：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    id: int  # 处理id: int
    conflictType: str = Field(alias="conflictType") # 接口入参 conflictType，由调用方按契约传入
    subject: str # 字段 subject，定义数据结构契约
    status: str  # 处理状态
    difference: str | None = None # 接口入参 difference，由调用方按契约传入
    suggestion: str | None = None # 接口入参 suggestion，由调用方按契约传入
    classification: int  # 处理密级


class ConflictPage(BaseModel):  # 定义类 ConflictPage：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    items: list[ConflictItem]  # 处理数据条目
    total: int  # 处理总条数
    page: int  # 处理页码
    limit: int  # 处理分页上限


class LifecycleUpsert(BaseModel):  # 定义类 LifecycleUpsert：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    targetType: str = Field(alias="targetType")  # 设定 targetType: str：别名、字段约束
    targetId: int = Field(alias="targetId")  # 设定 targetId: int：别名、字段约束
    knowledgeStatus: str = Field(alias="knowledgeStatus") # 接口入参 knowledgeStatus，由调用方按契约传入
    relationType: str | None = Field(alias="relationType", default=None) # 接口入参 relationType，由调用方按契约传入
    relatedId: int | None = Field(alias="relatedId", default=None) # 接口入参 relatedId，由调用方按契约传入
    effectiveFrom: str | None = Field(alias="effectiveFrom", default=None) # 接口入参 effectiveFrom，由调用方按契约传入
    effectiveTo: str | None = Field(alias="effectiveTo", default=None) # 接口入参 effectiveTo，由调用方按契约传入


class LifecycleData(BaseModel):  # 定义类 LifecycleData：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    targetType: str = Field(alias="targetType")  # 设定 targetType: str：别名、字段约束
    targetId: int = Field(alias="targetId")  # 设定 targetId: int：别名、字段约束
    knowledgeStatus: str = Field(alias="knowledgeStatus") # 接口入参 knowledgeStatus，由调用方按契约传入
    relationType: str | None = Field(alias="relationType", default=None) # 接口入参 relationType，由调用方按契约传入
    relatedId: int | None = Field(alias="relatedId", default=None) # 接口入参 relatedId，由调用方按契约传入
    effectiveFrom: str | None = Field(alias="effectiveFrom", default=None) # 接口入参 effectiveFrom，由调用方按契约传入
    effectiveTo: str | None = Field(alias="effectiveTo", default=None) # 接口入参 effectiveTo，由调用方按契约传入
    publishedAt: str | None = Field(alias="publishedAt", default=None) # 接口入参 publishedAt，由调用方按契约传入
    metaJson: str = Field(alias="metaJson", default="{}")  # 设定 metaJson: str：别名、字段约束
