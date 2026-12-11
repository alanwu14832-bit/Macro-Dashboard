/* 半導體頁的捲動敘事。

   規矩（CLAUDE.md「動態」）：不劫持捲動。圖固定在畫面上，讀者捲到哪一步，圖就換到那一步；
   「上一步／下一步」是讀者自己按的，才會捲動。沒有 JS、或設定減少動態時，頁面一開始就是
   最後一步的完成圖，步驟文字照樣全部讀得到。 */
(function () {
  "use strict";
  var root = document.documentElement;
  var still = root.classList.contains("still") ||
    (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);

  function setup(sx) {
    var steps = [].slice.call(sx.querySelectorAll(".sx-step"));
    if (!steps.length) return;
    var fig = sx.querySelector(".sx-fig");
    var els = [].slice.call(sx.querySelectorAll("[data-a],[data-z]"));
    var scenes = [].slice.call(sx.querySelectorAll(".sx-scene"));
    var num = sx.querySelector(".sx-num"), name = sx.querySelector(".sx-name"), mach = sx.querySelector(".sx-mach");
    var ctl = sx.querySelector(".sx-ctl");
    var prev = sx.querySelector(".sx-prev"), next = sx.querySelector(".sx-next"), replay = sx.querySelector(".sx-replay");
    var last = steps.length - 1, cur = -1;
    var base = +(sx.getAttribute("data-base") || 0);   // 製程從第 0 步（裸晶圓）數起；六站從第 1 站數起

    function pad(n) { return (n < 10 ? "0" : "") + n; }

    function paint(i) {
      els.forEach(function (el) {
        var a = +(el.getAttribute("data-a") || 0), z = el.getAttribute("data-z");
        el.classList.toggle("on", a <= i && (z === null || i < +z));
      });
      scenes.forEach(function (sc) {
        var on = sc.getAttribute("data-steps").split(",").indexOf(String(i)) >= 0;
        sc.classList.toggle("on", on);
        if (on && mach) mach.textContent = sc.getAttribute("data-name");
      });
    }

    function show(i) {
      if (i === cur) return;
      cur = i;
      sx.setAttribute("data-step", i);
      paint(i);
      steps.forEach(function (s, k) { s.classList.toggle("now", k === i); });
      if (num) num.textContent = pad(i + base) + "／" + pad(last + base);
      if (name) name.textContent = steps[i].getAttribute("data-title");
      // 設計那一章沒有機台：右上角改寫成這一步用的工具
      if (mach && steps[i].hasAttribute("data-mach")) mach.textContent = steps[i].getAttribute("data-mach");
      if (prev) prev.disabled = i === 0;
      if (next) next.disabled = i === last;
    }

    /* 觸發線：寬螢幕在視窗中間；窄螢幕圖釘在上面，線落在圖的下緣再往下一點 */
    function line() {
      var r = fig.getBoundingClientRect();
      var stacked = getComputedStyle(sx).display === "block";
      return stacked ? r.bottom + 56 : window.innerHeight * 0.5;
    }

    function sync() {
      var y = line(), hit = 0;
      for (var k = 0; k < steps.length; k++) {
        if (steps[k].getBoundingClientRect().top <= y) hit = k;
      }
      show(hit);
    }

    function go(i) {
      i = Math.max(0, Math.min(last, i));
      var top = steps[i].getBoundingClientRect().top + window.pageYOffset - line() + 24;
      window.scrollTo({ top: top, behavior: still ? "auto" : "smooth" });
    }

    var ticking = false;
    function onScroll() {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () { ticking = false; sync(); });
    }

    sx.classList.add("sx-live");
    if (ctl) ctl.hidden = false;
    if (prev) prev.addEventListener("click", function () { go(cur - 1); });
    if (next) next.addEventListener("click", function () { go(cur + 1); });
    if (replay) replay.addEventListener("click", function () {
      var i = cur;
      paint(Math.max(0, i - 1));
      scenes.forEach(function (sc) { sc.classList.remove("on"); });
      void sx.offsetWidth;                       // 強制重排，動畫才會從頭演
      setTimeout(function () { paint(i); }, still ? 0 : 120);
    });
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    sync();
  }

  /* 公司總表的篩選：沒有 JS 時表單藏著，整張表照樣全部讀得到 */
  function filter(form) {
    var rows = [].slice.call(document.querySelectorAll(".cx tbody tr[data-q]"));
    var bodies = [].slice.call(document.querySelectorAll(".cx tbody"));
    var out = form.querySelector(".cx-c");
    rows.forEach(function (r) { r._q = r.getAttribute("data-q").toLowerCase(); });
    function run() {
      var q = form.q.value.trim().toLowerCase(), seg = form.seg.value, m = form.m.value, n = 0;
      bodies.forEach(function (tb) {
        var segOk = !seg || tb.getAttribute("data-seg") === seg, k = 0;
        [].forEach.call(tb.querySelectorAll("tr[data-q]"), function (r) {
          var ok = segOk && (!m || r.getAttribute("data-m") === m) && (!q || r._q.indexOf(q) >= 0);
          r.hidden = !ok;
          if (ok) k++;
        });
        tb.hidden = k === 0;
        n += k;
      });
      [].forEach.call(document.querySelectorAll(".cx"), function (t) {
        var sec = t.closest("section");
        if (sec) sec.hidden = !t.querySelector("tbody:not([hidden])");
      });
      out.textContent = n === rows.length ? "共 " + n + " 家" : "符合 " + n + " 家（共 " + rows.length + " 家）";
    }
    form.hidden = false;
    form.addEventListener("input", run);
    form.addEventListener("change", run);
    run();
  }

  function init() {
    [].slice.call(document.querySelectorAll(".sx")).forEach(setup);
    var f = document.querySelector(".cx-f");
    if (f) filter(f);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
