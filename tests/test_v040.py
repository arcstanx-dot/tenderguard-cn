"""v0.4.0: amendment section scope, multi-file conflicts, budget/cap
separation, JSON purity, DOCX/XLSX header mapping, demo command."""

import json

import pytest

from tenderguard import compare_texts
from tenderguard.cli import main

NOTE = "\n本例全部为软件测试而虚构，不含真实工程或个人信息，用于确认抽取流程在有足够文字可供解析时，对每个字段仍然保留可复核的边界。\n"
BASE = "项目名称：虚构测试工程\n项目编号：TEST-001\n标段：第一标段\n"
TERMS = "工期：90天\n投标有效期：90天\n投标保证金：1000元\n"
TENDER = ("招标文件\n" + BASE + "最高限价：100000元\n" + TERMS
          + "项目经理资格要求：测试证书\n总监理工程师资格要求：测试证书\n" + NOTE)
BID = ("投标文件\n" + BASE + "投标人名称：虚构科技有限公司\n"
       + "投标总价：90000元\n大写：人民币玖万元整\n" + TERMS
       + "项目经理：李甲\n总监理工程师：王乙\n" + NOTE)
ROWS = [["项目编号", "投标总价（元）", "工期（天）"],
        ["TEST-001", 90000, 90], ["TEST-002", 130000, 120]]


def rules(result):
    return {f["rule"] for f in result["findings"]}


def rule_ids(result):
    return {f["rule_id"] for f in result["findings"]}


def coverage(result, item):
    return next(r for r in result["coverage"] if r["item"] == item)


# --- amendment section scope -------------------------------------------

def test_other_section_amendment_does_not_override_cap():
    result = compare_texts(
        TENDER, BID,
        amendments=[("答疑.md", "标段：第二标段\n最高限价：80000元\n")])
    assert "total_over_cap" not in rules(result)
    assert "amendment_override" not in rules(result)
    assert "amendment_excluded_section" in rules(result)
    assert result["overrides"] == []
    assert result["excluded_amendments"][0]["sections"] == ["第2标段"]
    assert coverage(result, "max_price")["status"] == "consistent"
    assert result["warnings"]


def test_same_section_amendment_still_overrides():
    result = compare_texts(
        TENDER, BID,
        amendments=[("答疑.md", "标段：第一标段\n最高限价：80000元\n")])
    assert {"TG-A002", "TG-G004"} <= rule_ids(result)
    assert coverage(result, "max_price")["status"] == "inconsistent"


def test_conflicting_amendments_cap_not_checked():
    for changes in (["最高限价：80000元", "最高限价：120000元"],
                    ["最高限价：120000元", "最高限价：80000元"]):
        result = compare_texts(
            TENDER, BID, strict=True,
            amendments=[(f"答疑{i}.md", c) for i, c in enumerate(changes)])
        assert "TG-G003" in rule_ids(result)
        assert coverage(result, "max_price")["status"] == "not_checked"
        assert result["coverage_status"] == "partial"
        assert result["overrides"] == []


def test_ambiguous_scope_amendment_not_auto_applied():
    multi = TENDER + "\n标段：第二标段\n最高限价：80000元\n"
    result = compare_texts(
        multi, BID,
        amendments=[("答疑.md", "最高限价：70000元\n")])
    assert result["overrides"] == []
    assert coverage(result, "max_price")["status"] == "not_checked"
    assert result["coverage_status"] == "partial"


# --- multi-file conflicts ------------------------------------------------

@pytest.mark.parametrize("extra,item", [
    ("投标总价：110000元\n", "max_price"),
    ("工期：120天\n", "duration"),
    ("服务期：120天\n", "duration"),
    ("投标有效期：60天\n", "validity"),
    ("投标保证金：2000元\n", "bond"),
    ("项目编号：TEST-999\n", "project_code"),
    ("投标人名称：另一家虚构公司\n", "bidder_name"),
    ("项目经理：赵丙\n", "project_manager"),
])
def test_bid_extra_same_semantic_conflicts(extra, item):
    result = compare_texts(TENDER, BID, strict=True,
                           bid_extras=[("附表.md", extra)])
    assert "TG-C007" in rule_ids(result)
    assert coverage(result, item)["status"] == "not_checked"
    assert result["coverage_status"] == "partial"


def test_bid_extra_conflict_strict_exit_nonzero(tmp_path, capsys):
    tender = tmp_path / "t.md"
    bid = tmp_path / "b.md"
    extra = tmp_path / "e.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID, encoding="utf-8")
    extra.write_text("工期：120天\n", encoding="utf-8")
    rc = main(["compare", str(tender), str(bid),
               "--bid-extra", str(extra), "--strict", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["coverage_status"] == "partial"


def test_other_section_extra_not_spliced_into_amount_cn():
    bid = BID.replace("投标总价：90000元\n", "")
    result = compare_texts(
        TENDER, bid, strict=True,
        bid_extras=[("附表.md", "标段：第二标段\n投标总价：110000元\n")])
    assert "amount_cn_mismatch" not in rules(result)
    assert "bid_extra_excluded_section" in rules(result)
    assert coverage(result, "amount_cn")["status"] in (
        "not_checked", "not_extracted")
    assert result["coverage_status"] == "partial"
    assert result["bid"]["responses"]["total_price"] is None


# --- budget vs cap --------------------------------------------------------

def test_budget_only_is_not_a_cap():
    tender = TENDER.replace("最高限价", "采购预算")
    bid = BID.replace("90000元", "110000元").replace("玖万", "壹拾壹万")
    result = compare_texts(tender, bid, strict=True)
    assert "TG-A002" not in rule_ids(result)
    assert "TG-A007" in rule_ids(result)
    assert coverage(result, "max_price")["status"] == "not_checked"
    assert result["tender"]["requirements"]["max_price"] is None
    assert result["tender"]["requirements"]["budget"]["value"] == 100000
    assert result["coverage_status"] == "partial"


def test_budget_only_under_budget_no_finding():
    tender = TENDER.replace("最高限价", "采购预算")
    result = compare_texts(tender, BID)
    assert "total_over_budget" not in rules(result)
    assert "total_over_cap" not in rules(result)
    assert coverage(result, "max_price")["status"] == "not_checked"


# --- JSON purity ------------------------------------------------------------

def test_json_and_html_stdout_is_pure_json(tmp_path, capsys):
    tender = tmp_path / "t.md"
    bid = tmp_path / "b.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID.replace("90000元", "110000元")
                   .replace("玖万", "壹拾壹万"), encoding="utf-8")
    html = tmp_path / "report.html"
    rc = main(["compare", str(tender), str(bid),
               "--json", "--html", str(html)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)  # must not raise
    assert payload["mode"] == "compare"
    assert "HTML 报告已写入" in captured.err
    assert html.is_file() and html.stat().st_size > 0
    assert rc == 1


# --- DOCX / XLSX header mapping --------------------------------------------

def _write_table(path, rows):
    if path.suffix == ".docx":
        from docx import Document
        doc = Document()
        grid = doc.add_table(rows=len(rows), cols=3)
        for i, values in enumerate(rows):
            for j, value in enumerate(values):
                grid.cell(i, j).text = str(value)
        doc.save(path)
    else:
        from openpyxl import Workbook
        book = Workbook()
        for values in rows:
            book.active.append(values)
        book.save(path)
        book.close()


@pytest.mark.parametrize("ext,mod", [("docx", "docx"), ("xlsx", "openpyxl")])
@pytest.mark.parametrize("n", [1, 2])
def test_table_header_mapping(tmp_path, ext, mod, n):
    pytest.importorskip(mod)
    from tenderguard import compare_files
    tender = tmp_path / "t.md"
    bid = tmp_path / "b.md"
    table = tmp_path / f"附表.{ext}"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text("投标文件\n项目名称：虚构测试工程\n标段：第一标段\n" + NOTE,
                   encoding="utf-8")
    _write_table(table, ROWS[:n + 1])
    result = compare_files(tender, bid, strict=True, bid_extras=[table])
    fields = result["bid"]["responses"]
    values = [(fields.get(k) or {}).get("value")
              for k in ("project_code", "total_price", "duration")]
    if n == 1:
        assert values == ["TEST-001", 90000, 90]
        for item in ("project_code", "max_price", "duration"):
            assert coverage(result, item)["status"] == "consistent"
    else:
        assert values == [None, None, None]
        for item in ("project_code", "max_price", "duration"):
            assert coverage(result, item)["status"] in (
                "not_checked", "not_extracted")
        assert result["coverage_status"] == "partial"
        assert result["bid_extras"][0]["parse_status"]["ambiguous_tables"] == 1
    assert "TG-C002" not in rule_ids(result)


def test_header_cell_is_never_a_field_value():
    bid = ("投标文件\n项目编号 || 投标总价（元） || 工期（天）\n"
           "TEST-001 || 90000 || 90\n" + NOTE)
    result = compare_texts(TENDER, bid)
    code = result["bid"]["responses"]["project_code"]
    assert code is None or code["value"] != "投标总价（元）"


# --- demo -------------------------------------------------------------------

def test_demo_command_runs_without_files(capsys):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "虚构" in out
    assert "TG-A002" in out


def test_demo_json_is_pure(capsys):
    assert main(["demo", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "compare"
    from tenderguard import __version__
    assert payload["version"] == __version__
    assert payload["summary"]["high"] >= 3
