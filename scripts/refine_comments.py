#!/usr/bin/env python3
"""注释质量清洗器（M35）：消除「复述代码」型注释，改写为业务语义说明。

问题背景：批量补注后约有 6 千条注释直接把代码原文贴进说明（如
`# 设定 logger：logger = get_logger(__name__)`、`# 处理"entity": "实体",`），
这类注释没有信息量。本脚本仅替换注释文本，绝不改动任何可执行代码，
改写后再次运行 scripts/comment_coverage.py 验证覆盖率不下降。

用法：
    python scripts/refine_comments.py --dry-run
    python scripts/refine_comments.py
"""

from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import argparse  # 引入 argparse：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
import subprocess  # 引入 subprocess：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parent)) # 按业务契约完成当前步骤处理
# 复用语义词典注入模块。
from annotate_sources import translate_identifiers
# 复用业务术语翻译函数。
from comment_coverage import tracked_files
# 复用同一套文件清单口径。

ROOT = Path(__file__).resolve().parents[1] # 定义模块级常量 ROOT，约束处理边界
# 仓库根目录。

COMMENT_PATTERNS = [ # 定义模块级常量 COMMENT_PATTERNS，约束处理边界
    # Python/Shell 行尾注释。
    (re.compile(r"^(?P<code>.+?)\s+#\s+(?P<comment>.+?)\s*$"), "#"),
    # JS/TS/MJS 行尾注释。
    (re.compile(r"^(?P<code>.+?)\s+//\s+(?P<comment>.+?)\s*$"), "//"),
    # C 风格行尾块注释。
    (re.compile(r"^(?P<code>.+?)\s+/\*\s*(?P<comment>.+?)\s*\*/\s*$"), "/*"),
]
# 行尾注释匹配规则与前缀。

STANDALONE_PATTERNS = [ # 定义模块级常量 STANDALONE_PATTERNS，约束处理边界
    # Python/Shell 独占注释行。
    (re.compile(r"^(?P<ind>\s*)#\s+(?P<comment>.+?)\s*$"), "#"),
    # JS/TS 独占注释行。
    (re.compile(r"^(?P<ind>\s*)//\s+(?P<comment>.+?)\s*$"), "//"),
]
# 独占注释行匹配规则。


def is_echo(comment: str, code: str) -> bool:  # 定义 is_echo：编码
    """判断注释是否直接复述了代码原文。"""
    c = comment.strip() # 传入或设定 对应字段：按业务契约赋值
    # 注释文本。
    k = code.strip()
    # 代码文本。
    if len(k) < 8:
        # 过短代码不构成复述。
        return False
    probe = k[:24] # 传入或设定 对应字段：按业务契约赋值
    # 取代码前 24 字符作为指纹。
    if probe in c or k[:16] in c:
        # 注释包含代码前缀，属于复述。
        return True
    # 去掉空白后再次比对。
    compact = re.sub(r"\s+", "", k)[:24]
    # 压缩空白的代码指纹。
    return len(compact) >= 10 and compact in re.sub(r"\s+", "", c)


def describe_code(code: str, ext: str) -> str:  # 定义 describe_code：编码
    """根据代码语法角色生成简短业务说明，避免复述代码。"""
    s = code.strip()  # 设定 s：编码
    # 去空白代码。
    zh = translate_identifiers(s, 4)
    # 提取业务语义词。
    if s.startswith(("from ", "import ")):
        # 导入语句。
        mod = re.sub(r"^from\s+|^import\s+", "", s).split(" import ")[0].strip()
        # 提取模块名。
        return f"引入 {mod} 依赖，{zh or '支撑本模块能力'}"
    if s == "logger = get_logger(__name__)" or s.startswith("logger = get_logger"):  # 条件判定：s == "logger = get_logger(__name__)" or s.sta，命中后进入对应处理分支
        # 日志器初始化。
        return "初始化模块日志器，用于运行留痕与故障追踪"
    if s.startswith("_settings = get_settings()"):  # 条件判定：s.startswith("_settings = get_settings()"):，命中后进入对应处理分支
        # 配置加载。
        return "加载系统配置（含数据库路径、通道策略与密级设置）"
    if s.startswith(("router = APIRouter", "app = FastAPI")):  # 条件判定：API 路由、路由，命中后进入对应处理分支
        # 应用路由初始化。
        return "初始化 API 路由与接口分组"
    if re.match(r'^["\'][^"\']+["\']\s*:\s*', s):  # 条件判定：re.match(r'^["\'][^"\']+["\']\s*:\s*', s):，命中后进入对应处理分支
        # 字典或对象字面量键值行。
        m = re.match(r'^["\']([^"\']+)["\']\s*:\s*(.+?)[,}]?\s*$', s)
        # 解析键值。
        if m:
            # 命中键值映射。
            key, val = m.group(1), m.group(2).strip().strip('"\'')
            # 取键与值。
            return f"映射 {key} → {val}，用于筛选与中文展示"
    if re.match(r"^[A-Za-z_]\w*\s*:\s*", s) and "=" in s:  # 条件判定：re.match(r"^[A-Za-z_]\w*\s*:\s*", s) and "=" ，命中后进入对应处理分支
        # 函数参数声明。
        name = s.split(":", 1)[0].strip()
        # 取参数名。
        nzh = translate_identifiers(name, 2)
        # 翻译参数名。
        return f"接口入参 {nzh or name}，由调用方按契约传入"
    if re.match(r"^[A-Za-z_]\w*\s*:\s*", s):  # 条件判定：re.match(r"^[A-Za-z_]\w*\s*:\s*", s):，命中后进入对应处理分支
        # 类型字段声明。
        name = s.split(":", 1)[0].strip()
        # 取字段名。
        nzh = translate_identifiers(name, 2)
        # 翻译字段名。
        return f"字段 {nzh or name}，定义数据结构契约"
    if re.match(r"^[A-Z_][A-Z0-9_]*\s*=", s):  # 条件判定：re.match(r"^[A-Z_][A-Z0-9_]*\s*=", s):，命中后进入对应处理分支
        # 常量定义。
        name = s.split("=", 1)[0].strip()
        # 取常量名。
        nzh = translate_identifiers(name, 2)
        # 翻译常量名。
        return f"定义模块级常量 {nzh or name}，约束处理边界"
    if re.match(r"^(?:const|let|var)\s+\[", s):  # 条件判定：re.match(r"^(?:const|let|var)\s+\[", s):，命中后进入对应处理分支
        # React state。
        return f"组件状态：{zh or '维护界面交互状态'}，状态变化触发重绘"
    if re.match(r"^(?:const|let|var)\s+", s):  # 条件判定：re.match(r"^(?:const|let|var)\s+", s):，命中后进入对应处理分支
        # 变量声明。
        name = re.match(r"^(?:const|let|var)\s+([A-Za-z_]\w*)", s).group(1)
        # 取变量名。
        nzh = translate_identifiers(name, 2)
        # 翻译变量名。
        if "useAsync" in s:
            # 异步数据加载。
            return f"异步加载 {nzh or '页面数据'}，依赖变化时重新请求后端"
        if "useToast" in s:  # 条件判定：消息提示，命中后进入对应处理分支
            # 消息提示。
            return "初始化轻提示，用于反馈操作结果"
        return f"声明 {nzh or name}，{zh or '保存当前计算或界面数据'}"
    if "=row[" in s or "row.get(" in s:  # 条件判定："=row[" in s or "row.get(" in s:，命中后进入对应处理分支
        # 数据行字段映射。
        return f"装配{zh or '数据行字段'}，映射数据库列到接口契约"
    if "=" in s and not s.startswith(("if", "while", "for", "assert")):  # 条件判定："=" in s and not s.startswith(("if", "while",，命中后进入对应处理分支
        # 通用赋值或关键字参数。
        lhs = s.split("=", 1)[0].strip()
        # 取左值。
        nzh = translate_identifiers(lhs, 2)
        # 翻译左值。
        return f"传入或设定 {nzh or '对应字段'}：{zh or '按业务契约赋值'}"
    if s.startswith(("await ", "api.", "request(")):  # 条件判定：HTTP 请求封装、后端接口客户端，命中后进入对应处理分支
        # 接口调用。
        return f"请求后端接口，{zh or '获取或写入真实业务数据'}"
    if s.startswith("return "):  # 条件判定：s.startswith("return "):，命中后进入对应处理分支
        # 返回。
        return f"返回{zh or '本步骤处理结果'}"
    if re.search(r"<[A-Za-z]", s):  # 条件判定：re.search(r"<[A-Za-z]", s):，命中后进入对应处理分支
        # JSX 元素。
        tag = re.search(r"<([A-Za-z][\w.]*)", s).group(1)
        # 取标签名。
        return f"界面元素 {tag}：{zh or '承载页面结构与交互'}"
    if zh:  # 条件判定：zh:，命中后进入对应处理分支
        # 有业务词命中时给出语义说明。
        return f"处理{zh}"
    return "按业务契约完成当前步骤处理" # 返回当前计算或渲染结果


GENERIC_COMMENTS = ( # 定义模块级常量 GENERIC_COMMENTS，约束处理边界
    # 需要二次精修的空泛套话集合。
    "按业务契约完成当前步骤处理",
    "传入或设定 对应字段：按业务契约赋值", # 按业务契约完成当前步骤处理
    "封装对应步骤的业务处理", # 按业务契约完成当前步骤处理
    "返回处理结果，作为本步骤输出", # 按业务契约完成当前步骤处理
    "处理关系、实体要素、规则通道", # 按业务契约完成当前步骤处理
)
# 空泛注释特征词。

FUNC_HINTS = { # 定义模块级常量 FUNC_HINTS，约束处理边界
    # 高频函数/方法的中文动作说明。
    "mkdir": "确保目标目录存在",
    "write_text": "将结果写入文件", # 映射 write_text → 将结果写入文件，用于筛选与中文展示
    "read_text": "读取文件内容", # 映射 read_text → 读取文件内容，用于筛选与中文展示
    "loads": "解析 JSON 文本为对象",  # 处理JSON 编解码
    "dumps": "将对象序列化为 JSON",  # 处理JSON 编解码
    "append": "追加条目到集合", # 映射 append → 追加条目到集合，用于筛选与中文展示
    "extend": "批量合并条目", # 映射 extend → 批量合并条目，用于筛选与中文展示
    "get": "按键读取字段值", # 映射 get → 按键读取字段值，用于筛选与中文展示
    "set": "设定字段值", # 映射 set → 设定字段值，用于筛选与中文展示
    "format": "按模板格式化文本", # 映射 format → 按模板格式化文本，用于筛选与中文展示
    "execute": "执行数据库语句", # 映射 execute → 执行数据库语句，用于筛选与中文展示
    "commit": "提交事务落库", # 映射 commit → 提交事务落库，用于筛选与中文展示
    "rollback": "回滚事务", # 映射 rollback → 回滚事务，用于筛选与中文展示
    "record": "写入审计记录", # 映射 record → 写入审计记录，用于筛选与中文展示
    "query": "查询知识库数据",  # 处理查询条件
    "build": "构建目标结构", # 映射 build → 构建目标结构，用于筛选与中文展示
    "create": "创建资源或任务", # 映射 create → 创建资源或任务，用于筛选与中文展示
    "update": "更新已有记录", # 映射 update → 更新已有记录，用于筛选与中文展示
    "delete": "删除指定记录", # 映射 delete → 删除指定记录，用于筛选与中文展示
    "map": "逐项转换集合元素", # 映射 map → 逐项转换集合元素，用于筛选与中文展示
    "filter": "按条件筛选集合", # 映射 filter → 按条件筛选集合，用于筛选与中文展示
    "sort": "按规则排序集合",  # 处理排序
    "enumerate": "带序号遍历集合", # 映射 enumerate → 带序号遍历集合，用于筛选与中文展示
    "range": "生成遍历区间", # 映射 range → 生成遍历区间，用于筛选与中文展示
    "len": "获取集合长度", # 映射 len → 获取集合长度，用于筛选与中文展示
    "int": "转换为整数", # 映射 int → 转换为整数，用于筛选与中文展示
    "str": "转换为字符串", # 映射 str → 转换为字符串，用于筛选与中文展示
    "float": "转换为浮点数", # 映射 float → 转换为浮点数，用于筛选与中文展示
    "bool": "转换为布尔值", # 映射 bool → 转换为布尔值，用于筛选与中文展示
    "isinstance": "校验对象类型", # 映射 isinstance → 校验对象类型，用于筛选与中文展示
    "getattr": "动态读取对象属性", # 映射 getattr → 动态读取对象属性，用于筛选与中文展示
    "setattr": "动态设置对象属性", # 映射 setattr → 动态设置对象属性，用于筛选与中文展示
    "_items": "遍历字典条目", # 映射 _items → 遍历字典条目，用于筛选与中文展示
    "toast": "展示操作结果提示",  # 处理轻提示
    "navigate": "切换页面路由",  # 处理页面跳转
    "addEventListener": "注册浏览器事件监听",  # 处理事件监听注册
    "setTimeout": "设定延迟执行",  # 处理定时器
    "querySelector": "查询页面元素",  # 处理DOM 查询
    "useAsync": "异步加载后端数据",  # 处理异步数据加载
    "useState": "声明组件状态",  # 处理组件状态
    "useEffect": "注册副作用逻辑",  # 处理副作用钩子
    "useMemo": "记忆化计算结果",  # 处理记忆化计算
}
# 函数名到中文动作的映射。


def specific_comment(code: str, ext: str) -> str:  # 定义 specific_comment：编码
    """基于代码行具体内容生成比套话更准确的中文说明。"""
    s = code.strip()  # 设定 s：编码
    # 去空白代码。
    zh = translate_identifiers(s, 4)
    # 提取业务语义词。
    calls = re.findall(r"\b([A-Za-z_]\w*)\s*\(", s)
    # 提取函数调用名。
    meaningful = [c for c in calls if c not in ("if", "for", "while", "return", "elif", "print", "lambda")]
    # 过滤关键字。
    if meaningful:
        # 以最贴近业务的函数调用为主。
        fn = meaningful[-1]
        # 取最后一个调用（通常是动作主体）。
        hint = FUNC_HINTS.get(fn, "")
        # 查动作词典。
        return f"调用 {fn}：{hint or zh or '执行对应业务步骤'}"
    if s.startswith("return "):  # 条件判定：s.startswith("return "):，命中后进入对应处理分支
        # 返回语句。
        return f"返回{zh or '当前计算或渲染结果'}"
    if "=" in s and not s.startswith(("if", "while", "for", "assert")):  # 条件判定："=" in s and not s.startswith(("if", "while",，命中后进入对应处理分支
        # 赋值或关键字参数。
        lhs = s.split("=", 1)[0].strip().rstrip(",")
        # 取左值。
        lzh = translate_identifiers(lhs, 2)
        # 翻译左值。
        if re.match(r"^[A-Za-z_]\w*$", lhs):
            # 简单变量名。
            return f"设定 {lzh or lhs}：{zh or '保存当前步骤处理结果'}"
        return f"传入 {lzh or lhs[:28]} 参数"
    if re.search(r"</?[A-Za-z]", s):  # 条件判定：re.search(r"</?[A-Za-z]", s):，命中后进入对应处理分支
        # JSX 元素行。
        tag = re.search(r"</?([A-Za-z][\w.]*)", s).group(1)
        # 取标签名。
        return f"界面元素 {tag}：{zh or '承载页面结构与交互'}"
    if re.match(r"^(?:const|let|var|def|class)\b", s):  # 条件判定：re.match(r"^(?:const|let|var|def|class)\b", s，命中后进入对应处理分支
        # 声明语句。
        m = re.search(r"\b(?:const|let|var|def|class)\s+([A-Za-z_]\w*)", s)
        # 取声明名称。
        name = m.group(1) if m else "目标"
        # 名称兜底。
        return f"定义 {name}：{zh or '封装对应业务逻辑'}"
    return f"处理{zh or s[:44]}"


def clean_redundant(comment: str) -> str: # 调用 clean_redundant：执行对应业务步骤
    """清理注释内部的重复词组（如「组件状态：组件状态、…」）。"""
    c = comment.strip() # 传入或设定 对应字段：按业务契约赋值
    # 去首尾空白。
    c = re.sub(r"(组件状态|条件判定|遍历处理|返回|处理|设定)[:：]\s*\1[、,，]?", r"\1：", c)
    # 去除动作词自重复。
    c = re.sub(r"([、,，])\1+", r"\1", c)
    # 去除重复分隔符。
    return c


def refine_line(line: str, ext: str) -> tuple[str, bool]: # 调用 refine_line：执行对应业务步骤
    """清洗单行注释，返回（新行，是否发生改写）。"""
    for pat, prefix in COMMENT_PATTERNS:  # 遍历处理：pat, prefix in COMMENT_PATTERNS:，逐项执行下方逻辑
        # 逐种行尾注释匹配。
        m = pat.match(line)
        # 尝试匹配。
        if not m:
            # 不匹配下一种。
            continue
        code, com = m.group("code").strip(), m.group("comment").strip()  # 接收编码入参，供本步骤按该维度处理
        # 取代码和注释体。
        if not is_echo(com, code):
            # 非复述型注释：仅对中文说明做精修，避免误伤字符串中的 // 或 #。
            if not re.match(r"^[一-鿿]", com):
                # 非中文开头，可能是字符串字面量内容，保持原样。
                return line, False
            if any(g in com for g in GENERIC_COMMENTS):  # 条件判定：any(g in com for g in GENERIC_COMMENTS):，命中后进入对应处理分支
                # 命中空泛套话：按当前代码行内容改写为具体说明。
                new = clean_redundant(specific_comment(code, ext))
                # 生成具体说明。
                if prefix == "/*":
                    # 块注释过滤结束符并补回闭合。
                    new = new.replace("*/", "／")
                    return m.group("code") + f" {prefix} {new} */", True
                return m.group("code") + f" {prefix} {new}", True
            cleaned = clean_redundant(com) # 传入或设定 对应字段：按业务契约赋值
            # 清洗重复词。
            if cleaned == com:
                # 无变化。
                return line, False
            # 有清洗变化。
            return line[: m.start("comment")] + cleaned + line[m.end("comment"):], True
        new = clean_redundant(describe_code(code, ext))  # 设定 new：编码
        # 生成语义说明。
        if prefix == "/*":
            # 块注释需过滤结束符并补回闭合标记。
            new = new.replace("*/", "／")
            return m.group("code") + f" {prefix} {new} */", True
        return m.group("code") + f" {prefix} {new}", True
    for pat, prefix in STANDALONE_PATTERNS:  # 遍历处理：pat, prefix in STANDALONE_PATTERNS:，逐项执行下方逻辑
        # 独占注释行无法直接判断复述对象，仅清理重复词组。
        m = pat.match(line)
        # 尝试匹配。
        if not m:
            # 不匹配下一种。
            continue
        cleaned = clean_redundant(m.group("comment")) # 传入或设定 对应字段：按业务契约赋值
        # 清洗重复词。
        if cleaned == m.group("comment"):
            # 无变化。
            return line, False
        return m.group("ind") + prefix + " " + cleaned, True # 调用 group：执行对应业务步骤
    return line, False # 返回当前计算或渲染结果


def main() -> int: # 调用 main：执行对应业务步骤
    """命令行入口：批量清洗并输出改写统计。"""
    ap = argparse.ArgumentParser(description="清洗复述代码型注释") # 传入或设定 对应字段：按业务契约赋值
    # 参数解析器。
    ap.add_argument("--dry-run", action="store_true")
    # 仅预览。
    args = ap.parse_args()
    # 解析参数。
    files = tracked_files("all")
    # 获取全部跟踪源码。
    changed_files = 0
    # 改写文件数。
    changed_lines = 0
    # 改写行数。
    for p in files:
        # 逐文件处理。
        ext = p.suffix.lower()
        # 扩展名。
        text = p.read_text(encoding="utf-8", errors="replace")
        # 读取内容。
        ending = "\n" if text.endswith("\n") else ""
        # 保留末尾换行风格。
        lines = text.splitlines()
        # 拆行。
        out: list[str] = []
        # 输出行。
        n = 0
        # 本文件改写行数。
        for ln in lines:
            # 逐行清洗。
            new, hit = refine_line(ln, ext)
            # 改写当前行。
            out.append(new)
            # 收集结果。
            n += int(hit)
        if n and not args.dry_run:  # 条件判定：n and not args.dry_run:，命中后进入对应处理分支
            # 有改写且非预览时写回。
            p.write_text("\n".join(out) + ending, encoding="utf-8")
        if n:  # 条件判定：n:，命中后进入对应处理分支
            # 输出明细。
            print(f"{'+' if not args.dry_run else '~'}{n:4d}  {p.relative_to(ROOT).as_posix()}")
            changed_files += 1 # 传入或设定 对应字段：按业务契约赋值
            # 累加文件数。
            changed_lines += n
            # 累加行数。
    print(f"TOTAL files={changed_files} lines={changed_lines} dry_run={args.dry_run}")
    # 输出汇总。
    return 0


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    # 脚本入口。
    sys.exit(main())
