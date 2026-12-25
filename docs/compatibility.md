# Compatibility Matrix

Verified against each repository's `pyproject.toml` / `action.yml` on
2026-12-23. All five repositories share one maintainer; the companions
depend on the engine, FreebieRadar is independent.

| Repository | Version | Depends on tenderguard-cn | Notes |
| --- | --- | --- | --- |
| [tenderguard-cn](https://github.com/arcstanx-dot/tenderguard-cn) (engine/CLI) | 0.4.3 (PyPI upload pending; 0.4.2 published) | — | Python ≥ 3.10; core zero-dependency; PDF/DOCX/XLSX via extras |
| [tenderguard-mcp](https://github.com/arcstanx-dot/tenderguard-mcp) | 0.1.0 | `tenderguard-cn>=0.4.1` (+ `[pdf]`/`[docx]` extras passthrough) | MCP Server + Agent Skill; recheck-diff tool |
| [tenderguard-desktop](https://github.com/arcstanx-dot/tenderguard-desktop) | 0.2.0 | `tenderguard-cn>=0.4.0` (CSV checklist export needs `>=0.4.3`) | Offline Tkinter GUI |
| [tenderguard-action](https://github.com/arcstanx-dot/tenderguard-action) | v1 (Marketplace) | Installs from PyPI at run time; `version` input pins a release, empty = latest; `extras` input selects pdf/docx/xlsx | Composite GitHub Action |
| [freebie-radar](https://github.com/arcstanx-dot/freebie-radar) | 0.2.0 | None — independent | Free-tier offer discovery/verification; no engine dependency |

## Engine version policy

- Companions declare a minimum engine version (`>=`) rather than an
  exact pin, so engine patch releases (e.g. 0.4.1 → 0.4.2, an evidence
  attribution fix) flow through without companion releases.
- A companion release is cut when the engine changes a public surface it
  uses (CLI flags, JSON report schema, exit codes). The JSON schema is
  versioned in `schemas/` in the engine repository.
- The Action defaults to the latest PyPI release; pin the `version`
  input for reproducible CI.
