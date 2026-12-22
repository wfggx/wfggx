"""多格式文档文本抽取层（导入阶段）。

把 PDF / Word(.docx) / Excel(.xlsx) / TXT 统一抽取为带 `===== PAGE n =====`
页标记的规范化纯文本，供下游 parser.parse() 直接分段。

设计要点：
- 解析器零改动：页标记与现有 TXT 契约完全一致，char 锚点仍逐字精确。
- 原文溯源：原始二进制仍落盘（{hash}{ext}）；规范化文本另存 {hash}.normalized.txt。
- 逐页/逐表抽取：PDF 用真实页数；Word 用显式分页符 + 逻辑分页；Excel 每工作表一页。
- 降级稳健：单页/单表抽取失败记警告并跳过，不中断整篇导入。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from dataclasses import dataclass, field  # 引入 dataclasses：提供本模块所需的基础能力
from io import BytesIO  # 引入 io：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

SUPPORTED_EXT = {".txt", ".pdf", ".docx", ".xlsx"} # 定义模块级常量 SUPPORTED_EXT，约束处理边界
# 老二进制格式需先转换，库不支持，明确提示而非静默失败
CONVERT_HINT_EXT = {".doc": "请另存为 .docx 后重试", ".xls": "请另存为 .xlsx 后重试"}


@dataclass # 按业务契约完成当前步骤处理
class ExtractedDoc:  # 定义类 ExtractedDoc：承载领域数据结构与行为
    text: str                      # 带 ===== PAGE n ===== 标记的规范化文本
    page_count: int                # 页数（PDF 真实页；Word 逻辑页；Excel 工作表数）
    engine: str                    # 抽取引擎标识，便于界面展示
    warnings: list[str] = field(default_factory=list) # 接口入参 warnings，由调用方按契约传入


def _page_block(page_no: int, body: str) -> str:  # 定义 _page_block：请求体
    return f"===== PAGE {page_no} =====\n\n{body.strip()}\n"  # 返回请求体，作为本步骤输出


def _extract_txt(content: bytes) -> ExtractedDoc: # 调用 _extract_txt：执行对应业务步骤
    text = content.decode("utf-8", errors="replace") # 调用 decode：执行对应业务步骤
    return ExtractedDoc(text=text, page_count=0, engine="plain-text") # 调用 ExtractedDoc：执行对应业务步骤


def _extract_pdf(content: bytes) -> ExtractedDoc: # 调用 _extract_pdf：执行对应业务步骤
    from pypdf import PdfReader  # 引入 pypdf：提供本模块所需的基础能力

    reader = PdfReader(BytesIO(content)) # 调用 BytesIO：执行对应业务步骤
    warnings: list[str] = [] # 接口入参 warnings，由调用方按契约传入
    blocks: list[str] = [] # 接口入参 blocks，由调用方按契约传入
    empty_pages = 0 # 设定 empty_pages：保存当前步骤处理结果
    for i, page in enumerate(reader.pages, 1):  # 遍历处理：页码，逐项执行下方逻辑
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            page_text = page.extract_text() or ""  # 设定 page_text：页码
        except Exception as exc:  # 单页解析失败不中断整篇
            page_text = "" # 设定 page_text：保存当前步骤处理结果
            warnings.append(f"第 {i} 页文本抽取失败：{type(exc).__name__}") # 调用 type：执行对应业务步骤
        if not page_text.strip():  # 条件判定：not page_text.strip():，命中后进入对应处理分支
            empty_pages += 1 # 传入 empty_pages + 参数
        blocks.append(_page_block(i, page_text)) # 调用 _page_block：执行对应业务步骤
    if empty_pages:  # 条件判定：empty_pages:，命中后进入对应处理分支
        warnings.append(f"{empty_pages} 页无可抽取文本（可能为扫描件/图片页）") # 调用 append：追加条目到集合
    return ExtractedDoc( # 调用 ExtractedDoc：执行对应业务步骤
        text="\n".join(blocks), page_count=len(reader.pages), # 调用 len：获取集合长度
        engine="pypdf", warnings=warnings, # 设定 engine：保存当前步骤处理结果
    )


def _iter_docx_blocks(doc) -> list[str]: # 调用 _iter_docx_blocks：执行对应业务步骤
    """按文档顺序产出文本块（段落 + 表格行），并识别显式分页符。"""
    from docx.oxml.ns import qn  # 引入 docx.oxml.ns：提供本模块所需的基础能力
    from docx.table import Table  # 引入 docx.table：提供本模块所需的基础能力
    from docx.text.paragraph import Paragraph  # 引入 docx.text.paragraph：提供本模块所需的基础能力

    blocks: list[str] = [] # 接口入参 blocks，由调用方按契约传入
    body = doc.element.body  # 接收请求体入参，供本步骤按该维度处理
    for child in body.iterchildren():  # 遍历处理：请求体，逐项执行下方逻辑
        if child.tag == qn("w:p"):  # 条件判定：child.tag == qn("w:p"):，命中后进入对应处理分支
            para = Paragraph(child, doc) # 调用 Paragraph：执行对应业务步骤
            txt = para.text.strip() # 调用 strip：执行对应业务步骤
            # 显式分页符须在文本判空之前检测：仅含分页符的空段落同样有效
            brs = [b for b in child.findall(".//" + qn("w:br"))
                   if b.get(qn("w:type")) == "page"]  # 条件判定：页码，命中后进入对应处理分支
            if brs:  # 条件判定：brs:，命中后进入对应处理分支
                if txt:  # 条件判定：txt:，命中后进入对应处理分支
                    blocks.append(txt) # 调用 append：追加条目到集合
                for _ in brs:  # 遍历处理：_ in brs:，逐项执行下方逻辑
                    blocks.append("__PAGE_BREAK__") # 调用 append：追加条目到集合
                continue # 按业务契约完成当前步骤处理
            if not txt:  # 条件判定：not txt:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            blocks.append(txt) # 调用 append：追加条目到集合
        elif child.tag == qn("w:tbl"):  # 条件判定：f child.tag == qn("w:tbl"):，命中后进入对应处理分支
            table = Table(child, doc) # 调用 Table：执行对应业务步骤
            for row in table.rows:  # 遍历处理：row in table.rows:，逐项执行下方逻辑
                cells = [c.text.strip().replace("\n", " / ") for c in row.cells] # 调用 replace：执行对应业务步骤
                line = " | ".join(c for c in cells if c) # 调用 join：执行对应业务步骤
                if line.strip():  # 条件判定：line.strip():，命中后进入对应处理分支
                    blocks.append(line) # 调用 append：追加条目到集合
    return blocks # 返回当前计算或渲染结果


def _extract_docx(content: bytes, logical_page_size: int = 60) -> ExtractedDoc: # 调用 _extract_docx：执行对应业务步骤
    from docx import Document  # 引入 docx：提供本模块所需的基础能力

    doc = Document(BytesIO(content)) # 调用 BytesIO：执行对应业务步骤
    blocks = _iter_docx_blocks(doc) # 调用 _iter_docx_blocks：执行对应业务步骤
    warnings: list[str] = [] # 接口入参 warnings，由调用方按契约传入
    pages: list[list[str]] = [[]] # 接口入参 pages，由调用方按契约传入
    for b in blocks:  # 遍历处理：b in blocks:，逐项执行下方逻辑
        if b == "__PAGE_BREAK__":  # 条件判定：b == "__PAGE_BREAK__":，命中后进入对应处理分支
            if pages[-1]:  # 条件判定：pages[-1]:，命中后进入对应处理分支
                pages.append([]) # 调用 append：追加条目到集合
            continue # 按业务契约完成当前步骤处理
        pages[-1].append(b) # 调用 append：追加条目到集合
        # 无显式分页符时按逻辑页切分，避免整篇挤进单页
        if logical_page_size and len(pages[-1]) >= logical_page_size:
            pages.append([]) # 调用 append：追加条目到集合
    pages = [p for p in pages if p] # 设定 pages：保存当前步骤处理结果
    if not pages:  # 条件判定：not pages:，命中后进入对应处理分支
        warnings.append("Word 文档未抽取到段落或表格文本") # 调用 append：追加条目到集合
    body_text = "\n\n".join( # 调用 join：执行对应业务步骤
        _page_block(i, "\n\n".join(p)).strip() for i, p in enumerate(pages, 1) # 调用 enumerate：带序号遍历集合
    )
    if logical_page_size and len(pages) > 1:  # 条件判定：logical_page_size and len(pages) > 1:，命中后进入对应处理分支
        warnings.append(f"Word 无原生页码，按显式分页符 + 每 {logical_page_size} 段逻辑分页，共 {len(pages)} 页") # 调用 len：获取集合长度
    return ExtractedDoc(text=body_text, page_count=len(pages), engine="python-docx", warnings=warnings) # 调用 len：获取集合长度


def _extract_xlsx(content: bytes) -> ExtractedDoc: # 调用 _extract_xlsx：执行对应业务步骤
    from openpyxl import load_workbook  # 引入 openpyxl：提供本模块所需的基础能力

    wb = load_workbook(BytesIO(content), read_only=True, data_only=True) # 调用 BytesIO：执行对应业务步骤
    warnings: list[str] = [] # 接口入参 warnings，由调用方按契约传入
    pages: list[str] = [] # 接口入参 pages，由调用方按契约传入
    for ws in wb.worksheets:  # 遍历处理：ws in wb.worksheets:，逐项执行下方逻辑
        lines: list[str] = [f"工作表：{ws.title}"] # 接口入参 lines，由调用方按契约传入
        for row in ws.iter_rows(values_only=True):  # 遍历处理：row in ws.iter_rows(values_only=True):，逐项执行下方逻辑
            cells = ["" if v is None else str(v).strip() for v in row] # 调用 strip：执行对应业务步骤
            line = " | ".join(c for c in cells if c) # 调用 join：执行对应业务步骤
            if line.strip():  # 条件判定：line.strip():，命中后进入对应处理分支
                lines.append(line) # 调用 append：追加条目到集合
        pages.append(_page_block(len(pages) + 1, "\n".join(lines))) # 调用 join：执行对应业务步骤
    if not pages:  # 条件判定：not pages:，命中后进入对应处理分支
        warnings.append("Excel 工作簿无可见工作表") # 调用 append：追加条目到集合
    return ExtractedDoc( # 调用 ExtractedDoc：执行对应业务步骤
        text="\n".join(pages), page_count=len(pages), # 调用 len：获取集合长度
        engine="openpyxl", warnings=warnings, # 设定 engine：保存当前步骤处理结果
    )


def extract(content: bytes, filename: str) -> ExtractedDoc: # 调用 extract：执行对应业务步骤
    """按扩展名路由抽取，输出统一页标记文本。"""
    ext = Path(filename).suffix.lower() # 调用 lower：执行对应业务步骤
    if ext in CONVERT_HINT_EXT:  # 条件判定：ext in CONVERT_HINT_EXT:，命中后进入对应处理分支
        from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise BadRequestError(f"暂不支持 {ext} 格式：{CONVERT_HINT_EXT[ext]}")  # 抛出异常：BadRequestError(f"暂不支持 {ext} 格式：{CONVERT_HINT_EXT[，中止当前流程并向上层传播
    if ext not in SUPPORTED_EXT:  # 条件判定：ext not in SUPPORTED_EXT:，命中后进入对应处理分支
        from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise BadRequestError(  # 抛出异常：BadRequestError(，中止当前流程并向上层传播
            f"暂不支持 {ext or '无扩展名'} 格式，支持：TXT / PDF / Word(.docx) / Excel(.xlsx)" # 调用 Excel：执行对应业务步骤
        )
    if ext == ".txt":  # 条件判定：ext == ".txt":，命中后进入对应处理分支
        return _extract_txt(content) # 调用 _extract_txt：执行对应业务步骤
    if ext == ".pdf":  # 条件判定：ext == ".pdf":，命中后进入对应处理分支
        return _extract_pdf(content) # 调用 _extract_pdf：执行对应业务步骤
    if ext == ".docx":  # 条件判定：ext == ".docx":，命中后进入对应处理分支
        return _extract_docx(content) # 调用 _extract_docx：执行对应业务步骤
    return _extract_xlsx(content) # 调用 _extract_xlsx：执行对应业务步骤


def to_normalized_text(content: bytes, filename: str) -> ExtractedDoc: # 调用 to_normalized_text：执行对应业务步骤
    """抽取并在必要时补页标记：TXT 原文若已含 PAGE 标记则原样使用。"""
    result = extract(content, filename)  # 设定 结果：结果
    if result.page_count == 0:  # TXT：页数交由 parse 计算，这里不强行加标记
        return result  # 返回结果，作为本步骤输出
    return result  # 返回结果，作为本步骤输出
