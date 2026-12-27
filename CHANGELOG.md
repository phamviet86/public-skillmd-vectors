# Changelog

## 0.1.1 - 2026-12-27

Corrections after a review.

Cases:

- Every valid result now has the expected body.
- `delimiters/unclosed` is unclear. Only the client guide asks for a closing delimiter.
- `name/quoted-trailing-space` is invalid, with trimming as the lenient result.
- `structure/top-level-list` and `structure/no-space-after-colon` accept only the reason `not-a-mapping`, because both are well-formed YAML.
- `bad-name` is no longer a reason in cases about other fields.

Runner:

- Repeated member names, numbers out of range and a `message` that is not a string are bad output.
- The summary keeps clear and unclear cases apart, and reports adapter failures separately. The `summary` object in the `--json` report has a new shape.
- An empty string no longer equals a string of white space.
- `--timeout` rejects `inf`, `nan` and values over 86400.

## 0.1.0 - 2026-12-27

First version.

- 80 cases: 64 with a clear result and 16 where the specification does not decide.
- JSON Schema for `case.json` and the single-file bundle `vectors.json`.
- `run_vectors.py`, a runner that tests any command over JSON on stdin and stdout.
- Adapters for skills-ref, PyYAML, js-yaml, yaml and gray-matter, with results in `RESULTS.md`.

Based on the Agent Skills specification at commit
[`83021e2`](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx)
and YAML 1.2.2.
