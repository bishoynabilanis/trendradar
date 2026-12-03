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

sys.exit(1 if fails else 0)
