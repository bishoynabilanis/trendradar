#!/usr/bin/env python3
"""The Follow page: it says what the rest of the site says about itself, and it is dated.

Run: python3 tests/follow-test.py

/trendradar/follow/ is where the bio links land, and it was the only page on the site
with no robots meta and the only URL in the sitemap with no lastmod. Both are now there:
the robots line every page on the site carries, and a lastmod taken from the newest thing the
page itself shows - the same lists its two blocks are built from - rather than a date
written by hand that would go stale the first time it moved.

FOLLOW_BAD=1..4 must FAIL
  (1 the robots meta gone, 2 a different robots value, 3 a sitemap date that is not
   the page's newest, 4 the sitemap date gone)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://bishoynabilanis.github.io/trendradar/"
HUB_ROBOTS = "index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
bad = os.environ.get("FOLLOW_BAD")
fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


page_path = os.path.join(ROOT, "follow", "index.html")
chk(os.path.isfile(page_path), "the follow page exists")
page = open(page_path, encoding="utf8").read()
if bad == "1":
    page = page.replace('<meta name="robots" content="' + HUB_ROBOTS + '">', "", 1)
if bad == "2":
    page = page.replace('<meta name="robots" content="' + HUB_ROBOTS + '">',
                        '<meta name="robots" content="noindex,nofollow">', 1)

robots = re.findall(r'<meta name="robots" content="([^"]*)"', page)
chk(len(robots) == 1, "the page carries exactly one robots meta (found %d)" % len(robots))
chk(robots == [HUB_ROBOTS], "its robots meta is the one every page carries (%s)" % (robots[0] if robots else "none"))
chk("noindex" not in " ".join(robots), "the page is not held out of the index")
chk('<link rel="canonical" href="' + BASE + 'follow/">' in page, "the canonical is still there")

# Every other page must say the same thing, or this test is holding one page to a
# standard the site does not keep.
hubs = ["index.html"] + [os.path.join(d, "index.html") for d in ("ai", "tech", "business", "economy", "world", "us-politics", "middle-east", "weekly-roundup")]
for h in hubs:
    p = os.path.join(ROOT, h)
    if not os.path.isfile(p):
        continue
    got = re.findall(r'<meta name="robots" content="([^"]*)"', open(p, encoding="utf8").read())
    chk(got == [HUB_ROBOTS], h + " carries the same robots meta as the follow page")

# The date the page itself shows: its newest video card and its newest story.
vids = re.findall(r'<a class="v" href="[^"]+"[^>]*>[\s\S]*?<p>(\d{4}-\d{2}-\d{2})</p>', page)
stories = re.findall(r'<li><a href="' + re.escape(BASE) + r'articles/[a-z0-9-]+/"><b>[^<]*</b><span>(\d{4}-\d{2}-\d{2})</span>', page)
chk(len(vids) > 0, "the page shows video cards with dates (%d)" % len(vids))
chk(len(stories) > 0, "the page lists stories with dates (%d)" % len(stories))
newest = max(vids + stories) if (vids or stories) else ""

sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf8").read()
blocks = re.findall(r"<url>[\s\S]*?</url>", sm)
follow = [b for b in blocks if "<loc>" + BASE + "follow/</loc>" in b]
chk(len(follow) == 1, "the sitemap lists the follow page once")
lm = re.search(r"<lastmod>([^<]+)</lastmod>", follow[0]).group(1) if follow and "<lastmod>" in follow[0] else None
if bad == "3":
    lm = "2026-12-01"
if bad == "4":
    lm = None
chk(lm is not None, "the follow page has a lastmod in the sitemap")
chk(lm == newest, "the lastmod is the newest thing the page shows (%s)" % newest)

# The other 105 urls still carry theirs: this change must not drop any.
chk(len(re.findall(r"<lastmod>", sm)) == len(blocks), "every url in the sitemap has a lastmod")

print("follow-test " + ("FAIL %d of %d" % (fails, checks) if fails else "PASS %d checks" % checks))
sys.exit(1 if fails else 0)
