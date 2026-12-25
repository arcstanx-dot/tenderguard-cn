"""Tender-vs-bid cross-document comparison （招投标对照）.

Single-document checks catch internal inconsistencies; the mistakes
that actually get bids rejected are usually *cross*-document: the bid
answers a different project name / section than the tender asked for,
quotes above the price cap, promises a longer duration or a shorter
bid validity than required. This module extracts structured
requirements from the tender document and structured responses from
the bid document, then compares them field by field.

Every extracted value carries its evidence line. A value that cannot
be extracted is reported as 未抽到 (not extracted) and a check that
could not run as 未检查 (not checked) — neither is ever shown as
passed. Amendment / clarification documents （答疑变更） override the
original tender values for deadline and price cap, and the override
is stated in the report.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from . import __version__
from .amounts import CN_CHARS, cn_amount_to_yuan
from .consistency import (
    _extract_cn_amounts,
    _extract_labeled_amounts,
    extract_placeholders,
    template_section_lines,
)
from .extract import extract_dates, scan_rejection_clauses
from .readers import TenderGuardError, read_document_with_meta
from .report import _parse_status
from .rules import assign_rule_ids
from .roles import ROLE_LABELS, detect_role
from .text import (
    clean_text,
    display,
    is_reference_only,
    iter_person_names,
    md_text,
    occurrence,
    strip_annotation_suffix,
)

_HEADER_VALUE_WORDS = {
    "项目名称", "工程名称", "项目编号", "招标编号", "采购编号", "标段名称",
    "标段", "包号", "投标人名称", "投标单位名称", "供应商名称", "投标人",
    "投标总价", "投标总报价", "投标报价总价", "报价总价", "总报价", "投标报价",
    "最高投标限价", "最高限价", "招标控制价", "控制价", "采购预算", "预算金额",
    "项目预算", "投标保证金", "保证金", "工期", "服务期限", "服务期",
    "投标有效期", "响应有效期", "项目经理", "总监理工程师", "项目总监",
    "投标截止时间", "开标时间", "序号", "备注", "合计", "总计",
}


def _field(text: str, pos: int, value, display_value: str | None = None) -> dict:
    occ = occurrence(text, pos)
    return {
        "value": value,
        "display": display_value if display_value is not None else str(value),
        "line": occ["line"],
        "evidence": occ["evidence"],
    }


def _labeled_value(text: str, labels: list[str], max_len: int = 60) -> dict | None:
    """First ``label：value`` on one line; reference-only values skipped."""
    pat = re.compile(
        r"(?:" + "|".join(labels) + r")[ \t]*[：:|]+[ \t]*([^\n，。；;|]{2,"
        + str(max_len) + r"})"
    )
    for m in pat.finditer(text):
        val = " ".join(m.group(1).split()).strip(" 《》“”\"'")
        val = re.split(r"[（(]以下简称", val)[0].strip()
        val = re.split(r"[（(](?:盖章|盖单位|签字)", val)[0].strip()
        if len(val) < 2 or is_reference_only(val):
            continue
        # A horizontal-table header cell is not a field value:
        # ``项目编号 || 投标总价（元） || 工期（天）`` must not yield
        # project_code="投标总价（元）".
        if re.sub(r"[（(][^）)]*[）)]$", "", val).strip() in _HEADER_VALUE_WORDS:
            continue
        if "：" in val or ":" in val:
            continue
        return _field(text, m.start(), re.sub(r"\s+", "", val), val)
    return None


def _labeled_amount(text: str, labels: list[str]) -> dict | None:
    """First labelled amount (元/万元/亿元 aware) with evidence."""
    found = _extract_labeled_amounts(text, labels)
    if not found:
        return None
    yuan, pos = found[0]
    return _field(text, pos, yuan, f"{yuan:,.2f}元")


_DURATION_RE = re.compile(
    r"(\d+(?:\.\d+)?|[" + CN_CHARS + r"]{1,8})\s*(?:个)?(日历天|天|个月|月|年)"
)


def _duration_days(num: str, unit: str) -> float | None:
    if num[0].isdigit():
        value = float(num)
    else:
        parsed = cn_amount_to_yuan(num)
        if parsed is None or parsed <= 0:
            return None
        value = parsed
    factor = {"日历天": 1, "天": 1, "个月": 30, "月": 30, "年": 365}[unit]
    days = value * factor
    return days if 0 < days <= 1e7 else None


def _labeled_duration(text: str, labels: list[str]) -> dict | None:
    """First labelled duration, normalised to days （月≈30天，年≈365天）."""
    strip_pat = re.compile(r"(?:为|不超过|不低于|不少于|：|:|\||\s)*")
    for label in labels:
        for m in re.finditer(re.escape(label), text):
            line_end = text.find("\n", m.end())
            seg = text[m.end() : min(m.end() + 40, line_end if line_end != -1 else len(text))]
            seg = strip_pat.sub("", seg, count=1)
            dm = _DURATION_RE.search(seg[:25])
            if not dm or is_reference_only(seg[: dm.start()]):
                continue
            days = _duration_days(dm.group(1), dm.group(2))
            if days is None:
                continue
            shown = f"{dm.group(1)}{dm.group(2)}"
            if dm.group(2) not in ("天", "日历天"):
                shown += f"（约{days:g}天）"
            return _field(text, m.start(), days, shown)
    return None


def _labeled_validity(text: str) -> dict | None:
    """Bid validity in days: 投标有效期：90天 / 不少于90日历天 …"""
    for m in re.finditer(r"(?:投标有效期|响应有效期|有效期)", text):
        line_end = text.find("\n", m.end())
        seg = text[m.end() : min(m.end() + 60, line_end if line_end != -1 else len(text))]
        dm = re.search(
            r"(\d+(?:\.\d+)?|[" + CN_CHARS + r"]{1,8})\s*(?:个)?(日历天|天|个月|月)",
            seg,
        )
        if not dm or is_reference_only(seg[: dm.start()]):
            continue
        days = _duration_days(dm.group(1), dm.group(2))
        if days is None:
            continue
        return _field(text, m.start(), days, f"{dm.group(1)}{dm.group(2)}")
    return None


def _person(text: str, labels: list[str]) -> dict | None:
    for pos, name in iter_person_names(text, labels):
        return _field(text, pos, name)
    return None


def _requirement_line(text: str, role_words: list[str]) -> dict | None:
    """A line stating a qualification requirement for a key person."""
    for m in re.finditer(r"(?:^|\n)([^\n]{0,120})", text):
        line = m.group(1)
        if any(w in line for w in role_words) and re.search(
            r"(资格|注册|职称|证书|要求|须|应|具有|持有)", line
        ):
            value = " ".join(line.split())[:100]
            pos = m.start() + (1 if text[m.start():m.start()+1] == "\n" else 0)
            return _field(text, pos, value, value)
    return None


def normalize_name(name: str) -> str:
    """Normalise for comparison: full/half width, spaces, punctuation.

    Trailing annotation-only brackets （企业名称/盖章/姓名 …) are not
    part of the name and are stripped first; substantive bracketed
    qualifiers such as a branch name are kept.
    """
    t = unicodedata.normalize("NFKC", strip_annotation_suffix(name))
    t = re.sub(r"[\s　·・\-—_，,。．.；;：:、/\\()（）【】\[\]《》<>\"'“”‘’]", "", t)
    return t.lower()


_CN_NUM = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
           "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}


def normalize_section(section: str) -> str:
    """第一标段 / 1标段 / 第1标段 / 标段一 all compare equal."""
    t = normalize_name(section)
    t = t.replace("标段", "").replace("包", "").lstrip("第")
    # Whole-numeral conversion: char-by-char replacement turns
    # 第十一标段 into "101" and 第二十标段 into "210".
    def _sub(m):
        value = _cn_number(m.group(0))
        return str(value) if value is not None else m.group(0)
    return re.sub(r"[一二三四五六七八九十]+", _sub, t)


_CN_DIGITS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
              "六": 6, "七": 7, "八": 8, "九": 9}


def _cn_number(text: str) -> int | None:
    """一..九十九 style numerals used in section labels."""
    if text.isdigit():
        return int(text)
    if text == "十":
        return 10
    if "十" in text:
        tens, _, ones = text.partition("十")
        t = _CN_DIGITS.get(tens, 1) if tens else 1
        o = _CN_DIGITS.get(ones, 0) if ones else 0
        return t * 10 + o if (tens in _CN_DIGITS or not tens) else None
    return _CN_DIGITS.get(text)


_SECTION_PATTERNS = (
    re.compile(r"第\s*([0-9]+|[一二三四五六七八九十]+)\s*(?:标段|包)(?![\u4e00-\u9fff])"),
    re.compile(r"(?:标段|包号)\s*[:：]\s*第?\s*([0-9]+|[一二三四五六七八九十]+)\s*(?:标段|包)?(?=[\s，。；;|、）)]|$)"),
    re.compile(r"(?<![\u4e00-\u9fff])([一二三四五六七八九十]+)标段(?![\u4e00-\u9fff])"),
)


def detect_sections(text: str) -> list[dict]:
    """All distinct section ids mentioned, with first evidence each.

    Generic mentions （本标段/各标段/分标段） carry no number and are
    ignored. More than one distinct id means the document mixes
    sections and first-value extraction cannot be trusted to belong
    to any single one of them.
    """
    text = clean_text(text)
    found: dict[str, dict] = {}
    for pattern in _SECTION_PATTERNS:
        for m in pattern.finditer(text):
            number = _cn_number(m.group(1))
            if number is None or number <= 0:
                continue
            key = str(number)
            if key not in found:
                occ = occurrence(text, m.start())
                found[key] = {
                    "id": key,
                    "display": f"第{number}标段",
                    "line": occ["line"],
                    "evidence": occ["evidence"],
                }
    # Distinct labelled section names also signal mixed sections.
    names = {
        normalize_name(m.group(1))
        for m in re.finditer(r"标段名称\s*[:：]\s*([^\n，。；;|]{2,30})", text)
    }
    names.discard("")
    if len(names) > 1 and len(found) <= 1:
        for name in sorted(names):
            found.setdefault(f"name:{name}", {
                "id": f"name:{name}", "display": name, "line": 0, "evidence": "",
            })
    return [found[k] for k in sorted(found)]


# Amendment fields the engine does NOT auto-apply. A change statement
# touching one of these must surface as "possibly unhandled" instead
# of silently comparing against the original tender value.
_UNHANDLED_AMENDMENT_FIELDS = {
    "duration": ("工期", "服务期限", "服务期", "监理服务期"),
    "bond": ("投标保证金", "保证金", "保函"),
    "validity": ("投标有效期", "响应有效期", "有效期"),
    "personnel": ("项目经理", "总监理工程师", "项目总监", "关键人员", "人员资格"),
    "qualification": ("资质", "资格要求", "投标人资格"),
}
_CHANGE_WORDS = ("变更", "修改", "调整", "更正", "改为", "现为", "取消",
                 "补充", "澄清", "以本", "重新", "延期", "顺延")


def detect_unhandled_amendment_changes(text: str) -> dict[str, dict]:
    """Unsupported-field change statements in an amendment document."""
    text = clean_text(text)
    hits: dict[str, dict] = {}
    for line_no, line in enumerate(text.splitlines(), 1):
        if not any(word in line for word in _CHANGE_WORDS):
            continue
        for field, keywords in _UNHANDLED_AMENDMENT_FIELDS.items():
            if field not in hits and any(k in line for k in keywords):
                hits[field] = {"line": line_no, "evidence": line.strip()[:180]}
    return hits


def _date_field(entry: dict | None) -> dict | None:
    if not entry:
        return None
    not_specified = entry.get("time_status") in ("not_specified", "invalid")
    suffix = "（原文时刻无效，需人工确认）" if entry.get("time_status") == "invalid" else "（时刻未指定）"
    return {
        # Date only when no usable clock time was stated: comparisons
        # must not treat a guessed time as a real deadline.
        "value": entry["datetime"][:10] if not_specified else entry["datetime"],
        "display": entry["datetime"][:10] + suffix if not_specified else entry["datetime"],
        "time_status": entry.get("time_status", "specified"),
        "line": entry["line"],
        "evidence": entry["evidence"],
    }


def _qualification(text: str) -> dict | None:
    pat = re.compile(
        r"(?:投标人资格要求|资质要求|资格要求|投标人资格)[ \t]*[：:|]+[ \t]*([^\n]{2,100})"
    )
    for m in pat.finditer(text):
        val = " ".join(m.group(1).split()).strip(" 。")
        if is_reference_only(val):
            continue
        return _field(text, m.start(), val, val)
    return None


def extract_tender(text: str) -> dict:
    """Structured requirements from a tender document (None = 未抽到）."""
    text = clean_text(text)
    dates, _warnings = extract_dates(text)
    # Budget is not a price cap: 采购预算 alone never grounds a
    # TG-A002 over-cap verdict.  It is extracted separately so an
    # over-budget bid can be flagged for human confirmation instead.
    max_price = _labeled_amount(
        text, ["最高投标限价", "最高限价", "招标控制价", "控制价"]
    )
    budget = _labeled_amount(text, ["预算金额", "项目预算", "采购预算", "预算"])
    return {
        "project_name": _labeled_value(text, ["采购项目名称", "项目名称", "工程名称"]),
        "project_code": _labeled_value(
            text, ["项目编号", "招标编号", "采购编号", "项目代码", "招标项目编号"], 40
        ),
        "section": _labeled_value(text, ["标段名称", "标段", "包号"], 30),
        "max_price": max_price,
        "budget": budget,
        "bond": _labeled_amount(text, ["投标保证金", "磋商保证金", "谈判保证金"]),
        "duration": _labeled_duration(text, ["工期", "服务期限", "服务期", "监理服务期"]),
        "validity": _labeled_validity(text),
        "submission_deadline": _date_field(dates.get("submission")),
        "opening_time": _date_field(dates.get("opening")),
        "qualification": _qualification(text),
        "project_manager_requirement": _requirement_line(text, ["项目经理"]),
        "chief_engineer_requirement": _requirement_line(text, ["总监理工程师", "项目总监"]),
        "rejection_clauses": scan_rejection_clauses(text),
    }


def extract_bid(text: str) -> dict:
    """Structured responses from a bid document (None = 未抽到）."""
    text = clean_text(text)
    total = _labeled_amount(
        text,
        ["投标总价", "投标总报价", "总报价", "报价总价", "投标报价总价",
         "监理服务费总价", "投标报价"],
    )
    cn = _extract_cn_amounts(text)
    total_cn = (
        _field(text, cn[0][1], cn[0][0], f"{cn[0][0]:,.2f}元（大写）") if cn else None
    )
    bond = _labeled_amount(text, ["投标保证金", "磋商保证金", "保证金"])
    bond_form = None
    m = re.search(r"(投标保函|银行保函|保证保险|电子保函|电汇|转账|现金)", text)
    if m and "保证金" in text[max(0, m.start() - 60) : m.start() + 60]:
        bond_form = _field(text, m.start(), m.group(1))
    return {
        "bidder_name": _labeled_value(
            text,
            ["投标人名称", "投标单位名称", "投标人（盖章）", "供应商名称", "投标人"],
        ),
        "project_name": _labeled_value(text, ["采购项目名称", "项目名称", "工程名称"]),
        "project_code": _labeled_value(
            text, ["项目编号", "招标编号", "采购编号", "项目代码", "招标项目编号"], 40
        ),
        "section": _labeled_value(text, ["标段名称", "标段", "包号"], 30),
        "total_price": total,
        "total_price_cn": total_cn,
        "duration": _labeled_duration(text, ["工期", "服务期限", "服务期", "监理服务期"]),
        "validity": _labeled_validity(text),
        "project_manager": _person(text, ["项目经理"]),
        "chief_engineer": _person(text, ["总监理工程师", "项目总监", "总监"]),
        "bond": bond,
        "bond_form": bond_form,
    }


_STATUS_CN = {
    "consistent": "一致",
    "inconsistent": "不一致",
    "not_extracted": "未抽到",
    "not_checked": "未检查",
}


def _evidence(field: dict | None) -> dict | None:
    if not field:
        return None
    out = {"value": field["display"], "line": field["line"],
           "evidence": field["evidence"]}
    if field.get("source_file"):
        out["source_file"] = field["source_file"]
    return out


def _finding(severity, rule, title, detail, suggestion, tender_f, bid_f):
    return {
        "severity": severity,
        "category": "compare",
        "rule": rule,
        "title": title,
        "detail": detail,
        "suggestion": suggestion,
        "values": [
            f"招标：{tender_f['display']}" if tender_f else "招标：未抽到",
            f"投标：{bid_f['display']}" if bid_f else "投标：未抽到",
        ],
        "tender": _evidence(tender_f),
        "bid": _evidence(bid_f),
        "occurrences": [],
    }


def _row(item, label, tender_f, bid_f, status, note=""):
    return {
        "item": item,
        "label": label,
        "tender_value": tender_f["display"] if tender_f else None,
        "bid_value": bid_f["display"] if bid_f else None,
        "status": status,
        "status_label": _STATUS_CN[status],
        "tender_evidence": _evidence(tender_f),
        "bid_evidence": _evidence(bid_f),
        "note": note,
    }


def compare_texts(
    tender_text: str,
    bid_text: str,
    tender_source: str = "<tender>",
    bid_source: str = "<bid>",
    amendments: list[tuple] | None = None,
    tender_meta: dict | None = None,
    bid_meta: dict | None = None,
    section: str | None = None,
    strict: bool = False,
    bid_extras: list[tuple] | None = None,
) -> dict:
    """Compare tender requirements against bid responses.

    ``amendments`` is a list of (source, text[, meta]) clarification
    documents. A single agreed new deadline / price cap overrides the
    original tender value; conflicting values across amendments are
    reported for manual confirmation and never auto-picked. Changes
    to unsupported fields （工期/保证金/有效期/人员/资质） downgrade the
    related findings instead of comparing against stale values.

    ``section`` pins the comparison to one section; section-dependent
    rules only run when both documents explicitly name exactly that
    section. Mixed-section documents skip those rules entirely —
    values are never compared across sections.
    """
    tender_text = clean_text(tender_text)
    bid_text = clean_text(bid_text)
    tender = extract_tender(tender_text)
    bid = extract_bid(bid_text)
    for field in bid.values():
        if field:
            field["source_file"] = display(bid_source)

    # --- Multi-file bid package （商务标/技术标/报价表分文件） ----------
    # Fields are extracted per file and merged by filling gaps only;
    # texts are never concatenated, and every field keeps the name of
    # the file it came from.  A field stated differently in two bid
    # files is reported, not silently resolved.
    bid_extra_infos: list[dict] = []
    bid_extra_texts: list[tuple[str, str]] = []
    extra_conflicts: list[dict] = []
    excluded_bid_extras: list[dict] = []
    # Same-semantic fields stated differently across bid files are a
    # conflict, whichever label each file used （工期 vs 服务期 etc.).
    # The mapped coverage items become not_checked and coverage is
    # partial: a conflicting package must not report a clean pass.
    _num = lambda v: round(float(v), 2)  # noqa: E731
    _CONFLICT_FIELDS = {
        "project_name": ("项目名称", normalize_name, ["project_name"]),
        "project_code": ("项目编号", normalize_name, ["project_code"]),
        "section": ("标段", normalize_section, ["section"]),
        "bidder_name": ("投标人名称", normalize_name, ["bidder_name"]),
        "total_price": ("投标总价", _num, ["max_price", "amount_cn"]),
        "total_price_cn": ("大写金额", _num, ["amount_cn"]),
        "duration": ("工期/服务期", _num, ["duration"]),
        "validity": ("投标有效期", _num, ["validity"]),
        "bond": ("投标保证金", _num, ["bond"]),
        "project_manager": ("项目经理", normalize_name, ["project_manager"]),
        "chief_engineer": ("总监理工程师", normalize_name, ["chief_engineer"]),
    }
    extra_conflict_items: set[str] = set()
    _tender_section_ids_early = {s["id"] for s in detect_sections(tender_text)}
    _bid_section_ids_early = {s["id"] for s in detect_sections(bid_text)}
    _target_section_ids = (
        {normalize_section(section)} if section
        else (_tender_section_ids_early & _bid_section_ids_early)
        or _tender_section_ids_early or _bid_section_ids_early
    )
    for entry in bid_extras or []:
        source, etext = entry[0], entry[1]
        emeta = entry[2] if len(entry) > 2 else None
        etext = clean_text(etext)
        responses = extract_bid(etext)
        for field in responses.values():
            if field:
                field["source_file"] = display(source)
        e_parse = _parse_status(etext, emeta)
        if e_parse["status"] != "ok" and not e_parse["pages"] \
                and e_parse["nonspace_characters"] > 0:
            # A short text extra (e.g. a one-page quotation sheet) is
            # legitimately brief; only scanned-image (paged, near-empty)
            # or empty extras count as incompletely parsed.
            e_parse = {**e_parse, "status": "ok", "message": None}
        # An extra explicitly belonging to another section is never
        # merged into this section's bid (no cross-section splicing
        # of e.g. total price with the main file's uppercase amount).
        e_sections = detect_sections(etext)
        e_section_ids = {s["id"] for s in e_sections}
        excluded = bool(
            e_section_ids and _target_section_ids
            and e_section_ids.isdisjoint(_target_section_ids)
        )
        bid_extra_infos.append({
            "source": display(source),
            "role": detect_role(etext),
            "parse_status": e_parse,
            "responses": responses,
            "sections": e_sections,
            "excluded_other_section": excluded,
        })
        if excluded:
            excluded_bid_extras.append({
                "source": display(source),
                "sections": [s["display"] for s in e_sections],
                "reason": "附加投标文件标段与对照标段不一致，未合并其字段（不跨标段拼接）",
                "evidence": e_sections[0]["evidence"] if e_sections else "",
            })
            continue
        bid_extra_texts.append((display(source), etext))
        for key, field in responses.items():
            if not field:
                continue
            if not bid.get(key):
                bid[key] = field
            elif key in _CONFLICT_FIELDS:
                label, norm, items = _CONFLICT_FIELDS[key]
                if norm(bid[key]["value"]) != norm(field["value"]):
                    extra_conflict_items.update(items)
                    extra_conflicts.append({
                        "severity": "warning", "category": "compare",
                        "rule": "bid_extra_conflict",
                        "title": f"多文件投标{label}不一致",
                        "detail": (
                            f"{label}在 {bid[key].get('source_file', bid_source)} 为"
                            f"「{bid[key]['display']}」，在 {display(source)} 为"
                            f"「{field['display']}」。相关覆盖项已改为未检查，"
                            "覆盖不完整，请人工确认以哪份为准。"),
                        "suggestion": f"统一各投标分文件的{label}后重新对照。",
                        "values": [
                            f"{bid[key].get('source_file', bid_source)}：{bid[key]['display']}",
                            f"{display(source)}：{field['display']}",
                        ],
                        "tender": None, "bid": _evidence(field),
                        "occurrences": [],
                    })

    warnings: list[str] = [
        f"附加投标文件 {e['source']} 为{'、'.join(e['sections'])}，"
        "与对照标段不一致，已排除其字段（不跨标段拼接）。"
        for e in excluded_bid_extras
    ]
    tender_role = detect_role(tender_text)
    bid_role = detect_role(bid_text)
    if tender_role["role"] == "bid":
        warnings.append(
            "招标文件位置的文件被识别为投标文件，疑似两个文件传反了；"
            "仍按传入位置对照，请核对参数顺序。"
        )
    if bid_role["role"] == "tender":
        warnings.append(
            "投标文件位置的文件被识别为招标文件，疑似两个文件传反了；"
            "仍按传入位置对照，请核对参数顺序。"
        )

    overrides: list[dict] = []
    amendment_infos = []
    excluded_amendments: list[dict] = []
    ambiguous_amendment_items: set[str] = set()
    unhandled_changes: dict[str, dict] = {}
    amendment_conflicts: list[dict] = []
    cap_candidates: list[tuple[str, dict]] = []
    deadline_candidates: list[tuple[str, dict]] = []
    _multi_section_early = (
        len(_tender_section_ids_early) > 1 or len(_bid_section_ids_early) > 1
    )
    for entry in amendments or []:
        source, atext = entry[0], entry[1]
        ameta = entry[2] if len(entry) > 2 else None
        atext = clean_text(atext)
        a_dates, _ = extract_dates(atext)
        a_cap = _labeled_amount(atext, ["最高投标限价", "最高限价", "招标控制价", "控制价"])
        a_deadline = _date_field(a_dates.get("submission"))
        a_unhandled = detect_unhandled_amendment_changes(atext)
        a_parse = _parse_status(atext, ameta)
        if a_parse["status"] != "ok" and not a_parse["pages"] \
                and a_parse["nonspace_characters"] > 0:
            # A short clarification note is legitimately brief; only
            # scanned-image (paged, near-empty) or empty amendments
            # count as incompletely parsed.
            a_parse = {**a_parse, "status": "ok", "message": None}
        # Judge the amendment's section scope before applying it:
        # another section's clarification never rewrites this
        # section's cap/deadline, and an unclear scope (several
        # sections named, or unlabelled while the pair mixes
        # sections) is never auto-applied.
        a_sections = detect_sections(atext)
        a_section_ids = {s["id"] for s in a_sections}
        if a_section_ids and _target_section_ids \
                and a_section_ids.isdisjoint(_target_section_ids):
            scope = "other_section"
        elif len(a_section_ids) > 1 or (
            not a_section_ids and _multi_section_early
        ):
            scope = "ambiguous"
        else:
            scope = "applicable"
        amendment_infos.append(
            {"source": display(source), "role": detect_role(atext),
             "parse_status": a_parse,
             "max_price": a_cap, "submission_deadline": a_deadline,
             "unhandled_changes": a_unhandled,
             "sections": a_sections, "scope": scope}
        )
        if scope == "other_section":
            excluded_amendments.append({
                "source": display(source),
                "sections": [s["display"] for s in a_sections],
                "reason": "答疑/变更文件标段与对照标段不一致，未应用其数值",
                "evidence": a_sections[0]["evidence"] if a_sections else "",
                "max_price": a_cap, "submission_deadline": a_deadline,
            })
            warnings.append(
                f"答疑文件 {display(source)} 为"
                f"{'、'.join(s['display'] for s in a_sections)}，"
                "与对照标段不一致，未应用其限价/截止时间。"
            )
            continue
        if scope == "ambiguous":
            for field, hit in a_unhandled.items():
                unhandled_changes.setdefault(
                    field, {**hit, "source": display(source)})
            if a_cap:
                ambiguous_amendment_items.add("max_price")
            if a_deadline:
                ambiguous_amendment_items.add("submission_deadline")
            warnings.append(
                f"答疑文件 {display(source)} 适用标段范围不明，"
                "未自动覆盖限价/截止时间，需人工确认。"
            )
            continue
        for field, hit in a_unhandled.items():
            unhandled_changes.setdefault(
                field, {**hit, "source": display(source)})
        if a_cap:
            cap_candidates.append((display(source), a_cap))
        if a_deadline:
            deadline_candidates.append((display(source), a_deadline))

    amendment_conflict_items: set[str] = set()

    def apply_override(item, label, candidates):
        distinct = {c["value"] for _s, c in candidates}
        if len(distinct) > 1:
            amendment_conflict_items.add(item)
            amendment_conflicts.append({
                "item": item, "label": label,
                "values": [f"{s}：{c['display']}" for s, c in candidates],
            })
            return
        if not candidates:
            return
        source, field = candidates[-1]
        if (
            item == "submission_deadline"
            and field.get("time_status") == "not_specified"
            and tender[item]
            and tender[item].get("time_status") != "not_specified"
            and field["value"] == tender[item]["value"][:10]
        ):
            warnings.append(
                "答疑文件截止日期未注明具体时刻，与原截止时间同日；"
                "时刻未指定，不覆盖原时刻，请人工确认。"
            )
            return
        if not tender[item] or field["value"] != tender[item]["value"]:
            overrides.append(
                {"item": item, "label": label,
                 "original": tender[item]["display"] if tender[item] else "未抽到",
                 "amended": field["display"], "source": source}
            )
            tender[item] = {**field, "amended_from": source}

    apply_override("max_price", "最高限价", cap_candidates)
    apply_override("submission_deadline", "投标截止时间", deadline_candidates)

    findings: list[dict] = []
    coverage: list[dict] = []

    # --- Multi-section safety guard -------------------------------------
    # Section-dependent values （限价/工期/保证金/关键人员） must never be
    # compared across sections. Mixed-section documents cannot be
    # isolated by first-value extraction, so those rules are skipped
    # and reported as not checked rather than risking a false verdict.
    tender_sections = detect_sections(tender_text)
    bid_sections = detect_sections(bid_text)
    _seen_section_ids = {s["id"] for s in bid_sections}
    for _src, _etext in bid_extra_texts:
        for _sec in detect_sections(_etext):
            if _sec["id"] not in _seen_section_ids:
                _seen_section_ids.add(_sec["id"])
                bid_sections.append({**_sec, "source_file": _src})
    tender_section_ids = {s["id"] for s in tender_sections}
    bid_section_ids = {s["id"] for s in bid_sections}
    requested_section = normalize_section(section) if section else None
    section_conflict = (
        len(tender_section_ids) == 1 and len(bid_section_ids) == 1
        and tender_section_ids != bid_section_ids
    )
    multi_section = len(tender_section_ids) > 1 or len(bid_section_ids) > 1
    guard_reason: str | None = None
    if section_conflict:
        guard_reason = "标段编号不一致，依赖标段的规则未检查（不跨标段比较）"
    elif multi_section:
        guard_reason = "未检查（多标段无法隔离）"
    elif requested_section is not None and not (
        tender_section_ids == {requested_section}
        and bid_section_ids == {requested_section}
    ):
        guard_reason = (
            f"未检查（指定标段 {section} 无法可靠限定：双方须都明确该标段"
            "且无其他标段数据混杂）"
        )
    section_guard = {
        "tender_sections": tender_sections,
        "bid_sections": bid_sections,
        "requested_section": section,
        "conflict": section_conflict,
        "multi_section": multi_section,
        "dependent_rules_skipped": guard_reason is not None,
        "reason": guard_reason,
    }
    if guard_reason and not section_conflict:
        findings.append({
            "severity": "warning", "category": "compare",
            "rule": "multi_section_guard",
            "title": "多标段护栏：依赖标段的规则未检查",
            "detail": (
                f"招标文件检出标段 {[s['display'] for s in tender_sections] or '未识别'}，"
                f"投标文件检出标段 {[s['display'] for s in bid_sections] or '未识别'}。"
                "最高限价/工期/保证金/关键人员等依赖标段的对照已跳过，"
                "绝不跨标段比较；请拆分单标段文件后分别对照，"
                "或确认双方均为同一单标段后用 --section 指定。"
            ),
            "suggestion": "按标段拆分招标/投标文件，逐标段重新运行 compare。",
            "values": [], "tender": None, "bid": None, "occurrences": [],
        })

    def name_rule(item, label, tender_f, bid_f, normalizer, suggestion):
        if not tender_f or not bid_f:
            missing = "招标文件" if not tender_f else "投标文件"
            coverage.append(_row(item, label, tender_f, bid_f, "not_extracted",
                                 f"{missing}未抽到{label}，未对照（不计为通过）"))
            return
        if normalizer(str(tender_f["value"])) == normalizer(str(bid_f["value"])):
            coverage.append(_row(item, label, tender_f, bid_f, "consistent"))
        else:
            coverage.append(_row(item, label, tender_f, bid_f, "inconsistent"))
            findings.append(_finding(
                "high", f"{item}_mismatch", f"{label}不一致",
                f"招标文件{label}为「{tender_f['display']}」，投标文件为"
                f"「{bid_f['display']}」，归一化（去空格/标点/全半角）后仍不同。",
                suggestion.format(line=bid_f["line"], value=tender_f["display"]),
                tender_f, bid_f,
            ))

    name_rule(
        "project_name", "项目名称", tender["project_name"], bid["project_name"],
        normalize_name,
        "将投标文件第{line}行项目名称改为与招标文件一致：「{value}」，或核对是否投错项目。",
    )
    name_rule(
        "project_code", "项目编号", tender["project_code"], bid["project_code"],
        normalize_name,
        "将投标文件第{line}行项目编号改为「{value}」，并全文搜索旧编号一并修正。",
    )
    if multi_section:
        coverage.append(_row(
            "section", "标段", tender["section"], bid["section"], "not_checked",
            "未检查（多标段无法隔离）：招标检出 "
            + "、".join(s["display"] for s in tender_sections)
            + "；投标检出 "
            + "、".join(s["display"] for s in bid_sections)
            + "，请拆分单标段文件后分别对照"))
    elif section_conflict:
        coverage.append(_row(
            "section", "标段", tender["section"], bid["section"], "inconsistent",
            guard_reason or ""))
        findings.append(_finding(
            "high", "section_mismatch", "标段不一致",
            f"招标文件标段为「{tender_sections[0]['display']}」，投标文件为"
            f"「{bid_sections[0]['display']}」。依赖标段的规则（最高限价/工期/"
            "保证金/关键人员）已跳过，不跨标段比较。",
            "核对是否投错标段；确认标段后重新对照，依赖标段的规则才会执行。",
            tender["section"], bid["section"],
        ))
    elif requested_section is not None and guard_reason:
        coverage.append(_row(
            "section", "标段", tender["section"], bid["section"], "not_checked",
            guard_reason))
    else:
        name_rule(
            "section", "标段", tender["section"], bid["section"],
            normalize_section,
            "将投标文件第{line}行标段改为「{value}」，或核对是否投错标段。",
        )

    cap, total = tender["max_price"], bid["total_price"]
    budget = tender.get("budget")
    cap_note = ""
    if cap and cap.get("amended_from"):
        cap_note = f"以答疑/变更文件（{cap['amended_from']}）为准"
    cap_unresolved = (
        "max_price" in amendment_conflict_items
        or "max_price" in ambiguous_amendment_items
    )
    if guard_reason:
        coverage.append(_row("max_price", "最高限价 vs 投标总价", cap, total,
                             "not_checked", guard_reason))
    elif cap_unresolved:
        # Conflicting / scope-ambiguous amendments: the cap itself is
        # unresolved, so this item is not_checked — never "consistent"
        # against the original value.  Evidence stays in the row and
        # in the TG-G003 / warning records.
        reason = (
            "多份答疑限价冲突，未自动取一，限价未检查，需人工确认"
            if "max_price" in amendment_conflict_items
            else "答疑适用标段范围不明，未自动覆盖，限价未检查，需人工确认"
        )
        coverage.append(_row("max_price", "最高限价 vs 投标总价", cap, total,
                             "not_checked", reason))
        if cap and total and total["value"] > cap["value"]:
            findings.append(_finding(
                "high", "total_over_cap", "投标总价超过最高限价",
                f"投标总价 {total['display']} 超过原招标最高限价 {cap['display']}"
                f"（超出 {total['value'] - cap['value']:,.2f}元）；"
                "但答疑限价尚未确认（冲突/范围不明），覆盖项为未检查，"
                "请人工确认最终限价后再判定。",
                f"人工确认最终限价；若仍为 {cap['display']}，将投标文件"
                f"第{total['line']}行投标总价降至不超过该限价，"
                "并同步修正大写金额与分项报价合计。",
                cap, total,
            ))
    elif not cap and budget:
        # Budget only: no explicit cap, so no over-cap verdict.
        coverage.append(_row(
            "max_price", "最高限价 vs 投标总价", None, total, "not_checked",
            f"招标文件仅检出采购预算 {budget['display']}，未检出最高限价/"
            "招标控制价，预算不等于限价，限价未检查，需人工确认"))
        if total and total["value"] > budget["value"]:
            findings.append(_finding(
                "high", "total_over_budget", "投标总价超过采购预算",
                f"投标总价 {total['display']} 超过采购预算 {budget['display']}"
                f"（超出 {total['value'] - budget['value']:,.2f}元）。"
                "采购预算不等于最高限价，本条不作超限价判定；"
                "但多类采购文件规定报价超预算按无效投标处理，需人工确认。",
                f"人工确认预算是否为报价上限；如是，将投标文件第{total['line']}行"
                f"投标总价降至不超过 {budget['display']}，"
                "并同步修正大写金额与分项报价合计。",
                budget, total,
            ))
    elif not cap or not total:
        missing = "招标文件最高限价" if not cap else "投标总价"
        coverage.append(_row("max_price", "最高限价 vs 投标总价", cap, total,
                             "not_extracted", f"{missing}未抽到，未对照（不计为通过）"))
    elif total["value"] > cap["value"]:
        coverage.append(_row("max_price", "最高限价 vs 投标总价", cap, total,
                             "inconsistent", cap_note))
        findings.append(_finding(
            "high", "total_over_cap", "投标总价超过最高限价",
            f"投标总价 {total['display']} 超过最高限价 {cap['display']}"
            f"（超出 {total['value'] - cap['value']:,.2f}元），"
            "多数招标文件规定超限价按废标处理。",
            f"将投标文件第{total['line']}行投标总价降至不超过 {cap['display']}，"
            "并同步修正大写金额与分项报价合计。",
            cap, total,
        ))
    else:
        coverage.append(_row("max_price", "最高限价 vs 投标总价", cap, total,
                             "consistent", cap_note))

    cn = bid["total_price_cn"]
    if guard_reason:
        # Total and uppercase amount may belong to different
        # sections; never splice them across sections.
        coverage.append(_row("amount_cn", "大小写金额", total, cn,
                             "not_checked", guard_reason))
    elif not total or not cn:
        missing = "投标总价（小写）" if not total else "大写金额"
        coverage.append(_row("amount_cn", "大小写金额", total, cn,
                             "not_extracted", f"{missing}未抽到，未对照（不计为通过）"))
    elif abs(total["value"] - cn["value"]) > 0.005:
        coverage.append(_row("amount_cn", "大小写金额", total, cn, "inconsistent", "小写 vs 大写，均在投标文件内"))
        finding = _finding(
            "high", "amount_cn_mismatch", "大小写金额不一致",
            f"小写投标总价 {total['display']} 与大写金额 {cn['display']} 不一致；"
            "请核对实际报价及招标文件的金额修正规则后修正，不要默认以任一写法为准。",
            f"核对实际报价及适用修正规则后，修正投标文件第{cn['line']}行"
            "大写金额或小写总价，使两者一致。",
            None, total,
        )
        # Both amounts live in the bid document. Never park the bid's
        # figures amount in the "tender" slot: renderers label that
        # slot 招标侧, which misattributes bid evidence to the tender.
        finding["values"] = [
            f"投标小写：{total['display']}",
            f"投标大写：{cn['display']}",
        ]
        finding["occurrences"] = [_evidence(cn)]
        findings.append(finding)
    else:
        coverage.append(_row("amount_cn", "大小写金额", total, cn, "consistent", "小写 vs 大写，均在投标文件内"))

    def limit_rule(item, label, tender_f, bid_f, over_is_bad, rule, title, suggestion,
                   section_dependent=False):
        if section_dependent and guard_reason:
            coverage.append(_row(item, label, tender_f, bid_f, "not_checked",
                                 guard_reason))
            return
        if not tender_f or not bid_f:
            missing = f"招标文件{label}要求" if not tender_f else f"投标文件{label}响应"
            coverage.append(_row(item, label, tender_f, bid_f, "not_extracted",
                                 f"{missing}未抽到，未对照（不计为通过）"))
            return
        bad = (bid_f["value"] > tender_f["value"] if over_is_bad
               else bid_f["value"] < tender_f["value"])
        if bad:
            coverage.append(_row(item, label, tender_f, bid_f, "inconsistent"))
            findings.append(_finding(
                "high", rule, title,
                f"招标要求{label} {tender_f['display']}，投标响应 {bid_f['display']}，"
                "不满足招标要求，可能被否决投标。",
                suggestion.format(line=bid_f["line"], value=tender_f["display"]),
                tender_f, bid_f,
            ))
        else:
            coverage.append(_row(item, label, tender_f, bid_f, "consistent"))

    limit_rule(
        "duration", "工期/服务期", tender["duration"], bid["duration"], True,
        "duration_over", "工期响应超过招标要求",
        "将投标文件第{line}行工期改为不超过 {value}，或核对是否笔误，并同步进度计划。",
        section_dependent=True,
    )
    limit_rule(
        "validity", "投标有效期", tender["validity"], bid["validity"], False,
        "validity_short", "投标有效期短于招标要求",
        "将投标文件第{line}行投标有效期改为不少于 {value}。",
    )

    t_bond, b_bond = tender["bond"], bid["bond"]
    if guard_reason:
        coverage.append(_row("bond", "投标保证金", t_bond, b_bond,
                             "not_checked", guard_reason))
    elif not t_bond or not b_bond:
        missing = "招标文件保证金要求" if not t_bond else "投标文件保证金缴纳表述"
        note = f"{missing}未抽到，未对照（不计为通过）"
        if bid["bond_form"]:
            note += f"；投标文件检出缴纳形式：{bid['bond_form']['display']}，金额需人工核对凭证"
        coverage.append(_row("bond", "投标保证金", t_bond, b_bond, "not_extracted", note))
    elif abs(t_bond["value"] - b_bond["value"]) > 0.005:
        coverage.append(_row("bond", "投标保证金", t_bond, b_bond, "inconsistent"))
        findings.append(_finding(
            "warning", "bond_mismatch", "保证金金额与招标要求不一致",
            f"招标要求保证金 {t_bond['display']}，投标文件表述 {b_bond['display']}；"
            "可能为保函/保证保险等形式或分标段缴纳，需人工确认凭证金额。",
            f"核对保证金凭证，将投标文件第{b_bond['line']}行金额改为 {t_bond['display']}"
            "或注明保函形式与保额。",
            t_bond, b_bond,
        ))
    else:
        coverage.append(_row("bond", "投标保证金", t_bond, b_bond, "consistent"))

    for item, label, req, person in (
        ("project_manager", "项目经理",
         tender["project_manager_requirement"], bid["project_manager"]),
        ("chief_engineer", "总监理工程师",
         tender["chief_engineer_requirement"], bid["chief_engineer"]),
    ):
        if guard_reason:
            coverage.append(_row(item, label, req, person, "not_checked",
                                 guard_reason))
        elif not req:
            coverage.append(_row(item, label, None, person, "not_checked",
                                 f"招标文件未抽到{label}资格要求，未对照（不计为通过）"))
        elif not person:
            coverage.append(_row(item, label, req, None, "not_extracted",
                                 f"投标文件未检出{label}姓名（未检出≠缺失）"))
            findings.append(_finding(
                "warning", f"{item}_not_detected",
                f"招标要求{label}资格，投标文件未检出对应人员",
                f"招标文件有{label}资格要求，但投标文件文本层未检出{label}姓名；"
                "未检出≠缺失，人员可能只出现在证书扫描件中，需人工核查。",
                f"在投标文件中明确填写{label}姓名并附资格证书，或人工确认证书扫描件已附。",
                req, None,
            ))
        else:
            coverage.append(_row(item, label, req, person, "consistent",
                                 "已检出对应人员，资格证书是否满足要求需人工核查"))

    placeholders = extract_placeholders(bid_text)
    quoted_lines = template_section_lines(bid_text)
    real = [{**o, "source_file": display(bid_source)}
            for o in placeholders if o["line"] not in quoted_lines]
    for _src, _etext in bid_extra_texts:
        _quoted = template_section_lines(_etext)
        real += [{**o, "source_file": _src}
                 for o in extract_placeholders(_etext)
                 if o["line"] not in _quoted]
    if real:
        first = real[0]
        ph_field = {"value": first["value"], "display": f"{len(real)} 处占位符",
                    "line": first["line"], "evidence": first["evidence"]}
        coverage.append(_row("placeholders", "投标文件占位符",
                             {"display": "不适用", "line": 0, "evidence": ""},
                             ph_field, "inconsistent"))
        finding = _finding(
            "high", "bid_placeholders", f"投标文件占位符残留 {len(real)} 处",
            "投标文件仍有未填写的模板占位符，递交前必须逐处填掉或删掉。",
            f"逐处处理占位符（首处在投标文件第{first['line']}行），填完后重新对照检查。",
            None, ph_field,
        )
        finding["occurrences"] = real
        findings.append(finding)
    else:
        coverage.append(_row("placeholders", "投标文件占位符",
                             {"display": "不适用", "line": 0, "evidence": ""},
                             {"display": "0 处", "line": 0, "evidence": ""},
                             "consistent", "未检出占位符残留"))

    deadline_note = "投标文件无需响应此项，递交时间以此为准"
    if tender["submission_deadline"] and tender["submission_deadline"].get("amended_from"):
        deadline_note = (
            f"以答疑/变更文件（{tender['submission_deadline']['amended_from']}）为准，"
            "原招标截止时间已变更"
        )
    coverage.append(_row(
        "submission_deadline", "投标截止时间", tender["submission_deadline"], None,
        "not_checked" if tender["submission_deadline"] else "not_extracted",
        deadline_note if tender["submission_deadline"] else "招标文件未抽到投标截止时间"))
    coverage.append(_row(
        "opening_time", "开标时间", tender["opening_time"], None,
        "not_checked" if tender["opening_time"] else "not_extracted",
        "投标文件无需响应此项" if tender["opening_time"] else "招标文件未抽到开标时间"))
    coverage.append(_row(
        "qualification", "资质要求", tender["qualification"], None,
        "not_checked" if tender["qualification"] else "not_extracted",
        "资质是否满足需人工核查证书，未自动判定"
        if tender["qualification"] else "招标文件未抽到资质要求"))
    coverage.append(_row(
        "bidder_name", "投标人名称",
        {"display": "不适用", "line": 0, "evidence": ""}, bid["bidder_name"],
        "not_checked" if bid["bidder_name"] else "not_extracted",
        "仅抽取展示，请人工核对与营业执照/盖章一致"
        if bid["bidder_name"] else "投标文件未抽到投标人名称"))

    # --- Excluded other-section documents: stated, never silent ---
    for excluded in excluded_amendments:
        findings.append({
            "severity": "notice", "category": "compare",
            "rule": "amendment_excluded_section",
            "title": "异标段答疑未应用",
            "detail": f"答疑文件 {excluded['source']} 为"
                      f"{'、'.join(excluded['sections'])}，与对照标段不一致，"
                      "其限价/截止时间未覆盖本标段数值。"
                      f"证据：{excluded['evidence']}",
            "suggestion": "确认该答疑确实属于其他标段；如属本标段，修正标段标注后重新对照。",
            "values": [f"{excluded['source']}：{'、'.join(excluded['sections'])}"],
            "tender": None, "bid": None, "occurrences": [],
        })
    for excluded in excluded_bid_extras:
        findings.append({
            "severity": "notice", "category": "compare",
            "rule": "bid_extra_excluded_section",
            "title": "异标段附加投标文件未合并",
            "detail": f"附加投标文件 {excluded['source']} 为"
                      f"{'、'.join(excluded['sections'])}，与对照标段不一致，"
                      "其字段未合并进本标段投标响应（不跨标段拼接）。"
                      f"证据：{excluded['evidence']}",
            "suggestion": "确认该文件确实属于其他标段；如属本标段，修正标段标注后重新对照。",
            "values": [f"{excluded['source']}：{'、'.join(excluded['sections'])}"],
            "tender": None, "bid": None, "occurrences": [],
        })

    # --- Multi-file conflicts: mapped items become not_checked ---
    if extra_conflict_items:
        _CONFLICT_RULES = {
            "project_name": {"project_name_mismatch"},
            "project_code": {"project_code_mismatch"},
            "section": {"section_mismatch"},
            "max_price": {"total_over_cap", "total_over_budget"},
            "amount_cn": {"amount_cn_mismatch"},
            "duration": {"duration_over"},
            "validity": {"validity_short"},
            "bond": {"bond_mismatch"},
            "project_manager": {"project_manager_not_detected"},
            "chief_engineer": {"chief_engineer_not_detected"},
        }
        downgrade_rules: set[str] = set()
        for item in extra_conflict_items:
            downgrade_rules |= _CONFLICT_RULES.get(item, set())
        for row in coverage:
            if row["item"] in extra_conflict_items:
                row["status"] = "not_checked"
                row["status_label"] = _STATUS_CN["not_checked"]
                note = "多份投标文件该字段取值冲突，未检查，需人工确认以哪份为准"
                row["note"] = (row["note"] + "；" if row["note"] else "") + note
        for finding in findings:
            if finding["rule"] in downgrade_rules \
                    and finding["severity"] == "high":
                finding["severity"] = "warning"
                finding["detail"] += (
                    "但多份投标文件该字段取值冲突（见 TG-C007），"
                    "已降级为提醒，请人工确认以哪份为准后再判定。")
    if "submission_deadline" in ambiguous_amendment_items:
        for row in coverage:
            if row["item"] == "submission_deadline":
                note = "答疑适用标段范围不明，未自动覆盖截止时间，需人工确认"
                row["note"] = (row["note"] + "；" if row["note"] else "") + note

    # --- Unhandled amendment changes: downgrade, never silently stale ---
    _UNHANDLED_ITEMS = {
        "duration": ["duration"],
        "bond": ["bond"],
        "validity": ["validity"],
        "personnel": ["project_manager", "chief_engineer"],
        "qualification": ["qualification"],
    }
    _UNHANDLED_RULES = {
        "duration": {"duration_over"},
        "bond": {"bond_mismatch"},
        "validity": {"validity_short"},
        "personnel": {"project_manager_not_detected", "chief_engineer_not_detected"},
        "qualification": set(),
    }
    for field, hit in unhandled_changes.items():
        note = (f"可能存在未处理变更，需人工确认（答疑文件 {hit['source']} "
                f"第 {hit['line']} 行涉及{field}变更，本工具未自动应用）")
        for row in coverage:
            if row["item"] in _UNHANDLED_ITEMS[field]:
                row["note"] = (row["note"] + "；" if row["note"] else "") + note
        for finding in findings:
            if finding["rule"] in _UNHANDLED_RULES[field] and finding["severity"] == "high":
                finding["severity"] = "warning"
                finding["detail"] += (
                    "但答疑/变更文件可能已修改此项依据（未自动应用），"
                    "已降级为提醒，请人工确认变更后数值再判定。")
        findings.append({
            "severity": "warning", "category": "compare",
            "rule": f"amendment_unhandled_{field}",
            "title": f"答疑可能变更{field}，未自动应用",
            "detail": f"答疑文件 {hit['source']} 第 {hit['line']} 行："
                      f"{hit['evidence']}。该字段变更本工具不自动应用，"
                      "对照依据可能已被修改，相关高危已降级为提醒。",
            "suggestion": "人工确认变更后的数值，必要时更新招标文件数值后重新对照。",
            "values": [], "tender": None, "bid": None, "occurrences": [],
        })

    for conflict in amendment_conflicts:
        findings.append({
            "severity": "warning", "category": "compare",
            "rule": "amendment_conflict",
            "title": f"多份答疑{conflict['label']}冲突，需人工确认",
            "detail": "多份答疑/变更文件给出不同的" + conflict["label"] + "："
                      + "；".join(conflict["values"])
                      + "。本工具不自动取一，对照仍按原招标数值执行。",
            "suggestion": "人工确认以哪份答疑为准，只保留该份重新运行对照。",
            "values": conflict["values"],
            "tender": None, "bid": None, "occurrences": [],
        })
        for row in coverage:
            if row["item"] == conflict["item"]:
                row["note"] = (row["note"] + "；" if row["note"] else "") + (
                    "多份答疑数值冲突，未自动取一，需人工确认")

    for override in overrides:
        findings.append({
            "severity": "notice", "category": "compare", "rule": "amendment_override",
            "title": f"答疑/变更覆盖：{override['label']}",
            "detail": f"{override['label']}以答疑/变更文件（{override['source']}）为准："
                      f"原招标 {override['original']} → 变更后 {override['amended']}，"
                      "对照已按变更后数值执行。",
            "suggestion": "确认投标文件已按变更后的数值响应，旧数值全文搜索替换。",
            "values": [f"原招标：{override['original']}", f"变更后：{override['amended']}"],
            "tender": None, "bid": None, "occurrences": [],
        })

    findings += extra_conflicts

    _REQUIRED_ITEMS = [
        "project_name", "project_code", "section", "max_price", "amount_cn",
        "duration", "validity", "bond", "project_manager", "chief_engineer",
        "placeholders",
    ]
    _by_item = {row["item"]: row for row in coverage}
    required_items = [
        {
            "item": item,
            "label": _by_item[item]["label"] if item in _by_item else item,
            "status": _by_item[item]["status"] if item in _by_item else "not_checked",
            "checked": item in _by_item
            and _by_item[item]["status"] in ("consistent", "inconsistent"),
        }
        for item in _REQUIRED_ITEMS
    ]
    amendment_incomplete = any(
        info["parse_status"]["status"] != "ok" for info in amendment_infos
    )
    mixed_pages = any(
        _parse_status(txt, meta).get("mixed_pages")
        or _parse_status(txt, meta).get("ambiguous_tables")
        or _parse_status(txt, meta)["status"] != "ok"
        for txt, meta in ((tender_text, tender_meta), (bid_text, bid_meta))
    ) or any(
        info["parse_status"].get("mixed_pages")
        or info["parse_status"].get("ambiguous_tables")
        for info in amendment_infos
    ) or any(
        info["parse_status"].get("mixed_pages")
        or info["parse_status"].get("ambiguous_tables")
        or info["parse_status"]["status"] != "ok"
        for info in bid_extra_infos
    )
    coverage_status = (
        "complete"
        if all(r["checked"] for r in required_items)
        and not unhandled_changes
        and not amendment_conflicts
        and not ambiguous_amendment_items
        and not extra_conflicts
        and not amendment_incomplete
        and not guard_reason
        and not mixed_pages
        else "partial"
    )

    findings = assign_rule_ids(findings)
    assign_rule_ids(tender["rejection_clauses"])
    order = {"high": 0, "warning": 1, "notice": 2}
    findings.sort(key=lambda f: order.get(f["severity"], 3))
    summary = {
        "high": sum(1 for f in findings if f["severity"] == "high"),
        "warning": sum(1 for f in findings if f["severity"] == "warning"),
        "notice": sum(1 for f in findings if f["severity"] == "notice"),
        "consistent": sum(1 for r in coverage if r["status"] == "consistent"),
        "inconsistent": sum(1 for r in coverage if r["status"] == "inconsistent"),
        "not_extracted": sum(1 for r in coverage if r["status"] == "not_extracted"),
        "not_checked": sum(1 for r in coverage if r["status"] == "not_checked"),
        "rejection_clauses": len(tender["rejection_clauses"]),
        "coverage_status": coverage_status,
    }
    return {
        "tool": "tenderguard-cn",
        "version": __version__,
        "schema_version": "1.0",
        "mode": "compare",
        "warnings": warnings,
        "tender": {
            "source": display(tender_source),
            "role": tender_role,
            "parse_status": _parse_status(tender_text, tender_meta),
            "requirements": {k: v for k, v in tender.items() if k != "rejection_clauses"},
            "rejection_clauses": tender["rejection_clauses"],
        },
        "bid": {
            "source": display(bid_source),
            "role": bid_role,
            "parse_status": _parse_status(bid_text, bid_meta),
            "responses": bid,
        },
        "bid_extras": bid_extra_infos,
        "excluded_bid_extras": excluded_bid_extras,
        "amendments": amendment_infos,
        "excluded_amendments": excluded_amendments,
        "overrides": overrides,
        "amendment_conflicts": amendment_conflicts,
        "unhandled_amendment_changes": unhandled_changes,
        "section_guard": section_guard,
        "coverage_status": coverage_status,
        "required_items": required_items,
        "strict": strict,
        "coverage": coverage,
        "findings": findings,
        "summary": summary,
    }


def compare_files(
    tender_path: str | Path,
    bid_path: str | Path,
    amendments: list[str | Path] | None = None,
    section: str | None = None,
    strict: bool = False,
    bid_extras: list[str | Path] | None = None,
) -> dict:
    """Read tender/bid (and optional amendment) files locally and compare.

    ``bid_extras`` are additional bid-package files （商务标/技术标/报价表）;
    their fields fill gaps in the main bid file and keep their source
    file name.  An unreadable extra marks the check incomplete
    (exit ``2``) instead of being silently ignored.
    """
    tender_p, bid_p = Path(tender_path), Path(bid_path)
    tender_text, tender_meta = read_document_with_meta(tender_p)
    bid_text, bid_meta = read_document_with_meta(bid_p)
    amendment_texts = []
    for path in amendments or []:
        p = Path(path)
        try:
            text, meta = read_document_with_meta(p)
        except TenderGuardError:
            # An unreadable/empty amendment marks the check incomplete
            # (parse_status partial, exit 2) instead of aborting the
            # whole comparison or silently ignoring the amendment.
            text, meta = "", {"format": p.suffix.lstrip("."), "pages": None}
        amendment_texts.append((p.name, text, meta))
    extra_texts = []
    for path in bid_extras or []:
        p = Path(path)
        try:
            text, meta = read_document_with_meta(p)
        except TenderGuardError:
            text, meta = "", {"format": p.suffix.lstrip("."), "pages": None}
        extra_texts.append((p.name, text, meta))
    return compare_texts(
        tender_text,
        bid_text,
        tender_source=tender_p.name,
        bid_source=bid_p.name,
        amendments=amendment_texts,
        tender_meta=tender_meta,
        bid_meta=bid_meta,
        section=section,
        strict=strict,
        bid_extras=extra_texts,
    )


_SEVERITY_CN = {"high": "高危", "warning": "提醒", "notice": "关注"}


def _cell(value: str | None) -> str:
    if value is None:
        return "未抽到"
    return md_text(value, 60).replace("|", "｜")


def render_compare_markdown(result: dict) -> str:
    """Markdown compare report: coverage table first, then findings."""
    summary = result["summary"]
    lines = [
        f"# TenderGuard-CN 招投标对照报告：{result['tender']['source']}"
        f" vs {result['bid']['source']}",
        "",
        f"- 招标文件：{result['tender']['source']}"
        f"（识别角色：{ROLE_LABELS.get(result['tender']['role']['role'], '未知')}）",
        f"- 投标文件：{result['bid']['source']}"
        f"（识别角色：{ROLE_LABELS.get(result['bid']['role']['role'], '未知')}）",
    ]
    for info in result.get("bid_extras", []):
        lines.append(f"- 附加投标文件：{info['source']}")
    for info in result["amendments"]:
        lines.append(f"- 答疑/变更文件：{info['source']}")
    for warning in result["warnings"]:
        lines.append(f"- ⚠️ {md_text(warning, 10000)}")
    for side, label in (("tender", "招标文件"), ("bid", "投标文件")):
        parse = result[side]["parse_status"]
        if parse["status"] != "ok":
            lines.append(f"- ⚠️ {label}解析完整性：{parse['message']}")
    lines += [
        f"- 高危发现：{summary['high']}；提醒：{summary['warning']}；"
        f"招标文件废标/否决条款：{summary['rejection_clauses']} 条",
        f"- 对照覆盖：一致 {summary['consistent']} 项、不一致 {summary['inconsistent']} 项、"
        f"未抽到 {summary['not_extracted']} 项、未检查 {summary['not_checked']} 项"
        "（未抽到/未检查不计为通过）",
        "- 覆盖状态 coverage_status："
        + ("complete（必要项已全部对照）"
           if result.get("coverage_status") == "complete"
           else "partial（部分检查：存在未抽到/未检查的必要项、"
                "未处理答疑变更或多标段护栏跳过，不能视为完整通过）"),
        "",
        "## 对照覆盖表",
        "",
        "| 对照项 | 招标要求 | 投标响应 | 状态 | 证据（招标/投标行号） | 说明 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in result["coverage"]:
        t_line = (row["tender_evidence"]["line"]
                  if row["tender_evidence"] and row["tender_evidence"]["line"] else "—")
        b_line = (row["bid_evidence"]["line"]
                  if row["bid_evidence"] and row["bid_evidence"]["line"] else "—")
        lines.append(
            f"| {row['label']} | {_cell(row['tender_value'])} "
            f"| {_cell(row['bid_value'])} | {row['status_label']} "
            f"| {t_line} / {b_line} | {_cell(row['note']) if row['note'] else ''} |"
        )

    lines += ["", "## 发现与整改建议", ""]
    if not result["findings"]:
        lines.append("未发现跨文档不一致（未抽到/未检查项见覆盖表，未检出≠不存在）。")
    for finding in result["findings"]:
        lines.append(
            f"### [{_SEVERITY_CN.get(finding['severity'], finding['severity'])}] "
            f"{finding.get('rule_id', '')} {finding['title']}"
        )
        lines.append(f"  {md_text(finding['detail'], 10000)}")
        if finding.get("tender"):
            ev = finding["tender"]
            lines.append(f"  - 招标侧第 {ev['line']} 行：{md_text(ev['evidence'], 180)}")
        if finding.get("bid"):
            ev = finding["bid"]
            src = f"（{ev['source_file']}）" if ev.get("source_file") else ""
            lines.append(f"  - 投标侧{src}第 {ev['line']} 行：{md_text(ev['evidence'], 180)}")
        bid_line = finding["bid"]["line"] if finding.get("bid") else None
        for occ in finding.get("occurrences", []):
            if occ["line"] == bid_line:
                continue
            src = f"（{occ['source_file']}）" if occ.get("source_file") else ""
            lines.append(f"  - 投标侧{src}第 {occ['line']} 行：{md_text(occ['evidence'], 180)}")
        lines.append(f"  - 整改建议：{md_text(finding['suggestion'], 10000)}")
        lines.append("")

    rejection = result["tender"]["rejection_clauses"]
    lines += ["## 招标文件废标/否决/无效投标条款", ""]
    if rejection:
        lines.append("以下条款决定投标是否被否决，递交前逐条核对（仅提示，不计入高危）：")
        lines.append("")
        for clause in rejection:
            lines.append(
                f"- 第 {clause['line']} 行【{clause['keyword']}】"
                f"{md_text(clause['evidence'], 180)}"
            )
    else:
        lines.append("未检出废标/否决/无效投标条款（未检出≠不存在，请人工核查原文）。")

    lines += [
        "",
        "---",
        "本报告由确定性规则离线生成，只报对照结果与双向证据行，不自动修改文件；"
        "未抽到与未检查项不计为通过，未检出不等于不存在，"
        "检查结果不能替代对文件原文的审阅，也不保证合规。",
        "",
    ]
    return "\n".join(lines)
