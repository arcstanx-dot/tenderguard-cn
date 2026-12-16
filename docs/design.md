# Design notes / 设计说明

## How it works

Readers extract text locally (DOCX paragraphs and tables in native
document order, so front-matter tables are not missed; PDF text is
extracted page by page with per-page character counts, so scanned or
blank pages in a mixed document are named instead of silently
skipped). The rule engine runs extraction, consistency, rejection
clause and placeholder checks over the cleaned text. Findings are
rendered as a Markdown or JSON evidence report, and the exit code
reflects the highest severity found and the coverage status.

The core is deterministic pattern matching on purpose: the same input
always produces the same findings with the same evidence lines, which
is what makes the report usable as a pre-submission gate. Semantic
judgement (qualification fit, pricing reasonableness, legal
interpretation) stays with humans or, where approved, an agent around
the engine — see the Agent Skill in `skills/tenderguard-cn/`.

PDF extraction defaults to pypdf (BSD-licensed). PyMuPDF is an
optional extra (`tenderguard-cn[pdf-mupdf]`, AGPL/commercial dual-licensed) used
only when pypdf is absent.

## Roadmap / 路线图

No dates are promised; order reflects current intent.

- [x] PyPI release (v0.3.1)
- [x] Credibility hardening (v0.4.0): amendment section scope,
      multi-file conflict coverage, budget/cap separation, pure-JSON
      stdout, DOCX/XLSX header-row mapping, built-in `demo`
- [ ] More consistency labels (contact, phone, unified social credit
      code, certificate numbers)
- [x] Cross-document checks (tender vs. bid comparison, v0.2.0)
- [x] Agent Skill wrapper around the deterministic engine (v0.2.1)
- [ ] Local MCP wrapper around the deterministic engine
- [ ] Custom rule files (YAML labels and thresholds)
- [ ] Optional local OCR integration for scanned PDFs
