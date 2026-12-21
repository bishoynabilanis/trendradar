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
check("AI hub title is stable across lead stories", g.hub_title("ai", "AI", [{"title": "Story one"}]) == "AI News and Analysis | Trend Radar AI" and g.hub_title("ai", "AI", [{"title": "Totally different story"}]) == "AI News and Analysis | Trend Radar AI")
check("Tech hub title is stable across lead stories", g.hub_title("tech", "Tech", [{"title": "Story one"}]) == "Tech News and Analysis | Trend Radar AI" and g.hub_title("tech", "Tech", [{"title": "Totally different story"}]) == "Tech News and Analysis | Trend Radar AI")
check("Business hub title is stable across lead stories", g.hub_title("business", "Business and Markets", [{"title": "Story one"}]) == "Business and Markets News | Trend Radar AI" and g.hub_title("business", "Business and Markets", [{"title": "Totally different story"}]) == "Business and Markets News | Trend Radar AI")
check("Economy hub title is stable across lead stories", g.hub_title("economy", "Economy", [{"title": "Story one"}]) == "Economy News and Analysis | Trend Radar AI" and g.hub_title("economy", "Economy", [{"title": "Totally different story"}]) == "Economy News and Analysis | Trend Radar AI")
check("World hub title is stable across lead stories", g.hub_title("world", "World News", [{"title": "Story one"}]) == "World News and Analysis | Trend Radar AI" and g.hub_title("world", "World News", [{"title": "Totally different story"}]) == "World News and Analysis | Trend Radar AI")
check("Middle East hub title is stable across lead stories", g.hub_title("middle-east", "Middle East", [{"title": "Story one"}]) == "Middle East News and Analysis | Trend Radar AI" and g.hub_title("middle-east", "Middle East", [{"title": "Totally different story"}]) == "Middle East News and Analysis | Trend Radar AI")
check("US Politics hub title is stable across lead stories", g.hub_title("us-politics", "US Politics", [{"title": "Story one"}]) == "US Politics News and Analysis | Trend Radar AI" and g.hub_title("us-politics", "US Politics", [{"title": "Totally different story"}]) == "US Politics News and Analysis | Trend Radar AI")
check("Weekly hub title is stable across lead stories", g.hub_title("weekly-roundup", "Weekly Roundup", [{"title": "Story one"}]) == "Weekly AI and Tech Roundup | Trend Radar AI" and g.hub_title("weekly-roundup", "Weekly Roundup", [{"title": "Totally different story"}]) == "Weekly AI and Tech Roundup | Trend Radar AI")
check("Unknown hub slug keeps the story-led title", g.hub_title("future-hub", "Future Hub", [{"title": "Story one"}]).startswith("Future Hub news today:") or g.hub_title("future-hub", "Future Hub", [{"title": "Story one"}]).startswith("Future Hub:"))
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
h = g.build_article(a, {a["topic"][0]})
ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S).group(1).replace("<\\/", "</"))["@graph"]
na = [x for x in ld if x["@type"] == "NewsArticle"][0]; vo = [x for x in ld if x["@type"] == "VideoObject"][0]
check("datePublished is the article's publish date", na.get("datePublished") == "2026-11-30")
check("dateModified is the article's edit date", na.get("dateModified") == "2026-12-02")
check("VideoObject.uploadDate is the video upload time", vo.get("uploadDate") == "2026-11-29T20:15:00+00:00")
check("visible date is the publish date", '<time datetime="2026-11-30">November 30, 2026</time>' in h)
check("sitemap lastmod follows the article edit date", g.art_lastmod(a["slug"]) == "2026-12-02")
del g.ART_PUBLISHED[a["slug"]]; del g.ART_MODIFIED[a["slug"]]; del g.VIDEO_UPLOAD[a["yt"]]
h = g.build_article(a, {a["topic"][0]})
ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S).group(1).replace("<\\/", "</"))["@graph"]
na = [x for x in ld if x["@type"] == "NewsArticle"][0]; vo = [x for x in ld if x["@type"] == "VideoObject"][0]
check("unknown dates are left out, not made up", "datePublished" not in na and "dateModified" not in na and "uploadDate" not in vo and "<time" not in h)
# A page on disk states its own date, so the sitemap takes it from the page
# instead of a second hand-maintained table; only a page that states nothing is
# left without a lastmod.
check("a slug with no page and no recorded date has no sitemap lastmod", g.art_lastmod("no-such-article-slug") is None)
check("hand-made page takes its lastmod from the page itself", g.art_lastmod("elevenlabs-33b-valuation") == g.page_date("elevenlabs-33b-valuation"))
check("hand-made page states a real date", g.page_date("elevenlabs-33b-valuation") is not None)

# a package page gains the player and the VideoObject the built pages carry
import tempfile
FIX = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>T</title>
<script type="application/ld+json">{"@context": "https://schema.org", "@graph": [{"@type": "NewsArticle", "headline": "T", "description": "D", "datePublished": "2026-12-21"}]}</script>
</head><body><main><article><h1>T</h1>
<p class="note">The video for this story is publishing today on the Trend Radar AI channel.</p>
<p>Body.</p>
<h2>Sources</h2><ul></ul>
</article></main></body></html>"""
def fixture():
    d = tempfile.mkdtemp()
    p = os.path.join(d, "index.html")
    open(p, "w", encoding="utf8").write(FIX)
    return p
check("an empty or short video id is never used", all(re.fullmatch(r"[A-Za-z0-9_-]{11}", v["id"]) for v in g.package_videos().values()))
pg = fixture()
check("package page gains the player and VideoObject", g.ensure_package_video(pg, {"id": "dQw4w9WgXcQ"}))
_b = open(pg, encoding="utf8").read()
check("the player sits above Sources", '<iframe' in _b and _b.index("<iframe") < _b.index("<h2>Sources</h2>"))
check("the player is the lazy nocookie one", "youtube-nocookie.com/embed/dQw4w9WgXcQ" in _b and 'loading="lazy"' in _b)
check("VideoObject reaches @graph", "VideoObject" in json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', _b, re.S).group(1))["@graph"][1]["@type"])
check("the publishing-today line goes once the video is there", "publishing today" not in _b)
_vo = [n for n in json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', _b, re.S).group(1))["@graph"] if n["@type"] == "VideoObject"][0]
check("VideoObject carries an uploadDate from the page date", _vo.get("uploadDate") == "2026-12-21T00:00:00+00:00")
check("a second pass changes nothing", not g.ensure_package_video(pg, {"id": "dQw4w9WgXcQ"}))
# a page that already has a player from an earlier pass is topped up, not skipped
check("a duration the producer confirmed is added", g.ensure_package_video(pg, {"id": "dQw4w9WgXcQ", "duration": "PT37S"}))
_b2 = open(pg, encoding="utf8").read()
check("duration reaches @graph", '"duration": "PT37S"' in _b2)
check("the top-up is idempotent too", not g.ensure_package_video(pg, {"id": "dQw4w9WgXcQ", "duration": "PT37S"}))
check("one player only after the top-up", _b2.count("<iframe") == 1)
# Open Graph article tags: a built page states when it published and its section,
# and the package pass fills both in on a hand-made page from what it states.
_art_og = next(a for a in g.ARTICLES if a["slug"] == "pkg57-shenzhou-23-return")
_keep = g.VIDEO_UPLOAD.get(_art_og["yt"])
g.VIDEO_UPLOAD[_art_og["yt"]] = "2026-12-01T12:27:30+00:00"
_h_og = g.build_article(_art_og, {"tech", "world"})
check("a built article states its publish time", 'property="article:published_time" content="2026-12-01T12:27:30+00:00"' in _h_og)
check("a built article states its section", f'property="article:section" content="{_art_og["topic"][1]}"' in _h_og)
g.VIDEO_UPLOAD[_art_og["yt"]] = _keep
_ogdir = tempfile.mkdtemp()
os.makedirs(os.path.join(_ogdir, "articles", "p1"))
_p1 = os.path.join(_ogdir, "articles", "p1", "index.html")
open(_p1, "w", encoding="utf8").write(open(pg, encoding="utf8").read())
_root = g.ROOT
g.ROOT = _ogdir
check("a package page gains its article publish time", g.ensure_article_og() == 1)
_b3 = open(_p1, encoding="utf8").read()
check("published_time comes from the page's own video date", 'article:published_time" content="2026-12-21T00:00:00+00:00"' in _b3)
check("the article pass is idempotent", g.ensure_article_og() == 0)
g.ROOT = _root
check("feed text keeps an apostrophe literal", g.xml_escape("Iran's navy") == "Iran's navy")
check("feed text escapes an ampersand exactly once", g.xml_escape("Qwen4-Max & More") == "Qwen4-Max &amp; More")
check("a feed href escapes only what an attribute needs", g.xml_attr('https://x/?a=1&b="2"') == "https://x/?a=1&amp;b=&quot;2&quot;")
# landmarks, favicon and badge contrast
import os as _os, re as _re
_pg = g.page("https://x/", "T", "d", "H", "l", [], [], "")
_art = g.build_article(g.ARTICLES[-1], set())
# The article follows the set of hubs emitted by the same build.
science = next(a for a in g.ARTICLES if a["slug"] == "pkg57-shenzhou-23-return")
science_html = g.build_article(science, {"tech", "world"})
def breadcrumbs(h):
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S).group(1))
    return next(x["itemListElement"] for x in ld["@graph"] if x["@type"] == "BreadcrumbList")
check("Science label remains plain and the visible home link remains", f'<a href="{g.BASE}">Trend Radar AI</a> / <span>Science</span>' in science_html)
check("Science breadcrumb goes from home directly to article", [(x["position"], x["item"]) for x in breadcrumbs(science_html)] == [(1, g.BASE), (2, f"{g.BASE}articles/{science['slug']}/")])
check("a live topic keeps its visible and structured links", f'<a href="{g.BASE}world/">World News</a>' in h and breadcrumbs(h)[1]["item"] == f"{g.BASE}world/")
check("a configured but empty topic is not linked", f'{g.BASE}world/' not in _art and '<span>World News</span>' in _art and len(breadcrumbs(_art)) == 2)
check("page template has a main landmark", "<main>" in _pg and "</main>" in _pg)
check("page template declares a favicon", 'rel="icon"' in _pg)
check("article template has a main landmark and favicon", "<main>" in _art and 'rel="icon"' in _art)
check("favicon.svg exists", _os.path.exists(_os.path.join(_os.path.dirname(__file__), "..", "favicon.svg")))
def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def _ratio(a, b):
    x, y = sorted([_lum(a), _lum(b)])
    return (y + 0.05) / (x + 0.05)
_css = open(_os.path.join(_os.path.dirname(__file__), "..", "style.css")).read()
_pairs = []
for _m in _re.finditer(r"\{([^{}]*)\}", _css):
    _bg = _re.search(r"background:(#[0-9a-fA-F]{6})", _m.group(1))
    if _bg and "color:#fff" in _m.group(1): _pairs.append(_bg.group(1))
check("every white-on-colour badge is 4.5:1 or better", len(_pairs) >= 3 and all(_ratio(p, "#ffffff") >= 4.5 for p in _pairs))
check("every generated article has a recorded publish date", BAD or all(x["slug"] in g.ART_PUBLISHED or x is a for x in g.ARTICLES))
def roundup_page(slug, videos):
    return g.page(f"{g.BASE}{slug}/", "Title", "Description", "Heading", "Lead", videos, [slug], slug)

fixture = [{"id": f"vid{i}", "url": f"https://www.youtube.com/watch?v=vid{i}",
            "title": f"Video {i}", "date": "2026-12-17", "desc": ""} for i in range(6)]
for count in (2, 5, 6):
    videos = fixture[:count]
    markup = roundup_page("weekly-roundup", videos)
    check(f"Weekly roundup with {count} videos keeps Trending now only if the lists differ",
          ("<h2>Trending now</h2>" in markup) == (count > 5))
    check(f"Weekly roundup with {count} videos keeps ordered cards and original watch/subscribe targets",
          re.findall(r'<a class="v" href="([^"]+)">', markup) == [v["url"] for v in videos]
          and f'<a class="btn gh" href="{videos[0]["url"]}">Watch the latest on YouTube</a>' in markup
          and f'<a class="btn yt" href="{g.CH}?sub_confirmation=1">Subscribe on YouTube</a>' in markup)
check("Other hub retains Trending now when the lists are identical",
      "<h2>Trending now</h2>" in roundup_page("world", fixture[:2]))

sys.exit(1 if fails else 0)
