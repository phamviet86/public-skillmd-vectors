"""A deliberately simple SKILL.md parser, wired to the test runner."""

import base64
import json
import sys


def parse(text):
    """The parser under test: replace this with a call to yours."""
    _, front, body = text.split("---", 2)
    pairs = (line.split(":", 1) for line in front.strip().splitlines())
    return {key: value.strip() for key, value in pairs}, body


request = json.load(sys.stdin)
raw = base64.b64decode(request["skill_md_base64"])
try:
    fields, body = parse(raw.decode("utf-8"))
    answer = {"verdict": "valid", "fields": fields, "body": body}
except ValueError as error:
    answer = {"verdict": "invalid", "message": str(error)}
json.dump(answer, sys.stdout)
