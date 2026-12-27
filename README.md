# skillmd-vectors

[![test](https://github.com/phamviet86/public-skillmd-vectors/actions/workflows/test.yml/badge.svg)](https://github.com/phamviet86/public-skillmd-vectors/actions/workflows/test.yml)

Test vectors for programs that read `SKILL.md` files, the format of [Agent Skills](https://agentskills.io/specification).

It is for authors of agents, loaders, linters and registries. You run your own parser against 80 small files and see where it reads one differently from what the specification says. The cases are plain files, so they work with any language and offline. The idea follows [JSON-Schema-Test-Suite](https://github.com/json-schema-org/JSON-Schema-Test-Suite).

Why this matters: a skill that loads in one tool can be missing in another, often with no message. Public examples are [six skills that could not be reached because of an unquoted colon](https://github.com/mattpocock/skills/issues/908), [the same mistake in a plugin](https://github.com/cursor/plugins/issues/381), and [a repair step added after an audit found many frontmatter parse failures](https://github.com/openai/codex/pull/28628).

## Test your parser

You need Python 3.10 or later. The runner uses only the standard library.

1. Get the files:

   ```sh
   git clone https://github.com/phamviet86/public-skillmd-vectors.git
   cd public-skillmd-vectors
   ```

2. Write a small program that reads one JSON object from stdin, calls your parser, and prints one JSON object. [`examples/line_parser.py`](examples/line_parser.py) is a complete one to copy.

3. Run it. Put your command after `--`:

   ```sh
   python3 run_vectors.py --match dashes -- python3 examples/line_parser.py
   ```

The example parser splits the file on every `---` and each line on the first colon. This is what the runner says about it:

```text
DISAGREE   delimiters/dashes-in-block-scalar
           expected valid, got invalid ("not enough values to unpack (expected 2, got 1)")
DISAGREE   delimiters/dashes-in-comment
           expected valid, got invalid ("not enough values to unpack (expected 2, got 1)")
DISAGREE   delimiters/dashes-in-plain-value
           description: expected "Read --- separated receipts.", got "Read"
           body: expected "# Demo\n\nFollow the steps.", got " separated receipts.\n---\n# Demo\n\nFollow the steps.\n"
DISAGREE   delimiters/dashes-in-quoted-value
           description: expected "Read --- separated receipts.", got "\"Read"
           body: expected "# Demo\n\nFollow the steps.", got " separated receipts.\"\n---\n# Demo\n\nFollow the steps.\n"

0 of 4 clear cases agree, 4 disagree
0 of 0 unclear cases recorded, never counted for or against
Adapter failures in all cases: 0 crash, 0 timeout, 0 bad-output
```

Useful options:

| Option | Effect |
| --- | --- |
| `--level load` | Run only the cases about finding the frontmatter and parsing YAML. Use it when your parser does not check field rules. |
| `--level rules` | Run only the cases about field rules, such as name characters and length limits. |
| `--match TEXT`, `--tag TAG` | Run only some cases. |
| `--lenient` | Also accept the `lenient` result of a case. Use it when your loader repairs bad files on purpose. |
| `--timeout SECONDS` | Time limit for each case. The default is 10 and the maximum is 86400. |
| `--json` | Print the full report as JSON. |

The exit status is 0 when every clear case agrees, 1 when a clear case disagrees or your command crashes, hangs or prints bad JSON on any case, and 2 for a usage error.

If you prefer to write the test in your own language, read `vectors.json`. It holds every case, with the bytes of `SKILL.md` in `skill_md_base64`.

## Protocol

The runner starts your command once for each case. It writes this object to stdin and closes it:

```json
{
  "protocol": 1,
  "id": "delimiters/minimal",
  "directory": "demo-skill",
  "skill_md_base64": "LS0tCm5hbWU6IC4uLg=="
}
```

`directory` is the name of the folder the skill is stored in. The specification requires `name` to match it.

Your command prints one object to stdout and exits with status 0, also when the file is invalid:

```json
{"verdict": "valid", "fields": {"name": "demo-skill", "description": "..."}, "body": "..."}
```

```json
{"verdict": "invalid", "reason": "invalid-yaml", "message": "any text"}
```

- `fields` holds the parsed frontmatter under the names used in the file, such as `allowed-tools`.
- `body`, `reason` and `message` are optional strings. If you send a `body`, it is compared in every valid case and a wrong one is a disagreement. A `reason` outside the expected list is only a note.
- The output must be strict JSON in UTF-8. An object that repeats a member name, `NaN`, `Infinity` and numbers too large for a double are bad output.
- Return a value that JSON cannot hold as `{"$native": "date"}`, with the kind of value in place of `date`.

How answers are compared:

- Verdicts are about the value exactly as YAML gives it. Nothing is trimmed first, because the specification names no such step. So `name: "demo-skill "` is invalid.
- Returned strings may be trimmed or not: white space at their start and end is ignored. A string of only white space is the exception and equals only itself.
- In `body`, CRLF and LF line endings are the same.
- Fields that the specification does not list are ignored.
- A field that is `null` counts as absent at the top level. Inside `metadata`, `null` is a value.
- Numbers, booleans and strings are different: `1` is not `"1"`.

## How results are decided

Each case is a folder with the exact bytes of a `SKILL.md` and a `case.json`:

```text
cases/scalars/unquoted-colon/
├── SKILL.md
└── case.json
```

`case.json` says what is tested, quotes each rule it rests on with a link, and gives the expected result. Its format is in [`schema/case.schema.json`](schema/case.schema.json).

1. The [Agent Skills specification](https://agentskills.io/specification) decides first. The version used is commit [`83021e2`](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx) of its repository, read on 2026-12-27.
2. It asks for "YAML frontmatter", so [YAML 1.2.2](https://yaml.org/spec/1.2.2/) decides what is well-formed YAML.
3. When these do not settle the answer, the case is marked `"spec": "unclear"`. It lists the possible readings, and the runner reports which one your parser takes. These cases never pass or fail.
4. The [client guide](https://agentskills.io/client-implementation/adding-skills-support) on the same site gives advice for building a client. It is quoted for context and for lenient behaviour. It does not decide a result that the specification leaves open. For example, a file without a closing `---` is an unclear case.
5. `lenient` records what a forgiving loader may recover from an invalid file. It is optional and does not change the expected result.

No result is taken from what a library or product does.

Unquoted values such as `version: 1.10` or `sync: on` are unclear cases, because the specification names no YAML version or schema. One parser returns text and another returns a number or a boolean. If you write skills, put quotes around such values.

### Reason codes

| Code | Meaning |
| --- | --- |
| `invalid-encoding` | The bytes are not valid text. |
| `no-frontmatter` | The file does not start with frontmatter. |
| `unclosed-frontmatter` | The closing `---` is missing. Used only in readings of unclear cases. |
| `invalid-yaml` | The frontmatter is not well-formed YAML, or a key is repeated. |
| `not-a-mapping` | The frontmatter is YAML but not a mapping. |
| `missing-field` | `name` or `description` is absent. |
| `wrong-type` | A value has the wrong type. |
| `empty-value` | A value is empty where at least one character is required. |
| `too-long` | A value is over its length limit. |
| `bad-name` | `name` breaks a rule on characters or hyphens. |
| `name-directory-mismatch` | `name` differs from the folder name. |
| `unknown-field` | A field is not in the specification. Used only in readings of unclear cases. |

Several codes may be accepted for one case, because parsers notice the same fault at different points.

## Results

[`RESULTS.md`](RESULTS.md) shows real runs of the reference validator [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref) and of thin loaders built on PyYAML, js-yaml, yaml and gray-matter. The loaders show a typical use of a library with its default options. They do not describe any product.

skills-ref describes itself as "intended for demonstration purposes only". Several of its differences are already reported in its repository: [#633](https://github.com/agentskills/agentskills/issues/633) (`---` inside a value), [#742](https://github.com/agentskills/agentskills/issues/742) and [#743](https://github.com/agentskills/agentskills/issues/743) (`metadata` types), and [#744](https://github.com/agentskills/agentskills/issues/744) (`allowed-tools` types).

## Limits

- The cases cover the file `SKILL.md` only, not scripts, references or how an agent uses a skill.
- Agreement on every case does not prove that a parser is correct.
- The specification can change. `tools/check_quotes.py` checks that every quoted rule is still on the page it cites.
- Some results are a judgement about the text. If you disagree with one, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Related projects

- [JSON-Schema-Test-Suite](https://github.com/json-schema-org/JSON-Schema-Test-Suite): the model for this project.
- [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref): the reference validator.
- [Sagargupta16/skillcheck](https://github.com/Sagargupta16/skillcheck): checks skills you write against a set of rules.
- [agent-ecosystem/agent-skill-implementation](https://github.com/agent-ecosystem/agent-skill-implementation): studies how agent platforms load skills by running them.
- [turul-agent-skills](https://github.com/aussierobots/turul-agent-skills): a Rust crate that carries the 40 skills-ref test cases as fixtures.
- [letsloose501/sqs-skills](https://github.com/letsloose501/sqs-skills): checks the quality and security of skills.

No code or cases were copied from these projects.

## Licence

[MIT](LICENSE). The short quotes in `case.json` files come from the Agent Skills documentation ([CC BY 4.0](https://github.com/agentskills/agentskills/blob/main/docs/LICENSE)) and the YAML specification, and belong to their authors.
