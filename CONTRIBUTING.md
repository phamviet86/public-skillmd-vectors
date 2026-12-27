# Contributing

## Dispute a result

Open an issue with the case id, the result you expect, and the sentence of the [Agent Skills specification](https://agentskills.io/specification) or of [YAML 1.2.2](https://yaml.org/spec/1.2.2/) that supports it. What a product or library does is useful background, but it does not decide a result.

If both sides have a fair reading of the text, the case becomes `unclear` and lists both.

## Add a case

1. Create `cases/<group>/<id>/` with lowercase letters, digits and hyphens in both names.
2. Write `SKILL.md`. Test one thing, and keep the rest of the file as in `cases/delimiters/minimal`. Check the bytes with `xxd`, because editors change line endings, tabs and trailing spaces.
3. Write `case.json`. Copy a similar case and change it. `id` is `<group>/<id>`.
4. Choose the `level`: `load` if a plain YAML loader can get it right, `rules` if it needs a check on a field.
5. Give the expected `body` in every valid result, also in readings and in `lenient`.
6. Quote the rule in `references` word for word, with a link to its section.
7. If the text does not decide the result, set `"spec": "unclear"` and give at least two readings, each with a reason.
8. Rebuild the bundle and run the tests:

   ```sh
   python3 tools/bundle.py
   python3 -m pip install -r requirements-dev.txt
   python3 -m unittest discover -s tests
   python3 tools/check_quotes.py
   ```

9. Update `RESULTS.md` as described in [AGENTS.md](AGENTS.md), and commit it with the case.

A case needs a rule to rest on or a real question to ask. A small number of well-founded cases is better than many similar ones.

## Add an adapter

An adapter for a published library is welcome. Pin the version, use the default options, and say in the file what part of the behaviour is the adapter's own. Results of products are not accepted unless anyone can repeat the run.
