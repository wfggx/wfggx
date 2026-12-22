"""安全模块单测：密码哈希、JWT、密级模型。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.core import security  # 引入 app.core：提供本模块所需的基础能力
from app.domain.clearance import can_view, role_at_least  # 引入 app.domain.clearance：提供本模块所需的基础能力


def test_password_hash_not_plaintext(): # 调用 test_password_hash_not_plaintext：执行对应业务步骤
    h = security.hash_password("secret123", iterations=1000) # 调用 hash_password：执行对应业务步骤
    assert "secret123" not in h # 按业务契约完成当前步骤处理
    assert h.startswith("pbkdf2_sha256$") # 调用 startswith：执行对应业务步骤


def test_password_verify(): # 调用 test_password_verify：执行对应业务步骤
    h = security.hash_password("correct-horse", iterations=1000) # 调用 hash_password：执行对应业务步骤
    assert security.verify_password("correct-horse", h) # 调用 verify_password：执行对应业务步骤
    assert not security.verify_password("wrong", h) # 调用 verify_password：执行对应业务步骤


def test_password_salts_differ(): # 调用 test_password_salts_differ：执行对应业务步骤
    h1 = security.hash_password("same", iterations=1000) # 调用 hash_password：执行对应业务步骤
    h2 = security.hash_password("same", iterations=1000) # 调用 hash_password：执行对应业务步骤
    assert h1 != h2 # 按业务契约完成当前步骤处理


def test_jwt_roundtrip(): # 调用 test_jwt_roundtrip：执行对应业务步骤
    token = security.create_access_token(1, "admin", "admin", 3)  # 设定 令牌：令牌
    claims = security.decode_token(token, "access")  # 设定 claims：令牌
    assert claims["sub"] == "1" # 按业务契约完成当前步骤处理
    assert claims["role"] == "admin"  # 处理角色
    assert claims["max_clearance"] == 3  # 处理最高密级权限


def test_clearance_visibility(): # 调用 test_clearance_visibility：执行对应业务步骤
    assert can_view(3, 3) # 调用 can_view：执行对应业务步骤
    assert can_view(3, 1) # 调用 can_view：执行对应业务步骤
    assert not can_view(0, 1) # 调用 can_view：执行对应业务步骤
    assert not can_view(1, 3) # 调用 can_view：执行对应业务步骤


def test_role_hierarchy(): # 调用 test_role_hierarchy：执行对应业务步骤
    assert role_at_least("admin", "engineer") # 调用 role_at_least：执行对应业务步骤
    assert role_at_least("engineer", "analyst") # 调用 role_at_least：执行对应业务步骤
    assert not role_at_least("analyst", "engineer") # 调用 role_at_least：执行对应业务步骤
