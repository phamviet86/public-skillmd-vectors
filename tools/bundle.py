#!/usr/bin/env python3
"""Build vectors.json from cases/, or check that it is up to date (--check)."""

import base64
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def build(root=ROOT):
    source = json.loads((root / "spec-source.json").read_text(encoding="utf-8"))
    cases = []
    for path in sorted((root / "cases").glob("*/*/case.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        raw = path.with_name("SKILL.md").read_bytes()
        cases.append({**case, "skill_md_base64": base64.b64encode(raw).decode("ascii")})
    return {"format": 1, "spec_source": source, "cases": cases}


def render(bundle):
    return (json.dumps(bundle, indent=1, ensure_ascii=True) + "\n").encode("ascii")


def main():
    target = ROOT / "vectors.json"
    data = render(build())
    if sys.argv[1:] == ["--check"]:
        if not target.exists() or target.read_bytes() != data:
            print("vectors.json is out of date: run python3 tools/bundle.py", file=sys.stderr)
            return 1
        return 0
    if sys.argv[1:]:
        print("usage: bundle.py [--check]", file=sys.stderr)
        return 2
    target.write_bytes(data)
    print(f"wrote {target.name}: {len(json.loads(data)['cases'])} cases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
