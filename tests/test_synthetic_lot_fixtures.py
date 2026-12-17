"""Additional fictional tender/bid boundary fixtures; no real documents."""

import pytest

from tenderguard import compare_files, compare_texts

NOTE = "\n本例为完全虚构的软件测试材料，不含真实工程、个人或企业信息。各字段均为人为构造，用来验证招标文件与投标文件的抽取和对照边界。\n"
IDENTITY = "项目名称：虚构测试设备项目\n项目编号：FIXTURE-2099-01\n标段：第一标段\n"
TENDER = "招标文件\n" + IDENTITY + "最高限价：200000元\n工期：60天\n投标保证金：1000元\n" + NOTE
BID = "投标文件\n" + IDENTITY + "投标人名称：虚构样例公司\n投标总价：180000元\n工期：60天\n投标保证金：1000元\n" + NOTE


def coverage(result, item):
    return next(row for row in result["coverage"] if row["item"] == item)


@pytest.mark.parametrize("reverse", [False, True])
def test_amendments_scoped_to_lots_are_order_independent(reverse):
    changes = [
        ("other-lot.md", "标段：第二标段\n最高限价：100000元\n"),
        ("same-lot.md", "标段：第1标段\n最高限价：190000元\n"),
    ]
    result = compare_texts(TENDER, BID, amendments=changes[::-1] if reverse else changes)
    assert coverage(result, "max_price")["status"] == "consistent"
    assert result["tender"]["requirements"]["max_price"]["value"] == 190000
    assert {row["item"] for row in result["overrides"]} == {"max_price"}
    assert len(result["excluded_amendments"]) == 1
    assert result["excluded_amendments"][0]["sections"] == ["第2标段"]
    assert not any(f["rule"] == "total_over_cap" for f in result["findings"])


def test_requested_lot_does_not_override_mixed_lot_guard():
    mixed = TENDER + "\n标段：第二标段\n最高限价：100000元\n工期：30天\n"
    result = compare_texts(mixed, BID, strict=True, section="第一标段")
    assert result["section_guard"]["multi_section"]
    assert result["section_guard"]["dependent_rules_skipped"]
    assert result["coverage_status"] == "partial"
    for item in ("max_price", "duration", "bond"):
        assert coverage(result, item)["status"] == "not_checked"
    assert not any(f["rule"] in {"total_over_cap", "duration_over", "bond_mismatch"}
                   for f in result["findings"])


@pytest.mark.parametrize("labelled", [False, True])
def test_unlabelled_spreadsheet_does_not_invent_price_or_duration(tmp_path, labelled):
    pytest.importorskip("openpyxl")
    from openpyxl import Workbook

    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    table = tmp_path / "table.xlsx"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text("投标文件\n" + IDENTITY + NOTE, encoding="utf-8")
    workbook = Workbook()
    if labelled:
        workbook.active.append(["投标总价（元）", "工期（天）"])
    workbook.active.append([180000, 60])
    workbook.save(table)
    workbook.close()

    result = compare_files(tender, bid, strict=True, bid_extras=[table])
    responses = result["bid"]["responses"]
    if labelled:
        assert responses["total_price"]["value"] == 180000
        assert responses["duration"]["value"] == 60
        assert coverage(result, "max_price")["status"] == "consistent"
        assert coverage(result, "duration")["status"] == "consistent"
    else:
        assert responses["total_price"] is None
        assert responses["duration"] is None
        assert coverage(result, "max_price")["status"] in {"not_extracted", "not_checked"}
        assert coverage(result, "duration")["status"] in {"not_extracted", "not_checked"}
        assert result["coverage_status"] == "partial"
