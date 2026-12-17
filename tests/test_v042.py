"""v0.4.2 regression: bid amounts must never be labelled 招标侧.

ChatGPT review (2026-12-17) reported the Markdown compare report
labelled the bid document's figures amount as 招标侧 while the JSON
source_file was correct. Reproduced with the built-in demo pair:
TG-A001 parked the bid total in the finding's "tender" slot, and
renderers label that slot 招标侧.
"""

from tenderguard import render_compare_markdown
from tenderguard.cli import run_demo
from tenderguard.html_report import render_compare_html


def _amount_finding(result):
    return next(f for f in result["findings"] if f["rule"] == "amount_cn_mismatch")


def test_amount_cn_evidence_both_bid_side():
    finding = _amount_finding(run_demo())
    assert finding["tender"] is None
    assert finding["bid"]["evidence"].startswith("投标总价")
    assert finding["occurrences"][0]["evidence"].startswith("大写")
    assert finding["values"][0].startswith("投标小写")
    assert finding["values"][1].startswith("投标大写")


def test_markdown_never_labels_bid_amount_as_tender_side():
    md = render_compare_markdown(run_demo())
    assert "招标侧第 8 行" not in md
    assert "投标侧（demo_bid.md（内置虚构样例））第 8 行：投标总价" in md
    assert "投标侧（demo_bid.md（内置虚构样例））第 9 行：大写" in md


def test_html_never_labels_bid_amount_as_tender_side():
    html = render_compare_html(run_demo())
    assert "招标侧（demo_bid" not in html
    assert "投标侧（demo_bid.md（内置虚构样例））第 8 行" in html
    assert "投标侧（demo_bid.md（内置虚构样例））第 9 行" in html
