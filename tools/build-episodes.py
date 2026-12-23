#!/usr/bin/env python3
"""Rebuild the episode cards in index.html and episodes/index.html.

Reads data/episodes.json and rewrites the HTML between the markers
<!-- episodes:start --> and <!-- episodes:end -->. Run from anywhere:
    python tools/build-episodes.py
"""
import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME_COUNT = 8


def card(ep):
    url = "https://www.youtube.com/shorts/" + ep["id"] if ep.get("short") else "https://www.youtube.com/watch?v=" + ep["id"]
    tag = '<span class="tag">Short</span>' if ep.get("short") else ""
    return (
        '<li><a class="ep" href="%s" target="_blank" rel="noopener">'
        '<span class="thumb"><img src="https://i.ytimg.com/vi_webp/%s/mqdefault.webp" alt="" '
        'width="320" height="180" loading="lazy" decoding="async">'
        '<span class="play" aria-hidden="true"></span>%s</span>'
        '<h3>%s</h3></a></li>'
    ) % (url, ep["id"], tag, escape(ep["title"], quote=True))


def block(items, cls, count_head=False):
    out = ""
    if count_head:
        n = len(items)
        out += (
            '<div class="head"><h2 id="all">All episodes</h2>'
            '<p class="small">%d episode%s</p></div>\n' % (n, "" if n == 1 else "s")
        )
    if not items:
        return out + '<p class="small">New episodes are coming soon. Stay tuned!</p>'
    cards = "\n".join(card(e) for e in items)
    if cls == "row":
        return out + '<div class="row" tabindex="0" role="region" aria-label="Latest episodes, scroll sideways"><ul class="eps rl">\n%s\n</ul></div>' % cards
    return out + '<ul class="eps grid">\n%s\n</ul>' % cards


def rewrite(path, html):
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"(<!-- episodes:start -->).*?(<!-- episodes:end -->)", re.S)
    if not pattern.search(text):
        raise SystemExit("markers not found in %s" % path)
    path.write_text(pattern.sub(lambda m: m.group(1) + "\n" + html + "\n" + m.group(2), text, count=1), encoding="utf-8", newline="\n")
    print("updated", path.relative_to(ROOT))


def main():
    eps = json.loads((ROOT / "data" / "episodes.json").read_text(encoding="utf-8"))
    rewrite(ROOT / "index.html", block(eps[:HOME_COUNT], "row"))
    rewrite(ROOT / "episodes" / "index.html", block(eps, "grid", count_head=True))


if __name__ == "__main__":
    main()
