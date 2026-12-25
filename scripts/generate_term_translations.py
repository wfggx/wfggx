"""用真实翻译模型批量生成标准术语中文候选译名（M38）。

原则：
- 只用已接入的 Ollama/云模型真实推理，失败如实报错，绝不回退到臆造翻译；
- 译名写入 term_translation_candidate(status='draft')，不直接覆盖权威主名；
- 通过 --approve 人工确认后才回写 standard_term.canonical_zh，并保留来源留痕；
- 批量请求（每批 25 条）以控制耗时，输出严格 JSON 校验。

用法：
  python scripts/generate_term_translations.py --limit 100
  python scripts/generate_term_translations.py --approve
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import argparse  # 解析命令行参数
import json  # 解析模型输出
import re  # 校验中文译名
import sqlite3  # 读写真实库
import sys  # 注入后端模块路径
import urllib.request  # 调用 Ollama 原生批量接口
from pathlib import Path  # 处理路径

ROOT = Path(__file__).resolve().parents[1]  # 项目根目录
sys.path.insert(0, str(ROOT / "backend"))  # 引入后端包
from app.core.config import settings  # 读取 Ollama 模型与地址配置

DB = ROOT / "backend" / "data" / "kg_real.db"  # 真实知识库
BATCH = 25  # 每批翻译术语数


def has_cjk(s: str) -> bool:  # 判断是否含真实中文字符
    """判断是否含真实中文字符。"""
    return bool(re.search(r"[\u3400-\u9fff]", str(s or "")))  # 命中汉字即真中文


def clean_zh(s: str) -> str:  # 清洗模型译名并过滤噪声
    """清洗候选译名，剔除解释性文字与英文残留。"""
    s = str(s or "").strip().strip("\"'。.")  # 去引号与句点
    s = re.sub(r"^(?:中文|译名|翻译)[:：]\s*", "", s)  # 去前缀
    s = s.split("\n")[0].split("；")[0].strip()  # 仅取首行首句
    return s if has_cjk(s) and len(s) <= 24 and not re.search(r"[A-Za-z]{5,}", s) else ""  # 过滤噪声


def load_anchor_examples(conn: sqlite3.Connection) -> str:  # 读取权威双语锚点
    """抽取已确认权威英中对照，作为模型术语风格锚点。"""
    rows = conn.execute(  # 读取权威译名样本
        "SELECT canonical_en, canonical_zh FROM standard_term "
        "WHERE canonical_zh != canonical_en ORDER BY id LIMIT 30"  # 已确认中文
    ).fetchall()  # 取得样本
    return "\n".join(f"{en} = {zh}" for en, zh in rows)  # 拼接锚点文本


def ollama_batch(terms: list[str], anchors: str) -> list[str]:  # 调用真实 Ollama 批量翻译
    """调用本机 Ollama 批量翻译，返回与输入等长的候选译名列表。"""
    prompt = (  # 构造术语翻译提示词
        "你是军事条令术语翻译专家。请把下列美军军事术语逐条译为规范、简明的简体中文军语。\n"
        "要求：只输出 JSON 数组，元素顺序与输入完全一致，每项只写中文译名，不要解释、不要编号、不要英文。\n"
        "风格与权威对照保持一致，不得自造生僻词：\n" + anchors + "\n\n"
        "待译术语：\n" + json.dumps(terms, ensure_ascii=False) + "\n\n中文译名 JSON 数组："
    )  # 结束提示词
    base = settings.ollama_base_url.rstrip("/")  # 读取配置的基础地址
    if base.endswith("/v1"):  # 配置里是 OpenAI 兼容地址时还原原生根地址
        base = base[:-3]  # 去掉 /v1 后缀
    url = base + "/api/generate"  # 拼接 Ollama 原生生成端点
    body = json.dumps({  # 请求体
        "model": settings.ollama_model, "prompt": prompt,  # 模型与提示词
        "format": "json", "stream": False, "options": {"temperature": 0},  # 稳定 JSON 输出
    }).encode("utf-8")  # 编码请求
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})  # 构造请求
    with urllib.request.urlopen(req, timeout=180) as resp:  # 执行推理
        data = json.loads(resp.read().decode("utf-8"))  # 解析响应
    raw = str(data.get("response") or "")  # 取出模型输出
    parsed = json.loads(raw)  # 解析模型 JSON
    if isinstance(parsed, list):  # 数组格式：按位置对齐
        items = [str(x) for x in parsed]  # 转字符串
        if len(items) != len(terms):  # 长度不符不可错位使用
            raise ValueError(f"数组长度 {len(items)} 与输入 {len(terms)} 不符")  # 如实报错
        return items  # 返回译名列表
    if isinstance(parsed, dict):  # 对象格式：按术语键对齐
        out = []  # 初始化输出
        for term in terms:  # 逐条按原文取键
            val = parsed.get(term)  # 精确匹配
            if isinstance(val, list):  # 值为数组时取首项
                val = val[0] if val else ""  # 取首项
            out.append(str(val or ""))  # 缺失留空，绝不臆造
        if not any(out):  # 全部未命中说明格式异常
            raise ValueError(f"对象键与输入术语不匹配: {raw[:120]}")  # 如实报错
        return out  # 返回按输入对齐的译名列表
    raise ValueError(f"模型输出非 JSON 数组或对象: {raw[:120]}")  # 如实报错


def generate(conn: sqlite3.Connection, limit: int) -> dict:  # 生成 draft 译名候选
    """为缺少权威中文的术语生成候选译名入复核队列。"""
    rows = conn.execute(  # 筛选待译术语
        "SELECT t.term_code, t.canonical_en FROM standard_term t "
        "WHERE (t.canonical_zh IS NULL OR t.canonical_zh = '' OR t.canonical_zh = t.canonical_en) "
        "AND NOT EXISTS(SELECT 1 FROM term_translation_candidate c "
        "WHERE c.term_code=t.term_code AND c.status IN ('draft','approved')) "
        "ORDER BY t.id LIMIT ?", (limit,)  # 限量控制
    ).fetchall()  # 取得待译列表
    anchors = load_anchor_examples(conn)  # 读取权威对照锚点
    inserted = 0  # 入队计数
    for i in range(0, len(rows), BATCH):  # 分批推理
        chunk = rows[i:i + BATCH]  # 当前批次
        en_list = [r[1] for r in chunk]  # 英文术语列表
        try:  # 推理失败如实记录，不臆造
            zh_list = ollama_batch(en_list, anchors)  # 批量翻译
        except Exception as exc:  # noqa: BLE001 - 如实报错
            print(f"批次 {i // BATCH + 1} 失败: {exc}")  # 输出错误
            continue  # 继续下一批
        for (code, en), zh in zip(chunk, zh_list):  # 逐条入队
            clean = clean_zh(zh)  # 清洗译名
            if not clean:  # 质量不合格
                continue  # 跳过，不污染队列
            conn.execute(  # 写入候选译名
                "INSERT INTO term_translation_candidate"
                "(term_code,canonical_en,candidate_zh,channel,model,confidence,status,source_ref) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (code, en, clean, "ollama", settings.ollama_model, 0.7, "draft",
                 f"ollama:{settings.ollama_model} / batch-translation"),  # 来源留痕
            )  # 执行插入
            inserted += 1  # 累计
        conn.commit()  # 每批提交
        print(f"批次 {i // BATCH + 1}: 处理 {len(chunk)} / 入队 {inserted}")  # 进度
    return {"scanned": len(rows), "inserted": inserted}  # 返回统计


def approve(conn: sqlite3.Connection, limit: int) -> dict:  # 人工复核批准候选译名
    """人工批准后把候选译名回写权威主名，保留来源留痕。"""
    rows = conn.execute(  # 读取 draft 候选
        "SELECT c.id, c.term_code, c.candidate_zh, c.channel, c.model, c.source_ref, "
        "t.id AS tid, t.canonical_en, t.canonical_zh "
        "FROM term_translation_candidate c JOIN standard_term t ON t.term_code=c.term_code "
        "WHERE c.status='draft' AND t.canonical_zh=t.canonical_en ORDER BY c.id LIMIT ?", (limit,)
    ).fetchall()  # 取得候选
    approved = 0  # 批准计数
    for cid, code, zh, channel, model, sref, tid, en, old_zh in rows:  # 逐条批准
        conn.execute(  # 更新权威中文主名与来源
            "UPDATE standard_term SET canonical_zh=?, source_ref=source_ref || ' | 译名复核批准', "
            "source_authority=?, bilingual_anchor=? WHERE id=?",
            (zh, sref, json.dumps({"en": en, "zh": zh, "channel": channel, "model": model}, ensure_ascii=False), tid),  # 绑定参数
        )  # 执行更新
        conn.execute("UPDATE term_translation_candidate SET status='approved', reviewed_at=CURRENT_TIMESTAMP WHERE id=?", (cid,))  # 标记批准
        approved += 1  # 累计
    conn.commit()  # 提交
    return {"approved": approved}  # 返回统计


def main() -> None:  # 命令行入口
    """命令行入口。"""
    ap = argparse.ArgumentParser()  # 参数解析器
    ap.add_argument("--limit", type=int, default=100)  # 处理条数
    ap.add_argument("--approve", action="store_true")  # 人工批准模式
    args = ap.parse_args()  # 解析参数
    conn = sqlite3.connect(DB)  # 打开真实库
    result = approve(conn, args.limit) if args.approve else generate(conn, args.limit)  # 分支执行
    print("RESULT", json.dumps(result, ensure_ascii=False))  # 输出结果
    conn.close()  # 关闭连接


if __name__ == "__main__":  # 脚本入口
    main()  # 执行主流程
