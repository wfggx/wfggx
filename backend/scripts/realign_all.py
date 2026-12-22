"""用修复后的对齐算法重算全部文档的对齐候选（一次性数据修复）。

先清空已确认画像版本下的旧候选（算法已变，旧候选不再代表当前能力），
再调用 alignment_service.analyze 走与新代码一致的逻辑重新生成。
运行前须备份 DB。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.db.session import SessionLocal  # 引入 app.db.session：数据库会话工厂
from app.domain.services import alignment_service  # 引入 app.domain.services：术语对齐服务
from app.infrastructure.repositories import alignment_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力


def main() -> None: # 调用 main：执行对应业务步骤
    db = SessionLocal()  # 设定 db：数据库会话工厂
    # 找所有已确认画像版本
    versions = db.execute(text(
        "SELECT p.version_id v, v.document_id d FROM doctrine_profile p "  # 处理文档归属、版本归属
        "JOIN document_version v ON v.id=p.version_id WHERE p.profile_status='confirmed'"  # 设定 文档版本表：版本归属
    )).mappings().all() # 调用 all：执行对应业务步骤
    print(f"已确认画像版本: {[dict(v) for v in versions]}") # 调用 dict：执行对应业务步骤
    for v in versions:  # 遍历处理：v in versions:，逐项执行下方逻辑
        vid, did = v["v"], v["d"] # 传入 vid, did 参数
        old = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT COUNT(*) FROM term_alignment_candidate WHERE version_id=:v"  # 设定 版本归属：版本归属
        ), {"v": vid}).scalar_one() # 调用 scalar_one：执行对应业务步骤
        db.execute(text("DELETE FROM term_alignment_candidate WHERE version_id=:v"), {"v": vid})  # 写入数据库：版本归属
        db.commit()  # 提交事务，使本次变更与审计记录原子落库
        result = alignment_service.analyze(  # 设定 结果：术语对齐服务
            db, document_id=did, idempotency_key=None,  # 设定 文档归属：幂等键
            user_id=1, user_name="precision-fix",  # 设定 操作人标识：操作人名称
        )
        new = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT match_type, COUNT(*) n FROM term_alignment_candidate WHERE version_id=:v "  # 设定 版本归属：版本归属
            "GROUP BY match_type" # 按业务契约完成当前步骤处理
        ), {"v": vid}).mappings().all() # 调用 all：执行对应业务步骤
        print(f"doc={did} version={vid}: 旧候选 {old} → 新候选 {result['inserted']}  "  # 设定 print(f"doc：版本、结果
              f"分布 {dict((r['match_type'], r['n']) for r in new)}") # 调用 dict：执行对应业务步骤
    db.close() # 调用 close：执行对应业务步骤


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()
