"""Sky and sand: everything in the picture that stands still. No UI imports.

All shapes come from fixed seeds, so the same size and hour give the same picture.
"""
import math
import random

from parasang.art import pixel
from parasang.scenes.cells import blank, both, below, cut, disc, dither_row, halo, join, soft, span
from parasang.scenes.hours import AMBER, mix, rgb

def bands(sheet, colours, y0, y1):
    """Bands of colour from y0 down to y1 with a dithered seam, like a picture with few colours."""
    w, h, seams = sheet.w, sheet.h, len(colours) - 1
    plain = [blank(h) for _ in colours]
    dots = [blank(h) for _ in colours]
    for y in range(max(0, y0), min(h, y1)):
        v = min(0.9999, (y - y0) / max(1, y1 - y0)) * seams
        i = int(v)
        part = max(0.0, (v - i - 0.35) / 0.65)
        near, far = (i, i + 1) if part <= 0.5 else (i + 1, i)
        plain[near][y] = (1 << w) - 1
        seam = dither_row(part, y, w)
        dots[far][y] = seam if far == i + 1 else ~seam & (1 << w) - 1
    for masks in (plain, dots):
        for m, colour in zip(masks, colours):
            sheet.mask(m, colour)


def sky(sheet, c, y1):
    bands(sheet, c.sky, 0, y1)


def stars(sheet, c, y1, seed=5):
    if c.stars <= 0:
        return
    r = random.Random(seed)
    hues = (rgb("FFF3DC"), rgb("CFE0FF"), rgb("FFD9C0"))
    found = {}
    count = int(sheet.w * y1 / 170)
    for i in range(count):
        x, y = r.randrange(sheet.w), int(r.random() ** 1.4 * y1)
        bright, hue, big = r.choice((0.25, 0.35, 0.5, 0.9)), r.randrange(3), r.random() < 0.4
        if i >= count * (0.25 + 0.75 * c.stars):    # fewer of them in twilight
            continue
        found.setdefault((hue, bright), []).append((x, y, 1, 1))
        if bright > 0.8 and big:
            found.setdefault((hue, 0.27), []).extend(
                ((x - 1, y, 1, 1), (x + 1, y, 1, 1), (x, y - 1, 1, 1), (x, y + 1, 1, 1)))
    strength = min(1.0, 0.35 + c.stars)
    for (hue, bright), cells in sorted(found.items()):
        sheet.cells(cells, hues[hue], bright * strength)


def _glow(sheet, cx, cy, r, colour, a, levels):
    far = r * 2.8
    sheet.light(soft(sheet.w, sheet.h, cx - far, cy - far, cx + far, cy + far,
                     lambda x, y: 0.62 * math.exp(-0.588 * ((x + .5 - cx) ** 2 + (y + .5 - cy) ** 2)
                                                  / (r * r)) - 0.02, levels), colour, a)


def moon(sheet, c, x, y, r):
    face, shade = c.moon
    _glow(sheet, x, y, r, face, 0.26, 5)
    m = disc(sheet.h, x, y, r)
    sheet.mask(m, face)
    sheet.mask(cut(m, disc(sheet.h, x - r * 0.35, y - r * 0.21, r * 1.02)), shade)
    dots = random.Random(11)
    craters = blank(sheet.h)
    for _ in range(int(r * 0.8)):
        a, d = dots.random() * 6.3, dots.random() * r * 0.6
        craters = join(craters, disc(sheet.h, x + math.cos(a) * d, y + math.sin(a) * d,
                                     dots.choice((1, 1, 2))))
    sheet.mask(both(craters, m), shade, 0.55)


def sun(sheet, c, x, y, r):
    face = mix(rgb("FFFBE4"), rgb("FFC88A"), min(1.0, max(0.0, abs(c.hour - 12.4) - 3.6) / 2))
    _glow(sheet, x, y, r, face, 0.5, 6)
    sheet.mask(disc(sheet.h, x, y, r), face)


def in_the_sky(t, lay, size):
    """(x, y, r) of a sun or moon that is t (0..1) of its way over the sky, from left to
    right as seen when looking south. It keeps away from the name; the digits stand in front."""
    r = max(3, min(14, round(lay.w * size)))
    under = lay.name_y + lay.name_h + r + 7 if lay.name else r + 6
    y = max(round(lay.h * 0.16), under)
    if lay.name and lay.name_y > 2 * r + 12:            # a tall card: above the name
        y = min(round(lay.h * 0.16), lay.name_y - r - 6)
    if y + r > lay.top - 6:                 # no room between the name and the digits
        late, y = t >= 0.5, r + 4           # beside it: on the left first, then on the right
        x = lay.w * ((0.82 if late else 0.12) + 0.06 * t)
        if lay.name:
            half = (pixel.text_size(lay.name, lay.name_k)[0] + 1) // 2 + r + 4
            x = min(max(x, lay.w / 2 + half), lay.w - 2) if late else \
                max(min(x, lay.w / 2 - half), 2)
    else:
        x = lay.w * (0.14 + 0.72 * t)
    y += (lay.horizon - y) * abs(2 * t - 1) ** 12
    return round(x), round(y), r


def ridge(w, seed, base, amp, wave):
    """Dune crests with a long back and a short steep face: (height by column, peaks)."""
    r = random.Random(seed)
    y = [base + 1.5] * w
    x = -r.random() * wave
    peaks = []
    while x < w + wave:
        long = wave * r.uniform(0.7, 1.35)
        tall = amp * r.uniform(0.55, 1.1)
        p, end = x + long * r.uniform(0.55, 0.68), x + long * 1.05
        for col in range(max(0, math.ceil(x)), min(w, math.floor(end) + 1)):
            if col < p:
                up = (col - x) / (p - x)
                v = up * up * (3 - 2 * up)
            else:
                v = max(0.0, (end - col) / (end - p)) ** 1.5
            y[col] = min(y[col], base - tall * v)
        peaks.append((p, base - tall, end))
        x += long * r.uniform(0.62, 0.9)
    return y, peaks


def dunes(sheet, seed, base, amp, wave, lit, shade, rim=None, bottom=None, highest=None):
    """One line of dunes, down to the bottom. Returns the height of the sand by column.

    highest: no sand above this row, so it does not bury the digits."""
    w, h = sheet.w, sheet.h
    line, peaks = ridge(w, seed, base, amp, wave)
    line = [round(y) if highest is None else max(highest, round(y)) for y in line]
    body = below(h, line, bottom)
    dark = blank(h)
    long = max(6, amp * 2.4)
    for n, (p, top, end) in enumerate(peaks):       # the side the wind does not reach
        for y in range(max(0, math.ceil(top)), min(h, int(top + long * 1.6) + 1)):
            d = y - top
            edge = p + math.sin(d / long * 4 + n) * amp * 0.22 + d * 0.35
            far = p + (end - p) * min(1.0, d / max(1, amp)) ** 0.8 + d * 1.1
            dark[y] |= dither_row(1.25 - d / (long * 1.6), y, w) & span(math.ceil(edge),
                                                                        math.ceil(far))
    dark = both(dark, body)
    sheet.mask(body, lit)
    sheet.mask(dark, shade)
    if rim is not None:
        crest = blank(h)
        for x, y in enumerate(line):
            if 0 <= y < h:
                crest[y] |= 1 << x
        sheet.mask(cut(crest, dark), rim, 0.55)
    return line


def heaps(sheet, spots, y, lit, shade, keep=None):
    """Sand blown against the walls. spots: (x, half width, height); keep: cells it must not cover."""
    h = sheet.h
    for x, half, tall in spots:
        body, dark = blank(h), blank(h)
        for col in range(max(0, math.ceil(x - half)), min(sheet.w, math.ceil(x + half))):
            top = math.ceil(y - tall * max(0.0, 1 - abs(col - x) / half) ** 1.4)
            for row in range(max(0, top), min(h, y + 6)):
                body[row] |= 1 << col
                if col - x > half * 0.12 + (row - y) * 0.3:
                    dark[row] |= 1 << col
        if keep is not None:
            body, dark = cut(body, keep), cut(dark, keep)
        sheet.mask(body, lit)
        sheet.mask(dark, shade)


def shine(sheet, x, y, half, tall, colour, strength, keep):
    """Light from the digits on the sand in front of them. keep: cells that get none of it."""
    masks = soft(sheet.w, sheet.h, x - half, y - tall, x + half, y + tall,
                 lambda i, j: (1 - abs(i - x) / half) * (1 - abs(j - y) / tall) * strength, 4)
    sheet.light([cut(m, keep) for m in masks], colour, 0.6)


def lantern(sheet, x, y, reach=30, strength=0.8, colour=rgb("FFA256")):
    sheet.light(soft(sheet.w, sheet.h, x - reach, y - reach, x + reach, y + reach,
                     lambda i, j: max(0.0, 1 - math.hypot(i - x, (j - y) * 1.1) / reach) ** 1.6
                     * strength, 5), colour, 0.8)


def ripples(y0, y1, w, seed=4):
    """Short lines the wind draws in the sand: [(x, y, width)], x can wrap around w."""
    r = random.Random(seed)
    out = []
    for y in range(y0, y1, 3):
        x = r.randrange(9)
        while x < w:
            long = r.randint(3, 11)
            if r.random() < 0.45:
                out.append((x, y, long))
            x += long + r.randint(4, 16)
    return out


def tower(sheet, c, x, y, w, tall, on=True):
    """A tower of clay with a row of windows, its foot at y."""
    lines = []
    for j in range(tall):
        wide = w - int(2 * (1 - j / tall))
        lines.append((x + (w - wide) // 2, y - tall + j, wide))
    sheet.cells([(x0 + wide, row - 1, 3, 1) for x0, row, wide in lines], c.side)
    sheet.cells([(x0, row, wide, 1) for x0, row, wide in lines], c.wall)
    sheet.cells([(x0, row, 1, 1) for x0, row, _wide in lines], c.edge, 0.6)
    sheet.cells([(x + q, y - tall - 2, 1, 2) for q in range(0, w, 3)], c.wall)
    windows = [(x + w // 2 - 1, row, 2, 3) for row in range(y - tall + 5, y - 3, 8)]
    if on:
        m = blank(sheet.h)
        for wx, wy, ww, wh in windows:
            for row in range(max(0, wy), min(sheet.h, wy + wh)):
                m[row] |= span(wx, wx + ww)
        sheet.light(halo(m, sheet.w, lambda d: 0.75 * 0.8 ** d, 7, 5), AMBER, 0.7)
    sheet.cells(windows, rgb("FFF3C8") if on else AMBER)


def pool_rows(w, y0, y1, half):
    """[(y, half the width of the water)] of an oval pool."""
    deep = y0 + (y1 - y0) * 0.45
    out = []
    for y in range(y0, y1):
        wide = int(half * math.sqrt(max(0.0, 1 - ((y - deep) / ((y1 - y0) * 0.56)) ** 2)))
        if wide > 0:
            out.append((y, min(wide, w // 2)))
    return out


_DEEP = rgb("0C3A4A")


def _above(y, y0):
    """The row that the water in row y shows."""
    return max(0, y0 - int((y - y0) * 1.45) - 1)


def pool(sheet, c, y0, y1, half):
    """Still water with the colours of the sky above it."""
    water, middle = {}, sheet.w // 2
    for y, wide in pool_rows(sheet.w, y0, min(y1, sheet.h), half):
        part = min(5, max(0, _above(y, y0) * 6 // max(1, y0)))
        water.setdefault(part, blank(sheet.h))[y] = span(middle - wide, middle + wide)
    for part, m in sorted(water.items()):
        sheet.mask(m, mix(c.sky[part], _DEEP, 0.45))


def mirror(sheet, c, masks, y0, y1, half, colour):
    """What the pool shows of the digits. masks: their (walls, lane)."""
    middle, dim, light = sheet.w // 2, blank(sheet.h), blank(sheet.h)
    glints, lines = random.Random(4), []
    for y, wide in pool_rows(sheet.w, y0, min(y1, sheet.h), half):
        sway = round(math.sin(y * 1.3) * 1.4 * (y - y0) / 12)
        inside = span(middle - wide, middle + wide)
        for source, out in zip(masks, (dim, light)):
            row = source[_above(y, y0)]
            out[y] = (row << sway if sway >= 0 else row >> -sway) & inside
        if (y - y0) % 5 == 0:
            for _ in range(4):
                x = glints.randrange(middle - wide, max(middle - wide + 1, middle + wide - 14))
                lines.append((x, y, min(middle + wide - x, glints.randint(5, 14)), 1))
    sheet.mask(dim, mix(c.wall, _DEEP, 0.4), 0.8)
    sheet.mask(light, mix(colour, _DEEP, 0.25), 0.8)
    sheet.cells(lines, mix(colour, (1, 1, 1), 0.6), 0.28)
