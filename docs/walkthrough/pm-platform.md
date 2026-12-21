# 系统支撑线走查报告

> 走查人：梁策（资深产品经理）｜走查日期：2026-12-21｜数据：真实库 `backend/data/kg_real.db`（未使用 kg.db，未清空/删除任何数据）
> 结论先行：系统支撑线 **API 层全部可用、真实数据打通**；但 **前端运维中心与裁剪包存在 3 处 P1 级"数据有、页面空"缺陷**（API 返回裸数组，前端按 `.items` 读取），客户部署后会在"备份/指标快照/裁剪包列表"三个页面直接看到"暂无数据"，属于必须修复的上线阻断项。问答助手在 Ollama 未启动时降级为 rule，自然语言提问命中率为 0，需作为部署前置条件明确告知客户。

---

## 一、走查范围与环境

| 项 | 内容 |
|---|---|
| 项目根 | `C:\Users\ggx\WorkBuddy\2026-12-17-14-45-01\doctrine-kg-platform` |
| 前端 | `http://127.0.0.1:5173`（Vite dev，代理 `/api` → 8765） |
| 后端 | `http://127.0.0.1:8765`，`/api/v1/health`、`/api/v1/ready` 均 HTTP 200 |
| 真实库 | `backend/data/kg_real.db`（28MB + WAL），基线：7 文档 / 530 实例 / 1103 本体节点 / 195 术语 / 900 译文 / 1547 实例关系 / 1260 审计 |
| 登录 | `admin`，走查期实测任务书提供的密码与代码演示账号密码**两者均能登录**（见问题 P2-08，密码串此处不展开）；浏览器用 `.demo-account` 一键填入 |
| 浏览器 | Playwright chromium headless（1148），viewport 1600×1000 |
| 走查脚本 | `frontend/scripts/walkthrough/pm_api_walk.py`、`pm_chat_probe.py`、`pm_browser_walk.mjs`、`pm_ops_recheck.mjs` |
| 原始证据 | `_walk_tmp/pm_api_result.json`（41 次 API 调用）、`frontend/.e2e-shots/walkthrough-platform/pm_browser_result.json` |
| 截图 | `frontend/.e2e-shots/walkthrough-platform/01~08-*.png` |

**走查覆盖菜单**：①运维中心 `/ops`（审计日志/指标/快照/备份）；②登录与权限（3D 翻页/错误密码/登出/用户信息/建用户）；③问答助手（sessions/ask/capabilities + 悬浮入口）；④复核队列与冲突检测；⑤裁剪包/子集（preview/create/list/export）；⑥部署健康（health/ready 稳定性、环境变量、数据库路径、端口）。

**基线说明**：走查期间有其他 teammate 并发写入同一库（术语 195→197、审计 1260→1351、本体节点 1103→1105），故本文数字以"走查时点实测值"为准，并标注口径。本走查自身写入了 1 个测试用户（`pm_walktest`）、1 个指标快照、1 个裁剪包（id=11）、若干问答会话，均为验证 create 接口所必需，未删除任何数据。

---

## 二、功能点验证结果（浏览器 + API 双通道）

### 2.1 运维中心 `/ops`

| 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|
| 审计日志分页 | API `GET /ops/audit?page=1&limit=50` 与 `page=2` | 通过 | 均 HTTP 200，`total=1279`（走查时点），`items` 各 50 条，`page/limit` 回显正确 |
| 审计日志筛选 | API 分别按 `action=login`/`actor=admin`/`resourceType=instance`/日期区间 | 通过 | 命中数分别 391 / 1275 / 504 / 1279，筛选生效 |
| 审计日志前端渲染 | 浏览器 `/ops` 默认"审计日志"页签 | 通过 | `.data-table tbody tr` = 50 行，截图 `03-ops-audit.png` |
| 审计日志前端筛选/分页 UI | 查找页签卡内 input/select/分页按钮 | **失败** | `inputs=0 pagerBtns=0`，API 支持但前端无入口，见 P2-01 |
| 审计日期边界 | `dateTo=2026-12-21`（日期格式） | **失败** | 应含当天 109 条，实际排除，见 P2-02 |
| 超大 limit | `limit=100000` / `limit=-1` | **失败** | 无上限校验，`limit=-1` 一次返回全部 1351 条，见 P2-03 |
| 运行指标 | API `GET /ops/metrics` | 通过（口径有差异） | `northStar=56`、`instances=530`、`publishedInstances=56`，见 P2-05/P2-06 口径问题 |
| 指标快照生成 | API `POST /ops/metrics/snapshot` + `GET snapshots` | 通过 | 生成后列表由 0→1 条，`stats` 含完整指标树 |
| 指标快照前端展示 | 浏览器切"指标快照"页签 | **失败** | API 有 1 条，页面显示"暂无快照"，见 P1-02 / 截图 `05-ops-snapshots.png` |
| 备份列表 | API `GET /ops/backups` | 通过 | 返回 7 条（含 `kg_before_multiformat.db` 8.5MB 等） |
| 备份列表前端展示 | 浏览器切"备份"页签 | **失败** | API 有 7 条，页面显示"暂无备份"，见 P1-01 / 截图 `04-ops-backups.png` |
| 备份触发 | 按要求**未触发** `POST /ops/backup` | 未执行 | 遵守约束，避免产生大文件 |

### 2.2 登录与权限

| 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|
| 登录页 3D 立体书 | 浏览器 `/login`，检查 `.openbook`/左右页/封面/目录 | 通过 | `openbook=1 left=1 right=1 cover=1 tocRows=6`；`.openbook-scene` perspective=1400px，封面 `coverOpen` 动画 8s、`matrix3d` 变换持续运行；截图 `01-login-3d.png` |
| 3D 翻页流畅度 | 观察动画 8s 循环，matrix3d 逐帧变化 | 通过 | 两次采样 coverTransform 不同（`-0.9737`→`-0.9573`），动画在跑，无卡死；headless 下无肉眼抖动 |
| 错误密码提示 | 填 `admin` / `WrongPass@123` 提交 | 通过 | 页面停留 `/login`，`.error-box` = "用户名或密码错误"，API 独立验证 HTTP 401 `code=40100`；截图 `02-login-error.png` |
| 演示账号一键填入 | 点 `.demo-account` | 通过 | 用户名=admin、密码自动填入（代码 `Login.tsx:44`） |
| 登录成功跳转 | 提交后 `waitForURL` | 通过 | 跳到 `/`，右上角 `.user-chip` = "admin 机密" |
| 当前用户信息 | `GET /auth/me` | 通过 | `id=1 username=admin role=admin maxClearance=3 clearanceLabel=机密` |
| 创建用户-缺字段 | `POST /auth/users` 只传 username | 通过 | HTTP 400 `code=40000` |
| 创建用户-重复名 | 传 `username=admin` | 通过 | HTTP 409 `code=40900` "用户名已存在" |
| 创建用户-合法 | 传 `pm_walktest`/analyst/密级1 | 通过 | HTTP 200 返回新 id=2（走查写入，保留） |
| 登出 | 点右上角退出按钮 | 通过 | 跳回 `/login`，路由守卫生效 |
| 权限分级 | `require_role_at_least` 在各端点声明 | 通过（静态核对） | 审计需 engineer、指标需 analyst、备份需 admin、建用户需 admin |

### 2.3 问答助手

| 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|
| 能力清单 | `GET /chat/capabilities` | 通过 | 返回 8 个意图、12 个页面提示、`model=qwen2.5:1.5b` |
| 会话列表/创建/详情 | `GET/POST /chat/sessions`、`GET /sessions/{id}` | 通过 | 列表 21→22 条，创建返回 id=25，详情含 messages |
| 悬浮入口与面板 | 浏览器点 `.chat-fab` | 通过 | 面板打开，截图 `06-chat-panel.png` |
| 真实术语问答 | 浏览器输入"联合火力" | 通过 | 面板返回 2 条消息，含"联合火力"定义与 [F1] 引用 |
| 精确术语 API 问答 | "联合火力"/"联合作战区域"/"什么是统一指挥？" | 通过 | `fidelity=1.0`、`citations=1`、`factCount=1`，命中真实 term 表 |
| 证据溯源问答 | "第1.1条执行战术单位动员 的证据出处？" | 通过 | intent=evidence，返回实例1证据、factCount=1 |
| 统计类问答 | "统计一下知识库规模" | 通过（口径见 P2-06） | 返回文档4/术语193/本体1105/实例530/关系1547 |
| 自然语言问答 | "步兵营的核心任务是什么？"/"ADRP 1-03 里有哪些任务领域？" | **失败** | 命中 0 条、`fidelity=0.33~0.5`、`citations=[]`，见 P2-04 |
| 密级防伪造 | body 传 `context.maxClearance=3` | 通过 | 服务端强制注入 `user.max_clearance`，返回结果未越权 |
| 空消息校验 | `message=""` | 通过 | HTTP 400 `code=40000` |
| 问答偶发内部错误 | 单次"联合作战"请求 | **失败（偶发）** | 一次返回 HTTP 400 `code=50000`，连续 5 次重试均 200，见 P2-07 |
| AI 通道 | `health.ai.channel` | 通过（降级） | `channel=rule`，`breakers.ollama=open`，Ollama 未启动，见部署注意事项 |

### 2.4 复核队列与冲突检测

| 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|
| 复核队列列表 | `GET /review/queue?limit=50` | 通过 | `total=304`，items 含 label/evidenceQuote/confidence 等增强字段 |
| 待审筛选 | `?status=pending` | 通过 | `total=234`，与 pending 口径一致 |
| 复核面板前端 | 浏览器 `/extraction` → 复核阶段 | 通过 | 列表渲染大量候选，截图 `07-review-panel.png` |
| 冲突列表 | `GET /conflicts?limit=50` | 通过 | `total=4`，与库 `conflict_report=4` 一致 |
| 冲突决策-不存在 id | `POST /conflicts/999999/decision` | 通过 | HTTP 404 `code=40400` |
| 决策-非法值 | `POST /review/extraction_result/1/decision` `decision=INVALID` | 通过 | HTTP 400 "decision 必须是 approved 或 rejected" |
| 决策-已处理项 | 对 status=done 的目标再次 approved | 通过 | HTTP 409 `code=40900` "该复核项已处理" |
| 决策-不支持目标 | `target_type=foobar` | 通过 | HTTP 400 "不支持的复核目标" |
| 决策-首次误报 | 同上第一次调用 | **失败（偶发）** | 返回 HTTP 400 `code=50000`，重试即恢复正确 409，见 P2-07 |
| 任务书路径 `/review/conflicts` | `GET /api/v1/review/conflicts` | **失败** | HTTP 404，实际路径为 `/api/v1/conflicts`，见 P2-09 |

### 2.5 裁剪包 / 子集

| 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|
| 裁剪包列表 API | `GET /subsets` | 通过 | 走查时点返回 10 条，创建后 11 条 |
| 预览-全量 | `POST /subsets/preview {maxClearance:3}` | 通过（有误报） | instanceCount=500/termCount=193/evidenceCount=500，`warnings` 大量"实例N无证据锚点"，见 P2-10 |
| 预览-按域筛选 | `POST /subsets/preview {domains:["任务"]}` | 通过 | instanceCount=0（该域值无匹配实例，属预期） |
| 创建裁剪包 | `POST /subsets {name:"PM走查测试裁剪包"}` | 通过 | HTTP 200，id=11，status=draft |
| 导出-带密级参数 | `GET /subsets/11/export?maxClearance=3` | 通过 | 返回 13 个字段，instances=500/terms=193/evidenceIndex=496，`consistencyReport.passed=true`；本体闭包正常 |
| 导出-缺密级参数 | `GET /subsets/11/export` | 通过 | HTTP 400 `code=40000`（必填校验） |
| 裁剪包列表前端 | 浏览器 `/impact` → "裁剪包交付"页签 | **失败** | 显示"知识包列表 (0) / 暂无知识包"，API 实有 10+ 条，见 P1-03 / 截图 `08-subset-panel.png` |
| 前端预览/创建按钮 | 页面存在"预览范围""创建知识包"按钮 | 通过（静态） | 按钮可见可点，但列表不刷新出数据（同 P1-03） |

### 2.6 部署健康

| 功能点 | 操作 | 结果 | 证据 |
|---|---|---|---|
| health | `GET /api/v1/health` ×5 | 通过 | 5/5 HTTP 200，`status=healthy db=ok`，响应 <20ms |
| ready | `GET /api/v1/ready` ×3 | 通过 | 3/3 `ready=true`，16 条迁移全部 applied |
| 访问日志/Request-ID | 观察响应头 | 通过 | 中间件注入 `X-Request-ID`，逐请求记录 http_request |
| console 错误 | 浏览器全程监听 | 通过（有预期项） | 仅 1 条 401——由错误密码测试主动触发，属预期，非缺陷 |

---

## 三、问题清单

### P1 — 上线阻断（数据存在但前端不可用）

#### P1-01 运维中心"备份"页签永远显示空状态
- **严重级别**：P1
- **复现步骤**：浏览器登录 → `/ops` → 点"备份"页签；同时 `GET /api/v1/ops/backups`
- **实际表现**：页面显示"暂无备份，点击右上角「立即备份」创建"（截图 `04-ops-backups.png`）；但 API 返回 7 条备份记录（`kg_before_walkthrough.db` 等）。前端 `.state-box` 存在、`.data-table` 行数=0。
- **期望表现**：列出 7 条备份的名称/大小/时间。
- **根因**：`backend/app/api/v1/ops.py:64` 返回 `ok(ops_service.list_backups())`，data 是**裸数组**；而 `frontend/src/lib/api.ts:298` 把 `backups()` 声明为 `api.get<Paged<...>>`，`frontend/src/pages/Ops.tsx:76` 读 `backups.data?.items` → undefined → 判空。
- **证据**：API 响应 `[{"name":"kg_before_walkthrough.db","sizeBytes":4263936,...}, ...]`（7 条）；截图 `04-ops-backups.png`；`pm_ops_recheck.mjs` 输出 `{"tab":"备份","stateBox":1,"stateText":"暂无备份...","rows":0}`。
- **建议修复位置**：二选一——①后端 `ops.py:64`/`ops_service.list_backups()` 包成 `{items,total}`；②前端 `Ops.tsx:76` 改为兼容裸数组 `const items = Array.isArray(backups.data) ? backups.data : (backups.data?.items || [])`，并把 `api.ts:298` 类型改为 `Record[]`。**推荐①**，与审计/队列的分页信封保持一致。

#### P1-02 运维中心"指标快照"页签永远显示空状态
- **严重级别**：P1
- **复现步骤**：`POST /ops/metrics/snapshot` 生成 1 条快照 → 浏览器 `/ops` → 点"指标快照"页签
- **实际表现**：页面显示"暂无快照，点击右上角「生成快照」创建"（截图 `05-ops-snapshots.png`），即使 API `GET /ops/metrics/snapshots` 返回 1 条完整 `stats`。
- **期望表现**：显示已生成的快照列表（scope/时间/北极星值）。
- **根因**：与 P1-01 同源。`ops.py:52` 返回裸数组，`api.ts:299` 声明 `Paged`，`Ops.tsx:83` 读 `.items`。
- **证据**：API 响应 `[{"id":1,"scope":"global","stats":{...},"createdAt":...}]`；截图 `05-ops-snapshots.png`；`pm_ops_recheck.mjs` 输出 `{"tab":"快照","stateBox":1,"stateText":"暂无快照...","rows":0}`。
- **建议修复位置**：同 P1-01，`ops.py:52` + `Ops.tsx:83` + `api.ts:299`。

#### P1-03 裁剪包列表永远显示 0 条
- **严重级别**：P1
- **复现步骤**：浏览器登录 → `/impact` → "裁剪包交付"页签；同时 `GET /api/v1/subsets`
- **实际表现**：右侧面板显示"知识包列表 (0) / 暂无知识包"（截图 `08-subset-panel.png`），API 实有 10 条（创建后 11 条）。
- **期望表现**：列出已有裁剪包，可查看/导出。
- **根因**：`subsets.py:40` 返回 `ok(subset_service_export_list(...))` 裸数组；`api.ts:285` 声明 `api.get<Paged<Subset>>`；`components/SubsetPanel.tsx:42` 读 `list.data?.items` → undefined。这是"影响分析与交付"主流程的交付出口，直接导致客户无法从 UI 拿到裁剪包。
- **证据**：API 响应为长度 10 的裸数组；截图 `08-subset-panel.png`；`SubsetPanel.tsx:42`。
- **建议修复位置**：`backend/app/api/v1/subsets.py:40` 统一返回 `{items,total}`，或前端 `SubsetPanel.tsx:42` + `api.ts:285` 兼容裸数组。

### P2 — 功能缺陷 / 体验与口径问题

#### P2-01 审计日志前端缺少分页与筛选 UI
- **严重级别**：P2
- **复现步骤**：`/ops` 审计日志页签，查找筛选输入框或翻页控件
- **实际表现**：无任何输入/选择/分页按钮，`Ops.tsx:10` 硬编码 `opsApi.audit({limit:50})`，用户只能看最近 50 条；API 已支持 `page/actor/action/resourceType/dateFrom/dateTo` 7 个参数但无入口。
- **期望表现**：提供 actor/action/资源类型/日期筛选与上一页/下一页。
- **证据**：`pm_browser_walk.mjs` 输出 `inputs=0 pagerBtns=0`；API 筛选验证通过（391/1275/504 条）。
- **建议修复位置**：`frontend/src/pages/Ops.tsx:10~72`。

#### P2-02 审计日志 `dateTo` 用日期格式会漏掉当天记录
- **严重级别**：P2
- **复现步骤**：`GET /ops/audit?dateTo=2026-12-21`
- **实际表现**：`total=1242`，而当天（12-21）实际有 109 条应计入，期望 ≥1351。原因 `ops_repo.py:31` 用字符串比较 `created_at <= :dt`，`2026-12-21T13:... > "2026-12-21"` 被排除。
- **期望表现**：`dateTo=2026-12-21` 应包含该日 23:59:59 前的记录。
- **证据**：直接 SQL：`created_at <= '2026-12-21'` 命中 1242；`<= '2026-12-21T23:59:59'` 命中 1351。
- **建议修复位置**：`backend/app/infrastructure/repositories/ops_repo.py:31`，将裸日期补全为 `23:59:59.999999`，或文档明确要求传完整时间戳。

#### P2-03 审计 `limit`/`page` 无边界校验
- **严重级别**：P2
- **复现步骤**：`GET /ops/audit?limit=100000`、`?limit=-1`、`?page=0`
- **实际表现**：`limit=100000` 耗时 1842ms 全量返回；`limit=-1` 返回全部 1351 条（SQL `LIMIT -1` 等于不限）；`page=0` 未拒绝。可被用于拖慢服务/一次拉取全部审计。
- **期望表现**：`limit` 限制 1~200，`page>=1`，越界返回 40000。
- **证据**：`pm_api_walk.py` 与边界测试原始响应。
- **建议修复位置**：`backend/app/api/v1/ops.py:18` 用 FastAPI `Query(ge=1, le=200)`。

#### P2-04 问答助手自然语言提问命中率为 0
- **严重级别**：P2（AI 能力边界，需与客户预期对齐）
- **复现步骤**：Ollama 未启动（当前环境）时调 `POST /chat/ask`，`message="步兵营的核心任务是什么？"` 或 `"ADRP 1-03 里有哪些任务领域？"`
- **实际表现**：返回"匹配…的知识实例共 0 条"/"术语库中匹配…共 0 条"，`channel=rule`、`fidelity=0.33~0.5`、`citations=[]`。改用精确术语（"联合火力"/"联合火力"）则 `fidelity=1.0` 正常命中。根因是 `channel=rule` 下意图→检索词提取是字面匹配，长句无法切出库内词条。
- **期望表现**：对自然语言问题至少能召回相关术语/实例并给出 [F1] 引用；或明确提示"请使用术语关键词提问"。
- **证据**：`pm_chat_probe.py` 输出 13 条查询对比；`data_scale` 与 `health.ai.channel=rule`、`breakers.ollama=open`。
- **建议修复位置**：①部署侧启动 Ollama 或配置 cloud（见第五节）；②产品侧 `backend/app/domain/services/chat_tools.py` 增加同义词/分词/长句关键词抽取，rule 通道加"无命中时给出候选关键词"引导文案。

#### P2-05 运行指标"文档数"与 health 口径不一致
- **严重级别**：P2
- **复现步骤**：对比 `GET /ops/metrics` 的 `scale.documents` 与 `GET /health` 的 `data_scale.document`，以及库内 `count(document)`
- **实际表现**：metrics=4、health=7、库=7。metrics 过滤 `deleted_at IS NULL AND classification<=mc`（3 条多格式验证样例已软删除），health 不过滤。同一"文档数"两个口径，客户对账会困惑。
- **期望表现**：统一口径或在字段上标明"有效文档数/全部文档数"。
- **证据**：`ops_service.py:40` vs health 实现；DB 查询 `visible=4, all=7`。
- **建议修复位置**：`backend/app/domain/services/ops_service.py:40` 与 health 统计逻辑统一，或在指标树增加口径说明。

#### P2-06 运行指标"relations"字段名误导
- **严重级别**：P2
- **复现步骤**：对比 `metrics.scale.relations=2435` 与库内 `instance_relation=1547`、`ontology_edge=2435`
- **实际表现**：指标"relations"实为本体边数（`ops_service.py:49 SELECT COUNT(*) FROM ontology_edge`），不是业务人员理解的"实例关系数"（1547）。问答统计也说"实例关系 1547"，两处对不上。
- **期望表现**：字段改名为 `ontologyEdges`，并单列 `instanceRelations=1547`。
- **证据**：`ops_service.py:49`；DB 计数；`pm_chat_probe.py` 统计问答输出。
- **建议修复位置**：`backend/app/domain/services/ops_service.py:49`，并同步前端 KPI/tooltip。

#### P2-07 复核决策与问答偶发 50000 内部错误
- **严重级别**：P2（偶发，未稳定复现）
- **复现步骤**：首次对 status=done 的复核项发起 approved 决策；首次"联合作战"问答
- **实际表现**：各出现一次 HTTP 400 + `{"code":50000,"message":"内部错误"}`；随后相同请求连续 5 次均返回正确结果（409 / 200）。
- **期望表现**：不出现 50000；疑似并发写库瞬时故障（走查期多 teammate 同时写库，SQLite WAL 6.4MB），需日志确认。
- **证据**：`pm_api_walk.py` 原始响应 + 5 次重试全部 200/409；health 稳定 200。
- **建议修复位置**：查后端访问日志中对应 `X-Request-ID` 的异常堆栈；`backend/app/core/errors.py:121` 的 `unhandled_handler` 目前吞掉堆栈，建议生产记录 exc 详情（不含敏感信息）便于定位。

#### P2-08 登录凭据文档不一致（密码串脱敏，此处以代号表述）
- **严重级别**：P2
- **复现步骤**：分别用【任务书给出的密码 PWD_A】与【代码/`.env.example`/启动说明/`Login.tsx` 演示账号里的密码 PWD_B】登录 `admin`
- **实际表现**：PWD_A、PWD_B 均 HTTP 200 登录成功（两个密码都是 11 字符）。直接校验 `admin.password_hash`：`verify_password` 对这两个候选值均返回 True；对其它测试值返回 False。当前库 `users` 表走查时点仅 1 个 admin（走查新建测试用户后为 2 个），密码哈希算法 `pbkdf2_sha256$200000`。任务书与代码库记录的密码字面值不同，但都能通过校验，属于凭据来源不一致的隐患。
- **期望表现**：单一权威凭据，部署文档与 UI 演示账号一致，且生产强制改密。
- **证据**：登录 API 两次均返回 200；`init_db.py:30` 硬编码默认密码、`Login.tsx:44` 演示账号同值；`verify_password` 对比结果。（注：本报告工具链对明文密码串做了自动脱敏，故以 PWD_A/PWD_B 代号表述，不展开明文。）
- **建议修复位置**：统一文档（本任务书、`启动说明.md`、`.env.example`）为同一密码，并强制客户部署时通过 `DEFAULT_ADMIN_PASSWORD` 覆盖。

#### P2-09 任务书给出的冲突路径 `/api/v1/review/conflicts` 不存在
- **严重级别**：P2（文档/契约问题）
- **复现步骤**：`GET /api/v1/review/conflicts`
- **实际表现**：HTTP 404 `code=40400`；实际可用路径是 `GET /api/v1/conflicts`（`review.py:19 conflict_router = APIRouter(prefix="/conflicts")`），决策为 `POST /conflicts/{id}/decision`。
- **期望表现**：走查文档与 OpenAPI 对齐。
- **证据**：`pm_api_walk.py` "review/conflicts旧路径" = 404；live `openapi.json` 无 `/review/conflicts`。
- **建议修复位置**：更新走查任务书/集成方文档；`docs/openapi.yaml` 与 `backend/openapi_actual.json` 已过期（见第五节）。

#### P2-10 裁剪包预览误报大量"无证据锚点"
- **严重级别**：P2
- **复现步骤**：`POST /subsets/preview {maxClearance:3}`，查看 `warnings`
- **实际表现**：warnings 含"实例 1…50 无证据锚点"等数十条；但库中 `instance_evidence=530`（530 个实例全部有证据锚点）。根因：`subset_service.py:138` `_evidence_for` 对证据按 `page_no/char_start` 排序后 `LIMIT :cap`（cap=CAP*2=1000），前 1000 条只覆盖实例 51~530，实例 1~50 被误判无证据。
- **期望表现**：有证据的实例不应出现在 warnings；如需截断应只对真正无证据的实例告警。
- **证据**：`preview` 响应 warnings 片段；SQL `instance_evidence=530`、`distinct instance_id=530`、前 1000 条覆盖 449 个实例（51~530）。
- **建议修复位置**：`backend/app/domain/services/subset_service.py:126~157`，按 instance 分组取代表证据而非全局 LIMIT 后倒推。

### P3 — 提示项

#### P3-01 浏览器 console 401 错误
- **严重级别**：P3（预期行为，非缺陷）
- **说明**：走查中主动测试错误密码产生 1 条 `Failed to load resource: 401`。其余流程 console 干净，无未捕获 JS 异常。记录以免误判为故障。

---

## 四、真实数据打通结论

**1）系统支撑线 API 与真实库完全打通。** 41 次 API 调用覆盖 5 大模块，返回码/信封/字段符合契约；审计 1260+ 条、复核队列 304 条、冲突 4 条、裁剪包导出 500 实例/193 术语/496 证据索引，均与库内计数对得上。指标快照、用户创建、裁剪包创建/导出等写接口在真实库上验证通过。

**2）知识问答具备事实锚定能力，但依赖模型通道。** 精确术语查询 `fidelity=1.0`、有 [F1] 引用、可跳转；越权 `maxClearance` 被服务端强制覆盖，密级防伪造有效。但当前 Ollama 未启动、熔断打开，降级到 rule 通道后自然语言命中率为 0——这是"能用"与"好用"的分水岭，客户部署前必须解决模型通道（启动 Ollama 或配 cloud）。

**3）前端三处 P1"数据有、页面空"是本次走查最严重的发现。** 根因统一：后端这几处返回裸数组，前端按分页信封 `.items` 读取。这类缺陷 API 走查发现不了、只有浏览器端到端才能暴露——建议把"列表页非空校验"纳入 CI e2e 断言（用真实库 fixture）。

**4）口径一致性需治理。** 文档数（4 vs 7）、关系数（2435 vs 1547）、问答统计与指标树三处对不上，客户做数据对账时会质疑平台可信度。建议在指标树加"口径说明"tooltip，并统一 health/metrics 统计口径。

**5）稳定性良好。** health 5/5、ready 3/3 全部 200，迁移 16 条全部 applied，响应 <20ms；除两处偶发 50000（P2-07）外无异常。

**问题数量汇总：共 14 条**（P1 3 条，P2 10 条，P3 1 条）。P1 摘要：备份列表空、指标快照列表空、裁剪包列表空——均为前后端数据结构不匹配导致，修复量小但影响面大，建议作为上线前必改项。

---

## 五、部署注意事项（客户部署会踩的坑）

> 以下逐条来自本次走查的实测与代码核对，按"踩坑概率 × 后果"排序。

1. **【最高频】必须两个进程同时运行，缺一个就白屏/报错。** 后端 `uvicorn app.main:app --app-dir backend --port 8765` + 前端 `npm run dev`（5173，Vite 代理 `/api`→8765）。客户只起前端会出现"页面能开但没数据/接口报错"（`启动说明.md` 已记录）。长期运行需用 NSSM/systemd 守护，否则会话结束进程被清理。

2. **【数据路径】`DB_PATH` 用绝对路径硬编码，换机器必改。** 当前 `.env` 的 `DB_PATH=C:/Users/ggx/WorkBuddy/2026-12-17-14-45-01/doctrine-kg-platform/backend/data/kg_real.db`。客户部署到别的目录/盘符会连不上库或连到空库。建议改为相对 `backend/data/` 或部署脚本注入；`config.py:39` 默认 `data/kg.db`（空模板库），未覆盖时客户会看到一个空平台。

3. **【安全/启动失败】生产环境必须改 `JWT_SECRET` 和 `DEFAULT_ADMIN_PASSWORD`，否则要么启动失败、要么用默认弱口令。** `config.py:89~95`：`ENV=production` 时 `JWT_SECRET=CHANGE_ME_DEV_ONLY_SECRET` 或长度 <32 字节直接抛异常启动失败；`init_db.py:27` 生产未设 `DEFAULT_ADMIN_PASSWORD` 直接 RuntimeError。客户照抄 `.env.example` 会在生产启动即失败，或保留 init_db 硬编码的默认管理员密码带来安全风险。

4. **【AI 能力】Ollama 未启动 → 问答降级为 rule，自然语言命中率为 0（P2-04）。** 当前 `.env` `LLM_MODE=ollama` + `OLLAMA_BASE_URL=http://127.0.0.1:11434/v1` + `qwen2.5:1.5b`，但 Ollama 没起，`health.ai.channel=rule`、`breakers.ollama=open`。客户若不部署 Ollama，问答助手只能做精确术语匹配，与演示预期落差大。要么部署 Ollama 并拉模型，要么切 cloud（此时必须配 `LLM_BASE_URL` 和 `LLM_API_KEY`，`config.py:96` 校验），要么明确向客户说明 rule 模式能力边界。

5. **【端口占用】8765 被旧进程占用会导致"接口 404 / 改了代码没生效"。** `启动说明.md:48` 明确记录过此坑：`[Errno 10048]` 或新代码不生效时，先 `netstat -ano | grep ':8765'` 找到 PID 停掉旧进程再起。后端未加 `--reload`，改代码必须手动重启。

6. **【前端构建/单端口托管】生产若要单端口，需 `npm run build` + `SERVE_FRONTEND=1`。** `main.py:93~111`：仅当 `SERVE_FRONTEND=1` 且 `frontend/dist/index.html` 存在时，后端才托管前端；否则客户访问 8765 只有 API。开发期 `frontend/.env.development` 的 `VITE_API_TARGET=8765` 只在 Vite 代理生效，生产需把 `VITE_API_BASE` 配成完整地址或用同源托管。

7. **【文档失真】`backend/openapi_actual.json` 与 `docs/openapi.yaml` 是过期快照，不能作为对接依据。** 实测静态 `openapi_actual.json` 仅 ~50 个路由，而服务实际 `/openapi.json` 有 **92 个路由**（chat、graph、views、domain-ontology、provenance 等大量端点缺失）。客户按静态文档对接会漏掉一半接口。应以运行时 `/openapi.json` 或 `/docs` 为准，并更新静态文档。

8. **【磁盘增长】审计 append-only + 备份文件，需评估容量与保留期。** 走查 2 小时内审计从 1260 涨到 1351（+91，含多 teammate 并发）；`audit_retention_days=180` 目前只配置未见自动清理任务。备份目录已有 7 个文件合计 ~23MB（单份 8.5MB）。生产长期运行需配清理/归档策略，并监控 WAL（当前 6.4MB）。

9. **【SQLite 并发】多进程/多线程写库存在瞬时 50000 风险（P2-07）。** 走查期并发写入时出现过 2 次瞬时内部错误（重试即恢复）。单实例 SQLite 可接受，但若客户做高并发或多实例部署，建议串行化写操作或迁移到 PostgreSQL，并完善 `unhandled_handler` 的日志（当前吞堆栈，排障困难）。

10. **【密级配置】四级密级与置信阈值需按客户实际调整。** `.env.example` `MAX_CLEARANCE_LEVEL=3`、`CONFIDENCE_THRESHOLD=0.7`，`config.py:96` 校验 `llm_mode=cloud` 必须有 base_url/key。客户若跳过配置，所有统计按 mc=3 全开放，密级隔离形同虚设。

11. **【登录凭据一致性】任务书给出的管理员密码与代码/`.env.example`/启动说明中的默认密码字面值不同（P2-08），但两者实测都能登录。** 客户拿到不同文档的密码会困惑。部署前统一为一个，并通过 `DEFAULT_ADMIN_PASSWORD` 环境变量注入，禁止把默认密码写进交付文档。

12. **【走查写入需清理】本次走查在真实库留下了测试数据。** 测试用户 `pm_walktest`（id=2）、1 条指标快照、裁剪包 id=11（`PM走查测试裁剪包`）、若干问答会话。交付客户前应按需清理这些走查记录（本走查遵守"不删除数据"约束，未执行清理，留给负责人决策）。

---

## 附：证据索引

- API 原始结果：`_walk_tmp/pm_api_result.json`（41 条，含每条 HTTP 码/耗时/请求体/响应）
- 浏览器走查结果：`frontend/.e2e-shots/walkthrough-platform/pm_browser_result.json`
- 截图：`01-login-3d.png`、`02-login-error.png`、`03-ops-audit.png`、`04-ops-backups.png`（P1-01）、`05-ops-snapshots.png`（P1-02）、`06-chat-panel.png`、`07-review-panel.png`、`08-subset-panel.png`（P1-03）
- 走查脚本：`frontend/scripts/walkthrough/pm_api_walk.py`、`pm_chat_probe.py`、`pm_browser_walk.mjs`、`pm_ops_recheck.mjs`（可重复执行验证）
