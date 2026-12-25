"""新文档导入即全链路生效验收脚本（M37）。

面向任意已启动的真实服务（本机开发服务或交付包单端口服务），上传一份新的
条令文本，验证系统自动完成：画像确认、解析分段、术语对齐、基于领域本体抽取、
知识实例形成、真实关系构建，并验证 52 视图、语义网与智能问答同步反馈。
验收结束后自动删除测试文档，保持真实库整洁。

用法：python scripts/evaluate_new_doc_pipeline.py [--base http://127.0.0.1:8765]
"""
from __future__ import annotations  # 延迟注解求值

import argparse  # 解析命令行参数
import json  # 解析接口响应
import sys  # 控制进程退出码
import urllib.error  # 处理 HTTP 错误
import urllib.parse  # 构造查询参数
import urllib.request  # 发起 HTTP 请求
import uuid  # 构造 multipart 边界
from pathlib import Path  # 定位 .env 与本地条令文本

ROOT = Path(__file__).resolve().parent.parent  # 项目根目录


def _env_password() -> str:  # 读取本地管理员口令
    """优先从 .env 读取，支持客户自定义口令。"""
    env = ROOT / ".env"  # 环境文件路径
    if not env.exists():  # 无环境文件时尝试从 init_db 默认口令获取
        return "Admin@12345"  # 本机开发默认管理员口令
    for raw in env.read_text(encoding="utf-8").splitlines():  # 逐行扫描
        if raw.startswith("DEFAULT_ADMIN_PASSWORD="):  # 命中口令项
            return raw.split("=", 1)[1].strip()  # 返回配置值
    return "Admin@12345"  # 未设置时回落开发默认口令


class Client:  # 最小 HTTP 客户端，零第三方依赖
    """封装认证、JSON 与 multipart 上传，便于对交付包直接验收。"""

    def __init__(self, base: str, token: str) -> None:  # 保存服务地址与令牌
        self.base = base.rstrip("/")  # 规范化服务地址
        self.token = token  # 保存访问令牌

    def call(self, method: str, path: str, body=None, *, form: bool = False,
             key: str | None = None, raw: bool = False):  # 发起一次 API 调用
        """统一发送带鉴权的请求并返回解析后的信封。"""
        headers = {"Authorization": f"Bearer {self.token}"}  # 携带访问令牌
        data = None  # 请求体默认值
        if body is not None:  # 存在请求体
            if raw:  # 已编码的 multipart 数据
                data = body  # 直接使用原始字节
                headers["Content-Type"] = f"multipart/form-data; boundary={key}"  # 设置边界
            elif form:  # 表单编码
                data = urllib.parse.urlencode(body).encode("utf-8")  # 编码表单
                headers["Content-Type"] = "application/x-www-form-urlencoded"  # 设置表单类型
            else:  # JSON 编码
                data = json.dumps(body, ensure_ascii=False).encode("utf-8")  # 编码 JSON
                headers["Content-Type"] = "application/json"  # 设置 JSON 类型
        if key and not raw:  # 幂等键
            headers["Idempotency-Key"] = key  # 写入幂等键
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)  # 构造请求
        with urllib.request.urlopen(req, timeout=600) as resp:  # 等待全链路完成
            return json.loads(resp.read().decode("utf-8"))  # 解析统一信封


def _multipart(fields: dict[str, str], filename: str, content: str, boundary: str) -> bytes:
    """构造标准 multipart/form-data 上传体。"""
    chunks: list[bytes] = []  # 分片列表
    for k, v in fields.items():  # 遍历普通字段
        chunks.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())  # 写入字段
    chunks.append(  # 写入文件字段头
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        f"Content-Type: text/plain; charset=utf-8\r\n\r\n".encode()  # 文件头结束
    )  # 文件头完成
    chunks.append(content.encode("utf-8"))  # 写入真实文本字节
    chunks.append(f"\r\n--{boundary}--\r\n".encode())  # 写入结束边界
    return b"".join(chunks)  # 合并为完整请求体


def _probe_text() -> str:  # 构造带真实条令术语的验证文本
    """从真实条令摘录构造探针文本；无本地原文时使用标准术语组合。"""
    src = ROOT / "backend" / "data" / "ADRP_1-03_Ch1.txt"  # 本机真实条令样例
    excerpt = src.read_text(encoding="utf-8", errors="replace")[:12000] if src.exists() else ""  # 截取首章
    header = (  # 明确的文号与身份元数据，验证画像自动抽取
        "JP 3-0 PIPELINE-PROBE\n"
        "Headquarters, Department of Defense\n"
        "02 October 2015\n"
        "Joint Operations · movement and maneuver · force projection · logistics\n\n"
    )  # 画像头
    return header + (excerpt or " movement and maneuver, force projection, sustainment, fires, command and control. ")  # 返回探针全文


def main() -> int:  # 执行端到端验收
    ap = argparse.ArgumentParser(description="新文档导入即全链路生效验收")  # 参数解析器
    ap.add_argument("--base", default="http://127.0.0.1:8765", help="服务地址")  # 服务地址
    ap.add_argument("--user", default="admin", help="登录账号")  # 登录账号
    ap.add_argument("--password", default=None, help="登录口令，默认读取 .env")  # 登录口令
    ap.add_argument("--cleanup", action="store_true", default=True, help="验收后删除测试文档")  # 清理开关
    args = ap.parse_args()  # 解析参数

    base = args.base.rstrip("/")  # 规范化地址
    pwd = args.password or _env_password()  # 确定口令
    with urllib.request.urlopen(  # 登录获取令牌
        urllib.request.Request(base + "/api/v1/auth/login",  # 登录端点
                               data=json.dumps({"username": args.user, "password": pwd}).encode("utf-8"),  # 凭据
                               headers={"Content-Type": "application/json"}, method="POST"),  # 请求构造
        timeout=30,  # 超时
    ) as r:  # 读取响应
        token = json.loads(r.read().decode("utf-8"))["data"]["access_token"]  # 取访问令牌
    c = Client(base, token)  # 构造客户端

    before_views = c.call("GET", "/api/v1/views")["data"]  # 导入前视图覆盖
    before_instances = sum(int(v.get("instanceCount") or 0) for v in before_views)  # 导入前实例总数
    before_rels = sum(int(v.get("relationCount") or 0) for v in before_views)  # 导入前关系总数
    before_graph = c.call("GET", "/api/v1/graph?maxNodes=10000")["data"]  # 导入前语义网全量规模
    before_nodes = len(before_graph.get("nodes") or [])  # 语义网节点数

    boundary = "----KGPipeline" + uuid.uuid4().hex  # 上传边界
    body = _multipart(  # 构造上传体
        {"title": "JP 3-0 自动化链路验收", "classification": "0",  # 标题与密级
         "auto_confirm_profile": "true", "auto_pipeline": "true"},  # 开启画像确认与全链路
        "JP_3-0_PIPELINE_PROBE.txt", _probe_text(), boundary,  # 文件与探针文本
    )  # 上传体完成
    imported = c.call("POST", "/api/v1/documents", body, key=boundary, raw=True)["data"]  # 一键导入
    doc_id = imported["documentId"]  # 新文档编号
    pl = imported.get("pipeline") or {}  # 自动加工结果
    steps = pl.get("steps") or {}  # 各步骤统计
    checks: list[tuple[str, bool, str]] = []  # 验收明细

    def check(name: str, ok: bool, detail: str) -> None:  # 记录验收结论
        checks.append((name, bool(ok), detail))  # 追加结果

    check("画像自动确认", (imported.get("profile") or {}).get("profileStatus") == "confirmed",
          str((imported.get("profile") or {}).get("docNo")))  # 画像状态
    check("流水线就绪", pl.get("status") == "ready", str(pl.get("feedback")))  # 流水线状态
    check("真实分段", int(steps.get("parse", {}).get("paragraphCount") or 0) > 0,
          f"段落 {steps.get('parse', {}).get('paragraphCount')}")  # 解析段落
    check("术语对齐", int(steps.get("alignment", {}).get("candidates") or 0) > 0,
          f"候选 {steps.get('alignment', {}).get('candidates')}")  # 术语对齐
    check("领域本体要素抽取", int(steps.get("extraction", {}).get("conforms") or 0) > 0,
          f"合规 {steps.get('extraction', {}).get('conforms')}")  # 抽取合规候选
    check("知识实例形成", int(steps.get("instances", {}).get("promoted") or 0) > 0,
          f"新增实例 {steps.get('instances', {}).get('promoted')}")  # 实例提升
    check("真实关系构建", int(steps.get("relations", {}).get("total") or 0) > 0,
          f"关系 {steps.get('relations', {}).get('total')}")  # 关系总数

    after_views = c.call("GET", "/api/v1/views")["data"]  # 导入后视图覆盖
    after_instances = sum(int(v.get("instanceCount") or 0) for v in after_views)  # 导入后实例总数
    after_rels = sum(int(v.get("relationCount") or 0) for v in after_views)  # 导入后关系总数
    check("52 视图实时反馈", len(after_views) == 52 and after_instances > before_instances,
          f"视图 {len(after_views)} / 实例 {before_instances}→{after_instances} / 关系 {before_rels}→{after_rels}")  # 视图覆盖

    proj = c.call("GET", "/api/v1/views/OV-5b/projection")["data"]  # 视图真实投影
    check("OV-5b 真实投影", proj.get("dataSource") == "real" and int(proj.get("relationCount") or 0) > 0,
          f"关系 {proj.get('relationCount')}")  # 真实关系

    after_graph = c.call("GET", "/api/v1/graph?maxNodes=10000")["data"]  # 导入后语义网全量
    after_nodes = len(after_graph.get("nodes") or [])  # 语义网全量节点数
    # 默认限流视图也应按文档均衡抽到新导入文档的实例
    doc_graph = c.call("GET", f"/api/v1/graph?documentId={doc_id}&maxNodes=400")["data"]  # 新文档独立语义网
    doc_inst = sum(1 for n in (doc_graph.get("nodes") or []) if n.get("kind") == "instance")  # 新文档实例节点数
    check("语义网实时反馈", after_nodes > before_nodes and doc_inst > 0,
          f"全量节点 {before_nodes}→{after_nodes} / 新文档实例 {doc_inst}")  # 语义网规模与单文档可见性

    doc_no = str((imported.get("profile") or {}).get("docNo") or "JP 3-0")  # 画像识别的真实文号
    answer = c.call("POST", "/api/v1/chat/ask", {"message": f"{doc_no} 有多少知识实例和关系？"})["data"]  # 新文档问答
    text_ans = answer.get("content") or ""  # 答案文本
    check("智能问答精准回答新文档", (doc_no in text_ans) and ("未找到" not in text_ans) and ("实例" in text_ans),
          text_ans[:140].replace("\n", " "))  # 问答反馈

    if args.cleanup:  # 清理探针文档
        try:  # 删除失败不掩盖验收结论
            c.call("DELETE", f"/api/v1/documents/{doc_id}")  # 级联清理探针数据
        except urllib.error.URLError:  # 网络异常忽略
            pass  # 交由用户手动处理

    passed = sum(1 for _, ok, _ in checks if ok)  # 统计通过数
    for name, ok, detail in checks:  # 打印明细
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")  # 输出结论
    print(f"结果: {passed}/{len(checks)} PASS  测试文档 #{doc_id}")  # 汇总
    return 0 if passed == len(checks) else 1  # 返回退出码


if __name__ == "__main__":  # 仅作为脚本执行时进入主流程
    sys.exit(main())  # 返回验收结果
