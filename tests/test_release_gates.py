"""Release-gate regressions: multi-section guard, amendment handling,
coverage/strict exit codes, Skill privacy wording, large-file safety."""

import json
from pathlib import Path

from tenderguard import compare_texts
from tenderguard.cli import main
from tenderguard.compare import detect_sections

ROOT = Path(__file__).resolve().parent.parent

TENDER = """# 示例项目招标文件

项目名称：示例市图书馆信息化建设项目
项目编号：SL-2027-001
标段：第一标段
最高限价：120万元
投标保证金：20000元
工期：180天
投标有效期：90天
投标截止时间：2027年3月22日09时30分
开标时间：2027年3月22日09时30分
投标人资格要求：具有独立法人资格，持有有效的营业执照。
项目经理资格要求：具有信息系统项目管理师证书。
总监理工程师资格要求：具有注册监理工程师证书。
投标报价超过最高限价的，按废标处理。
"""

BID_OK = """# 示例项目投标文件

项目名称：示例市图书馆信息化建设项目
项目编号：SL-2027-001
标段：第1标段
投标人名称：示例科技有限公司
项目经理：张三
总监理工程师：王五
投标总价：1180000元
大写：人民币壹佰壹拾捌万元整
工期：180天
投标有效期：90天
投标保证金：20000元，以银行保函形式提交
"""

DEPENDENT_RULES = {"total_over_cap", "duration_over", "bond_mismatch",
                   "project_manager_not_detected", "chief_engineer_not_detected"}


def rules(result):
    return {f["rule"] for f in result["findings"]}


def coverage(result, item):
    return next(r for r in result["coverage"] if r["item"] == item)


# --- P0-01 multi-section guard -------------------------------------------

def test_single_section_same_compares_dependents():
    bid = BID_OK.replace("1180000元", "1250000元").replace(
        "壹佰壹拾捌万元整", "壹佰贰拾伍万元整")
    result = compare_texts(TENDER, bid)
    assert "total_over_cap" in rules(result)
    assert result["section_guard"]["dependent_rules_skipped"] is False


def test_section_conflict_skips_dependents_no_cross_compare():
    bid = (BID_OK.replace("第1标段", "第二标段")
           .replace("1180000元", "1250000元")
           .replace("工期：180天", "工期：200天")
           .replace("投标保证金：20000元", "投标保证金：10000元")
           .replace("总监理工程师：王五\n", ""))
    result = compare_texts(TENDER, bid)
    assert "section_mismatch" in rules(result)
    assert not (rules(result) & DEPENDENT_RULES)  # zero cross-section verdicts
    for item in ("max_price", "duration", "bond", "chief_engineer"):
        assert coverage(result, item)["status"] == "not_checked"
    assert result["coverage_status"] == "partial"  # never a complete pass


MULTI_TENDER = TENDER + """
## 第二标段要求
标段：第二标段
最高限价：80万元
工期：120天
投标保证金：10000元
"""


def test_multi_section_tender_skips_dependents():
    # Bid total 118万 fits section 1 (120万) but not section 2 (80万);
    # duration/bond/personnel likewise differ per section. None of
    # these may be judged against the wrong section.
    result = compare_texts(MULTI_TENDER, BID_OK)
    assert result["section_guard"]["multi_section"] is True
    assert not (rules(result) & DEPENDENT_RULES)
    assert coverage(result, "max_price")["status"] == "not_checked"
    assert "多标段无法隔离" in coverage(result, "max_price")["note"]
    assert result["coverage_status"] == "partial"


def test_multi_section_bid_skips_dependents():
    bid = BID_OK + "\n## 第二标段报价\n标段：第二标段\n投标总价：700000元\n工期：100天\n"
    result = compare_texts(TENDER, bid)
    assert not (rules(result) & DEPENDENT_RULES)
    assert coverage(result, "duration")["status"] == "not_checked"


def test_both_multi_section_mixed_cannot_isolate():
    bid = BID_OK + "\n标段：第二标段\n投标总价：700000元\n"
    result = compare_texts(MULTI_TENDER, bid)
    assert result["section_guard"]["dependent_rules_skipped"] is True
    assert not (rules(result) & DEPENDENT_RULES)
    assert result["coverage_status"] == "partial"


def test_section_unidentified_is_partial_not_complete():
    tender = TENDER.replace("标段：第一标段\n", "")
    bid = BID_OK.replace("标段：第1标段\n", "")
    result = compare_texts(tender, bid)
    assert coverage(result, "section")["status"] == "not_extracted"
    assert result["coverage_status"] == "partial"


def test_requested_section_reliable_runs_dependents():
    bid = BID_OK.replace("1180000元", "1250000元").replace(
        "壹佰壹拾捌万元整", "壹佰贰拾伍万元整")
    result = compare_texts(TENDER, bid, section="第一标段")
    assert "total_over_cap" in rules(result)
    assert result["section_guard"]["dependent_rules_skipped"] is False


def test_requested_section_unreliable_skips_dependents():
    # Asking for section 2 when both files are section 1, or when the
    # tender mixes sections, must not unlock dependent rules.
    bid = BID_OK.replace("1180000元", "1250000元").replace(
        "壹佰壹拾捌万元整", "壹佰贰拾伍万元整")
    for tender, section in ((TENDER, "第二标段"), (MULTI_TENDER, "第一标段")):
        result = compare_texts(tender, bid, section=section)
        assert "total_over_cap" not in rules(result)
        assert coverage(result, "max_price")["status"] == "not_checked"
        assert result["coverage_status"] == "partial"


def test_detect_sections_ignores_generic_mentions():
    text = "本标段工期180天，各标段分别报价，分标段递交。\n标段：第一标段\n"
    assert [s["id"] for s in detect_sections(text)] == ["1"]


# --- P0-03 amendment handling --------------------------------------------

def test_amendment_cap_up_and_down():
    bid = BID_OK.replace("1180000元", "1250000元").replace(
        "壹佰壹拾捌万元整", "壹佰贰拾伍万元整")
    up = compare_texts(TENDER, bid,
                       amendments=[("答疑.md", "# 答疑文件\n最高限价：130万元\n")])
    assert "total_over_cap" not in rules(up)
    down = compare_texts(TENDER, BID_OK,
                         amendments=[("变更.md", "# 变更公告\n最高限价：110万元\n")])
    assert "total_over_cap" in rules(down)


def test_amendment_deadline_override():
    result = compare_texts(
        TENDER, BID_OK,
        amendments=[("答疑.md", "# 答疑文件\n投标截止时间：2027年3月29日09时30分\n")])
    assert "2027-03-29" in coverage(result, "submission_deadline")["tender_value"]


def test_amendment_duration_change_downgrades_high():
    # Original 180, amendment says 200, bid answers 200: no high verdict
    # may stand on the stale tender value.
    bid = BID_OK.replace("工期：180天", "工期：200天")
    result = compare_texts(
        TENDER, bid,
        amendments=[("答疑.md", "# 答疑文件\n工期现变更为200天，请各投标人注意。\n")])
    assert "amendment_unhandled_duration" in rules(result)
    duration = [f for f in result["findings"] if f["rule"] == "duration_over"]
    assert duration and duration[0]["severity"] == "warning"
    assert "可能存在未处理变更" in coverage(result, "duration")["note"]
    assert result["coverage_status"] == "partial"


def test_amendment_bond_and_validity_changes_flagged():
    result = compare_texts(
        TENDER, BID_OK,
        amendments=[("答疑.md", "# 答疑文件\n投标保证金金额调整为10000元。\n"
                                "投标有效期修改为60天。\n")])
    assert "amendment_unhandled_bond" in rules(result)
    assert "amendment_unhandled_validity" in rules(result)
    assert "可能存在未处理变更" in coverage(result, "bond")["note"]


def test_conflicting_amendments_not_auto_picked():
    bid = BID_OK.replace("1180000元", "1250000元").replace(
        "壹佰壹拾捌万元整", "壹佰贰拾伍万元整")
    result = compare_texts(
        TENDER, bid,
        amendments=[("答疑1.md", "# 答疑文件\n最高限价：130万元\n"),
                    ("答疑2.md", "# 答疑文件\n最高限价：110万元\n")])
    assert "amendment_conflict" in rules(result)
    # Neither value auto-applied: original 120万 cap still governs.
    assert "total_over_cap" in rules(result)
    assert result["coverage_status"] == "partial"


def test_amendment_parse_incomplete_marks_partial(tmp_path, capsys):
    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    amend = tmp_path / "amend.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID_OK, encoding="utf-8")
    amend.write_text("", encoding="utf-8")  # empty = incompletely parsed
    code = main(["compare", str(tender), str(bid),
                 "--amendment", str(amend), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["coverage_status"] == "partial"
    assert payload["amendments"][0]["parse_status"]["status"] != "ok"
    assert code == 2


# --- P0-04 coverage status and strict exit codes --------------------------

def _write_pair(tmp_path, tender=TENDER, bid=BID_OK):
    t, b = tmp_path / "tender.md", tmp_path / "bid.md"
    t.write_text(tender, encoding="utf-8")
    b.write_text(bid, encoding="utf-8")
    return str(t), str(b)


def test_complete_coverage_no_high_exit_zero(tmp_path, capsys):
    t, b = _write_pair(tmp_path)
    assert main(["compare", t, b, "--strict"]) == 0
    capsys.readouterr()
    result = compare_texts(TENDER, BID_OK)
    assert result["coverage_status"] == "complete"
    assert all(r["checked"] for r in result["required_items"])


def test_high_finding_exit_nonzero(tmp_path, capsys):
    t, b = _write_pair(tmp_path, bid=BID_OK.replace("工期：180天", "工期：200天"))
    assert main(["compare", t, b]) == 1
    assert main(["compare", t, b, "--strict"]) == 1
    capsys.readouterr()


def test_strict_missing_required_exit_nonzero(tmp_path, capsys):
    bid = BID_OK.replace("投标总价：1180000元\n", "").replace(
        "大写：人民币壹佰壹拾捌万元整\n", "")
    t, b = _write_pair(tmp_path, bid=bid)
    assert main(["compare", t, b]) == 0            # normal mode: compatible
    assert main(["compare", t, b, "--strict"]) == 1
    capsys.readouterr()


def test_not_applicable_items_neither_pass_nor_fail():
    # Qualification/deadline/bidder rows are manual-only (not_checked by
    # design) yet a fully-checked pair is still coverage-complete.
    result = compare_texts(TENDER, BID_OK)
    assert coverage(result, "qualification")["status"] == "not_checked"
    assert result["coverage_status"] == "complete"
    required = {r["item"] for r in result["required_items"]}
    assert "qualification" not in required


def test_parse_failure_exit_two_beats_high(tmp_path, capsys):
    # Scanned-like bid (near-empty) plus a high finding on the tender
    # side: parse failure wins with exit 2, even under --strict.
    t, b = _write_pair(tmp_path, bid="投标文件\n")
    assert main(["compare", t, b, "--strict"]) == 2
    assert main(["compare", t, b, "--fail-on", "never"]) == 2
    capsys.readouterr()


def test_markdown_states_partial_coverage():
    from tenderguard import render_compare_markdown
    md = render_compare_markdown(compare_texts("项目名称：某项目\n", "投标人名称：某公司\n"))
    assert "coverage_status" in md and "partial" in md and "部分检查" in md


# --- P0-05 Skill privacy boundary -----------------------------------------

PRIVACY_EN = (
    "TenderGuard-CN runs locally. The surrounding agent may transmit "
    "tool outputs or document excerpts to its model provider. Use the "
    "standalone CLI for sensitive documents unless the agent environment "
    "has been explicitly approved for such data."
)


def test_skill_privacy_wording_present_everywhere():
    for rel in ("skills/tenderguard-cn/SKILL.md", "README.md", "README.zh-CN.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert PRIVACY_EN in text, rel
        assert "敏感" in text, rel


def test_run_check_no_shell_and_no_source_mutation(tmp_path):
    import subprocess
    import sys
    import os
    tender = tmp_path / "tender;rm -rf.md"  # shell metachars in the name
    bid = tmp_path / "bid.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID_OK, encoding="utf-8")
    before = (tender.read_bytes(), bid.read_bytes())
    proc = subprocess.run(
        [sys.executable, str(ROOT / "skills/tenderguard-cn/scripts/run_check.py"),
         "compare", str(tender), str(bid), "--strict"],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["coverage_status"] == "complete"
    assert (tender.read_bytes(), bid.read_bytes()) == before  # unmodified
    script = (ROOT / "skills/tenderguard-cn/scripts/run_check.py").read_text(
        encoding="utf-8")
    assert "shell=True" not in script and "os.system" not in script


def test_run_check_failure_not_rewritten_as_success(tmp_path):
    import subprocess
    import sys
    import os
    proc = subprocess.run(
        [sys.executable, str(ROOT / "skills/tenderguard-cn/scripts/run_check.py"),
         "check", str(tmp_path / "missing.pdf")],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )
    assert proc.returncode == 2
    assert "不等于通过" in proc.stderr


# --- P0-06 large-file controlled behaviour --------------------------------

def test_oversized_text_not_silently_truncated():
    big_tender = TENDER + "\n补充说明：本项目按要求执行。\n" * 60000  # ~1M chars
    result = compare_texts(big_tender, BID_OK)
    assert result["tender"]["parse_status"]["characters"] >= len(big_tender) - 10
    assert result["tender"]["parse_status"]["status"] == "ok"
    assert coverage(result, "max_price")["status"] == "consistent"


def test_pyproject_license_is_spdx_not_deprecated_table():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'license = "MIT"' in text
    assert "license = {" not in text
    assert "License :: OSI Approved" not in text
