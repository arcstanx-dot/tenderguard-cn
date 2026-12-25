# Evidence Index

What can be verified about this project, and where. Everything below is
either reproducible from this repository or stated as an aggregate record.
No real tender/bid document content, project names or company information
appears here — real documents are commercially sensitive and stay local.

## Releases

- Current version in this repository: **0.4.3** (2026-12-23, CSV
  findings checklist); its PyPI upload is pending. The latest version
  published on [PyPI](https://pypi.org/project/tenderguard-cn/) via
  Trusted Publishing and as a
  [GitHub Release](https://github.com/arcstanx-dot/tenderguard-cn/releases)
  is **0.4.2** (2026-12-17).
- Version history 0.2.5 → 0.2.6 → 0.3.0 → 0.3.1 → 0.4.0 → 0.4.1 → 0.4.2 → 0.4.3 is
  recorded in [CHANGELOG.md](../CHANGELOG.md), including the bugs each
  release fixed and the regression tests added for them.
- Install check anyone can repeat:

  ```bash
  pip install tenderguard-cn==0.4.2
  tenderguard --version   # 0.4.2
  ```

## Tests and CI

- **213 automated tests** in `tests/`, run in CI on Python 3.10 / 3.11 /
  3.12 including Windows (`.github/workflows/ci.yml`).
- Reproduce locally:

  ```bash
  pip install -e . pytest
  python -m pytest tests -q
  ```

- Notable regression cases came from real failures, e.g. a DOCX merged
  cell shifting a price under the wrong header (fixed in 0.4.1) and a
  Windows cp1252 encoding crash caught by Windows CI (fixed in 0.3.1).

## Real-document acceptance (aggregate record)

On 2026-12-17 the maintainer ran the tool against **5 real tender/bid
files** forming one real tender–bid pair, locally and offline:

| Item | Result |
| --- | --- |
| Files checked | 5 (real, not published) |
| Comparison outcome | 4 consistent / 0 inconsistent / remaining items reported as partial coverage, as-is |
| False positives found | 2 (an annotation-suffix extraction issue and a key-personnel extraction issue) |
| Outcome | Both fixed with regression tests before the v0.2.5 release |

Partial coverage was reported honestly rather than rounded up to a pass;
that behaviour is a designed rule of the tool ("not detected" is never
presented as "absent" or "compliant").

## Reproducible demo

No real file is needed to see the tool work:

```bash
pip install tenderguard-cn
tenderguard demo
```

`demo` compares a bundled fictional tender–bid pair with seeded problems
(price over cap, figures-vs-words amount mismatch, duration over limit,
placeholder leftover) and prints the full evidence-backed report.
Sample inputs and a sample report are also in
[`examples/`](../examples/) (`sample_tender.md`, `sample_bid.md`,
`sample_compare_report.md`).

## Ecosystem

Same maintainer, separate repositories:

- MCP Server + Agent Skill: https://github.com/arcstanx-dot/tenderguard-mcp
- Offline desktop GUI: https://github.com/arcstanx-dot/tenderguard-desktop
- GitHub Action (Marketplace): https://github.com/arcstanx-dot/tenderguard-action
- FreebieRadar (independent free-tier tracker): https://github.com/arcstanx-dot/freebie-radar

Version compatibility across these is in
[compatibility.md](compatibility.md). These are first-party integrations,
not third-party adoption.

## Adoption status — stated plainly

As of 2026-12-23 the verifiable external activity is two merged
contributor pull requests — kristianalbertyn-svg
([PR #7](https://github.com/arcstanx-dot/tenderguard-cn/pull/7),
2026-12-18) and limeefun
([PR #9](https://github.com/arcstanx-dot/tenderguard-cn/pull/9),
2026-12-19), both thanked in the README Contributors wall. Beyond
that there are still **no verified external users to report** and no
adoption numbers are estimated. A public call for 3–5 bid
practitioners to trial it on real (desensitized) documents is open in
the issue tracker. This page will be updated with real numbers when
they exist.
