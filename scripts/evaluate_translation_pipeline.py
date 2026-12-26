"""M39 验收：候选译名人工复核 + 英文条令「先译后抽」真实闭环。

用法：
  python scripts/evaluate_translation_pipeline.py --base http://127.0.0.1:8878 --password <pwd>
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import argparse  # 解析命令行参数
import json  # 序列化请求体
import time  # 等待服务就绪
import urllib.error  # 捕获 HTTP 异常
import urllib.request  # 调用真实服务
import uuid  # 构造 multipart 边界

PASS = 0  # 通过计数
FAIL = 0  # 失败计数


def check(label: str, cond: bool, detail: str = "") -> None:
    """记录单项验收结果并输出证据。"""
    global PASS, FAIL  # 修改全局计数
    if cond:  # 通过
        PASS += 1  # 累计
        print(f"PASS  {label} {detail}")  # 输出通过证据
    else:  # 失败
        FAIL += 1  # 累计
        print(f"FAIL  {label} {detail}")  # 输出失败证据


class Client:
    """最小 HTTP 客户端，复用登录令牌。"""

    def __init__(self, base: str, password: str) -> None:
        """初始化地址与管理员口令。"""
        self.base = base.rstrip("/")  # 规范化地址
        self.token = ""  # 登录令牌
        for _ in range(60):  # 等待服务就绪
            try:  # 探活
                with urllib.request.urlopen(self.base + "/api/v1/health", timeout=2) as r:  # 请求健康
                    if r.status == 200:  # 就绪
                        break  # 跳出等待
            except Exception:  # 尚未就绪
                time.sleep(1)  # 等待 1 秒
        res = self.call("POST", "/api/v1/auth/login", {"username": "admin", "password": password})  # 登录并取令牌
        self.token = res["data"]["access_token"]  # 保存令牌

    def call(self, method: str, path: str, data=None, raw: bytes | None = None,
             content_type: str | None = None, timeout: int = 300) -> dict:
        """执行一次 API 调用，返回解析后的 JSON。"""
        body = raw  # 请求体
        headers = {}  # 请求头
        if self.token:  # 已登录
            headers["Authorization"] = "Bearer " + self.token  # 携带令牌
        if data is not None:  # JSON 请求
            body = json.dumps(data).encode("utf-8")  # 编码
            headers["Content-Type"] = "application/json"  # 类型
        elif raw is not None and content_type:  # 表单请求
            headers["Content-Type"] = content_type  # 类型
        req = urllib.request.Request(self.base + path, data=body, headers=headers, method=method)  # 请求对象
        try:  # 正常响应
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # 执行请求
                return json.loads(resp.read().decode("utf-8"))  # 解析 JSON
        except urllib.error.HTTPError as exc:  # 错误响应
            return json.loads(exc.read().decode("utf-8"))  # 返回错误体


def main() -> None:  # 先译后抽真实验收入口
    """执行全部验收项。"""
    ap = argparse.ArgumentParser()  # 参数解析器
    ap.add_argument("--base", default="http://127.0.0.1:8765")  # 服务地址
    ap.add_argument("--password", default=None)  # 管理员口令（缺省从 .env 读取）
    args = ap.parse_args()  # 解析参数
    password = args.password  # 显式口令优先
    if not password:  # 未传参时自动读取本机 .env
        from pathlib import Path  # 定位项目根 .env
        env_path = Path(__file__).resolve().parent.parent / ".env"  # 配置文件
        for line in env_path.read_text(encoding="utf-8").splitlines():  # 逐行解析
            if line.startswith("DEFAULT_ADMIN_PASSWORD="):  # 命中管理员口令
                password = line.split("=", 1)[1].strip()  # 取值
                break  # 结束查找
    if not password:  # 仍无口令则明确报错
        raise SystemExit("未找到管理员口令：请传入 --password 或在 .env 设置 DEFAULT_ADMIN_PASSWORD")
    c = Client(args.base, password)  # 建立客户端

    candidates = c.call("GET", "/api/v1/standard-terminology/translation-candidates?status=draft&limit=100")["data"]  # 查询候选
    check("候选译名队列已随真实快照自举", candidates["total"] >= 20,
          f"draft={candidates['total']} counts={candidates['counts']}")  # 断言候选存在

    target = next((x for x in candidates["items"] if x["canonical_en"] == "Air Mobility Command"), None)  # 定位高质量候选
    if target:  # 找到目标
        r = c.call("POST", f"/api/v1/standard-terminology/translation-candidates/{target['id']}/decide?decision=approved")  # 批准
        check("批准候选译名回写权威主名", r.get("code") == 0 and r["data"]["candidateZh"] == "空中机动司令部",
              str(r.get("data"))[:120])  # 断言回写
        std = c.call("GET", "/api/v1/standard-terminology/terms?search=Air%20Mobility%20Command")["data"]  # 查询标准术语
        hit = next((x for x in std["items"] if x["canonical_en"] == "Air Mobility Command"), None)  # 定位术语
        check("标准术语中文主名已同步", bool(hit and hit["canonical_zh"] == "空中机动司令部"),
              str(hit and hit["canonical_zh"]))  # 断言同步
    else:  # 草稿队列中不存在——可能已在历史验收中批准，改为核验已批准结果与幂等性
        approved = c.call("GET", "/api/v1/standard-terminology/translation-candidates?status=approved&limit=100")["data"]  # 查已批准
        hit = next((x for x in approved["items"] if x["canonical_en"] == "Air Mobility Command"), None)  # 定位
        check("定位待复核高质量候选", bool(hit and (hit.get("candidate_zh") or hit.get("candidateZh")) == "空中机动司令部"),
              "历史已批准" if hit else "Air Mobility Command 未出现在候选队列")  # 幂等断言
        if hit:  # 已批准时同步核验权威主名
            std = c.call("GET", "/api/v1/standard-terminology/terms?search=Air%20Mobility%20Command")["data"]  # 查标准术语
            term = next((x for x in std["items"] if x["canonical_en"] == "Air Mobility Command"), None)  # 定位术语
            check("标准术语中文主名已同步", bool(term and term["canonical_zh"] == "空中机动司令部"),
                  str(term and term["canonical_zh"]))  # 断言同步

    # 上传一份 3 段英文条令并开启「先译后抽」
    text = (
        "ADRP 1-03 先译后抽验证\n"
        "Chapter 1 Movement and Maneuver\n"
        "The joint force commander uses force projection to conduct decisive operations. "
        "Air Mobility Command provides strategic lift and logistics support for the joint force."
    )  # 英文测试文本
    # 幂等清理：删除历史同名探针文档，释放文件哈希，保证验收脚本可重复执行
    docs = (c.call("GET", "/api/v1/documents?limit=100").get("data") or {}).get("items") or []  # 查询在用文档
    for d in docs:  # 遍历文档
        if d.get("title") == "M39 先译后抽验证":  # 命中历史探针
            c.call("DELETE", f"/api/v1/documents/{d['id']}")  # 软删并释放唯一哈希
    boundary = "----KG" + uuid.uuid4().hex  # 表单边界
    body = (  # multipart 表单
        f'--{boundary}\r\nContent-Disposition: form-data; name="title"\r\n\r\nM39 先译后抽验证\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="classification"\r\n\r\n0\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="auto_confirm_profile"\r\n\r\ntrue\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="auto_pipeline"\r\n\r\ntrue\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="translate_first"\r\n\r\ntrue\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="M39_Translate_First.txt"\r\n'
        f'Content-Type: text/plain\r\n\r\n'
    ).encode("utf-8") + text.encode("utf-8") + f"\r\n--{boundary}--\r\n".encode("utf-8")  # 拼接文本
    res = c.call("POST", "/api/v1/documents", raw=body,
                 content_type=f"multipart/form-data; boundary={boundary}")  # 导入并自动加工
    check("英文条令导入成功", res.get("code") == 0, str(res.get("code")))  # 断言导入
    pl = (res.get("data") or {}).get("pipeline") or {}  # 流水线结果
    steps = pl.get("steps") or {}  # 各步骤统计
    tr = steps.get("translation") or {}  # 翻译步骤
    check("真实 Ollama 译文先行生效", tr.get("channel") == "ollama" and tr.get("preferZh") is True,
          str(tr)[:160])  # 断言真实翻译模型
    check("中文译文参与术语对齐", (steps.get("alignment") or {}).get("preferZh") is True
          and (steps.get("alignment") or {}).get("candidates", 0) > 0,
          str(steps.get("alignment"))[:160])  # 断言中文对齐
    check("中文译文参与要素抽取", (steps.get("extraction") or {}).get("preferZh") is True,
          str(steps.get("extraction"))[:160])  # 断言中文抽取
    check("知识实例与真实关系已形成", (steps.get("instances") or {}).get("promoted", 0) > 0
          and (steps.get("relations") or {}).get("total", 0) > 0,
          f"instances={steps.get('instances')} relations={steps.get('relations')}")  # 断言数据闭环

    # M44：验收结束后清理探针文档（级联标删其实例与规定），保持真实库整洁
    docs = (c.call("GET", "/api/v1/documents?limit=100").get("data") or {}).get("items") or []  # 查询在用文档
    for d in docs:  # 遍历文档
        if d.get("title") == "M39 先译后抽验证":  # 命中本次探针
            c.call("DELETE", f"/api/v1/documents/{d['id']}")  # 软删并级联清理

    print(f"\nSUMMARY: PASS={PASS} FAIL={FAIL}")  # 输出汇总
    if FAIL:  # 存在失败项
        raise SystemExit(1)  # 非零退出


if __name__ == "__main__":  # 脚本入口
    main()  # 执行验收
