# Trend Radar AI — site

Static site for the Trend Radar AI channel, built by `generate.py` from the
channel's public YouTube feed (`videos.json` keeps every video it has seen) plus
the hand-written article packages under `articles/`.

## How the site gets rebuilt

`.github/workflows/refresh.yml` runs `generate.py` on a six-hour schedule and on
a push that touches the things the output depends on:

- `generate.py` and `style.css` — the builder itself;
- `articles/**` and `og/**` — a new package is a page plus its OG image, and
  without these paths the sitemap, feed and topic hubs stayed at whatever the
  last manual run produced.

The job commits the regenerated output back to `main`, so run
`python3 generate.py` locally before committing by hand: a clean second run
means the committed output matches the builder.

## Package videos

`packages-video.json` maps an article package slug to the video the producer
confirmed for it, as `{"id": "...", "duration": "PT37S"}` (a bare string is the
id alone). `ensure_package_video()` uses it to give the hand-made package page
the same player, VideoObject, uploadDate and duration the built article pages
carry, and tops up a page that already has a player.

## Automation token

The token the automation uses has `Contents: read and write` only. GitHub
refuses any change under `.github/workflows/` without the `workflow` scope, so
workflow edits have to be made in the GitHub web editor, not from a script.
