"""M16：52 视图标准展示形式映射与演示数据测试。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from collections import Counter  # 引入 collections：提供本模块所需的基础能力

from app.domain.services import view_presentation as vp  # 引入 app.domain.services：视图投影服务


def test_all_52_views_mapped(): # 调用 test_all_52_views_mapped：执行对应业务步骤
    assert len(vp.PRESENTATION) == 52 # 调用 len：获取集合长度
    expected_codes = { # 设定 expected_codes：保存当前步骤处理结果
        "AV-1", "AV-2", # 按业务契约完成当前步骤处理
        "CV-1", "CV-2", "CV-3", "CV-4", "CV-5", "CV-6", "CV-7", # 按业务契约完成当前步骤处理
        "DIV-1", "DIV-2", "DIV-3", # 按业务契约完成当前步骤处理
        "OV-1", "OV-2", "OV-3", "OV-4", "OV-5a", "OV-5b", "OV-6a", "OV-6b", "OV-6c", # 按业务契约完成当前步骤处理
        "PV-1", "PV-2", "PV-3", # 按业务契约完成当前步骤处理
        "SvcV-1", "SvcV-2", "SvcV-3a", "SvcV-3b", "SvcV-4", "SvcV-5", "SvcV-6", # 按业务契约完成当前步骤处理
        "SvcV-7", "SvcV-8", "SvcV-9", "SvcV-10a", "SvcV-10b", "SvcV-10c", # 按业务契约完成当前步骤处理
        "StdV-1", "StdV-2", # 按业务契约完成当前步骤处理
        "SV-1", "SV-2", "SV-3", "SV-4", "SV-5a", "SV-5b", "SV-6", "SV-7", "SV-8", # 按业务契约完成当前步骤处理
        "SV-9", "SV-10a", "SV-10b", "SV-10c", # 按业务契约完成当前步骤处理
    }
    assert set(vp.PRESENTATION) == expected_codes # 调用 set：设定字段值


def test_matrix_views_use_matrix(): # 调用 test_matrix_views_use_matrix：执行对应业务步骤
    for code in ["OV-3", "SV-3", "CV-5", "CV-6", "CV-7", "SvcV-3a", "SvcV-3b",  # 遍历处理：编码，逐项执行下方逻辑
                 "SvcV-5", "SvcV-6", "SV-5a", "SV-5b", "SV-6"]: # 按业务契约完成当前步骤处理
        assert vp.presentation_of(code) == "matrix", code  # 处理矩阵、编码


def test_sequence_and_state_and_timeline(): # 调用 test_sequence_and_state_and_timeline：执行对应业务步骤
    for code in ["OV-6c", "SvcV-10c", "SV-10c"]:  # 遍历处理：编码，逐项执行下方逻辑
        assert vp.presentation_of(code) == "sequence"  # 处理编码
    for code in ["OV-6a", "OV-6b", "SvcV-10a", "SvcV-10b", "SV-10a", "SV-10b"]:  # 遍历处理：编码，逐项执行下方逻辑
        assert vp.presentation_of(code) == "state"  # 处理编码
    for code in ["CV-3", "PV-2", "SvcV-8", "SV-8"]:  # 遍历处理：编码，逐项执行下方逻辑
        assert vp.presentation_of(code) == "timeline"  # 处理编码


def test_org_tree_er_views(): # 调用 test_org_tree_er_views：执行对应业务步骤
    assert vp.presentation_of("OV-4") == "org" # 调用 presentation_of：执行对应业务步骤
    assert vp.presentation_of("PV-1") == "org" # 调用 presentation_of：执行对应业务步骤
    assert vp.presentation_of("CV-2") == "tree" # 调用 presentation_of：执行对应业务步骤
    assert vp.presentation_of("OV-5a") == "tree" # 调用 presentation_of：执行对应业务步骤
    assert vp.presentation_of("DIV-1") == "er" # 调用 presentation_of：执行对应业务步骤
    assert vp.presentation_of("DIV-2") == "er" # 调用 presentation_of：执行对应业务步骤


def test_demo_data_shapes(): # 调用 test_demo_data_shapes：执行对应业务步骤
    d = vp.all_demo() # 调用 all_demo：执行对应业务步骤
    assert len(d) == 52 # 调用 len：获取集合长度
    assert len(d["OV-3"]["cells"]) == 25 # 调用 len：获取集合长度
    assert len(d["OV-6c"]["messages"]) >= 6 # 调用 len：获取集合长度
    assert len(d["OV-4"]["nodes"]) >= 6 # 调用 len：获取集合长度
    assert len(d["SV-8"]["items"]) >= 8  # 处理数据条目
    assert len(d["SV-1"]["nodes"]) >= 8 # 调用 len：获取集合长度
    assert len(d["OV-6b"]["states"]) >= 4 # 调用 len：获取集合长度
    assert len(d["DIV-1"]["entities"]) >= 4 # 调用 len：获取集合长度
    assert all(c["pk"] for c in d["DIV-1"]["entities"][0]["attrs"] if c["name"] == "部队编号")  # 执行调用：名称


def test_form_distribution_covers_all_forms(): # 调用 test_form_distribution_covers_all_forms：执行对应业务步骤
    dist = Counter(vp.PRESENTATION.values()) # 调用 values：执行对应业务步骤
    # 用户点名的 5 类形式必须都有视图覆盖
    for form in ["matrix", "sequence", "org", "timeline", "network"]:
        assert dist[form] >= 1, form # 按业务契约完成当前步骤处理
    assert len(dist) >= 10 # 调用 len：获取集合长度
