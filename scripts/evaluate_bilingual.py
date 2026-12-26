"""M43 中英双语真实验收：入口口径、关系/数据组字典、语义网节点与边双语覆盖率。"""
from __future__ import annotations  # 延迟注解求值

import json  # 解析接口响应
import re  # 统计汉字与英文
import sys  # 调整模块导入路径
from pathlib import Path  # 定位项目根目录

import urllib.request  # 调用运行中的单端口服务

ROOT = Path(__file__).resolve().parent.parent  # 项目根目录
sys.path.insert(0, str(ROOT / "backend"))  # 加载后端模块
sys.path.insert(0, str(ROOT / "scripts"))  # 加载环境解析器

from prepare_env import parse_env  # 读取本机管理员口令

PASSED = 0  # 通过计数
TOTAL = 0  # 用例总数
BASE = "http://127.0.0.1:8765"  # 单端口服务地址


def check(name: str, cond: bool, detail: str = "") -> None:  # 单条断言
    """记录一条双语验收结果并输出量化明细。"""
    global PASSED, TOTAL  # 更新全局计数
    TOTAL += 1  # 累加总数
    PASSED += 1 if cond else 0  # 累加通过数
    print(f"{'PASS' if cond else 'FAIL'} | {name} | {detail}")  # 输出判定


def has_cjk(value: object) -> bool:  # 判定是否含真实汉字
    """字符串中任一汉字即视为中文可见。"""
    return bool(re.search(r"[\u3400-\u9fff]", str(value or "")))  # 返回判定


def has_en(value: object) -> bool:  # 判定是否含英文术语
    """字符串中任一长度≥2 的英文单词即视为英文可见。"""
    return bool(re.search(r"[A-Za-z]{2,}", str(value or "")))  # 返回判定


def req(path: str, token: str) -> dict:  # 调用受保护接口
    """以 Bearer 令牌请求并解析 JSON 响应体。"""
    headers = {"Authorization": f"Bearer {token}"}  # 认证请求头
    with urllib.request.urlopen(urllib.request.Request(BASE + path, headers=headers), timeout=90) as resp:  # 发起请求
        return json.loads(resp.read().decode("utf-8"))["data"]  # 返回数据体


def login() -> str:  # 获取访问令牌
    """用 .env 中的管理员口令登录，避免硬编码凭据。"""
    env = parse_env((ROOT / ".env").read_text(encoding="utf-8"))  # 解析环境文件
    body = json.dumps({"username": "admin", "password": env["DEFAULT_ADMIN_PASSWORD"]}).encode("utf-8")  # 登录载荷
    request = urllib.request.Request(  # 构造请求
        BASE + "/api/v1/auth/login", data=body,  # 登录路径与载荷
        headers={"Content-Type": "application/json"}, method="POST")  # JSON 提交
    with urllib.request.urlopen(request, timeout=30) as resp:  # 发起登录
        return json.loads(resp.read().decode("utf-8"))["data"]["access_token"]  # 返回令牌


def main() -> int:  # 验收主入口
    """在真实运行库上核验全链路中英双语可见性。"""
    token = login()  # 获取令牌
    for focus in ("instance", "statement"):  # 两种观察口径分别核验
        g = req(f"/api/v1/graph?maxNodes=1500&focus={focus}", token)  # 拉取语义网
        nodes, edges, dic = g["nodes"], g["edges"], g.get("dictionary", {})  # 节点/边/字典
        zh = sum(1 for n in nodes if has_cjk(n.get("displayLabel")))  # 含中文标签数
        en = sum(1 for n in nodes if has_en(n.get("displayLabel")))  # 含英文标签数
        dg = sum(1 for n in nodes if has_cjk(n.get("dataGroupZh")))  # 中文数据组数
        rz = sum(1 for e in edges if has_cjk(e.get("relationZh")))  # 中文关系数
        re_ = sum(1 for e in edges if has_en(e.get("relationEn")))  # 英文关系数
        check(f"{focus} 节点中文可见率", zh == len(nodes) and zh > 0,  # 结构中文+权威译名
              f"{zh}/{len(nodes)} ({zh / max(1, len(nodes)) * 100:.1f}%)")  # 明细
        check(f"{focus} 节点英文原文保留率", en == len(nodes) and en > 0,  # 英文原文可追溯
              f"{en}/{len(nodes)}")  # 明细
        check(f"{focus} 分区中英对照", dg == len(nodes),  # 数据组 100% 中文
              f"{dg}/{len(nodes)}")  # 明细
        check(f"{focus} 关系中英对照", rz == len(edges) and re_ == len(edges),  # 关系 100% 双语
              f"zh={rz}/{len(edges)} en={re_}/{len(edges)} distinct={len(dic.get('relations', {}))}")  # 明细
        check(f"{focus} 字典完备", len(dic.get("relations", {})) >= 39 and len(dic.get("dataGroups", {})) >= 12,  # 契约覆盖
              f"relations={len(dic.get('relations', {}))} groups={len(dic.get('dataGroups', {}))}")  # 明细
    graph = req("/api/v1/graph?maxNodes=1500&focus=instance", token)  # 取真实可见实例作为子图起点
    first_inst = next((n for n in graph["nodes"] if n["kind"] == "instance"), None)  # 首个可见实例
    key = first_inst["id"] if first_inst else "i:1"  # 起点键兜底
    sub = req(f"/api/v1/graph/subgraph?nodeKey={key}&hops=1", token)  # 子图裁剪双语继承
    check("子图继承双语字段", "dictionary" in sub and all("displayLabel" in n for n in sub["nodes"]),  # 子图字段
          f"key={key} nodes={len(sub['nodes'])} dict={bool(sub.get('dictionary'))}")  # 明细
    node = req(f"/api/v1/graph/node/instance/{key.split(':')[1]}", token)  # 单点邻居双语
    check("节点详情双语", has_cjk(node.get("displayLabel")) and has_cjk(node.get("kindZh")),  # 详情字段
          f"display={node.get('displayLabel')} kindZh={node.get('kindZh')}")  # 明细
    print(f"\n通过 {PASSED}/{TOTAL}")  # 汇总
    return 0 if PASSED == TOTAL else 1  # 退出码


if __name__ == "__main__":  # 脚本入口
    raise SystemExit(main())  # 执行验收
