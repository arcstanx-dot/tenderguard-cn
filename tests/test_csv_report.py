"""CSV findings checklist (--csv / render_findings_csv)."""
import csv
import io
import json

from tenderguard import check_text, render_findings_csv
from tenderguard.cli import main, run_demo
from tenderguard.csv_report import CSV_COLUMNS


def _rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def test_demo_csv_one_row_per_finding_with_evidence():
    result = run_demo()
    rows = _rows(render_findings_csv(result))
    assert len(rows) == len(result["findings"]) == 4
    assert list(rows[0]) == CSV_COLUMNS
    over_cap = next(r for r in rows if r["rule_id"] == "TG-A002")
    assert over_cap["severity"] == "high"
    assert over_cap["severity_label"] == "高危"
    assert "招标侧" in over_cap["evidence"]
    assert "投标侧" in over_cap["evidence"]
    assert "最高限价：120万元" in over_cap["evidence"]
    assert over_cap["suggestion"]


def test_check_mode_csv_uses_occurrence_evidence():
    result = check_text("# 投标文件\n联系人电话：【待填】\n", source="bid.md")
    rows = _rows(render_findings_csv(result))
    placeholder = next(r for r in rows if r["rule_id"] == "TG-P001")
    assert "第2行" in placeholder["evidence"]
    assert "【待填】" in placeholder["evidence"]


def test_no_findings_is_header_only_not_a_pass_claim():
    text = render_findings_csv({"findings": []})
    assert _rows(text) == []
    assert text.strip().split(",") == CSV_COLUMNS


def test_csv_quoting_and_formula_injection_guard():
    result = {"findings": [{
        "severity": "warning", "rule_id": "TG-X001", "rule": "x",
        "category": "test", "title": '=HYPERLINK("http://example.invalid")',
        "detail": "含,逗号与\"引号\"\n及换行", "suggestion": "  +2+2",
        "values": ["@SUM(A1:A9)"], "occurrences": [],
    }]}
    row = _rows(render_findings_csv(result))[0]
    # Document-controlled cells must not become spreadsheet formulas.
    assert row["title"].startswith("'=")
    assert row["suggestion"].startswith("'")
    assert row["values"].startswith("'@")
    # Ordinary punctuation round-trips through the csv module intact.
    assert row["detail"] == "含,逗号与\"引号\"\n及换行"


def test_cli_demo_csv_writes_utf8_sig_and_json_stays_pure(tmp_path, capsys):
    dest = tmp_path / "清单.csv"
    assert main(["demo", "--csv", str(dest), "--json"]) == 0
    captured = capsys.readouterr()
    json.loads(captured.out)  # stdout is pure JSON; notices went to stderr
    assert "CSV 问题清单已写入" in captured.err
    raw = dest.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM so Excel reads Chinese
    assert len(_rows(raw.decode("utf-8-sig"))) == 4


def test_cli_csv_refuses_to_overwrite_source_or_other_outputs(tmp_path, capsys):
    bid = tmp_path / "bid.md"
    bid.write_text("# 投标文件\n投标总价：100元\n", encoding="utf-8")
    assert main(["check", str(bid), "--csv", str(bid)]) == 2
    assert bid.read_text(encoding="utf-8").startswith("# 投标文件")
    same = tmp_path / "same.csv"
    assert main(["check", str(bid), "--csv", str(same),
                 "--out", str(same)]) == 2
    assert not same.exists()
    assert "拒绝" in capsys.readouterr().err
