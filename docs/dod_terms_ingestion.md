# M33：DoD 军事术语数据源引接与 DM2 基础本体加固

## 一、数据源（开源可下载、已实测校验）

配置文件：`data_sources/dod_terms.source.json`

| 角色 | 名称 | 下载地址 | 本地文件 / SHA256 |
|---|---|---|---|
| 主源 | JP 1-02 DoD Terms and Acronyms（开源结构化 SQLite，10,316 条） | `https://codeload.github.com/bob-sims/DoD-Terms-and-Acronyms/zip/refs/heads/master` | `data_sources/dod/jp102.sqlite` / `ff5f1cf9…559506` |
| 权威交叉核验 | JP 1-02 官方 PDF（8 Nov 2010, As Amended Through 15 Nov 2014，481 页） | `http://edocs.nps.edu/2014/December/jp1_02.pdf` | `data_sources/dod/jp1_02_2014.pdf` / `d2cb7e76…ce4bb` |

词条来自美国国防部公开出版物 JP 1-02，含 `WORD / ISABBREV / DEFINITION / SOURCE`（权威出处如 JP 1、JP 3-0、DODI 8260.03）。官方 PDF 解析出 2,362 个词条，其中 2,359 条与主源正式术语逐字一致，交叉核验通过。

## 二、基础本体严格核实（12 数据组 + 37 关系）

依据 `backend/data/foundation_relations_37.json`，服务 `dm2_foundation_service.py` 对 L0 做硬校验并落审计表 `dm2_foundation_audit`：

- L0 恰好 12 个冻结节点，严格对应 DM2 官方 12 数据组：`Goals / Capability / Activities / Performer / Services / ResourceFlows / InformationAndData / Project / TrainingSkillEducation / Rules / Measures / Locations`。旧 12 类命名（Activity/Organization/…）作为兼容别名归一到这 12 组，消除历史孤岛。
- `relation_contract` 官方契约恰好 R01~R37 共 37 条，逐条带来源层级（A_foundations 7 / B_datasemantic 20 / C_engineering 10）与域值定义；另保留 2 条 `is_official_dm2=0` 的领域任务扩展。
- L0 骨架边 322 条，37 条关系全部有落点（`uncovered=[]`）；A 类通用构念只落代表组自环，避免图谱噪声。

## 三、真实引接结果

执行顺序（每一步均留报告）：

```bash
./.venv/Scripts/python.exe scripts/ingest_dod_terms.py       # 解析+交叉核验，输出 backend/data/dod_terms.json
./.venv/Scripts/python.exe scripts/reset_and_load_dod.py     # 备份→清空以往知识数据→重建L0→引接术语
```

- 回滚备份：`backend/data/kg_real.pre-m33-20261222-213334.db`（清库前完整快照）
- 引接报告：`data_sources/dod/ingest_report.json`、`data_sources/dod/load_report.json`
- 入库结果：3,532 条正式术语（L1 领域本体节点，R02 挂载到对应 DM2 L0 数据组）+ 5,677 条缩写词 + 1,250 个别名 + 1,246 条官方 See also 关联；与内部 278 条中英双语标准术语精确合并 53 条（保留真实中文译名，其余不臆造中文）
- 最终规模：standard_term 3,757、term 9,487、ontology_node 3,822（L0 12 + L1 3,810）、ontology_edge 3,932

## 四、真实案例：ADRP 1-03 按系统流程引接

执行脚本：`scripts/run_real_case_adrp103.py`（全部通过真实 HTTP API）

1. 画像确认 → `confirmed`
2. 术语对齐分析 → 7,413 条候选，高置信精确命中真实裁决 80 条（6.5s，倒排预筛优化后）
3. 要素抽取 → 6,991 条候选，6,915 条通过 C1~C9 闸门（98.91%），覆盖 12 个 DM2 数据组与六类本体要素
4. 复核采纳 → 分层抽样 120 条全部 `approved`，形成 120 条正式实例、120 条证据绑定、237 条本体节点链接、120 条任务归属、274 条视图归属
5. 反馈核验 → 按文档筛选图谱 `instances=120`；验收报告 **7/7 GO**；证据锚点 100%、四维归属 100%
6. 全功能浏览器走查 `frontend/scripts/m33-full-walkthrough.mjs`：10 个页面全部渲染，0 JS 错误，菜单小字 0

## 五、已知边界

- 英文 DoD 术语的中文译名仅来自系统已有真实双语锚点精确匹配（53 条），未匹配的保留英文原文并标注 `needsTranslation`，不臆造译名。
- DM2 关系抽取要求域值严格匹配，关系类候选召回偏低但误报少；通用关系词映射 DM2 契约码并强制 `needs_review`。
- `JWT_SECRET` 当前 25 字节低于推荐 32 字节（开发环境告警），正式部署按部署手册配置 ≥32 字符。
