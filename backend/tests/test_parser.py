"""分段解析器单测：锚点 100% 精确、分页、边界。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.domain.services.parser import parse, verify_anchors, normalize_newlines


def test_basic_pagination():
    text = "===== PAGE 1 =====\n\n第一段内容足够长用于测试。\n\n第二段内容也足够长用于测试。\n\n===== PAGE 2 =====\n\n第三段内容在第二页。\n"
    segs, pages = parse(text)
    assert pages == [1, 2]
    assert len(segs) == 3
    assert verify_anchors(text, segs)


def test_anchor_exactness():
    text = "===== PAGE 1 =====\n\nThe commander shall coordinate all airspace control.\n\nRules apply here.\n"
    segs, _ = parse(text)
    norm = normalize_newlines(text)
    for s in segs:
        assert norm[s.char_start:s.char_end] == s.text


def test_no_page_markers():
    text = "这是一段没有页标记的文本内容，应该按单页处理并且不能阻断。\n\n这是第二段。\n"
    segs, pages = parse(text)
    assert pages == [1]
    assert len(segs) >= 1
    assert verify_anchors(text, segs)


def test_crlf_normalization():
    text = "===== PAGE 1 =====\r\n\r\n带 Windows 换行的段落内容测试。\r\n"
    segs, _ = parse(text)
    assert verify_anchors(text, segs)


def test_empty_text():
    segs, pages = parse("")
    assert segs == []
    assert pages == [1]
