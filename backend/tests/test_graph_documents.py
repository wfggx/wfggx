"""图谱按文档筛选：文档清单 + 节点携带文档标识。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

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
from app.infrastructure.repositories.graph_repo import graph_data, graph_documents  # 引入 app.infrastructure.repositories.graph_repo：提供本模块所需的基础能力


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(): # 调用 db：执行对应业务步骤
    fd, path = tempfile.mkstemp(suffix=".db") # 调用 mkstemp：执行对应业务步骤
    os.close(fd) # 调用 close：执行对应业务步骤
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(engine) # 调用 migrate：执行对应业务步骤
    seed_all(engine) # 调用 seed_all：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    yield s  # 处理yield s
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        os.unlink(path) # 调用 unlink：执行对应业务步骤
    except OSError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        pass  # 处理pass


def _make_doc_instance(db, doc_id: int, version_id: int, label: str):  # 定义 _make_doc_instance：版本归属、中文字段标签映射
    db.execute(text(  # 执行数据库：按业务条件操作真实数据
        "INSERT OR IGNORE INTO document(id,title,doc_no,file_hash,fmt,classification,created_at,updated_at) "  # 处理密级、创建时间、更新时间、浏览器文档对象、标题
        "VALUES(:id,:t,:n,:h,'txt',0,'2026-01-01','2026-01-01')"), # 调用 VALUES：执行对应业务步骤
        {"id": doc_id, "t": f"条令{doc_id}", "n": f"FM {doc_id}", "h": f"h{doc_id}"}) # 按业务契约完成当前步骤处理
    db.execute(text(  # 执行数据库：按业务条件操作真实数据
        "INSERT OR IGNORE INTO document_version(id,document_id,version_no,version_type,language,created_at) "  # 处理文档版本表、文档归属、创建时间
        "VALUES(:v,:d,1,'original','en','2026-01-01')"), {"v": version_id, "d": doc_id})  # 执行调用：版本归属
    db.execute(text(  # 执行数据库：按业务条件操作真实数据
        "INSERT INTO instance(id,ontology_node_id,label,source_channel,confidence,classification,"  # 处理本体节点锚点、密级、抽取通道、置信度、知识实例
        "lifecycle_state,version_id,created_at,updated_at) "  # 处理版本归属、创建时间、更新时间
        "VALUES(:id,1,:lab,'llm',0.9,0,'approved',:v,'2026-01-01','2026-01-01')"),  # 处理大模型通道
        {"id": 90000 + doc_id, "lab": label, "v": version_id})  # 处理版本归属、中文字段标签映射
    db.commit()  # 提交事务，使本次变更与审计记录原子落库


def test_graph_documents_lists_only_docs_with_instances(db): # 调用 test_graph_documents_lists_only_docs_with_instances：执行对应业务步骤
    docs = graph_documents(db, max_clearance=3)  # 设定 docs：最高密级权限
    assert isinstance(docs, list) # 调用 isinstance：校验对象类型
    assert all("documentId" in d and "instanceCount" in d for d in docs)  # 执行调用：文档标识
    assert all(d["instanceCount"] > 0 for d in docs) # 调用 all：执行对应业务步骤

    _make_doc_instance(db, 901, 901, "测试实例A") # 按业务契约完成当前步骤处理
    _make_doc_instance(db, 902, 902, "测试实例B") # 按业务契约完成当前步骤处理
    docs = graph_documents(db, max_clearance=3)  # 设定 docs：最高密级权限
    by_id = {d["documentId"]: d for d in docs}  # 设定 by_id：文档标识
    assert 901 in by_id and 902 in by_id # 按业务契约完成当前步骤处理
    assert by_id[901]["documentTitle"] == "条令901" # 按业务契约完成当前步骤处理
    assert by_id[901]["instanceCount"] >= 1 # 按业务契约完成当前步骤处理


def test_instance_nodes_carry_document_id(db): # 调用 test_instance_nodes_carry_document_id：执行对应业务步骤
    _make_doc_instance(db, 903, 903, "文档标识测试实例") # 按业务契约完成当前步骤处理
    data = graph_data(db, max_clearance=3, domain=None, view_code=None, layer=None,  # 设定 data：最高密级权限、DoDAF 视图码、领域来源
                      keyword=None, max_nodes=1000, task_code=None, max_tasks=120)  # 设定 keyword：ART 任务码
    inst = [n for n in data["nodes"] if n["kind"] == "instance" and n.get("refId") == 90000 + 903]  # 设定 inst：知识实例
    assert len(inst) == 1 # 调用 len：获取集合长度
    assert inst[0]["documentId"] == 903  # 处理文档标识
    assert inst[0]["documentTitle"] == "条令903" # 按业务契约完成当前步骤处理


def test_graph_data_document_filter(db): # 调用 test_graph_data_document_filter：执行对应业务步骤
    _make_doc_instance(db, 904, 904, "文档过滤实例X") # 按业务契约完成当前步骤处理
    _make_doc_instance(db, 905, 905, "文档过滤实例Y") # 按业务契约完成当前步骤处理
    data = graph_data(db, max_clearance=3, domain=None, view_code=None, layer=None,  # 设定 data：最高密级权限、DoDAF 视图码、领域来源
                      keyword=None, max_nodes=1000, task_code=None, max_tasks=120,  # 设定 keyword：ART 任务码
                      document_id=904)  # 设定 文档归属：文档归属
    inst = [n for n in data["nodes"] if n["kind"] == "instance"]  # 设定 inst：知识实例
    assert inst # 按业务契约完成当前步骤处理
    assert all(n.get("documentId") == 904 for n in inst)  # 执行调用：文档标识
    assert not any(n.get("refId") == 90000 + 905 for n in inst) # 调用 get：按键读取字段值
