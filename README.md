# 条令知识工程平台

> 把条令文档经**可追溯的半自动流水线**转化为 DoDAF 结构化知识，供分析员在内网做本体浏览、要素抽取、四维归属、视图投影、影响分析与按需裁剪；每条结论都能回溯到原文页码与段落。

**状态：M0 + M1 + M2 + M3 + M4 + M5 交付**（主链已完整打通「入库→抽取→闸门→复核→提升实例→生命周期→发布→视图投影」，可启动、可验证、可运维，非完整系统）。

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | Python 3.11+ / FastAPI / Pydantic v2 / SQLAlchemy 2.0 |
| 数据库 | SQLite（WAL）+ FTS5 + 闭包表，保留 PostgreSQL 升级路径 |
| 认证 | JWT 短时效访问令牌 + 服务端刷新令牌 + 角色×密级二维鉴权 |
| AI | 三级降级：云端兼容端点 → Ollama → 本地规则（本期默认 `rule`） |
| 部署 | 单进程 uvicorn，内网单机，systemd/NSSM 守护 |

## 目录结构（按功能组织 + 三层架构）

```
backend/
├── app/
│   ├── main.py                  # 应用入口：中间件/异常/路由/生命周期
│   ├── core/                    # 配置、错误、日志、安全（横切关注点）
│   ├── api/                     # 控制器层：deps 守卫 + v1 路由（不含业务逻辑）
│   ├── domain/                  # 领域层：clearance/parser + services（业务规则）
│   ├── infrastructure/          # 仓储层：数据访问实现
│   ├── db/                      # 迁移执行器 + 种子导入
│   └── schemas/                 # DTO：对外 camelCase
├── db/migrations/               # 版本化 SQL 迁移（001 基线 / 002 刷新令牌 / 003 幂等键）
├── data/                        # 种子数据 + 运行库（*.db 已 gitignore）
├── init_db.py                   # 幂等初始化：迁移 → 种子 → 默认管理员
└── tests/                       # 单测 + 冒烟测试
docs/openapi.yaml                # OpenAPI 3.1 契约（36 路径）
```

依赖单向向下：API → 领域 → 仓储 → DB。AI 输出必经契约闸门；所有写操作经审计与密级校验。

## 快速开始

### 1. 安装依赖

```bash
cd backend
python -m pip install -r ../requirements.txt
```

### 2. 配置环境变量

```bash
cp ../.env.example ../.env
# 编辑 .env：至少修改 JWT_SECRET、DEFAULT_ADMIN_PASSWORD
```

### 3. 初始化数据库（幂等，可重复执行）

```bash
python init_db.py
```

输出应显示种子断言 `passed=True`，契约三态 `12/8/17`：

```
[1/3] 迁移完成: ['001_init_schema', '002_refresh_token', '003_idempotency_store']
[2/3] 种子校验: passed=True | viewpoints=8 views=52 coverage={...} gap三件套=21 contracts=37 impl={...12/8/17}
[3/3] 默认管理员: created
```

### 4. 启动服务

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
# 开发热重载：加 --reload
```

健康检查：<http://127.0.0.1:8765/api/v1/health>
接口文档：<http://127.0.0.1:8765/docs>

## 验证

```bash
# 单元测试（安全/解析器/闸门C1~C9/三级降级熔断/七态迁移/一致性，44 项）
python -m pytest tests/ -q

# 端到端冒烟（需服务已启动）
python tests/smoke_test.py          # M0/M1 主链 22 项断言
python tests/smoke_m2m3.py          # M2/M3 主链 18 项断言（对齐→裁决→抽取→闸门）
python tests/smoke_m4m5.py          # M4/M5 主链 38 项断言（复核→提升实例→生命周期→发布→视图→密级）
```

## 核心接口（本期已实现）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/auth/login` | 登录换取 JWT |
| POST | `/api/v1/auth/refresh` | 刷新访问令牌 |
| GET | `/api/v1/auth/me` | 当前用户（角色/密级） |
| POST | `/api/v1/auth/users` | 创建用户（仅管理员） |
| POST | `/api/v1/documents` | 文档导入（段1，幂等） |
| GET | `/api/v1/documents` | 文档列表（密级过滤） |
| GET | `/api/v1/documents/{id}` | 文档详情 |
| GET | `/api/v1/documents/{id}/profile` | 画像（段3） |
| PUT | `/api/v1/documents/{id}/profile` | 保存/确认画像 |
| POST | `/api/v1/documents/{id}/structure/parse` | 解析分段（段2，幂等） |
| GET | `/api/v1/documents/{id}/paragraphs` | 段落（带页/字符锚点） |
| POST | `/api/v1/documents/{id}/term-alignment/analyze` | 术语对齐候选（段4，幂等，五分类） |
| GET | `/api/v1/documents/{id}/term-alignment` | 对齐候选列表（按 decision/matchType 筛选） |
| POST | `/api/v1/term-alignment/{id}/decision` | 对齐裁决（写审计） |
| POST | `/api/v1/extraction/jobs` | 创建抽取任务（段5-6，三级降级+闸门，202，幂等） |
| GET | `/api/v1/extraction/jobs/{id}` | 任务状态/进度/通道轨迹 |
| GET | `/api/v1/extraction/jobs/{id}/results` | 候选结果（conforms/置信度/证据/闸门违规） |
| GET | `/api/v1/review/queue` | 复核队列（优先级排序+密级过滤） |
| POST | `/api/v1/review/{type}/{id}/decision` | 复核决策（approved 提升正式实例，写审计） |
| GET | `/api/v1/conflicts` · POST `/api/v1/conflicts/{id}/decision` | 冲突报告列表/裁决 |
| PUT · GET | `/api/v1/lifecycle` | 七态生命周期 upsert / 查询 |
| POST | `/api/v1/lifecycle/publish` | 版本发布（一致性五项门禁+审计） |
| GET · PATCH | `/api/v1/instances` `/api/v1/instances/{id}` | 实例四维交叉检索 / 详情 / 归属校正 |
| GET | `/api/v1/instances/{id}/evidence` | 证据链（原文回溯高亮） |
| GET | `/api/v1/viewpoints` `/api/v1/views` | 8 视角 / 52 视图（coverage/gap 筛选） |
| GET | `/api/v1/views/{code}/rows` | 视图投影（密级过滤；gap 返回三件套） |
| GET · PUT | `/api/v1/views/{code}/blueprint` | 视图蓝图读写 |
| GET | `/api/v1/health` `/ready` `/me/stats` | 健康/就绪/统计 |

统一信封 `{code, data, message}`，`code=0` 成功。错误码见设计文档第七篇。

## 安全设计（已落地）

- **密级过滤服务端强制**：列表/详情/统计均按 `max_clearance` 过滤，越权返回统一 403（不暴露资源存在），并写审计。
- **审计 append-only**：DDL 触发器禁止 UPDATE/DELETE。
- **密钥不落地**：`.env` 已 gitignore，日志对 token/password 自动脱敏，生产强制 ≥32 字节 JWT 密钥。
- **密码加盐哈希**：PBKDF2-SHA256 20 万次迭代。
- **幻觉防护硬门禁**：AI 输出一律为候选；闸门 C1~C9 中任一 error 违规即 `conforms=false`，无证据（C8）必拦；违规进 pending 不进正式图谱。
- **AI 三级降级**：cloud(OpenAI兼容,仅配置完整) → ollama(回环) → rule(常驻离线兜底)；按级独立熔断（3 次/600s）、重试≤2、并发≤2；密钥仅环境变量注入，不入库/不进日志。
- **复核发布闭环**：conforming 候选自动入复核队列；仅 approved 提升正式实例（本体/证据/视图/任务四维归属）；七态生命周期禁 retracted/deprecated 直跳 approved；发布前一致性五项（无证据/conflicted/跨密级/越界视图/缺失节点）门禁，失败返回 C10 违规阻止发布。

## 后续里程碑

M6 查询裁剪（检索+影响分析+裁剪包12项） → M7 可运维 → M8 灌数与验收。详见设计文档第 13 节实施路线。
（已完成 M0 地基、M1 入库解析、M2 术语对齐、M3 要素抽取+闸门、M4 四维归属与视图投影、M5 复核队列+七态生命周期+版本发布。）
