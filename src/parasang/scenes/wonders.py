"""The Book of Wonders: the screen is a page of an old painted book.

What a page needs to know is in stage.py. This theme is the calm one: the time
in gold leaf comes first, and under it there is one small picture with one thing
in it. The paper is light by day and dark blue at night. A break is tea on the
back of a sleeping turtle; the goal is the golden sun of the old books. The rare
sight is the Rukh, who leaves the picture and flies over the frame.
"""
import math
import random
from functools import lru_cache

from parasang.art import pixel
from parasang.scenes import digits, figures, land, painting, stage
from parasang.scenes.cells import blank, box, cut, grow, join, move
from parasang.scenes.hours import AMBER, contrast, mix, mixed, rgb, step_of, table
from parasang.scenes.painting import FEATHERS, GOLD, INK, LEAF_GOLD, TILE
from parasang.scenes.pen import WIDE
from parasang.scenes.plates import write
from parasang.scenes.stage import MiniStage, Stage
from parasang.scenes.wonders_places import PLACES

# paper: the page, its old spots, its ink, the frame of the picture. lapis: the blue of
# border and panel, lighter, lines.
# sky: of the small picture. hill, far: face, scales, rim. sea: the same.
_HILL, _FAR = "C87A3A DC924A F4C27A", "7AB8A4 8CC8B2 B8E4C4"
_LOOKS = table({
    "night": dict(
        paper="0C1438 080E28 FFE9B8 E8B84A", lapis="0C1C50 122A68 3C6CB0", sky="0C1C50 0E2A64 14407A",
        hill="6E4A3C 825A48 C89870", far="1C4A5E 24586C 4C8C98", sea="0E3A64 1C6A8C 6CD8D0",
        ink="FFF0C4 080E28", cloth="C8502C 7A2A24 F4ECD8 8A5226 6A3E2A",
        moon="FFE9A8 E8B84A", air="A8B0D4", stars=1.0),
    "dawn": dict(
        paper="F0D8BC DEBC9C 5A3424 8A5A2C", lapis="1A2C74 34387C A8A0E0", sky="FAE4BC FADCB0 F8C8A0",
        hill="C87A5A DC926A F4C28A", far="A8B0A0 B8C0AC E0DCC0", sea="5C8CA8 7CACC0 FFF0D8",
        ink="FFF0C4 2A0C10", cloth="1E3A8A 12205A FFE3C0 8A5226 6A3E2A",
        moon="FFE9A8 E8B84A", air="FFECDC", stars=0.2),
    "day": dict(
        paper="F2E4C0 E2CCA0 5A3424 8A5A2C", lapis="1C3C8C 2A54A8 6E94E0", sky="FAECC0 FCE4A8 F8D090",
        hill=_HILL, far=_FAR, sea="2E8CA0 4CA8B4 E8FFF0",
        ink="FFF0C4 2A0C10", cloth="1E3A8A 12205A FFF6E0 8A5226 7A4A30",
        moon="FFE9A8 E8B84A", air="FFFFFF", stars=0.0),
    "dusk": dict(
        paper="141C50 0E143C FFE9B8 E8B84A", lapis="16246C 20368C 5C7CD8", sky="1A2C78 24409A 2E4CA0",
        hill=_HILL, far="2A6A78 347A84 6CB0A8", sea="12406C 2070A0 8CE0E0",
        ink="FFF0C4 0A1030", cloth="C8502C 7A2A24 FFF0D8 8A5226 6A3E2A",
        moon="FFE9A8 E8B84A", air="F0DCD0", stars=0.7),
})
EDGE = 7                                    # the border of the page
TRAVELLERS = (("leader", 0, 0.35), ("camel", 30, 0.25), ("salt", 59, 0.2))


@lru_cache(maxsize=16)
def colours(step):
    """Everything in the book that has a colour in this step of the day."""
    c = mixed(_LOOKS, step)
    c.paper, c.old, c.brown, c.line = c.look["paper"]
    c.blue = c.look["lapis"][0]
    c.hill, c.far, c.sea, c.ground = c.look["hill"], c.look["far"], c.look["sea"], c.old
    # gold on this paper is hard to see: the time needs a blue field behind it
    c.light = contrast(GOLD[1], c.paper) < 5.5
    return c


class Layout(stage.Layout):
    """Where things are on the page, in art pixels. The road is the foot of the picture."""

    name_room = 72
    under_name = 33
    least = 0.9

    @property
    def edge(self):
        """How wide the border is."""
        small = min(self.w, self.h)
        return EDGE if small >= 110 else 4 if small >= 60 else 0

    @property
    def side(self):
        return 23 if self.edge == EDGE else 2 * self.edge + 8

    @property
    def first(self):
        return self.edge + 10 if self.edge == EDGE else self.edge + 4

    @property
    def head(self):
        return (11 if self.name else -3) if self.edge == EDGE else 3

    def rooms(self, m):
        top = self.first + self.name_h + 8 + self.head
        free = min(round(self.w * 0.75) + 14, self.road - top - 5 * self.want)
        return ((max(56, free), True, True), (46, True, True), (40, True, True),
                (6, False, True), (3, False, False), (0, False, False))

    def more(self, m):
        self.done = m.state == "done"
        self.x = max(0, (self.w - self.wide + 1) // 2)          # flat: no depth on the right
        self.pad = 4 if self.edge == EDGE else 3                # paper around the picture
        x = self.edge + self.pad
        gap = min(18, self.room - 38) if self.people else 0
        self.frame = (x, self.bottom + gap, self.w - 2 * x, self.road - self.bottom - gap)
        self.horizon = self.road - min(9, self.frame[3] // 5)   # where the hill begins
        self.asleep = m.state in ("break", "rest")
        self.landmark = self.with_landmark(m) and not self.asleep and self.w >= 110
        x0, x1 = x + 4, x + self.frame[2] - 4 - (WIDE + 2 if self.landmark else 0)
        if self.done:
            x0, x1 = self.edge + 4, self.w - self.edge - 4
        wide = x1 - x0
        self.walkers = 1 if wide < 48 else 3 if self.done and wide >= 100 else 2
        first = x0 + figures.LENGTH[self.walkers - 1] - 15
        self.leader = first + round(max(0, x1 - 15 - first) * m.progress)

    def in_the_sky(self, at, long=None):
        """In the picture, from left to right, lower at both ends."""
        x0, top, wide, high = self.frame
        r = max(3, min(11, round(high * 0.13)))
        x, y = wide * at, top + r + 5
        if self.asleep:                                 # never behind those who drink tea
            x = wide * (0.22 * at if at < 0.5 else 0.72 + 0.28 * at)
        else:
            y += round((high * 0.3) * abs(2 * at - 1) ** 3)
        return round(x0 + min(wide - r - 6, max(r + 6, x))), y, r

    def key(self):
        return super().key() + (self.edge, self.frame, self.horizon)


class WondersScene(Stage):
    """The Book of Wonders for the timer page."""

    rim = 3
    colours = staticmethod(colours)
    place_number = staticmethod(PLACES.number)
    whole = True
    done_at = step_of(18.75)            # the page is blue then, and the hill golden

    def _sheets(self, w, h, s):
        m, c = self.moment, self._light()
        lay = Layout(w, h, s, m)
        self.name_at = lay.name_y, lay.name_k
        event, part = self._event()
        if event == "rare":
            self.name_at = None                 # no name in this picture
            return self._leaves_the_picture(c, lay, part)
        if m.state == "done":
            return self._golden_sun(c, lay, min(1.0, part * 1.4) if event == "goal" else 1.0)
        base = lay.key(), step_of(c.hour)
        panel = (lay.wide, lay.x) if c.light else None
        mat = self._keep("page", (base, panel, lay.people, lay.name, lay.name_y, m.state == "break"),
                         lambda sheet: _page(sheet, c, lay, m.state == "break"))
        out = self._picture(c, lay, base, mat.cover) if lay.people else []
        out.append(mat)
        leaf = TILE if m.state == "break" else GOLD
        spots = digits.spots(m.time, lay.x, lay.k)
        if m.state in ("running", "break") and not c.light:
            out += [self._keep(name, (base, leaf), lambda sheet: digits.shine(
                sheet, m.time, i, lay.x, lay.top, lay.k, leaf[0], 0.55, whole=True))
                for name, i in self._shines(spots)]
        out += [self._keep(("time", ch, x), (base, leaf), lambda sheet: painting.gild(
            sheet, ch, x, lay.top, lay.k, leaf)) for ch, x in spots]
        if event == "goal":
            out.append(self._keep("stars", (base, part, lay.x, lay.wide),
                                  lambda sheet: _stars(sheet, c, lay, part)))
        return out

    def _picture(self, c, lay, base, behind):
        """The small picture. Only what is in it moves."""
        m, beat = self.moment, self._frame()[1]
        what = m.place if lay.landmark else None
        out = [self._keep("picture", (base, what, lay.asleep),
                          lambda sheet: _picture(sheet, c, lay, m), behind)]
        if lay.asleep:
            steam = 0 if beat is None else beat % 4
            out.append(self._keep(("tea", steam), base,
                                  lambda sheet: _tea(sheet, c, lay, steam), behind))
            return out
        line = _hill(lay)
        pose = 0 if beat is None else beat % 4 + 1
        out.append(self._keep(("walk", pose), (base, lay.leader, lay.walkers), lambda sheet: _walk(
            sheet, c, lay, line, pose), behind))
        return out

    def _golden_sun(self, c, lay, share):
        """The page gets its gold: one big sun with the sum in it, and we stand under it."""
        m, w = self.moment, lay.w
        edge = lay.edge
        y = edge + round((lay.road - 16 - edge) * 0.5)
        r = max(6, min(50, round((w - 2 * edge) * 0.31), round((lay.road - 16 - edge) * 0.32)))
        text, k = stage.fit_text(m.time, max(6, round(r * 1.25)), 3)
        line = [lay.road + v for v in _waving(w)]

        def page(sheet):
            painting.paper(sheet, c.paper, c.old, None)
            painting.scales(sheet, line, sheet.h, c.hill, 0, w)
            painting.border(sheet, c.blue, edge)
            painting.shamsa(sheet, w / 2, y, r)

        def people(sheet):
            painting.glow(sheet, *figures.lamp(line, lay.leader), 28, 0.5)
            figures.caravan(sheet, c, lay.leader, line, lay.walkers, 0, TRAVELLERS)
        key = lay.key()
        out = [self._keep("golden page", key, page),
               self._keep("rays", (key, share), lambda sheet: painting.rays(
                   sheet, w / 2, y, r, share))]
        if lay.road > 40 and w >= 40:
            out.append(self._keep("under the sun", (key, lay.leader, lay.walkers), people))
        if text:
            out.append(self._keep("sum", (key, text), lambda sheet: write(
                sheet, text, (w - pixel.text_size(text, k)[0] + 1) // 2, round(y - 3.5 * k), k,
                rgb("FFF4CC"), rgb("0A1444"))))
        return out

    def _leaves_the_picture(self, c, lay, part):
        """The Rukh gets bigger, leaves an empty place in the picture and flies over the frame."""
        m, w, h = self.moment, lay.w, lay.h
        key = lay.key(), step_of(c.hour)
        big = min(1.0, w / 180, lay.road / 160)
        x0 = max(lay.edge + 3, round(w * 0.11))
        top = round(lay.road * 0.51)
        box_ = x0, top, w - 2 * x0, lay.road - top
        hill = [lay.road - round(20 * big) + v for v in _waving(w)]
        hole = w * 0.45, top + 30 * big, 0.8 * big
        way = min(1.0, part / 0.35)                     # first it comes out, then it flies
        way = way * way * (3 - 2 * way)
        fly = max(0.0, part - 0.35) / 0.65
        x = hole[0] + (w * 0.6 - hole[0]) * way + math.sin(fly * 5) * 5 * big
        y = hole[1] + (62 * big - hole[1]) * way - fly * fly * 34 * big
        s = (0.8 + 0.95 * way) * big

        def picture(sheet):
            _sky(sheet, c, top, lay.road)
            painting.scales(sheet, hill, lay.road, c.hill, x0, x0 + box_[2])
            gone = blank(h)
            for m_ in painting.rukh(h, *hole).values():
                gone = join(gone, m_)
            bare = mix(rgb("F0D8BC"), c.paper, 1.0 if c.light else 0.3)
            sheet.mask(gone, bare)
            sheet.mask(cut(gone, move(gone, 0, 1)), mix(bare, INK, 0.3))
            if big > 0.6:
                figures.caravan(sheet, c, x0 + 32, hill, 2, 0, (TRAVELLERS[0], ("mate", 14, 0.3)))
            text, k = stage.fit_text(m.time, box_[2] // 2, 2)
            tw = pixel.text_size(text, k)[0]
            write(sheet, text, x0 + box_[2] - tw - 6, lay.road - 7 * k - 3, k, rgb("FFF4CC"),
                  rgb("3A1420"))

        def page(sheet):
            painting.paper(sheet, c.paper, c.old, box_)
            painting.border(sheet, c.blue, lay.edge)
            painting.frame(sheet, *box_, c.line)

        def bird(sheet):
            parts = painting.rukh(h, x, y, s, math.sin(part * 2 * math.pi * 6))
            whole = blank(h)
            for m_ in parts.values():
                whole = join(whole, m_)
            sheet.mask(cut(move(whole, round(4 * way), round(6 * way)), whole), INK, 0.35)
            sheet.mask(cut(grow(whole, True), whole), rgb("3A1420"))
            for name, m_ in parts.items():
                sheet.mask(m_, FEATHERS[name])
        mat = self._keep("open page", key, page)
        return [self._keep("empty picture", (key, m.time), picture, mat.cover), mat,
                self._keep("rukh", (key, part), bird)]


# ───────────────────────── the parts of the page ─────────────────────────

def _page(sheet, c, lay, resting):
    """The paper with its border, the name, and the frame of the picture."""
    painting.paper(sheet, c.paper, c.old, lay.frame if lay.people else None)
    painting.border(sheet, c.blue, lay.edge)
    if lay.people:
        painting.frame(sheet, *lay.frame, c.line)
    if c.light:                                         # a blue field with nothing in it but the time
        x = lay.frame[0]
        y = max(lay.edge + 1, lay.top - (6 if lay.k > 5 else 3))
        high = lay.bottom - y + (6 if lay.room > 9 else min(3, lay.room))
        sheet.rect(x, y, lay.w - 2 * x, high, c.blue)
        painting.frame(sheet, x, y, lay.w - 2 * x, high, LEAF_GOLD)
    if lay.name:
        k = lay.name_k
        wide = pixel.text_size(lay.name, k)[0] + 11 * k
        painting.heading(sheet, lay.name, k, (lay.w - wide) // 2, lay.name_y - 2 - k // 2, wide,
                         7 * k + 6, rgb("145A5C") if resting else rgb("8E2C24"))


def _waving(w):
    """A flat hill, by column, 0 in the middle."""
    return [round(math.sin(x / 19 + 1) * 1.4 + math.sin(x / 7) * 0.5) for x in range(w)]


def _hill(lay):
    return [lay.horizon + v for v in _waving(lay.w)]


def _sky(sheet, c, y0, y1):
    land.bands(sheet, c.sky, y0, y1)


def _picture(sheet, c, lay, m):
    x0, top, wide, high = lay.frame
    x1, foot = x0 + wide, top + high
    _sky(sheet, c, top, foot)
    tall = high >= 76
    for at, draw in ((c.sun_at, painting.sun), (c.moon_at if c.stars > 0.5 else None,
                                                painting.crescent)):
        if at is not None:
            draw(sheet, *lay.in_the_sky(at))
    if lay.asleep:
        s = min(1.0, wide / 150, high / 56)
        sea = foot - round(19 * s)
        painting.waves(sheet, sea, foot, c.sea, x0, x1)
        if s < 0.3:
            return
        painting.turtle(sheet, x0 + round(wide * 0.45), sea + 3, round(46 * s), round(20 * s),
                        box(sheet.h, *lay.frame))
        return
    if tall:                                            # a tall page has room for a second hill
        far = [lay.horizon - round(high * 0.13) + round(math.sin(x / 26 + 2) * high * 0.05)
               for x in range(sheet.w)]
        painting.scales(sheet, far, foot, c.far, x0, x1)
        painting.cypress(sheet, x0 + 15, lay.horizon + 3, 1.5)
        painting.cypress(sheet, x0 + 27, lay.horizon + 4, 1.0)
    line = _hill(lay)
    painting.scales(sheet, line, foot, c.hill, x0, x1)
    if lay.landmark:
        x = x1 - WIDE - 5
        PLACES.draw(sheet, c, m.place, x, max(line[x:x + WIDE]))


def _walk(sheet, c, lay, line, pose):
    painting.glow(sheet, *figures.lamp(line, lay.leader), 26, 0.15 + 0.35 * c.stars)
    figures.caravan(sheet, c, lay.leader, line, lay.walkers, pose, TRAVELLERS)


def _tea(sheet, c, lay, steam):
    """Two of us drink tea on the island, and do not know that it sleeps."""
    x0, top, wide, high = lay.frame
    s = min(1.0, wide / 150, high / 56)
    x, y = x0 + round(wide * 0.45) - 1, top + high - round(19 * s) + 3 - round(20 * s)
    painting.glow(sheet, x + 2, y - 4, 28, 0.25 + 0.3 * c.stars)
    look = figures.palette(c)
    sitter = figures.rows(figures.SITTER)
    figures.sprite(sheet, sitter, x - 19, y - 7, look)
    figures.sprite(sheet, sitter, x + 13, y - 7, look, flip=True)
    sheet.cells([(x - 1, y - 3, 6, 4), (x, y - 5, 4, 2), (x + 5, y - 3, 2, 1)], LEAF_GOLD)
    sheet.rect(x - 2, y + 1, 8, 1, rgb("FF8A30"))
    sheet.rect(x, y + 1, 3, 1, rgb("FFE08A"))
    pale = mix(rgb("CFE8E8"), c.brown, 0.5 if c.light else 0)
    for i in range(4):
        sheet.rect(x + 2 + (i + steam) % 2, y - 7 - i * 2 - steam % 2, 1, 1, pale, 0.8 - 0.15 * i)


def _stars(sheet, c, lay, part):
    """Gold stars light up all over the page, one after another; never on the time."""
    r, h = random.Random(6), sheet.h
    m, tip = blank(h), blank(h)
    count = round(26 * min(1.0, part * 1.6) * sheet.w / 180)
    fade = min(1.0, (1 - part) * 5)
    x0, x1 = lay.edge + 5, max(lay.edge + 6, sheet.w - lay.edge - 5)
    free = [y for y in range(lay.edge + 5, max(lay.edge + 6, lay.road - 4))
            if not lay.top - 8 < y < lay.bottom + 8
            and not (lay.name and lay.name_y - 7 < y < lay.name_y + lay.name_h + 7)]
    for _ in range(count if free else 0):
        x, y, size = r.randrange(x0, x1), r.choice(free), r.choice((1, 2, 2, 3))
        m = join(m, painting.star(h, x, y, size))
        if size > 1 and 0 < y <= h:
            tip[y - 1] |= 1 << x - 1
    dark = mix(LEAF_GOLD, rgb("8A3A1C"), 0.45) if c.light else LEAF_GOLD
    sheet.mask(m, dark, fade)
    sheet.mask(tip, rgb("FFF4DC"), fade)


# ───────────────────────── the mini mode ─────────────────────────

class MiniWonders(MiniStage, WondersScene):
    """The low window: the small picture, the name, the time and a button."""

    @staticmethod
    def _plate(sheet, x, y, w, h, label, colour=AMBER, **more):
        painting.plate(sheet, x, y, w, h, label, LEAF_GOLD if colour is AMBER else colour, **more)

    def _view(self, c, w, h, panel):
        m, beat = self.moment, self._frame()[1]
        rest = m.state in ("break", "rest")
        line = [h - 4 + v for v in _waving(w)]
        two = panel >= 62
        first = 32 if two else 2
        leader = first + round(max(0, panel - 17 - first) * m.progress)

        def back(sheet):
            _sky(sheet, c, 0, h)
            if c.stars > 0.5:
                painting.crescent(sheet, 9, 9, 4)
            painting.scales(sheet, line, h, c.hill, 0, panel, 9)

        def people(sheet, pose):
            if rest:
                at = max(18, min(panel - 14, panel // 2))
                painting.glow(sheet, at + 2, h - 8, 24, 0.5)
                figures.by_the_fire(sheet, c, at, line, pose, second=panel >= 60)
                return
            painting.glow(sheet, *figures.lamp(line, leader), 22, 0.15 + 0.3 * c.stars)
            figures.caravan(sheet, c, leader, line, 2 if two else 1, pose, TRAVELLERS)
        out = [self._keep("back", (step_of(c.hour), panel), back)]
        if panel >= 28:
            pose = 0 if beat is None else beat % 3 if rest else beat % 4 + 1
            out.append(self._keep(("people", pose), (step_of(c.hour), leader, panel, rest),
                                  lambda sheet: people(sheet, pose)))
        return out

    def _behind_words(self, sheet, c, panel):
        sheet.rect(panel, 0, sheet.w - panel, sheet.h, mix(rgb("141C50"), c.blue, 0.4))
        sheet.rect(panel, 0, 1, sheet.h, LEAF_GOLD)
        painting.frame(sheet, 0, 0, sheet.w, sheet.h, LEAF_GOLD)
