"""回填 M33 真实案例已入库实例的版本归属与任务维（基于真实证据段落推断，写审计）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

ROOT = Path(__file__).resolve().parents[1] # 定义模块级常量 ROOT，约束处理边界
sys.path.insert(0, str(ROOT / "backend")) # 调用 str：转换为字符串
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from app.db.session import SessionLocal  # 引入 app.db.session：数据库会话工厂
from app.domain.services import audit_service, domain_ontology_service  # 引入 app.domain.services：领域本体服务、审计服务

db = SessionLocal()  # 设定 db：数据库会话工厂
rows = db.execute(text( # 调用 text：执行对应业务步骤
    "SELECT i.id,i.result_id,er.job_id FROM instance i "  # 处理知识实例
    "LEFT JOIN extraction_result er ON er.id=i.result_id WHERE i.version_id IS NULL"  # 设定 抽取候选结果表：版本归属
)).all() # 调用 all：执行对应业务步骤
known = [r[0] for r in db.execute(text("SELECT task_code FROM domain_ontology_task")).all()]  # 设定 known：ART 任务码
fixed_v = fixed_t = 0 # 设定 fixed_v：保存当前步骤处理结果
for iid, rid, jid in rows:  # 遍历处理：iid, rid, jid in rows:，逐项执行下方逻辑
    vid = None # 设定 vid：保存当前步骤处理结果
    if jid:  # 条件判定：jid:，命中后进入对应处理分支
        r = db.execute(text("SELECT version_id FROM extraction_job WHERE id=:j"), {"j": jid}).first()  # 设定 r：抽取任务表、版本归属
        if r and r[0]:  # 条件判定：r and r[0]:，命中后进入对应处理分支
            vid = int(r[0]) # 调用 int：转换为整数
    if vid:  # 条件判定：vid:，命中后进入对应处理分支
        db.execute(text("UPDATE instance SET version_id=:v WHERE id=:i"), {"v": vid, "i": iid})  # 写入数据库：版本归属、知识实例
        fixed_v += 1 # 传入 fixed_v + 参数
    # 从证据段落前序 ART 标题推断任务码
    r = db.execute(text(
        "SELECT p.id,p.version_id FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "  # 设定 版本归属、证据锚点：版本归属、证据锚点
        "WHERE e.instance_id=:i ORDER BY p.id LIMIT 1"), {"i": iid} # 传入或设定 对应字段：按业务契约赋值
    ).first() # 调用 first：执行对应业务步骤
    if not r:  # 条件判定：not r:，命中后进入对应处理分支
        continue # 按业务契约完成当前步骤处理
    pid, pvid = int(r[0]), int(r[1]) # 调用 int：转换为整数
    paras = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT p.text FROM paragraph p WHERE p.version_id=:v AND p.id<=:pid "  # 设定 版本归属：版本归属
        "AND p.text LIKE '%ART %' ORDER BY p.id DESC LIMIT 40" # 按业务契约完成当前步骤处理
    ), {"v": pvid, "pid": pid}).all() # 调用 all：执行对应业务步骤
    task_code = None  # 设定 ART 任务码：ART 任务码
    for (txt,) in paras:  # 遍历处理：(txt,) in paras:，逐项执行下方逻辑
        m = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", txt or "") # 调用 search：执行对应业务步骤
        if not m:  # 条件判定：not m:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        code = m.group(1)  # 设定 编码：编码
        matches = [k for k in known if code == k or code.startswith(k + ".")]  # 设定 matches：编码
        if matches:  # 条件判定：matches:，命中后进入对应处理分支
            task_code = max(matches, key=len)  # 设定 ART 任务码：ART 任务码
            break  # 处理break
    if task_code:  # 条件判定：ART 任务码，命中后进入对应处理分支
        db.execute(text("INSERT OR IGNORE INTO instance_task(instance_id,task_code) VALUES(:i,:t)"),  # 写入数据库：ART 任务码
                   {"i": iid, "t": task_code})  # 处理ART 任务码
        fixed_t += 1 # 传入 fixed_t + 参数
        # 补任务对应的领域视图与领域组归属
        trow = db.execute(text(
            "SELECT n.id,t.semantic_roles_json FROM domain_ontology_task t " # 按业务契约完成当前步骤处理
            "LEFT JOIN ontology_node n ON n.code='ART-'||t.task_code WHERE t.task_code=:c"  # 设定 本体节点表、编码：ART 任务码
        ), {"c": task_code}).first()  # 执行调用：ART 任务码
        if trow:  # 条件判定：trow:，命中后进入对应处理分支
            if trow[0] and not db.execute(text(  # 条件判定：trow[0] and not db.execute(text(，命中后进入对应处理分支
                "SELECT 1 FROM instance_node_link WHERE instance_id=:i AND ontology_node_id=:n"), # 传入或设定 对应字段：本体节点锚点
                {"i": iid, "n": int(trow[0])}).first(): # 调用 first：执行对应业务步骤
                db.execute(text(  # 执行数据库：按业务条件操作真实数据
                    "INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),  # 处理本体节点锚点
                    {"i": iid, "n": int(trow[0])}) # 调用 int：转换为整数
            for v in domain_ontology_service.role_views(json.loads(trow[1] or "[]")):  # 遍历处理：领域本体服务，逐项执行下方逻辑
                db.execute(text("INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"),  # 写入数据库：DoDAF 视图码
                           {"i": iid, "v": v}) # 按业务契约完成当前步骤处理
            for (g,) in db.execute(text(  # 遍历处理：(g,) in db.execute(text(，逐项执行下方逻辑
                "SELECT DISTINCT foundation_group FROM domain_task_element " # 按业务契约完成当前步骤处理
                "WHERE task_code=:c AND foundation_group IS NOT NULL"), {"c": task_code}).all():  # 接收ART 任务码入参，供本步骤按该维度处理
                db.execute(text(  # 执行数据库：按业务条件操作真实数据
                    "INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"), # 调用 VALUES：执行对应业务步骤
                    {"i": iid, "d": g}) # 按业务契约完成当前步骤处理
db.commit()  # 提交事务，使本次变更与审计记录原子落库
audit_service.record(db, 1, "system", "m33_dimension_backfill", "instance",  # 记录审计：审计服务、知识实例
                     after={"versionFixed": fixed_v, "taskFixed": fixed_t}) # 设定 after：保存当前步骤处理结果
db.commit()  # 提交事务，使本次变更与审计记录原子落库
print(json.dumps({"versionFixed": fixed_v, "taskFixed": fixed_t}, ensure_ascii=False)) # 调用 dumps：将对象序列化为 JSON
db.close() # 调用 close：执行对应业务步骤
