"""Assemble a full check result and render it as Markdown."""

from __future__ import annotations

from pathlib import Path

from . import __version__
from .consistency import check_consistency
from .extract import (
    SLOT_LABELS,
    extract_dates,
    extract_key_info,
    formal_checklist,
    scan_rejection_clauses,
)
from .readers import read_document_with_meta
from .roles import resolve_role
from .rules import assign_rule_ids
from .text import clean_text, display, md_text

_SEVERITY_CN = {"high": "高危", "warning": "提醒", "notice": "关注"}

# Below this many non-whitespace characters a document cannot have been
# checked meaningfully (scanned-image PDF, truncated extraction, ...).
_MIN_CHARS = 60
# A PDF averaging fewer extracted characters per page than this is
# almost certainly scanned images without a text layer.
_MIN_CHARS_PER_PAGE = 50


def _parse_status(text: str, meta: dict | None) -> dict:
    meta = meta or {}
    pages = meta.get("pages")
    nonspace = len("".join(text.split()))
    chars_per_page = round(nonspace / pages, 1) if pages else None
    status, message = "ok", None
    if pages and chars_per_page is not None and chars_per_page < _MIN_CHARS_PER_PAGE:
        status = "partial"
        message = (
            f"疑似扫描件或解析不完整：{pages} 页仅抽出 {nonspace} 字"
            f"（约 {chars_per_page} 字/页），未检查完整，"
            "请先 OCR 或换带文本层的文件后重查。"
        )
    elif min(nonspace, meta.get("content_characters") or nonspace) < _MIN_CHARS:
        status = "partial"
        message = (
            f"文本量异常低（仅 {nonspace} 字），内容过短或疑似扫描件/解析不完整，"
            "未检查完整，不能据此判定文件无问题。"
        )
    page_chars = meta.get("page_characters") or []
    # A page with only a header/footer line (<50 chars) is as unchecked
    # as a blank page: its body may be a scanned image.
    blank_pages = [i + 1 for i, n in enumerate(page_chars) if n < _MIN_CHARS_PER_PAGE]
    # Mixed document: enough text overall, but some pages carry none
    # (scanned inserts / blank pages). Those pages were not checked,
    # so coverage is partial even though parsing itself succeeded.
    mixed = bool(blank_pages) and status == "ok" and len(blank_pages) < len(page_chars)
    ambiguous_tables = int(meta.get("ambiguous_tables") or 0)
    if ambiguous_tables and message is None:
        message = (
            f"检出 {ambiguous_tables} 张多行横向表，表头字段映射歧义，"
            "未自动抽取对应字段，需人工确认哪一行对应本文件。"
        )
    if mixed and message is None:
        shown = "、".join(str(p) for p in blank_pages[:20])
        if len(blank_pages) > 20:
            shown += f" 等共 {len(blank_pages)} 页"
        message = (
            f"疑似扫描/空白页：第 {shown} 页未抽到文本（共 {pages} 页），"
            "这些页未检查，覆盖不完整；请 OCR 后重查。"
        )
    return {
        "status": status,
        "characters": len(text),
        "nonspace_characters": nonspace,
        "format": meta.get("format"),
        "pages": pages,
        "chars_per_page": chars_per_page,
        "blank_pages": blank_pages,
        "mixed_pages": mixed,
        "ambiguous_tables": ambiguous_tables,
        "message": message,
    }


def _dedupe_findings(findings: list[dict]) -> list[dict]:
    """Merge identical findings; drop repeated evidence lines."""
    merged: dict[tuple, dict] = {}
    order: list[tuple] = []
    for finding in findings:
        key = (
            finding["category"],
            finding["severity"],
            finding["title"],
            tuple(finding.get("values", [])),
        )
        if key not in merged:
            merged[key] = {**finding, "occurrences": list(finding["occurrences"])}
            order.append(key)
        else:
            merged[key]["occurrences"] += finding["occurrences"]
    out = []
    for key in order:
        finding = merged[key]
        seen: set[tuple] = set()
        occs = []
        for occ in finding["occurrences"]:
            occ_key = (occ["line"], occ.get("evidence", ""))
            if occ_key not in seen:
                seen.add(occ_key)
                occs.append(occ)
        finding["occurrences"] = sorted(occs, key=lambda o: o["line"])
        out.append(finding)
    return out


def check_text(
    text: str,
    source: str = "<text>",
    role: str = "auto",
    parse_meta: dict | None = None,
) -> dict:
    """Run role-appropriate checks over already-extracted text.

    ``role`` is ``auto`` (detect) or one of tender/bid/amendment/report/
    template. Rules that do not apply to the document's role are listed
    under ``skipped_rules`` — never silently counted as passed.
    """
    text = clean_text(text)
    role_info = resolve_role(text, role)
    doc_role = role_info["role"]
    parse = _parse_status(text, parse_meta)

    findings = check_consistency(text, role=doc_role)
    if doc_role == "report":
        # A review report quotes other documents; apparent conflicts are
        # often quotations, so they are warnings, not high findings.
        for finding in findings:
            if finding["severity"] == "high":
                finding["severity"] = "warning"
                finding["detail"] = (
                    "分析报告常引用招标/投标原文，此冲突可能来自引用，"
                    "已降级为提醒，请人工核对上下文。"
                )

    skipped_rules: list[dict] = []
    if doc_role == "bid":
        checklist, formal_findings = formal_checklist(text)
        findings += formal_findings
    else:
        checklist = []
        skipped_rules.append(
            {
                "rule": "formal_checklist",
                "rule_id": "TG-F001",
                "label": "形式要件清单（签字/盖章/密封/偏离表等）",
                "reason": (
                    f"文档角色为{role_info['label']}，形式要件仅适用于投标文件，"
                    "未执行（不计为通过）；如判断有误可用 --role bid 指定。"
                ),
            }
        )

    findings = assign_rule_ids(_dedupe_findings(findings))
    dates, date_warnings = extract_dates(text)
    rejection = assign_rule_ids(scan_rejection_clauses(text))
    summary = {
        "high": sum(1 for f in findings if f["severity"] == "high"),
        "warning": sum(1 for f in findings if f["severity"] == "warning"),
        "notice": sum(1 for f in findings if f["severity"] == "notice"),
        "rejection_clauses": len(rejection),
        "placeholders": sum(
            len(f["occurrences"])
            for f in findings
            if f["category"] == "placeholder" and f["severity"] == "high"
        ),
        "conflicts": sum(1 for f in findings if f["category"] == "consistency"),
        "not_applicable": len(skipped_rules),
        "skipped": len(skipped_rules),
        # Role-inapplicable rules are neither passed nor failed;
        # incomplete parsing or unchecked scanned/blank pages make
        # single-file coverage partial.
        "coverage_status": (
            "complete"
            if parse["status"] == "ok" and not parse.get("mixed_pages")
            and not parse.get("ambiguous_tables")
            else "partial"
        ),
    }
    return {
        "tool": "tenderguard-cn",
        "version": __version__,
        "schema_version": "1.0",
        "source": display(source),
        "characters": len(text),
        "role": role_info,
        "parse_status": parse,
        "coverage_status": summary["coverage_status"],
        "required_items": [
            {"item": "parse", "label": "解析完整性",
             "status": (
                 "consistent"
                 if parse["status"] == "ok" and not parse.get("mixed_pages")
                 and not parse.get("ambiguous_tables")
                 else "not_checked"
             ),
             "checked": parse["status"] == "ok"
             and not parse.get("mixed_pages")
             and not parse.get("ambiguous_tables")},
        ],
        "summary": summary,
        "key_info": extract_key_info(text),
        "dates": dates,
        "date_warnings": date_warnings,
        "findings": findings,
        "rejection_clauses": rejection,
        "formal_checklist": checklist,
        "skipped_rules": skipped_rules,
    }


def check_file(path: str | Path, role: str = "auto") -> dict:
    """Read a document from disk (locally) and check it."""
    p = Path(path)
    text, meta = read_document_with_meta(p)
    return check_text(text, source=p.name, role=role, parse_meta=meta)


def _occ_lines(occurrences: list[dict]) -> list[str]:
    return [
        f"  - 第 {occ['line']} 行：{md_text(occ['evidence'], 180)}"
        for occ in occurrences
    ]


def render_markdown(result: dict) -> str:
    """Human-readable Markdown report; every finding cites its evidence."""
    summary = result["summary"]
    role = result.get("role", {})
    parse = result.get("parse_status", {})
    role_line = f"- 文档角色：{role.get('label', '未知')}"
    if role.get("source") == "manual":
        role_line += "（手动指定 --role）"
    elif role.get("confidence") == "low":
        role_line += "（自动识别置信不足，未启用投标专属规则；可用 --role 指定）"
    else:
        role_line += "（自动识别）"
    lines = [
        f"# TenderGuard-CN 检查报告：{result['source']}",
        "",
        role_line,
        f"- 全文字符数：{result['characters']}",
        f"- 高危发现：{summary['high']}（一致性冲突 {summary['conflicts']} 项、"
        f"占位符 {summary['placeholders']} 处）",
        f"- 提醒：{summary['warning']}；废标/否决条款：{summary['rejection_clauses']} 条",
    ]
    lines.append(
        "- 覆盖状态 coverage_status："
        + ("complete" if result.get("coverage_status") == "complete"
           else "partial（部分检查，不能视为完整通过）")
    )
    if parse.get("status") not in (None, "ok") or parse.get("mixed_pages"):
        lines.append(f"- ⚠️ 解析完整性：{parse.get('message')}")
    if result.get("skipped_rules"):
        lines.append(
            f"- 未执行规则：{summary['skipped']} 组（角色不适用，不计为通过，详见文末）"
        )
    lines += ["", "## 关键信息", ""]
    if result["key_info"]:
        lines += ["| 项目 | 抽取值 | 行号 |", "| --- | --- | --- |"]
        for info in result["key_info"]:
            value = md_text(info["value"], 80).replace("|", "｜")
            lines.append(f"| {info['label']} | {value} | {info['line']} |")
    else:
        lines.append("未抽到关键信息（文件可能不是招标/投标文件，或关键信息在扫描图片中）。")

    lines += ["", "## 关键日期", ""]
    if result["dates"]:
        lines += ["| 节点 | 时间（北京时间） | 原文 | 行号 |", "| --- | --- | --- | --- |"]
        for slot in ("sale", "clarification", "submission", "opening"):
            entry = result["dates"].get(slot)
            if entry:
                notes = []
                if entry.get("derived_from"):
                    notes.append("同递交截止")
                if entry.get("time_status") == "invalid":
                    notes.append("原文时刻无效，需人工确认")
                elif entry.get("time_defaulted"):
                    notes.append("时刻未指定")
                if entry.get("year_inferred"):
                    notes.append("年份推断")
                suffix = f"（{'，'.join(notes)}）" if notes else ""
                shown_dt = (
                    entry["datetime"][:10]
                    if entry.get("time_status") in ("not_specified", "invalid")
                    else entry["datetime"]
                )
                lines.append(
                    f"| {SLOT_LABELS[slot]} | {shown_dt}{suffix} "
                    f"| {md_text(entry['raw'], 60)} | {entry['line']} |"
                )
    else:
        lines.append("未抽到关键日期。")
    for warning in result["date_warnings"]:
        lines.append(f"- ⚠️ {warning}")

    lines += ["", "## 发现", ""]
    if not result["findings"]:
        lines.append("未发现一致性冲突或占位符残留（未执行的规则见文末，未检出≠不存在）。")
    for finding in result["findings"]:
        values = " vs ".join(md_text(v, 80) for v in finding["values"])
        lines.append(
            f"### [{_SEVERITY_CN.get(finding['severity'], finding['severity'])}] "
            f"{finding.get('rule_id', '')} {finding['title']}"
            + (f"：{values}" if values else "")
        )
        if finding.get("detail"):
            lines.append(f"  {md_text(finding['detail'], 10000)}")
        lines += _occ_lines(finding["occurrences"])
        lines.append("")

    lines += ["## 废标/否决/无效投标条款", ""]
    if result["rejection_clauses"]:
        lines.append("以下条款决定投标是否被否决，递交前逐条核对（仅提示，不计入高危）：")
        lines.append("")
        for clause in result["rejection_clauses"]:
            lines.append(
                f"- 第 {clause['line']} 行【{clause['keyword']}】"
                f"{md_text(clause['evidence'], 180)}"
            )
    else:
        lines.append("未检出废标/否决/无效投标条款（未检出≠不存在，请人工核查原文）。")

    lines += ["", "## 形式要件清单", ""]
    if result["formal_checklist"]:
        lines += ["| 要件 | 是否检出 | 首现行号 |", "| --- | --- | --- |"]
        for item in result["formal_checklist"]:
            first = item["occurrences"][0]["line"] if item["occurrences"] else "—"
            lines.append(
                f"| {item['item']} | {'✅' if item['present'] else '❌ 未检出'} | {first} |"
            )
        lines.append("")
        lines.append("未检出≠缺失：签章/密封可能以图片或实物形式存在，需人工核查原件。")
    else:
        lines.append("未执行（角色不适用）：形式要件仅检查投标文件，不计为通过。")

    if result.get("skipped_rules"):
        lines += ["", "## 未执行的规则", ""]
        for skipped in result["skipped_rules"]:
            lines.append(f"- {skipped['label']}：{skipped['reason']}")

    lines += [
        "",
        "---",
        "本报告由确定性规则离线生成，只报冲突与证据行，不自动修改文件；"
        "哪一处为准由人工定夺。未检出不等于不存在，检查结果不能替代"
        "对文件原文的审阅，也不保证合规。",
        "",
    ]
    return "\n".join(lines)
