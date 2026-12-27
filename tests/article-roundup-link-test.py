#!/usr/bin/env python3
"""Every article page links the weekly roundup, once, from its More-from block.

Run: python3 tests/article-roundup-link-test.py

The roundup was linked from the home page and from every section hub and from no
article at all, so a reader who arrived on a story could not reach the week it belongs
to. The link is written by the generator - in the article template, and by an
idempotent pass for the pages written by hand - so this test checks the result rather
than the code: one link per article page, in the More-from block, with the one label.

ARTICLE_LINK_BAD=1..4 must FAIL
  (1 the link gone, 2 the link twice, 3 a different label, 4 the link away from the
   More-from block)."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://bishoynabilanis.github.io/trendradar/"
URL = BASE + "weekly-roundup/"
LABEL = "The weekly roundup"
bad = os.environ.get("ARTICLE_LINK_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


pages = sorted(glob.glob(os.path.join(ROOT, "articles", "*", "index.html")))
chk(len(pages) > 0, "the site has article pages (%d)" % len(pages))

link = '<p class="more-roundup"><a href="' + URL + '">' + LABEL + "</a></p>"
for i, path in enumerate(pages):
    slug = os.path.basename(os.path.dirname(path))
    body = open(path, encoding="utf8").read()
    if bad == "1" and i == 0:
        body = body.replace(link, "", 1)
    if bad == "2" and i == 0:
        body = body.replace(link, link + link, 1)
    if bad == "3" and i == 0:
        body = body.replace(link, '<a href="' + URL + '">Roundup</a>', 1)
    if bad == "4" and i == 0:
        body = body.replace(link, "", 1).replace("</footer>", '<a href="' + URL + '">' + LABEL + "</a></footer>", 1)

    count = body.count('href="' + URL + '"')
    chk(count == 1, slug + ": links the roundup exactly once (found %d)" % count)
    chk(link in body, slug + ": the link carries the one label")
    m = re.search(r'<div class="more">[\s\S]*?</div>\n<p class="more-roundup">[\s\S]*?</p>', body)
    chk(bool(m), slug + ": the roundup paragraph follows the More-from block")
    chk(body.count(URL) == count, slug + ": the roundup url appears nowhere else")

print("article-roundup-link-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
