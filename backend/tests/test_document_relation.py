"""文档关系（分级/关联/影响）单测。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力
from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.core.errors import ConflictError, NotFoundError  # noqa: E402
from app.db.migrate import migrate  # noqa: E402
from app.domain.services import document_relation_service as rel  # noqa: E402
from app.infrastructure.repositories import document_repo  # noqa: E402


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(tmp_path): # 调用 db：执行对应业务步骤
    engine = create_engine(f"sqlite:///{tmp_path / 'docrel.db'}", # 调用 create_engine：执行对应业务步骤
                           connect_args={"check_same_thread": False}) # 设定 connect_args：保存当前步骤处理结果
    migrate(engine) # 调用 migrate：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    for i, clr in enumerate((1, 1, 3), start=1):  # 遍历处理：i, clr in enumerate((1, 1, 3), start=1):，逐项执行下方逻辑
        s.execute(text( # 调用 text：执行对应业务步骤
            "INSERT INTO document(id,title,doc_no,file_hash,fmt,classification,created_at,updated_at) "  # 处理密级、创建时间、更新时间、浏览器文档对象、标题
            "VALUES(:i,:t,:n,:h,'txt',:c,'2026-01-01','2026-01-01')"), # 调用 VALUES：执行对应业务步骤
            {"i": i, "t": f"文档{i}", "n": f"FM {i}", "h": f"h{i}", "c": clr}) # 按业务契约完成当前步骤处理
    s.commit() # 调用 commit：提交事务落库
    yield s  # 处理yield s
    s.close(); engine.dispose() # 调用 dispose：执行对应业务步骤


def test_add_list_and_single_parent(db): # 调用 test_add_list_and_single_parent：执行对应业务步骤
    r = rel.add_relation(db, source_id=1, target_id=2, relation_type="hierarchy",  # 设定 r：关系起点、关系终点
                         note="父级", user_id=1, user_name="admin", max_clearance=3)  # 设定 note：最高密级权限、操作人名称、操作人标识
    assert r["id"] > 0 # 按业务契约完成当前步骤处理
    with pytest.raises(ConflictError):  # 上下文管理：自动获取并释放资源
        rel.add_relation(db, source_id=3, target_id=2, relation_type="hierarchy",  # 设定 关系起点：关系终点
                         note="再挂一个父级", user_id=1, user_name="admin", max_clearance=3)  # 设定 note：最高密级权限、操作人名称、操作人标识
    items = rel.list_relations(db, document_id=2, max_clearance=3)  # 设定 数据条目：最高密级权限、文档归属
    assert len(items) == 1 and items[0]["source_title"] == "文档1"  # 处理数据条目


def test_clearance_filter(db): # 调用 test_clearance_filter：执行对应业务步骤
    rel.add_relation(db, source_id=1, target_id=3, relation_type="impact",  # 设定 关系起点：关系终点、影响分析
                     note="影响", user_id=1, user_name="admin", max_clearance=3)  # 设定 note：最高密级权限、操作人名称、操作人标识
    assert rel.list_relations(db, document_id=1, max_clearance=3)  # 执行调用：最高密级权限、文档归属
    assert not rel.list_relations(db, document_id=1, max_clearance=1)  # 执行调用：最高密级权限、文档归属
    with pytest.raises(NotFoundError):  # 上下文管理：自动获取并释放资源
        rel.add_relation(db, source_id=1, target_id=3, relation_type="reference",  # 设定 关系起点：关系终点
                         note=None, user_id=1, user_name="admin", max_clearance=1)  # 设定 note：最高密级权限、操作人名称、操作人标识


def test_delete_impact_and_cascade(db): # 调用 test_delete_impact_and_cascade：执行对应业务步骤
    rel.add_relation(db, source_id=1, target_id=2, relation_type="reference",  # 设定 关系起点：关系终点
                     note=None, user_id=1, user_name="admin", max_clearance=3)  # 设定 note：最高密级权限、操作人名称、操作人标识
    impact = document_repo.count_impact(db, 1)  # 设定 影响分析：文档仓储
    assert impact["relatedDocs"] == 1  # 处理影响分析
    document_repo.soft_delete(db, 1)  # 执行调用：文档仓储
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    assert not rel.list_relations(db, document_id=2, max_clearance=3)  # 执行调用：最高密级权限、文档归属
