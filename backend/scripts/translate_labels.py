"""批量生成中文主名称对照表（Ollama，编号协议，可重试补缺）。

输出 backend/data/zh_label_overrides.json，迁移与本体重建读取该确定性字典，
运行时不依赖 Ollama。

运行：
    ../.venv/Scripts/python.exe scripts/translate_labels.py
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
import time  # 引入 time：提供本模块所需的基础能力
import urllib.request  # 引入 urllib.request：HTTP 请求封装
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力

BASE = Path(__file__).resolve().parents[1] # 定义模块级常量 BASE，约束处理边界
DB_PATH = BASE / "data" / "kg_real.db" # 定义模块级常量 DB_PATH，约束处理边界
OUT = BASE / "data" / "zh_label_overrides.json" # 定义模块级常量 OUT，约束处理边界
OLLAMA = "http://127.0.0.1:11434/v1/chat/completions" # 定义模块级常量 OLLAMA，约束处理边界
MODEL = "qwen2.5:1.5b" # 定义模块级常量 MODEL，约束处理边界
BATCH = 20 # 定义模块级常量 BATCH，约束处理边界
LINE_RE = re.compile(r"^\s*(\d+)\s*\|\s*(.+?)\s*$") # 定义模块级常量 LINE_RE，约束处理边界


def has_zh(s: str) -> bool: # 调用 has_zh：执行对应业务步骤
    return any("\u4e00" <= ch <= "\u9fff" for ch in (s or "")) # 调用 in：执行对应业务步骤


def collect() -> list[str]: # 调用 collect：执行对应业务步骤
    engine = create_engine(f"sqlite:///{DB_PATH}") # 调用 create_engine：执行对应业务步骤
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    with engine.connect() as c:  # 上下文管理：自动获取并释放资源
        for (title,) in c.execute(text(  # 遍历处理：标题，逐项执行下方逻辑
            "SELECT DISTINCT title_en FROM domain_ontology_task WHERE title_en IS NOT NULL" # 按业务契约完成当前步骤处理
        )).all(): # 调用 all：执行对应业务步骤
            if title and not has_zh(title) and title.strip() not in out:  # 条件判定：标题，命中后进入对应处理分支
                out.append(title.strip())  # 执行调用：标题
        for (canonical,) in c.execute(text(  # 遍历处理：(canonical,) in c.execute(text(，逐项执行下方逻辑
            "SELECT canonical FROM term WHERE canonical NOT GLOB '*[一-龥]*' "  # 处理运行术语库
            "AND NOT EXISTS(SELECT 1 FROM term_alt_label a WHERE a.term_id=term.id "  # 设定 术语别称表：运行术语库
            "AND a.label GLOB '*[一-龥]*')"  # 处理中文字段标签映射
        )).all(): # 调用 all：执行对应业务步骤
            if canonical and canonical.strip() not in out:  # 条件判定：canonical and canonical.strip() not in out:，命中后进入对应处理分支
                out.append(canonical.strip()) # 调用 strip：执行对应业务步骤
    return out # 返回当前计算或渲染结果


def ask(prompt: str) -> str: # 调用 ask：执行对应业务步骤
    body = json.dumps({  # 设定 请求体：请求体
        "model": MODEL,  # 处理模型
        "messages": [{"role": "user", "content": prompt}],  # 处理角色
        "temperature": 0, # 映射 temperature → 0，用于筛选与中文展示
    }, ensure_ascii=False).encode("utf-8") # 调用 encode：执行对应业务步骤
    req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})  # 设定 req：请求头、HTTP 请求封装、请求体
    with urllib.request.urlopen(req, timeout=240) as resp:  # 上下文管理：HTTP 请求封装
        data = json.load(resp) # 调用 load：执行对应业务步骤
    return data["choices"][0]["message"]["content"] # 返回当前计算或渲染结果


def translate_batch(chunk: list[str]) -> dict[str, str]: # 调用 translate_batch：执行对应业务步骤
    prompt = ( # 设定 prompt：保存当前步骤处理结果
        "逐条翻译下列军事条令任务标题/术语为简洁、规范的中文名称。" # 按业务契约完成当前步骤处理
        "严格按格式输出：每行一个「序号|中文译文」，必须输出全部条目，" # 按业务契约完成当前步骤处理
        "不要编号以外的符号、不要解释、不要复用英文。\n" # 按业务契约完成当前步骤处理
        + "\n".join(f"{i + 1}. {t}" for i, t in enumerate(chunk)) # 调用 enumerate：带序号遍历集合
    )
    for _ in range(2):  # 遍历处理：_ in range(2):，逐项执行下方逻辑
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            text = ask(prompt) # 调用 ask：执行对应业务步骤
            found: dict[int, str] = {} # 接口入参 found，由调用方按契约传入
            for line in text.splitlines():  # 遍历处理：line in text.splitlines():，逐项执行下方逻辑
                m = LINE_RE.match(line) # 调用 match：执行对应业务步骤
                if m:  # 条件判定：m:，命中后进入对应处理分支
                    idx, val = int(m.group(1)), m.group(2).strip() # 调用 strip：执行对应业务步骤
                    if 1 <= idx <= len(chunk) and has_zh(val):  # 条件判定：1 <= idx <= len(chunk) and has_zh(val):，命中后进入对应处理分支
                        found[idx] = val # 传入 found[idx] 参数
            out = {chunk[i - 1]: found[i] for i in found} # 设定 out：保存当前步骤处理结果
            missing = [t for i, t in enumerate(chunk, 1) if i not in found] # 调用 enumerate：带序号遍历集合
            if not missing:  # 条件判定：not missing:，命中后进入对应处理分支
                return out # 返回当前计算或渲染结果
            # 单条补缺：编号协议在小模型上偶有漏行
            for item in missing:
                try:  # 进入异常保护块，捕获下游依赖或数据异常
                    single = ask( # 调用 ask：执行对应业务步骤
                        "把下面这一条军事条令任务/术语翻译成简洁中文，只输出中文，不要解释：\n" + item) # 按业务契约完成当前步骤处理
                    val = single.strip().splitlines()[0].strip(" 1234567890.-·、|") if single.strip() else "" # 调用 strip：执行对应业务步骤
                    if has_zh(val):  # 条件判定：has_zh(val):，命中后进入对应处理分支
                        out[item] = val # 传入 out[item] 参数
                except Exception:  # noqa: BLE001
                    pass  # 处理pass
            return out # 返回当前计算或渲染结果
        except Exception as exc:  # noqa: BLE001
            print(f"batch error: {exc}, retry", flush=True) # 传入或设定 对应字段：按业务契约赋值
            time.sleep(2) # 调用 sleep：执行对应业务步骤
    return {} # 返回当前计算或渲染结果


def main() -> None: # 调用 main：执行对应业务步骤
    items = collect()  # 设定 数据条目：数据条目
    print(f"collected {len(items)} labels to translate", flush=True)  # 设定 翻译、数据条目：翻译、数据条目
    mapping: dict[str, str] = {} # 接口入参 mapping，由调用方按契约传入
    for i in range(0, len(items), BATCH):  # 遍历处理：数据条目，逐项执行下方逻辑
        chunk = items[i:i + BATCH]  # 设定 chunk：数据条目
        mapping.update(translate_batch(chunk)) # 调用 translate_batch：执行对应业务步骤
        print(f"batch {i // BATCH + 1}/{(len(items) + BATCH - 1) // BATCH} "  # 处理数据条目
              f"translated={len(mapping)}", flush=True) # 调用 len：获取集合长度
    existing: dict[str, str] = {} # 接口入参 existing，由调用方按契约传入
    if OUT.exists():  # 条件判定：OUT.exists():，命中后进入对应处理分支
        existing = json.loads(OUT.read_text(encoding="utf-8")) # 调用 read_text：读取文件内容
    existing.update(mapping) # 调用 update：更新已有记录
    OUT.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8") # 调用 dumps：将对象序列化为 JSON
    print(f"written {len(existing)} entries to {OUT}") # 调用 len：获取集合长度


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()
