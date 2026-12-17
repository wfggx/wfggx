"""类型化错误体系 + 全局错误处理（Phase 2）。

错误码与第七篇 §错误码明细一致：
0成功 / 40000参数 / 40100未认证 / 40300越权 / 40400不存在 /
40900冲突 / 42200契约校验 / 42900限流 / 50000内部 / 50300 AI降级（提示）。
客户端只看到规范化错误，绝不返回堆栈或内部细节。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


@dataclass
class Violation:
    """闸门 C1~C9 违规项，结构固定，前端按 rule 聚合。"""

    rule: str
    severity: str  # error | warning
    target_id: str | None = None
    message_zh: str = ""


class AppError(Exception):
    """业务错误基类。"""

    code: int = 50000
    http_status: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    message: str = "内部错误"

    def __init__(self, message: str | None = None, **extra: Any) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message
        self.extra = extra


class BadRequestError(AppError):
    code, http_status, message = 40000, status.HTTP_400_BAD_REQUEST, "参数错误"


class UnauthorizedError(AppError):
    code, http_status, message = 40100, status.HTTP_401_UNAUTHORIZED, "未认证"


class ForbiddenError(AppError):
    """越权：统一提示"无权限"，不暴露资源是否存在。"""

    code, http_status, message = 40300, status.HTTP_403_FORBIDDEN, "无权限"


class NotFoundError(AppError):
    code, http_status, message = 40400, status.HTTP_404_NOT_FOUND, "资源不存在"


class ConflictError(AppError):
    code, http_status, message = 40900, status.HTTP_409_CONFLICT, "状态冲突"


class ContractViolationError(AppError):
    code, http_status, message = 42200, status.HTTP_422_UNPROCESSABLE_ENTITY, "契约校验失败"

    def __init__(self, message: str | None = None, violations: list[Violation] | None = None) -> None:
        super().__init__(message)
        self.violations: list[Violation] = violations or []


class RateLimitedError(AppError):
    code, http_status, message = 42900, status.HTTP_429_TOO_MANY_REQUESTS, "排队中"


def ok(data: Any = None, message: str = "ok") -> dict:
    """统一成功信封。"""
    return {"code": 0, "data": data, "message": message}


def fail(code: int, message: str, data: Any = None) -> dict:
    return {"code": code, "data": data, "message": message}


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    payload: dict[str, Any] = {"code": exc.code, "data": None, "message": exc.message}
    if isinstance(exc, ContractViolationError):
        # violations 可能是 Violation dataclass，也可能是调用方直接给的 dict
        payload["data"] = {
            "violations": [
                v.__dict__ if hasattr(v, "__dict__") else dict(v)
                for v in exc.violations
            ],
        }
    payload.update(exc.extra)
    return JSONResponse(status_code=exc.http_status, content=payload)


async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Pydantic 校验错误 -> 40000，隐藏内部路径细节。"""
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"code": 40000, "data": None, "message": "参数错误"},
    )


async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    mapping = {
        401: (40100, "未认证"),
        403: (40300, "无权限"),
        404: (40400, "资源不存在"),
        405: (40000, "方法不允许"),
    }
    code, msg = mapping.get(exc.status_code, (50000, "内部错误"))
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": code, "data": None, "message": msg},
    )


async def unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
    """兜底：不返回堆栈。生产日志由中间件记录。"""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"code": 50000, "data": None, "message": "内部错误"},
    )
