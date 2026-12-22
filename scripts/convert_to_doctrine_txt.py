#!/usr/bin/env python3
"""真实条令文件 → 平台可灌数 TXT（保留页码标记，证据锚点精确）。

支持：
  - PDF   按页提取文本，写 `===== PAGE n =====`
  - DOCX  按段落提取；若文中含显式分页符则分页，否则按固定段落数近似分页
  - TXT   原样规范化（确保空行分段）

输出格式严格匹配后端解析器（app/domain/services/parser.py）：
  - 页标记：===== PAGE n =====
  - 页内段落用空行分隔

用法：
  python scripts/convert_to_doctrine_txt.py --input 真实条令.pdf --output data/real_doctrine.txt
  python scripts/convert_to_doctrine_txt.py --input  real.docx --output data/real_doctrine.txt --paras-per-page 12
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import argparse  # 引入 argparse：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

PAGE_MARK = "===== PAGE {n} =====\n" # 定义模块级常量 PAGE_MARK，约束处理边界
_WORD_GAP = "\ue000"  # 私用区字符：临时标记「原始 2+ 空格 = 真实词边界」


def _restore_spaced_letters(line: str) -> str: # 调用 _restore_spaced_letters：执行对应业务步骤
    """修复 PDF 字体编码造成的字母间距：D I S T R I B U T I O N → DISTRIBUTION。

    连续 3 个以上「单字母 + 单空格」几乎必为字体编码间距（正常英文不出现）。
    词边界已由 _WORD_GAP 占位，不会被跨词合并。
    """
    return re.sub( # 调用 sub：执行对应业务步骤
        r"\b(?:[A-Za-z] ){2,}[A-Za-z]\b", # 调用 b：执行对应业务步骤
        lambda m: m.group(0).replace(" ", ""), # 调用 replace：执行对应业务步骤
        line,  # 处理line,
    )


def clean(text: str) -> str: # 调用 clean：执行对应业务步骤
    """清洗文本：修复 PDF 字母间距、统一换行、去控制字符、压缩空白，保留段落空行。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n") # 调用 replace：执行对应业务步骤
    text = text.replace("\x00", "").replace(_WORD_GAP, "") # 调用 replace：执行对应业务步骤
    lines: list[str] = [] # 接口入参 lines，由调用方按契约传入
    for raw in text.split("\n"):  # 遍历处理：raw in text.split("\n"):，逐项执行下方逻辑
        # 原始 2+ 空格先标记为词边界，再压缩单空格（字母间距），修复后还原
        ln = re.sub(r"[\t ]{2,}", _WORD_GAP, raw)
        ln = re.sub(r"[ ]+", " ", ln) # 调用 sub：执行对应业务步骤
        ln = _restore_spaced_letters(ln) # 调用 _restore_spaced_letters：执行对应业务步骤
        ln = ln.replace(_WORD_GAP, " ").strip() # 调用 strip：执行对应业务步骤
        lines.append(ln) # 调用 append：追加条目到集合
    # 压缩连续空行为单个
    out: list[str] = []
    blank = False # 设定 blank：保存当前步骤处理结果
    for ln in lines:  # 遍历处理：ln in lines:，逐项执行下方逻辑
        if ln == "":  # 条件判定：ln == "":，命中后进入对应处理分支
            if not blank:  # 条件判定：not blank:，命中后进入对应处理分支
                out.append("") # 调用 append：追加条目到集合
            blank = True # 设定 blank：保存当前步骤处理结果
        else:  # 兜底分支：上述条件均未命中时执行
            out.append(ln) # 调用 append：追加条目到集合
            blank = False # 设定 blank：保存当前步骤处理结果
    return "\n".join(out).strip() # 调用 strip：执行对应业务步骤


def from_pdf(path: Path) -> str: # 调用 from_pdf：执行对应业务步骤
    from pypdf import PdfReader  # 引入 pypdf：提供本模块所需的基础能力
    reader = PdfReader(str(path)) # 调用 str：转换为字符串
    pages: list[str] = [] # 接口入参 pages，由调用方按契约传入
    for i, page in enumerate(reader.pages, 1):  # 遍历处理：页码，逐项执行下方逻辑
        raw = page.extract_text() or ""  # 设定 raw：页码
        pages.append(clean(raw)) # 调用 clean：执行对应业务步骤
    return assemble(pages) # 调用 assemble：执行对应业务步骤


def from_docx(path: Path, paras_per_page: int) -> str: # 调用 from_docx：执行对应业务步骤
    from docx import Document  # 引入 docx：提供本模块所需的基础能力
    from docx.enum.text import WD_BREAK  # 引入 docx.enum.text：提供本模块所需的基础能力
    doc = Document(str(path)) # 调用 str：转换为字符串
    pages: list[str] = [] # 接口入参 pages，由调用方按契约传入
    current: list[str] = [] # 接口入参 current，由调用方按契约传入

    def flush() -> None: # 调用 flush：执行对应业务步骤
        nonlocal current # 按业务契约完成当前步骤处理
        txt = clean("\n".join(current)) # 调用 join：执行对应业务步骤
        if txt:  # 条件判定：txt:，命中后进入对应处理分支
            pages.append(txt) # 调用 append：追加条目到集合
        current = [] # 设定 current：保存当前步骤处理结果

    for para in doc.paragraphs:  # 遍历处理：para in doc.paragraphs:，逐项执行下方逻辑
        text = para.text.strip() # 调用 strip：执行对应业务步骤
        if not text:  # 条件判定：not text:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        # 检测显式分页符
        has_break = any(
            run._element.xml.find("w:br") != -1 and "type=\"page\"" in run._element.xml # 传入或设定 对应字段：页码
            for run in para.runs  # 遍历处理：run in para.runs，逐项执行下方逻辑
        )
        if has_break:  # 条件判定：has_break:，命中后进入对应处理分支
            current.append(text) # 调用 append：追加条目到集合
            flush()  # 执行调用：flush()
        else:  # 兜底分支：上述条件均未命中时执行
            current.append(text) # 调用 append：追加条目到集合
            if paras_per_page > 0 and len(current) >= paras_per_page:  # 条件判定：paras_per_page > 0 and len(current) >= paras_，命中后进入对应处理分支
                flush()  # 执行调用：flush()
    flush()  # 执行调用：flush()
    if not pages:  # 条件判定：not pages:，命中后进入对应处理分支
        # 兜底：整篇作为一页
        pages = [clean("\n".join(p.text for p in doc.paragraphs if p.text.strip()))]
    return assemble(pages) # 调用 assemble：执行对应业务步骤


def _parse_pages(spec: str) -> set[int] | None: # 调用 _parse_pages：执行对应业务步骤
    """解析页范围：'17-70' 或 '17,20,25'；非法返回 None（不过滤）。"""
    spec = spec.strip() # 调用 strip：执行对应业务步骤
    if not spec:  # 条件判定：not spec:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    out: set[int] = set() # 接口入参 out，由调用方按契约传入
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        for part in spec.split(","):  # 遍历处理：part in spec.split(","):，逐项执行下方逻辑
            part = part.strip() # 调用 strip：执行对应业务步骤
            if "-" in part:  # 条件判定："-" in part:，命中后进入对应处理分支
                a, b = part.split("-", 1) # 调用 split：执行对应业务步骤
                out.update(range(int(a), int(b) + 1)) # 调用 int：转换为整数
            else:  # 兜底分支：上述条件均未命中时执行
                out.add(int(part)) # 调用 int：转换为整数
    except ValueError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return None # 返回当前计算或渲染结果
    return out or None # 返回当前计算或渲染结果


def from_txt(path: Path) -> str: # 调用 from_txt：执行对应业务步骤
    raw = path.read_text(encoding="utf-8", errors="ignore") # 调用 read_text：读取文件内容
    # 若已有页标记，仅规范化；否则包成单页
    if re.search(r"=+\s*PAGE\s+\d+\s*=+", raw, re.IGNORECASE):
        return clean(raw) + "\n" # 调用 clean：执行对应业务步骤
    return assemble([clean(raw)]) # 调用 clean：执行对应业务步骤


def assemble(pages: list[str]) -> str: # 调用 assemble：执行对应业务步骤
    parts: list[str] = [] # 接口入参 parts，由调用方按契约传入
    for i, body in enumerate(pages, 1):  # 遍历处理：请求体，逐项执行下方逻辑
        body = body.strip()  # 接收请求体入参，供本步骤按该维度处理
        if not body:  # 条件判定：请求体，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        parts.append(PAGE_MARK.format(n=i)) # 调用 format：按模板格式化文本
        parts.append(body)  # 执行调用：请求体
        parts.append("")  # 页间空行
    return "\n".join(parts).strip() + "\n" # 调用 strip：执行对应业务步骤


def main() -> int: # 调用 main：执行对应业务步骤
    ap = argparse.ArgumentParser(description="真实条令 → 可灌数 TXT") # 调用 ArgumentParser：执行对应业务步骤
    ap.add_argument("--input", required=True, help="输入文件路径（pdf/docx/txt）") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--output", required=True, help="输出 TXT 路径") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--paras-per-page", type=int, default=0,  # 设定 页码：页码
                    help="DOCX 无显式分页时每页段落数近似值；0 表示整篇一页") # 设定 help：保存当前步骤处理结果
    ap.add_argument("--pages", default=None, # 调用 add_argument：执行对应业务步骤
                    help="页码范围，如 17-70 或 17,20,25；仅保留范围内的页（页码为 PDF 物理页）") # 设定 help：保存当前步骤处理结果
    args = ap.parse_args() # 调用 parse_args：执行对应业务步骤

    src = Path(args.input) # 调用 Path：执行对应业务步骤
    if not src.exists():  # 条件判定：not src.exists():，命中后进入对应处理分支
        print(f"错误：文件不存在 {src}", file=sys.stderr) # 传入或设定 对应字段：按业务契约赋值
        return 1 # 返回当前计算或渲染结果
    ext = src.suffix.lower() # 调用 lower：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        if ext == ".pdf":  # 条件判定：ext == ".pdf":，命中后进入对应处理分支
            text = from_pdf(src) # 调用 from_pdf：执行对应业务步骤
        elif ext == ".docx":  # 条件判定：f ext == ".docx":，命中后进入对应处理分支
            text = from_docx(src, args.paras_per_page) # 调用 from_docx：执行对应业务步骤
        elif ext == ".txt":  # 条件判定：f ext == ".txt":，命中后进入对应处理分支
            text = from_txt(src) # 调用 from_txt：执行对应业务步骤
        else:  # 兜底分支：上述条件均未命中时执行
            print(f"错误：不支持的格式 {ext}（仅 pdf/docx/txt）", file=sys.stderr) # 传入或设定 对应字段：按业务契约赋值
            return 1 # 返回当前计算或渲染结果
    except Exception as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        print(f"转换失败：{e}", file=sys.stderr) # 传入或设定 对应字段：按业务契约赋值
        return 1 # 返回当前计算或渲染结果

    # 页范围筛选（在 assemble 之后按页标记过滤，保持真实物理页码）
    if args.pages:
        wanted = _parse_pages(args.pages) # 调用 _parse_pages：执行对应业务步骤
        if wanted is not None:  # 条件判定：wanted is not None:，命中后进入对应处理分支
            chunks = re.split(r'(?m)^(=+[ \t]*PAGE[ \t]+(\d+)[ \t]*=+)[ \t]*$', text) # 调用 split：执行对应业务步骤
            # chunks: [pre, mark, num, body, mark, num, body, ...]
            kept: list[str] = []
            for i in range(1, len(chunks), 3):  # 遍历处理：i in range(1, len(chunks), 3):，逐项执行下方逻辑
                mark, num, body = chunks[i], int(chunks[i + 1]), chunks[i + 2]  # 设定 请求体：请求体
                if num in wanted:  # 条件判定：num in wanted:，命中后进入对应处理分支
                    kept.append(mark + "\n" + body.strip() + "\n")  # 执行调用：请求体
            text = "\n".join(kept).strip() + "\n" # 调用 strip：执行对应业务步骤
            # 重编号为连续页（证据锚点以重编号后文本为准，保持解析一致）
            counter = [0]
            def _renum(m: re.Match) -> str: # 调用 _renum：执行对应业务步骤
                counter[0] += 1 # 传入 counter[0] + 参数
                return f"===== PAGE {counter[0]} =====" # 返回当前计算或渲染结果
            text = re.sub(r'(?m)^=+[ \t]*PAGE[ \t]+\d+[ \t]*=+$', _renum, text) # 调用 sub：执行对应业务步骤

    out = Path(args.output) # 调用 Path：执行对应业务步骤
    out.parent.mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在
    out.write_text(text, encoding="utf-8") # 调用 write_text：将结果写入文件
    page_count = len(re.findall(r"=+\s*PAGE\s+\d+\s*=+", text)) # 调用 findall：执行对应业务步骤
    print(f"转换完成：{src.name} -> {out}")  # 执行调用：名称
    print(f"  输出字节：{len(text.encode('utf-8'))}") # 调用 encode：执行对应业务步骤
    print(f"  页数标记：{page_count}") # 按业务契约完成当前步骤处理
    print(f"  下一步：python scripts/ingest_doctrine.py --file {out} --title \"真实条令\" --classification <密级>")  # 执行调用：密级、标题
    return 0 # 返回当前计算或渲染结果


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    raise SystemExit(main())  # 抛出异常：SystemExit(main())，中止当前流程并向上层传播
