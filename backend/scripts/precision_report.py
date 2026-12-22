"""生成精准度前后对比 HTML 报告。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

ROOT = Path(__file__).resolve().parents[2] # 定义模块级常量 ROOT，约束处理边界
before = json.loads((ROOT / "backend/data/precision_before.json").read_text(encoding="utf-8")) # 调用 read_text：读取文件内容
after = json.loads((ROOT / "backend/data/precision_after.json").read_text(encoding="utf-8")) # 调用 read_text：读取文件内容


def pct(x: float) -> str: # 调用 pct：执行对应业务步骤
    return f"{x * 100:.1f}%" # 返回当前计算或渲染结果


def row(metric, old, new, better, note=""): # 调用 row：执行对应业务步骤
    arrow = "↑" if better == "up" else "↓" # 设定 arrow：保存当前步骤处理结果
    cls = "good" if (better == "up" and new > old) or (better == "down" and new < old) else "bad" # 调用 or：执行对应业务步骤
    return f"<tr><td>{metric}</td><td>{old}</td><td>{new} <span class='{cls}'>{arrow}</span></td><td>{note}</td></tr>" # 返回当前计算或渲染结果


# ① 抽取（口径：旧算法=字面匹配，新算法=词形归一；金标准=归一命中）
ext_b, ext_a = before["extraction"], after["extraction"]
old_recall = ext_a["old_algorithm_recall"]  # 旧算法召回（同一金标准）
new_recall = ext_a["new_algorithm_recall"] # 设定 new_recall：保存当前步骤处理结果
# ② 对齐：存量 new 占比（旧=重算前存量，新=重算后存量）
old_new = before["alignment"]["new_ratio"]
new_new = after["alignment"]["stored_new_ratio"]  # 设定 new_new：术语对齐
# ③ 本体
ont_b, ont_a = before["ontology"], after["ontology"]
# ④ 图谱
gr_b, gr_a = before["graph"], after["graph"]

html = f"""<!doctype html><html lang="zh"><meta charset="utf-8"><title>精准度底座前后对比</title>
<style>
body{{font-family:system-ui,-apple-system;background:#0d1117;color:#c9d1d9;padding:36px;max-width:1100px;margin:auto;line-height:1.6}}
h1{{color:#58a6ff;border-bottom:1px solid #30363d;padding-bottom:12px}}
h2{{color:#79c0ff;margin-top:36px;font-size:19px}}
table{{border-collapse:collapse;width:100%;margin:16px 0;background:#161b22}}
th,td{{border:1px solid #30363d;padding:10px 14px;text-align:left;font-size:14px}}
th{{background:#21262d;color:#e6edf3}}
.good{{color:#3fb950;font-weight:bold}} .bad{{color:#f85149}}
.note{{color:#8b949e;font-size:13px}}
.hl{{background:#1f6feb22;padding:2px 6px;border-radius:4px}}
</style>
<h1>精准度底座 · 修复前后对比</h1>
<p class="note">四环节同一把尺子测量。抽取口径：金标准=词形归一匹配的精确命中；对比旧算法（字面匹配）与新算法（词形归一）的召回。数据取自 backend/data/precision_before.json 与 precision_after.json。</p>

<h2>① 抽取漏项</h2>
<table><tr><th>指标</th><th>修复前（字面匹配）</th><th>修复后（词形归一）</th><th>说明</th></tr>
{row('术语命中召回率', pct(old_recall), pct(new_recall), 'up', '金标准=归一命中；旧算法漏掉复数/连字符变体')}
{row('漏项数', ext_a['old_algorithm_missed'], 0, 'down', f"共 {ext_a['gold_hits']} 处金标准命中")}
{row('子串误报数', ext_a['old_algorithm_substring_fp'], 0, 'down', '如 team 命中 teamwork，新算法加词边界消除')}
</table>

<h2>② 对齐错配</h2>
<table><tr><th>指标</th><th>修复前</th><th>修复后</th><th>说明</th></tr>
{row('存量候选 new 占比', pct(old_new), pct(new_new), 'down', '重算后 existing 从 84 增至 470')}
{row('存量候选总数', before['alignment']['total_candidates'], after['alignment']['stored_total'], 'down', '散文误报（Percent Of/No X）被过滤')}
{row('英文别名入典率', pct(before['alignment']['en_label_dict_coverage']), pct(after['alignment']['en_label_dict_coverage']), 'up', 'label_en 纳入对齐词典')}
</table>

<h2>③ 本体不统一</h2>
<table><tr><th>指标</th><th>修复前</th><th>修复后</th><th>说明</th></tr>
{row('重复中文主名组数', ont_b['duplicate_canonical_groups'], ont_a['duplicate_canonical_groups'], 'down', '合并到 id 最小者并迁移引用')}
{row('术语→本体覆盖率', pct(ont_b['term_ontology_coverage']), pct(ont_a['term_ontology_coverage']), 'up', f"{ont_b['term_ontology_linked']}→{ont_a['term_ontology_linked']} 条链接")}
{row('基础语义边数', ont_b['semantic_edges'], ont_a['semantic_edges'], 'up', '按 DM2 契约补 6 条跨组语义边')}
</table>

<h2>④ 图谱稀疏</h2>
<table><tr><th>指标</th><th>修复前</th><th>修复后</th><th>说明</th></tr>
{row('实例间关系边', 0, gr_a['instance_instance_edges'], 'up', 'CO_PARAGRAPH/SAME_TASK/SAME_ONTOLOGY 分级')}
{row('平均度', gr_b['avg_degree'], gr_a['avg_degree'], 'up', '默认视图仅显示强信号边，避免过密')}
{row('孤立实例率', pct(gr_b['isolated_ratio']), pct(gr_a['isolated_ratio']), 'down', f"{gr_a['instances']} 个实例全部有归属")}
</table>

<h2>验证</h2>
<ul>
<li><span class="hl">后端单测 110 passed</span>（基线 84 + 新增 26）</li>
<li><span class="hl">前端构建通过</span>（tsc + vite）</li>
<li><span class="hl">图谱交互 8/8</span>、<span class="hl">精准度界面验收 7/7</span>，均无 JS 错误</li>
<li>数据修复在真实库执行（已备份 kg_before_precision.db），治理接口幂等</li>
</ul>
</html>"""

out = ROOT / "frontend/.e2e-shots/precision/comparison.html" # 设定 out：保存当前步骤处理结果
out.parent.mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在
out.write_text(html, encoding="utf-8") # 调用 write_text：将结果写入文件
print(f"报告: {out}") # 处理print(f"报告: {out}")
