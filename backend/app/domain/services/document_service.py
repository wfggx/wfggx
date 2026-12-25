"""文档领域服务：灌数段 1-3 编排。

控制器只传参，业务规则在此；服务层不依赖 HTTP 请求/响应对象。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import hashlib  # 引入 hashlib：提供本模块所需的基础能力
import json  # 序列化画像抽取证据到 meta_json
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.errors import BadRequestError, ConflictError, ContractViolationError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service, doc_extract, profile_extractor  # 引入 app.domain.services：审计服务与画像自动抽取
from app.domain.services.parser import parse, verify_anchors  # 引入 app.domain.services.parser：提供本模块所需的基础能力
from app.infrastructure.repositories import document_repo  # 引入 app.infrastructure.repositories：文档仓储

_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）
ALLOWED_EXT = doc_extract.SUPPORTED_EXT  # txt / pdf / docx / xlsx 统一支持


def _normalized_path(src_path: Path) -> Path: # 调用 _normalized_path：执行对应业务步骤
    """规范化文本落盘路径：与原始文件同目录，{hash}.normalized.txt。"""
    return src_path.with_name(src_path.stem + ".normalized.txt") # 调用 with_name：执行对应业务步骤


def _apply_extracted_profile(  # 落库自动抽取画像并写审计
    db: Session, *, version_id: int, prof: dict, confirm: bool,  # 版本归属、画像候选、确认策略
    user_id: int, user_name: str, clearance: int,  # 操作人标识与审计密级
) -> dict:  # 返回画像摘要
    """把自动抽取结果写入 doctrine_profile（含证据锚点）并留审计轨迹。"""
    row = document_repo.upsert_profile(  # 写入画像主字段与状态
        db, version_id=version_id, data=prof, confirm=confirm, user_id=user_id,
    )
    meta = {  # 抽取过程元数据，支撑九维来源契约与人工复核
        "auto_extracted": True,  # 标记来源为上传自动抽取
        "extractor": "profile_rule_v1",  # 抽取器版本，便于后续演进对比
        "confidence": prof["confidence"],  # 综合置信度
        "ready_to_confirm": prof["ready_to_confirm"],  # 自动确认建议
        "alias_doc_nos": prof["alias_doc_nos"],  # 联合出版编号别名
        "evidence": prof["evidence"],  # 字段级证据锚点
        "warnings": prof["warnings"],  # 人工核对提示
    }
    db.execute(  # 仅更新 meta_json，不触碰画像主字段
        text("UPDATE doctrine_profile SET meta_json=:m WHERE version_id=:v"),
        {"m": json.dumps(meta, ensure_ascii=False), "v": version_id},
    )
    audit_service.record(  # 审计记录确认或草稿保存动作
        db, user_id, user_name, "profile_confirm" if confirm else "profile_extract",  # 动作码
        "doctrine_profile", resource_id=str(row["id"]),  # 审计资源
        after={"status": row["profile_status"], "auto": True,  # 状态与自动标记
               "confidence": prof["confidence"], "doc_no": prof["doc_no"]},  # 置信度与文号
        clearance=clearance,  # 审计密级
    )
    return {  # 返回画像摘要，供导入结果即时展示
        "profileStatus": row["profile_status"],  # 画像状态
        "docNo": prof["doc_no"], "issuingOrg": prof["issuing_org"],  # 文号与发布机构
        "effectiveFrom": prof["effective_from"], "domainTags": prof["domain_tags"],  # 生效日期与领域标签
        "levelTags": prof["level_tags"], **meta,  # 层级标签与证据元数据
    }


def import_document( # 调用 import_document：执行对应业务步骤
    db: Session, *, filename: str, content: bytes, title: str | None,  # 处理标题
    classification: int, idempotency_key: str | None, user_id: int, user_name: str, ip: str | None,  # 处理幂等键、密级、操作人名称、操作人标识
    auto_confirm_profile: bool = True,  # 上传后自动确认画像策略，默认开启以保证文档即刻可用
) -> dict: # 按业务契约完成当前步骤处理
    """段1：导入。SHA-256 去重 + 幂等 + 段1.5 画像自动抽取，登记 document + version。"""
    ext = Path(filename).suffix.lower() # 调用 lower：执行对应业务步骤
    if ext not in ALLOWED_EXT:  # 条件判定：ext not in ALLOWED_EXT:，命中后进入对应处理分支
        raise BadRequestError(  # 抛出异常：BadRequestError(，中止当前流程并向上层传播
            f"暂不支持 {ext or '无扩展名'} 格式，支持：TXT / PDF / Word(.docx) / Excel(.xlsx)" # 调用 Excel：执行对应业务步骤
        )
    if classification < 0 or classification > _settings.max_clearance_level:  # 条件判定：密级，命中后进入对应处理分支
        raise BadRequestError("密级超出范围")  # 抛出异常：BadRequestError("密级超出范围")，中止当前流程并向上层传播
    file_hash = hashlib.sha256(content).hexdigest() # 调用 hexdigest：执行对应业务步骤

    # 幂等键优先：命中则标记 idempotent=true 返回，不重复执行
    if idempotency_key:
        cached = document_repo.get_idempotency(db, idempotency_key)  # 设定 cached：幂等键、文档仓储
        if cached:  # 条件判定：cached:，命中后进入对应处理分支
            import json  # 引入 json：提供本模块所需的基础能力
            result = json.loads(cached["result_json"])  # 设定 结果：结果
            result["idempotent"] = True  # 设定 结果：结果
            return result  # 返回结果，作为本步骤输出

    existing = document_repo.find_by_hash(db, file_hash)  # 设定 existing：文档仓储
    if existing:  # 条件判定：existing:，命中后进入对应处理分支
        result = {  # 设定 结果：结果
            "document_id": existing["id"], "version_id": None,  # 处理文档归属、版本归属
            "idempotent": True, "title": existing["title"],  # 处理标题
            "file_hash": file_hash, "page_count": existing["page_count"], # 映射 file_hash → file_hash, "page_count": existing["page_count"]，用于筛选与中文展示
        }
        # 取最新版本 id
        row = db.execute(
            text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC LIMIT 1"),  # 设定 文档版本表、文档归属：文档版本表、文档归属
            {"d": existing["id"]}, # 按业务契约完成当前步骤处理
        ).first() # 调用 first：执行对应业务步骤
        if row:  # 条件判定：row:，命中后进入对应处理分支
            result["version_id"] = row[0]  # 设定 版本归属、结果：版本归属、结果
        return result  # 返回结果，作为本步骤输出

    # 落盘原始二进制（溯源用）+ 抽取为带页标记的规范化文本（解析用）
    src_dir = Path(_settings.upload_dir)
    src_dir.mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在
    src_path = src_dir / f"{file_hash}{ext}" # 设定 src_path：保存当前步骤处理结果
    if not src_path.exists():  # 条件判定：not src_path.exists():，命中后进入对应处理分支
        src_path.write_bytes(content) # 调用 write_bytes：执行对应业务步骤

    # 统一抽取：txt 原样，pdf/docx/xlsx 转为带 ===== PAGE n ===== 的规范化文本
    extracted = doc_extract.extract(content, filename)
    norm_path = _normalized_path(src_path) # 调用 _normalized_path：执行对应业务步骤
    norm_path.write_text(extracted.text, encoding="utf-8") # 调用 write_text：将结果写入文件

    # 段1.5：上传即抽画像，自动回填文档管理属性与画像候选（附字段级证据）
    prof = profile_extractor.extract_profile(  # 从标题、文件名与首页抽取画像
        text=extracted.text, filename=filename, title=title, classification=classification,
    )

    # 页数：pdf/docx/xlsx 由抽取器给出；txt 由 parse 计算（兼容旧流程）
    page_count = extracted.page_count or None
    if ext == ".txt":  # 条件判定：ext == ".txt":，命中后进入对应处理分支
        _, pages = parse(extracted.text) # 调用 parse：执行对应业务步骤
        page_count = len(pages) # 调用 len：获取集合长度

    # fmt 存“落盘文本形态”：PDF 保留 pdf，其余（txt/docx/xlsx 抽取后均为规范化文本）存 txt。
    # 这样无需改动 document 表 CHECK (fmt IN ('pdf','txt'))；真实原始格式由 source_path 扩展名推断。
    stored_fmt = "pdf" if ext == ".pdf" else "txt"
    doc = document_repo.create_document(  # 设定 doc：文档仓储
        db,  # 处理db,
        title=title or Path(filename).stem,  # 接收标题入参，供本步骤按该维度处理
        doc_no=prof["doc_no"], revision_no=prof["revision_no"], issuing_org=prof["issuing_org"],  # 回填自动抽取的身份字段
        language=prof["language"], classification=classification,  # 回填语言判定，密级沿用用户选择
        effective_from=prof["effective_from"], effective_to=prof["effective_to"],  # 回填生效/失效日期
        file_hash=file_hash, source_path=str(src_path), fmt=stored_fmt, # 调用 str：转换为字符串
        page_count=page_count, # 设定 page_count：保存当前步骤处理结果
    )
    ver = document_repo.create_version(  # 设定 ver：文档仓储
        db, document_id=doc["id"], version_no=1, version_type="original",  # 设定 文档归属：文档归属
        language=prof["language"], file_hash=file_hash, page_count=page_count, # 设定 language：保存当前步骤处理结果
    )
    auto_confirm = auto_confirm_profile and prof["ready_to_confirm"]  # 仅在抽取达标且策略允许时自动确认
    profile_summary = _apply_extracted_profile(  # 落画像与证据，写审计
        db, version_id=ver["id"], prof=prof, confirm=auto_confirm,
        user_id=user_id, user_name=user_name, clearance=classification,
    )
    result = {  # 设定 结果：结果
        "document_id": doc["id"], "version_id": ver["id"], "idempotent": False,  # 处理文档归属、版本归属
        "title": title or Path(filename).stem, "file_hash": file_hash, "page_count": page_count,  # 处理标题
        "profile": profile_summary,  # 返回自动抽取画像摘要，供导入结果即时展示
    }
    if idempotency_key:  # 条件判定：幂等键，命中后进入对应处理分支
        document_repo.save_idempotency(db, idempotency_key, result)  # 执行调用：幂等键、文档仓储、结果
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "import", "document",  # 处理操作人名称、浏览器文档对象、操作人标识
        resource_id=str(doc["id"]), after=result, clearance=classification, ip=ip,  # 设定 resource_id：密级、密级权限、结果
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出


def parse_structure( # 调用 parse_structure：执行对应业务步骤
    db: Session, *, document_id: int, version_id: int, idempotency_key: str | None,  # 处理幂等键、文档归属、版本归属
    user_id: int, user_name: str,  # 处理操作人名称、操作人标识
) -> dict: # 按业务契约完成当前步骤处理
    """段2：解析分段。校验段1归属 + 锚点 100% 精确。"""
    doc = db.execute(text("SELECT * FROM document WHERE id=:id"), {"id": document_id}).mappings().first()  # 设定 doc：文档归属、浏览器文档对象
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    ver = document_repo.get_version(db, version_id)  # 设定 ver：文档仓储、版本归属
    if not ver or ver["document_id"] != document_id:  # 条件判定：文档归属，命中后进入对应处理分支
        raise BadRequestError("版本不属于该文档")  # 抛出异常：BadRequestError("版本不属于该文档")，中止当前流程并向上层传播

    if idempotency_key:  # 条件判定：幂等键，命中后进入对应处理分支
        import json  # 引入 json：提供本模块所需的基础能力
        cached = document_repo.get_idempotency(db, idempotency_key)  # 设定 cached：幂等键、文档仓储
        if cached:  # 条件判定：cached:，命中后进入对应处理分支
            return json.loads(cached["result_json"]) # 调用 loads：解析 JSON 文本为对象

    # 下游数据守卫：该版本已有段落或任何引用段落的下游数据时禁止重解析，
    # 重解析会 DELETE FROM paragraph 导致证据悬空与外键失败。
    # M40 修复：原守卫只检查 evidence/term_alignment_candidate，遗漏了
    # translation 与 extraction_result，导致已有译文的存量文档全链路 500。
    downstream = db.execute(
        text(  # 统计已有段落与全部引用段落的真实下游行
            "SELECT (SELECT COUNT(*) FROM paragraph WHERE version_id=:v) "  # 已有段落本身
            "+ (SELECT COUNT(*) FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "  # 证据锚点
            "WHERE p.version_id=:v) + (SELECT COUNT(*) FROM term_alignment_candidate "  # 术语对齐候选
            "WHERE version_id=:v) + (SELECT COUNT(*) FROM translation t "  # 段落译文
            "JOIN paragraph p ON p.id=t.para_id WHERE p.version_id=:v) "  # 限定版本归属
            "+ (SELECT COUNT(*) FROM extraction_result er "  # 抽取候选结果
            "JOIN paragraph p ON p.id=er.para_id WHERE p.version_id=:v) AS n"  # 限定版本归属
        ),
        {"v": version_id},  # 绑定版本编号
    ).scalar_one()  # 取得下游数据总数
    if downstream:  # 条件判定：已有段落或下游数据，幂等返回
        pc, _ = document_repo.count_paragraphs(db, version_id)  # 设定 pc, _：文档仓储、版本归属
        return { # 返回当前计算或渲染结果
            "version_id": version_id, "paragraph_count": pc,  # 处理版本归属
            "structure_node_count": 0, "pages_covered": doc.get("page_count") or 0, # 映射 structure_node_count → 0, "pages_covered": doc.get("page_count") or 0，用于筛选与中文展示
            "warnings": ["该版本已有段落/译文/证据/对齐数据，跳过重解析以保护段落锚点（幂等返回）"], # 明确幂等保护原因
            "idempotent": True, # 映射 idempotent → True，用于筛选与中文展示
        }

    src_path = Path(doc["source_path"]) # 调用 Path：执行对应业务步骤
    norm_path = _normalized_path(src_path) # 调用 _normalized_path：执行对应业务步骤
    warnings: list[str] = [] # 接口入参 warnings，由调用方按契约传入
    if norm_path.exists():  # 条件判定：norm_path.exists():，命中后进入对应处理分支
        # 新流程：导入时已抽取为带页标记的规范化文本
        raw = norm_path.read_text(encoding="utf-8", errors="replace")
    elif src_path.exists() and src_path.suffix.lower() == ".txt":  # 条件判定：f src_path.exists() and src_path.suffix.lower，命中后进入对应处理分支
        # 兼容旧数据：历史导入的 TXT 没有规范化文本，直接读原文
        raw = src_path.read_text(encoding="utf-8", errors="replace")
    elif src_path.exists():  # 条件判定：f src_path.exists():，命中后进入对应处理分支
        # 旧版导入的 pdf/docx/xlsx 仅有原始二进制，现场补抽取
        extracted = doc_extract.extract(src_path.read_bytes(), src_path.name)
        norm_path.write_text(extracted.text, encoding="utf-8") # 调用 write_text：将结果写入文件
        warnings.extend(extracted.warnings) # 调用 extend：批量合并条目
        raw = extracted.text # 设定 raw：保存当前步骤处理结果
    else:  # 兜底分支：上述条件均未命中时执行
        raise BadRequestError("原始文件不存在，无法解析分段")  # 抛出异常：BadRequestError("原始文件不存在，无法解析分段")，中止当前流程并向上层传播
    segments, pages = parse(raw) # 调用 parse：执行对应业务步骤
    if segments and not verify_anchors(raw, segments):  # 条件判定：segments and not verify_anchors(raw, segments，命中后进入对应处理分支
        raise ContractViolationError("段落字符锚点校验失败，拒绝入库")  # 抛出异常：ContractViolationError("段落字符锚点校验失败，拒绝入库")，中止当前流程并向上层传播

    payloads = [ # 设定 payloads：保存当前步骤处理结果
        {"document_id": document_id, "para_index": s.para_index, "page_no": s.page_no,  # 处理文档归属
         "text": s.text, "char_start": s.char_start, "char_end": s.char_end}  # 处理字符起始偏移、字符结束偏移
        for s in segments  # 遍历处理：s in segments，逐项执行下方逻辑
    ]
    document_repo.replace_paragraphs(db, version_id, payloads)  # 执行调用：文档仓储、版本归属
    pc, sc = document_repo.count_paragraphs(db, version_id)  # 设定 pc, sc：文档仓储、版本归属
    # 更新页数
    db.execute(text("UPDATE document SET page_count=:p, updated_at=datetime('now') WHERE id=:id"),
               {"p": len(pages), "id": document_id})  # 执行调用：文档归属
    db.execute(text("UPDATE document_version SET page_count=:p WHERE id=:id"),  # 写入数据库：文档版本表
               {"p": len(pages), "id": version_id})  # 执行调用：版本归属

    result = {  # 设定 结果：结果
        "version_id": version_id, "paragraph_count": pc,  # 处理版本归属
        "structure_node_count": sc, "pages_covered": len(pages), "warnings": warnings, # 映射 structure_node_count → sc, "pages_covered": len(pages), "warnings": warnings，用于筛选与中文展示
    }
    if not segments:  # 条件判定：not segments:，命中后进入对应处理分支
        result["warnings"].append("未解析出任何段落")  # 执行调用：结果
    if idempotency_key:  # 条件判定：幂等键，命中后进入对应处理分支
        document_repo.save_idempotency(db, idempotency_key, result)  # 执行调用：幂等键、文档仓储、结果
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "parse", "document_version",  # 处理文档版本表、操作人名称、操作人标识
        resource_id=str(version_id), after={"paragraph_count": pc},  # 设定 resource_id：版本归属
        clearance=doc["classification"],  # 设定 密级权限：密级
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出


def upsert_profile( # 调用 upsert_profile：执行对应业务步骤
    db: Session, *, version_id: int, data: dict, confirm: bool,  # 处理版本归属
    user_id: int, user_name: str,  # 处理操作人名称、操作人标识
) -> dict: # 按业务契约完成当前步骤处理
    """段3：画像 upsert。confirm=True 置 confirmed，解锁段4/5。"""
    ver = document_repo.get_version(db, version_id)  # 设定 ver：文档仓储、版本归属
    if not ver:  # 条件判定：not ver:，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("版本不存在")  # 抛出异常：NotFoundError("版本不存在")，中止当前流程并向上层传播
    doc = db.execute(text("SELECT * FROM document WHERE id=:id"), {"id": ver["document_id"]}).mappings().first()  # 设定 doc：文档归属、浏览器文档对象
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    if data["classification"] > doc["classification"]:  # 条件判定：密级，命中后进入对应处理分支
        raise BadRequestError("画像密级不得高于文档密级")  # 抛出异常：BadRequestError("画像密级不得高于文档密级")，中止当前流程并向上层传播

    row = document_repo.upsert_profile(db, version_id, data, confirm, user_id)  # 设定 row：文档仓储、版本归属、操作人标识
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "profile_confirm" if confirm else "profile_save",  # 处理操作人名称、操作人标识
        "doctrine_profile", resource_id=str(row["id"]), # 调用 str：转换为字符串
        after={"status": row["profile_status"]}, clearance=data["classification"],  # 设定 after：密级、密级权限、状态
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return row # 返回当前计算或渲染结果


def extract_profile_for_document(  # 存量文档重抽画像
    db: Session, *, document_id: int, confirm: bool,  # 文档归属、确认策略
    user_id: int, user_name: str, max_clearance: int,  # 操作人标识与密级权限
) -> dict:  # 返回画像摘要与字段明细
    """为已导入但缺少画像的存量文档补抽画像，并回填管理属性。"""
    doc = document_repo.get_document(db, document_id, max_clearance)  # 校验文档可见性与密级
    if not doc:  # 条件判定：文档不存在或无权查看
        raise NotFoundError("文档不存在")  # 抛出 404 业务错误
    ver = db.execute(  # 取最新版本
        text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC, id DESC LIMIT 1"),
        {"d": document_id},
    ).first()  # 读取首行
    if not ver:  # 版本缺失时不继续
        raise BadRequestError("文档无版本，无法抽取画像")  # 抛出明确的业务错误
    src_path = Path(doc["source_path"])  # 原始落盘路径
    norm_path = _normalized_path(src_path)  # 规范化文本路径
    if norm_path.exists():  # 优先使用带页标记的规范化文本
        doc_text = norm_path.read_text(encoding="utf-8", errors="replace")  # 读取规范化文本
    elif src_path.exists() and src_path.suffix.lower() == ".txt":  # 兼容历史 TXT
        doc_text = src_path.read_text(encoding="utf-8", errors="replace")  # 直接读取原文
    elif src_path.exists():  # 旧版二进制现场补抽取
        extracted = doc_extract.extract(src_path.read_bytes(), src_path.name)  # 调用多格式抽取
        norm_path.write_text(extracted.text, encoding="utf-8")  # 落规范化文本，供后续复用
        doc_text = extracted.text  # 使用抽取文本
    else:  # 原始文件丢失
        raise BadRequestError("原始文件不存在，无法抽取画像")  # 抛出明确的业务错误
    prof = profile_extractor.extract_profile(  # 从标题、文件名与首页抽取画像
        text=doc_text, filename=src_path.name, title=doc["title"], classification=doc["classification"],
    )
    db.execute(  # 回填 document 管理属性中的身份字段
        text("UPDATE document SET doc_no=:dn, revision_no=:rn, issuing_org=:io, language=:lang, "
             "effective_from=:ef, effective_to=:et, updated_at=datetime('now') WHERE id=:id"),
        {"dn": prof["doc_no"], "rn": prof["revision_no"], "io": prof["issuing_org"],
         "lang": prof["language"], "ef": prof["effective_from"], "et": prof["effective_to"],
         "id": document_id},
    )
    auto_confirm = confirm and prof["ready_to_confirm"]  # 仅在抽取达标时自动确认
    profile_summary = _apply_extracted_profile(  # 落画像与证据，写审计
        db, version_id=ver[0], prof=prof, confirm=auto_confirm,
        user_id=user_id, user_name=user_name, clearance=doc["classification"],
    )
    db.commit()  # 提交事务，使属性与画像原子落库
    return {"documentId": document_id, "versionId": ver[0], "profile": profile_summary,  # 返回重抽摘要
            "docNo": prof["doc_no"], "issuingOrg": prof["issuing_org"],  # 返回身份字段
            "effectiveFrom": prof["effective_from"], "language": prof["language"],  # 返回日期与语言
            "domainTags": prof["domain_tags"], "businessTypes": prof["business_types"],  # 返回三维标签
            "levelTags": prof["level_tags"], "warnings": prof["warnings"]}  # 返回提示
