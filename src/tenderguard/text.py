"""Text cleaning and evidence helpers.

Tender documents exported from PDF/Word frequently contain full-width
digits, zero-width characters, ANSI escapes and other invisible noise.
Every check in this package runs on cleaned text so that, for example,
a zero-width character inside a label cannot hide a deadline, and a
lone surrogate cannot crash report rendering.
"""

from __future__ import annotations

import re
import unicodedata

_ANSI_RE = re.compile(
    r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]"
)

_FULLWIDTH = {0xFF10 + i: 0x30 + i for i in range(10)}
_FULLWIDTH.update({0xFF0E: ".", 0x3000: " "})


def clean_text(text: object) -> str:
    """Return a safe, normalised copy of ``text`` (non-str becomes ``""``)."""
    if not isinstance(text, str):
        return ""
    t = _ANSI_RE.sub("", unicodedata.normalize("NFC", text))
    out: list[str] = []
    for ch in t:
        cat = unicodedata.category(ch)
        if cat in ("Cf", "Cs") or ch in ("\ufffe", "\uffff"):
            continue
        if ch in ("\u2028", "\u2029", "\x85"):
            out.append("\n")
        elif cat in ("Cc", "C1") and ch not in ("\n", "\t"):
            out.append(" ")
        elif cat == "Nd" and not ch.isascii():
            out.append(str(unicodedata.digit(ch)))
        else:
            out.append(ch)
    return "".join(out).translate(_FULLWIDTH)


_REFERENCE_TARGET = (
    r"(?:投标人须知|供应商须知|招标公告|采购公告|招标文件|采购文件|"
    r"前附表|附表|附件|须知|公告|下表|上表|本章|本节|"
    r"第[一二三四五六七八九十0-9]+[章节条款])"
)
_REFERENCE_ONLY_RE = re.compile(
    r"^(?:"
    # 见/详见/参见 … 前附表/附件/招标公告 …（可带为准/执行/规定等收尾）
    r"(?:详见|参见|参阅|查阅|见|以|按|按照|根据|依照|同|与)"
    r"[^，。；;]{0,24}?" + _REFERENCE_TARGET +
    r"(?:[一二三四五六七八九十0-9]+|第[一二三四五六七八九十0-9]+[章节条款])?"
    r"(?:的?(?:相关|有关)?(?:规定|要求|内容|说明))?"
    r"(?:为准|执行|办理|确定|载明|一致|相同)?"
    # 裸指引：投标人须知前附表（无“见”字也不是实质值）
    r"|[^，。；;]{0,16}?(?:投标人须知|供应商须知|前附表)"
    # 按…执行 / 以…为准（纯指引，无实质值）
    r"|(?:按|按照|根据|依照)[^，。；;]{0,24}?(?:执行|办理)"
    r"|以[^，。；;]{0,24}?为准"
    # 如下 / 见下表 / 同上 等纯指引短语
    r"|(?:如下|见下表|见上表|同上|同下|另见[^，。；;]{0,20})"
    r")$"
)


def is_reference_only(value: object) -> bool:
    """True for pure cross-reference values with no substantive content.

    Tender documents often state a labelled fact as a pointer, e.g.
    ``项目名称：见投标人须知前附表`` or ``最高限价：详见附件``. Such a
    value is not the fact itself: extraction must treat it as not
    extracted and keep looking for a substantive value elsewhere
    (typically the front-matter table row). A value that carries real
    content alongside a reference (``某市道路工程（详见附件）``) is
    substantive and returns False.
    """
    if not isinstance(value, str):
        return False
    t = re.sub(r"[\s　]+", "", clean_text(value)).strip("：:|，。；;、（）()《》“”\"'")
    if not t:
        return False
    return bool(_REFERENCE_ONLY_RE.match(t))


# Trailing bracketed annotations that merely label what the value is or
# how it is signed, e.g. ``某公司（企业名称）``, ``某公司（盖章）``,
# ``张三（姓名）``. They carry no distinguishing meaning, so name
# comparison strips them; anything else in brackets (a branch name, a
# place, a qualifier) is substantive and must be kept.
_ANNOTATION_WORDS = (
    "企业名称", "投标人名称", "投标单位名称", "供应商名称", "单位名称",
    "公司名称", "法人名称", "投标人", "供应商",
    "盖单位章", "盖单位公章", "盖公章", "单位公章", "公章", "盖章",
    "签字", "签名", "签章", "姓名",
)
_ANNOTATION_SUFFIX_RE = re.compile(
    r"[（(\[【]\s*(?:"
    + "|".join(_ANNOTATION_WORDS)
    + r")(?:\s*[、，,/／和及]\s*(?:"
    + "|".join(_ANNOTATION_WORDS)
    + r"))*\s*[）)\]】]\s*$"
)


def strip_annotation_suffix(value: object) -> str:
    """Strip trailing annotation-only brackets from a name value.

    ``示例监理有限公司（企业名称）`` and ``示例监理有限公司（盖章）`` both
    become ``示例监理有限公司``; ``示例监理有限公司（某市分公司）`` is
    unchanged because a branch qualifier distinguishes the entity.
    Repeated annotations (``（企业名称）（盖章）``) are stripped too.
    """
    if not isinstance(value, str):
        return ""
    t = clean_text(value).strip()
    while True:
        stripped = _ANNOTATION_SUFFIX_RE.sub("", t).strip()
        if stripped == t or not stripped:
            return t
        t = stripped


def display(value: object, limit: int = 200) -> str:
    """Single-line, sanitised rendering for reports and error messages."""
    return " ".join(clean_text(str(value)).split())[:limit]


def md_text(value: object, limit: int = 200) -> str:
    """Document-derived text safe to embed in a Markdown report.

    Markdown renderers that allow raw HTML would otherwise execute
    markup copied from a bid document (e.g. a project name containing
    an <img onerror> tag) when the report is viewed.
    """
    return (
        display(value, limit)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def line_number(text: str, pos: int) -> int:
    """1-based line number of character offset ``pos`` in ``text``."""
    return text.count("\n", 0, max(0, pos)) + 1


def evidence_line(text: str, pos: int, width: int = 160) -> str:
    """The full source line containing ``pos``, whitespace-collapsed."""
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    line = text[start : end if end != -1 else len(text)].strip()
    line = re.sub(r"\s+", " ", line)
    return line[:width] + ("…" if len(line) > width else "")


def occurrence(text: str, pos: int, value: object = None) -> dict:
    """An evidence occurrence: line number plus the original line."""
    occ: dict = {"line": line_number(text, pos), "evidence": evidence_line(text, pos)}
    if value is not None:
        occ["value"] = value
    return occ


# Words that describe a post, a qualification or a document field. A
# candidate containing any of them is not a person's name: real bid
# documents produced "names" such as 工作年限 / 理工程师 / 牵头 from
# personnel tables and prose ("总监理工程师牵头…"), which then showed
# up as high-severity personnel conflicts.
_PERSON_STOPWORDS = (
    "工作年限", "年限", "职称", "专业", "资格", "证书", "牵头", "负责",
    "主持", "担任", "工程师", "监理", "经理", "经验", "学历", "年龄",
    "姓名", "注册", "要求", "不得", "应当", "必须", "具有", "见前",
    "详见", "主任", "总监", "项目", "工作", "人员", "单位", "部门",
    "岗位", "职务", "性别", "民族", "出生", "电话", "身份证", "毕业",
    "院校", "业绩", "社保", "合同", "投标", "招标", "施工", "技术",
    "安全", "质量", "现场", "代表", "法定", "授权", "委托", "代理",
    "联系", "地址", "编号", "日期", "签字", "签名", "盖章", "公章",
    "简历", "情况", "说明", "附件", "表格", "序号", "备注", "合计",
    "总计", "任职", "聘任", "委派", "指派", "配备", "设置", "成立",
)
# A name never ends with a job title.
_PERSON_TITLE_SUFFIXES = (
    "工程师", "经理", "主任", "总监", "部长", "科长", "处长", "局长",
    "院长", "校长", "队长", "组长", "主管", "代表", "专员", "顾问",
    "秘书", "助理",
)
_PERSON_NAME_RE = re.compile(r"^[一-鿿]{1,4}(?:·[一-鿿]{1,4})*$")


def is_plausible_person_name(name: object) -> bool:
    """True when ``name`` looks like a Chinese person's name.

    Plain names are 2-4 hanzi; ethnic-minority names may join longer
    parts with ``·`` (e.g. ``买买提·阿不都``). Anything containing a
    post/qualification/field word （工作年限/职称/牵头/工程师 …) or
    ending in a job title （经理/主任/总监 …) is rejected.
    """
    if not isinstance(name, str) or not _PERSON_NAME_RE.match(name):
        return False
    hanzi = len(name.replace("·", ""))
    if "·" in name:
        if not 2 <= hanzi <= 10:
            return False
    elif not 2 <= hanzi <= 4:
        return False
    if any(w in name for w in _PERSON_STOPWORDS):
        return False
    if name.endswith(_PERSON_TITLE_SUFFIXES):
        return False
    return True


def iter_person_names(text: str, labels: list[str]):
    """Yield ``(pos, name)`` for explicitly labelled key personnel.

    Only label forms are extracted — ``总监理工程师：张三``,
    ``总监理工程师（姓名）：张三``, table cells ``总监理工程师 | 张三``,
    or a whitespace-separated table row. Prose mentions such as
    ``总监理工程师牵头负责…`` carry no label separator and are not
    extracted, and every candidate must pass
    :func:`is_plausible_person_name`.
    """
    pat = re.compile(
        r"(?:" + "|".join(labels) + r")"
        r"(?:[（(](?:姓名|签字|签名|签章)[）)])?"
        r"(?:[ \t]*姓名)?[：:|\t ]+"
        r"(?:([一-鿿]{2,3})(?:同志|先生|女士)"
        r"|([一-鿿]{1,4}(?:·[一-鿿]{1,4})*))"
        r"(?=[\s，。；;|、（()）\]]|$)"
    )
    for m in pat.finditer(text):
        name = m.group(1) or m.group(2)
        if is_plausible_person_name(name):
            yield m.start(), name
