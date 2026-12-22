"""分段解析器单测：锚点 100% 精确、分页、边界。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.domain.services.parser import parse, verify_anchors, normalize_newlines  # 引入 app.domain.services.parser：提供本模块所需的基础能力


def test_basic_pagination(): # 调用 test_basic_pagination：执行对应业务步骤
    text = "===== PAGE 1 =====\n\n第一段内容足够长用于测试。\n\n第二段内容也足够长用于测试。\n\n===== PAGE 2 =====\n\n第三段内容在第二页。\n" # 设定 text：保存当前步骤处理结果
    segs, pages = parse(text) # 调用 parse：执行对应业务步骤
    assert pages == [1, 2] # 按业务契约完成当前步骤处理
    assert len(segs) == 3 # 调用 len：获取集合长度
    assert verify_anchors(text, segs) # 调用 verify_anchors：执行对应业务步骤


def test_anchor_exactness(): # 调用 test_anchor_exactness：执行对应业务步骤
    text = "===== PAGE 1 =====\n\nThe commander shall coordinate all airspace control.\n\nRules apply here.\n" # 设定 text：保存当前步骤处理结果
    segs, _ = parse(text) # 调用 parse：执行对应业务步骤
    norm = normalize_newlines(text) # 调用 normalize_newlines：执行对应业务步骤
    for s in segs:  # 遍历处理：s in segs:，逐项执行下方逻辑
        assert norm[s.char_start:s.char_end] == s.text  # 处理字符起始偏移、字符结束偏移


def test_no_page_markers(): # 调用 test_no_page_markers：执行对应业务步骤
    text = "这是一段没有页标记的文本内容，应该按单页处理并且不能阻断。\n\n这是第二段。\n" # 设定 text：保存当前步骤处理结果
    segs, pages = parse(text) # 调用 parse：执行对应业务步骤
    assert pages == [1] # 按业务契约完成当前步骤处理
    assert len(segs) >= 1 # 调用 len：获取集合长度
    assert verify_anchors(text, segs) # 调用 verify_anchors：执行对应业务步骤


def test_crlf_normalization(): # 调用 test_crlf_normalization：执行对应业务步骤
    text = "===== PAGE 1 =====\r\n\r\n带 Windows 换行的段落内容测试。\r\n" # 设定 text：保存当前步骤处理结果
    segs, _ = parse(text) # 调用 parse：执行对应业务步骤
    assert verify_anchors(text, segs) # 调用 verify_anchors：执行对应业务步骤


def test_empty_text(): # 调用 test_empty_text：执行对应业务步骤
    segs, pages = parse("") # 调用 parse：执行对应业务步骤
    assert segs == [] # 按业务契约完成当前步骤处理
    assert pages == [1] # 按业务契约完成当前步骤处理
