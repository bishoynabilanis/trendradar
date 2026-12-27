#!/usr/bin/env python3
"""Every article page carries the site name in its <title> tag - and only there.

Run: python3 tests/article-title-test.py

The rule covers the <title> tag only. og:title and twitter:title keep the clean
headline with no suffix, because a share card already names the site through
og:site_name - the same reason the feed's entries keep it out. A page whose
og:title has no brand is correct, not a mismatch.

fit_title() used to drop " | Trend Radar AI" to keep the tag short, which left 91 of
the 96 article pages with no site name in the tab, the search result or a shared link,
while the home page, every hub and even the 404 carried it. The article pages now keep
the brand and shorten the headline instead: at most 45 characters, cut at a word
boundary, never ending on a word that points at what was dropped.

TITLE_BAD=1..3 must FAIL
  (1 a page without the brand, 2 a headline that pushed the tag past 62, 3 a title
   ending on a dangling stop word)."""
import glob
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import generate as g  # noqa: E402

# One page carries a title that was written on purpose and is longer than the rest:
# it already had the brand, so the rule leaves it exactly as it is.
PREBRANDED = {"elevenlabs-33b-valuation"}

bad = os.environ.get("TITLE_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


BRAND = " | Trend Radar AI"
TITLE = re.compile(r"<title>([^<]*)</title>")


def page_title(slug):
    path = os.path.join(ROOT, "articles", slug, "index.html")
    if not os.path.isfile(path):
        return None
    m = TITLE.search(open(path, encoding="utf8").read())
    return html.unescape(m.group(1)) if m else None


pages = sorted(glob.glob(os.path.join(ROOT, "articles", "*", "index.html")))
chk(len(pages) > 0, "the site has article pages (%d)" % len(pages))
for path in pages:
    slug = os.path.basename(os.path.dirname(path))
    t = page_title(slug)
    if t is None:
        continue
    if bad == "1" and slug == "pkg26-us-disables-ship-iran-blockade":
        t = t.replace(BRAND, "")
    if bad == "2" and slug == "pkg26-us-disables-ship-iran-blockade":
        t = t.replace(BRAND, "") + " and one more clause here" + BRAND
    if bad == "3" and slug == "pkg26-us-disables-ship-iran-blockade":
        t = "A headline that stops at the" + BRAND
    chk(t.endswith(BRAND), slug + ": the title carries the site name (" + t[:60] + ")")
    if slug not in PREBRANDED:
        chk(len(t) <= 62, slug + ": headline plus site name is 62 characters or less (" + str(len(t)) + ")")
    body = t[:-len(BRAND)] if t.endswith(BRAND) else t
    chk(body.split()[-1].lower().strip(".,:;") not in g.TITLE_STOP_WORDS,
        slug + ": the headline does not end on a dangling word (" + body.split()[-1] + ")")

for path in pages:
    slug = os.path.basename(os.path.dirname(path))
    body = open(path, encoding="utf8").read()
    m = re.search(r'<meta property="og:title" content="([^"]*)"', body)
    chk(m is not None, slug + ": the page has an og:title")
    if m:
        chk(BRAND not in html.unescape(m.group(1)), slug + ": og:title stays without the site suffix")

feed = open(os.path.join(ROOT, "feed.xml"), encoding="utf8").read()
entry_titles = re.findall(r"<entry><title>([^<]*)</title>", feed)
chk(len(entry_titles) > 0, "the feed has entries (%d)" % len(entry_titles))
chk(not [t for t in entry_titles if t.endswith(BRAND)], "no feed entry carries the page brand")

print("article-title-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
