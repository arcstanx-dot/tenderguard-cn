"""Whole-document consistency checks.

The same labelled fact stated with two different values in one document
is reported as a conflict: project/bidder names, total price (Arabic
numerals and Chinese uppercase), bid rate, duration, deadline/opening
datetimes, and key personnel names. Leftover template placeholders are
reported separately.

False-positive guards: only labelled values are compared (the same
amount appearing in two different contexts is not a conflict);
cross-reference sentences such as "见投标人须知前附表" are not values;
budget caps and bid bonds are never treated as the bid total.
"""

from __future__ import annotations

import datetime
import re

from .amounts import CN_CHARS, cn_amount_to_yuan
from .text import (
    clean_text,
    is_reference_only,
    iter_person_names,
    occurrence,
    strip_annotation_suffix,
)

def _finding(title: str, values: list[str], occs: list[dict]) -> dict:
    return {
        "severity": "high",
        "category": "consistency",
        "title": title,
        "values": values,
        "occurrences": occs,
    }


def _group_conflicts(text: str, title: str, occs: list[dict], fmt=str) -> list[dict]:
    """One conflict when a label carries two or more distinct values."""
    distinct: dict[object, list[dict]] = {}
    for occ in occs:
        distinct.setdefault(occ["value"], []).append(occ)
    if len(distinct) < 2:
        return []
    seen: set[tuple[str, int]] = set()
    occ_list: list[dict] = []
    for group in distinct.values():
        for occ in group:
            key = (str(occ["value"]), occ["line"])
            if key not in seen:
                seen.add(key)
                occ_list.append(occ)
    return [_finding(title, [fmt(v) for v in distinct], occ_list)]


def _extract_names(text, title, labels, must_contain=()):
    occs = []
    pat = re.compile(
        r"(?:" + "|".join(labels) + r")[ \t]*[：:|]+[ \t]*([^\n，。；;|]{4,60})"
    )
    for m in pat.finditer(text):
        val = m.group(1).strip().strip("《》“”\"' ")
        val = re.split(r"[（(]以下简称", val)[0].strip()
        val = re.split(r"[（(](?:盖章|盖单位|签字)", val)[0].strip()
        # 某公司（企业名称）is the same bidder as 某公司: trailing
        # annotation-only brackets are not part of the name.
        val = strip_annotation_suffix(val)
        if len(val) < 4 or is_reference_only(val):
            continue
        if "：" in val or ":" in val or "盖章" in val or "签字" in val:
            continue
        if must_contain and not any(k in val for k in must_contain):
            continue
        if re.search(r"(应当|必须|不得|应于|须在|的投标人|的供应商)", val):
            continue
        occs.append(occurrence(text, m.start(), re.sub(r"\s+", "", val)))
    # Merge long/short forms of the same name (line-wrap truncation,
    # abbreviation vs full name): prefix match covering >= 75%.
    merged: list[list[dict]] = []
    for occ in occs:
        placed = False
        for group in merged:
            a, b = group[0]["value"], occ["value"]
            short, long = (a, b) if len(a) <= len(b) else (b, a)
            # A branch suffix （分公司） distinguishes the entity: never
            # merge it away as a long/short form of the same name.
            if (
                long.startswith(short)
                and len(short) >= 0.75 * len(long)
                and "分公司" not in long[len(short):]
            ):
                group.append(occ)
                placed = True
                break
        if not placed:
            merged.append([occ])
    if len(merged) < 2:
        return []
    seen: set[tuple[str, int]] = set()
    occ_list = []
    for group in merged:
        for occ in group:
            key = (occ["value"], occ["line"])
            if key not in seen:
                seen.add(key)
                occ_list.append(occ)
    return [_finding(title, [g[0]["value"] for g in merged], occ_list)]


_AMOUNT_RE = re.compile(
    r"[￥¥]?\s*(\d{1,3}(?:[,，]\d{3})+(?:[.．]\d+)?|\d+(?:[.．]\d+)?)"
    r"\s*(亿元|万元|亿|万|元)?"
)


def _amount_yuan(num: str, unit: str | None) -> float | None:
    value = float(num.replace(",", "").replace("，", "").replace("．", "."))
    if unit in ("万元", "万"):
        value *= 10_000
    elif unit in ("亿元", "亿"):
        value *= 100_000_000
    if not (0 <= value <= 9e14):
        return None
    return round(value, 2)


def _extract_labeled_amounts(text, labels, window=40):
    """First amount on the same line after a label. Returns [(yuan, pos)]."""
    out = []
    pat = re.compile(r"(?:" + "|".join(labels) + r")[ \t：:|（(]*")
    for m in pat.finditer(text):
        line_end = text.find("\n", m.end())
        seg = text[m.end() : min(m.end() + window, line_end if line_end != -1 else len(text))]
        if is_reference_only(re.split(r"[，。；;]", seg, maxsplit=1)[0]):
            continue
        if seg[:1] in ("；", "。", "，", ";", ","):
            continue
        am = _AMOUNT_RE.search(seg)
        if not am or am.start() > 15:
            continue
        if seg[: am.start()].rstrip().endswith(("-", "－", "−", "负")):
            continue
        if re.match(r"[,，]\d", seg[am.end() : am.end() + 2]):
            continue
        rest = seg[am.end() :]
        if re.match(r"_[0-9]|[eE][+-]?[0-9]|[.．][0-9]", rest):
            continue
        if not am.group(2) and re.match(r"[ \t]?\d{3}(?:[ \t]\d{3})+(?!\d)", rest):
            continue
        # "投标报价不得超过最高限价110万元": the amount is the cap, not the bid.
        if any(k in seg[: am.start()] for k in ("不得超过", "最高限价", "限价", "预算", "控制价")):
            continue
        tail = seg[am.end() : am.end() + 3]
        if tail.startswith(("%", "％")):
            continue
        if not am.group(2):
            if am.start() > 3:
                continue
            if re.match(r"\s*(天|个月|月|年|日|人|份)", tail):
                continue
        yuan = _amount_yuan(am.group(1), am.group(2))
        if yuan is not None:
            out.append((yuan, m.start()))
    return out


def _extract_rates(text):
    occs = []
    pat = re.compile(
        r"(?:投标费率|监理费率|报价费率|费率报价|投标报价费率)"
        r"[：:\s|（(为]*(\d+(?:\.\d+)?)\s*[%％]"
    )
    for m in pat.finditer(text):
        value = float(m.group(1))
        if 0 < value <= 10_000:
            occs.append(occurrence(text, m.start(), value))
    return _group_conflicts(text, "投标费率", occs, fmt=lambda v: f"{v}%")


def _extract_cn_amounts(text):
    """Uppercase amounts: 人民币…元整 / 大写：…元. Returns [(yuan, pos, raw)]."""
    out = []
    pat = re.compile(
        r"(?:人民币|大写[：:\s|]*人民币?)\s*"
        r"([" + CN_CHARS + r"]{2,30}元(?:[零壹贰叁肆伍陆柒捌玖]角)?"
        r"(?:[零壹贰叁肆伍陆柒捌玖]分)?[整正]?)"
    )
    for m in pat.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        prefix = text[line_start : m.start()]
        if any(k in prefix for k in ("保证金", "最高限价", "限价", "预算", "控制价", "履约",
                                     "注册资本", "实收资本", "净资产", "资产总额",
                                     "营业收入", "净利润", "利润总额")) and not any(
            k in prefix for k in ("总价", "总报价")
        ):
            continue
        yuan = cn_amount_to_yuan(m.group(1))
        if yuan is not None and yuan > 0:
            out.append((round(yuan, 2), m.start(), m.group(1)))
    return out


def _extract_duration(text, title, labels):
    """Duration conflicts only within the same unit (天 vs 月 is a conversion)."""
    by_unit: dict[str, list[dict]] = {}
    pat = re.compile(
        r"(?:" + "|".join(labels) + r")[：:\s|为]*"
        r"(\d+(?:\.\d+)?|[" + CN_CHARS + r"]{1,8})\s*(?:个)?(日历天|天|个月|月|年)"
    )
    for m in pat.finditer(text):
        unit = {"日历天": "天", "个月": "月"}.get(m.group(2), m.group(2))
        if m.group(1)[0].isdigit():
            value = float(m.group(1))
        else:
            value = cn_amount_to_yuan(m.group(1))
            if value is None or value <= 0:
                continue
        if unit == "年":
            unit, value = "月", value * 12
        if not (0 < value <= 1e7):
            continue
        by_unit.setdefault(unit, []).append(occurrence(text, m.start(), value))
    conflicts = []
    for unit, occs in by_unit.items():
        conflicts += _group_conflicts(
            text, f"{title}（{unit}）", occs, fmt=lambda v, u=unit: f"{v:g}{u}"
        )
    return conflicts


_DATE_RE = re.compile(
    r"(20\d\d)\s*[-/年]\s*(\d{1,2})\s*[-/月]\s*(\d{1,2})\s*日?"
    r"(?:\s*(?:上午|下午)?\s*(\d{1,2})\s*(?:时|点|:|：)\s*(\d{1,2})?\s*分?)?"
)


def _extract_datetimes(text, title, labels):
    occs = []
    pat = re.compile(r"(?:" + "|".join(labels) + r")[：: \t|为]*")
    for m in pat.finditer(text):
        line_end = text.find("\n", m.end())
        seg = text[m.end() : min(m.end() + 40, line_end if line_end != -1 else len(text))]
        if is_reference_only(re.split(r"[，。；;]", seg, maxsplit=1)[0]) or "同投标截止" in seg[:12] or "同递交截止" in seg[:12]:
            continue
        dm = _DATE_RE.search(seg)
        if not dm and not seg.strip(" ：:|为") and line_end != -1:
            nxt_end = text.find("\n", line_end + 1)
            nxt = text[line_end + 1 : nxt_end if nxt_end != -1 else len(text)]
            nxt = nxt.strip().lstrip("|").strip()
            dm = _DATE_RE.match(nxt)
            seg = nxt
        if not dm:
            continue
        try:
            datetime.date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
        except ValueError:
            continue
        date = f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}"
        time = None
        if dm.group(4) is not None:
            hour, minute = int(dm.group(4)), int(dm.group(5) or 0)
            ctx = seg[max(0, dm.start() - 4) : dm.end()]
            if ("下午" in ctx or "晚上" in ctx) and hour < 12:
                hour += 12
            elif "中午" in ctx and 1 <= hour <= 2:
                hour += 12
            elif ("上午" in ctx or "凌晨" in ctx) and hour == 12:
                hour = 0
            if hour > 23 or minute > 59:
                continue
            time = f"{hour:02d}:{minute:02d}"
        occs.append(occurrence(text, m.start(), (date, time)))
    dates = {o["value"][0] for o in occs}
    times = {o["value"][1] for o in occs if o["value"][1]}
    if len(dates) < 2 and len(times) < 2:
        return []
    shown = sorted({d + (" " + t if t else "") for d, t in (o["value"] for o in occs)})
    return [_finding(title, shown, occs)]


def _extract_person(text, title, labels):
    occs = [
        occurrence(text, pos, name)
        for pos, name in iter_person_names(text, labels)
    ]
    return _group_conflicts(text, title, occs)


_PLACEHOLDER_RE = re.compile(
    r"(XXX+|××+|【\s*】|【[^】]{0,20}(?:待填|填写|待定|姓名|盖章|签字|金额|名称|日期|地址|电话)[^】]{0,20}】"
    r"|_{4,}|TBD|（\s*填写\s*）|\(\s*填写\s*\)|待填写|待填|此处填写)"
)


def extract_placeholders(text: str, limit: int = 50) -> list[dict]:
    """Leftover template placeholders, each with its evidence line."""
    seen: set[tuple[str, int]] = set()
    out: list[dict] = []
    for m in _PLACEHOLDER_RE.finditer(text):
        occ = occurrence(text, m.start(), m.group(1))
        key = (m.group(1), occ["line"])
        if key in seen:
            continue
        seen.add(key)
        out.append(occ)
        if len(out) >= limit:
            break
    return out


# Sections that quote a form to be filled in later: placeholders there
# are expected in a tender/template document, not a leftover defect.
_TEMPLATE_SECTION_RE = re.compile(
    r"(投标文件格式|响应文件格式|投标函格式|合同条款|合同格式|附件格式)"
)
_SECTION_END_RE = re.compile(r"^(#{1,6}\s|第[一二三四五六七八九十百\d]+章|附件[一二三四五六七八九十\d])")


def template_section_lines(text: str) -> set[int]:
    """1-based line numbers inside template/quoted-form sections."""
    inside: set[int] = set()
    active = False
    for idx, line in enumerate(text.split("\n"), start=1):
        stripped = line.strip().lstrip("#").strip()
        if _TEMPLATE_SECTION_RE.search(stripped) and len(stripped) <= 40:
            active = True
        elif active and _SECTION_END_RE.match(stripped) and not _TEMPLATE_SECTION_RE.search(stripped):
            active = False
        if active:
            inside.add(idx)
    return inside


def check_consistency(text: str, role: str = "unknown") -> list[dict]:
    """All consistency conflicts plus placeholder findings, if any.

    ``role`` tunes placeholder severity: inside template/quoted-form
    sections placeholders are a notice, and in a template document they
    are expected rather than high-severity leftovers.
    """
    text = clean_text(text)
    findings: list[dict] = []
    findings += _extract_names(
        text, "项目名称", ["采购项目名称", "项目名称"], must_contain=("项目", "工程")
    )
    findings += _extract_names(
        text,
        "投标人名称",
        ["投标人名称", "投标单位名称", "投标人（盖章）", "投标人"],
        must_contain=("公司", "集团", "研究院", "设计院", "事务所", "中心"),
    )
    findings += _extract_rates(text)
    findings += _extract_duration(text, "工期", ["工期", "施工工期"])
    findings += _extract_duration(text, "服务期", ["监理服务期", "服务期限", "服务期"])
    # Deadline and opening are different events: opening an hour (or a
    # day) after the deadline is normal, not a conflict.  Only the
    # same semantic field stated with two values conflicts.
    findings += _extract_datetimes(
        text,
        "投标截止时间",
        ["投标截止时间", "递交截止时间", "提交响应文件截止时间"],
    )
    findings += _extract_datetimes(text, "开标时间", ["开标时间"])
    findings += _extract_person(text, "项目经理", ["项目经理"])
    findings += _extract_person(text, "总监理工程师", ["总监理工程师", "项目总监", "总监"])
    findings += _extract_person(text, "专业监理工程师", ["专业监理工程师", "专监"])

    totals = _extract_labeled_amounts(
        text,
        ["投标总价", "投标总报价", "总报价", "报价总价", "投标报价总价", "监理服务费总价", "投标报价"],
    )
    findings += _group_conflicts(
        text,
        "投标总价",
        [occurrence(text, pos, value) for value, pos in totals],
        fmt=lambda v: f"{v:,.2f}元",
    )

    cn = _extract_cn_amounts(text)
    findings += _group_conflicts(
        text,
        "大写金额",
        [occurrence(text, pos, value) for value, pos, _ in cn],
        fmt=lambda v: f"{v:,.2f}元",
    )
    total_vals = {v for v, _ in totals}
    cn_vals = {v for v, _, _ in cn}
    if total_vals and cn_vals and not (total_vals & cn_vals):
        findings.append(
            _finding(
                "大小写金额不一致（核对实际报价及招标文件修正规则后修正）",
                [f"小写 {v:,.2f}元" for v in sorted(total_vals)]
                + [f"大写 {v:,.2f}元" for v in sorted(cn_vals)],
                [occurrence(text, pos, value) for value, pos in totals]
                + [occurrence(text, pos, value) for value, pos, _ in cn],
            )
        )

    placeholders = extract_placeholders(text)
    if placeholders:
        quoted_lines = template_section_lines(text)
        quoted = [o for o in placeholders if o["line"] in quoted_lines]
        real = [o for o in placeholders if o["line"] not in quoted_lines]
        if real:
            if role == "template":
                findings.append(
                    {
                        "severity": "notice",
                        "category": "placeholder",
                        "title": (
                            f"占位符 {len(real)} 处（模板文件中的占位符属预期，"
                            "填写成稿后须逐处替换）"
                        ),
                        "values": sorted({o["value"] for o in real}),
                        "occurrences": real,
                    }
                )
            else:
                findings.append(
                    {
                        "severity": "high",
                        "category": "placeholder",
                        "title": f"占位符残留 {len(real)} 处（递交前填掉或删掉）",
                        "values": sorted({o["value"] for o in real}),
                        "occurrences": real,
                    }
                )
        if quoted:
            findings.append(
                {
                    "severity": "notice",
                    "category": "placeholder",
                    "title": (
                        f"模板/引用区域占位符 {len(quoted)} 处"
                        "（投标文件格式/合同条款等区域，不计高危）"
                    ),
                    "values": sorted({o["value"] for o in quoted}),
                    "occurrences": quoted,
                }
            )
    return findings
