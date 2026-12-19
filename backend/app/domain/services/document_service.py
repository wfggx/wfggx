"""文档领域服务：灌数段 1-3 编排。

控制器只传参，业务规则在此；服务层不依赖 HTTP 请求/响应对象。
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequestError, ConflictError, ContractViolationError
from app.domain.services import audit_service, doc_extract
from app.domain.services.parser import parse, verify_anchors
from app.infrastructure.repositories import document_repo

_settings = get_settings()
ALLOWED_EXT = doc_extract.SUPPORTED_EXT  # txt / pdf / docx / xlsx 统一支持


def _normalized_path(src_path: Path) -> Path:
    """规范化文本落盘路径：与原始文件同目录，{hash}.normalized.txt。"""
    return src_path.with_name(src_path.stem + ".normalized.txt")


def import_document(
    db: Session, *, filename: str, content: bytes, title: str | None,
    classification: int, idempotency_key: str | None, user_id: int, user_name: str, ip: str | None,
) -> dict:
    """段1：导入。SHA-256 去重 + 幂等，登记 document + version。"""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise BadRequestError(
            f"暂不支持 {ext or '无扩展名'} 格式，支持：TXT / PDF / Word(.docx) / Excel(.xlsx)"
        )
    if classification < 0 or classification > _settings.max_clearance_level:
        raise BadRequestError("密级超出范围")
    file_hash = hashlib.sha256(content).hexdigest()

    # 幂等键优先：命中则标记 idempotent=true 返回，不重复执行
    if idempotency_key:
        cached = document_repo.get_idempotency(db, idempotency_key)
        if cached:
            import json
            result = json.loads(cached["result_json"])
            result["idempotent"] = True
            return result

    existing = document_repo.find_by_hash(db, file_hash)
    if existing:
        result = {
            "document_id": existing["id"], "version_id": None,
            "idempotent": True, "title": existing["title"],
            "file_hash": file_hash, "page_count": existing["page_count"],
        }
        # 取最新版本 id
        row = db.execute(
            text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC LIMIT 1"),
            {"d": existing["id"]},
        ).first()
        if row:
            result["version_id"] = row[0]
        return result

    # 落盘原始二进制（溯源用）+ 抽取为带页标记的规范化文本（解析用）
    src_dir = Path(_settings.upload_dir)
    src_dir.mkdir(parents=True, exist_ok=True)
    src_path = src_dir / f"{file_hash}{ext}"
    if not src_path.exists():
        src_path.write_bytes(content)

    # 统一抽取：txt 原样，pdf/docx/xlsx 转为带 ===== PAGE n ===== 的规范化文本
    extracted = doc_extract.extract(content, filename)
    norm_path = _normalized_path(src_path)
    norm_path.write_text(extracted.text, encoding="utf-8")

    # 页数：pdf/docx/xlsx 由抽取器给出；txt 由 parse 计算（兼容旧流程）
    page_count = extracted.page_count or None
    if ext == ".txt":
        _, pages = parse(extracted.text)
        page_count = len(pages)

    # fmt 存“落盘文本形态”：PDF 保留 pdf，其余（txt/docx/xlsx 抽取后均为规范化文本）存 txt。
    # 这样无需改动 document 表 CHECK (fmt IN ('pdf','txt'))；真实原始格式由 source_path 扩展名推断。
    stored_fmt = "pdf" if ext == ".pdf" else "txt"
    doc = document_repo.create_document(
        db,
        title=title or Path(filename).stem,
        doc_no=None, revision_no=None, issuing_org=None,
        language="auto", classification=classification,
        file_hash=file_hash, source_path=str(src_path), fmt=stored_fmt,
        page_count=page_count,
    )
    ver = document_repo.create_version(
        db, document_id=doc["id"], version_no=1, version_type="original",
        language="auto", file_hash=file_hash, page_count=page_count,
    )
    result = {
        "document_id": doc["id"], "version_id": ver["id"], "idempotent": False,
        "title": title or Path(filename).stem, "file_hash": file_hash, "page_count": page_count,
    }
    if idempotency_key:
        document_repo.save_idempotency(db, idempotency_key, result)
    audit_service.record(
        db, user_id, user_name, "import", "document",
        resource_id=str(doc["id"]), after=result, clearance=classification, ip=ip,
    )
    db.commit()
    return result


def parse_structure(
    db: Session, *, document_id: int, version_id: int, idempotency_key: str | None,
    user_id: int, user_name: str,
) -> dict:
    """段2：解析分段。校验段1归属 + 锚点 100% 精确。"""
    doc = db.execute(text("SELECT * FROM document WHERE id=:id"), {"id": document_id}).mappings().first()
    if not doc:
        from app.core.errors import NotFoundError
        raise NotFoundError("文档不存在")
    ver = document_repo.get_version(db, version_id)
    if not ver or ver["document_id"] != document_id:
        raise BadRequestError("版本不属于该文档")

    if idempotency_key:
        import json
        cached = document_repo.get_idempotency(db, idempotency_key)
        if cached:
            return json.loads(cached["result_json"])

    # 下游数据守卫：该版本已有证据/对齐候选时禁止重解析（重解析会删除段落导致证据悬空/外键失败）。
    # 若以相同幂等键请求，上面已返回缓存；此处仅拦截"不同键的重复解析"。
    downstream = db.execute(
        text(
            "SELECT (SELECT COUNT(*) FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "
            "WHERE p.version_id=:v) + (SELECT COUNT(*) FROM term_alignment_candidate "
            "WHERE version_id=:v) AS n"
        ),
        {"v": version_id},
    ).scalar_one()
    if downstream:
        pc, _ = document_repo.count_paragraphs(db, version_id)
        return {
            "version_id": version_id, "paragraph_count": pc,
            "structure_node_count": 0, "pages_covered": doc.get("page_count") or 0,
            "warnings": ["该版本已有下游证据/对齐数据，跳过重解析以保护证据锚点（幂等返回）"],
            "idempotent": True,
        }

    src_path = Path(doc["source_path"])
    norm_path = _normalized_path(src_path)
    warnings: list[str] = []
    if norm_path.exists():
        # 新流程：导入时已抽取为带页标记的规范化文本
        raw = norm_path.read_text(encoding="utf-8", errors="replace")
    elif src_path.exists() and src_path.suffix.lower() == ".txt":
        # 兼容旧数据：历史导入的 TXT 没有规范化文本，直接读原文
        raw = src_path.read_text(encoding="utf-8", errors="replace")
    elif src_path.exists():
        # 旧版导入的 pdf/docx/xlsx 仅有原始二进制，现场补抽取
        extracted = doc_extract.extract(src_path.read_bytes(), src_path.name)
        norm_path.write_text(extracted.text, encoding="utf-8")
        warnings.extend(extracted.warnings)
        raw = extracted.text
    else:
        raise BadRequestError("原始文件不存在，无法解析分段")
    segments, pages = parse(raw)
    if segments and not verify_anchors(raw, segments):
        raise ContractViolationError("段落字符锚点校验失败，拒绝入库")

    payloads = [
        {"document_id": document_id, "para_index": s.para_index, "page_no": s.page_no,
         "text": s.text, "char_start": s.char_start, "char_end": s.char_end}
        for s in segments
    ]
    document_repo.replace_paragraphs(db, version_id, payloads)
    pc, sc = document_repo.count_paragraphs(db, version_id)
    # 更新页数
    db.execute(text("UPDATE document SET page_count=:p, updated_at=datetime('now') WHERE id=:id"),
               {"p": len(pages), "id": document_id})
    db.execute(text("UPDATE document_version SET page_count=:p WHERE id=:id"),
               {"p": len(pages), "id": version_id})

    result = {
        "version_id": version_id, "paragraph_count": pc,
        "structure_node_count": sc, "pages_covered": len(pages), "warnings": warnings,
    }
    if not segments:
        result["warnings"].append("未解析出任何段落")
    if idempotency_key:
        document_repo.save_idempotency(db, idempotency_key, result)
    audit_service.record(
        db, user_id, user_name, "parse", "document_version",
        resource_id=str(version_id), after={"paragraph_count": pc},
        clearance=doc["classification"],
    )
    db.commit()
    return result


def upsert_profile(
    db: Session, *, version_id: int, data: dict, confirm: bool,
    user_id: int, user_name: str,
) -> dict:
    """段3：画像 upsert。confirm=True 置 confirmed，解锁段4/5。"""
    ver = document_repo.get_version(db, version_id)
    if not ver:
        from app.core.errors import NotFoundError
        raise NotFoundError("版本不存在")
    doc = db.execute(text("SELECT * FROM document WHERE id=:id"), {"id": ver["document_id"]}).mappings().first()
    if not doc:
        from app.core.errors import NotFoundError
        raise NotFoundError("文档不存在")
    if data["classification"] > doc["classification"]:
        raise BadRequestError("画像密级不得高于文档密级")

    row = document_repo.upsert_profile(db, version_id, data, confirm, user_id)
    audit_service.record(
        db, user_id, user_name, "profile_confirm" if confirm else "profile_save",
        "doctrine_profile", resource_id=str(row["id"]),
        after={"status": row["profile_status"]}, clearance=data["classification"],
    )
    db.commit()
    return row
