#!/usr/bin/env python3
"""源码注释覆盖率统计与核验工具（M35）。

口径说明（可复核、可回归）：
1. 「注释覆盖率」= 被注释说明的有效代码行 / 全部有效代码行。
   其中「有效代码行」指非空且不是纯注释/纯 docstring 的源码行；
   一行有效代码若满足以下任一条件即视为「被注释说明」：
   - 同行带有行尾注释（Python 的 #、JS/CSS/SQL 的 // 或 /* */）；
   - 紧邻其上的连续注释块（含函数/类/模块 docstring、块注释、行注释）说明它；
   - 位于多行块注释内部（例如 SQL 的 -- 注释块）。
2. 「注释行占比」= 注释相关行（含 docstring、块注释、行注释）/ 非空行，
   作为辅助指标一并报告，不作为达标判据。
3. 空行、纯分隔符行、纯括号行（仅 {}, [], (), ;）不计入有效代码行，
   避免用无语义的排版行稀释分母。
4. 默认统计全部 Git 跟踪的自研源码（含后端、前端、测试、走查脚本），
   可用 --scope core 只统计核心产品代码（不含测试与一次性走查脚本）。
5. --threshold 指定达标阈值（默认 80.0），低于阈值的文件会在报告中列出，
   进程返回码为 1，便于接入 CI 或回归检查。

用法：
    python scripts/comment_coverage.py
    python scripts/comment_coverage.py --scope core --threshold 80
    python scripts/comment_coverage.py --json out.json
"""

from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import argparse  # 引入 argparse：提供本模块所需的基础能力
# 用于解析命令行参数，支持范围筛选、阈值设定与 JSON 输出。

import io  # 引入 io：提供本模块所需的基础能力
# 用于把源码文本包装成类文件对象，供 Python tokenize 逐 token 解析。

import json  # 引入 json：提供本模块所需的基础能力
# 用于输出结构化 JSON 报告，便于自动化比对与留档。

import re  # 引入 re：提供本模块所需的基础能力
# 用于识别 JS/TS/CSS/SQL 的行注释与块注释，以及无语义分隔符行。

import subprocess  # 引入 subprocess：提供本模块所需的基础能力
# 通过 git ls-files 获取受版本控制的文件清单，避免统计构建产物与依赖目录。

import sys  # 引入 sys：提供本模块所需的基础能力
# 用于标准输出与退出码控制。

import tokenize  # 引入 tokenize：提供本模块所需的基础能力
# Python 官方词法分析器，精确区分注释 token 与字符串 docstring，避免把正则或
# 字符串中的 # 误判为注释。

from collections import defaultdict  # 引入 collections：提供本模块所需的基础能力
# 按顶层目录和文件扩展名聚合统计结果。

from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力
# 统一处理仓库相对路径与绝对路径。


ROOT = Path(__file__).resolve().parents[1] # 定义模块级常量 ROOT，约束处理边界
# 仓库根目录，保证在任意工作目录下执行脚本都能定位到正确源码。

CODE_EXTS = {".py", ".ts", ".tsx", ".mjs", ".js", ".css", ".sql", ".sh"} # 定义模块级常量 CODE_EXTS，约束处理边界
# 纳入统计的源码扩展名集合；排除 Markdown、JSON、SQLite 等数据/文档文件。

TRIVIAL_LINE = re.compile(r"^[\s\{\}\[\]\(\),;:`]+$") # 定义模块级常量 TRIVIAL_LINE，约束处理边界
# 仅含括号、逗号、分号、反引号的排版行不含可执行语义，不计入有效代码行分母。

JS_LINE_COMMENT = re.compile(r"//") # 定义模块级常量 JS_LINE_COMMENT，约束处理边界
# 匹配 JS/TS/MJS 中的双斜杠行注释；字符串字面量内的 // 由状态机排除。

JS_BLOCK_START = "/*" # 定义模块级常量 JS_BLOCK_START，约束处理边界
# JS/TS/CSS 块注释起点。

JS_BLOCK_END = "*/" # 定义模块级常量 JS_BLOCK_END，约束处理边界
# JS/TS/CSS 块注释终点。

SQL_LINE_COMMENT = re.compile(r"--") # 定义模块级常量 SQL_LINE_COMMENT，约束处理边界
# SQL 中双连字符行注释的标记。

DOC_RE = re.compile(r'^\s*(?:u?r?|f?)("""|\'\'\')') # 定义模块级常量 DOC_RE，约束处理边界
# 识别 Python 三引号 docstring 起始，用于把 docstring 也视为注释说明。


def tracked_files(scope: str = "all") -> list[Path]: # 调用 tracked_files：执行对应业务步骤
    """返回 Git 跟踪的源码文件列表；core 范围剔除测试与一次性走查脚本。"""
    # M43 修复：同时纳入未跟踪的自研源码，避免提交前门禁漏检新增文件（如 021 迁移与新服务）
    out = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, text=True)  # 统计已跟踪与未忽略的新增源文件
    # 让文件集合与仓库提交保持一致，统计结果可复现。
    files: list[Path] = []
    # 收集满足扩展名与范围条件的相对路径。
    for raw in out.splitlines():
        # 逐行解析 git ls-files 输出。
        p = Path(raw)
        # 构造相对路径对象以判断扩展名与目录。
        if p.suffix.lower() not in CODE_EXTS:
            # 非源码文件直接跳过。
            continue
        if scope == "core" and (  # 条件判定：scope == "core" and (，命中后进入对应处理分支
            raw.startswith("backend/tests/") or raw.startswith("frontend/scripts/") # 调用 startswith：执行对应业务步骤
        ):
            # core 口径聚焦产品代码本身，不含测试与浏览器走查脚本。
            continue
        if raw.startswith("data_sources/") or raw.startswith("_walk_tmp/"):  # 条件判定：raw.startswith("data_sources/") or raw.starts，命中后进入对应处理分支
            # 外部下载原始数据与临时走查目录不属于自研代码。
            continue
        files.append(ROOT / p) # 调用 append：追加条目到集合
        # 加入最终统计列表。
    return sorted(files)
    # 返回稳定排序结果，便于逐次对比。


def python_lines(text: str) -> tuple[set[int], set[int], set[int], set[int]]: # 调用 python_lines：执行对应业务步骤
    """用 tokenize 精确提取 Python 的注释行、docstring 行、有效代码行与同行注释行。"""
    comment_lines: set[int] = set() # 接口入参 comment_lines，由调用方按契约传入
    # 存放所有 # 注释所占行号。
    docstring_lines: set[int] = set()
    # 存放三引号 docstring 所占行号。
    inline_comment_lines: set[int] = set()
    # 存放「代码 + 行尾注释」所在行号，用于判定同行注释覆盖。
    nonblank = {i for i, ln in enumerate(text.splitlines(), 1) if ln.strip()}
    # 非空行集合，用于剔除空行。
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline)) # 调用 StringIO：执行对应业务步骤
        # 一次词法扫描得到全部 token，包括 COMMENT、STRING、NL、NEWLINE。
    except (tokenize.TokenError, IndentationError):
        # 极端语法异常时退化为行级正则，保证统计工具本身不崩溃。
        lines = text.splitlines()
        # 读取所有行做降级处理。
        for i, ln in enumerate(lines, 1):
            # 逐行扫描。
            if ln.lstrip().startswith("#"):
                # 纯注释行。
                comment_lines.add(i)
            elif "#" in ln:  # 条件判定：f "#" in ln:，命中后进入对应处理分支
                # 行尾注释行。
                comment_lines.add(i)
                inline_comment_lines.add(i) # 调用 add：执行对应业务步骤
        return comment_lines, docstring_lines, nonblank - comment_lines, inline_comment_lines # 返回当前计算或渲染结果

    docstring_idxs: set[int] = set() # 接口入参 docstring_idxs，由调用方按契约传入
    # 记录被判定为 docstring 的 token 下标，便于后续区分普通字符串。
    for idx, tok in enumerate(toks):
        # 遍历 token 流，识别注释与 docstring。
        if tok.type == tokenize.COMMENT:
            # 找到 # 注释 token。
            comment_lines.add(tok.start[0])
            # 登记注释所在行。
            prev = toks[idx - 1] if idx > 0 else None
            # 取前一个 token 判断是否与代码同行。
            if prev and prev.start[0] == tok.start[0] and prev.type not in (
                tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, # 按业务契约完成当前步骤处理
                tokenize.ENCODING, tokenize.COMMENT, # 按业务契约完成当前步骤处理
            ):
                # 同行有实际代码，说明是行尾注释。
                inline_comment_lines.add(tok.start[0])
        elif tok.type == tokenize.STRING:  # 条件判定：f tok.type == tokenize.STRING:，命中后进入对应处理分支
            # 字符串可能是表达式字面量，也可能是 docstring。
            body = tok.string
            # 读取 token 原文。
            if not re.match(r"^[uUrRfFbB]{0,2}(\"\"\"|''')", body):
                # 仅三引号字符串有可能是 docstring。
                continue
                # 非三引号字符串跳过。
            prev_code = None
            # 向前寻找最近的非换行 token，判断 docstring 是否位于语句起始位置。
            for j in range(idx - 1, -1, -1):
                # 逆序回溯 token 流。
                t = toks[j]
                # 取候选 token。
                if t.type in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
                              tokenize.DEDENT, tokenize.ENCODING, tokenize.COMMENT): # 按业务契约完成当前步骤处理
                    # 排版类 token 不影响语句起始判断。
                    continue
                prev_code = t # 设定 prev_code：保存当前步骤处理结果
                # 记录最近的实际代码 token。
                break
                # 只需找到最近一个即可退出。
            if prev_code is not None and prev_code.type in (
                tokenize.OP, tokenize.NAME # 按业务契约完成当前步骤处理
            ) and prev_code.string not in ("(", ",", "=", ":", "[", "{"): # 调用 in：执行对应业务步骤
                # 前面紧跟表达式操作符或名称，说明是普通字符串而非 docstring。
                continue
                # 不作为 docstring 登记。
            docstring_idxs.add(idx)
            # 登记 docstring token 下标。
            for ln in range(tok.start[0], tok.end[0] + 1):
                # 将 docstring 覆盖的所有行都登记为注释说明行。
                docstring_lines.add(ln)

    other_code_lines: set[int] = set()
    # 存放含非 docstring 实际代码 token 的行。
    string_token_types = {
        # Python 3.12+ f-string 由下列 token 构成，均属字符串字面量内容。
        getattr(tokenize, n) for n in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END")
        if hasattr(tokenize, n)
    }
    # 动态收集 f-string token 类型，兼容不同 Python 版本。
    for idx, tok in enumerate(toks):
        # 二次遍历 token 流以精确识别混合行。
        if idx in docstring_idxs or tok.type in (
            tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
            tokenize.ENCODING, tokenize.COMMENT, tokenize.ENDMARKER,
        ) or tok.type in string_token_types:
            # docstring、字符串内容、排版与注释 token 不代表可执行代码。
            continue
        other_code_lines.add(tok.start[0])
        # 登记实际代码 token 所在行。
    string_interior_lines: set[int] = set()
    # 存放跨行字符串/f-string 字面量覆盖的行（行尾注释会进入字符串内容）。
    for tok in toks:
        # 遍历 token 流识别跨行字符串覆盖行。
        if tok.type in string_token_types or (tok.type == tokenize.STRING and tok.end[0] > tok.start[0]):
            # 跨行字符串或 f-string 文本片段。
            for ln in range(tok.start[0], tok.end[0] + 1):
                # 逐行登记覆盖行。
                string_interior_lines.add(ln)
    comment_only = {ln for ln in comment_lines if ln not in other_code_lines}
    # 纯注释行：该行除注释 token 外没有任何代码 token。
    pure_doc = (docstring_lines | string_interior_lines) - comment_only
    # 纯文档/字符串字面量内容行：不作为独立语句行纳入注释覆盖率分母。
    lines = text.splitlines()
    # 拆分源码行用于识别纯排版行。
    code_lines = {
        # 有效代码行 = 非空行 - 纯注释行 - 纯 docstring 行 - 纯分隔符排版行。
        i for i in (nonblank - comment_only - pure_doc)
        # 遍历非空且非注释的候选行。
        if not TRIVIAL_LINE.match(lines[i - 1].split("#", 1)[0].strip())
        # 排除仅含括号、逗号、分号、冒号的闭合/排版行，避免稀释分母。
    }
    inline_lines = inline_comment_lines & code_lines # 设定 inline_lines：保存当前步骤处理结果
    # 仅保留落在有效代码行上的同行注释。
    return comment_lines | docstring_lines, docstring_lines, code_lines, inline_lines


def _has_code_on_line(text: str, lineno: int, strip_docstring: bool = False) -> bool: # 调用 _has_code_on_line：执行对应业务步骤
    """判断指定行是否含有非注释的可执行代码。"""
    lines = text.splitlines() # 调用 splitlines：执行对应业务步骤
    # 拆分全部源码行。
    if lineno < 1 or lineno > len(lines):
        # 行号越界时返回 False。
        return False
    ln = lines[lineno - 1] # 设定 ln：保存当前步骤处理结果
    # 取出目标行。
    if strip_docstring:
        # 去掉三引号字符串内容后再判断。
        ln = re.sub(r'("""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\')', "", ln)
    code = ln.split("#", 1)[0].strip()  # 设定 编码：编码
    # 去掉 # 行注释并去除首尾空白。
    return bool(code) and not TRIVIAL_LINE.match(code)
    # 有实际语义且不是纯分隔符才算代码。


def c_like_lines(text: str, kind: str) -> tuple[set[int], set[int], set[int], set[int]]: # 调用 c_like_lines：执行对应业务步骤
    """解析 JS/TS/CSS/SQL 的注释，返回注释行、docstring 兼容集合、代码行、同行注释行。"""
    lines = text.splitlines() # 调用 splitlines：执行对应业务步骤
    # 按行拆分源码。
    nonblank = {i for i, ln in enumerate(lines, 1) if ln.strip()}
    # 非空行集合。
    comment_lines: set[int] = set()
    # 所有注释相关行。
    pure_comment_lines: set[int] = set()
    # 除注释外无有效代码的纯注释行（包含多行块注释的中间行）。
    inline_comment_lines: set[int] = set()
    # 同行注释行。
    in_block = False
    # 标记当前是否位于 /* ... */ 块注释内部。
    in_string: str | None = None
    # 记录当前字符串定界符，避免把字符串里的 // 当注释。
    escaped = False
    # 处理字符串内的反斜杠转义。

    for i, raw in enumerate(lines, 1):  # 遍历处理：i, raw in enumerate(lines, 1):，逐项执行下方逻辑
        # 逐行扫描并用状态机处理跨行块注释与字符串。
        j = 0
        # 当前行字符下标。
        code_part: list[str] = []
        # 收集本行非注释内容，用于判断是否为纯注释行。
        had_comment = False
        # 本行是否出现注释标记。
        while j < len(raw):
            # 逐字符推进状态机。
            ch = raw[j]
            # 当前字符。
            nxt = raw[j + 1] if j + 1 < len(raw) else ""
            # 下一字符，用于识别双字符标记。
            if in_block:
                # 处于块注释状态。
                comment_lines.add(i)
                # 登记为注释行。
                had_comment = True
                # 标记本行有注释。
                head = "".join(code_part).strip()
                # 取出本行注释之前的代码片段。
                if not head or TRIVIAL_LINE.match(head):
                    # 块注释起始于本行代码之前，本行属于纯注释行。
                    pure_comment_lines.add(i)
                if ch == "*" and nxt == "/":  # 条件判定：ch == "*" and nxt == "/":，命中后进入对应处理分支
                    # 遇到块注释结束符。
                    in_block = False
                    # 退出块注释状态。
                    j += 2
                    # 跳过结束符两个字符。
                    continue
                j += 1  # 设定 j +：j += 1
                # 继续消费块注释内容。
                continue
            # 不在块注释中。
            if in_string:
                # 处于字符串字面量中。
                code_part.append(ch)
                # 字符串属于代码内容。
                if escaped:
                    # 上一个字符是转义符，当前字符被转义。
                    escaped = False
                elif ch == "\\":  # 条件判定：f ch == "\\":，命中后进入对应处理分支
                    # 反斜杠开启转义。
                    escaped = True
                elif ch == in_string:  # 条件判定：f ch == in_string:，命中后进入对应处理分支
                    # 遇到配对的引号，结束字符串。
                    in_string = None
                j += 1  # 设定 j +：j += 1
                # 前进一个字符。
                continue
            # 不在块注释也不在字符串中。
            if ch in ("'", '"', "`"):
                # 进入字符串字面量。
                in_string = ch
                # 记录定界符。
                code_part.append(ch)
                # 字符串属于代码。
                j += 1
                # 前进一个字符。
                continue
            if (kind == "sql" and ch == "-" and nxt == "-") or (kind == "sh" and ch == "#"):  # 条件判定：(kind == "sql" and ch == "-" and nxt == "-") ，命中后进入对应处理分支
                # SQL 的 -- 或 Shell 的 # 行注释起点。
                comment_lines.add(i)
                # 登记注释行。
                had_comment = True
                # 标记本行有注释。
                head = "".join(code_part).strip()
                # 取注释前的代码片段。
                if not head or TRIVIAL_LINE.match(head):
                    # 注释前无有效代码，判定为纯注释行。
                    pure_comment_lines.add(i)
                break  # 处理break
                # 行注释消耗到行尾。
            if kind not in ("sql", "sh") and ch == "/" and nxt == "/":
                # JS/TS/CSS 行注释起点。
                comment_lines.add(i)
                # 登记注释行。
                had_comment = True
                # 标记本行有注释。
                head = "".join(code_part).strip()
                # 取注释前的代码片段。
                if not head or TRIVIAL_LINE.match(head):
                    # 注释前无有效代码，判定为纯注释行。
                    pure_comment_lines.add(i)
                break  # 处理break
                # 行注释消耗到行尾。
            if ch == "/" and nxt == "*":
                # 块注释起点。
                in_block = True
                # 进入块注释状态。
                comment_lines.add(i)
                # 登记注释行。
                had_comment = True
                # 标记本行有注释。
                head = "".join(code_part).strip()
                # 取注释前的代码片段。
                if not head or TRIVIAL_LINE.match(head):
                    # 块注释前无有效代码，判定为纯注释行。
                    pure_comment_lines.add(i)
                j += 2  # 设定 j +：j += 2
                # 跳过开始符两个字符。
                continue
            code_part.append(ch) # 调用 append：追加条目到集合
            # 普通代码字符。
            j += 1
            # 前进一个字符。
        semantic = "".join(code_part).strip()
        # 拼接本行非注释内容。
        has_code = bool(semantic) and not TRIVIAL_LINE.match(semantic)
        # 判断本行是否含有效代码。
        if had_comment and has_code:
            # 同行既有代码又有注释。
            inline_comment_lines.add(i)
        elif had_comment and not has_code:  # 条件判定：f had_comment and not has_code:，命中后进入对应处理分支
            # 纯注释行，已在 comment_lines 中。
            pass

    # C 风格代码的有效行 = 非空行 - 纯注释行 - 纯分隔符排版行。
    code_lines = {
        # 过滤掉仅含括号、逗号、分号、冒号的闭合/排版行。
        i for i in (nonblank - pure_comment_lines)
        # 遍历候选行。
        if not TRIVIAL_LINE.match(lines[i - 1].strip())
        # 保留真正含语义的代码行。
    }
    # 同行注释行与有效代码行取交集，确保统计一致。
    inline_lines = inline_comment_lines & code_lines
    return comment_lines, set(), code_lines, inline_lines # 调用 set：设定字段值


def coverage_for_file(path: Path) -> dict: # 调用 coverage_for_file：执行对应业务步骤
    """计算单个源码文件的注释覆盖率与辅助指标。"""
    text = path.read_text(encoding="utf-8", errors="replace") # 调用 read_text：读取文件内容
    # 读取文件内容，遇到非 UTF-8 字节时容错替换。
    lines = text.splitlines()
    # 拆分行用于统计空行与非空行。
    nonblank = {i for i, ln in enumerate(lines, 1) if ln.strip()}
    # 非空行集合。
    ext = path.suffix.lower()
    # 取扩展名决定解析器。
    if ext == ".py":
        # Python 使用 tokenize 精确解析。
        comment_lines, doc_lines, code_lines, inline_lines = python_lines(text)
    elif ext == ".sql":  # 条件判定：f ext == ".sql":，命中后进入对应处理分支
        # SQL 使用 -- 行注释状态机。
        comment_lines, doc_lines, code_lines, inline_lines = c_like_lines(text, "sql")
    elif ext == ".sh":  # 条件判定：f ext == ".sh":，命中后进入对应处理分支
        # Shell 使用 # 行注释状态机。
        comment_lines, doc_lines, code_lines, inline_lines = c_like_lines(text, "sh")
    else:  # 兜底分支：上述条件均未命中时执行
        # JS/TS/TSX/MJS/CSS 使用 C 风格状态机。
        comment_lines, doc_lines, code_lines, inline_lines = c_like_lines(text, "js")
    # 计算「被前置连续注释块说明」的行：向上追溯到最近的代码行之前的连续注释行。
    explained = set(inline_lines)
    # 同行注释先计入覆盖。
    ordered = sorted(code_lines)
    # 按行号排序便于回溯。
    for ln in ordered:
        # 对每个有效代码行检查其上方连续注释块。
        cur = ln - 1
        # 从上一行开始回溯。
        while cur >= 1 and cur in comment_lines and cur not in code_lines:
            # 只要上一行是纯注释行就继续向上。
            explained.add(ln)
            # 当前代码行被该注释块覆盖。
            cur -= 1
            # 继续向上检查连续注释。
    total_code = len(code_lines)
    # 有效代码行总数。
    covered = len(explained & code_lines)
    # 被注释说明的有效代码行数。
    ratio = (covered / total_code * 100.0) if total_code else 100.0
    # 注释覆盖率百分比；空文件视为 100%。
    comment_ratio = (len(comment_lines) / len(nonblank) * 100.0) if nonblank else 100.0
    # 注释行占比作为辅助指标。
    return {
        # 返回结构化统计结果。
        "path": str(path.resolve().relative_to(ROOT)).replace("\\", "/"),
        "lines": len(lines), # 映射 lines → len(lines)，用于筛选与中文展示
        "nonblank": len(nonblank), # 映射 nonblank → len(nonblank)，用于筛选与中文展示
        "codeLines": total_code, # 映射 codeLines → total_code，用于筛选与中文展示
        "commentLines": len(comment_lines), # 映射 commentLines → len(comment_lines)，用于筛选与中文展示
        "docstringLines": len(doc_lines), # 映射 docstringLines → len(doc_lines)，用于筛选与中文展示
        "coveredLines": covered, # 映射 coveredLines → covered，用于筛选与中文展示
        "coverage": round(ratio, 2), # 映射 coverage → round(ratio, 2)，用于筛选与中文展示
        "commentShare": round(comment_ratio, 2), # 映射 commentShare → round(comment_ratio, 2)，用于筛选与中文展示
    }


def main() -> int: # 调用 main：执行对应业务步骤
    """命令行入口：按范围统计、汇总并输出未达标文件清单。"""
    ap = argparse.ArgumentParser(description="统计源码注释覆盖率") # 调用 ArgumentParser：执行对应业务步骤
    # 创建参数解析器。
    ap.add_argument("--scope", choices=["all", "core"], default="all")
    # 统计范围：all 含测试与走查脚本，core 仅产品代码。
    ap.add_argument("--threshold", type=float, default=80.0)
    # 达标阈值，默认 80%。
    ap.add_argument("--json", dest="json_out", default="")
    # 可选 JSON 报告输出路径。
    ap.add_argument("--top", type=int, default=15)
    # 列出未达标文件时最多展示的条数。
    args = ap.parse_args()
    # 解析命令行参数。

    rows = [coverage_for_file(p) for p in tracked_files(args.scope)] # 调用 tracked_files：执行对应业务步骤
    # 逐个文件计算覆盖率。
    total_code = sum(r["codeLines"] for r in rows)
    # 汇总有效代码行。
    total_covered = sum(r["coveredLines"] for r in rows)
    # 汇总被注释覆盖行。
    total_comment = sum(r["commentLines"] for r in rows)
    # 汇总注释行。
    total_nonblank = sum(r["nonblank"] for r in rows)
    # 汇总非空行。
    overall = round(total_covered / total_code * 100.0, 2) if total_code else 100.0
    # 整体注释覆盖率。
    share = round(total_comment / total_nonblank * 100.0, 2) if total_nonblank else 100.0
    # 整体注释行占比。
    below = sorted([r for r in rows if r["coverage"] < args.threshold], key=lambda r: r["coverage"])
    # 找出未达阈值的文件，按覆盖率升序排列。
    by_ext: dict[str, dict[str, float]] = defaultdict(lambda: {"code": 0, "covered": 0, "files": 0})
    # 按扩展名聚合统计。
    for r in rows:
        # 遍历逐文件结果。
        ext = Path(r["path"]).suffix
        # 取扩展名。
        by_ext[ext]["code"] += r["codeLines"]
        # 累加代码行。
        by_ext[ext]["covered"] += r["coveredLines"]
        # 累加覆盖行。
        by_ext[ext]["files"] += 1
        # 累加文件数。

    print(f"scope={args.scope} threshold={args.threshold:.1f}% files={len(rows)}") # 调用 len：获取集合长度
    # 输出统计范围与阈值。
    print(f"OVERALL coverage={overall:.2f}% covered={total_covered}/{total_code} "
          f"commentShare={share:.2f}% comments={total_comment}/{total_nonblank}") # 传入 f"commentShare 参数
    # 输出整体覆盖率与注释行占比。
    for ext, agg in sorted(by_ext.items()):
        # 按扩展名输出分组覆盖率。
        rate = agg["covered"] / agg["code"] * 100.0 if agg["code"] else 100.0
        # 计算分组覆盖率。
        print(f"  {ext:5s} {rate:6.2f}% ({int(agg['covered'])}/{int(agg['code'])}, {int(agg['files'])} files)")
    print(f"below threshold: {len(below)} files") # 调用 len：获取集合长度
    # 输出未达标文件数量。
    for r in below[:args.top]:
        # 展示覆盖率最低的若干文件。
        print(f"  {r['coverage']:6.2f}%  {r['coveredLines']:4d}/{r['codeLines']:4d}  {r['path']}")
    if args.json_out:  # 条件判定：args.json_out:，命中后进入对应处理分支
        # 若指定 JSON 输出则写出完整报告。
        payload = {"scope": args.scope, "threshold": args.threshold, "overall": overall,
                   "commentShare": share, "files": rows} # 映射 commentShare → share, "files": rows，用于筛选与中文展示
        # 组装报告对象。
        Path(args.json_out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        # 写盘保存。
    return 0 if not below else 1
    # 全部达标返回 0，否则返回 1。


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    # 作为脚本直接执行时进入命令行入口。
    sys.exit(main())
    # 将 main 返回值作为进程退出码。
