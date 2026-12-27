#!/usr/bin/env python3
"""The Follow page links the weekly roundup, once, right under its stories.

Run: python3 tests/follow-roundup-link-test.py

The Follow page is where the bio links land. It showed the newest five stories and gave
no way to the roundup, which now carries fifty across three weeks - and after #47 every
article page links it, so the one page that did not was the one built for followers.

FOLLOW_ROUNDUP_BAD=1..3 must FAIL
  (1 the link gone, 2 the link twice, 3 the link moved out from under the stories)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://bishoynabilanis.github.io/trendradar/"
URL = BASE + "weekly-roundup/"
LABEL = "The weekly roundup"
bad = os.environ.get("FOLLOW_ROUNDUP_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


path = os.path.join(ROOT, "follow", "index.html")
chk(os.path.isfile(path), "the follow page exists")
body = open(path, encoding="utf8").read()

link = '<p class="more-roundup"><a href="' + URL + '">' + LABEL + "</a></p>"
if bad == "1":
    body = body.replace(link, "", 1)
if bad == "2":
    body = body.replace(link, link + link, 1)
if bad == "3":
    body = body.replace(link, "", 1).replace("</footer>", link + "</footer>", 1)

count = body.count('href="' + URL + '"')
chk(count == 1, "the follow page links the roundup exactly once (found %d)" % count)
chk(link in body, "the link carries the one label")

# It sits under the stories list: after the stories markers and the list, before the
# section closes. A link that drifts into the footer or the header is a different page.
m = re.search(r'<!-- follow-stories:end -->\s*</ul>\s*<p class="more-roundup"><a href="' + re.escape(URL) + r'">' + LABEL + r"</a></p>\s*</section>", body)
chk(bool(m), "the link sits directly under the stories list")

# The stories the page lists are still there, and still dated.
stories = re.findall(r'<li><a href="' + re.escape(BASE) + r'articles/[a-z0-9-]+/"><b>[^<]*</b><span>(\d{4}-\d{2}-\d{2})</span>', body)
chk(len(stories) > 0, "the stories list is intact (%d)" % len(stories))

# The roundup it points at is a page on this site.
chk(os.path.isfile(os.path.join(ROOT, "weekly-roundup", "index.html")), "the roundup page exists")

print("follow-roundup-link-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
