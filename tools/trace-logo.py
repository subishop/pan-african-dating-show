#!/usr/bin/env python
"""Rebuild the Pan African Dating Show logo as clean SVG files.

Run:  python -I tools/trace-logo.py [--src "PDS logo.png"] [--img img]

Needs numpy, scipy and opencv-python. No external tracer: contours are taken from a 3x upscaled,
lightly smoothed alpha mask, then split into corners, straight edges, circle arcs (the P, R, C, G,
S, O and D are built from circles) and fitted Beziers. Near horizontal, vertical and 30 degree edges
are snapped to exact lines (offsets clustered so baselines line up) and corners are rebuilt as line
intersections. Writes pds-logo-classic, -flat, -black, -cream and -red SVGs into the img folder.
"""
import sys, math, argparse, os
import numpy as np, cv2
from scipy.ndimage import gaussian_filter1d

# ===== curve fitting helpers: corners, Schneider Beziers, circle arcs =====


def _bez(c, t):
    u = 1 - t
    return (u ** 3)[:, None] * c[0] + (3 * u * u * t)[:, None] * c[1] + (3 * u * t * t)[:, None] * c[2] + (t ** 3)[:, None] * c[3]


def _bez1(c, t):
    u = 1 - t
    return (3 * u * u)[:, None] * (c[1] - c[0]) + (6 * u * t)[:, None] * (c[2] - c[1]) + (3 * t * t)[:, None] * (c[3] - c[2])


def _bez2(c, t):
    u = 1 - t
    return (6 * u)[:, None] * (c[2] - 2 * c[1] + c[0]) + (6 * t)[:, None] * (c[3] - 2 * c[2] + c[1])


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def _chord_param(p):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return d / d[-1] if d[-1] > 0 else d


def _fit_one(p, u, t1, t2):
    n = len(p)
    p0, p3 = p[0], p[-1]
    b0 = (1 - u) ** 3; b1 = 3 * u * (1 - u) ** 2; b2 = 3 * u * u * (1 - u); b3 = u ** 3
    a1 = b1[:, None] * t1; a2 = b2[:, None] * t2
    C = np.array([[np.sum(a1 * a1), np.sum(a1 * a2)], [np.sum(a1 * a2), np.sum(a2 * a2)]])
    tmp = p - (b0 + b1)[:, None] * p0 - (b2 + b3)[:, None] * p3
    X = np.array([np.sum(a1 * tmp), np.sum(a2 * tmp)])
    det = C[0, 0] * C[1, 1] - C[0, 1] * C[1, 0]
    seg = np.linalg.norm(p3 - p0)
    if abs(det) > 1e-12:
        al1 = (X[0] * C[1, 1] - X[1] * C[0, 1]) / det
        al2 = (C[0, 0] * X[1] - C[1, 0] * X[0]) / det
    else:
        al1 = al2 = 0
    eps = 1e-6 * seg
    if al1 < eps or al2 < eps:
        al1 = al2 = seg / 3
    return np.array([p0, p0 + t1 * al1, p3 + t2 * al2, p3])


def _max_err(p, c, u):
    d = np.linalg.norm(_bez(c, u) - p, axis=1)
    i = int(np.argmax(d))
    return d[i], i


def _reparam(p, c, u):
    q = _bez(c, u) - p; d1 = _bez1(c, u); d2 = _bez2(c, u)
    num = np.sum(q * d1, axis=1); den = np.sum(d1 * d1, axis=1) + np.sum(q * d2, axis=1)
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    return np.clip(u - num / den, 0, 1)


def fit_cubic(p, t1, t2, tol, depth=0):
    """p: Nx2 points (open run). t1: unit tangent at start (pointing along curve), t2: unit tangent at end (pointing back)."""
    n = len(p)
    if n == 2:
        d = np.linalg.norm(p[1] - p[0]) / 3
        return [np.array([p[0], p[0] + t1 * d, p[1] + t2 * d, p[1]])]
    u = _chord_param(p)
    c = _fit_one(p, u, t1, t2)
    err, split = _max_err(p, c, u)
    if err < tol:
        return [c]
    if err < tol * 4:
        for _ in range(6):
            u = _reparam(p, c, u)
            c = _fit_one(p, u, t1, t2)
            err, split = _max_err(p, c, u)
            if err < tol:
                return [c]
    split = min(max(split, 1), n - 2)
    tc = _unit(p[split - 1] - p[split + 1])
    tc2 = -tc
    return fit_cubic(p[:split + 1], t1, tc, tol, depth + 1) + fit_cubic(p[split:], tc2, t2, tol, depth + 1)


def corners(raw, K=12, thresh=40.0, sigma=3.0):
    """raw: Nx2 closed contour (source px, ~0.33px spacing). Returns sorted corner indices."""
    N = len(raw)
    sm = np.stack([gaussian_filter1d(raw[:, 0], sigma, mode='wrap'), gaussian_filter1d(raw[:, 1], sigma, mode='wrap')], 1)
    v1 = sm - np.roll(sm, K, axis=0)
    v2 = np.roll(sm, -K, axis=0) - sm
    a1 = np.arctan2(v1[:, 1], v1[:, 0]); a2 = np.arctan2(v2[:, 1], v2[:, 0])
    d = np.degrees(np.abs((a2 - a1 + np.pi) % (2 * np.pi) - np.pi))
    idx = np.where(d > thresh)[0]
    if len(idx) == 0:
        return []
    # group consecutive (cyclic) runs
    groups = []; cur = [idx[0]]
    for i in idx[1:]:
        if i - cur[-1] <= K: cur.append(i)
        else: groups.append(cur); cur = [i]
    groups.append(cur)
    if len(groups) > 1 and (groups[0][0] + N - groups[-1][-1]) <= K:
        groups[0] = groups[-1] + groups[0]; groups.pop()
    out = []
    for g in groups:
        # weighted centre of the run's top deflection
        gi = np.array(g) % N
        best = gi[np.argmax(d[gi])]
        out.append(int(best))
    return sorted(out)


def _line_fit(p):
    c = p.mean(0); u, s, vt = np.linalg.svd(p - c, full_matrices=False)
    return c, vt[0]


def _dev(p, a, b):
    d = b - a; n = np.linalg.norm(d)
    if n < 1e-9: return np.linalg.norm(p - a, axis=1).max()
    return np.abs((p[:, 0] - a[0]) * d[1] / n - (p[:, 1] - a[1]) * d[0] / n).max()


def _inter(c1, d1, c2, d2):
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-6: return None
    t = ((c2[0] - c1[0]) * d2[1] - (c2[1] - c1[1]) * d2[0]) / den
    return c1 + t * d1


def contour_to_edges(raw, curve_tol=0.6, straight_tol=0.6, min_straight=26.0, ppx=3.0):
    """raw: closed contour, source px, ~1/ppx px spacing. Returns edges [['L',p,q] | ['B',p,c1,c2,q]] (closed, shared vertices)."""
    N = len(raw)
    cs = corners(raw)
    if cs:
        raw = np.roll(raw, -cs[0], axis=0); cs = [(c - cs[0]) % N for c in cs]
    cs = sorted(cs)
    bounds = cs if cs else [0]
    runs = []
    for k, a in enumerate(bounds):
        b = bounds[(k + 1) % len(bounds)]
        if cs:
            idx = np.arange(a, b + 1) if b > a else np.r_[np.arange(a, N), 0]
        else:
            idx = np.r_[np.arange(0, N), 0]
        runs.append(raw[idx])
    minpts = int(min_straight * ppx); step = max(2, int(2 * ppx))
    pieces = []   # (kind, pts)
    for r, has_corner in [(r, bool(cs)) for r in runs]:
        n = len(r); s = 0; buf_start = 0
        ar = arc_runs(r)
        if len(ar) == 1 and ar[0][0] == 'A':      # a clean single arc: never mistake it for a straight edge
            pieces.append(('C', r)); pieces.append(('CORNER', None)); continue
        while s < n - 1:
            e0 = s + minpts
            if e0 < n and _dev(r[s:e0 + 1], r[s], r[e0]) < straight_tol:
                e = e0
                while e + step < n and _dev(r[s:e + step + 1], r[s], r[e + step]) < straight_tol: e += step
                if e + step >= n - 1 and n - 1 - e <= 3 * step and _dev(r[s:], r[s], r[-1]) < straight_tol: e = n - 1
                if s > buf_start: pieces.append(('C', r[buf_start:s + 1]))
                pieces.append(('L', r[s:e + 1])); s = e; buf_start = e
            else:
                s += step
        if buf_start < n - 1: pieces.append(('C', r[buf_start:]))
        pieces.append(('CORNER', None))
    # vertices between pieces
    seq = [p for p in pieces]
    # drop trailing marker handling: build list with marker positions
    items = []; markers = []
    for kind, pts in seq:
        if kind == 'CORNER':
            markers.append(len(items)); continue
        items.append([kind, pts])
    M = len(items)
    # corner flags: marker at index m means a corner between items[m-1] and items[m]
    cornerat = set(m % M for m in markers) if cs else set()
    lines = [(_line_fit(p) if k == 'L' else None) for k, p in items]
    verts = []
    for i in range(M):
        prev, cur = items[i - 1], items[i]
        pe, ps = prev[1][-1], cur[1][0]
        if prev[0] == 'L' and cur[0] == 'L':
            q = _inter(lines[i - 1][0], lines[i - 1][1], lines[i][0], lines[i][1])
            mid = (pe + ps) / 2
            v = q if (q is not None and np.linalg.norm(q - mid) < 4.0) else mid
        elif prev[0] == 'L':
            c, d = lines[i - 1]; v = c + d * np.dot(pe - c, d)
        elif cur[0] == 'L':
            c, d = lines[i]; v = c + d * np.dot(ps - c, d)
        else:
            v = (pe + ps) / 2
        verts.append(v)
    edges = []
    for i, (kind, pts) in enumerate(items):
        a, b = verts[i], verts[(i + 1) % M]
        if kind == 'L':
            edges.append(['L', tuple(a), tuple(b)])
        else:
            p = pts.copy(); p[0] = a; p[-1] = b
            m = min(9, len(p) // 3)
            def tan_start():
                pi = items[i - 1]
                if pi[0] == 'L' and (i not in cornerat): return _unit(lines[i - 1][1] * np.sign(np.dot(lines[i - 1][1], p[min(m, len(p) - 1)] - a) or 1))
                return _unit(p[min(m, len(p) - 1)] - p[0])
            def tan_end():
                nj = items[(i + 1) % M]
                if nj[0] == 'L' and (((i + 1) % M) not in cornerat): return _unit(lines[(i + 1) % M][1] * np.sign(np.dot(lines[(i + 1) % M][1], p[max(-m - 1, -len(p))] - b) or 1))
                return _unit(p[max(-m - 1, -len(p))] - p[-1])
            t1, t2 = tan_start(), tan_end()
            if len(p) < 4:
                edges.append(['L', tuple(a), tuple(b)]); continue
            arcs = arc_runs(p)
            if any(x[0] == 'A' for x in arcs):
                for c in arcs_to_beziers(arcs, a, b):
                    edges.append(['B', tuple(c[0]), tuple(c[1]), tuple(c[2]), tuple(c[3])])
                continue
            if M == 1:   # closed smooth loop, split in two
                h = len(p) // 2
                tm = _unit(p[h + 3] - p[h - 3])
                segs = fit_cubic(p[:h + 1], t1, -tm, curve_tol) + fit_cubic(p[h:], tm, t2, curve_tol)
            else:
                segs = fit_cubic(p, t1, t2, curve_tol)
            for c in segs:
                edges.append(['B', tuple(c[0]), tuple(c[1]), tuple(c[2]), tuple(c[3])])
    # make vertices exactly shared
    for i in range(len(edges)):
        nxt = edges[(i + 1) % len(edges)]
        edges[i][-1] = nxt[1]
    return edges


def _circle(p):
    A = np.c_[p[:, 0], p[:, 1], np.ones(len(p))]
    b = -(p[:, 0] ** 2 + p[:, 1] ** 2)
    sol = np.linalg.lstsq(A, b, rcond=None)[0]
    c = np.array([-sol[0] / 2, -sol[1] / 2]); r2 = c @ c - sol[2]
    if r2 <= 0: return None
    R = math.sqrt(r2); res = np.abs(np.linalg.norm(p - c, axis=1) - R)
    ang = np.unwrap(np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0]))
    d = np.diff(ang)
    mono = (d > -0.02).all() or (d < 0.02).all()
    return c, R, ang[0], ang[-1], res.max(), math.sqrt((res ** 2).mean()), mono


def arc_runs(p, rms_tol=0.3, max_tol=0.8, maxR=450, minpts=24):
    """Split a curved run into circular arcs ('A', c, R, a0, a1) and leftover point runs ('P', pts)."""
    if len(p) < minpts: return [('P', p)]
    f = _circle(p)
    if f is not None:
        c, R, a0, a1, mx, rms, mono = f
        if mono and R < maxR and R > 4 and mx < max_tol and rms < rms_tol and abs(a1 - a0) > 0.15:
            return [('A', c, R, a0, a1)]
    h = len(p) // 2
    l = arc_runs(p[:h + 1], rms_tol, max_tol, maxR, minpts); r = arc_runs(p[h:], rms_tol, max_tol, maxR, minpts)
    out = l + r
    # merge neighbouring leftovers
    m = []
    for it in out:
        if m and m[-1][0] == 'P' and it[0] == 'P': m[-1] = ('P', np.vstack([m[-1][1], it[1][1:]]))
        else: m.append(it)
    return m


def arcs_to_beziers(pieces, a, b, tol=0.6):
    """Convert arc and leftover pieces to cubic Beziers, joining neighbours at midpoints and pinning the ends to a and b."""
    groups = []   # list of lists of [P0,C1,C2,P3]
    for it in pieces:
        if it[0] == 'A':
            _, c, R, a0, a1 = it
            g = []
            n = max(1, int(math.ceil(abs(a1 - a0) / (math.pi / 2) - 1e-9)))
            for i in range(n):
                t0 = a0 + (a1 - a0) * i / n; t1 = a0 + (a1 - a0) * (i + 1) / n
                k = 4 / 3 * math.tan((t1 - t0) / 4)
                P0 = c + R * np.array([math.cos(t0), math.sin(t0)]); P3 = c + R * np.array([math.cos(t1), math.sin(t1)])
                C1 = P0 + k * R * np.array([-math.sin(t0), math.cos(t0)]); C2 = P3 - k * R * np.array([-math.sin(t1), math.cos(t1)])
                g.append([P0, C1, C2, P3])
            groups.append(g)
        else:
            p = it[1]; m = min(6, len(p) - 1)
            t1 = _unit(p[m] - p[0]); t2 = _unit(p[-1 - m] - p[-1])
            groups.append([list(c) for c in fit_cubic(p, t1, t2, tol)])
    pts = [c for g in groups for c in g]
    pts = [[np.array(q, float) for q in c] for c in pts]
    d0 = a - pts[0][0]; pts[0][0] = pts[0][0] + d0; pts[0][1] = pts[0][1] + d0
    d1 = b - pts[-1][3]; pts[-1][3] = pts[-1][3] + d1; pts[-1][2] = pts[-1][2] + d1
    for i in range(len(pts) - 1):
        m = (pts[i][3] + pts[i + 1][0]) / 2
        d = m - pts[i][3]; pts[i][3] = pts[i][3] + d; pts[i][2] = pts[i][2] + d
        d = m - pts[i + 1][0]; pts[i + 1][0] = pts[i + 1][0] + d; pts[i + 1][1] = pts[i + 1][1] + d
    return pts

# ===== end helpers =====

ap = argparse.ArgumentParser()
ap.add_argument('--src', default=r'G:\My Drive\Agent\clients\oshay-duke-jackson\Vicland partnership deck\PDS logo.png')
ap.add_argument('--img', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'img'))
args = ap.parse_args()

BX, BY, BW, BH = 1466, 650, 1584, 820          # artwork box in the source PNG
BLUR = 0.6                                     # px (source) gaussian smoothing before tracing
S = 3                                          # trace upscale
GLOSS_Y = 515.0                                # row where the glossy band ends (art coords)
SNAP_DEG = 3.0                                 # angle tolerance for snapping
CHAIN_TOL = 0.9                                # px, runs of near straight edges within this of one line are merged
FLAT_TOL = 1.0                                 # px, a flat Bezier this close to its chord becomes a straight line
STRAIGHT_TOL = 0.45                            # px, a Bezier whose controls sit this close to its chord becomes a line
ROUND_CHIP = 12.0                              # px, rounded corner chips between two straight edges are squared off
MIN_EDGE = 8.0                                 # px, shorter straight edges are tracing chips and get removed
CLUSTER = 1.0                                  # px, merge H/V line offsets closer than this

im = cv2.imread(args.src, cv2.IMREAD_UNCHANGED)
c = im[BY:BY + BH, BX:BX + BW]
A = c[:, :, 3].astype(np.float32) / 255
RGB = c[:, :, 2::-1].astype(np.int32)
sil = A >= .5

# ---------- masks (full res, art coordinates) ----------
rows = np.arange(BH)[:, None] * np.ones((1, BW))
cols = np.ones((BH, 1)) * np.arange(BW)[None, :]
dark = (RGB.max(2) < 48) & sil            # drop shadow pixels

def comps(mask, minarea=60):
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    out = [(st[i, 4], st[i, 0], i) for i in range(1, n) if st[i, 4] >= minarea]
    return lab, sorted(out, key=lambda t: t[1])

def up_alpha(fa, box):
    """cubic upscale of a float alpha crop, returns (array, x0, y0) crop origin in art px."""
    x0, y0, x1, y1 = box
    crop = fa[y0:y1, x0:x1]
    u = cv2.resize(crop, None, fx=S, fy=S, interpolation=cv2.INTER_CUBIC)
    u = cv2.GaussianBlur(u, (0, 0), BLUR * S)
    return u, x0, y0

def pad_box(st, pad=8):
    x, y, w, h = st
    return (max(0, x - pad), max(0, y - pad), min(BW, x + w + pad), min(BH, y + h + pad))

# ---------- tracing ----------
def trace_mask(m3, ox, oy):
    """m3: bool upscaled mask (True = filled). Returns list of closed edge loops in art coordinates."""
    cn, hier = cv2.findContours(m3.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    curves = []
    for c in cn:
        if len(c) < 60: continue
        pts = c[:, 0, :].astype(float)
        # boundary pixel centres sit half an upscaled pixel inside the true edge: push them outward
        sm = np.stack([gaussian_filter1d(pts[:, 0], 3, mode='wrap'), gaussian_filter1d(pts[:, 1], 3, mode='wrap')], 1)
        tg = np.roll(sm, -3, 0) - np.roll(sm, 3, 0)
        nrm = np.stack([tg[:, 1], -tg[:, 0]], 1); nrm /= (np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9)
        def inside(q):
            xi = np.clip(np.round(q[:, 0]).astype(int), 0, m3.shape[1] - 1); yi = np.clip(np.round(q[:, 1]).astype(int), 0, m3.shape[0] - 1)
            return m3[yi, xi]
        side = np.where(inside(pts + nrm * 1.6), 1.0, -1.0)    # +1 if +normal points into material
        sgn = -np.median(side)                                   # move toward empty side
        pts = pts + nrm * sgn * 0.5
        raw = (pts + 0.5) / S + np.array([ox, oy])
        curves.append(contour_to_edges(raw, ppx=S))
    return curves

def clean_mask(m3):
    # remove specks and tiny holes
    m = m3.astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    for i in range(1, n):
        if st[i, 4] < 40 * S * S: m[lab == i] = 0
    inv = (1 - m).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    for i in range(1, n):
        if st[i, 4] < 60 * S * S: m[lab == i] = 1
    return m.astype(bool)

shapes = {}   # name -> list of curves

def trace_region(name, fa, region, minarea=300):
    """fa float alpha (art res); region bool selecting components; one curves list per component"""
    lab, cl = comps(region, minarea)
    res = []
    for area, x, i in cl:
        ys, xs = np.where(lab == i)
        box = pad_box((xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1))
        sel = (lab == i).astype(np.float32)
        # keep partial alpha near the component edge
        k = cv2.dilate(sel, np.ones((5, 5), np.uint8))
        u, ox, oy = up_alpha(fa * k, box)
        m3 = clean_mask(u >= .5)
        res.append((x, trace_mask(m3, ox, oy)))
    return res

box_the = (rows < 305) & (cols < 615)
the = trace_region('the', A, sil & box_the)
shapes['the'] = [cv for _, cvs in the for cv in cvs]

# PAN block
blockreg = sil & (rows < 305) & (cols >= 615)
lab, cl = comps(blockreg, 5000)
bi = cl[0][2]
ys, xs = np.where(lab == bi)
bbox = pad_box((xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1), 6)
fa_block = A * blockreg      # whole red area, including the red counters of P and A
u, ox, oy = up_alpha(fa_block, bbox)
red3 = u >= .5
shapes['pan-block-holes'] = trace_mask(clean_mask(red3), ox, oy)
cnts, _ = cv2.findContours(red3.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
hull = cv2.convexHull(np.vstack(cnts))
hull_mask = np.zeros(red3.shape, np.uint8); cv2.fillPoly(hull_mask, [hull], 1)
hull_mask = hull_mask.astype(bool)
shapes['pan-block'] = trace_mask(hull_mask, ox, oy)
# PAN letters = hull minus red
let3 = hull_mask & ~red3
let3 = cv2.erode(let3.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)   # drop 1px AA rims along hull edges
let3 = cv2.dilate(let3.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & hull_mask
shapes['pan-letters'] = trace_mask(clean_mask(let3), ox, oy)

# AFRICAN
af_region = sil & ~dark & (rows > 335) & (rows < 645)
fa_af = A * (~dark)
afc = trace_region('african', fa_af, af_region, minarea=2000)
names = ['a1', 'f', 'r', 'i', 'c', 'a2', 'n']
assert len(afc) == 7, len(afc)
for n_, (_, cvs) in zip(names, afc):
    shapes['african-' + n_] = cvs

# DATING SHOW + slash
dreg = sil & (rows >= 660)
dat = trace_region('dating', A, dreg, minarea=300)
shapes['slash'] = dat[-1][1]
shapes['dating-show'] = [cv for _, cvs in dat[:-1] for cv in cvs]

# ---------- refinement ----------
def ang(p, q):
    return math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) % 180

def length(p, q): return math.hypot(q[0] - p[0], q[1] - p[1])

def merge_collinear(edges):
    ch = True
    while ch and len(edges) > 3:
        ch = False
        for i in range(len(edges)):
            a, b = edges[i], edges[(i + 1) % len(edges)]
            if a[0] == 'L' and b[0] == 'L':
                d = abs(ang(a[1], a[2]) - ang(b[1], b[2])); d = min(d, 180 - d)
                if d < 1.5 or length(*b[1:]) < 1.0 or length(*a[1:]) < 1.0:
                    edges[i] = ['L', a[1], b[2]]; del edges[(i + 1) % len(edges)]
                    ch = True; break
    return edges

def inter(l1, l2):
    (x1, y1, dx1, dy1), (x2, y2, dx2, dy2) = l1, l2
    den = dx1 * dy2 - dy1 * dx2
    if abs(den) < 1e-6: return None
    t = ((x2 - x1) * dy2 - (y2 - y1) * dx2) / den
    return (x1 + t * dx1, y1 + t * dy1)

def line_pd(e):
    d = (e[2][0] - e[1][0], e[2][1] - e[1][1]); n = math.hypot(*d) or 1
    return (e[1][0], e[1][1], d[0] / n, d[1] / n)

def chord(e): return length(e[1], e[-1])

def straighten(edges, tol=STRAIGHT_TOL):
    """Beziers whose middle stretch hugs the chord are straight lines with a rounded end baked in"""
    out = []
    for e in edges:
        if e[0] == 'B':
            a, b = e[1], e[4]; L = length(a, b)
            if L > 0.01:
                dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                mx = 0; mfull = 0
                for k in range(13):
                    t = k / 12; u = 1 - t
                    px = u**3 * a[0] + 3 * u * u * t * e[2][0] + 3 * u * t * t * e[3][0] + t**3 * b[0]
                    py = u**3 * a[1] + 3 * u * u * t * e[2][1] + 3 * u * t * t * e[3][1] + t**3 * b[1]
                    dv = abs((px - a[0]) * dy - (py - a[1]) * dx)
                    mfull = max(mfull, dv)
                    if .12 <= t <= .88: mx = max(mx, dv)
                if mx < tol or (mfull < FLAT_TOL and mfull < 0.04 * L): e = ['L', a, b]
        out.append(e)
    return out

def collapse_short(edges, minlen=MIN_EDGE):
    """remove tiny edges (corner chips left by tracing) by joining their neighbours"""
    ch = True
    while ch and len(edges) > 4:
        ch = False
        for i in range(len(edges)):
            e = edges[i]
            pe0, ne0 = edges[i - 1], edges[(i + 1) % len(edges)]
            lim = minlen
            if e[0] == 'B' and pe0[0] == 'L' and ne0[0] == 'L': lim = ROUND_CHIP
            if chord(e) >= lim: continue
            pe, ne = edges[i - 1], edges[(i + 1) % len(edges)]
            q = None
            if pe[0] == 'L' and ne[0] == 'L':
                q = inter(line_pd(pe), line_pd(ne))
                mid = ((e[1][0] + e[-1][0]) / 2, (e[1][1] + e[-1][1]) / 2)
                if q is None or math.hypot(q[0] - mid[0], q[1] - mid[1]) > 12: q = mid
            else:
                q = ((e[1][0] + e[-1][0]) / 2, (e[1][1] + e[-1][1]) / 2)
            j = (i + 1) % len(edges)
            if pe[0] == 'L': pe[2] = q
            else:
                pe[3] = (pe[3][0] + q[0] - pe[4][0], pe[3][1] + q[1] - pe[4][1]); pe[4] = q
            if ne[0] == 'L': ne[1] = q
            else:
                ne[2] = (ne[2][0] + q[0] - ne[1][0], ne[2][1] + q[1] - ne[1][1]); ne[1] = q
            del edges[i]; ch = True; break
    return edges

def flat_dev(e):
    """max distance of an edge's points from its own chord"""
    if e[0] == 'L': return 0.0
    a, b = e[1], e[4]; L = length(a, b)
    if L < 0.01: return 99.0
    dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; mx = 0
    for k in range(1, 12):
        t = k / 12; u = 1 - t
        px = u**3 * a[0] + 3 * u * u * t * e[2][0] + 3 * u * t * t * e[3][0] + t**3 * b[0]
        py = u**3 * a[1] + 3 * u * u * t * e[2][1] + 3 * u * t * t * e[3][1] + t**3 * b[1]
        mx = max(mx, abs((px - a[0]) * dy - (py - a[1]) * dx))
    return mx

def merge_flat_chains(edges, tol=CHAIN_TOL, minlen=10.0):
    """join runs of consecutive straight or nearly straight edges into one line (removes edge wobble)"""
    i = 0; out = []; n = len(edges)
    flat = [e[0] == 'L' or flat_dev(e) < 1.3 for e in edges]
    while i < n:
        best = None
        if flat[i]:
            j = i
            while j + 1 < n and flat[j + 1]:
                j += 1
                a, b = edges[i][1], edges[j][-1]; Lc = length(a, b)
                if Lc < 1: continue
                dx, dy = (b[0] - a[0]) / Lc, (b[1] - a[1]) / Lc
                pts = [edges[k][-1] for k in range(i, j + 1)]
                if max(abs((p[0] - a[0]) * dy - (p[1] - a[1]) * dx) for p in pts) < tol and Lc >= minlen: best = j
                elif Lc > 400: break
        if best is not None and best > i:
            out.append(['L', edges[i][1], edges[best][-1]]); i = best + 1
        else:
            out.append(edges[i]); i += 1
    return out

all_edges = []
for name, cvs in shapes.items():
    for k, ed in enumerate(cvs):
        cvs[k] = merge_collinear(merge_flat_chains(collapse_short(merge_collinear(straighten(ed)))))
        all_edges.append((name, cvs[k]))

def classify(e):
    if e[0] != 'L' or length(e[1], e[2]) < 10: return None
    t = ang(e[1], e[2])
    if min(t, 180 - t) < SNAP_DEG: return 'H'
    if abs(t - 90) < SNAP_DEG: return 'V'
    if abs(t - 60) < SNAP_DEG: return 'D1'
    if abs(t - 120) < SNAP_DEG: return 'D2'
    return None

# gather offsets for global clustering
items = []   # (kind, value, weight, edge)
for name, ed in all_edges:
    for e in ed:
        k = classify(e)
        if k == 'H': items.append(('H', (e[1][1] + e[2][1]) / 2, length(e[1], e[2]), e))
        elif k == 'V': items.append(('V', (e[1][0] + e[2][0]) / 2, length(e[1], e[2]), e))
def cluster(kind):
    its = sorted([i for i in items if i[0] == kind], key=lambda i: i[1])
    groups = []; cur = []
    for it in its:
        if cur and it[1] - cur[0][1] > CLUSTER: groups.append(cur); cur = []
        cur.append(it)
    if cur: groups.append(cur)
    for g in groups:
        w = sum(i[2] for i in g); v = sum(i[1] * i[2] for i in g) / w
        for i in g: i[3].append(('snap', kind, v))
cluster('H'); cluster('V')

SQ3 = math.sqrt(3)
def line_of(e):
    """snapped line as (px,py,dx,dy) or None"""
    s = [x for x in e if isinstance(x, tuple) and x and x[0] == 'snap']
    if s:
        _, kind, v = s[0]
        return (0, v, 1, 0) if kind == 'H' else (v, 0, 0, 1)
    k = classify(e)
    if k in ('D1', 'D2'):
        mx, my = (e[1][0] + e[2][0]) / 2, (e[1][1] + e[2][1]) / 2
        # 30 degrees off vertical
        return (mx, my, .5 if k == 'D1' else -.5, SQ3 / 2)
    return None

def project(p, l):
    x, y, dx, dy = l
    t = (p[0] - x) * dx + (p[1] - y) * dy
    return (x + t * dx, y + t * dy)

def endpoints(e): return (e[1], e[-1])

def refine(ed):
    n = len(ed)
    lines = [line_of(e) for e in ed]
    # new start points of each edge (vertex i between edge i-1 and i)
    newv = []
    for i in range(n):
        p = ed[i][1]; lp, ln = lines[i - 1], lines[i]
        q = None
        if lp and ln:
            q = inter(lp, ln)
            if q is None: q = project(p, ln)
        elif lp: q = project(p, lp)
        elif ln: q = project(p, ln)
        if q is None or math.hypot(q[0] - p[0], q[1] - p[1]) > 7: q = p
        newv.append(q)
    out = []
    for i, e in enumerate(ed):
        a = newv[i]; b = newv[(i + 1) % n]
        if e[0] == 'L': out.append(['L', a, b])
        else:
            da = (a[0] - e[1][0], a[1] - e[1][1]); db = (b[0] - e[-1][0], b[1] - e[-1][1])
            out.append(['B', a, (e[2][0] + da[0], e[2][1] + da[1]), (e[3][0] + db[0], e[3][1] + db[1]), b])
    return out

for name in shapes:
    shapes[name] = [refine(ed) for ed in shapes[name]]

# ---------- path output ----------
def f(v):
    s = ('%.1f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s

def path_d(cvs):
    d = []
    for ed in cvs:
        r = lambda p: (round(p[0], 1), round(p[1], 1))
        p0 = r(ed[0][1]); d.append('M%s %s' % (f(p0[0]), f(p0[1])))
        cur = p0
        for e in ed:
            if e[0] == 'L':
                q = r(e[2])
                if q == cur: continue
                if q[1] == cur[1]: d.append('H' + f(q[0]))
                elif q[0] == cur[0]: d.append('V' + f(q[1]))
                else: d.append('L%s %s' % (f(q[0]), f(q[1])))
                cur = q
            else:
                c1, c2, q = r(e[2]), r(e[3]), r(e[4])
                d.append('C%s %s %s %s %s %s' % (f(c1[0]), f(c1[1]), f(c2[0]), f(c2[1]), f(q[0]), f(q[1])))
                cur = q
        d.append('Z')
    return ''.join(d)

D = {k: path_d(v) for k, v in shapes.items()}

# ---------- colours measured from the source ----------
def hexc(rgb): return '#%02X%02X%02X' % tuple(int(round(x)) for x in rgb)
flat_px = RGB[(A > .99) & (rows >= 660) & (cols < 200)]
RED_MEAS = np.median(flat_px, axis=0)
# gradient stops from lower (non gloss) half of AFRICAN letters
low = (A > .99) & ~dark & (rows > 530) & (rows < 615) & (RGB.max(2) > 60)
xs_stops = [0, 160, 330, 500, 700, 900, 1100, 1300, 1584]
stops = []
for xs_ in xs_stops:
    sel = low & (cols >= max(0, xs_ - 40)) & (cols <= xs_ + 40)
    # fall back to wider window when empty (gaps between letters)
    w = 40
    while sel.sum() < 200:
        w += 40; sel = low & (cols >= xs_ - w) & (cols <= xs_ + w)
    stops.append((xs_ / BW, RGB[sel].mean(axis=0)))
print('measured red', hexc(RED_MEAS), 'stops', [(round(o, 2), hexc(c)) for o, c in stops])

grad_classic = ''.join('<stop offset="%s" stop-color="%s"/>' % (f(round(o, 3)), hexc(cc)) for o, cc in stops)
RED_FLAT, INK, CREAM = '#E3241F', '#141012', '#F4EADB'
grad_flat = ('<stop offset="0" stop-color="#5E3A66"/><stop offset=".5" stop-color="#C2356B"/>'
             '<stop offset="1" stop-color="%s"/>' % RED_FLAT)

letters = ['a1', 'f', 'r', 'i', 'c', 'a2', 'n']
VB = '0 0 %d %d' % (BW, BH)

def svg(kind):
    if kind in ('classic', 'flat'):
        red = hexc(RED_MEAS) if kind == 'classic' else RED_FLAT
        black = '#000' if kind == 'classic' else INK
        pan = '#fff' if kind == 'classic' else CREAM
        defs = '<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="%d" y2="0">%s</linearGradient>' % (
            BW, grad_classic if kind == 'classic' else grad_flat)
        if kind == 'classic':
            defs += ('<linearGradient id="gl" gradientUnits="userSpaceOnUse" x1="0" y1="355" x2="0" y2="%s">'
                     '<stop offset="0" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="#fff" stop-opacity=".66"/></linearGradient>'
                     '<clipPath id="gc"><rect x="0" y="340" width="%d" height="%s"/></clipPath>' % (f(GLOSS_Y), BW, f(GLOSS_Y - 340)))
        af = ''
        for l in letters:
            if kind == 'classic':
                af += '<g id="african-%s"><path id="african-%s-fill" d="%s"/><use href="#african-%s-fill" clip-path="url(#gc)" fill="url(#gl)"/></g>' % (l, l, D['african-' + l], l)
            else:
                af += '<path id="african-%s" d="%s"/>' % (l, D['african-' + l])
        body = ('<path id="the" fill="%s" d="%s"/>' % (black, D['the']) +
                '<path id="pan-block" fill="%s" d="%s"/>' % (red, D['pan-block']) +
                '<path id="pan-letters" fill="%s" d="%s"/>' % (pan, D['pan-letters']) +
                '<g id="african" fill="url(#g)">%s</g>' % af +
                '<path id="dating-show" fill="%s" d="%s"/>' % (red, D['dating-show']) +
                '<path id="slash" fill="%s" d="%s"/>' % (red, D['slash']))
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s" role="img" aria-label="The Pan African Dating Show" fill-rule="evenodd">'
                '<defs>%s</defs>%s</svg>') % (VB, defs, body)
    col = {'black': INK, 'cream': CREAM, 'red': RED_FLAT}[kind]
    af = ''.join('<path id="african-%s" d="%s"/>' % (l, D['african-' + l]) for l in letters)
    body = ('<path id="the" d="%s"/><path id="pan-block" d="%s"/><g id="african">%s</g>'
            '<path id="dating-show" d="%s"/><path id="slash" d="%s"/>') % (D['the'], D['pan-block-holes'], af, D['dating-show'], D['slash'])
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s" role="img" aria-label="The Pan African Dating Show" fill="%s" fill-rule="evenodd">%s</svg>'
            % (VB, col, body))

os.makedirs(args.img, exist_ok=True)
for kind in ('classic', 'flat', 'black', 'cream', 'red'):
    out = os.path.join(args.img, 'pds-logo-%s.svg' % kind)
    s = svg(kind)
    open(out, 'w', encoding='utf-8').write(s)
    print(out, len(s.encode()), 'bytes')
