"""真实库智能问答验收脚本（M37）。

对真实条令知识库运行固定问题集，逐条核对意图、保真度、引用与关键事实，
输出可复现的验收结果，供演示与客户交付使用。
用法：backend 目录下 ../.venv/Scripts/python.exe ../scripts/evaluate_chat_real.py
"""
from __future__ import annotations  # 延迟注解求值

import json  # 输出 JSON 摘要
import sys  # 调整模块导入路径
from pathlib import Path  # 定位 backend 目录

ROOT = Path(__file__).resolve().parent.parent  # 项目根目录
sys.path.insert(0, str(ROOT / "backend"))  # 将 backend 加入导入路径

from app.db.session import SessionLocal  # 会话工厂
from app.domain.services import chat_service  # 问答服务

# (问题, 期望意图, 答案必须包含的关键真实片段)
CASES = [
    ("知识库一共有多少实例和关系？", "stats", ["知识实例共 333 条", "实例关系共 14292 条"]),  # 全库统计
    ("ADRP 1-03 有多少知识实例和关系？", "document", ["ADRP 1-03", "333 条", "美国陆军部"]),  # 文档维度
    ("ATP 3-21.21 的画像和生效日期是什么？", "document", ["ATP 3-21.21", "2016-03", "confirmed"]),  # 画像日期
    ("ADRP 1-03 里有哪些知识实例？", "document", ["知识实例包括", "force projection"]),  # 文档实例样本
    ("OV-5b 视图有多少真实投影实例和关系？", "view", ["OV-5b", "投影实例", "真实关系"]),  # 视图真实反馈
    ("AV-2 视图展示了什么数据？", "view", ["AV-2", "投影实例", "集成字典"]),  # 集成字典
    ("CV-4 视图有多少数据？", "view", ["CV-4", "0 条", "未生成演示数据"]),  # 空态诚实
    ("force projection 有哪些关系？", "link", ["—R01→", "ontology_edge:"]),  # 关系三元组+出处
    ("术语 movement and maneuver 的定义是什么？", "term", ["机动支援"]),  # 术语定义
    ("不存在的条令 JP 9-99 有多少实例？", "document", ["未找到文号", "JP 9-99"]),  # 明确拒答
]


def main() -> int:  # 执行验收
    uid = 1  # 默认管理员编号
    passed = 0  # 通过数
    results = []  # 明细
    with SessionLocal() as db:  # 真实库会话
        for q, intent, expects in CASES:  # 逐题执行
            d = chat_service.answer(db, user_id=uid, message=q)  # 真实问答
            content = d.get("content") or ""  # 回答文本
            missing = [x for x in expects if x not in content]  # 缺失关键事实
            ok = d.get("intent") == intent and d.get("fidelity") == 1.0 and not missing  # 综合判定
            passed += int(ok)  # 累计通过
            results.append({"question": q, "intent": d.get("intent"), "expectedIntent": intent,  # 明细
                            "fidelity": d.get("fidelity"), "citations": len(d.get("citations") or []),  # 引用
                            "missing": missing, "ok": ok, "answer": content[:220]})  # 回答摘要
            print(f"{'PASS' if ok else 'FAIL'} | {q} | intent={d.get('intent')} fidelity={d.get('fidelity')} missing={missing}")  # 输出
    db.commit()  # 提交会话消息
    print(f"\n通过 {passed}/{len(CASES)}")  # 汇总
    return 0 if passed == len(CASES) else 1  # 退出码


if __name__ == "__main__":  # 脚本入口
    raise SystemExit(main())  # 执行验收
