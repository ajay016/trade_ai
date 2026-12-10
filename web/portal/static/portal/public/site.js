/* =========================================================
   SignalDesk public website behaviour (homepage + packages).
   Theme, nav, reveals, hero signal flow, interactive demos,
   profit-sharing fee calculator.
   Package terms come from the published catalogue via
   data attributes.
   ========================================================= */
(function () {
  "use strict";

  var root = document.documentElement;
  // Content is visible without scripts; once this runs, reveal animations may hide-then-show it.
  root.classList.remove("no-js");

  var reduceMQ = window.matchMedia("(prefers-reduced-motion: reduce)");
  var reduced = function () { return reduceMQ.matches; };
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  var ICON = function (id) { return '<svg class="icon" aria-hidden="true"><use href="#' + id + '"/></svg>'; };
  function amount(value, sym) {
    var v = Math.round(value * 100) / 100;
    var whole = Math.abs(v % 1) < 0.005;
    return (sym || "$") + v.toLocaleString("en-US", { minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: 2 });
  }
  function amount2(value, sym) {
    return (sym || "$") + (Math.round(value * 100) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  /* ---------- Year ---------- */
  $$("[data-year]").forEach(function (el) { el.textContent = new Date().getFullYear(); });

  /* ---------- Theme ---------- */
  var toggle = $("[data-theme-toggle]");
  function currentTheme() { return root.getAttribute("data-theme") === "dark" ? "dark" : "light"; }
  function applyTheme(t) {
    root.setAttribute("data-theme", t);
    try { localStorage.setItem("sd-theme", t); } catch (e) {}
    if (toggle) toggle.setAttribute("aria-label", t === "dark" ? "Switch to light mode" : "Switch to dark mode");
    window.dispatchEvent(new Event("sd:theme"));
  }
  if (toggle) {
    applyTheme(currentTheme());
    toggle.addEventListener("click", function () {
      var next = currentTheme() === "dark" ? "light" : "dark";
      if (!document.startViewTransition || reduced()) {
        if (!reduced()) {
          document.body.classList.add("theme-anim");
          setTimeout(function () { document.body.classList.remove("theme-anim"); }, 550);
        }
        applyTheme(next);
        return;
      }
      var r = toggle.getBoundingClientRect();
      var x = r.left + r.width / 2, y = r.top + r.height / 2;
      var end = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
      var vt = document.startViewTransition(function () { applyTheme(next); });
      vt.ready.then(function () {
        root.animate(
          { clipPath: ["circle(0px at " + x + "px " + y + "px)", "circle(" + end + "px at " + x + "px " + y + "px)"] },
          { duration: 700, easing: "cubic-bezier(.16,1,.3,1)", pseudoElement: "::view-transition-new(root)" }
        );
      }).catch(function () {});
    });
  }

  /* ---------- Header + mobile menu ---------- */
  var header = $("[data-header]");
  var onScroll = function () { if (header) header.classList.toggle("is-scrolled", scrollY > 8); };
  addEventListener("scroll", onScroll, { passive: true }); onScroll();

  var menuBtn = $("[data-menu-btn]"), menu = $("[data-menu]");
  function setMenu(open) {
    if (!menuBtn || !menu) return;
    menuBtn.setAttribute("aria-expanded", String(open));
    menuBtn.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    menu.classList.toggle("is-open", open);
    if (header) header.classList.toggle("is-scrolled", open || scrollY > 8);
  }
  if (menuBtn && menu) {
    menuBtn.addEventListener("click", function () { setMenu(menuBtn.getAttribute("aria-expanded") !== "true"); });
    $$("a", menu).forEach(function (a) { a.addEventListener("click", function () { setMenu(false); }); });
    addEventListener("keydown", function (e) {
      if (e.key === "Escape" && menu.classList.contains("is-open")) { setMenu(false); menuBtn.focus(); }
    });
    addEventListener("resize", function () { if (innerWidth >= 1040) setMenu(false); });
  }

  /* ---------- Reveal on scroll ---------- */
  var reveals = $$(".reveal");
  if ("IntersectionObserver" in window && !reduced()) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("is-in"); io.unobserve(en.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    reveals.forEach(function (el) { io.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add("is-in"); });
  }

  /* ---------- Hero image slot ---------- */
  var heroImg = $("[data-hero-img]");
  if (heroImg) {
    var shown = function () { heroImg.classList.add("is-loaded"); };
    var missing = function () { heroImg.remove(); };
    if (heroImg.complete) { heroImg.naturalWidth ? shown() : missing(); }
    else { heroImg.addEventListener("load", shown); heroImg.addEventListener("error", missing); }
  }

  /* ---------- Hero signal flow (illustrative, synthetic accounts) ---------- */
  var flow = $("[data-flow]");
  if (flow) initFlow(flow);

  function initFlow(flow) {
    var svg = $("[data-wires]", flow);
    var bubble = $("[data-bubble]", flow);
    var receipt = $("[data-receipt]", flow);
    var phone = $("[data-phone]", flow);
    var hub = $("[data-hub]", flow);
    var instr = $("[data-instr]", flow);
    var accts = $$("[data-acct]", flow);
    var NS = "http://www.w3.org/2000/svg";
    var wires = [];

    var INITIAL = [
      { state: "listening", pill: "live", label: "Listening", dot: true, detail: "Waiting for the next signal" },
      { state: "listening", pill: "live", label: "Listening", dot: true, detail: "Waiting for the next signal" },
      { state: "paused", pill: "paused", label: "Paused", icon: "i-pause", detail: "Automation switched off by you" }
    ];
    var FINAL = [
      { state: "filled", pill: "filled", label: "Filled", icon: "i-check", detail: "2 × 0.02 lots at 4118.72", mono: true },
      { state: "skipped", pill: "skipped", label: "Skipped", icon: "i-skip", detail: "Price passed the entry limit first" },
      { state: "notsent", pill: "notsent", label: "Not sent", icon: "i-pause", detail: "You paused this account" }
    ];
    var CHECKING = { state: "checking", pill: "checking", label: "Checking", dot: true, detail: "Lot rule · entry & spread limits · positions" };

    function setAcct(i, s) {
      var a = accts[i]; if (!a) return;
      var pill = $("[data-pill]", a), det = $("[data-detail]", a);
      a.setAttribute("data-state", s.state);
      pill.className = "pill pill--" + s.pill;
      pill.innerHTML = (s.dot ? '<span class="pill__dot"></span>' : s.icon ? ICON(s.icon) : "") + s.label;
      det.textContent = s.detail;
      det.classList.toggle("mono", !!s.mono);
      if (!reduced()) {
        a.classList.add("is-tick");
        setTimeout(function () { a.classList.remove("is-tick"); }, 260);
      }
    }

    function show(el, on) {
      if (!el) return;
      if (reduced()) { el.style.opacity = on ? 1 : 0; el.style.transform = "none"; return; }
      el.animate(
        on ? [{ opacity: 0, transform: "translateY(8px) scale(.96)" }, { opacity: 1, transform: "none" }]
           : [{ opacity: 1 }, { opacity: 0 }],
        { duration: on ? 520 : 300, easing: "cubic-bezier(.16,1,.3,1)", fill: "forwards" }
      );
    }

    function rel(el) {
      var f = flow.getBoundingClientRect(), r = el.getBoundingClientRect();
      return { l: r.left - f.left, t: r.top - f.top, r: r.right - f.left, b: r.bottom - f.top, cx: r.left - f.left + r.width / 2, cy: r.top - f.top + r.height / 2 };
    }
    function curve(x1, y1, x2, y2) {
      var dx = (x2 - x1) * 0.55;
      return "M" + x1 + "," + y1 + " C" + (x1 + dx) + "," + y1 + " " + (x2 - dx) + "," + y2 + " " + x2 + "," + y2;
    }
    function drawWires() {
      if (!svg || getComputedStyle(svg).display === "none") { wires = []; if (svg) svg.innerHTML = ""; return; }
      svg.innerHTML = "";
      wires = [];
      var p = rel(phone), h = rel(hub), b = rel(bubble);
      var segs = [curve(p.r - 6, b.cy, h.l, h.cy)];
      [instr].concat(accts).forEach(function (el) {
        var r = rel(el); segs.push(curve(h.r, h.cy, r.l, r.cy));
      });
      segs.forEach(function (d, i) {
        var base = document.createElementNS(NS, "path");
        base.setAttribute("d", d);
        base.setAttribute("class", "wire" + (i === 4 ? " wire--paused" : ""));
        var pulse = document.createElementNS(NS, "path");
        pulse.setAttribute("d", d);
        pulse.setAttribute("class", "pulse" + (i === 2 ? " pulse--lime" : ""));
        svg.appendChild(base); svg.appendChild(pulse);
        var len = pulse.getTotalLength();
        pulse.style.strokeDasharray = "36 " + (len + 40);
        wires.push({ pulse: pulse, len: len });
      });
    }
    function fire(i, dur, stopAt) {
      var w = wires[i]; if (!w || reduced()) return;
      var to = stopAt ? -(w.len * stopAt) + 36 : -w.len;
      w.pulse.animate(
        [{ strokeDashoffset: 36, opacity: 1 }, { strokeDashoffset: to, opacity: stopAt ? 0 : 1 }],
        { duration: dur || 650, easing: "cubic-bezier(.45,0,.2,1)", fill: "none" }
      );
    }

    var runId = 0, visible = false;
    function setFinal() {
      bubble.style.opacity = 1; receipt.style.opacity = 1; instr.classList.remove("is-pending");
      FINAL.forEach(function (s, i) { setAcct(i, s); });
    }
    function reset() {
      INITIAL.forEach(function (s, i) { setAcct(i, s); });
      bubble.style.opacity = 0; receipt.style.opacity = 0;
      instr.classList.add("is-pending");
    }
    async function run() {
      var id = ++runId;
      var alive = function () { return id === runId && visible && !document.hidden; };
      while (alive()) {
        reset();
        await sleep(700); if (!alive()) return;
        show(bubble, true);
        await sleep(800); if (!alive()) return;
        show(receipt, true);
        await sleep(350); if (!alive()) return;
        fire(0, 650);
        await sleep(600); if (!alive()) return;
        hub.classList.add("is-hot");
        fire(1, 520);
        await sleep(380); if (!alive()) return;
        instr.classList.remove("is-pending");
        await sleep(420); if (!alive()) return;
        hub.classList.remove("is-hot");
        fire(2, 620); fire(3, 680); fire(4, 700, 0.45);
        await sleep(520); if (!alive()) return;
        setAcct(2, FINAL[2]);
        setAcct(0, CHECKING); setAcct(1, CHECKING);
        await sleep(850); if (!alive()) return;
        setAcct(0, FINAL[0]);
        await sleep(500); if (!alive()) return;
        setAcct(1, FINAL[1]);
        await sleep(4200); if (!alive()) return;
        show(bubble, false); show(receipt, false);
        await sleep(400);
      }
      // Never leave the demo half-played when it scrolls away or the tab hides.
      if (id === runId) setFinal();
    }

    if (reduced()) { drawWires(); setFinal(); }
    else {
      setFinal();
      requestAnimationFrame(drawWires);
      var vio = new IntersectionObserver(function (en) {
        var was = visible; visible = en[0].isIntersecting;
        if (visible && !was) run(); else if (!visible) { runId++; setFinal(); }
      }, { threshold: 0.25 });
      vio.observe(flow);
      document.addEventListener("visibilitychange", function () {
        if (document.hidden) { runId++; setFinal(); } else if (visible) run();
      });
    }

    var rt;
    var redraw = function () { clearTimeout(rt); rt = setTimeout(drawWires, 120); };
    addEventListener("resize", redraw);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(drawWires);
    if ("ResizeObserver" in window) new ResizeObserver(redraw).observe(flow);
    reduceMQ.addEventListener && reduceMQ.addEventListener("change", function () { runId++; setFinal(); });
  }

  /* ---------- Controls: per-account toggles (illustrative) ---------- */
  var toggles = $("[data-toggles]");
  if (toggles) {
    var msg = $("[data-toggle-msg]");
    var rows = $$(".panel__row", toggles);
    var update = function () {
      var on = 0;
      rows.forEach(function (row) {
        var cb = $("input", row), pill = $("[data-tpill]", row);
        if (cb.checked) { on++; pill.className = "pill pill--live"; pill.innerHTML = '<span class="pill__dot"></span>Listening'; }
        else { pill.className = "pill pill--paused"; pill.innerHTML = ICON("i-pause") + "Paused"; }
      });
      if (msg) msg.textContent = on + " of " + rows.length + " accounts listening · the others are untouched · Illustrative";
    };
    toggles.addEventListener("change", update);
  }

  /* ---------- Controls: lot ladder (illustrative steps) ---------- */
  var ladder = $("[data-ladder]");
  if (ladder) {
    var eq = $("[data-eq]", ladder), eqOut = $("[data-eq-out]", ladder), lotOut = $("[data-lot-out]", ladder);
    var tiers = $$("[data-tier]", ladder);
    var paint = function () {
      var v = +eq.value;
      var lot = v >= 2200 ? "0.03" : v >= 1000 ? "0.02" : "0.01";
      var active = v >= 2200 ? 2200 : v >= 1000 ? 1000 : 0;
      eq.style.setProperty("--pct", (v / +eq.max * 100) + "%");
      eqOut.textContent = amount(v) + " equity";
      lotOut.innerHTML = "<b>" + lot + "</b> lots per target";
      tiers.forEach(function (t) { t.classList.toggle("is-active", +t.getAttribute("data-tier") === active); });
      eq.setAttribute("aria-valuetext", amount(v) + ", " + lot + " lots per target");
    };
    eq.addEventListener("input", paint); paint();
  }

  /* ---------- Packages: profit-sharing fee calculator ---------- */
  var calc = $("[data-calc]");
  if (calc) {
    var share = Number(calc.getAttribute("data-share"));
    var minimum = Number(calc.getAttribute("data-minimum"));
    var sym = calc.getAttribute("data-symbol") || "$";
    var inp = $("[data-net]", calc);
    var feeEl = $("[data-fee]"), whyEl = $("[data-why]"), rowNet = $("[data-row-net]"), rowRate = $("[data-row-rate]"), rowFee = $("[data-row-fee]");
    var chips = $$("[data-set-net]", calc);
    var compute = function () {
      var raw = parseFloat(inp.value);
      var net = isFinite(raw) ? Math.round(raw * 100) / 100 : 0;
      // The share applies to the whole day's net, and only when it is strictly above the minimum.
      var charged = net > minimum;
      var fee = charged ? Math.round(net * share) / 100 : 0;
      feeEl.textContent = amount2(fee, sym);
      rowNet.textContent = (net > 0 ? "+" : net < 0 ? "−" : "") + amount2(Math.abs(net), sym);
      rowRate.textContent = charged ? share + "% of the full amount" : "No fee";
      rowFee.textContent = amount2(fee, sym);
      whyEl.textContent = net <= 0
        ? "No profit that day, so there’s no fee."
        : !charged
          ? "The day’s net is " + amount(minimum, sym) + " or less, so there’s no fee."
          : "Above " + amount(minimum, sym) + ", so " + share + "% applies to the full " + amount2(net, sym) + " → " + amount2(fee, sym) + ".";
      chips.forEach(function (c) { c.setAttribute("aria-pressed", String(+c.getAttribute("data-set-net") === net)); });
      if (!reduced()) { feeEl.classList.remove("swap"); void feeEl.offsetWidth; feeEl.classList.add("swap"); }
    };
    inp.addEventListener("input", compute);
    chips.forEach(function (c) { c.addEventListener("click", function () { inp.value = c.getAttribute("data-set-net"); compute(); }); });
    compute();
  }
})();
