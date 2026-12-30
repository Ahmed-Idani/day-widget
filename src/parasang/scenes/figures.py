"""Who walks here: travellers, camels, a tent, a fire and the Rukh. No UI imports.

Sprites are rows of letters; a letter is a colour (see palette()), a dot is
nothing. Legs come in four poses, so walking is a matter of picking one.
"""
import math

from parasang.scenes.hours import FIRE, GLOW, mix, rgb

LEADER = """
......ttt..LL..
.....ttttt.LL..
.....ttttt.LL..
....tttff...s..
....t.fff...s..
....tccccc..s..
...cccccccccs..
..ccccdccccds..
..cccdccccc.s..
.ccccdccccc.s..
.ccc.dccccc.s..
.cc..dccccc.s..
.c..ccdcccc.s..
"""
MATE = """
......ttt...
.....ttttt..
.....ttttt..
....tttff...
....t.fff...
....tccccc..
...ccccccc..
...ccdccccf.
...ccdcccc..
...ccdcccc..
...ccdcccc..
...ccdcccc..
...ccdcccc..
"""
CAMEL = """
.......................nn...
......................nnenn.
......................nnnnnn
.........bbb...........nn...
........bbbbb..........nn...
.......qqqqqqq.........nn...
......qQqQqQqQq.......nnn...
.....kkqqqqqqqkk......nn....
...bkKKkqqqqqkKKkb...nnn....
..bbkKKkbbbbbkKKkbb.nnn.....
.bbbkKKkbbbbbkKKkbbnnn......
bbbbbkkbbbbbbbkkbbbnn.......
b.bbbbbbbbbbbbbbbbbb........
b.bbbbbbbbbbbbbbbbb.........
"""
# The last rows, by pose. 0 stands still, 1 to 4 are one step.
ROBE = (("....ccdcccc", "....ccdcccc", ".....ff..ff"),
        ("....ccdcccc", "...cccdcccc", "....ff...ff"),
        (".....cdcccc", ".....cdcccc", "......fff.."),
        ("....ccdcccc", "....ccdccccc", ".....ff...ff"),
        (".....cdcccc", ".....cdcccc", ".......fff."))
LEGS = ((".bbbb.", ".bb.b.", ".b..b.", ".b..b.", ".b..b.", ".b..b.", "bb.bb."),
        (".bbbb.", ".bb.b.", ".b..b.", ".b..bb", ".b...b", ".b...b", "bb..bb"),
        (".bbbb.", ".bbb..", "..bbb.", "..bbb.", "..b.b.", ".bb.b.", "...bb."),
        (".bbbb.", ".bb.b.", ".bb.b.", ".b..b.", "b...bb", "b....b", "bb..bb"),
        (".bbbb.", ".bbbb.", ".bbb..", "..bb..", "..bbb.", "..b.b.", ".bb..."))
SITTER = """
....ttt...
...ttttt..
...ttttt..
..tttff...
..t.fff...
..tccccc..
.cccccccc.
.ccdccccc.
cccdccccc.
ccddcccccc
"""
TENT = """
.............p.............
............ppp............
...........PpPpp...........
.........PPppPPppp.........
........PPPpplPPppp........
.......pPPPpplllPppp.......
.....pppPPPpllllPPppp......
....PpppPPPplllllPPpppP....
...PPpppPPPlllllllPPpppPP..
..PPPpppPPPlllllllPPpppPPP.
.pPPPpppPPPlllllllPPpppPPPp
ppPPPpppPPPlllllllPPpppPPPp
"""


def rows(text):
    return text.split()


def camel(pose=0):
    """The hind and the front legs are half a step apart."""
    hind = LEGS[pose]
    front = LEGS[(pose + 1) % 4 + 1 if pose else 0]
    legs = ["." + a + "......" + b + "." * 9 for a, b in zip(hind, front)]
    return rows(CAMEL) + legs


def person(body, pose=0):
    staff = body is LEADER
    wide = len(rows(body)[0])
    feet = [r[:wide].ljust(wide, ".") for r in ROBE[pose]]
    if staff:
        feet = [r[:12] + "s" + r[13:] for r in feet]
    return rows(body) + feet


def palette(c, salt=False):
    """Letter → colour for travellers and camels in the light of this hour."""
    return {
        "c": c.robe, "d": c.fold, "t": c.turban, "f": c.skin, "s": rgb("8A5A34"),
        "L": rgb("FFEFB8"), "b": c.hide, "n": c.hide, "e": rgb("FFD37A"),
        "k": rgb("EDE6F2") if salt else rgb("5A2A2A"),
        "K": rgb("EDE6F2") if salt else rgb("B84A30"),
        "q": rgb("C8502C"), "Q": rgb("FFD08A"),
        "p": mix(c.fold, rgb("5E3A52"), 0.75), "P": mix(c.fold, rgb("A8484C"), 0.75), "l": rgb("FFB65C")}


def sprite(sheet, lines, x, y, colours, flip=False):
    """Draw rows of letters with the top left corner at x, y."""
    found = {}
    for j, row in enumerate(lines):
        row = row[::-1] if flip else row
        i = 0
        while i < len(row):
            ch, i0 = row[i], i
            while i < len(row) and row[i] == ch:
                i += 1
            if ch in colours:
                found.setdefault(colours[ch], []).append((x + i0, y + j, i - i0, 1))
    for colour, cells in found.items():
        sheet.cells(cells, colour)


def rim(sheet, lines, x, y, a, flip=False):
    """The lantern lights the side of a figure that looks at it."""
    cells = []
    for j, row in enumerate(lines):
        row = row[::-1] if flip else row
        body = [i for i, ch in enumerate(row) if ch in "cdbnkKqp"]
        if body:
            cells.append((x + body[-1], y + j, 1, 1))
    sheet.cells(cells, rgb("FFB05C"), a)


# (who, how far behind the leader, how much of the lantern reaches them)
ORDER = (("leader", 0, 0.85), ("camel", 30, 0.6), ("salt", 59, 0.45), ("mate", 72, 0.4))
LENGTH = (15, 45, 74, 87)           # of a caravan of 1, 2, 3 or 4, in cells


def caravan(sheet, c, x, ground, n, pose=0, order=ORDER):
    """The caravan walks to the right. x: left edge of the leader; ground: y by column."""
    last = len(ground) - 1

    def foot(col):
        return ground[max(0, min(last, int(col)))]

    for who, back, light in reversed(order[:n]):
        at = x - back
        step = (pose + back) % 4 + 1 if pose else 0
        lift = 1 if pose and step in (2, 4) else 0
        if who in ("camel", "salt"):
            lines = camel(step)
            y = min(foot(at + 4), foot(at + 17)) - len(lines) + 2
        else:
            lines = person(LEADER if who == "leader" else MATE, step)
            y = foot(at + 7) - len(lines) + 1
        if lift:                            # the body goes up, the feet stay on the ground
            legs = 7 if who in ("camel", "salt") else 3
            lines = lines[:-legs] + lines[-legs:][:1] + lines[-legs:]
            y -= 1
        sprite(sheet, lines, at, y, palette(c, salt=who == "salt"))
        rim(sheet, lines, at, y, light)


def lamp(ground, x):
    """Where the leader's lantern is."""
    return x + 12, ground[max(0, min(len(ground) - 1, x + 12))] - 14


def fire(sheet, x, y, flicker=0):
    """A camp fire with its foot at y."""
    for dx, tall in enumerate(((3, 5, 7, 5, 2), (2, 6, 6, 4, 3), (3, 4, 7, 6, 2))[flicker % 3]):
        inner = dx in (1, 2, 3)
        sheet.rect(x + dx, y + 1 - tall, 1, tall, GLOW if not inner else mix(GLOW, FIRE, 0.4))
        if inner:
            sheet.rect(x + dx, y + 1 - tall // 2 - 1, 1, tall // 2 + 1, FIRE)
    sheet.rect(x - 1, y + 1, 7, 1, rgb("3A1C14"))


def by_the_fire(sheet, c, x, ground, flicker, second=True):
    """One or two travellers sit at a fire at x. ground: y by column."""
    last = len(ground) - 1
    look = palette(c)
    look.update(c=mix(c.robe, rgb("C07A5E"), 0.55), b=mix(c.hide, rgb("9A6A5A"), 0.45),
                n=mix(c.hide, rgb("9A6A5A"), 0.45))
    lines = rows(SITTER)
    for at, flip, a in ((x - 17, False, 0.8), (x + 12, True, 0))[:1 + second]:
        y = ground[max(0, min(last, at + 5))] - len(lines) + 2
        sprite(sheet, lines, at, y, look, flip)
        if a:
            rim(sheet, lines, at, y, a, flip)
    fire(sheet, x, ground[max(0, min(last, x + 2))], flicker)


_BODY, _TIP, _DARK, _BEAK = rgb("7A3E3A"), rgb("FFD98A"), rgb("2C1836"), rgb("E0602C")


def rukh(sheet, x, y, beat, big=1.0):
    """The Rukh, a bird as big as a ship, flying to the left. x, y: the middle of its body;
    beat: 1 when the wings are up, -1 when they are down."""
    long = max(4, round(33 * big))
    dark, body, tips = [], [], []
    for d in range(long):
        u = d / long
        lead = round(y - 3 * big + (u * u * 9 - math.sin(u * 2.0) * 13 * beat) * big)
        deep = (10 + 5 * u) if u < 0.5 else 12.5 * (1 - (u - 0.5) * 1.35)
        if u >= 0.35 and d % 4 == 3:            # the gaps between the feathers
            deep *= 0.6
        deep = max(2, round(deep * big))
        for col in (round(x) - 3 - d, round(x) + 3 + d):
            body.append((col, lead, 1, deep))
            dark.append((col, lead + deep // 2, 1, deep - deep // 2))
            tips.append((col, lead, 1, 1))
            if d % 4 != 3:
                tips.append((col, lead + deep - 1, 1, 1))
    tail = round(13 * big)
    for i in range(tail):                       # a fan of long feathers
        half = round((2 + i * 0.45) * big)
        row = round(y + 6 * big) + i
        for col in range(-half, half + 1):
            (dark if col % 2 == 0 else tips if i >= tail - 2 else body).append(
                (round(x) + col, row, 1, 1))
    sheet.cells(body, _BODY)
    sheet.cells(dark, _DARK)
    sheet.cells(tips, _TIP)
    tall = max(3, round(17 * big))
    for i in range(tall):
        half = max(1, round(4 * big * math.sin(0.35 + i / tall * 2.6)))
        sheet.rect(round(x) - half, round(y - 8 * big) + i, 2 * half + 1, 1,
                   _TIP if i % 4 == 1 else _BODY)
    r, hx, hy = max(1, round(2.6 * big)), round(x - 1 * big), round(y - 11 * big)
    sheet.rect(hx - r, hy - r + 1, 2 * r + 1, 2 * r - 1, _TIP)
    sheet.rect(hx - r + 1, hy - r, 2 * r - 1, 2 * r + 1, _TIP)
    sheet.cells([(hx - 2 * r, hy, r, max(1, r // 2)), (hx - 2 * r, hy + 1, 1, r - 1),
                 (hx, hy - r - 2, 1, 2), (hx + 2, hy - r - 3, 1, 3)], _BEAK)
    sheet.rect(hx - 1, hy - 1, 1, 1, _DARK)


def palm(sheet, c, x, y, tall):
    """A date palm with its foot at y."""
    trunk, leaf = mix(c.fold, rgb("7A5644"), 0.5), mix(c.fold, rgb("5CA882"), 0.65)
    stem = [(x + int(math.sin(i / 11) * 4), y - i, 2, 1) for i in range(tall)]
    sheet.cells(stem, trunk)
    sheet.cells(stem[::3], mix(trunk, leaf, 0.35))
    tx, ty = x + int(math.sin(tall / 11) * 4), y - tall
    shade, reach = mix(leaf, c.fold, 0.55), min(11, tall // 2 + 1)
    for lean in (1.9, 0.25, 0.9):
        for side in (-1, 1):
            frond = [(tx + side * i, ty + round((i * i * 0.09 - i * 0.55) * lean + i * 0.1))
                     for i in range(reach)]
            sheet.cells([(px, py, 2, 1) for px, py in frond], leaf if lean < 1 else shade)
            sheet.cells([(px, py + 1, 1, 1) for px, py in frond[4::2]], shade)
