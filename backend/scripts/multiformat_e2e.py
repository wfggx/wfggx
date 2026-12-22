"""多格式解析端到端验证：造真实 Word/Excel 文件，走系统 HTTP API 导入→解析→查段落。

用 httpx 处理 multipart/form-data，避免手写边界与转义问题。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import io  # 引入 io：提供本模块所需的基础能力
import json  # 引入 json：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import httpx  # 引入 httpx：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端
PWD = "Admin" + "@" + "12345" # 定义模块级常量 PWD，约束处理边界


def make_docx() -> bytes: # 调用 make_docx：执行对应业务步骤
    from docx import Document  # 引入 docx：提供本模块所需的基础能力

    d = Document() # 调用 Document：执行对应业务步骤
    d.add_heading("ATP 3-21.21 步兵营作战条令（样例）", 0) # 调用 add_heading：执行对应业务步骤
    d.add_paragraph("The infantry battalion conducts offensive operations to achieve the objective.") # 调用 add_paragraph：执行对应业务步骤
    d.add_paragraph("Mission command is the foundation of unified ground operations.") # 调用 add_paragraph：执行对应业务步骤
    d.add_heading("War fighting Functions", level=1) # 调用 add_heading：执行对应业务步骤
    t = d.add_table(rows=3, cols=2) # 调用 add_table：执行对应业务步骤
    t.cell(0, 0).text = "Function" # 调用 cell：执行对应业务步骤
    t.cell(0, 1).text = "Description" # 调用 cell：执行对应业务步骤
    t.cell(1, 0).text = "Movement and Maneuver" # 调用 cell：执行对应业务步骤
    t.cell(1, 1).text = "Maneuver and mobility" # 调用 cell：执行对应业务步骤
    t.cell(2, 0).text = "Fires" # 调用 cell：执行对应业务步骤
    t.cell(2, 1).text = "Combat power destruction" # 调用 cell：执行对应业务步骤
    buf = io.BytesIO() # 调用 BytesIO：执行对应业务步骤
    d.save(buf) # 调用 save：执行对应业务步骤
    return buf.getvalue() # 调用 getvalue：执行对应业务步骤


def make_xlsx() -> bytes: # 调用 make_xlsx：执行对应业务步骤
    from openpyxl import Workbook  # 引入 openpyxl：提供本模块所需的基础能力

    wb = Workbook() # 调用 Workbook：执行对应业务步骤
    ws = wb.active # 设定 ws：保存当前步骤处理结果
    ws.title = "术语表"  # 设定 标题：标题
    ws.append(["Term", "Definition", "Page"]) # 调用 append：追加条目到集合
    ws.append(["Objective", "The aim of operations", 3]) # 调用 append：追加条目到集合
    ws.append(["Combat Power", "Lethal and nonlethal means", 10]) # 调用 append：追加条目到集合
    ws.append(["Rules of Engagement", "Directives for force use", 14]) # 调用 append：追加条目到集合
    ws2 = wb.create_sheet("任务清单") # 调用 create_sheet：执行对应业务步骤
    ws2.append(["Task", "Level", "Description"]) # 调用 append：追加条目到集合
    ws2.append(["ART 1.1.1", "1", "Conduct movement"]) # 调用 append：追加条目到集合
    ws2.append(["ART 1.6.2", "2", "Conduct decisive action"])  # 执行调用：动作要素
    buf = io.BytesIO() # 调用 BytesIO：执行对应业务步骤
    wb.save(buf) # 调用 save：执行对应业务步骤
    return buf.getvalue() # 调用 getvalue：执行对应业务步骤


def run(): # 调用 run：执行对应业务步骤
    with httpx.Client(base_url=BASE, timeout=300) as c:  # 上下文管理：自动获取并释放资源
        login = c.post("/auth/login", json={"username": "admin", "password": PWD}).json() # 调用 json：执行对应业务步骤
        tk = login["data"]["access_token"] # 设定 tk：保存当前步骤处理结果
        h = {"Authorization": "Bearer " + tk} # 设定 h：保存当前步骤处理结果
        results = [] # 设定 results：保存当前步骤处理结果
        cases = [ # 设定 cases：保存当前步骤处理结果
            ("Word", "步兵营作战条令样例.docx", make_docx(), "e2e-docx-4"), # 调用 make_docx：执行对应业务步骤
            ("Excel", "条令术语任务样例.xlsx", make_xlsx(), "e2e-xlsx-4"), # 调用 make_xlsx：执行对应业务步骤
        ]
        for label, fname, content, key in cases:  # 遍历处理：中文字段标签映射，逐项执行下方逻辑
            imp = c.post( # 调用 post：执行对应业务步骤
                "/documents", # 按业务契约完成当前步骤处理
                files={"file": (fname, content, "application/octet-stream")}, # 设定 files：保存当前步骤处理结果
                data={"classification": "0", "title": f"[多格式验证] {label}样例"},  # 设定 data：密级、标题、中文字段标签映射
                headers={**h, "Idempotency-Key": key},  # 设定 请求头：请求头
            ).json()["data"] # 调用 json：执行对应业务步骤
            did, vid = imp["documentId"], imp["versionId"]  # 设定 did, vid：文档标识、版本标识
            print(f"{label} IMPORT doc={did} ver={vid} pageCount={imp.get('pageCount')}")  # 设定 中文字段标签映射：中文字段标签映射

            parsed = c.post( # 调用 post：执行对应业务步骤
                f"/documents/{did}/structure/parse", # 按业务契约完成当前步骤处理
                data={"version_id": str(vid)},  # 设定 data：版本归属
                headers={**h, "Idempotency-Key": key + "-parse"},  # 设定 请求头：请求头
            ).json()["data"] # 调用 json：执行对应业务步骤
            print(f"{label} PARSE paras={parsed['paragraphCount']} pages={parsed['pagesCovered']} "  # 设定 中文字段标签映射：中文字段标签映射
                  f"warnings={parsed.get('warnings')}") # 调用 get：按键读取字段值

            paras = c.get(f"/documents/{did}/paragraphs", params={"limit": 100}, headers=h).json()["data"]  # 设定 paras：请求头、请求参数、分页上限
            items = paras.get("items", [])  # 接收数据条目入参，供本步骤按该维度处理
            sample = [p.get("text", "")[:60] for p in items[:5]]  # 设定 sample：数据条目
            print(f"{label} PARAGRAPHS total={len(items)} sample={sample}")  # 设定 总条数、中文字段标签映射：数据条目

            doc = c.get(f"/documents/{did}", headers=h).json()["data"]  # 设定 doc：请求头
            print(f"{label} DOC fmt(显示)={doc.get('fmt')}")  # 设定 中文字段标签映射：中文字段标签映射

            results.append({ # 调用 append：追加条目到集合
                "format": label, "docId": did, "versionId": vid,  # 处理版本标识、中文字段标签映射
                "pages": parsed["pagesCovered"], "paragraphs": parsed["paragraphCount"], # 映射 pages → parsed["pagesCovered"], "paragraphs": parsed["paragraphCount"]，用于筛选与中文展示
                "warnings": parsed.get("warnings", []), "sample": sample, # 映射 warnings → parsed.get("warnings", []), "sample": sample，用于筛选与中文展示
                "displayFmt": doc.get("fmt"), # 映射 displayFmt → doc.get("fmt")，用于筛选与中文展示
            })
        out = Path("data/multiformat_e2e_result.json") # 调用 Path：执行对应业务步骤
        out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8") # 调用 dumps：将对象序列化为 JSON
        print("RESULT ->", out) # 按业务契约完成当前步骤处理


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    run()  # 执行调用：run()
