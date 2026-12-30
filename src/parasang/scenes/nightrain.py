"""Night Rain: a rainy city, one lamp, and a black cat.

What a page needs to know is in stage.py. The time is lit windows in high
towers, one tower for each digit, so it shines at every hour. While the time
runs the man works at his desk; a break is tea on the red sofa; before the start
the cat waits under the street lamp. It rains all day and stops only when the
goal is reached: then we are on the roof, and the first light comes. The rare
sight is a giant cat, made of the windows that stay dark. Nobody travels here.
"""
import math
import random
from functools import lru_cache

from parasang.art import pixel
from parasang.scenes import city, digits, land, stage
from parasang.scenes.cells import blank, box, cut, dither_row, soft, span
from parasang.scenes.city import BLACK, LAMP, MAN, RED, SCREEN, WARM
from parasang.scenes.hours import AMBER, TEAL, luminance, mix, mixed, rgb, step_of, table
from parasang.scenes.nightrain_places import PLACES
from parasang.scenes.pen import WIDE
from parasang.scenes.plates import write
from parasang.scenes.stage import MiniStage, Stage

# town: tower, its light edge, dark window, fog, far roofs, rain, clouds, the dark room.
# street: near the houses, near us, light on it.
_LOOKS = table({
    "night": dict(
        sky="05070D 0C121E 17233A 203250 2B4160 3B5470",
        town="080B13 3E5474 121927 344C66 16233A A9C6E4 05070D 030407",
        street="1A2636 05070B A8C8F0", ink="FFE2B0 05070D",
        cloth="2A2E38 14161D F4EFE4 3A424E 20262F", moon="FFF3C8 E8D8A0", air="C4CCE4", stars=1.0),
    "dawn": dict(
        sky="0B0E18 141A28 232C3E 3B4558 6A6470 B0787A",
        town="10141F 3A4456 1A202C 7A6070 2A3242 C8D4E4 0B0E18 05060A",
        street="3A3E50 0E1118 E8C8C0", ink="FFF6EC 05070D",
        cloth="2A2E38 14161D F4EFE4 3A424E 20262F", moon="FFF3C8 E8D8A0", air="E4DCE4", stars=0.4),
    "day": dict(
        sky="3C444E 4C555F 616B74 7A848B 949C9F AEB3B2",
        town="171C23 4C565F 2B333D 87909A 59636D E4ECF0 454E58 101319",
        street="6A747C 20262D E8F0F4", ink="FFFBF0 0A0D12",
        cloth="1C2027 14161D F4EFE4 3A424E 20262F", moon="FFF3C8 E8D8A0", air="F4F8FC", stars=0.0),
    "dusk": dict(
        sky="070A14 101828 1C2C48 28405F 354F70 4A6480",
        town="0A0E17 445C7E 151D2C 3C5670 1B2A42 B4CEE8 070A14 040508",
        street="1E2C3E 07090E B0CCF0", ink="FFE2B0 05070D",
        cloth="2A2E38 14161D F4EFE4 3A424E 20262F", moon="FFF3C8 E8D8A0", air="D0D4E8", stars=0.8),
})
MORNING = tuple(map(rgb, ("070B18", "0E1630", "1E2244", "48264A", "A02A3A", "E8583C", "FFB468")))
MAN_W, MAN_H = len(city.AT_DESK[0]), len(city.AT_DESK)


@lru_cache(maxsize=16)
def colours(step):
    """Everything in the city that has a colour in this step of the day."""
    c = mixed(_LOOKS, step)
    c.sun_at = c.moon_at = None                         # behind the clouds
    (c.face, c.edge, c.dark_window, c.fog, c.far, c.rain, c.cloud, c.room) = c.look["town"]
    c.street = c.look["street"]
    c.ground = c.room
    c.dark = luminance(c.sky[3]) < 0.12                 # the street lamp is on
    return c


class Layout(stage.Layout):
    """Where things are, in art pixels. The road is what the man stands or sits on: the
    street, the desk, the floor, or the window sill of a tall card."""

    first, side, head, under_name, least = 9, 23, 7, 38, 0.9

    def rooms(self, m):
        top = self.first + self.name_h + 8 + self.head
        free = self.road - top - 5 * self.want
        small = ((6, False, True), (3, False, False), (0, False, False))
        if m.state in ("break", "rest"):
            return ((82, True, True), (72, True, True), (62, True, True)) + small
        if m.state == "idle":
            if free >= 82 and self.w >= 150:
                return ((82, True, True),)
            return ((56, True, True), (46, True, True)) + small
        return ((66, True, True), (56, True, True), (47, True, True)) + small

    def more(self, m):
        w = self.w
        self.x = max(0, (w - self.wide + 1) // 2)               # flat: no depth on the right
        self.done = m.state == "done"
        kind = {"break": "sofa", "rest": "sofa", "done": "roof", "idle": "street"}.get(m.state, "desk")
        if kind == "street" and self.room == 82:
            kind = "sill"
        self.kind = kind if self.people or self.done else "towers"
        self.base = self.road - {"sofa": 46, "desk": 27, "street": 34}.get(self.kind, 0)
        edge = 7 if w >= 130 else 3
        self.x0, self.x1 = (edge, w - edge) if self.kind in ("sofa", "desk", "sill") else (0, w)
        self.landmark = self.with_landmark(m) and self.kind != "sofa" and w >= 120
        self.place_x = self.x1 - WIDE - (2 if self.kind != "street" else 6)
        self.man = {"desk": round(w * 0.58), "street": min(round(w * 0.6), w - WIDE - 27),
                    "sofa": max(8, w * 30 // 180)}.get(self.kind, 0)

    def key(self):
        return super().key() + (self.kind, self.x, self.wide)


class NightRainScene(Stage):
    """Night Rain for the timer page."""

    colours = staticmethod(colours)
    place_number = staticmethod(PLACES.number)
    whole = True
    tint = WARM

    def _tint(self):
        state = self.moment.state
        return TEAL if state == "break" else WARM, 0.87 if state in ("paused", "rest") else 1.0

    def _sheets(self, w, h, s):
        m, c = self.moment, self._light()
        lay = Layout(w, h, s, m)
        self.name_at = lay.name_y, lay.name_k
        event, part = self._event()
        if event == "rare":
            self.name_at = None                 # no name in this picture
            return self._giant_cat(c, lay, part)
        if m.state == "done":
            return self._first_light(c, lay, min(1.0, part * 1.3) if event == "goal" else 1.0)
        beat = self._frame()[1]
        base = lay.key(), step_of(c.hour)
        place = m.place if lay.landmark else None
        colour, light = self._tint()
        spots = digits.spots(m.time, lay.x, lay.k)
        shapes = tuple((ch == ":", x) for ch, x in spots)
        inside = lay.kind in ("sofa", "desk", "sill")
        out, behind = [], None
        room = None
        if inside:
            bars = () if lay.kind == "sofa" or len(spots) < 3 or lay.k < 6 else tuple(
                x + 3 * lay.k + (digits.gap(lay.k) - 2) // 2 for x in (lay.x, spots[-2][1]))
            across = lay.top - 21 if lay.k >= 6 and lay.top - 21 > lay.name_y + lay.name_h + 1 else None
            room = self._keep("room", (base, place, bars, across, m.state == "rest",
                                       round(m.progress * 9), light),
                              lambda sheet: _room(sheet, c, lay, m, bars, across))
            behind = room.cover
        out.append(self._keep("city", (base, shapes), lambda sheet: _city(sheet, c, lay, spots),
                              behind))
        if event == "goal":                             # people wake up in the towers
            lit = city.lower_windows(spots, lay.top, lay.k, lay.base)
            n = round(len(lit) * min(1.0, part * 1.8, (1 - part) * 5))
            out.append(self._keep("awake", (base, shapes, n), lambda sheet: sheet.cells(
                lit[:n], mix(AMBER, c.fog, 0.25), 0.8), behind))
        out += [self._keep(name, (base, colour, light), lambda sheet: digits.shine(
            sheet, m.time, i, lay.x, lay.top, lay.k, mix(colour, AMBER, 0.4) if colour is WARM
            else colour, light * (0.5 + 0.5 * c.stars), whole=True))
            for name, i in self._shines(spots)]
        out += [self._keep(("time", ch, x), (base, colour, light), lambda sheet: city.light_windows(
            sheet, ch, x, lay.top, lay.k, colour, light)) for ch, x in spots]
        if lay.kind == "street":
            out.append(self._keep("street", (base, place, m.time), lambda sheet: _street(
                sheet, c, lay, m, spots)))
        if event != "goal":                             # it stops for the goal
            phase = 0 if beat is None else beat % city.STEPS
            out.append(self._keep(("rain", phase), (base, shapes, lay.name), lambda sheet: city.rain(
                sheet, c, phase, _open_air(sheet, lay), _rain_ends(lay)), behind))
        if room:
            out.append(room)
        out += self._alive(c, lay, base, beat, part if event == "goal" else None)
        if lay.name:
            out.append(self._keep("name", (base, lay.name, lay.name_y, m.state), lambda sheet:
                                  stage.name_on(sheet, c, lay, m.state == "break")))
        return out

    def _alive(self, c, lay, base, beat, goal):
        """What moves: the hand on the keys, the steam, and the cat."""
        kind, state = lay.kind, self.moment.state
        if kind == "towers":
            return []
        out = []
        beat = beat or 0
        if kind == "desk":
            hand = beat % 4 if beat % 12 < 8 else 0
            out.append(self._keep(("hand", hand), base, lambda sheet: _hand(sheet, lay, hand)))
        elif kind == "sofa" and state == "break":
            sway = beat % 4
            out.append(self._keep(("steam", sway), base, lambda sheet: city.steam(
                sheet, lay.man + 43, lay.road - 62, sway * 3)))
        if goal is not None and kind == "desk":         # the cat walks along the sill and back
            step = round(goal * 48)
            out.append(self._keep("cat walks", (base, step), lambda sheet: _cat_walks(
                sheet, lay, step)))
        else:
            # the tail moves for a moment, then the cat is still again
            pose = (0, 1, 2, 1)[beat % 16] if beat % 16 < 4 else 0
            out.append(self._keep(("cat", pose), (base, state), lambda sheet: _cat(
                sheet, c, lay, state, pose)))
        return out

    def _first_light(self, c, lay, share):
        """The rain has stopped. We stand on the roof, and the city wakes up."""
        m, w = self.moment, lay.w
        roof = max(8, min(lay.road, round(lay.h * 0.52)))
        key = lay.w, lay.h, roof
        text, k = stage.fit_text(m.time, w - 12, 3)
        y = min(lay.h - 7 * k - 2, max(roof + 12, round(lay.h * 0.87)))
        return [self._keep("morning", key, lambda sheet: _morning(sheet, c, roof)),
                self._keep("lights", (key, share), lambda sheet: _lights(sheet, roof, share)),
                self._keep("roof", key, lambda sheet: _roof(sheet, roof)),
                self._keep("sum", (key, text), lambda sheet: write(
                    sheet, text, (w - pixel.text_size(text, k)[0] + 1) // 2, y, k, rgb("FFE2B0"),
                    rgb("05070D")))]

    def _giant_cat(self, c, lay, part):
        """All windows light up, except some: a giant cat. It blinks once."""
        key = lay.key(), step_of(c.hour)
        share, blink = round(min(1.0, part * 4) * 8) / 8, 0.55 < part < 0.62
        m = self.moment
        base = lay.road - max(4, min(10, lay.road // 9))
        q = max(1, min((lay.w - 14) // 39, (base - 30) // ROWS))

        def words(sheet):
            stage.time_on(sheet, c, m.time)
        return [self._keep("three towers", key, lambda sheet: _three_towers(sheet, c, lay, base, q)),
                self._keep("windows", (key, share), lambda sheet: _windows(sheet, lay, base, q, share)),
                self._keep("eyes", (key, share, blink), lambda sheet: _eyes(
                    sheet, lay, base, q, share > 0.6 and not blink)),
                self._keep("small time", (key, m.time), words)]


# ───────────────────────── the parts of the picture ─────────────────────────

def _rain_ends(lay):
    return min(lay.h, lay.road + 26) if lay.kind in ("street", "towers") else lay.base


def _open_air(sheet, lay):
    """Where rain can be seen: not on the time or the name, and not under the umbrella."""
    w, h, k = sheet.w, sheet.h, lay.k
    area = box(h, lay.x0, 0, lay.x1 - lay.x0, h)
    hidden = [box(h, lay.x - 1, lay.top - 1, lay.wide + 2, 5 * k + 2)]
    if lay.name:
        half = pixel.text_size(lay.name, lay.name_k)[0] // 2 + 3
        hidden.append(box(h, w // 2 - half, lay.name_y - 2, 2 * half, lay.name_h + 4))
    if lay.kind == "street":
        hidden.append(box(h, lay.man, lay.road - 24, 19, 25))
    for m in hidden:
        area = cut(area, m)
    return area


def _city(sheet, c, lay, spots):
    tall = lay.base
    land.sky(sheet, c, tall)
    if tall >= 40:
        city.clouds(sheet, c, min(130, tall // 2))
        city.far(sheet, c, tall, 11, min(26, tall // 4), min(84, tall // 2))
    half = pixel.text_size(lay.name, lay.name_k)[0] // 2 + 10 if lay.name else 0
    city.towers(sheet, c, spots, lay.top, lay.k, tall,
                mast=spots[-1][1] + lay.k * 3 // 2 > lay.w // 2 + half)
    first = lay.bottom - 2
    if tall - first > 8:
        city.fog(sheet, c, first, tall)
    if lay.kind == "towers":                            # a low card: only the wet street
        city.wet_street(sheet, c, tall, spots, lay.k, WARM, 0.8)


def _street(sheet, c, lay, m, spots):
    x, y = lay.man, lay.road
    city.wet_street(sheet, c, lay.base, spots, lay.k, WARM, 1.0)
    city.street_lamp(sheet, c, max(6, lay.w * 14 // 180), y, 44)
    sheet.light(soft(sheet.w, sheet.h, x - 8, y - 2, x + 26, y + 9, lambda i, j: max(
        0.0, 1 - math.hypot((i - x - 9) / 16, (j - y - 3) / 4)), 4), RED, 0.32)
    look = dict(MAN, c=c.look["cloth"][0])
    if c.dark:
        city.lit_sprite(sheet, city.UMBRELLA, x, y - 26, look, rgb("E0B070"), -1, 0.35)
    else:
        city.sprite(sheet, city.UMBRELLA, x, y - 26, look)
    sheet.cells([(x + q, y - 28, 1, 1) for q in (2, 5, 9, 13, 16)], c.rain, 0.8)
    r = random.Random(5)
    sheet.cells([(r.randrange(sheet.w), r.randrange(lay.base + 6, lay.base + 48), 3, 1)
                 for _ in range(26)], c.rain, 0.28)     # drops that hit the street
    if lay.landmark:
        PLACES.draw(sheet, c, m.place, lay.place_x, y)


def _room(sheet, c, lay, m, bars, across):
    w, road, sill = lay.w, lay.road, lay.base
    city.window_frame(sheet, c, sill, lay.x0, lay.x1, bars, across)
    if lay.kind == "sill":
        if not lay.landmark:
            city.cup(sheet, w - 40, sill, big=True)
            city.steam(sheet, w - 35, sill - 14, 0, 16)
    elif lay.kind == "sofa":
        x, wide = lay.man, lay.w - 70
        lamp = w - 20
        sheet.rect(0, road - 3, w, 1, mix(c.room, c.edge, 0.2))
        city.floor_lamp(sheet, lamp, road + 2, 78)
        top = road - 42
        if m.state == "break":
            a = x + 14
            city.lit_sprite(sheet, city.ON_SOFA + city.ON_SOFA[-1:] * 5, a, top - 23, MAN, LAMP, 1,
                            0.8, 4)
            sheet.cells([(a + 18, top - 6, 8, 6), (a + 24, top - 9, 6, 7)], MAN["S"])
            sheet.rect(a + 27, top - 12, 4, 4, MAN["F"])
            sheet.cells([(a + 30, top - 12, 1, 11)], LAMP, 0.6)
            sheet.cells([(a + 26, top - 18, 7, 6), (a + 33, top - 17, 2, 1), (a + 34, top - 17, 1, 4),
                         (a + 33, top - 14, 2, 1)], rgb("F4EFE4"))
            sheet.rect(a + 26, top - 18, 2, 6, rgb("A8A49C"))
        city.sofa(sheet, x, road, wide, 42, lamp)
    else:
        x, y = lay.man, road - MAN_H
        pc = x - 22
        a = 1.0 if m.state == "running" else 0.55
        city.screen_light(sheet, pc + 8, road - 12, a)
        city.chair(sheet, x, y)
        city.lit_sprite(sheet, city.AT_DESK, x, y, MAN, SCREEN, -1, 0.85 * a, 5)
        left, right = round(w * 0.145), min(w - 8, x + 52)
        sheet.rect(left, road, right - left, 3, rgb("1A1216"))
        sheet.rect(left, road, right - left, 1, rgb("4A3038"))
        sheet.rect(pc - 22, road, 64, 1, rgb("5C8CC8"), 0.8 * a)
        sheet.cells([(left + 4, road + 3, 3, 12), (right - 7, road + 3, 3, 12)], rgb("0C090C"))
        city.laptop(sheet, pc, road)
        if pc - left > 36:                              # the red folder gets thicker
            pages = round(m.progress * 9)
            fx = left + 5
            sheet.cells([(fx + i % 2, road - 3 - i, 15, 1) for i in range(pages)], rgb("B8B4A8"))
            sheet.cells([(fx + i % 2, road - 3 - i, 15, 1) for i in range(1, pages, 2)],
                        rgb("807E7C"))
            sheet.rect(fx - 1, road - 2, 18, 2, rgb("A01824"))
            sheet.rect(fx - 1, road - 3 - pages, 18, 1, RED)
            city.cup(sheet, pc - 11, road)
    if lay.landmark:
        PLACES.draw(sheet, c, m.place, lay.place_x, sill - 1)


def _hand(sheet, lay, pose):
    """He writes: his fingers go up and down on the keys."""
    x, y = lay.man, lay.road - 3
    sheet.rect(x - 2 - (pose == 3), y - (pose % 2), 3, 2, MAN["F"])
    sheet.rect(x - 2 - (pose == 3), y - (pose % 2), 3, 1, SCREEN, 0.7)


def _cat(sheet, c, lay, state, pose):
    """Where the cat is. pose: 0 is still, 1 and 2 lift the tip of its tail."""
    kind = lay.kind
    if kind == "street":
        x = max(6, lay.w * 14 // 180) + 8
        city.cat(sheet, city.CAT_SMALL, x, lay.road, rgb("FFD890") if c.dark else rgb("C8D0D4"), -1, 0.7)
        sheet.rect(x - 2, lay.road, 2, 1, BLACK)
        sheet.rect(x - 3, lay.road - 1, 1, 1, city.WHITE)
    elif kind == "sill":
        x = round(lay.w * 0.41)
        city.big_cat(sheet, x, lay.base, mix(c.sky[5], (1, 1, 1), 0.35))
        points = [(x + 10 + i, lay.base - 3 - round(2.2 * math.sin(max(0, i - 12) / 7)))
                  for i in range(34)]
        for j in range(3):
            city.tail(sheet, [(a, b + j) for a, b in points], 6)
        sheet.cells([(a, b, 1, 1) for a, b in points[:-6]], c.sky[5], 0.6)
    elif kind == "desk":
        x, y = max(lay.x0 + 3, round(lay.w * 0.11)), lay.base
        city.cat(sheet, city.CAT_BACK, x, y, rgb("8FB4DC"), 1, 0.5)
        city.tail(sheet, [(x + 13 + i, y - 1 - (i > 9) * (1 + pose) - (i > 11) * (1 + pose // 2))
                          for i in range(15)])
        sheet.rect(x + 13, y, 10, 1, BLACK)
    else:
        top = lay.road - 42
        if state == "rest":
            x = lay.man + (lay.w - 70) // 2 - 4
            city.cat(sheet, city.CAT_SLEEPS, x, top, LAMP, 1, 0.8, deep=2)
            if pose:                                    # it dreams
                sheet.rect(x + 9 - pose, top - 1, 2, 1, city.WHITE)
            return
        x = lay.man + min(74, lay.w - 70 - 24)
        city.cat(sheet, city.CAT_BACK, x, top + 1, LAMP, 1, 0.85)
        city.tail(sheet, [(x + 6 + round(math.sin(i / 5) * 2.2 + pose * (i / 20) ** 2 * 2), top + 1 + i)
                          for i in range(21)], 5, 2)


def _cat_walks(sheet, lay, step):
    """Along the window sill, and back to its place."""
    x0 = max(lay.x0 + 3, round(lay.w * 0.11))
    way = max(0, lay.man - 6 - x0 - 17)
    back = step > 24
    x = x0 + round(way * (min(step, 48 - step) / 24))
    lines = city.CAT_WALKS[step % 2]
    city.cat(sheet, lines, x, lay.base, rgb("8FB4DC"), 1, 0.4, flip=back)


# ───────────────────────── the goal ─────────────────────────

def _skylines(w, roof):
    """[(face, [(x, top, width)], bottom)] of the city around the roof, two rows of houses."""
    out = []
    middle = (w // 2 - 28, w // 2 + 28)
    for seed, base, low, high, face, (w0, w1) in (
            (7, roof + 40, 40, 70, "2A1A30", (12, 24)), (12, roof + 56, 28, 58, "100E1A", (16, 30))):
        r, x, houses = random.Random(seed), -5, []
        while x < w:
            wide, tall = r.randrange(w0, w1, 4), r.randint(low, high)
            if x + wide > middle[0] and x < middle[1]:
                tall = min(tall, 32)
            houses.append((x, base - tall, wide))
            x += wide + 1 + r.choice((0, 0, 2))
        out.append((rgb(face), houses, base))
    return out


def _morning(sheet, c, roof):
    w, h = sheet.w, sheet.h
    land.bands(sheet, MORNING, 0, max(2, roof - 4))
    land.stars(sheet, c, max(1, roof // 2), 21)
    r = random.Random(4)
    for i in range(5):                                  # the clouds go
        x, y, wide = r.randrange(w), round(roof * (0.3 + 0.1 * i)), r.randint(26, 50)
        masks = soft(w, h, x - wide, y - 6, x + wide, y + 6, lambda i, j: 1.8 * max(
            0.0, 1 - math.hypot((i - x) / wide, (j - y) / (wide * 0.11))), 2)
        sheet.light(masks, rgb("1A1A34"), 0.8)
        low = blank(h)
        for j in range(1, h):
            if j > y:
                low[j] = masks[1][j - 1] & ~masks[1][j]
        sheet.mask(low, rgb("E8583C"), 0.5)
    sheet.rect(0, max(2, roof - 4), w, h, rgb("FFB468"))
    for face, houses, base in _skylines(w, roof):
        sheet.cells([(x, top, wide + 1, h - top) for x, top, wide in houses], face)
        sheet.cells([(x, top, wide + 1, 1) for x, top, wide in houses], rgb("6A4A5C"), 0.7)
    for i in range(5):                                  # the street is far down, in the dark
        m, top = blank(h), roof + 30 + i * 7
        for y in range(max(0, top - 2), h):
            m[y] = (1 << w) - 1 if y >= top else dither_row(0.5, y, w)
        sheet.mask(m, BLACK, 1.0 if i == 4 else 0.35)


def _lights(sheet, roof, share):
    """The windows of the city, more and more of them."""
    r = random.Random(9)
    kinds = [rgb(v) for v in ("FFD684", "FFC45C", "F0A850", "FFE9B8", "A8D0FF")]
    found = [[] for _ in kinds]
    back, front = _skylines(sheet.w, roof)
    for (_face, houses, base), most in ((back, 0.45), (front, 0.7)):
        for x, top, wide in houses:
            for y in range(top + 3, min(base, roof + 56), 4):
                for q in range(x + 2, x + wide - 1, 4):
                    lit, kind = r.random(), r.randrange(5)
                    if lit < most * share and not (houses is back[1] and any(
                            a <= q + 1 and q < a + b + 1 and y + 2 > t for a, t, b in front[1])):
                        found[kind].append((q, y, 2, 2))
    for cells, colour in zip(found, kinds):
        sheet.cells([v for v in cells if v[1] < roof + 36], colour)
        sheet.cells([v for v in cells if v[1] >= roof + 36], colour, 0.45)


def _roof(sheet, y):
    w = sheet.w
    wide = min(82, w - 10)
    x = (w - wide) // 2
    sheet.rect(x, y, wide, sheet.h - y, BLACK)
    sheet.rect(x - 4, y, wide + 8, 4, BLACK)
    sheet.rect(x - 4, y, wide + 8, 1, rgb("FF8A5A"))
    sheet.rect(x - 4, y + 4, wide + 8, 1, rgb("2A1420"))
    sheet.rect(x + wide - 1, y + 5, 1, 40, rgb("7A2A2C"), 0.8)
    if wide >= 40:
        _both_of_us(sheet, w // 2 - 12, y - 1, rgb("FFB070"))
        a = w // 2 + 9
        city.tail(sheet, [(a + round(math.sin(i / 3) * 1.3), y + i) for i in range(15)])


def _both_of_us(sheet, x, y, light):
    """The man and the cat, from behind. y: what they stand on."""
    dark = dict(MAN, c=rgb("12141C"), H=rgb("0A090D"), K=rgb("1A171C"), d=rgb("0A0A10"))
    city.lit_sprite(sheet, city.STANDS, x, y - len(city.STANDS) + 1, dark, light, 1, 0.85, 2)
    sheet.cells([(x - 3, y - 14 + i, 2 if 2 < i < 11 else 1, 1) for i in range(2, 15)], RED)
    sheet.rect(x - 3, y - 14, 1, 2, rgb("8A5A40"))      # the umbrella is closed
    city.cat(sheet, city.CAT_SMALL_BACK, x + 18, y + 1, light, 1, 0.9)


# ───────────────────────── the rare sight ─────────────────────────

COLS, ROWS = 39, 29
_TAIL = ((26, 27), (27, 27), (28, 26), (29, 25), (29, 24), (29, 23), (28, 22), (28, 21), (28, 28),
         (27, 28), (26, 28), (30, 25), (30, 24), (30, 23))
_DARK = {(i + 11, j + 5) for j, row in enumerate(city.CAT_BACK) for i, ch in enumerate(row)
         if ch == "#"} | {(i, j - 3) for i, j in _TAIL}
_EYES = [(i, j) for j in (10, 11) for i in (15, 16, 19, 20)]
_TIP = [(28, 18), (28, 19)]
_TOPS = (3, 0, 4)                       # rows that a tower is lower


def _left(lay, q):
    return (lay.w - COLS * q) // 2


def _three_towers(sheet, c, lay, base, q):
    x0 = _left(lay, q)
    land.sky(sheet, c, base)
    land.stars(sheet, c, max(1, min(base, 60)), 5)
    top = base - ROWS * q - 3
    for i, lower in enumerate(_TOPS):
        x, y = x0 + i * 13 * q - 2 * (i == 0), top + lower * q - 3
        wide = 13 * q + 2 * (i != 1)
        sheet.rect(x, y, wide, base - y, mix(rgb("0A0E17"), c.face, 0.3))
        sheet.rect(x, y, wide, 1, rgb("3E5474"))
        sheet.rect(x, y, 1, base - y, rgb("3E5474"), 0.7)
    city.wet_street(sheet, c, base, [("0", x0 + i * 3 * q) for i in range(13)], q, rgb("FFB24A"), 1.0)
    if lay.road > 60:
        _both_of_us(sheet, lay.w // 2 - 16, min(lay.h - 2, base + 20), rgb("FFC060"))


def _spot(lay, base, q, i, j):
    n = max(1, q - 1)
    return _left(lay, q) + i * q, base - (ROWS - j) * q - 2, n, n


def _windows(sheet, lay, base, q, share):
    r = random.Random(3)
    kinds = [mix(rgb("E8A848"), rgb("8A5A28"), v) for v in (0, 0.2, 0.45, 0.7)]
    found = [[] for _ in kinds]
    for j in range(ROWS):
        for i in range(COLS):
            kind, when = r.choice((0, 0, 1, 2, 3)), r.random()
            if j >= _TOPS[i // 13] and (i, j) not in _DARK and when < share:
                found[kind].append(_spot(lay, base, q, i, j))
    for cells, colour in zip(found, kinds):
        sheet.cells(cells, colour)


def _eyes(sheet, lay, base, q, open_):
    if not open_:
        return
    cells = [_spot(lay, base, q, i, j) for i, j in _EYES]
    for a in (cells[0], cells[2]):
        x, y = a[0] + q, a[1] + q
        sheet.light(soft(sheet.w, sheet.h, x - 10, y - 10, x + 10, y + 10, lambda i, j: max(
            0.0, 1 - math.hypot(i - x, j - y) / 10) ** 1.5, 3), rgb("A8E040"), 0.5)
    sheet.cells(cells, rgb("ECFFA0"))
    sheet.cells([_spot(lay, base, q, i, j) for i, j in _TIP], (1, 1, 1))


# ───────────────────────── the mini mode ─────────────────────────

class MiniNightRain(MiniStage, NightRainScene):
    """The low window: he works, the cat watches, and the time."""

    def _view(self, c, w, h, panel):
        m, beat = self.moment, self._frame()[1]
        rest = m.state in ("break", "rest")
        floor = h - 4
        key = step_of(c.hour), panel, rest

        def back(sheet):
            land.sky(sheet, c, floor)
            city.far(sheet, c, floor, 6, 8, 22)

        def room(sheet):
            sheet.rect(0, floor, w, h - floor, c.room)
            if rest:
                city.floor_lamp(sheet, panel - 10, h + 24, 48)
                sheet.rect(4, h - 9, max(0, panel - 26), 9, rgb("B01824"))
                sheet.rect(6, h - 10, max(0, panel - 30), 1, rgb("FF6A58"))
                if panel >= 50 and m.state == "break":
                    city.lit_sprite(sheet, city.ON_SOFA[:17], 6, h - 26, MAN, LAMP, 1, 0.8, 3)
            else:
                x = panel - 29
                a = 1.0 if m.state == "running" else 0.55
                sheet.light(soft(w, h, 0, 0, panel, h, lambda i, j: 0.9 * max(0.0, 1 - math.hypot(
                    (i - x - 3) / 30, (j - 20) / 20)) ** 1.3, 5), rgb("2A62B8"), 0.7 * a)
                city.lit_sprite(sheet, city.AT_DESK[:floor - 2], x, 2, MAN, SCREEN, -1, 0.85 * a, 4)
                sheet.rect(0, floor - 1, panel, 1, rgb("5C8CC8"), 0.8 * a)
                sheet.cells([(x - 11 - i // 3, floor - 2 - i, 1, 1) for i in range(9)], rgb("D8ECFF"))
                sheet.cells([(x - 12 - i // 3, floor - 2 - i, 1, 1) for i in range(9)], rgb("0A0C12"))

        def cat(sheet, pose):
            if rest:
                x = max(4, panel - 40)
                if m.state == "rest" or panel < 50:
                    city.cat(sheet, city.CAT_SLEEPS, x - 8 * (panel >= 50), h - 10, LAMP, 1, 0.8)
                else:
                    city.cat(sheet, city.CAT_SMALL_BACK, x + 3, h - 10, LAMP, 1, 0.8)
                    city.tail(sheet, [(x + 6 + (i > 3) * pose, h - 9 + i) for i in range(8)], 2)
            elif panel >= 44:
                city.cat(sheet, city.CAT_SMALL, 12, floor - 1, rgb("9CCBFF"), 1)
                sheet.rect(10, floor - 1 - (pose > 0), 2, 1, city.WHITE)
        out = [self._keep("back", key, back)]
        phase = 0 if beat is None else beat % city.STEPS
        window = blank(h)
        window[:floor] = [span(0, panel)] * floor
        out.append(self._keep(("rain", phase), key, lambda sheet: city.rain(
            sheet, c, phase, window, floor)))
        if panel >= 28:
            pose = 0 if beat is None else (0, 1, 1, 0)[beat % 16] if beat % 16 < 4 else 0
            out.append(self._keep("room", (key, m.state), room))
            out.append(self._keep(("cat", pose), (key, m.state), lambda sheet: cat(sheet, pose)))
        return out

    def _behind_words(self, sheet, c, panel):
        sheet.rect(panel, 0, sheet.w - panel, sheet.h, rgb("070A11"))
