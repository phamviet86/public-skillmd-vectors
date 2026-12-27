import json
import pathlib
import subprocess
import sys
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import run_vectors  # noqa: E402

FAKE = str(ROOT / "tests" / "fake_adapter.py")
CASES = run_vectors.load_bundle(ROOT / "vectors.json")["cases"]


def run(*mode, options=()):
    done = subprocess.run(
        [sys.executable, str(ROOT / "run_vectors.py"), "--json", *options, "--", sys.executable, FAKE, *mode],
        capture_output=True,
        timeout=120,
    )
    return done.returncode, json.loads(done.stdout) if done.stdout else None


class WholeRuns(unittest.TestCase):
    def test_perfect_adapter_agrees_everywhere(self):
        status, report = run("perfect")
        unclear = sum(c["spec"] == "unclear" for c in CASES)
        self.assertEqual(status, 0)
        self.assertEqual(report["summary"]["clear"]["agree"], len(CASES) - unclear)
        self.assertEqual(report["summary"]["unclear"]["recorded"], unclear)
        for result in report["results"]:
            self.assertNotEqual(result.get("reading"), "other", result["id"])
            self.assertNotIn("reason_note", result)

    def test_opposite_adapter_agrees_nowhere(self):
        status, report = run("opposite")
        self.assertEqual(status, 1)
        self.assertEqual(report["summary"]["clear"]["agree"], 0)

    def test_wrong_field_fails_every_valid_case(self):
        status, report = run("wrong-field")
        valid = sum(c["expected"]["verdict"] == "valid" for c in CASES)
        self.assertEqual(status, 1)
        self.assertEqual(report["summary"]["clear"]["disagree"], valid)

    def test_lenient_results_pass_only_with_the_option(self):
        recoverable = sum("lenient" in c for c in CASES)
        status, report = run("lenient")
        self.assertEqual((status, report["summary"]["clear"]["disagree"]), (1, recoverable))
        status, report = run("lenient", options=("--lenient",))
        self.assertEqual((status, report["summary"]["clear"]["disagree"], report["summary"]["clear"]["lenient"]), (0, 0, recoverable))
        # The option must not excuse an answer that is wrong in another way.
        status, report = run("opposite", options=("--lenient", "--match", "unquoted-colon"))
        self.assertEqual(status, 1)

    def test_wrong_body_fails_every_valid_case(self):
        status, report = run("wrong-body")
        valid = sum(c["expected"]["verdict"] == "valid" for c in CASES)
        self.assertEqual((status, report["summary"]["clear"]["disagree"]), (1, valid))

    def test_body_is_optional(self):
        status, _ = run("no-body")
        self.assertEqual(status, 0)

    def test_text_report(self):
        done = subprocess.run(
            [sys.executable, str(ROOT / "run_vectors.py"), "--match", "dashes", "--", sys.executable, FAKE, "wrong-field"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 1)
        self.assertIn("DISAGREE   delimiters/dashes-in-comment", done.stdout)
        self.assertIn("0 of 4 clear cases agree, 4 disagree", done.stdout)


class Readme(unittest.TestCase):
    def test_example_output_is_real(self):
        done = subprocess.run(
            [sys.executable, "run_vectors.py", "--match", "dashes", "--", sys.executable, "examples/line_parser.py"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=ROOT,
        )
        self.assertIn(done.stdout.strip(), (ROOT / "README.md").read_text(encoding="utf-8"))


class BadCommands(unittest.TestCase):
    ONE = ("--match", "delimiters/minimal")

    def outcome(self, *mode, options=()):
        status, report = run(*mode, options=(*self.ONE, *options))
        self.assertEqual(status, 1)
        return report["results"][0]["outcome"]

    def test_crash(self):
        self.assertEqual(self.outcome("crash"), "crash")

    @unittest.skipUnless(sys.platform != "win32", "POSIX signals")
    def test_killed_by_signal(self):
        self.assertEqual(self.outcome("signal"), "crash")

    def test_crash_on_an_unclear_case_still_fails(self):
        status, report = run("crash", options=("--match", "encoding/bom"))
        self.assertEqual((status, report["results"][0]["outcome"]), (1, "crash"))
        self.assertEqual((report["summary"]["clear"]["total"], report["summary"]["clear"]["crash"]), (0, 0))
        self.assertEqual((report["summary"]["unclear"]["total"], report["summary"]["unclear"]["crash"]), (1, 1))
        self.assertEqual(report["summary"]["unclear"]["recorded"], 0)

    def test_hang(self):
        for mode in ("hang", "hang-child"):
            with self.subTest(mode):
                started = time.monotonic()
                self.assertEqual(self.outcome(mode, options=("--timeout", "0.7")), "timeout")
                self.assertLess(time.monotonic() - started, 15)

    def test_bad_output(self):
        for text in (
            "",
            "not json",
            "[]",
            "{}",
            '{"verdict": "maybe"}',
            '{"verdict": "valid"}',
            '{"verdict": "valid", "fields": []}',
            '{"verdict": "valid", "fields": {}, "body": 1}',
            '{"verdict": "invalid", "reason": 1}',
            '{"verdict": "invalid"} trailing',
            '{"verdict": "valid", "fields": {"name": NaN}}',
            '{"verdict": "invalid", "message": "\xe9"}',
            '{"verdict": ["valid"]}',
            '{"verdict": "valid", "verdict": "invalid"}',
            '{"verdict": "valid", "fields": {"name": "a", "name": "a"}}',
            '{"verdict": "invalid", "message": 1e400}',
            '{"verdict": "invalid", "message": 1}',
            '{"verdict": "invalid", "extra": -1e400}',
        ):
            with self.subTest(text):
                self.assertEqual(self.outcome("raw", text), "bad-output")

    def test_command_that_does_not_read_stdin(self):
        self.assertEqual(self.outcome("no-read"), "disagree")

    def test_usage_errors(self):
        for args in ([], ["--"], ["--", "no-such-command-here"], ["--match", "zzz", "--", sys.executable], *(["--timeout", t, "--", sys.executable] for t in ("0", "-1", "inf", "nan", "1e300", "3e6"))):
            with self.subTest(args):
                done = subprocess.run([sys.executable, str(ROOT / "run_vectors.py"), *args], capture_output=True)
                self.assertEqual(done.returncode, 2)


class Comparison(unittest.TestCase):
    def test_same(self):
        yes = [("a\n", "a"), (1.0, 1), ({"a": [1, None]}, {"a": [1, None]}), (True, True), (None, None), ("   ", "   "), ("", "")]
        no = [(True, 1), (1, "1"), (0, False), (None, ""), ({"a": 1}, {}), ([1], [1, 2]), ("a b", "a  b"), ({}, []), (None, False), ("   ", ""), ("  ", " ")]
        for a, b in yes:
            self.assertTrue(run_vectors.same(a, b), (a, b))
        for a, b in no:
            self.assertFalse(run_vectors.same(a, b), (a, b))
            self.assertFalse(run_vectors.same(b, a), (b, a))

    def test_extra_known_field_is_reported_and_unknown_field_is_not(self):
        expected = {"verdict": "valid", "fields": {"name": "a", "description": "b"}}
        fields = {"name": "a", "description": "b"}
        self.assertEqual(run_vectors.differences(expected, {"verdict": "valid", "fields": {**fields, "version": 2}}), [])
        self.assertEqual(len(run_vectors.differences(expected, {"verdict": "valid", "fields": {**fields, "license": "MIT"}})), 1)

    def test_body_ignores_outer_space_and_crlf(self):
        self.assertTrue(run_vectors.same_body("a\n\nb", "\r\na\r\n\r\nb\r\n"))
        self.assertTrue(run_vectors.same_body("", "\n"))
        self.assertFalse(run_vectors.same_body("a\n\nb", "a\nb"))

    def test_empty_description_is_not_the_white_space_reading(self):
        case = next(c for c in CASES if c["id"] == "description/whitespace-only")
        for text, reading in (("   ", "literal"), ("", "other")):
            answer = {"verdict": "valid", "fields": {"name": "demo-skill", "description": text}}
            self.assertEqual(run_vectors.judge(case, answer)["reading"], reading)

    def test_unlisted_reading_is_other(self):
        case = next(c for c in CASES if c["id"] == "types/metadata-true")
        result = run_vectors.judge(case, {"verdict": "valid", "fields": {}})
        self.assertEqual((result["outcome"], result["reading"]), ("unclear", "other"))


if __name__ == "__main__":
    unittest.main()
