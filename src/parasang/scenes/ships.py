"""What swims on the sea: the great ship that carries the time, boats, fish. No UI imports."""
import math
from functools import lru_cache

from parasang.scenes import digits
from parasang.scenes.cells import blank, both, cut, halo, join, move, span
from parasang.scenes.figures import sprite
from parasang.scenes.hours import AMBER, WHITE, lit, mix, rgb

FISH = ("..w...", ".wBBw.", "BBBBBw", "..w...")
SKIPPER = ("....ttt...", "...ttttt..", "...ttttt..", "..tttff...", "..t.fff...", "..tccccc..",
           ".cccccccc.", ".ccdccccc.")


# ───────────────────────── the great ship: the time is its sails ─────────────────────────

def sail(sheet, ch, x, y, k, c, colour, light):
    """One character as a sail of plaited mats. light 0: the line in it is not lit."""
    h = sheet.h
    walls, lane = digits.shape(h, ch, x, y, k)
    sheet.mask(cut(join(move(walls, 1, 0), move(walls, 2, 1)), walls), c.side)
    sheet.mask(walls, c.wall)
    full = span(max(0, x), x + digits.width(ch, k))
    if k >= 6:
        weave = [sum(1 << i for i in range(max(0, x), x + digits.width(ch, k)) if (i + r) % 4 == 0)
                 for r in range(4)]
        sheet.mask([w & weave[(r - y) % 4] for r, w in enumerate(walls)], mix(c.wall, c.mid, 0.6))
        rods = [w & full if (r - y) % 5 == 0 else 0 for r, w in enumerate(walls)]
        sheet.mask([w & full if (r - y) % 5 == 1 else 0 for r, w in enumerate(walls)],
                   mix(c.wall, c.edge, 0.22))
        sheet.mask(rods, mix(c.wall, c.side, 0.75))
        ends = join(move(rods, 1, 0), move(rods, -1, 0))        # bamboo, a bit longer than the mat
        sheet.mask(cut(ends, walls), c.wood)
    sheet.mask(cut(walls, move(walls, 1, 0)), mix(c.wall, c.edge, 0.45))
    sheet.mask(cut(walls, move(walls, 0, 1)), mix(c.wall, c.edge, 0.9))
    if light:
        digits.light_up(sheet, walls, lane, k, c, colour, light)
    else:
        digits.carve(sheet, lane, c.groove)


def masts(text, x, k):
    """The column of the mast behind every digit."""
    return [at + 3 * k // 2 for ch, at in digits.spots(text, x, k) if ch != ":"]


def _line(x0, y0, x1, y1):
    n = int(max(abs(x1 - x0), abs(y1 - y0), 1))
    return [(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), 1, 1)
            for i in range(n + 1)]


def rig(sheet, c, text, x, y, k, wide, deck):
    """Masts and ropes, behind the sails."""
    up = _above(k)
    found = masts(text, x, k)
    ropes = _line(found[0], y - up + 2, x - k + 1, deck - k + 2) + \
        _line(found[-1], y - up + 2, x + wide + k - 1, deck - k + 3)
    sheet.cells(ropes, mix(c.wood, c.sky[3], 0.2))
    sheet.cells([(m - 1, y - up, 2, deck - y + up) for m in found], c.wood)
    sheet.cells([(m - 1, y - up, 1, 1) for m in found], c.edge)


def pennants(sheet, c, text, x, y, k, pose):
    """The little flags on the masts, which move in the wind."""
    top, long = y - _above(k), max(3, round(0.7 * k))
    for m in masts(text, x, k):
        sheet.cells([(m - 1 - n, top + i + (pose if i else 0), n, 1)
                     for i, n in enumerate((long, long - 2, max(1, long - 4)))], c.flag)


def _above(k):
    """How high the masts are above the sails."""
    return max(3, round(0.9 * k))


def hull_masks(h, x, wide, deck, sea, k):
    """(hull, the row of windows) of the great ship."""
    left, right = x - round(1.2 * k), x + wide + round(1.2 * k)
    hull, windows = blank(h), blank(h)
    for y in range(max(0, deck), min(h, sea + 1)):
        lean = int((y - deck) * 0.7 + 0.5)
        hull[y] = span(left + lean, right - lean)
    stern, bow = round(0.8 * k), round(0.5 * k)
    for y in range(max(0, deck - stern), min(h, deck)):
        hull[y] |= span(left - 1, left + round(1.3 * k))
    for y in range(max(0, deck - bow), min(h, deck)):
        hull[y] |= span(right - round(1.1 * k), right + 1)
    if k >= 5:
        row = deck + round(0.6 * k)
        for y in (row, row + 1):
            if 0 <= y < h:
                windows[y] = sum(span(q, q + 3) for q in range(left + round(1.6 * k), right - k - 4, 9))
        for y in (deck - round(0.5 * k), deck - round(0.5 * k) + 1):
            if 0 <= y < h:
                windows[y] |= span(left + 3, left + 5) | span(left + 8, left + 10)
    return hull, windows


def hull(sheet, c, x, wide, deck, sea, k, colour, light):
    m, windows = hull_masks(sheet.h, x, wide, deck, sea, k)
    sheet.mask(m, mix(c.wood, c.side, 0.35))
    sheet.mask([r if (y - deck) % 4 == 3 else 0 for y, r in enumerate(m)], c.wood)
    if k >= 5:
        sheet.mask([r if y - deck in (2, 3) else 0 for y, r in enumerate(m)], c.stripe)
    sheet.mask(cut(m, move(m, 0, 1)), mix(c.wood, c.edge, 0.85))
    sheet.light([both(g, m) for g in _glow(windows, sheet.w, 3, 0.5 * light)], colour, 0.6)
    sheet.mask(windows, mix(c.wood, mix(colour, WHITE, 0.45), 0.4 + 0.6 * light))


def _glow(m, w, rings, a):
    return halo(m, w, lambda d: a * 0.7 ** d, rings, 4)


# ───────────────────────── small boats ─────────────────────────

@lru_cache(maxsize=16)
def _dhow(s):
    """A wooden boat with one big slanted sail, as rows of letters; s: its size.
    Returns (rows, columns left of its middle, rows above the water)."""
    left, high = math.ceil(27 * s), math.ceil(58 * s)
    lines = []
    for j in range(high):
        row, y = [], (j + 0.5 - high) / s
        for i in range(2 * left):
            x = (i + 0.5 - left) / s
            ch = "."
            top = -7 - (x / 24) ** 2 * 7 * (1.15 if x > 0 else 0.75)
            if top < y < 0 and abs(x) < 25 + y:
                ch = "r" if int(x + y * 0.3) % 6 == 0 else "h"
                if abs(y + 4) < 0.6:
                    ch = "p"
                if y < top + 1.6:
                    ch = "t"
            if abs(x + y * 0.05) < 1 and -52 < y < -6:
                ch = "m"
            u = min(1.0, max(0.0, (y + 56) / 46))
            west, east = 2 - u * 20, 4 + math.sin(u * 2.6) * 17 + u * 3
            if -56 + abs(x - 6) * 0.25 < y < -11 and west < x < east:
                ch = "S" if x < west + 7 + u * 7 or int(y + x * 0.25) % 11 == 0 else "s"
                if -24 < y < -20:
                    ch = "R"
            row.append(ch)
        lines.append(row)
    for i in range(int(60 * s)):                        # the yard the sail hangs on
        v = i / (60 * s)
        col, line = left + int((-20 + 34 * v) * s), high + int((-12 - 47 * v) * s)
        if 0 <= line < high and 0 <= col < 2 * left:
            lines[line][col] = "m"
    return tuple("".join(r) for r in lines), left, high


def boat(sheet, c, x, y, s=0.62, skipper=True, lamp=True):
    """A boat with its middle at x and the water at y."""
    lines, left, high = _dhow(s)
    sail_, shade = c.look["canvas"]
    sprite(sheet, lines, x - left, y - high, {
        "h": lit(c, rgb("5A2E28")), "r": lit(c, rgb("3A1C18")), "p": lit(c, rgb("9A5630")),
        "t": lit(c, rgb("D08848")), "m": lit(c, rgb("5E3628")), "s": sail_, "S": shade,
        "R": lit(c, rgb("C85034"))})
    if skipper:
        sprite(sheet, SKIPPER, x - round(15 * s) - 4, y - round(7 * s) - 7,
               {"c": c.robe, "d": c.fold, "t": c.turban, "f": c.skin})
    if lamp:                                            # at the front
        at, up = x + round(20 * s), y - round(12 * s)
        sheet.rect(at, up, 1, round(5 * s) + 2, lit(c, rgb("5E3628")))
        sheet.rect(at - 1, up - 2, 2, 2, rgb("FFF0B8"))


def reach(s):
    """Half the width of a boat."""
    return _dhow(s)[1]


def in_the_water(sheet, c, x, y, s, wake=0):
    """The water in front of a boat, and the wake behind it. wake: 1 to 4 while it sails."""
    tint, _deep, foam, _rim = c.look["water"]
    half = round(30 * s)
    line = [y + round(math.sin(i / 5) * 0.7) for i in range(x - half, x + half)]
    sheet.cells([(x - half + i, top + 1, 1, max(0, y + 4 - top)) for i, top in enumerate(line)],
                tint, 0.8)
    sheet.cells(_runs(x - half, line), foam, 0.75)
    if wake:
        for i in range(3):
            sheet.rect(x - round(34 * s) - i * 9 - wake, y + 1 + i, 6 - i, 1, foam, 0.55 - 0.12 * i)


def _runs(x, line):
    """The line as rectangles, one for every piece at the same height."""
    out, start = [], 0
    for i in range(1, len(line) + 1):
        if i == len(line) or line[i] != line[start]:
            out.append((x + start, line[start], i - start, 1))
            start = i
    return out


def canoe(sheet, c, x, y, s):
    """Somebody comes in a little boat with a lamp. Returns the cells of the lamp."""
    wide, up = max(4, int(22 * s)), max(3, round(14 * s))
    wood = lit(c, rgb("C8823C"))
    for j in range(3):
        sheet.rect(x - wide + j, y + j - 2, 2 * (wide - j), 1, wood if not j else mix(wood, (0, 0, 0), 0.5))
    sheet.rect(x - wide // 2, y - 5, 2, 1, c.turban)
    sheet.rect(x - wide // 2, y - 4, 2, 2, mix(c.robe, rgb("C07A5E"), 0.5))
    sheet.rect(x, y - up, 1, up - 2, lit(c, rgb("5A3A2C")))
    sheet.cells([(x - 2, y + 3, 6, 1), (x - 1, y + 5, 4, 1)], rgb("FFC070"), 0.5)
    return x, y - up


def fish(sheet, c, x, y):
    """Two flying fish."""
    body, wing = mix(c.look["water"][0], rgb("8AC8D8"), 0.7), c.look["water"][2]
    sprite(sheet, FISH, x, y, {"B": body, "w": wing})
    sprite(sheet, FISH, x + 11, y - 5, {"B": body, "w": wing})


# ───────────────────────── the rare sight: the ship of lights ─────────────────────────

_MASTS = ((62, 34), (80, 46), (99, 52), (117, 42), (131, 28))   # column, height


def ship_of_lights(h, x, sea, f):
    """[(what, mask)] of the ship in the distance; x: its middle, f: its size."""
    def at(col):
        return round(x + (col - 95) * f)
    out = {name: blank(h) for name in ("sail", "rod", "wood", "flag", "lamp")}

    def put(name, x0, y, n):
        if 0 <= y < h:
            out[name][y] |= span(x0, x0 + max(1, n))
    tops = [(46, 15)]
    for col, tall in _MASTS:
        for y in range(sea - round((14 + tall) * f), sea - round(10 * f)):
            put("wood", at(col), y, 1)
        q = max(2, round(tall * 0.68 * f))
        for j in range(q):                              # one leaning sail with bamboo sticks
            v = j / q
            a, b = col - 3 - v * 1.5, col + 4 + math.sin(min(1, v * 1.1) * 2.4) * 5
            y = sea - round(19 * f) - q + j + int((1 - v) * 3 * f)
            put("rod" if j % 5 == 0 else "sail", at(a), y, at(b) - at(a))
        put("flag", at(col - 3), sea - round((12 + tall) * f) - 1, round(3 * f))
        put("flag", at(col - 3), sea - round((12 + tall) * f), round(3 * f))
        tops.append((col, 12 + tall))
    tops.append((144, 15))
    for (xa, ya), (xb, yb) in zip(tops, tops[1:]):      # strings of lamps from mast to mast
        n = max(3, int(math.hypot(xb - xa, yb - ya) * f / 4))
        for i in range(n + 1):
            v = i / n
            put("lamp", at(xa + (xb - xa) * v),
                sea - round((ya + (yb - ya) * v - math.sin(v * math.pi) * 4) * f), 1)
    for y in range(sea - round(13 * f), sea):
        q = (y - sea + 13 * f) * 0.8
        left = at(45) + round(q)
        put("wood" if (y - sea) % 4 else "rod", left, y, 2 * x - 2 * left)
    for y in range(sea - round(17 * f), sea - round(13 * f)):
        put("wood", at(45), y, round(12 * f))
        put("wood", at(134), y, round(11 * f))
    step = max(3, round(4 * f))
    for i, col in enumerate(range(at(54), at(138), step)):
        put("lamp", col, sea - round(10 * f), 1)
        put("lamp", col + step // 2, sea - round(6 * f), 1)
    for col in range(at(48), at(142), step + 2):
        put("lamp", col, sea - round(14 * f), 1)
    out["lamp"] = [r if 0 <= y < sea else 0 for y, r in enumerate(out["lamp"])]
    return out


LIGHTS = {"sail": rgb("7A3A30"), "rod": rgb("2A1420"), "wood": rgb("2E181A"), "flag": rgb("E0603A"),
          "lamp": mix(AMBER, WHITE, 0.6)}
