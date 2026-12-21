# 知识治理线走查报告

## 一、走查范围与环境

- 项目根：`C:\Users\ggx\WorkBuddy\2026-12-17-14-45-01\doctrine-kg-platform`
- 前端：`http://127.0.0.1:5173`；后端：`http://127.0.0.1:8765`
- 后端健康：`GET /api/v1/health` → 200，`db=ok`，`instance=530`
- 登录：浏览器 `.demo-account` 快捷登录成功；API `POST /api/v1/auth/login` 使用 `admin / Admin@12345` 返回 token（`max_clearance=3`）
- 数据库：`backend/data/kg_real.db`（真实库，未清空、未删除数据）
- 走查脚本（仅临时脚本，未改产品代码）：
  - `frontend/scripts/walkthrough/pm-governance-walkthrough.mjs`
  - `frontend/scripts/walkthrough/pm-governance-followup.mjs`
  - `frontend/scripts/walkthrough/pm-governance-dup-diagnose.mjs`
- 证据目录：
  - 截图：`frontend/.e2e-shots/walkthrough-governance/`
  - 日志：`browser-log.json`、`browser-followup-log.json`、`api-log.txt`
- 模板数据基线（走查前）：7 文档 / 530 实例 / 1103 本体节点 / 195 术语（其中 4 条软删，API 可见 191）/ 900 译文 / 1547 关系 / 1260 审计（登录后观察为 1263）
- 走查后库状态：193 个未删除术语 / 1105 本体节点 / 530 实例 / 1547 关系 / 1304 审计

> 说明：为验证“确认/转本体后库里状态真的变了”，在真实库中新增了 2 条测试术语（ID 196、197）及 2 个本体节点（ID 1104、1105）；为验证实例回写，编辑了实例 #1 两次并已恢复原值；重复候选 #49、#50 被标记为 `dismissed`。未触发任务本体重建，未执行批量合并，未删除任何数据。

---

## 二、功能点验证结果

| 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|
| 术语列表 / 搜索 / 分页 / 空状态 | `/terms` 查看列表；搜索“走查测试术语”；搜索“不存在的术语zzz”；切 10 条/页并翻页 | 通过 | API `/terms` 返回 total=191→193；浏览器总数 193、第 1/20→2/20 页；空状态显示“没有匹配的术语”；截图 `terms-list.png`、`terms-search-empty.png`、`terms-pagination-page2.png` |
| 术语详情与多维来源 | 点击首行“来源”，查看 `.src-panel` | **失败** | 术语 #1 来源面板显示“术语来源/对齐命中/本体归属”3 类，但缺“人工修订”等维度；见问题 P1-2；截图 `terms-source-panel.png` |
| 候选术语修订 / 确认发布 | 先切 100 条/页，再进“待确认候选”；修订 #196 为“能力”；点击“确认发布” | 通过（存在 P1-3 前置缺陷） | Toast“已确认并发布为冻结领域本体节点 #1105”；API 显示 `workflowStatus=confirmed`、`ontologyNodeIds=[1105]`；库中 `term_196.confirmed_by=1`、`ontology_node_1105.frozen=1`、`term_ontology_link` 新增；截图 `terms-candidate-edit-followup.png`、`terms-candidate-confirm-followup.png` |
| 术语转本体 | 搜索“走查测试术语”→“进本体” | 通过 | Toast“术语已进入领域本体”；API `ontologyNodeIds=[1104]`；库中 `term_ontology_link(197,1104)`、`ontology_node_1104.frozen=1`；截图 `terms-to-ontology.png` |
| 本体节点列表与来源 | `/terms`→“领域本体节点”；点击节点 #1 看来源 | **失败** | 节点数 1103→1105；但 L0 节点“语义角色”列显示字符串 `null`，来源面板仅“本体层级/人工修订”；见 P1-2、P2-4；截图 `ontology-source-panel.png` |
| 领域本体统计 / 搜索 / 层级筛选 | `/task-ontology` 查看 6 个 KPI；搜索 `1.1.1`；筛选 L3 | 通过（P2-6 UI 截断） | API `/domain-ontology/stats`：tasks=900、TASK_SUBTASK=836、TASK_FOUNDATION=1576、coveredInstances=132、checks=1286、avgCoverage=0.118；搜索 16 条，L3 386 条；截图 `task-ontology-stats.png` |
| 任务树层级 / 详情 / 七要素核对 | 点击任务行看下级任务与挂接实例；点击“核对覆盖” | 通过 | 任务详情加载正常；Toast“七要素覆盖完整”；API `/domain-ontology/check` 返回 `conforms=true`；未知任务返回 `status=unknown_task`；截图 `task-ontology-check.png` |
| 重建入口 | 检查“重建任务本体”按钮存在与可点性 | 通过（未触发） | 按钮存在 1 个；按走查要求未点击，避免重算任务节点与映射 |
| 实例列表 / 搜索 / 文档筛选 / 分页 | `/instances` 查看 530 条；搜索“战术单位动员”；选文档筛选 | 通过 | API `/instances` total=530；搜索命中 2 条；文档筛选 ATP 3-20.15 返回 0 条并正确显示空状态；截图 `instances-list.png`、`instances-search.png`、`instances-doc-filter.png` |
| 实例详情 / 证据 / 多维来源 | 搜索并打开实例 #51（带文档来源） | **失败** | 来源面板显示 1 条证据，但“证据锚点（0）/暂无证据锚点”；字符起点 0 显示 `—`；见 P1-1、P2-5；截图 `instances-evidence-count-followup.png` |
| 实例编辑与关系回写 | 对实例 #1 人工修订，新增 `Rule / 1.1.2 / CV-1` 并保存 | 通过 | API 前后对比：`domains` 增加 Rule、`tasks` 增加 1.1.2、`views` 增加 CV-1；审计新增 `instance_patch`；随后已用 API 恢复原值；截图 `instances-edit-relations-followup.png` |
| 视图矩阵 / 语义网页签 | 在 `/instances` 内切换“视图矩阵”“语义网” | 通过 | 矩阵显示 52 视图；语义网显示 1816 节点/1412 边；无 console/page error；截图 `instances-matrix-tab.png`、`instances-graph-tab.png` |
| 重复候选扫描与决策 | “冲突与重复”查看 50 条；点“重新扫描”；对候选点“忽略” | 通过 | 扫描返回“530 个实例，新增 0 个候选”；候选 #49/#50 状态由 `pending`→`dismissed`；50 条候选 `evidence_overlap` 全为 1，无 0 重叠噪声；截图 `instances-duplicates-before.png`、`instances-duplicate-decision-followup.png` |
| 错误提示 | API 校验未知任务与不存在实例 | 通过 | `POST /domain-ontology/check` 返回 `status=unknown_task`；`GET /instances/999999` 返回 404、`code=40400`、“实例不存在” |
| 控制台 / 页面异常 | 全流程监听 console error 与 pageerror | 通过 | `browser-log.json` 中 `consoleErrors=[]`、`pageErrors=[]` |

---

## 三、问题清单

### P1-1 实例证据链前端解析错误，证据显示为 0

- **编号**：P1-1
- **严重级别**：P1
- **复现步骤**：
  1. 打开 `/instances`
  2. 搜索“第1.1条执行战术单位动员”
  3. 点击第二条（实例 #51，带 ADRP 文档来源）
  4. 查看右侧“证据锚点”区域
- **实际表现**：标题显示“证据锚点（0）”，正文显示“暂无证据锚点”；但同一页“多维数据来源”里显示“证据锚点 1”。
- **期望表现**：显示“证据锚点（1）”并列出引文、页码、字符范围。
- **证据**：
  - API `GET /api/v1/instances/51/evidence` 返回数组，长度 1（`id=1, pageNo=3, charStart=0, charEnd=48`）
  - 截图：`frontend/.e2e-shots/walkthrough-governance/instances-evidence-count-followup.png`
  - 日志：`browser-followup-log.json` 的 `EVIDENCE_COUNT_CHECK`
- **建议修复位置**：`frontend/src/pages/Instances.tsx` 第 47–50、103、250–263 行。前端 `useAsync` 期待 `{items:[]}`，但后端 `/instances/{id}/evidence` 返回裸数组（`backend/app/api/v1/instances.py` 第 117–121 行）。建议统一为分页信封或前端兼容数组。

### P1-2 多维来源维度覆盖不完整，未满足“文档/版本/段落/证据/通道/置信度/人工修订/本体锚点/术语对齐”全链路要求

- **编号**：P1-2
- **严重级别**：P1
- **复现步骤**：
  1. 对术语 #196 执行修订与确认发布（库中已有 `term_edit`、`term_confirm` 审计）
  2. 打开该术语的“来源”面板
  3. 分别打开本体 #1、#1105 的“来源”面板，以及实例 #51 的“来源”面板，对比维度
- **实际表现**：
  - 术语 #196 来源维度仅：`术语来源`、`本体归属`；没有 `人工修订`，也没有文档/版本/段落维度
  - 本体 #1 来源维度仅：`本体层级`、`人工修订`；没有文档/版本/段落/证据/抽取通道/置信度/术语对齐
  - 实例 #51 来源维度为：`来源文档`、`文档版本`、`抽取通道`、`抽取模型`、`证据锚点`、`本体锚点`；没有显式 `段落`，也没有 `术语对齐`
- **期望表现**：三类知识对象均按统一维度契约展示来源；有值时展示真实锚点，无值时显式标注“无”，不能静默缺失。尤其术语确认/修订审计应进入术语来源面板。
- **证据**：
  - `GET /provenance/terms/196` → `sources` 仅 2 条
  - `GET /provenance/ontology/1` → `sources` 仅 4 条
  - `GET /provenance/instances/51` → 6 条、6 类维度
  - 截图：`terms-source-panel.png`、`ontology-source-panel.png`、`instances-evidence-count-followup.png`
- **建议修复位置**：`backend/app/domain/services/provenance_service.py`。`term_sources()` 未查询 `audit_log`；`ontology_sources()` 未聚合来源文档/版本/证据/抽取通道/术语对齐；`instance_sources()` 未输出段落号和术语对齐；前端 `SourcePanel.tsx` 可增加“无来源/不适用”占位以保持维度一致。

### P1-3 术语候选页在分页第 2 页时切换过来会显示空列表，阻断修订/确认

- **编号**：P1-3
- **严重级别**：P1
- **复现步骤**：
  1. `/terms` 保持每页 20 条，点击“下一页”进入第 2 页
  2. 点击“待确认候选”页签
  3. 观察候选数量与列表
- **实际表现**：页头显示“待人工确认的抽取候选（1）”，但表格为空并显示“暂无术语”；必须手动点“上一页”回到第 1 页才能看到唯一候选，进而修订/确认。
- **期望表现**：切换页签应重置 `termPage=1`，候选列表应直接可见。
- **证据**：
  - `browser-log.json`：`TERMS_CANDIDATE_LIST` → `rowCount=0`，但页面文案含“待人工确认的抽取候选（1）”
  - 补测中先把每页条数设为 100，候选行 `rowCount=1`
  - 截图：`terms-candidate-list.png`
- **建议修复位置**：`frontend/src/pages/Terms.tsx` 第 94–97 行，切换 tab 时同时 `setTermPage(1)`；分页大小/筛选条件变更同理。

### P2-4 本体节点“语义角色”列把数据库 null 渲染成字符串 `null`

- **编号**：P2-4
- **严重级别**：P2
- **复现步骤**：`/terms` → “领域本体节点”，查看前 12 个 L0 节点的“语义角色”列
- **实际表现**：显示为 `null`
- **期望表现**：显示 `—` 或“未定义”
- **证据**：
  - 截图：`ontology-source-panel.png`
  - API `/ontology/nodes?id=1` 原始字段 `semantic_role: null`
  - 库中 12/1105 个本体节点 `semantic_role IS NULL`
- **建议修复位置**：`frontend/src/pages/Terms.tsx` 第 214 行，先判断 `Array.isArray(n.semantic_role)`，否则显示 `—`。

### P2-5 证据字符起点 0 被显示成 `—`

- **编号**：P2-5
- **严重级别**：P2
- **复现步骤**：打开实例 #51，查看“多维数据来源”中的“证据锚点”行
- **实际表现**：`P3 · 字符 —–48`
- **期望表现**：`P3 · 字符 0–48`
- **证据**：截图 `instances-evidence-count-followup.png`；API 返回 `charStart=0`
- **建议修复位置**：`backend/app/domain/services/provenance_service.py` 第 108 行使用 `e.get('char_start') or '—'`，0 被当作假值；改为 `is not None` 判断。

### P2-6 领域本体 KPI “L1/L2/L3” 文本被截断

- **编号**：P2-6
- **严重级别**：P2
- **复现步骤**：打开 `/task-ontology`，查看第 5 个 KPI 卡片
- **实际表现**：页面显示 `63/267/38`，最后一位 `6` 被截断；DOM 检测 `scrollWidth=203 > clientWidth=162`
- **期望表现**：完整显示 `63/267/386`
- **证据**：截图 `task-ontology-stats.png`；`browser-log.json` 的 `clipped` 记录
- **建议修复位置**：`frontend/src/components/ui.tsx` 的 `.stat-value` 样式，或将该 KPI 拆成三张卡片/缩小字号。

---

## 四、真实数据打通结论

1. **术语确认链路真实回写，已验证**：候选 #196 经浏览器“修订→确认发布”后，库中 `term.workflow_status` 从 `candidate` 变为 `confirmed`，`confirmed_by=1`、`confirmed_at` 有值；新建 `ontology_node #1105`（`frozen=1`）；新增 `term_ontology_link(196,1105)`。API `/terms?search=能力` 同步返回 `ontologyNodeIds=[1105]`。

2. **术语转本体链路真实回写，已验证**：未归属术语 #197 点击“进本体”后，库中新增 `term_ontology_link(197,1104)` 与 `ontology_node #1104`（`frozen=1`），API 同步返回 `ontologyNodeIds=[1104]`。

3. **实例编辑真实回写详情与关联关系，已验证**：浏览器对实例 #1 修订后，API `/instances/1` 中 `domains` 增加 `Rule`、`tasks` 增加 `1.1.2`、`views` 增加 `CV-1`；库中 `instance_domain`、`instance_task`、`instance_view` 同步变化；审计新增 `instance_patch`。走查后已恢复为原始值。

4. **重复检测不是全库噪声，已验证**：50 条候选的 `evidence_overlap` 均为 1；抽查候选 #50（实例 50 ↔ 100）共享证据 #125，引文为“ART 1.5.3 OCCUPY AND ESTABLISH A BATTLE OR DEFENSIVE”，P28。重新扫描 530 个实例后 `newCandidates=0`，说明现有候选由证据重叠收敛，不是无差别同名噪声。单项“忽略”决策真实写入 `status=dismissed`、`decided_by=1`。

5. **领域本体统计与真实库一致**：900 任务、836 条 TASK_SUBTASK、1576 条 TASK_FOUNDATION、132 个已挂接实例、1286 次核对，均与 `/domain-ontology/stats` 和库表计数一致。重建入口存在但未触发，避免影响真实任务树。

6. **语义约束“节点/关系都是实例数据”在治理页内成立，但来源面板表达不完整**：术语/实例/本体的写操作都回写到 `term`、`ontology_node`、`instance` 及关联表，并经审计；但 P1-2 所述来源维度缺失，导致用户无法从来源面板完整追溯“文档→版本→段落→证据→抽取通道→置信度→人工修订→本体锚点→术语对齐”。

7. **无控制台异常**：全流程 `consoleErrors=[]`、`pageErrors=[]`；分页、搜索、空状态、错误提示（409/404/unknown_task）均按结构化错误处理。

---

## 五、其他建议

- 修复优先级建议：先修 P1-1（证据链不可见）和 P1-3（候选工作流被分页阻断），再统一来源维度契约（P1-2）；P2 问题可随下次 UI 走查一并处理。
- 为 `/instances/{id}/evidence` 的响应结构增加前后端契约测试，避免“数组 vs 分页信封”再次回归。
- 定义统一的 `ProvenanceDimension` 枚举（9 个维度），后端保证每条对象返回全部维度键，值为空时返回 `null`/空数组，前端显式显示“无/不适用”。
- 所有页签、筛选、分页组件统一“变更后重置页码”规则，并加一条 E2E 断言：第 2 页切换页签后必须回到第 1 页。
- 任务本体重建属于高影响操作，建议增加二次确认文案的预览信息（即将重算的节点数/边数），并记录重建前后差异，便于回滚评估。
- 本次在真实库留下了 2 条测试术语和 2 个本体节点，以及 2 条重复候选决策。若这些不是期望保留的验收数据，请在测试环境重置后再做正式演示。

### 假设、待补数据与置信度

- **假设**：`admin` 的 `max_clearance=3` 可见全部有效数据；4 条软删术语按业务设计不计入 API 列表（195 总数 / 191 可见）。
- **假设**：为验证写回而新增的术语/节点和实例编辑属于可接受的验收测试副作用；已尽量恢复实例原值。
- **待补数据**：4 条软删术语的业务原因；“来源面板是否必须对每条对象展示全部 9 个维度（无值也要占位）”的产品确认；重复候选业务上选择 `dismiss` 还是 `resolve` 的裁决规范。
- **置信度**：写回链路、证据计数错误、分页切换问题、UI 截断问题的置信度高（有数据库与 API 双重证据）；来源维度“应全覆盖”的判断置信度中高，依据是你反复强调的语义约束，若产品定义改为“仅展示存在维度”，则 P1-2 需降级为体验优化。
- **失效条件**：若前端/后端 API 结构在本次走查后变更，或登录用户密级不是 3，则部分数量与可见性结论需重新校验。
