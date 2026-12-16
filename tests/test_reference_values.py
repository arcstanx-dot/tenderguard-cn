"""Reference-only values （见投标人须知前附表 etc.) are not real values.

Regression: a tender stating ``项目名称：见投标人须知前附表`` had the
pointer extracted as the project name, so compare reported a false
项目名称不一致 against the bid's real name.
"""

from tenderguard.compare import compare_texts, extract_tender
from tenderguard.extract import extract_key_info
from tenderguard.text import is_reference_only

TENDER_REF = """招标文件
项目名称：见投标人须知前附表
项目编号：见招标公告
标段：详见附件
最高限价：详见附件
投标保证金：按招标文件执行
工期：按招标文件执行
投标有效期：见前附表
"""

BID = """投标文件
项目名称：某市道路工程
项目编号：ABC-001
标段：第一标段
投标总价：100万元
工期：180天
投标有效期：90天
"""


def test_reference_only_phrases():
    for value in (
        "见投标人须知前附表", "详见附件", "见招标公告", "按招标文件执行",
        "以投标人须知前附表为准", "见附件一", "详见招标文件第三章",
        "与招标文件一致", "如下", "见下表",
    ):
        assert is_reference_only(value), value
    for value in (
        "某市道路工程", "某市道路工程（详见附件）", "见义勇为广场工程",
        "第一标段", "ABC-001", "120万元",
    ):
        assert not is_reference_only(value), value


def test_reference_value_not_false_mismatch():
    result = compare_texts(TENDER_REF, BID)
    titles = [f["title"] for f in result["findings"]]
    assert "项目名称不一致" not in titles
    assert "项目编号不一致" not in titles
    assert result["summary"]["high"] == 0
    rows = {r["item"]: r for r in result["coverage"]}
    assert rows["project_name"]["status"] == "not_extracted"
    assert rows["project_code"]["status"] == "not_extracted"


def test_table_value_wins_over_reference():
    tender = TENDER_REF + "项目名称 || 某市道路工程\n项目编号 || ABC-001\n"
    req = extract_tender(tender)
    assert req["project_name"]["value"] == "某市道路工程"
    assert req["project_code"]["value"] == "ABC-001"
    result = compare_texts(tender, BID)
    rows = {r["item"]: r for r in result["coverage"]}
    assert rows["project_name"]["status"] == "consistent"
    assert rows["project_code"]["status"] == "consistent"


def test_reference_without_real_value_is_not_extracted():
    req = extract_tender(TENDER_REF)
    for field in ("project_name", "project_code", "section", "max_price",
                  "bond", "duration", "validity"):
        assert req[field] is None, field
    # check 单文件关键信息同样不把指引句展示为真值
    labels = {item["label"] for item in extract_key_info(TENDER_REF)}
    assert "项目名称" not in labels
    assert "预算/最高限价" not in labels
    assert "工期/服务期" not in labels


def test_normal_values_unaffected():
    tender = """招标文件
项目名称：某市道路工程
项目编号：ABC-001
最高限价：120万元
工期：180天
投标有效期：90天
"""
    req = extract_tender(tender)
    assert req["project_name"]["value"] == "某市道路工程"
    assert req["max_price"]["value"] == 1_200_000
    assert req["duration"]["value"] == 180
    info = {i["label"]: i["value"] for i in extract_key_info(tender)}
    assert info["项目名称"] == "某市道路工程"
    # 真不一致仍然报高危
    bid = BID.replace("某市道路工程", "另一条道路工程")
    result = compare_texts(tender, bid)
    assert "项目名称不一致" in [f["title"] for f in result["findings"]]
