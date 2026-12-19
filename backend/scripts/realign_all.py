"""用修复后的对齐算法重算全部文档的对齐候选（一次性数据修复）。

先清空已确认画像版本下的旧候选（算法已变，旧候选不再代表当前能力），
再调用 alignment_service.analyze 走与新代码一致的逻辑重新生成。
运行前须备份 DB。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.session import SessionLocal
from app.domain.services import alignment_service
from app.infrastructure.repositories import alignment_repo


def main() -> None:
    db = SessionLocal()
    # 找所有已确认画像版本
    versions = db.execute(text(
        "SELECT p.version_id v, v.document_id d FROM doctrine_profile p "
        "JOIN document_version v ON v.id=p.version_id WHERE p.profile_status='confirmed'"
    )).mappings().all()
    print(f"已确认画像版本: {[dict(v) for v in versions]}")
    for v in versions:
        vid, did = v["v"], v["d"]
        old = db.execute(text(
            "SELECT COUNT(*) FROM term_alignment_candidate WHERE version_id=:v"
        ), {"v": vid}).scalar_one()
        db.execute(text("DELETE FROM term_alignment_candidate WHERE version_id=:v"), {"v": vid})
        db.commit()
        result = alignment_service.analyze(
            db, document_id=did, idempotency_key=None,
            user_id=1, user_name="precision-fix",
        )
        new = db.execute(text(
            "SELECT match_type, COUNT(*) n FROM term_alignment_candidate WHERE version_id=:v "
            "GROUP BY match_type"
        ), {"v": vid}).mappings().all()
        print(f"doc={did} version={vid}: 旧候选 {old} → 新候选 {result['inserted']}  "
              f"分布 {dict((r['match_type'], r['n']) for r in new)}")
    db.close()


if __name__ == "__main__":
    main()
