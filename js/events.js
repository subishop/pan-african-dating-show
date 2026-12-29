/* Events pages: the night story, the matching numbers, the ticket bar and the thanks burst.
   Every part is an enhancement. With JS off the pages still read in full. */
(function () {
  var d = document, w = window;
  var rm = w.matchMedia && w.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function $(s, r) { return (r || d).querySelector(s); }
  function $$(s, r) { return [].slice.call((r || d).querySelectorAll(s)); }
  function once(el, fn, threshold) {
    if (!("IntersectionObserver" in w)) { fn(el); return; }
    var io = new IntersectionObserver(function (es) {
      if (es[0].isIntersecting) { io.disconnect(); fn(el); }
    }, { threshold: threshold || 0.4 });
    io.observe(el);
  }
  function two(n) { return (n < 10 ? "0" : "") + n; }

  /* Countdown to the day of the night (Kampala time). Without JS the plain date stays. */
  var clock = $("[data-until]");
  if (clock) {
    var until = Date.parse(clock.getAttribute("data-until")), plain = clock.innerHTML, nums = null;
    var tick = function () {
      var left = until - Date.now();
      if (left <= 0) { if (nums) { clock.innerHTML = plain; nums = null; } return; }
      if (!nums) {
        clock.innerHTML = '<p class="sr">Saturday 13 February 2027</p><ul aria-hidden="true"><li><b></b><span>Days</span></li><li><b></b><span>Hours</span></li><li><b></b><span>Minutes</span></li></ul>';
        nums = $$("b", clock);
      }
      var m = Math.floor(left / 60000);
      nums[0].textContent = Math.floor(m / 1440);
      nums[1].textContent = two(Math.floor(m / 60) % 24);
      nums[2].textContent = two(m % 60);
    };
    tick();
    setInterval(tick, 5000);
  }

  /* 1. Matching numbers: roll once when seen, roll again on every tap. */
  var pair = $("[data-pair]");
  if (pair) {
    var A = $("[data-a]", pair), B = $("[data-b]", pair), busy = false, cur = "07";
    var passes = $$(".pass", pair);
    var roll = function (final) {
      if (busy) return;
      busy = true;
      cur = final || two(1 + Math.floor(Math.random() * 99));
      pair.classList.remove("match");
      if (rm) { A.textContent = B.textContent = cur; land(); return; }
      var n = 0, t = setInterval(function () {
        n++;
        if (n < 8) A.textContent = two(1 + Math.floor(Math.random() * 99)); else A.textContent = cur;
        if (n < 13) B.textContent = two(1 + Math.floor(Math.random() * 99)); else { B.textContent = cur; clearInterval(t); land(); }
      }, 70);
    };
    var land = function () {
      busy = false;
      pair.setAttribute("aria-label", "Two matching passes, both number " + cur + ". Press to draw a new number.");
      if (rm) return;
      pair.classList.add("match");
      passes.forEach(function (p) { p.classList.remove("pop"); void p.offsetWidth; p.classList.add("pop"); });
    };
    pair.setAttribute("role", "button");
    pair.setAttribute("tabindex", "0");
    pair.setAttribute("aria-label", "Two matching passes, both number 07. Press to draw a new number.");
    pair.addEventListener("click", function () { roll(); });
    pair.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); roll(); }
    });
    if (!rm) once(pair, function () { roll("07"); }, 0.5);
  }

  /* 2. The night story: tap right to go on, left to go back. No auto advance. */
  var st = $("[data-story]");
  if (st) {
    var list = $(".slides", st), slides = $$(".slide", list), n = slides.length, i = 0, inView = false;
    st.classList.add("live");
    list.setAttribute("tabindex", "0");
    list.setAttribute("role", "group");
    list.setAttribute("aria-roledescription", "story");
    list.setAttribute("aria-label", "What happens on the night, " + n + " steps. Use the left and right arrow keys.");

    var bars = d.createElement("ol");
    bars.className = "story-bars";
    bars.setAttribute("aria-hidden", "true");
    slides.forEach(function () { bars.appendChild(d.createElement("li")); });
    var prevZone = d.createElement("button"), nextZone = d.createElement("button");
    prevZone.className = "tap tap-prev"; nextZone.className = "tap tap-next";
    prevZone.type = nextZone.type = "button";
    prevZone.tabIndex = nextZone.tabIndex = -1;
    prevZone.setAttribute("aria-hidden", "true"); nextZone.setAttribute("aria-hidden", "true");
    list.appendChild(bars); list.appendChild(prevZone); list.appendChild(nextZone);

    var ctrl = d.createElement("div");
    ctrl.className = "story-ctrl";
    ctrl.innerHTML = '<button class="btn btn-line btn-sm" type="button" data-back>Back</button>' +
      '<button class="btn btn-yellow btn-sm" type="button" data-next>Next</button>' +
      '<p class="count" aria-hidden="true"></p>';
    var hint = d.createElement("p");
    hint.className = "story-hint";
    hint.textContent = "Tap the right side to go on and the left side to go back.";
    var live = d.createElement("p");
    live.className = "sr";
    live.setAttribute("aria-live", "polite");
    st.appendChild(ctrl); st.appendChild(hint); st.appendChild(live);
    var back = $("[data-back]", ctrl), next = $("[data-next]", ctrl), count = $(".count", ctrl);

    var show = function (k, announce) {
      i = Math.max(0, Math.min(n - 1, k));
      slides.forEach(function (s, j) {
        s.setAttribute("role", "group");
        s.setAttribute("aria-roledescription", "slide");
        s.setAttribute("aria-label", j + 1 + " of " + n);
        s.classList.toggle("on", j === i);
        s.classList.toggle("before", j < i);
        s.setAttribute("aria-hidden", j === i ? "false" : "true");
      });
      $$("li", bars).forEach(function (b, j) {
        b.classList.toggle("done", j < i);
        b.classList.toggle("cur", j === i);
      });
      prevZone.disabled = back.disabled = i === 0;
      nextZone.disabled = next.disabled = i === n - 1;
      count.textContent = i + 1 + " / " + n;
      if (announce) live.textContent = "Step " + (i + 1) + " of " + n + ": " + $("h3", slides[i]).textContent;
    };
    var go = function (by) { show(i + by, true); };
    prevZone.addEventListener("click", function () { go(-1); });
    nextZone.addEventListener("click", function () { go(1); });
    back.addEventListener("click", function () { go(-1); });
    next.addEventListener("click", function () { go(1); });
    d.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      var t = e.target, tag = t && t.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA" || (t.closest && t.closest("summary"))) return;
      if (!inView && !st.contains(t)) return;
      e.preventDefault();
      go(e.key === "ArrowRight" ? 1 : -1);
    });
    if ("IntersectionObserver" in w) {
      new IntersectionObserver(function (es) { inView = es[0].isIntersecting; }, { threshold: 0.6 }).observe(st);
    }
    show(0, false);
  }

  /* 3. Slim ticket bar on phones: hidden while a ticket button or the form is in view. */
  var bar = $(".tbar");
  if (bar && "IntersectionObserver" in w) {
    var seen = {}, count2 = 0;
    var upd = function () { bar.classList.toggle("show", count2 === 0); };
    var targets = $$("[data-ticketbar-hide], .site-footer");
    targets.forEach(function (el, k) {
      new IntersectionObserver(function (es) {
        var on = es[0].isIntersecting;
        if (on && !seen[k]) { seen[k] = 1; count2++; } else if (!on && seen[k]) { seen[k] = 0; count2--; }
        upd();
      }).observe(el);
    });
  }

  /* 4. Thanks page: a short burst of hearts, once. */
  var burst = $("[data-burst]");
  if (burst && !rm && burst.animate) {
    var colours = ["#FFC21A", "#F4EADB", "#C2356B", "#5E3A66", "#141012", "#fff"];
    var NS = "http://www.w3.org/2000/svg";
    setTimeout(function () {
      for (var k = 0; k < 24; k++) {
        var s = d.createElementNS(NS, "svg");
        s.setAttribute("viewBox", "0 0 24 24");
        s.setAttribute("aria-hidden", "true");
        var p = d.createElementNS(NS, "path");
        p.setAttribute("d", "M12 21.5C5 17 2 13.5 2 9.5 2 6.5 4.2 4.5 6.8 4.5c2 0 3.8 1.2 5.2 3 1.4-1.8 3.2-3 5.2-3C19.8 4.5 22 6.5 22 9.5c0 4-3 7.5-10 12z");
        p.setAttribute("fill", colours[k % colours.length]);
        s.appendChild(p);
        burst.appendChild(s);
        var a = (k / 24) * Math.PI * 2 + Math.random() * 0.4, r = 120 + Math.random() * 220;
        var x = Math.cos(a) * r, y = Math.sin(a) * r * 0.8 - 40;
        s.animate([
          { transform: "translate(-50%,-50%) scale(.2) rotate(0deg)", opacity: 0 },
          { transform: "translate(calc(-50% + " + x * 0.7 + "px),calc(-50% + " + y * 0.7 + "px)) scale(1.2) rotate(" + (Math.random() * 60 - 30) + "deg)", opacity: 1, offset: 0.35 },
          { transform: "translate(calc(-50% + " + x + "px),calc(-50% + " + (y + 90) + "px)) scale(.8) rotate(" + (Math.random() * 120 - 60) + "deg)", opacity: 0 }
        ], { duration: 1700 + Math.random() * 700, easing: "cubic-bezier(.2,.7,.3,1)", fill: "both" });
      }
      setTimeout(function () { while (burst.firstChild) burst.removeChild(burst.firstChild); }, 2800);
    }, 500);
  }
})();
