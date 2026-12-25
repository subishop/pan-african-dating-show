"""Find one zoom point per colour in the multi colour pattern tile.

For each colour it makes a mask of the pixels nearest to that colour, takes the
distance transform and picks the point with the biggest inscribed circle, staying
away from the tile edges. Prints the points as fractions of the tile width and
height, ready to paste into js/site.js (the Z table).

Run: python -I tools/find-zoom-points.py
"""
import os
import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TILE = os.path.join(HERE, "..", "img", "pds-pattern-multi-cream-1500.webp")
COLOURS = {
    "red": (0xE3, 0x24, 0x1F), "black": (0x14, 0x10, 0x12), "pink": (0xC2, 0x35, 0x6B),
    "purple": (0x5E, 0x3A, 0x66), "yellow": (0xFF, 0xC2, 0x1A), "cream": (0xF4, 0xEA, 0xDB),
}
MARGIN = 0.12  # keep this share of the tile away from every edge

img = np.asarray(Image.open(TILE).convert("RGB")).astype(np.int32)
h, w, _ = img.shape
names = list(COLOURS)
dist = np.stack([((img - np.array(COLOURS[n])) ** 2).sum(2) for n in names])
owner = dist.argmin(0)
close = dist.min(0) < 40 ** 2  # real colour, not an anti aliased blend

out = {}
for i, n in enumerate(names):
    mask = ((owner == i) & close).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    dt = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    m = int(MARGIN * min(w, h))
    dt[:m, :] = 0; dt[-m:, :] = 0; dt[:, :m] = 0; dt[:, -m:] = 0
    y, x = np.unravel_index(dt.argmax(), dt.shape)
    out[n] = (round(x / w, 4), round(y / h, 4), float(dt[y, x]))
    print("%-7s x=%.4f y=%.4f  inscribed radius %.0fpx of a %dpx wide tile" % (n, x / w, y / h, dt[y, x], w))

print("\nvar Z = {" + ", ".join("%s: [%s, %s]" % (n, out[n][0], out[n][1]) for n in names) + "};")
