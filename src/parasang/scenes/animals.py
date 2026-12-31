"""Animals of the forest: the elephant and the monkey. No UI imports."""
import math

from parasang.scenes.cells import below, blank, both, cut, disc, grow, join, move, span
from parasang.scenes.hours import mix, rgb

WHITE_ONE = tuple(map(rgb, ("E6DED2", "A49CA0", "FFFDF2", "7C767E")))   # body, shade, edge, far
GREY_ONE = tuple(map(rgb, ("9C8E92", "6A5E6A", "C8BCBC", "4C4450")))
TUSK, EYE, STONE = rgb("FFFBEA"), rgb("241820"), rgb("E8243A")
MONKEY = """
..bb....
.bfeb..q
.bffb..q
..bb...q
.bbbb.q.
.bbbbq..
.bb.bb..
.bb.bb..
"""
FUR = {"b": rgb("241A20"), "f": rgb("C8B8A8"), "e": rgb("FFE9A8"), "q": rgb("241A20")}


def _oval(h, cx, cy, rx, ry):
    out = blank(h)
    for y in range(max(0, math.floor(cy - ry)), min(h, math.ceil(cy + ry) + 1)):
        left = 1 - ((y + 0.5 - cy) / ry) ** 2
        if left > 0:
            half = rx * math.sqrt(left)
            out[y] = span(round(cx - half), round(cx + half))
    return out


def elephant(sheet, x, y, s, colours, stones=False, step=None):
    """It looks to the right. x: the middle of the body; y: the ground; s: about 1 is 58 cells
    high; step: how far it is in its walk (0..1), None: it stands."""
    h = sheet.h
    base, shade, edge, far = colours

    def oval(a, b, rx, ry):
        return _oval(h, x + a * s, y + b * s, rx * s, ry * s)

    def leg(a, wide, top, phase):
        lift = 0
        if step is not None:
            a += math.sin((step + phase) * 2 * math.pi) * 2.6
            lift = max(0.0, math.cos((step + phase) * 2 * math.pi)) * 1.6
        out = blank(h)
        for row in range(max(0, round(y + top * s)), min(h, round(y - lift * s) + 1)):
            half = (wide + min(1.0, max(0.0, (row - y + 4 * s) / (4 * s))) * 0.8) * s
            out[row] = span(round(x + a * s - half), round(x + a * s + half))
        return out

    for a, phase in ((-15, 0.5), (11, 0.0)):
        sheet.mask(leg(a, 4.2, -20, phase), far)
    sheet.cells([(round(x - (27 + math.sin(i / (9 * s)) * 2) * s), round(y - 29 * s + i), 1, 1)
                 for i in range(int(17 * s))], shade)
    body = join(oval(-5, -28, 23, 15), oval(9, -29, 14, 13))
    for a, phase in ((-21, 0.0), (5, 0.5)):
        body = join(body, leg(a, 4.6, -26, phase))
    sheet.mask(body, base)
    sheet.mask(both(body, below(h, [round(y - 22 * s + math.sin(q / 5) * 1.5)
                                    for q in range(sheet.w)])), mix(base, shade, 0.55))
    sheet.mask(cut(body, move(body, 0, 1)), edge)
    head = _head(h, x, y, s, oval)
    trunk = head[1]
    whole = join(*head)
    sheet.mask(both(cut(move(whole, -1, 0), whole), body), shade)
    sheet.mask(whole, base)
    sheet.mask([row if j % 4 == 0 else 0 for j, row in enumerate(trunk)], mix(base, shade, 0.5))
    sheet.mask(both(cut(whole, move(whole, 1, 0)), trunk), shade)
    sheet.mask(cut(whole, move(whole, 0, 1)), edge)
    ear = join(oval(17, -37, 8.5, 11), oval(15, -29, 5, 7))
    sheet.mask(grow(ear, True), shade)
    sheet.mask(ear, mix(base, shade, 0.28))
    sheet.mask(cut(ear, move(ear, 0, 1)), edge)
    for i in range(int(18 * s)):
        v = i / (18 * s)
        thick = max(1, round(2.6 * s * (1 - v * 0.6)))
        at = round(x + (33 + v * 17) * s), round(y + (-29 + v * 8 - v * v * 9) * s)
        sheet.rect(*at, 1, thick, TUSK)
        sheet.rect(at[0], at[1] + thick, 1, 1, far)
    dot = max(1, int(1.6 * s))
    sheet.rect(round(x + 30 * s), round(y - 41 * s), dot, dot, EYE)
    if stones:                                      # seven red stones on its forehead
        for i in range(7):
            v = i / 6
            at = int(x + (22.5 + v * 14.5) * s), int(y - (49.5 - v * v * 9) * s)
            sheet.rect(at[0] - 1, at[1] - 1, 4, 4, STONE, 0.25)
            sheet.rect(*at, 2, 2, STONE)
            sheet.rect(*at, 1, 1, rgb("FFC0B0"))


def _head(h, x, y, s, oval):
    """(the head, the trunk that hangs down and curls at the end)"""
    trunk = blank(h)
    n = max(2, int(22 * s))
    for i in range(n):
        v = i / n
        curl = max(0.0, v - 0.72)
        cx = x + (35 + v * 5.5 - curl * 4 + math.sin(v * 3) * 1.5 + curl * 22) * s
        cy = y + (-36 + v * 35 - max(0.0, v - 0.8) * 20) * s
        trunk = join(trunk, disc(h, cx, cy, max(0.8, (4.6 - 3.1 * v) * s)))
    return join(oval(27, -39, 11, 11.5), oval(24, -46, 7, 6)), trunk
