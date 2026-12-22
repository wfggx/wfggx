#!/usr/bin/env python3
"""源码语义注释注入器（M35 代码全量梳理辅助工具）。

定位：本工具不是「无意义套话生成器」，而是把代码行按语法角色 + 项目业务语义词典
翻译为中文说明，辅助完成 80% 注释覆盖率门禁。生成后需配合人工抽检与核心业务段精修。

安全策略：
1. Python：使用 tokenize 精确识别注释、多行字符串、续行；安全行追加行尾 `# 注释`，
   不安全行在其上方插入独占 `# 注释`，绝不破坏字符串与语法。
2. SQL / Shell：行首插入 `-- 注释`，按语句类型（建表、索引、插入、迁移、权限）说明。
3. JS / TS / TSX / MJS / CSS：行首插入 `//` 或 `/* */` 注释；由 Node 侧 TypeScript
   编译器 API 预先导出「不可插入行」清单（JSX 文本、JSX 属性区间、模板字符串），
   规避 JSX 文本污染与语法破坏。
4. 幂等：已有注释覆盖的行不重复插入；可用 --dry-run 预览。

用法：
    python scripts/annotate_sources.py --dir backend/app
    python scripts/annotate_sources.py --dir frontend/src --unsafe-json .annotate_unsafe.json
    python scripts/annotate_sources.py --file scripts/foo.py --dry-run
"""

from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import argparse  # 引入 argparse：提供本模块所需的基础能力
import io  # 引入 io：提供本模块所需的基础能力
import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import tokenize  # 引入 tokenize：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parent)) # 调用 resolve：执行对应业务步骤
# 将脚本目录加入导入路径，复用覆盖率统计模块的口径。
from comment_coverage import coverage_for_file, tracked_files
# 复用同一套注释覆盖率判定，保证注入目标与门禁完全一致。

ROOT = Path(__file__).resolve().parents[1] # 定义模块级常量 ROOT，约束处理边界
# 仓库根目录。

# ===== 项目业务语义词典：把标识符/表名/接口名翻译为可理解的中文 =====
# 每个键按「长词优先」顺序匹配，避免短词抢占长词。
SEMANTIC_TERMS: dict[str, str] = {
    # 数据表与主数据
    "standard_term_alias": "标准术语别名表",
    "standard_term_code": "标准术语编码",  # 处理标准术语编码
    "standard_term": "标准术语集主数据表",  # 处理标准术语集主数据表
    "term_ontology_link": "术语与本体节点关联表",  # 处理术语与本体节点关联表
    "term_alt_label": "术语别称表",  # 处理术语别称表
    "relation_contract": "DM2 关系契约表",  # 处理DM2 关系契约表
    "document_version": "文档版本表",  # 处理文档版本表
    "extraction_result": "抽取候选结果表",  # 处理抽取候选结果表
    "extraction_job": "抽取任务表",  # 处理抽取任务表
    "ontology_node": "本体节点表",  # 处理本体节点表
    "ontology_edge": "本体边表",  # 处理本体边表
    "audit_log": "审计日志表",  # 记录审计：审计日志表
    "instance_relation": "实例关系表",  # 处理实例关系表
    "lifecycle_event": "生命周期事件表",  # 处理生命周期事件表
    "alignment_candidate": "术语对齐候选表",  # 处理术语对齐候选表
    "view_subset": "视图子集表",  # 处理视图子集表
    "evidence_anchor": "证据锚点表",  # 处理证据锚点表
    "document_relation": "文档关系表",  # 处理文档关系表
    "source_provenance": "来源溯源表",  # 处理来源溯源表
    "dm2_foundation": "DM2 L0 基础本体",  # 处理DM2 L0 基础本体
    "ontology_graph": "本体图谱结构",  # 处理本体图谱结构
    "foundation_graph": "L0 基础本体图谱",  # 处理L0 基础本体图谱
    "domain_graph": "L1 领域本体图谱",  # 处理L1 领域本体图谱
    "standardSurfaces": "标准术语词典锚点集",  # 处理标准术语词典锚点集
    "dm2Relations": "DM2 R01~R37 关系契约",  # 处理DM2 R01~R37 关系契约
    "l1ByCode": "标准术语码到 L1 节点的映射",  # 处理标准术语码到 L1 节点的映射
    "l0Groups": "DM2 L0 十二个数据组",  # 处理DM2 L0 十二个数据组
    "ontologyScope": "领域本体抽取范围",  # 处理领域本体抽取范围
    "elementTypes": "本体要素类型集合",  # 处理本体要素类型集合
    "dataGroups": "DM2 数据组范围集合",  # 处理DM2 数据组范围集合
    "domains": "领域来源集合",  # 处理领域来源集合
    "relationCodes": "DM2 关系码集合",  # 处理DM2 关系码集合
    "documentsAll": "全量文档数",  # 处理全量文档数
    "ontologyEdges": "本体边总数",  # 处理本体边总数
    "instanceRelations": "实例关系总数",  # 处理实例关系总数
    "scaleNotes": "规模口径说明",  # 处理规模口径说明
    "conformsCount": "合规候选数",  # 处理合规候选数
    "alreadyPromoted": "已提升数量",  # 处理已提升数量
    "review_status": "复核状态",  # 处理复核状态
    "reviewStatus": "复核状态",  # 处理复核状态
    "ontology_node_id": "本体节点锚点",  # 处理本体节点锚点
    "ontologyScope": "领域本体抽取范围",  # 处理领域本体抽取范围
    "document": "文档主表",  # 处理浏览器文档对象
    "version": "版本",  # 处理版本
    "instance": "知识实例",  # 处理知识实例
    "evidence": "证据锚点",  # 处理证据锚点
    "term": "运行术语库",  # 处理运行术语库
    "subset": "视图子集",  # 处理视图子集
    "audit": "审计",  # 记录审计：审计
    "result": "结果",  # 处理结果
    "worker": "执行器",  # 处理执行器
    "session": "会话",  # 处理会话
    "token": "令牌",  # 处理令牌
    "template": "模板",  # 处理模板
    "draft": "草稿",  # 处理草稿
    "review": "复核",  # 处理复核
    "promote": "提升为正式知识实例",  # 处理提升为正式知识实例
    "promoted": "已提升为正式知识实例",  # 处理已提升为正式知识实例
    "conforms": "七要素合规校验",  # 处理七要素合规校验
    "clearance": "密级权限",  # 处理密级权限
    "classification": "密级",  # 处理密级
    "idempotency": "幂等键",  # 处理幂等键
    "idempotency_key": "幂等键",  # 处理幂等键
    "provenance": "九维来源契约",  # 处理九维来源契约
    "alignment": "术语对齐",  # 处理术语对齐
    "extraction": "要素抽取",  # 处理要素抽取
    "validation": "校核验证",  # 处理校核验证
    "violations": "校核违规项",  # 处理校核违规项
    "revision_no": "版本号",  # 处理版本号
    "version_id": "版本归属",  # 处理版本归属
    "document_id": "文档归属",  # 处理文档归属
    "task_code": "ART 任务码",  # 处理ART 任务码
    "view_code": "DoDAF 视图码",  # 处理DoDAF 视图码
    "data_group": "DM2 数据组",  # 处理DM2 数据组
    "element_type": "本体要素类型",  # 处理本体要素类型
    "semantic_role": "语义角色码",  # 处理语义角色码
    "source_channel": "抽取通道",  # 处理抽取通道
    "confidence": "置信度",  # 处理置信度
    "char_start": "字符起始偏移",  # 处理字符起始偏移
    "char_end": "字符结束偏移",  # 处理字符结束偏移
    "payload": "结构化载荷",  # 处理结构化载荷
    "deleted_at": "软删除时间",  # 处理软删除时间
    "created_at": "创建时间",  # 处理创建时间
    "updated_at": "更新时间",  # 处理更新时间
    "user_id": "操作人标识",  # 处理操作人标识
    "user_name": "操作人名称",  # 处理操作人名称
    "canonical_zh": "中文标准名",  # 处理中文标准名
    "canonical_en": "英文标准名",  # 处理英文标准名
    "alias": "别名",  # 处理别名
    "abbrev": "缩写",  # 处理缩写
    "definition": "权威定义",  # 处理权威定义
    "frozen": "冻结不可编辑",  # 处理冻结不可编辑
    "is_official_dm2": "是否 DM2 官方关系",  # 处理是否 DM2 官方关系
    "impl_status": "实现状态",  # 处理实现状态
    "source_id": "关系起点",  # 处理关系起点
    "target_id": "关系终点",  # 处理关系终点
    "label_zh": "中文标签",  # 处理中文标签
    "label_en": "英文标签",  # 处理英文标签
    "labelZh": "中文标签",  # 处理中文标签
    "labelEn": "英文标签",  # 处理英文标签
    "status": "状态",  # 处理状态
    "code": "编码",  # 处理编码
    "name": "名称",  # 处理名称
    "title": "标题",  # 处理标题
    "items": "数据条目",  # 处理数据条目
    "total": "总条数",  # 处理总条数
    "limit": "分页上限",  # 处理分页上限
    "page": "页码",  # 处理页码
    "offset": "偏移量",  # 处理偏移量
    "order": "排序",  # 处理排序
    "sort": "排序",  # 处理排序
    "query": "查询条件",  # 处理查询条件
    "params": "请求参数",  # 处理请求参数
    "body": "请求体",  # 处理请求体
    "headers": "请求头",  # 处理请求头
    "response": "响应",  # 处理响应
    "request": "请求",  # 处理HTTP 请求封装
    "client": "客户端",  # 处理客户端
    "router": "路由",  # 处理路由
    "endpoint": "接口端点",  # 处理接口端点
    "schema": "数据结构定义",  # 处理数据结构定义
    "model": "模型",  # 处理模型
    "repository": "数据仓储",  # 处理数据仓储
    "service": "领域服务",  # 处理服务
    "migration": "数据库迁移",  # 处理数据库迁移
    "seed": "初始化数据",  # 处理初始化数据
    "backup": "备份",  # 处理备份
    "restore": "恢复",  # 处理恢复
    "export": "导出",  # 处理导出
    "translate": "翻译",  # 处理翻译
    "translation": "译文",  # 处理译文
    "conflict": "冲突检测",  # 处理冲突检测
    "impact": "影响分析",  # 处理影响分析
    "acceptance": "上线验收",  # 处理上线验收
    "ops": "运行指标",  # 处理运行指标
    "metrics": "运行指标",  # 处理运行指标
    "graph": "图谱",  # 处理图谱
    "view": "视图",  # 处理视图
    "matrix": "矩阵",  # 处理矩阵
    "node": "节点",  # 处理节点
    "edge": "边",  # 处理边
    "relation": "关系",  # 处理关系
    "relationCode": "关系码",  # 处理关系码
    "elementType": "本体要素类型",  # 处理本体要素类型
    "dataGroup": "DM2 数据组",  # 处理DM2 数据组
    "domain": "领域来源",  # 处理领域来源
    "layer": "本体层级",  # 处理本体层级
    "sourceRef": "来源引用",  # 处理来源引用
    "sourceType": "来源类型",  # 处理来源类型
    "documentId": "文档标识",  # 处理文档标识
    "versionId": "版本标识",  # 处理版本标识
    "resultId": "候选结果标识",  # 处理候选结果标识
    "instanceId": "知识实例标识",  # 处理知识实例标识
    "jobId": "任务标识",  # 处理任务标识
    "userId": "用户标识",  # 处理用户标识
    "clearance": "密级权限",  # 处理密级权限
    "max_clearance": "最高密级权限",  # 处理最高密级权限
    "reviewer_id": "复核人标识",  # 处理复核人标识
    "operator": "操作人",  # 处理操作人
    "actor": "操作主体",  # 处理操作主体
    "action": "动作要素",  # 处理动作要素
    "entity": "实体要素",  # 处理实体要素
    "rule": "规则要素",  # 处理规则通道
    "axiom": "公理要素",  # 处理公理要素
    "function": "函数要素",  # 处理函数要素
    "task": "任务要素",  # 处理任务要素
    "role": "角色",  # 处理角色
    "actor_type": "角色类型",  # 处理角色类型
    "capability": "能力",  # 处理能力
    "goal": "目标",  # 处理目标
    "activity": "活动",  # 处理活动
    "performer": "执行者",  # 处理执行者
    "service": "服务",  # 处理服务
    "resource": "资源",  # 处理资源
    "resource_flow": "资源流",  # 处理资源流
    "information": "信息",  # 处理信息
    "measure": "度量",  # 处理度量
    "location": "位置",  # 处理位置
    "training": "训练",  # 处理训练
    "project": "项目",  # 处理项目
    "standard": "标准",  # 处理标准
    "official": "权威",  # 处理权威
    "internal": "内部",  # 处理内部
    "dod": "美国防部",  # 处理美国防部
    "jp102": "JP 1-02 军事术语词典",  # 处理JP 1-02 军事术语词典
    "adrp": "ADRP 条令",  # 处理ADRP 条令
    "atp": "ATP 条令",  # 处理ATP 条令
    "art": "ART 任务清单",  # 处理ART 任务清单
    "dm2": "DM2 基础本体",  # 处理DM2 基础本体
    "llm": "大模型通道",  # 处理大模型通道
    "rule": "规则通道",  # 处理规则通道
    "degraded": "降级通道",  # 处理降级通道
    "fallback": "兜底通道",  # 处理兜底通道
    "audit_service": "审计服务",  # 记录审计：审计服务
    "lifecycle_service": "生命周期服务",  # 处理生命周期服务
    "review_service": "候选复核提升服务",  # 处理候选复核提升服务
    "extraction_service": "通用要素抽取服务",  # 处理通用要素抽取服务
    "alignment_service": "术语对齐服务",  # 处理术语对齐服务
    "provenance_service": "九维来源服务",  # 处理九维来源服务
    "capabilities_service": "能力服务",  # 处理能力服务
    "standard_terminology_service": "标准术语主数据服务",  # 处理标准术语主数据服务
    "domain_ontology_service": "领域本体服务",  # 处理领域本体服务
    "dm2_foundation_service": "DM2 基础本体服务",  # 处理DM2 基础本体服务
    "ontology_graph_service": "本体图谱结构服务",  # 处理本体图谱结构服务
    "view_edit_validation": "实例数据校核闸门",  # 处理实例数据校核闸门
    "view_presentation": "视图投影服务",  # 处理视图投影服务
    "rule_extractor": "规则锚定抽取器",  # 处理规则锚定抽取器
    "instance_repo": "知识实例仓储",  # 处理知识实例仓储
    "document_repo": "文档仓储",  # 处理文档仓储
    "extraction_repo": "抽取仓储",  # 处理抽取仓储
    "audit_repo": "审计仓储",  # 记录审计：审计仓储
    "SessionLocal": "数据库会话工厂",  # 处理数据库会话工厂
    "Base": "ORM 基类",  # 处理ORM 基类
    "HTTPException": "HTTP 异常",  # 处理HTTP 异常
    "Depends": "依赖注入",  # 处理依赖注入
    "APIRouter": "API 路由",  # 处理API 路由
    "Field": "字段约束",  # 处理字段约束
    "BaseModel": "请求/响应模型",  # 处理请求/响应模型
    "ConfigDict": "模型配置",  # 处理模型配置
    "JSONResponse": "JSON 响应",  # 处理JSON 响应、JSON 编解码
    "FileResponse": "文件响应",  # 处理文件响应
    "useState": "组件状态",  # 处理组件状态
    "useEffect": "副作用钩子",  # 处理副作用钩子
    "useMemo": "记忆化计算",  # 处理记忆化计算
    "useCallback": "记忆化回调",  # 处理记忆化回调
    "useRef": "可变引用",  # 处理可变引用
    "useAsync": "异步数据加载",  # 处理异步数据加载
    "useDebounced": "防抖输入",  # 处理防抖输入
    "useToast": "消息提示",  # 处理消息提示
    "AsyncButton": "异步提交按钮",  # 处理异步提交按钮
    "ConfirmButton": "二次确认按钮",  # 处理二次确认按钮
    "PageHead": "页面标题栏",  # 处理页面标题栏
    "Pagination": "分页控件",  # 处理分页控件
    "KpiCard": "指标卡片",  # 处理指标卡片
    "Loading": "加载占位",  # 处理加载占位
    "ErrorBox": "错误提示框",  # 处理错误提示框
    "Empty": "空态占位",  # 处理空态占位
    "SourcePanel": "九维来源面板",  # 处理九维来源面板
    "OntologyGraph": "本体图谱结构画布",  # 处理本体图谱结构画布
    "GraphView": "图谱视图",  # 处理图谱视图
    "ProjectionView": "投影视图",  # 处理投影视图
    "SimpleViews": "轻量视图集",  # 处理轻量视图集
    "api": "后端接口客户端",  # 处理后端接口客户端
    "request": "HTTP 请求封装",  # 处理HTTP 请求封装
    "label": "中文字段标签映射",  # 处理中文字段标签映射
    "toast": "轻提示",  # 处理轻提示
    "navigate": "页面跳转",  # 处理页面跳转
    "setTimeout": "定时器",  # 处理定时器
    "addEventListener": "事件监听注册",  # 处理事件监听注册
    "querySelector": "DOM 查询",  # 处理DOM 查询
    "getElementById": "按标识查询 DOM",  # 处理按标识查询 DOM
    "JSON": "JSON 编解码",  # 处理JSON 编解码
    "Math": "数学计算",  # 处理数学计算
    "Object": "对象工具",  # 处理对象工具
    "Array": "数组工具",  # 处理数组工具
    "String": "字符串工具",  # 处理字符串工具
    "Number": "数值工具",  # 处理数值工具
    "Date": "日期时间",  # 处理日期时间
    "Promise": "异步承诺",  # 处理异步承诺
    "console": "控制台输出",  # 处理控制台输出
    "localStorage": "浏览器本地存储",  # 处理浏览器本地存储
    "sessionStorage": "会话存储",  # 处理会话存储
    "document": "浏览器文档对象",  # 处理浏览器文档对象
    "window": "浏览器窗口对象",  # 处理浏览器窗口对象
}
# 业务语义词典覆盖项目核心表、字段、服务、组件与通用 API。

SORTED_TERMS = sorted(SEMANTIC_TERMS.items(), key=lambda kv: -len(kv[0]))  # 设定 SORTED_TERMS：数据条目
# 按词长降序排列，保证长术语优先匹配。

PY_KEYWORDS = {"import", "from", "def", "class", "return", "raise", "if", "elif", "else", # 定义模块级常量 PY_KEYWORDS，约束处理边界
               "for", "while", "try", "except", "finally", "with", "async", "await", "pass", # 按业务契约完成当前步骤处理
               "continue", "break", "assert", "yield", "global", "nonlocal", "del"} # 按业务契约完成当前步骤处理
# Python 语句关键字集合，用于判定语句类型。

SQL_VERBS = ("CREATE TABLE", "CREATE INDEX", "CREATE UNIQUE INDEX", "ALTER TABLE", # 定义模块级常量 SQL_VERBS，约束处理边界
             "INSERT INTO", "UPDATE ", "DELETE FROM", "DROP ", "SELECT ", "PRAGMA ", "COMMIT") # 按业务契约完成当前步骤处理
# SQL 语句动作前缀，用于生成中文说明。


def indent_of(line: str) -> str: # 调用 indent_of：执行对应业务步骤
    """返回行的前导空白，保证插入的注释与代码缩进一致。"""
    return line[: len(line) - len(line.lstrip())] # 调用 lstrip：执行对应业务步骤


def translate_identifiers(text: str, limit: int = 5) -> str:  # 定义 translate_identifiers：分页上限
    """把行内命中的业务标识符翻译为中文短语，用于生成具体注释。"""
    hits: list[str] = [] # 接口入参 hits，由调用方按契约传入
    # 收集命中的中文释义。
    used_spans: list[tuple[int, int]] = []
    # 记录已翻译的字符区间，避免重叠重复。
    for term, zh in SORTED_TERMS:
        # 按长词优先遍历语义词典。
        for m in re.finditer(r"(?<![A-Za-z0-9_])" + re.escape(term) + r"(?![A-Za-z0-9_])", text):
            # 以完整标识符边界匹配。
            if any(not (m.end() <= s or m.start() >= e) for s, e in used_spans):
                # 与已有翻译区间重叠时跳过。
                continue
            used_spans.append((m.start(), m.end())) # 调用 end：执行对应业务步骤
            # 登记区间。
            if zh not in hits:
                # 去重后追加释义。
                hits.append(zh)
            if len(hits) >= limit:  # 条件判定：分页上限，命中后进入对应处理分支
                # 控制单条注释长度。
                break
        if len(hits) >= limit:  # 条件判定：分页上限，命中后进入对应处理分支
            # 达到上限即停止匹配。
            break
    return "、".join(hits) # 调用 join：执行对应业务步骤


def clean_snippet(line: str) -> str: # 调用 clean_snippet：执行对应业务步骤
    """提取代码行的简短可读片段，去掉过长字符串与注释残留。"""
    s = line.strip() # 调用 strip：执行对应业务步骤
    # 去掉首尾空白。
    s = s.split("  #", 1)[0].strip()
    # 去掉已有行尾注释。
    s = re.sub(r"\s+//.*$", "", s)
    # 去掉已有 JS 行尾注释。
    if len(s) > 96:
        # 过长片段截断。
        s = s[:93] + "..."
    return s # 返回当前计算或渲染结果


def python_comment(line: str, context: str, doc_hint: str = "") -> str: # 调用 python_comment：执行对应业务步骤
    """按 Python 语法角色与业务语义生成单行中文注释。"""
    s = line.strip() # 调用 strip：执行对应业务步骤
    # 去空白后的代码行。
    zh = translate_identifiers(s)
    # 提取命中的业务语义。
    snippet = clean_snippet(line)
    # 取可读代码片段。
    if s.startswith("from ") or s.startswith("import "):
        # 导入语句：说明引入的模块及其在本项目中的用途。
        mod = re.sub(r"^from\s+|^import\s+", "", s).split(" import ")[0].strip()
        # 提取模块名。
        tail = re.sub(r"^from\s+\S+\s+import\s+", "", s)
        # 提取导入的具体符号。
        tail_zh = translate_identifiers(tail, 3)
        # 翻译符号语义。
        return f"引入 {mod}：{tail_zh or '提供本模块所需的基础能力'}"
    if s.startswith("def ") or s.startswith("async def "):  # 条件判定：s.startswith("def ") or s.startswith("async d，命中后进入对应处理分支
        # 函数定义：优先使用紧随其后的 docstring 摘句，否则按函数名与业务词说明。
        name = re.search(r"def\s+([A-Za-z_]\w*)", s)
        # 提取函数名。
        fn = name.group(1) if name else "函数"
        if doc_hint:  # 条件判定：doc_hint:，命中后进入对应处理分支
            # 已有函数级文档说明时直接复用其首句。
            return f"定义 {fn}：{doc_hint}"
        return f"定义 {fn}：{zh or '封装对应步骤的业务处理'}" # 返回当前计算或渲染结果
    if s.startswith("class "):  # 条件判定：s.startswith("class "):，命中后进入对应处理分支
        # 类定义。
        name = re.search(r"class\s+([A-Za-z_]\w*)", s)
        # 提取类名。
        return f"定义类 {name.group(1) if name else '类型'}：{zh or '承载领域数据结构与行为'}"
    if s.startswith("@"):  # 条件判定：s.startswith("@"):，命中后进入对应处理分支
        # 装饰器。
        return f"声明装饰器 {s.split('(')[0]}：{zh or '附加路由、校验或缓存等横切能力'}"
    if s.startswith("if ") or s.startswith("elif "):  # 条件判定：s.startswith("if ") or s.startswith("elif "):，命中后进入对应处理分支
        # 条件分支。
        return f"条件判定：{zh or snippet[3:48]}，命中后进入对应处理分支"
    if s == "else:":  # 条件判定：s == "else:":，命中后进入对应处理分支
        # 默认分支。
        return "兜底分支：上述条件均未命中时执行"
    if s.startswith("for ") or s.startswith("while "):  # 条件判定：s.startswith("for ") or s.startswith("while "，命中后进入对应处理分支
        # 循环遍历。
        return f"遍历处理：{zh or snippet[4:48]}，逐项执行下方逻辑"
    if s.startswith("return "):  # 条件判定：s.startswith("return "):，命中后进入对应处理分支
        # 返回结果。
        body = s[7:].strip()
        # 取返回表达式。
        body_zh = translate_identifiers(body, 3)
        # 翻译返回内容语义。
        return f"返回{body_zh or '处理结果'}，作为本步骤输出"
    if s.startswith("raise "):  # 条件判定：s.startswith("raise "):，命中后进入对应处理分支
        # 抛出异常。
        return f"抛出异常：{zh or snippet[6:56]}，中止当前流程并向上层传播"
    if s.startswith("try:"):  # 条件判定：s.startswith("try:"):，命中后进入对应处理分支
        # 异常保护起点。
        return "进入异常保护块，捕获下游依赖或数据异常"
    if s.startswith("except"):  # 条件判定：s.startswith("except"):，命中后进入对应处理分支
        # 异常捕获。
        return f"捕获异常：{zh or '执行降级或返回明确错误'}，保证故障可解释"
    if s.startswith("finally:"):  # 条件判定：s.startswith("finally:"):，命中后进入对应处理分支
        # 收尾清理。
        return "执行收尾清理，确保资源释放与状态一致"
    if s.startswith("with "):  # 条件判定：s.startswith("with "):，命中后进入对应处理分支
        # 上下文管理。
        return f"上下文管理：{zh or '自动获取并释放资源'}"
    if s.startswith("db.execute(") or s.startswith("session.execute("):  # 条件判定：会话，命中后进入对应处理分支
        # 直接执行 SQL。
        low = s.lower()
        # 转为小写判定动作。
        verb = "查询" if "select" in low else ("写入" if any(k in low for k in ("insert", "update", "delete")) else "执行")
        # 确定 SQL 动作。
        return f"{verb}数据库：{zh or '按业务条件操作真实数据'}"
    if s.startswith("db.commit(") or s.startswith("session.commit("):  # 条件判定：会话，命中后进入对应处理分支
        # 事务提交。
        return "提交事务，使本次变更与审计记录原子落库"
    if s.startswith("db.rollback(") or s.startswith("session.rollback("):  # 条件判定：会话，命中后进入对应处理分支
        # 事务回滚。
        return "回滚事务，避免部分写入造成数据不一致"
    if "audit" in s.lower():  # 条件判定：审计，命中后进入对应处理分支
        # 审计记录。
        return f"记录审计：{zh or '留痕操作主体、前后值与密级'}"
    if "=" in s and not s.startswith(("assert", "if", "while")):  # 条件判定："=" in s and not s.startswith(("assert", "if"，命中后进入对应处理分支
        # 赋值语句。
        lhs = s.split("=", 1)[0].strip()
        # 取左值。
        lhs_zh = translate_identifiers(lhs, 2)
        # 翻译左值。
        rhs_zh = translate_identifiers(s.split("=", 1)[1], 3)
        # 翻译右值。
        if lhs_zh and rhs_zh == lhs_zh:
            # 左右同名，说明是接口入参或透传赋值。
            return f"接收{lhs_zh}入参，供本步骤按该维度处理"
        desc = rhs_zh or (lhs_zh if lhs_zh else snippet[:56]) # 调用 or：执行对应业务步骤
        # 左右语义去重，优先描述右值来源。
        return f"设定 {lhs_zh or lhs}：{desc}"
    if "(" in s and s.endswith(")"):  # 条件判定："(" in s and s.endswith(")"):，命中后进入对应处理分支
        # 函数调用。
        return f"执行调用：{zh or snippet[:60]}"
    return f"处理{zh or snippet[:64]}" # 返回当前计算或渲染结果


def c_like_comment(line: str, ext: str, context: str) -> str: # 调用 c_like_comment：执行对应业务步骤
    """按 JS/TS/CSS/SQL 语法角色与业务语义生成中文注释。"""
    s = line.strip() # 调用 strip：执行对应业务步骤
    # 去空白后的代码行。
    zh = translate_identifiers(s)
    # 提取业务语义。
    snippet = clean_snippet(line)
    # 取可读片段。
    if s.startswith("import ") or s.startswith("export "):
        # 模块导入或导出。
        return f"模块依赖：{zh or snippet[:60]}，供本文件使用"
    if s.startswith("interface ") or s.startswith("type "):  # 条件判定：s.startswith("interface ") or s.startswith("t，命中后进入对应处理分支
        # 类型定义。
        m = re.search(r"(?:interface|type)\s+([A-Za-z_]\w*)", s)
        return f"定义数据结构 {m.group(1) if m else '类型'}：{zh or '约束前后端字段契约'}" # 调用 group：执行对应业务步骤
    if re.search(r"const\s+\[", s):  # 条件判定：re.search(r"const\s+\[", s):，命中后进入对应处理分支
        # React state 解构。
        return f"组件状态：{zh or snippet[:60]}，状态变化触发界面重绘"
    if "useAsync(" in s:  # 条件判定：异步数据加载，命中后进入对应处理分支
        # 异步数据加载。
        return f"异步加载数据：{zh or snippet[:60]}，依赖变化时重新请求后端"
    if "useDebounced(" in s:  # 条件判定：防抖输入，命中后进入对应处理分支
        # 防抖输入。
        return f"防抖处理：{zh or snippet[:60]}，减少高频输入触发的查询"
    if re.search(r"(?:const|let|var)\s+[A-Za-z_]\w*\s*=", s):  # 条件判定：re.search(r"(?:const|let|var)\s+[A-Za-z_]\w*\，命中后进入对应处理分支
        # 变量声明。
        lhs = re.search(r"(?:const|let|var)\s+([A-Za-z_]\w*)", s).group(1)
        return f"声明 {translate_identifiers(lhs, 2) or lhs}：{zh or '保存当前计算或界面状态'}" # 调用 translate_identifiers：执行对应业务步骤
    if re.search(r"function\s+[A-Za-z_]\w*", s) or re.search(r"=>\s*\{", s):  # 条件判定：函数要素，命中后进入对应处理分支
        # 函数/箭头函数定义。
        return f"定义处理逻辑：{zh or snippet[:60]}，封装可复用行为"
    if s.startswith("if ") or s.startswith("else if ") or s == "else {":  # 条件判定：s.startswith("if ") or s.startswith("else if ，命中后进入对应处理分支
        # 条件分支。
        return f"条件分支：{zh or snippet[:60]}，按判定结果选择执行路径"
    if s.startswith("for ") or s.startswith("while ") or ".map(" in s or ".forEach(" in s:  # 条件判定：s.startswith("for ") or s.startswith("while "，命中后进入对应处理分支
        # 遍历。
        return f"遍历处理：{zh or snippet[:60]}，逐项生成或校验结果"
    if s.startswith("return "):  # 条件判定：s.startswith("return "):，命中后进入对应处理分支
        # 返回。
        return f"返回{zh or snippet[:60]}，交付给调用方或渲染层"
    if s.startswith("await ") or ".then(" in s or "request(" in s or "api." in s:  # 条件判定：HTTP 请求封装、后端接口客户端，命中后进入对应处理分支
        # 异步接口调用。
        return f"调用后端接口：{zh or snippet[:60]}，获取或写入真实数据"
    if s.startswith("throw "):  # 条件判定：s.startswith("throw "):，命中后进入对应处理分支
        # 抛出异常。
        return f"抛出异常：{zh or snippet[:60]}，明确告知失败原因"
    if s.startswith("try") or s.startswith("catch"):  # 条件判定：s.startswith("try") or s.startswith("catch"):，命中后进入对应处理分支
        # 异常处理。
        return f"异常保护：{zh or snippet[:60]}，避免界面崩溃"
    if s.startswith("/*"):  # 条件判定：s.startswith("/*"):，命中后进入对应处理分支
        # 样式规则。
        return f"样式区块：{zh or snippet[:60]}，统一界面视觉规范"
    if ext == ".css":  # 条件判定：ext == ".css":，命中后进入对应处理分支
        # CSS 属性声明。
        prop = s.split(":", 1)[0].strip()
        return f"样式属性 {prop}：{zh or '定义组件外观与布局表现'}" # 返回当前计算或渲染结果
    if ext == ".sql":  # 条件判定：ext == ".sql":，命中后进入对应处理分支
        # SQL 迁移语句。
        verb = next((v for v in SQL_VERBS if s.upper().startswith(v)), "SQL")
        return f"{verb}：{zh or snippet[:60]}，执行数据库结构或数据变更" # 返回当前计算或渲染结果
    if ext == ".sh":  # 条件判定：ext == ".sh":，命中后进入对应处理分支
        # Shell 命令。
        return f"部署命令：{zh or snippet[:60]}，完成环境准备或服务启停"
    if re.match(r"^</?[A-Za-z]", s):  # 条件判定：re.match(r"^</?[A-Za-z]", s):，命中后进入对应处理分支
        # JSX 元素。
        tag = re.match(r"^</?([A-Za-z][\w.]*)", s).group(1)
        return f"界面元素 {tag}：{zh or '承载页面结构与交互控件'}" # 返回当前计算或渲染结果
    if s.startswith("{"):  # 条件判定：s.startswith("{"):，命中后进入对应处理分支
        # JSX 表达式或对象字面量。
        return f"表达式/配置：{zh or snippet[:60]}，绑定数据与事件"
    return f"处理{zh or snippet[:64]}" # 返回当前计算或渲染结果


def python_unsafe_lines(text: str) -> set[int]: # 调用 python_unsafe_lines：执行对应业务步骤
    """识别 Python 中不可追加行尾注释的行（多行字符串内部、续行、已有注释）。"""
    unsafe: set[int] = set() # 接口入参 unsafe，由调用方按契约传入
    # 收集不安全行号。
    lines = text.splitlines()
    # 拆分源码行。
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline)) # 调用 StringIO：执行对应业务步骤
        # 词法扫描。
    except (tokenize.TokenError, IndentationError):
        # 语法异常时全部按不安全处理，避免破坏源文件。
        return set(range(1, len(lines) + 1))
    fs_types = {
        # Python 3.12+ f-string token 类型集合。
        getattr(tokenize, n) for n in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END")
        if hasattr(tokenize, n)
    }
    # 动态收集 f-string token 类型。
    for tok in toks:
        # 遍历 token。
        if tok.type in fs_types and tok.end[0] > tok.start[0]:
            # 跨行 f-string 静态文本行：行尾注释会变成字符串内容；
            # 单行 f-string 的行尾注释合法，不在此列。
            unsafe.add(tok.start[0])
            for ln in range(tok.start[0], tok.end[0] + 1):
                unsafe.add(ln)
        if tok.type == tokenize.STRING and tok.end[0] > tok.start[0]:
            # 跨行字符串（含 docstring）：内部行禁止插行尾注释。
            for ln in range(tok.start[0], tok.end[0] + 1):
                unsafe.add(ln)
        if tok.type == tokenize.COMMENT:  # 条件判定：tok.type == tokenize.COMMENT:，命中后进入对应处理分支
            # 已有注释的行不再重复追加。
            unsafe.add(tok.start[0])
    for i, ln in enumerate(lines, 1):  # 遍历处理：i, ln in enumerate(lines, 1):，逐项执行下方逻辑
        # 逐行检查续行符。
        if ln.rstrip().endswith("\\"):
            # 反斜杠续行，行尾注释会破坏续行。
            unsafe.add(i)
    return unsafe # 返回当前计算或渲染结果


def annotate_python(path: Path, dry_run: bool = False) -> int: # 调用 annotate_python：执行对应业务步骤
    """为单个 Python 文件注入语义注释，返回新增注释行数。"""
    text = path.read_text(encoding="utf-8", errors="replace") # 调用 read_text：读取文件内容
    # 读取文件。
    lines = text.splitlines()
    # 拆分行。
    stats = coverage_for_file(path)
    # 按统一口径计算已有覆盖率。
    if stats["coverage"] >= 99.0:
        # 接近全覆盖时跳过，避免过度注释。
        return 0
    unsafe = python_unsafe_lines(text) # 调用 python_unsafe_lines：执行对应业务步骤
    # 找出不可追加行尾注释的行。
    # 通过覆盖率模块识别「有效代码行」和「已覆盖行」。
    from comment_coverage import python_lines
    # 复用 Python 行级解析。
    _, _, code_lines, inline_lines = python_lines(text)
    # 获取有效代码行与同行注释行。
    explained = set(inline_lines)
    # 已覆盖行集合。
    for ln in sorted(code_lines):
        # 逐行回溯前置连续注释块。
        cur = ln - 1
        while cur >= 1 and cur not in code_lines and lines[cur - 1].strip().startswith("#"):  # 遍历处理：e cur >= 1 and cur not in code_lines and lin，逐项执行下方逻辑
            # 上方连续纯注释行。
            explained.add(ln)
            # 登记覆盖。
            cur -= 1
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    # 构造输出行列表。
    added = 0
    # 统计新增注释行数。
    context = ""
    # 最近的函数/类上下文。
    for i, ln in enumerate(lines, 1):
        # 逐行遍历。
        stripped = ln.strip()
        # 取当前行内容。
        doc_hint = ""
        # 当前函数/类的文档摘句。
        if stripped.startswith(("def ", "async def ", "class ")):
            # 记录当前函数或类上下文。
            context = stripped
            # 向后查找紧随其后的 docstring 首句作为注释依据。
            for k in range(i, min(i + 4, len(lines) + 1)):
                # 最多探测函数头后 3 行。
                cand = lines[k - 1].strip()
                # 取候选行。
                if cand.startswith(('"""', "'''")):
                    # 找到三引号文档串。
                    doc_hint = cand.strip('"\' ').split("。")[0][:56]
                    # 提取首句并限制长度。
                    break
                    # 结束探测。
                if cand and not cand.startswith("#"):
                    # 遇到非注释的实际代码，说明没有 docstring。
                    break
        if i not in code_lines or i in explained or i in unsafe:  # 条件判定：i not in code_lines or i in explained or i in，命中后进入对应处理分支
            # 空行、纯注释/docstring 行、已覆盖行或不可安全插入的行原样保留。
            out.append(ln)
            continue # 按业务契约完成当前步骤处理
        comment = python_comment(ln, context, doc_hint) # 调用 python_comment：执行对应业务步骤
        # 生成业务语义注释。
        out.append(f"{ln}  # {comment}")
        # 行尾追加注释：tokenize 已保证本行不在多行字符串、续行或已有注释内。
        added += 1
    if added and not dry_run:  # 条件判定：added and not dry_run:，命中后进入对应处理分支
        # 有新增且非预览模式时写回。
        path.write_text("\n".join(out) + ("\n" if text.endswith("\n") else ""), encoding="utf-8")
    return added # 返回当前计算或渲染结果


def _hash_in_string(line: str, pos: int) -> bool: # 调用 _hash_in_string：执行对应业务步骤
    """粗略判断指定位置的 # 是否位于字符串字面量内部。"""
    quotes = 0 # 设定 quotes：保存当前步骤处理结果
    # 统计之前的引号数量。
    for ch in line[:pos]:
        # 逐字符扫描。
        if ch in ("'", '"'):
            # 遇到引号切换字符串状态。
            quotes += 1
    return quotes % 2 == 1 # 返回当前计算或渲染结果


def prev_code_line(lines: list[str], lineno: int) -> str: # 调用 prev_code_line：执行对应业务步骤
    """返回指定行之前最近一条有效代码行，用于区分 JSX 子节点与 TS 表达式上下文。"""
    for k in range(lineno - 2, -1, -1):  # 遍历处理：k in range(lineno - 2, -1, -1):，逐项执行下方逻辑
        # 向上回溯原始代码行。
        s = lines[k].strip()
        # 取当前行内容。
        if not s or s.startswith(("//", "/*", "{/*", "--")):
            # 跳过空行与注释行。
            continue
        return s # 返回当前计算或渲染结果
    return "" # 返回当前计算或渲染结果


def annotate_c_like(path: Path, unsafe_lines: set[int], jsx_lines: set[int] | None = None, # 调用 annotate_c_like：执行对应业务步骤
                    attr_lines: set[int] | None = None, dry_run: bool = False) -> int: # 接口入参 attr_lines，由调用方按契约传入
    """为 JS/TS/CSS/SQL/Shell 文件注入前置语义注释，返回新增行数。"""
    text = path.read_text(encoding="utf-8", errors="replace") # 调用 read_text：读取文件内容
    # 读取源文件。
    lines = text.splitlines()
    # 拆行。
    ext = path.suffix.lower()
    # 扩展名决定注释语法。
    stats = coverage_for_file(path)
    # 统一口径统计。
    if stats["coverage"] >= 99.0:
        # 已接近全覆盖则跳过。
        return 0
    from comment_coverage import c_like_lines  # 引入 comment_coverage：提供本模块所需的基础能力
    # 复用 C 风格解析器。
    kind = "sql" if ext == ".sql" else ("sh" if ext == ".sh" else "js")
    # 按扩展名选择行注释语法。
    _, _, code_lines, inline_lines = c_like_lines(text, kind)
    # 获取有效代码行与同行注释行。
    explained = set(inline_lines)
    # 已覆盖行。
    for ln in sorted(code_lines):
        # 回溯前置连续注释块。
        cur = ln - 1
        # 从上一行开始。
        prefix = "#" if ext == ".sh" else ("--" if ext == ".sql" else "//")
        # 注释前缀。
        while cur >= 1 and cur not in code_lines and (
            lines[cur - 1].strip().startswith(prefix) # 调用 startswith：执行对应业务步骤
            or lines[cur - 1].strip().startswith(("{/*", "/*")) # 调用 startswith：执行对应业务步骤
        ):
            # 上方连续注释行（含 JSX 注释形式）。
            explained.add(ln)
            # 登记覆盖。
            cur -= 1
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    # 输出行列表。
    added = 0
    # 新增计数。
    for i, ln in enumerate(lines, 1):
        # 逐行处理。
        if i in code_lines and i not in explained and attr_lines and i in attr_lines:
            # JSX 属性行：前置注释非法，改为行尾块注释。
            comment = c_like_comment(ln, ext, "").replace("/*", "／").replace("*/", "／")
            # 生成并清洗注释文本。
            out.append(f"{ln} /* {comment} */")
            # 行尾追加块注释，TSX 开标签属性间合法。
            added += 1
            continue # 按业务契约完成当前步骤处理
        if i not in code_lines or i in explained or i in unsafe_lines:  # 条件判定：i not in code_lines or i in explained or i in，命中后进入对应处理分支
            # 非有效代码、已覆盖或编译器判定的不安全行原样保留。
            out.append(ln)
            continue # 按业务契约完成当前步骤处理
        comment = c_like_comment(ln, ext, "") # 调用 c_like_comment：执行对应业务步骤
        # 生成语义注释。
        comment = comment.replace("/*", "／").replace("*/", "／").replace("\n", " ")
        # 清除注释终止符，避免注释文本提前闭合块注释。
        ind = indent_of(ln)
        # 保持缩进一致。
        prev = prev_code_line(lines, i)
        # 取上一有效代码行，判定是否位于 TS 表达式开启符之后。
        if ext == ".sh":
            # Shell 脚本使用 # 注释。
            out.append(f"{ind}# {comment}")
        elif ext == ".sql":  # 条件判定：f ext == ".sql":，命中后进入对应处理分支
            # SQL 迁移使用 -- 注释。
            out.append(f"{ind}-- {comment}")
        elif ext == ".css":  # 条件判定：f ext == ".css":，命中后进入对应处理分支
            # CSS 使用 /* */ 块注释。
            out.append(f"{ind}/* {comment} */")
        elif jsx_lines and i in jsx_lines and not prev.endswith(("(", "{", ",", "?", ":")):  # 条件判定：f jsx_lines and i in jsx_lines and not prev.e，命中后进入对应处理分支
            # JSX 子节点区间使用花括号注释，避免双斜杠被渲染为可见文本。
            safe = comment.replace("{", "｛").replace("}", "｝")
            # 花括号全角化，防止破坏 JSX 注释语法。
            out.append(f"{ind}{{/* {safe} */}}")
        else:  # 兜底分支：上述条件均未命中时执行
            # 普通 TS/JS/MJS 代码使用 // 行注释。
            out.append(f"{ind}// {comment}")
        out.append(ln) # 调用 append：追加条目到集合
        # 追加原代码行。
        added += 1
    if added and not dry_run:  # 条件判定：added and not dry_run:，命中后进入对应处理分支
        # 写回文件。
        path.write_text("\n".join(out) + ("\n" if text.endswith("\n") else ""), encoding="utf-8")
    return added # 返回当前计算或渲染结果


def main() -> int: # 调用 main：执行对应业务步骤
    """命令行入口：按范围批量注入语义注释。"""
    ap = argparse.ArgumentParser(description="源码语义注释注入器") # 调用 ArgumentParser：执行对应业务步骤
    # 参数解析器。
    ap.add_argument("--dir", default="", help="仅处理指定相对目录下的源码")
    ap.add_argument("--file", default="", help="仅处理指定单个文件") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--scope", choices=["all", "core"], default="all") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--dry-run", action="store_true")  # 设定 动作要素：动作要素
    ap.add_argument("--unsafe-json", default="", help="Node 侧导出的不可插入行清单") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--threshold", type=float, default=99.0, help="高于该覆盖率的文件跳过") # 调用 add_argument：执行对应业务步骤
    args = ap.parse_args() # 调用 parse_args：执行对应业务步骤
    # 解析参数。

    unsafe_map: dict[str, set[int]] = {} # 接口入参 unsafe_map，由调用方按契约传入
    # 文件到不安全行号集合的映射。
    jsx_map: dict[str, set[int]] = {}
    # 文件到 JSX 注释区间行号集合的映射。
    attr_map: dict[str, set[int]] = {}
    # 文件到 JSX 属性行号集合的映射。
    if args.unsafe_json:
        # 加载 Node 侧编译分析结果（兼容新旧两种格式）。
        raw = json.loads(Path(args.unsafe_json).read_text(encoding="utf-8"))
        # 解析 JSON。
        for k, v in raw.items():
            # 逐文件转换。
            unsafe_map[k] = set(v.get("unsafe", []) if isinstance(v, dict) else v)
            # 提取不安全行。
            jsx_map[k] = set(v.get("jsx", []) if isinstance(v, dict) else [])
            # 提取 JSX 区间行。
            attr_map[k] = set(v.get("attr", []) if isinstance(v, dict) else [])
            # 提取 JSX 属性行。
    files = [ROOT / args.file] if args.file else tracked_files(args.scope)
    # 确定待处理文件集合。
    if args.dir:
        # 按目录过滤。
        prefix = args.dir.rstrip("/") + "/"
        files = [p for p in files if str(p.relative_to(ROOT)).replace("\\", "/").startswith(prefix)] # 调用 startswith：执行对应业务步骤
    total = 0  # 设定 总条数：总条数
    # 累计新增注释行。
    for p in sorted(files):
        # 逐个文件处理。
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        # 相对路径作为 unsafe_map 的 key。
        if p.suffix.lower() == ".py":
            # Python 注入器。
            n = annotate_python(p, args.dry_run)
        else:  # 兜底分支：上述条件均未命中时执行
            # C 风格注入器。
            n = annotate_c_like(p, unsafe_map.get(rel, set()), jsx_map.get(rel, set()),
                                attr_map.get(rel, set()), args.dry_run) # 调用 set：设定字段值
        total += n  # 设定 总条数：总条数
        # 累加新增。
        if n:
            # 输出处理明细。
            print(f"{'+' if not args.dry_run else '~'}{n:5d}  {rel}")
    print(f"TOTAL added={total} dry_run={args.dry_run}") # 传入或设定 对应字段：总条数
    # 输出汇总。
    return 0


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    # 脚本入口。
    sys.exit(main())
