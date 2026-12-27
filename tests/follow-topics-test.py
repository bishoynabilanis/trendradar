#!/usr/bin/env python3
"""The Follow page offers a way into every topic.

Run: python3 tests/follow-topics-test.py

The Follow page is where the bio links land. It listed the videos, five stories, the
roundup and the platforms - but not one link into a topic, so a reader arriving from a
bio had to go back to the homepage to pick one. This test proves the block is there,
that it lists each of the site's sections exactly once, and that every link points at a
page that actually exists.

FOLLOW_TOPICS_BAD=1..3 must FAIL
  (1 a section link dropped, 2 a section link repeated, 3 a link to a section the site
   does not have)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://bishoynabilanis.github.io/trendradar/"
SECTIONS = ["ai", "tech", "business", "economy", "world", "us-politics", "middle-east"]
ROUNDUP = "weekly-roundup"
bad = os.environ.get("FOLLOW_TOPICS_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


page = open(os.path.join(ROOT, "follow", "index.html"), encoding="utf8").read()
start, end = "<!-- follow-topics:start -->", "<!-- follow-topics:end -->"
chk(start in page and end in page, "the Follow page has the topics block markers")
block = page.split(start, 1)[1].split(end, 1)[0] if start in page and end in page else ""
links = re.findall(r'<a href="([^"]+)">([^<]+)</a>', block)

if bad == "1" and links:
    links = links[:-1]
if bad == "2" and links:
    links = links + [links[0]]
if bad == "3" and links:
    links = links + [(BASE + "science/", "Science")]

chk(len(links) > 0, "the topics block lists links (%d)" % len(links))
hrefs = [h for h, _ in links]
chk(len(hrefs) == len(set(hrefs)), "no section link is repeated (" + ", ".join(hrefs) + ")")
for slug in SECTIONS:
    want = BASE + slug + "/"
    n = hrefs.count(want)
    chk(n == 1, "the block links /%s/ exactly once (found %d)" % (slug, n))
    chk(os.path.isfile(os.path.join(ROOT, slug, "index.html")),
        "the /%s/ page the link points at exists" % slug)
    chk(any(h == want and t.strip() for h, t in links), "the /%s/ link has a label" % slug)
chk((BASE + ROUNDUP + "/") not in hrefs, "the roundup is not repeated here (it is linked just above)")
chk(page.count(BASE + ROUNDUP + "/") == 1, "the roundup is linked once on the page (%d)" % page.count(BASE + ROUNDUP + "/"))
extra = [h for h in hrefs if h not in [BASE + s + "/" for s in SECTIONS]]
chk(not extra, "the block links nothing but the site's sections (" + ", ".join(extra) + ")")

print("follow-topics-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
