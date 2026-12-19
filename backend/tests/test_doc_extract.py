"""多格式文档抽取层回归测试：PDF/Word/Excel/TXT → 带页标记规范化文本，锚点 100%。"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.errors import BadRequestError
from app.domain.services import doc_extract
from app.domain.services.parser import parse, verify_anchors


def _marked_ok(ex: doc_extract.ExtractedDoc) -> tuple[list, list[int]]:
    segs, pages = parse(ex.text)
    assert verify_anchors(ex.text, segs), "字符锚点必须逐字精确"
    return segs, pages


def test_txt_plain():
    ex = doc_extract.extract("The objective is clear.\n\nJoint force operates.".encode(), "x.txt")
    assert ex.engine == "plain-text"
    assert ex.page_count == 0
    segs, pages = _marked_ok(ex)
    assert len(segs) == 2


def test_docx_paragraphs_and_table():
    from docx import Document

    d = Document()
    d.add_paragraph("The infantry battalion conducts offensive operations.")
    d.add_paragraph("Mission command is the foundation of operations.")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "Function"
    t.cell(0, 1).text = "Description"
    t.cell(1, 0).text = "Movement"
    t.cell(1, 1).text = "Maneuver and mobility"
    buf = io.BytesIO()
    d.save(buf)

    ex = doc_extract.extract(buf.getvalue(), "test.docx")
    assert ex.engine == "python-docx"
    assert ex.page_count >= 1
    assert "===== PAGE 1 =====" in ex.text
    segs, pages = _marked_ok(ex)
    assert any("infantry battalion" in s.text for s in segs)
    assert any("Movement | Maneuver" in s.text for s in segs), "表格行应转为管道分隔文本"


def test_docx_explicit_page_break():
    from docx import Document
    from docx.enum.text import WD_BREAK

    d = Document()
    d.add_paragraph("First page content about objectives.")
    p = d.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    d.add_paragraph("Second page content about joint forces.")
    buf = io.BytesIO()
    d.save(buf)

    ex = doc_extract.extract(buf.getvalue(), "split.docx")
    assert ex.page_count >= 2, "显式分页符应产生至少两页"
    segs, pages = _marked_ok(ex)
    assert len(pages) >= 2


def test_xlsx_sheets_become_pages():
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Terminology"
    ws.append(["Term", "Definition", "Page"])
    ws.append(["Objective", "The aim of operations", 3])
    ws2 = wb.create_sheet("Tasks")
    ws2.append(["Task", "Level"])
    ws2.append(["ART 1.1", "1"])
    buf = io.BytesIO()
    wb.save(buf)

    ex = doc_extract.extract(buf.getvalue(), "data.xlsx")
    assert ex.engine == "openpyxl"
    assert ex.page_count == 2, "每个工作表一页"
    segs, pages = _marked_ok(ex)
    assert any("Objective" in s.text for s in segs)
    assert any("ART 1.1" in s.text for s in segs)


def test_unsupported_and_legacy_formats():
    with pytest.raises(BadRequestError):
        doc_extract.extract(b"x", "old.doc")
    with pytest.raises(BadRequestError):
        doc_extract.extract(b"x", "old.xls")
    with pytest.raises(BadRequestError):
        doc_extract.extract(b"x", "noextension")


def test_supported_ext_set():
    assert doc_extract.SUPPORTED_EXT == {".txt", ".pdf", ".docx", ".xlsx"}
