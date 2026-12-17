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
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PAGE_MARK = "===== PAGE {n} =====\n"
_WORD_GAP = "\ue000"  # 私用区字符：临时标记「原始 2+ 空格 = 真实词边界」


def _restore_spaced_letters(line: str) -> str:
    """修复 PDF 字体编码造成的字母间距：D I S T R I B U T I O N → DISTRIBUTION。

    连续 3 个以上「单字母 + 单空格」几乎必为字体编码间距（正常英文不出现）。
    词边界已由 _WORD_GAP 占位，不会被跨词合并。
    """
    return re.sub(
        r"\b(?:[A-Za-z] ){2,}[A-Za-z]\b",
        lambda m: m.group(0).replace(" ", ""),
        line,
    )


def clean(text: str) -> str:
    """清洗文本：修复 PDF 字母间距、统一换行、去控制字符、压缩空白，保留段落空行。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "").replace(_WORD_GAP, "")
    lines: list[str] = []
    for raw in text.split("\n"):
        # 原始 2+ 空格先标记为词边界，再压缩单空格（字母间距），修复后还原
        ln = re.sub(r"[\t ]{2,}", _WORD_GAP, raw)
        ln = re.sub(r"[ ]+", " ", ln)
        ln = _restore_spaced_letters(ln)
        ln = ln.replace(_WORD_GAP, " ").strip()
        lines.append(ln)
    # 压缩连续空行为单个
    out: list[str] = []
    blank = False
    for ln in lines:
        if ln == "":
            if not blank:
                out.append("")
            blank = True
        else:
            out.append(ln)
            blank = False
    return "\n".join(out).strip()


def from_pdf(path: Path) -> str:
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    pages: list[str] = []
    for i, page in enumerate(reader.pages, 1):
        raw = page.extract_text() or ""
        pages.append(clean(raw))
    return assemble(pages)


def from_docx(path: Path, paras_per_page: int) -> str:
    from docx import Document
    from docx.enum.text import WD_BREAK
    doc = Document(str(path))
    pages: list[str] = []
    current: list[str] = []

    def flush() -> None:
        nonlocal current
        txt = clean("\n".join(current))
        if txt:
            pages.append(txt)
        current = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        # 检测显式分页符
        has_break = any(
            run._element.xml.find("w:br") != -1 and "type=\"page\"" in run._element.xml
            for run in para.runs
        )
        if has_break:
            current.append(text)
            flush()
        else:
            current.append(text)
            if paras_per_page > 0 and len(current) >= paras_per_page:
                flush()
    flush()
    if not pages:
        # 兜底：整篇作为一页
        pages = [clean("\n".join(p.text for p in doc.paragraphs if p.text.strip()))]
    return assemble(pages)


def _parse_pages(spec: str) -> set[int] | None:
    """解析页范围：'17-70' 或 '17,20,25'；非法返回 None（不过滤）。"""
    spec = spec.strip()
    if not spec:
        return None
    out: set[int] = set()
    try:
        for part in spec.split(","):
            part = part.strip()
            if "-" in part:
                a, b = part.split("-", 1)
                out.update(range(int(a), int(b) + 1))
            else:
                out.add(int(part))
    except ValueError:
        return None
    return out or None


def from_txt(path: Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    # 若已有页标记，仅规范化；否则包成单页
    if re.search(r"=+\s*PAGE\s+\d+\s*=+", raw, re.IGNORECASE):
        return clean(raw) + "\n"
    return assemble([clean(raw)])


def assemble(pages: list[str]) -> str:
    parts: list[str] = []
    for i, body in enumerate(pages, 1):
        body = body.strip()
        if not body:
            continue
        parts.append(PAGE_MARK.format(n=i))
        parts.append(body)
        parts.append("")  # 页间空行
    return "\n".join(parts).strip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="真实条令 → 可灌数 TXT")
    ap.add_argument("--input", required=True, help="输入文件路径（pdf/docx/txt）")
    ap.add_argument("--output", required=True, help="输出 TXT 路径")
    ap.add_argument("--paras-per-page", type=int, default=0,
                    help="DOCX 无显式分页时每页段落数近似值；0 表示整篇一页")
    ap.add_argument("--pages", default=None,
                    help="页码范围，如 17-70 或 17,20,25；仅保留范围内的页（页码为 PDF 物理页）")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.exists():
        print(f"错误：文件不存在 {src}", file=sys.stderr)
        return 1
    ext = src.suffix.lower()
    try:
        if ext == ".pdf":
            text = from_pdf(src)
        elif ext == ".docx":
            text = from_docx(src, args.paras_per_page)
        elif ext == ".txt":
            text = from_txt(src)
        else:
            print(f"错误：不支持的格式 {ext}（仅 pdf/docx/txt）", file=sys.stderr)
            return 1
    except Exception as e:
        print(f"转换失败：{e}", file=sys.stderr)
        return 1

    # 页范围筛选（在 assemble 之后按页标记过滤，保持真实物理页码）
    if args.pages:
        wanted = _parse_pages(args.pages)
        if wanted is not None:
            chunks = re.split(r'(?m)^(=+[ \t]*PAGE[ \t]+(\d+)[ \t]*=+)[ \t]*$', text)
            # chunks: [pre, mark, num, body, mark, num, body, ...]
            kept: list[str] = []
            for i in range(1, len(chunks), 3):
                mark, num, body = chunks[i], int(chunks[i + 1]), chunks[i + 2]
                if num in wanted:
                    kept.append(mark + "\n" + body.strip() + "\n")
            text = "\n".join(kept).strip() + "\n"
            # 重编号为连续页（证据锚点以重编号后文本为准，保持解析一致）
            counter = [0]
            def _renum(m: re.Match) -> str:
                counter[0] += 1
                return f"===== PAGE {counter[0]} ====="
            text = re.sub(r'(?m)^=+[ \t]*PAGE[ \t]+\d+[ \t]*=+$', _renum, text)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    page_count = len(re.findall(r"=+\s*PAGE\s+\d+\s*=+", text))
    print(f"转换完成：{src.name} -> {out}")
    print(f"  输出字节：{len(text.encode('utf-8'))}")
    print(f"  页数标记：{page_count}")
    print(f"  下一步：python scripts/ingest_doctrine.py --file {out} --title \"真实条令\" --classification <密级>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
