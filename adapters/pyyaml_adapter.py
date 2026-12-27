"""Thin loader on PyYAML's safe_load: split on delimiter lines, parse, return.

It checks no field rules, so run it with --level load. The delimiter code is
ours, not PyYAML's.
"""

import base64
import datetime
import json
import re
import sys

import yaml

# Same pattern as in naive.mjs.
FRONTMATTER = re.compile(r"^---\r?\n(?:([\s\S]*?)\r?\n)??---[ \t]*(?:\r?\n([\s\S]*))?$")


def native(value):
    """json.dump calls this for values JSON cannot hold."""
    if isinstance(value, (datetime.date, datetime.datetime)):
        return {"$native": "date"}
    return {"$native": type(value).__name__}


def load(raw):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        return {"verdict": "invalid", "reason": "invalid-encoding", "message": str(error)}
    match = FRONTMATTER.match(text)
    if not match:
        return {"verdict": "invalid", "reason": "no-frontmatter"}
    try:
        data = yaml.safe_load(match[1] or "")
    except yaml.YAMLError as error:
        return {"verdict": "invalid", "reason": "invalid-yaml", "message": str(error)}
    if not isinstance(data, dict):
        return {"verdict": "invalid", "reason": "not-a-mapping"}
    return {"verdict": "valid", "fields": data, "body": match[2] or ""}


if __name__ == "__main__":
    request = json.load(sys.stdin)
    json.dump(load(base64.b64decode(request["skill_md_base64"])), sys.stdout, default=native)
