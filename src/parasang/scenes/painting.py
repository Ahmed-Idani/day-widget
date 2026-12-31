"""What the old painters of the Book of Wonders draw with: paper, a gold border, hills with
scales, waves, the golden sun, the turtle and the Rukh. No UI imports.

Everything is flat: one colour, one pattern, one thin edge."""
import math
import random
from functools import lru_cache

from parasang.art import pixel
from parasang.scenes import digits
from parasang.scenes.cells import (blank, both, box, cut, disc, dither_row, grow, halo, join, move, soft,
                              span)
from parasang.scenes.hours import mix, rgb
from parasang.scenes.plates import ICONS, fit_text, write

LEAF_GOLD, RED, INK = rgb("E8B84A"), rgb("B8402C"), rgb("2A1A22")
# the time: face, spots, edge that gets the light, foot, the thin line
GOLD = tuple(map(rgb, ("F0C050", "E0AC3E", "FFF2BC", "9A6A24", "A8341E")))
TILE = tuple(map(rgb, ("54DCC4", "40C8B2", "D8FFF4", "1E8A84", "0E5A64")))


def edge(m):
    """The outermost cells of a mask."""
    return cut(m, digits.inside(m))


def oval(h, cx, cy, rx, ry):
    out = blank(h)
    for y in range(max(0, math.floor(cy - ry)), min(h, math.ceil(cy + ry) + 1)):
        left = 1 - ((y + 0.5 - cy) / ry) ** 2
        if left > 0:
            out[y] = span(math.ceil(cx - rx * math.sqrt(left) - 0.5),
                          math.floor(cx + rx * math.sqrt(left) - 0.5) + 1)
    return out


def stepped(h, x, y, w, hh, n):
    """A plate whose corners are cut in n steps."""
    out = blank(h)
    for j in range(max(0, y), min(h, y + hh)):
        cut_off = max(0, n - min(j - y, y + hh - 1 - j) - (n > 2))
        out[j] = span(x + cut_off, x + w - cut_off)
    return out


# ───────────────────────── the page ─────────────────────────

@lru_cache(maxsize=6)
def _spots(w, h):
    """Old spots in the paper: soft round clouds, the same for every page of this size."""
    r, step = random.Random(2), 9
    grid = [[r.random() for _ in range(w // step + 3)] for _ in range(h // step + 3)]
    out = blank(h)
    for y in range(h):
        j, v = divmod(y, step)
        v = v / step
        above, under = grid[j], grid[j + 1]
        for x in range(w):
            i, u = divmod(x, step)
            u = u / step
            if (above[i] * (1 - u) + above[i + 1] * u) * (1 - v) + \
                    (under[i] * (1 - u) + under[i + 1] * u) * v > 0.62:
                out[y] |= 1 << x
    return out


def _ring(w, h, d):
    """All cells that are less than d cells from the edge of the page."""
    full, side = (1 << w) - 1, span(0, d) | span(w - d, w)
    return [full if y < d or y >= h - d else side for y in range(h)]


def paper(sheet, colour, old, hole):
    """The page. hole: (x, y, w, h) that stays open for the picture behind it, or None."""
    w, h = sheet.w, sheet.h
    all_of_it = [(1 << w) - 1] * h
    open_ = box(h, *hole) if hole else blank(h)
    sheet.mask(cut(all_of_it, open_), colour)
    sheet.mask(cut(_spots(w, h), open_), mix(colour, old, 0.35))
    for d, a in ((14, 0.3), (10, 0.65)):                # darker where people touched it
        ring = _ring(w, h, d)
        seam = cut(_ring(w, h, d + 2), ring)
        sheet.mask(cut([row & dither_row(0.5, y, w) for y, row in enumerate(seam)], open_),
                   mix(colour, old, a))
        sheet.mask(cut(ring, open_), mix(colour, old, a))


def border(sheet, blue, wide):
    """A blue border between two gold lines, with gold stars in it."""
    w, h = sheet.w, sheet.h
    if wide < 3:
        return
    sheet.mask(_ring(w, h, wide), LEAF_GOLD)
    sheet.mask(cut(_ring(w, h, wide - 1), _ring(w, h, 1)), blue)
    if wide < 7:
        return
    stars = blank(h)

    def star(x, y):
        nonlocal stars
        stars = join(stars, join(box(h, x - 2, y, 4, 2), box(h, x - 1, y - 1, 2, 4)))
    for n, long in ((max(1, w // 30), w), (max(1, h // 30), h)):
        for i in range(1, n):
            at = round(i * long / n)
            for x, y in (((at, 2), (at, h - 4)) if long is w and n == max(1, w // 30) else
                         ((3, at), (w - 3, at))):
                star(x, y)
    for x in (3, w - 3):
        for y in (2, h - 4):
            stars = join(stars, box(h, x - 3, y - 2, 6, 6))
    sheet.mask(stars, LEAF_GOLD)


def frame(sheet, x, y, w, h, colour):
    sheet.cells([(x, y, w, 1), (x, y + h - 1, w, 1), (x, y, 1, h), (x + w - 1, y, 1, h)], colour)


def heading(sheet, text, k, x, y, w, h, colour):
    """The name in a painted plate."""
    m = stepped(sheet.h, x, y, w, h, 5 if h > 14 else 3)
    sheet.mask(m, colour)
    sheet.mask(edge(m), LEAF_GOLD)
    x, y = x + (w - pixel.text_size(text, k)[0] + 1) // 2, y + (h - 7 * k) // 2
    write(sheet, text, x + 1, y + 1, k, rgb("2A0C10"))
    write(sheet, text, x, y, k, rgb("FFF0C4"))


def plate(sheet, x, y, w, h, label, colour=LEAF_GOLD, on=True, k=2, light=False):
    """A button of the book; the same as plates.plate(). light: it lies on light paper."""
    m = stepped(sheet.h, x, y, w, h, 3)
    if on:
        sheet.light(halo(m, sheet.w, lambda d: 0.4 * 0.78 ** d, 6, 4), colour, 0.5)
        sheet.mask(move(m, 0, 3), mix(colour, INK, 0.7))
        sheet.mask(m, colour)
        sheet.mask(edge(m), mix(colour, (1, 1, 1), 0.65))
        warm = colour[0] > colour[2]
        if h >= 20:                                     # else it would touch the icon
            frame(sheet, x + 4, y + 3, w - 8, h - 6, mix(RED if warm else rgb("0A4A44"), colour, 0.1))
        ink = rgb("3A1410") if warm else rgb("06302C")
    else:
        sheet.mask(m, INK if light else (1, 1, 1), 0.1)
        sheet.mask(edge(m), rgb("8A5A2C") if light else LEAF_GOLD, 0.8)
        ink = rgb("5A3424") if light else rgb("FFE9B8")
    if label in ICONS:
        icon = ICONS[label]
        x0, y0 = x + (w - len(icon[0]) * k) // 2, y + (h - len(icon) * k) // 2
        sheet.cells([(x0 + i * k, y0 + j * k, k, k) for j, row in enumerate(icon)
                     for i, ch in enumerate(row) if ch == "#"], ink)
    elif label:
        label, k = fit_text(label, w - 12, k)
        tw, th = pixel.text_size(label, k)
        write(sheet, label, x + (w - tw + 1) // 2, y + (h - th) // 2, k, ink)


def gild(sheet, ch, x, y, k, leaf):
    """One character of the time in gold leaf or tile: flat, with one thin line in it."""
    h = sheet.h
    face, spots, bright, foot, line = leaf
    m = digits.shape(h, ch, x, y, k)[0]
    sheet.mask(cut(grow(m, True), m), rgb("080C2A"))
    sheet.mask(m, face)
    if k >= 5:
        sheet.mask(both(m, _spots(sheet.w, h)), spots)
    sheet.mask(cut(m, move(m, 0, -1)), foot)
    sheet.mask(cut(m, move(m, 1, 0)), mix(face, bright, 0.6))
    sheet.mask(cut(m, move(m, 0, 1)), bright)
    if k >= 7:
        inner = digits.inside(digits.inside(m))
        sheet.mask(edge(inner), mix(face, line, 0.75))


# ───────────────────────── in the picture ─────────────────────────

def scales(sheet, line, bottom, colours, x0, x1, k=12):
    """A painted hill: one flat colour, quiet scales in it, and a light rim."""
    face, scale, rim = colours
    h = sheet.h
    body, arcs, top = blank(h), blank(h), blank(h)
    for x in range(max(0, x0), min(sheet.w, x1)):
        bit = 1 << x
        for y in range(max(0, line[x]), min(h, bottom)):
            q = y - line[x]
            body[y] |= bit
            if q == 0:
                top[y] |= bit
            elif abs(math.hypot((x + q // 7 % 2 * k // 2) % k - k / 2 + 0.5, q % 7 - 7) - 6) < 0.6:
                arcs[y] |= bit
    sheet.mask(body, face)
    sheet.mask(arcs, mix(face, scale, 0.8))
    sheet.mask(top, rim)


def waves(sheet, y0, y1, colours, x0, x1):
    """A painted sea: rows of scallops."""
    face, arc, rim = colours
    arcs = blank(sheet.h)
    for y in range(max(0, y0 + 1), min(sheet.h, y1)):
        q = y - y0
        for x in range(max(0, x0), min(sheet.w, x1)):
            if abs(math.hypot((x + q // 7 % 2 * 8) % 16 - 7.5, q % 7 - 7.5) - 7) < 0.7:
                arcs[y] |= 1 << x
    sheet.rect(x0, y0, x1 - x0, y1 - y0, face)
    sheet.mask(arcs, arc)
    sheet.rect(x0, y0, x1 - x0, 1, rim)


def crescent(sheet, x, y, r):
    m = cut(disc(sheet.h, x, y, r), disc(sheet.h, x + r * 0.42, y - r * 0.35, r * 0.9))
    sheet.light(halo(m, sheet.w, lambda d: 0.5 * 0.7 ** d, 5, 4), LEAF_GOLD, 0.5)
    sheet.mask(m, rgb("FFE9A8"))


def sun(sheet, x, y, r):
    m = disc(sheet.h, x, y, r)
    sheet.mask(m, LEAF_GOLD)
    sheet.mask(edge(m), RED)


def cypress(sheet, x, y, big):
    m = oval(sheet.h, x, y - 13 * big, 4.2 * big, 13 * big)
    sheet.mask(m, rgb("0E4A44"))
    stripes = ((1 << sheet.w + 4) - 1) // 15
    sheet.mask([row & stripes << (-j) % 4 for j, row in enumerate(m)], rgb("3AA07C"))
    sheet.rect(round(x) - 1, round(y) - 2, 2, 4, rgb("6A3A24"))


def shamsa(sheet, x, y, r):
    """The sun of the old books: gold rings with sixteen waves, and blue inside."""
    thick = 4 if r > 20 else 2
    steps = ((r, LEAF_GOLD), (r - thick, rgb("16246C")), (r * 0.76, LEAF_GOLD),
             (r * 0.76 - 1.5, rgb("A8341E")), (r * 0.76 - thick - 1.5, LEAF_GOLD),
             (r * 0.76 - thick - 3, rgb("1C3C8C")))
    masks = [blank(sheet.h) for _ in steps]
    for j in range(max(0, int(y - r - 1)), min(sheet.h, int(y + r + 2))):
        for i in range(max(0, int(x - r - 1)), min(sheet.w, int(x + r + 2))):
            dx, dy = i + 0.5 - x, j + 0.5 - y
            d = math.hypot(dx, dy) + 2 - abs(math.cos(8 * math.atan2(dy, dx))) * 2
            for m, (far, _colour) in zip(masks, steps):
                if d >= far:
                    break
                m[j] |= 1 << i
    sheet.light(halo(masks[0], sheet.w, lambda d: 0.7 * 0.84 ** d, 14, 5), LEAF_GOLD, 0.4)
    for m, (_far, colour) in zip(masks, steps):
        sheet.mask(m, colour)


def rays(sheet, x, y, r, share=1.0):
    """The rays around the sun; share: how many of them are painted already."""
    long = r + max(4, r * 0.18)
    cells = []
    for i in range(round(16 * share)):
        t = i * math.pi / 8 - math.pi / 2
        cells += [(int(x + math.cos(t) * q), int(y + math.sin(t) * q), 1, 1)
                  for q in range(int(r) - 1, int(long))]
        if r > 20:
            a, b = int(x + math.cos(t) * long), int(y + math.sin(t) * long)
            cells += [(a - 2, b, 4, 1), (a - 1, b - 1, 2, 3)]
    sheet.cells(cells, LEAF_GOLD)


def star(h, x, y, r):
    """The cells of a star with eight points."""
    n = max(1, round(r * 0.72))
    return join(box(h, x - n, y - n, 2 * n - 1, 2 * n - 1),
                [span(x - 1 - (round(r) - abs(j - y + 1)), x + round(r) - abs(j - y + 1))
                 if abs(j - y + 1) < r else 0 for j in range(h)])


def turtle(sheet, x, y, wide, tall, clip):
    """The island that sleeps. y: the sea; clip: where the picture is."""
    h, body, dark, pale = sheet.h, rgb("2E8C84"), rgb("1A5A60"), rgb("7AD0B4")
    shell = [row if j <= y else 0 for j, row in enumerate(oval(h, x, y, wide, tall))]
    sheet.mask(shell, body)
    lines, light = blank(h), blank(h)
    for j in range(max(0, y - tall), min(h, y + 1)):
        v = y - j
        q = v // 9 % 2 * 7
        for i in range(max(0, x - wide), min(sheet.w, x + wide + 1)):
            if min((i - x + q) % 14, 13 - (i - x + q) % 14) < 1 or v % 9 == 0:
                lines[j] |= 1 << i
            elif v % 9 > 6:
                light[j] |= 1 << i
    sheet.mask(both(shell, light), mix(body, pale, 0.7))
    sheet.mask(both(shell, lines), dark)
    sheet.mask(cut(shell, move(shell, 0, 1)), LEAF_GOLD)
    s = tall / 20
    sheet.rect(x - wide - 2, y - 2, 2 * wide + 4, 3, dark)
    sheet.rect(x - wide - 2, y - 3, 2 * wide + 4, 1, LEAF_GOLD)
    hx, hy = round(x + wide + 13 * s), round(y - 9 * s)
    skin, bright = rgb("4AA88C"), rgb("A8E8C8")
    neck = blank(h)
    for i in range(round(x + wide - 4 * s), hx):
        middle = hy + 5 * s - (i - hx) * 0.2
        for j in range(math.ceil(middle - 4 * s), math.ceil(middle + 4 * s)):
            if 0 <= j < h and i >= 0:
                neck[j] |= 1 << i
    head, foot = oval(h, hx, hy, 9 * s, 6.5 * s), oval(h, x + wide * 0.6, y + 1, 11 * s, 3.2 * s)
    for m, colour, rim in ((neck, skin, None), (head, rgb("5CBC9A"), LEAF_GOLD),
                           (foot, skin, bright)):
        m = both(m, clip)
        sheet.mask(m, colour)
        if rim:
            sheet.mask(cut(m, move(m, 0, 1)), rim)
    if s > 0.7:                                         # the eye is closed
        sheet.cells([(hx + 1, hy - 1, 5, 1), (hx + 2, hy, 3, 1), (hx + 3, hy + 4, 5, 1)],
                    rgb("0E3A44"))


def rukh(h, x, y, s, beat=0.0):
    """The Rukh with open wings, from the front: {name: mask}. beat: the wings, -1 up to 1 down."""
    parts = {name: blank(h) for name in ("body", "tip", "dark", "warm", "beak", "eye")}

    def dot(name, a, b, w, t):
        a, b, w, t = int(a), int(b), max(1, int(w)), max(1, int(t))
        for j in range(max(0, b), min(h, b + t)):
            bits = span(a, a + w)
            for m in parts.values():
                m[j] &= ~bits
            parts[name][j] |= bits
    for side in (-1, 1):
        for j in range(26):                             # three rows of feathers
            u = j / 25
            a = -0.95 + u * 1.45 + beat * 0.28
            long = (34 - abs(u - 0.35) * 22) * s
            x0, y0 = x + side * (3 + u * 3) * s, y + (u * 6 - 2) * s
            for q in range(int(long)):
                v = q / long
                dot("tip" if v > 0.82 else ("dark" if j % 3 == 0 else "body") if v > 0.45 else
                    "warm" if j % 2 else "body",
                    x0 + side * math.cos(a) * q, y0 + math.sin(a) * q + v * v * 7 * s, 2, 2)
    for i in range(int(26 * s)):
        v = i / (26 * s)
        half = (4.5 * math.sin(min(1, v * 1.15) * 3.0) + 1.2) * s
        dot("body" if i % 3 else "tip", x - half, y - 8 * s + i, 2 * half, 1)
    for k in range(-3, 4):
        for i in range(int((17 - abs(k) * 2) * s)):
            dot("dark" if k % 2 == 0 else "tip" if i % 6 > 3 else "body",
                x + k * (1 + i * 0.12) * s, y + 16 * s + i, 2, 1)
    head = disc(h, x, y - 11 * s, 4 * s)
    for m in parts.values():
        m[:] = cut(m, head)
    parts["tip"] = join(parts["tip"], head)
    dot("beak", x + 3 * s, y - 12 * s, 4 * s, 2 * s)
    dot("eye", x + s, y - 13 * s, 2 if s > 1 else 1, 2 if s > 1 else 1)
    for i in range(3):
        dot("beak", x - (2 + i) * s, y - (15 + i * 2) * s, 2, 3)
    return parts


FEATHERS = {"body": rgb("C0482C"), "tip": rgb("F4C258"), "dark": rgb("1E7A78"),
            "warm": mix(rgb("C0482C"), rgb("F4C258"), 0.3), "beak": rgb("C8502C"),
            "eye": rgb("1A1030")}


def glow(sheet, x, y, reach, a, clip=None, colour=rgb("FF9A3C")):
    masks = soft(sheet.w, sheet.h, x - reach, y - reach, x + reach, y + reach, lambda i, j: 0.8 * max(
        0.0, 1 - math.hypot(i - x, (j - y) * 1.15) / reach) ** 1.4, 4)
    sheet.light([both(m, clip) for m in masks] if clip else masks, colour, a)
