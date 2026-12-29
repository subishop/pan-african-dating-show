/* Sip & Spark home hero (and the Watch hero, which shares the drawing and parallax): load sequence + parallax. No libraries.
   The sequence opens with the pattern drawing itself: pen strokes (data/hero-strokes.json, built by
   tools/make-hero-strokes.py) are painted on a canvas that wears the same CSS mask as the finished layer.
   The layout itself is pure CSS (see css/hero.css, FIGURE CONFIG at the top: image paths, sizes and glass tips).
   This file only animates, and measures the finished layout to know how far to slide the people in.
   Apart from that canvas, only transform, opacity and stroke-dashoffset are animated. */
(function () {
  'use strict';

  /* ===== timing and depth config ===== */
  var CFG = {
    drawDur: 1400,            // ms: the whole pattern has drawn itself
    contact: 1500,            // ms from start: the glasses touch (also when the spark fires)
    quickContact: 1120,       // the same when the drawing is skipped (slow device, data missing)
    markMin: 450,             // ms: one marking, pen down to pen up (short ones)
    markMax: 600,             // the same for the longest ones
    settle: 150,              // ms: the last specks fill in before the finished layer takes over
    dataWait: 800,            // ms: longest wait for the stroke data
    slowFrame: 40,            // ms: a typical (middle) early frame slower than this = give up drawing
    judgeFrames: 11,           // how many early frames that is taken from: the first few are page start up, on any device
    maxStep: 50,              // ms: the most one frame moves the pen on, so a stall pauses it instead of skipping ahead
    slideDur: 1100,           // ms: whole slide + settle
    contactAt: 0.70,          // fraction of slideDur at which the glasses touch
    sparkDur: 360,
    depthPointer: 1,          // multiplier on each layer's data-depth (px) for pointer parallax
    depthScroll: 1.2,         // same, for touch scroll parallax
    ease: 0.09                // smoothing, higher = snappier
  };
  var EASE_OUT = 'cubic-bezier(.16,.84,.3,1)';
  var EASE_IN_CLINK = 'cubic-bezier(.25,.6,.5,.9)';   // decelerates, but still arrives with some speed

  var root = document.documentElement;
  var hero = document.getElementById('hero');
  if (!hero) return;
  var reduce = matchMedia('(prefers-reduced-motion: reduce)');
  var anims = [];

  function $(s, c) { return (c || hero).querySelector(s); }
  function $$(s, c) { return Array.prototype.slice.call((c || hero).querySelectorAll(s)); }
  function A(el, frames, opts) {
    if (!el) return null;
    var a = el.animate(frames, opts);
    anims.push(a);
    return a;
  }

  /* ===== the pattern draws itself ===== */
  var weak = (navigator.deviceMemory || 8) <= 2 || (navigator.hardwareConcurrency || 8) <= 2;
  var strokes = null, strokesP = null, ink = null;
  if (!reduce.matches && !weak && window.fetch) {
    var src = document.currentScript && document.currentScript.src;
    var late = new Promise(function (r) { setTimeout(r, CFG.dataWait); });
    strokesP = Promise.race([
      fetch(src ? new URL('../data/hero-strokes.json', src).href : 'data/hero-strokes.json')
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) { strokes = d; }, function () {}),
      late
    ]);
  }

  function rand(n) { var x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }  // same every load
  function easeOut(p) { return p * (1.45 - .45 * p); }          // gentle: the pen only slows a little at the end

  /* One canvas per piece. It only says WHERE the layer shows so far: colour, edge and position of every
     marking come from the CSS mask it shares with the finished layer, so the two are identical. */
  function makePiece(sel, list, isDark, seed) {
    var el = document.createElement('div');
    el.className = 'pat ink';
    var cv = document.createElement('canvas'), probe = document.createElement('i');
    probe.style.cssText = 'position:absolute;left:var(--mx);top:var(--my);width:var(--pat-w);height:1px';
    el.appendChild(cv); el.appendChild(probe);
    $(sel).appendChild(el);
    var box = el.getBoundingClientRect(), pr = probe.getBoundingClientRect();
    el.removeChild(probe);
    var mx = pr.left - box.left, my = pr.top - box.top, tile = pr.width;
    var W = box.width, H = box.height, s = tile / strokes.w;
    var k = Math.min(window.devicePixelRatio || 1, 1);   // coverage only: the mask keeps the edges sharp
    cv.width = Math.ceil(W * k); cv.height = Math.ceil(H * k);
    var ctx = cv.getContext('2d');
    if (!ctx || !tile) return null;
    ctx.setTransform(k, 0, 0, k, 0, 0);
    ctx.lineCap = ctx.lineJoin = 'round';

    var marks = [], ox = W / 2, oy = my + 2400 * s;
    list.forEach(function (rec, i) {
      var segs = [], x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (var c = 4; c < rec.length; c++) {
        var ch = rec[c], d = ch[0], x = ch[1], y = ch[2];
        for (var j = 3; j < ch.length; j += 3) {
          var nx = x + ch[j], ny = y + ch[j + 1], w = ch[j + 2], len = Math.sqrt(ch[j] * ch[j] + ch[j + 1] * ch[j + 1]) || 1;
          /* x1, y1, x2, y2, pen width (half pixel steps, so strokes can share a path), from, to */
          segs.push([x * s, y * s, nx * s, ny * s, Math.ceil(w * s * 2) / 2, d, d + len]);
          x0 = Math.min(x0, x - w, nx - w); x1 = Math.max(x1, x + w, nx + w);
          y0 = Math.min(y0, y - w, ny - w); y1 = Math.max(y1, y + w, ny + w);
          x = nx; y = ny; d += len;
        }
      }
      segs.sort(function (a, b) { return a[5] - b[5]; });
      if (my + y1 * s < 0 || my + y0 * s > H) return;
      /* the drawing repeats sideways: one copy for every repeat that shows */
      for (var n = Math.ceil((-mx - x1 * s) / tile); mx + n * tile + x0 * s < W; n++) {
        var dx = mx + n * tile;
        var px = dx + rec[0] * s - ox, py = my + rec[1] * s - oy;
        /* lower piece: outwards from the glasses. Upper piece: from the join, upwards and outwards */
        var dist = isDark ? Math.sqrt(px * px * .36 + py * py) : Math.sqrt(px * px + py * py * .5);
        marks.push({
          segs: segs, x: dx, y: my, len: rec[2], bloom: rec[3], dist: dist, i: 0, at: 0, done: false,
          dur: CFG.markMin + (CFG.markMax - CFG.markMin) * Math.min(1, rec[2] / 900), r: rand(seed + i * 7 + n * 131)
        });
      }
    });
    /* pens start one after another in order of distance, evenly spaced so the drawing does not bunch up,
       with a little unevenness so it feels hand made */
    marks.sort(function (a, b) { return a.dist - b.dist; }).forEach(function (m, i) {
      var room = CFG.drawDur - m.dur;
      m.delay = i / Math.max(1, marks.length - 1) * (room - 90) + m.r * 90;
    });
    var p = { el: el, cv: cv, ctx: ctx, marks: marks, W: W, H: H };
    paintColour(p);
    return p;
  }

  function paintColour(p) {
    var c = getComputedStyle(p.el).getPropertyValue('--c').trim() || '#F4EADB';
    p.ctx.globalCompositeOperation = 'source-in';       // recolour what is already drawn
    p.ctx.fillStyle = c;
    p.ctx.fillRect(0, 0, p.W, p.H);
    p.ctx.globalCompositeOperation = 'source-over';
    p.ctx.strokeStyle = p.ctx.fillStyle = c;
  }

  /* stroke only what has become due since the last frame */
  function drawPiece(p, e) {
    var paths = {}, ctx = p.ctx, ms = p.marks;
    function add(w, ax, ay, bx, by) { (paths[w] || (paths[w] = [])).push(ax, ay, bx, by); }
    for (var n = 0; n < ms.length; n++) {
      var m = ms[n];
      if (m.done || e <= m.delay) continue;
      var q = Math.min(1, (e - m.delay) / m.dur), segs = m.segs, g, j;
      m.done = q === 1;
      if (m.bloom) {                                   // solid shapes swell out from their spine
        for (j = 0; j < segs.length; j++) {
          g = segs[j];
          add(Math.ceil(g[4] * (.15 + .85 * easeOut(q)) * 2) / 2, m.x + g[0], m.y + g[1], m.x + g[2], m.y + g[3]);
        }
        continue;
      }
      var to = q === 1 ? 1e9 : easeOut(q) * m.len, from = m.at;
      for (j = m.i; j < segs.length && segs[j][5] < to; j++) {
        g = segs[j];
        if (g[6] <= from) continue;
        var a = Math.max(0, (from - g[5]) / (g[6] - g[5])), b = Math.min(1, (to - g[5]) / (g[6] - g[5]));
        add(g[4], m.x + g[0] + (g[2] - g[0]) * a, m.y + g[1] + (g[3] - g[1]) * a,
                  m.x + g[0] + (g[2] - g[0]) * b, m.y + g[1] + (g[3] - g[1]) * b);
      }
      while (m.i < segs.length && segs[m.i][6] <= to) m.i++;
      m.at = to;
    }
    for (var w in paths) {
      var v = paths[w];
      ctx.lineWidth = +w;
      ctx.beginPath();
      for (var t = 0; t < v.length; t += 4) { ctx.moveTo(v[t], v[t + 1]); ctx.lineTo(v[t + 2], v[t + 3]); }
      ctx.stroke();
    }
  }

  function endInk() {
    if (!ink) return;
    cancelAnimationFrame(ink.raf);
    ink.pieces.forEach(function (p) {
      if (!p) return;
      p.cv.width = p.cv.height = 0;
    });
    $$('.pat.ink').forEach(function (el) { el.parentNode.removeChild(el); });
    ink = null;
    hero.classList.remove('is-inking');                  // the finished layers take over in the same frame
  }

  function fadePattern() {
    $$('.lay .an').forEach(function (el) { A(el, [{ opacity: 0 }, { opacity: 1 }], { duration: 400, easing: 'ease-out', fill: 'backwards' }); });
  }

  /* returns false if it cannot draw */
  function startInk() {
    var pieces = [];
    ink = { pieces: pieces, raf: 0, w: hero.offsetWidth, h: hero.offsetHeight };
    hero.classList.add('is-inking');
    try {
      pieces.push(makePiece('.lay-top .an', strokes.dark, true, 1));
      pieces.push(makePiece('.lay-low .an', strokes.bright, false, 5000));
    } catch (err) { pieces.push(null); }
    if (pieces.indexOf(null) > -1) { endInk(); return false; }
    var e = 0, prev = 0, gaps = [];
    function step(t) {
      if (!ink) return;
      if (prev) {
        e += Math.min(CFG.maxStep, t - prev);
        if (gaps.length < CFG.judgeFrames) {
          gaps.push(t - prev);
          if (gaps.length === CFG.judgeFrames &&
              gaps.sort(function (a, b) { return a - b; })[CFG.judgeFrames >> 1] > CFG.slowFrame) { endInk(); fadePattern(); return; }
        }
      }
      prev = t;
      pieces.forEach(function (p) { drawPiece(p, e); });
      if (e >= CFG.drawDur) {
        var f = Math.min(1, (e - CFG.drawDur) / CFG.settle);
        pieces.forEach(function (p) {
          p.ctx.globalAlpha = f < 1 ? .2 : 1;
          p.ctx.fillRect(0, 0, p.W, p.H);
          p.ctx.globalAlpha = 1;
        });
        if (f === 1) { ink.raf = requestAnimationFrame(endInk); return; }
      }
      ink.raf = requestAnimationFrame(step);
    }
    ink.raf = requestAnimationFrame(step);
    return true;
  }

  /* a real change of size mid drawing: show the finished pattern */
  window.addEventListener('resize', function () {
    if (ink && (hero.offsetWidth !== ink.w || hero.offsetHeight !== ink.h)) endInk();
  });

  /* wait for fonts, the two figures, the pattern images and the stroke data, but never longer than 1.2s */
  function ready() {
    var jobs = strokesP ? [strokesP] : [];
    function img(url, cors) { jobs.push(new Promise(function (res) { var i = new Image(); if (cors) i.crossOrigin = 'anonymous'; i.onload = i.onerror = res; i.src = url; if (i.decode) i.decode().then(res, res); })); }
    $$('.pat').forEach(function (el) {
      var cs = getComputedStyle(el);
      var m = /url\(["']?([^"')]+)["']?\)/.exec(cs.maskImage || cs.webkitMaskImage);
      if (m) img(m[1], true);                             // masks are fetched this way: same request, not a second one
    });
    if (document.fonts && document.fonts.ready) jobs.push(document.fonts.ready);
    ['.fig.man .an', '.fig.woman .an'].forEach(function (sel) {
      var el = $(sel);
      var m = el && /url\(["']?([^"')]+)["']?\)/.exec(getComputedStyle(el).backgroundImage);
      if (m) img(m[1]);
    });
    return Promise.race([Promise.all(jobs), new Promise(function (r) { setTimeout(r, 1200); })]);
  }

  function play() {
    endInk();
    anims.forEach(function (a) { a.cancel(); });
    anims = [];
    hero.classList.add('is-animating');
    root.classList.add('hero-prep');

    var drawing = !!(strokes && !weak && startInk());
    var T = drawing ? CFG.contact : CFG.quickContact, hr = hero.getBoundingClientRect();
    var man = $('.fig.man'), wom = $('.fig.woman');
    var mr = man && man.getBoundingClientRect(), wr = wom && wom.getBoundingClientRect();
    var fill = { fill: 'both' };
    function opt(delay, dur, easing) { return { delay: delay, duration: dur, easing: easing || EASE_OUT, fill: 'both' }; }

    /* 1 the pattern: drawing itself (startInk above), or a plain fade where it cannot */
    if (!drawing) fadePattern();

    /* 2 tagline and name */
    var tag = $('#tag');
    A(tag, [{ opacity: 0, transform: 'translate3d(0,14px,0)' }, { opacity: 1, transform: 'none' }], opt(250, 700));
    $$('#tag i').forEach(function (i) {
      A(i, [{ opacity: 0, transform: 'scaleX(0)' }, { opacity: .5, transform: 'none' }], opt(450, 800));
    });
    $$('#name .w').forEach(function (w, k) {
      A(w, [{ opacity: 0, transform: 'translate3d(0,34px,0)' }, { opacity: 1, transform: 'none' }], opt(350 + k * 90, 750));
    });

    /* a hero without the couple (Watch): the line, the video and the button rise in instead */
    if (!$('.fig.man')) {
      var rise = [{ opacity: 0, transform: 'translate3d(0,18px,0)' }, { opacity: 1, transform: 'none' }];
      A($('.w-line'), rise, opt(520, 600));
      A($('.w-vid .an'), [{ opacity: 0, transform: 'translate3d(0,26px,0) scale(.94)' }, { opacity: 1, transform: 'none' }], opt(300, 900));
      A($('.cta-wrap'), rise, opt(850, 550));
      settle();
      return;
    }

    /* 3 the people slide in and clink. Contact is the instant translateX is 0 (keyframe offset CFG.contactAt). */
    var startM = -(mr.right - hr.left) - 24;       // man fully off the left edge
    var startW = (hr.right - wr.left) + 24;        // woman fully off the right edge
    var c = CFG.contactAt;
    function slide(el, start, dir) {
      A(el, [
        { transform: 'translate3d(' + start + 'px,0,0) rotate(0deg)', offset: 0, easing: EASE_IN_CLINK },
        { transform: 'translate3d(0,0,0) rotate(0deg)', offset: c, easing: 'cubic-bezier(.3,.0,.3,1)' },
        { transform: 'translate3d(' + (-4 * dir) + 'px,0,0) rotate(' + (-1.1 * dir) + 'deg)', offset: c + .13, easing: 'cubic-bezier(.3,0,.3,1)' },
        { transform: 'translate3d(0,0,0) rotate(0deg)', offset: 1 }
      ], { delay: T - CFG.slideDur * c, duration: CFG.slideDur, fill: 'both' });
    }
    slide($('.fig.man .an'), startM, 1);
    slide($('.fig.woman .an'), startW, -1);

    /* 4 the spark, at the instant of contact */
    var rays = $$('.spark .ray');
    rays.forEach(function (r) {
      var k = +r.style.getPropertyValue('--k') || 0;
      A(r, [{ opacity: 0, strokeDashoffset: 1 }, { opacity: 1, strokeDashoffset: 0, offset: .6 }, { opacity: 1, strokeDashoffset: 0 }],
        { delay: T + k * 14, duration: CFG.sparkDur, easing: 'cubic-bezier(.1,.8,.2,1)', fill: 'both' });
    });
    A($('.spark .burst'), [{ transform: 'scale(.55)' }, { transform: 'scale(1)' }], { delay: T, duration: CFG.sparkDur + 80, easing: 'cubic-bezier(.1,.8,.2,1)', fill: 'both' });
    A($('.spark .dot'), [{ opacity: 0, transform: 'scale(.2)' }, { opacity: 1, transform: 'scale(1)' }], { delay: T, duration: 240, easing: EASE_OUT, fill: 'both' });
    A($('.spark .glow'), [{ opacity: .95, transform: 'scale(.12)' }, { opacity: .55, transform: 'scale(.7)', offset: .35 }, { opacity: 0, transform: 'scale(1.25)' }],
      { delay: T, duration: 620, easing: 'ease-out', fill: 'forwards' });
    /* the colour layer flashes brighter for a moment */
    A($('.lay-low .pat'), [{ opacity: 'var(--low-op)' }, { opacity: 1, offset: .25 }, { opacity: 'var(--low-op)' }], { delay: T, duration: 700, easing: 'ease-out' });

    /* 5 button, free entry and the facts fade up last */
    var up = [{ opacity: 0, transform: 'translate3d(0,14px,0)' }, { opacity: 1, transform: 'none' }];
    A($('.cta-wrap'), up, opt(T + 250, 550));
    A($$('.fact')[0], up, opt(T + 380, 550));
    A($$('.fact')[1], up, opt(T + 440, 550));
    A($('.floor'), [{ opacity: 0 }, { opacity: 1 }], opt(T + 250, 700));
    settle();
  }

  function settle() {
    /* animations now hold the hidden start frames; drop the pre-JS hiding rule */
    root.classList.remove('hero-prep');

    var mine = anims;
    Promise.all(mine.map(function (a) { return a.finished.catch(function () {}); })).then(function () {
      if (mine !== anims) return;                        // replayed meanwhile: these are not ours to clear
      anims.forEach(function (a) { try { a.cancel(); } catch (e) {} });
      anims = [];
      hero.classList.remove('is-animating');
    });
  }

  /* ===== parallax: transforms only, eased toward a target ===== */
  var layers = $$('[data-depth]').map(function (el) {
    return { px: $('.px', el), d: parseFloat(el.getAttribute('data-depth')) || 0 };
  }).filter(function (l) { return l.px; });
  var tx = 0, ty = 0, cx = 0, cy = 0, raf = 0, idleT = 0, last = 0;
  var solo = !$('.fig.man');          // Watch: depth follows the scroll everywhere, the pointer only moves it sideways
  var fine = matchMedia('(hover:hover) and (pointer:fine)');

  function frame(t) {
    var dt = Math.min(48, t - (last || t)); last = t;
    var k = 1 - Math.pow(1 - CFG.ease, dt / 16.67);
    cx += (tx - cx) * k; cy += (ty - cy) * k;
    var mult = fine.matches ? CFG.depthPointer : CFG.depthScroll;
    for (var i = 0; i < layers.length; i++) {
      var l = layers[i];
      l.px.style.transform = 'translate3d(' + (-cx * l.d * mult).toFixed(2) + 'px,' + (-cy * l.d * mult * (fine.matches ? .6 : 1)).toFixed(2) + 'px,0)';
    }
    if (Math.abs(tx - cx) > .001 || Math.abs(ty - cy) > .001) raf = requestAnimationFrame(frame);
    else { raf = 0; last = 0; clearTimeout(idleT); idleT = setTimeout(function () { hero.classList.remove('is-moving'); }, 400); }
  }
  function kick() {
    if (reduce.matches) return;
    hero.classList.add('is-moving');
    if (!raf) raf = requestAnimationFrame(frame);
  }
  window.addEventListener('pointermove', function (e) {
    if (!fine.matches || e.pointerType === 'touch') return;
    var r = hero.getBoundingClientRect();
    if (r.bottom < 0 || r.top > innerHeight) return;
    tx = ((e.clientX - r.left) / r.width - .5) * 2;
    if (!solo) ty = ((e.clientY - r.top) / r.height - .5) * 2;
    kick();
  }, { passive: true });
  hero.addEventListener('pointerleave', function () { if (fine.matches) { tx = 0; if (!solo) ty = 0; kick(); } });
  window.addEventListener('scroll', function () {
    if (fine.matches && !solo) return;
    var r = hero.getBoundingClientRect();
    var p = Math.max(0, Math.min(1, -r.top / Math.max(1, r.height)));
    if (!fine.matches) tx = 0;
    ty = p;                                 // layers drift as the hero leaves the screen
    kick();
  }, { passive: true });

  /* ===== review tool ===== */
  $$('#swatches .sw', document).forEach(function (b) {
    b.addEventListener('click', function () {
      hero.setAttribute('data-low', b.getAttribute('data-low'));
      $$('#swatches .sw', document).forEach(function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
      if (ink) ink.pieces.forEach(paintColour);
    });
  });
  var rb = document.getElementById('replay');
  if (rb) rb.addEventListener('click', function () {
    if (reduce.matches) return;
    window.scrollTo(0, 0);
    play();
  });

  /* ===== go ===== */
  window.heroPlay = play;
  if (reduce.matches) { root.classList.remove('hero-prep'); return; }
  if (!hero.animate) { root.classList.remove('hero-prep'); return; }
  ready().then(play);
})();
