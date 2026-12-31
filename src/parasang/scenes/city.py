"""What Night Rain draws with: towers with windows, rain, wet streets, the man, his room
and the black cat with the white tip on its tail. No UI imports."""
import math
import random

from parasang.scenes import digits
from parasang.scenes.cells import blank, both, box, cut, dither_row, join, move, soft, span
from parasang.scenes.figures import rows, sprite
from parasang.scenes.hours import mix, rgb
from parasang.scenes.land import bands

RED, WARM, SCREEN = rgb("D2222E"), rgb("FFD684"), rgb("7CBCFF")
LAMP, BLACK, WHITE = rgb("FFC070"), rgb("05060A"), rgb("F0ECE4")

# ───────── the cat, black, with a white tip on its tail ─────────
CAT_BACK = rows("""
...#.......#.....
...##.....##.....
...###...###.....
...#########.....
..###########....
..###########....
..###########....
..###########....
...#########.....
....#######......
....#######......
...#########.....
..###########....
..###########....
.#############...
.#############...
###############..
###############..
###############..
###############..
.#############...
""")
CAT_SMALL = rows("""
...#...#.
...##.##.
...#####.
...#e#e#.
...#####.
....###..
...####..
..#####..
.######..
.######..
.######..
.#######.
""")
CAT_SMALL_BACK = rows("""
.#...#...
.##.##...
.#####...
.#####...
.#####...
..###....
.#####...
.#####...
#######..
#######..
#######..
#######..
.#####...
""")
_WALK = """
w............#.#.
#............###.
#...........####.
##..........#e##.
.#..........####.
.##############..
..###########....
..###########....
..##########.....
"""
CAT_WALKS = [rows(_WALK + legs) for legs in ("""
..##.....###.....
..#.#....#.#.....
.#..#....#.#.....
.#..#...#..#.....
""", """
..##.....###.....
..##......##.....
..##......##.....
..#.#.....#.#....
""")]
CAT_SLEEPS = rows("""
...........#..#.
....######.####.
..#############.
.##############.
################
################
.####wwwww#####.
""")

# ───────── the man: curly hair, short beard, glasses, grey pullover, red scarf ─────────
MAN = {"H": rgb("15131A"), "K": rgb("2A2630"), "F": rgb("9A6E56"), "D": rgb("5E3F38"),
       "G": rgb("C8E4FF"), "B": rgb("1E1A20"), "R": RED, "r": rgb("7E1220"), "S": rgb("3A424E"),
       "s": rgb("20262F"), "c": rgb("2A2E38"), "d": rgb("14161D"), "p": rgb("0C0E14")}
AT_DESK = rows("""
.............KHHKH..........
...........HHHKHHHHH........
..........HHKHHHHKHHH.......
..........HHHHHKHHHHHH......
..........FFHHHHHHHKHH......
..........FFFHHKHHHHHH......
.........FFFFHHFDHHHKH......
.........FGGFHHFDHHHH.......
.........FGGFFFFDHHHH.......
........FFFFFFBFDHHH........
.........FFFFBBDDHH.........
.........BBBBBBDDD..........
..........BBBBBDDD..........
...........BBRRRRRRR........
...........RRRRRRRRRR.......
..........RRRRRRRRRrSS......
..........SRRRRRRrrSSSSS....
.........SSSRRrrSSSSSSSSS...
........SSSSRRrSSSSSSSSSSS..
........SSSSRRrSSSSSSSSSSs..
.......SSSSSRRrSSSSSSSSSSss.
.......SSSSSRRrSSSSSSSSSSss.
.......SSSSSSSSSSsSSSSSSSss.
......SSSSSSSSSSsSSSSSSSSsss
.....SSSSSSSSSSssSSSSSSSSsss
...SSSSSSSSSSSss.SSSSSSSSsss
.FFSSSSSSSSSss...SSSSSSSssss
FFFFSSSSSSss.....SSSSSSSssss
................SSSSSSSSssss
................SSSSSSSSssss
""")
UMBRELLA = rows("""
.........p.........
.......RRRRR.......
.....RRRRRRRrr.....
...RRRRRRRRRRrrr...
..RRRRRRRRRRRRrrr..
.RRRRRRRRRRRRRrrrr.
RRRRRRRRRRRRRRrrrrr
R...rr...p...rr...r
......HHHHp........
.....HHHHHp........
.....HHHFFp........
.....HHFFFp........
......HBBBp........
.....RRRRRp........
.....cRRRcF........
....ccccccF........
....cccccc.........
...ccccccc.........
...ccccccc.........
...cccccccc........
..ccccccccc........
..ccccccccc........
..ccccccccc........
....dd..dd.........
....dd..dd.........
...dd....dd........
...dd....ddd.......
""")
STANDS = rows("""
...HHHH...
..HHHHHH..
..HHHHHH..
..HHHHHH..
..HHHHHH..
...HHHH...
..RRRRRR..
.cRRRRRRc.
cccccRRccc
cccccRRccc
cccccRRccc
cccccRrccc
cccccccccc
cccccccccc
cccccccccc
.cccccccc.
.cccccccc.
.cccccccc.
.cccccccc.
.cccccccc.
..dd..dd..
..dd..dd..
..dd..dd..
.ddd..ddd.
""")
ON_SOFA = rows("""
.......HHKHHH.........
.....HHHHHHKHHH.......
....HHKHHHHHHHHH......
....HHHHHHHKHHHH......
...HHHHHKHHHHHHKH.....
...HKHHHHHHHHHHHH.....
...HHHHHHHKHHHHHH.....
...HHHKHHHHHHHKHH.....
...DHHHHHHHHHHHHD.....
...DHHHHKHHHHKHHD.....
....HHHHHHHHHHHH......
.....HHHHKHHHHH.......
.....RRRRRRRRRR.......
....RRRRRRRRRRRR......
...SRRRRRRRRRrrRS.....
.SSSSrrRRRRrrrSSSSS...
SSSSSSSSSSSSSSSSSSSSS.
SSSSSSSSSSSSSSSSSSSSSS
SSSSSSSSSSSSSSSSSSSSSS
""")


def lit_sprite(sheet, lines, x, y, look, light, side=-1, a=0.75, deep=1, flip=False):
    """A sprite with hard light from one side: -1 left, 1 right."""
    sprite(sheet, lines, x, y, look, flip)
    first, second = [], []
    for j, row in enumerate(lines):
        row = row[::-1] if flip else row
        filled = [i for i, ch in enumerate(row) if ch in look and ch != "e"]
        if not filled or "e" in row:
            continue
        edge = filled[0] if side < 0 else filled[-1]
        first.append((x + edge, y + j, 1, 1))
        second += [(x + edge - side * q, y + j, 1, 1) for q in range(1, deep)
                   if edge - side * q in filled and (edge + q + j) % 2 == 0]
    sheet.cells(first, light, a)
    sheet.cells(second, light, a * 0.55)


def cat(sheet, lines, x, foot, light, side=-1, a=0.8, eye="FFE27A", flip=False, deep=1):
    """foot: the row it stands on."""
    look = {"#": BLACK, "w": WHITE, "e": rgb(eye)}
    lit_sprite(sheet, lines, x, foot - len(lines) + 1, look, light, side, a, deep, flip)


def tail(sheet, points, tip=4, wide=1):
    """points: from the cat to the white tip."""
    sheet.cells([(x, y, wide, 1) for x, y in points[:-tip]], BLACK)
    sheet.cells([(x, y, wide, 1) for x, y in points[-tip:]], WHITE)


# ───────────────────────── the city ─────────────────────────

def far(sheet, c, base, seed, low, high):
    """The city behind: flat blocks and a few tiny lights."""
    r, x = random.Random(seed), -4
    warm, cold = [], []
    while x < sheet.w:
        w, tall = r.randint(9, 20), r.randint(low, high)
        colour = mix(c.far, c.sky[3], r.choice((0, 0.1, 0.2, 0.3)))
        more = [(x, base - tall, w, tall)]
        if r.random() < 0.4:
            more.append((x + w // 2, base - tall - r.randint(3, 8), 1, 9))
        sheet.cells(more, colour)
        for y in range(base - tall + 3, base - 3, 4):
            for q in range(x + 2, x + w - 2, 3):
                if r.random() < 0.08:
                    (warm if r.random() < 0.75 else cold).append((q, y, 1, 2))
        x += w + r.choice((0, 0, 1, 3))
    sheet.cells(warm, rgb("E8B868"), 0.5)
    sheet.cells(cold, rgb("7FA8D0"), 0.5)


def clouds(sheet, c, y1, seed=3):
    r = random.Random(seed)
    them = [(r.randrange(-10, sheet.w + 10), r.randrange(0, max(1, y1)), r.randint(26, 60))
            for _ in range(9)]
    sheet.light(soft(sheet.w, sheet.h, 0, 0, sheet.w, y1 + 10, lambda i, j: max(0.0, 1.6 * max(
        1 - math.hypot((i - x) / w, (j - y) / (w * 0.16)) for x, y, w in them)), 2), c.cloud, 0.5)


def fog(sheet, c, y0, y1, most=0.85):
    """Thicker further down, in steps with a dithered seam."""
    n, h, w = 6, sheet.h, sheet.w
    masks = [blank(h) for _ in range(n + 1)]
    for y in range(max(0, y0), min(h, y1)):
        i, left = divmod((y - y0) * (n + 1), y1 - y0)
        seam = dither_row(0.5, y, w) if left > (y1 - y0) * 0.75 and i < n else 0
        masks[i][y] = (1 << w) - 1 & ~seam
        masks[min(n, i + 1)][y] |= seam
    for i, m in enumerate(masks):
        sheet.mask(m, c.fog, most * i / n)


def _parts(k):
    """[(left, size)] of the windows in one block of a digit."""
    if k < 4:
        return [(0, k)]
    n = max(1, round(k / 5))
    cuts = [round(i * k / n) for i in range(n + 1)]
    return [(a, b - a - 1) for a, b in zip(cuts, cuts[1:])]


def windows(ch, x, y, k):
    """[(x, y, w, h)] of all windows of a character that are lit."""
    parts = _parts(k)
    blocks = digits.BLOCKS.get(ch)
    where = [(0, 1), (0, 3)] if blocks is None else [
        (i % 3, i // 3) for i, v in enumerate(blocks) if v == "1"]
    return [(x + i * k + a, y + j * k + b, wide, tall)
            for i, j in where for b, tall in parts for a, wide in parts]


def light_windows(sheet, ch, x, y, k, colour, light):
    """One character of the time: windows with light in them."""
    r = random.Random(ord(ch) + x)
    kinds = [mix(rgb("10151F"), mix(colour, (1, 1, 1), v), light) for v in (0, 0.12, 0.25)]
    found = [[] for _ in kinds]
    for cell in windows(ch, x, y, k):
        found[r.choice((0, 0, 1, 2))].append(cell)
    for cells, shade in zip(found, kinds):
        sheet.cells(cells, shade)
    if k >= 6:
        cells = [cell for part in found for cell in part]
        sheet.cells([(a, b, w, 1) for a, b, w, _h in cells], (1, 1, 1), 0.35 * light)
        sheet.cells([(a, b + t - 1, w, 1) for a, b, w, t in cells], mix(colour, (0, 0, 0), 0.25),
                    0.5)


def _roof(sheet, c, x, w, y, kind):
    """Something stands on every roof."""
    cells, tops = [], []
    if kind == 0:                                       # a mast with a red light
        cells = [(x + 5, y - 4, w - 10, 4), (x + w // 2, y - 15, 1, 11)]
        tops = [(x + 5, y - 4, w - 10, 1)]
        red = soft(sheet.w, sheet.h, x + w // 2 - 7, y - 22, x + w // 2 + 8, y - 8, lambda i, j: max(
            0.0, 1 - math.hypot(i - x - w // 2, j - y + 15) / 7) ** 1.5, 3)
        sheet.light(red, RED, 0.55)
    elif kind == 1:                                     # a water tank on legs
        a = x + w - 14
        cells = [(a, y - 4, 1, 4), (a + 7, y - 4, 1, 4), (a - 1, y - 10, 10, 6), (a + 1, y - 12, 6, 2)]
        tops = [(a - 1, y - 10, 10, 1)]
    elif kind == 2:
        cells = [(x + 3, y - 3, w - 6, 3), (x + 8, y - 7, w - 16, 4)]
        tops = [(x + 3, y - 3, w - 6, 1), (x + 8, y - 7, w - 16, 1)]
    else:                                               # a small house and an aerial
        cells = [(x + 4, y - 6, 8, 6), (x + w - 8, y - 10, 1, 10), (x + w - 11, y - 8, 7, 1),
                 (x + w - 10, y - 6, 5, 1), (x + w - 9, y - 4, 3, 1)]
        tops = [(x + 4, y - 6, 8, 1)]
    sheet.cells(cells, c.face)
    sheet.cells(tops, c.edge, 0.7)
    if kind == 0:
        sheet.rect(x + w // 2, y - 15, 1, 1, rgb("FF6A60"))


def towers(sheet, c, spots, y, k, base, mast=True):
    """One tower for each character. Its dark windows; those with light come on top.
    mast: a red light stands on the last tower."""
    r, n = random.Random(2), 0
    parts, small = _parts(k), k < 4
    dark, pale = [], []
    for ch, x in spots:
        cw = k if ch == ":" else 3 * k
        edge = 1 if k < 6 else 2
        tx, tw = x - edge, cw + 2 * edge
        top = y - (4 if ch == ":" else 6) if k >= 6 else y - 2
        if ch != ":":
            if k >= 8:
                last = x == spots[-1][1]
                _roof(sheet, c, tx, tw, top, 0 if last and mast else (1, 3, 2)[n % 3])
            n += 1
        shade = (0.13, 0, 0.2, 0.05, 0.16)[(n + (ch == ":") * 2) % 5]
        sheet.rect(tx, top, tw, base - top, mix(c.face, c.edge, shade))
        sheet.rect(tx, top, tw, 1, c.edge)
        sheet.rect(tx, top, 1, base - top, c.edge, 0.55)
        if small:
            continue
        for j in range((base - 3 - y) // k + 1):
            for b, tall in parts:
                if y + j * k + b + tall > base - 2:
                    continue
                for i in range(cw // k):
                    for a, wide in parts:
                        (pale if j > 4 and r.random() < 0.06 else dark).append(
                            (x + i * k + a, y + j * k + b, wide, tall))
    sheet.cells(dark, c.dark_window)
    sheet.cells(pale, mix(c.dark_window, rgb("8AA6C4"), 0.3))


def lower_windows(spots, y, k, base):
    """The windows of the towers under the time, in a mixed order: people wake up in them."""
    parts = _parts(k)
    out = [(x + i * k + a, y + j * k + b, wide, tall)
           for ch, x in spots for j in range(5, (base - 3 - y) // k + 1) if k >= 4
           for i in range(1 if ch == ":" else 3) for b, tall in parts for a, wide in parts
           if j * k + b > 5 * k + 2 and y + j * k + b + tall <= base - 2]
    random.Random(8).shuffle(out)
    return out


FALL, STEPS = 11, 4                     # rows a drop falls in one picture; then it begins again


def rain(sheet, c, phase, area, y1, thick=1.0):
    """It falls to the left. The last picture is followed by the first one without a jump."""
    r, w, h = random.Random(6), sheet.w, sheet.h
    masks = blank(h), blank(h)
    loop = FALL * STEPS
    for i in range(round(w * 0.26 * thick)):
        x0, y0, long = r.randrange(0, w + y1 // 4), r.randrange(loop), r.randint(4, 9)
        for start in range(y0 + phase * FALL - loop, y1, loop):
            for y in range(max(0, start), min(h, y1, start + long)):
                x = x0 - y // 4
                if 0 <= x < w:
                    masks[i % 2][y] |= 1 << x
    for m, a in zip(masks, (0.2, 0.38)):
        sheet.mask(both(m, area), c.rain, a)


def wet_street(sheet, c, y0, spots, k, colour, light):
    """Every light becomes a long broken streak."""
    w, h, deep = sheet.w, sheet.h, 52
    sheet.rect(0, y0, w, h - y0, c.street[1])
    bands(sheet, [mix(c.street[0], c.street[1], v / 6) for v in range(7)], y0, y0 + deep)
    r, near, more = random.Random(3), [], []
    for y in range(y0 + 2, min(h, y0 + deep)):
        far_down = (y - y0) / deep
        if y % 3 == 0:
            continue
        for ch, x in spots:
            for q in range(x, x + (k if ch == ":" else 3 * k), 4):
                if r.random() < 0.52 - 0.6 * far_down:
                    (near if far_down < 0.4 else more).append((q, y, 4, 1))
    sheet.cells(near, colour, 0.24 * light)
    sheet.cells(more, colour, 0.12 * light)
    sheet.rect(0, y0, w, 1, c.fog, 0.9)
    sheet.cells([(r.randrange(w), y0 + 4 + int(r.random() * deep), r.randint(4, 16), 1)
                 for _ in range(26)], c.street[2], 0.13)


def street_lamp(sheet, c, x, y, tall):
    """y: the ground."""
    post = BLACK if c.dark else rgb("171B21")
    if c.dark:
        sheet.light(soft(sheet.w, sheet.h, x - 14, y - tall + 3, x + 32, y + 3, lambda i, j: 0.75 * max(
            0.0, 1 - abs(i - x - 8.5) / (3 + (j - y + tall) * 0.36)) * max(
                0.0, 1.1 - (j - y + tall) / (tall * 1.5)), 5), rgb("FFC860"), 0.42)
        sheet.light(soft(sheet.w, sheet.h, x - 12, y - 4, x + 29, y + 8, lambda i, j: max(
            0.0, 1 - math.hypot((i - x - 8.5) / 18, (j - y - 2) / 4.5)), 4), rgb("FFC860"), 0.5)
    sheet.cells([(x, y - tall, 2, tall), (x - 1, y - 5, 4, 5), (x, y - tall, 9, 1),
                 (x + 6, y - tall + 1, 5, 2)], post)
    sheet.rect(x + 7, y - tall + 3, 3, 1, rgb("FFF3C8") if c.dark else rgb("8A949C"))


# ───────────────────────── the room ─────────────────────────

def window_frame(sheet, c, sill, x0, x1, bars, across):
    """Everything around the high window is the dark room."""
    w, h = sheet.w, sheet.h
    sheet.cells([(0, 0, x0, sill), (x1, 0, w - x1, sill), (0, sill, w, h - sill)], c.room)
    sheet.cells([(x, 0, 2, sill) for x in bars], c.room)
    sheet.cells([(x - 1, 0, 1, sill) for x in bars], c.sky[2], 0.5)
    if across is not None:
        sheet.rect(x0, across, x1 - x0, 2, c.room)
        sheet.rect(x0, across + 2, x1 - x0, 1, c.sky[2], 0.5)
    sheet.rect(x0 - 3, sill, x1 - x0 + 6, 1, mix(c.edge, (1, 1, 1), 0.06))
    sheet.rect(x0 - 3, sill + 1, x1 - x0 + 6, 3, mix(c.room, c.edge, 0.15))


def screen_light(sheet, x, y, a=1.0):
    sheet.light(soft(sheet.w, sheet.h, x - 50, y - 40, x + 50, y + 40, lambda i, j: 0.8 * max(
        0.0, 1 - math.hypot((i - x) / 50, (j - y) / 40)) ** 1.5, 5), rgb("2A62B8"), 0.6 * a)


def laptop(sheet, x, y):
    """y: the table."""
    sheet.cells([(x - i // 3, y - 3 - i, 1, 1) for i in range(13)], rgb("0A0C12"))
    sheet.cells([(x - i // 3 + 1, y - 3 - i, 1, 1) for i in range(13)], rgb("D8ECFF"))
    sheet.rect(x, y - 2, 20, 2, rgb("10131B"))
    sheet.rect(x + 2, y - 2, 18, 1, rgb("9CCBFF"))


def cup(sheet, x, y, big=False):
    if big:
        sheet.rect(x, y - 11, 11, 11, mix(RED, (0, 0, 0), 0.25))
        sheet.cells([(x + 7, y - 11, 4, 11), (x + 11, y - 9, 3, 1), (x + 13, y - 9, 1, 6),
                     (x + 11, y - 4, 3, 1)], RED)
        sheet.rect(x, y - 11, 11, 1, rgb("FF6A58"))
        return
    sheet.rect(x, y - 5, 5, 5, mix(RED, (0, 0, 0), 0.25))
    sheet.cells([(x + 4, y - 5, 1, 5), (x + 5, y - 4, 1, 1), (x + 5, y - 2, 1, 1)], RED)


def floor_lamp(sheet, x, y, tall):
    """One warm lamp. y: the floor."""
    top = y - tall
    sheet.light(soft(sheet.w, sheet.h, x - 58, top - 46, x + 58, top + 66, lambda i, j: 0.8 * max(
        0.0, 1 - math.hypot(i - x, (j - top - 10) * 1.05) / 58) ** 1.6, 6), rgb("FF9A3C"), 0.5)
    sheet.cells([(x - 1, top + 12, 2, tall - 12), (x - 6, y - 2, 12, 2)], rgb("2A1C16"))
    sheet.rect(x - 6, y - 2, 12, 1, rgb("A87844"))
    for j in range(13):
        half = 5 + j * 5 // 12
        sheet.rect(x - half, top + j, 2 * half, 1, mix(rgb("FFF3C8"), rgb("FFC45C"), j / 13))
        sheet.cells([(x - half, top + j, 1, 1), (x + half - 1, top + j, 1, 1)], rgb("E8A048"))


def sofa(sheet, x, y, w, tall, lamp_x):
    """From behind. y: the floor."""
    h = sheet.h
    back = join(box(h, x, y - tall + 2, w, tall - 6), join(
        box(h, x + 4, y - tall, w - 8, 2), box(h, x + 2, y - tall + 1, w - 4, 1)))
    arms = blank(h)
    for a in (x - 7, x + w - 4):
        arms = join(arms, join(box(h, a, y - tall + 12, 11, tall - 16),
                               box(h, a + 2, y - tall + 10, 7, 2)))
        arms = join(arms, box(h, a + 1, y - tall + 11, 9, 1))

    def shade(i, j):
        return max(0.0, min(1.0, (lamp_x - i - 6) / 170 + (j - y + tall) / 62 - 0.12))
    dim = soft(sheet.w, h, x - 8, y - tall, x + w + 8, y - 4, lambda i, j: min(
        1.0, 1.9 * shade(i, j)), 4)
    deep = soft(sheet.w, h, x - 8, y - tall, x + w + 8, y - 4, lambda i, j: max(
        0.0, min(1.0, (shade(i, j) - 0.74) * 8)), 1)
    bright, dark = rgb("FF6A58"), rgb("2A060C")
    for m in (back, arms):
        sheet.mask(m, RED)
        for i, part in enumerate(dim):
            sheet.mask(both(part, m), rgb("B01824"), (i + 1) / 4)
        sheet.mask(both(deep[0], m), rgb("6A0E1A"))
        sheet.mask(cut(m, move(m, 0, 1)), bright, 0.8)
        sheet.mask(cut(m, move(m, 0, -1)), dark)
    for q in (1, 2):
        sheet.rect(x + w * q // 3, y - tall + 3, 1, tall - 9, rgb("4A0812"))
        sheet.rect(x + w * q // 3 + 1, y - tall + 3, 1, tall - 9, rgb("F04848"), 0.35)
    sheet.cells([(x - 3, y - 4, 4, 4), (x + w, y - 4, 4, 4)], rgb("1A0E0C"))


def _poly(h, points):
    """A filled polygon in whole cells."""
    out = blank(h)
    for y in range(h):
        cross = sorted(x0 + (y + 0.5 - y0) * (x1 - x0) / (y1 - y0) for (x0, y0), (x1, y1) in
                       zip(points, points[1:] + points[:1]) if min(y0, y1) <= y + 0.5 < max(y0, y1))
        for a, b in zip(cross[::2], cross[1::2]):
            out[y] |= span(math.ceil(a - 0.5), math.ceil(b - 0.5))
    return out


def chair(sheet, x, y):
    """Behind the man at the desk. x, y: his top left corner."""
    sheet.mask(_poly(sheet.h, [(x + 26, y - 2), (x + 32, y - 4), (x + 37, y), (x + 39, y + 42),
                               (x + 30, y + 42)]), rgb("0E1118"))
    sheet.cells([(x + 26, y - 3, 7, 1)], rgb("4A6890"))
    sheet.cells([(x + 32, y - 2, 5, 1)], rgb("2E4464"))


def big_cat(sheet, x, y, light, eyes=True):
    """On the window sill, close to us. It looks at us over its shoulder."""
    h = sheet.h
    body = blank(h)
    for cx, cy, rx, ry in ((x, y - 10, 15, 11), (x + 1, y - 22, 11, 15), (x + 3, y - 33, 7, 6),
                           (x + 4, y - 42, 10, 8)):
        for j in range(max(0, int(cy - ry)), min(h, int(cy + ry) + 1)):
            left = 1 - ((j + 0.5 - cy) / ry) ** 2
            if left > 0:
                body[j] |= span(math.ceil(cx - rx * left ** 0.5 - 0.5),
                                math.floor(cx + rx * left ** 0.5 - 0.5) + 1)
    for ear in ([(x - 6, y - 43), (x - 5, y - 56), (x + 2, y - 48)],
                [(x + 6, y - 48), (x + 13, y - 56), (x + 14, y - 43)]):
        body = join(body, _poly(h, ear))
    body = [row if j < y else 0 for j, row in enumerate(body)]
    sheet.mask(body, BLACK)
    sheet.mask(cut(body, move(body, 1, 0)), light, 0.55)
    sheet.mask(cut(body, move(body, -1, 0)), light, 0.9)
    for ear in ([(x - 4, y - 46), (x - 4, y - 52), (x - 1, y - 48)],
                [(x + 9, y - 48), (x + 12, y - 52), (x + 12, y - 46)]):
        sheet.mask(_poly(h, ear), rgb("3A2630"))
    for a in (x - 1, x + 7):
        if eyes:
            sheet.cells([(a, y - 43, 4, 3), (a + 1, y - 44, 2, 1)], rgb("E8F07A"))
            sheet.rect(a + 1 + (a > x), y - 44, 1, 4, BLACK)
        else:
            sheet.rect(a, y - 42, 4, 1, rgb("6A7040"))
    sheet.rect(x + 4, y - 39, 2, 1, rgb("6A4450"))
    sheet.cells([(near + side * i, y - 39 + 2 * low + (i > 2) * (2 * low - 1), 1, 1)
                 for side, near in ((-1, x - 2), (1, x + 11)) for i in range(6) for low in (0, 1)],
                rgb("C8D4E4"), 0.5)


def steam(sheet, x, y, sway, n=11):
    for i in range(n):
        sheet.rect(x + round(math.sin((i + sway) / 2) * 1.4), y - i, 1, 1, (1, 1, 1),
                   0.5 - 0.4 * i / n)
