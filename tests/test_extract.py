from tenderguard.extract import (
    extract_dates,
    extract_key_info,
    formal_checklist,
    scan_rejection_clauses,
)

SAMPLE = """项目名称：示例市图书馆信息化建设项目
采购人：示例市图书馆
预算金额：1200000元
投标保证金：20000元
招标文件获取时间：2027年3月1日至2027年3月8日
投标人要求澄清招标文件的截止时间：2027年3月12日17时00分
投标截止时间：2027年3月22日09时30分
开标时间：同投标截止时间
投标报价超过最高限价的，按废标处理。
未提交投标保证金的，其投标无效。
投标文件应签字、盖章并密封，附技术偏离表。
"""


def test_key_info_extraction():
    info = {item["label"]: item for item in extract_key_info(SAMPLE)}
    assert info["项目名称"]["value"] == "示例市图书馆信息化建设项目"
    assert info["项目名称"]["line"] == 1
    assert info["投标保证金"]["value"] == "20000元"
    assert "2027年3月22日" in info["投标截止时间"]["value"]


def test_key_dates_all_slots():
    dates, warnings = extract_dates(SAMPLE)
    assert dates["sale"]["datetime"].startswith("2027-03-08")
    assert dates["sale"]["time_status"] == "not_specified"
    assert dates["sale"]["time_defaulted"] is True
    assert dates["clarification"]["datetime"] == "2027-03-12 17:00"
    assert dates["submission"]["datetime"] == "2027-03-22 09:30"
    # Opening derived from "同投标截止时间".
    assert dates["opening"]["datetime"] == "2027-03-22 09:30"
    assert dates["opening"]["derived_from"] == "submission"


def test_reverse_deadline_wording():
    text = "投标人应于2027年3月22日上午9时30分前递交投标文件。\n"
    dates, _ = extract_dates(text)
    assert dates["submission"]["datetime"] == "2027-03-22 09:30"


def test_afternoon_time_conversion():
    text = "投标截止时间：2027年3月22日下午2时30分\n"
    dates, _ = extract_dates(text)
    assert dates["submission"]["datetime"] == "2027-03-22 14:30"


def test_missing_dates_warn_not_invent():
    dates, warnings = extract_dates("这是一份没有日期的文件。\n")
    assert dates == {}
    assert len(warnings) == 4


def test_rejection_clause_scan():
    clauses = scan_rejection_clauses(SAMPLE)
    keywords = {c["keyword"] for c in clauses}
    assert "按废标处理" in keywords
    assert "投标无效" in keywords
    assert all(c["severity"] == "notice" for c in clauses)
    assert all(c["line"] >= 1 and c["evidence"] for c in clauses)


def test_formal_checklist_present_and_missing():
    checklist, findings = formal_checklist(SAMPLE)
    by_item = {item["item"]: item["present"] for item in checklist}
    assert by_item["签字"] is True
    assert by_item["盖章"] is True
    assert by_item["密封"] is True
    assert by_item["偏离表"] is True
    assert findings == []

    _, findings = formal_checklist("只有一句话。\n")
    missing = {f["values"][0] for f in findings}
    assert missing == {"签字", "盖章", "密封", "偏离表"}
    assert all(f["severity"] == "warning" for f in findings)
