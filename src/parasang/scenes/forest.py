"""The forest: the time is four giant trees that grew into numbers, and three people walk by.

What a page needs to know is in stage.py. By day and before the start the trees
are dark in the pale mist; the line in them is lit while the time runs, in a
break, and when it gets dark. A break is rain, under the roof of a shelter; the
goal is the top of a mountain above the clouds. The rare sight is a white
elephant that walks by between the trees.
"""
import math
import random
from functools import lru_cache

from parasang.art import pixel
from parasang.scenes import digits, figures, land, stage, trees
from parasang.scenes.animals import FUR, MONKEY, WHITE_ONE, elephant
from parasang.scenes.cells import below, blank, cut, disc, halo, join, move, soft, span
from parasang.scenes.forest_places import PLACES
from parasang.scenes.hours import GLOW, contrast, lit, mix, mixed, rgb, step_of, table
from parasang.scenes.pen import WIDE
from parasang.scenes.stage import MiniStage, Stage

# sky: the mist between the trunks. bark: face, side, edge, weave, dark. leaf: bright, middle,
# shade. moss: the ground, deeper, the nearest. veil: the mist behind the time, and how much of
# it. rays, flies: how much light falls between the trunks, how many fireflies there are.
_LOOKS = table({
    "night": dict(
        sky="050E18 081A26 0E2A34 143C40 1C5050 2A6A60", bark="34465A 16222E 78A8B0 44607A 22323E",
        leaf="5CC09C 2E7C70 174A4C", moss="143E3C 0C2A2C 061618", groove="22323E",
        veil="06161E", mist=0.5, rays=0.0, flies=0.6,
        ink="FFE2B0 050E18", cloth="7A3630 40202A C8BCE0 1B1434 6A3E2A",
        moon="E4F4EC 9CC4C0", air="7C9CB4", stars=1.0),
    "dawn": dict(
        sky="4A4668 7A6480 B08890 E0B0A0 F6D4B4 FFF0D0", bark="5A3238 34202E B87058 6A3E40 40242C",
        leaf="F0D498 B4B080 86927A", moss="8E8C68 5C605A 32344A", groove="7E3C28",
        veil="FBE2C6", mist=0.95, rays=0.9, flies=0.0,
        ink="FFF4E0 32284A", cloth="8A3426 4A1A1C FFE3C0 2E1428 6A3E2A",
        moon="FFF0E4 D8A8B0", air="F0D4C0", stars=0.1),
    "day": dict(
        sky="3C7C5C 5E9C68 8CBC7C B8D898 DCEEB8 F8FCD8", bark="5E3820 341E14 C08848 704628 442816",
        leaf="D8F480 78BC4C 56A048", moss="62A050 37743E 1C4A30", groove="8C4216",
        veil="ECF8CC", mist=0.95, rays=1.0, flies=0.0,
        ink="FFFFFF 1C4A30", cloth="8A3426 4A1A1C FFF6E0 6A4026 7A4A30",
        moon="F4F8F4 C8DCE0", air="FFFFFF", stars=0.0),
    "dusk": dict(
        sky="0C2024 16383A 2C5C50 5C8C62 B0B870 F4D890", bark="6E4630 2E1C1A E8A864 8E6040 4A2C22",
        leaf="A8CC5C 528E42 28603A", moss="2A5A3C 173A2C 0A1E1A", groove="4A2C22",
        veil="0C2622", mist=0.86, rays=0.8, flies=1.0,
        ink="FFE2B0 061210", cloth="8A3426 4A1A1C FFE0B0 1E0A10 6A3E2A",
        moon="F6EBD0 B8B0A8", air="E0C8A0", stars=0.4),
})
TINT = rgb("FFCF6A")
# (who, how far behind the leader, how much of the lantern reaches them)
WALKERS = (("leader", 0, 0.85), ("mate", 17, 0.5), ("mate", 31, 0.4))


@lru_cache(maxsize=16)
def colours(step):
    """Everything in the forest that has a colour in this step of the day."""
    c = mixed(_LOOKS, step)
    c.wall, c.side, c.edge, c.mid, c.dark_bark = c.look["bark"]
    c.leaf, c.moss = c.look["leaf"], c.look["moss"]
    c.groove, c.veil, c.ground = c.look["groove"][0], c.look["veil"][0], c.moss[2]
    c.mist, c.rays, c.flies = (c.look[k][0][0] for k in ("mist", "rays", "flies"))
    c.dark = contrast(c.wall, c.veil) < 4 or c.mist < 0.8
    return c


class Layout(stage.Layout):
    """Where things are in the forest, in art pixels."""

    head = 10                           # the crowns of the trees
    under_name = 60

    def rooms(self, m):
        best = 52 if m.state in ("break", "rest") else 34
        return ((best, True, True), (min(best, 44), True, True), (28, True, True),
                (9, False, True), (4, False, False), (0, False, False))

    def more(self, m):
        self.horizon = self.bottom + (min(6, self.room) if m.state != "done" else -10)
        self.shelter = m.state in ("break", "rest") and self.people
        if self.shelter and self.room < 44:
            self.people = self.shelter = False
        self.landmark = self.with_landmark(m) and not self.shelter
        end = self.w - (WIDE + 4 if self.landmark else 4)
        self.walkers = 3 if end >= 70 else 2 if end >= 46 else 1
        first = min(end - 15, (4, 20, 34)[self.walkers - 1])
        self.leader = first + round((end - 15 - first) * m.progress)


class ForestScene(Stage):
    """The forest for the timer page."""

    colours = staticmethod(colours)
    place_number = staticmethod(PLACES.number)
    keep = 72
    solid = True
    tint = TINT

    def _sheets(self, w, h, s):
        m, c = self.moment, self._light()
        lay = Layout(w, h, s, m)
        self.name_at = lay.name_y, lay.name_k
        event, part = self._event()
        if event == "rare":
            self.name_at = None                 # no name in this picture
            return self._elephant(c, lay, part)
        if m.state == "done":
            out = self._top(c, lay, part * 1.4 if event == "goal" else 1.0)
        else:
            out = self._wood(c, lay, event, part)
        if lay.name:
            out.append(self._keep("name", (lay.name, lay.name_y, m.state == "break", step_of(c.hour)),
                                  lambda sheet: stage.name_on(sheet, c, lay, m.state == "break")))
        if m.state == "done" and m.time:
            out.append(self._keep("sum", (m.time, lay.road),
                                  lambda sheet: stage.sum_on(sheet, c, lay, m.time)))
        return out

    def _wood(self, c, lay, event, part):
        m, k = self.moment, lay.k
        tint, light = self._tint()
        base = lay.key(), step_of(c.hour), lay.horizon, m.state == "break"
        line = trees.hill(lay.w, lay.road, 8, 2.4)
        front = self._keep("front", (base, m.place if lay.landmark else None),
                           lambda sheet: _front(sheet, c, lay, line, m))
        out = [self._keep("back", (base, lay.name, lay.name_y, m.state), lambda sheet: _back(
            sheet, c, lay, m.state), front.cover)]
        spots = digits.spots(m.time, lay.x, k)
        key = base, tint, light
        if light:
            out += [self._keep(name, key, lambda sheet: digits.shine(
                sheet, m.time, i, lay.x, lay.top, k, tint, light, whole=True), front.cover)
                for name, i in self._shines(spots)]
        out += [self._keep(("time", ch, x), key, lambda sheet: trees.tree(
            sheet, ch, x, lay.top, k, c, tint, light), front.cover) for ch, x in spots]
        out.append(front)
        if lay.people:
            out += self._people(c, lay, line, base)
        if event == "goal":
            share = min(1.0, part * 1.5), min(1.0, (1 - part) * 5)
            out.append(self._keep("lamps", (base, lay.leader, share),
                                  lambda sheet: _lamps(sheet, c, lay, line, *share)))
        return out

    def _people(self, c, lay, line, base):
        m, beat = self.moment, self._frame()[1]
        out = []
        if lay.k >= 7 and m.state != "break":           # a monkey sits in the last tree
            up = beat is not None and beat % 24 in (3, 4, 9)
            at = lay.x + lay.wide - round(lay.k * 1.3), lay.top - lay.k - 8 - up
            fur = dict(FUR, b=mix(FUR["b"], c.edge, 0.4 * min(1.0, c.stars * 1.5)))
            out.append(self._keep("monkey", (base, at), lambda sheet: figures.sprite(
                sheet, figures.rows(MONKEY), *at, fur)))
        if lay.shelter:
            wet = m.state == "break"
            if wet:
                drops = 0 if beat is None else beat % 3
                walls = digits.shapes(lay.h, m.time, lay.x, lay.top, lay.k)[0]
                out.append(self._keep(("rain", drops), (base, m.time), lambda sheet: _rain(
                    sheet, c, lay, drops, walls)))
            swing = 0 if beat is None else beat % 4
            out.append(self._keep(("shelter", swing), (base, wet),
                                  lambda sheet: _shelter(sheet, c, line, swing, wet)))
        else:
            pose = 0 if beat is None else beat % 4 + 1

            def walk(sheet):
                lamp = figures.lamp(line, lay.leader)
                land.lantern(sheet, *lamp, 30, 0.35 + 0.5 * max(c.flies, c.stars),
                             colour=rgb("FFA03C"))
                figures.caravan(sheet, c, lay.leader, line, lay.walkers, pose, WALKERS)
            out.append(self._keep(("walk", pose), (base, lay.leader, lay.walkers), walk))
        if c.flies > 0.1 and m.state != "break":
            blink = None if beat is None else beat % 6
            out.append(self._keep(("flies", blink), base, lambda sheet: flies(
                sheet, round(16 * c.flies), lay.bottom + 4, lay.road + 16, blink)))
        return out

    def _top(self, c, lay, share):
        """The goal: the top of the mountain, and the clouds are under us."""
        key = lay.key()
        return [self._keep("top", key, lambda sheet: _mountain(sheet, c, lay)),
                self._keep("path", (key, min(1.0, share)),
                           lambda sheet: _path(sheet, c, lay, min(1.0, share))),
                self._keep("clouds", key, lambda sheet: _clouds_in_front(sheet, lay))]

    def _elephant(self, c, lay, part):
        """A white elephant between the trees. We stand still and let it pass."""
        w, h, m = lay.w, lay.h, self.moment
        key = lay.key(), step_of(c.hour)
        way = max(16, min(lay.road - 6, round(lay.road * 0.83)))        # where it walks
        s = min(1.42, max(0.25, (way - 26) / 60), max(0.25, w / 118))
        line = trees.hill(w, way, 8, 2)
        near = trees.hill(w, lay.road, 1, 3, 30)
        x = round(w / 2 - 6 * s + (part - 0.5) * 34 * s)
        body = [mix(v, lit(c, v), 0.55) for v in WHITE_ONE]

        def back(sheet):
            far = way - round(20 * s)
            _between(sheet, c, far, 21, w * 0.53, round(h * 0.2))
            trees.mist(sheet, far - 34, far + 4, mix(c.veil, c.sky[1], 0.4), 0.5)
            trees.meadow(sheet, trees.hill(w, far, 3), c.moss[:2], c.leaf)
            sheet.light(soft(w, h, 0, 0, w, way, lambda i, j: 0.8 * max(0.0, 1 - math.hypot(
                (i - w * 0.55) / 82, (j - way + 50 * s) / 64)) ** 1.4, 5), rgb("FFF0C0"), 0.32)
            trees.meadow(sheet, line, c.moss[:2], c.leaf, 8)

        def front(sheet):
            _old_trunks(sheet, c)
            r = random.Random(4)
            sheet.cells([(q, line[q] + 1, 1, r.randint(2, 5)) for q in
                         (r.randrange(w) for _ in range(w // 2))], c.leaf[1])
            trees.meadow(sheet, near, c.moss[:2], c.leaf, 1, 80)
            if way >= 40 and w >= 70:
                land.lantern(sheet, *figures.lamp(near, 34), 24, 0.6, colour=rgb("FFA03C"))
                figures.caravan(sheet, c, 34, near, 2, 0, (WALKERS[0], ("mate", 14, 0.5)))
            if c.flies > 0.1:
                flies(sheet, round(9 * c.flies), 34, max(36, way - 20), None, 6)
        return [self._keep("far wood", key, back),
                self._keep("elephant", (key, part), lambda sheet: elephant(
                    sheet, x, line[min(w - 1, max(0, x))] + 3, s, body, True, part * 3.5 % 1)),
                self._keep("old trunks", key, front),
                self._keep("small time", (key, m.time),
                           lambda sheet: stage.time_on(sheet, c, m.time))]


# ───────────────────────── the parts of the picture ─────────────────────────

def _between(sheet, c, foot, seed, x, y, r=0):
    """The mist, the light at x, y (r: with a moon of this size), the trunks, the leaves."""
    w, h = sheet.w, sheet.h
    land.sky(sheet, c, foot + 6)
    glow = mix(c.sky[5], c.moon[0], c.stars)
    far = 78 * max(0.4, min(1.4, w / 180))
    sheet.light(soft(w, h, x - far, y - far, x + far, min(foot + 8, y + far), lambda i, j: 0.8 * max(
        0.0, 1 - math.hypot(i - x, (j - y) * 0.8) / far) ** 1.6, 5), glow, 0.6 - 0.4 * c.stars)
    if r:
        sheet.mask(disc(h, x, y, r), mix(c.sky[2], c.moon[0], min(1.0, c.stars * 1.6 - 0.6)))
        sheet.mask(cut(disc(h, x, y, r), disc(h, x - r * 0.3, y - r * 0.2, r)),
                   mix(c.sky[2], c.moon[1], min(1.0, c.stars * 1.6 - 0.6)))
    trees.trunks(sheet, c, foot, seed, (round(x), round(y)), c.rays)
    trees.roof(sheet, c, seed + 1)


def _back(sheet, c, lay, state):
    w = sheet.w
    night = c.stars >= 0.6 and c.moon_at is not None and state != "break"      # no moon in the rain
    if night:
        x, y, r = land.in_the_sky(c.moon_at, lay, 0.055)
    else:                                   # the sun is behind the leaves: only its light
        way = c.sun_at if c.sun_at is not None else 0 if c.hour < 12 else 1
        x, y, r = w * (0.2 + 0.55 * way), round(sheet.h * 0.2), 0
    _between(sheet, c, lay.horizon, 3, x, y, r)
    if lay.name:
        half = pixel.text_size(lay.name, lay.name_k)[0] / 2 + 16
        trees.shade(sheet, w / 2, lay.name_y + lay.name_h / 2, half, 15, c.shadow, 0.75)
    tall = 5 * lay.k
    trees.mist(sheet, lay.bottom - tall, lay.horizon + 3, c.veil, c.mist)
    trees.meadow(sheet, trees.hill(w, lay.horizon, 3), c.moss[:2], c.leaf)


def _front(sheet, c, lay, line, m):
    """The ground where they walk, and the dark one that is nearest."""
    w = sheet.w
    trees.meadow(sheet, line, c.moss[:2], c.leaf, 8)
    if m.state == "break":                  # puddles
        for x, half in ((22, 26), (54, 14)):
            if w < 100:
                break
            y = line[x] + 12
            sheet.mask(_oval(sheet.h, x, y, half, 4), mix(c.moss[0], c.sky[4], 0.5))
            sheet.cells([(x - half // 2, y - 1, half // 2, 1), (x, y + 1, half // 3, 1)],
                        mix(c.leaf[0], c.sky[5], 0.5), 0.6)
    near = trees.hill(w, lay.road + 32, 1, 3, 30)
    trees.meadow(sheet, near, (c.moss[2], mix(c.moss[2], (0, 0, 0), 0.3)))
    if sheet.h - lay.road > 16 and w >= 60:
        trees.fern(sheet, c, 10, lay.road + 21, 1.4)
        if m.state != "break":
            trees.fern(sheet, c, w - 8, lay.road + 25, 1.5, -1)
    if lay.landmark:
        x = w - WIDE - 3
        PLACES.draw(sheet, c, m.place, x, max(line[x:x + WIDE]))
        r = random.Random(2)
        sheet.cells([(q, line[q] - tall + 2, 1, tall) for q, tall in
                     ((r.randrange(x - 2, w), r.randint(1, 3)) for _ in range(14))], c.leaf[1])


def _oval(h, x, y, half, tall):
    out = blank(h)
    for row in range(max(0, y - tall), min(h, y + tall)):
        wide = half * math.sqrt(1 - ((row + 0.5 - y) / tall) ** 2)
        out[row] = span(round(x - wide), round(x + wide))
    return out


def flies(sheet, n, y0, y1, blink=None, seed=2):
    """Fireflies. blink: each of them is dark for a while, not all at the same time."""
    r, m = random.Random(seed), blank(sheet.h)
    for i in range(max(1, n * sheet.w // 180)):
        x, y = r.randrange(3, max(4, sheet.w - 3)), r.randrange(y0, max(y0 + 1, y1))
        if 0 <= y < sheet.h and (blink is None or (blink + i) % 6 < 4):
            m[y] |= 1 << x
    sheet.light(halo(m, sheet.w, lambda d: (0.7, 0.35, 0.15)[d - 1], 3, 3), rgb("E8FF8A"), 0.7)
    sheet.mask(m, rgb("FBFFD0"))


def _rain(sheet, c, lay, phase, walls):
    """It falls in front of everything, but not over the time."""
    r = random.Random(9 + phase)
    masks = blank(sheet.h), blank(sheet.h)
    for i in range(sheet.w * 150 // 180):
        x, y = r.randrange(sheet.w), r.randrange(0, max(1, lay.road + 20))
        for j in range(y, min(sheet.h, y + r.randint(3, 7))):
            masks[i % 2][j] |= 1 << x
    drop = mix(rgb("A8E8E0"), (1, 1, 1), 0.7 * (1 - c.stars))
    for m, a in zip(masks, (0.24, 0.42)):
        sheet.mask(cut(m, walls), drop, a)


def _shelter(sheet, c, line, swing, wet):
    """A wooden roof beside the road, with a bench and a lamp. swing: the lamp moves."""
    w = sheet.w
    x0 = w - 96 if w >= 130 else max(0, (w - 76) // 2)
    x1, mid = x0 + 76, x0 + 38
    y = line[min(w - 1, mid)] + 2
    wood, dark, bench = (lit(c, rgb(v)) for v in ("8A6248", "4A3438", "D8A070"))
    glow = 0.5 + 0.45 * c.stars
    sheet.light(soft(w, sheet.h, mid - 50, y - 50, mid + 50, y + 32, lambda i, j: glow * max(
        0.0, 1 - math.hypot(i - mid, (j - y + 12) * 1.25) / 48) ** 1.2, 5), rgb("FF9A3C"), 0.6)
    sheet.rect(x0 + 5, y - 28, x1 - x0 - 9, 25, rgb("4A2C24"), 0.6)
    look = figures.palette(c)
    look.update(c=rgb("9A4A3A"), d=rgb("5A2830"))
    sitter = figures.rows(figures.SITTER)
    for x, flip in ((x0 + 16, False), (x0 + 47, True)):
        figures.sprite(sheet, sitter, x, y - 14, look, flip)
    figures.rim(sheet, sitter, x0 + 16, y - 14, 0.8)
    sheet.rect(x0 + 5, y - 5, x1 - x0 - 10, 2, bench)
    sheet.rect(x0 + 5, y - 3, x1 - x0 - 10, 1, dark)
    sheet.cells([(x, y - 30, 2, 32) for x in (x0 + 7, x1 - 9)], wood)
    sheet.cells([(x, y - 3, 2, 5) for x in (x0 + 14, x1 - 16)], dark)
    for j in range(12):
        a, b = x0 - 2 + int((11 - j) * 1.7), x1 + 2 - int((11 - j) * 1.7)
        sheet.rect(a, y - 40 + j, b - a, 1, mix(c.leaf[1], c.moss[1], 0.65 if j % 3 == 2 else 0.2))
        sheet.rect(a, y - 40 + j, 2, 1, c.leaf[0])
    sheet.rect(x0 + 18, y - 41, x1 - x0 - 36, 1, c.leaf[0])
    if wet:
        sheet.cells([(x, y - 28, 1, 2 + (x + swing) % 3) for x in range(x0 - 1, x1 + 2, 5)],
                    rgb("A8E8E0"), 0.8)
    sway = (0, 1, 0, -1)[swing]
    lamp = blank(sheet.h)
    for j in range(y - 24, y - 20):
        if 0 <= j < sheet.h:
            lamp[j] = span(mid - 1 + sway, mid + 2 + sway)
    sheet.rect(mid, y - 28, 1, 4, dark)
    sheet.light(halo(lamp, w, lambda d: 0.9 * 0.75 ** d, 7, 5), rgb("FFB04C"), 0.75)
    sheet.mask(lamp, rgb("FFF3C8"))
    figures.sprite(sheet, figures.rows(MONKEY), mid - 4, y - 13, FUR)


def _lamps(sheet, c, lay, line, share, fade):
    """Lamps on sticks light up along the way; share: how many are lit already."""
    w = sheet.w
    r = random.Random(12)
    spots = []
    for i in range(max(3, w // 12)):
        x = max(0, min(w - 3, i * 12 + r.randrange(2, 9)))
        up = r.choice((3, 8, 13)) if lay.people else 1
        spots.append((x, line[x] - up - 6, abs(x - lay.leader)))
    spots = sorted(spots, key=lambda q: q[2])[:math.ceil(len(spots) * share)]
    sheet.cells([(x, y, 1, 7) for x, y, _far in spots], lit(c, rgb("6A4630")), fade)
    lamps = blank(sheet.h)
    for x, y, _far in spots:
        for j in range(y - 3, y):
            if 0 <= j < sheet.h:
                lamps[j] |= span(x - 1, x + 2)
    sheet.light(halo(lamps, w, lambda d: 0.85 * 0.76 ** d, 8, 5), GLOW, 0.65 * fade)
    sheet.mask(lamps, rgb("FFF3C8"), fade)


# the mountain of the goal

def _size(lay):
    """(the row of its flat top, how big everything is)"""
    big = min(1.0, max(0.3, (lay.road - 14) / 156), max(0.3, lay.w / 150))
    return max(8, lay.road - round(87 * big)), big


def _slope(w, x0, top, flat, slope):
    return [round(top + max(0.0, abs(x - x0) - flat) * slope + math.sin(x / 5)) for x in range(w)]


def _clouds(sheet, y0, amp, colour, edge, seed, k):
    """A sea of clouds: round heads with a bright rim."""
    r = random.Random(seed)
    m = blank(sheet.h)
    for x in range(-10, sheet.w + 15, 7):
        size = r.randint(max(1, k - 4), k + 4)
        m = join(m, disc(sheet.h, x, y0 + r.randint(-amp, amp) + size * 0.6, size))
    m = join(m, below(sheet.h, [y0 + 8] * sheet.w))
    sheet.mask(m, colour)
    rim = cut(m, move(m, 0, 1))
    sheet.mask([a & b for a, b in zip(move(rim, 0, 1), m)], mix(colour, edge, 0.5))
    sheet.mask(rim, edge)


def _mountain(sheet, c, lay):
    w, h = sheet.w, sheet.h
    top, big = _size(lay)
    hz = min(h, lay.road - round(21 * big))
    land.bands(sheet, [rgb(v) for v in "040A1C 08142C 10284A 1E4468 3E7088 8CB4AC".split()], 0, hz)
    land.stars(sheet, c, max(1, round(hz * 0.8)), 12)
    r = max(3, round(20 * big))
    land.moon(sheet, c, round(w * 0.7), max(r + 3, top - round(38 * big)), r)
    far = _slope(w, w * 0.83, hz - 30 * big, 0, 0.7)
    sheet.mask(below(h, far), rgb("2C5A72"))
    _clouds(sheet, hz - round(14 * big), 3, rgb("3A6880"), rgb("8CC0C4"), 3, 9)
    x0, flat = w * 0.4, 20 * big
    line = _slope(w, x0, top, flat, 1.0)
    body = below(h, line)
    sheet.mask(body, rgb("1E4440"))
    sheet.mask([row & ~span(0, x0 + 12 * big + math.sin(y / 6) * 5) for y, row in enumerate(body)],
               rgb("2C5C51"))
    sheet.cells([(x, y, 1, 1) for x, y in enumerate(line)], rgb("8CD8B0"))
    r, bushes = random.Random(8), trees.Leaves(h)
    for i in range(round(46 * big * min(1.0, w / 180))):
        x = r.randrange(round(w * 0.05), max(1 + round(w * 0.05), round(w * 0.84)))
        y0 = line[min(w - 1, x)] + 6
        bushes.add(x, r.randrange(y0, max(y0 + 1, lay.road + 5)), r.randint(3, 6) * big, i)
    bushes.paint(sheet, c.leaf)


def _path(sheet, c, lay, share):
    """Lamps show the way up, and we stand on the top."""
    w = sheet.w
    top, big = _size(lay)
    lamps = blank(sheet.h)
    for i in range(18, 0, -1):              # from the clouds up to the top
        t = (i - 1) / 17
        x = round(w * 0.49 + math.sin(t * 9) * (6 + t * 22) * big)
        y = round(top + (8 + t * 70) * big)
        if (18 - i) / 18 < share:
            for j in (y, y + 1):
                if 0 <= j < sheet.h:
                    lamps[j] |= span(x, x + 1)
    sheet.light(halo(lamps, w, lambda d: 0.7 * 0.72 ** d, 5, 4), rgb("FFB04C"), 0.7)
    sheet.mask(lamps, rgb("FFF3C8"))
    if big < 0.55:
        return
    x = round(w * 0.4)
    line = _slope(w, w * 0.4, top, 20 * big, 1.0)
    land.lantern(sheet, *figures.lamp(line, x), 30, 0.85, colour=rgb("FFA03C"))
    figures.caravan(sheet, c, x, line, 3 if big > 0.8 else 2, 0, WALKERS)


def _clouds_in_front(sheet, lay):
    _top, big = _size(lay)
    for y, amp, colour, edge, seed, k in ((-19, 4, "5C94A0", "D0F0E4", 5, 12),
                                          (1, 4, "3E7488", "9CCCD0", 9, 13),
                                          (19, 2, "1A3A56", "5C94A8", 6, 13)):
        _clouds(sheet, lay.road + round(y * big), amp, rgb(colour), rgb(edge), seed,
                max(5, round(k * big)))


def _old_trunks(sheet, c):
    """Two old trunks close to us, at the edges."""
    w, h = sheet.w, sheet.h
    if w < 90:
        return
    bark, crack = mix(c.moss[2], c.side, 0.35), mix(c.moss[2], (0, 0, 0), 0.35)
    lines = ((1 << w + 5) - 1) // 31
    for x, wide, side in ((5, 22, -1), (w - 3, 18, 1)):
        m = blank(h)
        for y in range(h):
            half = wide / 2 + max(0, y - h * 0.7) * 0.3
            at = x - math.sin(y / 19) * 2
            m[y] = span(max(0, round(at - half)), min(w, round(at + half)))
        sheet.mask(m, bark)
        sheet.mask([row & lines << round(math.sin(y / 8) * 1.5 + 2) for y, row in enumerate(m)],
                   crack)
        sheet.mask(cut(m, move(m, side, 0)), mix(bark, c.sky[3], 0.6))


# ───────────────────────── the mini mode ─────────────────────────

class MiniForest(MiniStage, ForestScene):
    """The low window: the travellers between the trees, the name, the time and a button."""

    def _view(self, c, w, h, panel):
        m, beat = self.moment, self._frame()[1]
        rest = m.state in ("break", "rest")
        line = trees.hill(w, h - 5, 2, 1)
        leader = 15 + round(max(0, panel - 32) * m.progress)

        def back(sheet):
            land.sky(sheet, c, h)
            sheet.cells([(x, 0, wide, h) for x, wide in
                         ((6, 7), (24, 4), (38, 3), (64, 9))], c.moss[1])
            sheet.cells([(x, 0, 1, h) for x in (6, 24, 38, 64)], mix(c.moss[1], c.sky[4], 0.5))
            leaves, r = trees.Leaves(h), random.Random(3)
            for i in range(max(2, panel // 6)):
                leaves.add(r.randrange(0, max(1, panel)), r.randrange(-6, 0), 6, i)
            leaves.paint(sheet, c.leaf)
            trees.meadow(sheet, line, c.moss[:2], c.leaf, 2, 40)

        def people(sheet, pose):
            if rest:
                at = max(18, min(panel - 14, panel // 2))
                land.lantern(sheet, at + 2, h - 8, 26, 0.9)
                figures.by_the_fire(sheet, c, at, line, pose, second=panel >= 60)
                return
            land.lantern(sheet, *figures.lamp(line, leader), 26, 0.4 + 0.45 * max(
                c.stars, c.flies), colour=rgb("FFA03C"))
            figures.caravan(sheet, c, leader, line, 2 if panel >= 50 else 1, pose, WALKERS)
        out = [self._keep("back", (step_of(c.hour), panel), back)]
        if panel >= 28:
            pose = 0 if beat is None else beat % 3 if rest else beat % 4 + 1
            out.append(self._keep(("people", pose), (step_of(c.hour), leader, panel, rest),
                                  lambda sheet: people(sheet, pose)))
        return out

    def _behind_words(self, sheet, c, panel):
        sheet.rect(panel, 0, sheet.w - panel, sheet.h, mix(c.moss[2], c.shadow, 0.5), 0.88)


