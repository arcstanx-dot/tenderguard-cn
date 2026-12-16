# Contributing

## Development setup

```bash
git clone https://github.com/arcstanx-dot/tenderguard-cn.git
cd tenderguard-cn
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev,all]'
```

## Running the tests

```bash
pytest
tenderguard check examples/sample_tender.md   # exits 1: the sample has seeded problems
```

New or changed checks need tests, including a case that must *not* be
flagged. The core checks are deterministic and run locally: no network
calls, no external APIs, no LLM calls.

## Reporting a false positive or a missed problem

Open an issue with the shortest fictional snippet that reproduces it,
what the tool reported, and what you expected.

**Never upload a real tender or bid document**, and do not paste real
company names, prices, or personal data into issues or pull requests.
Rename and renumber everything first.

## Suggesting a rule

Describe the document pattern, an invented example of the mistake, and
what a correct document looks like. If the rule would need to guess,
say so — rules that cannot tell "not extracted" from "missing" are
usually left as manual-check items instead.

## Documentation

`README.md` is the primary README; `README.zh-CN.md` is a Chinese
version. Update both when behaviour changes, along with
`docs/rules.md` for rule changes and `docs/cli.md` for CLI changes.
