"""Checks for the link-preview block on every page: the picture, its real size, its alt.

Every page carries an og:image; ogp.me makes og:image:width, og:image:height and
og:image:alt official and says a page that sets og:image should set og:image:alt.
The size is read from the card's own PNG header (generate.png_size), so a card
redrawn at another size cannot ship a lie (idea 264).

Run: python3 tests/og-image-test.py
OG_BAD=1 drops the width from the first page, so the checks can be seen failing."""
import importlib.util, os, re, sys

BAD = os.environ.get("OG_BAD") == "1"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
spec = importlib.util.spec_from_file_location("gen", os.path.join(ROOT, "generate.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

fails = []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)

pages = []
for dirpath, _dirs, files in os.walk(ROOT):
    if ".git" in dirpath or "__pycache__" in dirpath:
        continue
    if "index.html" in files:
        pages.append(os.path.join(dirpath, "index.html"))
pages.sort()

with_image = 0
first = True
for path in pages:
    html = open(path, encoding="utf-8").read()
    image = re.search(r'<meta property="og:image" content="([^"]+)"', html)
    if not image:
        continue
    with_image += 1
    if BAD and first:
        html = re.sub(r'<meta property="og:image:width"[^>]*>', "", html, count=1)
        first = False
    url = image.group(1)
    widths = re.findall(r'<meta property="og:image:width" content="(\d+)"', html)
    heights = re.findall(r'<meta property="og:image:height" content="(\d+)"', html)
    alts = re.findall(r'<meta property="og:image:alt" content="([^"]*)"', html)
    check(f"{path}: one width, one height, one alt", len(widths) == 1 and len(heights) == 1 and len(alts) == 1)
    check(f"{path}: alt is not empty", bool(alts and alts[0].strip()))
    head = html[: html.find("</head>")] if "</head>" in html else html
    text = re.sub(r"<script[\s\S]*?</script>", "", head)
    text = re.sub(r"<style[\s\S]*?</style>", "", text)
    text = re.sub(r"<[^>]*>", "", text)
    check(f"{path}: no tag fragment left as text", "/>" not in text and "&gt;" not in text)
    if url.startswith(g.BASE + "og/"):
        want = g.png_size(os.path.join(ROOT, url[len(g.BASE):]))
        check(f"{path}: size matches the card ({want[0]}x{want[1]})",
              widths and heights and (int(widths[0]), int(heights[0])) == want)
    elif "ytimg.com" in url or "img.youtube.com" in url:
        check(f"{path}: the video thumbnail declares 480x360",
              widths and heights and (int(widths[0]), int(heights[0])) == (480, 360))

check(f"the site has its pages ({with_image} with og:image)", with_image > 100)
print()
if fails:
    print(f"og image FAIL {len(fails)}")
    sys.exit(1)
print(f"og image: ok ({with_image} pages carry the picture, its size and its alt)")
