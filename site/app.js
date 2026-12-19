// Install page for Day: pixel headings, the desert sky, OS detection and copy buttons.
// Everything still works without this script; it only adds to the page.
(function () {
  "use strict";
  document.documentElement.classList.replace("no-js", "js");

  // ── pixel text, with the 5×7 font from pixel.py (font.js) ──
  var FONT = window.DAY_FONT;
  var SVG = "http://www.w3.org/2000/svg";
  var small = window.matchMedia("(max-width: 560px)");

  function normalize(text) {
    // like pixel.normalize: strip accents, upper-case, unknown characters become "?"
    return text.normalize("NFKD").replace(/\p{M}/gu, "").toUpperCase().split("")
      .map(function (c) { return FONT.glyphs[c] ? c : "?"; }).join("");
  }

  function cellsPath(text) {
    var d = "";
    normalize(text).split("").forEach(function (ch, i) {
      FONT.glyphs[ch].forEach(function (row, r) {
        for (var c = 0; c < row.length; c++) {
          if (row[c] === "#") d += "M" + (i * FONT.advance + c) + " " + r + "h1v1h-1z";
        }
      });
    });
    return d;
  }

  function drawPixelText(el) {
    var text = el.dataset.text;
    var size = Number((small.matches && el.dataset.pxSmall) || el.dataset.px || 4);
    var n = normalize(text).length;
    var w = Math.max(0, n * FONT.advance - 1);
    var h = FONT.height;
    var svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    svg.setAttribute("width", w * size);
    svg.setAttribute("height", h * size);
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    var ink = document.createElementNS(SVG, "path");
    ink.setAttribute("d", cellsPath(text));
    svg.appendChild(ink);
    var label = document.createElement("span");
    label.className = "sr-only";
    label.textContent = text;
    el.replaceChildren(label, svg);
  }

  var pixelTexts = Array.prototype.slice.call(document.querySelectorAll(".px"));
  var weekday = document.querySelector("[data-weekday]");
  if (weekday) {
    weekday.textContent = new Date().toLocaleDateString("en-US", { weekday: "long" });
  }
  if (FONT) {
    pixelTexts.forEach(function (el) {
      el.dataset.text = el.textContent.trim();
      drawPixelText(el);
    });
    small.addEventListener("change", function () { pixelTexts.forEach(drawPixelText); });
  }

  // ── the desert at dusk behind the hero (static: no animation, no CPU) ──
  var hero = document.querySelector(".hero");
  var canvas = document.querySelector(".sky");
  var SKY = ["#140B24", "#2A1236", "#4B1A3A", "#7E2D33", "#B5502A"];

  function dune(x, base, amp, seed) {
    // like pixel.dune_y, frozen in time
    var u = x / 13 + seed;
    return Math.round(base - amp * (0.55 * Math.sin(u) + 0.30 * Math.sin(u * 2.3 + 1.7 + seed)
                                    + 0.15 * Math.sin(u * 5.1 + 0.4)));
  }

  function disc(ctx, cx, cy, r) {
    for (var y = Math.floor(cy - r); y <= cy + r; y++) {
      for (var x = Math.floor(cx - r); x <= cx + r; x++) {
        if ((x + 0.5 - cx) * (x + 0.5 - cx) + (y + 0.5 - cy) * (y + 0.5 - cy) <= r * r) ctx.fillRect(x, y, 1, 1);
      }
    }
  }

  function drawSky() {
    if (!canvas || !canvas.getContext) return;
    var S = 4;                                   // one sky pixel = 4 CSS pixels
    var W = Math.ceil(hero.clientWidth / S);
    var H = Math.ceil(hero.clientHeight / S);
    canvas.width = W;
    canvas.height = H;
    canvas.style.width = W * S + "px";
    canvas.style.height = H * S + "px";
    var ctx = canvas.getContext("2d");

    var skyH = Math.round(H * 0.8);
    SKY.forEach(function (c, i) {
      ctx.fillStyle = c;
      var y0 = Math.round(skyH * i / SKY.length);
      ctx.fillRect(0, y0, W, Math.round(skyH * (i + 1) / SKY.length) - y0);
    });
    ctx.fillStyle = SKY[SKY.length - 1];
    ctx.fillRect(0, skyH, W, H - skyH);

    // stars: fixed pseudo-random positions in the upper sky
    var seed = 7;
    function rand() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
    ctx.fillStyle = "rgba(233, 220, 192, 0.55)";
    for (var i = 0; i < W * 0.35; i++) {
      ctx.fillRect(Math.floor(rand() * W), Math.floor(rand() * Math.min(skyH * 0.45, 60)), 1, 1);
    }

    // two moons
    var wide = W > 190;
    ctx.fillStyle = "#E9DCC0";
    disc(ctx, wide ? W * 0.56 : W * 0.8, H * 0.11, wide ? 7 : 5);
    ctx.fillStyle = "rgba(233, 220, 192, 0.75)";
    disc(ctx, wide ? W * 0.63 : W * 0.9, H * 0.06, wide ? 3 : 2);

    // dunes, far to near, then the ground the page continues on
    [["#6B3220", H * 0.74, 5, 0.0], ["#3A1C10", H * 0.84, 4, 2.1], ["#1A100A", H * 0.93, 2, 4.2]]
      .forEach(function (layer) {
        ctx.fillStyle = layer[0];
        for (var x = 0; x < W; x++) {
          var top = dune(x, layer[1], layer[2], layer[3]);
          ctx.fillRect(x, top, 1, H - top);
        }
      });
  }

  if (hero && canvas) {
    drawSky();
    var resizeTimer;
    window.addEventListener("resize", function () {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(drawSky, 120);
    });
  }

  // ── which system is this? ──
  function detectOS() {
    var ua = navigator.userAgent || "";
    var platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
    var touchMac = /Mac/i.test(platform) && navigator.maxTouchPoints > 1;     // iPadOS says "Mac"
    if (/Android|iPhone|iPad|iPod/i.test(ua) || touchMac) return { os: "linux", mobile: true };
    if (/Win/i.test(platform) || /Windows/i.test(ua)) return { os: "windows", mobile: false };
    if (/Mac/i.test(platform) || /Mac OS X/i.test(ua)) return { os: "macos", mobile: false };
    return { os: "linux", mobile: false };
  }

  var NAMES = { linux: "Linux", windows: "Windows", macos: "macOS" };
  var buttons = Array.prototype.slice.call(document.querySelectorAll(".os-switch button"));
  var panels = Array.prototype.slice.call(document.querySelectorAll(".os-panel"));
  var detectedLine = document.querySelector(".os-detected");

  function show(os) {
    buttons.forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.os === os)); });
    panels.forEach(function (p) { p.hidden = p.dataset.panel !== os; });
  }

  var found = detectOS();
  if (detectedLine) {
    detectedLine.textContent = found.mobile
      ? "You're on a phone or tablet. Day is for the desktop; here's the command for Ubuntu."
      : "Looks like you're on " + NAMES[found.os] + ".";
  }
  show(found.os);
  buttons.forEach(function (b) {
    b.addEventListener("click", function () { show(b.dataset.os); });
  });

  // ── copy buttons ──
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise(function (resolve, reject) {
      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.className = "sr-only";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      area.remove();
      if (ok) { resolve(); } else { reject(new Error("copy failed")); }
    });
  }

  Array.prototype.slice.call(document.querySelectorAll("[data-copy]")).forEach(function (button) {
    var label = button.textContent;
    var timer;
    button.setAttribute("aria-live", "polite");
    button.addEventListener("click", function () {
      var code = document.getElementById(button.dataset.copy);
      copyText(code.textContent).then(function () {
        button.textContent = "[ Copied ]";
        button.classList.add("done");
      }, function () {
        // could not reach the clipboard: select the command so Ctrl+C works
        var range = document.createRange();
        range.selectNodeContents(code);
        var sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        button.textContent = "[ Press Ctrl+C ]";
      });
      clearTimeout(timer);
      timer = setTimeout(function () {
        button.textContent = label;
        button.classList.remove("done");
      }, 2000);
    });
  });
})();
