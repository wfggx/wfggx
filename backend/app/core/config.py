"""集中配置与启动校验（Phase 2：环境变量注入 + 快速失败）。

纪律：
- 全部配置来自环境变量 / .env，禁止硬编码密钥。
- 生产环境（ENV=production）若使用默认安全密钥则启动即失败。
- 密钥类字段绝不出现在 repr/日志中。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import os  # 引入 os：提供本模块所需的基础能力
from functools import lru_cache  # 引入 functools：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from pydantic import Field, field_validator, model_validator  # 引入 pydantic：字段约束
from pydantic_settings import BaseSettings, SettingsConfigDict  # 引入 pydantic_settings：提供本模块所需的基础能力

# 项目根：backend/app/core/config.py -> backend/ 的上一级
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_PROJECT_ROOT = _BACKEND_DIR.parent # 定义模块级常量 _PROJECT_ROOT，约束处理边界


class Settings(BaseSettings):  # 定义类 Settings：承载领域数据结构与行为
    """应用配置。所有字段可由环境变量覆盖。"""

    model_config = SettingsConfigDict( # 调用 SettingsConfigDict：执行对应业务步骤
        env_file=str(_PROJECT_ROOT / ".env"), # 调用 str：转换为字符串
        env_file_encoding="utf-8", # 传入或设定 对应字段：按业务契约赋值
        case_sensitive=False, # 设定 case_sensitive：保存当前步骤处理结果
        extra="ignore", # 设定 extra：保存当前步骤处理结果
    )

    # ---- 运行 ----
    env: str = Field(default="development", description="development|production")
    app_name: str = "条令知识工程平台" # 接口入参 app_name，由调用方按契约传入
    api_prefix: str = "/api/v1"  # 设定 api_prefix: str：后端接口客户端
    debug: bool = False # 接口入参 debug，由调用方按契约传入

    # ---- 数据库 ----
    db_path: str = Field(default=str(_BACKEND_DIR / "data" / "kg.db"))
    db_echo: bool = False # 接口入参 db_echo，由调用方按契约传入

    # ---- 认证安全 ----
    jwt_secret: str = Field(default="CHANGE_ME_DEV_ONLY_SECRET", description="JWT 签名密钥")
    jwt_algorithm: str = "HS256" # 接口入参 jwt_algorithm，由调用方按契约传入
    access_token_ttl_minutes: int = Field(default=30, gt=0) # 接口入参 access_token_ttl_minutes，由调用方按契约传入
    refresh_token_ttl_days: int = Field(default=7, gt=0) # 接口入参 refresh_token_ttl_days，由调用方按契约传入
    password_hash_iterations: int = Field(default=200_000, gt=0) # 接口入参 password_hash_iterations，由调用方按契约传入

    # ---- 密级 ----
    # 四级：公开(0)/内部(1)/秘密(2)/机密(3)
    max_clearance_level: int = Field(default=3, ge=0, le=3)
    confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0) # 接口入参 confidence_threshold，由调用方按契约传入

    # ---- AI 三级降级 ----
    llm_mode: str = Field(default="rule", description="rule|ollama|cloud")
    llm_base_url: str = "" # 接口入参 llm_base_url，由调用方按契约传入
    llm_api_key: str = "" # 接口入参 llm_api_key，由调用方按契约传入
    llm_model: str = "" # 接口入参 llm_model，由调用方按契约传入
    ollama_base_url: str = "http://127.0.0.1:11434/v1" # 接口入参 ollama_base_url，默认指向 OpenAI 兼容端点
    ollama_model: str = "qwen2.5:1.5b" # 接口入参 ollama_model，由调用方按契约传入
    circuit_failure_threshold: int = 3 # 接口入参 circuit_failure_threshold，由调用方按契约传入
    circuit_cooldown_seconds: int = 600 # 接口入参 circuit_cooldown_seconds，由调用方按契约传入
    extraction_concurrency: int = 2 # 接口入参 extraction_concurrency，由调用方按契约传入

    # ---- 数据目录 ----
    data_dir: str = Field(default=str(_BACKEND_DIR / "data"))
    upload_dir: str = Field(default=str(_BACKEND_DIR / "data" / "uploads"))  # 设定 upload_dir: str：字段约束

    # ---- 审计 ----
    audit_retention_days: int = 180

    @field_validator("env") # 调用 field_validator：执行对应业务步骤
    @classmethod # 按业务契约完成当前步骤处理
    def _check_env(cls, v: str) -> str: # 调用 _check_env：执行对应业务步骤
        if v not in {"development", "testing", "production"}:  # 条件判定：v not in {"development", "testing", "producti，命中后进入对应处理分支
            raise ValueError("env 必须是 development|testing|production")  # 抛出异常：ValueError("env 必须是 development|testing|production，中止当前流程并向上层传播
        return v # 返回当前计算或渲染结果

    @field_validator("llm_mode") # 调用 field_validator：执行对应业务步骤
    @classmethod # 按业务契约完成当前步骤处理
    def _check_llm_mode(cls, v: str) -> str: # 调用 _check_llm_mode：执行对应业务步骤
        if v not in {"rule", "ollama", "cloud"}:  # 条件判定：规则通道，命中后进入对应处理分支
            raise ValueError("llm_mode 必须是 rule|ollama|cloud")  # 抛出异常：规则通道，中止当前流程并向上层传播
        return v # 返回当前计算或渲染结果

    @model_validator(mode="after") # 调用 model_validator：执行对应业务步骤
    def _guard_secrets(self) -> "Settings": # 调用 _guard_secrets：执行对应业务步骤
        """生产环境禁止默认密钥；cloud 模式必须有 base_url 与 key。"""
        if self.env == "production":  # 条件判定：self.env == "production":，命中后进入对应处理分支
            if self.jwt_secret == "CHANGE_ME_DEV_ONLY_SECRET":  # 条件判定：self.jwt_secret == "CHANGE_ME_DEV_ONLY_SECRET，命中后进入对应处理分支
                raise ValueError("生产环境必须设置 JWT_SECRET 环境变量")  # 抛出异常：ValueError("生产环境必须设置 JWT_SECRET 环境变量")，中止当前流程并向上层传播
            if len(self.jwt_secret.encode("utf-8")) < 32:  # 条件判定：len(self.jwt_secret.encode("utf-8")) < 32:，命中后进入对应处理分支
                raise ValueError("生产环境 JWT_SECRET 长度必须 ≥32 字节（RFC 7518）")  # 抛出异常：ValueError("生产环境 JWT_SECRET 长度必须 ≥32 字节（RFC 7518）"，中止当前流程并向上层传播
            if self.debug:  # 条件判定：self.debug:，命中后进入对应处理分支
                raise ValueError("生产环境禁止 DEBUG=true")  # 抛出异常：ValueError("生产环境禁止 DEBUG=true")，中止当前流程并向上层传播
        if self.llm_mode == "cloud" and not (self.llm_base_url and self.llm_api_key):  # 条件判定：self.llm_mode == "cloud" and not (self.llm_ba，命中后进入对应处理分支
            raise ValueError("llm_mode=cloud 时必须配置 LLM_BASE_URL 与 LLM_API_KEY")  # 抛出异常：ValueError("llm_mode=cloud 时必须配置 LLM_BASE_URL 与 LL，中止当前流程并向上层传播
        return self # 返回当前计算或渲染结果

    def ensure_dirs(self) -> None: # 调用 ensure_dirs：执行对应业务步骤
        """确保运行所需目录存在。"""
        for d in (self.data_dir, self.upload_dir, str(Path(self.db_path).parent)):  # 遍历处理：d in (self.data_dir, self.upload_dir, str(Pa，逐项执行下方逻辑
            Path(d).mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在

    def public_dict(self) -> dict: # 调用 public_dict：执行对应业务步骤
        """可安全下发的非敏感配置（供 /health 等使用）。"""
        return { # 返回当前计算或渲染结果
            "env": self.env, # 映射 env → self.env，用于筛选与中文展示
            "llm_mode": self.llm_mode, # 映射 llm_mode → self.llm_mode，用于筛选与中文展示
            "max_clearance_level": self.max_clearance_level, # 映射 max_clearance_level → self.max_clearance_level，用于筛选与中文展示
            "confidence_threshold": self.confidence_threshold, # 映射 confidence_threshold → self.confidence_threshold，用于筛选与中文展示
            "audit_retention_days": self.audit_retention_days,  # 记录审计：留痕操作主体、前后值与密级
        }


@lru_cache # 按业务契约完成当前步骤处理
def get_settings() -> Settings: # 调用 get_settings：执行对应业务步骤
    """单例配置。测试可调用 cache_clear() 后注入环境变量重建。"""
    s = Settings() # 调用 Settings：执行对应业务步骤
    s.ensure_dirs() # 调用 ensure_dirs：执行对应业务步骤
    return s # 返回当前计算或渲染结果


settings = get_settings() # 调用 get_settings：执行对应业务步骤
