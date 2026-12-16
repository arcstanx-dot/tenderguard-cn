# Rule catalogue / 规则清单

Every rule below is implemented in the current release. Severity levels:
`high` (blocks by default), `warning` (blocks with `--fail-on warning`),
`notice` (reported for human review, never blocks).

以下每条规则均为当前版本已实现。风险级：`high`（默认拦截）、`warning`
（`--fail-on warning` 时拦截）、`notice`（仅提示人工核对，永不拦截）。

## 1. Rejection-risk clauses / 废标风险条款

| | |
| --- | --- |
| Severity / 风险级 | `notice` |
| Trigger / 触发 | A line containing 按废标处理 / 作废标处理 / 废标 / 否决其投标 / 否决投标 / 投标无效 / 无效投标 / 不予受理 / 取消其投标资格 / 取消投标资格 / 视为放弃投标 / 拒绝接收 / 不得参与投标 / 投标文件将被拒绝 |
| Example / 示例 | `投标报价超过最高限价的，按废标处理。` |
| Boundary / 误报边界 | One finding per line, capped at 100. Listing a clause is not a defect — severity stays `notice` so a tender document never fails its own check. / 每行一条、上限 100 条；列出条款本身不是缺陷，故永不拦截。 |

## 2. Whole-document consistency / 全文一致性

All consistency conflicts are `high`. Only **labelled** values are compared;
the same label with two or more distinct values is a conflict. Pointer
sentences (“见投标人须知前附表”) are never treated as values.

一致性冲突均为 `high`。只比较**带标签**的值；同标签出现两个以上不同值
即报冲突；指向句（“见投标人须知前附表”）不算值。

| Rule / 规则 | Labels / 标签 | Boundary / 误报边界 |
| --- | --- | --- |
| Project name / 项目名称 | 采购项目名称、项目名称 | Value must contain 项目 or 工程 |
| Bidder name / 投标人名称 | 投标人名称、投标单位名称、投标人（盖章）、投标人 | Value must contain 公司/集团/研究院/设计院/事务所/中心 |
| Total bid price / 投标总价 | 投标总价、投标总报价、总报价、报价总价、投标报价总价、监理服务费总价、投标报价 | Budget caps and bid bonds are not totals; amounts normalised to yuan |
| Uppercase amount / 大写金额 | Chinese uppercase amounts （壹佰壹拾捌万元整 …) | Malformed uppercase sequences are rejected, not guessed |
| Uppercase vs Arabic / 大小写互校 | Total price vs uppercase amount | Reported only when both exist and share no common value |
| Bid rate / 投标费率 | Labelled percentage rates | Compared as numbers, formatting ignored |
| Duration / 工期 | 工期、施工工期 | Same unit only （天 vs 月 never compared) |
| Service period / 服务期 | 监理服务期、服务期限、服务期 | Same unit only |
| Submission / opening time / 开标与截止时间 | 投标截止时间、递交截止时间、提交响应文件截止时间、开标时间 | Compared as datetimes |
| Project manager / 项目经理 | 项目经理 | Person-name extraction after the label |
| Chief supervision engineer / 总监理工程师 | 总监理工程师、项目总监、总监 | As above |
| Specialist supervision engineer / 专业监理工程师 | 专业监理工程师、专监 | As above |

Example / 示例：

```markdown
### [高危] 工期（天）：180天 vs 150天
  - 第 13 行：工期：180天
  - 第 38 行：工期：150天
```

## 3. Placeholders / 占位符残留

| | |
| --- | --- |
| Severity / 风险级 | `high` (one grouped finding) |
| Trigger / 触发 | `XXX`+ / `××`+ / 【】 / 【…待填/填写/待定/姓名/盖章/签字/金额/名称/日期/地址/电话…】 / `____`+ / `TBD` / （填写） / 待填写 / 待填 / 此处填写 |
| Example / 示例 | `联系人电话：【待填】`, `日期：____年__月__日` |
| Boundary / 误报边界 | Capped at 50 occurrences; duplicates on the same line are merged. Placeholders inside template documents or quoted-form sections （投标文件格式 / 响应文件格式 / 合同条款） are `notice`, not `high`. A document that legitimately discusses placeholders (like this page) will match — check the evidence lines. / 模板文件及引用区域内占位符只报 `notice`。 |

## 4. Key facts and dates / 关键信息与日期

Extraction, not findings: values are reported with evidence, missing values
are reported as missing. Nothing is invented.

抽取类，不产生发现：有值带证据报告，无值明说缺失，绝不编造。

- Key facts / 关键信息：项目名称、采购人/招标人、投标截止时间、开标时间、
  预算/最高限价、投标保证金、工期/服务期、资质要求、评标办法。
  When several candidates match, the best-scoring one wins (a value that
  looks like a date/amount beats a pointer sentence).
- Key dates / 关键日期：招标文件获取截止、澄清提问截止、投标文件递交
  截止、开标时间. Chinese and ISO dates, weekdays, 上午/下午， reverse
  phrasing (“于…前递交”) and derived opening time (“开标同投标截止”) are
  supported. A date without a clock time is flagged `time_status: not_specified` (no 17:00 is guessed, and it never feeds a deterministic comparison); the
  same anchor with two different dates raises a “check for a change notice”
  warning.

## 5. Formal requirements / 形式要件

| | |
| --- | --- |
| Severity / 风险级 | `warning` when a core item is not detected |
| Items / 清单 | 签字、盖章、密封、偏离表（core / 核心）, 授权委托书、法定代表人身份证明、营业执照、资质证书、投标保证金、业绩证明、社保证明、财务报表/审计报告 |
| Applicability / 适用性 | **Bid documents only.** For tender / amendment / report / template / unknown roles the checklist is not executed and is listed under `skipped_rules` — never counted as passed. Override with `--role bid`. / **仅投标文件执行**，其他角色明列未执行、不计通过。 |
| Boundary / 误报边界 | Detection is keyword presence, not proof of a valid signature or seal. “Not detected ≠ missing”: seals/signatures may exist as images or physical marks; verify the original manually. / 检出只是关键词出现，不证明签字盖章有效；未检出≠缺失，需人工核查原件。 |

## 6. Document roles, applicability and parse completeness / 角色与解析完整性

Before checking, the document is classified as tender / bid / amendment /
report / template / unknown from title-zone and chapter features
(multi-feature weighted scoring; a clear margin is required, otherwise
`unknown`). `--role` overrides detection. Rule applicability:

- Formal requirements: bid only (see §5).
- Placeholders: `high` normally; `notice` in templates and quoted-form
  sections (see §3).
- Consistency conflicts: `high` normally; downgraded to `warning` in
  review reports, which quote other documents.
- Rejection clauses, key facts and key dates: all roles.

Parse completeness: a PDF averaging under 50 extracted characters per page,
or any document under 60 non-whitespace characters, is reported as
`parse_status: partial` ("not fully checked") and the CLI exits `2`.
Incomplete parsing is never reported as a pass.

检查前先识别角色（招标/投标/答疑变更/分析报告/模板/未知，置信不足为
未知），`--role` 可手动指定。形式要件仅投标文件执行；模板与引用区域
占位符只报关注；分析报告中的一致性冲突降为提醒。扫描件或文本量异常低
时报“未检查完整”、退出码 2，绝不假通过。

## 7. Tender-vs-bid comparison / 招投标对照 (`tenderguard compare`)

Structured requirements are extracted from the tender document and
structured responses from the bid document; each pair is compared with
two-sided evidence (tender line + bid line) and a concrete fix
suggestion. The report opens with a coverage table: every item is
`consistent` / `inconsistent` / `not_extracted` / `not_checked`
（一致 / 不一致 / 未抽到 / 未检查）. Not-extracted and not-checked items
are never shown as passed.

| Rule | Severity | Trigger |
| --- | --- | --- |
| `project_name_mismatch` / `project_code_mismatch` / `section_mismatch` | high | Normalised values differ （第一标段 = 第1标段； spaces/punctuation/full-half width ignored) |
| `multi_section_guard` | warning | Section conflict or mixed sections that cannot be isolated: section-dependent rules （限价/工期/保证金/关键人员） skipped as not-checked, never compared across sections |
| `amendment_unhandled_*` / `amendment_conflict` | warning | Amendment changes an unsupported field, or amendments conflict on cap/deadline: not auto-applied/auto-picked, manual confirmation required |
| `total_over_cap` | high | Bid total > price cap （最高限价/招标控制价， falling back to budget); 元/万元/亿元 aware |
| `amount_cn_mismatch` | high | Arabic total ≠ Chinese uppercase amount |
| `duration_over` | high | Bid duration/service period > tender requirement （月≈30天，年≈365天） |
| `validity_short` | high | Bid validity < tender requirement |
| `bond_mismatch` | warning | Bond amount in bid ≠ tender requirement (may be a guarantee letter — verify the instrument) |
| `project_manager_not_detected` / `chief_engineer_not_detected` | warning | Tender states a qualification requirement but no named person is detected in the bid text layer （未检出≠缺失） |
| `bid_placeholders` | high | Leftover placeholders in the bid (quoted-form sections excluded, see §3) |
| `amendment_override` | notice | An `--amendment` document's new deadline / price cap overrides the original tender value; comparison uses the amended value |

Boundaries: extraction is labelled-value pattern matching, so a value
stated without a recognisable label is `not_extracted`, not guessed.
Qualification satisfaction, certificate validity and pricing
reasonableness are listed for human review, never auto-judged. If the
two files look swapped, the report warns and still compares in the
order given.

招标要求与投标响应结构化抽取后逐项对照，双向证据+整改建议；覆盖表
状态分一致/不一致/未抽到/未检查，未抽到与未检查绝不计为通过。
名称归一化去空格/标点/全半角，标段第一标段=第1标段；金额支持
元/万元/亿元；工期月≈30天。答疑/变更文件的新截止时间/限价覆盖
原招标数值并注明。资质是否满足只列人工核查，不自动判定。

## Reporting a wrong rule / 报告规则问题

Open an issue with a short **fictional** snippet: the lines involved, what
the tool reported, and what you expected. Never attach a real document.
Use the rule-request template for new checks.

用一小段**虚构**片段提 issue：涉及的行、工具的输出、你的预期。绝不附
真实文件。新检查请用规则请求模板。
