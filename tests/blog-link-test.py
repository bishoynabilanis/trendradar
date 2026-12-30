#!/usr/bin/env python3
"""The site links the blog, from the footer of every page and from the eight
articles whose post embeds the very same upload.

Run: python3 tests/blog-link-test.py

The blog is the written twin of the site, and until this change neither property
linked the other: a reader who arrived on a story could not reach the post, and
the blog never reached the site. The footer line is on every page that has a
footer; the per-article line is only on the eight articles in BLOG_POSTS, so the
site never points at a post that is not the same story.

BLOG_LINK_BAD=1..3 must FAIL
  (1 the footer line gone from a page, 2 the per-article line gone,
   3 a per-article line pointing at the wrong post)."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOG = "https://trendradarai-news.blogspot.com/"
sys.path.insert(0, ROOT)
from generate import BLOG_POSTS  # noqa: E402

bad = os.environ.get("BLOG_LINK_BAD")
fails = []

pages = sorted(glob.glob(os.path.join(ROOT, "**", "index.html"), recursive=True))
for page in pages:
    rel = os.path.relpath(page, ROOT)
    body = open(page, encoding="utf8").read()
    if "</footer>" not in body:
        continue
    n = body.count(f'<a href="{BLOG}">Blog</a>')
    if bad == "1" and rel == "index.html":
        n -= 1
    if n != 1:
        fails.append(f"{rel}: footer blog link x{n} (want 1)")

for slug, (url, title) in sorted(BLOG_POSTS.items()):
    page = os.path.join(ROOT, "articles", slug, "index.html")
    if not os.path.isfile(page):
        fails.append(f"{slug}: article page missing")
        continue
    body = open(page, encoding="utf8").read()
    line = f'<p>Read this story on the blog: <a href="{url}">{title}</a></p>'
    got = re.findall(r"<p>Read this story on the blog:.*?</p>", body)
    if bad == "2":
        got = []
    if bad == "3":
        got = [line.replace(url, "https://trendradarai-news.blogspot.com/2026/12/wrong-post.html")]
    if len(got) != 1:
        fails.append(f"{slug}: per-article blog line x{len(got)} (want 1)")
    elif got[0] != line:
        fails.append(f"{slug}: line is not the mapped post: {got[0][:90]}")

# no other article may claim a blog post
for page in glob.glob(os.path.join(ROOT, "articles", "*", "index.html")):
    slug = os.path.basename(os.path.dirname(page))
    if slug in BLOG_POSTS:
        continue
    if "Read this story on the blog" in open(page, encoding="utf8").read():
        fails.append(f"{slug}: carries a blog line but is not in BLOG_POSTS")

if fails:
    print(f"blog link: {len(fails)} problem(s)")
    for f in fails[:20]:
        print("  - " + f)
    sys.exit(1)
print(f"blog link: ok ({len(pages)} page(s) checked, footer on every page with a footer, "
      f"{len(BLOG_POSTS)} article(s) link their own post)")
