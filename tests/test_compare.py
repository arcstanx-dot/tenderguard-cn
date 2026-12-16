"""Tender-vs-bid compare tests: every rule, positive and negative."""

import json

from tenderguard import compare_files, compare_texts, render_compare_markdown
from tenderguard.cli import main
from tenderguard.compare import normalize_name, normalize_section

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


def rules(result):
    return {f["rule"] for f in result["findings"]}


def coverage(result, item):
    return next(r for r in result["coverage"] if r["item"] == item)


def test_consistent_pair_has_no_high_findings():
    result = compare_texts(TENDER, BID_OK)
    assert result["summary"]["high"] == 0
    assert result["summary"]["warning"] == 0
    assert coverage(result, "project_name")["status"] == "consistent"
    assert coverage(result, "max_price")["status"] == "consistent"


def test_project_name_mismatch_is_high_with_both_evidence():
    bid = BID_OK.replace("信息化建设项目", "信息化建设工程项目")
    result = compare_texts(TENDER, bid)
    finding = next(f for f in result["findings"] if f["rule"] == "project_name_mismatch")
    assert finding["severity"] == "high"
    assert finding["tender"]["line"] and finding["bid"]["line"]
    assert finding["suggestion"]


def test_project_code_mismatch():
    bid = BID_OK.replace("SL-2027-001", "SL-2027-002")
    assert "project_code_mismatch" in rules(compare_texts(TENDER, bid))


def test_section_mismatch_and_normalisation():
    assert normalize_section("第一标段") == normalize_section("第1标段")
    assert normalize_section("标段二") == normalize_section("2标段")
    bid = BID_OK.replace("第1标段", "第二标段")
    assert "section_mismatch" in rules(compare_texts(TENDER, bid))


def test_name_normalisation_ignores_spaces_punctuation_fullwidth():
    assert normalize_name("示例 市（图书馆）项目") == normalize_name("示例市图书馆项目")
    bid = BID_OK.replace("示例市图书馆信息化建设项目", "示例市 图书馆·信息化建设项目")
    assert "project_name_mismatch" not in rules(compare_texts(TENDER, bid))


def test_total_over_cap_wan_conversion():
    bid = BID_OK.replace("1180000元", "125万元").replace(
        "壹佰壹拾捌万元整", "壹佰贰拾伍万元整")
    result = compare_texts(TENDER, bid)
    assert "total_over_cap" in rules(result)
    assert coverage(result, "max_price")["status"] == "inconsistent"


def test_total_under_cap_in_wan_is_consistent():
    bid = BID_OK.replace("1180000元", "118万元")
    result = compare_texts(TENDER, bid)
    assert "total_over_cap" not in rules(result)


def test_amount_cn_mismatch():
    bid = BID_OK.replace("壹佰壹拾捌万元整", "壹佰壹拾柒万元整")
    assert "amount_cn_mismatch" in rules(compare_texts(TENDER, bid))


def test_duration_over_requirement():
    bid = BID_OK.replace("工期：180天", "工期：200天")
    assert "duration_over" in rules(compare_texts(TENDER, bid))


def test_duration_months_converted():
    bid = BID_OK.replace("工期：180天", "工期：7个月")
    assert "duration_over" in rules(compare_texts(TENDER, bid))
    bid_ok = BID_OK.replace("工期：180天", "工期：6个月")
    assert "duration_over" not in rules(compare_texts(TENDER, bid_ok))


def test_validity_shorter_than_required():
    bid = BID_OK.replace("投标有效期：90天", "投标有效期：60天")
    assert "validity_short" in rules(compare_texts(TENDER, bid))


def test_bond_mismatch_is_warning():
    bid = BID_OK.replace("投标保证金：20000元", "投标保证金：10000元")
    result = compare_texts(TENDER, bid)
    finding = next(f for f in result["findings"] if f["rule"] == "bond_mismatch")
    assert finding["severity"] == "warning"
    assert "保函" in finding["detail"]


def test_key_person_not_detected_is_warning_not_missing():
    bid = BID_OK.replace("总监理工程师：王五\n", "")
    result = compare_texts(TENDER, bid)
    finding = next(f for f in result["findings"]
                   if f["rule"] == "chief_engineer_not_detected")
    assert finding["severity"] == "warning"
    assert "未检出≠缺失" in finding["detail"]
    assert coverage(result, "chief_engineer")["status"] == "not_extracted"


def test_bid_placeholders_are_high():
    bid = BID_OK + "\n联系人电话：【待填】\n"
    assert "bid_placeholders" in rules(compare_texts(TENDER, bid))


def test_missing_fields_are_not_extracted_never_passed():
    result = compare_texts("项目名称：某项目\n", "投标人名称：某科技有限公司\n")
    statuses = {r["item"]: r["status"] for r in result["coverage"]}
    assert statuses["project_name"] == "not_extracted"
    assert statuses["max_price"] == "not_extracted"
    assert result["summary"]["not_extracted"] >= 5
    md = render_compare_markdown(result)
    assert "未抽到" in md and "不计为通过" in md


def test_amendment_overrides_cap_and_deadline():
    bid = BID_OK.replace("1180000元", "1250000元").replace(
        "壹佰壹拾捌万元整", "壹佰贰拾伍万元整")
    amendment = (
        "# 答疑文件\n\n最高限价现更正如下：最高限价：130万元\n"
        "投标截止时间：2027年3月29日09时30分\n"
    )
    result = compare_texts(TENDER, bid, amendments=[("答疑.md", amendment)])
    assert "total_over_cap" not in rules(result)
    assert "amendment_override" in rules(result)
    assert {o["item"] for o in result["overrides"]} == {"max_price", "submission_deadline"}
    assert "答疑" in coverage(result, "submission_deadline")["note"]


def test_amendment_lower_cap_catches_overbid():
    amendment = "# 变更公告\n\n最高限价：110万元\n"
    result = compare_texts(TENDER, BID_OK, amendments=[("变更.md", amendment)])
    assert "total_over_cap" in rules(result)


def test_role_mismatch_warns_but_still_compares():
    result = compare_texts(BID_OK, TENDER)
    assert result["warnings"]
    assert result["coverage"]


def test_json_structure_is_stable_and_serialisable():
    result = compare_texts(TENDER, BID_OK)
    payload = json.loads(json.dumps(result, ensure_ascii=False))
    assert set(payload) >= {"tender", "bid", "coverage", "findings", "summary"}
    assert payload["mode"] == "compare"
    assert payload["tender"]["requirements"]["max_price"]["value"] == 1200000
    assert payload["bid"]["responses"]["total_price"]["value"] == 1180000
    for row in payload["coverage"]:
        assert row["status"] in {
            "consistent", "inconsistent", "not_extracted", "not_checked"}


def test_every_finding_has_suggestion():
    bid = BID_OK.replace("工期：180天", "工期：200天")
    result = compare_texts(TENDER, bid)
    assert result["findings"]
    assert all(f["suggestion"] for f in result["findings"])


def test_cli_compare_exit_codes(tmp_path, capsys):
    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID_OK, encoding="utf-8")
    assert main(["compare", str(tender), str(bid)]) == 0
    bid.write_text(BID_OK.replace("工期：180天", "工期：200天"), encoding="utf-8")
    assert main(["compare", str(tender), str(bid)]) == 1
    assert main(["compare", str(tender), str(bid), "--fail-on", "never"]) == 0
    capsys.readouterr()


def test_cli_compare_json_and_out(tmp_path, capsys):
    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID_OK, encoding="utf-8")
    assert main(["compare", str(tender), str(bid), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["high"] == 0
    out = tmp_path / "report.md"
    assert main(["compare", str(tender), str(bid), "--out", str(out)]) == 0
    assert "对照覆盖表" in out.read_text(encoding="utf-8")
    # --out must not overwrite a source file
    assert main(["compare", str(tender), str(bid), "--out", str(bid)]) == 2


def test_cli_compare_amendment_flag(tmp_path, capsys):
    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    amend = tmp_path / "amend.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID_OK.replace("1180000元", "1250000元").replace(
        "壹佰壹拾捌万元整", "壹佰贰拾伍万元整"), encoding="utf-8")
    amend.write_text("# 答疑文件\n\n最高限价：130万元\n", encoding="utf-8")
    assert main(["compare", str(tender), str(bid)]) == 1
    assert main(["compare", str(tender), str(bid),
                 "--amendment", str(amend)]) == 0
    capsys.readouterr()


def test_compare_files_library_api(tmp_path):
    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID_OK, encoding="utf-8")
    result = compare_files(tender, bid)
    assert result["summary"]["high"] == 0
    assert result["tender"]["source"] == "tender.md"


def test_sample_pair_finds_cross_document_problems():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    result = compare_files(
        root / "examples" / "sample_tender.md",
        root / "examples" / "sample_bid.md",
    )
    found = rules(result)
    # Sample bid answers section 2 against a section-1 tender: the
    # multi-section guard must skip section-dependent rules instead
    # of comparing across sections.
    assert {"project_name_mismatch", "section_mismatch",
            "validity_short", "bid_placeholders"} <= found
    assert "total_over_cap" not in found
    assert "duration_over" not in found
    assert result["summary"]["high"] == 4
    assert result["coverage_status"] == "partial"
    assert coverage(result, "max_price")["status"] == "not_checked"
