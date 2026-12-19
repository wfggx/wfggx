"""多格式解析端到端验证：造真实 Word/Excel 文件，走系统 HTTP API 导入→解析→查段落。

用 httpx 处理 multipart/form-data，避免手写边界与转义问题。
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8765/api/v1"
PWD = "Admin" + "@" + "12345"


def make_docx() -> bytes:
    from docx import Document

    d = Document()
    d.add_heading("ATP 3-21.21 步兵营作战条令（样例）", 0)
    d.add_paragraph("The infantry battalion conducts offensive operations to achieve the objective.")
    d.add_paragraph("Mission command is the foundation of unified ground operations.")
    d.add_heading("War fighting Functions", level=1)
    t = d.add_table(rows=3, cols=2)
    t.cell(0, 0).text = "Function"
    t.cell(0, 1).text = "Description"
    t.cell(1, 0).text = "Movement and Maneuver"
    t.cell(1, 1).text = "Maneuver and mobility"
    t.cell(2, 0).text = "Fires"
    t.cell(2, 1).text = "Combat power destruction"
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def make_xlsx() -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "术语表"
    ws.append(["Term", "Definition", "Page"])
    ws.append(["Objective", "The aim of operations", 3])
    ws.append(["Combat Power", "Lethal and nonlethal means", 10])
    ws.append(["Rules of Engagement", "Directives for force use", 14])
    ws2 = wb.create_sheet("任务清单")
    ws2.append(["Task", "Level", "Description"])
    ws2.append(["ART 1.1.1", "1", "Conduct movement"])
    ws2.append(["ART 1.6.2", "2", "Conduct decisive action"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def run():
    with httpx.Client(base_url=BASE, timeout=300) as c:
        login = c.post("/auth/login", json={"username": "admin", "password": PWD}).json()
        tk = login["data"]["access_token"]
        h = {"Authorization": "Bearer " + tk}
        results = []
        cases = [
            ("Word", "步兵营作战条令样例.docx", make_docx(), "e2e-docx-4"),
            ("Excel", "条令术语任务样例.xlsx", make_xlsx(), "e2e-xlsx-4"),
        ]
        for label, fname, content, key in cases:
            imp = c.post(
                "/documents",
                files={"file": (fname, content, "application/octet-stream")},
                data={"classification": "0", "title": f"[多格式验证] {label}样例"},
                headers={**h, "Idempotency-Key": key},
            ).json()["data"]
            did, vid = imp["documentId"], imp["versionId"]
            print(f"{label} IMPORT doc={did} ver={vid} pageCount={imp.get('pageCount')}")

            parsed = c.post(
                f"/documents/{did}/structure/parse",
                data={"version_id": str(vid)},
                headers={**h, "Idempotency-Key": key + "-parse"},
            ).json()["data"]
            print(f"{label} PARSE paras={parsed['paragraphCount']} pages={parsed['pagesCovered']} "
                  f"warnings={parsed.get('warnings')}")

            paras = c.get(f"/documents/{did}/paragraphs", params={"limit": 100}, headers=h).json()["data"]
            items = paras.get("items", [])
            sample = [p.get("text", "")[:60] for p in items[:5]]
            print(f"{label} PARAGRAPHS total={len(items)} sample={sample}")

            doc = c.get(f"/documents/{did}", headers=h).json()["data"]
            print(f"{label} DOC fmt(显示)={doc.get('fmt')}")

            results.append({
                "format": label, "docId": did, "versionId": vid,
                "pages": parsed["pagesCovered"], "paragraphs": parsed["paragraphCount"],
                "warnings": parsed.get("warnings", []), "sample": sample,
                "displayFmt": doc.get("fmt"),
            })
        out = Path("data/multiformat_e2e_result.json")
        out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print("RESULT ->", out)


if __name__ == "__main__":
    run()
