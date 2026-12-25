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

  /* Header, phone menu and the page change. Every internal header, footer or door link
     zooms into one shape of the pattern; the new page opens out of the same colour (css: html.tin). */
  var head = $(".site-header"), mb = $(".menu-btn"), nav = $("#nav"), mx = $(".menu-x"), root = d.documentElement,
    base = (d.currentScript || {}).src, zl, zc, ready = 0, busy = 0, mox = 0, behind = [];
  base = base ? base.replace(/js\/[^\/]*$/, "") : "";
  function scrolled() { if (head) head.classList.toggle("scrolled", w.scrollY > 40); }
  scrolled();
  w.addEventListener("scroll", scrolled, { passive: true });

  /* A point deep inside a solid shape of each colour (tools/find-zoom-points.py), as fractions of the tile. */
  var Z = { red: [0.3033, 0.2991], black: [0.254, 0.1365], pink: [0.1267, 0.1983], purple: [0.3573, 0.4178], yellow: [0.842, 0.7959], cream: [0.778, 0.5398] };
  var D = { watch: ["red", "Watch"], events: ["yellow", "Events"], cast: ["purple", "Get Cast"], about: ["pink", "About"], spark: ["black", "Sip and Spark"], home: ["cream", "Home"], privacy: ["cream", "Privacy"], staff: ["cream", "Staff"] };
  var K = { watch: "watch", "events/sip-and-spark": "spark", events: "events", "get-cast": "cast", about: "about", privacy: "privacy", staff: "staff" };
  function tile() { var W = w.innerWidth > 700 ? 700 : 375; return [W, W * 2073 / 1500]; }
  function prep() {
    if (ready) return;
    ready = 1;
    var i = new Image();
    i.onload = function () { ready = 2; };
    i.src = base + "img/pds-pattern-multi-cream-" + (w.innerWidth > 700 ? "1500" : "750") + ".webp";
  }
  function layers() {
    if (zc) return;
    zl = d.createElement("div"); zl.className = "zl";
    zc = d.createElement("div"); zc.className = "zc"; zc.innerHTML = "<b></b>";
    zl.setAttribute("aria-hidden", "true"); zc.setAttribute("aria-hidden", "true");
  }
  function lay(ox, oy) {
    zl.style.setProperty("--tw", tile()[0] + "px");
    zl.style.setProperty("--ox", ox + "px");
    zl.style.setProperty("--oy", oy + "px");
  }
  ["pointerdown", "mouseover", "focusin"].forEach(function (n) { if (head) head.addEventListener(n, prep, { once: true, passive: true }); });
  w.addEventListener("load", function () { setTimeout(function () { (w.requestIdleCallback || setTimeout)(prep); }, 1500); });

  /* Phone menu: the pattern colours in from grey, focus stays inside, Escape closes, the page behind is locked. */
  function menu(open) {
    if (!mb || !nav) return;
    if (open === nav.classList.contains("open")) return;
    mb.setAttribute("aria-expanded", open);
    nav.classList.toggle("open", open);
    root.classList.toggle("menu-open", open);
    behind.forEach(function (el) { el.inert = open; });
    if (open) {
      layers(); prep();
      zl.className = "zl in-menu";
      zl.style.cssText = "";
      mox = (w.innerWidth - tile()[0]) / 2;
      lay(mox, 0);
      nav.insertBefore(zl, nav.firstChild);
      if (!rm) zl.animate({ filter: ["grayscale(1)", "grayscale(0)"] }, { duration: 400, easing: "ease-out" });
      mx.focus({ preventScroll: true });
    } else if (nav.contains(d.activeElement) || d.activeElement === d.body) mb.focus({ preventScroll: true });
  }
  if (mb && nav && mx) {
    behind = $$("main,.site-footer,.skip,.preview-bar,.brand,.nav-cta,.menu-btn");
    mb.addEventListener("click", function () { menu(true); });
    mx.addEventListener("click", function () { menu(false); });
    d.addEventListener("keydown", function (e) {
      if (!nav.classList.contains("open")) return;
      if (e.key === "Escape") return menu(false);
      if (e.key !== "Tab") return;
      var f = $$("a,button", nav).filter(function (n) { return n.offsetParent; }), a = d.activeElement;
      if (e.shiftKey && (a === f[0] || !nav.contains(a))) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && (a === f[f.length - 1] || !nav.contains(a))) { e.preventDefault(); f[0].focus(); }
    });
    w.matchMedia("(min-width:56rem)").addEventListener("change", function (e) { if (e.matches) menu(false); });
  }

  /* The zoom: the pattern scales up around a point inside a shape of the page's colour, then the solid colour
     and the page name fade in, then the browser goes to the page. */
  function dive(href, key) {
    var c = D[key], z = Z[c[0]], vw = w.innerWidth, vh = w.innerHeight, t = tile(), m = nav && nav.classList.contains("open"), ox, oy, px, py, out, gone = 0;
    function go() { if (!gone) { gone = 1; w.location.href = href; } }
    layers(); busy = 1;
    zc.className = "zc tin-" + c[0];
    zc.firstChild.textContent = c[1];
    d.body.appendChild(zc);
    if (m) { ox = mox; oy = 0; out = $$("ul,.menu-foot,.menu-x", nav); }
    else {
      ox = vw / 2 - z[0] * t[0]; oy = vh / 2 - z[1] * t[1];
      zl.className = "zl";
      zl.style.visibility = ready < 2 ? "hidden" : "";
      lay(ox, oy);
      d.body.appendChild(zl);
      zl.animate({ opacity: [0, 1] }, { duration: 120, fill: "both" });
    }
    /* the copy of the point that sits nearest the middle of the screen */
    px = ox + z[0] * t[0]; py = oy + z[1] * t[1];
    px += Math.round((vw / 2 - px) / t[0]) * t[0]; py += Math.round((vh / 2 - py) / t[1]) * t[1];
    zl.style.transformOrigin = px + "px " + py + "px";
    zl.style.willChange = "transform";
    if (out) out.forEach(function (n) { n.animate({ opacity: [1, 0] }, { duration: 140, fill: "both" }); });
    zl.animate({ transform: ["scale(1)", "scale(15)"] }, { duration: 560, easing: "cubic-bezier(.55,.05,.9,.5)", fill: "both" });
    zc.animate({ opacity: [0, 1] }, { duration: 200, delay: 340, fill: "both" });
    zc.firstChild.animate({ opacity: [0, 1], transform: ["scale(.9)", "scale(1)"] }, { duration: 220, delay: 380, easing: "ease-out", fill: "both" }).onfinish = go;
    try { sessionStorage.pdsT = c[0] + "|" + c[1] + "|" + Date.now(); } catch (_) { }
    setTimeout(go, 2500);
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

    /* 2. Page change: header, footer and door links dive into the pattern. */
    if ((a = t.closest("a")) && !busy && !rm && e.button === 0 && !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) && !a.target && !a.hasAttribute("download") && (a.matches(".door") || a.closest(".site-header,.site-footer"))) {
      var u = new URL(a.href, w.location.href), k = u.pathname.match(/\/(watch|events\/sip-and-spark|events|get-cast|about|privacy|staff)(\/|$)/);
      if (u.origin === w.location.origin && u.pathname !== w.location.pathname) {
        e.preventDefault();
        return dive(a.href, k ? K[k[1]] : "home");
      }
    }
    if (a && nav && nav.contains(a) && !a.target) menu(false);
  });
  w.addEventListener("pageshow", function (e) {
    if (!e.persisted) return;
    busy = 0;
    try { sessionStorage.removeItem("pdsT"); } catch (_) { }
    if (zc) { zc.remove(); if (zl && zl.parentNode === d.body) zl.remove(); }
    menu(false);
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
