#!/usr/bin/env python3
"""The weekly roundup dates every story it lists, in a form a machine can read.

Run: python3 tests/roundup-dates-test.py

The page already showed each story's date and a "Week of" heading, but both were plain
text: no <time datetime> anywhere, and its CollectionPage node carried no date at all.
Google's byline-date guidance asks for a visible date and a structured one; a collection
page that prints fifty dates and marks none of them is the gap this closes (idea 266).

A story with no date on its page stays undated here rather than getting a guessed one.

ROUNDUP_DATES_BAD=1 must FAIL (it strips the <time> wrapper from the first card)."""
import importlib.util
import os
import re
import sys
from datetime import date

BAD = os.environ.get("ROUNDUP_DATES_BAD") == "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://bishoynabilanis.github.io/trendradar/"

spec = importlib.util.spec_from_file_location("gen", os.path.join(ROOT, "generate.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
ROUNDUP_PUBLISHED = g.ROUNDUP_PUBLISHED
ROUNDUP_FROM = g.ROUNDUP_FROM

fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


page = open(os.path.join(ROOT, "weekly-roundup", "index.html"), encoding="utf8").read()
if BAD:
    page = re.sub(r'<span><time datetime="([0-9-]+)">\1</time>', r"<span>\1", page, count=1)

card = re.escape(BASE) + r'articles/([a-z0-9-]+)/">'
cards = re.findall(r'<a class="s" href="' + card, page)
chk(len(cards) >= 40, f"the roundup lists its stories ({len(cards)})")

stamped = re.findall(r'<a class="s" href="' + card + r'.*?<time datetime="([0-9-]+)">\2</time>', page, re.S)
chk(len(stamped) == len(cards), f"every card carries its own <time datetime> ({len(stamped)} of {len(cards)})")

for slug, d in stamped:
    path = os.path.join(ROOT, "articles", slug, "index.html")
    if not os.path.isfile(path):
        chk(False, f"{slug}: the card links a page that exists")
        continue
    art = open(path, encoding="utf8").read()
    m = re.search(r'"datePublished"\s*:\s*"([0-9-]+)', art)
    if m:
        chk(m.group(1) == d, f"{slug}: the card's date is the article's own datePublished ({d} vs {m.group(1)})")
    else:
        chk(False, f"{slug}: an article without a date must not get one on the card")

weeks = re.findall(r'<h3>Week of <time datetime="([0-9-]+)">', page)
chk(len(weeks) >= 1, f"week headings are dated ({len(weeks)})")
for w in weeks:
    chk(date.fromisoformat(w).weekday() == 0, f"week of {w} starts on a Monday")

ld = re.search(r'"@type": "CollectionPage".*?\}', page, re.S)
chk(ld is not None, "the page carries a CollectionPage node")
if ld:
    chk('"dateModified"' in ld.group(0), "the CollectionPage carries dateModified")
    chk('"datePublished"' in ld.group(0), "the CollectionPage carries datePublished")
    # The publication date is the page's own first day, not the window it lists: the
    # window moves every cycle and would re-date the page's birthday each time.
    m = re.search(r'"datePublished": "([0-9-]+)"', ld.group(0))
    chk(m is not None and m.group(1) == ROUNDUP_PUBLISHED,
        f"the CollectionPage's datePublished is the page's first day ({ROUNDUP_PUBLISHED}), not the window start")
    m = re.search(r'"dateModified": "([0-9-]+)"', ld.group(0))
    newest = max((d for _s, d in stamped), default=None)
    chk(m is not None and m.group(1) == newest, f"the CollectionPage's dateModified is its newest story ({newest})")

print(f"roundup dates: {'FAIL ' + str(fails) + ' of ' + str(checks) if fails else 'ok (' + str(checks) + ' checks)'}")
sys.exit(1 if fails else 0)
