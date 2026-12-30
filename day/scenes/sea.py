"""The sea: the time is the sails of a giant ship from China, and a small boat follows it.

What a page needs to know is in stage.py. By day and before the start the sails
are dark; the line in them is lit while the time runs, in a break, and when it
gets dark. The rare sight is a ship full of lights that passes far away at
night; when the goal is reached the harbour comes out with lamps.
"""
import math
import random
from functools import lru_cache

from day.scenes import digits, figures, land, ships, stage
from day.scenes.cells import below, blank, box, cut, halo, soft, span
from day.scenes.hours import (AMBER, GLOW, TEAL, WHITE, contrast, lit, mix, mixed, rgb, step_of,
                              table)
from day.scenes.pen import WIDE
from day.scenes.sea_places import PLACES
from day.scenes.stage import MiniStage, Stage

# water: near the horizon, deep, foam, the line at the horizon. sail: face, side, edge, weave, wood.
# groove: the line in the sails when it is not lit. canvas: the sail of the small boat.
_LOOKS = table({
    "night": dict(
        sky="030716 060F22 0A1834 0E2648 14385A 1C4E68", water="062038 030C1C 6CF0DC 2C7888",
        sail="3C4A6A 20294A 8CB4CC 303C5A 0C1428", groove="26304E", flag="5CC8B8", stripe="2E5A78",
        canvas="C8BCC4 7E7088", isle="1C3A4A 142C3C 54B094", sand="2A3450 121A30 9CFFF0 4A5878",
        ink="FFE2B0 030716", cloth="2A2048 150F2A C8BCE0 1B1434 6A3E2A",
        moon="E6F0F4 8AA8C0", air="7C8CC4", stars=1.0),
    "dawn": dict(
        sky="4A5284 9486B4 DCA2B4 F4BCAA FADCB8 FFEEC8", water="6A7CA0 2C3A66 FFE6D0 FFE2B8",
        sail="6E2E36 3E1C30 C87860 5C2832 2A1424", groove="86382A", flag="C8502C", stripe="A83E2A",
        canvas="FFF0D8 D8A090", isle="7A5A84 5E4470 6E8A7C", sand="B8908C 7A5A6E FFE6D0 D8B0A0",
        ink="FFF4E0 2C2650", cloth="4A2440 28122A FFE3C0 2E1428 6A3E2A",
        moon="FFF0E4 D8A8B0", air="E8C4C4", stars=0.25),
    "day": dict(
        sky="1E78A8 3A94BE 66B4CC 9CD4D8 D0EEE4 FFF8E0", water="1C8CA8 0C4A6C E8FFFA FFFFFF",
        sail="8E3626 5A2220 D87848 7A2E22 34160E", groove="AC4A1E", flag="C8502C", stripe="A83E2A",
        canvas="FFFFFF D8C0A8", isle="6AA88A 4A8A7C 4E9E60", sand="F0D8A4 CCA874 FFFFFF E0C08C",
        ink="FFFFFF 12486E", cloth="7A3A2C 4A2020 FFF6E0 6A4026 7A4A30",
        moon="F4F8F4 C8DCE0", air="FFFFFF", stars=0.0),
    "dusk": dict(
        sky="050C1E 091A36 0E2E52 14466A 236274 F0B87A", water="0A3450 06182E A8E8E4 F0C88A",
        sail="6A3426 3A1C1E D08850 562A22 1E0E10", groove="86382A", flag="C8502C", stripe="A83E2A",
        canvas="F0D8B0 C08A6A", isle="22465A 18324A 4A8A7A", sand="5A5060 322C44 F0D0A0 7A6A70",
        ink="FFE2B0 050C1E", cloth="341620 1A0810 FFE0B0 1E0A10 6A3E2A",
        moon="F6EBD0 B8B0A8", air="D8A890", stars=0.7),
})


@lru_cache(maxsize=16)
def colours(step):
    """Everything at sea that has a colour in this step of the day."""
    c = mixed(_LOOKS, step)
    c.wall, c.side, c.edge, c.mid, c.wood = c.look["sail"]
    c.groove, c.flag, c.stripe = (c.look[k][0] for k in ("groove", "flag", "stripe"))
    c.rim, c.ground = c.look["water"][2], c.look["water"][1]
    # are dark sails easy to see on this sky? If not, the line in them has to shine
    c.dark = min(contrast(c.wall, sky) for sky in c.sky[2:5]) < 3
    return c


class Layout(stage.Layout):
    """Where things are at sea, in art pixels. The road is the water line of the small boat,
    and in a break the beach."""

    head = 9                            # the masts
    under_name = 45

    def rooms(self, m):
        best = 61 if m.state in ("break", "rest") else 59
        return ((best, True, True), (48, True, True), (40, True, True), (24, False, True),
                (12, False, True), (3, False, False), (0, False, False))

    def more(self, m):
        hull = round(1.7 * self.k) if self.room >= 12 else min(self.room, 2)
        self.ship = self.room >= 12
        self.sea = self.horizon = self.bottom + hull    # the horizon
        if m.state == "done":
            self.sea = self.horizon = max(4, self.road - 46)
        self.deck = self.sea - round(1.3 * self.k)
        self.beach = m.state in ("break", "rest") and self.people
        self.landmark = self.with_landmark(m) and not self.beach
        end = self.w - (WIDE + 4 if self.landmark else 4)
        self.size = 0.8 if m.state == "done" else 0.62
        half = ships.reach(self.size)
        first = min(end - half, half + 4)
        way = 0.42 if m.state == "done" else m.progress
        self.leader = first + round((end - half - first) * way)


class SeaScene(Stage):
    """The sea for the timer page."""

    colours = staticmethod(colours)
    place_number = staticmethod(PLACES.number)
    keep = 64

    def _rare_now(self):
        return self._light().stars >= 0.6

    def _tint(self):
        """(the light in the sails, how strong it is: 0 when it is not lit)"""
        state = self.moment.state
        on = state in ("running", "break", "done")
        return TEAL if state == "break" else AMBER, \
            1.0 if on else 0.6 if self._light().dark else 0

    def _sheets(self, w, h, s):
        m, c = self.moment, self._light()
        lay = Layout(w, h, s, m)
        self.name_at = lay.name_y, lay.name_k
        (tint, light), (event, part) = self._tint(), self._event()
        if event == "rare":
            return self._ship_of_lights(c, lay, part)
        at = (lay.key(), step_of(c.hour), lay.sea)
        base, harbour = (at, m.state == "done", lay.beach), m.state == "done"
        front = self._keep("front", (base, m.place if lay.landmark else None),
                           lambda sheet: _front(sheet, c, lay, m.place, m.state))
        out = [self._keep("sky", (base, m.state, lay.name_y, lay.name_h),
                          lambda sheet: _back(sheet, c, lay, m.state)),
               self._keep("water", (base, lay.name_y), lambda sheet: water(sheet, c, lay.sea),
                          front.cover)]
        if harbour:
            out.append(self._keep("harbour", at, lambda sheet: _harbour(sheet, c, lay)))
        else:
            out += self._ship(c, lay, tint, light, front)
        out.append(self._keep("waves", at, lambda sheet: waves(sheet, c, lay.sea), front.cover))
        out.append(front)
        if harbour or event == "goal":
            share = min(1.0, part * 1.5) if event == "goal" else 1.0
            fade = 1.0 if harbour else min(1.0, (1 - part) * 5)
            out.append(self._keep("meet", (at, share, fade, harbour),
                                  lambda sheet: _come_to_meet(sheet, c, lay, share, fade, harbour)))
        if lay.people:
            out += self._people(c, lay)
        if lay.name:
            out.append(self._keep("name", (lay.name, lay.name_y, m.state == "break", step_of(c.hour)),
                                  lambda sheet: stage.name_on(sheet, c, lay, m.state == "break")))
        if harbour and m.time:
            out.append(self._keep("sum", (m.time, lay.road),
                                  lambda sheet: stage.sum_on(sheet, c, lay, m.time)))
        return out

    def _ship(self, c, lay, tint, light, front):
        """The great ship and what the water shows of it."""
        m, k = self.moment, lay.k
        spots = digits.spots(m.time, lay.x, k)
        key = lay.key(), step_of(c.hour), tint, light, lay.sea
        where = [at if ch != ":" else -1 for ch, at in spots]
        out = []
        if lay.ship:
            pose = (self._frame()[1] or 0) % 4 // 2 if m.state == "running" else 0
            out = [self._keep("rig", (key, where), lambda sheet: ships.rig(
                sheet, c, m.time, lay.x, lay.top, k, lay.wide, lay.deck)),
                self._keep("flags", (key, where, pose), lambda sheet: ships.pennants(
                    sheet, c, m.time, lay.x, lay.top, k, pose))]
        if light:
            out += [self._keep(name, key, lambda sheet: digits.shine(
                sheet, m.time, i, lay.x, lay.top, k, tint, light, whole=True))
                for name, i in self._shines(spots)]
        out += [self._keep(("time", ch, x), key, lambda sheet: ships.sail(
            sheet, ch, x, lay.top, k, c, tint, light)) for ch, x in spots]
        if lay.ship:
            out.append(self._keep("hull", (key, lay.x), lambda sheet: ships.hull(
                sheet, c, lay.x, lay.wide, lay.deck, lay.sea, k, tint, light)))
            out.append(self._keep("low", (key, lay.x), lambda sheet: mirror(
                sheet, c, lay.sea, zip(ships.hull_masks(
                    sheet.h, lay.x, lay.wide, lay.deck, lay.sea, k),
                    (mix(c.wood, c.side, 0.35), mix(tint, WHITE, 0.3) if light else c.edge))),
                front.cover))
            shine = mix(tint, WHITE, 0.4) if light else c.groove
            out += [self._keep(("low", ch, x), key, lambda sheet: mirror(
                sheet, c, lay.sea, zip(digits.shape(sheet.h, ch, x, lay.top, k),
                                       (c.wall, shine))), front.cover) for ch, x in spots]
        return out

    def _people(self, c, lay):
        m = self.moment
        beat = self._frame()[1]
        key = lay.key(), step_of(c.hour)
        if lay.beach:
            flicker = 0 if beat is None else beat % 3
            return [self._keep(("camp", flicker), key,
                               lambda sheet: _camp(sheet, c, lay, flicker))]
        sails = m.state == "running"
        pose = 0 if beat is None else beat % 8 + 1
        up = pose in (3, 4, 5, 6)                       # the boat rises and falls with the waves
        out = [self._keep(("boat", pose), (key, lay.leader, lay.size, sails),
                          lambda sheet: _sailing(sheet, c, lay, lay.road - up,
                                                 (pose + 1) // 2 if sails else 0))]
        jump = None if beat is None or not sails else beat % 40     # now and then two fish
        if jump is not None and jump < 7 and lay.leader > 70:
            out.append(self._keep("fish", (key, jump, lay.leader), lambda sheet: ships.fish(
                sheet, c, lay.leader - 76 + jump * 2,
                lay.road - 3 - round(2.2 * jump * (6 - jump) / 3))))
        return out

    def _ship_of_lights(self, c, lay, part):
        """The whole picture is the ship that passes far away; the time gets small."""
        m, w = self.moment, lay.w
        sea = max(14, min(lay.road - 20, round(lay.road * 0.64)))
        f = min(1.0, max(0.2, (sea - 24) / 78), w / 130)
        key = lay.key(), step_of(c.hour), sea
        x = w // 2 + round((0.5 - part) * min(56, w * 0.3))     # it goes to the left, slowly
        lamps = min(1.0, part * 6, (1 - part) * 6)

        def ship(sheet):
            masks = ships.ship_of_lights(sheet.h, x, sea, f)
            sheet.light(halo(masks["lamp"], w, lambda d: 0.8 * 0.72 ** d, 5, 5), GLOW, 0.8 * lamps)
            for name, colour in ships.LIGHTS.items():
                if name == "lamp":
                    colour = mix(ships.LIGHTS["wood"], colour, 0.3 + 0.7 * lamps)
                sheet.mask(masks[name], colour)
            mirror(sheet, c, sea, [(masks[n], ships.LIGHTS[n]) for n in ("wood", "sail", "lamp")])

        def glow(sheet):
            sheet.light(soft(w, sheet.h, 0, 0, w, sea, lambda i, j: 0.8 * max(0.0, 1 - math.hypot(
                (i - w / 2) / (82 * f), (j - sea + 18 * f) / (62 * f))) ** 1.3, 4),
                rgb("E07A34"), 0.5)
        out = [self._keep("far sky", key, lambda sheet: (land.sky(sheet, c, sea + 1),
                                                         land.stars(sheet, c, round(sea * 0.8), 33))),
               self._keep("glow", key, glow),
               self._keep("water", key, lambda sheet: water(sheet, c, sea)),
               self._keep("lights", (key, x, lamps), ship),
               self._keep("waves", key, lambda sheet: waves(sheet, c, sea))]
        if lay.road - sea >= 40 and w >= 100:
            out.append(self._keep("watch", key, lambda sheet: _watch(sheet, c, lay)))
        out.append(self._keep("small time", (key, m.time), lambda sheet: stage.time_on(
            sheet, c, m.time)))
        return out


# ───────────────────────── the parts of the picture ─────────────────────────

def _back(sheet, c, lay, state):
    """The sky, and islands far away."""
    sea = lay.sea
    land.sky(sheet, c, sea + 1)
    land.stars(sheet, c, max(1, round(sea * 0.8)), 4)
    if state == "done":
        r = max(3, min(12, round(sheet.w * 0.066)))
        land.moon(sheet, c, round(sheet.w * 0.19), max(r + 2, sea - 30), r)
    elif c.moon_at is not None:
        land.moon(sheet, c, *land.in_the_sky(c.moon_at, lay, 0.058))
    if c.sun_at is not None:
        land.sun(sheet, c, *land.in_the_sky(c.sun_at, lay, 0.075))
    w = sheet.w
    if state == "idle":
        isle(sheet, c, 0, sea, 34, 9)
    if state in ("break", "rest"):
        isle(sheet, c, 6, sea + 1, 26, 6, ((8, 0.7), (18, 0.5)))
        isle(sheet, c, w - 2, sea + 1, 24, 6, ((w - 12, 0.6),))


def isle(sheet, c, x, y, half, tall, palms=()):
    """An island with its foot at y."""
    face, dark, leaf = c.look["isle"]
    m, shade = blank(sheet.h), blank(sheet.h)
    for col in range(max(0, x - half), min(sheet.w, x + half)):
        up = math.ceil(tall * math.sqrt(max(0.0, 1 - ((col - x) / half) ** 2)))
        for row in range(max(0, y - up), min(sheet.h, y)):
            m[row] |= 1 << col
            if col > x + half * 0.25:
                shade[row] |= 1 << col
    sheet.mask(m, face)
    sheet.mask(shade, mix(face, dark, 0.7))
    for at, size in palms:
        palm(sheet, at, y - int(tall * 0.6), size, mix(dark, (0, 0, 0), 0.4), leaf)


def palm(sheet, x, y, s, dark, leaf):
    """A palm with a thin bent trunk and long leaves that hang."""
    n = max(4, int(20 * s))

    def bend(i):
        return x + int(math.sin(i / (11 * s)) * 3 * s)
    sheet.cells([(bend(i), y - i, 2 if s > 0.8 else 1, 1) for i in range(n)], mix(dark, leaf, 0.3))
    sheet.cells([(bend(i), y - i, 2 if s > 0.8 else 1, 1) for i in range(0, n, 3)], dark)
    tx, ty = bend(n), y - n
    upper, lower = [], []
    for side in (-1, 1):
        for rise, long in ((0.95, 11), (0.45, 13), (-0.1, 10), (1.5, 7)):
            for i in range(int(long * s) + 1):
                v = i / (long * s)
                col = tx + int(side * i * (1 - 0.25 * rise * v))
                row = ty + round(-rise * i * 0.8 + v * v * long * s)
                upper.append((col, row, 1, 1))
                lower.append((col, row + 1, 1, 1 if i % 2 else 2))
    sheet.cells(lower, mix(leaf, dark, 0.55))
    sheet.cells(upper, mix(leaf, dark, 0.2))


def _seen(y, sea):
    """The row of the picture above that the water in row y shows."""
    return sea - int((y - sea) * 1.25) - 1


def _depth(y, sea, h):
    return min(1.0, max(0.0, (y - sea - 8) / max(1, h - sea)))


def water(sheet, c, sea):
    """The sky upside down, and darker from row to row."""
    tint, deep, _foam, rim = c.look["water"]
    h, n = sheet.h, 8
    shades = []
    for i in range(n):
        y = sea + (h - sea) * i / (n - 1)
        up = min(4, max(0, int(_seen(int(y), sea) * 6 / max(1, sea))))
        shades.append(mix(mix(c.sky[up], tint, 0.42), deep, 0.82 * _depth(y, sea, h)))
    land.bands(sheet, shades, sea, h)
    sheet.rect(0, sea, sheet.w, 1, rim, 0.9)


def waves(sheet, c, sea):
    """Crooked lines of foam, wider apart and weaker to the front."""
    w, foam = sheet.w, c.look["water"][2]
    for i in range(max(1, (sheet.h - sea) // 8)):
        line = [sea + 10 + i * 8 + round(round(math.sin(x / (9 + i) + i * 2) * 1.6
                                               + math.sin(x / 4.7 + i) * 0.7)) for x in range(w)]
        found = [(x + a, y, n, 1) for x, y, n in _pieces(line) for a in (0,)]
        found = [r for x, y, n, _h in found for r in _broken(x, y, n, 11 + i * 2, i * 1.7)]
        sheet.cells(found, foam, max(0.12, 0.42 - i * 0.03))


def _pieces(line):
    out, start = [], 0
    for x in range(1, len(line) + 1):
        if x == len(line) or line[x] != line[start]:
            out.append((start, line[start], x - start))
            start = x
    return out


def _broken(x, y, n, long, phase):
    """The parts of a line where the wave has foam."""
    on = [q for q in range(x, x + n) if math.sin(q / long + phase) > 0.35]
    return [(on[0], y, len(on), 1)] if on and on[-1] - on[0] + 1 == len(on) else \
        [(q, y, 1, 1) for q in on]


def mirror(sheet, c, sea, masks):
    """What the water shows of something above it. masks: [(mask, colour)], back to front."""
    tint, deep, _foam, _rim = c.look["water"]
    h = sheet.h
    parts = 4                                           # deeper water shows less of it
    for m, colour in masks:
        out = [blank(h) for _ in range(parts)]
        for y in range(sea + 1, h):
            up = _seen(y, sea)
            if up < 0:
                break
            if m[up]:
                sway = round(math.sin(y * 1.3) * 1.4 * (y - sea) / 12)
                row = m[up] << sway if sway >= 0 else m[up] >> -sway
                out[min(parts - 1, int(_depth(y, sea, h) * parts))][y] = row
        for i, part in enumerate(out):
            if any(part):
                shade = mix(mix(colour, tint, 0.42), deep, 0.82 * (i + 0.4) / parts)
                sheet.mask(part, shade, 0.9 - 0.15 * i)


def shore(lay):
    """The line of the beach, by column."""
    middle = lay.w * 0.66
    return [lay.road + round(math.sin(x / 21 + 1) * 3 + abs(x - middle) * 0.09) - 3
            for x in range(lay.w)]


def _front(sheet, c, lay, place, state):
    """What is in front of the great ship: the beach, or the place where the boat goes."""
    if lay.beach:
        sand, dark, foam, wet = c.look["sand"]
        line = shore(lay)
        edge = TEAL if state == "break" else foam
        near = blank(sheet.h)
        for x, y in enumerate(line):
            if 0 <= y < sheet.h:
                near[y] |= 1 << x
        body = below(sheet.h, line)
        sheet.light([cut(m, body) for m in halo(near, sheet.w, lambda d: 0.5 * 0.7 ** d, 5, 4)],
                    edge, 0.6)
        sheet.mask(body, sand)
        sheet.mask([r << 0 for r in [0, 0] + near[:-2]], wet)
        land_dark = [[y + 6 + 30 * (i + 0.5) / 4 for y in line] for i in range(4)]
        for i, edge_line in enumerate(land_dark):
            sheet.mask(below(sheet.h, [round(y) for y in edge_line]), mix(sand, dark, (i + 1) / 4))
        sheet.mask(near, mix(edge, WHITE, 0.4))
        leaf = c.look["isle"][2]
        for x, down, size in ((20, 9, 1.6), (36, 11, 1.1)):
            if sheet.w >= 100:
                palm(sheet, x, line[x] + down, size, mix(dark, (0, 0, 0), 0.4), leaf)
    elif lay.landmark:
        PLACES.draw(sheet, c, place, sheet.w - WIDE - 3, lay.road + 1)
        tint, _deep, foam, _rim = c.look["water"]
        x = sheet.w - WIDE - 5
        sheet.cells([(x + i * 7 % WIDE, lay.road + 2 + i % 2, 5, 1) for i in range(5)], foam, 0.55)


def _sailing(sheet, c, lay, y, wake):
    x, s = lay.leader, lay.size
    lamp = max(0.0, c.stars) * 0.75
    if lamp > 0.1:
        land.lantern(sheet, x + round(20 * s), y - round(12 * s), 28, lamp)
    ships.boat(sheet, c, x, y, s)
    ships.in_the_water(sheet, c, x, y, s, wake)


def _camp(sheet, c, lay, flicker):
    """The boat lies on the beach, and two travellers sit at a fire."""
    w = sheet.w
    line = [y + 9 for y in shore(lay)]
    x = round(w * 0.7) if w >= 130 else max(18, min(w // 2, w - 24))
    land.lantern(sheet, x + 2, line[min(w - 1, x + 2)] - 4, 36, (0.95, 0.88, 0.92)[flicker])
    if w >= 130:
        at = round(w * 0.42)
        ships.boat(sheet, c, at, line[at] + 2, 0.4, skipper=False, lamp=False)
    figures.by_the_fire(sheet, c, x, line, flicker)


_HOUSE, _ROOF = rgb("4A7AA0"), rgb("A8D0E4")


def _harbour(sheet, c, lay):
    """The town on its hill, and the lighthouse."""
    w, sea = sheet.w, lay.sea
    x0 = w - 44 if w >= 120 else w * 3 // 4
    half = min(62, w // 2)
    isle(sheet, c, x0, sea + 1, half, 17)
    r = random.Random(5)
    windows = blank(sheet.h)
    for i in range(9):
        x = x0 - 36 + i * 8
        up = int(17 * math.sqrt(max(0.0, 1 - ((x - x0) / 62) ** 2)))
        wide, tall = r.randint(6, 9), r.randint(7, 13)
        top = sea - up - tall + 5
        sheet.rect(x, top, wide, tall, lit(c, _HOUSE))
        sheet.rect(x, top, wide, 1, lit(c, _ROOF))
        for row in (top + 3, top + 4):
            if 0 <= row < sheet.h:
                windows[row] |= span(x + 2, x + 4)
    sheet.light(halo(windows, w, lambda d: 0.6 * 0.75 ** d, 5, 4), AMBER, 0.6)
    sheet.mask(windows, rgb("FFF0B8"))
    lighthouse(sheet, c, x0 + 4, sea - 12, max(8, min(50, sea - 34)), 130)
    mirror(sheet, c, sea, [(windows, rgb("FFC870")),
                           (box(sheet.h, x0 + 1, 0, 6, sea - 12), rgb("9CD8D0"))])


def lighthouse(sheet, c, x, y, tall, beam):
    """A round stone tower with a light that is seen from far away. y: its foot."""
    top = y - tall
    masks = soft(sheet.w, sheet.h, x - beam, top - 24, x + beam, top + 16, lambda i, j: 0.0 if
                 abs(i - x) < 6 or abs(j - top + 4) >= 1 + abs(i - x) * 0.16 else
                 0.5 * (1 - abs(i - x) / beam), 4)
    sheet.light(masks, rgb("FFE08A"), 0.5)
    face, side, edge = rgb("4C6284"), rgb("2C3C5C"), rgb("A8C8DC")
    for part, colour in ((0, face), (1, rgb("2E7C8C"))):
        sheet.cells([(round(x - q), j, round(x + q) - round(x - q), 1) for j in range(top, y)
                     for q in [5 + 2 * (j - top) / tall] if (j - top) // 8 % 2 == part], colour)
    sheet.cells([(x + 1, j, round(5 + 2 * (j - top) / tall) - 1, 1) for j in range(top, y)], side, 0.6)
    sheet.cells([(round(x - 5 - 2 * (j - top) / tall), j, 1, 1) for j in range(top, y)], edge, 0.7)
    sheet.cells([(x - 1, j, 2, 3) for j in range(top + 4, y - 3, 8)], rgb("FFF3C8"))
    sheet.cells([(x - 7, top - 1, 14, 1), (x - 3, top - 7, 6, 1), (x - 2, top - 8, 4, 1),
                 (x - 1, top - 9, 2, 1)], side)
    sheet.rect(x - 7, top - 2, 14, 1, edge, 0.8)
    lamp = box(sheet.h, x - 2, top - 6, 4, 5)
    sheet.light(halo(lamp, sheet.w, lambda d: 0.9 * 0.8 ** d, 9, 5), rgb("FFC04A"), 0.7)
    sheet.mask(lamp, rgb("FFF3C8"))


# where the boats of the harbour come from: (part of the width, part of the water, size)
_BOATS = ((0.12, 0.45, 0.34), (0.29, 0.28, 0.26), (0.66, 0.62, 0.34), (0.58, 0.25, 0.24),
          (0.81, 0.47, 0.34), (0.93, 0.3, 0.26), (0.08, 0.84, 0.44), (0.89, 0.95, 0.48))


def _come_to_meet(sheet, c, lay, share, fade, harbour):
    """Little boats with lamps come out to meet us; share: how many are here already."""
    deep = max(6, lay.road + (8 if harbour else -4) - lay.sea)
    free = range(lay.leader - 26, lay.leader + 24)      # not over our own boat
    spots = [(round(sheet.w * x), lay.sea + round(deep * y), s) for x, y, s in _BOATS]
    if lay.landmark:
        spots = [(round(x * (sheet.w - WIDE - 8) / sheet.w), y, s) for x, y, s in spots]
    spots = [q for q in spots if q[0] not in free or q[1] < lay.road - 36]
    lamps = blank(sheet.h)
    part = Stub(sheet, fade)
    for x, y, s in spots[:math.ceil(len(spots) * share)]:
        col, row = ships.canoe(part, c, x, y, s)
        for j in (row, row + 1):
            if 0 <= j < sheet.h:
                lamps[j] |= span(col, col + 2)
    sheet.light(halo(lamps, sheet.w, lambda d: 0.9 * 0.74 ** d, 9, 5), GLOW, 0.6 * fade)
    sheet.mask(lamps, rgb("FFF6C8"), fade)


class Stub:
    """A Sheet on which everything is painted a bit weaker."""

    def __init__(self, sheet, a):
        self.sheet, self.a, self.h, self.w = sheet, a, sheet.h, sheet.w

    def rect(self, x, y, w, h, colour, a=1.0):
        self.sheet.rect(x, y, w, h, colour, a * self.a)

    def cells(self, found, colour, a=1.0):
        self.sheet.cells(found, colour, a * self.a)


def _watch(sheet, c, lay):
    """Our own boat, small and quiet; somebody stands up to see better."""
    x, y = 46, lay.road
    ships.boat(sheet, c, x, y, 0.62, lamp=False)
    lines = figures.person(figures.MATE)
    figures.sprite(sheet, lines, x + 7, y - 3 - len(lines), figures.palette(c))
    figures.rim(sheet, lines, x + 7, y - 3 - len(lines), 0.6)
    ships.in_the_water(sheet, c, x, y, 0.62)


# ───────────────────────── the mini mode ─────────────────────────

class MiniSea(MiniStage, SeaScene):
    """The low window: the small boat, the name, the time and a button."""

    def _view(self, c, w, h, panel):
        m = self.moment
        sea, beat = max(3, h - 10), self._frame()[1]
        rest = m.state in ("break", "rest")
        size = 0.46
        half = ships.reach(size)
        x = half + 2 + round(max(0, panel - 2 * half - 6) * m.progress)
        water_at = h - 5

        def back(sheet):
            land.sky(sheet, c, sea + 1)
            land.stars(sheet, c, max(1, sea - 4), seed=3)
            water(sheet, c, sea)

        def boat(sheet, pose):
            if rest:
                sand, dark, foam, _wet = c.look["sand"]
                line = [h - 5 + round(math.sin(q / 9)) for q in range(w)]
                sheet.mask(below(h, line), sand)
                sheet.mask(below(h, [y + 3 for y in line]), dark)
                sheet.cells([(q, y, 1, 1) for q, y in enumerate(line)], foam, 0.6)
                at = max(18, min(panel - 14, panel // 2))
                land.lantern(sheet, at + 2, line[min(w - 1, at)] - 3, 26, 0.9)
                figures.by_the_fire(sheet, c, at, line, pose, second=panel >= 60)
                return
            y = water_at - (pose in (3, 4, 5, 6))
            if c.stars > 0.15:
                land.lantern(sheet, x + 9, y - 5, 24, 0.75 * c.stars)
            ships.boat(sheet, c, x, y, size, skipper=False)
            ships.in_the_water(sheet, c, x, y, size, (pose + 1) // 2)
        out = [self._keep("sky", step_of(c.hour), back)]
        if panel >= 28:
            pose = 0 if beat is None else beat % 3 if rest else beat % 8 + 1
            out.append(self._keep(("boat", pose), (step_of(c.hour), x, panel, rest),
                                  lambda sheet: boat(sheet, pose)))
        return out

    def _behind_words(self, sheet, c, panel):
        sheet.rect(panel, 0, sheet.w - panel, sheet.h, mix(c.shadow, rgb("071026"), 0.5), 0.85)
