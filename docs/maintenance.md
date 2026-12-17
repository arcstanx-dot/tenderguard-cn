# Maintenance

## Maintainer

Single maintainer: [arcstanx-dot](https://github.com/arcstanx-dot) —
primary maintainer with full repository and PyPI release rights.
The same maintainer runs the companion repositories listed in
[compatibility.md](compatibility.md).

## Cadence

- Active development: 7 releases (0.2.5 → 0.4.2) shipped on 2026-12-17
  alone, each driven by a reproduced bug or a reviewed gap, each with
  regression tests and a CHANGELOG entry. See
  [evidence.md](evidence.md).
- Ongoing: issue triage, false-positive/false-negative fixes, and
  compatibility updates for the MCP/desktop/Action companions as the
  engine evolves. No fixed release calendar — releases ship when a fix
  or feature is tested, not to inflate version numbers.

## Issue response commitment

- First response to a new issue within **48 hours**.
- Bug reports are reproduced with synthetic fixtures (never ask for real
  bid documents — desensitized or fictional samples only), fixed with a
  regression test, and released through the normal pipeline below.
- False positives and false negatives on real-world document structures
  are the most valuable reports; templates for them are in the issue
  tracker.

## Release process

1. Fix/feature + regression tests; full suite green locally.
2. CI green on Python 3.10 / 3.11 / 3.12 including Windows.
3. CHANGELOG entry describing the change and the bug it fixes.
4. GitHub Release tagged `vX.Y.Z`.
5. PyPI publish via Trusted Publishing (no long-lived API tokens).
6. Clean-environment install smoke test of the published version
   (`pip install tenderguard-cn==X.Y.Z`, `tenderguard --version`,
   `tenderguard demo`).

## Roadmap (real, current)

- Recruit 3–5 bid practitioners for real-document trials and close the
  false-positive loop publicly (report → fix → regression test →
  release → retest). Call is open in the issue tracker.
- Publish and maintain the engine ↔ MCP/desktop/Action compatibility
  matrix ([compatibility.md](compatibility.md)) with each release.
- Improve extraction coverage for common Chinese tender/bid layouts
  (tables, merged cells, amendment scoping) based on trial feedback.
- Keep the honesty rules non-negotiable: partial coverage is reported
  as partial, never as a pass.

Out of scope by design: uploading documents anywhere, external AI APIs,
accounts, and certifying compliance. This is a pre-submission mechanical
check that supports — never replaces — professional human review.
