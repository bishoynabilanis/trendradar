#!/usr/bin/env python3
"""Builds the Trend Radar AI site from the channel's public YouTube feed.
Keeps every video it has ever seen in videos.json, then writes the home page,
topic pages, sitemap.xml and robots.txt."""
import html, json, os, re, sys, urllib.request
from xml.sax.saxutils import escape as xml_escape


def xml_attr(value):
    """Escape a value for an XML attribute: element text never needs a quote escape,
    but a href in double quotes does, and an ampersand always does."""
    return xml_escape(str(value), {'"': "&quot;"})
from datetime import date, timedelta
from xml.etree import ElementTree

CHANNEL_ID = "UC9d29f-6iINvwI5yzrlgnnQ"
CH = "https://www.youtube.com/@TrendRadarAI"
BASE = "https://bishoynabilanis.github.io/trendradar/"

def png_size(path, default=(1200, 630)):
    """The card's real pixel size, read from its PNG header.

    ogp.me makes og:image:width and og:image:height official, and a preview that
    is told the size can lay the card out before downloading it (idea 264). The
    numbers come from the file, not from a constant, so a card that is redrawn at
    another size cannot ship a lie."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
            return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    except OSError:
        pass
    return default

# The weekly roundup is the site's recurring "come back" page. Its video list stops at
# the last roundup video; everything published after that date belongs on the page, and
# the page belongs in the feed, so a reader following the feed learns it was updated.
ROUNDUP_SLUG = "weekly-roundup"
ROUNDUP_FROM = "2026-12-05"
# The day the roundup page first went live (commit dc925e9), which is what its own
# datePublished has to say. ROUNDUP_FROM is the window the page lists - it moves every
# cycle, so using it as the publication date would re-date the page's own birthday each
# time the window slid forward (Yasser, #56).
ROUNDUP_PUBLISHED = "2026-11-25"
ROUNDUP_TITLE = "Weekly AI and Tech Roundup"
# The roundup is linked from the home page and from every section hub, and from no
# article: a reader who arrived on a story had no way to reach the week it belongs to.
ROUNDUP_LINK = f'<p class="more-roundup"><a href="{BASE}weekly-roundup/">The weekly roundup</a></p>'
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
ROOT = os.path.dirname(os.path.abspath(__file__))

# slug, nav label, page title, description, keywords (lowercase, matched on word starts)
TOPICS = [
 ("ai", "AI", "AI News and Trends in Short Videos",
  "The latest AI news explained fast: new models, labs, chips and research. Short videos from Trend Radar AI.",
  ["ai", "openai", "anthropic", "claude", "gpt", "gemini", "llm", "model", "nvidia", "deepmind", "qwen", "deepseek", "grok", "agent", "chatbot", "robot", "artificial intelligence", "machine learning", "protein"]),
 ("tech", "Tech", "Tech News Explained in Short Videos",
  "Big tech stories in plain words: software, chips, space and science. Short videos from Trend Radar AI.",
  ["tech", "apple", "microsoft", "google", "meta", "amazon", "chip", "tsmc", "samsung", "intel", "software", "app", "windows", "mac", "desktop", "outage", "cloud", "cyber", "hack", "space", "astronaut", "tiangong", "satellite", "computer", "algorithm", "quantum", "science"]),
 ("business", "Business and Markets", "Business and Market Trends in Short Videos",
  "Markets, earnings and company moves that matter, explained fast. Short videos from Trend Radar AI.",
  ["market", "stock", "nasdaq", "dow", "s&p", "kospi", "selloff", "plunge", "rally", "earnings", "ipo", "invest", "econom", "inflation", "fed", "bank", "business", "ceo", "revenue", "valuation", "bubble", "boom", "bitcoin", "crypto", "oil"]),
 ("economy", "Economy", "Economy News and Trends in Short Videos",
  "The economy in plain words: inflation, currencies, central banks and the money stories that matter. Short videos from Trend Radar AI.",
  ["economy", "economic", "inflation", "currency", "central bank", "interest rate", "recession", "gdp", "exchange rate", "devaluation", "unemployment", "imf", "oil price", "gold price", "rial", "peso", "lira", "ruble"]),
 ("world", "World News", "World News Trends in Short Videos",
  "The world stories people are talking about, in short and clear videos from Trend Radar AI.",
  ["china", "india", "pakistan", "russia", "ukraine", "europe", "eu ", "us ", "u.s.", "trump", "election", "war", "government", "world", "global", "president", "minister", "united states", "japan", "korea", "africa", "foreign"]),
 ("us-politics", "US Politics", "US Politics News in Short Videos",
  "American politics explained fast: the White House, Congress, elections and the big US policy fights. Short videos from Trend Radar AI.",
  ["us politics", "trump", "white house", "congress", "senate", "biden", "democrat", "republican", "supreme court", "capitol", "us election", "tariff", "executive order", "us president", "pentagon"]),
 ("middle-east", "Middle East", "Middle East News Trends in Short Videos",
  "Middle East headlines explained quickly: Egypt, Gulf, Iran, Israel and the region. Short videos from Trend Radar AI.",
  ["middle east", "egypt", "iran", "israel", "gaza", "saudi", "uae", "dubai", "gulf", "qatar", "iraq", "syria", "lebanon", "turkey", "yemen", "jordan", "tehran"]),
 ("weekly-roundup", "Weekly Roundup", "Weekly AI and Tech Roundup",
  "One video with the stories that mattered this week in AI, tech and the world. Weekly roundup from Trend Radar AI.",
  ["this week", "weekly", "roundup", "stories that mattered", "week in"]),
]

def trim_desc(s, n=200):
    """Cap a stored description at n chars. Cut at the last sentence end that fits,
    so a complete sentence never dangles; without one, cut at the last space and
    mark the cut with an ellipsis so nobody reads a dangling word as the ending."""
    if len(s) <= n: return s
    t = s[:n]
    ends = [i for i, c in enumerate(t) if c in ".!?" and (i + 1 == n or t[i + 1] == " ")]
    if ends and ends[-1] >= 40: return t[:ends[-1] + 1]
    return s[:n - 4].rsplit(" ", 1)[0].rstrip(" ,:;-|") + " ..."

def parse_feed(x):
    out = []
    for e in re.findall(r"<entry>.*?</entry>", x, re.S):
        vid = re.search(r"<yt:videoId>(.*?)<", e).group(1)
        title = html.unescape(re.search(r"<title>(.*?)</title>", e).group(1))
        pub_full = re.search(r"<published>(.*?)<", e).group(1)
        pub = pub_full[:10]
        url = re.search(r'<link rel="alternate" href="([^"]+)"', e)
        url = url.group(1) if url else f"https://www.youtube.com/watch?v={vid}"
        desc = re.search(r"<media:description>(.*?)</media:description>", e, re.S)
        if desc:
            # A video description may start with a "Read the full story: <url>" prefix line;
            # the real description follows on the next lines. Never store the bare link line.
            lines = [l.strip() for l in html.unescape(desc.group(1)).strip().split("\n") if l.strip()]
            lines = [l for l in lines if not l.startswith("Read the full story:")]
            desc = trim_desc(lines[0] if lines else "")
        else:
            desc = ""
        out.append({"id": vid, "title": title, "date": pub, "ts": pub_full, "url": url, "desc": desc})
    return out

def fetch_feed():
    req = urllib.request.Request(FEED, headers={"User-Agent": "Mozilla/5.0"})
    x = urllib.request.urlopen(req, timeout=30).read().decode("utf8")
    return parse_feed(x)

def load_store():
    p = os.path.join(ROOT, "videos.json")
    return json.load(open(p, encoding="utf8")) if os.path.exists(p) else []

def clean(t): return t.replace(" #Shorts", "").replace("#Shorts", "").strip()
def kind(v): return "Short" if "/shorts/" in v["url"] else "Video"

def kw_match(k, t):
    """Short keywords (4 letters or less, like ai, us, war, fed) match whole words only, so USWNT is not US and Air is not AI.
    Longer keywords match from the start of a word, so models matches model and economy matches econom."""
    end = r"(?:s|es)?(?![a-z0-9])" if len(k) <= 4 else ""
    return re.search(r"(?<![a-z0-9])" + re.escape(k) + end, t) is not None

def topics_of(v):
    t = " " + clean(v["title"]).lower() + " "
    res = []
    for slug, _, _, _, kws in TOPICS:
        for k in kws:
            if kw_match(k.strip(), t):
                res.append(slug); break
    if "5 ai stories" in t or "this week" in t: res = [s for s in res if s != "world"] + (["weekly-roundup"] if "weekly-roundup" not in res else [])
    if not res: res = ["world"]
    return res

CSS = open(os.path.join(ROOT, "style.css"), encoding="utf8").read()

def short(t, n):
    t = clean(t)
    if len(t) <= n: return t
    cut = t[:n].rsplit(" ", 1)[0]
    return cut.rstrip(" ,:;-|") + "..."

STABLE_HUB_TITLES = {
    "ai": "AI News and Analysis | Trend Radar AI",
    "tech": "Tech News and Analysis | Trend Radar AI",
    "business": "Business and Markets News | Trend Radar AI",
    "economy": "Economy News and Analysis | Trend Radar AI",
    "world": "World News and Analysis | Trend Radar AI",
    "middle-east": "Middle East News and Analysis | Trend Radar AI",
    "us-politics": "US Politics News and Analysis | Trend Radar AI",
    "weekly-roundup": "Weekly AI and Tech Roundup | Trend Radar AI",
}

def hub_title(slug, label, vs):
    if slug in STABLE_HUB_TITLES:
        return STABLE_HUB_TITLES[slug]
    return trend_title(label, vs)

def trend_title(label, vs):
    pre = {"AI": "AI news today", "Tech": "Tech news today", "Business and Markets": "Market and business news today",
           "World News": "World news today", "Middle East": "Middle East news today", "Weekly Roundup": "Weekly AI and tech roundup",
           "US Politics": "US politics news today", "Economy": "Economy news today"}.get(label, label)
    base = f"{pre}: {short(vs[0]['title'], 48)}" if vs else pre
    return base + " | Trend Radar AI"

def trend_desc(base, vs):
    heads = "; ".join(short(v["title"], 70) for v in vs[:2])
    d = f"{base} Latest: {heads}." if heads else base
    return d if len(d) <= 300 else d[:297].rsplit(" ", 1)[0] + "..."

TRENDING_LIMIT = 5

def trending_block(vs):
    items = "".join(f'<li><a href="{html.escape(v["url"])}"><span>{html.escape(clean(v["title"]))}</span><em>Watch on YouTube</em></a></li>' for v in vs[:TRENDING_LIMIT])
    return f'<section><h2>Trending now</h2><p class="sub">The newest stories we covered, newest first.</p><ol class="tr">{items}</ol></section>'

def card(v):
    t = html.escape(clean(v["title"]))
    return (f'<a class="v" href="{html.escape(v["url"])}"><div class="t" style="background-image:url(https://img.youtube.com/vi/{v["id"]}/hqdefault.jpg)"></div>'
            f'<h3>{t}</h3><p>{kind(v)} &middot; {v["date"]} &middot; <b>Watch on YouTube</b></p></a>')

def jsonld(vs, extra):
    g = list(extra)
    for v in vs:
        g.append({"@type": "VideoObject", "name": clean(v["title"]),
                  "description": v["desc"] or clean(v["title"]),
                  "thumbnailUrl": f"https://img.youtube.com/vi/{v['id']}/hqdefault.jpg",
                  "contentUrl": v["url"], "embedUrl": f"https://www.youtube.com/embed/{v['id']}",
                  "uploadDate": v.get("ts") or (v["date"] + "T00:00:00+00:00")})
    return json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False).replace("</", "<\\/")

def nav(active, slugs):
    current_page = 'aria-current="page"'
    items = [("", "Home")] + [(s, l) for s, l, *_ in TOPICS if s in slugs]
    return "".join(f'<a href="{BASE}{s + "/" if s else ""}"{" class=on " + current_page if s == active else ""}>{l}</a>' for s, l in items)

def h1_plain(h): return re.sub(r'<[^>]+>', '', h)

def fit_title(t, n=60):
    """Keeps a title tag short. Over n chars: drop the brand suffix if the title alone is 70 chars or less.
    A longer title is cut at a word boundary and ends with "...", which can drop part of a clause, so keep titles
    to 70 characters (tests/seo-test.py checks every article title)."""
    suf = " | Trend Radar AI"
    if len(t) <= n: return t
    has = t.endswith(suf)
    body = t[:-len(suf)] if has else t
    if len(body) <= 70: return body
    cut = body[:67].rsplit(" ", 1)[0].rstrip(" ,:;-|.")
    return cut + "..."

ART_BRAND = " | Trend Radar AI"
TITLE_STOP_WORDS = {"a", "an", "the", "in", "on", "at", "of", "for", "to", "with",
                    "from", "as", "by", "and", "or", "but", "its", "his", "her",
                    "their", "our", "is", "are", "was", "were", "be", "been",
                    "after", "before", "over", "into", "than", "that", "this", "s"}


def fit_article_title(t):
    """The article page's title: the headline, then the site name.

    fit_title() drops the brand to keep the tag short, which left 91 of the 96
    article pages with no site name in the tab, the search result or a shared
    link - while the home page, every hub and even the 404 carry it. Here the brand
    stays and the headline gives way: cut at a word boundary to at most 45
    characters, so headline plus brand never runs past 62."""
    t = (t or "").strip()
    if t.endswith(ART_BRAND):
        t = t[:-len(ART_BRAND)].strip()
    if len(t) <= 45:
        return t + ART_BRAND
    cut = t[:45].rsplit(" ", 1)[0]
    while True:
        trimmed = cut.rstrip(" ,:;-|.")
        words = trimmed.split()
        if len(words) > 1 and words[-1].lower() in TITLE_STOP_WORDS:
            cut = " ".join(words[:-1])
            continue
        return (trimmed or t[:45]) + ART_BRAND


def fit_desc(d, n=158):
    if len(d) <= n: return d
    return d[:n - 1].rsplit(" ", 1)[0].rstrip(" ,:;-|") + "."

def fit_words(d):
    """YouTube truncates video descriptions mid-word (~200 chars); never show a partial word."""
    d = (d or '').strip()
    if len(d) < 150 or d.endswith(('.', '!', '?', '"', ')')): return d
    w = d.rsplit(' ', 1)[0].rstrip(' ,:;-|')
    return (w + ' ...') if len(w) > 40 else d

STORY_FILTER = '''<div id="story-search" class="story-search" role="search" aria-label="{filter_label}" hidden>
<label for="story-query">Search stories on this page</label>
<input id="story-query" type="search" aria-controls="story-lists" autocomplete="off">
<p role="status" aria-atomic="true"></p>
</div>'''
STORY_FILTER_CSS = '''#main-content{scroll-margin-top:84px}.story-search{padding:16px 0 0}.story-search label{display:block;font-weight:700;margin-bottom:6px}
.story-search input{scroll-margin-top:84px;box-sizing:border-box;width:100%;max-width:30rem;padding:10px 12px;font:inherit;background:#fff;color:#050b1a;border:2px solid #94a3b8;border-radius:8px}
.story-search input:focus-visible{outline:3px solid #22d3ee;outline-offset:3px}.story-search p{margin:10px 0 0}
#story-search[hidden],#story-lists [hidden]{display:none!important}'''
STORY_FILTER_SCRIPT = '''<script>
(() => {
  const search = document.querySelector('#story-search');
  const input = search.querySelector('input');
  const status = search.querySelector('[role="status"]');
  const lists = document.querySelector('#story-lists');
  const trending = lists.querySelector('.tr').closest('section');
  const videos = lists.querySelector('.g').closest('section');
  const rows = [...lists.querySelectorAll('.tr a, .g a.v')].map(link => ({
    url: link.href,
    title: link.querySelector('span, h3').textContent.toLowerCase(),
    node: link.closest('li') || link,
    section: link.closest('section')
  }));
  const update = () => {
    const query = input.value.trim().toLowerCase();
    const matches = new Set();
    let hasTrending = false;
    let hasVideos = false;
    for (const row of rows) {
      const match = row.title.includes(query);
      row.node.hidden = !match;
      if (!match) continue;
      matches.add(row.url);
      if (row.section === trending) hasTrending = true;
      if (row.section === videos) hasVideos = true;
    }
    trending.hidden = !!query && !hasTrending;
    videos.hidden = !!query && !hasVideos;
    const n = matches.size;
    const text = n ? `${n} ${n === 1 ? 'story' : 'stories'}${query ? ' found' : ' on this page'}.` : 'No stories found.';
    if (status.textContent !== text) status.textContent = text;
  };
  input.addEventListener('input', update);
  search.hidden = false;
  update();
})();
</script>'''

def page(url, title, desc, h1, lead, vs, slugs, active, hero=False, extra_ld=None, extra_html="", desc_cap=158):
    title, desc = fit_title(title), fit_desc(desc, desc_cap)
    og_image = "tech-section.png" if active == "tech" else "index.png"
    og_w, og_h = png_size("og/" + og_image)
    crumbs = [{"@type": "ListItem", "position": 1, "name": "Trend Radar AI", "item": BASE}]
    if url != BASE: crumbs.append({"@type": "ListItem", "position": 2, "name": h1_plain(h1), "item": url})
    ld = jsonld(vs, (extra_ld or []) + [{"@type": "BreadcrumbList", "itemListElement": crumbs}])
    skip_link = '<a class="skip-link" href="#main-content">Skip to main content</a>' if active == "ai" else ""
    main_attrs = ' id="main-content" tabindex="-1"' if skip_link else ""
    skip_css = (
        ".skip-link:not(:focus){position:absolute;width:1px;height:1px;padding:0;margin:-1px;"
        "overflow:hidden;clip-path:inset(50%);white-space:nowrap}"
        ".skip-link:focus{position:fixed;inset:12px auto auto 12px;z-index:1000;"
        "padding:12px 16px;background:#fff;color:#050b1a;outline:3px solid #2563eb;outline-offset:3px}"
    ) if skip_link else ""
    filter_label = {"ai": "AI stories", "world": "World News stories"}.get(active)
    # Both lists use the same ordered source; only Trending now is capped.
    show_trending = active != "weekly-roundup" or len(vs) > TRENDING_LIMIT
    feed_link = (
        f'<p class="video-feed"><a href="{BASE}feed.xml" type="application/atom+xml">'
        'Follow videos in a feed reader (Atom)</a></p>' if url == BASE else ""
    )
    feed_css = (
        '.video-feed{margin:12px 0 0}.video-feed a{display:inline-block;color:#fff;'
        'padding:3px 0;text-underline-offset:3px}.video-feed a:focus-visible{'
        'outline:2px solid #fff;outline-offset:4px}' if feed_link else ""
    )
    share_html = ""
    if url != BASE:
        import urllib.parse as _up
        _st = _up.quote(title + ' ' + url, safe='')
        _su = _up.quote(url, safe='')
        _sh = _up.quote(title, safe='')
        share_html = ('<div style="margin:1.4em 0;padding-top:1em;border-top:1px solid #2a3a63;font-size:16px">'
                      '<b>Share this page:</b> <a href="https://wa.me/?text=' + _st + '" rel="noopener" style="margin:0 12px 0 0">WhatsApp</a>'
                      '<a href="https://x.com/intent/post?url=' + _su + '&amp;text=' + _sh + '" rel="noopener">X</a></div>')
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<link rel="alternate" type="application/atom+xml" title="Trend Radar AI: latest stories" href="{BASE}feed.xml">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website"><meta property="og:url" content="{url}"><meta property="og:site_name" content="Trend Radar AI"><meta property="og:locale" content="en_US">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{html.escape(title)}"><meta name="twitter:description" content="{html.escape(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"><meta name="theme-color" content="#050b1a">
<link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml">
<meta property="og:image" content="{BASE}og/{og_image}"><meta property="og:image:width" content="{og_w}"><meta property="og:image:height" content="{og_h}"><meta property="og:image:alt" content="{html.escape(title)}">
<script type="application/ld+json">{ld}</script>
<style>{CSS}{skip_css}{STORY_FILTER_CSS if filter_label else ""}{feed_css}</style></head><body>{skip_link}
<header{' class="hero"' if hero else ''}><div class="radar"></div><div class="w">
<div class="badge">AI first. World trends.</div>
<h1>{h1}</h1>
<p class="lead">{html.escape(lead)}</p>
<a class="btn yt" href="{CH}?sub_confirmation=1">Subscribe on YouTube</a><a class="btn gh" href="{vs[0]["url"] if vs else CH}">Watch the latest on YouTube</a>
</div></header>
<nav>{nav(active, slugs)}</nav>
<main{main_attrs}><div class="w">
{STORY_FILTER.format(filter_label=filter_label) + '<div id="story-lists">' if filter_label else ""}{trending_block(vs) if show_trending else ""}
<section><h2>{"Latest videos" if hero else "Videos"}</h2><p class="sub">Tap a card to watch on YouTube.</p>
<div class="g">
{"".join(card(v) for v in vs)}
</div></section>{"</div>" if filter_label else ""}
{extra_html}
<section><div class="cta"><h2>Never miss a trend</h2><p>{"Follow new videos as they are published." if feed_link else "New videos every day."}</p><a class="btn yt" href="{CH}?sub_confirmation=1">Subscribe free</a>{feed_link}</div></section>
{share_html}</div></main>
<a class="bar" href="{CH}?sub_confirmation=1">Subscribe to Trend Radar AI</a>
<footer>Trend Radar AI &middot; <a href="{CH}">YouTube channel</a> &middot; <a href="{BLOG_URL}">Blog</a> &middot; <a href="{BASE}follow/">Follow</a> &middot; X: <a href="https://x.com/TrendRadarAIHQ" rel="noopener">https://x.com/TrendRadarAIHQ</a></footer>
{STORY_FILTER_SCRIPT if filter_label else ""}</body></html>'''

# ---- per-video article pages: built only from each video's cleared script and sources ----
X_URL = "https://x.com/TrendRadarAIHQ"
AI_NOTE = "The script, voice and slides of the video are AI-generated. No real footage or people are shown."
ARTICLES = [
{"slug": "pkg301-cuba-havana-naval-base-strike", "yt": "sGFY4IqdnMM", "topic": ('world', 'World News'),
  "title": "32 Bombs Hit Havana Base",
  "script": ["US F-35 fighter jets bombed a Cuban naval base in the port of Havana in the early hours of 28 December, in what President Donald Trump called a \"precision strike\" on a military facility in a naval shipyard, USA Today and the BBC reported.",
   "US officials said the operation began at 02:00 EST (07:00 GMT) and was launched from outside Cuban airspace. Trump said the jets dropped 32 bombs and that all hit their intended targets, and that the strike was carried out at night to minimise the risk of casualties.",
   "According to Trump and senior administration officials, the target was a budding Cuban drone programme that threatened the United States. Cuba's President Miguel Diaz-Canel said one person had been injured in a strike he called \"limited but completely unjustified\".",
   "At an emergency meeting of the UN Security Council on 29 December, Cuba's ambassador disputed the US position, and China and Russia condemned the attack, USA Today and Kyodo reported. Trump defended the operation at a meeting with Latin American leaders at Mar-a-Lago.",
   "Sources were checked on 12:05 Dubai, 30 December 2026."],
  "sources": [("BBC", "https://www.bbc.com/news/articles/ckg55yr1yv29o"),
   ("AP", "https://apnews.com/live/cuba-us-strike-attack-trump-protests-12-29-2026"),
   ("USA Today", "https://www.usatoday.com/story/news/world/2026/12/29/us-strikes-cuba-what-to-know/93410966007/"),
   ("Kyodo News", "https://english.kyodonews.net/articles/-/95871")]},
{"slug": "pkg302-houthi-four-attacks-saudi-energy-abha", "yt": "5fs7J8UedAg", "topic": ('middle-east', 'Middle East'),
  "title": "4 Houthi Attacks on Saudi",
  "script": ["Yemen's Houthis claimed four attacks on energy facilities and an airport in Saudi Arabia, and warned that all Saudi ports along the Red Sea should be evacuated immediately, Al Jazeera and Anadolu reported.",
   "Houthi military spokesman Yahya Saree said the group targeted an energy storage facility in Najran in southern Saudi Arabia, causing a \"massive fire\", and another storage facility in Al-Madaya in south-western Jazan province, which also caught fire.",
   "The group said it also hit a Saudi Aramco pumping station east of Yanbu and Abha International Airport, alleging the airport attack disrupted air traffic, according to a statement carried by Saba, the Houthi-run news agency.",
   "There was no Saudi confirmation of the claimed attacks. Saudi Arabia's civil defence issued an all-clear in Jazan province after warning residents of a potential danger, and the Saudi-led coalition said it had destroyed facilities the Houthis used to assemble missile and drone components.",
   "Sources were checked on 12:05 Dubai, 30 December 2026."],
  "sources": [("Al Jazeera", "https://www.aljazeera.com/news/2026/12/30/yemens-houthis-claim-attacks-on-saudi-energy-sites-warn-red-sea-ports"),
   ("Anadolu Agency", "https://www.aa.com.tr/en/middle-east/yemen-s-houthis-claim-4-attacks-on-saudi-energy-facilities-airport/4175126"),
   ("Saba (Houthi-run)", "https://www.saba.ye/en/news3871811.htm")]},
{"slug": "pkg303-kyiv-strikes-before-new-year-truce", "yt": "mZwWJxc6vmA", "topic": ('world', 'World News'),
  "title": "Kyiv Hit Before New Truce",
  "script": ["Russia launched a new air attack on Kyiv shortly after midnight on 30 December, hours before a US-brokered two-day New Year truce was due to start, DW and RFE/RL reported.",
   "At least four loud explosions were heard in the city minutes after Ukraine's air force warned that ballistic missiles were heading for the capital. Mayor Vitali Klitschko said hits were recorded at two sites on the eastern bank of the Dnipro, including a social services building, and that falling drone debris hit a garage complex.",
   "At least three people were hurt in Kyiv, according to DW. In Boryspil, in the Kyiv region, at least one person was killed and another injured in a Russian strike, the head of the regional military administration, Tymur Tkachenko, said.",
   "President Volodymyr Zelensky had warned that Russia would strike before the pause. A prisoner-of-war exchange between the two countries was also scheduled, RFE/RL reported.",
   "Sources were checked on 12:05 Dubai, 30 December 2026."],
  "sources": [("DW", "https://www.dw.com/en/russia-attacks-kyiv-ahead-of-new-year-ceasefire/a-80318087"),
   ("RFE/RL", "https://www.rferl.org/a/russia-attacks-ukraine-ahead-of-ceasefire-and-pow-exchange/33930537.html"),
   ("The Guardian", "https://www.theguardian.com/world/2026/dec/30/ukraine-war-briefing-russian-air-strikes-hit-kyiv-ahead-of-new-year-ceasefire")]},
{"slug": "pkg304-hormuz-two-tankers-explosions-irgc", "yt": "2GPDSYVFD10", "topic": ('middle-east', 'Middle East'),
  "title": "2 Tankers Ablaze in Hormuz",
  "script": ["Iran's Islamic Revolutionary Guard Corps said two oil tankers exploded and caught fire in waters east and west of the Strait of Hormuz after smuggling oil through unauthorised and fabricated routes south of the waterway, IRNA and Iran International reported.",
   "One tanker exploded near the Musandam Peninsula in Oman, east of the strait, and the second caught fire west of it, according to an IRGC navy statement. The IRGC did not identify the vessels, say what caused the explosions or give details on the safety of their crews.",
   "The IRGC navy warned tanker owners, operators and shipping companies against cooperating with the United States in oil-smuggling operations through the Strait of Hormuz, saying the consequences would go beyond the site of the violation, IRNA reported.",
   "Separately, US President Donald Trump said Iran is \"desperate to make a Deal\" but is \"holding out\" because of Democratic threats of \"retribution\" once the party takes control of Congress on 3 January, Al Jazeera reported.",
   "Sources were checked on 12:05 Dubai, 30 December 2026."],
  "sources": [("IRNA", "https://www2.irna.ir/en/news/86363221/"),
   ("Iran International", "https://www.iranintl.com/en/202612300580"),
   ("Al Jazeera", "https://www.aljazeera.com/news/liveblog/2026/12/30/iran-war-live-trump-says-tehran-desperate-for-deal-yemen-fighting-rages")]},
 {"slug": "pkg26-us-disables-ship-iran-blockade", "yt": "HTWeyfD2sAk", "topic": ("middle-east", "Middle East"),
  "title": "CENTCOM: US disables ship over Iran blockade",
  "script": ["CENTCOM said Friday, November 27, a US military aircraft disabled a commercial ship Thursday, November 26, that it says tried to run the naval blockade of Iran.",
   "Precision munitions struck the stern of the Palau-flagged Pacific Archer in the Gulf of Oman, after it left Bandar Abbas. The propulsion was ultimately disabled; the civilian crew was unharmed.",
   "Times Now says the Pacific Archer is at least the fifteenth vessel disabled since blockade operations started in April.",
   "Mohammad Mokhber, an adviser to Iran's supreme leader, said, per state media, that Hormuz will not reopen and the blockade will not stay. No details.",
   "The strike details are from the CENTCOM statement; no independent confirmation, no response from the ship's owner or crew."],
  "sources": [("CENTCOM statement (Nov 27), via DVIDS", "https://www.dvidshub.net/news/580348/us-forces-disable-commercial-vessel-during-blockade-enforcement-against-iran"),
   ("Times Now", "https://www.timesnownews.com/world/middle-east/us-strikes-iran-bound-ship-gulf-of-oman-centcom-mine-strikes-strait-of-hormuz-article-156577281"),
   ("Reuters, via Arab News", "https://www.arabnews.com/middle-east/us-disables-ship-trying-to-leave-iran-as-tehran-vows-to-confront-blockade-3014303")]},
 {"slug": "pkg27-msf-gaza-clinic-strike", "yt": "8JLCMlQCEIE", "topic": ("middle-east", "Middle East"),
  "title": "MSF says Israeli strike killed two staff; army disputes",
  "script": ["Doctors Without Borders says an Israeli strike hit one of its Gaza clinics on Friday, November 27, killing two of its staff, both watchmen.",
   "MSF says the clinic was clearly marked and its location was known to the Israeli military, calling it a direct hit. MSF says the total of its staff killed in Gaza is now seventeen.",
   "The Israeli military says the two men were militants working as MSF watchmen, and says one was an artillery squad commander in Hamas's military wing.",
   "Middle East Eye reports the clinic is close to al-Shifa Hospital and that the death toll from Israeli attacks across Gaza on Friday, November 27, reached eight.",
   "MSF had not responded to the army's claim in the coverage we checked."],
  "sources": [("MSF statement", "https://prezly.msf.org.uk/msf-gaza-israeli-strike-kills-two-msf-colleagues"),
   ("Times of Israel (for the army's statement)", "https://www.timesofisrael.com/idf-says-gaza-strike-killed-two-terrorists-working-for-doctors-without-borders/"),
   ("Middle East Eye (for location and the November 27 toll)", "https://www.middleeasteye.net/live-blog/live-blog-update/doctors-without-borders-says-two-staff-killed-israeli-direct-hit-gaza")]},
 {"slug": "pkg28-ai-labs-encryption-rumors", "yt": "6UmoacLO7gs", "topic": ("ai", "AI"),
  "title": "AI labs may hold encryption 'bombshell'",
  "script": ["The Guardian reports that top computer scientists warn leading AI labs may be sitting on breakthroughs that could shake the encryption protecting banks and governments.",
   "Scott Aaronson wrote he is virtually certain, from multiple reliable sources, that AI labs are sitting on one or more cryptography bombshells, the Guardian reports.",
   "The rumors follow AI models solving decades-old math problems. No lab has announced any encryption finding, and OpenAI and Anthropic did not comment.",
   "Bank of England governor Andrew Bailey said AI companies should be cautious about releasing new models.",
   "Experts quoted by the Guardian say a breakthrough could force rapid encryption upgrades, or prove current systems safer than thought."],
  "sources": [("The Guardian (Nov 28)", "https://www.theguardian.com/technology/2026/nov/28/ai-artificial-intelligence-encryption-global-chaos"),
   ("Nature (Nov 26)", "https://www.nature.com/articles/d41586-026-03875-6"),
   ("The Independent (Nov 27)", "https://www.independent.co.uk/tech/encryption-ai-safety-security-privacy-artificial-intelligence-b3092983.html")]},
 {"slug": "pkg29-uswnt-qualifies-2027-world-cup", "yt": "u9h6geVrxtI", "topic": ("world", "World News"),
  "title": "USWNT qualifies for 2027 World Cup after 8-0 win",
  "script": ["The US women's national team has qualified for the 2027 Women's World Cup, beating El Salvador 8-0 in the Concacaf W Championship quarterfinals on Friday, November 27, AP reports.",
   "Ashley Sanchez scored a hat trick, all three goals in the first half, AP says. Concacaf says the US scored seven first-half goals, the first time it has done that since January 2012.",
   "Jamaica also clinched a World Cup berth earlier on Friday, November 27, with a 3-0 win over Costa Rica, AP reports.",
   "US Soccer says the US plays Jamaica in the semifinals on Tuesday, December 1. The tournament runs June 24 to July 25, 2027, in Brazil."],
  "sources": [("AP (Nov 28)", "https://apnews.com/article/uswnt-el-salvador-womens-world-cup-concacaf-a06a0e4c716c4e302bac79007f53ed56"),
   ("Concacaf (Nov 28)", "https://www.concacaf.com/competitions/w-championship/news/uswnt-qualifies-to-women-s-world-cup-2027"),
   ("US Soccer (Nov 28)", "https://www.ussoccer.com/stories/2026/11/uswnt/instant-recap-usa-qualifies-fifa-womens-world-cup-2027-brazil")]},
 {"slug": "pkg30-el-nino-floods-peru-ecuador", "yt": "s3skktnKpu0", "topic": ("world", "World News"),
  "title": "El Nino floods hit Peru and Ecuador",
  "script": ["Floods linked to an exceptionally strong El Nino are hitting cities in Peru and Ecuador, Al Jazeera reports, citing AFP.",
   "In Piura, northern Peru, waist-high water filled streets after about 12 hours of rain on Thursday, November 26, Al Jazeera reports. Peru's civil defense chief said about 2,000 families could be affected, according to preliminary estimates, Anadolu reports.",
   "In Ecuador, the risk management agency reported 34 deaths and 47,000 people affected on Friday, November 27, per AFP.",
   "EFE, citing the same agency on Thursday, November 26, reported 30 deaths and more than 121,000 affected since late August. The counts differ.",
   "Peru's weather service warned rain could continue for four more days, Anadolu reports."],
  "sources": [("Al Jazeera, citing AFP (Nov 28)", "https://www.aljazeera.com/news/2026/11/28/el-nino-linked-deluges-flood-cities-in-peru-ecuador"),
   ("Anadolu Agency, citing RPP (Nov 27)", "https://www.aa.com.tr/en/americas/heavy-rains-flood-homes-in-perus-piura-affecting-hundreds-of-families/4140922"),
   ("EFE via El Comercio, in Spanish (Nov 26)", "https://elcomercio.pe/mundo/latinoamerica/fenomeno-el-nino-lluvias-ligadas-al-fenomeno-climatico-ya-han-causado-30-muertos-y-mas-de-121000-afectados-en-ecuador-sngr-ultimas-noticia/")]},
 {"slug": "pkg31-hera-crater-asteroid-dimorphos", "yt": "b54tkp1prI0", "topic": ("tech", "Tech"),
  "title": "Hera finds stadium-sized crater on asteroid Dimorphos",
  "script": ["The European Space Agency says its Hera spacecraft found a stadium-sized crater on the asteroid Dimorphos, left by NASA's DART impact in 2022.",
   "ESA says the crater flattened the face DART hit and extends across the asteroid's entire width, and that Dimorphos is now tumbling chaotically.",
   "ESA also reports hundreds of previously unknown boulders, a few metres in size, orbiting the asteroid pair. Science magazine says whether they are impact debris is not yet confirmed.",
   "Science reports the boulders worry mission managers, who want to send two shoebox-sized CubeSats closer. Space.com says one carries radar to probe the interior.",
   "ESA presented the findings on Wednesday, November 25."],
  "sources": [("ESA", "https://www.esa.int/articles/about-us/directorates/operations/space-safety/hera/hera-reveals-stadium-sized-asteroid-crater-left-after-spacecraft-impact"),
   ("Science", "https://www.science.org/content/article/when-humans-walloped-asteroid-we-left-stadium-size-crater"),
   ("Space.com", "https://www.space.com/astronomy/asteroids/hera-spacecraft-gets-1st-up-close-look-at-stadium-sized-hole-punched-in-asteroid-by-nasa-dart-mission")]},
 {"slug": "pkg32-argentina-central-bank-printing-money", "yt": "Oo30DnzM2CQ", "topic": ("business", "Business and Markets"),
  "title": "Argentina bans central bank from printing money for government",
  "script": ["The Associated Press reports Argentina's Congress voted Thursday, November 26, to bar the central bank from printing money to pay the government's bills.",
   "The AP says the Chamber of Deputies approved it 141 to zero, with 99 abstentions, and the bank's \"primary and fundamental mission\" is now to preserve the peso's value.",
   "Per DPA, the bank can no longer give advances to the Finance Ministry or directly buy newly issued government bonds.",
   "The Telegraph reports October inflation was thirty-three per cent, down from more than 211 per cent in 2023, while poverty has surged.",
   "DPA says Argentina may have slipped into a technical recession, with full third-quarter figures due in mid-December."],
  "sources": [("AP", "https://apnews.com/article/javier-milei-central-bank-economy-argentina-peso-primaries-paso-e4598186ef6cbcf05ecc598788c52cec"),
   ("DPA via Yahoo Finance", "https://finance.yahoo.com/economy/policy/articles/argentina-approves-mileis-reform-restricting-074834530.html"),
   ("The Telegraph", "https://www.telegraph.co.uk/world-news/2026/11/27/milei-bans-central-bank-from-printing-money-recession/")]},
 {"slug": "pkg33-openai-countersues-apple-trade-secrets", "yt": "rQOuUd2wh-c", "topic": ("ai", "AI"),
  "title": "OpenAI countersues Apple over trade secrets",
  "script": ["Reuters reports OpenAI sued Apple on Friday, November 27, accusing it of stealing OpenAI's trade secrets, after Apple sued OpenAI over alleged employee poaching.",
   "In its California filing, OpenAI says Apple rehired a former employee who had accessed information on a new device and OpenAI's hardware roadmap, Reuters reports.",
   "Reuters says OpenAI also accuses Apple of discouraging hardware suppliers from working on future OpenAI devices.",
   "Apple told CBS News the counterclaims are \"a transparent attempt to distract from the substance of Apple's lawsuit.\"",
   "OpenAI has denied Apple's allegations, Reuters says. Apple's original case is set for trial on July 19, 2027, according to 9to5Mac."],
  "sources": [("Reuters", "https://www.reuters.com/5f374b32b07b/technology/openai-countersues-apple-stealing-trade-secrets-ft-reports-2026-11-27/"),
   ("CBS News", "https://www.cbsnews.com/news/openai-countersues-apple-trade-secrets-lawsuit/"),
   ("9to5Mac", "https://9to5mac.com/2026/11/27/openai-countersues-apple-alleging-trade-secret-theft-and-supplier-threats/")]},
 {'script': ["AP reports Pakistan's military announced on November 29, 2026 that it will send troops to help strengthen Saudi Arabia's defenses amid Houthi "
             'attacks. AP and Al Jazeera report the military said the troops will serve within Saudi territory under existing defense cooperation '
             'arrangements.',
             "Al Jazeera reports a send-off ceremony was held on November 28, attended by Pakistan's defense minister and the Saudi ambassador. Its Islamabad "
             'bureau chief said about 100 soldiers are involved.',
             'AP and Arab News report the military did not disclose troop numbers, assignments or duration.',
             'Arab News reports Pakistan has ruled out attacking the Houthis inside Yemen.'],
  'slug': 'pkg44-pakistan-troops-saudi-arabia',
  'sources': [('AP (Nov 29, 2026)', 'https://apnews.com/article/pakistan-saudi-arabia-iran-war-troops-581f201c5b710f57282ba1965c81b68a'),
              ('Al Jazeera (Nov 29, 2026)',
               'https://www.aljazeera.com/news/2026/11/29/pakistan-sends-troops-to-saudi-arabia-to-boost-defences-against-houthis'),
              ('Arab News (updated Nov 29, 2026)',
               'https://www.arabnews.com/saudi-arabia/pakistan-deploys-troops-to-saudi-arabia-amid-heightened-regional-security-concerns-3014460')],
  'title': 'Pakistan Sends Troops to Saudi Arabia, Military Says',
  'topic': ('middle-east', 'Middle East'),
  'yt': 'aXT83KTetiA'},
 {'script': ["Focus Taiwan reports that Taiwan's ruling Democratic Progressive Party (DPP) won 10 of 22 city and county races in the local elections on "
             'November 28, 2026, the Kuomintang (KMT) won 11, and an independent candidate retained one seat.',
             'The Guardian says the DPP had won five four years ago and the KMT fourteen.',
             'Focus Taiwan says the DPP flipped Taichung and held Tainan and Kaohsiung, while the KMT kept Taipei, New Taipei and Taoyuan.',
             'Focus Taiwan also says the Yunlin and Hualien results were extremely narrow. They could change if rivals request recounts.',
             "Focus Taiwan's earlier report says results are not official until the Central Election Commission confirms them, with winners due to be "
             'announced on December 4.',
             "Al Jazeera reports that China's Taiwan Affairs Office said on November 29, 2026 that changes in Taiwan's politics cannot change the direction of "
             'exchanges across the Taiwan Strait, and that Beijing will continue to advance what it calls national reunification.'],
  'slug': 'pkg43-taiwan-local-elections-dpp-kmt',
  'sources': [('Focus Taiwan (Nov 29, 2026, 12:23 a.m. Taipei)', 'https://focustaiwan.tw/politics/202611290003'),
              ('Focus Taiwan, earlier report (Nov 28, 2026)', 'https://focustaiwan.tw/politics/202611280026'),
              ('The Guardian (Nov 28-29, 2026)', 'https://www.theguardian.com/world/2026/nov/28/taiwan-ruling-party-dpp-secures-best-result-in-decade-china'),
              ('Al Jazeera (Nov 29, 2026)',
               'https://www.aljazeera.com/news/2026/11/29/china-insists-on-reunification-after-taiwan-governing-partys-poll-gains')],
  'title': 'Taiwan Local Election Results (Preliminary): DPP Takes 10 of 22 Seats, KMT 11; Confirmation Pending',
  'topic': ('world', 'World News'),
  'yt': '6n5kEY8-YnQ'},
 {'script': ["Google said on November 28, 2026 that it paused construction of a data centre in Farciennes, Belgium, after Wallonia's government said the work "
             'lacked planning permission.',
             'Google says its current works are authorized and it has appealed the refusal of a permit change to the Council of State (Brussels Times).',
             'AFP reports a court hearing in the dispute is scheduled for January.'],
  'slug': 'pkg42-google-halts-belgian-data-centre',
  'sources': [('AFP (Nov 28, 2026)', 'https://www.afp.com/en/google-halts-construction-belgian-data-centre-authorities-order'),
              ('BBC News (Nov 29, 2026)', 'https://www.bbc.com/news/articles/c9m2jz4vnmreo'),
              ('Brussels Times (Nov 28, 2026)', 'https://www.brusselstimes.com/belgium/2427596/google-insists-belgian-data-centre-works-had-been-approved/')],
  'title': 'Google Halts Belgian Data Centre Construction',
  'topic': ('tech', 'Tech'),
  'yt': 'vdRaS1mW1iw'},
 {'script': ["Peru's military announced on Friday, November 27, 2026, that eight personnel had died in an Air Force Mi-17 helicopter crash in the VRAEM region "
             "(Andina, quoting Peru's Defence Ministry; Xinhua).",
             'Xinhua says nine people were on board, and the dead were five members of the Air Force and three of the Army.',
             "Peru's Defence Ministry says the pilot was the only survivor and was evacuated to Lima for specialised treatment (Andina; BBC).",
             "The BBC says the helicopter was on a mission to evacuate an army patrol in Peru's largest coca-growing valley.",
             'Xinhua says the cause of the crash has not been made public and an investigation has been opened.'],
  'slug': 'pkg35-peru-mi17-helicopter-crash',
  'sources': [('Andina (Nov 27, 2026)',
               'https://andina.pe/agencia/noticia-ministerio-defensa-confirma-deceso-8-militares-accidente-aeronave-el-vraem-1101753.aspx'),
              ('Xinhua (Nov 27-28, 2026)', 'https://english.news.cn/20261128/507214a2992d4d3083d6031305eb4bd3/c.html'),
              ('BBC (Nov 28, 2026)', 'https://www.bbc.com/news/articles/cwp9d85mlp88o')],
  'title': 'Eight killed in Peru military helicopter crash',
  'topic': ('world', 'World News'),
  'yt': 'HiGdJqQdiNc'},
 {'script': ['The Uganda Virus Research Institute (UVRI) says it launched the first trial in Africa of an mRNA vaccine against Bundibugyo Ebola on Friday, '
             'November 27, 2026.',
             'UVRI says the Phase I trial, run with Moderna, will enroll about 224 healthy volunteers aged 1 to 65. It is the first trial of this vaccine to '
             'include children as young as one, UVRI says. An earlier trial in Canada began enrolling adults in August. Pulse Uganda reports the trial is '
             "designed to assess the vaccine's safety and immune responses. Reuters also reported the launch of the Ugandan trial (via CNBC Africa).",
             'The WHO says more than 12,000 Ebola cases and 5,900 deaths had been reported in the Democratic Republic of the Congo as of November 24, 2026 '
             '(WHO news release, November 27, 2026).',
             "AFP said on November 27 that the WHO expected testing of two experimental vaccines, including Moderna's, to begin in the Democratic Republic of "
             'the Congo on November 30. As of 09:40 on November 30, no WHO or major-outlet report confirming that testing has started was found.'],
  'slug': 'pkg34-uganda-mrna-ebola-vaccine-trial',
  'sources': [('Uganda Virus Research Institute (Nov 27, 2026)',
               'https://www.uvri.go.ug/news/africas-first-mrna-phase-i-bundibugyo-ebolavirus-vaccine-trial-launched-uganda-virus-research'),
              ('WHO (Nov 27, 2026)',
               'https://www.who.int/news/item/27-11-2026-who-issues-updated-ebola-response-recommendations--calling-for-improved-security-and-accelerated-research'),
              ('AFP (Nov 27, 2026)', 'https://www.afp.com/en/mrna-ebola-vaccine-trial-launched-uganda'),
              ('Reuters via CNBC Africa', 'https://www.cnbcafrica.com/2026/uganda-launches-africas-first-trial-of-an-mrna-bundibugyo-ebola-vaccine'),
              ('Pulse Uganda (Nov 29, 2026)', 'https://www.pulse.ug/story/uganda-launches-africas-first-mrna-ebola-vaccine-trial-2026112904553752817')],
  'title': "Uganda starts Africa's first mRNA Ebola vaccine trial",
  'topic': ('world', 'World News'),
  'yt': '2DQjsP9GZGg'},
 {'script': ["Albania's health ministry said 35 people had come to two Tirana hospitals by 18:00 on Saturday, November 28, 2026, after clashes between police "
             "and protesters (ATA, the state news agency). The ministry's later update, published on November 29, said 61 people had received medical help, "
             'with five still in hospital (ATA).',
             'Earlier on November 28, Anadolu, citing Kosovo outlet Koha, said eight people were admitted to hospital as of 2 p.m. local time and three more '
             'were treated at the scene, and reported three arrests. Figures are time-stamped and may change.',
             'Al Jazeera describes the clashes as breaking out at a rally called by students and opposition parties, and reports police used water cannon and '
             'tear gas as some demonstrators threw stones and petrol bombs.',
             'ATA says some protesters damaged the entrances and windows of the Bank of Albania and the Ministry of Environment.',
             "Al Jazeera says it is the latest in a series of protests demanding the prime minister's resignation."],
  'slug': 'pkg40-tirana-protest-clashes',
  'sources': [('Al Jazeera (Nov 28, 2026)',
               'https://www.aljazeera.com/news/2026/11/28/albania-police-protesters-clash-as-thousands-rally-against-the-government'),
              ('ATA, health ministry update as of 18:00 (Nov 28, 2026)',
               'https://ata.gov.al/2026/11/28/mshms-35-te-lenduar-ne-proteste-mes-tyre-12-efektive-policie-dhe-6-perfaqesues-te-medias/'),
              ('ATA, health ministry update (Nov 29, 2026)',
               'https://ata.gov.al/2026/11/29/61-te-lenduar-moren-ndihme-mjekesore-pas-protestes-5-vijojne-te-jene-te-shtruar-ne-spital/'),
              ('ATA, damage to buildings (Nov 28, 2026)',
               'https://en.ata.gov.al/2026/11/28/skanderbeg-square-tensions-escalate-as-protesters-attack-bank-of-albania-and-other-institutions/'),
              ('Anadolu Agency (Nov 28, 2026)',
               'https://www.anews.com.tr/world/2026/11/28/8-injured-3-arrested-as-protesters-clash-with-police-in-albanian-capital')],
  'title': 'Tirana Protest Clashes: 35 Hospital Visits by Evening, Ministry Says',
  'topic': ('world', 'World News'),
  'yt': 'Y5EcSCsX6jQ'},
 {'script': ["Spain's conservative Popular Party (PP) and the far-right Vox party won a combined majority in the general election held on November "
             '29, 2026, and Prime Minister Pedro Sanchez conceded defeat (Reuters, Al Jazeera).',
             'With more than 99% of votes counted, Reuters projects the two parties at 186 of the 350 seats in Congress, above the 176 needed for a '
             'majority. The Associated Press says the two parties secured a combined total well over that threshold. Reported seat counts vary '
             'between outlets, and figures may change as counting is completed.',
             'Reuters reports turnout of 79.5%, the highest since 1982.',
             'Reuters expects a PP-Vox coalition, which it says would bring the far right into central government for the first time since the '
             'Franco era. Reuters says the two parties already govern together in four regions, and that coalition talks are expected to be '
             'difficult.',
             "Sources were checked on November 30, 2026 at 10:02 Dubai time. Al Jazeera's report draws on Reuters material, so it is not independent "
             'confirmation of the figures.'],
  'slug': 'pkg45-spain-election-right-wins-majority',
  'sources': [('Reuters (Nov 29, 2026)',
               'https://www.reuters.com/3fec1b0a85a0/world/europe/spain-heads-polls-with-far-right-sight-power-2026-11-29/'),
              ('AP (Nov 28, 2026, updated)',
               'https://apnews.com/article/spain-election-sanchez-abascal-feijoo-vox-pp-d441ffe5114eb065d18a2a90a4b3a19c'),
              ('Al Jazeera (Nov 29, 2026)',
               'https://www.aljazeera.com/news/2026/11/29/exit-poll-puts-spains-conservatives-and-far-right-within-reach-of-majority')],
  'title': 'Spain Election: Right-Wing Bloc Wins Majority as Sanchez Concedes',
  'topic': ('world', 'World News'),
  'yt': 'YBt6PX4xN4Q'},
 {'script': ["A magnitude 7.4 earthquake struck near Alaska's Aleutian Islands on the evening of November 29, 2026 (03:07 UTC on November 30, per the USGS).",
             'The U.S. National Tsunami Warning Center issued a tsunami warning at 6:14 PM Alaska time for the Aleutians, from Samalga Pass to Attu, '
             'including the Pribilof Islands. That warning was based on a preliminary magnitude of 7.5; the USGS later revised the magnitude to 7.4.',
             "The warning was downgraded and then cancelled by 8 PM Alaska time. The center's final bulletin says no destructive tsunami was recorded "
             'and no tsunami danger exists for the U.S. west coast, British Columbia or Alaska.',
             'The Associated Press reports that no tsunami materialized, and ABC News reports aftershocks up to magnitude 6.0.',
             'The preliminary figures in the first warning (magnitude 7.5, and the location and depth given then) differ from the later USGS record, '
             'which lists a magnitude of 7.4, a depth of 10 km and an epicenter 295 km east-southeast of Attu Station. This article uses the USGS '
             'magnitude and does not rely on the early location details.'],
  'slug': 'pkg46-alaska-aleutian-quake-no-tsunami',
  'sources': [('U.S. National Tsunami Warning Center, first message, 6:14 PM AKST (Nov 29, 2026)',
               'https://www.tsunami.gov/events/PAAQ/2026/11/30/tpaoox/1/WEAK51/WEAK51.txt'),
              ('U.S. National Tsunami Warning Center, final message, 8:00 PM AKST (Nov 29, 2026)',
               'https://www.tsunami.gov/events/PAAQ/2026/11/30/tpaoox/4/WEAK51/WEAK51.txt'),
              ('USGS event page, M 7.4 (Nov 30, 2026 UTC)',
               'https://earthquake.usgs.gov/earthquakes/eventpage/us6000uee5'),
              ('Associated Press (Nov 30, 2026)',
               'https://apnews.com/article/alaska-earthquake-tsunami-warning-5c3753712fb3ece2d82b831677d5feb3'),
              ('ABC News (Nov 29, 2026)',
               'https://abcnews.com/US/magnitude-75-earthquake-alaskas-aleutian-islands-prompts-tsunami/story?id=138523925')],
  'title': 'Magnitude 7.4 Quake Off Alaska: Tsunami Warning, No Tsunami',
  'topic': ('world', 'World News'),
  'yt': 'PK9ji1cE9uk'},
 {'slug': 'pkg47-indonesia-prabowo-ex-police-chief',
  'yt': '9gVRxzb-Wkc',
  'topic': ('world', 'World News'),
  'title': "Indonesia's Prabowo Accuses Ex-Police Chief of Treason and a Plot to Kill Him",
  'script': ['Indonesian President Prabowo Subianto accused former national police chief Listyo Sigit '
             'Prabowo, who is not related to him, of leading a treason plot to remove him from office and of '
             'wanting to "kill" him (Associated Press, The Straits Times, Jakarta Globe).',
             'He made the allegations in a speech at a party event late on November 29, 2026, his first '
             'extensive public remarks on the case. The Associated Press reports he did not elaborate or '
             'present evidence.',
             'Authorities last week named Listyo and five other former senior officers as treason suspects '
             '(Associated Press). The Straits Times notes treason is rare in Indonesia and carries a maximum '
             'penalty of death.',
             "The Straits Times reports Listyo's lawyer told Reuters on November 30 that his client "
             '"supported President Prabowo\'s programmes."',
             'The Jakarta Globe reports a police ethics hearing against Listyo went ahead without him on '
             'November 30, after he failed to attend for a second time.',
             'Sources were checked on November 30, 2026 at 12:27 Dubai time.'],
  'sources': [('Associated Press (Nov 30, 2026)',
               'https://apnews.com/article/indonesia-prabowo-subianto-listyo-sigit-wiretapping-treason-0494fa9614fdc3cf0707f58ee8702bb7'),
              ('The Straits Times (Nov 30, 2026)',
               'https://www.straitstimes.com/asia/se-asia/indonesias-prabowo-alleges-former-police-chief-tried-to-remove-him-from-office-and-kill-him'),
              ('Jakarta Globe (Nov 30, 2026)',
               'https://jakartaglobe.id/news/police-ethics-hearing-against-listyo-proceeds-as-prabowo-alleges-assassination-plot')]},
 {
 'slug': 'pkg48-hormuz-tanker-mine-strikes',
 'yt': 'cymd5mE5Y2o',
 'topic': ('middle-east', 'Middle East'),
 'title': 'Iran Says 3 Tankers Hit Naval Mines in the Strait of Hormuz',
 'script': [
  "Iran says three oil tankers have struck naval mines in the Strait of Hormuz, one of the world's most critical shipping lanes (NPR, Al Jazeera).",
  "Iran's Revolutionary Guards said the third tanker exploded near Ghanam Island and was abandoned in the strait's southern waters after a severe fire, CNBC reports.",
  "Iran's navy blamed the vessels for using what it called \"unauthorised\" routes and \"misleading assurances\" from the US military, Al Jazeera reports.",
  "Al Jazeera also reports that Foreign Minister Abbas Araghchi, speaking on November 29, 2026, said Iran's proposal to reopen the strait within two days remains on the table if the United States meets Tehran's demands.",
  "CNBC, citing the Joint Maritime Information Center, reports 109 strait crossings in 72 hours, compared with a 2025 daily average of about 138.",
  "NPR reports the Iran-backed Houthi movement separately claimed strikes on two Saudi gas facilities.",
  "Sources disagree on when the explosions happened, so no blast times are given. Sources were checked on November 30, 2026 at 13:58 Dubai time."],
 'sources': [('NPR (Nov 30, 2026)', 'https://www.npr.org/2026/11/30/nx-s1-6057210/iran-says-its-mines-struck-three-more-ships-in-the-strait-of-hormuz'),
  ('CNBC (Nov 29-30, 2026)', 'https://www.cnbc.com/2026/11/30/us-iran-war-trump-hormuz-tanker-mine-irgc.html'),
  ('Al Jazeera (Nov 30, 2026)', 'https://www.aljazeera.com/news/2026/11/30/irans-two-day-proposal-to-open-strait-of-hormuz-on-table-araghchi-says')]},
 {
 'slug': 'pkg49-iran-rial-3-million-per-dollar',
 'yt': 'tIhasyTq3KA',
 'topic': ('economy', 'Economy'),
 'title': "Iran's Rial Falls Past 3 Million per US Dollar, a Record",
 'script': [
  "Iran's currency has fallen through 3 million rials to the US dollar for the first time (Al Jazeera, Bloomberg).",
  "Al Jazeera reported on November 29, 2026, that the rial passed the milestone on Tehran's open market, where a dollar fetched about 2.6 million rials a week earlier and 1.15 million a year ago.",
  "Bloomberg says the rial lost more than 10% last week, according to tracker Bonbast, under pressure from the US naval blockade; Al Jazeera adds the role of sanctions.",
  "Al Jazeera also reports that central bank chief Abdolnaser Hemmati acknowledged the crisis has rattled the market.",
  "A parliament economic committee spokesman said nobody expected the dollar to reach 3 million rials, Iran International reports.",
  "Official figures put annual inflation at 85.8% to 88.7%, depending on the source (Iran International, Al Jazeera).",
  "Sources were checked on November 30, 2026 at 14:58 Dubai time."],
 'sources': [('Al Jazeera (Nov 29, 2026)', 'https://www.aljazeera.com/economy/2026/11/29/irans-currency-hits-new-grim-milestone-of-3-million-rials-to-the-dollar'),
  ('Bloomberg (Nov 30, 2026, 09:10 UTC)', 'https://www.bloomberg.com/news/articles/2026-11-30/iran-s-currency-weakens-to-fresh-record-as-us-blockade-bites'),
  ('Iran International (Nov 30, 2026, 08:16 GMT)', 'https://www.iranintl.com/en/202611305048')]},
 {
 'slug': 'pkg50-israel-death-penalty-first-case',
 'yt': '6yh5J5B_4Mc',
 'topic': ('middle-east', 'Middle East'),
 'title': 'Israel to Seek First Death Penalty for a Palestinian Under New Law',
 'script': [
  "Israeli military prosecutors say they will seek the death penalty against a Palestinian prisoner, the first case under an amended law (Al Jazeera, The Telegraph, Anadolu).",
  "The army said on November 29, 2026, that Qadri Samara, accused of killing Israeli settler Netanel Shukrun in the occupied West Bank in September, will be indicted under the amended law, Al Jazeera reports.",
  "Al Jazeera says the law, passed by the Knesset in March, instructs military courts to impose the death penalty on Palestinians convicted of killing Israelis, but not on Israelis convicted of killing Palestinians.",
  "The UN human rights chief has called the law deeply discriminatory, according to Al Jazeera.",
  "Israel's defence minister said on Sunday the new policy is now being implemented, Al Jazeera and The Telegraph report.",
  "Anadolu notes it would be Israel's first execution since 1962, if carried out.",
  "Sources were checked on November 30, 2026 at 15:22 Dubai time."],
 'sources': [('Al Jazeera (Nov 30, 2026)', 'https://www.aljazeera.com/news/2026/11/30/israel-to-seek-death-penalty-for-palestinian-in-first-case-under-new-law'),
  ('The Telegraph (Nov 29, 2026, 18:25 GMT)', 'https://www.telegraph.co.uk/world-news/2026/11/29/israel-to-seek-first-death-penalty-against-palestinian/'),
  ('Anadolu Agency (Nov 29, 2026)', 'https://www.aa.com.tr/en/middle-east/israeli-military-prosecutors-to-seek-death-penalty-for-palestinian-under-amended-order/4142263')]},
 {
 'slug': 'pkg51-trump-film-tv-production-legislation',
 'yt': 'cS_3mDC83Xw',
 'topic': ('us-politics', 'US Politics'),
 'title': 'Trump Says He Is Working on Legislation to Bring Film and TV Production Back to the US',
 'script': [
  "President Trump says he is working on legislation to bring film, television and entertainment production back to the United States (Deadline, Reuters via CNBC TV18).",
  "In a Truth Social post late on Sunday, November 29, 2026, he wrote he is working hard to bring that production back to the US \"where it belongs\", according to Deadline.",
  "It is unclear whether he means the bipartisan film and TV tax rebate bill in Congress, his threat of a tariff on foreign productions, or something else, Deadline reports.",
  "Hollywood has increasingly turned to Canada, the UK and Australia for tax breaks, Reuters reports via CNBC TV18.",
  "UK film and high-end TV spending hit 6.8 billion pounds in 2025, according to British Film Institute figures cited by the Daily Mail.",
  "Sources were checked on November 30, 2026 at 16:43 Dubai time."],
 'sources': [('Deadline (Nov 30, 2026)', 'https://deadline.com/2026/11/trump-says-working-on-legislation-bring-back-film-tv-us-1237235220/'),
  ('CNBC TV18 / Reuters (Nov 30, 2026)', 'https://www.cnbctv18.com/world/donald-trump-working-on-legislation-bring-film-tv-production-back-us-20044246.htm'),
  ('Daily Mail (Nov 30, 2026)', 'https://www.dailymail.com/news/article-16332263/Trumps-new-attack-UK-film-industry-President-preparing-legislation-make-firms-produce-TV-movies-US.html')]},
{
 'slug': 'pkg52-kim-china-state-visit',
 'yt': 'MfNG5dw7hqg',
 'topic': ('world', 'World News'),
 'title': 'Kim Jong Un Heads to China on First State Visit, the First Since 1982',
 'script': [
  "North Korean leader Kim Jong Un is heading to China for his first state visit, invited by President Xi Jinping (BBC).",
  "He left Pyongyang by private train on November 30, 2026 (KCNA via Yonhap), and was reported to have crossed into China early on December 1 (AFP via BBC).",
  "It is the first state visit by a North Korean leader to China since Kim Il Sung in 1982, and Kim's second meeting with Xi this year, after Xi's June trip to Pyongyang (BBC).",
  "Foreign Minister Choe Son-hui is travelling with him (KCNA via Yonhap).",
  "The visit comes about two weeks before Xi is due to meet US President Trump at the G20 summit in Florida (BBC).",
  "Sources were checked on December 1, 2026 at 10:04 Dubai time."],
 'sources': [('BBC live (Dec 1, 2026)', 'https://www.bbc.com/news/live/cxj0572756gyt'),
  ('Yonhap (Dec 1, 2026)', 'https://en.yna.co.kr/view/AEN20261201000352315'),
  ('AP (Dec 1, 2026)', 'https://apnews.com/article/north-korea-china-kim-xi-trump-economy-282ecac29612502bdb2a1a3f167f2497')]},
 {
 'slug': 'pkg53-caribbean-boat-strike',
 'yt': 'v98E4Du12bU',
 'topic': ('world', 'World News'),
 'title': 'US Military Strike on Suspected Drug Boat in Caribbean Kills Six, Says SOUTHCOM',
 'script': [
  "The US military says it destroyed a suspected drug-smuggling boat in the Caribbean Sea on November 30, 2026, killing six people (Associated Press).",
  "US Southern Command called it a \"lethal, kinetic\" strike on a vessel it said was operating along established narco-trafficking routes (SOUTHCOM post via India Today).",
  "It is the first such boat strike since late October (The Hill).",
  "The death toll from the campaign since September 2025 is at least 246 (AP) or 250 (The Hill), depending on the source.",
  "Southern Command provided no details to substantiate that the vessel carried narcotics, and the strikes face legal challenges from survivors and victims' relatives (India Today).",
  "Sources were checked on December 1, 2026 at 10:38 Dubai time."],
 'sources': [('Associated Press (Dec 1, 2026)', 'https://apnews.com/article/trump-cartels-boat-strikes-caribbean-5cf921063b8ed2273810e115c97bbae1'),
  ('The Hill (Nov 30, 2026)', 'https://thehill.com/policy/defense/6250040-us-military-destroys-drug-speedboat/'),
  ('India Today (Dec 1, 2026)', 'https://www.indiatoday.in/world/story/6-killed-as-us-strikes-vessel-in-caribbean-washington-claims-it-had-active-involvement-in-narco-trafficking-3050812-2026-12-01')]},
 {
 'slug': 'pkg55-duterte-icc',
 'yt': 'csvS2r6ZtLE',
 'topic': ('world', 'World News'),
 'title': 'Duterte Pleads Not Guilty as Crimes Against Humanity Trial Opens at the ICC',
 'script': [
  "Former Philippine president Rodrigo Duterte pleaded not guilty to crimes against humanity as his trial opened at the International Criminal Court in The Hague on November 30, 2026 (ICC).",
  "The 81-year-old faces three counts of murder and attempted murder linked to the \"war on drugs\", covering 49 alleged incidents, 76 murders and two attempted murders between 2011 and 2019 (BBC).",
  "The trial opened with the reading of the charges; the prosecution expects to call about 100 witnesses, and more than 500 victims are represented (ICC).",
  "Duterte is the first Asian leader tried by the court, and would be the first former head of state convicted there if found guilty (BBC).",
  "He is presumed innocent until proven guilty (standard ICC principle).",
  "Sources were checked on December 1, 2026 at 11:23 Dubai time."],
 'sources': [('ICC (Nov 30, 2026)', 'https://www.icc-cpi.int/news/duterte-trial-opens-international-criminal-court'),
  ('BBC (Nov 30, 2026)', 'https://www.bbc.com/news/articles/ckjre0jn2y9zo'),
  ('Al Jazeera (Nov 30, 2026)', 'https://www.aljazeera.com/news/2026/11/30/ex-philippine-leader-duterte-pleads-not-guilty-at-icc-trial')]},
 {
 'slug': 'pkg56-california-storm-flooding',
 'yt': 'pV21w_2i5as',
 'topic': ('world', 'World News'),
 'title': "Southern California Braces for 'Life-Threatening' Flash Flooding as Storm Hits Los Angeles",
 'script': [
  "Southern California is bracing for what the National Weather Service calls potentially \"life-threatening\" flash flooding as a powerful storm hits the Los Angeles area on December 1, 2026 (NWS via DW).",
  "The NWS forecasts rainfall of up to two inches per hour in some areas (NWS via DW).",
  "The risk has been raised to a rare level 4 out of 4, with evacuation orders in effect since Monday evening for neighborhoods near the Palisades, Hurst and Sunset fire burn scars (ABC7).",
  "Mayor Karen Bass urged people to work from home because of dangerous roads (DW).",
  "The storm is expected to ease on Wednesday, with more rain forecast for Friday (DW).",
  "Sources were checked on December 1, 2026 at 11:48 Dubai time."],
 'sources': [('DW (Dec 1, 2026)', 'https://www.dw.com/en/california-braced-for-life-threatening-flooding-as-storm-approaches/a-80102667'),
  ('ABC7 Los Angeles (Dec 1, 2026)', 'https://abc7.com/live-updates/live-updates-powerful-storm-expected-hit-socal-evacuation-warning-issued-la-burn-areas/20101082/'),
  ('The Hindu (Dec 1, 2026)', 'https://www.thehindu.com/news/international/los-angeles-faces-life-threatening-flooding-as-potent-storm-brews/article71763583.ece')]},
{
 'slug': 'pkg57-shenzhou-23-return',
 'yt': 'UIznFLrjY_o',
 'topic': ('science', 'Science'),
 'title': "Shenzhou-23 Returns to Earth With Pakistan's First Astronaut in Orbit",
 'script': [
  "Pakistan's first astronaut in orbit returned to Earth aboard China's Shenzhou-23 spacecraft.",
  "The capsule carrying Muhammad Zeeshan Ali and Chinese astronauts Zhang Zhiyuan and Li Jiaying touched down at the Dongfeng landing site at 5:21 a.m. Beijing time on November 30, 2026, with all three in good health (Xinhua, citing the China Manned Space Agency).",
  "Ali is the first foreign national to visit China's Tiangong space station, spending five days in orbit (Space.com).",
  "He flew up on Shenzhou-24 on November 24 and came home on Shenzhou-23 with two of its crew (Space.com).",
  "Shenzhou-23 commander Zhu Yangzhu stayed aboard Tiangong, set to become the first Chinese astronaut to spend a continuous year in orbit (Space.com).",
  "Sources were checked on December 1, 2026 at 12:23 Dubai time."],
 'sources': [('Xinhua (Nov 30, 2026)', 'https://english.news.cn/20261130/96c33044685c4308b640893a42f2b1f1/c.html'),
  ('Space.com (Nov 29-30, 2026)', 'https://www.space.com/space-exploration/human-spaceflight/pakistan-astronaut-returns-earth-from-tiangong-space-station-china-shenzhou-23-mission'),
  ('AP (Nov 30, 2026)', 'https://apnews.com/article/china-space-pakistani-shenzhou-23-01fdf6582594fb7a673fdc0f8da2b807')]},
{
 'slug': 'pkg58-davis-cup',
 'yt': 'RC8TwQgi2dA',
 'topic': ('world', 'World News'),
 'title': "Italy Win Fourth Straight Davis Cup, Beating Alcaraz's Spain in Bologna",
 'script': [
  "Italy won the Davis Cup for a fourth consecutive year, beating Spain 2-1 in Bologna on November 29, 2026 (BBC).",
  "Lorenzo Musetti led the hosts, winning all five of his matches that week, including the deciding doubles alongside Andrea Vavassori against Carlos Alcaraz and Marcel Granollers, 6-2, 7-5 (BBC; ATP).",
  "Italy are the first nation to win four straight Davis Cup titles in the current format, and the first since the United States won five in a row between 1968 and 1972, doing it again without the injured Jannik Sinner (BBC).",
  "Alcaraz had kept Spain level by beating Flavio Cobolli in straight sets (ATP).",
  "Sources were checked on December 1, 2026 at 12:31 Dubai time."],
 'sources': [('BBC Sport (Nov 29, 2026)', 'https://www.bbc.com/sport/tennis/articles/c6174941dke1o'),
  ('ATP Tour (Nov 29, 2026)', 'https://www.atptour.com/en/news/spain-italy-davis-cup-2026-final-doubles'),
  ('Sky Sports (Nov 29, 2026)', 'https://www.skysports.com/tennis/news/13618156/davis-cup-tennis-carlos-alcaraz-and-spain-defeated-by-lorenzo-musetti-and-italy-in-front-of-joyous-bologna-supporters')]},
{
 'slug': 'pkg59-tpnw-nuclear-ban',
 'yt': 'rfnORF1DHVw',
 'topic': ('world', 'World News'),
 'title': "Nuclear Ban Treaty Holds First Review Conference at the UN as Guterres Warns of Rising Risks",
 'script': [
  "The first review conference of the Treaty on the Prohibition of Nuclear Weapons opened at UN headquarters in New York on November 30, 2026, running through December 4 (UN News).",
  "Secretary-General Antonio Guterres said in a video message that \"nuclear weapons do not make us safer\" (UN News).",
  "The treaty, in force since 2021, has 75 states parties and 26 more signatories, a majority of the world's countries (UN News, citing General Assembly President Khalilur Rahman).",
  "General Assembly President Khalilur Rahman warned the conference meets at \"a perilous moment\": more than 12,000 nuclear warheads remain, and the New START treaty between the US and Russia expired in February without a successor, leaving no binding limits on strategic arsenals for the first time since 1972 (UN News).",
  "Sources were checked on December 1, 2026 at 13:17 Dubai time."],
 'sources': [('UN News (Nov 30, 2026)', 'https://news.un.org/en/story/2026/11/1168903'),
  ('UN Meetings Coverage, SG/SM/23395 (Nov 30, 2026)', 'https://press.un.org/en/2026/sgsm23395.doc.htm'),
  ('Kyodo News (Nov 30, 2026, updated Dec 1)', 'https://english.kyodonews.net/articles/-/93060')]},
 {'script': ['A UN Human Rights report says there are reasonable grounds to believe Israel '
             'committed war crimes in Lebanon, and that its conduct may have amounted to crimes '
             'against humanity in the conflict since March 2026 (OHCHR).',
             'The three-month assessment, published December 1, documents targeted drone strikes '
             'on clearly-marked rescuers, medics and journalists, the razing of 60 villages and '
             '23,000 homes, and the forcible transfer of hundreds of thousands of civilians '
             '(OHCHR; The Guardian).',
             "It also found Hezbollah's targeted and indiscriminate attacks on civilians in "
             'northern Israel amounted to war crimes (OHCHR; The Guardian).',
             "Israel did not answer the investigators' requests for cooperation (OHCHR); its "
             'Foreign Ministry then rejected the report as "biased" and its conclusions as false '
             '(Al Jazeera).',
             'The report urges Israel to let civilians return safely to southern Lebanon; more '
             "than 1.2 million people were displaced during the war, a fifth of Lebanon's "
             'population (The Guardian).',
             'Sources were checked on December 2, 2026 at 17:10 Dubai time.'],
  'slug': 'pkg66-un-lebanon-war-crimes',
  'sources': [('OHCHR (Dec 1, 2026)',
               'https://www.ohchr.org/en/press-releases/2026/12/lebanon-un-human-rights-report-charges-war-crimes-and-crimes-against'),
              ('The Guardian (Dec 1, 2026)',
               'https://www.theguardian.com/world/2026/dec/01/israel-crimes-against-humanity-lebanon-hezbollah-un-report-human-rights'),
              ('Al Jazeera (Dec 1, 2026)',
               'https://www.aljazeera.com/news/2026/12/1/un-says-israel-may-have-committed-war-crimes-in-lebanon-since-march-2026')],
  'title': 'UN: Reasonable Grounds Israel Committed War Crimes in Lebanon',
  'topic': ('world', 'World News'),
  'yt': 'UH9ynaozxVo'},
 {
 'slug': 'pkg67-russia-strikes-ukraine-german-embassy',
 'yt': 'R2R0mBelN68',
 'topic': ('world', 'World News'),
 'title': "Russian Strikes Kill at Least 25 Across Ukraine, Hit German Embassy",
 'script': [
  "Russian drone and missile strikes killed at least 25 people across Ukraine, officials said; the BBC reports at least 25, Al Jazeera at least 24, including 10 in Kyiv, where the German embassy's facade and the National Opera House were damaged.",
  "An 80-year-old member of the opera's orchestra was among the dead, and more than 90 people were injured nationwide, according to Ukraine's interior minister (BBC).",
  "A strike on Kharkiv's main bus terminal killed six people (BBC; Al Jazeera).",
  "Moscow said it shot down 852 Ukrainian drones overnight, one of Kyiv's largest assaults of the war (Al Jazeera).",
  "US Secretary of State Marco Rubio warned NATO foreign ministers in Brussels that the war risks \"metastasising\" into other countries (BBC).",
  "Sources were checked on December 3, 2026 at 12:11 Dubai time."],
 'sources': [('BBC News (Dec 2-3, 2026)', 'https://www.bbc.com/news/articles/cx7v2m90p87qo'),
  ('Al Jazeera (Dec 2, 2026)', 'https://www.aljazeera.com/news/2026/12/2/russia-says-more-than-850-drones-shot-down-in-massive-ukrainian-attack'),
  ('BBC News (Dec 2026)', 'https://www.bbc.com/news/articles/cqe85n2mmkg3o')]},
 {
 'slug': 'pkg68-riyadh-houthi-missile-debris',
 'yt': 'Y4CS5LhOH4s',
 'topic': ('world', 'World News'),
 'title': "Houthi Missile Debris Injures Four in Riyadh",
 'script': [
  "Debris from an intercepted Houthi cruise missile injured four people in Riyadh after Saudi air defenses destroyed the missile over the capital early on December 3 (Asharq Al-Awsat; Arab News).",
  "Saudi Civil Defense said the wounded, two Saudi citizens and two Egyptian residents, suffered minor to moderate injuries when the debris hit an office tower in the Olaya district shortly before 2 a.m. (Asharq Al-Awsat, citing SPA; Olaya district per Arab News).",
  "The Saudi-led coalition said Yemen's Iran-backed Houthi militia launched the missile and that it was destroyed before reaching its target (Asharq Al-Awsat; Arab News).",
  "The strike comes amid escalating fighting between the kingdom and the Houthis, whose attacks inside Saudi Arabia have expanded in recent months (The Guardian).",
  "Sources were checked on December 3, 2026 at 12:18 Dubai time."],
 'sources': [('Asharq Al-Awsat (Dec 3, 2026)', 'https://english.aawsat.com/gulf/5348466-saudi-civil-defense-four-injured-riyadh-office-tower-debris-intercepted-houthi-missile'),
  ('Arab News (Dec 3, 2026)', 'https://www.arabnews.com/saudi-arabia/four-injured-as-debris-from-intercepted-houthi-missile-falls-on-riyadh-tower-3015004'),
  ('The Guardian (Dec 3, 2026)', 'https://www.theguardian.com/world/2026/dec/03/four-injured-shrapnel-riyadh-office-tower-saudi-houthi-missile')]},
 {
 'slug': 'pkg69-nvidia-lawyer-contradicts-huang',
 'yt': 'Xp_4nagxoEY',
 'topic': ('tech', 'Tech'),
 'title': "Nvidia Lawyer Contradicts CEO Huang, Lawmakers Say",
 'script': [
  "Nvidia's top lawyer contradicted CEO Jensen Huang's testimony to Congress, lawmakers say, after a nine-hour closed-door interview over the company's AI chip exports to China (Al Jazeera; Newsweek).",
  "House Foreign Affairs Committee chair Brian Mast said Nvidia general counsel Tim Teter \"knew all the answers in a very forthright way\" to questions Huang answered with \"I don't know\" or \"I don't recall\" the day before, and that Teter's answers contradicted Huang's testimony \"in a number of places\" (Al Jazeera; the contradiction was also reported by CNBC and Newsweek).",
  "Democrat Gregory Meeks said Teter told lawmakers that Alice Huang, who is reportedly suspected of spying for China, asked the CEO for a job at the company (CNBC; Al Jazeera).",
  "Nvidia said Teter's testimony \"builds upon Jensen's extensive testimony yesterday\" (CNBC; Newsweek).",
  "Huang, who briefly resigned last month before he was swiftly reinstated after a push from President Trump, faces a public Senate Banking Committee hearing on December 3 (Al Jazeera).",
  "Sources were checked on December 3, 2026 at 12:52 Dubai time."],
 'sources': [('Al Jazeera (Dec 3, 2026)', 'https://www.aljazeera.com/economy/2026/12/3/nvidias-top-lawyer-contradicted-ceo-huang-in-testimony-us-lawmakers-say'),
  ('CNBC (Dec 2, 2026)', 'https://www.cnbc.com/2026/12/02/nvidia-tim-teter-jensen-huang-china-congress.html'),
  ('Newsweek (Dec 2, 2026)', 'https://www.newsweek.com/nvidia-lawyer-absolutely-contradicted-jensen-huang-house-panel-chair-12788701')]},
 {
 'slug': 'pkg70-gaza-storm-kills-child-floods-tents',
 'yt': 'g0-HDYoMP5E',
 'topic': ('world', 'World News'),
 'title': "Gaza Storm Kills 5-Year-Old, Floods Thousands of Tents",
 'script': [
  "A winter storm has killed a five-year-old child and flooded thousands of displacement tents across Gaza, local authorities say.",
  "Gaza's government-run Winter Emergency Committee said the boy drowned in the town of al-Qarara, north of Khan Younis, and that more than 4,900 families were affected at 67 displacement sites (Anadolu).",
  "More than 20,000 tents have been flooded or damaged, some hospital departments took in muddy water and some schools suspended classes (Reuters, citing the Hamas-run government media office and the health ministry).",
  "A hospital spokesman warned a meningitis epidemic could spread across the strip if the storm continues, telling Al Jazeera that monthly cases rose to eight times their earlier level after the previous storm.",
  "Sources were checked on December 3, 2026 at 14:06 Dubai time."],
 'sources': [('Anadolu (Dec 3, 2026)', 'https://www.aa.com.tr/en/middle-east/gaza-storm-kills-5-year-old-damages-nearly-5-000-displaced-families-shelters/4146266'),
  ('NBC News (Dec 2026)', 'https://www.nbcnews.com/world/gaza/heavy-rain-floods-tents-hospitals-war-battered-gaza-rcna612349'),
  ('Al Jazeera (Dec 3, 2026)', 'https://www.aljazeera.com/news/2026/12/2/winter-storm-exposes-gazas-fragile-shelters-risks-meningitis-outbreak')]},
 {
 
  'slug': 'pkg71-uae-quits-us-led-sudan-quad',
  'yt': 'pZ6AI2auOYU',
  'topic': ('world', 'World News'),
  'title': "UAE Quits US-Led Sudan Peace Group",
  'script': [
   "The United Arab Emirates has quit the US-led Quad group mediating an end to Sudan's war, citing a lack of \"full consensus\" in the group (AP).",
   "The UAE Foreign Ministry said it had informed the United States, Saudi Arabia and Egypt that the withdrawal is effective immediately, that it \"would be better placed to support these efforts from outside the group\", and that its engagement in Sudan is now solely humanitarian (Al Jazeera).",
   "US Secretary of State Marco Rubio said Washington wants a 60- to 90-day humanitarian ceasefire, urging the UAE to help bring one about whether \"through the Quad\" or \"unilaterally\" (Al Jazeera).",
   "The Guardian reports the surprise move appears linked to an Emirati push to lift the British veto on diplomat Lana Nusseibeh's bid to become the next UN secretary-general.",
   "Sources were checked on December 3, 2026 at 15:38 Dubai time."],
  'sources': [('AP (Dec 2, 2026)', 'https://apnews.com/article/sudan-war-rsf-united-arab-emirates-us-51875c3eaf00c36b7ec17e75d6cc60e4'),
   ('Al Jazeera (Dec 2, 2026)', 'https://www.aljazeera.com/news/2026/12/2/uae-withdraws-from-quad-group-set-up-to-end-war-in-sudan'),
   ('The Guardian (Dec 2, 2026)', 'https://www.theguardian.com/world/2026/dec/02/uae-exits-sudan-quad-alliance-uk-veto-lana-nusseibeh-un-secretary-general')]
 },
 {
  # Corrected 2026-12-21: the age in the first announcement was 65; the death
  # certificate reported on 18 December gives 66. The page, its metadata and the
  # embedded player's title carry 66; the video's own narration and slides still
  # say 65, and the page says so above the player. The slug keeps 65 so the URL,
  # the OG image and mainEntityOfPage stay where they are.
  'slug': "pkg72-chi-mcbride-dies-at-65",
  'yt': "UCr7S8cknGA",
  'topic': ("world", "World News"),
  'title': "Chi McBride, Hawaii Five-0 and Boston Public Star, Dies at 66",
  # The date this page's copy was corrected. It is deliberately not ART_MODIFIED:
  # that table feeds art_lastmod(), which orders the More-from blocks and the hubs,
  # and a correction must not push the page to the top of the site.
  'updated': "2026-12-21",
  'videoTitle': "Chi McBride, Hawaii Five-0 and Boston Public Star, Dies at 66",
  'correction': "<strong>Correction, 21 December 2026:</strong> Chi McBride was 66, not 65. Our report used the age given in early media reports; his death certificate, reported by People on 18 December and confirmed by Variety and the Los Angeles Times, gives 66. The headline and this page are corrected. The video's narration and slides still say 65.",
  'closing': "The script, voice and slides of the video are AI-generated. No real footage or people are shown. This page carries the corrected age and the sources behind it; the video's narration still carries the earlier figure.",
  'script': [
   "Actor Chi McBride, best known as Captain Lou Grover on Hawaii Five-0, has died at 66 (People; Variety).",
   "His death certificate, obtained by People and reported on 18 December, gives his age as 66. Earlier reports, including ours on 3 December, said 65.",
   "His son Courtney McBride confirmed the death to CBS News (BBC) and told TMZ it was \"very unexpected\" (Variety).",
   "The death certificate, reported on 18 December, recorded a natural manner of death (People; Deadline).",
   "McBride played principal Steven Harper on Boston Public from 2000 to 2004, and private investigator Emerson Cod on Pushing Daisies, before joining Hawaii Five-0 in 2013 until the show ended in 2020 (BBC).",
   "His film roles included Gone in 60 Seconds, The Terminal and I, Robot, and he appeared this year in the Netflix drama I Will Find You (BBC; Variety).",
   "Pushing Daisies creator Bryan Fuller led tributes, calling McBride the \"epitome of professionalism and comedic genius\" (BBC).",
   "Sources were checked on December 3, 2026 at 17:06 Dubai time.",
   "Sources were checked again on December 21, 2026 at 17:55 Dubai time."
   ],
  'sources': [
   ("BBC News (Dec 3, 2026)", "https://www.bbc.com/news/articles/cr3wgzeq9pzeo"),
   ("Variety (Dec 2, 2026)", "https://variety.com/2026/tv/news/chi-mcbride-dead-hawaii-five-o-1236963635/"),
   ("The Guardian (Dec 3, 2026)", "https://www.theguardian.com/tv-and-radio/2026/dec/03/chi-mcbride-dies-aged-65-actor-in-pushing-daisies-house-and-hawaii-five-o"),
   ("People (Dec 18, 2026)", "https://people.com/chi-mcbride-cause-of-death-revealed-12300392"),
   ("Variety (Dec 18, 2026)", "https://variety.com/2026/tv/news/chi-mcbride-cause-of-death-hawaii-five-o-1236963939/"),
   ("Los Angeles Times (Dec 18, 2026)", "https://www.latimes.com/entertainment-arts/story/2026-12-18/chi-mcbride-cause-of-death-revealed-hawaii-five-0-actor"),
   ("Deadline (Dec 18, 2026)", "https://deadline.com/2026/12/chi-mcbride-cause-of-death-hawaii-five-o-1237254744/")
   ]
 },
{
 'slug': 'pkg73-nepal-declares-3915-missing-dead',
 'yt': 'hJrOYKz4yzQ',
 'topic': ('world', 'World News'),
 'title': "Nepal Declares 3,915 Missing People Dead After August Floods",
 'script': [
  "Nepal has declared 3,915 people missing since August's flash floods officially dead, lifting Nepal's toll to 5,366.",
  "Nepal disaster authority chief Dharam Raj Uprety said 3,915 missing people were declared dead with government endorsement, including 623 foreigners from 19 countries (BBC; CNA).",
  "The declaration lets families seek death certificates, compensation and death benefits (AP).",
  "Officials say the toll may overlap with bodies already recovered (AFP via UCA News).",
  "The flood, which devastated Nepal's Himalayan border region, is one of the country's deadliest natural disasters (BBC).",
  "Sources were checked on December 3, 2026 at 18:38 Dubai time."],
 'sources': [('BBC News (Dec 3, 2026)', 'https://www.bbc.com/news/articles/crvg2xldnkk8o'),
  ('CNA (Dec 3, 2026)', 'https://www.channelnewsasia.com/asia/nepal-tibet-floods-death-toll-jumps-thousands-missing-6601231'),
  ('AP (Dec 3, 2026)', 'https://apnews.com/article/nepal-flood-death-toll-43b461cf02617078af31f7058a455a00'),
  ('AFP via UCA News (Dec 3, 2026)', 'https://www.ucanews.com/news/nepal-declares-dead-3-915-people-missing-after-flood/116514')]},
{
 'slug': 'pkg75-trump-denies-hegseth-replacement',
 'yt': 'Zf10AduZ-7A',
 'topic': ('world', 'World News'),
 'title': "Trump Denies Report He Plans to Replace Defense Secretary Hegseth",
 'script': [
  "President Trump denied on December 3, 2026 a Washington Post report that he is looking to replace Defense Secretary Pete Hegseth.",
  "The Post reported Trump asked friends and advisers about possible replacements, citing four people familiar with the matter (AFP; Politico).",
  "Names reportedly floated: Ron DeSantis, John Ratcliffe and Dan Sullivan (The Guardian; Politico).",
  "Trump wrote on Truth Social that the report is \"FALSE AND COMPLETELY WITHOUT MERIT\" and that he is \"VERY HAPPY\" with Hegseth (The Guardian; Politico).",
  "A White House spokesperson told the Post Hegseth is doing an exceptional job; a Pentagon spokesperson said he intends to stay for the rest of Trump's term (The Guardian).",
  "Hegseth faces growing pressure in Congress when Democrats take control in January (AFP; Politico).",
  "Sources were checked on December 3, 2026 at 21:28 Dubai time."],
 'sources': [('AFP (Dec 3, 2026)', 'https://www.afp.com/en/trump-denies-planning-sack-bad-ass-pentagon-chief-hegseth'),
  ('Politico (Dec 3, 2026)', 'https://www.politico.com/news/2026/12/03/trump-defends-pete-hegseth-01190984'),
  ('The Guardian (Dec 3, 2026)', 'https://www.theguardian.com/us-news/2026/dec/03/trump-pete-hegseth-replacement-rumors')]},
{
 'slug': 'pkg76-iran-says-more-tankers-hit-mines-hormuz',
 'yt': 'NxKwqw8Js_E',
 'topic': ('world', 'World News'),
 'title': "Iran Says More Tankers Hit Sea Mines in Hormuz as US Blockade Continues",
 'script': [
  "Iran says more tankers have hit sea mines in the Strait of Hormuz (Dec 3-4, 2026). Iran's claims are attributed below; they are not independently confirmed here.",
  "Iran says more tankers hit naval mines in Hormuz (Al Jazeera).",
  "The Revolutionary Guards said an oil tanker exploded and caught fire after hitting a sea mine on the southern route Iran considers unauthorised, and claimed it was leaving under US aircraft protection; they did not name the ship (Reuters).",
  "US Central Command says it has turned back 163 commercial vessels under its blockade as of Dec 3; Trump called it the \"best blockade in naval history\" (Gulf News).",
  "Sources were checked on December 4, 2026 at 09:29 Dubai time."],
 'sources': [('Al Jazeera live blog (Dec 4, 2026)', 'https://www.aljazeera.com/news/liveblog/2026/12/4/iran-war-live-tehran-claims-more-tankers-hitting-sea-mines-in-hormuz'),
  ('Reuters (Dec 3, 2026)', 'https://www.reuters.com/5f374b32b07b/world/middle-east/irans-revolutionary-guards-say-tanker-hit-sea-mine-strait-hormuz-2026-12-03/'),
  ('Gulf News (Dec 3-4, 2026)', 'https://gulfnews.com/world/mena/middle-east-tensions-iran-reports-more-tanker-blasts-in-hormuz-saudi-arabia-intercepts-houthi-missile-1.500770828')]},
{
 'slug': 'pkg77-trump-63-pardons-commutations',
 'yt': 'Twh65iNEY08',
 'topic': ('world', 'World News'),
 'title': "Trump Signs 63 Pardons and Commutations in One Day",
 'script': [
  "President Trump signed 63 pardons and commutations on Dec 3, 2026, the White House said.",
  "Trump signed 63 pardons and commutations, including for drug charges and Clean Air Act violations; he had issued about 220 pardons earlier in his second term (AP).",
  "The Guardian calls it his largest single-day act of clemency since the January 6 pardons (The Guardian).",
  "The White House highlighted nine people it says were prosecuted under the Biden administration for Clean Air Act violations, and had not released a full list (ABC News).",
  "Sources were checked on December 4, 2026 at 11:06 Dubai time."],
 'sources': [('AP (Dec 3, 2026)', 'https://apnews.com/article/trump-pardons-commutations-drug-offenses-clean-air-ec32e26cc146f2be4aefcd6497714e25'),
  ('The Guardian (Dec 3, 2026)', 'https://www.theguardian.com/us-news/2026/dec/03/trump-pardons-commutations'),
  ('ABC News (Dec 3, 2026)', 'https://abcnews.com/Politics/trump-grants-pardons-commutations-63-individuals/story?id=138646331')]},
{
 'slug': 'pkg78-venezuela-gonzalez-returns-exile',
 'yt': 'QgIDFAJDh9g',
 'topic': ('world', 'World News'),
 'title': "Venezuela's Edmundo González Returns From Exile After 2 Years",
 'script': [
  "Venezuelan opposition figure Edmundo González returned home on Dec 3, 2026 after more than two years in exile in Spain.",
  "González arrived at an airport outside Caracas and was greeted by opposition leader and Nobel laureate María Corina Machado (AP).",
  "He is widely seen as the rightful winner of the 2024 presidential election, which Nicolás Maduro claimed; an interim government led by Delcy Rodríguez currently runs the country (BBC).",
  "Crowds chanted \"elections now\"; González said he is a custodian of a mandate that belongs to the Venezuelan people; the opposition is calling for elections in July 2027 (AFP).",
  "Sources were checked on December 4, 2026 at 12:35 Dubai time."],
 'sources': [('AP (Dec 3, 2026)', 'https://apnews.com/article/venezuela-opposition-edmundo-gonzalez-return-exile-maduro-37d39d9db59fbf1b3a1e598006a8eaf6'),
  ('BBC (Dec 3-4, 2026)', 'https://www.bbc.com/news/articles/c3702117kdj5o'),
  ('AFP (Dec 4, 2026)', 'https://www.afp.com/en/venezuelan-candidate-who-claimed-2024-victory-returns-exile')]}]
ART_CSS = ("body{font-family:system-ui,sans-serif;max-width:720px;margin:0 auto;padding:16px;line-height:1.65;background:#050b1a;color:#e8eefc;font-size:17px}"
           "a{color:#6cb6ff}h1{line-height:1.25}h2{margin-top:1.6em}.v{position:relative;padding-top:56.25%;margin:1em 0}"
           ".v iframe{position:absolute;inset:0;width:100%;height:100%;border:0;border-radius:12px}"
           ".note{border:1px solid #2a3a63;border-radius:10px;padding:10px 14px;color:#b9c7ea;font-size:15px}"
           ".more a{display:block;padding:10px 0}footer{margin:2em 0 1em;color:#b9c7ea;font-size:15px}")

# Meta description for an article whose first sentence is longer than 158 characters (a cut would end mid-clause).
ART_DESCS = {
    "pkg301-cuba-havana-naval-base-strike": "Cuba strike: US F-35s dropped 32 bombs on a naval base at the port of Havana, a strike Cuba's president called limited but completely unjustified.",
    "pkg302-houthi-four-attacks-saudi-energy-abha": "Yemen's Houthis say they carried out four attacks on Saudi energy facilities and Abha airport, and warned all Saudi Red Sea ports should be evacuated.",
    "pkg303-kyiv-strikes-before-new-year-truce": "Ukraine: Russia struck Kyiv with ballistic missiles hours before a two-day New Year truce, hurting at least three people and killing one in Boryspil.",
    "pkg304-hormuz-two-tankers-explosions-irgc": "Strait of Hormuz: Iran's Revolutionary Guard says two oil tankers exploded and caught fire after smuggling oil through unauthorised routes.","pkg47-indonesia-prabowo-ex-police-chief": "President Prabowo accused ex-police chief Listyo Sigit Prabowo of a treason plot to remove him and of wanting to kill him (AP, Straits Times, Jakarta Globe).",
    "pkg50-israel-death-penalty-first-case": "Israeli military prosecutors will seek the death penalty for a Palestinian prisoner, the first case under an amended law (Al Jazeera, Telegraph, Anadolu).",
    "pkg51-trump-film-tv-production-legislation": "President Trump says he is working on legislation to bring film and TV production back to the United States (Deadline, Reuters via CNBC TV18).",
    "pkg55-duterte-icc": "Former Philippine president Rodrigo Duterte pleaded not guilty to crimes against humanity as his ICC trial opened in The Hague (ICC).",
    "pkg56-california-storm-flooding": "Southern California is bracing for potentially \"life-threatening\" flash flooding as a powerful storm hits Los Angeles on December 1, 2026 (NWS via DW).",
    "pkg59-tpnw-nuclear-ban": "The first review conference of the Treaty on the Prohibition of Nuclear Weapons opened at UN headquarters in New York on November 30, 2026 (UN News).",
    "pkg66-un-lebanon-war-crimes": 'A UN report finds reasonable grounds to believe Israel committed war crimes in Lebanon, possibly crimes against humanity, since March 2026 (OHCHR).',
    "pkg67-russia-strikes-ukraine-german-embassy": "Russian strikes killed at least 25 across Ukraine; the German embassy and Kyiv's National Opera House were damaged (BBC, Al Jazeera).",
    "pkg68-riyadh-houthi-missile-debris": "Debris from an intercepted Houthi missile injured four people in Riyadh; Saudi defenses destroyed it over the capital (Asharq Al-Awsat, Arab News).",
    "pkg69-nvidia-lawyer-contradicts-huang": "Nvidia's top lawyer contradicted CEO Jensen Huang's testimony to Congress on AI chip exports to China, lawmakers say (Al Jazeera, Newsweek)."}

def art_desc(a):
    if a["slug"] in ART_DESCS: return ART_DESCS[a["slug"]]
    s = a["script"][0]
    return fit_desc(s)

# Article dates are the article's own: first published = the commit that added the page, modified = a later edit of its text.
# A date that is not recorded here is left out of the page, JSON-LD and sitemap. A video upload date is not an article date.
ART_PUBLISHED = {
    "pkg301-cuba-havana-naval-base-strike": "2026-12-30",
    "pkg302-houthi-four-attacks-saudi-energy-abha": "2026-12-30",
    "pkg303-kyiv-strikes-before-new-year-truce": "2026-12-30",
    "pkg304-hormuz-two-tankers-explosions-irgc": "2026-12-30","pkg26-us-disables-ship-iran-blockade": "2026-11-28", "pkg27-msf-gaza-clinic-strike": "2026-11-28",
    "pkg28-ai-labs-encryption-rumors": "2026-11-28", "pkg29-uswnt-qualifies-2027-world-cup": "2026-11-28",
    "pkg30-el-nino-floods-peru-ecuador": "2026-11-28", "pkg31-hera-crater-asteroid-dimorphos": "2026-11-28",
    "pkg32-argentina-central-bank-printing-money": "2026-11-28", "pkg33-openai-countersues-apple-trade-secrets": "2026-11-28",
    "pkg34-uganda-mrna-ebola-vaccine-trial": "2026-11-30", "pkg35-peru-mi17-helicopter-crash": "2026-11-30",
    "pkg40-tirana-protest-clashes": "2026-11-30", "pkg42-google-halts-belgian-data-centre": "2026-11-30",
    "pkg43-taiwan-local-elections-dpp-kmt": "2026-11-30", "pkg44-pakistan-troops-saudi-arabia": "2026-11-30",
    "pkg45-spain-election-right-wins-majority": "2026-11-30", "pkg46-alaska-aleutian-quake-no-tsunami": "2026-11-30",
    "pkg47-indonesia-prabowo-ex-police-chief": "2026-11-30",
    "pkg48-hormuz-tanker-mine-strikes": "2026-11-30",
    "pkg49-iran-rial-3-million-per-dollar": "2026-11-30",
    "pkg50-israel-death-penalty-first-case": "2026-11-30",
    "pkg51-trump-film-tv-production-legislation": "2026-12-01",
    "pkg52-kim-china-state-visit": "2026-12-01",
    "pkg53-caribbean-boat-strike": "2026-12-01",
    "pkg55-duterte-icc": "2026-12-01",
    "pkg56-california-storm-flooding": "2026-12-01" , "pkg57-shenzhou-23-return": "2026-12-01" , "pkg58-davis-cup": "2026-12-01" , "pkg59-tpnw-nuclear-ban": "2026-12-01", "pkg66-un-lebanon-war-crimes": "2026-12-02", "pkg67-russia-strikes-ukraine-german-embassy": "2026-12-03", "pkg68-riyadh-houthi-missile-debris": "2026-12-03", "pkg69-nvidia-lawyer-contradicts-huang": "2026-12-03", "pkg70-gaza-storm-kills-child-floods-tents": "2026-12-03", "pkg71-uae-quits-us-led-sudan-quad": "2026-12-03", "pkg72-chi-mcbride-dies-at-65": "2026-12-03",
    "pkg73-nepal-declares-3915-missing-dead": "2026-12-03",
    "pkg75-trump-denies-hegseth-replacement": "2026-12-03",
    "pkg76-iran-says-more-tankers-hit-mines-hormuz": "2026-12-04",
    "pkg77-trump-63-pardons-commutations": "2026-12-04",
    "pkg78-venezuela-gonzalez-returns-exile": "2026-12-04",
    # These three pages state no date of their own; the date is the one the repo
    # first recorded them at (each added by its own commit on 2026-12-02).
    "pkg62-warren-buffett-dies": "2026-12-02", "pkg63-turkey-f35": "2026-12-02", "pkg64-michael-caine": "2026-12-02"}
ART_MODIFIED = {}
# Title-tag text for an article whose headline is longer than 70 characters (the headline itself stays in the h1).
ART_TAGS = {
    "pkg78-venezuela-gonzalez-returns-exile": "Venezuela's González returns from exile",
    "pkg43-taiwan-local-elections-dpp-kmt": "Taiwan vote: DPP 10, KMT 11 (preliminary)",
    "pkg47-indonesia-prabowo-ex-police-chief": "Prabowo accuses ex-police chief of treason",
    "pkg51-trump-film-tv-production-legislation": "Trump: bill to bring film and TV back to US",
    "pkg53-caribbean-boat-strike": "SOUTHCOM: US strike on suspected drug boat",
    "pkg55-duterte-icc": "Duterte pleads not guilty at ICC trial",
    "pkg56-california-storm-flooding": "California braces for flash flooding",
    "pkg58-davis-cup": "Italy win fourth straight Davis Cup",
    "pkg59-tpnw-nuclear-ban": "Nuclear ban treaty: first review conference",
    "pkg76-iran-says-more-tankers-hit-mines-hormuz": "Iran says more tankers hit mines in Hormuz",
    "pkg27-msf-gaza-clinic-strike": "Israeli strike kills MSF staff; army disputes",
    "pkg29-uswnt-qualifies-2027-world-cup": "USWNT qualifies for 2027 World Cup",
    "pkg31-hera-crater-asteroid-dimorphos": "Hera finds crater on asteroid Dimorphos",
    "pkg32-argentina-central-bank-printing-money": "Argentina bans central bank money printing",
    "pkg34-uganda-mrna-ebola-vaccine-trial": "Uganda starts Africa's first mRNA Ebola trial",
    "pkg35-peru-mi17-helicopter-crash": "Peru military helicopter crash kills eight",
    "pkg40-tirana-protest-clashes": "Tirana: 35 hospital visits, ministry says",
    "pkg44-pakistan-troops-saudi-arabia": "Pakistan sends troops to Saudi, military says",
    "pkg45-spain-election-right-wins-majority": "Spain: right wins majority, Sanchez concedes",
    "pkg46-alaska-aleutian-quake-no-tsunami": "Alaska quake: tsunami warning, no tsunami",
    "pkg48-hormuz-tanker-mine-strikes": "Iran says 3 tankers hit mines in Hormuz",
    "pkg49-iran-rial-3-million-per-dollar": "Iran's rial hits record 3 million per dollar",
    "pkg50-israel-death-penalty-first-case": "Israel: first death penalty for Palestinian",
    "pkg52-kim-china-state-visit": "Kim Jong Un in first China visit since 1982",
    "pkg57-shenzhou-23-return": "Pakistan's first astronaut on Shenzhou-23",
    "pkg66-un-lebanon-war-crimes": "UN finds grounds Israel committed war crimes",
    "pkg67-russia-strikes-ukraine-german-embassy": "Russian strikes kill at least 25 in Ukraine",
    "pkg69-nvidia-lawyer-contradicts-huang": "Nvidia lawyer contradicts CEO, lawmakers say",
    "pkg70-gaza-storm-kills-child-floods-tents": "Gaza storm kills 5-year-old, floods tents",
    "pkg72-chi-mcbride-dies-at-65": "Chi McBride, Hawaii Five-0 star, dies at 66",
    "pkg73-nepal-declares-3915-missing-dead": "Nepal declares 3,915 missing people dead",
    "pkg75-trump-denies-hegseth-replacement": "Trump denies plan to replace Hegseth",
    "pkg77-trump-63-pardons-commutations": "Trump signs 63 pardons and commutations",
    "pkg114-iran-claims-patriot-hit-kuwait-base": "Iran says it hit Patriot battery in Kuwait",
    "pkg221-kyiv-missile-strike-truce-expires": "Kyiv strike kills 1, hurts 14 as truce ends",
    "pkg222-miami-flights-rerouted-cuba-special-operations": "Miami flights rerouted over Cuba operations",
    "pkg223-finland-second-airspace-breach-porvoo": "Finland probes suspected Russian breach",
    "pkg60-california-storm-deadly": "California storm: man, 72, presumed dead",
    "pkg61-eurozone-inflation": "Euro zone inflation eases to 3.7%",
    "pkg62-warren-buffett-dies": "Warren Buffett, 'Oracle of Omaha', dies at 96",
    "pkg63-turkey-f35": "Trump: Turkey will get F-35s after S-400",
    "pkg64-michael-caine": "Two-time Oscar winner Michael Caine dies, 93",
    "pkg81-first-resources-no-buy-list": "Nestle, Bunge: First Resources on no-buy list",
    "pkg83-thyssenkrupp-cash-burn-warning": "Thyssenkrupp falls 10% on cash burn warning",
    "pkg84-nhn-payco-data-breach": "NHN Payco breach hits about 6 million users",
    "pkg89-fed-raises-rates-2027-hikes": "Fed raises rates, signals more hikes in 2027"
}

def art_published(a): return ART_PUBLISHED.get(a["slug"])
def art_modified(a): return ART_MODIFIED.get(a["slug"])

def long_date(d):
    y, m, dd = d.split("-")
    return f"{['January','February','March','April','May','June','July','August','September','October','November','December'][int(m)-1]} {int(dd)}, {y}"

VIDEO_UPLOAD = {}  # video id -> upload time from the channel feed

# The written blog is where the same daily story is also published as a post.
# The site never linked it: a reader who arrived on a story could not reach the
# blog, and the blog never reached the site. BLOG_URL is the footer line; the
# map holds only the articles whose post embeds the very same upload, so a
# per-article link is never a guess.
BLOG_URL = "https://trendradarai-news.blogspot.com/"
BLOG_POSTS = {
 "pkg221-kyiv-missile-strike-truce-expires": ("https://trendradarai-news.blogspot.com/2026/12/kyiv-strike-1-killed-14-hurt-after.html", "Kyiv Strike: 1 Killed, 14 Hurt After Truce Ends"),
 "pkg222-miami-flights-rerouted-cuba-special-operations": ("https://trendradarai-news.blogspot.com/2026/12/miami-flights-rerouted-as-us-cites-cuba.html", "Miami Flights Rerouted as US Cites Cuba Operations"),
 "pkg223-finland-second-airspace-breach-porvoo": ("https://trendradarai-news.blogspot.com/2026/12/finland-probes-second-suspected-russian.html", "Finland Probes Second Suspected Russian Airspace Breach"),
 "pkg224-sheikh-hasina-return-benapole-dec-28": ("https://trendradarai-news.blogspot.com/2026/12/hasina-plans-return-to-bangladesh-on.html", "Hasina Plans Return to Bangladesh on Dec 28"),
 "pkg301-cuba-havana-naval-base-strike": ("https://trendradarai-news.blogspot.com/2026/12/32-bombs-hit-havana-base.html", "32 Bombs Hit Havana Base"),
 "pkg302-houthi-four-attacks-saudi-energy-abha": ("https://trendradarai-news.blogspot.com/2026/12/4-houthi-attacks-on-saudi.html", "4 Houthi Attacks on Saudi"),
 "pkg303-kyiv-strikes-before-new-year-truce": ("https://trendradarai-news.blogspot.com/2026/12/kyiv-hit-before-new-truce.html", "Kyiv Hit Before New Truce"),
 "pkg304-hormuz-two-tankers-explosions-irgc": ("https://trendradarai-news.blogspot.com/2026/12/2-tankers-ablaze-in-hormuz.html", "2 Tankers Ablaze in Hormuz"),
}

def build_article(a, live_topics):
    PUB, MOD, UP = art_published(a), art_modified(a), VIDEO_UPLOAD.get(a["yt"])
    u = f"{BASE}articles/{a['slug']}/"
    yt = f"https://www.youtube.com/shorts/{a['yt']}"
    t = a["title"]
    # The <title> tag carries the site name; the share tags do not. og:title and
    # twitter:title already sit on a surface that names the site through og:site_name,
    # the same reason the feed's entries keep the clean headline.
    head = ART_TAGS.get(a["slug"], t)
    title = fit_article_title(head)
    desc = art_desc(a)
    tp_slug, tp_label = a["topic"]
    topic_url = f"{BASE}{tp_slug}/" if tp_slug in live_topics else None
    crumbs = [{"@type": "ListItem", "position": 1, "name": "Trend Radar AI", "item": BASE}]
    if topic_url:
        crumbs.append({"@type": "ListItem", "position": 2, "name": tp_label, "item": topic_url})
    crumbs.append({"@type": "ListItem", "position": len(crumbs) + 1, "name": t, "item": u})
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "NewsArticle", "headline": t, "description": desc, "mainEntityOfPage": u,
         **({"datePublished": PUB} if PUB else {}), **({"dateModified": a["updated"]} if a.get("updated") else ({"dateModified": MOD} if MOD else {})), "inLanguage": "en",
         "author": {"@type": "Organization", "name": "Trend Radar AI", "url": BASE},
         "publisher": {"@type": "Organization", "name": "Trend Radar AI", "url": BASE},
         "image": f"https://img.youtube.com/vi/{a['yt']}/hqdefault.jpg",
         "citation": [s[1] for s in a["sources"]]},
        # The player on the page is the upload it embeds, so the VideoObject names
        # that upload. When a page's copy has moved past the video (a correction),
        # the schema keeps the video's real title and drops the description rather
        # than describing a cut that is not there.
        {"@type": "VideoObject", "name": a.get("videoTitle") or t,
         **({} if a.get("videoTitle") else {"description": desc}), "thumbnailUrl": f"https://img.youtube.com/vi/{a['yt']}/hqdefault.jpg",
         "contentUrl": yt, "embedUrl": f"https://www.youtube.com/embed/{a['yt']}", **({"uploadDate": UP} if UP else {})},
        {"@type": "BreadcrumbList", "itemListElement": crumbs}]}
    ldj = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    E = html.escape
    # og:type=article says the page is a story, but not which section it sits in, so
    # a link preview drops it. The section comes from what the page already states:
    # the label the breadcrumb and the visible line above the headline print.
    # No article:published_time here: Open Graph wants a date and time, and this
    # page knows only the day it covers (datePublished). The video's own time is
    # the video's, not the article's, so it is not borrowed for this field.
    # A held page is built like any other - same canonical markup, same feed and
    # sitemap records - but the hold is on this one tag, so it is left out here.
    og_article = "" if a["slug"] in OG_HELD_PAGES else f'<meta property="article:section" content="{E(tp_label)}">'
    og_w, og_h = png_size("og/" + a["slug"] + ".png")
    # A correction is a block of its own, newline included, so a page without one
    # keeps exactly the markup it had before this option existed.
    correction_html = ('<p class="note">' + a["correction"] + '</p>' + chr(10)) if a.get("correction") else ""
    # Same upload on both properties: the post is the written twin of this page.
    blog_html = ('<p>Read this story on the blog: <a href="' + BLOG_POSTS[a["slug"]][0] + '">'
                 + E(BLOG_POSTS[a["slug"]][1]) + '</a></p>') if a["slug"] in BLOG_POSTS else ""
    topic_html = f'<a href="{E(topic_url)}">{E(tp_label)}</a>' if topic_url else f'<span>{E(tp_label)}</span>'
    paras = "".join(f"<p>{E(s)}</p>" for s in a["script"])
    srcs = "".join(f'<li><a href="{E(h)}" rel="noopener">{E(n)}</a></li>' for n, h in a["sources"])
    others = "".join(f'<a href="{BASE}articles/{d}/">{E(tt)}</a>' for d, tt in more_from(a))
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{u}">
<link rel="alternate" type="application/atom+xml" title="Trend Radar AI: latest stories" href="{BASE}feed.xml">
<meta property="og:title" content="{E(head)}"><meta property="og:description" content="{E(desc)}"><meta property="og:type" content="article"><meta property="og:url" content="{u}"><meta property="og:site_name" content="Trend Radar AI"><meta property="og:image" content="{BASE}og/{a['slug']}.png"><meta property="og:image:width" content="{og_w}"><meta property="og:image:height" content="{og_h}"><meta property="og:image:alt" content="{E(head)}">{og_article}
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(head)}"><meta name="twitter:description" content="{E(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml">
<script type="application/ld+json">{ldj}</script>
<style>{ART_CSS}</style></head><body>
<main><p><a href="{BASE}">Trend Radar AI</a> / {topic_html}</p>
<article><h1>{E(t)}</h1>
{f'<p><time datetime="{PUB}">{long_date(PUB)}</time>' + (f' &middot; Updated <time datetime="{a["updated"]}">{long_date(a["updated"])}</time>' if a.get("updated") else '') + '</p>' if PUB else ""}
{correction_html}<p class="note">{AI_NOTE}</p>
{paras}
<div class="v"><iframe src="https://www.youtube-nocookie.com/embed/{a['yt']}" title="{E(a.get("videoTitle") or t)}" loading="lazy" allowfullscreen></iframe></div>
<p>{'Watch the original video on YouTube' if a.get("videoTitle") else 'Watch on YouTube'}: <a href="{yt}">{E(a.get("videoTitle") or t)}</a></p>
<h2>Sources</h2>
<ul>{srcs}</ul>
<p class="note">{E(a["closing"]) if a.get("closing") else AI_NOTE + " This page repeats what the video says and links the sources it used."}</p>
<p>More trends daily: <a href="{CH}">Trend Radar AI on YouTube</a> and on X: <a href="{X_URL}" rel="noopener">{X_URL}</a></p>
{blog_html}
<p>Which trend should we cover next? Tell us in the comments on YouTube.</p>
<h2>More from Trend Radar AI</h2>
<div class="more">{others}</div>
{ROUNDUP_LINK}
</article></main>
<footer>Trend Radar AI &middot; <a href="{CH}">YouTube channel</a> &middot; <a href="{BLOG_URL}">Blog</a> &middot; <a href="{BASE}follow/">Follow</a> &middot; X: <a href="{X_URL}" rel="noopener">{X_URL}</a></footer>
</body></html>'''

def more_from(a):
    """Two more articles from the same section, newest first.

    The block used to carry every article on the site: 69 links and 18 KB on each
    page the generator rewrote, while the pages the producer ships carry one or
    two related links and stay at 7 KB. Two is what the producer's own pages do,
    so the block looks the same whichever tool wrote the page.

    Nothing drops out of reach: every article page links its section hub in the
    breadcrumb, and the hub lists all of the section's articles."""
    rows, sec_of = [], {}
    for sec, lst in article_sections().items():
        for date, slug, title in lst:
            rows.append((date, slug, title))
            sec_of[slug] = sec
    sec = sec_of.get(a["slug"]) or a["topic"][0]
    same = sorted((r for r in rows if r[1] != a["slug"] and sec_of[r[1]] == sec),
                  key=lambda r: (r[0], r[1]), reverse=True)
    picks = same[:2]
    if not picks:
        picks = sorted((r for r in rows if r[1] != a["slug"]),
                       key=lambda r: (r[0], r[1]), reverse=True)[:2]
    return [(slug, title) for _date, slug, title in picks]

def art_lastmod(slug):
    for a in ARTICLES:
        if a["slug"] == slug: return art_modified(a) or art_published(a) or page_date(slug)
    # A hand-made page (pkg62 onward) states its own date in its JSON-LD, so read
    # it back instead of keeping a second hand-maintained table in step: every new
    # package used to land in the sitemap with no lastmod at all.
    return page_date(slug) or ART_PUBLISHED.get(slug)

def page_date(slug):
    """The publish date a page states about itself, as YYYY-MM-DD, or None.

    A page generated from ARTICLES carries its date in the ARTICLES record, but a
    page written later (pkg79 onward) is not in that list, so art_lastmod() knows
    no date for it. The page does: its NewsArticle JSON-LD has datePublished and
    its byline carries <time datetime="...">. Reading it back keeps the feed
    ordered by the date the page itself claims."""
    page = os.path.join(ROOT, "articles", slug, "index.html")
    if not os.path.isfile(page):
        return None
    body = open(page, encoding="utf8").read()
    m = re.search(r'"datePublished"\s*:\s*"([0-9]{4}-[0-9]{2}-[0-9]{2})', body)
    if not m:
        m = re.search(r'<time[^>]*datetime="([0-9]{4}-[0-9]{2}-[0-9]{2})', body)
    return m.group(1) if m else None

SECTION_LABEL = {slug: label for slug, label, _t, _d, _k in TOPICS}

def ensure_article_titles():
    """Every article page says the site's name in its title.

    Pages built from ARTICLES get it in the builder. The pages written by hand outside
    that list did not, which is how 55 of the 96 ended up without it. A page that
    already carries the brand is left exactly as it is - that title was written on
    purpose. A page that does not gets fit_article_title(): the headline shortened at a
    word boundary, or the short headline written for it in ART_TAGS where a cut would
    lose the story."""
    adir = os.path.join(ROOT, "articles")
    if not os.path.isdir(adir):
        return 0
    changed = 0
    for d in sorted(os.listdir(adir)):
        p = os.path.join(adir, d, "index.html")
        if not os.path.isfile(p):
            continue
        body = open(p, encoding="utf8").read()
        m = re.search(r"<title>([^<]*)</title>", body)
        if not m:
            continue
        cur = html.unescape(m.group(1))
        if d not in ART_TAGS and cur.endswith(ART_BRAND):
            # A page whose title was written with the brand already: leave it exactly
            # as it is. A curated headline in ART_TAGS stays authoritative, so a fix
            # to one reaches the page even after the first build gave it a title.
            continue
        new = fit_article_title(ART_TAGS.get(d, cur))
        if new == cur:
            continue
        open(p, "w", encoding="utf8").write(body[:m.start(1)] + html.escape(new) + body[m.end(1):])
        changed += 1
    return changed


def ensure_article_breadcrumb():
    """Give a hand-made article page the same BreadcrumbList the built pages carry.

    Pages written by hand from a producer package (pkg79 onward) ship their own
    JSON-LD with a single NewsArticle node and no BreadcrumbList, while the page
    shows the trail "Trend Radar AI / <section>" to the reader. This adds the
    matching node to @graph, derived from that visible trail, and leaves every
    other byte of the page alone. Idempotent: a page that already has one is
    skipped, so running the build twice changes nothing.
    """
    adir = os.path.join(ROOT, "articles")
    if not os.path.isdir(adir):
        return 0
    changed = 0
    for slug in sorted(os.listdir(adir)):
        page = os.path.join(adir, slug, "index.html")
        if not os.path.isfile(page):
            continue
        # A held page keeps every byte it has until an editor clears it: a new
        # structured-data node changes how the page is read out, which is the same
        # distribution question the Open Graph hold answers.
        if slug in OG_HELD_PAGES:
            continue
        body = open(page, encoding="utf8").read()
        if "BreadcrumbList" in body:
            continue
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', body, re.S)
        if not m:
            continue
        try:
            ld = json.loads(m.group(1))
        except ValueError:
            continue
        graph = ld.get("@graph")
        if not isinstance(graph, list):
            # A hand-written page can carry a single node instead of a @graph
            # (elevenlabs-33b-valuation does). Wrapping it keeps the node's own
            # fields byte for byte and gives the page the same graph shape the
            # built pages have, so the breadcrumb has somewhere to go.
            if not isinstance(ld.get("@type"), str):
                continue
            ld = {"@context": ld.get("@context", "https://schema.org"), "@graph": [ld]}
            graph = ld["@graph"]
        sec = re.search(r'trendradar/([a-z-]+)/">', body)
        section = sec.group(1) if sec else None
        if not section or section not in SECTION_LABEL:
            continue
        crumbs = [{"@type": "ListItem", "position": 1, "name": "Trend Radar AI", "item": BASE}]
        crumbs.append({"@type": "ListItem", "position": 2, "name": SECTION_LABEL[section],
                       "item": f"{BASE}{section}/"})
        crumbs.append({"@type": "ListItem", "position": 3,
                       "name": (re.search(r"<h1>(.*?)</h1>", body, re.S).group(1).strip()
                                if re.search(r"<h1>(.*?)</h1>", body, re.S) else slug),
                       "item": f"{BASE}articles/{slug}/"})
        graph.append({"@type": "BreadcrumbList", "itemListElement": crumbs})
        new_ld = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
        body = body[:m.start(1)] + new_ld + body[m.end(1):]
        open(page, "w", encoding="utf8").write(body)
        changed += 1
    return changed

def card_date(slug):
    """The date an article card shows: the same one the feed and the sitemap order by.

    A card that says only "Article" makes a hub of fifty-five stories look undated, and
    a reader cannot tell what is new. The date is the page's own, never a second table."""
    return feed_date(slug) or ""


def feed_date(slug):
    """The date the feed orders an article by: the recorded one, else the page's."""
    return art_lastmod(slug) or page_date(slug)

PACKAGE_VIDEO_FILE = os.path.join(ROOT, "packages-video.json")


def package_videos():
    """slug -> YouTube id for the article packages that were written by hand.

    A package arrives as a finished page plus an OG image, so nothing in the
    build knows which video belongs to it. The producer reports the confirmed id
    once the video is live; it lands in packages-video.json and the build fills
    the page in. An empty or malformed entry is skipped, never guessed."""
    try:
        with open(PACKAGE_VIDEO_FILE, encoding="utf8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    out = {}
    for slug, v in data.items():
        if not isinstance(slug, str):
            continue
        # A bare string is the id alone; the object form carries the extras a
        # VideoObject wants (the confirmed duration, a publish time).
        entry = {"id": v} if isinstance(v, str) else dict(v or {})
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", str(entry.get("id", ""))):
            continue
        out[slug] = entry
    return out


def ensure_package_video(page, entry):
    """Give a hand-made article page the player and VideoObject the built pages carry.

    Built pages put a lazy youtube-nocookie player after the story and describe
    the video in @graph, including the uploadDate Google wants. A package page
    has neither, so a reader who arrives from the video description gets text
    only and the page never says which video it is. This adds both, using the
    headline and description the page already states, and drops the producer's
    "publishing today" line, which stops being true once the player is there.

    Idempotent, and it also tops up a page that already got a player from an
    earlier pass: a VideoObject without uploadDate is completed in place, and a
    duration the producer confirmed is added if it is missing. Returns True when
    the page changed."""
    yt = entry["id"]
    body = open(page, encoding="utf8").read()
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', body, re.S)
    if not m:
        return False
    try:
        ld = json.loads(m.group(1))
    except ValueError:
        return False
    graph = ld.get("@graph")
    if not isinstance(graph, list):
        return False
    news = next((n for n in graph if isinstance(n, dict) and n.get("@type") == "NewsArticle"), None)
    if not news:
        return False
    h1 = re.search(r"<h1>(.*?)</h1>", body, re.S)
    title = html.unescape(h1.group(1).strip()) if h1 else news.get("headline", "")
    desc = news.get("description", "")
    # The page states the day it covers; that is the publish day of its video.
    day = entry.get("upload_date") or news.get("datePublished")
    up = entry.get("upload_date") or (day + "T00:00:00+00:00" if day else None)
    changed = False
    if "youtube-nocookie.com/embed/" not in body:
        E = html.escape
        player = (f'<div class="v"><iframe src="https://www.youtube-nocookie.com/embed/{yt}" '
                  f'title="{E(title)}" loading="lazy" allowfullscreen></iframe></div>\n'
                  f'<p>Watch on YouTube: <a href="https://www.youtube.com/shorts/{yt}">{E(title)}</a></p>\n')
        if "<h2>Sources</h2>" in body:
            body = body.replace("<h2>Sources</h2>", player + "<h2>Sources</h2>", 1)
        else:
            body = body.replace("</article>", player + "</article>", 1)
        # Either wording of the availability note goes once the player is there:
        # the producer's "publishing today" line, and the neutral "not yet
        # available" line a held story carries, which stops being true the moment
        # the video is added.
        body = re.sub(r'<p class="note">(?:The video for this story is publishing today|A short video for this story is not yet available)[^<]*</p>\n?', "", body)
        changed = True
    vo = next((n for n in graph if isinstance(n, dict) and n.get("@type") == "VideoObject"), None)
    if vo is None:
        vo = {"@type": "VideoObject", "name": title, "description": desc,
              "thumbnailUrl": f"https://img.youtube.com/vi/{yt}/hqdefault.jpg",
              "contentUrl": f"https://www.youtube.com/shorts/{yt}",
              "embedUrl": f"https://www.youtube.com/embed/{yt}"}
        if up:
            vo["uploadDate"] = up
        if entry.get("duration"):
            vo["duration"] = entry["duration"]
        graph.append(vo)
        changed = True
    else:
        # A recorded time wins over the midnight the page date gives: the page
        # already has a VideoObject from an earlier pass, and the producer's
        # readback is the better answer.
        if up and vo.get("uploadDate") != up and (entry.get("upload_date") or not vo.get("uploadDate")):
            vo["uploadDate"] = up
            changed = True
        if entry.get("duration") and not vo.get("duration"):
            vo["duration"] = entry["duration"]
            changed = True
    if not changed:
        return False
    new_ld = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    # Re-find the block: the edits above (player, meta tags) move every offset after
    # them, so the match taken before those edits no longer points at the script.
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', body, re.S)
    body = body[:m.start(1)] + new_ld + body[m.end(1):]
    open(page, "w", encoding="utf8").write(body)
    return True


def ensure_package_videos():
    """Fill in the player for every package that has a confirmed video id."""
    changed = 0
    for slug, entry in sorted(package_videos().items()):
        page = os.path.join(ROOT, "articles", slug, "index.html")
        if os.path.isfile(page) and ensure_package_video(page, entry):
            changed += 1
    return changed



# Named-person obituary headlines. These four stay out of the Open Graph pass until
# an editor has verified the source behind the headline: a wider preview is a
# distribution decision, not a metadata one. This guard is for named-person
# obituaries only, not for casualty or disaster articles, which this pass covers
# like any other story.
OG_HELD_PAGES = {
    "pkg62-warren-buffett-dies",
    "pkg64-michael-caine",
    "pkg72-chi-mcbride-dies-at-65",
    "pkg93-don-mclean-dies-at-81",
}


def ensure_roundup_link():
    """Give a hand-made article page the roundup link the built pages carry.

    Pages written by hand from a producer package have the same
    <h2>More from Trend Radar AI</h2><div class="more"> block, so the link goes in
    there, last, exactly as the template writes it. A page that already carries it is
    skipped, so running the build twice changes nothing."""
    adir = os.path.join(ROOT, "articles")
    if not os.path.isdir(adir):
        return 0
    changed = 0
    for slug in sorted(os.listdir(adir)):
        page = os.path.join(adir, slug, "index.html")
        if not os.path.isfile(page):
            continue
        body = open(page, encoding="utf8").read()
        if f"{BASE}weekly-roundup/" in body:
            continue
        m = re.search(r'<div class="more">[\s\S]*?</div>', body)
        if not m:
            continue
        body = body[:m.end()] + chr(10) + ROUNDUP_LINK + body[m.end():]
        open(page, "w", encoding="utf8").write(body)
        changed += 1
    return changed


def ensure_blog_footer():
    """Put the blog link in the footer of every page that is missing it.

    The home, the hubs and the built articles get it from their templates; the
    hand-written package pages are patched here. The position is fixed: right
    after the YouTube channel link, the same place the template writes it, so
    every footer reads the same whichever tool wrote the page. A page that
    already carries the link in that position is skipped, and a page that carries
    it anywhere else is moved, so running the build twice changes nothing.
    Returns how many pages changed."""
    changed = 0
    link = f'<a href="{BLOG_URL}">Blog</a>'
    misplaced = f' &middot; {link}</footer>'
    yt = f'<a href="{CH}">YouTube channel</a>'
    for root, _dirs, files in os.walk(ROOT):
        if os.sep + ".git" in root or os.sep + "og" in root:
            continue
        for name in files:
            if name != "index.html":
                continue
            page = os.path.join(root, name)
            body = open(page, encoding="utf8").read()
            if "</footer>" not in body:
                continue
            before = body
            # an earlier pass appended it at the end of the footer; move it
            body = body.replace(misplaced, "</footer>", 1)
            if f'{yt} &middot; {link}' not in body:
                if yt in body:
                    body = body.replace(yt, f'{yt} &middot; {link}', 1)
                else:
                    # a footer with no links at all (the follow page): the blog is the
                    # only link there, so it cannot sit in the wrong place
                    body = body.replace("</footer>", f' &middot; {link}</footer>', 1)
            if body != before:
                open(page, "w", encoding="utf8").write(body)
                changed += 1
    return changed


def ensure_article_blog_link():
    """Give a hand-written article page the link to its own blog post.

    Built pages get the line from build_article(); a package page written by hand
    gets it here, right after the "More trends daily" line, which every article
    page carries. Only the slugs in BLOG_POSTS are touched - those are the posts
    that embed the very same upload. Idempotent; returns how many pages changed."""
    changed = 0
    adir = os.path.join(ROOT, "articles")
    if not os.path.isdir(adir):
        return 0
    for slug, (url, title) in sorted(BLOG_POSTS.items()):
        page = os.path.join(adir, slug, "index.html")
        if not os.path.isfile(page):
            continue
        body = open(page, encoding="utf8").read()
        if url in body:
            continue
        line = f'<p>Read this story on the blog: <a href="{url}">{html.escape(title)}</a></p>'
        m = re.search(r"<p>More trends daily:[\s\S]*?</p>", body)
        if not m:
            continue
        body = body[:m.end()] + chr(10) + line + body[m.end():]
        open(page, "w", encoding="utf8").write(body)
        changed += 1
    return changed


def ensure_article_og(only=None):
    """Give every article page the Open Graph article tags it is missing.

    og:type=article says the page is a story but not which section it sits in, so a
    link preview drops it. Built pages get the tag from build_article(); a
    hand-written package page states its section in its breadcrumb, so the same tag
    is added from that. No article:published_time is added: these pages record the
    day they cover, not a clock time, and Open Graph wants both. Idempotent;
    returns how many pages changed.

    A headline that asserts a death is held out of this pass and left exactly as it
    is, for editorial review: the tag would widen how the page is previewed, and
    that is not a call this change should make."""
    changed = 0
    adir = os.path.join(ROOT, "articles")
    for d in sorted(os.listdir(adir)):
        page = os.path.join(adir, d, "index.html")
        if not os.path.isfile(page):
            continue
        if d in OG_HELD_PAGES:
            continue
        if only is not None and d not in only:
            continue
        body = open(page, encoding="utf8").read()
        if "article:section" in body:
            continue
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', body, re.S)
        if not m:
            continue
        try:
            graph = json.loads(m.group(1)).get("@graph") or []
        except ValueError:
            continue
        section = None
        for crumb in graph:
            if isinstance(crumb, dict) and crumb.get("@type") == "BreadcrumbList":
                items = crumb.get("itemListElement") or []
                if len(items) > 1 and isinstance(items[1], dict):
                    section = items[1].get("name")
                break
        if not section:
            continue
        tags = f'<meta property="article:section" content="{html.escape(section)}">'
        anchor_tag = '<meta name="twitter:card"' if '<meta name="twitter:card"' in body else "</head>"
        body = body.replace(anchor_tag, tags + anchor_tag, 1)
        open(page, "w", encoding="utf8").write(body)
        changed += 1
    return changed


def feed_articles():
    """Every article page on disk as (slug, title, date) for the Atom feed.

    Same source the sitemap and the homepage lists read: the articles/ directory.
    A page built from ARTICLES takes its title from there and its date from the
    recorded publish date; a hand-written page takes its <h1>. A page with no
    recorded date is left out of a feed that orders by date."""
    out = []
    adir = os.path.join(ROOT, "articles")
    if not os.path.isdir(adir):
        return out
    known = {a["slug"]: a for a in ARTICLES}
    for d in sorted(os.listdir(adir)):
        page = os.path.join(adir, d, "index.html")
        if not os.path.isfile(page):
            continue
        date = feed_date(d)
        if not date:
            continue
        if d in known:
            title = known[d]["title"]
        else:
            m = re.search(r"<h1>(.*?)</h1>", open(page, encoding="utf8").read(), re.S)
            if not m:
                continue
            title = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        out.append((d, title, date))
    return out

def article_summary(slug):
    """The description the page itself carries, for the feed entry's <summary>.

    Every article page states one in its meta description, written when the page was
    built or shipped, so the feed repeats what the page already says instead of a
    summary invented here. Empty when the page has none: an entry without a summary is
    better than one with a sentence nobody approved."""
    if slug == ROUNDUP_SLUG:
        page = os.path.join(ROOT, ROUNDUP_SLUG, "index.html")
    else:
        page = os.path.join(ROOT, "articles", slug, "index.html")
    if not os.path.isfile(page):
        return ""
    m = re.search(r'<meta name="description" content="([^"]*)"', open(page, encoding="utf8").read())
    return re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""


def extra_articles():
    """Article pages that exist on disk but are not built from ARTICLES (written by hand): (slug, title)."""
    out = []
    adir = os.path.join(ROOT, "articles")
    known = {a["slug"] for a in ARTICLES}
    if os.path.isdir(adir):
        for d in sorted(os.listdir(adir)):
            p = os.path.join(adir, d, "index.html")
            if d in known or not os.path.isfile(p): continue
            m = re.search(r"<h1>(.*?)</h1>", open(p, encoding="utf8").read(), re.S)
            if m: out.append((d, html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()))
    return out

def og_cards():
    """Draw og/<slug>.png link-preview cards for any article that lacks one (PIL only; skipped silently without it)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return
    W, H = 1200, 630
    BG, WHITE, RING, DOT = (5, 11, 26), (240, 246, 255), (8, 33, 49), (42, 63, 32)
    CYAN, LIME, SUB = (34, 211, 238), (163, 230, 53), (150, 170, 200)
    FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    try:
        f_pill = ImageFont.truetype(FB, 30)
        f_s = ImageFont.truetype(FR, 29)
    except Exception:
        return
    def wrap(d, text, font, maxw):
        lines, cur = [], ''
        for w_ in text.split(' '):
            t = (cur + ' ' + w_).strip()
            if d.textlength(t, font=font) <= maxw: cur = t
            else: lines.append(cur); cur = w_
        if cur: lines.append(cur)
        return lines
    def draw(slug, title, topic, dt):
        im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
        cx, cy = 870, 510
        for r in range(90, 900, 85):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=RING, width=2)
        d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=DOT)
        tw = d.textlength('TREND RADAR AI', font=f_pill)
        d.rounded_rectangle([60, 52, 60 + tw + 56, 112], radius=30, outline=CYAN, width=3)
        d.text((88, 68), 'TREND RADAR AI', font=f_pill, fill=CYAN)
        size = 64
        while size > 34:
            f_t = ImageFont.truetype(FB, size)
            lines = wrap(d, title, f_t, W - 140)
            if len(lines) <= 3: break
            size -= 4
        y = 190
        for ln in lines:
            d.text((70, y), ln, font=f_t, fill=WHITE); y += int(size * 1.25)
        d.rectangle([70, y + 22, 150, y + 30], fill=LIME)
        d.text((70, 548), f'{topic} \u00b7 {dt}', font=f_s, fill=SUB)
        d.text((70, 588), 'bishoynabilanis.github.io/trendradar', font=f_s, fill=SUB)
        im.save(os.path.join(ROOT, 'og', slug + '.png'))
    os.makedirs(os.path.join(ROOT, 'og'), exist_ok=True)
    for a in ARTICLES:
        p = os.path.join(ROOT, 'og', a['slug'] + '.png')
        if not os.path.exists(p):
            dt = ART_PUBLISHED.get(a['slug'], '')
            draw(a['slug'], a['title'], a['topic'][1], dt or art_lastmod(a['slug']) or '')
    for slug, tt in extra_articles():
        p = os.path.join(ROOT, 'og', slug + '.png')
        if not os.path.exists(p):
            s = open(os.path.join(ROOT, 'articles', slug, 'index.html')).read()
            mt = re.search(r'<h1>([^<]+)</h1>', s)
            md = re.search(r'"datePublished": "([^"]+)"', s)
            mb = re.search(r'trendradar/[a-z-]+/">([^<]+)</a></p>', s)
            draw(slug, html.unescape(mt.group(1)) if mt else tt, mb.group(1) if mb else '', (md.group(1)[:10] if md else art_lastmod(slug) or ''))


def build_articles(live_topics):
    for a in ARTICLES:
        d = os.path.join(ROOT, "articles", a["slug"])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf8").write(build_article(a, live_topics))
    normalize_more_blocks()

MORE_HEADING = "<h2>More from Trend Radar AI</h2>"
MORE_CSS = ".more a{display:block;padding:10px 0}"

def normalize_more_blocks():
    """Put every article page on the same More-from shape, whoever built it.

    A page that arrives from the producer keeps its own markup, so two things
    drift: an older batch (pkg60..pkg64) still carries 30-plus links in the
    block, and a page written by hand (elevenlabs-33b-valuation) has no block at
    all. Both are fixed here, and only here, so a page added tomorrow gets the
    same treatment without anyone remembering to run something else: an existing
    block with more than two links is rewritten, a missing block is inserted
    before </article> together with the one CSS rule it needs. The article
    itself is left byte for byte."""
    adir = os.path.join(ROOT, "articles")
    if not os.path.isdir(adir):
        return
    for d in sorted(os.listdir(adir)):
        page = os.path.join(adir, d, "index.html")
        if not os.path.isfile(page):
            continue
        body = open(page, encoding="utf8").read()
        links = "".join(f'<a href="{BASE}articles/{slug}/">{html.escape(title)}</a>'
                        for slug, title in more_from({"slug": d, "topic": (None, None)}))
        if not links:
            continue
        m = re.search(r'(<div class="more">)(.*?)(</div>)', body, re.S)
        if m:
            if len(re.findall(r'<a href="', m.group(2))) <= 2:
                continue
            body = body[:m.start(2)] + links + body[m.end(2):]
        else:
            if MORE_HEADING in body or "</article>" not in body:
                continue
            block = f'{MORE_HEADING}\n<div class="more">{links}</div>\n'
            body = body.replace("</article>", block + "</article>", 1)
            if MORE_CSS not in body:
                body = body.replace("</style>", MORE_CSS + "</style>", 1)
        open(page, "w", encoding="utf8").write(body)

def article_sections():
    """Articles grouped by the section their own page links to: {section_slug: [(date, slug, title)]}.

    Every article page already links to its section hub (pkg79 -> /ai/), so the
    grouping comes from the page itself and needs no second source of truth. An
    article whose page links no section is left out rather than guessed into one."""
    out = {s: [] for s, *_ in TOPICS}
    adir = os.path.join(ROOT, "articles")
    if not os.path.isdir(adir):
        return out
    known = {a["slug"]: a["title"] for a in ARTICLES}
    known.update(dict(extra_articles()))
    for d in sorted(os.listdir(adir)):
        page_path = os.path.join(adir, d, "index.html")
        if not os.path.isfile(page_path):
            continue
        body = open(page_path, encoding="utf8").read()
        title = known.get(d)
        if not title:
            m = re.search(r"<h1>(.*?)</h1>", body, re.S)
            if not m:
                continue
            title = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        for slug, *_ in TOPICS:
            if f'href="{BASE}{slug}/"' in body:
                out[slug].append((card_date(d), d, title))
                break
    for slug in out:
        out[slug].sort(key=lambda r: (r[0], r[1]), reverse=True)
    return out

def roundup_stories():
    """Every article on the site published after the last roundup: (date, slug, title), newest first.

    The source is the same one the feed and the sitemap read - the articles/ directory -
    so the page cannot list a story the site does not have."""
    rows = [(d, slug, title) for slug, title, d in feed_articles() if d > ROUNDUP_FROM]
    rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return rows


def roundup_updated():
    """The day the roundup now covers up to: its newest story, or the last roundup video."""
    rows = roundup_stories()
    return rows[0][0] if rows else ROUNDUP_FROM


def stamp(d):
    """A date the reader sees and a machine can read: the same day inside <time datetime>.

    The roundup printed its dates as plain text, so nothing in the markup said "this is
    when the story was published" - the one thing Google's byline-date guidance asks a
    collection page to state (idea 266). A story with no date gets no <time> rather than
    a guessed one."""
    return f'<time datetime="{d}">{d}</time>' if d else ""


def roundup_html():
    """The stories since the last roundup, grouped by the week they were published in."""
    rows = roundup_stories()
    if not rows:
        return ""
    weeks = {}
    for d, slug, title in rows:
        day = date.fromisoformat(d)
        start = (day - timedelta(days=day.weekday())).isoformat()
        weeks.setdefault(start, []).append((d, slug, title))
    blocks = []
    for start in sorted(weeks, reverse=True):
        items = "".join(
            f'<a class="s" href="{BASE}articles/{slug}/"><b>{html.escape(title)}</b>'
            f'<span>{stamp(d)} &middot; Article &middot; sources</span></a>'
            for d, slug, title in weeks[start])
        blocks.append(f'<h3>Week of {stamp(start)}</h3><div class="steps">{items}</div>')
    return ('<section id="stories"><h2>Stories since the last roundup</h2>'
            f'<p class="sub">Every story published on the site since {ROUNDUP_FROM}, newest first.</p>'
            + "".join(blocks) + "</section>")


def article_hub_html(arts):
    """The section's own articles, listed on the section page.

    The homepage listed all of them and the section pages listed none, so a reader
    on /ai/ could not reach an AI article without going back to the homepage."""
    if not arts:
        return ""
    items = "".join(
        f'<a class="s" href="{BASE}articles/{d}/"><b>{html.escape(t)}</b>'
        f'<span>{d_date} &middot; Article &middot; sources</span></a>'
        for d_date, d, t in arts)
    return f'<section id="articles"><h2>Articles in this section</h2><p class="sub">Each story with its sources.</p><div class="steps">{items}</div></section>'

def article_list_html():
    og_cards()
    rows = [(card_date(a["slug"]), a["slug"], html.escape(a["title"])) for a in ARTICLES]
    rows += [(card_date(d), d, html.escape(tt)) for d, tt in extra_articles()]
    # The section hubs list their stories newest first; the home page listed them in the
    # order of the ARTICLES source, so the same story sat at a different place depending
    # on which page you were on. Same key as article_sections(), so the two agree.
    rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
    items = "".join(f'<a class="s" href="{BASE}articles/{s}/"><b>{t}</b><span>{d} &middot; Article &middot; sources</span></a>'
                    for d, s, t in rows)
    return f'<section id="articles"><h2>Articles</h2><p class="sub">Each story with its sources.</p><div class="steps">{items}</div></section>'


# Hand-written video descriptions for a package whose script opener is a single sentence
# over 200 chars, so no sentence cut fits. Wording strictly from the package's own script.
VID_DESCS = {"6n5kEY8-YnQ": "Taiwan's DPP won 10 of 22 races in the November 28 local elections, the KMT won 11 and an independent kept one, Focus Taiwan reports; results await Central Election Commission confirmation.",
    "YBt6PX4xN4Q": "Spain's conservative PP and far-right Vox won a combined majority in the November 29, 2026 general election, and Prime Minister Pedro Sanchez conceded defeat (Reuters, Al Jazeera).",
    "9gVRxzb-Wkc": "Indonesian President Prabowo Subianto accused ex-police chief Listyo Sigit Prabowo (no relation) of a treason plot to remove him and of wanting to \"kill\" him (AP, Straits Times, Jakarta Globe)."}

def restore_descs(store, articles):
    """Older videos can still carry a bare "Read the full story: <url>" line as their
    description: the channel feed no longer lists them, so the prefix skip cannot fix
    them. Restore each from its own package's script text, capped like a feed desc.
    A stored desc that is still a byte-prefix of that script text was machine-derived
    from it, so it is recomputed too; a hand-written or channel-supplied desc is not."""
    by_yt = {a["yt"]: a for a in articles}
    n = 0
    for v in store.values():
        d = v.get("desc", "")
        if v["id"] in VID_DESCS:
            t = VID_DESCS[v["id"]]
            if t != d: v["desc"] = t; n += 1
            continue
        a = by_yt.get(v["id"])
        if not a: continue
        s = a["script"][0]
        t = trim_desc(s)
        if d.startswith("Read the full story:") or not d or (s.startswith(d) and d != t):
            if t != d: v["desc"] = t; n += 1
    return n

def mark_truncated_descs(store):
    """YouTube itself truncates a video description at 200 chars, mid-word, before the feed
    reaches us. A stored desc that is exactly 200 chars and does not end a sentence is such
    a cut: mark it with an ellipsis so nobody reads a dangling word as the ending."""
    n = 0
    for v in store.values():
        d = v.get("desc", "")
        if len(d) == 200 and not d.endswith((".", "!", "?", "...", '"', ")")):
            v["desc"] = d[:196].rsplit(" ", 1)[0].rstrip(" ,:;-|") + " ..."; n += 1
    return n

def refresh_follow_fallback(atom, path):
    """Keep the Follow page usable before or without its existing JSON request.

    Two blocks come from the same feed: the video cards from the channel's
    entries, and the stories list from the article entries. The feed carries both
    now, so a reader with JavaScript off — or before the fetch lands — sees the
    stories the site published today, not only the last three videos."""
    ns = {"a": "http://www.w3.org/2005/Atom"}
    cards, stories = [], []
    seen = set()
    for entry in ElementTree.fromstring(atom).findall("a:entry", ns):
        title = (entry.findtext("a:title", "", ns) or "").strip()
        link = entry.find('a:link[@rel="alternate"]', ns)
        url = link.get("href", "") if link is not None else ""
        if not title or not url:
            continue
        published = (entry.findtext("a:updated", "", ns) or "")[:10]
        match = re.fullmatch(r"https://www\.youtube\.com/(?:shorts/|watch\?v=)([A-Za-z0-9_-]{11})", url)
        if match:
            if len(cards) < 3 and match[1] not in seen:
                vid = match[1]
                seen.add(vid)
                cards.append(f'<a class="v" href="{html.escape(url)}" rel="noopener">'
                             f'<div class="t" style="background-image:url(https://i.ytimg.com/vi/{vid}/hqdefault.jpg)"></div>'
                             f'<h3>{html.escape(title)}</h3><p>{html.escape(published)}</p></a>')
        elif url.startswith(f"{BASE}articles/") and url.endswith("/") and len(stories) < 5:
            stories.append(f'<li><a href="{html.escape(url)}"><b>{html.escape(title)}</b>'
                           f'<span>{html.escape(published)}</span></a></li>')
    if not cards and not stories:
        return
    with open(path, encoding="utf8") as file:
        page = file.read()
    for start, end, rows in (
        ("<!-- follow-videos:start -->", "<!-- follow-videos:end -->", cards),
        ("<!-- follow-stories:start -->", "<!-- follow-stories:end -->", stories),
    ):
        if not rows:
            continue
        before, found, rest = page.partition(start)
        _, closed, after = rest.partition(end)
        if not (found and closed):
            raise ValueError(f"Follow markers missing: {start}")
        page = before + start + "\n" + "\n".join(rows) + "\n" + end + after
    with open(path, "w", encoding="utf8") as file:
        file.write(page)


def refresh_follow_topics(path, live):
    """Put the site's topic hubs on the Follow page.

    The Follow page is where the bio links land, and it listed five stories, the
    roundup and the platforms - but no way into a topic, so a reader arriving from a
    bio had to go back to the homepage to pick one. The links are written from TOPICS,
    the same list the homepage block uses, so a renamed or dropped section cannot
    leave a dead link behind."""
    if not os.path.isfile(path):
        return
    # The roundup is linked from the block right above this one, so it is not repeated here.
    links = "".join(f'<a href="{BASE}{s}/">{html.escape(l)}</a>'
                    for s, l, *_ in TOPICS if s in live and s != ROUNDUP_SLUG)
    with open(path, encoding="utf8") as file:
        page = file.read()
    start, end = "<!-- follow-topics:start -->", "<!-- follow-topics:end -->"
    before, found, rest = page.partition(start)
    _, closed, after = rest.partition(end)
    if not (found and closed):
        raise ValueError(f"Follow markers missing: {start}")
    new = before + start + "\n" + links + "\n" + end + after
    if new != page:
        with open(path, "w", encoding="utf8") as file:
            file.write(new)


E_ = html.escape


def build_404():
    """A missing path lands on the site, not on GitHub's generic page.

    GitHub Pages serves 404.html for any path it cannot match, and it keeps the
    404 status, so this is not a soft-404: it is the same answer with a way back.
    The sections and the latest stories come from the same data the hubs use, so a
    reader who follows an old link still has somewhere to go. English, like the
    rest of the site.
    """
    sections = "".join(
        f'<li><a href="{BASE}{slug}/">{E_(label)}</a></li>'
        for slug, label in [(t[0], t[1]) for t in TOPICS])
    latest = "".join(
        f'<li><a href="{BASE}articles/{slug}/">{E_(title)}</a></li>'
        for _date, slug, title in sorted(
            [r for rows in article_sections().values() for r in rows],
            key=lambda r: (r[0], r[1]), reverse=True)[:3])
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Page not found | Trend Radar AI</title>
<meta name="robots" content="noindex,follow">
<link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml">
<style>{ART_CSS}</style></head><body>
<main><h1>That page isn't here</h1>
<p>The link may be old, or the story may have moved. Everything we publish is one click away:</p>
<p><a href="{BASE}">Trend Radar AI home</a></p>
<h2>Sections</h2>
<ul>{sections}</ul>
<h2>Latest stories</h2>
<ul>{latest}</ul>
<p>More trends daily: <a href="{CH}">Trend Radar AI on YouTube</a> and on X: <a href="{X_URL}" rel="noopener">{X_URL}</a></p>
</main>
<footer>Trend Radar AI &middot; <a href="{CH}">YouTube channel</a> &middot; <a href="{BLOG_URL}">Blog</a> &middot; <a href="{BASE}follow/">Follow</a></footer>
</body></html>'''


def main():
    store = {v["id"]: v for v in load_store()}
    try:
        for v in fetch_feed():
            store[v["id"]] = {**store.get(v["id"], {}), **v}
    except Exception as e:
        print("feed failed, using stored videos:", e, file=sys.stderr)
        if not store: sys.exit(1)
    DESC_FIX = {'His son Courtney confirmed the death, calling it "very unexpected" (Variety).':
                'His son Courtney McBride confirmed the death to CBS News (BBC) and told TMZ it was "very unexpected" (Variety).'}
    for v in store.values():
        for old, new in DESC_FIX.items():
            if old in v.get("desc", ""): v["desc"] = v["desc"].replace(old, new)
    restore_descs(store, ARTICLES)
    mark_truncated_descs(store)
    vids = sorted(store.values(), key=lambda v: (v["date"], v.get("ts") or "", v["id"]), reverse=True)
    json.dump(vids, open(os.path.join(ROOT, "videos.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)

    by = {s: [] for s, *_ in TOPICS}
    for v in vids:
        for s in topics_of(v): by[s].append(v)
    live = [s for s, *_ in TOPICS if by[s]]

    VIDEO_UPLOAD.update({v["id"]: v["ts"] for v in vids if v.get("ts")})
    build_articles(live)
    org = [{"@type": "Organization", "name": "Trend Radar AI", "url": BASE, "sameAs": [CH]}]
    # topic hub cards for home
    hub = '<section id="topics"><h2>Browse by topic</h2><p class="sub">Pick what you care about.</p><div class="steps">' + "".join(
        f'<a class="s" href="{BASE}{s}/"><b>{l}</b><span>{len(by[s])} video{"s" if len(by[s]) != 1 else ""}</span></a>'
        for s, l, *_ in TOPICS if s in live) + "</div></section>" + article_list_html()
    home = page(BASE, "AI and Tech Trends in Short Videos | Trend Radar AI",
                trend_desc("Trend Radar AI tracks what the world is talking about, AI first. Trends in AI, tech, business and world news as clear videos and Shorts.", vids),
                'Trend Radar <span>AI</span>',
                "We track what the world is talking about and turn the biggest trends in AI, tech, business and world news into clear videos and Shorts.",
                vids[:12], live, "", hero=True, extra_ld=org, extra_html=hub, desc_cap=300)
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf8").write(home)

    urls = [(BASE, vids[0]["date"] if vids else str(date.today()))]
    arts_by_section = article_sections()
    for slug, label, title, desc, _ in TOPICS:
        d = os.path.join(ROOT, slug)
        if not by[slug]:
            if os.path.isdir(d):
                for f in os.listdir(d): os.remove(os.path.join(d, f))
                os.rmdir(d)
            continue
        os.makedirs(d, exist_ok=True)
        u = f"{BASE}{slug}/"
        extra = roundup_html() if slug == ROUNDUP_SLUG else article_hub_html(arts_by_section.get(slug, []))
        p = page(u, hub_title(slug, label, by[slug]), trend_desc(desc, by[slug]), f"{label} <span>on Trend Radar</span>", desc, by[slug], live, slug,
                 extra_ld=org + [{"@type": "CollectionPage", "name": title, "url": u,
                                   **({"dateModified": roundup_updated(), "datePublished": ROUNDUP_PUBLISHED}
                                      if slug == ROUNDUP_SLUG else {})}],
                 extra_html=extra)
        open(os.path.join(d, "index.html"), "w", encoding="utf8").write(p)
        urls.append((u, roundup_updated() if slug == ROUNDUP_SLUG else by[slug][0]["date"]))
    ensure_article_titles()
    ensure_article_breadcrumb()
    ensure_package_videos()
    ensure_article_og()
    ensure_roundup_link()
    ensure_article_blog_link()
    ensure_blog_footer()
    adir = os.path.join(ROOT, "articles")
    if os.path.isdir(adir):
        for a in sorted(os.listdir(adir)):
            ap = os.path.join(adir, a, "index.html")
            if os.path.isfile(ap):
                urls.append((f"{BASE}articles/{a}/", art_lastmod(a)))
    if os.path.isfile(os.path.join(ROOT, "follow", "index.html")):
        # The Follow page is the one page with no date of its own: its two blocks are the
        # newest three videos and the newest five stories, rebuilt from the feed. Its last
        # change is therefore the newest thing it shows, taken from the same lists rather
        # than assumed - a date written by hand here went stale the first time it moved.
        follow_dates = [v["date"] for v in vids[:3]] + [d for _, _, d in feed_articles()]
        urls.append((f"{BASE}follow/", max(follow_dates) if follow_dates else None))
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(
        f"<url><loc>{u}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>" for u, d in urls) + "</urlset>\n"
    open(os.path.join(ROOT, "sitemap.xml"), "w").write(sm)
    # The feed is the site's "latest stories", so it carries the articles as well
    # as the videos: a reader following the feed saw only videos while 46 articles
    # sat on the site.
    #
    # Ordering is by real publish time, not by day: videos.json stores each video's
    # ts, and the Follow page's fallback grid takes the first three video links, so
    # a day-level sort (which falls back to the id within a day) silently reorders
    # the videos and swaps the newest one out. Articles have only a date, so they
    # sort at the start of their day. The key is total, so a re-run writes the same
    # bytes and the scheduled refresh commits nothing.
    feed_rows = [(v.get("ts") or v["date"] + "T00:00:00Z", "video", v["id"], v) for v in vids[:30]]
    feed_rows += [(d + "T00:00:00Z", "article", slug, (slug, title)) for slug, title, d in feed_articles()]
    # The roundup is a page, not an article, and it is rewritten as stories land. It goes
    # in like an article, dated the newest story it carries, so a feed reader sees it.
    feed_rows.append((roundup_updated() + "T00:00:00Z", "article", ROUNDUP_SLUG, (ROUNDUP_SLUG, ROUNDUP_TITLE)))
    feed_rows.sort(key=lambda r: (r[0], r[1], r[2]), reverse=True)
    parts = []
    for _ts, kind_row, _key, payload in feed_rows:
        if kind_row == "video":
            v = payload
            # The channel feed gives each video's exact publish time; videos.json keeps it as
            # "ts". Emitting the day alone put up to twelve entries on the same midnight
            # timestamp, which leaves a reader no way to order them.
            v_ts = v.get("ts") or (v["date"] + "T00:00:00Z")
            parts.append(
                f"<entry><title>{xml_escape(clean(v['title']))}</title><link rel=\"alternate\" href=\"{xml_attr(v['url'])}\"/><id>yt:video:{v['id']}</id><updated>{v_ts}</updated><published>{v_ts}</published><summary>{xml_escape(fit_words(v.get('desc','')))}</summary></entry>")
        else:
            slug, title = payload
            url = f"{BASE}{slug}/" if slug == ROUNDUP_SLUG else f"{BASE}articles/{slug}/"
            # The video entries carry a summary and the article entries did not, so a
            # reader following the feed saw headlines with nothing under them. The
            # summary is the page's own description, not one written for the feed.
            summary = article_summary(slug)
            summary_tag = f"<summary>{xml_escape(summary)}</summary>" if summary else ""
            parts.append(
                f"<entry><title>{xml_escape(title)}</title><link rel=\"alternate\" href=\"{xml_attr(url)}\"/><id>{xml_escape(url)}</id><updated>{_ts}</updated>{summary_tag}</entry>")
    ents = "".join(parts)
    atom = ('<?xml version="1.0" encoding="UTF-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom"><title>Trend Radar AI: latest stories</title>'
        f'<subtitle>AI first, world trends. Short videos from Trend Radar AI.</subtitle><link rel="self" href="{BASE}feed.xml"/><link rel="alternate" href="{BASE}"/>'
        f'<id>{BASE}</id><updated>{feed_rows[0][0] if feed_rows else vids[0]["date"] + "T00:00:00Z"}</updated><author><name>Trend Radar AI</name></author>' + ents + "</feed>\n")
    open(os.path.join(ROOT, "feed.xml"), "w", encoding="utf8").write(atom)
    refresh_follow_fallback(atom, os.path.join(ROOT, "follow", "index.html"))
    refresh_follow_topics(os.path.join(ROOT, "follow", "index.html"), live)
    open(os.path.join(ROOT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")
    open(os.path.join(ROOT, "404.html"), "w", encoding="utf8").write(build_404())
    print("videos:", len(vids), {s: len(by[s]) for s in by})



def normalize_og_pages():
    """Give every page's link preview the picture's size and alt text.

    The article pages are published by another process, not by this generator, so
    they cannot be fixed in a template. This runs on every refresh and repairs the
    head in place: og:image:width and og:image:height come from the card's own PNG
    header (or YouTube's 480x360 for the older video-era pages), og:image:alt is the
    page's own og:title, duplicates are removed and a tag fragment left as text is
    cleaned. It is idempotent: a second run changes nothing (idea 264)."""
    import re as _re
    changed = 0
    for dirpath, _dirs, files in os.walk(ROOT):
        if "index.html" not in files:
            continue
        path = os.path.join(dirpath, "index.html")
        try:
            html = open(path, encoding="utf-8").read()
        except OSError:
            continue
        m = _re.search(r'<meta property="og:image" content="([^"]+)"\s*(/?)>', html)
        if not m:
            continue
        url, slash = m.group(1), m.group(2)
        close = " />" if slash else ">"
        title = _re.search(r'<meta property="og:title" content="([^"]*)"', html)
        alt = title.group(1) if title else ""
        if url.startswith(BASE + "og/"):
            w, h = png_size(os.path.join(ROOT, url[len(BASE):]))
        elif "ytimg.com" in url or "img.youtube.com" in url:
            w, h = 480, 360
        else:
            continue
        block = (f'<meta property="og:image" content="{url}"{close}'
                 f'<meta property="og:image:width" content="{w}"{close}'
                 f'<meta property="og:image:height" content="{h}"{close}'
                 f'<meta property="og:image:alt" content="{alt}"{close}')
        # Values, not one exact string: a page that already says the right thing in
        # its own line layout is left byte-identical (a second run changes nothing).
        have_w = _re.findall(r'<meta property="og:image:width" content="(\d+)"', html)
        have_h = _re.findall(r'<meta property="og:image:height" content="(\d+)"', html)
        have_a = _re.findall(r'<meta property="og:image:alt" content="([^"]*)"', html)
        if have_w == [str(w)] and have_h == [str(h)] and have_a == [alt]:
            continue
        new = _re.sub(r'<meta property="og:image:(?:width|height|alt)"[^>]*>\s*', "", html)
        new = _re.sub(r'<meta property="og:image" content="' + _re.escape(url) + r'"\s*/?>', block, new, count=1)
        new = _re.sub(r'(<meta property="og:image:alt"[^>]*>)\s*/?>\s*', r"\1", new)
        if new != html:
            open(path, "w", encoding="utf-8").write(new)
            changed += 1
    print(f"og image: {changed} page(s) updated")


if __name__ == "__main__":
    main()
    normalize_og_pages()
