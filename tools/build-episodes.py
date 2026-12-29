#!/usr/bin/env python3
"""Rebuild the video cards on the pages that show them.

Reads data/episodes.json and rewrites the HTML between these markers:
  index.html         <!-- episodes:start/end -->  one sideways row, one kind of card only: full length videos
                     when there are at least HOME_MIN_LONG of them, otherwise Shorts
  watch/index.html   <!-- hero:start/end -->      the newest full length video, centred
                     <!-- longs:start/end -->     every full length video (16:9 cards)
                     <!-- shorts:start/end -->    every Short (9:16 cards)
Optional fields on an entry, used when it is the newest full length video:
  "headline"  the big title, e.g. "1 Man vs 30 Women" (default: the video title up to the first |)
  "line"      one short sentence under it
Run from anywhere:
    python tools/build-episodes.py
"""
import json
import re
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME_COUNT = 10
HOME_MIN_LONG = 4


def card(ep):
    short = ep.get("short")
    vid = ep["id"]
    url = ("https://www.youtube.com/shorts/" if short else "https://www.youtube.com/watch?v=") + vid
    title = escape(ep["title"], quote=True)
    return (
        '<li class="clip %s"><a class="clip-play" href="%s" data-id="%s" target="_blank" rel="noopener" aria-label="Play: %s">'
        '<img src="https://i.ytimg.com/vi_webp/%s/hqdefault.webp" alt="" width="480" height="360" loading="lazy" decoding="async">'
        '<span class="play-icon" aria-hidden="true"></span></a>'
        '<h3 class="clip-title">%s</h3></li>'
    ) % ("clip-short" if short else "clip-long", url, vid, title, vid, title)


def row(items):
    if not items:
        return '<p>New videos are coming soon.</p>'
    cards = "\n".join(card(e) for e in items)
    return (
        '<div class="clips-row" id="clips-row" tabindex="0" role="region" aria-label="Latest videos, scroll sideways">'
        '<ul class="clips">\n%s\n</ul></div>' % cards
    )


def thumb(vid):
    """The sharp 1280x720 picture when YouTube has one, else the small one."""
    url = "https://i.ytimg.com/vi_webp/%s/%s.webp"
    try:
        urllib.request.urlopen(urllib.request.Request(url % (vid, "maxresdefault"), method="HEAD"), timeout=8)
        return url % (vid, "maxresdefault"), 1280, 720
    except OSError:
        return url % (vid, "hqdefault"), 480, 360


def hero(ep):
    vid = ep["id"]
    title = escape(ep["title"], quote=True)
    text = ep.get("headline") or ep["title"].split("|")[0].strip()
    parts = re.split(r"\s(vs\.?|&)\s", text, maxsplit=1, flags=re.I)
    if len(parts) == 3:
        words = '<span class="w">%s</span> <em class="w amp">%s</em><i class="br"></i> <span class="w">%s</span>' % (
            escape(parts[0]), escape(parts[1].rstrip(".").lower()), escape(parts[2]))
    else:
        words = '<span class="w">%s</span>' % escape(text)
    src, w, h = thumb(vid)
    return (
        '<p class="tag" id="tag"><i></i><span>Latest episode</span><i></i></p>\n'
        '<h1 class="name%s" id="name">%s</h1>\n'
        '<p class="w-line">%s</p>\n'
        '<div class="w-vid" data-depth="9"><div class="px"><div class="an"><div class="clip clip-long w-frame">'
        '<a class="clip-play" href="https://www.youtube.com/watch?v=%s" data-id="%s" target="_blank" rel="noopener" aria-label="Play: %s">'
        '<img src="%s" alt="" width="%d" height="%d" fetchpriority="high" decoding="async">'
        '<span class="play-icon" aria-hidden="true"></span></a></div></div></div></div>'
    ) % (" long" if len(text) > 20 else "", words, escape(ep.get("line") or "The newest full episode from the show."),
         vid, vid, title, src, w, h)


def grid(items, kind):
    if not items:
        return '<p>New videos are coming soon.</p>'
    return '<ul class="clips w-grid w-grid-%s">\n%s\n</ul>' % (kind, "\n".join(card(e) for e in items))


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
    longs = [e for e in eps if not e.get("short")]
    shorts = [e for e in eps if e.get("short")]
    rewrite(ROOT / "index.html", row((longs if len(longs) >= HOME_MIN_LONG else shorts)[:HOME_COUNT]))
    page = ROOT / "watch" / "index.html"
    rewrite(page, hero(longs[0]) if longs else '<h1 class="name" id="name">Watch</h1>', "hero")
    rewrite(page, grid(longs, "long"), "longs")
    rewrite(page, grid(shorts, "short"), "shorts")
    print("%d full length, %d Shorts" % (len(longs), len(shorts)))


if __name__ == "__main__":
    main()
