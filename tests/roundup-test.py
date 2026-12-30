#!/usr/bin/env python3
"""The weekly roundup page and its feed entry, checked against the site itself.

Run: python3 tests/roundup-test.py

The page lists every story published after the last roundup video, grouped by week.
This test proves the list covers the right date range, that every link points at an
article page that exists, that each story sits in its own week, and that the feed
carries the roundup as one entry dated its newest story.

ROUNDUP_BAD=1..5 must FAIL
  (1 a story dated before the window, 2 a link to a page that does not exist,
   3 the feed entry gone, 4 the feed entry dated wrong, 5 a week that does not
   start on a Monday)."""
import os
import re
import sys
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://bishoynabilanis.github.io/trendradar/"
FROM = "2026-12-05"
bad = os.environ.get("ROUNDUP_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


page_path = os.path.join(ROOT, "weekly-roundup", "index.html")
chk(os.path.isfile(page_path), "the roundup page exists")
page = open(page_path, encoding="utf8").read()
if bad == "1":
    page = page.replace('<span><time datetime="2026-12-26">2026-12-26</time> &middot;',
                        '<span><time datetime="2026-12-01">2026-12-01</time> &middot;', 1)
if bad == "2":
    page = page.replace(f'href="{BASE}articles/pkg224-sheikh-hasina-return-benapole-dec-28/"',
                        f'href="{BASE}articles/pkg999-not-a-real-page/"', 1)
if bad == "5":
    page = page.replace('<h3>Week of <time datetime="2026-12-21">2026-12-21</time></h3>',
                        '<h3>Week of <time datetime="2026-12-23">2026-12-23</time></h3>', 1)

feed_path = os.path.join(ROOT, "feed.xml")
chk(os.path.isfile(feed_path), "the feed exists")
feed = open(feed_path, encoding="utf8").read()
roundup_url = BASE + "weekly-roundup/"
entries = re.findall(r"<entry>.*?</entry>", feed, re.S)
roundup_entries = [e for e in entries if "<id>" + roundup_url + "</id>" in e]
if bad == "3":
    roundup_entries = []

# The page's own list of stories
start = page.find('id="stories"')
chk(start > 0, "the page carries the stories section")
section = page[start:] if start > 0 else ""
stories = re.findall(
    r'<a class="s" href="' + re.escape(BASE) + r'articles/([a-z0-9-]+)/"><b>([^<]*)</b>'
    r'<span><time datetime="(\d{4}-\d{2}-\d{2})">', section)
chk(len(stories) > 0, "the section lists stories (found %d)" % len(stories))
chk("since " + FROM in section, "the section names the date it starts from")

# 1. date range: after the last roundup, never in the future
today = date.today().isoformat()
chk(all(d > FROM for _, _, d in stories), "every story is newer than " + FROM)
chk(all(d <= today for _, _, d in stories), "no story is dated in the future")
dates = [d for _, _, d in stories]
chk(dates == sorted(dates, reverse=True), "stories are listed newest first")

# 2. links: every one is an article page on disk, listed once
for slug, title, d in stories:
    p = os.path.join(ROOT, "articles", slug, "index.html")
    chk(os.path.isfile(p), "story link resolves: " + slug)
    chk(bool(title.strip()), "story has a title: " + slug)
slugs = [s for s, _, _ in stories]
chk(len(set(slugs)) == len(slugs), "no story is listed twice")

# 3. weeks: Monday starts, in order, and each story sits inside its own week
weeks = re.findall(r'<h3>Week of <time datetime="(\d{4}-\d{2}-\d{2})">', section)
chk(len(weeks) > 0, "the section is grouped by week")
chk(all(date.fromisoformat(w).weekday() == 0 for w in weeks), "every week starts on a Monday")
chk(weeks == sorted(weeks, reverse=True), "weeks are listed newest first")
blocks = re.split(r'<h3>Week of <time datetime="(\d{4}-\d{2}-\d{2})">', section)[1:]
for i in range(0, len(blocks) - 1, 2):
    week = date.fromisoformat(blocks[i])
    in_week = re.findall(r'<span><time datetime="(\d{4}-\d{2}-\d{2})">', blocks[i + 1])
    chk(all(week <= date.fromisoformat(d) <= week + timedelta(days=6) for d in in_week),
        "every story in the week of %s is dated inside it" % blocks[i])

# 4. the feed: one entry, the page's own URL, dated the newest story
chk(len(roundup_entries) == 1, "the feed carries the roundup once (found %d)" % len(roundup_entries))
if roundup_entries:
    entry = roundup_entries[0]
    chk('href="' + roundup_url + '"' in entry, "the feed entry links the roundup page")
    chk("<title>Weekly AI and Tech Roundup</title>" in entry, "the feed entry carries the roundup title")
    m = re.search(r"<updated>([0-9-]{10})", entry)
    want = dates[0] if dates else FROM
    if bad == "4":
        want = FROM
    chk(m and m.group(1) == want, "the feed entry is dated the newest story it carries (%s)" % want)
    chk('href="' + BASE + 'articles/weekly-roundup/"' not in entry, "the feed entry does not point at a /articles/ path")

# 5. the sitemap knows the page was updated
sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf8").read()
m = re.search(r"<loc>" + re.escape(roundup_url) + r"</loc><lastmod>([0-9-]{10})</lastmod>", sm)
chk(bool(m), "the sitemap lists the roundup with a lastmod")
chk(m and m.group(1) == (dates[0] if dates else FROM), "the sitemap lastmod is the newest story")

print("roundup-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
