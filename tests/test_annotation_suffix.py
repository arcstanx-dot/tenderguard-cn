"""Annotation-only bracket suffixes are not part of a name.

Regression: a real bid stating the bidder once as ``某公司`` and once
as ``某公司（企业名称）`` was reported as a high-severity 投标人名称
conflict. Trailing annotations （企业名称/盖章/公章/姓名 …) merely
label the value; substantive qualifiers such as a branch name must
still distinguish entities.
"""

from tenderguard.compare import compare_texts, normalize_name
from tenderguard.consistency import check_consistency
from tenderguard.text import strip_annotation_suffix

COMPANY = "示例工程监理有限公司"


def _titles(findings):
    return [f["title"] for f in findings]


def test_strip_annotation_suffix_words():
    for suffix in ("企业名称", "投标人名称", "盖章", "公章", "盖单位章",
                   "签字", "姓名", "企业名称、盖章"):
        assert strip_annotation_suffix(f"{COMPANY}（{suffix}）") == COMPANY
    assert strip_annotation_suffix(f"{COMPANY}（企业名称）（盖章）") == COMPANY
    assert strip_annotation_suffix(f"{COMPANY}(企业名称)") == COMPANY
    # Substantive qualifiers are kept.
    assert strip_annotation_suffix(f"{COMPANY}（某市分公司）") == f"{COMPANY}（某市分公司）"
    assert strip_annotation_suffix(COMPANY) == COMPANY


def test_bidder_annotation_suffix_no_conflict():
    text = (
        f"投标人名称：{COMPANY}\n"
        f"投标人：{COMPANY}（企业名称）\n"
        f"投标单位名称：{COMPANY}（盖章）\n"
    )
    assert "投标人名称" not in _titles(check_consistency(text))


def test_different_company_still_conflict():
    text = (
        f"投标人名称：{COMPANY}\n"
        "投标人：另一家建设工程有限公司（企业名称）\n"
    )
    findings = [f for f in check_consistency(text) if f["title"] == "投标人名称"]
    assert findings and findings[0]["severity"] == "high"


def test_branch_difference_still_conflict():
    text = (
        f"投标人名称：{COMPANY}\n"
        f"投标人：{COMPANY}（某市分公司）\n"
    )
    assert "投标人名称" in _titles(check_consistency(text))


def test_person_annotation_suffix_no_conflict():
    text = (
        "总监理工程师：张三\n"
        "总监理工程师（姓名）：张三\n"
        "项目经理：李四（姓名）\n"
        "项目经理（签字）：李四\n"
    )
    titles = _titles(check_consistency(text))
    assert "总监理工程师" not in titles
    assert "项目经理" not in titles


def test_compare_name_annotation_suffix_equal():
    assert normalize_name(f"{COMPANY}（企业名称）") == normalize_name(COMPANY)
    assert normalize_name(f"{COMPANY}（某市分公司）") != normalize_name(COMPANY)
    tender = "招标文件\n项目名称：某市道路工程\n标段：第一标段\n"
    bid = "投标文件\n项目名称：某市道路工程（企业名称）\n标段：第一标段\n"
    rules = [f.get("rule") for f in compare_texts(tender, bid)["findings"]]
    assert "project_name_mismatch" not in rules
