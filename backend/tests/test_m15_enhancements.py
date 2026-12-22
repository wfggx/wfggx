"""M15 回归：术语对齐字段契约、视图人工修订层、投影叠加。"""
import os  # 引入 os：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import tempfile  # 引入 tempfile：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from sqlalchemy import create_engine  # 引入 sqlalchemy：提供本模块所需的基础能力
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


def test_alignment_item_exposes_surface_and_target(): # 调用 test_alignment_item_exposes_surface_and_target：执行对应业务步骤
    from app.schemas.alignment import AlignmentItem  # 引入 app.schemas.alignment：提供本模块所需的基础能力

    item = AlignmentItem( # 调用 AlignmentItem：执行对应业务步骤
        id=1, paraId=2, surface="combat power", matchType="existing", # 设定 id：保存当前步骤处理结果
        targetTermId=3, targetCanonical="战斗力", targetDefinition="作战能力", # 设定 targetTermId：保存当前步骤处理结果
        targetLabelEn="combat power", confidence=0.92, needsReview=False,  # 设定 targetLabelEn：置信度
        decision="pending", # 设定 decision：保存当前步骤处理结果
    )
    dto = item.model_dump(by_alias=True) # 调用 model_dump：执行对应业务步骤
    assert dto["surface"] == "combat power" # 按业务契约完成当前步骤处理
    assert dto["targetCanonical"] == "战斗力" # 按业务契约完成当前步骤处理
    assert dto["targetDefinition"] == "作战能力" # 按业务契约完成当前步骤处理
    assert dto["targetLabelEn"] == "combat power" # 按业务契约完成当前步骤处理
    assert "term" not in dto and "candidate" not in dto  # 处理运行术语库


def test_view_edit_roundtrip_and_reset(db): # 调用 test_view_edit_roundtrip_and_reset：执行对应业务步骤
    from app.infrastructure.repositories import view_edit_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

    s, _ = db # 传入 s, _ 参数
    assert view_edit_repo.load(s, "OV-6c") == {"nodes": [], "edges": []} # 调用 load：执行对应业务步骤
    saved = view_edit_repo.save( # 调用 save：执行对应业务步骤
        s, "OV-6c", # 按业务契约完成当前步骤处理
        [{"nodeId": "i1", "label": "人工节点", "kind": "manual",  # 处理中文字段标签映射
          "group": "手工", "x": 120, "y": 240}], # 映射 group → 手工", "x": 120, "y": 240}]，用于筛选与中文展示
        [{"source": "i1", "target": "i2", "relation": "manual"}],  # 处理关系
        user_id=1,  # 设定 操作人标识：操作人标识
    )
    assert saved["nodes"][0]["nodeId"] == "i1" # 按业务契约完成当前步骤处理
    assert saved["nodes"][0]["x"] == 120 # 按业务契约完成当前步骤处理
    assert saved["edges"][0]["relation"] == "manual"  # 处理关系

    # 同一节点再次保存应覆盖而不是重复插入
    view_edit_repo.save(
        s, "OV-6c", [{"nodeId": "i1", "x": 200, "y": 300}], [], user_id=1  # 设定 操作人标识：操作人标识
    )
    again = view_edit_repo.load(s, "OV-6c") # 调用 load：执行对应业务步骤
    assert len(again["nodes"]) == 1 # 调用 len：获取集合长度
    assert again["nodes"][0]["x"] == 200 # 按业务契约完成当前步骤处理

    view_edit_repo.reset(s, "OV-6c") # 调用 reset：执行对应业务步骤
    assert view_edit_repo.load(s, "OV-6c") == {"nodes": [], "edges": []} # 调用 load：执行对应业务步骤


def test_semantic_edit_layer_with_style(db): # 调用 test_semantic_edit_layer_with_style：执行对应业务步骤
    """语义网编辑层用 __semantic__ key 隔离，支持尺寸/颜色持久化与覆盖。"""
    from app.infrastructure.repositories import view_edit_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

    s, _ = db # 传入 s, _ 参数
    key = "__semantic__" # 设定 key：保存当前步骤处理结果
    assert view_edit_repo.load(s, key) == {"nodes": [], "edges": []} # 调用 load：执行对应业务步骤
    view_edit_repo.save( # 调用 save：执行对应业务步骤
        s, key,  # 处理s, key,
        [{"nodeId": "o:12", "label": "机动", "kind": "ontology", "x": 310, "y": 220,  # 处理中文字段标签映射
          "size": 16, "color": "#ff4d4f"}, # 映射 size → 16, "color": "#ff4d4f"}，用于筛选与中文展示
         {"nodeId": "manual:abc", "label": "手工点", "kind": "manual", "x": 100, "y": 90}],  # 处理中文字段标签映射
        [{"source": "o:12", "target": "manual:abc", "relation": "manual"}],  # 处理关系
        user_id=1,  # 设定 操作人标识：操作人标识
    )
    got = view_edit_repo.load(s, key) # 调用 load：执行对应业务步骤
    assert len(got["nodes"]) == 2 # 调用 len：获取集合长度
    sem = next(n for n in got["nodes"] if n["nodeId"] == "o:12") # 调用 next：执行对应业务步骤
    assert sem["size"] == 16 and sem["color"] == "#ff4d4f" # 按业务契约完成当前步骤处理
    assert sem["label"] == "机动"  # 处理中文字段标签映射
    assert got["edges"][0]["relation"] == "manual"  # 处理关系
    # 与视图 key 隔离
    assert view_edit_repo.load(s, "OV-6c") == {"nodes": [], "edges": []}
    view_edit_repo.reset(s, key) # 调用 reset：执行对应业务步骤
    assert view_edit_repo.load(s, key) == {"nodes": [], "edges": []} # 调用 load：执行对应业务步骤


def test_projection_applies_edit_layer(): # 调用 test_projection_applies_edit_layer：执行对应业务步骤
    from app.domain.services import projection_service as ps  # 引入 app.domain.services：提供本模块所需的基础能力

    data = { # 设定 data：保存当前步骤处理结果
        "nodes": [ # 映射 nodes → [，用于筛选与中文展示
            {"id": "a", "label": "A", "group": "g"},  # 处理中文字段标签映射
            {"id": "b", "label": "B", "group": "g"},  # 处理中文字段标签映射
        ],
        "links": [{"source": "a", "target": "b", "relation": "next"}],  # 处理关系
    }
    edits = { # 设定 edits：保存当前步骤处理结果
        "nodes": [ # 映射 nodes → [，用于筛选与中文展示
            {"nodeId": "a", "label": "改后A", "x": 12, "y": 34, "deleted": False},  # 处理中文字段标签映射
            {"nodeId": "b", "deleted": True, "x": 0, "y": 0}, # 按业务契约完成当前步骤处理
            {"nodeId": "c", "label": "新增C", "kind": "manual", "x": 50, "y": 60},  # 处理中文字段标签映射
        ],
        "edges": [ # 映射 edges → [，用于筛选与中文展示
            {"source": "a", "target": "c", "relation": "manual", "deleted": False},  # 处理关系
            {"source": "a", "target": "b", "relation": "next", "deleted": True},  # 处理关系
        ],
    }
    out = ps._apply_edits(data, edits) # 调用 _apply_edits：执行对应业务步骤
    ids = {n["id"] for n in out["nodes"]} # 设定 ids：保存当前步骤处理结果
    assert ids == {"a", "c"} # 按业务契约完成当前步骤处理
    assert out["nodes"][0]["label"] == "改后A"  # 处理中文字段标签映射
    assert out["nodes"][0]["x"] == 12 # 按业务契约完成当前步骤处理
    assert any(n["id"] == "c" and n.get("manual") for n in out["nodes"]) # 调用 get：按键读取字段值
    assert out["links"] == [{"source": "a", "target": "c", # 按业务契约完成当前步骤处理
                             "relation": "manual", "manual": True}]  # 处理关系
    assert out["edited"] is True # 按业务契约完成当前步骤处理
