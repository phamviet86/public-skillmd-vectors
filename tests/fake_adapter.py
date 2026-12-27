"""Adapters that behave in a known way, for testing the runner.

The mode is the first argument. "perfect" looks the answer up in vectors.json,
so it says nothing about parsing. It shows that the runner accepts what the
cases expect.
"""

import json
import os
import pathlib
import subprocess
import sys
import time

BUNDLE = pathlib.Path(__file__).resolve().parent.parent / "vectors.json"


def perfect(case):
    expected = case["expected"]
    if expected["verdict"] == "unclear":
        expected = expected["readings"][0]
    if expected["verdict"] == "invalid":
        return {"verdict": "invalid", "reason": expected["reasons"][0]}
    return {k: expected[k] for k in ("verdict", "fields", "body") if k in expected}


def main():
    mode = sys.argv[1]
    if mode == "no-read":  # exits without reading stdin
        print('{"verdict": "invalid"}')
        return
    request = json.load(sys.stdin)
    if mode in ("perfect", "opposite", "wrong-field", "wrong-body", "no-body", "lenient"):
        cases = json.loads(BUNDLE.read_text(encoding="utf-8"))["cases"]
        case = next(c for c in cases if c["id"] == request["id"])
        answer = case["lenient"] if mode == "lenient" and "lenient" in case else perfect(case)
        if mode == "opposite":
            if answer["verdict"] == "valid":
                answer = {"verdict": "invalid"}
            else:
                answer = {"verdict": "valid", "fields": {}}
        elif mode == "wrong-field" and answer["verdict"] == "valid":
            answer["fields"]["description"] = "something else"
        elif mode == "wrong-body" and answer["verdict"] == "valid":
            answer["body"] = "garbage"
        elif mode == "no-body":
            answer.pop("body", None)
        json.dump(answer, sys.stdout)
    elif mode == "crash":
        sys.exit("boom")
    elif mode == "signal":
        os.abort()
    elif mode == "hang":
        time.sleep(60)
    elif mode == "hang-child":  # the child keeps stdout open
        subprocess.run([sys.executable, "-c", "import time; time.sleep(60)"])
    elif mode == "raw":
        sys.stdout.buffer.write(sys.argv[2].encode("latin-1"))


if __name__ == "__main__":
    main()
