"""M6 查询裁剪与影响分析 DTO（对外 camelCase）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from pydantic import BaseModel, ConfigDict, Field  # 引入 pydantic：模型配置、请求/响应模型、字段约束


class _Camel(BaseModel):  # 定义类 _Camel：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置


class SubsetFilter(_Camel):  # 定义类 SubsetFilter：承载领域数据结构与行为
    viewCodes: list[str] = Field(default_factory=list) # 接口入参 viewCodes，由调用方按契约传入
    nodeIds: list[int] = Field(default_factory=list) # 接口入参 nodeIds，由调用方按契约传入
    taskCodes: list[str] = Field(default_factory=list) # 接口入参 taskCodes，由调用方按契约传入
    domains: list[str] = Field(default_factory=list)  # 设定 领域来源集合：字段约束
    # 算法六步完整输入（OpenAPI 之外的可选增强项）
    domainTags: list[str] = Field(default_factory=list)
    businessTypes: list[str] = Field(default_factory=list) # 接口入参 businessTypes，由调用方按契约传入
    levelTags: list[str] = Field(default_factory=list) # 接口入参 levelTags，由调用方按契约传入
    knowledgeStatus: str | None = None # 接口入参 knowledgeStatus，由调用方按契约传入
    evidenceStrength: str | None = None # 接口入参 evidenceStrength，由调用方按契约传入
    timeRange: dict | None = None # 接口入参 timeRange，由调用方按契约传入
    spaceTokens: list[str] = Field(default_factory=list) # 接口入参 spaceTokens，由调用方按契约传入
    documentSources: list[int] = Field(default_factory=list) # 接口入参 documentSources，由调用方按契约传入
    includeOntologyClosure: bool = True # 接口入参 includeOntologyClosure，由调用方按契约传入
    maxClearance: int = Field(default=3, ge=0, le=3) # 接口入参 maxClearance，由调用方按契约传入


class SubsetCreate(SubsetFilter):  # 定义类 SubsetCreate：承载领域数据结构与行为
    name: str = "未命名裁剪包"  # 设定 名称：名称
    publish: bool = False # 接口入参 publish，由调用方按契约传入


class SubsetPreview(_Camel):  # 定义类 SubsetPreview：承载领域数据结构与行为
    instanceCount: int = 0 # 接口入参 instanceCount，由调用方按契约传入
    viewCount: int = 0 # 接口入参 viewCount，由调用方按契约传入
    termCount: int = 0 # 接口入参 termCount，由调用方按契约传入
    evidenceCount: int = 0 # 接口入参 evidenceCount，由调用方按契约传入
    warnings: list[str] = Field(default_factory=list) # 接口入参 warnings，由调用方按契约传入


class SubsetData(_Camel):  # 定义类 SubsetData：承载领域数据结构与行为
    id: int  # 处理id: int
    name: str  # 处理名称
    status: str  # 处理状态
    classification: int  # 处理密级
    completeness: int # 字段 completeness，定义数据结构契约
    createdAt: str | None = None # 接口入参 createdAt，由调用方按契约传入


class ImpactRequest(_Camel):  # 定义类 ImpactRequest：承载领域数据结构与行为
    targetType: str = Field(alias="targetType")  # 设定 targetType: str：别名、字段约束
    targetId: int = Field(alias="targetId")  # 设定 targetId: int：别名、字段约束
    depth: int = Field(default=1, ge=1, le=5)  # 设定 depth: int：字段约束
