"""Key-fact extraction, key dates, rejection clauses, formal checklist.

Everything is deterministic pattern matching over the cleaned text.
When a fact cannot be found it is reported as missing; values are
never invented or guessed.
"""

from __future__ import annotations

import datetime
import re

from .text import clean_text, is_reference_only, occurrence

# ---------------------------------------------------------------- key info

_KEY_PATTERNS: list[tuple[str, str]] = [
    ("项目名称", r"(?:采购项目名称|项目名称|工程名称)[：:\s|]+([^\n]{2,60})"),
    ("采购人/招标人", r"(?:采购人名称|招标人名称|采购人|招标人)[：:\s|]+([^\n]{2,40})"),
    (
        "投标截止时间",
        r"(?:递交投标文件截止时间|提交投标文件截止时间|投标文件递交截止时间"
        r"|投标文件提交截止时间|响应文件递交截止时间|响应文件提交截止时间"
        r"|投标截止时间|递交截止时间)[：:\s|]+([^\n]{2,40})",
    ),
    ("开标时间", r"(?:开标时间|响应文件开启时间)[：:\s|]+([^\n]{2,40})"),
    ("预算/最高限价", r"(?:最高投标限价|招标控制价|预算金额|最高限价|项目预算|采购预算|控制价)[：:\s|]+([^\n]{2,40})"),
    ("投标保证金", r"(?:投标保证金|磋商保证金|谈判保证金)(?:金额)?[：:\s|]+([^\n]{2,40})"),
    ("工期/服务期", r"(?:工期|服务期限|服务期)[：:\s|]+([^\n]{2,30})"),
    ("资质要求", r"(?:投标人资格要求|资质要求|资格要求|投标人资格)[：:\s|]+([^\n]{2,80})"),
    ("评标办法", r"(?:评分标准|评标办法|评标方法)[：:\s|]+([^\n]{2,40})"),
]

_PLACEHOLDER_VALUE = re.compile(r"(详见|见)[^\n]{0,12}(前附表|招标文件|投标人须知|采购文件)")
_DATE_HINT = re.compile(r"20\d\d\s*年|\d{1,2}\s*月\s*\d{1,2}\s*日|\d{4}[-/]\d{1,2}[-/]\d{1,2}")


def _candidate_score(label: str, value: str) -> int:
    score = 0
    if _PLACEHOLDER_VALUE.search(value):
        score -= 5
    if "时间" in label and _DATE_HINT.search(value):
        score += 10
    if label in ("预算/最高限价", "投标保证金") and (
        re.search(r"\d[\d,.]*\s*(万|元|%)", value)
        or re.search(r"不收取|不要求|免收|无需缴纳", value)
    ):
        score += 10
    if not value.strip(" ：:|"):
        score -= 10
    return score


def extract_key_info(text: str) -> list[dict]:
    """Best candidate per key fact, each with line number and evidence."""
    text = clean_text(text)
    results: list[dict] = []
    for label, pattern in _KEY_PATTERNS:
        best: tuple[int, str, int] | None = None
        for m in re.finditer(pattern, text):
            value = " ".join(m.group(1).split()).strip(" |")
            if not value or is_reference_only(value):
                # 指引式表述（见投标人须知前附表/详见附件等）不是真值：
                # 视为未抽到，继续找其他位置的实质值（如前附表表格行）。
                continue
            # A value that is itself the next label means this row was empty.
            if re.match(
                r"(?:投标|响应|递交|提交|开标|最高|招标|预算|采购|项目|工程|评分|评标|资质|资格)[^\n]{0,12}[：:|]",
                value,
            ):
                continue
            score = _candidate_score(label, value)
            if best is None or score > best[0]:
                best = (score, value, m.start())
        if best is not None:
            occ = occurrence(text, best[2])
            results.append(
                {
                    "label": label,
                    "value": best[1],
                    "line": occ["line"],
                    "evidence": occ["evidence"],
                }
            )
    return results


# ---------------------------------------------------------------- key dates

_WEEKDAY = r"(?:\s*[（(]?(?:星期|周)[一二三四五六日天][）)]?)?"
_DATE_CN = re.compile(
    r"(?:(?P<y>20\d\d)\s*年\s*)?(?P<mo>\d{1,2})\s*月\s*(?P<d>\d{1,2})\s*日"
    + _WEEKDAY
    + r"(?:\s*(?P<ampm>上午|下午|中午|晚上|凌晨)?\s*(?P<h>\d{1,2})\s*"
    r"(?:(?:时|点)\s*(?:(?P<mi>\d{1,2})\s*分?|(?P<half>半))?|[:：]\s*(?P<mi2>\d{1,2}))"
    r"(?!\d))?"
)
_DATE_ISO = re.compile(
    r"(?P<y>20\d\d)[-/.](?P<mo>\d{1,2})[-/.](?P<d>\d{1,2})"
    + _WEEKDAY
    + r"(?:\s*(?P<ampm>上午|下午|中午|晚上|凌晨)?\s*(?P<h>\d{1,2}):(?P<mi>\d{1,2})(?!\d))?"
)

SLOT_LABELS = {
    "sale": "招标文件获取截止",
    "clarification": "澄清提问截止",
    "submission": "投标文件递交截止",
    "opening": "开标时间",
}


def _normalise(text: str) -> str:
    t = clean_text(text).replace("：", ":")
    t = re.sub(r"(\d)\s+([年月日时分])", r"\1\2", t)
    t = re.sub(r"(\d)\s*:\s*(\d)", r"\1:\2", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t


def _to_datetime(y, mo, d, h, mi, ampm):
    """(datetime, time_defaulted, time_invalid).

    Invalid clock times keep the date but are flagged invalid, never
    silently relabelled "not specified": the source did state a time,
    it is just impossible (25点) and needs human confirmation.
    """
    hour = int(h or 0)
    minute = int(mi or 0)
    time_defaulted = h is None
    time_invalid = False
    if ampm in ("下午", "晚上") and hour < 12:
        hour += 12
    elif ampm == "中午" and 1 <= hour <= 2:
        # 中午1点/2点 = 13:00/14:00; 中午11点/12点 stay 11:00/12:00.
        hour += 12
    elif ampm in ("上午", "凌晨") and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        hour, minute, time_defaulted, time_invalid = 0, 0, True, True
    try:
        dt = datetime.datetime(int(y), int(mo), int(d), hour, minute)
    except ValueError:
        return None
    # No clock time in the source: keep 00:00 internally and flag it.
    # A guessed 17:00 must never feed a deterministic comparison.
    return dt, time_defaulted, time_invalid


def _find_dates(span: str, context_year: str | None):
    """[(datetime, raw, offset, year_inferred, time_defaulted)] in order."""
    out = []
    for m in _DATE_CN.finditer(span):
        year = m.group("y") or context_year
        if not year:
            continue
        gd = m.groupdict()
        minute = 30 if gd.get("half") else (gd.get("mi") or gd.get("mi2"))
        parsed = _to_datetime(year, gd["mo"], gd["d"], gd.get("h"), minute, gd.get("ampm"))
        if parsed and 2020 <= parsed[0].year <= 2040:
            out.append((parsed[0], m.group(0), m.start(), m.group("y") is None, parsed[1], parsed[2]))
    for m in _DATE_ISO.finditer(span):
        gd = m.groupdict()
        parsed = _to_datetime(gd["y"], gd["mo"], gd["d"], gd.get("h"), gd.get("mi"), gd.get("ampm"))
        if parsed and 2020 <= parsed[0].year <= 2040:
            out.append((parsed[0], m.group(0), m.start(), False, parsed[1], parsed[2]))
    out.sort(key=lambda item: item[2])
    dedup, seen = [], set()
    for item in out:
        if item[2] not in seen:
            seen.add(item[2])
            dedup.append(item)
    return dedup


def _extract_slot(text, anchors, context_year, take_last=False, require_words=None):
    winner = None
    alternatives: list[str] = []
    for pattern, span_len in anchors:
        for m in re.finditer(pattern, text):
            span = text[m.end() : m.end() + span_len]
            cut = len(span)
            for sep in ("。", "\n", "；"):
                idx = span.find(sep)
                if 0 <= idx < cut:
                    cut = idx
            span = span[:cut]
            if require_words and not any(w in text[m.start() : m.end()] + span for w in require_words):
                continue
            dates = _find_dates(span, context_year)
            if not dates:
                continue
            dt, raw, offset, year_inferred, time_defaulted, time_invalid = dates[-1] if take_last else dates[0]
            if winner is None:
                occ = occurrence(text, m.start())
                winner = {
                    "datetime": dt.strftime("%Y-%m-%d %H:%M"),
                    "raw": raw,
                    "line": occ["line"],
                    "evidence": occ["evidence"],
                    "confidence": "high" if offset <= 20 else ("medium" if offset <= 60 else "low"),
                    "year_inferred": year_inferred,
                    "time_defaulted": time_defaulted,
                    "time_status": (
                        "invalid" if time_invalid
                        else "not_specified" if time_defaulted else "specified"
                    ),
                }
            elif dt.strftime("%Y-%m-%d %H:%M") != winner["datetime"]:
                alt = dt.strftime("%Y-%m-%d %H:%M")
                if alt not in alternatives:
                    alternatives.append(alt)
        if winner is not None:
            if alternatives:
                winner["alternatives"] = alternatives
            return winner
    return None


_REVERSE_DEADLINE = re.compile(
    r"20\d\d\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日"
    r"(?:\s*(?:上午|下午|中午|晚上|凌晨)?\s*\d{1,2}\s*"
    r"(?:(?:时|点)\s*(?:\d{1,2}\s*分?|半)|[:：]\s*\d{1,2}))?"
    r"\s*(?:（北京时间）|\(北京时间\))?\s*前\s*(?:递交|提交)(?:响应文件|投标文件|投标响应文件)"
)


def extract_dates(text: str) -> tuple[dict, list[str]]:
    """Four key dates (sale/clarification/submission/opening) + warnings.

    Dates are reported in Beijing time as written in the document.
    A date without a clock time is flagged ``time_status:
    not_specified`` (never silently defaulted to 17:00 for
    comparison); a missing year is inferred from the document's
    most common year and flagged with ``year_inferred``.
    """
    text = _normalise(text)
    years = re.findall(r"20\d\d(?=\s*年)", text)
    # Most common year; ties go to the latest year (a December notice
    # with a January deadline means next January).  Never max(set(...)):
    # set order varies with hash randomisation, which would make this
    # deterministic linter pick different years between runs.
    context_year = (
        max(set(years), key=lambda y: (years.count(y), y)) if years else None
    )
    dates: dict[str, dict] = {}
    warnings: list[str] = []

    sale = _extract_slot(
        text,
        [
            (r"获取时间[:：]*", 120),
            (r"招标文件获取[^0-9]{0,80}", 120),
            (r"发售截止时间[:：]*", 60),
            (r"招标文件发售[^0-9]{0,60}", 80),
        ],
        context_year,
        take_last=True,
        require_words=["到", "至", "止", "截止", "截至", "结束"],
    )
    if sale:
        dates["sale"] = sale
    else:
        warnings.append("招标文件获取截止：未找到带截止语义的获取时间，不编造")

    clarification = _extract_slot(
        text,
        [
            (r"提出问题的截止时间[^0-9]{0,80}", 80),
            (r"要求澄清招标文件的截止时间[^0-9]{0,40}", 60),
            (r"投标人要求澄清[^0-9]{0,40}", 60),
            (r"澄清[^。\n0-9]{0,60}", 60),
        ],
        context_year,
        require_words=["截止", "截至", "前"],
    )
    if clarification:
        dates["clarification"] = clarification
    else:
        warnings.append("澄清提问截止：未找到")

    submission = _extract_slot(
        text,
        [
            (r"投标文件递交截止时间[^0-9]{0,20}", 60),
            (r"投标文件提交截止时间[^0-9]{0,20}", 60),
            (r"响应文件(?:递交|提交)截止时间[^0-9]{0,20}", 60),
            (r"投标文件递交的截止时间[^0-9]{0,40}", 60),
            (r"提交投标文件截止时间[^0-9]{0,20}", 60),
            (r"投标截止时间[:：]*", 40),
            (r"(?<!保证金)(?<!保函)(?<!申请文件)递交截止时间[:：]*", 60),
        ],
        context_year,
    )
    if submission is None:
        m = _REVERSE_DEADLINE.search(text)
        if m:
            found = _find_dates(m.group(0), context_year)
            if found:
                dt, raw, _offset, year_inferred, time_defaulted, time_invalid = found[0]
                occ = occurrence(text, m.start())
                submission = {
                    "datetime": dt.strftime("%Y-%m-%d %H:%M"),
                    "raw": raw,
                    "line": occ["line"],
                    "evidence": occ["evidence"],
                    "confidence": "high",
                    "year_inferred": year_inferred,
                    "time_defaulted": time_defaulted,
                    "time_status": (
                        "invalid" if time_invalid
                        else "not_specified" if time_defaulted else "specified"
                    ),
                }
    if submission:
        dates["submission"] = submission
    else:
        warnings.append("投标文件递交截止：未找到")

    opening = _extract_slot(
        text,
        [
            (r"开标时间[:：]*", 60),
            (r"开标时间及地点[^0-9]{0,40}", 60),
            (r"响应文件开启[^0-9]{0,40}", 80),
        ],
        context_year,
    )
    if opening:
        dates["opening"] = opening
    elif submission and re.search(
        r"(?:开标时间|响应文件开启时间?)\s*(?:\|\||[:：])?\s*"
        r"(?:同|与)?\s*(?:投标文件递交|投标|递交|提交)截止时间(?:相同|一致)?",
        text,
    ):
        derived = dict(submission)
        derived["derived_from"] = "submission"
        dates["opening"] = derived
    else:
        warnings.append("开标时间：未找到")

    for slot, entry in dates.items():
        if entry.get("alternatives"):
            warnings.append(
                f"{SLOT_LABELS[slot]}：同一锚点还有其他日期 "
                f"{'、'.join(entry['alternatives'])}（已取 {entry['datetime']}），"
                "请核对是否变更公告改期"
            )
        if entry.get("time_defaulted"):
            warnings.append(f"{SLOT_LABELS[slot]}：原文无具体时刻（时刻未指定，不作默认推定）")
    return dates, warnings


# ---------------------------------------------------------- rejection clauses

_REJECTION_RE = re.compile(
    r"(按废标处理|作废标处理|废标|否决其投标|否决投标|投标无效|无效投标|"
    r"不予受理|取消其投标资格|取消投标资格|视为放弃投标|拒绝接收|"
    r"不得参与投标|投标文件将被拒绝)"
)


def scan_rejection_clauses(text: str, limit: int = 100) -> list[dict]:
    """Every line stating a rejection/invalid-bid consequence, with evidence.

    These are highlighted for human review (severity ``notice``); a tender
    document listing its own rejection rules is not itself a defect.
    """
    text = clean_text(text)
    out: list[dict] = []
    for m in _REJECTION_RE.finditer(text):
        occ = occurrence(text, m.start())
        if out and out[-1]["line"] == occ["line"]:
            continue
        out.append(
            {
                "severity": "notice",
                "category": "rejection_clause",
                "keyword": m.group(1),
                "line": occ["line"],
                "evidence": occ["evidence"],
            }
        )
        if len(out) >= limit:
            break
    return out


# ------------------------------------------------------------- formal checklist

_FORMAL_ITEMS: list[tuple[str, tuple[str, ...], bool]] = [
    ("签字", ("签字", "签名"), True),
    ("盖章", ("盖章", "加盖公章", "单位公章"), True),
    ("密封", ("密封",), True),
    ("偏离表", ("偏离表", "偏离情况"), True),
    ("授权委托书", ("授权委托书", "法人授权"), False),
    ("法定代表人身份证明", ("法定代表人身份证明", "法人身份证明"), False),
    ("营业执照", ("营业执照",), False),
    ("资质证书", ("资质证书", "资格证书"), False),
    ("投标保证金", ("投标保证金", "磋商保证金"), False),
    ("业绩证明", ("业绩证明", "类似业绩", "业绩材料"), False),
    ("社保证明", ("社保证明", "社会保险"), False),
    ("财务报表/审计报告", ("财务报表", "审计报告"), False),
]


def formal_checklist(text: str) -> tuple[list[dict], list[dict]]:
    """(checklist, warning findings for missing core formal items)."""
    text = clean_text(text)
    checklist: list[dict] = []
    findings: list[dict] = []
    for item, keywords, core in _FORMAL_ITEMS:
        occs = []
        for keyword in keywords:
            for m in re.finditer(re.escape(keyword), text):
                occs.append(occurrence(text, m.start()))
                if len(occs) >= 3:
                    break
            if len(occs) >= 3:
                break
        occs.sort(key=lambda o: o["line"])
        checklist.append({"item": item, "present": bool(occs), "occurrences": occs[:3]})
        if core and not occs:
            findings.append(
                {
                    "severity": "warning",
                    "category": "formal_requirement",
                    "title": f"形式要件未检出：{item}（未检出≠缺失，需人工核查）",
                    "detail": (
                        "文本层未出现该要件关键词；签章/密封等可能以图片或"
                        "实物形式存在，未检出不等于缺失，请人工核查原件。"
                    ),
                    "values": [item],
                    "occurrences": [],
                }
            )
    return checklist, findings
