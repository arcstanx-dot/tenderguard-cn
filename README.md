<div align="center">

<picture>
<source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
<img src="https://raw.githubusercontent.com/arcstanx-dot/tenderguard-cn/main/assets/logo.svg" width="80" alt="TenderGuard-CN logo">
</picture>

# TenderGuard-CN

**English** | [简体中文](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/README.zh-CN.md)

**Offline, evidence-backed linting for Chinese tender and bid documents.**

[![CI](https://github.com/arcstanx-dot/tenderguard-cn/actions/workflows/ci.yml/badge.svg)](https://github.com/arcstanx-dot/tenderguard-cn/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/tenderguard-cn.svg)](https://pypi.org/project/tenderguard-cn/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-142D46.svg)](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-0D9488.svg)](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/LICENSE)

<img src="https://raw.githubusercontent.com/arcstanx-dot/tenderguard-cn/main/assets/demo.png" width="920" alt="TenderGuard-CN compare on the bundled sample pair: coverage table and high-severity findings with two-sided evidence, exit code 1">

</div>

*Example output from the included synthetic tender–bid fixture.*

## Overview

TenderGuard-CN is a small, offline CLI for checking Chinese tender （招标） and bid （投标） documents.

The idea is simple: project numbers, prices, deadlines and personnel names should not contradict each other across documents. These checks do not need a language model, so the tool uses deterministic rules and includes source excerpts and location references in its findings.

It reads PDF, DOCX, XLSX, TXT and Markdown files. It can also compare a tender with a bid and supported amendments.

This is still an early release. Some fields may not be extracted, scanned pages are not OCR'd, and multi-lot comparisons are restricted when the relevant data cannot be isolated. A report with no findings is not a certificate of compliance.

## At a glance

| | |
| --- | --- |
| Version | 0.4.3 in this repo (PyPI upload pending; latest published there is 0.4.2) — [PyPI](https://pypi.org/project/tenderguard-cn/) |
| Install + demo | `pip install tenderguard-cn` then `tenderguard demo` (bundled fictional sample, no real file needed) |
| Tests / CI | 213 automated tests; CI on Python 3.10–3.12 incl. Windows |
| Privacy | Fully offline, deterministic rules; no uploads, no external AI APIs, no account |
| Formats | TXT/Markdown/CSV zero-dependency; PDF/DOCX/XLSX via extras |
| Honesty | Incomplete extraction is reported as partial coverage, never as "passed" |
| Machine-readable summary | [`llms.txt`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/llms.txt) · [`codemeta.json`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/codemeta.json) · [`CITATION.cff`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/CITATION.cff) |
| Evidence / maintenance | [`docs/evidence.md`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/evidence.md) · [`docs/maintenance.md`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/maintenance.md) · [`docs/compatibility.md`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/compatibility.md) |

Input → output, from the bundled fictional demo (`tenderguard demo`): the sample bid prices ¥1,250,000 against a ¥1,200,000 cap, writes the amount in words as ¥1,200,000, and promises 200 days against a 180-day limit. The report flags all three with rule IDs and line-level evidence — `TG-A002` price over cap and duration over limit with evidence from both documents, `TG-A001` figures-vs-words mismatch with both amounts on the bid side — plus a coverage table (7 consistent / 4 inconsistent / 4 not checked, never rounded up to a pass). Full sample inputs and report: [`examples/`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/examples/).

## Ecosystem

TenderGuard-CN is the core engine of a small open-source toolkit, all maintained by the same author:

| Project | Purpose |
| --- | --- |
| [TenderGuard-CN](https://github.com/arcstanx-dot/tenderguard-cn) | Offline consistency checking for procurement and bidding documents (this repo) |
| [TenderGuard-MCP](https://github.com/arcstanx-dot/tenderguard-mcp) | MCP Server and Agent Skill for AI-assisted checking and amendment recheck diffs |
| [TenderGuard Desktop](https://github.com/arcstanx-dot/tenderguard-desktop) | Offline desktop GUI |
| [TenderGuard Action](https://github.com/arcstanx-dot/tenderguard-action) | GitHub Action for CI checks |
| [FreebieRadar](https://github.com/arcstanx-dot/freebie-radar) | Free-tier offer discovery, verification and local management |

## Quick Start

Requires Python 3.10+. The core text checks have zero dependencies.
Install from PyPI:

```bash
pip install tenderguard-cn
tenderguard demo
```

`demo` runs a built-in fictional tender/bid pair with seeded
problems (over cap, uppercase-amount mismatch, duration over,
placeholder) — no clone and no real document needed. The fuller
sample files live in the repository:

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
tenderguard check examples/sample_tender.md
echo $? # 1 — the sample contains seeded inconsistencies on purpose

# Tender-vs-bid comparison on the bundled sample pair
tenderguard compare examples/sample_tender.md examples/sample_bid.md
```

The bundled sample is a fictional tender with five seeded high-severity problems; the check reports all five with evidence lines and exits `1` (full report: [examples/sample_report.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/examples/sample_report.md)).

For a fictional IT operations service procurement, compare the [service tender](examples/sample_service_tender.md) with its [bid](examples/sample_service_bid.md). The pair intentionally exceeds the price cap and service duration and falls short of the required bid validity.

PDF / DOCX / XLSX parsing uses optional dependencies, installed on demand:

```bash
pip install 'tenderguard-cn[pdf]' # pypdf (BSD-licensed)
pip install 'tenderguard-cn[docx]' # python-docx (tables included)
pip install 'tenderguard-cn[xlsx]' # openpyxl
pip install 'tenderguard-cn[all]' # everything
```

> [!NOTE]
> PyMuPDF is available as the optional `tenderguard-cn[pdf-mupdf]` extra and is used
> only when pypdf is absent. PyMuPDF is AGPL/commercial dual-licensed,
> so it is never the default dependency; check its licence terms before
> using it in a commercial product.

If an optional dependency is missing, the tool prints the exact
`pip install` command instead of a traceback.

Installing from source (for development, or if PyPI is unreachable):

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
pip install .
pip install '.[all]' # PDF / DOCX / XLSX support
```

Then check your own document:

```bash
tenderguard check path/to/your-bid.docx --out report.md
```

## What it checks

- Inconsistent project names, project numbers, lot identifiers and personnel information.
- Conflicting prices, amounts written in Chinese financial numerals versus digits, deadlines and bid validity periods.
- Unfilled placeholders and selected submission requirements, where the available text supports a check.
- Supported mismatches between tender requirements and bid responses, with evidence from both documents.

See the [rule reference](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/rules.md) for the implemented checks and their limitations.

Checks run locally without an API key. Use `--strict` when incomplete required checks should fail an automated workflow.

## Supported Formats

| Format | Dependency | Notes |
| --- | --- | --- |
| `.txt` `.md` `.markdown` `.csv` | none | UTF-8 / GBK auto-detected |
| `.pdf` | `tenderguard-cn[pdf]` (pypdf) | text layer required; scanned pages are listed by page number and make coverage partial |
| `.docx` | `tenderguard-cn[docx]` (python-docx) | paragraphs and tables in native document order |
| `.xlsx` | `tenderguard-cn[xlsx]` (openpyxl) | cell text, sheet by sheet |

Evidence line numbers refer to the extracted text (one line per paragraph / table row / spreadsheet row), not PDF page numbers. The quoted evidence lets you locate the passage in the original document.

## Rules and Checks

Five families, all deterministic pattern matching; the full catalogue (trigger conditions, severity, examples, false-positive boundaries) is in [docs/rules.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/rules.md).

- **Rejection-risk clauses （废标风险）** — every line stating a rejection
consequence （废标 / 否决投标 / 投标无效 / 不予受理 / 取消投标资格 …) is listed with evidence for pre-submission review (`notice` level: a tender listing its own rules is not itself a defect).
- **Whole-document consistency （全文一致性）** — the same labelled value
with different values is a conflict: project/bidder name, total price, Chinese uppercase amount and its cross-check against Arabic numerals, bid rate, duration, submission/opening times, key personnel. Pointer sentences （见投标人须知前附表） are not treated as values; caps and bonds are never mistaken for the total price.
- **Completeness and placeholders （完整性）** — leftover placeholders
（, `XXX`, `××`, `____`, `TBD` …) are high severity (in template documents and quoted-form sections such as 投标文件格式 / 合同条款 they are `notice`, since placeholders are expected there). Key facts and four key dates are extracted with evidence; missing facts are reported as missing, never invented. A date without a clock time is flagged `time_status: not_specified` — no 17:00 is guessed.
- **Formal requirements （形式要件）** — a 12-item checklist （签字 / 盖章 /
密封 / 偏离表 …) for bid documents, worded "not detected ≠ missing, verify manually", because seals may exist as images or physical marks.
- **Document roles （文档角色）** — tender / bid / amendment / report /
template / unknown, from title and chapter features. Bid-only rules run only for bids; skipped rules are listed, never counted as passed. Override with `--role`. Parsing completeness is checked too: scanned PDFs report "not fully checked" with exit `2`, and mixed text/scanned PDFs list the unchecked pages and report partial coverage — never a false pass.

### Tender-vs-bid comparison （招投标对照）

`tenderguard compare tender.pdf bid.docx` compares structured requirements against responses field by field (project name / code / section, price cap vs. bid total, Arabic vs. Chinese uppercase amount, duration, validity, bond, key personnel, placeholders), opening with a
**coverage table** — tender value, bid value, status
（一致 / 不一致 / 未抽到 / 未检查） and evidence lines on both sides. Unextracted and unchecked items are never shown as passed, and every finding carries a concrete fix suggestion.

Multi-file bid packages （商务标/技术标/报价表分文件） are added with `--bid-extra` (repeatable): fields are extracted per file, fill gaps in the main bid file, and keep their source file name; texts are never concatenated, a same-semantic field stated differently across bid files is reported (`TG-C007`) with its coverage items not-checked and coverage partial, and an extra from another section is excluded (`TG-G006`) instead of being spliced across sections. A procurement budget is never treated as a price cap: budget-only tenders report over-budget separately (`TG-A007`) with the cap item not-checked. DOCX/XLSX horizontal tables are mapped by header column (single data row); headers never become field values and multi-row tables are reported ambiguous/partial instead of guessing a row. Amendments （答疑/变更） are added with `--amendment` (repeatable): the amendment's section scope is judged first — another section's amendment is excluded (`TG-G005`), an unclear scope is never auto-applied, and an unconflicting new deadline or price cap overrides the original requirement with the override stated; conflicting values across amendments make the cap item not-checked (`TG-G003`) and are never auto-picked; changes to unsupported fields （工期/保证金/有效期/人员/资质） are flagged with related high findings downgraded. **Multi-section guard:** section-dependent rules are skipped as not-checked when sections conflict or cannot be isolated — never compared across sections; `--section` unlocks them only when both documents name that one section. Reports carry `coverage_status` (complete/partial); `--strict` exits `1` on partial coverage. Worked example:
[examples/sample_compare_report.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/examples/sample_compare_report.md).

## CLI Usage

```bash
tenderguard check tender.pdf # Markdown report
tenderguard check bid.docx --out report.md # write to file
tenderguard check bid.docx --json # JSON for scripts/CI
tenderguard check bid.docx --fail-on warning # also block on warnings
tenderguard check bid.docx --fail-on never # report only (parse-incomplete still exits 2)
tenderguard check bid.docx --strict # partial coverage exits 1
tenderguard check bid.docx --role bid # pin the document role
tenderguard compare tender.pdf bid.docx --out compare-report.md
tenderguard compare tender.pdf bid.docx --amendment clarification.pdf
tenderguard compare tender.pdf 商务标.docx --bid-extra 技术标.docx --bid-extra 报价表.xlsx
tenderguard compare tender.pdf bid.docx --html report.html # single-file HTML, no external resources
tenderguard compare tender.pdf bid.docx --csv checklist.csv # one row per finding, for Excel triage
```

It is also a library:

```python
from tenderguard import check_file, compare_files, render_compare_markdown

result = check_file("bid.docx")
print(result["summary"])
compared = compare_files("tender.pdf", "bid.docx",
amendments=["clarification.pdf"])
print(render_compare_markdown(compared))
```

Full parameter reference: [docs/cli.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/cli.md). Design notes and roadmap: [docs/design.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/design.md).

## Output and Evidence

Conflict findings show the conflicting values and the exact source lines; other findings (placeholders, not-detected items, rejection clauses) show the evidence line or why the item was not checked:

```markdown
### [高危] 大小写金额不一致（核对实际报价及招标文件修正规则后修正）：小写 1,185,000.00元 vs 大写 1,180,000.00元
- 第 41 行：投标总价：1185000元
- 第 42 行：大写：人民币壹佰壹拾捌万元整
```

The tool only reports findings and evidence. It never edits your document — which value is correct is a human decision.

## Exit Codes

| Exit code | Meaning |
| --- | --- |
| `0` | No finding at or above the `--fail-on` level |
| `1` | Findings at or above the `--fail-on` level (default: high), or partial coverage under `--strict` |
| `2` | Usage error, unreadable file (missing, unsupported, missing optional dependency), or incomplete parsing — no verdict possible |

## CI/CD Integration

Gate a document pipeline on the exit code; a ready-to-copy GitHub Actions example is in
[examples/ci/github-actions.yml](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/examples/ci/github-actions.yml).

> [!WARNING]
> Cloud CI runners upload your files to a third party. For confidential
> bid documents, run TenderGuard-CN on your own machine or a
> self-hosted runner — the tool itself never uploads anything.

## Agent Skill

For coding agents the repository ships a skill at
[`skills/tenderguard-cn/`](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/skills/tenderguard-cn/SKILL.md): the
deterministic engine runs the mechanical checks with evidence lines, the agent handles meaning and the fix list. Install by copying the skill directory into your agent's skills folder and installing the engine with `pip install 'tenderguard-cn[all]'` (PDF/DOCX/XLSX included). The CLI remains the source of truth.

## Privacy and Security

- All checks run on your machine: no network calls, no file upload, no
external API, no API key, no telemetry.
- Reports contain extracted values and evidence lines; treat them with
the same care as the document itself.
- Never attach a real tender or bid document to a public issue or PR —
reproduce with short, fictional, desensitised snippets. See
[CONTRIBUTING.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/CONTRIBUTING.md) and [SECURITY.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/SECURITY.md).
- Agent Skill privacy boundary: TenderGuard-CN runs locally. The surrounding agent may transmit tool outputs or document excerpts to its model provider. Use the standalone CLI for sensitive documents unless the agent environment has been explicitly approved for such data.
中文说明：TenderGuard-CN 本身在本机运行，但外围 agent 可能把工具输出或文档片段传给其模型服务商。敏感文件请使用独立 CLI 检查，除非该 agent 环境已被明确批准处理此类数据。

## Testing and Reliability

**213 tests** cover amount parsing, consistency conflicts, placeholders,
rejection clauses, date extraction (including unspecified times), readers (GBK, empty/binary, DOCX native order, mixed scanned PDFs), CLI exit codes, JSON output validated against the published schemas (`schemas/check-v1.schema.json`, `schemas/compare-v1.schema.json`; output carries `schema_version: 1.0`), stable rule IDs (`TG-A002` etc., see [docs/rules.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/rules.md)), HTML report escaping, multi-file bid packages and their conflicts, amendment section scope, budget/cap separation, DOCX/XLSX header-row mapping, pure-JSON stdout, document roles, parse-completeness guards and tender-vs-bid comparison, each check with a false-positive guard case. CI runs Python 3.10/3.11/3.12 on Ubuntu plus Python 3.12 on Windows (including a Chinese-filename smoke test) and asserts exit codes `1`/`0`/`2` on the bundled sample. No coverage or accuracy percentage is claimed.

```bash
pip install -e '.[dev,all]'
pytest
```

## Scope and Limitations

> [!IMPORTANT]
> TenderGuard-CN is a mechanical pre-submission check, not a legal
> review. It does not decide compliance, does not guarantee winning,
> and "no high-severity findings" does **not** mean "fully compliant".
> Qualification, pricing reasonableness and legal interpretation still
> require human review of the original document.

- Scanned PDFs need OCR first; mixed documents list unchecked pages
and report partial coverage instead of pretending completeness.
- Rules catch "values that disagree", not "values that are wrong".
- Dates are reported as written (Beijing time); a missing clock time
is `not_specified`, a missing year is inferred — both flagged.

## FAQ

**Is this an AI tool?** No — deterministic rules, no LLM call, no API key.

**Does it upload my document?** No. Local checks require no network access.

**Can it guarantee my bid will not be rejected?** No tool can; it
removes a class of mechanical errors and lists rejection clauses for human review.

**What about scanned PDFs?** OCR first. Without a text layer the tool
exits `2` and says so; mixed documents name the unchecked pages.

**False positive?** The evidence lines show what triggered the rule.
Open an issue with a short fictional snippet; see
[docs/rules.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/docs/rules.md) for known boundaries. Custom rules are
not configurable yet — rule requests are welcome via the issue template.

## Contributing

Issues and pull requests are welcome. Read
[CONTRIBUTING.md](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/CONTRIBUTING.md) first — never attach real documents,
keep the core deterministic and local, ship tests including a false-positive guard case for every new check.

## Contributors

Real people who improved this project with merged pull requests —
thank you:

| Contributor | Contribution |
| --- | --- |
| [@kristianalbertyn-svg](https://github.com/kristianalbertyn-svg) | First external contributor: tender-validation fixtures direction ([PR #7](https://github.com/arcstanx-dot/tenderguard-cn/pull/7), merged 2026-12-18) |
| [@limeefun](https://github.com/limeefun) | Second external contributor: fictional service-procurement tender/bid sample pair ([PR #9](https://github.com/arcstanx-dot/tenderguard-cn/pull/9), merged 2026-12-19, closing good first issue #8) |

Your name could be next: pick a
[good first issue](https://github.com/arcstanx-dot/tenderguard-cn/issues)
or bring a fictional fixture of your own.

## License

[MIT](https://github.com/arcstanx-dot/tenderguard-cn/blob/main/LICENSE). Optional dependencies keep their own licences:
pypdf (BSD), python-docx (MIT), openpyxl (MIT); the optional PyMuPDF extra is AGPL/commercial dual-licensed.
