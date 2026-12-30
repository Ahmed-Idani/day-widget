"""What grows in the forest: leaves, trunks, grass, and the digits as giant trees. No UI imports."""
import math
import random
from functools import lru_cache

from parasang.scenes import digits
from parasang.scenes.cells import below, blank, both, cut, dither_row, join, move, soft, span
from parasang.scenes.hours import mix


@lru_cache(maxsize=96)
def _bunch(r, kind):
    """One ragged ball of leaves, light from above left: [(row, all, shade, bright)], as bits
    with the middle of the ball at column 32."""
    out = []
    for y in range(-r - 1, r + 2):
        row = [0, 0, 0]
        for x in range(-r - 1, r + 2):
            a, b = x + 40 + kind * 3, y + 40 + kind * 5
            n = ((a * 7 + b * 13 + (a // 2) * (b // 2) * 5) % 11) / 11
            if math.hypot(x + .5, (y + .5) * 1.15) + n * 2.2 - 1 >= r:
                continue
            q, bit = x * 0.5 + y, 1 << (x + 32)
            row[0] |= bit
            if q > r * 0.25:
                row[1] |= bit
            elif q < -r * 0.55 and n > 0.35:
                row[2] |= bit
        out.append((y, *row))
    return out


class Leaves:
    """Bunches of leaves, one in front of the other, that are painted together."""

    def __init__(self, h):
        self.h = h
        self.all, self.shade, self.bright = blank(h), blank(h), blank(h)

    def add(self, x, y, r, kind=0):
        x, y, r = round(x) - 32, round(y), max(1, min(28, round(r)))
        for row, body, shade, bright in _bunch(r, kind % 4):
            j = y + row
            if 0 <= j < self.h:
                body, shade, bright = (v << x if x >= 0 else v >> -x
                                       for v in (body, shade, bright))
                self.all[j] |= body
                self.shade[j] = self.shade[j] & ~body | shade
                self.bright[j] = self.bright[j] & ~body | bright

    def paint(self, sheet, colours, a=1.0):
        """colours: (bright, middle, shade)"""
        sheet.mask(self.all, colours[1], a)
        sheet.mask(self.shade, colours[2], a)
        sheet.mask(self.bright, colours[0], a)


def trunks(sheet, c, foot, seed, sun, strength):
    """Trunks in the mist, one behind the other, and light that falls between them.
    sun: (x, y) of where the light comes from; strength 0..1."""
    w, h, r = sheet.w, sheet.h, random.Random(seed)
    fog, near = mix(c.sky[3], c.sky[2], c.stars), c.moss[1]
    for layer, (count, wide, k) in enumerate(((13, 4, 0.18), (8, 8, 0.5), (4, 13, 0.9))):
        colour = mix(fog, near, k)
        body, light = blank(h), blank(h)
        count = max(1, round(count * w / 180))
        for i in range(count):
            x = (i + r.uniform(0.1, 0.9)) * w / count
            half, lean = wide * r.uniform(0.7, 1.2) / 2, r.uniform(-0.04, 0.04)
            for y in range(min(h, foot + 8)):
                at = x + (y - foot) * lean
                wider = half + max(0, y - foot + 14) * 0.16
                body[y] |= span(round(at - wider), round(at + wider))
                light[y] |= span(round(at - wider), round(at - half * 0.56))
        sheet.mask(body, colour)
        sheet.mask(light, mix(colour, c.sky[5], 0.24))
        if layer == 1 and strength > 0.05:
            _shafts(sheet, c, foot, sun, strength)


def _shafts(sheet, c, foot, sun, strength):
    """Broad rays that fall away from the sun."""
    w, h = sheet.w, sheet.h
    x0, y0 = sun
    slope = (x0 / max(1, w) - 0.5) * 1.6
    slope = max(0.3, abs(slope)) * (1 if slope >= 0 else -1)
    masks = [blank(h) for _ in range(5)]
    for y in range(max(0, y0 - 30), min(h, foot + 2)):
        v = min(0.999, max(0.0, 1 - (y - y0) / 120)) * strength * 4
        first, row = round(x0 - (y - y0) * slope), 0
        for x in range(first % 33 - 33, w, 33):
            row |= span(x, x + 11)
        n = int(v)                          # weaker in steps, with a dithered seam between them
        part = (v - n) * 3
        dots = row & dither_row(part, y, w) if part < 1 else row
        masks[n][y] |= row & ~dots
        masks[n + 1][y] |= dots
    sheet.light(masks[1:], c.sky[5], 0.3)


def roof(sheet, c, seed):
    """The leaves over our heads, and darker ones in front of them."""
    w, h, r = sheet.w, sheet.h, random.Random(seed)
    big = min(1.0, max(0.4, h / 160))
    leaves = Leaves(h)
    for i in range(max(3, w // 6)):
        x = r.randrange(-6, w + 6)
        y = r.randrange(-8, 5) + abs(x - w / 2) ** 1.7 * 0.004
        leaves.add(x, y * big, r.randint(8, 14) * big, i)
    leaves.paint(sheet, c.leaf)
    dark = Leaves(h)
    for i in range(max(2, w // 7)):
        x = r.randrange(-6, w + 6)
        dark.add(x, (abs(x - w / 2) ** 1.8 * 0.002 - 4) * big, r.randint(6, 11) * big, i)
    sheet.mask(dark.all, c.moss[2])


def mist(sheet, y0, y1, colour, strength):
    """A quiet band behind the time: pale mist in the morning, deep shade in the evening."""
    levels, w, h = 5, sheet.w, sheet.h
    masks = [blank(h) for _ in range(levels)]
    for y in range(max(0, y0 - 26), min(h, y1)):
        v = min(1.0, (y - y0 + 26) / 26) * min(1.0, (y1 - y) / 6) * levels
        n = min(levels, int(v))
        dots = dither_row(v - n, y, w) if n < levels else 0
        if n:
            masks[n - 1][y] = (1 << w) - 1 & ~dots
        if dots:
            masks[n][y] = dots
    sheet.light(masks, colour, strength)


def shade(sheet, x, y, half, tall, colour, a):
    """A soft dark patch, so that a name can be read in front of the trees."""
    sheet.light(soft(sheet.w, sheet.h, x - half, y - tall, x + half, y + tall,
                     lambda i, j: 1.2 - 1.2 * math.hypot((i - x) / half, (j - y) / tall), 4),
                colour, a)


def hill(w, y, seed, amp=3.0, wave=23.0):
    """The height of the ground by column."""
    return [round(y + math.sin(x / wave + seed) * amp + math.sin(x / 7 + seed) * 0.6)
            for x in range(w)]


def meadow(sheet, line, colours, leaf=None, seed=5, grass=60):
    """Ground from line downwards. colours: (top, deep); leaf: the colours of the grass."""
    h = sheet.h
    top, deep = colours
    sheet.mask(below(h, line), top)
    for i in range(1, 4):                       # darker to the front, with a dithered seam
        edge = [y + 4 + i * 9 for y in line]
        body = below(h, edge)
        sheet.mask(body, mix(top, deep, i / 3))
        seam = cut(below(h, [y - 3 for y in edge]), body)
        sheet.mask([m & dither_row(0.5, y, sheet.w) for y, m in enumerate(seam)],
                   mix(top, deep, i / 3))
    if leaf is None:
        return
    crest = blank(h)
    for x, y in enumerate(line):
        if 0 <= y < h:
            crest[y] |= 1 << x
    sheet.mask(crest, mix(top, leaf[1], 0.9))
    r = random.Random(seed)
    blades = ([], [])
    for i in range(grass * sheet.w // 180):
        x, tall = r.randrange(sheet.w), r.randint(1, 4)
        blades[i % 3 == 0].append((x, line[x] - tall + 1, 1, tall))
    sheet.cells(blades[0], leaf[1])
    sheet.cells(blades[1], leaf[0])


def fern(sheet, c, x, y, s, flip=1):
    """Long leaves that come out of one place and bend down."""
    dark = mix(c.leaf[2], c.moss[2], 0.25)
    under, over = [], []
    for a in (0.35, 0.75, 1.15, 1.6, 2.1, 2.6):
        for i in range(int(13 * s)):
            v = i / (13 * s)
            at = round(x + math.cos(a) * i * flip), round(y - math.sin(a) * i + v * v * 6 * s)
            over.append((*at, 2, 1))
            if i % 2:
                under.append((at[0], at[1] + 1, 1, 1))
    sheet.cells(over, dark)
    sheet.cells(under, mix(dark, c.leaf[1], 0.7))


def _roots(h, walls, y, k):
    """Roots that hold the ground, under the lowest row of a digit."""
    out = blank(h)
    row = walls[y + 5 * k - 1] if 0 <= y + 5 * k - 1 < h else 0
    if not row:
        return out
    a, b = (row & -row).bit_length() - 1, row.bit_length()
    size = k / 10
    feet = [(a + size, -0.86), (b - 2 * size, 0.86)]
    if b - a > 1.5 * k:
        feet += [((a + b) / 2 - 3 * size, -0.35), ((a + b) / 2 + 3 * size, 0.35)]
    for q in range(round(0.9 * k)):
        if y + 5 * k + q < h:
            for at, slope in feet:
                half = max(0.5, (2.5 * size - q * 0.3))
                out[y + 5 * k + q] |= span(max(0, round(at + slope * q - half)),
                                           round(at + slope * q + half) + 1)
    return out


def tree(sheet, ch, x, y, k, c, colour, light):
    """One character of the time as a tree. light 0: the line is only a groove."""
    w, h = sheet.w, sheet.h
    walls, lane = digits.shape(h, ch, x, y, k)
    body = walls
    if ch != ":" and k >= 4:
        body = join(walls, _roots(h, walls, y, k))
    deep = blank(h)
    for i in range(1, max(1, round(k * 0.3)) + 1):
        deep = join(deep, move(body, i, -(i // 3)))
    sheet.mask(deep, c.side)
    sheet.mask(body, c.wall)
    if k >= 6:                                              # the bark
        lines = ((1 << w + 4) - 1) // 15
        for shift, tone in ((0, mix(c.wall, c.dark_bark, 0.8)), (1, mix(c.wall, c.mid, 0.7))):
            sheet.mask([row & lines << (round(math.sin(j / 5 + x) * 1.2) + shift) % 4
                        for j, row in enumerate(body)], tone)
    sheet.mask(cut(body, move(body, 1, 0)), mix(c.wall, c.edge, 0.55))
    sheet.mask(cut(body, move(body, -1, 0)), c.dark_bark)
    sheet.mask(cut(body, move(body, 0, -1)), mix(c.wall, c.dark_bark, 0.7))
    if light:
        digits.light_up(sheet, walls, lane, k, c, colour, light)
    else:
        digits.carve(sheet, lane, c.groove)
    _moss(sheet, c, ch, x, y, k, walls, lane)


def _moss(sheet, c, ch, x, y, k, walls, lane):
    """Leaves on top, moss on the lower branches, and creepers. Never over the line."""
    h, r = sheet.h, random.Random(x * 7 + ord(ch))
    top = cut(walls, move(walls, 0, 1))
    first = top[y] if 0 <= y < h and ch != ":" else 0
    green, bright = blank(h), blank(h)

    def hang(col, row, long, every):
        for j in range(long):
            at = col + (int(math.sin(j / 3) * 1.2) if every else 0)
            if row + j < h and not lane[row + j] >> at & 1:
                (bright if every and j % 3 == 0 else green)[row + j] |= 1 << at

    if k >= 5:
        for row in range(max(1, y + 1), min(h - 2, y + 5 * k)):
            bits = top[row]
            green[row - 1] |= bits
            green[row] |= bits
            for col in range(x, x + 3 * k):
                if bits >> col & 1:
                    if col * 3 % 5 < 2:
                        bright[row - 1] |= 1 << col
                    if col % 6 == 0:
                        hang(col, row + 1, 2 + col % 4, False)
        for col in r.sample(range(x, x + 3 * k), 3):
            if first >> col & 1:
                hang(col, y, r.randint(k // 2, k * 5 // 4), True)
    sheet.mask(cut(green, bright), c.leaf[1])
    sheet.mask(both(bright, [(1 << sheet.w) - 1] * h), c.leaf[0])
    if first:
        crown, size = Leaves(h), k / 10
        for col in range(x, x + 3 * k):
            if first >> col & 1 and (col - x) % max(2, k // 2) == max(2, k // 2) // 2:
                crown.add(col, y - (4 + col * 7 % 3) * size, (5 + col * 5 % 3) * size, col)
        crown.paint(sheet, c.leaf)
