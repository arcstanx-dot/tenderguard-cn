# CLI reference / CLI 参数参考

![Architecture](../assets/architecture.svg)

## `tenderguard`

```text
usage: tenderguard [-h] [--version] {check,compare,demo} ...
```

| Option | Meaning |
| --- | --- |
| `-h`, `--help` | Show help and exit |
| `--version` | Show version and exit |

## `tenderguard check`

```text
usage: tenderguard check [-h] [--json] [--html PATH] [--out PATH] [--csv PATH]
                         [--fail-on {high,warning,never}] [--strict]
                         [--role {auto,tender,bid,amendment,report,template}]
                         file
```

| Argument | Meaning |
| --- | --- |
| `file` | Document to check. Supported: `.txt`, `.md`, `.markdown`, `.csv`, `.pdf`, `.docx`, `.xlsx` |
| `--json` | Print the full result as JSON instead of a Markdown report. Stdout stays pure JSON even with `--html`/`--out`; human notices go to stderr |
| `--html PATH` | Also write a single-file HTML report to `PATH` (inline CSS only, no external resources; document text is escaped). Refuses to overwrite a source file |
| `--out PATH` | Write the report to `PATH` (`.json` suffix writes JSON, anything else Markdown). The exit code still reflects findings |
| `--csv PATH` | Also write a CSV findings checklist to `PATH` (one row per finding: severity, rule ID, title, detail, suggestion, values, evidence; UTF-8 with BOM for Excel; formula-injection guarded). Contains evidence excerpts — treat like the document. Refuses to overwrite a source file or another output path; no findings means a header-only file, not a pass |
| `--fail-on {high,warning,never}` | Exit `1` when a finding at or above this level exists. Default `high`; `never` reports without blocking on findings (incomplete parsing still exits `2`) |
| `--strict` | Exit `1` when `coverage_status` is `partial` (incomplete parsing, or unchecked scanned/blank pages in a mixed PDF). Incomplete parsing still exits `2` and takes priority |
| `--role {auto,tender,bid,amendment,report,template}` | Document role. `auto` (default) detects from title/chapter features; bid-only rules (formal requirements) run only for `bid` |

## Exit codes / 退出码

| Code | Meaning |
| --- | --- |
| `0` | No finding at or above the `--fail-on` level |
| `1` | Findings at or above the `--fail-on` level |
| `2` | Usage error, the file cannot be read, or parsing is incomplete (scanned-image PDF / abnormally little text — no verdict possible, never a pass) |

## JSON output shape

```json
{
  "tool": "tenderguard-cn",
  "version": "0.4.0",
  "schema_version": "1.0",
  "source": "sample_tender.md",
  "characters": 673,
  "role": {"role": "tender", "label": "招标文件", "source": "auto",
           "confidence": "high", "scores": {}, "evidence": []},
  "parse_status": {"status": "ok", "characters": 673,
                   "nonspace_characters": 600, "format": "md",
                   "pages": null, "chars_per_page": null, "blank_pages": [],
                   "mixed_pages": false, "message": null},
  "coverage_status": "complete",
  "summary": {
    "high": 5,
    "warning": 0,
    "notice": 0,
    "rejection_clauses": 5,
    "placeholders": 2,
    "conflicts": 4,
    "not_applicable": 1,
    "skipped": 1
  },
  "key_info": [],
  "dates": {},
  "date_warnings": [],
  "findings": [],
  "rejection_clauses": [],
  "formal_checklist": [],
  "skipped_rules": [{"rule": "formal_checklist", "label": "...", "reason": "..."}]
}
```

Each finding carries `severity`, `category`, `rule` (machine name),
`rule_id` (stable public code such as `TG-A002`, see
[docs/rules.md](rules.md)), `title`, `values` and `occurrences`
(line number, quoted evidence, matched value). The full output shape
is published as [`schemas/check-v1.schema.json`](../schemas/check-v1.schema.json)
and [`schemas/compare-v1.schema.json`](../schemas/compare-v1.schema.json);
JSON output carries `tool`, `version` and `schema_version: "1.0"`.

## `tenderguard demo`

```text
usage: tenderguard demo [-h] [--json] [--html PATH] [--out PATH] [--csv PATH]
```

Runs a built-in fictional tender/bid pair with seeded problems
(over cap, uppercase-amount mismatch, duration over, placeholder)
so a PyPI install can be tried without cloning the repository or
using any real document. Exit code is always `0` (`2` only if an
output file cannot be written). `--json` prints pure JSON.

## Library API

```python
from tenderguard import check_file, check_text, render_findings_csv, render_markdown

result = check_file("bid.docx")     # raises on unreadable files
result = check_file("bid.docx", role="bid")   # pin the document role
result = check_text(text, source="inline")
report = render_markdown(result)
checklist = render_findings_csv(result)  # write with encoding="utf-8-sig" for Excel
```

## `tenderguard compare` / 招投标对照

```text
usage: tenderguard compare [-h] [--amendment PATH] [--bid-extra PATH]
                           [--section SECTION]
                           [--strict] [--json] [--html PATH] [--out PATH]
                           [--csv PATH]
                           [--fail-on {high,warning,never}]
                           tender bid
```

| Argument | Meaning |
| --- | --- |
| `tender` | Tender document （招标文件） |
| `bid` | Bid document （投标文件） |
| `--amendment PATH` | Clarification / amendment document （答疑/变更文件）; repeatable. The amendment's section scope is judged first: another section's amendment is excluded (`TG-G005`), an unclear scope is never auto-applied, and an unconflicting new submission deadline or price cap overrides the original requirement with the override reported; conflicting values across amendments make the cap item `not_checked` (`TG-G003`) and are never auto-picked. Changes to unsupported fields （工期/保证金/有效期/人员/资质） flag possibly-unhandled changes and downgrade related high findings |
| `--bid-extra PATH` | Additional bid-package file （商务标/技术标/报价表）; repeatable. Fields are extracted per file, fill gaps in the main bid file, and keep their `source_file`; texts are never concatenated. A same-semantic field （总价/工期/编号/投标人/保证金/有效期/人员等） stated differently across bid files is reported as `TG-C007`, its coverage items become `not_checked` and coverage is partial; an extra explicitly from another section is excluded (`TG-G006`), never spliced across sections. An unreadable extra marks the check incomplete (exit `2`) |
| `--html PATH` | Also write a single-file HTML report to `PATH` (inline CSS only, no external resources; document text is escaped). Refuses to overwrite a source file |
| `--section SECTION` | Pin one section （第一标段 / 1). Section-dependent rules run only when both documents explicitly name exactly that section; otherwise they are skipped as not-checked |
| `--strict` | Exit `1` when `coverage_status` is `partial` (required items not extracted/checked, unhandled amendment change, or section guard skip). Incomplete parsing still exits `2` and takes priority |
| `--json` | Print the full result as JSON instead of a Markdown report |
| `--out PATH` | Write the report to `PATH` (`.json` writes JSON, anything else Markdown); refuses to overwrite any source file |
| `--csv PATH` | Also write a CSV findings checklist to `PATH` (same format and guards as `check --csv`) |
| `--fail-on {high,warning,never}` | Same semantics as `check`; incomplete parsing of either document still exits `2` |

If the tender slot detects as a bid document (or vice versa) the report
warns that the files may be swapped and still compares in the order given.

### Compare JSON schema

```json
{
  "tool": "tenderguard-cn",
  "version": "0.4.0",
  "schema_version": "1.0",
  "mode": "compare",
  "warnings": ["..."],
  "tender": {
    "source": "tender.pdf",
    "role": {"role": "tender", "...": "..."},
    "parse_status": {"status": "ok", "...": "..."},
    "requirements": {
      "project_name": {"value": "...", "display": "...", "line": 8,
                       "evidence": "..."},
      "project_code": null,
      "section": null,
      "max_price": {"value": 1200000.0, "display": "1,200,000.00元",
                    "line": 13, "evidence": "..."},
      "bond": null, "duration": null, "validity": null,
      "submission_deadline": null, "opening_time": null,
      "qualification": null,
      "project_manager_requirement": null,
      "chief_engineer_requirement": null
    },
    "rejection_clauses": []
  },
  "bid": {
    "source": "bid.docx",
    "role": {"role": "bid", "...": "..."},
    "parse_status": {"status": "ok", "...": "..."},
    "responses": {
      "bidder_name": null, "project_name": null, "project_code": null,
      "section": null, "total_price": null, "total_price_cn": null,
      "duration": null, "validity": null, "project_manager": null,
      "chief_engineer": null, "bond": null, "bond_form": null
    }
  },
  "amendments": [{"source": "clarification.pdf", "role": {},
                  "max_price": null, "submission_deadline": null}],
  "overrides": [{"item": "max_price", "label": "最高限价",
                 "original": "...", "amended": "...", "source": "..."}],
  "coverage": [
    {"item": "project_name", "label": "项目名称",
     "tender_value": "...", "bid_value": "...",
     "status": "consistent | inconsistent | not_extracted | not_checked",
     "status_label": "一致 | 不一致 | 未抽到 | 未检查",
     "tender_evidence": {"value": "...", "line": 8, "evidence": "..."},
     "bid_evidence": {"value": "...", "line": 14, "evidence": "..."},
     "note": ""}
  ],
  "findings": [
    {"severity": "high | warning | notice", "category": "compare",
     "rule": "total_over_cap", "rule_id": "TG-A002",
     "title": "...", "detail": "...",
     "suggestion": "...", "values": ["招标：...", "投标：..."],
     "tender": {"value": "...", "line": 13, "evidence": "..."},
     "bid": {"value": "...", "line": 19, "evidence": "..."},
     "occurrences": []}
  ],
  "summary": {"high": 0, "warning": 0, "notice": 0, "consistent": 0,
              "inconsistent": 0, "not_extracted": 0, "not_checked": 0,
              "rejection_clauses": 0}
}
```

Field notes:

- Every extracted field is either `null` （未抽到， never invented) or
  `{value, display, line, evidence}`; amounts are in yuan (`value` is a
  number), durations/validity in days （月≈30天，年≈365天）, deadlines as
  `YYYY-MM-DD HH:MM`, or date-only with `time_status: not_specified`
  when the document states no clock time (never defaulted).
- Coverage `status` is one of `consistent` / `inconsistent` /
  `not_extracted` / `not_checked`. `not_extracted` and `not_checked` are
  never counted as passed.
- Compare findings always carry `rule`, `rule_id`, `detail`, `suggestion` and
  two-sided evidence (`tender` / `bid`, either may be `null` when that
  side could not be extracted).

### Compare library API

```python
from tenderguard import compare_files, compare_texts, render_compare_markdown

result = compare_files("tender.pdf", "bid.docx",
                       amendments=["clarification.pdf"],
                       bid_extras=["技术标.docx", "报价表.xlsx"])
result = compare_texts(tender_text, bid_text)
report = render_compare_markdown(result)
```
