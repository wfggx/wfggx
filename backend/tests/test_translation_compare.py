"""译文逐段对照仓储单测。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力
from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.db.migrate import migrate  # noqa: E402
from app.infrastructure.repositories.translation_repo import (  # noqa: E402
    compare_segments, upsert_translation, # 按业务契约完成当前步骤处理
)


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(tmp_path): # 调用 db：执行对应业务步骤
    engine = create_engine(f"sqlite:///{tmp_path / 'transcmp.db'}", # 调用 create_engine：执行对应业务步骤
                           connect_args={"check_same_thread": False}) # 设定 connect_args：保存当前步骤处理结果
    migrate(engine) # 调用 migrate：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document(id,title,doc_no,file_hash,fmt,classification,created_at,updated_at) "  # 处理密级、创建时间、更新时间、浏览器文档对象、标题
        "VALUES(1,'条令A','FM 1','h1','txt',0,'2026-01-01','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document_version(id,document_id,version_no,version_type,language,created_at) "  # 处理文档版本表、文档归属、创建时间
        "VALUES(1,1,1,'original','en','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    for i in (1, 2, 3):  # 遍历处理：i in (1, 2, 3):，逐项执行下方逻辑
        s.execute(text( # 调用 text：执行对应业务步骤
            "INSERT INTO paragraph(id,document_id,version_id,page_no,para_index,text,"  # 处理文档归属、版本归属
            "char_start,char_end,created_at,updated_at) "  # 处理字符起始偏移、创建时间、更新时间、字符结束偏移
            "VALUES(:i,1,1,1,:i,:t,:cs,:ce,'2026-01-01','2026-01-01')"), # 调用 VALUES：执行对应业务步骤
            {"i": i, "t": f"source paragraph {i}", "cs": i * 10, "ce": i * 10 + 9}) # 按业务契约完成当前步骤处理
    s.commit() # 调用 commit：提交事务落库
    yield s  # 处理yield s
    s.close(); engine.dispose() # 调用 dispose：执行对应业务步骤


def test_compare_includes_missing_translation(db): # 调用 test_compare_includes_missing_translation：执行对应业务步骤
    items, total = compare_segments(db, 1, "zh", 50, 0, 3)  # 设定 数据条目、总条数：数据条目、总条数
    assert total == 3 and len(items) == 3  # 处理数据条目、总条数
    assert all(it["status"] == "missing" for it in items)  # 执行调用：状态、数据条目
    assert all(it["translatedText"] is None for it in items)  # 执行调用：数据条目
    assert items[0]["sourceText"] == "source paragraph 1"  # 处理数据条目


def test_compare_aligns_by_para_id(db): # 调用 test_compare_aligns_by_para_id：执行对应业务步骤
    upsert_translation( # 按业务契约完成当前步骤处理
        db, document_id=1, version_id=1, para_id=2, source_lang="en", target_lang="zh",  # 设定 文档归属：版本归属
        source_text="source paragraph 2", translated_text="第二段译文", method="rule",  # 设定 source_text：规则通道
        confidence=0.6, user_id=1,  # 设定 置信度：操作人标识
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    items, total = compare_segments(db, 1, "zh", 50, 0, 3)  # 设定 数据条目、总条数：数据条目、总条数
    assert total == 3  # 处理总条数
    by_para = {it["paraId"]: it for it in items}  # 设定 by_para：数据条目
    assert by_para[2]["translatedText"] == "第二段译文" # 按业务契约完成当前步骤处理
    assert by_para[2]["status"] == "draft"  # 处理状态、草稿
    assert by_para[2]["translationId"] > 0 # 按业务契约完成当前步骤处理
    assert by_para[1]["status"] == "missing"  # 处理状态


def test_compare_language_and_clearance(db): # 调用 test_compare_language_and_clearance：执行对应业务步骤
    upsert_translation( # 按业务契约完成当前步骤处理
        db, document_id=1, version_id=1, para_id=1, source_lang="en", target_lang="zh",  # 设定 文档归属：版本归属
        source_text="source paragraph 1", translated_text="译文", method="rule",  # 设定 source_text：规则通道
        confidence=0.6, user_id=1,  # 设定 置信度：操作人标识
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    zh, _ = compare_segments(db, 1, "zh", 50, 0, 3) # 调用 compare_segments：执行对应业务步骤
    en, _ = compare_segments(db, 1, "en", 50, 0, 3) # 调用 compare_segments：执行对应业务步骤
    assert zh[0]["translatedText"] == "译文" # 按业务契约完成当前步骤处理
    assert en[0]["status"] == "missing"  # 处理状态
    # 文档密级 0，任何 max_clearance 都可见
    assert len(compare_segments(db, 1, "zh", 50, 0, 0)[0]) == 3
