"""Stable rule identifiers.

Every finding carries two identifiers:

- ``rule``: the machine name used since the first release
(``total_over_cap``, ``project_name_mismatch``,...), kept for
backward compatibility.
- ``rule_id``: a stable public code (``TG-A002``...) that users can
cite in issues and that will not be renumbered. New rules get new
codes; a retired code is never reused for a different meaning.

Categories: C consistency/identity, A amounts, R requirements,
P placeholders, F formal requirements, G guards/amendments,
J rejection clauses.
"""

from __future__ import annotations

# machine rule -> (rule_id, name, trigger, severity)
RULES: dict[str, tuple[str, str, str, str]] = {
# --- identity / consistency (TG-C) ---
"project_name_conflict": ("TG-C001", "项目名称冲突",
"同一文件内项目名称标签出现两个以上不同值", "high"),
"project_name_mismatch": ("TG-C001", "项目名称不一致",
"投标文件项目名称与招标文件不一致（归一化后仍不同）", "high"),
"project_code_mismatch": ("TG-C002", "项目编号不一致",
"投标文件项目编号与招标文件不一致", "high"),
"personnel_conflict": ("TG-C003", "关键人员冲突",
"同一文件内项目经理/总监理工程师/专业监理工程师标签出现两个以上不同姓名", "high"),
"project_manager_not_detected": ("TG-C003", "项目经理未检出",
"招标要求项目经理资格，投标文件文本层未检出姓名（未检出≠缺失）", "warning"),
"chief_engineer_not_detected": ("TG-C003", "总监理工程师未检出",
"招标要求总监理工程师资格，投标文件文本层未检出姓名（未检出≠缺失）", "warning"),
"bidder_name_conflict": ("TG-C004", "投标人名称冲突",
"同一文件内投标人名称标签出现两个以上不同值", "high"),
"datetime_conflict": ("TG-C005", "开标/截止时间冲突",
"同一文件内同一时间字段（投标截止或开标）出现两个以上不同日期或时刻；截止与开标本身不同不算冲突", "high"),
"section_mismatch": ("TG-C006", "标段不一致",
"投标文件标段与招标文件标段不同", "high"),
"bid_extra_conflict": ("TG-C007", "多文件投标字段冲突",
"主投标文件与附加投标文件（--bid-extra）同一字段取值不同", "warning"),
# --- amounts (TG-A) ---
"amount_cn_mismatch": ("TG-A001", "大小写金额不一致",
"投标总价小写（阿拉伯数字）与大写金额不一致", "high"),
"total_over_cap": ("TG-A002", "投标总价超过最高限价",
"投标总价高于招标最高限价/招标控制价", "high"),
"total_price_conflict": ("TG-A003", "投标总价冲突",
"同一文件内投标总价标签出现两个以上不同金额", "high"),
"uppercase_amount_conflict": ("TG-A004", "大写金额冲突",
"同一文件内大写金额出现两个以上不同金额", "high"),
"rate_conflict": ("TG-A005", "投标费率冲突",
"同一文件内费率标签出现两个以上不同百分比", "high"),
"bond_mismatch": ("TG-A006", "保证金金额不一致",
"投标文件保证金表述与招标要求金额不同（保函等形式需人工确认）", "warning"),
"total_over_budget": ("TG-A007", "投标总价超过采购预算",
"仅检出采购预算（无限价）且投标总价超预算；预算不等于限价，需人工确认", "high"),
# --- requirements (TG-R) ---
"duration_over": ("TG-R001", "工期超过招标要求",
"投标工期/服务期响应长于招标要求", "high"),
"duration_conflict": ("TG-R001", "工期冲突",
"同一文件内工期标签同单位出现两个以上不同值", "high"),
"validity_short": ("TG-R002", "投标有效期短于招标要求",
"投标有效期响应短于招标要求", "high"),
"service_period_conflict": ("TG-R003", "服务期冲突",
"同一文件内服务期标签同单位出现两个以上不同值", "high"),
# --- placeholders / formal / rejection ---
"placeholder": ("TG-P001", "占位符残留",
"模板占位符未填写（XXX//____/TBD 等）", "high"),
"bid_placeholders": ("TG-P001", "投标文件占位符残留",
"投标文件仍有未填写的模板占位符", "high"),
"formal_requirement": ("TG-F001", "形式要件未检出",
"投标文件文本层未检出签字/盖章/密封/偏离表等核心要件（未检出≠缺失）", "warning"),
"rejection_clause": ("TG-J001", "废标/否决条款提示",
"检出废标/否决投标/投标无效等后果条款，递交前逐条核对", "notice"),
# --- guards / amendments (TG-G) ---
"multi_section_guard": ("TG-G001", "多标段护栏",
"标段冲突或多标段无法隔离，依赖标段的规则跳过未检查", "warning"),
"amendment_unhandled": ("TG-G002", "答疑变更未自动应用",
"答疑变更涉及工期/保证金/有效期/人员/资质，未自动应用，需人工确认", "warning"),
"amendment_conflict": ("TG-G003", "多份答疑数值冲突",
"多份答疑对限价/截止时间给出不同数值，不自动取一", "warning"),
"amendment_override": ("TG-G004", "答疑/变更覆盖",
"答疑新限价/截止时间覆盖原招标数值，对照按变更后数值执行", "notice"),
"amendment_excluded_section": ("TG-G005", "异标段答疑未应用",
"答疑标段与对照标段不一致，其限价/截止时间未覆盖本标段", "notice"),
"bid_extra_excluded_section": ("TG-G006", "异标段附加投标文件未合并",
"附加投标文件标段不一致，字段未合并（不跨标段拼接）", "notice"),
}

# check-mode consistency findings are created by title; map title
# prefixes to machine rules so they gain the same stable codes.
_TITLE_RULES: list[tuple[str, str]] = [
("项目名称", "project_name_conflict"),
("投标人名称", "bidder_name_conflict"),
("投标总价", "total_price_conflict"),
("大写金额", "uppercase_amount_conflict"),
("大小写金额不一致", "amount_cn_mismatch"),
("投标费率", "rate_conflict"),
("工期", "duration_conflict"),
("服务期", "service_period_conflict"),
("开标/截止时间", "datetime_conflict"),
("投标截止时间", "datetime_conflict"),
("开标时间", "datetime_conflict"),
("项目经理", "personnel_conflict"),
("总监理工程师", "personnel_conflict"),
("专业监理工程师", "personnel_conflict"),
]


def machine_rule(finding: dict) -> str:
    """Machine rule name for a finding, deriving it when absent."""
    rule = finding.get("rule")
    if rule:
        if rule.startswith("amendment_unhandled_"):
            return "amendment_unhandled"
        return rule
    category = finding.get("category", "")
    if category in ("placeholder", "formal_requirement", "rejection_clause"):
        return category
    title = finding.get("title", "")
    for prefix, name in _TITLE_RULES:
        if title.startswith(prefix):
            return name
    return category or "unknown"


def assign_rule_id(finding: dict) -> dict:
    """Attach ``rule`` (machine name) and stable ``rule_id`` in place."""
    rule = machine_rule(finding)
    finding.setdefault("rule", rule)
    entry = RULES.get(rule)
    finding["rule_id"] = entry[0] if entry else "TG-X000"
    return finding


def assign_rule_ids(findings: list[dict]) -> list[dict]:
    for finding in findings:
        assign_rule_id(finding)
    return findings
