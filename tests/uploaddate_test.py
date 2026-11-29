"""Run: python3 tests/uploaddate_test.py   (UPLOADDATE_BAD=1 must FAIL)
Checks every article page the generator builds has uploadDate, datePublished and dateModified in full ISO 8601 with a timezone offset."""
import os, re, sys, json, importlib.util
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
spec = importlib.util.spec_from_file_location("gen", os.path.join(root, "generate.py")); g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
if os.environ.get("UPLOADDATE_BAD"):
    g.iso_full = lambda ts, day: day
FULL = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:\d\d)")
bad = []; n = 0
def chk(ok, t):
    global n; n += 1
    if not ok: bad.append(t)
chk(FULL.fullmatch(g.iso_full(None, "2026-11-28")) is not None, "no timestamp falls back to midnight UTC with offset")
chk(g.iso_full("2026-11-28T06:38:11+00:00", "2026-11-28") == "2026-11-28T06:38:11+00:00", "a real publish time is kept")
chk(FULL.fullmatch(g.iso_full("garbage", "2026-11-28")) is not None, "an invalid timestamp is replaced")
for a in g.ARTICLES:
    page = g.build_article(a)
    for k in ("uploadDate", "datePublished", "dateModified"):
        for m in re.findall(r'"%s": ?"([^"]*)"' % k, page):
            chk(FULL.fullmatch(m) is not None, a["slug"] + " " + k + " = " + m)
print("FAIL:\n - " + "\n - ".join(bad) if bad else "PASS %d checks" % n); sys.exit(1 if bad else 0)
