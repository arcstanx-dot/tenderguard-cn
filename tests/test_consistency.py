from tenderguard import check_text
from tenderguard.consistency import check_consistency, extract_placeholders


def titles(findings):
    return [f["title"] for f in findings]


def test_total_price_conflict_with_evidence_lines():
    text = "投标总价：1000000元\n其他内容\n投标总价：1050000元\n"
    findings = check_consistency(text)
    conflict = [f for f in findings if f["title"] == "投标总价"]
    assert len(conflict) == 1
    assert conflict[0]["values"] == ["1,000,000.00元", "1,050,000.00元"]
    assert [o["line"] for o in conflict[0]["occurrences"]] == [1, 3]


def test_uppercase_lowercase_mismatch():
    text = "投标总价：1185000元\n大写：人民币壹佰壹拾捌万元整\n"
    findings = check_consistency(text)
    assert any("大小写金额不一致" in t for t in titles(findings))


def test_uppercase_lowercase_match_is_clean():
    text = "投标总价：1180000元\n大写：人民币壹佰壹拾捌万元整\n"
    assert check_consistency(text) == []


def test_budget_cap_is_not_bid_total():
    text = "投标报价不得超过最高限价110万元\n投标总价：1000000元\n"
    assert check_consistency(text) == []


def test_duration_conflict_same_unit_only():
    conflict = check_consistency("工期：180天\n工期：150天\n")
    assert any("工期" in t for t in titles(conflict))
    # Cross-unit is a conversion, not a conflict.
    assert check_consistency("工期：180天\n工期：6个月\n") == []


def test_person_and_company_conflicts():
    text = (
        "投标人名称：示例科技有限公司\n"
        "投标人（盖章）：示例科技集团有限公司\n"
        "项目经理：张三\n"
        "项目经理：李四\n"
    )
    found = titles(check_consistency(text))
    assert "投标人名称" in found
    assert "项目经理" in found


def test_deadline_conflict():
    # Same field stated twice with different values conflicts; the
    # deadline and the opening are different events, so opening after
    # the deadline (same day or next day) is not a conflict.
    text = "投标截止时间：2027年3月22日09时30分\n投标截止时间：2027年3月23日09时30分\n"
    assert any("投标截止时间" in t for t in titles(check_consistency(text)))
    ok = "投标截止时间：2027年3月22日09时00分\n开标时间：2027年3月22日10时00分\n"
    assert not any("时间" in t for t in titles(check_consistency(ok)))


def test_rate_conflict():
    text = "投标费率：0.93%\n投标费率：0.85%\n"
    assert any("投标费率" in t for t in titles(check_consistency(text)))


def test_placeholders():
    text = "联系人：【待填】\n报价：XXX元\n日期：____年\n备注：TBD\n"
    placeholders = extract_placeholders(text)
    values = {p["value"] for p in placeholders}
    assert "【待填】" in values
    assert "XXX" in values
    assert "____" in values
    assert "TBD" in values
    findings = check_consistency(text)
    assert any(f["category"] == "placeholder" for f in findings)


def test_cross_reference_is_not_a_value():
    text = "项目名称：见投标人须知前附表\n项目名称：示例市图书馆信息化建设项目\n"
    assert check_consistency(text) == []


def test_check_text_summary_counts():
    result = check_text("工期：180天\n工期：150天\n联系人：【待填】\n")
    assert result["summary"]["conflicts"] == 1
    assert result["summary"]["placeholders"] == 1
    assert result["summary"]["high"] == 2
