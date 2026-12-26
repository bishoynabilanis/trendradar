"""Checks for feed.xml: every video carries its real publish time, and no two videos
share a timestamp. Run: python3 tests/feed-test.py
FEED_BAD=1 collapses every video timestamp to midnight, so each check can be seen failing."""
import json, os, re, sys
from collections import Counter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BAD = os.environ.get("FEED_BAD") == "1"
SHIFT = os.environ.get("FEED_BAD") == "2"
xml = open(os.path.join(ROOT, "feed.xml"), encoding="utf8").read()
if SHIFT:  # one second off the source, so the fidelity check can be seen failing
    xml = xml.replace("2026-12-26T17:14:40+00:00", "2026-12-26T17:14:41+00:00")
if BAD:  # the old behaviour: day only, no published
    xml = re.sub(r"(<updated>)(\d{4}-\d{2}-\d{2})T[^<]+(</updated>)", r"\1\2T00:00:00Z\3", xml)
    xml = re.sub(r"<published>[^<]+</published>", "", xml)

fails, passes = [], []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    (passes if ok else fails).append(name)

entries = re.findall(r"<entry>.*?</entry>", xml, re.S)
check("feed parses into entries", len(entries) > 0)

def field(entry, name):
    m = re.search(r"<%s>([^<]+)</%s>" % (name, name), entry)
    return m.group(1) if m else ""

def link(entry):
    m = re.search(r'<link rel="alternate" href="([^"]+)"', entry)
    return m.group(1) if m else ""

videos = [e for e in entries if field(e, "id").startswith("yt:video:")]
articles = [e for e in entries if not field(e, "id").startswith("yt:video:")]
check("feed carries videos and articles", len(videos) > 0 and len(articles) > 0)

FULL = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})$")
for e in videos:
    vid = field(e, "id")
    upd = field(e, "updated")
    pub = field(e, "published")
    check(vid + " updated is a full date-time", bool(FULL.match(upd)))
    check(vid + " updated is not a bare midnight", not upd.endswith("T00:00:00Z"))
    check(vid + " carries published equal to updated", pub != "" and pub == upd)

# Source fidelity: the feed must print exactly what videos.json records, not a re-parse of it.
src = {v["id"]: v.get("ts", "") for v in json.load(open(os.path.join(ROOT, "videos.json"), encoding="utf8"))}
for e in videos:
    vid = field(e, "id").replace("yt:video:", "")
    want = src.get(vid, "")
    check(vid + " is in videos.json with a ts", bool(want))
    check(vid + " updated equals its ts", field(e, "updated") == want)
    check(vid + " published equals its ts", field(e, "published") == want)

vids_upd = [field(e, "updated") for e in videos]
dupes = [t for t, n in Counter(vids_upd).items() if n > 1]
check("no two videos share a timestamp", not dupes)

# A day is all the article source records, so two articles may share one - but the feed
# itself must not fall back to midnight for a video that knows its own time.
mid_videos = [t for t in vids_upd if t.endswith("T00:00:00Z")]
check("no video sits at midnight", not mid_videos)

feed_updated = field(xml.split("<entry>")[0], "updated")
newest = max(vids_upd + [field(e, "updated") for e in articles])
check("feed updated is the newest entry", feed_updated == newest)

# links are not part of this change: every entry still points somewhere
check("every entry keeps its link", all(link(e) for e in entries))

print("feed-test " + ("FAIL %d of %d" % (len(fails), len(fails) + len(passes)) if fails else "PASS %d checks" % len(passes)))
sys.exit(1 if fails else 0)
