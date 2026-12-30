/* Watch page only. Needs js/site.js (html.sp and --sp). Two small jobs:
   1. keep the held hero's height (so a hero taller than the screen shows its foot before it holds) and the
      window's height (how far the hero's lower pattern rides up with the cream section);
   2. wide screens: the cream markings at the top of the Shorts draw themselves as the page scrolls, with the same
      pen strokes as the hero (data/hero-strokes.json), on a canvas that wears the finished layer's own mask. */
(function () {
  'use strict';
  var root = document.documentElement;
  if (!root.classList.contains('sp')) return;
  var hero = document.getElementById('hero');
  function height() {
    hero.style.setProperty('--hero-h', hero.offsetHeight + 'px');
    hero.style.setProperty('--vh', window.innerHeight + 'px');   // the scroll distance of the first transition
  }
  window.addEventListener('resize', height);
  if (window.ResizeObserver) new ResizeObserver(height).observe(hero);
  height();
  /* the held hero is under the later sections: tabbing back into it goes back to the top */
  hero.addEventListener('focusin', function (e) {
    if (window.scrollY > 0 && e.target.matches(':focus-visible')) window.scrollTo(0, 0);
  });

  var pin = document.querySelector('.w-pin'), layer = document.querySelector('.w-creep i');
  var wide = matchMedia('(min-width:900px)');
  if (!pin || !layer || !window.fetch) return;
  var data = null, asked = false, cv = null, ctx = null, marks = [], W = 0, H = 0, at = 0, p = 0;

  function load() {
    if (asked || !wide.matches) return;
    asked = true;
    fetch('../data/hero-strokes.json').then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { data = d; build(); }, function () {});
  }

  /* lay out the strokes that fall in the strip, once per size */
  function build() {
    if (!data || !wide.matches) return;
    W = layer.offsetWidth; H = layer.offsetHeight;
    if (!W || !H) return;
    var tile = Math.min(900, Math.max(560, window.innerWidth * .625)), s = tile / data.w;
    var mx = (W - tile) / 2, my = -tile * 1.5252;               // the mask position in css/watch.css
    if (!cv) { cv = document.createElement('canvas'); layer.appendChild(cv); }
    cv.width = Math.ceil(W); cv.height = Math.ceil(H);
    ctx = cv.getContext('2d');
    marks = [];
    data.bright.forEach(function (rec) {
      var segs = [], x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (var c = 4; c < rec.length; c++) {
        var ch = rec[c], d = ch[0], x = ch[1], y = ch[2];
        for (var j = 3; j < ch.length; j += 3) {
          var nx = x + ch[j], ny = y + ch[j + 1], w = ch[j + 2], len = Math.sqrt(ch[j] * ch[j] + ch[j + 1] * ch[j + 1]) || 1;
          segs.push([x * s, y * s, nx * s, ny * s, Math.ceil(w * s * 2) / 2, d, d + len]);
          x0 = Math.min(x0, x - w, nx - w); x1 = Math.max(x1, x + w, nx + w);
          y0 = Math.min(y0, y - w, ny - w); y1 = Math.max(y1, y + w, ny + w);
          x = nx; y = ny; d += len;
        }
      }
      if (my + y1 * s < 0 || my + y0 * s > H) return;
      segs.sort(function (a, b) { return a[5] - b[5]; });
      for (var n = Math.ceil((-mx - x1 * s) / tile); mx + n * tile + x0 * s < W; n++) {
        var dx = mx + n * tile;
        marks.push({ segs: segs, x: dx, y: my, len: rec[2], bloom: rec[3], order: Math.abs(dx + rec[0] * s - W / 2), i: 0, at: 0 });
      }
    });
    /* from the middle outwards, each pen taking 40% of the way */
    marks.sort(function (a, b) { return a.order - b.order; }).forEach(function (m, i) { m.from = i / Math.max(1, marks.length - 1) * .6; });
    layer.classList.add('inked');
    reset();
    draw();
  }

  function reset() {
    ctx.clearRect(0, 0, W, H);
    ctx.lineCap = ctx.lineJoin = 'round';
    ctx.strokeStyle = ctx.fillStyle = '#F4EADB';
    ctx.globalAlpha = 1;
    marks.forEach(function (m) { m.i = 0; m.at = 0; });
    at = 0;
  }

  /* stroke only what is new since the last frame; scrolling back up starts the strip again */
  function draw() {
    if (!ctx) return;
    var e = Math.max(0, Math.min(1, (p - .26) * 2.6));       // the same as --draw in the CSS
    if (e < at) reset();
    if (e === at) return;
    at = e;
    if (e === 1) { ctx.fillRect(0, 0, W, H); return; }       // the mask gives the exact finished drawing
    var paths = {};
    function add(w, ax, ay, bx, by) { (paths[w] || (paths[w] = [])).push(ax, ay, bx, by); }
    marks.forEach(function (m) {
      var q = Math.min(1, (e - m.from) / .4), segs = m.segs, g, j;
      if (q <= 0 || m.at >= 1e9) return;
      if (m.bloom) {
        for (j = 0; j < segs.length; j++) {
          g = segs[j];
          add(Math.ceil(g[4] * (.15 + .85 * q) * 2) / 2, m.x + g[0], m.y + g[1], m.x + g[2], m.y + g[3]);
        }
        if (q === 1) m.at = 1e9;
        return;
      }
      var to = q === 1 ? 1e9 : q * m.len, from = m.at;
      for (j = m.i; j < segs.length && segs[j][5] < to; j++) {
        g = segs[j];
        if (g[6] <= from) continue;
        var a = Math.max(0, (from - g[5]) / (g[6] - g[5])), b = Math.min(1, (to - g[5]) / (g[6] - g[5]));
        add(g[4], m.x + g[0] + (g[2] - g[0]) * a, m.y + g[1] + (g[3] - g[1]) * a,
                  m.x + g[0] + (g[2] - g[0]) * b, m.y + g[1] + (g[3] - g[1]) * b);
      }
      while (m.i < segs.length && segs[m.i][6] <= to) m.i++;
      m.at = to;
    });
    for (var w in paths) {
      var v = paths[w];
      ctx.lineWidth = +w;
      ctx.beginPath();
      for (var t = 0; t < v.length; t += 4) { ctx.moveTo(v[t], v[t + 1]); ctx.lineTo(v[t + 2], v[t + 3]); }
      ctx.stroke();
    }
  }

  pin.addEventListener('sp', function (e) { p = e.detail; if (p > 0) load(); draw(); });
  window.addEventListener('resize', function () {
    if (cv && (layer.offsetWidth !== W || layer.offsetHeight !== H)) build();
    else if (!cv) load();
  });
})();
