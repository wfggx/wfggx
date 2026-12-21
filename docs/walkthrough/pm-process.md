# 知识加工线走查报告

## 一、走查范围与环境

- **项目**：`doctrine-kg-platform`
- **前端**：`http://127.0.0.1:5173`（浏览器 1600×1000，Playwright headless Chromium）
- **后端**：`http://127.0.0.1:8765`，健康接口 `/api/v1/health` 返回 `code=0, status=healthy, db=ok`
- **真实库**：`backend/data/kg_real.db`（未使用 `kg.db`，未清库、未删原数据）
- **登录**：前端 `.demo-account` 快捷登录；API `POST /api/v1/auth/login`（`admin` / `Admin@12345`）
- **走查菜单**：文档管理 `/documents`、要素加工 `/extraction`、术语对齐 `/alignment`

**基线数据快照（走查开始时）**：`document=7`（其中有效 4、软删 3）、`paragraph=38673`、`translation=900`、`term=195`、`instance=530`、`ontology_node=1103`、`instance_relation=1547`、`audit_log=1260`、`extraction_job=22`、`extraction_result=2625`、`term_alignment_candidate=2748`。

> 说明：走查期间有其他队友在并行操作同一真实库，`term`、`ontology_node`、`audit_log`、`term_alignment_candidate` 等计数在结束后发生变化。本报告对所有写操作单独列出，避免把并发写入误判为产品缺陷。

**临时脚本与证据**（均写入指定目录，未改产品源码）：
- `frontend/scripts/walkthrough/pm-process-api-check.py`
- `frontend/scripts/walkthrough/pm-process-browser-check.mjs`
- `frontend/scripts/walkthrough/pm-relation-check.mjs`
- `frontend/scripts/walkthrough/pm-parse-check.mjs`
- `frontend/scripts/walkthrough/pm-api-results.json`
- `frontend/scripts/walkthrough/pm-browser-results.json`
- `frontend/scripts/walkthrough/pm-relation-results.json`
- `frontend/scripts/walkthrough/pm-parse-results.json`
- 截图：`frontend/.e2e-shots/walkthrough-process/`

---

## 二、功能点验证结果

| 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|
| 文档列表（含译文列） | 打开 `/documents`，查看列表、表头、译文徽标与分页 | **通过（有展示瑕疵）** | UI 4 行，表头 `标题/文号/密级/页数/译文/操作`，分页 `共 4 条 · 第 1/1 页`；译文徽标 3 个 `300 段`；API `/documents?page=1&limit=100` 返回 `total=4`；库内有效 4、软删 3。截图 `01-documents-list.png` |
| 文档详情 | 调 `GET /documents/1` | **失败** | 列表返回 `translationCount=300`，详情返回 `translationCount=0`，库中 `translation where document_id=1` = 300。见问题 P1-01 |
| 上传 | 空文件点击导入；再选 `walkthrough.md` 点击导入 | **通过** | 空文件 toast `请选择文件`；非法扩展名 toast `暂不支持 .md 格式，支持：TXT / PDF / Word(.docx) / Excel(.xlsx)`；API 400。截图 `02-documents-upload-error.png` |
| 解析 | 点击文档 1 的「解析」按钮 | **通过（有告警吞没问题）** | API 200，返回 `paragraphCount=2351`，但 `warnings=["该版本已有下游证据/对齐数据，跳过重解析以保护证据锚点（幂等返回）"]`；UI toast 仅显示 `解析完成`。见问题 P1-06。截图 `14-documents-parse-toast.png` |
| 段落浏览 | 点开文档 1，查看段落列表 | **通过（分页缺失）** | UI 渲染 50 段，API `total=2351`，无 `.pager` 控件。截图 `03-documents-paragraphs.png` |
| 管理属性 | 切换「管理属性」，保存当前标题（同值） | **通过** | 6 个输入框；审计 `1302 patch_attributes document 1`；库内标题未变。截图 `04-documents-attributes.png` |
| 译文管理 | 切换「译文管理」，对首条 draft 点「保存并批准」 | **通过（审计缺失）** | 库内 doc1 译文 `approved` 由 1→2、`draft` 由 299→298；但 `audit_log` 无对应写记录。见问题 P1-02。截图 `05-documents-translations.png` |
| 逐段对照 | 切换「逐段对照」，核对首段原文/译文 | **通过（分页缺失）** | UI 首段 `02 October 2015 ADRP 1-03 1-1` 与译文一致，渲染 200 行；API `total=2351`；第 12 页首段 `paraId=2201` 返回 `translationId=null, status=missing`，对齐逻辑正确。截图 `06-documents-compare.png` |
| 文档关系（空/错误） | 打开空状态；未选目标点「新增关系」 | **通过** | 空状态 `暂无文档关系…`；toast `请选择目标文档`。截图 `07-documents-relations.png`、`08-documents-delete-impact.png` |
| 文档关系（写入/回显） | API 新建临时关系→UI 查看→API 删除恢复 | **通过** | 新增返回 `id=1`；UI 显示 `出站 → 关联引用 ATP 3-21.21… 走查临时关系`；删除返回 `deleted:true`；当前有效关系 0。截图 `13-documents-relation-created.png` |
| 删除影响评估 | 点删除图标，只看弹窗后取消 | **通过** | 弹窗显示 `1 个版本 · 2351 段落 · 177 个知识实例 · 1466 条证据 · 0 条文档关系`；与当时库内一致；未点确认删除。截图 `08-documents-delete-impact.png` |
| 抽取作业发起/进度/结果 | 选择文档 1，启动抽取，等待完成 | **部分通过** | 新作业 `id=23`，10.9 秒完成；API `status=done, progress={total:2351,done:2351,failed:0,conforms:76}`；结果 API `total=213`；但 UI 结果仅 50 行、要素文本全为 `—`、进度面板从未出现。见问题 P0-01、P1-04、P1-05。截图 `09-extraction-results.png` |
| 术语/实例转换入口 | 抽取结果勾选 1 条；切到术语定向抽取选 2 个术语并运行 | **通过（入口）** | 按钮 `选中进术语（1）`、`全部进术语` 可用；术语抽取作业 `id=18` 完成，`candidateCount=3`，UI 显示 3 行候选；未点击「全部保存进知识实例」以免写实例。截图 `10-extraction-term-candidates.png` |
| 对齐候选列表/相似度 | 选文档 1，查看列表、分页、筛选 | **通过** | 列表 20 行，分页 `共 1810 条 · 第 1/91 页`，第 2 页首行序号 21；`match_type=new` 筛选后 500 条；置信度列显示 `需复核` 徽标。截图 `11-alignment-list.png` |
| 分析对齐 | 点击「分析对齐」 | **通过** | 新增 388 条候选（审计 `1319`），当前 doc1 候选总数 2198；说明服务按术语词典增量生成而非简单重复。 |
| 术语决策（采纳/拒绝） | 点首行「采纳」 | **通过（写回正确）** | 候选 `id=5626` 库中 `decision=approved`，审计 `1316 alignment_decision`；UI 徽标 `已采纳`。截图 `12-alignment-decision.png` |
| 术语决策（合并） | UI 查找合并按钮；API 提交 `decision=merge` | **失败** | UI 无合并按钮；API 400 `decision 只能是 accepted/approved/rejected`。见问题 P1-03 |
| 错误提示与边界 | 批量调用非法 ID/非法参数接口 | **通过** | 文档不存在 404、段落文档不存在 404、译文不存在 404、候选不存在 404、解析非法版本 400、非法扩展名 400、merge 400；`paragraphs?page=999999` 返回 200 空列表且 `total=2351`。详见 `pm-api-results.json` |
| 控制台/网络错误 | 全流程监听 console/pageerror/response | **通过** | `pageerror=0`；唯一 console error 为预期内的非法上传 400。详见 `pm-browser-results.json` |

---

## 三、问题清单

### P0-01｜抽取结果「要素文本」列 100% 显示为空占位

- **严重级别**：P0
- **复现步骤**：
  1. 打开 `/extraction`；
  2. 选择文档 `ADRP 1-03…`；
  3. 点击「启动抽取」，等待结果出现；
  4. 查看「要素文本」列。
- **实际表现**：50 行结果的要素文本全部为 `—`。API `/extraction/jobs/23/results?limit=5` 返回的每条 item 只有 `payload.label`（如 `ART 1.1.1 CONDUCT MOBILIZATION OF TACTICAL UNITS`），没有顶层 `label` 或 `text`。
- **期望表现**：要素文本列应显示 `payload.label`（或后端提供顶层 `label`），否则抽取结果不可读，复核与转化全部失去依据。
- **证据**：截图 `frontend/.e2e-shots/walkthrough-process/09-extraction-results.png`；`pm-api-results.json → job1_results_p1`；`pm-browser-results.json → EXTRACTION_RUN`。
- **建议修复位置**：`frontend/src/pages/Extraction.tsx:176` 改为 `r.payload?.label || r.label || r.text || '—'`；同步修正 `frontend/src/types/api.ts` 的 `ExtractionResult` 类型。或后端 `backend/app/schemas/extraction.py:ResultItem` 增加 `label` 别名从 `payload.label` 提升。

### P1-01｜文档详情接口译文计数恒为 0，与列表接口和库不一致

- **严重级别**：P1
- **复现步骤**：
  1. `GET /api/v1/documents?page=1&limit=100` 查看文档 1 的 `translationCount`；
  2. `GET /api/v1/documents/1` 查看同字段；
  3. 库内执行 `SELECT COUNT(*) FROM translation WHERE document_id=1`。
- **实际表现**：列表 `300`，详情 `0`，库内 `300`。
- **期望表现**：同一字段在所有接口一致为 300。
- **证据**：`pm-api-results.json → documents / doc1 / consistency.api_doc1_translation_count_vs_db = [0, 300]`。
- **建议修复位置**：`backend/app/infrastructure/repositories/document_repo.py:get_document()` 的 SQL 未带 `translation_count` 子查询，应复用 `list_documents()` 中的 `(SELECT COUNT(*) FROM translation t WHERE t.document_id=document.id) AS translation_count`。

### P1-02｜译文保存/批准写库但未写审计，违反"所有写操作强制审计"

- **严重级别**：P1
- **复现步骤**：
  1. `/documents` 打开文档 1 →「译文管理」；
  2. 对首条 `draft` 译文点「保存并批准」；
  3. 查 `translation` 表与 `audit_log` 表。
- **实际表现**：译文状态由 `draft` 变为 `approved`（库内 approved 1→2），但 `audit_log` 在对应时间窗只有 `patch_attributes`/`extraction_run` 等记录，没有 `translation_update` 或 `translation_approve`。
- **期望表现**：每次批准/修改生成审计记录，含 `before.status`、`after.status`、`after.translatedText`、操作人。
- **证据**：截图 `05-documents-translations.png`；库内 `translation status` 变更；`audit_log` 1302~1310 区间无译文审计；`backend/app/api/v1/capabilities.py:update_translation` 与 `approve_translation` 均无 `audit_service.record`。
- **建议修复位置**：`backend/app/api/v1/capabilities.py` 两个译文写接口，调用 `audit_service.record(... resource_type="translation", before/after ...)`。

### P1-03｜术语对齐缺少「合并」决策能力

- **严重级别**：P1
- **复现步骤**：
  1. 打开 `/alignment`，选择文档 1，查看任意候选行的操作列；
  2. 调用 `POST /api/v1/term-alignment/{id}/decision`，body `{"decision":"merge"}`。
- **实际表现**：UI 只有「采纳」「拒绝」两个按钮；API 返回 400 `decision 只能是 accepted/approved/rejected`。
- **期望表现**：按走查范围支持批准/拒绝/合并三类人工决策；合并需明确目标术语与冲突处理规则。
- **证据**：`pm-browser-results.json → ALIGN_DECISION.mergeButtonCount = 0`；`pm-api-results.json → error_cases.alignment_merge_decision = {status:400, message:"decision 只能是 accepted/approved/rejected"}`。
- **建议修复位置**：`backend/app/api/v1/alignment.py:DecisionBody/decide_alignment`、`backend/app/domain/services/alignment_service.py:decide`、`frontend/src/pages/Alignment.tsx` 操作列。需先定义合并的目标术语 ID 与 `review_decision` 写入规则。

### P1-04｜抽取进度面板不可达，用户只能看到"提交中…"

- **严重级别**：P1
- **复现步骤**：
  1. `/extraction` 选择文档 1，点「启动抽取」；
  2. 观察按钮与结果区约 10 秒；
  3. 调 `GET /extraction/jobs/23`。
- **实际表现**：按钮显示 `提交中…`，结果区仍是空状态；无 `已处理 N / M 段` 进度。`createJob` 是同步请求，返回时 `status=done`，前端轮询分支（`running`/`queued`）永远不会命中。
- **期望表现**：长耗时抽取应可见进度；或至少显示带耗时的明确提交态与预估。
- **证据**：`pm-browser-results.json → EXTRACTION_RUN.elapsedMs=10912, progressSeen` 仅捕获到空状态文本；`GET /extraction/jobs/23` 返回 `progress={total:2351,done:2351,failed:0,conforms:76}`。
- **建议修复位置**：`backend/app/api/v1/extraction.py:create_job` + `backend/app/domain/services/extraction_service.py:create_job` 改为返回 `queued` 并后台执行；若短期不改架构，至少在 `frontend/src/pages/Extraction.tsx:runJob` 显示 `已提交，正在处理（已等待 X 秒）` 的提交态。

### P1-05｜四个长列表均无分页，真实大数据下只能看到首屏

- **严重级别**：P1
- **复现步骤与实测值**：

  | 位置 | 操作 | UI 渲染 | API total | 分页控件 |
  |---|---|---:|---:|---|
  | 文档→段落浏览 | 点开文档 1 | 50 段 | 2351 | 无 |
  | 文档→译文管理 | 切到译文管理 | 50 条 | 300 | 无 |
  | 文档→逐段对照 | 切到逐段对照 | 200 段 | 2351 | 无 |
  | 要素加工→抽取结果 | 作业 23 完成后 | 50 条（标题写 `抽取结果（50）`） | 213 | 无 |

- **实际表现**：后端四个接口均支持 `page/limit`，前端只取默认第一页；用户无法到达第 201 段之后的对照行，也无法看到 2051 段中未生成译文的 `missing` 状态。
- **期望表现**：四个列表均提供 `Pagination`，标题显示总数而非当前页条数。
- **证据**：截图 `03/05/06/09-*.png`；`pm-browser-results.json` 中四项 `pagerCount=0`；`pm-api-results.json → doc1_paragraphs_p1.total / doc1_translations.total / doc1_compare_p1.total / job1_results_p1.total`。
- **建议修复位置**：`frontend/src/pages/Documents.tsx` 的 `paras/translations/compare` 请求与 JSX；`frontend/src/pages/Extraction.tsx` 的 `results` 请求与结果区；统一复用 `components/ui.tsx` 的 `Pagination`。

### P1-06｜解析按钮吞掉后端"跳过重解析"告警，误导用户

- **严重级别**：P1
- **复现步骤**：
  1. `/documents` 对文档 1 点「解析」；
  2. 查看 network 中 `POST /documents/1/structure/parse` 响应与页面 toast。
- **实际表现**：响应体 `warnings=["该版本已有下游证据/对齐数据，跳过重解析以保护证据锚点（幂等返回）"]`、`structureNodeCount=0`，但 UI toast 只说 `解析完成`。用户会误以为段落和结构树已刷新。
- **期望表现**：有 warnings 时显示警示 toast，例如 `已跳过重解析：该版本已有下游证据/对齐数据（幂等返回）`。
- **证据**：`pm-parse-results.json`；截图 `14-documents-parse-toast.png`。
- **建议修复位置**：`frontend/src/pages/Documents.tsx:doParse()` 检查返回值的 `warnings`，按 warning 级别调用 `toast(msg, 'error')` 或新增 warn 样式。

### P2-01｜文档列表译文列过窄，"300 段"被拆成两行

- **严重级别**：P2
- **复现步骤**：打开 `/documents`，观察有译文的文档行「译文」列。
- **实际表现**：徽标显示为 `300` 换行 `段`，列头「页数」也被拆为两行；信息仍可读但视觉不稳。
- **期望表现**：`300 段` 单行显示，列宽稳定。
- **证据**：截图 `frontend/.e2e-shots/walkthrough-process/01-documents-list.png`。
- **建议修复位置**：`frontend/src/pages/Documents.tsx` 表格 `th/td` 增加 `white-space: nowrap`，为译文列设置 `min-width: 88px`。

---

**合计：8 条问题（P0 ×1，P1 ×6，P2 ×1；其中 P1-05 覆盖 4 个列表）。**

---

## 四、真实数据打通结论

1. **文档数与软删**：库内 `document=7`，其中有效 4、软删 3；列表与 API 均显示 4，**一致且符合软删设计**。不存在"少 3 条"的缺陷。
2. **译文计数**：列表接口 300 与库一致；详情接口 0 与库不一致（P1-01）。逐段对照首段原文/译文锚点一致，API 第 12 页正确返回未生成译文的 `missing` 行，说明**数据打通逻辑本身正确，前端分页阻断了访问**（P1-05）。
3. **抽取作业**：新作业 `id=23` 在 10.9 秒内完成，`progress.total=2351/done=2351/failed=0/conforms=76`，结果 `total=213`，通道 `rule`，降级轨迹 `["ollama"]`。作业能跑完并产出结果，**但结果文本字段前后端契约错配（P0-01）**。
4. **术语决策回写**：UI 采纳候选 `id=5626` 后，库中 `decision=approved`，审计 `1316` 写入成功，**回写链路打通**；合并决策未实现（P1-03）。「分析对齐」按当前术语词典增量新增 388 条候选（审计 `1319`），当前 doc1 候选 2198 条，属幂等增量生成，未删除原数据。
5. **文档关系**：临时关系创建→UI 回显→API 删除均成功；当前有效关系 0，库中保留 1 条 `deleted_at` 非空的软删记录，未删除任何原有数据。
6. **属性与解析**：属性保存写入审计 `1302` 且值未变；解析被下游数据守卫正确拦截并给出 warning，但 UI 未展示（P1-06）。
7. **控制台**：全流程无 `pageerror`；唯一 console error 是主动构造的非法 `.md` 上传 400，属预期。

**走查产生的写操作**（均为验证所需，未删除原有数据）：
- `patch_attributes document 1`（审计 1302，同值保存）
- `translation` doc1 第 2 段 `draft→approved`（无审计，P1-02）
- `extraction_job 23` + 对应结果/证据（审计 1310）
- `term_extraction_job 18`（审计 1311）
- `term_alignment_candidate 5626 → approved`（审计 1316）
- `alignment_analyze document 1` 新增 388 条候选（审计 1319）
- 临时文档关系 `id=1` 创建后软删（有效关系恢复 0）

---

## 五、其他建议

1. **先修 P0-01 与 P1-01**：一个让抽取结果完全不可读，一个让 API 同一字段自相矛盾；两者修复成本都很低（前端一行取值 + 后端一条 SQL 子查询），但直接影响"真实数据打通"的验收判断。
2. **把"审计完整性"作为独立验收项**：本次发现译文写操作无审计；建议对所有 `POST/PUT/PATCH/DELETE` 接口做一次审计覆盖扫描，规则是"写库成功必须有一条 audit_log"，而不是靠人工逐页检查。
3. **抽取进度不要只靠前端轮询**：当前同步实现让 10 秒级操作看起来像卡死。短期可先做提交态计时，中期应把 `create_job` 改成 `202 + 后台任务 + progress 查询`，与现有 `progress_json` 设计对齐。
4. **术语对齐的"合并"需先定规则再开发**：合并不是简单改 `decision` 字段，必须明确合并到哪个 `target_term_id`、冲突定义如何处理、原候选是否保留痕迹、是否写 `review_decision`。在这些规则明确前不要先加按钮。
5. **建立"长列表分页"通用检查**：真实库单文档段落已达 14000 段（文档 7），任何按文档展开的列表都必须默认分页并展示总数；建议在前端封装一个 `usePagedAsync` 并在四个位置统一替换。
6. **并发走查注意**：本次期间多人在同一真实库操作，`term`、`ontology_node`、`audit_log` 计数持续变化。后续验收应约定"快照时间 + 写操作清单 + 变更后校验"，否则容易把并发写入误判为缺陷。
