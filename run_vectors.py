#!/usr/bin/env python3
"""Run the SKILL.md test vectors against any command.

The command is started once per case. It gets one JSON object on stdin and
must print one JSON object on stdout. The protocol is described in README.md.

Usage:
    python3 run_vectors.py [options] -- COMMAND [ARG ...]

Exit status: 0 if every clear case agrees, 1 if any case disagrees or the
command crashes, hangs or prints bad JSON, 2 for a usage error.
"""

import argparse
import concurrent.futures
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys

PROTOCOL = 1
HERE = pathlib.Path(__file__).resolve().parent
FIELDS = ("name", "description", "license", "compatibility", "metadata", "allowed-tools")
FAILURES = ("disagree", "crash", "timeout", "bad-output")


class BadOutput(Exception):
    """The command answered, but not in the documented form."""


def _no_constant(name):
    raise ValueError(f"{name} is not JSON")


def parse_answer(stdout):
    """Turn the bytes a command printed into a checked answer."""
    try:
        answer = json.loads(stdout.decode("utf-8"), parse_constant=_no_constant)
    except (ValueError, RecursionError) as error:
        raise BadOutput(f"stdout is not one JSON object: {error}") from None
    if not isinstance(answer, dict):
        raise BadOutput("stdout is JSON but not an object")
    verdict = answer.get("verdict")
    if verdict not in ("valid", "invalid"):
        raise BadOutput('"verdict" must be "valid" or "invalid"')
    if verdict == "valid" and not isinstance(answer.get("fields"), dict):
        raise BadOutput('a valid answer needs a "fields" object')
    if not isinstance(answer.get("body", ""), str):
        raise BadOutput('"body" must be a string')
    if not isinstance(answer.get("reason", ""), str):
        raise BadOutput('"reason" must be a string')
    return answer


def same(expected, actual):
    """Compare two JSON values. Outer white space of strings is ignored, and a
    boolean never equals a number."""
    if isinstance(expected, str) and isinstance(actual, str):
        return expected.strip() == actual.strip()
    if isinstance(expected, bool) or isinstance(actual, bool):
        return expected is actual
    if isinstance(expected, dict) and isinstance(actual, dict):
        return expected.keys() == actual.keys() and all(same(v, actual[k]) for k, v in expected.items())
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(map(same, expected, actual))
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return expected == actual
    return type(expected) is type(actual) and expected == actual


def _show(value):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 80 else text[:77] + "..."


def differences(expected, answer):
    """List what differs between an expected result (or a reading) and an answer."""
    if expected["verdict"] != answer["verdict"]:
        told = answer.get("reason") or answer.get("message")
        return [f"expected {expected['verdict']}, got {answer['verdict']}" + (f" ({_show(told)})" if told else "")]
    if expected["verdict"] == "invalid":
        return []
    found = []
    for field in FIELDS:
        want, got = expected["fields"].get(field), answer["fields"].get(field)
        if not same(want, got):
            found.append(f"{field}: expected {_show(want)}, got {_show(got)}")
    if "body" in expected and "body" in answer and not same(expected["body"], answer["body"]):
        found.append(f"body: expected {_show(expected['body'])}, got {_show(answer['body'])}")
    return found


def judge(case, answer, lenient=False):
    """Compare one answer with one case and return the result record.

    With lenient, an answer equal to the optional "lenient" result of the case
    gets the outcome "lenient" instead of "disagree"."""
    expected = case["expected"]
    result = {"id": case["id"], "level": case["level"], "answer": answer}
    if case["spec"] == "unclear":
        match = next((r["id"] for r in expected["readings"] if not differences(r, answer)), None)
        return {**result, "outcome": "unclear", "reading": match or "other"}
    found = differences(expected, answer)
    result["outcome"] = "disagree" if found else "agree"
    if found and "lenient" in case and not differences(case["lenient"], answer):
        found = [*found, "this is the lenient result of the case"]
        if lenient:
            result["outcome"] = "lenient"
    if found:
        result["details"] = found
    reason = answer.get("reason")
    if not found and expected["verdict"] == "invalid" and reason and reason not in expected["reasons"]:
        result["reason_note"] = f"reason {reason!r} is not one of {expected['reasons']}"
    return result


def _kill(process):
    # The command may be a wrapper script, so stop the whole process group.
    if hasattr(os, "killpg"):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    process.kill()


def run_case(command, case, timeout, lenient=False):
    """Feed one case to a fresh process and judge what comes back."""
    request = {
        "protocol": PROTOCOL,
        "id": case["id"],
        "directory": case["directory"],
        "skill_md_base64": case["skill_md_base64"],
    }
    base = {"id": case["id"], "level": case["level"]}
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=os.name == "posix",
        )
    except OSError as error:
        return {**base, "outcome": "crash", "details": [f"could not start: {error}"]}
    try:
        stdout, stderr = process.communicate(json.dumps(request).encode() + b"\n", timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill(process)
        try:
            process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        return {**base, "outcome": "timeout", "details": [f"no answer after {timeout:g} s"]}
    if process.returncode != 0:
        last = stderr.decode("utf-8", "replace").strip().splitlines()[-1:]
        return {**base, "outcome": "crash", "details": [f"exit status {process.returncode}", *last]}
    try:
        return judge(case, parse_answer(stdout), lenient)
    except BadOutput as error:
        return {**base, "outcome": "bad-output", "details": [str(error)]}


def run_all(command, cases, timeout=10.0, jobs=4, lenient=False):
    """Run every case and return the results in the order of the cases."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(lambda case: run_case(command, case, timeout, lenient), cases))


def summarize(results):
    counts = dict.fromkeys(("agree", "lenient", "disagree", "unclear", "crash", "timeout", "bad-output"), 0)
    for result in results:
        counts[result["outcome"]] += 1
    return counts


def load_bundle(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def select(cases, level=None, pattern=None, tag=None):
    return [
        c
        for c in cases
        if (level is None or c["level"] == level)
        and (pattern is None or pattern in c["id"])
        and (tag is None or tag in c["tags"])
    ]


def _positive(kind):
    def convert(text):
        value = kind(text)
        if not value > 0:
            raise argparse.ArgumentTypeError("must be more than 0")
        return value

    return convert


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    command = []
    if "--" in argv:
        split = argv.index("--")
        argv, command = argv[:split], argv[split + 1 :]
    parser = argparse.ArgumentParser(
        usage="run_vectors.py [options] -- COMMAND [ARG ...]",
        description="Run the SKILL.md test vectors against a command.",
    )
    parser.add_argument("--bundle", default=HERE / "vectors.json", help="bundle to read (default: vectors.json)")
    parser.add_argument("--level", choices=("load", "rules"), help="run only the cases of one level")
    parser.add_argument("--match", metavar="TEXT", help="run only the cases whose id contains TEXT")
    parser.add_argument("--tag", help="run only the cases with this tag")
    parser.add_argument("--lenient", action="store_true", help="accept the lenient result of a case where it has one")
    parser.add_argument("--timeout", type=_positive(float), default=10.0, help="seconds per case (default: 10)")
    parser.add_argument("--jobs", type=_positive(int), default=4, help="cases to run at once (default: 4)")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = parser.parse_args(argv)
    if not command:
        parser.error("give the command to test after --")
    if shutil.which(command[0]) is None:
        parser.error(f"command not found: {command[0]}")
    try:
        bundle = load_bundle(args.bundle)
    except (OSError, ValueError) as error:
        parser.error(f"cannot read the bundle: {error}")
    cases = select(bundle["cases"], args.level, args.match, args.tag)
    if not cases:
        parser.error("no case matches these options")

    results = run_all(command, cases, args.timeout, args.jobs, args.lenient)
    counts = summarize(results)
    failed = any(counts[outcome] for outcome in FAILURES)
    if args.json:
        report = {"protocol": PROTOCOL, "command": command, "summary": counts, "results": results}
        print(json.dumps(report, indent=2))
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="backslashreplace")
        for r in results:
            if r["outcome"] in FAILURES:
                print(f"{r['outcome'].upper():<11}{r['id']}")
                for line in r["details"]:
                    print(f"{'':<11}{line}")
            elif r["outcome"] == "lenient":
                print(f"{'lenient':<11}{r['id']}")
            elif r["outcome"] == "unclear":
                print(f"{'unclear':<11}{r['id']}: reading {r['reading']}")
            elif "reason_note" in r:
                print(f"{'note':<11}{r['id']}: {r['reason_note']}")
        decided = len(results) - counts["unclear"]
        print(f"\n{counts['agree']} of {decided} clear cases agree; " + (f"{counts['lenient']} lenient, " if args.lenient else "") + ", ".join(f"{counts[o]} {o}" for o in FAILURES))
        print(f"{counts['unclear']} unclear cases recorded, not counted")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
