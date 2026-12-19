"""批量生成中文主名称对照表（Ollama，编号协议，可重试补缺）。

输出 backend/data/zh_label_overrides.json，迁移与本体重建读取该确定性字典，
运行时不依赖 Ollama。

运行：
    ../.venv/Scripts/python.exe scripts/translate_labels.py
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

from sqlalchemy import create_engine, text

BASE = Path(__file__).resolve().parents[1]
DB_PATH = BASE / "data" / "kg_real.db"
OUT = BASE / "data" / "zh_label_overrides.json"
OLLAMA = "http://127.0.0.1:11434/v1/chat/completions"
MODEL = "qwen2.5:1.5b"
BATCH = 20
LINE_RE = re.compile(r"^\s*(\d+)\s*\|\s*(.+?)\s*$")


def has_zh(s: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in (s or ""))


def collect() -> list[str]:
    engine = create_engine(f"sqlite:///{DB_PATH}")
    out: list[str] = []
    with engine.connect() as c:
        for (title,) in c.execute(text(
            "SELECT DISTINCT title_en FROM domain_ontology_task WHERE title_en IS NOT NULL"
        )).all():
            if title and not has_zh(title) and title.strip() not in out:
                out.append(title.strip())
        for (canonical,) in c.execute(text(
            "SELECT canonical FROM term WHERE canonical NOT GLOB '*[一-龥]*' "
            "AND NOT EXISTS(SELECT 1 FROM term_alt_label a WHERE a.term_id=term.id "
            "AND a.label GLOB '*[一-龥]*')"
        )).all():
            if canonical and canonical.strip() not in out:
                out.append(canonical.strip())
    return out


def ask(prompt: str) -> str:
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=240) as resp:
        data = json.load(resp)
    return data["choices"][0]["message"]["content"]


def translate_batch(chunk: list[str]) -> dict[str, str]:
    prompt = (
        "逐条翻译下列军事条令任务标题/术语为简洁、规范的中文名称。"
        "严格按格式输出：每行一个「序号|中文译文」，必须输出全部条目，"
        "不要编号以外的符号、不要解释、不要复用英文。\n"
        + "\n".join(f"{i + 1}. {t}" for i, t in enumerate(chunk))
    )
    for _ in range(2):
        try:
            text = ask(prompt)
            found: dict[int, str] = {}
            for line in text.splitlines():
                m = LINE_RE.match(line)
                if m:
                    idx, val = int(m.group(1)), m.group(2).strip()
                    if 1 <= idx <= len(chunk) and has_zh(val):
                        found[idx] = val
            out = {chunk[i - 1]: found[i] for i in found}
            missing = [t for i, t in enumerate(chunk, 1) if i not in found]
            if not missing:
                return out
            # 单条补缺：编号协议在小模型上偶有漏行
            for item in missing:
                try:
                    single = ask(
                        "把下面这一条军事条令任务/术语翻译成简洁中文，只输出中文，不要解释：\n" + item)
                    val = single.strip().splitlines()[0].strip(" 1234567890.-·、|") if single.strip() else ""
                    if has_zh(val):
                        out[item] = val
                except Exception:  # noqa: BLE001
                    pass
            return out
        except Exception as exc:  # noqa: BLE001
            print(f"batch error: {exc}, retry", flush=True)
            time.sleep(2)
    return {}


def main() -> None:
    items = collect()
    print(f"collected {len(items)} labels to translate", flush=True)
    mapping: dict[str, str] = {}
    for i in range(0, len(items), BATCH):
        chunk = items[i:i + BATCH]
        mapping.update(translate_batch(chunk))
        print(f"batch {i // BATCH + 1}/{(len(items) + BATCH - 1) // BATCH} "
              f"translated={len(mapping)}", flush=True)
    existing: dict[str, str] = {}
    if OUT.exists():
        existing = json.loads(OUT.read_text(encoding="utf-8"))
    existing.update(mapping)
    OUT.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"written {len(existing)} entries to {OUT}")


if __name__ == "__main__":
    main()
