"""安全模块单测：密码哈希、JWT、密级模型。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import security
from app.domain.clearance import can_view, role_at_least


def test_password_hash_not_plaintext():
    h = security.hash_password("secret123", iterations=1000)
    assert "secret123" not in h
    assert h.startswith("pbkdf2_sha256$")


def test_password_verify():
    h = security.hash_password("correct-horse", iterations=1000)
    assert security.verify_password("correct-horse", h)
    assert not security.verify_password("wrong", h)


def test_password_salts_differ():
    h1 = security.hash_password("same", iterations=1000)
    h2 = security.hash_password("same", iterations=1000)
    assert h1 != h2


def test_jwt_roundtrip():
    token = security.create_access_token(1, "admin", "admin", 3)
    claims = security.decode_token(token, "access")
    assert claims["sub"] == "1"
    assert claims["role"] == "admin"
    assert claims["max_clearance"] == 3


def test_clearance_visibility():
    assert can_view(3, 3)
    assert can_view(3, 1)
    assert not can_view(0, 1)
    assert not can_view(1, 3)


def test_role_hierarchy():
    assert role_at_least("admin", "engineer")
    assert role_at_least("engineer", "analyst")
    assert not role_at_least("analyst", "engineer")
