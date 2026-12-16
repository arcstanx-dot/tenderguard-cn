"""v0.3.0: rule ids, JSON schema, HTML report, multi-file bid package."""

import json
import re
from pathlib import Path

import pytest

from tenderguard import check_text, compare_texts, render_html
from tenderguard.cli import main
from tenderguard.rules import RULES

ROOT = Path(__file__).resolve().parent.parent

TENDER = """# 招标文件
项目名称：示例市图书馆信息化建设项目
项目编号：SL-2027-001
最高限价：120万元
工期：180天
投标有效期：90天
投标保证金：2万元
项目经理资格要求：具有信息系统项目管理师证书。
投标报价超过最高限价的，按废标处理。
"""

BID = """# 投标文件
项目名称：示例市图书馆信息化建设项目
项目编号：SL-2027-001
投标人名称：示例科技有限公司
投标总价：118万元
大写：人民币壹佰壹拾捌万元整
工期：180天
投标有效期：90天
投标保证金：2万元
"""

BID_TECH = """# 技术标
项目经理：张三
联系人电话：【待填】
"""


# ------------------------------------------------------------- rule ids

def test_compare_findings_have_stable_rule_ids():
    result = compare_texts(TENDER, BID.replace("118万元", "125万元"))
    ids = {f["rule"]: f["rule_id"] for f in result["findings"]}
    assert ids["total_over_cap"] == "TG-A002"
    for finding in result["findings"]:
        assert re.fullmatch(r"TG-[A-Z]\d{3}", finding["rule_id"])
        assert finding["rule"] in RULES


def test_check_findings_have_rule_ids_and_machine_rule():
    text = ("项目名称：示例市图书馆信息化建设项目\n"
            "项目名称：示例市博物馆信息化建设项目\n"
            "投标总价：118万元\n大写：人民币壹佰壹拾玖万元整\n"
            "联系人：【待填】\n投标报价超限价按废标处理。\n" + "正文。" * 40)
    result = check_text(text, role="bid")
    by_rule = {f["rule"]: f["rule_id"] for f in result["findings"]}
    assert by_rule["project_name_conflict"] == "TG-C001"
    assert by_rule["amount_cn_mismatch"] == "TG-A001"
    assert by_rule["placeholder"] == "TG-P001"
    assert result["rejection_clauses"][0]["rule_id"] == "TG-J001"


def test_rule_ids_unique_per_meaning_and_documented():
    rules_doc = (ROOT / "docs" / "rules.md").read_text(encoding="utf-8")
    for rule_id, _name, _trigger, _sev in RULES.values():
        assert rule_id in rules_doc, f"{rule_id} missing from docs/rules.md"


# ------------------------------------------------------------- JSON schema

def _validate(instance, schema, root=None, path="$"):
    """Minimal JSON-Schema subset validator (no third-party dependency)."""
    root = schema if root is None else root
    if "$ref" in schema:
        ref = schema["$ref"]
        assert ref.startswith("#/$defs/")
        return _validate(instance, root["$defs"][ref.split("/")[-1]], root, path)
    if "const" in schema:
        assert instance == schema["const"], f"{path}: {instance!r} != {schema['const']!r}"
    if "enum" in schema:
        assert instance in schema["enum"], f"{path}: {instance!r} not in enum"
    types = schema.get("type")
    if types:
        types = [types] if isinstance(types, str) else types
        ok = any(
            (t == "object" and isinstance(instance, dict))
            or (t == "array" and isinstance(instance, list))
            or (t == "string" and isinstance(instance, str))
            or (t == "integer" and isinstance(instance, int)
                and not isinstance(instance, bool))
            or (t == "number" and isinstance(instance, (int, float))
                and not isinstance(instance, bool))
            or (t == "boolean" and isinstance(instance, bool))
            or (t == "null" and instance is None)
            for t in types)
        assert ok, f"{path}: {instance!r} not of type {types}"
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            assert key in instance, f"{path}: missing {key}"
        for key, subschema in schema.get("properties", {}).items():
            if key in instance:
                _validate(instance[key], subschema, root, f"{path}.{key}")
        extra = schema.get("additionalProperties")
        if isinstance(extra, dict):
            for key, value in instance.items():
                if key not in schema.get("properties", {}):
                    _validate(value, extra, root, f"{path}.{key}")
    if isinstance(instance, list) and "items" in schema:
        for i, item in enumerate(instance):
            _validate(item, schema["items"], root, f"{path}[{i}]")
    if isinstance(instance, str) and "pattern" in schema:
        assert re.search(schema["pattern"], instance), f"{path}: pattern"
    if isinstance(instance, (int, float)) and "minimum" in schema:
        assert instance >= schema["minimum"], f"{path}: below minimum"


def test_check_output_matches_schema():
    schema = json.loads((ROOT / "schemas" / "check-v1.schema.json")
                        .read_text(encoding="utf-8"))
    result = check_text(BID + "正文。" * 40, role="bid")
    assert result["tool"] == "tenderguard-cn"
    assert result["schema_version"] == "1.0"
    _validate(result, schema)


def test_compare_output_matches_schema():
    schema = json.loads((ROOT / "schemas" / "compare-v1.schema.json")
                        .read_text(encoding="utf-8"))
    result = compare_texts(TENDER, BID, bid_extras=[("技术标.md", BID_TECH)])
    assert result["schema_version"] == "1.0"
    _validate(result, schema)


# ------------------------------------------------------------- HTML report

def test_html_report_escapes_document_markup():
    evil = BID + "\n联系人：【待填】<script>alert(1)</script><img src=x onerror=alert(2)>\n"
    result = compare_texts(TENDER, evil)
    page = render_html(result)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
    assert "onerror=alert(2)>" not in page.replace("&gt;", "")
    # single file: no external resources
    assert "http://" not in page and "https://" not in page
    assert "<link" not in page and "<img" not in page and "<script" not in page


def test_html_compare_has_coverage_findings_and_partial_banner():
    result = compare_texts(TENDER, BID.replace("118万元", "125万元"))
    page = render_html(result)
    assert "对照覆盖表" in page
    assert "TG-A002" in page
    assert "整改建议" in page
    assert "coverage_status" in page


def test_cli_html_writes_file_and_keeps_exit_code(tmp_path):
    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    out = tmp_path / "report.html"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID.replace("118万元", "125万元"), encoding="utf-8")
    rc = main(["compare", str(tender), str(bid), "--html", str(out)])
    assert rc == 1
    page = out.read_text(encoding="utf-8")
    assert page.startswith("<!DOCTYPE html>")
    assert "TG-A002" in page


def test_cli_html_refuses_to_overwrite_source(tmp_path):
    bid = tmp_path / "bid.md"
    bid.write_text(BID, encoding="utf-8")
    assert main(["check", str(bid), "--html", str(bid)]) == 2
    assert bid.read_text(encoding="utf-8") == BID


# ------------------------------------------------------------- multi-file bid

def test_bid_extra_fills_gaps_with_source_annotation():
    result = compare_texts(TENDER, BID, bid_source="商务标.md",
                           bid_extras=[("技术标.md", BID_TECH)])
    manager = result["bid"]["responses"]["project_manager"]
    assert manager["value"] == "张三"
    assert manager["source_file"] == "技术标.md"
    row = next(r for r in result["coverage"] if r["item"] == "project_manager")
    assert row["status"] == "consistent"
    assert row["bid_evidence"]["source_file"] == "技术标.md"
    # main-file fields keep their own source
    total = result["bid"]["responses"]["total_price"]
    assert total["source_file"] == "商务标.md"
    assert result["bid_extras"][0]["source"] == "技术标.md"


def test_bid_extra_placeholders_counted_with_source():
    result = compare_texts(TENDER, BID, bid_extras=[("技术标.md", BID_TECH)])
    finding = next(f for f in result["findings"] if f["rule"] == "bid_placeholders")
    assert finding["rule_id"] == "TG-P001"
    assert finding["occurrences"][0]["source_file"] == "技术标.md"


def test_bid_extra_conflicting_total_reported_not_resolved():
    extra = "投标总价：119万元\n"
    result = compare_texts(TENDER, BID, bid_source="商务标.md",
                           bid_extras=[("报价表.md", extra)])
    conflict = next(f for f in result["findings"]
                    if f["rule"] == "bid_extra_conflict")
    assert conflict["rule_id"] == "TG-C007"
    assert conflict["severity"] == "warning"
    # comparison still uses the main bid file value
    assert result["bid"]["responses"]["total_price"]["value"] == 1180000


def test_cli_bid_extra_repeatable(tmp_path):
    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    tech = tmp_path / "技术标.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID, encoding="utf-8")
    tech.write_text("项目经理：张三\n", encoding="utf-8")
    out = tmp_path / "out.json"
    rc = main(["compare", str(tender), str(bid),
               "--bid-extra", str(tech), "--out", str(out)])
    assert rc == 0
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["bid"]["responses"]["project_manager"]["source_file"] == "技术标.md"


def test_unreadable_bid_extra_is_incomplete_not_ignored(tmp_path):
    tender = tmp_path / "tender.md"
    bid = tmp_path / "bid.md"
    tender.write_text(TENDER, encoding="utf-8")
    bid.write_text(BID, encoding="utf-8")
    rc = main(["compare", str(tender), str(bid),
               "--bid-extra", str(tmp_path / "missing.pdf"),
               "--fail-on", "never"])
    assert rc == 2
