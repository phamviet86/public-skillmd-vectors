"""Adapter for the reference validator, skills-ref (https://pypi.org/project/skills-ref/).

It writes the case to a temporary skill directory and calls the public
functions. An exception the library does not handle ends this process, so the
runner reports it as a crash.
"""

import base64
import json
import pathlib
import re
import sys
import tempfile

from skills_ref import read_properties, validate
from skills_ref.parser import parse_frontmatter

REASONS = (
    (r"must start with YAML frontmatter", "no-frontmatter"),
    (r"not properly closed", "unclosed-frontmatter"),
    (r"must be a YAML mapping", "not-a-mapping"),
    (r"Invalid YAML", "invalid-yaml"),
    (r"Missing required field", "missing-field"),
    (r"must be a non-empty string", "empty-value"),
    (r"must be a string", "wrong-type"),
    (r"exceeds \d+ character limit", "too-long"),
    (r"must match skill name", "name-directory-mismatch"),
    (r"Unexpected fields", "unknown-field"),
    (r"^Skill name", "bad-name"),
)


def main():
    request = json.load(sys.stdin)
    raw = base64.b64decode(request["skill_md_base64"])
    with tempfile.TemporaryDirectory() as temporary:
        skill = pathlib.Path(temporary, request["directory"])
        skill.mkdir()
        (skill / "SKILL.md").write_bytes(raw)
        errors = validate(skill)
        if errors:
            reason = next((code for pattern, code in REASONS if re.search(pattern, errors[0])), "")
            answer = {"verdict": "invalid", "reason": reason, "message": "; ".join(errors)}
        else:
            _, body = parse_frontmatter((skill / "SKILL.md").read_text(encoding="utf-8"))
            answer = {"verdict": "valid", "fields": read_properties(skill).to_dict(), "body": body}
    json.dump(answer, sys.stdout)


if __name__ == "__main__":
    main()
