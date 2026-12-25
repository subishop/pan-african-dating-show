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

  /* Header: shrink a little once scrolled, and the phone menu. */
  var head = $(".site-header"), mb = $(".menu-btn"), nav = $("#nav");
  function scrolled() { if (head) head.classList.toggle("scrolled", w.scrollY > 24); }
  scrolled();
  w.addEventListener("scroll", scrolled, { passive: true });
  function menu(open) {
    mb.setAttribute("aria-expanded", open);
    nav.classList.toggle("open", open);
  }
  if (mb && nav) {
    mb.addEventListener("click", function () { menu(mb.getAttribute("aria-expanded") !== "true"); });
    d.addEventListener("keydown", function (e) { if (e.key === "Escape") menu(false); });
    nav.addEventListener("click", function (e) { if (e.target.closest("a")) menu(false); });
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

    /* 2. Doors: the colour fills the screen from the tap, then the link opens. */
    a = t.closest("a.door");
    if (a && !rm && e.button === 0 && !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) && !a.target) {
      e.preventDefault();
      var x = e.detail ? e.clientX : a.getBoundingClientRect().left + 40,
        y = e.detail ? e.clientY : a.getBoundingClientRect().top + 40,
        v = d.createElement("div"), p = " at " + x + "px " + y + "px)";
      v.className = "wipe";
      v.style.background = w.getComputedStyle(a).backgroundColor;
      v.style.clipPath = "circle(0px" + p;
      d.body.appendChild(v);
      void v.offsetWidth;
      v.style.clipPath = "circle(150vmax" + p;
      setTimeout(function () { w.location.href = a.href; }, 380);
    }
  });
  w.addEventListener("pageshow", function () { $$(".wipe").forEach(function (v) { v.remove(); }); });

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
