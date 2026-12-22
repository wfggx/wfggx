"""多格式文档抽取层回归测试：PDF/Word/Excel/TXT → 带页标记规范化文本，锚点 100%。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import io  # 引入 io：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import doc_extract  # 引入 app.domain.services：提供本模块所需的基础能力
from app.domain.services.parser import parse, verify_anchors  # 引入 app.domain.services.parser：提供本模块所需的基础能力


def _marked_ok(ex: doc_extract.ExtractedDoc) -> tuple[list, list[int]]: # 调用 _marked_ok：执行对应业务步骤
    segs, pages = parse(ex.text) # 调用 parse：执行对应业务步骤
    assert verify_anchors(ex.text, segs), "字符锚点必须逐字精确" # 调用 verify_anchors：执行对应业务步骤
    return segs, pages # 返回当前计算或渲染结果


def test_txt_plain(): # 调用 test_txt_plain：执行对应业务步骤
    ex = doc_extract.extract("The objective is clear.\n\nJoint force operates.".encode(), "x.txt") # 调用 encode：执行对应业务步骤
    assert ex.engine == "plain-text" # 按业务契约完成当前步骤处理
    assert ex.page_count == 0 # 按业务契约完成当前步骤处理
    segs, pages = _marked_ok(ex) # 调用 _marked_ok：执行对应业务步骤
    assert len(segs) == 2 # 调用 len：获取集合长度


def test_docx_paragraphs_and_table(): # 调用 test_docx_paragraphs_and_table：执行对应业务步骤
    from docx import Document  # 引入 docx：提供本模块所需的基础能力

    d = Document() # 调用 Document：执行对应业务步骤
    d.add_paragraph("The infantry battalion conducts offensive operations.") # 调用 add_paragraph：执行对应业务步骤
    d.add_paragraph("Mission command is the foundation of operations.") # 调用 add_paragraph：执行对应业务步骤
    t = d.add_table(rows=2, cols=2) # 调用 add_table：执行对应业务步骤
    t.cell(0, 0).text = "Function" # 调用 cell：执行对应业务步骤
    t.cell(0, 1).text = "Description" # 调用 cell：执行对应业务步骤
    t.cell(1, 0).text = "Movement" # 调用 cell：执行对应业务步骤
    t.cell(1, 1).text = "Maneuver and mobility" # 调用 cell：执行对应业务步骤
    buf = io.BytesIO() # 调用 BytesIO：执行对应业务步骤
    d.save(buf) # 调用 save：执行对应业务步骤

    ex = doc_extract.extract(buf.getvalue(), "test.docx") # 调用 getvalue：执行对应业务步骤
    assert ex.engine == "python-docx" # 按业务契约完成当前步骤处理
    assert ex.page_count >= 1 # 按业务契约完成当前步骤处理
    assert "===== PAGE 1 =====" in ex.text # 按业务契约完成当前步骤处理
    segs, pages = _marked_ok(ex) # 调用 _marked_ok：执行对应业务步骤
    assert any("infantry battalion" in s.text for s in segs) # 调用 any：执行对应业务步骤
    assert any("Movement | Maneuver" in s.text for s in segs), "表格行应转为管道分隔文本" # 调用 any：执行对应业务步骤


def test_docx_explicit_page_break(): # 调用 test_docx_explicit_page_break：执行对应业务步骤
    from docx import Document  # 引入 docx：提供本模块所需的基础能力
    from docx.enum.text import WD_BREAK  # 引入 docx.enum.text：提供本模块所需的基础能力

    d = Document() # 调用 Document：执行对应业务步骤
    d.add_paragraph("First page content about objectives.")  # 执行调用：页码
    p = d.add_paragraph() # 调用 add_paragraph：执行对应业务步骤
    p.add_run().add_break(WD_BREAK.PAGE) # 调用 add_break：执行对应业务步骤
    d.add_paragraph("Second page content about joint forces.")  # 执行调用：页码
    buf = io.BytesIO() # 调用 BytesIO：执行对应业务步骤
    d.save(buf) # 调用 save：执行对应业务步骤

    ex = doc_extract.extract(buf.getvalue(), "split.docx") # 调用 getvalue：执行对应业务步骤
    assert ex.page_count >= 2, "显式分页符应产生至少两页" # 按业务契约完成当前步骤处理
    segs, pages = _marked_ok(ex) # 调用 _marked_ok：执行对应业务步骤
    assert len(pages) >= 2 # 调用 len：获取集合长度


def test_xlsx_sheets_become_pages(): # 调用 test_xlsx_sheets_become_pages：执行对应业务步骤
    from openpyxl import Workbook  # 引入 openpyxl：提供本模块所需的基础能力

    wb = Workbook() # 调用 Workbook：执行对应业务步骤
    ws = wb.active # 设定 ws：保存当前步骤处理结果
    ws.title = "Terminology"  # 设定 标题：标题
    ws.append(["Term", "Definition", "Page"]) # 调用 append：追加条目到集合
    ws.append(["Objective", "The aim of operations", 3]) # 调用 append：追加条目到集合
    ws2 = wb.create_sheet("Tasks") # 调用 create_sheet：执行对应业务步骤
    ws2.append(["Task", "Level"]) # 调用 append：追加条目到集合
    ws2.append(["ART 1.1", "1"]) # 调用 append：追加条目到集合
    buf = io.BytesIO() # 调用 BytesIO：执行对应业务步骤
    wb.save(buf) # 调用 save：执行对应业务步骤

    ex = doc_extract.extract(buf.getvalue(), "data.xlsx") # 调用 getvalue：执行对应业务步骤
    assert ex.engine == "openpyxl" # 按业务契约完成当前步骤处理
    assert ex.page_count == 2, "每个工作表一页" # 按业务契约完成当前步骤处理
    segs, pages = _marked_ok(ex) # 调用 _marked_ok：执行对应业务步骤
    assert any("Objective" in s.text for s in segs) # 调用 any：执行对应业务步骤
    assert any("ART 1.1" in s.text for s in segs) # 调用 any：执行对应业务步骤


def test_unsupported_and_legacy_formats(): # 调用 test_unsupported_and_legacy_formats：执行对应业务步骤
    with pytest.raises(BadRequestError):  # 上下文管理：自动获取并释放资源
        doc_extract.extract(b"x", "old.doc") # 调用 extract：执行对应业务步骤
    with pytest.raises(BadRequestError):  # 上下文管理：自动获取并释放资源
        doc_extract.extract(b"x", "old.xls") # 调用 extract：执行对应业务步骤
    with pytest.raises(BadRequestError):  # 上下文管理：自动获取并释放资源
        doc_extract.extract(b"x", "noextension") # 调用 extract：执行对应业务步骤


def test_supported_ext_set(): # 调用 test_supported_ext_set：执行对应业务步骤
    assert doc_extract.SUPPORTED_EXT == {".txt", ".pdf", ".docx", ".xlsx"} # 按业务契约完成当前步骤处理
