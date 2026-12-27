#!/usr/bin/env python3
"""Every article entry in the feed carries the description its own page states.

Run: python3 tests/feed-summary-test.py

The feed carried a <summary> on all thirty video entries and on none of the ninety-six
article entries, so a reader following it saw article headlines with nothing under them.
Each article entry now repeats the page's own meta description - nothing is written for
the feed - and this test proves it: the summary must equal the description of the page
the entry links, not merely exist.

FEED_SUMMARY_BAD=1..3 must FAIL
  (1 an article summary removed, 2 an article summary doubled, 3 a summary that is not
   the page's own description)."""
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://bishoynabilanis.github.io/trendradar/"
bad = os.environ.get("FEED_SUMMARY_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


feed = open(os.path.join(ROOT, "feed.xml"), encoding="utf8").read()
entries = re.findall(r"<entry>.*?</entry>", feed, re.S)
chk(len(entries) > 0, "the feed has entries (%d)" % len(entries))


def page_description(url):
    rel = url[len(BASE):].strip("/")
    path = os.path.join(ROOT, rel, "index.html") if rel else "index.html"
    if not os.path.isfile(path):
        return None
    m = re.search(r'<meta name="description" content="([^"]*)"', open(path, encoding="utf8").read())
    return clean(m.group(1)) if m else ""


articles = []
for i, e in enumerate(entries):
    m = re.search(r'<link rel="alternate" href="([^"]+)"', e)
    if not m:
        continue
    url = html.unescape(m.group(1))
    if "youtube.com" in url:
        continue
    articles.append((i, url, e))

chk(len(articles) > 0, "the feed has article entries (%d)" % len(articles))

for n, (i, url, entry) in enumerate(articles):
    slug = url.rstrip("/").rsplit("/", 1)[1]
    e = entry
    if bad == "1" and n == 0:
        e = re.sub(r"<summary>.*?</summary>", "", e, count=1, flags=re.S)
    if bad == "2" and n == 0:
        s = re.search(r"<summary>.*?</summary>", e, re.S)
        if s:
            e = e.replace(s.group(0), s.group(0) + s.group(0), 1)
    if bad == "3" and n == 0:
        s = re.search(r"<summary>.*?</summary>", e, re.S)
        if s:
            e = e.replace(s.group(0), "<summary>A summary nobody wrote.</summary>", 1)

    found = re.findall(r"<summary>(.*?)</summary>", e, re.S)
    chk(len(found) == 1, slug + ": carries exactly one summary (found %d)" % len(found))
    if len(found) != 1:
        continue
    got = clean(found[0])
    chk(bool(got), slug + ": the summary is not empty")
    chk("<" not in got and ">" not in got, slug + ": the summary is plain text")
    chk(len(got) <= 320, slug + ": the summary is a description, not the article (%d chars)" % len(got))
    want = page_description(url)
    chk(want is not None, slug + ": the page the entry links exists")
    chk(got == want, slug + ": the summary is the page's own description")

# The videos keep theirs: this change added a field, it did not replace one.
videos = [e for e in entries if "youtube.com" in e]
chk(all("<summary>" in e for e in videos), "every video entry still carries its summary (%d)" % len(videos))

print("feed-summary-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
