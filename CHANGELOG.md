# Changelog

## 0.1.0 - 2026-12-27

First version.

- 80 cases: 64 with a clear result and 16 where the specification does not decide.
- JSON Schema for `case.json` and the single-file bundle `vectors.json`.
- `run_vectors.py`, a runner that tests any command over JSON on stdin and stdout.
- Adapters for skills-ref, PyYAML, js-yaml, yaml and gray-matter, with results in `RESULTS.md`.

Based on the Agent Skills specification at commit
[`83021e2`](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx)
and YAML 1.2.2.
