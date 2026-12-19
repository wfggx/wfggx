"""多格式文档文本抽取层（导入阶段）。

把 PDF / Word(.docx) / Excel(.xlsx) / TXT 统一抽取为带 `===== PAGE n =====`
页标记的规范化纯文本，供下游 parser.parse() 直接分段。

设计要点：
- 解析器零改动：页标记与现有 TXT 契约完全一致，char 锚点仍逐字精确。
- 原文溯源：原始二进制仍落盘（{hash}{ext}）；规范化文本另存 {hash}.normalized.txt。
- 逐页/逐表抽取：PDF 用真实页数；Word 用显式分页符 + 逻辑分页；Excel 每工作表一页。
- 降级稳健：单页/单表抽取失败记警告并跳过，不中断整篇导入。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

SUPPORTED_EXT = {".txt", ".pdf", ".docx", ".xlsx"}
# 老二进制格式需先转换，库不支持，明确提示而非静默失败
CONVERT_HINT_EXT = {".doc": "请另存为 .docx 后重试", ".xls": "请另存为 .xlsx 后重试"}


@dataclass
class ExtractedDoc:
    text: str                      # 带 ===== PAGE n ===== 标记的规范化文本
    page_count: int                # 页数（PDF 真实页；Word 逻辑页；Excel 工作表数）
    engine: str                    # 抽取引擎标识，便于界面展示
    warnings: list[str] = field(default_factory=list)


def _page_block(page_no: int, body: str) -> str:
    return f"===== PAGE {page_no} =====\n\n{body.strip()}\n"


def _extract_txt(content: bytes) -> ExtractedDoc:
    text = content.decode("utf-8", errors="replace")
    return ExtractedDoc(text=text, page_count=0, engine="plain-text")


def _extract_pdf(content: bytes) -> ExtractedDoc:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(content))
    warnings: list[str] = []
    blocks: list[str] = []
    empty_pages = 0
    for i, page in enumerate(reader.pages, 1):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:  # 单页解析失败不中断整篇
            page_text = ""
            warnings.append(f"第 {i} 页文本抽取失败：{type(exc).__name__}")
        if not page_text.strip():
            empty_pages += 1
        blocks.append(_page_block(i, page_text))
    if empty_pages:
        warnings.append(f"{empty_pages} 页无可抽取文本（可能为扫描件/图片页）")
    return ExtractedDoc(
        text="\n".join(blocks), page_count=len(reader.pages),
        engine="pypdf", warnings=warnings,
    )


def _iter_docx_blocks(doc) -> list[str]:
    """按文档顺序产出文本块（段落 + 表格行），并识别显式分页符。"""
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    blocks: list[str] = []
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            para = Paragraph(child, doc)
            txt = para.text.strip()
            # 显式分页符须在文本判空之前检测：仅含分页符的空段落同样有效
            brs = [b for b in child.findall(".//" + qn("w:br"))
                   if b.get(qn("w:type")) == "page"]
            if brs:
                if txt:
                    blocks.append(txt)
                for _ in brs:
                    blocks.append("__PAGE_BREAK__")
                continue
            if not txt:
                continue
            blocks.append(txt)
        elif child.tag == qn("w:tbl"):
            table = Table(child, doc)
            for row in table.rows:
                cells = [c.text.strip().replace("\n", " / ") for c in row.cells]
                line = " | ".join(c for c in cells if c)
                if line.strip():
                    blocks.append(line)
    return blocks


def _extract_docx(content: bytes, logical_page_size: int = 60) -> ExtractedDoc:
    from docx import Document

    doc = Document(BytesIO(content))
    blocks = _iter_docx_blocks(doc)
    warnings: list[str] = []
    pages: list[list[str]] = [[]]
    for b in blocks:
        if b == "__PAGE_BREAK__":
            if pages[-1]:
                pages.append([])
            continue
        pages[-1].append(b)
        # 无显式分页符时按逻辑页切分，避免整篇挤进单页
        if logical_page_size and len(pages[-1]) >= logical_page_size:
            pages.append([])
    pages = [p for p in pages if p]
    if not pages:
        warnings.append("Word 文档未抽取到段落或表格文本")
    body_text = "\n\n".join(
        _page_block(i, "\n\n".join(p)).strip() for i, p in enumerate(pages, 1)
    )
    if logical_page_size and len(pages) > 1:
        warnings.append(f"Word 无原生页码，按显式分页符 + 每 {logical_page_size} 段逻辑分页，共 {len(pages)} 页")
    return ExtractedDoc(text=body_text, page_count=len(pages), engine="python-docx", warnings=warnings)


def _extract_xlsx(content: bytes) -> ExtractedDoc:
    from openpyxl import load_workbook

    wb = load_workbook(BytesIO(content), read_only=True, data_only=True)
    warnings: list[str] = []
    pages: list[str] = []
    for ws in wb.worksheets:
        lines: list[str] = [f"工作表：{ws.title}"]
        for row in ws.iter_rows(values_only=True):
            cells = ["" if v is None else str(v).strip() for v in row]
            line = " | ".join(c for c in cells if c)
            if line.strip():
                lines.append(line)
        pages.append(_page_block(len(pages) + 1, "\n".join(lines)))
    if not pages:
        warnings.append("Excel 工作簿无可见工作表")
    return ExtractedDoc(
        text="\n".join(pages), page_count=len(pages),
        engine="openpyxl", warnings=warnings,
    )


def extract(content: bytes, filename: str) -> ExtractedDoc:
    """按扩展名路由抽取，输出统一页标记文本。"""
    ext = Path(filename).suffix.lower()
    if ext in CONVERT_HINT_EXT:
        from app.core.errors import BadRequestError
        raise BadRequestError(f"暂不支持 {ext} 格式：{CONVERT_HINT_EXT[ext]}")
    if ext not in SUPPORTED_EXT:
        from app.core.errors import BadRequestError
        raise BadRequestError(
            f"暂不支持 {ext or '无扩展名'} 格式，支持：TXT / PDF / Word(.docx) / Excel(.xlsx)"
        )
    if ext == ".txt":
        return _extract_txt(content)
    if ext == ".pdf":
        return _extract_pdf(content)
    if ext == ".docx":
        return _extract_docx(content)
    return _extract_xlsx(content)


def to_normalized_text(content: bytes, filename: str) -> ExtractedDoc:
    """抽取并在必要时补页标记：TXT 原文若已含 PAGE 标记则原样使用。"""
    result = extract(content, filename)
    if result.page_count == 0:  # TXT：页数交由 parse 计算，这里不强行加标记
        return result
    return result
