# Guide for coding agents

## Layout

| Path | Content |
| --- | --- |
| `cases/<group>/<id>/` | Source of truth: `SKILL.md` (exact bytes) and `case.json` |
| `schema/case.schema.json` | JSON Schema for `case.json` |
| `spec-source.json` | Version of the specifications the cases rest on |
| `vectors.json` | Generated bundle of all cases |
| `run_vectors.py` | Runner, standard library only |
| `adapters/` | Adapters with pinned libraries |
| `examples/line_parser.py` | The example used in the README |
| `tools/bundle.py` | Builds `vectors.json`; `--check` compares only |
| `tools/make_results.py` | Runs all adapters and writes `RESULTS.md`; `--check` compares only |
| `tools/check_quotes.py` | Checks the quoted rules online |
| `tests/` | Tests, `unittest` |

## Commands

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt -r adapters/requirements.txt
npm ci --prefix adapters

python3 tools/bundle.py                             # after any change in cases/
.venv/bin/python -m unittest discover -s tests      # tests, offline
.venv/bin/python tools/make_results.py              # rewrite RESULTS.md
python3 tools/check_quotes.py                       # needs network access
```

The tests need only `requirements-dev.txt`. The adapters need Python 3.11 or later and Node 22 or later.

## Rules

- Do not edit `vectors.json` or `RESULTS.md` by hand.
- Do not open and save a `SKILL.md` under `cases/` with a tool that changes line endings, tabs or trailing spaces. Write exact bytes with a script, then check them with `xxd`. `.gitattributes` turns off line ending conversion for these files.
- Never change an expected result to make an adapter pass. Change it only when the specification text supports the change.
- Keep `run_vectors.py` free of dependencies and working on Python 3.10.
- Keep the delimiter pattern in `adapters/naive.mjs` and `adapters/pyyaml_adapter.py` identical.
- Do not state how a product behaves unless this repository contains a run that shows it.
- When the README example changes, run it and paste the real output.
- Write everything in English, except text inside test cases.
