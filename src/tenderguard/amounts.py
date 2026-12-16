"""Chinese uppercase (financial) amount parsing.

Bid documents state the total price twice: in Arabic numerals and in
Chinese financial uppercase characters (壹佰万…元整). When the two
disagree, Chinese procurement rules generally treat the uppercase
amount as authoritative, so a mismatch must be caught before submission.
"""

from __future__ import annotations

import re

from .text import clean_text

CN_DIGITS = {
    "零": 0, "〇": 0, "壹": 1, "贰": 2, "叁": 3, "肆": 4, "伍": 5,
    "陆": 6, "柒": 7, "捌": 8, "玖": 9,
    "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9,
}
CN_SMALL = {"拾": 10, "十": 10, "佰": 100, "百": 100, "仟": 1000, "千": 1000}
CN_BIG = {"万": 10_000, "亿": 100_000_000}
CN_CHARS = "".join(CN_DIGITS) + "".join(CN_SMALL) + "".join(CN_BIG)


def cn_amount_to_yuan(s: object) -> float | None:
    """Convert a Chinese uppercase amount to yuan, or ``None`` if invalid.

    Examples: "壹佰零陆万肆仟陆佰元整" -> 1064600.0;
    "壹万贰仟元伍角叁分" -> 12000.53; malformed input -> None.
    """
    if not isinstance(s, str):
        return None
    s = re.sub(r"\s+", "", clean_text(s)).replace("人民币", "").rstrip("整正")
    frac = 0.0
    m = re.search(
        r"元(?:([零壹贰叁肆伍陆柒捌玖一二三四五六七八九])角)?"
        r"(?:([零壹贰叁肆伍陆柒捌玖一二三四五六七八九])分)?$",
        s,
    )
    if m:
        if m.group(1):
            frac += CN_DIGITS[m.group(1)] / 10
        if m.group(2):
            frac += CN_DIGITS[m.group(2)] / 100
        s = s[: m.start()]
    elif s.endswith("元"):
        s = s[:-1]
    if not s or any(c not in CN_CHARS for c in s):
        return None
    # Sequence validation: malformed uppercase amounts (万万, 壹壹万, 拾佰)
    # would otherwise produce garbage values and false conflicts.
    total = section = 0
    number: int | None = None
    prev_digit: int | None = None
    last_small: int | None = None
    last_big: int | None = None
    for c in s:
        if c in CN_DIGITS:
            if prev_digit not in (None, 0):
                return None
            number = CN_DIGITS[c]
            prev_digit = number
        elif c in CN_SMALL:
            if last_small is not None and CN_SMALL[c] >= last_small:
                return None
            last_small = CN_SMALL[c]
            section += (number if number is not None else 1) * CN_SMALL[c]
            number = None
            prev_digit = None
        else:  # 万 / 亿
            if last_big is not None and CN_BIG[c] >= last_big:
                return None
            if not section and not number:
                return None
            last_big = CN_BIG[c]
            last_small = None
            section += number or 0
            total += section * CN_BIG[c]
            section, number = 0, None
            prev_digit = None
    return total + section + (number or 0) + frac
