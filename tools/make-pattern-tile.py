"""Turn TJ's pattern into a seamless repeating tile.

Method: image quilting. The right edge continues into the left edge through an
overlap strip, cut along the path where the two sources disagree least, so the
join runs mostly through black gaps. Same for top and bottom. Cut stroke ends
near the joins are then rounded and stray slivers removed.
"""
import sys
import numpy as np
import cv2
from PIL import Image

SRC = sys.argv[1]
OUT = sys.argv[2]           # scratch folder
O = int(sys.argv[3]) if len(sys.argv) > 3 else 180   # overlap width


def min_seam(cost):
    """Min cost top to bottom path through cost (h, w), moves of at most 1 column per row."""
    h, w = cost.shape
    acc = cost.astype(np.float64).copy()
    back = np.zeros((h, w), np.int8)
    for y in range(1, h):
        prev = acc[y - 1]
        left = np.r_[np.inf, prev[:-1]]
        right = np.r_[prev[1:], np.inf]
        stack = np.vstack([left, prev, right])
        k = np.argmin(stack, axis=0)
        acc[y] += stack[k, np.arange(w)]
        back[y] = k - 1
    path = np.zeros(h, int)
    path[-1] = int(np.argmin(acc[-1]))
    for y in range(h - 1, 0, -1):
        path[y - 1] = path[y] + back[y, path[y]]
    return path


def seam_for(img, W, o):
    A = img[:, :o]
    B = img[:, W:W + o]
    differ = np.abs((A > .5).astype(float) - (B > .5).astype(float))
    both_white = ((A > .5) & (B > .5)).astype(float)
    edge = np.zeros(o)
    edge[:14] = edge[-14:] = 50
    cost = differ * 10 + both_white * 0.5 + edge[None, :]
    cost = cv2.GaussianBlur(cost, (0, 0), 2)
    path = min_seam(cost)
    total = cost[np.arange(len(path)), path].sum()
    return total, path


def wrap_horizontal(img, o, reach=420):
    """Search the tile width so the join cuts the fewest strokes, then stitch."""
    h, w = img.shape
    best = None
    small = img[::2, ::2]
    for W in range(w - o - reach, w - o + 1, 4):
        tot, _ = seam_for(small, W // 2, o // 2)
        tot *= 1 + 0.0015 * (w - o - W)   # gently prefer keeping more of the drawing
        if best is None or tot < best[0]:
            best = (tot, W)
    W = best[1]
    _, path = seam_for(img, W, o)
    print("chosen period", W, "of", w)
    A = img[:, :o]
    B = img[:, W:W + o]
    tile = img[:, :W].copy()
    seam_mask = np.zeros((h, W), np.uint8)
    for y in range(h):
        s = path[y]
        tile[y, :s] = B[y, :s]
        tile[y, s:o] = A[y, s:o]
        seam_mask[y, max(0, s - 1):s + 2] = 1
    return tile, seam_mask


def clean(tile, band):
    """Round cut ends and remove slivers inside a band around the joins."""
    b = (tile > .5).astype(np.uint8)
    # remove tiny white fragments and fill tiny black holes anywhere near seams
    n, lab, stats, _ = cv2.connectedComponentsWithStats(b, 8)
    near = cv2.dilate(band, np.ones((61, 61), np.uint8))
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 260:
            comp = lab == i
            if (comp & (near > 0)).any():
                b[comp] = 0
    inv = 1 - b
    n, lab, stats, _ = cv2.connectedComponentsWithStats(inv, 8)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 120:
            comp = lab == i
            if (comp & (near > 0)).any():
                b[comp] = 1
    # round: open then close with a disk, only near the seams
    disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    rounded = cv2.morphologyEx(b, cv2.MORPH_OPEN, disk)
    rounded = cv2.morphologyEx(rounded, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    zone = cv2.dilate(band, np.ones((41, 41), np.uint8)) > 0
    b[zone] = rounded[zone]
    return b


def main():
    g = np.asarray(Image.open(SRC).convert("L"), np.float32) / 255.0
    t, mh = wrap_horizontal(g, O, 120)
    t2, mv = wrap_horizontal(t.T.copy(), O, 300)
    t2 = t2.T.copy()
    mv = mv.T.copy()
    mh = mh[: t2.shape[0], :]
    band = ((mh + mv) > 0).astype(np.uint8)
    # the vertical seam also wraps: the left edge strip band
    b = clean(t2, band)
    # tidy across the wrap edges too: clean again on a half shifted copy
    sh = np.roll(np.roll(b, b.shape[0] // 2, 0), b.shape[1] // 2, 1).astype(np.float32)
    edge_band = np.zeros_like(band)
    cy, cx = b.shape[0] // 2, b.shape[1] // 2
    edge_band[cy - 2:cy + 2, :] = 1
    edge_band[:, cx - 2:cx + 2] = 1
    b2 = clean(sh, edge_band)
    b = np.roll(np.roll(b2, -(b.shape[0] // 2), 0), -(b.shape[1] // 2), 1)
    np.save(f"{OUT}/tile_mask.npy", b)
    np.save(f"{OUT}/tile_band.npy", band)
    Image.fromarray((b * 255).astype(np.uint8)).save(f"{OUT}/tile_bw.png")
    h, w = b.shape
    big = np.tile(b, (2, 2))
    Image.fromarray((big * 255).astype(np.uint8)).save(f"{OUT}/tile_2x2.png")
    print("tile", w, "x", h)


if __name__ == "__main__":
    main()
