"""Document-role detection: tender / bid / amendment / report / template.

Rule applicability depends on what the document *is*: formal-requirement
checks (signature, seal, sealing, deviation table) only make sense for a
bid document, and placeholders inside a template are expected, not a
defect. Detection is deterministic multi-feature scoring — title-zone
features weigh more than body mentions — and low-confidence documents
fall back to ``unknown`` instead of guessing. Users can always override
with ``--role``.
"""

from __future__ import annotations

import re

from .text import clean_text

ROLE_LABELS = {
    "tender": "招标文件",
    "bid": "投标文件",
    "amendment": "答疑/变更文件",
    "report": "分析报告",
    "template": "模板",
    "unknown": "未知",
}

# (pattern, weight) — matched in the title zone (first lines) at full
# weight, in the body at reduced weight with a per-feature cap.
_FEATURES: dict[str, list[tuple[str, int]]] = {
    "tender": [
        (r"(招标|采购|磋商|谈判|询价)文件", 6),
        (r"招标公告|采购公告|磋商公告", 5),
        (r"投标人须知|供应商须知", 5),
        (r"评标办法|评审办法|评分标准", 3),
        (r"(投标人|供应商)资格要求", 3),
        (r"最高(投标)?限价|招标控制价", 2),
        (r"招标人[：:]", 2),
        (r"投标文件格式|响应文件格式", 3),
    ],
    "bid": [
        (r"(投标|响应)文件(?!格式)", 6),
        (r"投标函|响应函", 4),
        (r"开标一览表|投标报价表|报价一览表", 4),
        (r"投标人[（(]盖章[）)]", 4),
        (r"法定代表人或其委托代理人", 3),
        (r"我方(承诺|保证|已认真阅读)", 3),
        (r"技术偏离表|商务偏离表", 2),
    ],
    "amendment": [
        (r"答疑(文件|纪要|回复)", 7),
        (r"澄清(文件|公告|通知)", 6),
        (r"更正公告|变更公告|补充公告|补遗", 7),
        (r"现(更正|变更|澄清)如下", 4),
    ],
    "report": [
        (r"(招标|投标|标书)?(分析|审查|检查|评审|评估)报告", 7),
        (r"风险(提示|分析|清单)", 3),
        (r"结论与建议|审查结论|检查结论", 3),
        (r"废标(风险|红线)(清单|汇总)", 3),
    ],
    "template": [
        (r"(投标|响应|招标)?文件(模板|范本|格式范例)", 7),
        (r"模板|范本", 4),
        (r"填写说明|填表说明", 2),
    ],
}

_TITLE_LINES = 25
_TITLE_CHARS = 2000
_MIN_SCORE = 6
_MIN_LEAD = 3


def detect_role(text: str) -> dict:
    """Score every role; adopt the winner only with a clear margin.

    Returns ``{role, label, source, confidence, scores, evidence}`` where
    evidence lists the features that fired for the winning role.
    """
    text = clean_text(text)
    title_zone = "\n".join(text.split("\n")[:_TITLE_LINES])[:_TITLE_CHARS]
    scores: dict[str, int] = {}
    evidence: dict[str, list[str]] = {}
    for role, features in _FEATURES.items():
        total = 0
        fired: list[str] = []
        for pattern, weight in features:
            title_hits = len(re.findall(pattern, title_zone))
            body_hits = len(re.findall(pattern, text)) - title_hits
            gained = 0
            if title_hits:
                gained += weight
            if body_hits > 0:
                gained += min(weight, 1 + body_hits // 5)
            if gained:
                total += gained
                fired.append(pattern)
        scores[role] = total
        evidence[role] = fired

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_role, best_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0
    if best_score >= _MIN_SCORE and best_score - second_score >= _MIN_LEAD:
        role, confidence = best_role, "high"
    else:
        role, confidence = "unknown", "low"
    return {
        "role": role,
        "label": ROLE_LABELS[role],
        "source": "auto",
        "confidence": confidence,
        "scores": scores,
        "evidence": evidence.get(role, []),
    }


def resolve_role(text: str, requested: str = "auto") -> dict:
    """Auto-detect, or honour a manual ``--role`` override."""
    if requested and requested != "auto":
        if requested not in ROLE_LABELS or requested == "unknown":
            raise ValueError(f"未知角色：{requested}")
        return {
            "role": requested,
            "label": ROLE_LABELS[requested],
            "source": "manual",
            "confidence": "manual",
            "scores": {},
            "evidence": [],
        }
    return detect_role(text)
