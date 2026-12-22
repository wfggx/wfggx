"""走系统 HTTP API 导入并解析 ATP 3-21.21 条令 TXT（真实数据，不直接写库）。"""
import json  # 引入 json：提供本模块所需的基础能力
import urllib.request  # 引入 urllib.request：HTTP 请求封装
import urllib.error  # 引入 urllib.error：提供本模块所需的基础能力
import uuid  # 引入 uuid：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端
USER = "admin" # 定义模块级常量 USER，约束处理边界
PWD = "Admin@12345" # 定义模块级常量 PWD，约束处理边界
TXT = Path("data/ATP_3-21-21_SBCT_步兵营_真实条令.txt") # 定义模块级常量 TXT，约束处理边界
TITLE = "ATP 3-21.21 斯特赖克旅战斗队步兵营（SBCT Infantry Battalion）" # 定义模块级常量 TITLE，约束处理边界


def unwrap(j): # 调用 unwrap：执行对应业务步骤
    """系统统一 ok() 包装：{code,data,message}。"""
    if isinstance(j, dict) and "code" in j and "data" in j:  # 条件判定：编码，命中后进入对应处理分支
        return j["data"] # 返回当前计算或渲染结果
    return j # 返回当前计算或渲染结果


def req(method, path, body=None, token=None):  # 定义 req：令牌、请求体
    data = json.dumps(body).encode() if body is not None else None  # 设定 data：请求体
    h = {"Content-Type": "application/json"} # 设定 h：保存当前步骤处理结果
    if token:  # 条件判定：令牌，命中后进入对应处理分支
        h["Authorization"] = f"Bearer {token}" # 传入或设定 对应字段：令牌
    r = urllib.request.Request(BASE + path, data=data, headers=h, method=method)  # 设定 r：请求头、HTTP 请求封装
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(r, timeout=240) as resp:  # 上下文管理：HTTP 请求封装
            return resp.status, unwrap(json.loads(resp.read().decode()))  # 返回状态，作为本步骤输出
    except urllib.error.HTTPError as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return e.code, e.read().decode()[:800]  # 返回编码，作为本步骤输出


def multipart(path, fields, file_path, token):  # 定义 multipart：令牌
    boundary = "----WB" + uuid.uuid4().hex # 调用 uuid4：执行对应业务步骤
    parts = [] # 设定 parts：保存当前步骤处理结果
    for k, v in fields.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        parts.append( # 调用 append：追加条目到集合
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()  # 设定 名称：名称
        )
    raw = file_path.read_bytes() # 调用 read_bytes：执行对应业务步骤
    parts.append( # 调用 append：追加条目到集合
        (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "  # 设定 名称：名称
         f"filename=\"{file_path.name}\"\r\nContent-Type: text/plain\r\n\r\n").encode()  # 设定 f"filename：名称
        + raw + b"\r\n" # 按业务契约完成当前步骤处理
    )
    parts.append(f"--{boundary}--\r\n".encode()) # 调用 encode：执行对应业务步骤
    body = b"".join(parts)  # 设定 请求体：请求体
    r = urllib.request.Request(  # 设定 r：HTTP 请求封装
        BASE + path, data=body, method="POST", # 传入或设定 对应字段：请求体
        headers={"Authorization": f"Bearer {token}",  # 设定 请求头：令牌
                 "Content-Type": f"multipart/form-data; boundary={boundary}"}, # 映射 Content-Type → f"multipart/form-data; boundary={boundary}"}，用于筛选与中文展示
    )
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(r, timeout=300) as resp:  # 上下文管理：HTTP 请求封装
            return resp.status, unwrap(json.loads(resp.read().decode()))  # 返回状态，作为本步骤输出
    except urllib.error.HTTPError as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return e.code, e.read().decode()[:800]  # 返回编码，作为本步骤输出


def main(): # 调用 main：执行对应业务步骤
    code, res = req("POST", "/auth/login", {"username": USER, "password": PWD})  # 设定 编码：编码
    print("LOGIN", code, list(res.keys()) if isinstance(res, dict) else res)  # 执行调用：编码
    if code != 200:  # 条件判定：编码，命中后进入对应处理分支
        raise SystemExit(1)  # 抛出异常：SystemExit(1)，中止当前流程并向上层传播
    token = res.get("access_token") or res.get("accessToken")  # 设定 令牌：令牌
    if not token:  # 条件判定：令牌，命中后进入对应处理分支
        raise SystemExit("no token in " + str(res))  # 抛出异常：令牌，中止当前流程并向上层传播

    code, res = multipart("/documents", {"title": TITLE, "classification": "0"}, TXT, token)  # 设定 编码：密级、令牌、标题
    print("IMPORT", code, json.dumps(res, ensure_ascii=False)[:500])  # 设定 编码：编码
    if code not in (200, 201):  # 条件判定：编码，命中后进入对应处理分支
        raise SystemExit(1)  # 抛出异常：SystemExit(1)，中止当前流程并向上层传播
    doc_id = res.get("documentId") or res.get("document_id")  # 设定 doc_id：文档归属、文档标识
    ver_id = res.get("versionId") or res.get("version_id")  # 设定 ver_id：版本归属、版本标识
    print("DOC_ID", doc_id, "VER_ID", ver_id, "idempotent", res.get("idempotent")) # 调用 get：按键读取字段值

    if not ver_id:  # 条件判定：not ver_id:，命中后进入对应处理分支
        code, d = req("GET", f"/documents/{doc_id}", token=token)  # 设定 编码：令牌
        print("DOC DETAIL", code, json.dumps(d, ensure_ascii=False)[:400])  # 设定 编码：编码
        ver_id = d.get("versionId") or d.get("version_id")  # 设定 ver_id：版本归属、版本标识

    # version_id 是 form 字段，幂等键走 header
    boundary = "----WB" + uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"version_id\"\r\n\r\n"  # 设定 请求体：版本归属、名称
            f"{ver_id}\r\n--{boundary}--\r\n").encode() # 调用 encode：执行对应业务步骤
    pr = urllib.request.Request(  # 设定 pr：HTTP 请求封装
        BASE + f"/documents/{doc_id}/structure/parse", data=body, method="POST", # 传入或设定 对应字段：请求体
        headers={"Authorization": f"Bearer {token}",  # 设定 请求头：令牌
                 "Content-Type": f"multipart/form-data; boundary={boundary}", # 映射 Content-Type → f"multipart/form-data; boundary={boundary}，用于筛选与中文展示
                 "Idempotency-Key": "atp-32121-parse-v1"},  # 处理ATP 条令
    )
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(pr, timeout=300) as resp:  # 上下文管理：HTTP 请求封装
            parse_code, res = resp.status, unwrap(json.loads(resp.read().decode()))  # 设定 parse_code, res：状态
    except urllib.error.HTTPError as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        parse_code, res = e.code, e.read().decode()[:800]  # 设定 parse_code, res：编码
    code = parse_code  # 设定 编码：编码
    print("PARSE", code, json.dumps(res, ensure_ascii=False)[:600])  # 设定 编码：编码
    if code != 200:  # 条件判定：编码，命中后进入对应处理分支
        raise SystemExit(1)  # 抛出异常：SystemExit(1)，中止当前流程并向上层传播

    code, res = req("GET", f"/documents/{doc_id}/paragraphs?limit=3", token=token)  # 设定 编码：令牌、分页上限
    print("PARAGRAPHS", code, json.dumps(res, ensure_ascii=False)[:600])  # 设定 编码：编码
    with open("data/atp_import_result.json", "w", encoding="utf-8") as f:  # 上下文管理：自动获取并释放资源
        json.dump({"docId": doc_id, "verId": ver_id, "parse": res}, f, ensure_ascii=False, indent=2) # 调用 dump：执行对应业务步骤


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()
