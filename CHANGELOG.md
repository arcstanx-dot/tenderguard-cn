# Changelog

## 0.4.3 — 2026-12-23

- New CSV findings checklist: `--csv PATH` on `check`, `compare` and
  `demo` (library: `render_findings_csv`) writes one row per finding —
  severity, rule ID, title, detail, suggestion, values and evidence
  lines — so a bid team can split fixes across people in Excel.
  Written as UTF-8 with BOM so Chinese text opens correctly;
  document-controlled cells are guarded against spreadsheet formula
  injection (`=`/`+`/`-`/`@` prefixes stay literal text). The file
  contains evidence excerpts: treat it like the document itself.
  `--csv` refuses to overwrite a source file or another output path,
  and `--json` stdout stays pure JSON (the notice goes to stderr).
  No findings yields a header-only checklist, never a pass claim.
- README (EN + zh-CN) now carries a Contributors wall thanking the
  first two external contributors by their merged PRs:
  kristianalbertyn-svg (#7, first external contributor) and limeefun
  (#9, service-procurement fictional sample pair).
- 6 new tests (213 total); the previous 207 pass unchanged.

## 0.4.2 — 2026-12-17

- Fix TG-A001 evidence attribution: the bid document's figures
  amount was parked in the finding's "tender" slot, so Markdown/HTML
  compare reports labelled bid evidence as 招标侧 (JSON source_file
  was correct). Both amounts now report as 投标小写/投标大写 on the
  bid side, with regression tests.
- External audit hardening (gpt-6.1-sol review, every finding
  reproduced before fixing; 18 new regression tests, 207 total):
  deadline vs opening are no longer merged into one conflict
  (TG-C005 is per-field); 中午11点 no longer parses as 23:00;
  impossible clock times (25点) are `time_status: invalid`, not
  "not specified"; year-less dates break year ties deterministically
  (latest year); 第十一/第二十标段 normalise correctly; 负100万元
  is not read as a positive amount; 注册资本 uppercase amounts are
  not mistaken for the bid total; Markdown reports escape
  document-derived HTML; partial parse status can no longer yield
  `coverage_status: complete`; DOCX/XLSX zip-bomb and sparse-sheet
  budgets; DOCX `w:sdt` content and blank-row table-block boundaries
  preserved; all-blank XLSX rejected; hard-linked `--out`/`--html`
  targets refused; HTML check report includes key dates and the
  formal checklist; header-only PDF pages count as unchecked;
  README links are absolute so the PyPI page works.

## 0.4.1

- Packaging: SPDX `license = "MIT"` (setuptools>=77), dropping the
  deprecated license table/classifier that setuptools removes in 2027.

- DOCX merged cells keep their grid columns: python-docx repeats
  the same `_tc` for every spanned column, and dropping those
  repeats shifted later values under wrong headers (a merged
  330,000 price cell made the 100-day duration read as the price
  and lost the duration). Spanned columns now repeat the merged
  text so header/data alignment is preserved; nested tables are
  still de-duplicated per merged cell.

## 0.4.0

Credibility hardening from an external synthetic-probe review
(16 checks; all fictional inputs):

- Amendment section scope is judged before applying: another
  section's clarification never rewrites this section's cap or
  deadline (`TG-G005`, recorded in `excluded_amendments`), and an
  unclear scope is never auto-applied. Conflicting amendments make
  the cap coverage item `not_checked` (`TG-G003`) instead of
  "consistent" against the original value; evidence is retained.
- Multi-file bid conflicts now cover every same-semantic field
  （总价/工期/编号/投标人/保证金/有效期/人员等， `TG-C007`): mapped
  coverage items become `not_checked`, coverage is `partial`, and
  `--strict` exits non-zero. An extra bid file explicitly from
  another section is excluded (`TG-G006`) — fields are never
  spliced across sections (e.g. total price with another
  section's uppercase amount).
- Budget and price cap are separated: 采购预算 alone never grounds
  an over-cap verdict (`TG-A002`); the cap item is `not_checked`
  and an over-budget bid is reported separately (`TG-A007`) for
  human confirmation. `requirements.budget` is extracted apart
  from `requirements.max_price`.
- `--json` stdout stays pure JSON when combined with `--html` or
  `--out`; human notices go to stderr.
- DOCX/XLSX horizontal tables are mapped by header column when
  there is exactly one data row （项目编号/投标总价/工期 etc., units
  from the header); header cells never become field values.
  Multi-row tables are ambiguous: no field is auto-extracted,
  `parse_status.ambiguous_tables` counts them and coverage is
  partial.
- New `tenderguard demo` command: built-in fictional tender/bid
  pair with seeded problems, so a PyPI install can be tried
  without cloning the repository or using a real document.
- Test suite grown from 160 to 184.

## 0.3.1

- Fix Windows console encoding crash: CLI and Skill entry points
  reconfigure stdout/stderr to UTF-8 (errors replaced), so Chinese
  reports no longer raise `UnicodeEncodeError` on legacy code pages
  such as cp1252 (caught by the new Windows CI job). Subprocess
  calls in tests pin `encoding="utf-8"`.

## 0.3.0

- Stable rule IDs: every finding now carries `rule_id` (e.g.
  `TG-A002` total over cap, `TG-C001` project name, `TG-G001`
  multi-section guard) alongside the original machine `rule` name.
  Codes are never renumbered; the full table is in `docs/rules.md`.
- Published JSON Schemas (`schemas/check-v1.schema.json`,
  `schemas/compare-v1.schema.json`); JSON output carries `tool`,
  `version` and `schema_version: "1.0"`. Sample and real-document
  outputs are validated against the schemas in tests.
- Single-file HTML reports: `check`/`compare --html report.html`
  writes a self-contained page (inline CSS, no external resources,
  document text escaped against markup injection) with coverage
  status, findings, evidence and fix suggestions.
- Multi-file bid packages: `compare --bid-extra` (repeatable) for
  商务标/技术标/报价表 split files. Fields are extracted per file,
  fill gaps in the main bid file, and keep their `source_file`;
  texts are never concatenated, placeholders are scanned in every
  file, and a field stated differently across bid files is reported
  (`TG-C007`) instead of silently resolved.
- CI: Windows job (Python 3.12, install + pytest + CLI smoke test
  including a Chinese filename); workflow permissions pinned to
  `contents: read`. Windows execution itself is verified by CI on
  push, not claimed locally.
- Verified locally on five real documents (aggregate only): check
  outputs validate against the schema; a real tender/bid pair
  compares consistent 4 / inconsistent 0 / not-extracted 6 /
  not-checked 5 with partial coverage stated, its HTML report
  generates with no external references, and the same pair with an
  extra bid file keeps field source annotations.
- Test suite grown from 142 to 156.

## 0.2.6

Credibility fixes after the first public release:

- PDF extraction now defaults to pypdf (BSD-licensed). PyMuPDF
  (AGPL/commercial dual-licensed) moved to the optional
  `.[pdf-mupdf]` extra and is used only when pypdf is absent.
  Compared on five real local PDFs (70–847 pages): extracted
  character counts within 0–1.1% of PyMuPDF, identical key-field
  hits. Per-page character counts are recorded; mixed
  text/scanned PDFs list the suspected scanned/blank page numbers,
  report `coverage_status: partial`, and fail under `--strict`
  instead of passing silently.
- DOCX extraction follows native document order: paragraphs and
  tables are interleaved as they appear, instead of all tables
  being appended after the body.
- A deadline date without a clock time is now
  `time_status: not_specified`; the previous silent 17:00 default
  no longer feeds comparisons (an amendment stating only the same
  date does not override a specified time).
- Amount-mismatch wording no longer says “以大写为准”: findings now
  ask for checking the actual bid price and the tender's amount
  correction rules.
- Missing-dependency and Skill install hints point at a source
  checkout (not on PyPI yet) instead of a nonexistent package name.
- CI smoke test asserts exact exit codes: sample check `1`,
  `--fail-on never` `0`, unreadable PDF `2`.
- READMEs trimmed (English 447→245 lines, Chinese 389→206);
  design notes and roadmap moved to `docs/design.md`.
- Test suite grown from 134 to 142.

## 0.2.5 — First public release

- Personnel name extraction no longer invents people: a real bid
  document's 总监理工程师 conflict values mixed in non-names such as
  工作年限 / 理工程师 / 牵头, harvested from personnel-table headers
  and prose. Candidates must now look like a person's name (2-4 hanzi,
  or an ethnic-minority name joined with ``·``), must not contain
  post/qualification/field words （工作年限/职称/专业/资格/证书/牵头/
  负责/主持/担任/工程师/监理/经理/年限/经验/学历/年龄 …), must not end
  in a job title （工程师/经理/主任/总监 …), and must come from an
  explicit label (``总监理工程师：张三``, ``总监理工程师 姓名：张三``,
  table cells) — prose such as ``总监理工程师牵头…`` is not extracted.
  Genuinely different labelled names still report a high-severity
  conflict. Test suite grown from 127 to 134.

## Pre-release development

Internal milestones below (0.1.0–0.2.4) were not publicly released.

### 0.2.4

- Annotation-only bracket suffixes are no longer part of a name: a real
  bid stating the bidder as both ``某公司`` and ``某公司（企业名称）``
  was reported as a high-severity 投标人名称 conflict. Name comparison
  in consistency checks and `compare` now strips trailing annotations
  from a fixed word list （企业名称/投标人名称/盖章/公章/签字/姓名 …,
  including combinations and repeats), and person extraction accepts
  label annotations such as ``总监理工程师（姓名）：张三``.
  Substantive qualifiers are kept: ``某公司（某市分公司）`` still
  conflicts with ``某公司``, and a genuinely different company still
  reports high severity. Test suite grown from 121 to 127.

### 0.2.3

- Reference-only values are no longer extracted as facts: a labelled
  value that is a pure cross-reference （项目名称：见投标人须知前附表、
  最高限价：详见附件、项目编号：见招标公告、工期：按招标文件执行 …)
  is treated as not extracted in `check` key info, consistency checks
  and `compare` requirements/responses alike, so it can no longer
  trigger a false 项目名称不一致. Extraction keeps looking and prefers
  a substantive value elsewhere (e.g. the front-matter table row
  ``项目名称 || 真值``); with no substantive value the field is
  reported as 未抽到 (not extracted), never as a pass. Values carrying
  real content alongside a reference are unaffected. Test suite grown
  from 116 to 121.

### 0.2.2

Release-gate hardening (merged into the first public release; nothing
published yet):

- Multi-section safety guard: when tender/bid section numbers conflict,
  or either document mixes multiple sections that cannot be isolated,
  section-dependent rules （最高限价/工期/保证金/关键人员） are skipped and
  reported as not checked — values are never compared across sections.
  New `--section` pins a section only when both documents explicitly
  name exactly that section.
- Amendment handling: conflicting price caps / deadlines across
  amendments are reported for manual confirmation, never auto-picked;
  changes to unsupported fields （工期/保证金/有效期/人员资格/资质） flag
  the coverage row as possibly-unhandled and downgrade related high
  findings to warnings; an unreadable amendment marks the check
  incomplete (exit `2`).
- Coverage status: JSON/Markdown now carry `coverage_status`
  (`complete`/`partial`) and the required-items list. New `--strict`
  exits `1` when required items were not extracted/checked; incomplete
  parsing still exits `2` and takes priority.
- Skill privacy boundary stated verbatim in SKILL.md and both READMEs:
  the engine runs locally, but the surrounding agent may transmit tool
  outputs or excerpts to its model provider; sensitive documents belong
  in the standalone CLI unless the agent environment is approved.
- `docs/release-checklist.md` records delivery verification (wheel/sdist
  build, clean-venv install outside the source tree, offline check,
  history secret sweep, large-file behaviour). Test suite grown from
  91 to 116 tests.

### 0.2.1

Agent Skill entry point (merged into the first public release; nothing
published yet):

- New `skills/tenderguard-cn/SKILL.md`: standard Agent Skill format for
  Claude Code / Codex and compatible agents. Documents the division of
  labour (deterministic engine for mechanical checks with evidence lines,
  agent for meaning and fix lists), install steps, `check` / `compare`
  workflow including `--amendment` and `--role`, exit-code semantics
  (`2` = not fully checked, never a pass), reporting rules (high severity
  first, “not detected ≠ missing”, not-extracted / not-checked never count
  as passed, re-check after fixes), and red lines (documents stay local,
  never uploaded; no invented company facts; not a substitute for
  professional review; scanned PDFs reported as incompletely checked).
  Every command and flag in the skill is verified against the real CLI.
- New `skills/tenderguard-cn/scripts/run_check.py`: zero-dependency thin
  wrapper; one command runs `check` / `compare` and prints a JSON summary
  (findings with evidence, coverage for compare), with a clear install
  hint when the engine is missing. Exit codes mirror the CLI.
- README (English + Chinese) gains an “Agent Skill” section; roadmap:
  Agent Skill done, local MCP wrapper is next. Test suite grown from 85
  to 91 tests.

### 0.2.0

Tender-vs-bid comparison （招投标对照）, merged into the first public
release (nothing published yet):

- New `tenderguard compare <tender> <bid>` subcommand and library API
  `compare_files` / `compare_texts` / `render_compare_markdown`.
- Structured extraction on both sides with evidence lines: project
  name/code/section, price cap, bond, duration, bid validity,
  deadlines, qualification and key-personnel requirements (tender);
  bidder name, total price (Arabic + Chinese uppercase), duration,
  validity, project manager / chief supervision engineer, bond
  statement (bid). Missing values are reported as 未抽到， never invented.
- Cross-document rules: name/code/section mismatch, total over cap,
  uppercase-vs-Arabic mismatch, duration over requirement, validity
  shorter than required, bond mismatch (warning), required key person
  not detected (warning, 未检出≠缺失）, bid placeholders. Name/section
  normalisation and 元/万元/亿元 conversion prevent formatting
  false alarms.
- Coverage table first: every item shows tender value, bid value,
  status （一致/不一致/未抽到/未检查） and two-sided evidence;
  not-extracted / not-checked never count as passed. Every finding
  carries a concrete fix suggestion.
- `--amendment` (repeatable) for clarification/amendment documents:
  a new deadline or price cap overrides the original tender value and
  the override is reported. Swapped-file role mismatch warns and still
  compares in the given order.
- Sample tender/bid pair now demonstrates the comparison
  (`examples/sample_compare_report.md`: 6 high, 2 warnings); test suite
  grown from 60 to 85 tests.

### 0.1.1

Credibility fixes from real-document testing (merged into the first
public release; 0.1.0 was never published):

- Document-role detection (tender / bid / amendment / report / template /
  unknown) with `--role` override. Bid-only rules no longer run on tender
  documents: the formal-requirements checklist is explicitly listed as
  not executed (`skipped_rules`, `summary.skipped` / `not_applicable`)
  instead of producing noise or counting as passed.
- Formal-requirement wording: "not detected ≠ missing, verify manually";
  seals/signatures may exist outside the text layer.
- Placeholders in template documents and quoted-form sections
  （投标文件格式 / 合同条款） are `notice`, not high severity.
- Consistency conflicts in review reports are downgraded to warnings.
- Parse-completeness guard: scanned-image PDFs (few extracted characters
  per page) and abnormally short texts report `parse_status: partial`
  and exit `2` — incomplete parsing is never a pass.
- Finding de-duplication; JSON gains `role`, `parse_status`,
  `skipped_rules` and `summary.notice` / `skipped` / `not_applicable`.
- New synthetic bid sample (`examples/sample_bid.md`); test suite grown
  from 44 to 60 tests.

### 0.1.0

- Initial release.
- Key-fact and key-date extraction for Chinese tender documents
  (submission/opening deadlines, clarification and document-sale cut-offs),
  with evidence line numbers and explicit missing-value warnings.
- Rejection / invalid-bid clause scanning with evidence lines.
- Whole-document consistency checks: names, bid total, Chinese uppercase
  amount cross-check, bid rate, duration, datetimes, key personnel.
- Template placeholder detection and a formal-requirements checklist.
- Markdown and JSON reports; CI-friendly exit codes (`--fail-on`).
- Zero-dependency core for TXT/Markdown/CSV; optional PyMuPDF,
  python-docx and openpyxl readers for PDF/DOCX/XLSX.
