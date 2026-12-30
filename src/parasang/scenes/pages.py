"""The still pictures behind the other pages: the towers of a week, a group on its way to the
town, a landmark, and a quiet night for the settings. No UI toolkit.

Each draws on a Sheet with the colours of src/parasang/scenes/hours.py.
"""
from parasang.scenes import figures, land
from parasang.scenes.cells import below, cut
from parasang.scenes.hours import AMBER, TEAL, mix, rgb
from parasang.scenes.pen import WIDE

COATS = tuple(rgb(c) for c in ("E8A83C", "D97A9A", "6CB8E8", "A2CC5A", "C88CE0", "E87A5A", "7AD8C0"))


def _sky(sheet, c, ground, moon=None):
    land.sky(sheet, c, ground)
    land.stars(sheet, c, max(1, round(ground * 0.75)))
    if moon:
        land.moon(sheet, c, *moon)


def layer(sheet, c, y, colour, seed, h=None):
    """A flat piece of sand with a crest of light, on which a line of text stands."""
    line, _peaks = land.ridge(sheet.w, seed, y + 1, 2.2, 58)
    line = [round(v) for v in line]
    body = below(sheet.h, line, None if h is None else y + h)
    sheet.mask(body, colour)
    crest = cut(body, [0] + body[:-1])
    sheet.mask(crest, mix(colour, c.rim, 0.55))
    return line


def week(sheet, c, foot, top, days, goal, picked):
    """Seven towers with their feet at `foot`. days: [(share of the highest place 0..1, whether the
    goal was reached)]; goal: the same share for the goal; picked: the one with the lights on.
    Returns [(x, y, w, h)] of the towers with the sky above them."""
    _sky(sheet, c, foot + 6, moon=(sheet.w - 20, 17, 6) if sheet.w > 170 else None)
    land.dunes(sheet, 11, foot - 4, 10, 80, *c.dune[0])
    land.dunes(sheet, 6, foot + 3, 7, 62, *c.dune[1])
    wide, high = min(14, sheet.w // 13), foot - top
    step = (sheet.w - 24) / 7
    if goal:
        y = foot - round(goal * high)
        sheet.cells([(x, y, 2, 1) for x in range(9, sheet.w - 9, 5)], mix(c.ink, c.sky[3], 0.35))
    out = []
    for i, (share, reached) in enumerate(days):
        x = round(12 + step * (i + 0.5) - wide / 2)
        tall = round(share * high)
        if tall >= 5:
            land.tower(sheet, c, x, foot + 2, wide, tall, on=i == picked)
        elif tall:
            sheet.rect(x, foot - 1, wide, 3, c.wall)
        if reached:
            pole = foot - tall - 5
            sheet.rect(x + wide // 2, pole, 1, 6, c.ink)
            sheet.rect(x + wide // 2 + 1, pole, 5, 3, TEAL)
        out.append((x - 3, top - 6, wide + 6, foot - top + 22))
    land.dunes(sheet, 26, foot + 5, 5, 70, *c.dune[2], rim=c.rim)
    return out


def group(sheet, c, top, step, rows, seeds, goal, words=()):
    """People on their way to the town, one below the other. rows: [(share of the way 0..1, is it
    you?)]; seeds: a number for each, for the colour of the coat; goal: whether there is a town;
    words: how far the name above each person's feet reaches, so nobody stands on it."""
    _sky(sheet, c, top + 8, moon=(24, 22, 8))
    line = land.dunes(sheet, 11, top + 4, 14, 80, *c.dune[0])
    land.dunes(sheet, 6, top + 6, 9, 62, *c.dune[1])
    town = goal and rows
    if town:
        for x, w, tall in ((-10, 11, 30), (-26, 14, 46), (-38, 10, 26)):
            x += sheet.w
            land.tower(sheet, c, x, min(top + 4, line[min(x, sheet.w - 1)] + 14), w, min(tall, top - 40))
    shades = [mix(c.dune[1][0], c.dune[3][1], min(1.0, i / 4)) for i in range(9)]
    end = sheet.w - (60 if town else 30)
    for i, ((share, you), seed) in enumerate(zip(rows, seeds)):
        y = top + i * step
        ground = layer(sheet, c, y, shades[min(i, 8)], 30 + i)
        x = 20 + round((end - 20) * share)
        if i and i <= len(words):
            x = min(end, max(x, words[i - 1]))
        coat = AMBER if you else COATS[1 + seed % (len(COATS) - 1)]
        steps = [(q, ground[q] - 1, 2, 1) for q in range(8, x, 5)]
        sheet.cells(steps, coat, 0.45)
        lines = figures.person(figures.LEADER, 1)
        foot = ground[min(sheet.w - 1, x + 7)]
        land.lantern(sheet, x + 11, foot - 9, 16, 0.75, coat)
        colours = dict(figures.palette(c), c=mix(coat, (0, 0, 0), 0.12), d=mix(coat, (0, 0, 0), 0.4),
                       t=mix(coat, (1, 1, 1), 0.75))
        figures.sprite(sheet, lines, x, foot - len(lines) + 1, colours)
    return end


def quiet(sheet, c, ground):
    """The night, and dunes that nobody walks on."""
    _sky(sheet, c, ground)
    land.dunes(sheet, 11, ground - 6, 12, 80, *c.dune[1])
    land.dunes(sheet, 26, ground + 4, 7, 70, *c.dune[2], rim=c.rim)


def landmark(sheet, c, places, place, ground):
    """The sight of a place, alone in the sand."""
    _sky(sheet, c, ground, moon=(sheet.w - 20, 14, 7))
    land.dunes(sheet, 11, ground - 10, 14, 80, *c.dune[0])
    land.dunes(sheet, 6, ground - 2, 8, 62, *c.dune[1])
    line = land.dunes(sheet, 26, ground + 2, 4, 90, *c.dune[2], rim=c.rim)
    x = (sheet.w - WIDE) // 2
    if places is not None:
        places.draw(sheet, c, place, x, max(line[x:x + WIDE]) + 1)
