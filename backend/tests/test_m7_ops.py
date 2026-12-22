"""M7 单测：指标树北极星 / 审计查询密级过滤 / 快照落库。"""
import os  # 引入 os：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import tempfile  # 引入 tempfile：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.db.migrate import migrate  # 引入 app.db.migrate：提供本模块所需的基础能力
from app.db.seed import seed_all  # 引入 app.db.seed：提供本模块所需的基础能力


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(): # 调用 db：执行对应业务步骤
    fd, path = tempfile.mkstemp(suffix=".db") # 调用 mkstemp：执行对应业务步骤
    os.close(fd) # 调用 close：执行对应业务步骤
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(engine) # 调用 migrate：执行对应业务步骤
    seed_all(engine) # 调用 seed_all：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    yield s, engine # 按业务契约完成当前步骤处理
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤
    Path(path).unlink(missing_ok=True) # 调用 unlink：执行对应业务步骤


def _seed_instances(s): # 调用 _seed_instances：执行对应业务步骤
    now = "2026-01-01T00:00:00+00:00" # 设定 now：保存当前步骤处理结果
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,created_at,updated_at) "  # 处理最高密级权限、创建时间、更新时间、角色
        "VALUES('u','U','x','admin',3,1,:n,:n)"), {"n": now}) # 调用 VALUES：执行对应业务步骤
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO audit_log(actor_id,actor_name,action,resource_type,resource_id,clearance,created_at) "  # 记录审计：创建时间、审计日志表、密级权限、动作要素
        "VALUES(1,'u','import','document','1',1,:n)"), {"n": now})  # 执行调用：浏览器文档对象
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO audit_log(actor_id,actor_name,action,resource_type,resource_id,clearance,created_at) "  # 记录审计：创建时间、审计日志表、密级权限、动作要素
        "VALUES(1,'u','export','subset','1',3,:n)"), {"n": now})  # 执行调用：视图子集、导出
    s.commit() # 调用 commit：提交事务落库


def test_metrics_north_star_counts_only_traceable_published(db): # 调用 test_metrics_north_star_counts_only_traceable_published：执行对应业务步骤
    from app.domain.services import ops_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    _seed_instances(s) # 调用 _seed_instances：执行对应业务步骤
    m = ops_service.metrics(s, max_clearance=3)  # 设定 m：最高密级权限、运行指标
    assert m["northStar"] == 0  # 无可追溯已发布实例
    assert m["northStarLabel"] == "可追溯已发布知识条数" # 按业务契约完成当前步骤处理
    assert "documents" in m["scale"] and "gatePassRate" in m["quality"] # 按业务契约完成当前步骤处理


def test_metrics_clearance_filter(db): # 调用 test_metrics_clearance_filter：执行对应业务步骤
    from app.domain.services import ops_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    _seed_instances(s) # 调用 _seed_instances：执行对应业务步骤
    now = "2026-01-01T00:00:00+00:00" # 设定 now：保存当前步骤处理结果
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "  # 处理密级、软删除时间、创建时间、更新时间、浏览器文档对象
        "VALUES('low','h1','txt',1,:n,:n,NULL)"), {"n": now}) # 调用 VALUES：执行对应业务步骤
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "  # 处理密级、软删除时间、创建时间、更新时间、浏览器文档对象
        "VALUES('high','h2','txt',3,:n,:n,NULL)"), {"n": now}) # 调用 VALUES：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库
    low = ops_service.metrics(s, max_clearance=1)  # 设定 low：最高密级权限、运行指标
    high = ops_service.metrics(s, max_clearance=3)  # 设定 high：最高密级权限、运行指标
    assert low["scale"]["documents"] == 1 # 按业务契约完成当前步骤处理
    assert high["scale"]["documents"] == 2 # 按业务契约完成当前步骤处理


def test_audit_query_clearance_filter(db): # 调用 test_audit_query_clearance_filter：执行对应业务步骤
    from app.domain.services import ops_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    _seed_instances(s) # 调用 _seed_instances：执行对应业务步骤
    low = ops_service.audit_query(s, max_clearance=1, page=1, limit=10)  # 记录审计：最高密级权限、分页上限、页码
    assert low["total"] == 1  # 只看 clearance<=1
    assert low["items"][0]["action"] == "import"  # 处理动作要素、数据条目
    high = ops_service.audit_query(s, max_clearance=3, page=1, limit=10)  # 记录审计：最高密级权限、分页上限、页码
    assert high["total"] == 2  # 处理总条数


def test_audit_query_action_filter(db): # 调用 test_audit_query_action_filter：执行对应业务步骤
    from app.domain.services import ops_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    _seed_instances(s) # 调用 _seed_instances：执行对应业务步骤
    r = ops_service.audit_query(s, max_clearance=3, page=1, limit=10, action="export")  # 记录审计：最高密级权限、导出、动作要素、分页上限、页码
    assert r["total"] == 1 and r["items"][0]["action"] == "export"  # 处理导出、动作要素、数据条目、总条数


def test_snapshot_persisted(db): # 调用 test_snapshot_persisted：执行对应业务步骤
    from app.domain.services import ops_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    _seed_instances(s) # 调用 _seed_instances：执行对应业务步骤
    out = ops_service.snapshot(s, "global", 3) # 调用 snapshot：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库
    snaps = ops_service.list_snapshots(s, "global", 10) # 调用 list_snapshots：执行对应业务步骤
    assert any(x["id"] == out["id"] for x in snaps) # 调用 any：执行对应业务步骤
    assert snaps[0]["stats"]["northStarLabel"] == "可追溯已发布知识条数" # 按业务契约完成当前步骤处理
