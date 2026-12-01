"""Checks for generate.py: topic matching, title fitting, article dates. Run: python3 tests/seo-test.py
SEO_BAD=1 swaps in the old behaviour so each check can be seen failing."""
import os, sys, re, json, importlib.util
BAD = os.environ.get("SEO_BAD") == "1"
spec = importlib.util.spec_from_file_location("gen", os.path.join(os.path.dirname(__file__), "..", "generate.py"))
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
fails = []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok: fails.append(name)
def tp(title): return g.topics_of({"title": title})
def km(k, title): return g.kw_match(k, " " + title.lower() + " ")
if BAD:
    g.kw_match = lambda k, t: re.search(r"(?<![a-z0-9])" + re.escape(k), t) is not None
    g.art_modified = lambda a: g.ART_PUBLISHED.get(a["slug"])      # old: edit date = publish date
    g.VIDEO_UPLOAD = type("D", (dict,), {"get": lambda self, k, d=None: "2026-11-30"})()  # old: one date for everything
    g.ART_TAGS.clear()
    g.fit_title = lambda t, n=60: t[:n - 16].rsplit(" ", 1)[0] + " | Trend Radar AI" if len(t) > n else t  # old: cut and re-add brand
check("us does not match USWNT", not km("us", "USWNT qualifies for the cup"))
check("us matches the word US", km("us", "US troops move"))
check("ai does not match Air", not km("ai", "Air crash investigators visit site"))
check("ai does not match Aid", not km("ai", "Aid convoy reaches town"))
check("ai matches AI and AI-powered", km("ai", "AI labs rumor") and km("ai", "AI-powered phones"))
check("openai matches OpenAI", km("openai", "OpenAI countersues Apple"))
check("war does not match Warner", not km("war", "Warner results beat forecasts"))
check("fed does not match federal", not km("fed", "Federal court rules"))
check("long keyword still matches word start (models)", km("model", "New models released"))
check("topics_of: OpenAI story is AI", "ai" in tp("OpenAI countersues Apple"))
check("topics_of: Air crash story is not AI", "ai" not in tp("Air crash investigators visit site"))
check("topics_of: Trump tariff story is US politics", "us-politics" in tp("Trump announces new tariffs on steel imports"))
check("topics_of: Trump story is still also world", "world" in tp("Trump announces new tariffs on steel imports"))
check("topics_of: currency story is economy", "economy" in tp("Iran's currency hits new low against the dollar"))
check("topics_of: AI story is neither US politics nor economy", "us-politics" not in tp("OpenAI countersues Apple") and "economy" not in tp("OpenAI countersues Apple"))
check("hub title: US Politics uses the news prefix", g.trend_title("US Politics", [{"title": "Trump announces new tariffs on steel imports"}]).startswith("US politics news today:"))
check("hub title: Economy uses the news prefix", g.trend_title("Economy", [{"title": "Iran's currency hits new low"}]).startswith("Economy news today:"))
suf = " | Trend Radar AI"
t = g.fit_title("Magnitude 7.4 Quake Off Alaska: Tsunami Warning, No Tsunami" + suf)
check("title of 70 chars or less drops the brand and is kept whole", t == "Magnitude 7.4 Quake Off Alaska: Tsunami Warning, No Tsunami")
check("short title keeps the brand", g.fit_title("Short title" + suf) == "Short title" + suf)
long_t = g.fit_title("A" * 5 + " word " * 20 + suf)
check("title over 70 chars ends with an ellipsis, 70 chars or less", long_t.endswith("...") and len(long_t) <= 70)
check("brand is never repeated", g.fit_title("Trend Radar AI | AI, tech and world trends explained in short videos" + suf).count("Trend Radar AI") <= 1)
check("every article title tag is whole (title tag text 70 chars or less)", all(len(g.ART_TAGS.get(a["slug"], a["title"])) <= 70 for a in g.ARTICLES))
# dates: video upload, article published and article edited are three different things
a = g.ARTICLES[-1]
g.ART_PUBLISHED[a["slug"]] = "2026-11-30"; g.ART_MODIFIED[a["slug"]] = "2026-12-02"; g.VIDEO_UPLOAD[a["yt"]] = "2026-11-29T20:15:00+00:00"
h = g.build_article(a)
ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S).group(1).replace("<\\/", "</"))["@graph"]
na = [x for x in ld if x["@type"] == "NewsArticle"][0]; vo = [x for x in ld if x["@type"] == "VideoObject"][0]
check("datePublished is the article's publish date", na.get("datePublished") == "2026-11-30")
check("dateModified is the article's edit date", na.get("dateModified") == "2026-12-02")
check("VideoObject.uploadDate is the video upload time", vo.get("uploadDate") == "2026-11-29T20:15:00+00:00")
check("visible date is the publish date", '<time datetime="2026-11-30">November 30, 2026</time>' in h)
check("sitemap lastmod follows the article edit date", g.art_lastmod(a["slug"]) == "2026-12-02")
del g.ART_PUBLISHED[a["slug"]]; del g.ART_MODIFIED[a["slug"]]; del g.VIDEO_UPLOAD[a["yt"]]
h = g.build_article(a)
ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S).group(1).replace("<\\/", "</"))["@graph"]
na = [x for x in ld if x["@type"] == "NewsArticle"][0]; vo = [x for x in ld if x["@type"] == "VideoObject"][0]
check("unknown dates are left out, not made up", "datePublished" not in na and "dateModified" not in na and "uploadDate" not in vo and "<time" not in h)
check("unknown article has no sitemap lastmod", g.art_lastmod(a["slug"]) is None)
check("hand-made page has no sitemap lastmod", g.art_lastmod("elevenlabs-33b-valuation") is None)
check("every generated article has a recorded publish date", BAD or all(x["slug"] in g.ART_PUBLISHED or x is a for x in g.ARTICLES))
sys.exit(1 if fails else 0)
