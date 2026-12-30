// The install page: the sky of your hour, a caravan that walks, the right button, and copying.
// Everything can be read without this file. It asks nobody anything and keeps nothing.
(function () {
  "use strict";
  var html = document.documentElement;
  var hour = new Date().getHours();
  var asked = /^#(night|dawn|day|dusk)$/.exec(location.hash);          // to look at one: index.html#dawn
  html.dataset.sky = asked ? asked[1] : hour < 5 || hour > 20 ? "night" : hour < 8 ? "dawn" : hour < 17 ? "day" : "dusk";

  document.addEventListener("DOMContentLoaded", function () {
    caravan();
    system();
    copying();
  });

  // ── the caravan: five steps in a second, one art pixel each, only while somebody is there ──
  var ROAD = "DDDCCCCCCCCBBBBBBBBBBBBBBBBCCCCCDDDDDEEEEEEFFFFFFGGGGGGGHHHHHGGGGGGFFFFFFFFFEEEEEEEEEEFFFFFFGGGGGGGHHHHHHHHIIIIIIIHHHHHHHGGGGGGFFFFFFEEEEEEDDDDDDDCCCCCCCBBBBBBBBBBBAAAAAAAABBBBCCCCCDDDDEEEEFFFFFGGGGGGHHHHHHHHGGGGGGFFFFFFEEEEEEEDDDDDDDCCCCCCCCCCCCCCCCCCCCDDDDDEEEEEFFFFFFGGGGGGHHHHHHHHHHHHGGGGGGGGFFFFFFFFEEEEEEEEDDDDDDDDDDDCCCCCCCCCCCCCCCCCCCDDDDDDDEEEEEEEEFFFFFFFFGGGGGGFFFFEEEEDDDDCCCCCBBBBBBBBAAAABBBCCCCDDDDEEEEFFFFGGGGGHHHHHHIIIIIIIJJJIIIIIIIIIIIIIIIIIHHHHHHHHHHHHHHGGGGGGGGGGGGGGFFFFFFFFFFFFFFFFFFFFFFFFEEEEEEFFFFFFFFFFFGGGGGGGGGGGGHHHHHHHHHHHHHHIIIIIIIIIIIIIIIIIIHHHHHHHHHHHHGGGGGGGGGGGGFFFFFFFFFFFFFEEEEEEEEEEEEEEEEEEEEEEEEEEEEFFFFF";
  var TOP = 286;                                                       // where "A" is in the picture

  function caravan() {
    var desert = document.querySelector(".desert"), hero = document.querySelector(".hero");
    var button = document.querySelector(".still");
    var who = [["man", 352, 16, 7], ["camel", 322, 21, 11], ["salt", 293, 21, 11], ["mate", 280, 16, 7]].map(function (w) {
      return { el: desert.querySelector("." + w[0]), x: w[1], tall: w[2], mid: w[3] };
    });
    var light = desert.querySelector(".light");
    var calm = matchMedia("(prefers-reduced-motion: reduce)");
    var gone = 0, step = 0, timer = 0, seen = true, wanted = !calm.matches, moved = Date.now();

    function ground(x) {
      return TOP + ROAD.charCodeAt(Math.max(0, Math.min(ROAD.length - 1, x))) - 65;
    }
    function put(el, x, y, f) {
      el.style.setProperty("--x", x);
      el.style.setProperty("--y", y);
      el.style.setProperty("--f", f);
    }
    function walk() {
      var half = Math.ceil(hero.clientWidth / 2 / parseFloat(getComputedStyle(hero).getPropertyValue("--s")));
      if (Date.now() - moved > 60000) return set();                     // nobody there: rest
      step++;
      gone++;
      if (280 + gone > 320 + half + 6) gone = 320 - half - 368 - 12;    // out on the right, back in on the left
      who.forEach(function (w, i) {
        var x = w.x + gone;
        put(w.el, x, ground(x + w.mid) - w.tall + 1, ((step >> 1) + i) % 4);
      });
      var lamp = 359 + gone;
      put(light, lamp - 26, ground(lamp) - 39, step % 7 === 0 ? 2 : 0);
    }
    function set() {
      var go = wanted && seen && !document.hidden && Date.now() - moved < 60000;
      if (go && !timer) timer = setInterval(walk, 200);
      if (!go && timer) timer = clearInterval(timer) || 0;
      button.setAttribute("aria-label", wanted ? "Stop the caravan" : "Let the caravan walk");
      button.firstElementChild.className = "icon " + (wanted ? "stop" : "walk");
    }
    ["pointermove", "scroll", "keydown", "touchstart"].forEach(function (what) {
      addEventListener(what, function () { moved = Date.now(); if (!timer) set(); }, { passive: true });
    });
    button.hidden = false;
    button.addEventListener("click", function () { wanted = !wanted; set(); });
    calm.addEventListener("change", function () { wanted = !calm.matches; set(); });
    document.addEventListener("visibilitychange", set);
    new IntersectionObserver(function (e) { seen = e[e.length - 1].isIntersecting; set(); }).observe(hero);
    set();
  }

  // ── one button, for the system you are on ──
  function system() {
    var ua = navigator.userAgent, go = document.querySelector(".go .button");
    var touch = /Android|iPhone|iPad/.test(ua) || (/Mac/.test(ua) && navigator.maxTouchPoints > 1);
    if (touch) set("See what it does", "#what");
    else if (/Windows/.test(ua)) set("Install on Windows", "#windows");
    else if (/Mac/.test(ua)) set("Mac: not yet", "#mac");
    else if (/Linux|X11/.test(ua)) set("Install on Linux", "#install");
    function set(text, to) { go.textContent = text; go.href = to; }
  }

  function copying() {
    if (!navigator.clipboard) return;
    document.querySelectorAll("[data-copy]").forEach(function (b) {
      b.hidden = false;
      b.addEventListener("click", function () {
        navigator.clipboard.writeText(document.getElementById(b.dataset.copy).textContent.trim()).then(function () {
          b.textContent = "Copied";
          setTimeout(function () { b.textContent = "Copy"; }, 2000);
        });
      });
    });
  }
})();
