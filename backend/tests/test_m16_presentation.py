"""M16：52 视图标准展示形式映射与演示数据测试。"""
from __future__ import annotations

from collections import Counter

from app.domain.services import view_presentation as vp


def test_all_52_views_mapped():
    assert len(vp.PRESENTATION) == 52
    expected_codes = {
        "AV-1", "AV-2",
        "CV-1", "CV-2", "CV-3", "CV-4", "CV-5", "CV-6", "CV-7",
        "DIV-1", "DIV-2", "DIV-3",
        "OV-1", "OV-2", "OV-3", "OV-4", "OV-5a", "OV-5b", "OV-6a", "OV-6b", "OV-6c",
        "PV-1", "PV-2", "PV-3",
        "SvcV-1", "SvcV-2", "SvcV-3a", "SvcV-3b", "SvcV-4", "SvcV-5", "SvcV-6",
        "SvcV-7", "SvcV-8", "SvcV-9", "SvcV-10a", "SvcV-10b", "SvcV-10c",
        "StdV-1", "StdV-2",
        "SV-1", "SV-2", "SV-3", "SV-4", "SV-5a", "SV-5b", "SV-6", "SV-7", "SV-8",
        "SV-9", "SV-10a", "SV-10b", "SV-10c",
    }
    assert set(vp.PRESENTATION) == expected_codes


def test_matrix_views_use_matrix():
    for code in ["OV-3", "SV-3", "CV-5", "CV-6", "CV-7", "SvcV-3a", "SvcV-3b",
                 "SvcV-5", "SvcV-6", "SV-5a", "SV-5b", "SV-6"]:
        assert vp.presentation_of(code) == "matrix", code


def test_sequence_and_state_and_timeline():
    for code in ["OV-6c", "SvcV-10c", "SV-10c"]:
        assert vp.presentation_of(code) == "sequence"
    for code in ["OV-6a", "OV-6b", "SvcV-10a", "SvcV-10b", "SV-10a", "SV-10b"]:
        assert vp.presentation_of(code) == "state"
    for code in ["CV-3", "PV-2", "SvcV-8", "SV-8"]:
        assert vp.presentation_of(code) == "timeline"


def test_org_tree_er_views():
    assert vp.presentation_of("OV-4") == "org"
    assert vp.presentation_of("PV-1") == "org"
    assert vp.presentation_of("CV-2") == "tree"
    assert vp.presentation_of("OV-5a") == "tree"
    assert vp.presentation_of("DIV-1") == "er"
    assert vp.presentation_of("DIV-2") == "er"


def test_demo_data_shapes():
    d = vp.all_demo()
    assert len(d) == 52
    assert len(d["OV-3"]["cells"]) == 25
    assert len(d["OV-6c"]["messages"]) >= 6
    assert len(d["OV-4"]["nodes"]) >= 6
    assert len(d["SV-8"]["items"]) >= 8
    assert len(d["SV-1"]["nodes"]) >= 8
    assert len(d["OV-6b"]["states"]) >= 4
    assert len(d["DIV-1"]["entities"]) >= 4
    assert all(c["pk"] for c in d["DIV-1"]["entities"][0]["attrs"] if c["name"] == "部队编号")


def test_form_distribution_covers_all_forms():
    dist = Counter(vp.PRESENTATION.values())
    # 用户点名的 5 类形式必须都有视图覆盖
    for form in ["matrix", "sequence", "org", "timeline", "network"]:
        assert dist[form] >= 1, form
    assert len(dist) >= 10
