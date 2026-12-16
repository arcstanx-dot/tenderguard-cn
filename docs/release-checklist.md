# Release checklist / 发布验收清单

Each item records method, result and date. Items that can only be
verified after publishing are marked as such — they are not claimed
as done here.

| # | Item | Method | Result | Date |
| --- | --- | --- | --- | --- |
| 1 | Wheel + sdist build | `python3 -m pip wheel . --no-deps --no-build-isolation` and setuptools `sdist` (offline; no `build` module in the local venv, system setuptools 68.1.2 used) | `tenderguard_cn-0.2.2-py3-none-any.whl` (53,045 bytes) and `tenderguard-cn-0.2.2.tar.gz` (68,772 bytes) built successfully | 2026-12-16 |
| 2 | Clean-venv install outside source tree | Fresh `python3 -m venv`, `pip install --no-index <wheel>`, run from `/tmp` on copies of the bundled samples | `tenderguard --version` → 0.2.2; `check sample_tender.md --json` exit 1, 5 high, coverage complete; `compare sample_tender.md sample_bid.md --json` exit 1, 4 high, coverage partial (section guard) | 2026-12-16 |
| 3 | Python version claim | `requires-python >=3.10`; parse every `src/**/*.py` with `ast.parse(..., feature_version=(3,10))`; grep for 3.11+ only constructs (`match`/`case`, `Self`, `tomllib`, `datetime.UTC`, …) | All files parse under the 3.10 grammar; no 3.11+ only syntax found. Actually executed locally on Python 3.12.3; 3.10/3.11 execution is covered by CI (see item 7) | 2026-12-16 |
| 4 | Offline operation | Grep `src/` + `skills/` for `requests`, `urllib`, `socket`, `http.client`, `ftplib`, `smtplib` | Zero matches — no network code path exists; core has zero dependencies | 2026-12-16 |
| 5 | Git history secret / private-name sweep | `git log -p --all` grepped for private project/person/place names and credential patterns (`sk-…`, `ghp_…`, `AKIA…`, `-----BEGIN`) | Zero hits for every pattern | 2026-12-16 |
| 6 | Large-file behaviour | Synthetic ~1M-character tender compared in `tests/test_release_gates.py::test_oversized_text_not_silently_truncated` | Full text processed (character count preserved, parse status ok), no silent truncation; scanned/near-empty input reports partial and exits 2 | 2026-12-16 |
| 7 | GitHub CI actually green | `.github/workflows/ci.yml` exists (Python 3.10/3.11/3.12 + CLI smoke) | **Post-publish verification** — cannot be claimed before the repository is public | pending |
| 8 | Test suite | `PYTHONPATH=src python -m pytest tests -q` | 116 passed (Python 3.12.3) | 2026-12-16 |
| 9 | Demo assets match current output | Sample compare report regenerated from the real CLI (`examples/sample_compare_report.md`, 4 high, coverage partial under the section guard) | Report, demo image and GIF all regenerated from the same real CLI output (4 high, coverage partial) and visually checked | 2026-12-16 |

## Real tender–bid pair validation (2026-12-16, local only)

- One real same-project pair (tender + 52 MB bid document, aggregate results only): compare consistent 4, inconsistent 0, not extracted 6, not checked 5, coverage partial, zero false high findings.
- The real bid document initially exposed two false positives, both fixed with regression tests before release: annotation suffixes such as （企业名称） treated as a different bidder name (v0.2.4), and non-name tokens extracted as personnel (v0.2.5). After fixes: single-file check 0 high / 0 conflicts; 134 automated tests pass.
- A mostly-scanned 61 MB document correctly reported partial coverage instead of a false pass.

## v0.2.5 first public release — final acceptance (2026-12-17)

- Repository published: https://github.com/arcstanx-dot/tenderguard-cn
  (52 files, directory structure preserved).
- GitHub CI green on the published commit: Python 3.10 / 3.11 / 3.12
  jobs all succeeded (run #1, 27s; only Node.js 20 deprecation
  warnings). Item 7 above is therefore verified post-publish.
- Release v0.2.5 published with known-limitations notes; 3 maintainer
  issues opened for real follow-up work (validation fixtures,
  unlabeled-table extraction, Windows install walkthrough).
- Topics, social preview, profile bio and pinned repository set.
- Not yet done at first release: PyPI publication, Windows/Linux
  end-to-end install verification beyond CI, offline-run evidence.
