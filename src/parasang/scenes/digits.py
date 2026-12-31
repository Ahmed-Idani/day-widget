"""The time as a building: clay walls with a lit lane in every stroke. No UI imports.

Digits are 3×5 blocks. `k` is the size of a block in art pixels, so a digit is
3k wide and 5k high; everything else (the gap, the lane, the depth) follows.
"""
import random
from functools import lru_cache

from parasang.scenes.cells import blank, box, both, cut, grow, halo, join, move, span
from parasang.scenes.hours import WHITE, lamp, mix, rgb

BLOCKS = {
    "0": "111101101101111", "1": "110010010010111", "2": "111001111100111",
    "3": "111001011001111", "4": "101101111001001", "5": "111100111001111",
    "6": "111100111101111", "7": "111001001001001", "8": "111101111101111",
    "9": "111101111001111"}
LONGEST = 11                        # characters: 99999:59:59 is eleven years of focus
BEAM = rgb("2A120E")


def clean(text):
    """The digits and colons of a text. Nothing usable left: 0:00."""
    text = "".join(ch for ch in str(text) if ch in BLOCKS or ch == ":")[:LONGEST]
    return text if any(ch in BLOCKS for ch in text) else "0:00"


def gap(k):
    return (k + 1) // 2


def width(text, k):
    """In art pixels, without the depth (which is one gap more on the right)."""
    return sum((k if ch == ":" else 3 * k) + gap(k) for ch in text) - gap(k)


def fit(text, room_w, room_h):
    """The biggest block size for this room, at least 1. A short time gets the size of
    00:00, so the buildings don't jump when ten minutes are left."""
    if len(text) < 5:
        text = "00:00"
    k = max(1, room_h // 5)
    while k > 1 and width(text, k) + gap(k) > room_w:
        k -= 1
    return k


def lane_width(k):
    """How wide the light is: about 0.4 of a stroke, and in its middle."""
    n = max(1, int(k * 0.4 + 0.5))
    return min(k, n + (k - n) % 2)


def spots(text, x, k):
    """[(character, its left edge)] for a time that starts at x."""
    out = []
    for ch in text:
        out.append((ch, x))
        x += width(ch, k) + gap(k)
    return out


def shape(h, ch, x, y, k):
    """(walls, lane) of one character as masks."""
    walls, lane = blank(h), blank(h)
    n = lane_width(k)
    a = (k - n) // 2

    def fill(m, x0, y0, w, hh):
        bits = span(x0, x0 + w)
        for r in range(max(0, y0), min(h, y0 + hh)):
            m[r] |= bits

    if ch == ":":
        for r in (1, 3):
            fill(walls, x, y + r * k, k, k)
            fill(lane, x + a, y + r * k + a, n, n)
        return walls, lane
    on = [[b == "1" for b in BLOCKS[ch][r * 3:r * 3 + 3]] for r in range(5)]
    for r in range(5):
        for c in range(3):
            if not on[r][c]:
                continue
            x0, y0 = x + c * k, y + r * k
            fill(walls, x0, y0, k, k)
            right = c < 2 and on[r][c + 1]
            down = r < 4 and on[r + 1][c]
            fill(lane, x0 + a, y0 + a, n + (k if right else 0), n)
            fill(lane, x0 + a, y0 + a, n, n + (k if down else 0))
    return walls, lane


def shapes(h, text, x, y, k):
    """(walls, lane) of a whole time."""
    walls, lane = blank(h), blank(h)
    for ch, at in spots(text, x, k):
        one, light = shape(h, ch, at, y, k)
        walls, lane = join(walls, one), join(lane, light)
    return walls, lane


@lru_cache(maxsize=8)
def _worn(w, h):
    """(light spots, dark spots) of the clay."""
    r = random.Random(1)
    dots = [[r.random() for _ in range(w + 2)] for _ in range(h + 2)]
    light, dark = blank(h), blank(h)
    for y in range(h):
        a, b, c = dots[y], dots[y + 1], dots[y + 2]
        for x in range(w):
            v = (b[x + 1] * 4 + (a[x + 1] + b[x] + b[x + 2] + c[x + 1]) * 2) / 12
            if v > 0.6:
                light[y] |= 1 << x
            elif v < 0.4:
                dark[y] |= 1 << x
    return light, dark


def lane_colours(k, c, colour, light):
    """(the lane, its bright middle or None). A thin lane is bright all over."""
    colour = lamp(c, colour)
    bright = mix(colour, WHITE, 0.75)
    if lane_width(k) < 3:
        return mix(colour, bright, light), None
    return colour, mix(colour, bright, light)


def light_up(sheet, walls, lane, k, c, colour, light):
    """The line in every stroke shines, and a bit of it falls on the walls."""
    if k >= 6:
        near = grow(lane)
        sheet.mask(both(cut(near, lane), walls), colour, 0.45 * light)
        sheet.mask(both(cut(grow(near, True), near), walls), colour, 0.18 * light)
    body, middle = lane_colours(k, c, colour, light)
    sheet.mask(lane, body)
    if middle:
        sheet.mask(inside(lane), middle)


def carve(sheet, lane, colour):
    """The line is not lit: only a groove, so the digit is one solid shape."""
    sheet.mask(lane, colour)
    sheet.mask(cut(lane, move(lane, 0, -1)), mix(colour, rgb("FFC070"), 0.35))


def inside(m):
    """The mask without its border."""
    out = m
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        out = both(out, move(m, dx, dy))
    return out


def shine(sheet, text, i, x, y, k, colour, light=1.0, whole=False):
    """The light around character i, on the sky behind the time. light: 0..1.

    Every character lights its own piece of sky, up to the middle of the gaps.
    whole: together with its neighbours, so no edge is seen on a plain sky."""
    places = spots(text, x, k)
    ch, at = places[i]
    left = 0 if i == 0 else at - gap(k) // 2
    right = sheet.w if i == len(places) - 1 else places[i + 1][1] - gap(k) // 2
    walls, lane = shape(sheet.h, ch, at, y, k)
    own = span(left, right)
    if whole:
        for near, col in places[max(0, i - 1):i] + places[i + 1:i + 2]:
            more, light_too = shape(sheet.h, near, col, y, k)
            walls, lane = join(walls, more), join(lane, light_too)
    masks = halo(lane, sheet.w, lambda d: 0.55 * light * 2 ** (-(d / 7.0) ** 2), 13, 4)
    sheet.light([[r & own & ~wall for r, wall in zip(m, walls)] for m in masks], colour, 0.5)


def build(sheet, ch, x, y, k, c, colour, light=1.0):
    """One character of the time with its top left corner at x, y. c: the colours of the
    hour, colour: the light in the walls."""
    w, h = sheet.w, sheet.h
    walls, lane = shape(h, ch, x, y, k)
    wide, deep = width(ch, k), gap(k)
    top = cut(walls, move(walls, 0, 1))
    front = walls
    if k >= 4:                                          # battlements
        for q in range(1, 4 if k >= 6 else 2):
            first, last = (0, 3) if q < 3 else (1, 2)
            teeth = sum(span(x + i + first, x + i + last) for i in range(0, wide, 5))
            front = join(front, [r & teeth if i < y else 0
                                 for i, r in enumerate(move(top, 0, -q))])
    solid = blank(h)
    for i in range(1, deep + 1):
        solid = join(solid, move(front, i, -(i // 2 + i % 2)))

    sheet.mask(solid, c.side)
    sheet.mask(cut(cut(solid, move(solid, 0, 1)), front), c.edge, 0.4)
    sheet.mask(front, c.wall)
    if k >= 6:
        spots, holes = _worn(w, h)
        sheet.mask(both(front, spots), c.spots, 0.4)
        sheet.mask(both(front, holes), c.side, 0.4)
    sheet.mask(cut(front, move(front, 1, 0)), c.edge, 0.35)
    sheet.mask(cut(front, move(front, 0, 1)), c.edge, 0.6)
    sheet.mask(cut(front, move(front, 0, -1)), c.side, 0.8)
    light_up(sheet, walls, lane, k, c, colour, light)
    if k >= 7:
        _beams(sheet, walls, x, y, k, wide, c)


def _beams(sheet, walls, x, y, k, wide, c):
    """The wooden beams that stick out of clay walls."""
    wood, ends = [], []
    area = box(sheet.h, x, y, wide, 5 * k)
    for r in range(y + 3, min(sheet.h, y + 5 * k), max(5, k * 4 // 5)):
        if r < 0:
            continue
        row = walls[r] & area[r]
        left, right = row & ~(row << 1), row & ~(row >> 1)
        for col in range(max(0, x), x + wide):
            if left >> col & 1:
                wood.append((col - 2, r, 3, 1))
                ends.append((col - 2, r, 1, 1))
            if right >> col & 1:
                wood.append((col + 3, r - 1, 2, 1))
    sheet.cells(wood, BEAM)
    sheet.cells(ends, c.edge)
