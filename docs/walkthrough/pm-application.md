# 知识应用线走查报告

> 走查人：梁策（产品经理）｜走查时间：2026-12-21 20:50–21:10（本地）｜数据快照：`backend/data/kg_real.db`（真实库，`/api/v1/health`：`document=7 / instance=530 / audit_log=1260→1338`）
> 走查方式：真实浏览器（Playwright + Chromium headless，1680×1050）+ 真实后端 API 双向核对。**未修改产品代码，未清空/删除业务数据**；为验证回写所做的临时写入已全部还原（`graph/edits`、`views/SV-1/edits`、`bindings` 均为空，实例 #11/#101 字段名与值已复原）。
> 证据目录：`frontend/.e2e-shots/walkthrough-application/`（截图）、`frontend/scripts/walkthrough/*.log`（脚本日志）。

## 一、走查范围与环境

| 项目 | 内容 |
|---|---|
| 前端 | http://127.0.0.1:5173 ，登录 `/login` → `.demo-account` → `button[type=submit]` |
| 后端 | http://127.0.0.1:8765 ，`/api/v1/health` 健康 |
| 数据 | `kg_real.db`：7 文档 / 530 实例 / 1103 本体节点 / 191 术语节点（API 口径）/ 120 任务节点 / 2052 关系（maxNodes=1000 全量口径） |
| 负责菜单 | 知识大脑 `/`；视图（DoDAF，无前端入口，走 API）；影响分析与交付 `/impact`；上线验收 `/acceptance` |
| 脚本 | `api-baseline.mjs`、`api-deep.mjs`、`brain-walkthrough.mjs`、`graph-edit-check.mjs`、`edit-violation-probe.mjs`、`validation-matrix.mjs`、`view-binding-check.mjs`、`impact-acceptance-check.mjs` |

> 说明：走查期间团队其他成员并行写入，部分计数（术语 191→192→193、段4 对齐 0→1、门禁 5/7→6/7、审计日志 1260→1338）在区间内变化。下文结论以**结构性缺陷**为主，计数均标注快照口径。

## 二、功能点验证结果

| # | 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|---|
| 1 | 服务与真实数据加载 | `/health` + 浏览器登录进入 `/` | **通过** | health 返回 `status healthy / db ok`；首屏 `networkidle`+SVG 就绪 1.48s / 2.60s（两次） |
| 2 | 5 种图谱模式 | 依次点击星图地形 / 力导向 / 分簇社区 / 同心圆 / 环形弦图 | **通过** | 5 模式均切换成功，节点 150、关系 455；环形弦图渲染 455 条 path；`brain-02-mode-1.png`、`brain-02-mode-4.png`；无 console 错误 |
| 3 | 左侧类型 / 领域筛选 | 关闭“基础本体”；点“陆域”领域 | **通过（有口径问题见 P1-2）** | 类型关闭后仍展示 150（top150 重算）；领域筛选关系由 455→148；`brain-03/04` |
| 4 | 条令筛选 | 点“ATP 3-21.21（297）” | **失败** | 网络响应 `documentId=3` 仅返回 200 个实例（前端 `maxNodes=200` 截断）；`api-baseline.log:5`、`api-deep.log:2`、`brain-05-doc-filter.png` |
| 5 | 关键词搜索 / 空状态 | 输入“机动”；输入不存在词 | **部分通过** | 命中 39 节点；空结果 0 节点但无空状态引导文案；`brain-06-empty-search.png` |
| 6 | 聚焦邻域 0/1/2 跳 | 选中实例“实施战术部署”→1跳→2跳→全部 | **部分通过** | 1跳 9 节点（关系链正确），2跳 149/150（几乎不裁剪）；底栏关系数仍显示 455（未随聚焦过滤）；`brain-07/08` |
| 7 | 命中热区 | 对 4 个带标签节点按 `.sit-hit` 中心点击 | **通过** | 4/4 选中目标节点；`brain-09-hit-zone.png` |
| 8 | 缩放 / 平移 / 复位 | 工具栏＋/−、滚轮、空白拖拽、复位 | **通过** | 100%→118%→132%；transform 随拖拽变化，复位回 `translate(0 0) scale(1)`；无 console 错误；`brain-10-zoom-pan.png` |
| 9 | 节点画像 | 点本体节点 Activity、实例节点“实施战术部署” | **失败** | 画像/仪表/关联要素正常渲染，但“多维数据来源”面板从未渲染，且错误显示“任务节点来源见领域本体页”；REF 号恒为空；`probe-profile.png`、`brain-07` |
| 10 | 节点编辑→校核→回写 | 编辑模式改名并保存 | **失败** | 42200「实例数据校核未通过（206 项）」；28 项 V9 error 阻断；`edit-03-validation-report.png`、`edit-violation-probe.log` |
| 11 | 校核规则 V1~V11 | 构造必失败载荷逐条触发 | **部分通过** | V1/V2/V3/V4/V5/V6/V9/V10 均正确拦截；V8 警告正常；**V11 在真实数据下不触发**（见 P1-7）；`validation-matrix.log` |
| 12 | 视图投影 / 编辑 / 绑定 | API 遍历 52 视图；SV-1 绑定→编辑→回写→还原 | **通过（API 层）** | 52/52 投影 200、无空数据；呈现形式分布 stats1/table8/network8/tree2/timeline4/matrix13/er2/org2/flow3/state6/sequence3；SV-1 `n1`→实例#11 改名回写成功并还原；`api-deep.log`、`view-binding-check.log` |
| 13 | 视图前端入口 | 访问 `/views`、`/graph` | **失败** | 均重定向到 `/`；无导航项；`App.tsx`/`Layout.tsx` 无路由 |
| 14 | 影响分析 | 选实例#1，深度2，点击“分析影响” | **通过（实例路径）** | 波及实例 500 / 视图 14 / 节点 9；14 个 badge、9 行表格；耗时 64ms；`impact-02-result.png` |
| 15 | 影响分析异常提示 | 目标类型选“本体节点” | **失败** | 400「targetType 须为 instance/view/ontology_node」；前端传 `node`；`impact-acceptance-check.log` |
| 16 | 裁剪包预览 / 列表 / 导出 | 点“知识包交付”→预览范围 | **部分通过** | 预览返回 500 实例 / 193 术语；列表 API 有 10 条但 UI 显示 0；55 条警告平铺无折叠；`impact-03-subsets.png` |
| 17 | 上线验收报告与阶段 | 进入 `/acceptance` | **通过（数据未达标）** | 门禁 NO-GO 6/7；未过项：四维归属完整率 132/530=25%；八段进度 8 行完整；`acceptance-01-report.png` |
| 18 | 性能与稳定性 | 全流程观察加载、切换、缩放、保存 | **通过** | 图谱 API 145–187ms；页面首屏 <3s；150 节点/455 边无可见卡顿；仅错误测试产生 1 条预期 400，其余 console 错误 0 |

## 三、问题清单

### P0（阻断上线）

#### P0-1 知识大脑节点编辑在真实数据下**完全无法保存**
- **复现步骤**：`/` → 点“编辑图谱” → 点左侧高频要素任一实例 → 在编辑面板改名 → 点“保存校核”。
- **实际表现**：Toast「实例数据校核未通过（206 项）」；API 返回 `42200`，`data.violations` 共 206 项（178 warning + **28 error**），其中 28 项均为 V9「同一主名「X」绑定到不同实例，存在一致性冲突」；校核报告弹窗以 `.modal-backdrop` 覆盖页面，无法继续保存。改名、改关系、增删节点全部不可用。
- **期望表现**：对单个节点的一次改名应通过校核并回写实例；已有的历史重名数据不应阻断无关编辑。
- **证据**：`edit-03-validation-report.png`；`edit-violation-probe` 输出 `{"code":42200,"byRule":{"V8":178,"V9":28}}`；`graph-edit-check.log`；SQLite 查询显示 **60 组重名实例**（如“战斗力”140 条、“目标”128 条）。
- **根因**：`useGraphEdits.save()` 把当前视图的**全量 150 节点**提交；`view_edit_validation.py:281` 的 V9 对批次内同名不同对象直接判 error。真实库存在大量同名实例，必然触发。对照实验：仅提交 `i:11` 单节点的最小载荷保存返回 200，`dataSync.nodesWritten` 命中并成功回写（`api-writeback-check.log`），证明后端回写能力正常，**问题在提交范围与历史数据冲突判定**。
- **建议修复位置**：`frontend/src/components/graphNode/useGraphEdits.ts:156-175`（改为只提交 diff）；`backend/app/domain/services/view_edit_validation.py:272-294`（V9 重名对“未变更节点”降级为 warning，或拆出独立的数据治理任务）；校核报告弹窗支持关闭后继续操作。

### P1（严重，影响核心链路可信度）

#### P1-2 条令筛选数量与真实数据不一致，图谱口径混乱
- **复现**：左侧点“ATP 3-21.21…297”→ 网络请求 `/graph?maxNodes=200&showWeak=false&documentId=3` 只返回 200 个实例（差 97）；HUD 显示“条令文档 004 / 知识实例 132 / 语义关系 2435”，而 `/health` 为 7 文档 / 530 实例。API 用 `maxNodes=1000` 时，ATP 297、ADRP 177 全部返回，另有 56 实例无文档归属。
- **期望**：筛选后实例数与文档声明一致；HUD 明确区分“总实例数 530”与“四维完整 132”，文档数区分“7 份导入文档”与“2 份有实例文档”。
- **证据**：`api-baseline.log:1-6`、`api-deep.log:1-3`、`brain-walkthrough.log` FILTER_DOC、`brain-05-doc-filter.png`。
- **修复位置**：`frontend/src/pages/Situation.tsx:65-68`（`maxNodes` 提到 ≥530 或按 documentId 动态放大）；`:287-289` 与 `:321-324`（HUD 口径）；`graph_repo.py:84-93`（`maxNodes` 语义应明确为“实例上限”并在响应中回传 `truncated`）。

#### P1-3 节点画像“多维来源”面板从不渲染
- **复现**：点任意本体/实例节点 → 右侧底部始终显示“任务节点来源见「领域本体」页”，`SourcePanel` DOM 数 0；“实体详情 N 字段 · REF #”的编号恒为空。
- **期望**：本体/实例/术语节点应展示证据、术语、本体、文档等多维来源（任务节点才提示去领域本体页）。
- **证据**：`probe-dom` 输出 `sourcePanel:0`；`probe-profile.png`、`brain-07-focus1.png`（实例节点选中仍显示任务提示）；代码 `Situation.tsx:98-100` 的 `baseNodes` 映射只保留 `id/label/kind/group`，`:202-204` 从 `selectedNode.refId` 取 `srcId` 必为 `null`。
- **修复位置**：`Situation.tsx` 保留 `refId`（从 `filtered.nodes` 查）并修正 `srcId` 来源。

#### P1-4 52 视图矩阵与全要素语义网页面“代码在、入口无”
- **复现**：访问 `/views`、`/graph` 均被 `*` 通配重定向到 `/`；左侧导航无“视图矩阵/语义网”入口。
- **期望**：用户可从界面进入 52 视图投影与编辑；若产品决策是合并入口，应在现有页面提供可发现入口。
- **证据**：`App.tsx:26-40` 未注册 `/views`、`/graph`；`Layout.tsx:16-42` 无对应导航；浏览器实测 `URL_AFTER_VIEWS=/`、`URL_AFTER_GRAPH=/`。API 层 52 视图投影全部可用（见功能点 12），说明是**前端入口缺失而非后端能力缺失**。
- **修复位置**：`App.tsx`、`Layout.tsx`。

#### P1-5 影响分析“本体节点”目标类型枚举不匹配
- **复现**：`/impact` → 目标类型选“本体节点” → 输入编号 → 分析。
- **实际**：400，`targetType 须为 instance/view/ontology_node`；前端下拉 value 为 `node`。
- **期望**：选择后能正常分析（或前端隐藏不可用选项）。
- **证据**：`impact-acceptance-check.log` IMPACT_ERROR / BAD_RESPONSES。
- **修复位置**：`frontend/src/pages/Impact.tsx:62`（value 改 `ontology_node`）；或后端 `impact_service.analyze` 兼容别名。

#### P1-6 裁剪包列表 API 有数据、UI 恒为 0
- **复现**：`/impact` → “知识包交付”。
- **实际**：UI 显示“知识包列表（0）/ 暂无知识包”；API `/api/v1/subsets` 返回 10 条（`id=10,9,8…`）。
- **期望**：显示真实裁剪包，并可导出。
- **证据**：`api-baseline.log:18` 与 `impact-03-subsets.png`。
- **根因**：后端返回裸数组，前端 `SubsetPanel.tsx:42` 读 `list.data?.items`（类型声明 `Paged<Subset>`）。
- **修复位置**：`backend/app/api/v1/subsets.py:37-40` 统一返回 `{items,total}`，或前端兼容数组。

#### P1-7 V11 跨版本一致性校核在真实数据上永久失效
- **复现**：构造同版本同名实例 `i:101`（“执行着陆区操作”，库中 label_en 与 `i:102` 不同）提交不同 `labelEn` 的编辑。
- **实际**：响应 violations 只有 V8/V9，**无 V11**；检查 `document` 表 7 条记录 `revision_no` 全为 NULL，`view_edit_validation.py:326` 使用 `d.revision_no=:rn`，SQL 中 `= NULL` 永不成立。
- **期望**：同 doc_no + 同 revision（含空版本）下同名实例属性不一致时应告警。
- **证据**：`validation-matrix.mjs` V11 case；SQLite `SELECT id,doc_no,revision_no FROM document` 全 NULL。
- **修复位置**：`view_edit_validation.py:322-328`，改用 `IS :rn` 或 `COALESCE` 比较。

#### P1-8 上线验收门禁未通过，且结果随并发写入波动
- **复现**：进入 `/acceptance`。
- **实际**：NO-GO；走查初快照 5/7（段4 术语对齐=0），末快照 6/7（段4=1），稳定未过项为“四维归属完整率 132/530=25%”（阈值 ≥95%）。
- **期望**：交付前门禁 GO；或至少结果来自稳定快照并可解释口径。
- **证据**：`api-baseline.log:19-20`、`acceptance-01-report.png`。
- **建议**：将四维归属补齐列为上线前置任务；门禁报告固化数据快照时间与口径，避免多人并行写入时结论跳变。

### P2（体验/口径问题）

| 编号 | 问题 | 复现 / 实际 | 证据 | 建议修复位置 |
|---|---|---|---|---|
| P2-9 | 聚焦邻域关系数口径错误 | 1 跳时画布仅 9 节点，底栏仍显示“455 关系”（全量边数），与实际绘制边不符 | `brain-07-focus1.png`、`brain-walkthrough.log` FOCUS | `Situation.tsx:479-480` 按 `focusIds` 过滤后计数 |
| P2-10 | 2 跳聚焦几乎不裁剪 | 选中实例后 2 跳显示 149/150 节点（枢纽本体节点连通全网），失去“聚焦”意义 | `brain-walkthrough.log` FOCUS；`api-deep.log` SUBGRAPH hops=2 返回 1041 节点 | 提供关系类型/权重过滤或“仅实例邻域”开关；`graph_repo.py:153-194` 的子图同样需防枢纽爆炸 |
| P2-11 | 搜索空状态无引导 | 输入不存在关键词后仅“0 节点/0 关系”，无“未找到实体，试试…”提示 | `brain-06-empty-search.png` | `Situation.tsx:418-484` 增加空态覆盖层 |
| P2-12 | 校核失败 Toast 把警告计入错误 | Toast“未通过（206 项）”，实际阻断 28 error、178 warning；弹窗内已分开显示 | `edit-violation-probe` RESP | `useGraphEdits.ts` / `core/errors.py` 错误消息拆分 error/warning 计数 |
| P2-13 | 裁剪包预览警告无折叠、口径冲突 | 55 条“实例 N 无证据锚点”平铺；同时 `evidenceCount=500`，两者口径未说明 | `impact-03-subsets.png`、SUBSET_PREVIEW_UI | `SubsetPanel.tsx:67-72`、`subset_service.preview` 明确 evidenceCount 定义并折叠 warnings |
| P2-14 | 影响分析“视图”目标无下拉 | 视图标识为 `AV-1`/`CV-1` 等字符串，UI 要求输入数字编号；用户无法选择 | `Impact.tsx:76-80`、`/views` 返回 52 个 code | 改为视图下拉（按 code）并在后端按 code 解析 |
| P2-15 | 运行态势指标显示英文 key | 数据质量卡片直接展示 `evidenceAnchorRate`、`gatePassRate` 等原始键名 | `probe-home.png` | `Situation.tsx:571-578` 增加中文标签映射 |
| P2-16 | 编辑保存失败弹窗遮挡且无恢复路径提示 | 校验失败后 `.modal-backdrop` 覆盖全页，用户只能手动点“×”才回到编辑 | `edit-03-validation-report.png` | `ValidationReportHost.tsx` 支持 ESC/点击外部关闭并保留编辑态 |

## 四、真实数据打通结论

1. **后端数据链路是打通的**：全量真实库返回 530 实例 / 1103 本体 / 120 任务 / 191 术语 / 2052 关系；按文档筛选在提高 `maxNodes` 后 297+177 全部返回且无跨文档实例；52 个 DoDAF 视图投影全部 200 且呈现形式分布符合 11 类渲染；V1~V6/V8~V10 校核可触发；`binding → edits → 实例字段回写 → reset/unbind` 闭环在 API 层验证成功并已还原；影响分析与裁剪包 API 在真实数据上返回结果。
2. **前端应用链路存在 5 个断点**：条令筛选被前端 `maxNodes=200` 截断（P1-2）；画像来源面板因 `refId` 丢失永不渲染（P1-3）；节点编辑因全量提交触发历史重名冲突而 100% 保存失败（P0-1）；视图/语义网页面无路由入口（P1-4）；裁剪包列表因响应结构不匹配恒空（P1-6）。
3. **数据与门禁现状**：上线验收 NO-GO，稳定未过项为四维归属完整率 25%（132/530）；库中 60 组重名实例既是 V9 阻断源，也是数据治理待办。
4. **可用性结论**：图谱在 150 显示节点 / 455 边规模下切换、缩放、平移、命中热区均正常（首屏 <3s，API 145–187ms，无 console 错误）；但在“按条令精准查看全量实例”和“编辑真正入库”这两个核心价值点上不可用。**当前状态不建议交付客户上线**；按 P0-1 → P1-2/3/4/5/6/7 → P2 顺序修复后，用同一组脚本回归即可。

## 五、其他建议

1. **编辑提交改为 diff**：`useGraphEdits` 只发送本轮变更的节点/边；V9 一致性校验针对变更集 + 提供“历史重复主名”治理看板，避免存量数据问题阻塞日常编辑。
2. **统一数据口径字典**：文档总数（7）/有实例文档（2）/实例总数（530）/四维完整（132）/图谱显示上限（150 节点、maxNodes 200）应在 HUD 与 API 响应中各有明确字段，避免“004 文档、132 实例”这类误导。
3. **补齐回归脚本到 CI**：本次 8 个脚本可作为“知识应用线”E2E 套件；建议将 P0-1（保存成功断言）、P1-2（条令筛选数一致）、P1-6（列表非空）设为强断言，其余为告警。
4. **并发走查隔离**：多人并行写入会导致术语数、门禁结果漂移；建议走查前打数据库快照、走查后对比差异，或在独立副本库上执行写类验证。
5. **空状态与错误文案**：所有筛选/搜索无结果时给出可操作建议；错误 Toast 区分“阻断项/警告项”，并保留“查看报告”入口。
6. **合规提示**：裁剪包导出按密级二次裁剪并写审计的链路在 API 层可见，但前端导出为浏览器本地 Blob 下载，建议在客户部署前由安全/合规团队复核导出文件落盘、审计留痕与密级标识是否满足要求。

---
**关键假设与待补数据**：
- 术语节点数在走查窗口由 191→193，系并行写入；报告以结构性结论为准，精确数值需以最终冻结快照复测。
- “1547 关系”是任务下发时的基线描述；本次全量 API 口径为 2052（含任务/本体/术语/实例全部边），不同口径需在交付说明中统一。
- DODAF 视图无前端入口，故 52 视图仅完成 API 层验证；若客户要求界面可达，需补充前端走查。
- P0-1 的修复涉及校核规则容忍度，属产品策略决策：建议“存量重复降级为警告 + 新重复阻断”，需业务方确认后实施。
