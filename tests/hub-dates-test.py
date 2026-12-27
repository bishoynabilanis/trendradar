#!/usr/bin/env python3
"""Article cards carry their date, on every hub and on the home page.

Run: python3 tests/hub-dates-test.py

The section hubs listed their stories as "Article - sources" and nothing else: /world/
showed fifty-five of them with no way to tell what was new, while the roundup cards
already carried a date. Each card now shows the article's own date - the same date the
feed and the sitemap order by - and this test proves it card by card: the date on the
card must equal the datePublished the article page states about itself.

HUB_DATES_BAD=1..3 must FAIL
  (1 a card without a date, 2 a card with someone else's date, 3 a card dated in the
   future)."""
import glob
import os
import re
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://bishoynabilanis.github.io/trendradar/"
bad = os.environ.get("HUB_DATES_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


# Three pages written by hand state no date of their own (no datePublished, no <time>):
# their card date comes from the article's recorded publish date, which the feed carries.
# They are named here so a new undated page fails instead of joining them quietly.
UNDATED = {"pkg62-warren-buffett-dies", "pkg63-turkey-f35", "pkg64-michael-caine"}


def feed_date(slug):
    """The date the feed gives this article's entry, which is what the site orders by."""
    url = BASE + "articles/" + slug + "/"
    m = re.search(r'<entry><title>[^<]*</title><link rel="alternate" href="' + re.escape(url) +
                  r'"/><id>[^<]*</id><updated>(\d{4}-\d{2}-\d{2})', feed)
    return m.group(1) if m else None


def article_date(slug):
    page = os.path.join(ROOT, "articles", slug, "index.html")
    if not os.path.isfile(page):
        return None
    body = open(page, encoding="utf8").read()
    m = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})', body)
    if not m:
        m = re.search(r'<time[^>]*datetime="(\d{4}-\d{2}-\d{2})', body)
    return m.group(1) if m else None


feed = open(os.path.join(ROOT, "feed.xml"), encoding="utf8").read()

CARD = re.compile(r'<a class="s" href="' + re.escape(BASE) + r'articles/([a-z0-9-]+)/"><b>[^<]*</b><span>([^<]*)</span></a>')
pages = ["index.html"] + [os.path.join(s, "index.html") for s in
                          ("ai", "tech", "business", "economy", "world", "us-politics", "middle-east")]
today = date.today().isoformat()
total = 0

for rel in pages:
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        continue
    body = open(path, encoding="utf8").read()
    start = body.find('id="articles"')
    if start < 0:
        continue
    block = body[start:]
    cards = CARD.findall(block)
    chk(len(cards) > 0, rel + ": lists article cards (%d)" % len(cards))
    total += len(cards)
    seen_dates = []
    for i, (slug, span) in enumerate(cards):
        span = span
        if bad == "1" and i == 0:
            span = "Article &middot; sources"
        if bad == "2" and i == 0:
            span = "2020-01-01 &middot; Article &middot; sources"
        if bad == "3" and i == 0:
            span = "2099-01-01 &middot; Article &middot; sources"
        m = re.match(r"(\d{4}-\d{2}-\d{2}) &middot; Article &middot; sources$", span)
        chk(bool(m), rel + ": card " + slug + " shows a date and the card's own label (" + span[:40] + ")")
        if not m:
            continue
        got = m.group(1)
        seen_dates.append(got)
        chk(got <= today, rel + ": card " + slug + " is not dated in the future (" + got + ")")
        want = article_date(slug)
        if want is None:
            chk(slug in UNDATED, rel + ": " + slug + " states no date of its own and is not one of the three known pages")
            want = feed_date(slug)
            chk(want is not None, rel + ": " + slug + " has a date in the feed")
        chk(got == want, rel + ": card " + slug + " shows the article's own date (" + got + " vs " + str(want) + ")")
    # The section hubs list their articles newest first, so their cards must be too. The
    # home page's Articles section is built from the ARTICLES list in its own order, which
    # is not a date order - that is a separate question from the date on the card, so it
    # is not asserted here.
    if rel != "index.html":
        chk(seen_dates == sorted(seen_dates, reverse=True), rel + ": cards are listed newest first")

chk(total > 0, "the site lists article cards at all (%d)" % total)
print("hub-dates-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
