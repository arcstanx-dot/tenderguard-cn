<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
  <img src="assets/logo.svg" width="80" alt="TenderGuard-CN logo">
</picture>

# TenderGuard-CN

**English** | [简体中文](README.zh-CN.md)

**Offline, evidence-backed linting for Chinese tender and bid documents.**

Deterministic rules · Traceable evidence · CI-ready

[![CI](https://github.com/arcstanx-dot/tenderguard-cn/actions/workflows/ci.yml/badge.svg)](https://github.com/arcstanx-dot/tenderguard-cn/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-142D46.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-0D9488.svg)](LICENSE)

<img src="assets/demo.png" width="920" alt="TenderGuard-CN compare on the bundled sample pair: coverage table and high-severity findings with two-sided evidence, exit code 1">

</div>

*Example output from the included synthetic tender–bid fixture.*

## Overview

TenderGuard-CN is a small, offline CLI for checking Chinese tender (招标) and bid (投标) documents.

The idea is simple: project numbers, prices, deadlines and personnel names should not contradict each other across documents. These checks do not need a language model, so the tool uses deterministic rules and includes source excerpts and location references in its findings.

It reads PDF, DOCX, XLSX, TXT and Markdown files. It can also compare a tender with a bid and supported amendments.

This is still an early release. Some fields may not be extracted, scanned pages are not OCR'd, and multi-lot comparisons are restricted when the relevant data cannot be isolated. A report with no findings is not a certificate of compliance.

## Quick Start

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
pip install .
tenderguard check examples/sample_tender.md
echo $?   # 1 — the sample contains seeded inconsistencies on purpose

# Tender-vs-bid comparison on the bundled sample pair
tenderguard compare examples/sample_tender.md examples/sample_bid.md
```

The bundled sample is a fictional tender document with five seeded
high-severity problems. The check reports all five, each with evidence
lines, and exits with code `1`. The full report is in
[examples/sample_report.md](examples/sample_report.md).


Then check your own document:

```bash
tenderguard check path/to/your-bid.docx --out report.md
```

## What it checks

- Inconsistent project names, project numbers, lot identifiers and personnel information.
- Conflicting prices, amounts written in Chinese financial numerals versus digits, deadlines and bid validity periods.
- Unfilled placeholders and selected submission requirements, where the available text supports a check.
- Supported mismatches between tender requirements and bid responses, with evidence from both documents.

See the [rule reference](docs/rules.md) for the implemented checks and their limitations.

Checks run locally without an API key. Use `--strict` when incomplete required checks should fail an automated workflow.

## Installation

Requires Python 3.10+. The core text checks have **zero dependencies**.
TenderGuard-CN is not on PyPI yet — install from source:

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
pip install .
```

PDF / DOCX / XLSX parsing uses optional dependencies, installed on demand:

```bash
pip install '.[pdf]'    # PyMuPDF
pip install '.[docx]'   # python-docx (tables included)
pip install '.[xlsx]'   # openpyxl
pip install '.[all]'    # everything
```

If an optional dependency is missing, the tool prints a clear install hint
instead of a traceback.

## Supported Formats

| Format | Dependency | Notes |
| --- | --- | --- |
| `.txt` `.md` `.markdown` `.csv` | none | UTF-8 / GBK auto-detected |
| `.pdf` | `.[pdf]` (PyMuPDF) | text layer required; scanned PDFs need OCR first |
| `.docx` | `.[docx]` (python-docx) | paragraphs **and tables** are extracted |
| `.xlsx` | `.[xlsx]` (openpyxl) | cell text, sheet by sheet |

**About line numbers:** evidence line numbers refer to the extracted text,
one line per paragraph / table row / spreadsheet row. They are stable and
reproducible for a given file, and the quoted evidence lets you locate the
passage in the original document immediately. They are not PDF page numbers.

## Rules and Checks

Five families of checks, all deterministic pattern matching. The full rule
catalogue — trigger conditions, severity, examples and false-positive
boundaries — is in [docs/rules.md](docs/rules.md).

### Rejection-risk clauses （废标风险）

Every line stating a rejection consequence — 废标 / 否决投标 / 投标无效 /
不予受理 / 取消投标资格 / 拒绝接收 and similar — is listed with its
evidence line for pre-submission review. These are `notice` level: a tender
document listing its own rejection rules is not itself a defect.

### Whole-document consistency （全文一致性）

The same labelled value appearing with different values is reported as a
conflict: project name, bidder name, total bid price, Chinese uppercase
amount, **uppercase vs. Arabic amount cross-check**, bid rate, duration /
service period, submission and opening times, project manager, chief
supervision engineer and specialist supervision engineer.

False-positive guards are built in: only labelled values are compared,
pointer sentences such as “见投标人须知前附表” are not treated as values,
budget caps and bid bonds are never mistaken for the total price, and
durations in different units （天 vs 月） are not compared.

### Completeness and placeholders （完整性）

Leftover template placeholders — 【待填】, `XXX`, `××`, `____`, `TBD`,
待填写 and similar — are high-severity findings.

Key facts are also extracted with evidence: project name, purchaser,
submission deadline, opening time, budget cap, bid bond, duration,
qualification requirements and evaluation method, plus four key dates
(document acquisition, clarification deadline, submission deadline, opening).
Missing facts are reported as missing — never invented. Dates without a time
default to 17:00 and are explicitly flagged.

### Formal requirements （形式要件）

A 12-item checklist reports whether 签字 (signature), 盖章 (seal), 密封
(sealing), 偏离表 (deviation table), authorisation letter, legal
representative ID, business licence, qualification certificates, bid bond,
track record, social insurance and financial statements are mentioned.
Missing core items （签字 / 盖章 / 密封 / 偏离表） raise a warning — worded as
"not detected ≠ missing, verify manually", because seals and signatures may
exist as images or physical marks outside the text layer.

### Document roles and rule applicability （文档角色与规则适用性）

Before checking, the tool classifies the document — tender （招标文件）, bid
（投标文件）, amendment （答疑/变更）, review report （分析报告）, template （模板）,
or unknown — from title and chapter features, and only runs rules that apply
to that role:

- The formal-requirements checklist runs **only for bid documents**. For any
  other role it is listed under `skipped_rules` in the report — explicitly
  not executed, never counted as passed.
- Placeholders inside template documents, and inside quoted-form sections
  （投标文件格式 / 合同条款）, are `notice` level, not high severity.
- Consistency conflicts in a review report are downgraded to warnings,
  because reports quote other documents.
- Low-confidence documents are `unknown` and do not get bid-only rules.
  Override detection any time with `--role tender|bid|amendment|report|template`.

Parsing completeness is checked too: a scanned-image PDF (very few extracted
characters per page) or an abnormally short text is reported as
"not fully checked" with exit code `2` — never a false pass.

### Tender-vs-bid comparison （招投标对照）

`tenderguard compare tender.pdf bid.docx` extracts structured requirements
from the tender document and structured responses from the bid document, then
compares them field by field: project name / code / section, price cap vs.
bid total, Arabic vs. Chinese uppercase amount, duration, bid validity,
bid bond, key personnel （项目经理 / 总监理工程师）, and leftover placeholders
in the bid. Names are normalised (spaces, punctuation, full/half width) so
formatting differences do not false-alarm; amounts understand 元 / 万元 / 亿元.

The report opens with a **coverage table** — every requirement with the
tender value, the bid value, a status （一致 / 不一致 / 未抽到 / 未检查） and
evidence line numbers on both sides. Values that could not be extracted
（未抽到） and checks that could not run （未检查） are never shown as passed.
Every high/warning finding carries a concrete fix suggestion. Clarification
or amendment documents （答疑/变更） can be added with `--amendment`
(repeatable): a new deadline or price cap in an amendment overrides the
original tender value, and the override is stated in the report; conflicting values across amendments are never auto-picked, and changes to unsupported fields （工期/保证金/有效期/人员/资质） are flagged as possibly-unhandled with related high findings downgraded. **Multi-section guard:** on section conflict, or when either document mixes sections that cannot be isolated, section-dependent rules (price cap / duration / bond / key personnel) are skipped as not-checked — never compared across sections; `--section` only unlocks them when both documents explicitly name that one section. Reports carry `coverage_status` (complete/partial); `--strict` exits `1` when required items were not extracted or not checked. If the two
files look swapped (the "tender" slot detects as a bid document), the report
warns and still compares in the order given. A worked example is in
[examples/sample_compare_report.md](examples/sample_compare_report.md).

## CLI Usage

```bash
# Markdown report to the terminal
tenderguard check tender.pdf

# Write the report to a file
tenderguard check bid.docx --out report.md

# JSON output for scripts and CI
tenderguard check bid.docx --json

# Also block on warnings (default: block on high severity only)
tenderguard check bid.docx --fail-on warning

# Report only, never block on findings (incomplete parsing still exits 2)
tenderguard check bid.docx --fail-on never

# Pin the document role instead of auto-detection
tenderguard check bid.docx --role bid

# Tender-vs-bid comparison （招投标对照）: coverage table + two-sided evidence
tenderguard compare tender.pdf bid.docx --out compare-report.md

# With clarification/amendment documents (repeatable; new cap/deadline wins)
tenderguard compare tender.pdf bid.docx --amendment clarification.pdf
```

It is also a library:

```python
from tenderguard import check_file, compare_files, render_compare_markdown

result = check_file("bid.docx")
print(result["summary"])        # {'high': ..., 'warning': ..., ...}

compared = compare_files("tender.pdf", "bid.docx",
                         amendments=["clarification.pdf"])
print(compared["summary"])      # high/warning + coverage counts
print(render_compare_markdown(compared))
```

Full parameter reference: [docs/cli.md](docs/cli.md).

## Output and Evidence

Every finding shows the conflicting values and the exact source lines:

```markdown
### [高危] 大小写金额不一致（以大写为准，递交前必须修正）：小写 1,185,000.00元 vs 大写 1,180,000.00元
  - 第 41 行：投标总价：1185000元
  - 第 42 行：大写：人民币壹佰壹拾捌万元整

### [高危] 工期（天）：180天 vs 150天
  - 第 15 行：工期：180天
  - 第 43 行：工期：150天
```

The tool only reports conflicts and evidence. It never edits your document —
which value is correct is a human decision.

## Exit Codes

| Exit code | Meaning |
| --- | --- |
| `0` | No finding at or above the `--fail-on` level |
| `1` | Findings at or above the `--fail-on` level (default: high severity — consistency conflicts or leftover placeholders) |
| `2` | Usage error, the file cannot be read (missing, unsupported format, missing optional dependency), or parsing is incomplete (scanned-image PDF / abnormally little text — no verdict possible) |

## CI/CD Integration

Gate a document pipeline on the exit code. A ready-to-copy GitHub Actions
example is in [examples/ci/github-actions.yml](examples/ci/github-actions.yml):

```yaml
- name: Lint bid document
  run: tenderguard check bid.docx --json --out tenderguard-report.json
```

> [!WARNING]
> Cloud CI runners upload your files to a third party. For confidential bid
> documents, run TenderGuard-CN on your own machine or a self-hosted runner
> instead — the tool itself never uploads anything.

## How It Works

Readers extract text locally (DOCX tables included, so front-matter tables
are not missed). The rule engine runs extraction, consistency, rejection
clause and placeholder checks over the cleaned text. Findings are rendered
as a Markdown or JSON evidence report, and the exit code reflects the
highest severity found.

## Why Not Just Use an LLM?

LLMs are good at reading for meaning. TenderGuard-CN is built for the
opposite job: mechanical, repeatable, evidence-cited checking of documents
that must not leave your machine.

| Capability | Manual review | General LLM review | TenderGuard-CN |
| --- | --- | --- | --- |
| Complex semantic judgement | Strong | Strong | Not attempted |
| Deterministic, repeatable results | Varies by reviewer | Varies by run | Yes |
| Evidence line for every finding | If noted | Sometimes | Always |
| Works offline | Yes | Usually no | Yes |
| No API key / per-call cost | Yes | Usually no | Yes |
| CLI automation and CI gating | No | Awkward | Yes |
| Legal judgement | Human responsibility | Not authoritative | Not attempted |

Use an LLM or a human for meaning; use TenderGuard-CN so the mechanical
errors — mismatched amounts, changed durations, leftover placeholders —
never reach submission.

## Agent Skill

For coding agents (Claude Code, Codex, and other Agent Skill-compatible
tools) the repository ships a ready-made skill at
[`skills/tenderguard-cn/`](skills/tenderguard-cn/SKILL.md). It teaches the
agent the division of labour: the deterministic engine runs the mechanical
checks with evidence lines, the agent handles meaning, judgement and the
fix list — instead of prompt-only bid review that misses a 5,000-yuan
amount mismatch.

Install it by copying the skill directory into your agent's skills folder,
then install the engine itself:

```bash
cp -r skills/tenderguard-cn <your-agent-skills-dir>/
pip install .          # or: pip install tenderguard-cn once on PyPI
pip install '.[all]'   # PDF/DOCX/XLSX support
```

The skill documents the `check` / `compare` workflow (including
`--amendment` for clarification documents), exit-code semantics
(`2` = not fully checked, never a pass), how to report findings
(high severity first, evidence lines, “not detected ≠ missing”), and the
red lines: documents stay local, never uploaded; no invented company
facts; the tool does not replace professional review. A thin wrapper,
`skills/tenderguard-cn/scripts/run_check.py`, gives the agent a one-command
JSON summary. The CLI remains the source of truth — the skill only wraps
the same deterministic engine.

## Privacy and Security

- All checks run on your machine: no network calls, no file upload, no
  external API, no API key, no telemetry.
- Reports contain extracted values and evidence lines from your document.
  Treat reports with the same care as the document itself.
- Never attach a real tender or bid document to a public issue or PR.
  Reproduce problems with short, fictional, desensitised snippets — see
  [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
- The repository `.gitignore` excludes PDF/DOCX/XLSX files and report
  directories by default.
- Agent Skill privacy boundary: TenderGuard-CN runs locally. The surrounding agent may transmit tool outputs or document excerpts to its model provider. Use the standalone CLI for sensitive documents unless the agent environment has been explicitly approved for such data.
  中文说明：TenderGuard-CN 本身在本机运行，但外围 agent 可能把工具输出或文档片段传给其模型服务商。敏感文件请使用独立 CLI 检查，除非该 agent 环境已被明确批准处理此类数据。

## Testing and Reliability

The test suite currently contains **134 tests** covering uppercase amount
parsing, consistency conflicts, placeholders, rejection clause scanning,
date extraction, readers (including GBK and empty/binary inputs), CLI exit
codes, JSON output, report writing, document-role detection and rule
applicability, template-section placeholder handling, scanned-document
parse-completeness guards, and tender-vs-bid comparison (every compare rule
with positive and negative cases, name/section normalisation, 万元
conversion, amendment overrides, coverage statuses). Every check ships with a
false-positive guard case: a document that must *not* be flagged.

```bash
pip install -e '.[dev,all]'
pytest
```

CI runs the suite on Python 3.10, 3.11 and 3.12, and smoke-tests the CLI on
the bundled sample. We do not claim a coverage or accuracy percentage —
deterministic rules are verified case by case, and missed or false findings
are welcome as issues with fictional snippets.

## Scope and Limitations

> [!IMPORTANT]
> TenderGuard-CN is a mechanical pre-submission check, not a legal review.
> It does not decide whether a bid is compliant, does not guarantee winning,
> and “no high-severity findings” does **not** mean “fully compliant”.
> Qualification, pricing reasonableness and legal interpretation still
> require human review of the original document.

- Scanned PDFs have no text layer and need OCR first; the tool reports this
  clearly instead of pretending there are no findings.
- Rules are deterministic pattern matching: they catch “values that
  disagree”, not “values that are wrong”.
- Dates are reported as written (Beijing time). A missing time defaults to
  17:00 and a missing year is inferred from the document; both are flagged
  in the report.

## FAQ

**Is this an AI tool?**
No. The core checks are deterministic rules. There is no LLM call, no model
download and no API key.

**Does it upload my document?**
No. Local checks require no network access.

**Can it guarantee my bid will not be rejected?**
No tool can. It removes a class of mechanical errors and lists rejection
clauses for human review; compliance judgement stays with you.

**What about scanned PDFs?**
They need OCR first. Without a text layer the tool exits with code `2` and
says so, rather than reporting a clean result.

**What if a finding is a false positive?**
Check the evidence lines — they show exactly what triggered the rule. If the
rule is wrong, open an issue with a short fictional snippet that reproduces
it; see [docs/rules.md](docs/rules.md) for each rule's known boundaries.

**Can I add custom rules?**
Not via configuration yet (it is on the roadmap). Rule requests are welcome
through the issue template; contributions follow
[CONTRIBUTING.md](CONTRIBUTING.md).

**How do I report a problem?**
Open an issue with fictional, desensitised lines only — never a real
document. Security issues: see [SECURITY.md](SECURITY.md).

## Roadmap

No dates are promised; order reflects current intent.

- [ ] PyPI release
- [ ] More consistency labels (contact, phone, unified social credit code,
      certificate numbers)
- [x] Cross-document checks (tender vs. bid comparison, v0.2.0)
- [x] Agent Skill wrapper around the deterministic engine (v0.2.1)
- [ ] Local MCP wrapper around the deterministic engine
- [ ] Custom rule files (YAML labels and thresholds)
- [ ] Optional local OCR integration for scanned PDFs

## Contributing

Issues and pull requests are welcome. Please read
[CONTRIBUTING.md](CONTRIBUTING.md) first — in particular: never attach real
documents, keep the core deterministic and local, and ship tests including
a false-positive guard case for every new check.

## License

[MIT](LICENSE)
