#!/usr/bin/env python3
"""A staged article has no page and no mention until its line in articles_videos.txt,
and has both once the line is there.

Run: python3 tests/staged-articles-test.py

The evergreen stock is written weeks before its slots, and every article has to stay
invisible until its video is public. The gate is articles_videos.txt, so this test
proves both directions of it - nothing for a staged slug without a line, the page with
the right video id once the line is there - and proves the build refuses to run when a
page on disk has lost its line."""
import contextlib
import io
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import generate  # noqa: E402

fails = 0
checks = 0


def chk(cond, msg):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


def with_videos(text, fn):
    """Run fn with articles_videos.txt replaced by text, then put the real file back."""
    real = generate.ART_VIDEOS_FILE
    tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf8")
    tmp.write(text)
    tmp.close()
    try:
        generate.ART_VIDEOS_FILE = tmp.name
        return fn()
    finally:
        generate.ART_VIDEOS_FILE = real
        os.unlink(tmp.name)


STAGED = sorted(generate.ART_STAGED)
SAMPLE = STAGED[0]
SAMPLE_ID = "CEGS29uwXRw"

# 1. parsing: a good line lands, a comment and a blank are ignored, a broken line stops the build.
got = with_videos("# a comment\n\n%s\t%s\n" % (SAMPLE, SAMPLE_ID), generate.art_videos)
chk(got == {SAMPLE: (SAMPLE_ID, None)}, "one valid line parses, comment and blank lines do not: %r" % (got,))

try:
    with_videos("%s  spaces-not-tab\n" % STAGED[1], generate.art_videos)
except SystemExit as e:
    broken = str(e)
else:
    broken = ""
chk(STAGED[1] in broken and "articles_videos.txt" in broken,
    "a line without a tab stops the build and names itself, instead of publishing nothing in silence")

try:
    with_videos("%s\t%s\t2027-02-30\n" % (SAMPLE, SAMPLE_ID), generate.art_videos)
except SystemExit as e:
    bad_date = str(e)
else:
    bad_date = ""
chk("2027-02-30" in bad_date, "a date column that is not a real date stops the build")

# 1b. a third column carries the date the article really went live, and wins over the plan.
got = with_videos("%s\t%s\t2027-01-09\n" % (SAMPLE, SAMPLE_ID), generate.art_videos)
chk(got == {SAMPLE: (SAMPLE_ID, "2027-01-09")}, "an optional third column carries the real publish date")
entry = {"slug": SAMPLE, "yt": ""}
chk(with_videos("%s\t%s\t2027-01-09\n" % (SAMPLE, SAMPLE_ID), lambda: generate.art_published(entry)) == "2027-01-09",
    "the real date replaces the planned one wherever the article's date is read")
chk(with_videos("", lambda: generate.art_published(entry)) == generate.ART_PUBLISHED.get(SAMPLE),
    "and without it the planned date still applies")

# 2. nothing activated: no staged article is built, whatever its date.
def built():
    return generate.articles_to_build()


chk(not [a for a, _ in with_videos("", built) if a["slug"] in generate.ART_STAGED],
    "with an empty articles_videos.txt no staged article is built")
chk(len(with_videos("", built)) == len(generate.ARTICLES) - len(STAGED),
    "every article that is not staged is still built")

# 3. one line activates exactly that article, with that video id.
one = with_videos("%s\t%s\n" % (SAMPLE, SAMPLE_ID), built)
by_slug = {a["slug"]: vid for a, vid in one}
chk(by_slug.get(SAMPLE) == SAMPLE_ID, "one line builds that article with the id from the line")
chk(sum(1 for a, _ in one if a["slug"] in generate.ART_STAGED) == 1, "and only that one")

# 3b. a staged entry that carries its own yt but no line is a mistake, not a silent skip.
try:
    with_videos("", lambda: generate.articles_to_build([{"slug": SAMPLE, "yt": SAMPLE_ID, "topic": ("tech", "Tech")}]))
except SystemExit as e:
    own = str(e)
else:
    own = ""
chk(SAMPLE in own and "articles_videos.txt" in own,
    "a staged entry with its own yt and no line stops the build instead of publishing nothing")

# 4. a page on disk whose line disappeared stops the build, and is never deleted.
def orphan_check():
    with tempfile.TemporaryDirectory() as tmp:
        page = os.path.join(tmp, "articles", SAMPLE, "index.html")
        os.makedirs(os.path.dirname(page))
        open(page, "w", encoding="utf8").write("<html>live page</html>")
        try:
            with_videos("", lambda: generate.check_staged_state(root=tmp))
        except SystemExit as e:
            msg = str(e)
        else:
            msg = ""
        still_there = os.path.isfile(page)
    return msg, still_there


msg, kept = orphan_check()
chk(SAMPLE in msg and "articles_videos.txt" in msg, "a page without its line fails the build and names the slug")
chk(kept, "the page is left alone for a person to decide, never deleted by the build")

# 5. the real repo: a staged article without a line has no page and is mentioned nowhere;
#    one whose line is in articles_videos.txt is live, and its page carries that video id.
#    Activation is the line alone, so the stock leaves ART_STAGED one slot at a time and this
#    test has to read the switch, not assume the whole stock is still dark.
live = {s: v for s, (v, _d) in generate.art_videos().items() if s in set(STAGED)}
pending = [s for s in STAGED if s not in live]
staged_pages = [s for s in pending if os.path.isfile(os.path.join(ROOT, "articles", s, "index.html"))]
chk(staged_pages == [], "no staged article without a line has a page on disk: %r" % (staged_pages,))
for slug, vid in sorted(live.items()):
    page = os.path.join(ROOT, "articles", slug, "index.html")
    chk(os.path.isfile(page), "activated staged article %s has a page" % slug)
    body = open(page, encoding="utf8", errors="ignore").read() if os.path.isfile(page) else ""
    chk(vid in body, "activated staged article %s carries its video id %s" % (slug, vid))


def mentioned(slug):
    hits = []
    for name in ("index.html", "feed.xml", "sitemap.xml"):
        path = os.path.join(ROOT, name)
        if os.path.isfile(path) and slug in open(path, encoding="utf8", errors="ignore").read():
            hits.append(name)
    for name in os.listdir(ROOT):
        path = os.path.join(ROOT, name, "index.html")
        if os.path.isfile(path) and slug in open(path, encoding="utf8", errors="ignore").read():
            hits.append(name + "/")
    return hits


leaks = {s: mentioned(s) for s in pending}
leaks = {s: h for s, h in leaks.items() if h}
chk(not leaks, "no staged slug without a line appears in the home page, the feed, the sitemap or a hub: %r" % (leaks,))

# 6. the repo itself passes the build-time state check.
try:
    generate.check_staged_state()
except SystemExit as e:
    chk(False, "check_staged_state passes on the repo: %s" % e)

print("staged-articles-test %s %d checks" % ("FAIL %d" % fails if fails else "PASS", checks))
sys.exit(1 if fails else 0)
