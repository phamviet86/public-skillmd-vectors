#!/usr/bin/env python3
"""Check online that every quote in cases/ is still on the page it cites.

Quotation marks and white space are normalized before the comparison. The
section anchor in each URL must exist too. Needs network access, so the test
suite does not run it.
"""

import html
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARKS = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})


def plain(page):
    page = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", page)
    return squash(html.unescape(re.sub(r"<[^>]*>", "", page)))


def squash(text):
    text = re.sub(r"[\u200b\ufeff]", "", text)
    return re.sub(r"\s+", " ", text.translate(MARKS)).strip()


def main():
    wanted = {}
    for path in sorted((ROOT / "cases").glob("*/*/case.json")):
        for ref in json.loads(path.read_text(encoding="utf-8"))["references"]:
            wanted.setdefault((ref["url"], ref["quote"]), path.parent.name)
    pages, problems = {}, 0
    for (url, quote), case in sorted(wanted.items()):
        address, _, anchor = url.partition("#")
        if address not in pages:
            request = urllib.request.Request(address, headers={"User-Agent": "quote-check"})
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read().decode("utf-8")
            pages[address] = (raw, plain(raw))
        raw, text = pages[address]
        if f'id="{anchor}"' not in raw:
            problems += 1
            print(f"no anchor: {url} (case {case})")
        if squash(quote) not in text:
            problems += 1
            print(f"no quote:  {quote!r} at {url} (case {case})")
    print(f"{len(wanted)} quotes on {len(pages)} pages checked, {problems} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
