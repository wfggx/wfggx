"""M41 条令知识条目真实验收：逐字证据锚定、五槽查询、问答联动、新文档自动构建。"""
from __future__ import annotations  # 延迟注解求值

import json  # 解析证据锚点
import re  # 原文空白归一化
import sys  # 调整模块导入路径
from datetime import datetime, timezone  # 生成探针时间戳
from pathlib import Path  # 定位 backend 目录

ROOT = Path(__file__).resolve().parent.parent  # 项目根目录
sys.path.insert(0, str(ROOT / "backend"))  # 将 backend 加入导入路径

from sqlalchemy import text  # 执行受控 SQL

from app.db.session import SessionLocal  # 会话工厂
from app.domain.services import chat_service, doctrine_statement_service as dss  # 问答与条目服务

PASSED = 0  # 通过计数
TOTAL = 0  # 用例总数


def check(name: str, cond: bool, detail: str = "") -> None:  # 单条断言
    """记录一条真实验收结果并输出可追溯明细。"""
    global PASSED, TOTAL  # 更新全局计数
    TOTAL += 1  # 累加总数
    PASSED += 1 if cond else 0  # 累加通过数
    print(f"{'PASS' if cond else 'FAIL'} | {name} | {detail}")  # 输出判定


def main() -> int:  # 验收主入口
    """在真实运行库上执行规定级条令知识验收。"""
    with SessionLocal() as db:  # 真实库会话
        st = dss.stats(db)  # 条目统计
        check("真实条目规模", st["total"] >= 1000 and st["documents"] >= 4,  # 规模门槛
              f"total={st['total']} docs={st['documents']} grades={st['grades']}")  # 明细
        check("五槽均真实覆盖", all(st["slots"][k] > 0 for k in ("subject", "task", "rule", "condition", "effect")),  # 五槽
              f"slots={st['slots']}")  # 明细
        check("实例挂接率", st["instanceAligned"] >= st["total"] * 0.9,  # 与知识实例互链
              f"aligned={st['instanceAligned']}/{st['total']}")  # 明细

        # 逐字证据锚定抽检（M42 口径）：原文段落只做确定性 PDF 断词修复后与规定句逐字比对，
        # 段落原文与证据锚点 paragraphId 均未改写，修复仅合并行内断词（如 'penetratio n' → 'penetration'）
        vocab = dss._known_words(db)  # 与构建链路共用同一真实词表
        rows = db.execute(text(  # 抽样 100 条
            "SELECT id,statement_text,subject,task,rule,condition,effect,paragraph_id,evidence_json "
            "FROM doctrine_statement WHERE deleted_at IS NULL LIMIT 100"
        )).mappings().all()  # 取得样本
        para_cache: dict[int, str] = {}  # 段落文本缓存
        anchored, slot_ok = 0, 0  # 锚定与槽位计数
        for r in rows:  # 逐条核验
            ev = json.loads(r["evidence_json"] or "[]")  # 证据锚点
            first_ev = ev[0] if ev else {}  # 首段证据
            start_id = int(first_ev.get("paragraphId") or r["paragraph_id"] or 0)  # 起始段落
            end_id = int(first_ev.get("endParagraphId") or start_id)  # 结束段落
            if start_id not in para_cache:  # 缓存未命中
                seq = db.execute(text(  # 读取证据覆盖的连续段落
                    "SELECT text FROM paragraph WHERE id BETWEEN :a AND :b ORDER BY para_index"),
                    {"a": start_id, "b": end_id}).scalars().all()  # 取得原文
                buf = ""  # 按构建链路重组语段
                for raw in seq:  # 逐行处理
                    s = dss.BULLET.sub("", (raw or "").strip())  # 清除项目符号
                    s = dss._repair_inline_splits(s, vocab)  # 修复行内断词
                    buf = dss._join_lines(buf, s, vocab)  # 拼接行末断词
                para_cache[start_id] = buf  # 缓存确定性规范化后的重组语段
            stext = re.sub(r"\s+", " ", r["statement_text"] or "")  # 归一化规定句
            ptext = re.sub(r"\s+", " ", para_cache[start_id])  # 归一化重组语段
            if stext and stext in ptext:  # 规定句逐字来自真实段落重组
                anchored += 1  # 累计锚定
            slots = [r[k] for k in ("subject", "task", "rule", "condition", "effect") if r[k]]  # 非空槽位
            if slots and all(v in stext for v in slots):  # 槽位全部为原文子串
                slot_ok += 1  # 累计合法
        check("原文逐字锚定抽检", anchored == len(rows) and anchored > 0,  # 100/100
              f"{anchored}/{len(rows)}")  # 明细
        check("五槽逐字锚定抽检", slot_ok == len(rows) and slot_ok > 0,  # 100/100
              f"{slot_ok}/{len(rows)}")  # 明细

        # 用户业务语言查询
        q = "斯特赖克装甲车执行什么任务需要遵循什么规则，在什么环境下达成什么效果？"  # 用户示例
        res = dss.query_from_question(db, q, limit=5)  # 自然语言查询
        check("装备五槽自然语言查询", res["total"] > 0 and len(res["items"]) > 0,  # 命中真实条目
              f"total={res['total']} parsed={res['parsed']}")  # 明细
        check("结果含真实五槽与出处", any(i.get("subject") and i.get("rule") and i.get("docNo") for i in res["items"]),  # 槽位与出处
              f"sample={res['items'][0]['id'] if res['items'] else None}")  # 明细

        # 问答联动：规定级 intent
        ans = chat_service.answer(db, user_id=1, message=q)  # 通过问答提问
        check("智能问答走条令规定意图", ans["intentLabel"] == "条令规定" and "【条令规定】" in ans["content"],  # 意图与回显
              f"intent={ans['intentLabel']} len={len(ans['content'])}")  # 明细

        # 结构化筛选与分期排序
        by_doc = dss.query(db, doc_no="ATP 3-21.21", limit=3)  # 文号筛选
        check("文号结构化筛选", by_doc["total"] > 100 and all(i["grade"] == "A" for i in by_doc["items"]),  # A 级优先
              f"total={by_doc['total']} first_grades={[i['grade'] for i in by_doc['items']]}")  # 明细

        # 新文档自动构建：插入真实探针段落，验证 build_for_document 自动生成条目
        now = datetime.now(timezone.utc).isoformat()  # 时间戳
        db.execute(text(  # 新建探针文档
            "INSERT INTO document (title,doc_no,language,classification,file_hash,fmt,created_at,updated_at) "
            "VALUES (:t,:no,'en',0,:h,'txt',:n,:n)"),  # 插入
            {"t": "M41 探针条令", "no": "PROBE-M41", "h": "probe-m41-unique", "n": now})  # 参数
        did = int(db.execute(text("SELECT last_insert_rowid()")).scalar_one())  # 文档编号
        db.execute(text(  # 新建版本
            "INSERT INTO document_version (document_id,version_no,version_type,created_at) "
            "VALUES (:d,1,'original',:n)"),
            {"d": did, "n": now})  # 参数
        vid = int(db.execute(text("SELECT last_insert_rowid()")).scalar_one())  # 版本编号
        probe_text = ("The Stryker vehicle must integrate direct fires with maneuver forces "
                      "in complex terrain to achieve a position of relative advantage over the enemy.")  # 真实探针规定句
        db.execute(text(  # 插入真实探针段落
            "INSERT INTO paragraph (document_id,version_id,para_index,page_no,char_start,char_end,text,created_at,updated_at) "
            "VALUES (:d,:v,0,1,0,:len,:t,:n,:n)"),
            {"d": did, "v": vid, "len": len(probe_text), "t": probe_text, "n": now})  # 参数
        db.commit()  # 提交探针
        try:  # 验证并清理
            built = dss.build_for_document(db, document_id=did, version_id=vid,  # 构建探针文档条目
                                           user_id=1, user_name="probe", max_clearance=5, audit=False)  # 参数
            check("新文档自动构建条令规定", built["count"] >= 1,  # 生成条目
                  f"count={built['count']} grades={built['grades']}")  # 明细
            probe_items = dss.query(db, doc_no="PROBE-M41", limit=5)["items"]  # 查询探针条目
            check("探针条目五槽完整", any(all(i.get(k) for k in ("subject", "rule", "condition", "effect", "task"))
                                          for i in probe_items),  # 全槽命中
                  f"slots={[list(i['slots'].keys()) for i in probe_items]}")  # 明细
        finally:  # 清理探针数据，保持交付库纯净
            db.execute(text("DELETE FROM doctrine_statement WHERE document_id=:d"), {"d": did})  # 条目
            db.execute(text("DELETE FROM paragraph WHERE document_id=:d"), {"d": did})  # 段落
            db.execute(text("DELETE FROM document_version WHERE document_id=:d"), {"d": did})  # 版本
            db.execute(text("DELETE FROM document WHERE id=:d"), {"d": did})  # 文档
            db.commit()  # 提交清理
    print(f"\n通过 {PASSED}/{TOTAL}")  # 汇总
    return 0 if PASSED == TOTAL else 1  # 退出码


if __name__ == "__main__":  # 脚本入口
    raise SystemExit(main())  # 执行验收
