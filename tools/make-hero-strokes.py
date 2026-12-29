"""Build data/hero-strokes.json: pen centrelines for every marking of the two hero pattern pieces.

js/hero.js draws these strokes as a coverage canvas that sits under the same CSS mask as the finished layer,
so the strokes only decide WHEN each part of a marking appears, never what it looks like.

    python -I tools/make-hero-strokes.py            # writes data/hero-strokes.json and prints the checks

Needs numpy, scipy, scikit-image, OpenCV, Pillow. Re-run whenever img/hero-lock-*.webp changes.

Format: {"w":1508,"h":3300,"dark":[marking...],"bright":[marking...]}
  marking = [cx, cy, length, bloom, chain, chain, ...]      (image pixels; x may run past the edge, it repeats)
  chain   = [d0, x0, y0,  dx, dy, width,  dx, dy, width ...] d0 = distance from the marking's pen start
"""
import gzip, heapq, json, math, os
import numpy as np
import cv2
from PIL import Image
from scipy import ndimage
from skimage.morphology import skeletonize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIECES = ('dark', 'bright')
ORIGIN = (580.0, 2400.0)   # the clink, in image pixels: each pen starts at the end of its marking nearest this
PAD = 3.0                  # extra half width so the soft edge of a marking is uncovered too
TOL = 2.2                  # centreline simplification, px
MAXSEG = 34.0              # longest segment, px (the runtime draws part segments, so motion stays smooth)
NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def markings(mask):
    """Yield (bool crop, x offset, y offset) for every marking; the image repeats sideways."""
    h, w = mask.shape
    lab, n = ndimage.label(np.concatenate([mask] * 3, axis=1), structure=np.ones((3, 3)))
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        ys, xs = sl
        if not (w <= xs.start < 2 * w):      # each marking once: the copy that starts in the middle tile
            continue
        assert xs.stop - xs.start < w, 'a marking runs the whole width'
        crop = lab[sl] == i
        if crop.sum() >= 12:
            yield crop, xs.start - w, ys.start


def graph(skel):
    pts = [tuple(p) for p in np.argwhere(skel)]
    idx = {p: i for i, p in enumerate(pts)}
    adj = [[] for _ in pts]
    for i, (y, x) in enumerate(pts):
        for dy, dx in NB:
            j = idx.get((y + dy, x + dx))
            if j is None:
                continue
            # skip a diagonal when the two pixels are already joined through a square neighbour
            if dy and dx and ((y + dy, x) in idx or (y, x + dx) in idx):
                continue
            adj[i].append((j, math.hypot(dy, dx)))
    return pts, adj


def distances(adj, start):
    d = [math.inf] * len(adj)
    d[start] = 0.0
    q = [(0.0, start)]
    while q:
        c, i = heapq.heappop(q)
        if c > d[i]:
            continue
        for j, l in adj[i]:
            if c + l < d[j]:
                d[j] = c + l
                heapq.heappush(q, (c + l, j))
    return d


def chains(adj, d):
    """Walk the skeleton into runs between ends and junctions, each run going away from the pen start."""
    used = set()
    out = []

    def walk(a, b):
        run = [a, b]
        used.add(frozenset((a, b)))
        while len(adj[b]) == 2:
            c = next((j for j, _ in adj[b] if frozenset((b, j)) not in used), None)
            if c is None:
                break
            used.add(frozenset((b, c)))
            run.append(c)
            b = c
        return run

    for a in sorted(range(len(adj)), key=lambda i: (len(adj[i]) == 2, d[i])):
        for b, _ in adj[a]:
            if frozenset((a, b)) not in used:
                run = walk(a, b)
                # a run reached from both ends (a loop) is split where the two pen fronts meet
                k = max(range(len(run)), key=lambda n: d[run[n]])
                if k > 0:
                    out.append(run[:k + 1])
                if k < len(run) - 1:
                    out.append(run[k:][::-1])
    if not out:
        out = [[0, 0]]
    return out


def simplify(run, pts):
    """Indices into run to keep (Douglas Peucker), then split long pieces."""
    p = np.array([pts[i] for i in run], float)
    keep = {0, len(p) - 1}
    st = [(0, len(p) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2:
            continue
        v = p[b] - p[a]
        L = np.hypot(*v)
        q = p[a + 1:b] - p[a]
        dist = np.abs(q[:, 0] * v[1] - q[:, 1] * v[0]) / L if L else np.hypot(q[:, 0], q[:, 1])
        k = int(np.argmax(dist))
        if dist[k] > TOL or L > MAXSEG:
            m = a + 1 + (k if dist[k] > TOL else (b - a) // 2 - 1)
            keep.add(m)
            st += [(a, m), (m, b)]
    return sorted(keep)


def build(mask):
    h, w = mask.shape
    wrapped = np.concatenate([mask] * 3, axis=1)
    out, check = [], []
    for crop, ox, oy in markings(mask):
        P = 40
        c = np.pad(crop, P)
        # pixels of OTHER markings around this one (for the width cap)
        x0, y0 = ox + w - P, oy - P
        near = np.zeros_like(c)
        ya, yb = max(0, y0), min(h, y0 + c.shape[0])
        near[ya - y0:yb - y0] = wrapped[ya:yb, x0:x0 + c.shape[1]]
        other = near & ~cv2.dilate(c.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        d_other = ndimage.distance_transform_edt(~other) if other.any() else np.full(c.shape, 1e3)
        rad = cv2.distanceTransform(c.astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        skel = skeletonize(c)
        if not skel.any():
            skel[np.unravel_index(np.argmax(rad), rad.shape)] = True
        pts, adj = graph(skel)

        # pen start: the loose end (else any point) nearest the clink
        ends = [i for i in range(len(pts)) if len(adj[i]) == 1] or list(range(len(pts)))

        def to_origin(i):
            y, x = pts[i]
            gx = x - P + ox
            dx = (gx - ORIGIN[0] + w / 2) % w - w / 2
            return math.hypot(dx, y - P + oy - ORIGIN[1])

        start = min(ends, key=to_origin)
        d = distances(adj, start)
        assert max(d) < math.inf, 'skeleton in two parts'

        def half(run_pts):
            want = max(rad[pts[i]] for i in run_pts) + PAD
            cap = min(rad[pts[i]] + max(1.0, (d_other[pts[i]] - rad[pts[i]]) * .8) for i in run_pts)
            return min(want, max(cap, 2.0))

        segs = []          # [d0, (x,y), [(x,y,width), ...]]
        for run in chains(adj, d):
            k = simplify(run, pts)
            if len(k) < 2:
                k = [0, len(run) - 1]
            y, x = pts[run[k[0]]]
            poly = []
            for a, b in zip(k, k[1:]):
                yy, xx = pts[run[b]]
                poly.append((xx - P + ox, yy - P + oy, int(math.ceil(2 * half(run[a:b + 1])))))
            segs.append([d[run[0]], (x - P + ox, y - P + oy), poly])

        def render(shape=c.shape):
            im = np.zeros(shape, np.uint8)
            for _, p0, poly in segs:
                a = (p0[0] - ox + P, p0[1] - oy + P)
                for x, y, wd in poly:
                    b = (x - ox + P, y - oy + P)
                    cv2.line(im, a, b, 1, max(1, wd))      # OpenCV thick lines have round ends, like the canvas
                    a = b
            return im.astype(bool)

        # corners the centreline never reaches get one short extra flick each
        for _ in range(3):
            miss = c & ~render()
            if miss.sum() <= .008 * c.sum():
                break
            lab, n = ndimage.label(miss, structure=np.ones((3, 3)))
            sy, sx = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
            for j in range(1, n + 1):
                yy, xx = np.nonzero(lab == j)
                if len(yy) < 14:
                    continue
                cy_, cx_ = yy.mean(), xx.mean()
                i = int(np.argmin((sy - cy_) ** 2 + (sx - cx_) ** 2))
                far = int(np.argmax((yy - sy[i]) ** 2 + (xx - sx[i]) ** 2))
                # aim a little short of the furthest missed pixel
                ex = xx[far] + (cx_ - xx[far]) * .25
                ey = yy[far] + (cy_ - yy[far]) * .25
                hw = math.sqrt(len(yy) / math.pi) + 2
                hw = min(hw, rad[pts[i]] + max(1.0, (d_other[pts[i]] - rad[pts[i]]) * .8))
                segs.append([d[i], (int(sx[i] - P + ox), int(sy[i] - P + oy)),
                             [(int(round(ex - P + ox)), int(round(ey - P + oy)), int(math.ceil(2 * hw)))]])

        length = 0.0
        for d0, p0, poly in segs:
            a, t = p0, d0
            for x, y, _ in poly:
                t += math.hypot(x - a[0], y - a[1])
                a = (x, y)
            length = max(length, t)
        maxr = float(rad.max())
        bloom = 1 if length < 2.6 * maxr else 0      # dots, hearts, triangles: swell out instead of being drawn
        ys, xs = np.nonzero(crop)
        rec = [int(ox + xs.mean()), int(oy + ys.mean()), int(round(length)) or 1, bloom]
        for d0, p0, poly in sorted(segs, key=lambda s: s[0]):
            ch = [int(round(d0)), int(p0[0]), int(p0[1])]
            a = p0
            for x, y, wd in poly:
                ch += [int(x - a[0]), int(y - a[1]), int(wd)]
                a = (x, y)
            rec.append(ch)
        out.append(rec)

        cov = render()
        check.append(((cov & c).sum() / c.sum(), int((cov & other).sum()), int(c.sum()), int(ox), int(oy)))
    return out, check


def main():
    data = {'w': 1508, 'h': 3300}
    for name in PIECES:
        a = np.array(Image.open(os.path.join(ROOT, 'img', 'hero-lock-%s.webp' % name)).convert('RGBA'))[..., 3]
        data[name], check = build(a > 100)
        cov = np.array([c[0] for c in check])
        nseg = sum((len(ch) - 3) // 3 for m in data[name] for ch in m[4:])
        tot = sum(c[2] for c in check)
        leak = sum(c[1] for c in check)
        print('%-6s markings %d  segments %d  coverage min %.2f%%  mean %.2f%%  below 97%%: %d  '
              'leak into neighbours %d px (%.3f%% of ink)  bloom %d'
              % (name, len(check), nseg, cov.min() * 100, cov.mean() * 100, (cov < .97).sum(),
                 leak, leak * 100 / tot, sum(m[3] for m in data[name])))
        for c in sorted(check)[:5]:
            print('   lowest: %.2f%% size %d at %d,%d' % (c[0] * 100, c[2], c[3], c[4]))
        for c in sorted(check, key=lambda c: -c[1])[:3]:
            print('   most leak: %d px from marking at %d,%d' % (c[1], c[3], c[4]))
    s = json.dumps(data, separators=(',', ':'))
    with open(os.path.join(ROOT, 'data', 'hero-strokes.json'), 'w', newline='') as f:
        f.write(s)
    print('data/hero-strokes.json: %d bytes, %d gzipped' % (len(s), len(gzip.compress(s.encode(), 9))))


if __name__ == '__main__':
    main()
