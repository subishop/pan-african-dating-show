/* Sip & Spark home hero: load sequence + parallax. No libraries.
   The layout itself is pure CSS (see css/hero.css, FIGURE CONFIG at the top: image paths, sizes and glass tips).
   This file only animates, and measures the finished layout to know how far to slide the people in.
   Only transform, opacity and stroke-dashoffset are animated. */
(function () {
  'use strict';

  /* ===== timing and depth config ===== */
  var CFG = {
    contact: 1120,            // ms from start: the glasses touch (also when the spark fires)
    lockDur: 950,             // ms: the two pattern pieces have locked together by now
    slideStart: 350,          // ms: the people start sliding in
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

  /* wait for fonts and the two figures, but never longer than 1.2s */
  function ready() {
    var jobs = [];
    if (document.fonts && document.fonts.ready) jobs.push(document.fonts.ready);
    ['.fig.man .an', '.fig.woman .an'].forEach(function (sel) {
      var el = $(sel);
      var m = el && /url\(["']?([^"')]+)["']?\)/.exec(getComputedStyle(el).backgroundImage);
      if (m) jobs.push(new Promise(function (res) { var i = new Image(); i.onload = i.onerror = res; i.src = m[1]; if (i.decode) i.decode().then(res, res); }));
    });
    return Promise.race([Promise.all(jobs), new Promise(function (r) { setTimeout(r, 1200); })]);
  }

  function play() {
    anims.forEach(function (a) { a.cancel(); });
    anims = [];
    hero.classList.add('is-animating');
    root.classList.add('hero-prep');

    var T = CFG.contact, hr = hero.getBoundingClientRect();
    var man = $('.fig.man'), wom = $('.fig.woman');
    var mr = man.getBoundingClientRect(), wr = wom.getBoundingClientRect();
    var fill = { fill: 'both' };
    function opt(delay, dur, easing) { return { delay: delay, duration: dur, easing: easing || EASE_OUT, fill: 'both' }; }

    /* 1 the two pattern pieces start apart and slide together, locked before the people arrive */
    function lock(el, from) {
      A(el, [{ opacity: 0, transform: 'translate3d(0,' + from + 'px,0)' }, { opacity: 1, offset: .55 }, { opacity: 1, transform: 'none' }],
        opt(0, CFG.lockDur, 'cubic-bezier(.5,0,.2,1)'));
    }
    var k0 = Math.max(.6, Math.min(1.3, hr.height / 800));
    lock($('.lay-top .an'), -36 * k0);
    lock($('.lay-low .an'), 48 * k0);

    /* 2 tagline and name */
    var tag = $('#tag');
    A(tag, [{ opacity: 0, transform: 'translate3d(0,14px,0)' }, { opacity: 1, transform: 'none' }], opt(250, 700));
    $$('#tag i').forEach(function (i) {
      A(i, [{ opacity: 0, transform: 'scaleX(0)' }, { opacity: .5, transform: 'none' }], opt(450, 800));
    });
    $$('#name .w').forEach(function (w, k) {
      A(w, [{ opacity: 0, transform: 'translate3d(0,34px,0)' }, { opacity: 1, transform: 'none' }], opt(350 + k * 90, 750));
    });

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
      ], { delay: CFG.slideStart, duration: CFG.slideDur, fill: 'both' });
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

    /* animations now hold the hidden start frames; drop the pre-JS hiding rule */
    root.classList.remove('hero-prep');

    Promise.all(anims.map(function (a) { return a.finished.catch(function () {}); })).then(function () {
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
    ty = ((e.clientY - r.top) / r.height - .5) * 2;
    kick();
  }, { passive: true });
  hero.addEventListener('pointerleave', function () { if (fine.matches) { tx = 0; ty = 0; kick(); } });
  window.addEventListener('scroll', function () {
    if (fine.matches) return;
    var r = hero.getBoundingClientRect();
    var p = Math.max(0, Math.min(1, -r.top / Math.max(1, r.height)));
    tx = 0; ty = p;                         // layers drift as the hero leaves the screen
    kick();
  }, { passive: true });

  /* ===== review tool ===== */
  $$('#swatches .sw', document).forEach(function (b) {
    b.addEventListener('click', function () {
      hero.setAttribute('data-low', b.getAttribute('data-low'));
      $$('#swatches .sw', document).forEach(function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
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
