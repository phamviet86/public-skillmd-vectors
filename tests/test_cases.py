import base64
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import bundle  # noqa: E402

CASES = {p.parent.relative_to(ROOT / "cases").as_posix(): p for p in sorted((ROOT / "cases").glob("*/*/case.json"))}


def raw(case_id):
    return (ROOT / "cases" / case_id / "SKILL.md").read_bytes()


def load(case_id):
    return json.loads(CASES[case_id].read_text(encoding="utf-8"))


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout


class CaseFiles(unittest.TestCase):
    def test_every_case_matches_the_schema(self):
        import jsonschema

        schema = json.loads((ROOT / "schema/case.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        for case_id in CASES:
            with self.subTest(case_id):
                self.assertEqual([e.message for e in validator.iter_errors(load(case_id))], [])

    def test_schema_rejects_broken_cases(self):
        import jsonschema

        schema = json.loads((ROOT / "schema/case.schema.json").read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        clear, unclear = load("delimiters/minimal"), load("encoding/bom")
        one_reading = {**unclear["expected"], "readings": unclear["expected"]["readings"][:1]}
        broken = {
            "unknown reason": {**clear, "expected": {"verdict": "invalid", "reasons": ["nope"]}},
            "valid without fields": {**clear, "expected": {"verdict": "valid", "body": ""}},
            "valid without body": {**clear, "expected": {"verdict": "valid", "fields": {}}},
            "clear case with readings": {**unclear, "spec": "clear"},
            "unclear case with a verdict": {**clear, "spec": "unclear"},
            "one reading": {**unclear, "expected": one_reading},
            "no reference": {**clear, "references": []},
            "unknown key": {**clear, "extra": 1},
        }
        for name, case in broken.items():
            with self.subTest(name):
                self.assertFalse(validator.is_valid(case))

    def test_ids_are_unique_and_match_the_path(self):
        ids = [load(path_id)["id"] for path_id in CASES]
        self.assertEqual(ids, list(CASES))
        self.assertEqual(len({i.lower() for i in ids}), len(ids))

    def test_every_case_directory_is_complete(self):
        for directory in (ROOT / "cases").glob("*/*"):
            self.assertEqual(sorted(p.name for p in directory.iterdir()), ["SKILL.md", "case.json"], directory)

    def test_reasons_fit_the_input(self):
        # Well-formed YAML must not be called invalid YAML, and only a name can be a bad name.
        for case_id in ("structure/top-level-list", "structure/no-space-after-colon"):
            self.assertEqual(load(case_id)["expected"]["reasons"], ["not-a-mapping"])
        for case_id in CASES:
            expected = load(case_id)["expected"]
            for result in [expected, *expected.get("readings", [])]:
                if "bad-name" in result.get("reasons", []):
                    self.assertIn("name", case_id.split("/")[0] + case_id.split("/")[1].split("-")[0], case_id)

    def test_no_verdict_rests_on_the_client_guide_alone(self):
        guide = "https://agentskills.io/client-implementation/"
        for case_id in CASES:
            urls = [r["url"] for r in load(case_id)["references"]]
            self.assertTrue(any(not u.startswith(guide) for u in urls), case_id)
        self.assertEqual(load("delimiters/unclosed")["spec"], "unclear")
        self.assertEqual(load("name/quoted-trailing-space")["expected"]["verdict"], "invalid")

    def test_reading_ids_are_unique(self):
        for case_id in CASES:
            ids = [r["id"] for r in load(case_id)["expected"].get("readings", [])]
            self.assertEqual(len(ids), len(set(ids)), case_id)

    def test_no_two_cases_share_the_same_input(self):
        seen = {}
        for case_id in CASES:
            key = (raw(case_id), load(case_id)["directory"])
            self.assertNotIn(key, seen, f"{case_id} repeats {seen.get(key)}")
            seen[key] = case_id


class ExactBytes(unittest.TestCase):
    def test_bytes_that_editors_and_git_like_to_change(self):
        self.assertEqual(raw("delimiters/empty-file"), b"")
        self.assertTrue(raw("delimiters/close-at-eof").endswith(b"\n---"))
        self.assertTrue(raw("delimiters/leading-blank-line").startswith(b"\n---\n"))
        self.assertIn(b"\n---  \n", raw("delimiters/closing-trailing-space"))
        self.assertTrue(raw("encoding/bom").startswith(b"\xef\xbb\xbf---\n"))
        self.assertIn(b"caf\xe9 menus", raw("encoding/latin-1"))
        for case_id in ("encoding/crlf", "encoding/crlf-block-scalar"):
            data = raw(case_id)
            self.assertGreater(data.count(b"\r\n"), 4)
            self.assertEqual(data.count(b"\r\n"), data.count(b"\n"))
        self.assertIn(b"name: demo-skill   \n", raw("scalars/trailing-spaces"))
        self.assertIn(b"name:\tdemo-skill\n", raw("structure/tab-after-colon"))
        self.assertIn(b"\n\tauthor:", raw("structure/tab-indentation"))

    def test_only_the_crlf_cases_hold_a_carriage_return(self):
        with_cr = [case_id for case_id in CASES if b"\r" in raw(case_id)]
        self.assertEqual(with_cr, ["encoding/crlf", "encoding/crlf-block-scalar"])

    def test_lengths_are_what_the_cases_claim(self):
        def line(case_id, key):
            text = raw(case_id).decode("utf-8")
            return next(l for l in text.split("\n") if l.startswith(key + ": "))[len(key) + 2 :]

        self.assertEqual(len(line("name/max-length", "name")), 64)
        self.assertEqual(len(line("name/too-long", "name")), 65)
        self.assertEqual(len(line("description/max-length", "description")), 1024)
        self.assertEqual(len(line("description/too-long", "description")), 1025)
        self.assertEqual(len(line("optional/compatibility-max-length", "compatibility")), 500)
        self.assertEqual(len(line("optional/compatibility-too-long", "compatibility")), 501)
        text = line("description/max-length-multibyte", "description")
        self.assertEqual((len(text), len(text.encode("utf-16-le")) // 2, len(text.encode())), (1024, 1024, 3072))
        text = line("description/astral-length", "description")
        self.assertEqual((len(text), len(text.encode("utf-16-le")) // 2), (1024, 2048))

    @unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(), "needs a git checkout")
    def test_git_keeps_the_bytes_with_autocrlf_on(self):
        """Commit the cases to a new repository and check them out with the
        settings that change line endings."""
        with tempfile.TemporaryDirectory() as temporary:
            source, copy = pathlib.Path(temporary, "source"), pathlib.Path(temporary, "copy")
            source.mkdir()
            shutil.copytree(ROOT / "cases", source / "cases")
            shutil.copy(ROOT / ".gitattributes", source)
            crlf = ("-c", "core.autocrlf=true", "-c", "core.eol=crlf")
            git("init", "-q", cwd=source)
            git(*crlf, "add", "-A", cwd=source)
            git("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "commit", "-qm", "x", cwd=source)
            git(*crlf, "clone", "-q", str(source), str(copy), cwd=temporary)
            for case_id in CASES:
                self.assertEqual((copy / "cases" / case_id / "SKILL.md").read_bytes(), raw(case_id), case_id)

    @unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(), "needs a git checkout")
    def test_committed_blobs_equal_the_files(self):
        listed = git("ls-files", "-s", "-z", "cases").decode().split("\0")
        for entry in filter(None, listed):
            meta, path = entry.split("\t")
            if path.endswith("SKILL.md"):
                data = (ROOT / path).read_bytes()
                digest = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
                self.assertEqual(meta.split()[1], digest, path)


class Bundle(unittest.TestCase):
    def test_bundle_is_in_step_with_the_files(self):
        self.assertEqual((ROOT / "vectors.json").read_bytes(), bundle.render(bundle.build()))

    def test_bundle_decodes_to_the_same_bytes(self):
        cases = json.loads((ROOT / "vectors.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual([c["id"] for c in cases], list(CASES))
        for case in cases:
            self.assertEqual(base64.b64decode(case["skill_md_base64"], validate=True), raw(case["id"]))


if __name__ == "__main__":
    unittest.main()
