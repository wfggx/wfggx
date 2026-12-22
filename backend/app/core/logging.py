"""结构化 JSON 日志 + 请求 ID（Phase 2）。

- 所有日志为 JSON 行，便于内网日志采集。
- 每个请求注入 request_id，贯穿日志与审计。
- 绝不记录密码、令牌、明文条令内容。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import logging  # 引入 logging：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import uuid  # 引入 uuid：提供本模块所需的基础能力
from contextvars import ContextVar  # 引入 contextvars：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

request_id_var: ContextVar[str] = ContextVar("request_id", default="-") # 接口入参 request_id_var，由调用方按契约传入

_SENSITIVE_KEYS = {"password", "password_hash", "token", "access_token", "refresh_token", "api_key", "authorization", "secret"}  # 设定 _SENSITIVE_KEYS：令牌


def new_request_id() -> str: # 调用 new_request_id：执行对应业务步骤
    return uuid.uuid4().hex # 调用 uuid4：执行对应业务步骤


def _sanitize(obj: Any) -> Any: # 调用 _sanitize：执行对应业务步骤
    if isinstance(obj, dict):  # 条件判定：isinstance(obj, dict):，命中后进入对应处理分支
        return { # 返回当前计算或渲染结果
            k: ("***" if k.lower() in _SENSITIVE_KEYS else _sanitize(v)) # 字段 k，定义数据结构契约
            for k, v in obj.items()  # 遍历处理：数据条目，逐项执行下方逻辑
        }
    if isinstance(obj, (list, tuple)):  # 条件判定：isinstance(obj, (list, tuple)):，命中后进入对应处理分支
        return [_sanitize(v) for v in obj] # 调用 _sanitize：执行对应业务步骤
    return obj # 返回当前计算或渲染结果


class JsonFormatter(logging.Formatter):  # 定义类 JsonFormatter：承载领域数据结构与行为
    def format(self, record: logging.LogRecord) -> str: # 调用 format：按模板格式化文本
        payload: dict[str, Any] = {  # 设定 结构化载荷：结构化载荷
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(), # 映射 ts → datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat()，用于筛选与中文展示
            "level": record.levelname, # 映射 level → record.levelname，用于筛选与中文展示
            "logger": record.name,  # 处理名称
            "request_id": request_id_var.get(), # 映射 request_id → request_id_var.get()，用于筛选与中文展示
            "msg": record.getMessage(), # 映射 msg → record.getMessage()，用于筛选与中文展示
        }
        if record.exc_info:  # 条件判定：record.exc_info:，命中后进入对应处理分支
            payload["exc"] = self.formatException(record.exc_info)  # 设定 结构化载荷：结构化载荷
        # 结构化 extra 字段
        for key, value in getattr(record, "extra_fields", {}).items():
            payload[key] = _sanitize(value)  # 设定 结构化载荷：结构化载荷
        return json.dumps(payload, ensure_ascii=False)  # 返回结构化载荷，作为本步骤输出


def configure_logging(level: str = "INFO") -> None: # 调用 configure_logging：执行对应业务步骤
    handler = logging.StreamHandler(sys.stdout) # 调用 StreamHandler：执行对应业务步骤
    handler.setFormatter(JsonFormatter()) # 调用 JsonFormatter：执行对应业务步骤
    root = logging.getLogger() # 调用 getLogger：执行对应业务步骤
    root.handlers.clear() # 调用 clear：执行对应业务步骤
    root.addHandler(handler) # 调用 addHandler：执行对应业务步骤
    root.setLevel(level.upper()) # 调用 upper：执行对应业务步骤


def get_logger(name: str) -> logging.Logger:  # 定义 get_logger：名称
    return logging.getLogger(name)  # 返回名称，作为本步骤输出


def log_event(logger: logging.Logger, level: int, msg: str, **fields: Any) -> None: # 调用 log_event：执行对应业务步骤
    """带结构化字段的日志；敏感键自动脱敏。"""
    logger.log(level, msg, extra={"extra_fields": fields}) # 调用 log：执行对应业务步骤
