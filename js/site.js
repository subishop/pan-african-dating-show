/* The Pan African Dating Show. One small script, no libraries.
   Everything here is an enhancement: the site works with JS off. */
(function () {
  var d = document, w = window;
  var rm = w.matchMedia && w.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function $(s, r) { return (r || d).querySelector(s); }
  function $$(s, r) { return [].slice.call((r || d).querySelectorAll(s)); }

  /* Run fn once for each element the first time it comes near the screen. */
  function watch(sel, fn, threshold, margin) {
    var els = $$(sel);
    if (!els.length) return;
    if (!("IntersectionObserver" in w)) { els.forEach(fn); return; }
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.isIntersecting) { io.unobserve(e.target); fn(e.target); }
      });
    }, { threshold: threshold || 0, rootMargin: margin || "0px" });
    els.forEach(function (el) { io.observe(el); });
  }

  /* Header: one class says whether the page is scrolled. Two thresholds so it cannot flicker. */
  var root = d.documentElement, head = $(".site-header");
  function scrolled() {
    if (!head) return;
    var on = head.classList.contains("scrolled"), y = w.scrollY;
    if (on ? y < 4 : y > 8) head.classList.toggle("scrolled", !on);
  }
  scrolled();
  w.addEventListener("scroll", scrolled, { passive: true });

  /* Scroll progress, for transitions that follow the scroll. Any element with data-scroll="a b" gets --sp from
     0 to 1: 0 when its top edge is a screens down the window, 1 when it is at b (b may be negative). The same
     number goes to every element matching data-scroll-also, and an "sp" event fires for scripts that draw.
     data-scroll-wide: only followed at 900px and up (elsewhere it stays at 1, finished, and costs nothing).
     Only when motion is welcome and the device can take it (the same weak device test as js/hero.js): then
     <html> gets .sp and the CSS may move things. Without it, pages are laid out as if this did not exist. */
  var weak = (navigator.deviceMemory || 8) <= 2 || (navigator.hardwareConcurrency || 8) <= 2;
  var tracked = $$("[data-scroll]");
  if (tracked.length && !rm && !weak && w.CSS && CSS.supports("overflow", "clip")) {
    d.documentElement.classList.add("sp");
    tracked = tracked.map(function (el) {
      var r = el.getAttribute("data-scroll").split(" "), also = el.getAttribute("data-scroll-also");
      return { el: el, a: +r[0], b: +r[1], wide: el.hasAttribute("data-scroll-wide"), to: [el].concat(also ? $$(also) : []), p: null };
    });
    var queued = false;
    var measure = function () {
      queued = false;
      var vh = w.innerHeight;
      /* read every position first, then write */
      var next = tracked.map(function (t) {
        if (t.wide && w.innerWidth < 900) return 1;
        return Math.round(Math.max(0, Math.min(1, (t.a * vh - t.el.getBoundingClientRect().top) / ((t.a - t.b) * vh))) * 1000) / 1000;
      });
      tracked.forEach(function (t, i) {
        if (next[i] === t.p) return;
        t.p = next[i];
        t.to.forEach(function (el) { el.style.setProperty("--sp", t.p); });
        t.el.dispatchEvent(new CustomEvent("sp", { detail: t.p }));
      });
    };
    var queue = function () { if (!queued) { queued = true; requestAnimationFrame(measure); } };
    w.addEventListener("scroll", queue, { passive: true });
    w.addEventListener("resize", queue);
    w.addEventListener("load", queue);
    queue();
  }

  /* iOS only shows :active (the colour on a tapped path) when something listens for touches. */
  d.addEventListener("touchstart", function () {}, { passive: true });

  /* Full screen menu (below 900px): focus stays inside, Escape closes, the page behind is locked. */
  var menuEl = $("#menu"), openers = $$(".h-menu"), shut = $(".menu-close"), opener = null, behind = [];
  function menu(open) {
    if (!menuEl || open === menuEl.classList.contains("open")) return;
    if (open) menuEl.classList.add("used");
    openers.forEach(function (b) { b.setAttribute("aria-expanded", open); });
    menuEl.classList.toggle("open", open);
    root.classList.toggle("menu-open", open);
    behind.forEach(function (el) { el.inert = open; });
    if (open) shut.focus({ preventScroll: true });
    else if (opener) opener.focus({ preventScroll: true });
  }
  if (menuEl && shut) {
    behind = $$("main,.site-footer,.skip,.h-bar,.tbar");
    openers.forEach(function (b) { b.addEventListener("click", function () { opener = b; menu(true); }); });
    shut.addEventListener("click", function () { menu(false); });
    menuEl.addEventListener("click", function (e) { if (e.target.closest("a")) menu(false); });
    d.addEventListener("keydown", function (e) {
      if (!menuEl.classList.contains("open")) return;
      if (e.key === "Escape") return menu(false);
      if (e.key !== "Tab") return;
      var f = $$("a,button", menuEl), a = d.activeElement;
      if (e.shiftKey && (a === f[0] || !menuEl.contains(a))) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && (a === f[f.length - 1] || !menuEl.contains(a))) { e.preventDefault(); f[0].focus(); }
    });
    w.matchMedia("(min-width:900px)").addEventListener("change", function (e) { if (e.matches) menu(false); });
    w.addEventListener("pageshow", function (e) { if (e.persisted) menu(false); });
  }

  /* 1. Colour takeover: a circle grows from the section's eyebrow dot. */
  function takeover(s) {
    var e = $(".eyebrow", s);
    if (e) {
      var r = s.getBoundingClientRect(), b = e.getBoundingClientRect();
      s.style.setProperty("--tx", b.left - r.left + 7 + "px");
      s.style.setProperty("--ty", b.top - r.top + 7 + "px");
    }
    s.classList.add("is-in");
  }
  if (rm) $$("[data-takeover]").forEach(function (s) { s.classList.add("is-in"); });
  else watch("[data-takeover]", takeover, 0.15);

  /* Load heavy background art only when it is close to the screen. */
  watch("[data-near]", function (el) { el.classList.add("near"); }, 0, "500px 0px");

  /* One pattern across a join: a patterned section that sits against another one opts in with data-pattern-flow and
     shows its window onto the same drawing, so a marking that crosses the edge carries straight on in the next
     section's colour. Each gets the drawing's origin relative to itself: --flow-x, --flow-y, --flow-size. The CSS
     that uses them hangs off html.flow, so without this script the page is laid out as before.
     The origin is the hero's own pattern where there is a hero, else the middle of the page.
     data-pattern-flow="<selector>" instead: this one (the footer) carries on the field of the .w-pat section just above,
     which is drawn upside down, so it only needs --flow-y; the section gets .flows-down to drop its foot fade. */
  if ($("[data-pattern-flow]")) (function () {
    var ROWS = 2084 / 1508;                                   /* height of one repeat of the drawing, per width */
    var parts = $$("[data-pattern-flow]"), pat = $("main .lay .pat"), probe = d.createElement("i"), queued = false;
    probe.style.cssText = "position:absolute;visibility:hidden;height:0;left:var(--mx);top:var(--my);width:var(--pat-w)";
    /* layout position on the page: unlike getBoundingClientRect it ignores entrance and parallax transforms */
    function at(el) {
      var x = 0, y = 0;
      while (el) {
        x += el.offsetLeft; y += el.offsetTop; el = el.offsetParent;
        if (el) { x += el.clientLeft; y += el.clientTop; }
      }
      return { x: x, y: y };
    }
    function mod(n, m) { return ((n % m) + m) % m; }
    function place() {
      queued = false;
      var tw, x, y = 0, o;
      if (pat) {
        pat.appendChild(probe);
        o = at(probe); tw = Math.round(probe.offsetWidth); x = o.x; y = o.y;
        pat.removeChild(probe);
      } else {
        tw = Math.round(Math.max(560, Math.min(root.clientWidth * 0.625, 900)));
        x = (root.clientWidth - tw) / 2;
      }
      if (!tw) return;
      /* whole pixels, or a rounded tile drifts further out with every repeat down the page */
      var th = Math.round(tw * ROWS);
      var next = parts.map(function (el) { var p = at(el); return { x: p.x + el.clientLeft, y: p.y + el.clientTop }; });
      parts.forEach(function (el, i) {
        var from = el.getAttribute("data-pattern-flow");
        if (from) {
          var src = $(from);
          src = src && src.closest(".w-pat");
          if (!src) return;
          /* the same unrounded size as the CSS tile (--pw), so both halves rasterise alike */
          var pw = Math.max(560, Math.min(w.innerWidth * 0.625, 900)), h = pw * ROWS;
          var quiet = $(".w-quiet", src);                        /* Watch holds it short of the foot and slides it down */
          var travel = quiet ? src.clientHeight - quiet.offsetHeight : 0;
          var mirror = at(src).y + travel + h + pw * 0.4125;    /* page row = mirror - drawing row */
          el.style.setProperty("--flow-y", mod(next[i].y + el.clientHeight - mirror, h).toFixed(2) + "px");
          src.classList.add("flows-down");
          return;
        }
        el.style.setProperty("--flow-x", Math.round(mod(x - next[i].x, tw)) + "px");
        el.style.setProperty("--flow-y", Math.round(mod(y - next[i].y, th)) + "px");
        el.style.setProperty("--flow-size", tw + "px " + th + "px");
      });
      root.classList.add("flow");
    }
    function queue() { if (!queued) { queued = true; requestAnimationFrame(place); } }
    place();
    w.addEventListener("resize", queue);
    w.addEventListener("load", queue);
    if (d.fonts && d.fonts.ready) d.fonts.ready.then(queue);
    if ("ResizeObserver" in w) {
      var ro = new ResizeObserver(queue);
      parts.concat($("main")).forEach(function (el) { ro.observe(el); });
    }
  })();

  /* 3. Count up (the text is already correct without JS). */
  if (!rm) watch("[data-count]", function (el) {
    var to = parseFloat(el.getAttribute("data-count")), dec = +el.getAttribute("data-dec") || 0,
      suf = el.getAttribute("data-suffix") || "", t0 = performance.now();
    (function tick(t) {
      var p = Math.min((t - t0) / 1200, 1);
      el.textContent = (to * (1 - Math.pow(1 - p, 3))).toFixed(dec) + suf;
      if (p < 1) requestAnimationFrame(tick);
    })(t0);
  }, 0.6);

  /* Entrances that play once. The hidden start state is only added here, so without JS or with
     reduced motion nothing is ever hidden. */
  if (!rm && "IntersectionObserver" in w) {
    $$("[data-reveal],.w-grid>.clip").forEach(function (el) { el.classList.add("rv-wait"); });
    var show = function (el) {
      if (!el.classList.contains("rv-wait")) return;
      el.classList.remove("rv-wait");
      el.classList.add("rv-in");
    };
    /* A grid row arrives together (offsetTop ignores the starting offsets), so there is never a hole in a row. */
    watch(".rv-wait", function (el) {
      if (!el.matches(".w-grid>.clip")) return show(el);
      var top = el.offsetTop;
      $$(".clip", el.parentNode).forEach(function (c) { if (c.offsetTop === top) show(c); });
    }, 0, "0px 0px -10% 0px");
  }

  /* A thumbnail still downloading is held back, then fades in whole: never a half painted card. */
  $$(".clip-play img:not([fetchpriority])").forEach(function (img) {
    if (img.complete) return;
    function done() { img.classList.remove("loading"); }
    img.classList.add("loading");
    img.addEventListener("load", done, { once: true });
    img.addEventListener("error", done, { once: true });
  });

  /* Row arrows. */
  $$(".row-btn").forEach(function (b) {
    b.hidden = false;
    b.addEventListener("click", function () {
      var r = d.getElementById(b.getAttribute("data-target"));
      if (r) r.scrollBy({ left: (b.getAttribute("data-dir") === "next" ? 1 : -1) * r.clientWidth * 0.8, behavior: rm ? "auto" : "smooth" });
    });
  });

  d.addEventListener("click", function (e) {
    var t = e.target.closest ? e.target : e.target.parentNode, a;

    /* 5. Video cards play in place. */
    if ((a = t.closest(".clip-play")) && a.getAttribute("data-id")) {
      e.preventDefault();
      var f = d.createElement("iframe");
      f.src = "https://www.youtube-nocookie.com/embed/" + a.getAttribute("data-id") + "?autoplay=1&playsinline=1";
      f.title = a.getAttribute("aria-label") || "Video";
      f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      f.allowFullscreen = true;
      a.parentNode.replaceChild(f, a);
      return;
    }
  });

  /* 6. Forms: one function for every form that has data-form. */
  function say(f, text) {
    var m = $(".form-msg", f);
    if (!m) { m = d.createElement("p"); m.className = "form-msg"; m.setAttribute("role", "status"); f.appendChild(m); }
    m.textContent = text;
  }
  d.addEventListener("submit", function (e) {
    var f = e.target;
    if (!f.matches || !f.matches("form[data-form]")) return;
    e.preventDefault();
    if (f.elements.website && f.elements.website.value) return; /* honeypot */
    var url = w.PDS_FORM_ENDPOINT, next = f.getAttribute("data-success-url");
    function ok() {
      if (url) f.reset();
      if (next) w.location.href = next;
      else say(f, url ? (f.getAttribute("data-ok") || "Thanks. You are on the list.") : "Thanks. This preview is not connected yet, so nothing was sent.");
    }
    if (!url) return ok();
    var body = { form: f.getAttribute("data-form") };
    new FormData(f).forEach(function (v, k) { body[k] = v; });
    fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { if (!r.ok) throw 0; ok(); })
      .catch(function () { say(f, "Sorry, something went wrong. Please try again."); });
  });
})();
