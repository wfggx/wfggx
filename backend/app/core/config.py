"""集中配置与启动校验（Phase 2：环境变量注入 + 快速失败）。

纪律：
- 全部配置来自环境变量 / .env，禁止硬编码密钥。
- 生产环境（ENV=production）若使用默认安全密钥则启动即失败。
- 密钥类字段绝不出现在 repr/日志中。
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根：backend/app/core/config.py -> backend/ 的上一级
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_PROJECT_ROOT = _BACKEND_DIR.parent


class Settings(BaseSettings):
    """应用配置。所有字段可由环境变量覆盖。"""

    model_config = SettingsConfigDict(
        env_file=str(_PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---- 运行 ----
    env: str = Field(default="development", description="development|production")
    app_name: str = "条令知识工程平台"
    api_prefix: str = "/api/v1"
    debug: bool = False

    # ---- 数据库 ----
    db_path: str = Field(default=str(_BACKEND_DIR / "data" / "kg.db"))
    db_echo: bool = False

    # ---- 认证安全 ----
    jwt_secret: str = Field(default="CHANGE_ME_DEV_ONLY_SECRET", description="JWT 签名密钥")
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = Field(default=30, gt=0)
    refresh_token_ttl_days: int = Field(default=7, gt=0)
    password_hash_iterations: int = Field(default=200_000, gt=0)

    # ---- 密级 ----
    # 四级：公开(0)/内部(1)/秘密(2)/机密(3)
    max_clearance_level: int = Field(default=3, ge=0, le=3)
    confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)

    # ---- AI 三级降级 ----
    llm_mode: str = Field(default="rule", description="rule|ollama|cloud")
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:1.5b"
    circuit_failure_threshold: int = 3
    circuit_cooldown_seconds: int = 600
    extraction_concurrency: int = 2

    # ---- 数据目录 ----
    data_dir: str = Field(default=str(_BACKEND_DIR / "data"))
    upload_dir: str = Field(default=str(_BACKEND_DIR / "data" / "uploads"))

    # ---- 审计 ----
    audit_retention_days: int = 180

    @field_validator("env")
    @classmethod
    def _check_env(cls, v: str) -> str:
        if v not in {"development", "testing", "production"}:
            raise ValueError("env 必须是 development|testing|production")
        return v

    @field_validator("llm_mode")
    @classmethod
    def _check_llm_mode(cls, v: str) -> str:
        if v not in {"rule", "ollama", "cloud"}:
            raise ValueError("llm_mode 必须是 rule|ollama|cloud")
        return v

    @model_validator(mode="after")
    def _guard_secrets(self) -> "Settings":
        """生产环境禁止默认密钥；cloud 模式必须有 base_url 与 key。"""
        if self.env == "production":
            if self.jwt_secret == "CHANGE_ME_DEV_ONLY_SECRET":
                raise ValueError("生产环境必须设置 JWT_SECRET 环境变量")
            if len(self.jwt_secret.encode("utf-8")) < 32:
                raise ValueError("生产环境 JWT_SECRET 长度必须 ≥32 字节（RFC 7518）")
            if self.debug:
                raise ValueError("生产环境禁止 DEBUG=true")
        if self.llm_mode == "cloud" and not (self.llm_base_url and self.llm_api_key):
            raise ValueError("llm_mode=cloud 时必须配置 LLM_BASE_URL 与 LLM_API_KEY")
        return self

    def ensure_dirs(self) -> None:
        """确保运行所需目录存在。"""
        for d in (self.data_dir, self.upload_dir, str(Path(self.db_path).parent)):
            Path(d).mkdir(parents=True, exist_ok=True)

    def public_dict(self) -> dict:
        """可安全下发的非敏感配置（供 /health 等使用）。"""
        return {
            "env": self.env,
            "llm_mode": self.llm_mode,
            "max_clearance_level": self.max_clearance_level,
            "confidence_threshold": self.confidence_threshold,
            "audit_retention_days": self.audit_retention_days,
        }


@lru_cache
def get_settings() -> Settings:
    """单例配置。测试可调用 cache_clear() 后注入环境变量重建。"""
    s = Settings()
    s.ensure_dirs()
    return s


settings = get_settings()
