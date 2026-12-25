"""标准术语中文候选译名服务（M39）。

严格区分「机器候选」与「权威主名」：
- 生成：调用真实 Ollama/云模型批量翻译，仅写入 term_translation_candidate(draft)，
  记录模型、通道与来源锚点；绝不直接覆盖 standard_term.canonical_zh；
- 复核：人工批准后才回写标准术语集中文主名与运行术语库中文主名，
  并触发知识实例中文标签回填；拒绝操作同样留痕审计；
- 生成失败如实上报，不回退到规则替换或臆造译名。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import json  # 解析模型输出与锚点
import re  # 校验中文译名
import urllib.request  # 调用 Ollama 原生接口

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

from app.core.config import get_settings  # 读取模型配置
from app.core.errors import BadRequestError, NotFoundError  # 统一业务异常
from app.domain.services import audit_service, bilingual_label_service  # 审计与中文标签回填

_BATCH = 25  # 单批翻译术语数
_settings = get_settings()  # 全局配置单例


def has_cjk(value: str | None) -> bool:  # 判断译名是否含真实中文字符
    """判断是否含真实中文字符。"""
    return bool(re.search(r"[\u3400-\u9fff]", str(value or "")))  # 命中汉字即真中文


def clean_zh(value: str | None) -> str:  # 清洗模型译名并拒绝英文残留
    """清洗模型译名，拒绝解释文字与英文残留。"""
    s = str(value or "").strip().strip("\"'。.")  # 去引号与句点
    s = re.sub(r"^(?:中文|译名|翻译)[:：]\s*", "", s)  # 去前缀
    s = s.split("\n")[0].split("；")[0].strip()  # 仅取首行首句
    return s if has_cjk(s) and len(s) <= 24 and not re.search(r"[A-Za-z]{5,}", s) else ""  # 过滤噪声


def _anchors(db: Session) -> str:  # 读取权威英中对照作为翻译风格锚点
    """取已确认权威英中对照作为翻译风格锚点。"""
    rows = db.execute(  # 读取已确认双语术语
        text("SELECT canonical_en, canonical_zh FROM standard_term "
             "WHERE canonical_zh != canonical_en ORDER BY id LIMIT 30")  # 限量锚点
    ).all()  # 取得结果
    return "\n".join(f"{en} = {zh}" for en, zh in rows)  # 拼接锚点文本


def _ollama_batch(terms: list[str], anchors: str) -> list[str]:  # 调用真实 Ollama 批量翻译
    """调用 Ollama 原生批量接口，兼容数组与按术语键的对象返回。"""
    prompt = (  # 构造术语翻译提示词
        "你是军事条令术语翻译专家。请把下列美军军事术语逐条译为规范、简明的简体中文军语。\n"
        "要求：只输出 JSON 数组，元素顺序与输入完全一致，每项只写中文译名，不要解释、不要编号、不要英文。\n"
        "风格与权威对照保持一致，不得自造生僻词：\n" + anchors + "\n\n"
        "待译术语：\n" + json.dumps(terms, ensure_ascii=False) + "\n\n中文译名 JSON 数组："
    )  # 结束提示词
    base = str(_settings.ollama_base_url).rstrip("/")  # 读取配置地址
    if base.endswith("/v1"):  # 兼容 OpenAI 风格地址
        base = base[:-3]  # 还原原生根地址
    url = base + "/api/generate"  # 拼接原生生成端点
    body = json.dumps({  # 请求体
        "model": _settings.ollama_model, "prompt": prompt,  # 模型与提示词
        "format": "json", "stream": False, "options": {"temperature": 0},  # 稳定 JSON
    }).encode("utf-8")  # 编码
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})  # 请求对象
    with urllib.request.urlopen(req, timeout=180) as resp:  # 执行推理
        raw = str(json.loads(resp.read().decode("utf-8")).get("response") or "")  # 模型输出
    parsed = json.loads(raw)  # 解析 JSON
    if isinstance(parsed, list):  # 数组格式
        items = [str(x) for x in parsed]  # 转字符串
        if len(items) != len(terms):  # 长度不符不可错位
            raise ValueError(f"模型返回数组长度 {len(items)} 与输入 {len(terms)} 不符")  # 如实报错
        return items  # 返回译名
    if isinstance(parsed, dict):  # 对象格式：按术语原文取键
        out = []  # 初始化输出
        for term in terms:  # 逐项匹配
            val = parsed.get(term)  # 精确键
            if isinstance(val, list):  # 值为数组取首项
                val = val[0] if val else ""  # 取首项
            out.append(str(val or ""))  # 缺失留空
        if not any(out):  # 全部未命中
            raise ValueError(f"模型返回对象键与输入术语不匹配: {raw[:120]}")  # 如实报错
        return out  # 返回对齐结果
    raise ValueError(f"模型输出非 JSON 数组或对象: {raw[:120]}")  # 如实报错


def list_candidates(db: Session, *, status: str = "draft", limit: int = 50,
                    page: int = 1) -> dict:  # 分页查询候选译名队列
    """分页查询候选译名及状态统计。"""
    lim = max(1, min(int(limit), 200))  # 约束分页上限
    off = max(0, int(page) - 1) * lim  # 计算偏移
    counts = dict(db.execute(  # 状态分布
        text("SELECT status, COUNT(*) FROM term_translation_candidate GROUP BY status")  # 汇总
    ).all())  # 取得计数
    rows = db.execute(  # 读取候选
        text("SELECT c.*, t.element_type FROM term_translation_candidate c "
             "LEFT JOIN standard_term t ON t.term_code=c.term_code "
             "WHERE (:st='' OR c.status=:st) ORDER BY c.id DESC LIMIT :lim OFFSET :off"),
        {"st": status, "lim": lim, "off": off},  # 绑定参数
    ).mappings().all()  # 取得行
    return {  # 返回结果
        "items": [dict(r) for r in rows],  # 候选列表
        "total": int(counts.get(status, 0)) if status else sum(counts.values()),  # 当前筛选总数
        "counts": counts,  # 各状态总数
        "page": page, "limit": lim,  # 分页信息
    }  # 结束


def generate_candidates(db: Session, *, limit: int, user_id: int, user_name: str,
                        max_clearance: int) -> dict:  # 真实模型批量生成译名候选
    """用真实 Ollama 模型为无中文主名的标准术语生成候选译名。"""
    cap = max(1, min(int(limit), 500))  # 单次上限
    rows = db.execute(  # 筛选待译术语
        text("SELECT t.term_code, t.canonical_en FROM standard_term t "
             "WHERE (t.canonical_zh IS NULL OR t.canonical_zh='' OR t.canonical_zh=t.canonical_en) "
             "AND NOT EXISTS(SELECT 1 FROM term_translation_candidate c "
             "WHERE c.term_code=t.term_code AND c.status IN ('draft','approved')) "
             "ORDER BY t.id LIMIT :lim"),
        {"lim": cap},  # 绑定上限
    ).all()  # 取得待译列表
    anchors = _anchors(db)  # 权威风格锚点
    scanned = 0  # 处理计数
    inserted = 0  # 入队计数
    errors: list[str] = []  # 失败批次
    for i in range(0, len(rows), _BATCH):  # 分批推理
        chunk = rows[i:i + _BATCH]  # 当前批次
        en_list = [r[1] for r in chunk]  # 英文术语
        try:  # 失败如实记录，不臆造
            zh_list = _ollama_batch(en_list, anchors)  # 批量翻译
        except Exception as exc:  # noqa: BLE001 - 如实报错
            errors.append(f"batch {i // _BATCH + 1}: {exc}")  # 记录原因
            continue  # 继续下一批
        scanned += len(chunk)  # 累计处理
        for (code, en), zh in zip(chunk, zh_list):  # 逐条入队
            clean = clean_zh(zh)  # 清洗
            if not clean:  # 质量不合格
                continue  # 跳过
            db.execute(  # 写入候选
                text("INSERT INTO term_translation_candidate"
                     "(term_code,canonical_en,candidate_zh,channel,model,confidence,status,source_ref) "
                     "VALUES(:code,:en,:zh,'ollama',:model,0.7,'draft',:sref)"),
                {"code": code, "en": en, "zh": clean, "model": _settings.ollama_model,
                 "sref": f"ollama:{_settings.ollama_model} / batch-translation"},  # 来源留痕
            )  # 执行插入
            inserted += 1  # 累计
        db.commit()  # 每批提交
    result = {"scanned": scanned, "inserted": inserted, "errors": errors,
              "channel": "ollama", "model": _settings.ollama_model}  # 汇总结果
    audit_service.record(  # 审计留痕
        db, user_id, user_name, "term_translation_generate", "standard_term",  # 操作与对象
        resource_id="term_translation_candidate", after=result,  # 结果
        clearance=max_clearance,  # 密级
    )  # 审计完成
    db.commit()  # 提交审计
    return result  # 返回统计


def decide(db: Session, *, candidate_id: int, decision: str, user_id: int,
           user_name: str, max_clearance: int) -> dict:
    """人工批准或拒绝候选译名；批准后同步标准术语、运行术语与实例中文标签。"""
    if decision not in ("approved", "rejected"):  # 校验决策值
        raise BadRequestError("仅支持 approved/rejected")  # 明确拒绝
    row = db.execute(  # 读取候选
        text("SELECT * FROM term_translation_candidate WHERE id=:id"), {"id": int(candidate_id)}  # 绑定
    ).mappings().first()  # 取得行
    if not row:  # 不存在
        raise NotFoundError("译名候选不存在")  # 明确拒绝
    if row["status"] != "draft":  # 已复核
        raise BadRequestError(f"该候选已复核（{row['status']}）")  # 幂等保护
    backfilled = 0  # 实例回填计数
    if decision == "approved":  # 批准回写权威主名
        std = db.execute(  # 读取标准术语
            text("SELECT id, canonical_en, source_ref FROM standard_term WHERE term_code=:c"),
            {"c": row["term_code"]},  # 绑定编码
        ).mappings().first()  # 取得行
        if not std:  # 标准术语不存在
            raise NotFoundError("对应标准术语不存在")  # 明确拒绝
        anchor = json.dumps({"en": std["canonical_en"], "zh": row["candidate_zh"],
                             "channel": row["channel"], "model": row["model"],
                             "source_ref": row["source_ref"]}, ensure_ascii=False)  # 双语锚点
        db.execute(  # 更新标准术语中文主名
            text("UPDATE standard_term SET canonical_zh=:zh, source_ref=:sref, "
                 "source_authority=:auth, bilingual_anchor=:anchor, updated_at=CURRENT_TIMESTAMP WHERE id=:id"),
            {"zh": row["candidate_zh"], "sref": f"{std['source_ref'] or ''} | 译名复核批准",
             "auth": row["source_ref"], "anchor": anchor, "id": std["id"]},  # 绑定参数
        )  # 执行更新
        db.execute(  # 同步运行术语库中文主名，英文原文保留于 label_en
            text("UPDATE term SET canonical=:zh, label_en=COALESCE(label_en, :en), "
                 "updated_at=CURRENT_TIMESTAMP WHERE standard_term_code=:c AND canonical=:en"),
            {"zh": row["candidate_zh"], "en": std["canonical_en"], "c": row["term_code"]},  # 绑定参数
        )  # 执行同步
        backfilled = int(bilingual_label_service.ensure(db).get("updated", 0))  # 回填实例中文标签
    db.execute(  # 标记候选状态
        text("UPDATE term_translation_candidate SET status=:st, reviewed_at=CURRENT_TIMESTAMP WHERE id=:id"),
        {"st": decision, "id": int(candidate_id)},  # 绑定参数
    )  # 执行更新
    result = {"candidateId": int(candidate_id), "decision": decision,
              "termCode": row["term_code"], "candidateZh": row["candidate_zh"],
              "instanceLabelsBackfilled": backfilled}  # 汇总结果
    audit_service.record(  # 审计留痕
        db, user_id, user_name, "term_translation_decide", "term_translation_candidate",  # 操作与对象
        resource_id=str(candidate_id), after=result, clearance=max_clearance,  # 结果与密级
    )  # 审计完成
    db.commit()  # 提交
    return result  # 返回决策结果
