"""类型化错误体系 + 全局错误处理（Phase 2）。

错误码与第七篇 §错误码明细一致：
0成功 / 40000参数 / 40100未认证 / 40300越权 / 40400不存在 /
40900冲突 / 42200契约校验 / 42900限流 / 50000内部 / 50300 AI降级（提示）。
客户端只看到规范化错误，绝不返回堆栈或内部细节。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from dataclasses import dataclass, field  # 引入 dataclasses：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from fastapi import Request, status  # 引入 fastapi：状态
from fastapi.exceptions import RequestValidationError  # 引入 fastapi.exceptions：提供本模块所需的基础能力
from fastapi.responses import JSONResponse  # 引入 fastapi.responses：JSON 响应
from starlette.exceptions import HTTPException as StarletteHTTPException  # 引入 starlette.exceptions：HTTP 异常


@dataclass # 按业务契约完成当前步骤处理
class Violation:  # 定义类 Violation：承载领域数据结构与行为
    """闸门 C1~C9 违规项，结构固定，前端按 rule 聚合。"""

    rule: str  # 处理规则通道
    severity: str  # error | warning
    target_id: str | None = None  # 设定 关系终点：关系终点
    message_zh: str = "" # 接口入参 message_zh，由调用方按契约传入


class AppError(Exception):  # 定义类 AppError：承载领域数据结构与行为
    """业务错误基类。"""

    code: int = 50000  # 设定 编码：编码
    http_status: int = status.HTTP_500_INTERNAL_SERVER_ERROR # 接口入参 http_status，由调用方按契约传入
    message: str = "内部错误" # 接口入参 message，由调用方按契约传入

    def __init__(self, message: str | None = None, **extra: Any) -> None: # 调用 __init__：执行对应业务步骤
        super().__init__(message or self.message) # 调用 __init__：执行对应业务步骤
        self.message = message or self.message # 传入 self.message 参数
        self.extra = extra # 传入 self.extra 参数


class BadRequestError(AppError):  # 定义类 BadRequestError：承载领域数据结构与行为
    code, http_status, message = 40000, status.HTTP_400_BAD_REQUEST, "参数错误"  # 设定 编码：状态


class UnauthorizedError(AppError):  # 定义类 UnauthorizedError：承载领域数据结构与行为
    code, http_status, message = 40100, status.HTTP_401_UNAUTHORIZED, "未认证"  # 设定 编码：状态


class ForbiddenError(AppError):  # 定义类 ForbiddenError：承载领域数据结构与行为
    """越权：统一提示"无权限"，不暴露资源是否存在。"""

    code, http_status, message = 40300, status.HTTP_403_FORBIDDEN, "无权限"  # 设定 编码：状态


class NotFoundError(AppError):  # 定义类 NotFoundError：承载领域数据结构与行为
    code, http_status, message = 40400, status.HTTP_404_NOT_FOUND, "资源不存在"  # 设定 编码：状态


class ConflictError(AppError):  # 定义类 ConflictError：承载领域数据结构与行为
    code, http_status, message = 40900, status.HTTP_409_CONFLICT, "状态冲突"  # 设定 编码：状态


class ContractViolationError(AppError):  # 定义类 ContractViolationError：承载领域数据结构与行为
    code, http_status, message = 42200, status.HTTP_422_UNPROCESSABLE_ENTITY, "契约校验失败"  # 设定 编码：状态

    def __init__(self, message: str | None = None, violations: list[Violation] | None = None) -> None:  # 定义 __init__：校核违规项
        super().__init__(message) # 调用 __init__：执行对应业务步骤
        self.violations: list[Violation] = violations or []  # 接收校核违规项入参，供本步骤按该维度处理


class RateLimitedError(AppError):  # 定义类 RateLimitedError：承载领域数据结构与行为
    code, http_status, message = 42900, status.HTTP_429_TOO_MANY_REQUESTS, "排队中"  # 设定 编码：状态


def ok(data: Any = None, message: str = "ok") -> dict: # 调用 ok：执行对应业务步骤
    """统一成功信封。"""
    return {"code": 0, "data": data, "message": message}  # 返回编码，作为本步骤输出


def fail(code: int, message: str, data: Any = None) -> dict:  # 定义 fail：编码
    return {"code": code, "data": data, "message": message}  # 返回编码，作为本步骤输出


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:  # 定义 app_error_handler：JSON 响应
    payload: dict[str, Any] = {"code": exc.code, "data": None, "message": exc.message}  # 设定 结构化载荷：编码
    if isinstance(exc, ContractViolationError):  # 条件判定：isinstance(exc, ContractViolationError):，命中后进入对应处理分支
        # violations 可能是 Violation dataclass，也可能是调用方直接给的 dict
        payload["data"] = {
            "violations": [  # 处理校核违规项
                v.__dict__ if hasattr(v, "__dict__") else dict(v) # 调用 dict：执行对应业务步骤
                for v in exc.violations  # 遍历处理：校核违规项，逐项执行下方逻辑
            ],
        }
    payload.update(exc.extra)  # 执行调用：结构化载荷
    return JSONResponse(status_code=exc.http_status, content=payload)  # 返回JSON 响应、结构化载荷，作为本步骤输出


async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:  # 定义 validation_handler：JSON 响应
    """Pydantic 校验错误 -> 40000，隐藏内部路径细节。"""
    return JSONResponse(  # 返回JSON 响应，作为本步骤输出
        status_code=status.HTTP_400_BAD_REQUEST,  # 设定 status_code：状态
        content={"code": 40000, "data": None, "message": "参数错误"},  # 设定 content：编码
    )


async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:  # 定义 http_exception_handler：JSON 响应
    mapping = { # 设定 mapping：保存当前步骤处理结果
        401: (40100, "未认证"), # 按业务契约完成当前步骤处理
        403: (40300, "无权限"), # 按业务契约完成当前步骤处理
        404: (40400, "资源不存在"), # 按业务契约完成当前步骤处理
        405: (40000, "方法不允许"), # 按业务契约完成当前步骤处理
    }
    code, msg = mapping.get(exc.status_code, (50000, "内部错误"))  # 设定 编码：编码
    return JSONResponse(  # 返回JSON 响应，作为本步骤输出
        status_code=exc.status_code, # 设定 status_code：保存当前步骤处理结果
        content={"code": code, "data": None, "message": msg},  # 设定 content：编码
    )


async def unhandled_handler(_: Request, exc: Exception) -> JSONResponse:  # 定义 unhandled_handler：JSON 响应
    """兜底：不返回堆栈。生产日志由中间件记录。"""
    return JSONResponse(  # 返回JSON 响应，作为本步骤输出
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,  # 设定 status_code：状态
        content={"code": 50000, "data": None, "message": "内部错误"},  # 设定 content：编码
    )
