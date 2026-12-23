"""上传即抽画像单元测试：验证真实条令首页格式、证据锚点与密级安全边界。"""
from __future__ import annotations  # 启用延迟注解，保持与生产代码一致

from app.domain.services.profile_extractor import extract_profile  # 引入画像自动抽取主入口


def test_extract_atp_cover_with_chinese_title():  # 中文标题紧邻文号时不得截断末段
    """真实 ATP 3-21.21 封面：文号、机构、月份日期、联合旧版别名。"""
    head = (  # 组装带页标记的规范化文本
        "===== PAGE 1 =====\n"  # 第 1 页起始标记
        "*ATP 3-21.21 (FM 3-21.21)\n"  # 主文号及括号别名
        "SBCT Infantry Battalion\n"  # 条令标题
        "MARCH 2016\n"  # 出版月份与年份
        "*This publication supersedes FM 3-21.21, 08 April 2003.\n"  # 旧版说明，不得误取
        "Headquarters, Department of the Army\n"  # 发布机构
    )
    r = extract_profile(text=head, filename="abc.pdf",  # 调用抽取入口
                        title="ATP 3-21.21斯特赖克旅战斗队步兵营.pdf", classification=0)
    assert r["doc_no"] == "ATP 3-21.21"  # 文号末段 .21 必须完整
    assert "FM 3-21.21" in r["alias_doc_nos"]  # 旧版编号保留为别名
    assert r["issuing_org"] == "Headquarters, Department of the Army"  # 机构识别
    assert r["effective_from"] == "2016-03"  # 取出版日期而非 2003 旧版日期
    assert r["language"] == "en"  # 英文正文判定
    assert r["classification"] == 0  # 密级沿用上传者选择
    assert r["ready_to_confirm"] is True  # 满足自动确认建议
    assert r["evidence"]["docNo"]["source"] == "title"  # 证据锚点指向标题


def test_extract_multiservice_joint_publication():  # 多军种联合出版不得产生编号碎片
    """真实 ATP 4-02.7 / MCRP / NTTP / AFTTP 联合封面与 PDF 断词。"""
    head = (  # 组装联合条令首页文本
        "===== PAGE 1 =====\n"  # 页标记
        "*ATP 4-02.7\n*MCRP 4-11.1F\n*NTTP 4-02.7\n*AFTTP 3-42.3\n"  # 四军种并列文号
        "MULTI-SERVICE TACTICS, TECHNIQUES, AND PROCEDURES FOR HEALTH SERVICE SUPPORT\n"  # 主题标题
        "IN A CHEMICAL, BIOLOGICAL, RADIOLOGICAL, AND NUCLEAR ENVIRONMENT\n"  # 副标题
        "MARCH 2016\n"  # 出版日期
        "*This publication supersedes FM 4- 02.7/MCRP 4 -11.1F/NTTP 4- 02.7, dated 15 July 2009.\n"  # PDF 断词旧版句
    )
    r = extract_profile(text=head, filename="joint.pdf",  # 调用抽取入口
                        title="ATP 4-02.7.pdf", classification=1)
    assert r["doc_no"] == "ATP 4-02.7"  # 主文号来自标题
    assert set(r["alias_doc_nos"]) == {"MCRP 4-11.1F", "NTTP 4-02.7", "AFTTP 3-42.3"}  # 别名完整且无碎片
    assert "health service support" in r["domain_tags"]  # 卫勤领域命中
    assert "cbrn" in r["domain_tags"]  # 化生放核领域命中
    assert r["effective_from"] == "2016-03"  # 未误取 2009 旧版日期
    assert r["classification"] == 1  # 密级未被自动升级


def test_extract_full_day_iso_and_revision():  # 带日日期与显式修订号
    """首页出现完整日期和 Change 声明时可精确抽取。"""
    head = ("===== PAGE 1 =====\n"  # 页标记
            "ATP 3-20.15\nTANK PLATOON\n"  # 文号与标题
            "Washington, DC, 10 July 2025\n"  # 精确到日的出版日期
            "Change 2\n"  # 修订号声明
            "HEADQUARTERS, DEPARTMENT OF THE ARMY\n")  # 机构
    r = extract_profile(text=head, filename="x.pdf", title=None, classification=0)  # 调用抽取入口
    assert r["doc_no"] == "ATP 3-20.15"  # 从首页抽取文号
    assert r["effective_from"] == "2025-07-10"  # 精确到日的 ISO 日期
    assert r["revision_no"] == "Change 2"  # 显式修订号
    assert r["evidence"]["effectiveFrom"]["source"] == "page1"  # 证据来源正确


def test_no_metadata_keeps_warnings_and_not_ready():  # 无元数据时不臆造画像
    """纯正文文本不含任何身份元数据时给出人工核对提示。"""
    r = extract_profile(text="===== PAGE 1 =====\nThe unit moves to the objective.",  # 纯正文
                        filename="notes.txt", title="笔记", classification=0)
    assert r["doc_no"] is None  # 不臆造文号
    assert r["issuing_org"] is None  # 不臆造机构
    assert r["ready_to_confirm"] is False  # 不允许自动确认
    assert len(r["warnings"]) >= 2  # 给出人工核对提示


def test_chinese_doctrine_detection():  # 中文条令语言与密级边界
    """中文条令文本判定为 zh，且密级原样保留。"""
    head = ("===== PAGE 1 =====\n"  # 页标记
            "中国人民解放军作战条令\n"  # 中文标题
            "2025-06-01 发布\n"  # ISO 日期
            "战术级机动与机动战\n")  # 中文主题
    r = extract_profile(text=head, filename="zh.txt", title="中文条令",  # 调用抽取入口
                        classification=2)
    assert r["language"] == "zh"  # 中文语言判定
    assert r["classification"] == 2  # 密级原样保留不自动推断
