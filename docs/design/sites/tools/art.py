"""Every picture of the three sites, drawn in code: docs/design/sites/art/*.png.

    python3 docs/design/sites/tools/art.py <mockups folder> [name ...]

It borrows the drawing helpers and the scenes of the mockups (d.py, a.py, eng.py), and needs
numpy and pillow. One picture pixel is one art pixel; the pages make them bigger.
"""
import os
import random
import sys

sys.path.insert(0, sys.argv[1])
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import d as D  # noqa: E402
from eng import (C, DUNE, SANDLIGHT, blur, dunes, h, mix, moon, ridge, ripples,  # noqa: E402
                 stars)

ART = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../art/")
PAGE = "150C15"                       # the ground of every page (--ground in day.css)
TIMES = ("night", "dawn", "day", "dusk")


def save(im, name, colours=96):
    """im: a scene, or an RGBA array. Few colours, so few bytes."""
    if isinstance(im, C):
        im = Image.fromarray((np.clip(im.a, 0, 1) * 255 + .5).astype("uint8"))
        im = im.quantize(colours, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    im.save(ART + name + ".png", optimize=True)
    print(f"{name}.png {im.width}x{im.height} {os.path.getsize(ART + name + '.png')} bytes")


# ── the picture of the install page ──
W, H, HZ = 640, 390, 255
UP = {   # the upper sky, calm and dark behind the sentence; SKY's last colours glow behind the time
    "night": (["05061A", "070820", "0B0D2A", "10133A"], ["10133A", "1C1C50", "2A2766", "3F357C"]),
    "dawn": (["17143E", "211A48", "2E2054", "43265F"], ["43265F", "7A3568", "B95470", "E88470", "F8B57C"]),
    "day": (["123F58", "154760", "1A5069", "215C73"], ["215C73", "3F8791", "7DB9A8", "CFDCB0", "F8E8BE"]),
    "dusk": (["130A26", "1C0D30", "29113A", "431640"], ["431640", "7A2540", "B4452F", "E07832", "F8A044"]),
}


def road_y():
    """the line the caravan walks on: the same for every hour. sky.js gets it too."""
    return np.round(ridge(W, 44, HZ + 40, 8, 118)[0]).astype(int)


def hero(tm):
    c = C(W, H, UP[tm][0][0])
    c.grad(UP[tm][0], 0, HZ - 44)
    c.grad(UP[tm][1], HZ - 44, HZ + 6)
    if tm != "day":
        free = 1 - ((np.abs(c.xx - W / 2) < 84) & (c.yy > HZ - 166))      # none behind the sentence
        stars(c, HZ - 50, {"night": 420, "dusk": 190, "dawn": 130}[tm], 12, .7, clip=free)
    L = DUNE[tm]
    glow = UP[tm][1]
    dunes(c, 6, HZ + 3, 15, 74, mix(h(L[0][0]), h(glow[-1]), .35), mix(h(L[0][1]), h(glow[-2]), .35))
    dunes(c, 11, HZ + 8, 10, 90, *L[1])
    t, k = "25:00", 10
    w = giant_w(t, k, 5)
    x = (W - w) // 2 - 2
    D.build(c, t, x, HZ - 5 * k + 12, k, 5, tm, D.AMB, {"night": 1.0, "dusk": 1.0, "dawn": .75, "day": .7}[tm])
    dunes(c, 23, HZ + 17, 7, 70, *L[1], rim=SANDLIGHT[tm])
    D.heaps(c, [(x - 3, 13, 8), (x + w * .31, 9, 6), (x + w + 3, 12, 7)], HZ + 14, L[1][0], L[1][1])
    if tm != "day":
        D.light_on(c, W / 2, HZ + 17, 96, 13, D.AMB, .45)
    dunes(c, 44, HZ + 40, 8, 118, *L[2], rim=SANDLIGHT[tm])
    ripples(c, HZ + 46, H, L[1][0], .3, 4)
    dunes(c, 68, HZ + 84, 10, 130, *L[3])
    save(c, "hero-" + tm)


def sprite(rows, pal, rim=None, a=1.0, flip=False):
    """rows of letters to an RGBA picture; rim: how much lamp light on the front edge"""
    im = np.zeros((len(rows), len(rows[0]), 4))
    for j, row in enumerate(rows):
        row = row[::-1] if flip else row
        for i, ch in enumerate(row):
            if ch in pal:
                im[j, i, :3], im[j, i, 3] = pal[ch], a
        body = [i for i, ch in enumerate(row) if ch in "cdbnkKq"]
        if rim and body:
            im[j, body[-1], :3] = mix(im[j, body[-1], :3], h("FFB05C"), rim)
    return im


def put(sheet, im, x, y):
    part = sheet[y:y + im.shape[0], x:x + im.shape[1]]
    a, b = im[..., 3:], part[..., 3:]
    part[..., :3] = np.where(a > 0, im[..., :3] * a + part[..., :3] * (1 - a), part[..., :3])
    part[..., 3:] = np.maximum(a, b)


def camel(rows, f):
    """the camel of the mockups, one of four steps: the legs of one side go together"""
    out = [list(r) for r in rows[:14]] + [["."] * len(rows[0]) for _ in range(7)]
    near, far = (-1, 0, 1, 0)[f], (1, 0, -1, 0)[f]
    lift = (0, 1, 0, 0)[f], (0, 0, 0, 1)[f]
    for hip, off, up, ink in ((5, far, lift[1], "d"), (17, far, lift[1], "d"), (3, near, lift[0], "b"), (15, near, lift[0], "b")):
        for j in range(7 - up):
            x = hip + round(off * j / 3)
            out[14 + j][x] = ink
            if j < 2:
                out[14 + j][x + 1] = ink
        out[20 - up][hip + round(off * 2) + 1] = ink
    return ["".join(r) for r in out]


def walker(rows, f):
    """feet and hem: two steps, drawn four times with a rest between"""
    rows = list(rows)
    feet = (".....ff..ff.", "......ffff..", ".....ff..ff.", "......ff.ff.")[f]
    rows[15] = feet + rows[15][12:]
    if f % 2:                                         # the hem swings
        rows[14] = rows[14][1:] + "." if rows[14][0] == "." else rows[14]
        rows[13] = rows[13]
    return rows


SHEET = (124, 126)                                     # width and height of a walk-*.png


def walk(tm):
    """all who walk: four steps side by side. Rows: camel, salt camel, man, mate, light"""
    P = D.pal(tm)
    sheet = np.zeros((SHEET[1], SHEET[0], 4))
    for f in range(4):
        put(sheet, sprite(camel(D.CAMEL, f), P, .6), f * 31, 0)
        put(sheet, sprite(camel(D.SALT, f), P, .45), f * 31, 21)
        put(sheet, sprite(walker(D.MAN, f), P, .85), f * 31, 42)
        put(sheet, sprite(walker(D.MATE2, f), P, .4), f * 31, 58)
    c = C(62, 52)
    for f, k in ((0, .8), (1, .68)):
        g = c.dith(np.clip(1 - np.hypot(c.xx - 31, (c.yy - 26) * 1.1) / 30, 0, 1) ** 1.6 * k, 6)
        im = np.zeros((52, 62, 4))
        im[..., :3], im[..., 3] = h("FF9A3C"), g * (.8 if tm != "day" else .45)
        put(sheet, im, f * 62, 74)
    save(Image.fromarray((sheet * 255 + .5).astype("uint8")), "walk-" + tm)


def sky_ball(tm):
    """the moon, or by day the sun, with its light around it"""
    n = 60
    dark, c = C(n, n), C(n, n)
    if tm == "day":
        m = c.disc(30, 30, 13)
        a = np.maximum(m, c.dith(blur(m, 13) * .5, 6) * .55)
        rgb = np.zeros((n, n, 3)) + h("FFFBE4")
    else:
        col, sh = {"night": ("E6E8F4", "9A9CC8"), "dawn": ("F4DCD8", "C49AAC"), "dusk": ("F3E0C4", "C49A8E")}[tm]
        moon(c, 30, 30, 11, col, sh, glow=0)
        m = dark.disc(30, 30, 11)
        a = np.maximum(m, c.dith(blur(m, 11) * .42, 5) * .4)
        rgb = np.where(m[..., None] > 0, c.a, h(col))
    save(Image.fromarray((np.dstack([rgb, a]) * 255 + .5).astype("uint8")), "moon-" + tm)


def ground():
    """the ridge where a picture ends and the page begins"""
    y = np.round(ridge(W, 77, 12, 8, 150)[0]).astype(int)
    a = (np.mgrid[0:14, 0:W][0] >= y[None, :]) * 1.
    save(Image.fromarray((np.dstack([np.zeros((14, W, 3)) + h(PAGE), a]) * 255 + .5).astype("uint8")), "ground")


# ── the strips on top of the help site and the panel ──
def night(hh, hz, seed, w=W):
    c = C(w, hh)
    c.grad(["070820", "0E1034", "1A1A4C", "2C2868"], 0, hz + 4)
    menu = (c.xx > 300) & (c.xx < 540) & (c.yy > 4) & (c.yy < 36)       # no star behind the words there
    stars(c, hz, w * hz // 230, seed, .6, clip=1 - menu)
    L = DUNE["night"]
    dunes(c, seed + 1, hz + 3, 9, 62, mix(h(L[0][0]), h("3A2F70"), .35), mix(h(L[0][1]), h("26235E"), .35))
    return c


def fire(c, x, y, r=34, k=.95):
    c.add(c.dith(np.clip(1 - np.hypot(c.xx - x - 2, (c.yy - y + 4) * 1.15) / r, 0, 1) ** 1.3 * k, 6), h("FF9A3C") * .75)
    for dx, hh in enumerate((3, 5, 7, 5, 2)):
        c.rect(x + dx, y + 1 - hh, 1, hh, h("FFE08A") if dx in (1, 2, 3) else h("FF8A30"))


def camp_pal():
    P = D.pal("night")
    P.update({"c": h("8A5A5E"), "d": h("4A3050"), "b": h("5A4260"), "n": h("5A4260")})
    return P


def tent(c, x, y):
    m = ((c.yy < y + 2) & (c.yy > y - 12) & (np.abs(c.xx - x) < (c.yy - y + 13) * 1.5)) * 1.
    c.blend(m, h("4A3050"))
    c.blend(m * ((c.xx - x) // 4 % 2 == 0), h("8A4048"))
    c.blend(m * (np.abs(c.xx - x) < (c.yy - y + 9) * .45), h("FFB65C"))


def camp():
    """two people by a fire, talking: the help site"""
    hh, hz = 76, 40
    c = night(hh, hz, 14)
    L = DUNE["night"]
    dunes(c, 21, hz + 10, 7, 80, *L[1], rim="5A50A8")
    y = dunes(c, 52, hz + 22, 4, 120, *L[2], rim="4A4288")
    fx = W // 2 - 4
    fire(c, fx, int(y[fx]))
    P = camp_pal()
    D.lit(c, D.CAMEL, fx - 50, int(y[fx - 40]) - 19, P, .5)
    D.lit(c, D.SITM, fx - 17, int(y[fx - 12]) - 8, P, .8)
    c.sprite(D.SITM, fx + 12, int(y[fx + 17]) - 8, P, flip=True)
    tent(c, fx + 46, int(y[fx + 46]))
    save(c, "camp", 64)


def town():
    """a town at night, lamps in the windows: the owner's panel"""
    hh, hz = 76, 42
    c = night(hh, hz, 30)
    L = DUNE["night"]
    y = dunes(c, 26, hz + 12, 5, 90, *L[1], rim="5A50A8")
    r = random.Random(9)
    x = 206
    while x < 440:
        w, t = r.randint(7, 12), r.randint(8, 16)     # low: the menu is above them
        D.tower(c, x, int(y[x]) + 3, w, t, "night", r.random() < .7)
        x += w + r.randint(4, 14)
    dunes(c, 33, hz + 24, 4, 110, *L[2], rim="4A4288")
    save(c, "town", 64)


def lost():
    """nothing but wind, and one man with a lamp: a page that is not there"""
    hh, hz = 120, 66
    c = night(hh, hz, 5)
    moon(c, 372, 40, 9, "E6E8F4", "9A9CC8")
    L = DUNE["night"]
    dunes(c, 40, hz + 10, 10, 90, *L[1], rim="5A50A8")
    y = dunes(c, 58, hz + 30, 8, 120, *L[2], rim="7C74D0")
    for i in range(9):                                 # the wind took his steps
        X = 298 - i * 8
        c.rect(X, int(y[X]) + 2 + i % 2, 3, 1, h("0A0716"), max(.1, .9 - i * .1))
    D.people(c, 312, y, "night", 1)
    save(c, "lost", 64)


def quiet():
    """a fire, and a free place next to it: sit down and write"""
    hh, hz = 120, 66
    c = night(hh, hz, 8)
    L = DUNE["night"]
    dunes(c, 20, hz + 10, 8, 80, *L[1], rim="5A50A8")
    y = dunes(c, 47, hz + 30, 5, 120, *L[2], rim="4A4288")
    P = camp_pal()
    fx = W // 2 - 2
    fire(c, fx, int(y[fx]))
    D.lit(c, D.SITM, fx - 17, int(y[fx - 12]) - 8, P, .8)
    c.sprite(["rrrrrrrrrrr", "rRRrRRrRRrr"], fx + 14, int(y[fx + 20]) + 1, {"r": h("8A4048"), "R": h("FFB65C")})
    save(c, "quiet", 64)


# ── the app, and the five themes ──
def small(name, crop=None):
    """run a scene of the mockups and keep it at one pixel per pixel"""
    got = []
    C.save = lambda s, *a, **k: got.append(s)
    getattr(D, name)()
    c = got[0]
    if crop:
        y0, y1 = crop
        c.a = c.a[y0:y1]
    return c


def app():
    for name, to in (("d_focus", "focus"), ("d_break", "break"), ("d_week", "week"), ("d_group", "group")):
        save(small(name), "app-" + to)


def themes():
    """The same minute in the five themes, cut out of the finished pictures (<letter>_focus.png, three
    screen pixels to one). FINISHED: the folders they are in, as long as they aren't all in docs/design."""
    where = os.environ.get("FINISHED", os.path.join(ART, "../..")).split(":")
    for letter, name in zip("dsfin", ("desert", "sea", "forest", "wonders", "rain")):
        found = next(p for p in (f"{w}/{letter}_focus.png" for w in where) if os.path.exists(p))
        im = Image.open(found).convert("RGB").resize((180, 212), Image.Resampling.NEAREST)
        im.crop((0, 45, 180, 173)).quantize(128, dither=Image.Dither.NONE).save(ART + f"theme-{name}.png", optimize=True)


ICONS = {   # 11 x 11 each, side by side in this order; day.css counts them
 "question": ("FFB24A", ["...#####...", "..##...##..", "..##...##..", ".......##..", "......##...", ".....##....", ".....##....",
                         "...........", ".....##....", ".....##....", "..........."]),
 "idea": ("5CF0D0", ["...#####...", "..#.....#..", ".#..###..#.", ".#..#.#..#.", ".#..#.#..#.", "..#.#.#.#..", "...#####...",
                     "...........", "...#####...", "....###....", "..........."]),
 "bug": ("FF8A6B", [".#.......#.", "..#.###.#..", "...#####...", "##.#####.##", "..#.###.#..", "###.....###", "..#######..",
                    "###.###.###", "..#######..", ".#.#####.#.", "..........."]),
 "open": ("FFB24A", ["...........", "...........", "..#######..", "..#.....#..", "..#.....#..", "..#.....#..", "..#.....#..",
                     "..#.....#..", "..#######..", "...........", "..........."]),
 "answered": ("5CF0D0", ["...........", ".#########.", ".#.......#.", ".#.##.##.#.", ".#.......#.", ".#########.", "...##......",
                         "...#.......", "...........", "...........", "..........."]),
 "done": ("C9B7A6", ["...........", ".........##", "........##.", ".......##..", "##....##...", ".##..##....", "..####.....",
                     "...##......", "...........", "...........", "..........."]),
 "warn": ("FF8A6B", [".....#.....", "....###....", "....#.#....", "...##.##...", "...##.##...", "..###.###..", "..#######..",
                     ".####.####.", ".#########.", "...........", "..........."]),
 "eye": ("FFB24A", ["...........", "...........", "...#####...", ".##.....##.", "#...###...#", "#...###...#", ".##.....##.",
                    "...#####...", "...........", "...........", "..........."]),
 "stop": ("FFF3DC", ["...........", "..###.###..", "..###.###..", "..###.###..", "..###.###..", "..###.###..", "..###.###..",
                     "..###.###..", "..###.###..", "...........", "..........."]),
 "walk": ("FFF3DC", ["...........", "...##......", "...####....", "...######..", "...#######.", "...######..", "...####....",
                     "...##......", "...........", "...........", "..........."]),
 "ok": ("5CF0D0", ["...........", ".........##", "........##.", ".......##..", "##....##...", ".##..##....", "..####.....",
                   "...##......", "...........", "...........", "..........."]),
}


def icons():
    a = np.zeros((11, 11 * len(ICONS), 4))
    for n, (col, rows) in enumerate(ICONS.values()):
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == "#":
                    a[j, n * 11 + i] = [*h(col), 1]
    save(Image.fromarray((a * 255 + .5).astype("uint8")), "icons")
    P = D.pal("night")                                 # one person who is online: a man with a lamp
    c = np.zeros((22, 22, 4))
    g = C(22, 22)
    v = g.dith(np.clip(1 - np.hypot(g.xx - 13, g.yy - 8) / 9, 0, 1) * .8, 5)
    c[..., :3], c[..., 3] = h("FF9A3C"), v * .7
    P.update({"c": h("9A6A72"), "d": h("5A3A5C")})
    put(c, sprite(D.MAN, P, .85), 1, 4)
    save(Image.fromarray((c * 255 + .5).astype("uint8")), "person")


def places():
    """where the caravan stands before it walks (day.css), and the road for day.js"""
    y = road_y()
    for who, x, tall, mid in (("man", 352, 16, 7), ("camel", 322, 21, 11), ("salt", 293, 21, 11), ("mate", 280, 16, 7)):
        print(who, "--x:", x, "--y:", y[x + mid] - tall + 1)
    print("light --x:", 352 + 12 - 31, "--y:", y[359] - 14 + 1 - 26)
    print("ROAD", "".join(chr(65 + v - y.min()) for v in y), y.min())


ALL = {"hero": lambda: [hero(t) for t in TIMES], "walk": lambda: [walk(t) for t in TIMES],
       "moon": lambda: [sky_ball(t) for t in TIMES], "ground": ground, "camp": camp, "town": town, "lost": lost,
       "quiet": quiet, "app": app, "themes": themes,
       "icons": icons, "places": places}
for n in sys.argv[2:] or ALL:
    ALL[n]()
