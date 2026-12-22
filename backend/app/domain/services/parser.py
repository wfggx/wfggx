"""条令文本分段解析器（灌数段 2，继承证据锚点 S12）。

规则：
- 按 `===== PAGE n =====` 切页（正则兼容空格变体）。
- 页内按空行切段；过长段落按句末标点二次切分。
- 每段记录 char_start/char_end（相对整篇原文的字符偏移），供证据高亮回溯。
- 锚点必须 100% 精确：每段 text 严格等于原文[char_start:char_end]。
纯函数，无 IO，便于单测。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力
from dataclasses import dataclass  # 引入 dataclasses：提供本模块所需的基础能力

PAGE_RE = re.compile(r"^[ \t]*=+[ \t]*PAGE[ \t]+(\d+)[ \t]*=+[ \t]*$", re.IGNORECASE) # 定义模块级常量 PAGE_RE，约束处理边界
SENT_END_RE = re.compile(r"(?<=[。！？.!?;；])[ \t]+") # 定义模块级常量 SENT_END_RE，约束处理边界


@dataclass # 按业务契约完成当前步骤处理
class Segment:  # 定义类 Segment：承载领域数据结构与行为
    para_index: int # 字段 para_index，定义数据结构契约
    page_no: int # 字段 page_no，定义数据结构契约
    text: str # 字段 text，定义数据结构契约
    char_start: int  # 处理字符起始偏移
    char_end: int  # 处理字符结束偏移


def normalize_newlines(text: str) -> str: # 调用 normalize_newlines：执行对应业务步骤
    return text.replace("\r\n", "\n").replace("\r", "\n") # 调用 replace：执行对应业务步骤


def _split_by_blank_lines(chunk: str, chunk_start: int) -> list[tuple[str, int, int]]: # 调用 _split_by_blank_lines：执行对应业务步骤
    """按一个或多个空行切分，返回 (文本, 绝对起, 绝对止)，锚点精确。"""
    result: list[tuple[str, int, int]] = []  # 设定 结果：结果
    i = 0  # 设定 i：i = 0
    n = len(chunk) # 调用 len：获取集合长度
    seg_start = 0 # 设定 seg_start：保存当前步骤处理结果
    while i < n:  # 遍历处理：e i < n:，逐项执行下方逻辑
        if chunk[i] == "\n":  # 条件判定：chunk[i] == "\n":，命中后进入对应处理分支
            j = i  # 设定 j：j = i
            while j < n and chunk[j] == "\n":  # 遍历处理：e j < n and chunk[j] == "\n":，逐项执行下方逻辑
                j += 1  # 设定 j +：j += 1
            # 中间允许空白行（仅含空格/tab）
            k = j
            while k < n and chunk[k] in " \t":  # 遍历处理：e k < n and chunk[k] in " \t":，逐项执行下方逻辑
                k += 1  # 设定 k +：k += 1
            if k < n and chunk[k] == "\n":  # 条件判定：k < n and chunk[k] == "\n":，命中后进入对应处理分支
                j = k + 1 # 设定 j：保存当前步骤处理结果
                while j < n and (chunk[j] in " \t\n"):  # 遍历处理：e j < n and (chunk[j] in " \t\n"):，逐项执行下方逻辑
                    j += 1  # 设定 j +：j += 1
            if j > i:  # 条件判定：j > i:，命中后进入对应处理分支
                block = chunk[seg_start:i] # 设定 block：保存当前步骤处理结果
                if block.strip():  # 条件判定：block.strip():，命中后进入对应处理分支
                    lead = len(block) - len(block.lstrip()) # 调用 lstrip：执行对应业务步骤
                    tail = len(block) - len(block.rstrip()) # 调用 rstrip：执行对应业务步骤
                    s = seg_start + lead # 设定 s：保存当前步骤处理结果
                    e = i - tail # 设定 e：保存当前步骤处理结果
                    result.append((chunk[s:e], chunk_start + s, chunk_start + e))  # 执行调用：结果
                seg_start = j # 设定 seg_start：保存当前步骤处理结果
                i = j  # 设定 i：i = j
                continue # 按业务契约完成当前步骤处理
        i += 1  # 设定 i +：i += 1
    tail_block = chunk[seg_start:] # 设定 tail_block：保存当前步骤处理结果
    if tail_block.strip():  # 条件判定：tail_block.strip():，命中后进入对应处理分支
        lead = len(tail_block) - len(tail_block.lstrip()) # 调用 lstrip：执行对应业务步骤
        end_tail = len(tail_block) - len(tail_block.rstrip()) # 调用 rstrip：执行对应业务步骤
        s = seg_start + lead # 设定 s：保存当前步骤处理结果
        e = len(chunk) - end_tail # 调用 len：获取集合长度
        result.append((chunk[s:e], chunk_start + s, chunk_start + e))  # 执行调用：结果
    return result  # 返回结果，作为本步骤输出


def _split_long(text: str, abs_start: int, max_len: int) -> list[tuple[str, int, int]]: # 调用 _split_long：执行对应业务步骤
    """过长段落按句末标点切分，锚点精确。"""
    if len(text) <= max_len:  # 条件判定：len(text) <= max_len:，命中后进入对应处理分支
        return [(text, abs_start, abs_start + len(text))] # 调用 len：获取集合长度
    out: list[tuple[str, int, int]] = [] # 接口入参 out，由调用方按契约传入
    cursor = 0 # 设定 cursor：保存当前步骤处理结果
    for m in SENT_END_RE.finditer(text):  # 遍历处理：m in SENT_END_RE.finditer(text):，逐项执行下方逻辑
        cut = m.start() + 1  # 包含标点
        if cut - cursor >= max_len // 2:  # 条件判定：cut - cursor >= max_len，命中后进入对应处理分支
            piece = text[cursor:cut] # 设定 piece：保存当前步骤处理结果
            if piece.strip():  # 条件判定：piece.strip():，命中后进入对应处理分支
                out.append((piece, abs_start + cursor, abs_start + cut)) # 调用 append：追加条目到集合
            cursor = cut # 设定 cursor：保存当前步骤处理结果
    if cursor < len(text):  # 条件判定：cursor < len(text):，命中后进入对应处理分支
        piece = text[cursor:] # 设定 piece：保存当前步骤处理结果
        if piece.strip():  # 条件判定：piece.strip():，命中后进入对应处理分支
            out.append((piece, abs_start + cursor, abs_start + len(text))) # 调用 len：获取集合长度
    return out or [(text, abs_start, abs_start + len(text))] # 调用 len：获取集合长度


def parse(text: str, min_len: int = 4, max_len: int = 800) -> tuple[list[Segment], list[int]]: # 调用 parse：执行对应业务步骤
    """返回 (段落列表, 覆盖页码列表)。"""
    norm = normalize_newlines(text) # 调用 normalize_newlines：执行对应业务步骤
    lines = norm.splitlines(keepends=True) # 调用 splitlines：执行对应业务步骤
    # 计算每行在 norm 中的起始偏移
    offsets: list[int] = []
    acc = 0  # 设定 acc：acc = 0
    for ln in lines:  # 遍历处理：ln in lines:，逐项执行下方逻辑
        offsets.append(acc) # 调用 append：追加条目到集合
        acc += len(ln) # 调用 len：获取集合长度

    page_marks: list[tuple[int, int, int]] = []  # (page_no, line_start, line_end含换行)
    for i, ln in enumerate(lines):  # 遍历处理：i, ln in enumerate(lines):，逐项执行下方逻辑
        m = PAGE_RE.match(ln.rstrip("\n")) # 调用 rstrip：执行对应业务步骤
        if m:  # 条件判定：m:，命中后进入对应处理分支
            page_marks.append((int(m.group(1)), offsets[i], offsets[i] + len(ln))) # 调用 len：获取集合长度

    spans: list[tuple[int, int, int]] = [] # 接口入参 spans，由调用方按契约传入
    if not page_marks:  # 条件判定：not page_marks:，命中后进入对应处理分支
        spans = [(1, 0, len(norm))] # 调用 len：获取集合长度
    else:  # 兜底分支：上述条件均未命中时执行
        for i, (page_no, _, line_end) in enumerate(page_marks):  # 遍历处理：i, (page_no, _, line_end) in enumerate(page_，逐项执行下方逻辑
            end = page_marks[i + 1][1] if i + 1 < len(page_marks) else len(norm) # 调用 len：获取集合长度
            spans.append((page_no, line_end, end)) # 调用 append：追加条目到集合

    segments: list[Segment] = [] # 接口入参 segments，由调用方按契约传入
    idx = 0  # 设定 idx：idx = 0
    pages: set[int] = set() # 接口入参 pages，由调用方按契约传入
    for page_no, start, end in spans:  # 遍历处理：page_no, start, end in spans:，逐项执行下方逻辑
        pages.add(page_no) # 调用 add：执行对应业务步骤
        chunk = norm[start:end] # 设定 chunk：保存当前步骤处理结果
        for block, bstart, bend in _split_by_blank_lines(chunk, start):  # 遍历处理：block, bstart, bend in _split_by_blank_lines，逐项执行下方逻辑
            for piece, pstart, pend in _split_long(block, bstart, max_len):  # 遍历处理：piece, pstart, pend in _split_long(block, bs，逐项执行下方逻辑
                if len(piece.strip()) < min_len:  # 条件判定：len(piece.strip()) < min_len:，命中后进入对应处理分支
                    continue # 按业务契约完成当前步骤处理
                segments.append(Segment(idx, page_no, piece, pstart, pend)) # 调用 Segment：执行对应业务步骤
                idx += 1 # 传入 idx + 参数
    return segments, sorted(pages) # 调用 sorted：执行对应业务步骤


def verify_anchors(text: str, segments: list[Segment]) -> bool: # 调用 verify_anchors：执行对应业务步骤
    """门禁：每段 char 区间回读原文必须与段文本逐字一致。"""
    norm = normalize_newlines(text) # 调用 normalize_newlines：执行对应业务步骤
    return all(norm[s.char_start:s.char_end] == s.text for s in segments)  # 返回字符起始偏移、字符结束偏移，作为本步骤输出
