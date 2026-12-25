# Rule catalogue / 规则清单

Every rule below is implemented in the current release. Severity levels:
`high` (blocks by default), `warning` (blocks with `--fail-on warning`),
`notice` (reported for human review, never blocks).

以下每条规则均为当前版本已实现。风险级：`high`（默认拦截）、`warning`
（`--fail-on warning` 时拦截）、`notice`（仅提示人工核对，永不拦截）。

## Stable rule IDs / 稳定规则编号

Every finding carries a stable `rule_id` (cite it in issues; codes are
never renumbered or reused) plus the original machine `rule` name.
每条发现带稳定编号 `rule_id`（提 issue 时引用，永不改号/复用），
同时保留原机器标识 `rule`。

| rule_id | 名称 | 机器标识 rule | 触发条件 | 风险级 |
| --- | --- | --- | --- | --- |
| TG-C001 | 项目名称冲突 | `project_name_conflict` | 同一文件内项目名称标签出现两个以上不同值 | high |
| TG-C001 | 项目名称不一致 | `project_name_mismatch` | 投标文件项目名称与招标文件不一致（归一化后仍不同） | high |
| TG-C002 | 项目编号不一致 | `project_code_mismatch` | 投标文件项目编号与招标文件不一致 | high |
| TG-C003 | 关键人员冲突 | `personnel_conflict` | 同一文件内项目经理/总监理工程师/专业监理工程师标签出现两个以上不同姓名 | high |
| TG-C003 | 项目经理未检出 | `project_manager_not_detected` | 招标要求项目经理资格，投标文件文本层未检出姓名（未检出≠缺失） | warning |
| TG-C003 | 总监理工程师未检出 | `chief_engineer_not_detected` | 招标要求总监理工程师资格，投标文件文本层未检出姓名（未检出≠缺失） | warning |
| TG-C004 | 投标人名称冲突 | `bidder_name_conflict` | 同一文件内投标人名称标签出现两个以上不同值 | high |
| TG-C005 | 开标/截止时间冲突 | `datetime_conflict` | 同一文件内同一时间字段（投标截止或开标）出现两个以上不同日期或时刻；截止与开标本身不同不算冲突 | high |
| TG-C006 | 标段不一致 | `section_mismatch` | 投标文件标段与招标文件标段不同 | high |
| TG-C007 | 多文件投标字段冲突 | `bid_extra_conflict` | 主投标文件与附加投标文件（--bid-extra）同一字段取值不同 | warning |
| TG-A001 | 大小写金额不一致 | `amount_cn_mismatch` | 投标总价小写（阿拉伯数字）与大写金额不一致 | high |
| TG-A002 | 投标总价超过最高限价 | `total_over_cap` | 投标总价高于招标最高限价/招标控制价 | high |
| TG-A003 | 投标总价冲突 | `total_price_conflict` | 同一文件内投标总价标签出现两个以上不同金额 | high |
| TG-A004 | 大写金额冲突 | `uppercase_amount_conflict` | 同一文件内大写金额出现两个以上不同金额 | high |
| TG-A005 | 投标费率冲突 | `rate_conflict` | 同一文件内费率标签出现两个以上不同百分比 | high |
| TG-A006 | 保证金金额不一致 | `bond_mismatch` | 投标文件保证金表述与招标要求金额不同（保函等形式需人工确认） | warning |
| TG-A007 | 投标总价超过采购预算 | `total_over_budget` | 仅检出采购预算（无限价）且投标总价超预算；预算不等于限价，需人工确认 | high |
| TG-R001 | 工期超过招标要求 | `duration_over` | 投标工期/服务期响应长于招标要求 | high |
| TG-R001 | 工期冲突 | `duration_conflict` | 同一文件内工期标签同单位出现两个以上不同值 | high |
| TG-R002 | 投标有效期短于招标要求 | `validity_short` | 投标有效期响应短于招标要求 | high |
| TG-R003 | 服务期冲突 | `service_period_conflict` | 同一文件内服务期标签同单位出现两个以上不同值 | high |
| TG-P001 | 占位符残留 | `placeholder` | 模板占位符未填写（XXX//____/TBD 等） | high |
| TG-P001 | 投标文件占位符残留 | `bid_placeholders` | 投标文件仍有未填写的模板占位符 | high |
| TG-F001 | 形式要件未检出 | `formal_requirement` | 投标文件文本层未检出签字/盖章/密封/偏离表等核心要件（未检出≠缺失） | warning |
| TG-J001 | 废标/否决条款提示 | `rejection_clause` | 检出废标/否决投标/投标无效等后果条款，递交前逐条核对 | notice |
| TG-G001 | 多标段护栏 | `multi_section_guard` | 标段冲突或多标段无法隔离，依赖标段的规则跳过未检查 | warning |
| TG-G002 | 答疑变更未自动应用 | `amendment_unhandled` | 答疑变更涉及工期/保证金/有效期/人员/资质，未自动应用，需人工确认 | warning |
| TG-G003 | 多份答疑数值冲突 | `amendment_conflict` | 多份答疑对限价/截止时间给出不同数值，不自动取一 | warning |
| TG-G004 | 答疑/变更覆盖 | `amendment_override` | 答疑新限价/截止时间覆盖原招标数值，对照按变更后数值执行 | notice |
| TG-G005 | 异标段答疑未应用 | `amendment_excluded_section` | 答疑标段与对照标段不一致，其限价/截止时间未覆盖本标段 | notice |
| TG-G006 | 异标段附加投标文件未合并 | `bid_extra_excluded_section` | 附加投标文件标段不一致，字段未合并（不跨标段拼接） | notice |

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
| `total_over_cap` | high | Bid total > explicit price cap （最高限价/招标控制价 only — budget is never a cap); 元/万元/亿元 aware |
| `total_over_budget` | high | No explicit cap, only 采购预算， and bid total exceeds it: reported separately (`TG-A007`), cap item stays `not_checked`, manual confirmation required |
| `amendment_excluded_section` / `bid_extra_excluded_section` | notice | Amendment / extra bid file explicitly belongs to another section: excluded, never merged or applied across sections |
| `bid_extra_conflict` | warning | Same-semantic field （总价/工期/编号/投标人/保证金/有效期/人员等） differs across bid files: mapped coverage items become `not_checked`, coverage partial |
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
元/万元/亿元；工期月≈30天。答疑先判适用标段：异标段答疑不覆盖
本标段（TG-G005），范围不明不自动覆盖，多份答疑限价冲突时限价
覆盖项为未检查（TG-G003）。采购预算与最高限价分离：仅有预算时
不报超限价，超预算单独报 TG-A007 且限价项未检查。多文件同语义
字段冲突（TG-C007）使相关覆盖项未检查、覆盖 partial。DOCX/XLSX
横向表按表头列映射（单数据行），表头不作字段值，多数据行歧义
不自动抽取并报 partial。资质是否满足只列人工核查，不自动判定。

## Reporting a wrong rule / 报告规则问题

Open an issue with a short **fictional** snippet: the lines involved, what
the tool reported, and what you expected. Never attach a real document.
Use the rule-request template for new checks.

用一小段**虚构**片段提 issue：涉及的行、工具的输出、你的预期。绝不附
真实文件。新检查请用规则请求模板。
