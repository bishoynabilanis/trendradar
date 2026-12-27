#!/usr/bin/env python3
"""The articles block is described the same way everywhere, and never as video.

Run: python3 tests/articles-label-test.py

The home page's articles section called its 96 article cards "Each video with its
sources", while every section hub called the same kind of card "Each story with its
sources". The label now matches, and this test keeps it that way: the line under the
articles heading must be identical on the home page and on every section hub, and it
must not describe the cards as videos.

ARTICLES_LABEL_BAD=1..2 must FAIL
  (1 the home page back to "Each video", 2 the hubs changed to match the wrong line)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECTIONS = ["ai", "tech", "business", "economy", "world", "us-politics", "middle-east"]
bad = os.environ.get("ARTICLES_LABEL_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


LABEL = re.compile(r'<section id="articles"><h2>[^<]*</h2><p class="sub">([^<]*)</p>')


def label(rel):
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        return None
    m = LABEL.search(open(path, encoding="utf8").read())
    return m.group(1) if m else None


home = label("index.html")
chk(home is not None, "the home page has an articles block with a label")
if bad == "1":
    home = "Each video with its sources."

chk(home is not None and "video" not in home.lower(), "the home articles label does not call the cards videos (%s)" % home)

for slug in SECTIONS:
    hub = label(os.path.join(slug, "index.html"))
    if bad == "2":
        hub = "Each video with its sources."
    chk(hub is not None, "/%s/ has an articles block with a label" % slug)
    chk(hub == home, "/%s/ is labelled the same as the home page (%s vs %s)" % (slug, hub, home))

print("articles-label-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
