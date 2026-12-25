"""CSV findings list: one row per finding, for Excel triage.

Bid teams split fixes across people in a spreadsheet; Markdown/HTML
reports are for reading, JSON is for scripts. This export is the
working checklist: severity, rule, title, detail, suggestion and the
evidence lines, one finding per row. It carries the same document
excerpts as the other reports, so treat the file with the same care
as the document itself.
"""

from __future__ import annotations

import csv
import io

CSV_COLUMNS = [
    "severity", "severity_label", "rule_id", "rule", "category",
    "title", "detail", "suggestion", "values", "evidence",
]

_SEVERITY_LABELS = {"high": "高危", "warning": "提醒", "notice": "关注"}


def _text(value: object) -> str:
    return "" if value is None else str(value)


def _safe_cell(text: str) -> str:
    """Neutralise spreadsheet formula injection.

    Evidence lines are document-controlled text; a cell starting with
    ``=``/``+``/``-``/``@`` (optionally after whitespace) would be
    evaluated as a formula when the checklist is opened in Excel.
    Prefixing a single quote keeps it literal text.
    """
    if text.lstrip(" \t\r\n")[:1] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def _evidence_part(label: str, info: object) -> str:
    if not isinstance(info, dict):
        return ""
    bits = [label] if label else []
    if info.get("source_file"):
        bits.append(_text(info["source_file"]))
    if info.get("line") is not None:
        bits.append(f"第{info['line']}行")
    head = " ".join(bits)
    evidence = _text(info.get("evidence"))
    return f"{head}：{evidence}" if head and evidence else head or evidence


def _evidence(finding: dict) -> str:
    parts = [
        _evidence_part("招标侧", finding.get("tender")),
        _evidence_part("投标侧", finding.get("bid")),
    ]
    parts += [_evidence_part("", occ) for occ in finding.get("occurrences") or []]
    seen: list[str] = []
    for part in parts:
        if part and part not in seen:
            seen.append(part)
    return "\n".join(seen)


def render_findings_csv(result: dict) -> str:
    """Render a check/compare result's findings as CSV text.

    One row per finding, in report order. A result with no findings
    yields the header row only — an empty checklist, never a claim
    that the document passed. Callers writing to a file for Excel
    should use ``utf-8-sig`` so Chinese text opens correctly.
    """
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    for finding in result.get("findings") or []:
        severity = _text(finding.get("severity"))
        row = [
            severity,
            _SEVERITY_LABELS.get(severity, severity),
            _text(finding.get("rule_id")),
            _text(finding.get("rule")),
            _text(finding.get("category")),
            _text(finding.get("title")),
            _text(finding.get("detail")),
            _text(finding.get("suggestion")),
            "；".join(_text(v) for v in finding.get("values") or []),
            _evidence(finding),
        ]
        writer.writerow([_safe_cell(cell) for cell in row])
    return buffer.getvalue()
