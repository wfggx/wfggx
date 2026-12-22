"""数据库引擎与会话工厂（SQLAlchemy 2.0 + SQLite）。

- SQLite 启用 WAL / foreign_keys / busy_timeout，适配内网单机。
- 会话由依赖注入管理，请求结束自动关闭。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from collections.abc import Generator  # 引入 collections.abc：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import Engine, create_engine, event  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session, sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力

_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）


def _build_engine() -> Engine: # 调用 _build_engine：执行对应业务步骤
    db_path = Path(_settings.db_path) # 调用 Path：执行对应业务步骤
    db_path.parent.mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在
    engine = create_engine( # 调用 create_engine：执行对应业务步骤
        f"sqlite:///{db_path}", # 按业务契约完成当前步骤处理
        echo=_settings.db_echo, # 设定 echo：保存当前步骤处理结果
        connect_args={"check_same_thread": False, "timeout": 30}, # 设定 connect_args：保存当前步骤处理结果
        future=True, # 设定 future：保存当前步骤处理结果
    )

    @event.listens_for(engine, "connect") # 调用 listens_for：执行对应业务步骤
    def _sqlite_pragmas(dbapi_conn, _):  # noqa: ANN001
        cur = dbapi_conn.cursor() # 调用 cursor：执行对应业务步骤
        cur.execute("PRAGMA journal_mode=WAL") # 调用 execute：执行数据库语句
        cur.execute("PRAGMA foreign_keys=ON") # 调用 execute：执行数据库语句
        cur.execute("PRAGMA busy_timeout=30000") # 调用 execute：执行数据库语句
        cur.execute("PRAGMA synchronous=NORMAL") # 调用 execute：执行数据库语句
        cur.close() # 调用 close：执行对应业务步骤

    return engine # 返回当前计算或渲染结果


engine: Engine = _build_engine() # 接口入参 engine，由调用方按契约传入
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)  # 设定 数据库会话工厂：数据库会话工厂


def get_db() -> Generator[Session, None, None]: # 调用 get_db：执行对应业务步骤
    """FastAPI 依赖：每请求一个会话。"""
    db = SessionLocal()  # 设定 db：数据库会话工厂
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        yield db # 按业务契约完成当前步骤处理
    finally:  # 执行收尾清理，确保资源释放与状态一致
        db.close() # 调用 close：执行对应业务步骤
