#!/usr/bin/env python3
"""Feed parsing must skip a "Read the full story: <url>" prefix line in a video
description and keep the real description text. A bare link line in videos.json
breaks hub JSON-LD descriptions (seen live on pkg71/pkg69).

Run: python3 tests/desc-prefix-test.py
"""
import importlib.util
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
spec = importlib.util.spec_from_file_location("gen", os.path.join(ROOT, "generate.py"))
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)  # import-safe: main() sits behind __main__

FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015">
<entry>
  <yt:videoId>AAA111</yt:videoId>
  <title>Prefixed video</title>
  <published>2026-12-03T10:00:00+00:00</published>
  <link rel="alternate" href="https://www.youtube.com/shorts/AAA111"/>
  <media:description>Read the full story: https://example.com/articles/prefixed-video/
The real description of the prefixed video, with the actual reporting (AP). More detail follows here.</media:description>
</entry>
<entry>
  <yt:videoId>BBB222</yt:videoId>
  <title>Plain video</title>
  <published>2026-12-02T10:00:00+00:00</published>
  <link rel="alternate" href="https://www.youtube.com/shorts/BBB222"/>
  <media:description>A plain single-line description with no prefix.</media:description>
</entry>
<entry>
  <yt:videoId>CCC333</yt:videoId>
  <title>Link-only video</title>
  <published>2026-12-01T10:00:00+00:00</published>
  <link rel="alternate" href="https://www.youtube.com/shorts/CCC333"/>
  <media:description>Read the full story: https://example.com/articles/link-only/</media:description>
</entry>
</feed>"""

fails = []

def check(name, got, want):
    if got == want:
        print("PASS", name)
    else:
        print("FAIL", name, "got", repr(got), "want", repr(want))
        fails.append(name)

vids = {v["id"]: v for v in gen.parse_feed(FEED)}

check("prefix line skipped, real description kept",
      vids["AAA111"]["desc"],
      "The real description of the prefixed video, with the actual reporting (AP). More detail follows here.")
check("single-line description unchanged",
      vids["BBB222"]["desc"],
      "A plain single-line description with no prefix.")
check("prefix-only description becomes empty, never the bare link line",
      vids["CCC333"]["desc"], "")
check("long description still capped at 200 chars",
      max(len(v["desc"]) for v in vids.values()) <= 200, True)

LONG = " ".join(["word%d" % i for i in range(50)])  # 294 chars, spaces every few chars
FEED_LONG = FEED.replace("The real description of the prefixed video, with the actual reporting (AP). More detail follows here.", LONG)
vlong = {v["id"]: v for v in gen.parse_feed(FEED_LONG)}["AAA111"]["desc"]
check("200-char cap trims at the last space, never mid-word",
      vlong, LONG[:196].rsplit(" ", 1)[0] + " ...")
check("trimmed text minus the ellipsis is a byte-prefix of the real description",
      LONG.startswith(vlong[:-4]) and LONG[len(vlong) - 4] == " ", True)

store = {"X1": {"id": "X1", "desc": "Read the full story: https://example.com/articles/x1/", "date": "2026-11-28"},
         "X2": {"id": "X2", "desc": "A real description already here.", "date": "2026-11-28"},
         "X3": {"id": "X3", "desc": "Read the full story: https://example.com/articles/x3/", "date": "2026-11-28"}}
arts = [{"yt": "X1", "script": ["Sentence one from the package script. Sentence two."]},
        {"yt": "X2", "script": ["Other script text."]},
        {"yt": "X3", "script": [LONG]}]
n = gen.restore_descs(store, arts)
check("bare prefix desc restored from the package's own script text",
      store["X1"]["desc"], "Sentence one from the package script. Sentence two.")
check("restore leaves a real description untouched",
      (n, store["X2"]["desc"]), (2, "A real description already here."))
check("restored long script capped at a word boundary with an ellipsis",
      store["X3"]["desc"], LONG[:196].rsplit(" ", 1)[0] + " ...")

SENT = "The first sentence of this description ends right here. " + " ".join(["word%d" % i for i in range(40)])
check("cap cuts at a sentence boundary when a full sentence fits",
      gen.trim_desc(SENT), "The first sentence of this description ends right here.")
NOSENT = " ".join(["word%d" % i for i in range(50)])
check("without a full sentence the cap cuts at the last space with an ellipsis",
      gen.trim_desc(NOSENT), NOSENT[:196].rsplit(" ", 1)[0] + " ...")
check("ellipsis output still fits the cap",
      len(gen.trim_desc(NOSENT)) <= 200, True)
check("sentence end before char 40 does not trigger the sentence cut",
      gen.trim_desc("Hi. " + NOSENT), ("Hi. " + NOSENT)[:196].rsplit(" ", 1)[0] + " ...")

SCRIPT2 = "The opening sentence of this script is complete and long enough. " + LONG
store2 = {"Y1": {"id": "Y1", "desc": SCRIPT2[:200].rsplit(" ", 1)[0], "date": "2026-11-28"},
          "Y2": {"id": "Y2", "desc": "Hand-written blurb, not from the script.", "date": "2026-11-28"}}
arts2 = [{"yt": "Y1", "script": [SCRIPT2]},
         {"yt": "Y2", "script": ["A completely different script text."]}]
n2 = gen.restore_descs(store2, arts2)
check("machine-derived prefix desc is recomputed with the current cap rule",
      (n2, store2["Y1"]["desc"]), (1, "The opening sentence of this script is complete and long enough."))
check("hand-written desc is not recomputed",
      store2["Y2"]["desc"], "Hand-written blurb, not from the script.")

store3 = {"Z1": {"id": "Z1", "desc": SCRIPT2[:200].rsplit(" ", 1)[0], "date": "2026-11-28"},
          "Z2": {"id": "Z2", "desc": "Hand-written blurb, not from the script.", "date": "2026-11-28"}}
arts3 = [{"yt": "Z1", "script": [SCRIPT2]}, {"yt": "Z2", "script": [SCRIPT2]}]
gen.VID_DESCS["Z1"] = "A complete hand summary from the package's own text."
n3 = gen.restore_descs(store3, arts3)
check("VID_DESCS summary replaces a machine-derived desc for its video",
      (n3, store3["Z1"]["desc"]), (1, "A complete hand summary from the package's own text."))
check("VID_DESCS never replaces a hand-written desc",
      store3["Z2"]["desc"], "Hand-written blurb, not from the script.")
store3b = {"Z1b": {"id": "Z1b", "desc": "An outdated earlier summary.", "date": "2026-11-28"}}
gen.VID_DESCS["Z1b"] = "The corrected hand summary."
gen.restore_descs(store3b, [])
check("VID_DESCS replaces an outdated earlier summary",
      store3b["Z1b"]["desc"], "The corrected hand summary.")
del gen.VID_DESCS["Z1"]
del gen.VID_DESCS["Z1b"]

store4 = {"T1": {"id": "T1", "desc": NOSENT[:200], "date": "2026-11-28"},
          "T2": {"id": "T2", "desc": ("A complete sentence. " * 9)[:200].rstrip() + ".", "date": "2026-11-28"},
          "T3": {"id": "T3", "desc": "Short desc, not truncated.", "date": "2026-11-28"}}
n4 = gen.mark_truncated_descs(store4)
check("channel-truncated 200-char desc gets an ellipsis at a word boundary",
      (n4, store4["T1"]["desc"]), (1, NOSENT[:196].rsplit(" ", 1)[0] + " ..."))
check("200-char desc ending a sentence stays untouched",
      store4["T2"]["desc"], ("A complete sentence. " * 9)[:200].rstrip() + ".")
check("short desc stays untouched",
      store4["T3"]["desc"], "Short desc, not truncated.")

sys.exit(1 if fails else 0)
