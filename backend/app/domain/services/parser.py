"""条令文本分段解析器（灌数段 2，继承证据锚点 S12）。

规则：
- 按 `===== PAGE n =====` 切页（正则兼容空格变体）。
- 页内按空行切段；过长段落按句末标点二次切分。
- 每段记录 char_start/char_end（相对整篇原文的字符偏移），供证据高亮回溯。
- 锚点必须 100% 精确：每段 text 严格等于原文[char_start:char_end]。
纯函数，无 IO，便于单测。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

PAGE_RE = re.compile(r"^[ \t]*=+[ \t]*PAGE[ \t]+(\d+)[ \t]*=+[ \t]*$", re.IGNORECASE)
SENT_END_RE = re.compile(r"(?<=[。！？.!?;；])[ \t]+")


@dataclass
class Segment:
    para_index: int
    page_no: int
    text: str
    char_start: int
    char_end: int


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _split_by_blank_lines(chunk: str, chunk_start: int) -> list[tuple[str, int, int]]:
    """按一个或多个空行切分，返回 (文本, 绝对起, 绝对止)，锚点精确。"""
    result: list[tuple[str, int, int]] = []
    i = 0
    n = len(chunk)
    seg_start = 0
    while i < n:
        if chunk[i] == "\n":
            j = i
            while j < n and chunk[j] == "\n":
                j += 1
            # 中间允许空白行（仅含空格/tab）
            k = j
            while k < n and chunk[k] in " \t":
                k += 1
            if k < n and chunk[k] == "\n":
                j = k + 1
                while j < n and (chunk[j] in " \t\n"):
                    j += 1
            if j > i:
                block = chunk[seg_start:i]
                if block.strip():
                    lead = len(block) - len(block.lstrip())
                    tail = len(block) - len(block.rstrip())
                    s = seg_start + lead
                    e = i - tail
                    result.append((chunk[s:e], chunk_start + s, chunk_start + e))
                seg_start = j
                i = j
                continue
        i += 1
    tail_block = chunk[seg_start:]
    if tail_block.strip():
        lead = len(tail_block) - len(tail_block.lstrip())
        end_tail = len(tail_block) - len(tail_block.rstrip())
        s = seg_start + lead
        e = len(chunk) - end_tail
        result.append((chunk[s:e], chunk_start + s, chunk_start + e))
    return result


def _split_long(text: str, abs_start: int, max_len: int) -> list[tuple[str, int, int]]:
    """过长段落按句末标点切分，锚点精确。"""
    if len(text) <= max_len:
        return [(text, abs_start, abs_start + len(text))]
    out: list[tuple[str, int, int]] = []
    cursor = 0
    for m in SENT_END_RE.finditer(text):
        cut = m.start() + 1  # 包含标点
        if cut - cursor >= max_len // 2:
            piece = text[cursor:cut]
            if piece.strip():
                out.append((piece, abs_start + cursor, abs_start + cut))
            cursor = cut
    if cursor < len(text):
        piece = text[cursor:]
        if piece.strip():
            out.append((piece, abs_start + cursor, abs_start + len(text)))
    return out or [(text, abs_start, abs_start + len(text))]


def parse(text: str, min_len: int = 4, max_len: int = 800) -> tuple[list[Segment], list[int]]:
    """返回 (段落列表, 覆盖页码列表)。"""
    norm = normalize_newlines(text)
    lines = norm.splitlines(keepends=True)
    # 计算每行在 norm 中的起始偏移
    offsets: list[int] = []
    acc = 0
    for ln in lines:
        offsets.append(acc)
        acc += len(ln)

    page_marks: list[tuple[int, int, int]] = []  # (page_no, line_start, line_end含换行)
    for i, ln in enumerate(lines):
        m = PAGE_RE.match(ln.rstrip("\n"))
        if m:
            page_marks.append((int(m.group(1)), offsets[i], offsets[i] + len(ln)))

    spans: list[tuple[int, int, int]] = []
    if not page_marks:
        spans = [(1, 0, len(norm))]
    else:
        for i, (page_no, _, line_end) in enumerate(page_marks):
            end = page_marks[i + 1][1] if i + 1 < len(page_marks) else len(norm)
            spans.append((page_no, line_end, end))

    segments: list[Segment] = []
    idx = 0
    pages: set[int] = set()
    for page_no, start, end in spans:
        pages.add(page_no)
        chunk = norm[start:end]
        for block, bstart, bend in _split_by_blank_lines(chunk, start):
            for piece, pstart, pend in _split_long(block, bstart, max_len):
                if len(piece.strip()) < min_len:
                    continue
                segments.append(Segment(idx, page_no, piece, pstart, pend))
                idx += 1
    return segments, sorted(pages)


def verify_anchors(text: str, segments: list[Segment]) -> bool:
    """门禁：每段 char 区间回读原文必须与段文本逐字一致。"""
    norm = normalize_newlines(text)
    return all(norm[s.char_start:s.char_end] == s.text for s in segments)
