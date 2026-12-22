"""视图/语义网编辑「实例数据校核」闸门单测。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力
from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.core.errors import ContractViolationError  # noqa: E402
from app.db.migrate import migrate  # noqa: E402
from app.domain.services import view_edit_validation as vad  # noqa: E402


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(tmp_path): # 调用 db：执行对应业务步骤
    path = tmp_path / "edit_validation_test.db" # 设定 path：保存当前步骤处理结果
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(engine) # 调用 migrate：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    # 造最小真实数据（补齐 NOT NULL 列）
    s.execute(text("INSERT INTO ontology_node(id,code,iri,label_zh,layer,created_at) "
                   "VALUES(1,'T-1','kg:T-1','测试本体','L1','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "  # 处理本体节点锚点、抽取通道、创建时间、更新时间、知识实例
                   "VALUES(1,1,'测试实例','llm','2026-01-01','2026-01-01')"))  # 执行调用：大模型通道
    s.execute(text("INSERT INTO term(id,source,canonical,created_at,updated_at) "  # 处理创建时间、更新时间、运行术语库
                   "VALUES(1,'seed','测试术语','2026-01-01','2026-01-01')"))  # 执行调用：初始化数据
    s.execute(text("INSERT INTO domain_ontology_task(task_code,level,title_zh,title_en,created_at,updated_at) "  # 处理创建时间、更新时间、ART 任务码
                   "VALUES('9.9',1,'测试任务','Test Task','2026-01-01','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库
    yield s  # 处理yield s
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤


def _node(nid, **kw): # 调用 _node：执行对应业务步骤
    d = {"nodeId": nid, "x": 10, "y": 20, "label": kw.pop("label", nid)}  # 设定 d：中文字段标签映射
    d.update(kw) # 调用 update：更新已有记录
    return d # 返回当前计算或渲染结果


def test_valid_demo_edits_pass(db): # 调用 test_valid_demo_edits_pass：执行对应业务步骤
    nodes = [_node("a1"), _node("a2"), _node("manual:x1", label="手工节点")]  # 设定 nodes：中文字段标签映射
    edges = [{"source": "a1", "target": "a2", "relation": "data_flow"}]  # 设定 edges：关系
    res = vad.validate_edits(db, nodes, edges) # 调用 validate_edits：执行对应业务步骤
    assert res.conforms, [v.message_zh for v in res.violations]  # 处理校核违规项、七要素合规校验


def test_valid_real_refs_pass(db): # 调用 test_valid_real_refs_pass：执行对应业务步骤
    nodes = [_node("i1"), _node("i:1"), _node("o:1"), _node("t:1"), _node("task:9.9")]  # 设定 nodes：任务要素
    res = vad.validate_edits(db, nodes, []) # 调用 validate_edits：执行对应业务步骤
    assert res.conforms, [v.message_zh for v in res.violations]  # 处理校核违规项、七要素合规校验


def test_missing_instance_rejected(db): # 调用 test_missing_instance_rejected：执行对应业务步骤
    nodes = [_node("i99999")] # 调用 _node：执行对应业务步骤
    res = vad.validate_edits(db, nodes, []) # 调用 validate_edits：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V5" and "实例不存在" in v.message_zh for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_missing_task_rejected(db): # 调用 test_missing_task_rejected：执行对应业务步骤
    nodes = [_node("task:99.99")]  # 设定 nodes：任务要素
    res = vad.validate_edits(db, nodes, []) # 调用 validate_edits：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V5" and "任务不存在" in v.message_zh for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_self_loop_rejected(db): # 调用 test_self_loop_rejected：执行对应业务步骤
    nodes = [_node("a1")] # 调用 _node：执行对应业务步骤
    edges = [{"source": "a1", "target": "a1"}] # 设定 edges：保存当前步骤处理结果
    res = vad.validate_edits(db, nodes, edges) # 调用 validate_edits：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V2" for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_dangling_edge_rejected(db): # 调用 test_dangling_edge_rejected：执行对应业务步骤
    nodes = [_node("a1")] # 调用 _node：执行对应业务步骤
    edges = [{"source": "a1", "target": "ghost"}] # 设定 edges：保存当前步骤处理结果
    res = vad.validate_edits(db, nodes, edges) # 调用 validate_edits：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V3" for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_deleted_node_referenced_rejected(db): # 调用 test_deleted_node_referenced_rejected：执行对应业务步骤
    nodes = [_node("a1", deleted=True), _node("a2")] # 调用 _node：执行对应业务步骤
    edges = [{"source": "a1", "target": "a2"}] # 设定 edges：保存当前步骤处理结果
    res = vad.validate_edits(db, nodes, edges) # 调用 validate_edits：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V4" for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_bad_coordinate_rejected(db): # 调用 test_bad_coordinate_rejected：执行对应业务步骤
    nodes = [_node("a1", x="abc")] # 调用 _node：执行对应业务步骤
    res = vad.validate_edits(db, nodes, []) # 调用 validate_edits：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V1" for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_manual_node_without_label_rejected(db): # 调用 test_manual_node_without_label_rejected：执行对应业务步骤
    nodes = [_node("manual:x", label="")]  # 设定 nodes：中文字段标签映射
    res = vad.validate_edits(db, nodes, []) # 调用 validate_edits：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V6" for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_validate_or_raise(db): # 调用 test_validate_or_raise：执行对应业务步骤
    with pytest.raises(ContractViolationError) as ei:  # 上下文管理：自动获取并释放资源
        vad.validate_or_raise(db, [_node("i88888")], []) # 调用 _node：执行对应业务步骤
    assert ei.value.code == 42200  # 处理编码
    assert ei.value.violations  # 处理校核违规项


def _bind(db, view_code, node_id, object_type, object_id):  # 定义 _bind：DoDAF 视图码
    db.execute(text(  # 执行数据库：按业务条件操作真实数据
        "INSERT INTO view_node_binding(view_code,node_id,object_type,object_id,object_label,"  # 处理DoDAF 视图码
        "created_at,updated_at) VALUES(:c,:n,:ot,:oid,:ol,:ca,:ua)"  # 处理创建时间、更新时间
    ), {"c": view_code, "n": node_id, "ot": object_type, "oid": object_id,  # 处理DoDAF 视图码
        "ol": "测试", "ca": "2026-01-01", "ua": "2026-01-01"}) # 映射 ol → 测试", "ca": "2026-01-01", "ua": "2026-01-01"})，用于筛选与中文展示
    db.commit()  # 提交事务，使本次变更与审计记录原子落库


def test_unbound_node_rejected_when_view_code_given(db): # 调用 test_unbound_node_rejected_when_view_code_given：执行对应业务步骤
    res = vad.validate_edits(db, [_node("row:任务")], [], "CV-5") # 调用 _node：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V10" for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_bound_instance_passes_with_warnings(db): # 调用 test_bound_instance_passes_with_warnings：执行对应业务步骤
    _bind(db, "CV-5", "row:任务", "instance", 1)  # 执行调用：知识实例
    nodes = [_node("row:任务", label="测试实例", labelEn="Test", definition="定义")]  # 设定 nodes：权威定义、英文标签、中文字段标签映射
    res = vad.validate_edits(db, nodes, [], "CV-5") # 调用 validate_edits：执行对应业务步骤
    assert res.conforms, [v.message_zh for v in res.violations]  # 处理校核违规项、七要素合规校验
    assert any(v.rule == "V8" and v.severity == "warning" for v in res.violations)  # 无证据


def test_duplicate_label_different_instance_rejected(db): # 调用 test_duplicate_label_different_instance_rejected：执行对应业务步骤
    db.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "  # 写入数据库：本体节点锚点、抽取通道、创建时间、更新时间、知识实例
                    "VALUES(2,1,'测试实例','llm','2026-01-01','2026-01-01')"))  # 执行调用：大模型通道
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    _bind(db, "CV-5", "row:a", "instance", 1)  # 执行调用：知识实例
    _bind(db, "CV-5", "row:b", "instance", 2)  # 执行调用：知识实例
    nodes = [_node("row:a", label="测试实例", labelEn="A", definition="A"),  # 设定 nodes：权威定义、英文标签、中文字段标签映射
             _node("row:b", label="测试实例", labelEn="B", definition="B")]  # 设定 中文字段标签映射：权威定义、英文标签
    res = vad.validate_edits(db, nodes, [], "CV-5") # 调用 validate_edits：执行对应业务步骤
    assert not res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V9" for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_invalid_edge_endpoint_pair_is_warning(db): # 调用 test_invalid_edge_endpoint_pair_is_warning：执行对应业务步骤
    _bind(db, "CV-5", "row:t", "term", 1)  # 执行调用：运行术语库
    nodes = [_node("row:t", label="测试术语"), _node("task:9.9", label="测试任务")]  # 设定 nodes：中文字段标签映射、任务要素
    edges = [{"source": "row:t", "target": "task:9.9", "relation": "manual"}]  # 设定 edges：关系、任务要素
    res = vad.validate_edits(db, nodes, edges, "CV-5") # 调用 validate_edits：执行对应业务步骤
    assert res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V9" and v.severity == "warning" for v in res.violations)  # 执行调用：校核违规项、规则通道


def test_cross_version_property_mismatch_is_warning(db): # 调用 test_cross_version_property_mismatch_is_warning：执行对应业务步骤
    db.execute(text("INSERT INTO document(id,title,doc_no,revision_no,file_hash,fmt,created_at,updated_at) "  # 写入数据库：版本号、创建时间、更新时间、浏览器文档对象、标题
                    "VALUES(1,'条令','FM 1-1','REV-A','hash-1','txt','2026-01-01','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO document_version(id,document_id,version_no,version_type,created_at) "  # 写入数据库：文档版本表、文档归属、创建时间
                    "VALUES(1,1,1,'original','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("UPDATE instance SET version_id=1,label_en='EN-A',definition='定义A' WHERE id=1"))  # 写入数据库：版本归属、权威定义、知识实例、英文标签
    db.execute(text("INSERT INTO instance(id,ontology_node_id,label,label_en,definition,version_id,"  # 写入数据库：本体节点锚点、版本归属、权威定义、知识实例、英文标签
                    "source_channel,created_at,updated_at) "  # 处理抽取通道、创建时间、更新时间
                    "VALUES(3,1,'测试实例','EN-B','定义B',1,'llm','2026-01-01','2026-01-01')"))  # 执行调用：大模型通道
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    _bind(db, "CV-5", "row:a", "instance", 1)  # 执行调用：知识实例
    nodes = [_node("row:a", label="测试实例", labelEn="EN-A", definition="定义A")]  # 设定 nodes：权威定义、英文标签、中文字段标签映射
    res = vad.validate_edits(db, nodes, [], "CV-5") # 调用 validate_edits：执行对应业务步骤
    assert res.conforms  # 处理七要素合规校验
    assert any(v.rule == "V11" and v.severity == "warning" for v in res.violations)  # 执行调用：校核违规项、规则通道
