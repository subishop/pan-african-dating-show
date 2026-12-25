"""Recolour the master pattern tile into multi colour brand variants.
Run: python -I tools/colour-pattern-tile.py [variant ...]
Shapes are never altered, only colour. Wrap aware so the tile stays seamless."""
import sys, os, numpy as np, cv2
from scipy import ndimage as ndi
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MASTER = os.path.join(HERE, 'pattern-tile-master.png')
OUT = os.path.join(ROOT, 'img')

_hex = dict(red='E3241F', black='141012', cream='F4EADB', pink='C2356B', purple='5E3A66', yellow='FFC21A')
PAL = {k: np.array([int(v[i:i + 2], 16) for i in (0, 2, 4)], np.float32) for k, v in _hex.items()}

VARIANTS = {
    'cream': dict(ground='cream', w=dict(red=.34, black=.26, pink=.14, purple=.13, yellow=.13), heart='red'),
    'black': dict(ground='black', w=dict(cream=.34, red=.26, yellow=.16, pink=.14, purple=.10), heart='red'),
    'red': dict(ground='red', w=dict(cream=.40, black=.25, yellow=.20, purple=.15), heart='cream'),
    'cream-calm': dict(cw=0.8, ground='cream', w=dict(black=.45, red=.35, yellow=.10, pink=.10), heart='red'),
}
SEEDS = range(48)
HEART_XY = (460, 590)  # a pixel inside the heart (x, y) on the full size master
P = 100                # wrap padding for graph work


def load():
    m = cv2.imread(MASTER, -1) > 127
    H, W = m.shape
    lab, n = ndi.label(m, structure=np.ones((3, 3)))
    par = list(range(n + 1))

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    def u(a, b):
        if a and b:
            par[f(a)] = f(b)
    for y in range(H):
        for dy in (-1, 0, 1):
            if 0 <= y + dy < H:
                u(lab[y, W - 1], lab[y + dy, 0])
    for x in range(W):
        for dx in (-1, 0, 1):
            u(lab[H - 1, x], lab[0, (x + dx) % W])
    ids = {}
    for i in range(1, n + 1):
        ids.setdefault(f(i), len(ids) + 1)
    lut = np.array([0] + [ids[f(i)] for i in range(1, n + 1)])
    return m, lut[lab], len(ids)


def graph(lab, k):
    """neighbour pairs (<40px) and min distances (<90px), wrap aware"""
    pad = np.pad(lab, P, mode='wrap')
    objs = ndi.find_objects(pad)
    dist = {}
    for i, sl in enumerate(objs, 1):
        y0, y1 = max(sl[0].start - 95, 0), min(sl[0].stop + 95, pad.shape[0])
        x0, x1 = max(sl[1].start - 95, 0), min(sl[1].stop + 95, pad.shape[1])
        sub = pad[y0:y1, x0:x1]
        dt = ndi.distance_transform_edt(sub != i)
        near = dt < 90
        for j in np.unique(sub[near]):
            if j and j != i:
                d = dt[sub == j].min()
                dist[(i, j)] = min(dist.get((i, j), 1e9), d)
    return dist


def make_groups(lab, k, area, dist, heart):
    SMALL = 5000
    par = list(range(k + 1))

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for i in range(1, k + 1):
        if area[i] >= SMALL or i == heart:
            continue
        best, bd = None, 1e9
        for (a, b), d in dist.items():  # nearest big piece within 70px
            if a == i and area[b] >= SMALL and b != heart and d < 70 and d < bd:
                best, bd = b, d
        if best is None:                # else nearest small piece within 45px
            for (a, b), d in dist.items():
                if a == i and area[b] < SMALL and b != heart and d < 45 and d < bd:
                    best, bd = b, d
        if best is not None:
            par[f(i)] = f(best)
    gid, g = {}, np.zeros(k + 1, int)
    for i in range(1, k + 1):
        g[i] = gid.setdefault(f(i), len(gid))
    return g, len(gid)


def assign(cfg, lab, k, area, dist, g, ng, hg, seed):
    rng = np.random.default_rng(seed)
    H, W = lab.shape
    garea = np.bincount(g[1:], weights=area[1:], minlength=ng)
    cols = list(cfg['w'])
    target = np.array([cfg['w'][c] for c in cols])
    target /= target.sum()
    nb = [set() for _ in range(ng)]
    for (a, b), d in dist.items():
        if d < 40 and g[a] != g[b]:
            nb[g[a]].add(g[b])
            nb[g[b]].add(g[a])
    cell = (np.arange(H)[:, None] * 3 // H) * 3 + (np.arange(W)[None, :] * 3 // W)
    gcell = np.zeros((ng, 9))
    for i in range(1, k + 1):
        gcell[g[i]] += np.bincount(cell[lab == i], minlength=9)
    tot = garea.sum()
    pairs = [(i, j) for i in range(ng) for j in nb[i] if j > i]
    hc = cols.index(cfg['heart'])

    def cost(a):
        s = np.bincount(a, weights=garea, minlength=len(cols)) / tot
        c = 400 * ((s - target) ** 2).sum()
        for i, j in pairs:
            if a[i] == a[j]:
                c += cfg.get('cw', 3.0) + 0.00002 * (garea[i] + garea[j]) ** .5
        for ci in range(len(cols)):
            m = gcell[a == ci].sum(0)
            if m.sum() > 0:
                c += 3.0 * ((m / m.sum() - 1 / 9) ** 2).sum()
        return c
    a = rng.integers(0, len(cols), ng)
    a[hg] = hc
    c0, T = cost(a), 0.5
    for _ in range(14000):
        i = rng.integers(ng)
        if i == hg:
            continue
        old = a[i]
        a[i] = rng.integers(len(cols))
        if a[i] == old:
            continue
        c1 = cost(a)
        if c1 < c0 or rng.random() < np.exp((c0 - c1) / T):
            c0 = c1
        else:
            a[i] = old
        T = max(0.01, T * 0.9995)
    conflicts = sum(1 for i, j in pairs if a[i] == a[j])
    return a, c0, cols, conflicts


def render(lab, k, g, a, cols, ground):
    M = 40
    pl = np.pad(lab, M, mode='wrap')
    out = np.tile(PAL[ground], (pl.shape[0], pl.shape[1], 1))
    for ci, cn in enumerate(cols):
        ids = [i for i in range(1, k + 1) if a[g[i]] == ci]
        if not ids:
            continue
        al = cv2.GaussianBlur(np.isin(pl, ids).astype(np.float32), (0, 0), 1.2)
        out = out * (1 - al[..., None]) + PAL[cn] * al[..., None]
    return out[M:-M, M:-M]


def wrap_resize(img, w):
    """resize a tile without breaking the seam: pad by wrapping, resize, crop"""
    H, W = img.shape[:2]
    sc = w / W
    pad = 48
    big = np.pad(img, ((pad, pad), (pad, pad), (0, 0)), mode='wrap').astype(np.float32)
    r = cv2.resize(big, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    o = int(round(pad * sc))
    h = int(round(H * sc))
    return Image.fromarray(np.clip(r[o:o + h, o:o + w] + .5, 0, 255).astype(np.uint8))


def main(names):
    m, lab, k = load()
    area = np.bincount(lab.ravel(), minlength=k + 1).astype(float)
    heart = lab[HEART_XY[1], HEART_XY[0]]
    assert heart > 0, 'heart pixel not on a shape'
    dist = graph(lab, k)
    g, ng = make_groups(lab, k, area, dist, heart)
    print('components', k, 'groups', ng, 'heart comp', heart, 'area', area[heart])
    for name in names:
        cfg = VARIANTS[name]
        best = None
        for s in SEEDS:
            r = assign(cfg, lab, k, area, dist, g, ng, g[heart], s)
            if best is None or r[1] < best[1][1]:
                best = (s, r)
        s, (a, c, cols, conf) = best
        share = {cn: float(area[1:][np.isin(g[1:], np.where(a == ci)[0])].sum() / area[1:].sum()) for ci, cn in enumerate(cols)}
        print(name, 'seed', s, 'conflicts', conf, {kk: round(v, 3) for kk, v in share.items()})
        img = render(lab, k, g, a, cols, cfg['ground'])
        full = Image.fromarray(np.clip(img + .5, 0, 255).astype(np.uint8))
        for w in (1500, 750):
            wrap_resize(img, w).save(os.path.join(OUT, f'pds-pattern-multi-{name}-{w}.webp'), quality=82, method=6)
        full.save(os.path.join(os.environ.get('TEMP', '.'), 'pds-look', f'full-{name}.png'))


if __name__ == '__main__':
    main(sys.argv[1:] or list(VARIANTS))
