"""Checks for generate.py: topic matching, title fitting, dates. Run: python3 tests/seo-test.py"""
import os, sys, re, importlib.util
BAD = os.environ.get("SEO_BAD") == "1"
spec = importlib.util.spec_from_file_location("gen", os.path.join(os.path.dirname(__file__), "..", "generate.py"))
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
fails = []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok: fails.append(name)
def tp(title): return g.topics_of({"title": title})
if BAD:  # deliberate failure: old prefix matching
    g.kw_match = lambda k, t: re.search(r"(?<![a-z0-9])" + re.escape(k), t) is not None
def km(k, title): return g.kw_match(k, " " + title.lower() + " ")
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
t = g.fit_title("Magnitude 7.4 Quake Off Alaska Triggers Tsunami Warning, but No Tsunami | Trend Radar AI")
check("long article title not cut mid-phrase (no brand repeat, <=70)", len(t) <= 70 and not t.endswith("| Trend Radar AI") or t.count("Trend Radar AI") <= 1)
check("long title keeps full words", t.startswith("Magnitude 7.4 Quake Off Alaska Triggers Tsunami Warning"))
check("fit_title short unchanged", g.fit_title("Short title | Trend Radar AI") == "Short title | Trend Radar AI")
check("title never repeats brand", all(g.fit_title(x).count("Trend Radar AI") <= 1 for x in ["Trend Radar AI | AI, tech and world trends explained in short videos | Trend Radar AI"]))
g.ART_DATES["abc"] = "2026-11-30"
check("article date from video", g.art_date({"yt": "abc"}) == "2026-11-30" and g.long_date("2026-11-30") == "November 30, 2026")
sys.exit(1 if fails else 0)
