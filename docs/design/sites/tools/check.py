"""Looks at every page the way a visitor does, and measures. Needs playwright, numpy and pillow.

    python3 -m http.server 8765 --bind 127.0.0.1 -d docs/design/sites
    python3 docs/design/sites/tools/check.py <headless chrome> [shots]

Prints: contrast of every text against the pixels behind it, what a tab key reaches, errors in
the console, anything loaded from elsewhere, bytes, and how much CPU the walking caravan takes.
With "shots" it also takes the pictures for index.html.
"""
import io
import os
import sys
import time

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

AT = "http://127.0.0.1:8765/"
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../shots/")
PAGES = ["install/index.html", "help/list.html", "help/post.html", "help/write.html", "help/signed-out.html",
         "help/empty.html", "help/error.html", "admin/index.html", "admin/posts.html", "admin/opened.html"]
SIZES = [(360, 740), (1280, 800), (1920, 950)]
PHONE = "Mozilla/5.0 (Linux; Android 14) Chrome/140 Mobile"
TEXTS = """() => { const out = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while (n = w.nextNode()) { if (!n.data.trim()) continue; const e = n.parentElement, s = getComputedStyle(e);
    if (s.visibility === 'hidden' || e.closest('.unseen,.skip,[hidden],option')) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const b of r.getClientRects()) if (b.width > 2 && b.height > 2)
      out.push([n.data.trim().slice(0, 40), s.color, b.x + scrollX, b.y + scrollY, b.width, b.height, parseFloat(s.fontSize)]) }
  return out }"""


def light(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    return c @ [.2126, .7152, .0722]


def contrast(page):
    """[(worst, nearly worst, text)]: nearly worst leaves out two pixels in a hundred, the stars"""
    texts = page.evaluate(TEXTS)
    page.add_style_tag(content="*{color:transparent!important;text-decoration-color:transparent!important}"
                               "::placeholder{color:transparent!important}")
    im = np.asarray(Image.open(io.BytesIO(page.screenshot(full_page=True))).convert("RGB"))
    out = []
    for text, colour, x, y, w, h, _size in texts:
        ink = light([float(v) for v in colour[colour.index("(") + 1:-1].split(",")[:3]])
        part = im[max(0, int(y)):int(y + h) + 1, max(0, int(x)):int(x + w) + 1]
        if part.size:
            back = light(part.reshape(-1, 3))
            c = (np.maximum(ink, back) + .05) / (np.minimum(ink, back) + .05)
            out.append((c.min(), np.percentile(c, 2), text))
    return out


def cpu(pids):
    ticks = 0
    for pid in pids:
        try:
            f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
            ticks += int(f[11]) + int(f[12])
        except OSError:
            pass
    return ticks / os.sysconf("SC_CLK_TCK")


def family(pid):
    kids = {}
    for p in filter(str.isdigit, os.listdir("/proc")):
        try:
            kids.setdefault(int(open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()[1]), []).append(int(p))
        except OSError:
            pass
    todo, got = [pid], []
    while todo:
        p = todo.pop()
        got.append(p)
        todo += kids.get(p, [])
    return got


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=sys.argv[1])

        def tab(size, where, **more):
            ctx = b.new_context(viewport={"width": size[0], "height": size[1]},
                                user_agent=PHONE if size[0] < 700 else None, **more)
            g = ctx.new_page()
            g.on("console", lambda m: print("  CONSOLE", where, m.text))
            g.on("pageerror", lambda m: print("  ERROR", where, m))
            g.on("request", lambda r: r.url.startswith((AT, "data:")) or print("  FROM ELSEWHERE", r.url))
            g.on("response", lambda r: r.status > 399 and print("  MISSING", r.url))
            g.goto(AT + where)
            g.evaluate("document.querySelectorAll('img').forEach(i => i.loading = 'eager')")
            g.wait_for_timeout(500)
            return g

        if "shots" in sys.argv:
            for where in PAGES:
                for size in SIZES:
                    g = tab(size, where + ("#dusk" if "install" in where else ""), reduced_motion="reduce")
                    keep = SHOTS if size[0] < 1900 else os.environ.get("DAY_WIDE", SHOTS)
                    name = keep + where.replace("/", "-").replace(".html", "") + f"-{size[0]}"
                    im = Image.open(io.BytesIO(g.screenshot(full_page=True))).convert("RGB")
                    im.quantize(200, dither=Image.Dither.NONE).save(name + ".png", optimize=True)
                    if "install" in where:
                        im.crop((0, 0, *size)).quantize(200, dither=Image.Dither.NONE).save(
                            SHOTS + f"install-index-{size[0]}-first.png", optimize=True)
                    g.context.close()
            for sky in ("night", "dawn", "day"):
                g = tab((1280, 720), "install/index.html#" + sky, reduced_motion="reduce")
                Image.open(io.BytesIO(g.screenshot())).convert("RGB").quantize(
                    200, dither=Image.Dither.NONE).save(SHOTS + f"install-sky-{sky}.png", optimize=True)
                g.context.close()

        print("contrast: worst pixel, worst without stars, text")
        for where in PAGES:
            for size in SIZES + [(320, 640)]:
                for sky in ("#night", "#dawn", "#day", "#dusk") if "install" in where else ("",):
                    g = tab(size, where + sky, bypass_csp=True, reduced_motion="reduce")
                    wide = g.evaluate("document.documentElement.scrollWidth - innerWidth")
                    g.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
                    low = sorted(contrast(g), key=lambda c: c[1])[:1][0]
                    print(f"  {where}{sky} {size[0]}: {low[0]:.1f} {low[1]:.1f} {low[2]!r}" + (f" WIDER by {wide}" if wide > 0 else ""))
                    g.context.close()

        print("tab key: places reached, and places without a visible ring")
        for where in PAGES:
            g, seen, bare = tab((1280, 800), where, reduced_motion="reduce"), [], []
            for _ in range(80):
                g.keyboard.press("Tab")
                me = g.evaluate("""() => { const e = document.activeElement; if (!e || e === document.body) return null;
                  const ring = [e, e.parentElement].some(x => getComputedStyle(x).outlineStyle !== 'none' && parseFloat(getComputedStyle(x).outlineWidth) >= 2);
                  return [(e.innerText || e.getAttribute('aria-label') || e.name || e.tagName).trim().slice(0, 30), ring] }""")
                if me is None:
                    break
                seen.append(me[0])
                if not me[1]:
                    bare.append(me[0])
            print(f"  {where}: {len(seen)} {bare}")
            g.context.close()

        print("bytes of the first view, and of the whole page")
        for where in PAGES[:2] + PAGES[7:8]:
            g, n = b.new_page(viewport={"width": 1280, "height": 800}), []
            g.on("response", lambda r: n.append(len(r.body())))
            g.goto(AT + where)
            g.wait_for_timeout(600)
            first = sum(n)
            g.evaluate("document.querySelectorAll('img').forEach(i => i.loading = 'eager')")
            g.wait_for_timeout(600)
            print(f"  {where}: {first} {sum(n)}, {len(n)} files")
            g.close()
        b.close()

        print("CPU, per cent of one core, whole browser, drawn without a graphics card")
        for name, more, then in (("caravan walks", {}, None), ("somebody asked for less motion", {"reduced_motion": "reduce"}, None),
                                 ("scrolled past the picture", {}, "scrollTo(0, 3000)")):
            for size in SIZES[1:]:
                srv = p.chromium.launch(executable_path=sys.argv[1])
                g = srv.new_page(viewport={"width": size[0], "height": size[1]}, **more)
                g.goto(AT + "install/index.html#dusk")
                if then:
                    g.evaluate(then)
                g.wait_for_timeout(4000)
                mine = [q for q in family(os.getpid()) if q != os.getpid() and b"headless" in open(f"/proc/{q}/cmdline", "rb").read()]
                t, c = time.time(), cpu(mine)
                g.wait_for_timeout(15000)
                print(f"  {name}, {size[0]} wide: {100 * (cpu(mine) - c) / (time.time() - t):.1f}")
                srv.close()


main()
