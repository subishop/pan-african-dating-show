#!/usr/bin/env python3
"""Rebuild the video cards on the pages that show them.

Reads data/episodes.json and rewrites the HTML between the markers
<!-- episodes:start --> and <!-- episodes:end --> in:
  index.html         a sideways row of the latest videos (HOME_COUNT)
  watch/index.html   featured video, one row per series, and a wall of Shorts
                     (only if that page exists and has the markers)
Each entry in data/episodes.json has a "series" field (a key of SERIES below).
If it is missing, series_of() works it out from the title.
Run from anywhere:
    python tools/build-episodes.py
"""
import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME_COUNT = 10
# Order of the rows on the Watch page: key, heading.
SERIES = [
    ("speed-dates", "30 Women vs 1 Man and speed dates"),
    ("pop-the-balloon", "Pop the Balloon"),
    ("event-recaps", "Event recaps"),
    ("hot-takes", "Hot takes"),
]


def series_of(ep):
    if ep.get("series"):
        return ep["series"]
    t = ep["title"].lower()
    if re.search(r"30 women|1 man|speed date", t):
        return "speed-dates"
    if re.search(r"pop the balloon|popped the balloon", t):
        return "pop-the-balloon"
    if re.search(r"event|recap|social", t):
        return "event-recaps"
    return "hot-takes"


def card(ep):
    short = ep.get("short")
    vid = ep["id"]
    url = ("https://www.youtube.com/shorts/" if short else "https://www.youtube.com/watch?v=") + vid
    title = escape(ep["title"], quote=True)
    tag = '<span class="clip-tag" aria-hidden="true">Short</span>' if short else ""
    return (
        '<li class="clip %s"><a class="clip-play" href="%s" data-id="%s" target="_blank" rel="noopener" aria-label="Play: %s">'
        '<img src="https://i.ytimg.com/vi_webp/%s/hqdefault.webp" alt="" width="480" height="360" loading="lazy" decoding="async">'
        '<span class="play-icon" aria-hidden="true"></span>%s</a>'
        '<h3 class="clip-title">%s</h3></li>'
    ) % ("clip-short" if short else "clip-long", url, vid, title, vid, tag, title)


def row(items):
    if not items:
        return '<p>New videos are coming soon.</p>'
    cards = "\n".join(card(e) for e in items)
    return (
        '<div class="clips-row" id="clips-row" tabindex="0" role="region" aria-label="Latest videos, scroll sideways">'
        '<ul class="clips">\n%s\n</ul></div>' % cards
    )


ARROW_PREV = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>'
ARROW_NEXT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>'


def series_row(key, name, items):
    rid = "row-" + key
    arrows = ""
    if len(items) > 3:
        arrows = (
            '<div class="row-ctrl">'
            '<button class="row-btn" type="button" data-target="%s" data-dir="prev" aria-label="Previous in %s" hidden>%s</button>'
            '<button class="row-btn" type="button" data-target="%s" data-dir="next" aria-label="Next in %s" hidden>%s</button>'
            "</div>"
        ) % (rid, escape(name, quote=True), ARROW_PREV, rid, escape(name, quote=True), ARROW_NEXT)
    cards = "\n".join(card(e) for e in items)
    return (
        '<div class="series">'
        '<div class="clips-head"><h3 class="series-name">%s <span class="series-count">%d</span></h3>%s</div>'
        '<div class="clips-row" id="%s" tabindex="0" role="region" aria-label="%s, scroll sideways">'
        '<ul class="clips">\n%s\n</ul></div></div>'
    ) % (escape(name), len(items), arrows, rid, escape(name, quote=True), cards)


def watch(eps):
    """Featured (newest long video), series rows, and the Shorts wall.
    Returns three HTML strings that watch/index.html holds between its own markers."""
    if not eps:
        return '<p>New videos are coming soon.</p>'
    longs = [e for e in eps if not e.get("short")]
    featured = ""
    if longs:
        featured = '<div class="feature">%s</div>' % ('<ul class="clips">\n%s\n</ul>' % card(longs[0]))
    rows = []
    for key, name in SERIES:
        items = [e for e in eps if series_of(e) == key]
        if items:
            rows.append(series_row(key, name, items))
    shorts = [e for e in eps if e.get("short")]
    wall = '<ul class="clips shorts-wall">\n%s\n</ul>' % "\n".join(card(e) for e in shorts)
    return featured, "\n".join(rows), wall


def rewrite(path, html, name="episodes"):
    if not path.exists():
        print("skipped (not found)", path.relative_to(ROOT))
        return
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"(<!-- %s:start -->).*?(<!-- %s:end -->)" % (name, name), re.S)
    if not pattern.search(text):
        print("skipped (no %s markers)" % name, path.relative_to(ROOT))
        return
    path.write_text(pattern.sub(lambda m: m.group(1) + "\n" + html + "\n" + m.group(2), text, count=1), encoding="utf-8", newline="\n")
    print("updated", path.relative_to(ROOT), name)


def main():
    eps = json.loads((ROOT / "data" / "episodes.json").read_text(encoding="utf-8"))
    rewrite(ROOT / "index.html", row(eps[:HOME_COUNT]))
    if eps:
        featured, rows, wall = watch(eps)
        page = ROOT / "watch" / "index.html"
        rewrite(page, featured, "feature")
        rewrite(page, rows, "series")
        rewrite(page, wall, "shorts")


if __name__ == "__main__":
    main()
