"""开源英汉军语对照采集与权威中文译名回填（M38）。

原则：
- 只从可核验的开源网页采集真实英汉对照，记录来源 URL；
- 只采纳与 standard_term.canonical_en 归一精确匹配的术语，绝不模糊猜测；
- 只回填 canonical_zh 当前无真实中文译名的条目，不覆盖已有权威译名；
- 冲突译名（同一英文有多个不同中文）不自动采纳，留待人工复核。

用法：
  python scripts/import_open_glossary.py --dry-run
  python scripts/import_open_glossary.py
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import argparse  # 解析命令行参数
import html  # 反转义网页实体
import json  # 序列化采集结果
import re  # 解析标记文本
import sqlite3  # 直接读写真实库与来源留痕
import urllib.request  # 读取开源词表
from collections import defaultdict  # 汇总多来源译名
from pathlib import Path  # 处理文件路径

ROOT = Path(__file__).resolve().parents[1]  # 项目根目录
DB = ROOT / "backend" / "data" / "kg_real.db"  # 真实知识库
OUT = ROOT / "backend" / "data" / "open_glossary_zh.json"  # 可核验采集留痕

SOURCES = [  # 可核验开源英汉军语对照来源
    "https://raw.githubusercontent.com/Pig9013/wargame-translation/main/glossary/TCS_Terminology_DB.md",  # TCS 专业名词对照库
    "http://termbox.lingosail.com/share/detail?shareId=243",  # 专业术语/军事术语（中英）
    "http://www.rfanyi.com/index.php?a=show&c=index&catid=166&id=1318&m=content",  # 军事专业术语表
]


def norm(s: str) -> str:
    """归一英文术语键：小写、压缩空白、去首尾标点。"""
    return re.sub(r"\s+", " ", str(s or "").strip().lower()).strip(" .;:，。")  # 返回归一键


def has_cjk(s: str) -> bool:
    """判断译名是否含真实汉字。"""
    return bool(re.search(r"[\u3400-\u9fff]", str(s or "")))  # 命中汉字即真中文


def clean_en(s: str) -> str:
    """清洗英文条目，剔除括号缩写附注与噪声。"""
    s = html.unescape(re.sub(r"<[^>]+>", "", str(s or "")))  # 去标签与实体
    s = re.sub(r"\([^)]*\)", "", s).strip()  # 去括号附注
    s = re.sub(r"\s+", " ", s)  # 压缩空白
    return s if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\s\-/&.'’+]*", s) else ""  # 仅保留纯英文术语


def clean_zh(s: str) -> str:
    """清洗中文译名，剔除备注与多义斜杠。"""
    s = html.unescape(re.sub(r"<[^>]+>", "", str(s or ""))).strip()  # 去标签与实体
    s = re.split(r"[/;；,，]", s)[0].strip()  # 多译法取首项，避免歧义
    s = re.sub(r"^(?:\([A-Za-z0-9]+\)\s*)+", "", s).strip()  # 去首部英文缩写注释如 (AO)
    return s if has_cjk(s) and len(s) <= 24 and not re.search(r"[A-Za-z]{4,}", s) else ""  # 过滤噪声


def fetch(url: str) -> str:
    """抓取开源词表原文，失败如实抛出。"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})  # 构造请求
    with urllib.request.urlopen(req, timeout=20) as resp:  # 打开连接
        return resp.read().decode("utf-8", errors="ignore")  # 返回文本


def parse_source(url: str, text: str) -> list[tuple[str, str]]:
    """按来源格式解析英汉对照条目。"""
    pairs: list[tuple[str, str]] = []  # 结果列表
    if url.endswith(".md"):  # Markdown 表格
        for line in text.splitlines():  # 逐行
            parts = [p.strip() for p in line.strip().strip("|").split("|")]  # 拆分列
            if len(parts) >= 2:  # 至少两列
                en, zh = clean_en(parts[0]), clean_zh(parts[1])  # 清洗
                if en and zh:  # 有效条目
                    pairs.append((en, zh))  # 收集
    else:  # HTML 表格：兼容「中文在前」与「英文在前」两种列序
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S | re.I):  # 遍历表格行
            cells = [clean_en(c) or clean_zh(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]  # 粗分类
            tds = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]  # 原始单元格
            if len(tds) < 2:  # 列不足
                continue  # 跳过
            c0, c1 = clean_en(tds[0]), clean_zh(tds[0])  # 第一列双判
            d0, d1 = clean_en(tds[1]), clean_zh(tds[1])  # 第二列双判
            if c0 and d1:  # 英文在前
                pairs.append((c0, d1))  # 收集
            elif c1 and d0:  # 中文在前
                pairs.append((d0, c1))  # 收集
            _ = cells  # 保持解析一致性
    return pairs  # 返回对照条目


def collect() -> dict[str, dict]:
    """采集全部开源对照，按英文归一键汇总来源与冲突。"""
    bucket: dict[str, dict] = defaultdict(lambda: {"translations": [], "sources": []})  # 汇总桶
    for url in SOURCES:  # 遍历来源
        text = fetch(url)  # 抓取
        for en, zh in parse_source(url, text):  # 解析条目
            key = norm(en)  # 归一英文
            if not key:  # 跳过空键
                continue  # 继续
            rec = bucket[key]  # 取得桶
            if zh not in rec["translations"]:  # 去重同译名
                rec["translations"].append(zh)  # 记录译名
            if url not in rec["sources"]:  # 去重来源
                rec["sources"].append(url)  # 记录来源
    return dict(bucket)  # 返回结果


def main() -> None:
    """执行采集、精确匹配与权威译名回填。"""
    ap = argparse.ArgumentParser()  # 参数解析器
    ap.add_argument("--dry-run", action="store_true")  # 仅统计不写库
    args = ap.parse_args()  # 解析参数
    glossary = collect()  # 采集开源对照
    conn = sqlite3.connect(DB)  # 打开真实库
    rows = conn.execute(  # 读取待补译名术语
        "SELECT id, term_code, canonical_en, canonical_zh FROM standard_term"
    ).fetchall()  # 取得全部标准术语
    matched, conflicts, writable = 0, 0, []  # 统计计数
    for tid, code, en, zh in rows:  # 逐条匹配
        key = norm(en or "")  # 归一英文主名
        item = glossary.get(key)  # 查开源对照
        if not item:  # 未精确命中
            continue  # 跳过
        matched += 1  # 累计精确命中
        if has_cjk(zh or ""):  # 已有权威中文，绝不覆盖
            continue  # 跳过
        if len(item["translations"]) != 1:  # 多来源译名冲突，不自动采纳
            conflicts += 1  # 记录冲突
            continue  # 跳过
        writable.append((item["translations"][0], json.dumps(item["sources"], ensure_ascii=False), tid, code, en))  # 准备回填
    print(f"开源对照条目={len(glossary)} 精确命中标准术语={matched} 冲突待复核={conflicts} 可回填={len(writable)}")  # 输出统计
    for zh, src, tid, code, en in writable[:12]:  # 展示样本
        print(f"  {code} {en} -> {zh} | {src[:60]}")  # 单条样本
    OUT.write_text(json.dumps({k: v for k, v in glossary.items()}, ensure_ascii=False, indent=1), encoding="utf-8")  # 落盘留痕
    if args.dry_run:  # 仅统计
        return  # 退出
    for zh, src, tid, code, en in writable:  # 写入权威中文译名
        conn.execute(  # 回填中文主名与来源留痕
            "UPDATE standard_term SET canonical_zh=?, source_ref=source_ref || ' | 开源英汉军语对照', "
            "source_authority=?, bilingual_anchor=? WHERE id=?",
            (zh, src, json.dumps({"en": en, "zh": zh, "sources": json.loads(src)}, ensure_ascii=False), tid),  # 绑定参数
        )  # 执行更新
    conn.commit()  # 提交事务
    conn.close()  # 关闭连接
    print(f"已回填 {len(writable)} 条权威中文译名，来源留痕见 {OUT.name}")  # 完成提示


if __name__ == "__main__":  # 脚本入口
    main()  # 执行主流程
