"""Personnel name extraction must not invent people from prose/tables.

Regression: a real bid document's 总监理工程师 conflict values mixed
in non-names such as 工作年限 / 理工程师 / 牵头, harvested from
personnel-table headers and prose mentions. Candidates must look like
a person's name and come from an explicit label.
"""

from tenderguard.compare import extract_bid
from tenderguard.consistency import check_consistency
from tenderguard.text import is_plausible_person_name, iter_person_names

LABELS = ["总监理工程师", "项目总监", "总监"]


def _names(text):
    return [name for _pos, name in iter_person_names(text, LABELS)]


def _person_findings(text):
    return [f for f in check_consistency(text) if f["title"] == "总监理工程师"]


def test_prose_title_words_not_extracted():
    text = (
        "总监理工程师牵头负责本项目监理工作。\n"
        "总监理工程师 牵头。\n"
        "项目总监主持召开监理例会，总监负责审核施工方案。\n"
    )
    assert _names(text) == []
    assert _person_findings(text) == []


def test_stopword_candidates_not_extracted():
    text = (
        "总监理工程师：工作年限\n"
        "总监理工程师 | 理工程师 | 职称 | 专业\n"
        "总监理工程师：牵头\n"
        "总监理工程师：注册监理工程师\n"
        "总监理工程师：项目经理\n"
        "总监理工程师：学历年龄\n"
    )
    assert _names(text) == []
    assert _person_findings(text) == []


def test_explicit_label_real_name_extracted():
    text = (
        "总监理工程师：张三\n"
        "总监理工程师（姓名）：张三\n"
        "总监理工程师 姓名：张三\n"
        "总监理工程师 | 张三 | 高级工程师\n"
    )
    assert _names(text) == ["张三", "张三", "张三", "张三"]
    assert _person_findings(text) == []
    bid = extract_bid("投标文件\n总监理工程师：张三\n")
    assert bid["chief_engineer"]["value"] == "张三"


def test_multiple_real_names_still_conflict():
    text = (
        "主要人员表\n"
        "总监理工程师：张三\n"
        "总监理工程师 | 李四 | 高级工程师\n"
        "总监理工程师牵头负责监理工作，工作年限十年。\n"
    )
    findings = _person_findings(text)
    assert len(findings) == 1
    assert findings[0]["severity"] == "high"
    assert set(findings[0]["values"]) == {"张三", "李四"}


def test_ethnic_minority_name_with_separator_extracted():
    text = "总监理工程师：买买提·阿不都\n项目经理：阿依古丽·买买提\n"
    assert _names(text) == ["买买提·阿不都"]
    assert is_plausible_person_name("买买提·阿不都")
    bid = extract_bid("投标文件\n项目经理：阿依古丽·买买提\n")
    assert bid["project_manager"]["value"] == "阿依古丽·买买提"


def test_name_validator_shape_and_titles():
    assert is_plausible_person_name("张三")
    assert is_plausible_person_name("欧阳娜娜")
    assert not is_plausible_person_name("张")
    assert not is_plausible_person_name("张三李四王")
    assert not is_plausible_person_name("工作年限")
    assert not is_plausible_person_name("理工程师")
    assert not is_plausible_person_name("王主任")
    assert not is_plausible_person_name("李总监")
    assert not is_plausible_person_name("Zhang San")


def test_compare_person_skips_table_header_words():
    bid = extract_bid(
        "投标文件\n"
        "总监理工程师 | 工作年限 | 职称\n"
        "总监理工程师：王五\n"
    )
    assert bid["chief_engineer"]["value"] == "王五"
