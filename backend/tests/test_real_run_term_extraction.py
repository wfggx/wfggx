"""真实演练回归：术语定向抽取须以中文主名 + 英文别名双 surface 命中英文原文。

缺陷背景：M14 将术语主名称统一为中文后，_load_terms_for_extraction 仅以中文
canonical 作为 surface，去英文条令原文做正则匹配必然 0 命中。修复后需同时
纳入 label_en，并在英文段落上真正命中。
"""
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


def _seed_zh_en_term(s, canonical, label_en):  # 定义 _seed_zh_en_term：英文标签
    from app.infrastructure.repositories import capabilities_repo as repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
    return repo.create_term(s, canonical=canonical, language="zh", definition=None,  # 返回权威定义，作为本步骤输出
                            domain="Activity", classification=0, alts=[], user_id=1,  # 设定 领域来源：密级、操作人标识
                            label_en=label_en, workflow_status="confirmed", source="seed")  # 设定 英文标签：英文标签、初始化数据


def test_explicit_chinese_term_includes_english_surface(db): # 调用 test_explicit_chinese_term_includes_english_surface：执行对应业务步骤
    from app.domain.services import capabilities_service as svc  # 引入 app.domain.services：能力服务

    s, _ = db # 传入 s, _ 参数
    _seed_zh_en_term(s, "联合部队", "joint force") # 按业务契约完成当前步骤处理
    # 显式传中文主名，应从术语库补全英文别名 surface
    defs = svc._load_terms_for_extraction(s, ["联合部队"], max_clearance=3)
    surfaces = {d["surface"] for d in defs} # 设定 surfaces：保存当前步骤处理结果
    assert "联合部队" in surfaces # 按业务契约完成当前步骤处理
    assert any(d["surface"].lower() == "joint force" for d in defs), surfaces # 调用 lower：执行对应业务步骤
    # 映射到同一 canonical
    assert all(d["canonical"] == "联合部队" for d in defs)


def test_english_surface_hits_english_paragraph(db): # 调用 test_english_surface_hits_english_paragraph：执行对应业务步骤
    from app.domain.services import capabilities_service as svc  # 引入 app.domain.services：能力服务
    import re  # 引入 re：提供本模块所需的基础能力

    s, _ = db # 传入 s, _ 参数
    _seed_zh_en_term(s, "目标", "objective") # 按业务契约完成当前步骤处理
    defs = svc._load_terms_for_extraction(s, ["目标"], max_clearance=3)  # 设定 defs：最高密级权限
    en_surfaces = [d["surface"] for d in defs if not re.search(r"[\u4e00-\u9fff]", d["surface"])] # 调用 search：执行对应业务步骤
    assert "objective" in [x.lower() for x in en_surfaces], en_surfaces # 调用 lower：执行对应业务步骤
    paragraph = "The commander must achieve the objective before the operation ends." # 设定 paragraph：保存当前步骤处理结果
    hits = sum(1 for sf in en_surfaces # 调用 sum：执行对应业务步骤
               for _ in re.finditer(re.escape(sf), paragraph, re.IGNORECASE))  # 遍历处理：_ in re.finditer(re.escape(sf), paragraph, r，逐项执行下方逻辑
    assert hits >= 1 # 按业务契约完成当前步骤处理


def test_full_load_deduplicates_and_includes_english(db): # 调用 test_full_load_deduplicates_and_includes_english：执行对应业务步骤
    from app.domain.services import capabilities_service as svc  # 引入 app.domain.services：能力服务

    s, _ = db # 传入 s, _ 参数
    _seed_zh_en_term(s, "联合部队指挥官", "joint force commander") # 按业务契约完成当前步骤处理
    defs = svc._load_terms_for_extraction(s, [], max_clearance=3)  # 设定 defs：最高密级权限
    pairs = [(d["surface"].lower(), d["canonical"]) for d in defs] # 调用 lower：执行对应业务步骤
    assert len(pairs) == len(set(pairs)), "surface/canonical 组合不应重复" # 调用 set：设定字段值
    assert any(d["surface"].lower() == "joint force commander" for d in defs) # 调用 lower：执行对应业务步骤
