"""Single-file local HTML reports.

Generated entirely from the check/compare result dict: inline CSS
only, no external fonts/scripts/images, no network.  Every
document-derived string is HTML-escaped, so a bid document containing
markup cannot inject script into the report.
"""

from __future__ import annotations

import html

_SEVERITY_CN = {"high": "高危", "warning": "提醒", "notice": "关注"}

_CSS = """
body{font-family:system-ui,-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;
margin:2rem auto;max-width:960px;padding:0 1rem;color:#1a1a1a;line-height:1.6}
h1{font-size:1.4rem}h2{font-size:1.15rem;margin-top:2rem}
table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{border:1px solid #ccc;padding:.35rem .5rem;text-align:left;vertical-align:top}
th{background:#f0f0f0}
.high{color:#b00020;font-weight:700}.warning{color:#9a6a00;font-weight:700}
.notice{color:#555}.partial{background:#fff3cd;border:1px solid #e0c36a;
padding:.6rem .9rem;border-radius:6px}
.finding{border:1px solid #ddd;border-left:4px solid #999;border-radius:4px;
padding:.6rem .9rem;margin:.7rem 0}
.finding.high{border-left-color:#b00020}.finding.warning{border-left-color:#e0a800}
.evidence{color:#444;font-size:.9rem;margin:.2rem 0}
code{background:#f4f4f4;padding:0 .25rem;border-radius:3px}
footer{color:#666;font-size:.85rem;margin-top:2.5rem;border-top:1px solid #ddd;
padding-top:.8rem}
"""


def _e(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _page(title: str, body: list[str]) -> str:
    return "\n".join([
        "<!DOCTYPE html>",
        '<html lang="zh-CN">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{_e(title)}</title>",
        f"<style>{_CSS}</style>",
        "</head>",
        "<body>",
        *body,
        "<footer>本报告由 TenderGuard-CN 确定性规则离线生成，只报冲突与证据，"
        "不自动修改文件；未抽到/未检查不计为通过，未检出不等于不存在，"
        "检查结果不能替代对文件原文的审阅，也不保证合规。</footer>",
        "</body>",
        "</html>",
        "",
    ])


def _coverage_banner(result: dict) -> list[str]:
    if result.get("coverage_status") == "complete":
        return ["<p>覆盖状态 coverage_status：complete（必要项已全部检查）</p>"]
    return [
        '<p class="partial">覆盖状态 coverage_status：partial — '
        "部分检查：存在未抽到/未检查的必要项、未处理答疑变更、"
        "多标段护栏跳过或未覆盖的扫描页，不能视为完整通过。</p>"
    ]


def _finding_html(finding: dict) -> list[str]:
    sev = finding.get("severity", "notice")
    lines = [
        f'<div class="finding {_e(sev)}">',
        f'<p><span class="{_e(sev)}">[{_e(_SEVERITY_CN.get(sev, sev))}]</span> '
        f"<code>{_e(finding.get('rule_id', ''))}</code> "
        f"<strong>{_e(finding.get('title', ''))}</strong></p>",
    ]
    if finding.get("detail"):
        lines.append(f"<p>{_e(finding['detail'])}</p>")
    values = finding.get("values") or []
    if values:
        lines.append("<p>取值：" + " vs ".join(_e(v) for v in values) + "</p>")
    for side, label in (("tender", "招标侧"), ("bid", "投标侧")):
        ev = finding.get(side)
        if ev:
            src = f"（{ev['source_file']}）" if ev.get("source_file") else ""
            lines.append(
                f'<p class="evidence">{label}{_e(src)}第 {_e(ev.get("line"))} 行：'
                f"{_e(ev.get('evidence'))}</p>")
    for occ in finding.get("occurrences", []):
        src = f"（{occ['source_file']}）" if occ.get("source_file") else ""
        side = "投标侧" if occ.get("source_file") else ""
        lines.append(
            f'<p class="evidence">{side}{_e(src)}第 {_e(occ.get("line"))} 行：'
            f"{_e(occ.get('evidence'))}</p>")
    if finding.get("suggestion"):
        lines.append(f"<p>整改建议：{_e(finding['suggestion'])}</p>")
    lines.append("</div>")
    return lines


def render_check_html(result: dict) -> str:
    summary = result["summary"]
    body = [
        f"<h1>TenderGuard-CN 检查报告：{_e(result.get('source'))}</h1>",
        f"<p>高危发现：{_e(summary['high'])}；提醒：{_e(summary['warning'])}；"
        f"废标/否决条款：{_e(summary['rejection_clauses'])} 条；"
        f"全文字符数：{_e(result.get('characters'))}</p>",
        *_coverage_banner(result),
    ]
    parse = result.get("parse_status", {})
    if parse.get("status") not in (None, "ok") or parse.get("mixed_pages"):
        body.append(f'<p class="partial">解析完整性：{_e(parse.get("message"))}</p>')
    if result.get("key_info"):
        body += ["<h2>关键信息</h2>",
                 "<table><tr><th>项目</th><th>抽取值</th><th>行号</th></tr>"]
        for info in result["key_info"]:
            body.append(
                f"<tr><td>{_e(info['label'])}</td><td>{_e(info['value'])}</td>"
                f"<td>{_e(info['line'])}</td></tr>")
        body.append("</table>")
    if result.get("dates"):
        labels = {"sale": "招标文件获取截止", "clarification": "澄清提问截止",
                  "submission": "投标文件递交截止", "opening": "开标时间"}
        body += ["<h2>关键日期</h2>",
                 "<table><tr><th>节点</th><th>时间（北京时间）</th>"
                 "<th>原文</th><th>行号</th></tr>"]
        for slot in ("sale", "clarification", "submission", "opening"):
            entry = result["dates"].get(slot)
            if not entry:
                continue
            notes = []
            if entry.get("time_status") == "invalid":
                notes.append("原文时刻无效，需人工确认")
            elif entry.get("time_status") == "not_specified":
                notes.append("时刻未指定")
            if entry.get("year_inferred"):
                notes.append("年份推断")
            shown = (entry["datetime"][:10]
                     if entry.get("time_status") in ("not_specified", "invalid")
                     else entry["datetime"])
            if notes:
                shown += "（" + "，".join(notes) + "）"
            body.append(
                f"<tr><td>{_e(labels[slot])}</td><td>{_e(shown)}</td>"
                f"<td>{_e(entry.get('raw'))}</td><td>{_e(entry.get('line'))}</td></tr>")
        body.append("</table>")
    for warning in result.get("date_warnings", []):
        body.append(f'<p class="partial">日期警告：{_e(warning)}</p>')
    body.append("<h2>发现</h2>")
    if result["findings"]:
        for finding in result["findings"]:
            body += _finding_html(finding)
    else:
        body.append("<p>未发现一致性冲突或占位符残留（未执行的规则见下，"
                    "未检出≠不存在）。</p>")
    if result.get("rejection_clauses"):
        body.append("<h2>废标/否决/无效投标条款</h2>")
        body.append("<p>以下条款决定投标是否被否决，递交前逐条核对"
                    "（仅提示，不计入高危）：</p><ul>")
        for clause in result["rejection_clauses"]:
            body.append(
                f"<li>第 {_e(clause['line'])} 行【{_e(clause['keyword'])}】"
                f"{_e(clause['evidence'])}</li>")
        body.append("</ul>")
    if result.get("formal_checklist"):
        body += ["<h2>形式要件清单</h2>",
                 "<table><tr><th>要件</th><th>是否检出</th><th>首现行号</th></tr>"]
        for item in result["formal_checklist"]:
            first = item["occurrences"][0]["line"] if item["occurrences"] else "—"
            body.append(
                f"<tr><td>{_e(item['item'])}</td>"
                f"<td>{'已检出' if item['present'] else '未检出（未检出≠缺失）'}</td>"
                f"<td>{_e(first)}</td></tr>")
        body.append("</table>")
    if result.get("skipped_rules"):
        body.append("<h2>未执行的规则（不计为通过）</h2><ul>")
        for skipped in result["skipped_rules"]:
            body.append(
                f"<li><code>{_e(skipped.get('rule_id', ''))}</code> "
                f"{_e(skipped['label'])}：{_e(skipped['reason'])}</li>")
        body.append("</ul>")
    return _page(f"TenderGuard-CN 检查报告：{result.get('source')}", body)


def render_compare_html(result: dict) -> str:
    summary = result["summary"]
    tender_src = result["tender"]["source"]
    bid_src = result["bid"]["source"]
    body = [
        f"<h1>TenderGuard-CN 招投标对照报告：{_e(tender_src)} vs {_e(bid_src)}</h1>",
        f"<p>招标文件：{_e(tender_src)}<br>投标文件：{_e(bid_src)}</p>",
    ]
    for info in result.get("bid_extras", []):
        body.append(f"<p>附加投标文件：{_e(info['source'])}</p>")
    for info in result.get("amendments", []):
        body.append(f"<p>答疑/变更文件：{_e(info['source'])}</p>")
    for warning in result.get("warnings", []):
        body.append(f'<p class="partial">{_e(warning)}</p>')
    body += [
        f"<p>高危发现：{_e(summary['high'])}；提醒：{_e(summary['warning'])}；"
        f"一致 {_e(summary['consistent'])} 项、不一致 {_e(summary['inconsistent'])} 项、"
        f"未抽到 {_e(summary['not_extracted'])} 项、未检查 {_e(summary['not_checked'])} 项"
        "（未抽到/未检查不计为通过）</p>",
        *_coverage_banner(result),
        "<h2>对照覆盖表</h2>",
        "<table><tr><th>对照项</th><th>招标要求</th><th>投标响应</th>"
        "<th>状态</th><th>说明</th></tr>",
    ]
    for row in result["coverage"]:
        bid_value = row.get("bid_value")
        ev = row.get("bid_evidence") or {}
        if bid_value and ev.get("source_file"):
            bid_value = f"{bid_value}（{ev['source_file']}）"
        body.append(
            f"<tr><td>{_e(row['label'])}</td>"
            f"<td>{_e(row.get('tender_value') or '未抽到')}</td>"
            f"<td>{_e(bid_value or '未抽到')}</td>"
            f"<td>{_e(row['status_label'])}</td>"
            f"<td>{_e(row.get('note'))}</td></tr>")
    body.append("</table>")
    body.append("<h2>发现与整改建议</h2>")
    if result["findings"]:
        for finding in result["findings"]:
            body += _finding_html(finding)
    else:
        body.append("<p>未发现跨文档不一致（未抽到/未检查项见覆盖表，"
                    "未检出≠不存在）。</p>")
    rejection = result["tender"].get("rejection_clauses", [])
    if rejection:
        body.append("<h2>招标文件废标/否决/无效投标条款</h2><ul>")
        for clause in rejection:
            body.append(
                f"<li>第 {_e(clause['line'])} 行【{_e(clause['keyword'])}】"
                f"{_e(clause['evidence'])}</li>")
        body.append("</ul>")
    return _page(
        f"TenderGuard-CN 招投标对照报告：{tender_src} vs {bid_src}", body)


def render_html(result: dict) -> str:
    """HTML report for either a check or a compare result."""
    if result.get("mode") == "compare":
        return render_compare_html(result)
    return render_check_html(result)
