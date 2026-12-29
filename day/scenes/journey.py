"""The desert of Ibn Battuta: the time stands in the sand, and a caravan walks by.

    scene = JourneyScene(host)              # host as in scenes.py: look(), size(), now()
    scene.show(Moment(time="24:13", name="Thesis", state="running",
                      progress=0.4, hour=18.6, place=7))
    scene.draw(cr)

show() is all the page has to call when something is different (once a second
while the time runs). Frames work as with every scene (scenes.py): the UI asks
interval() and calls tick(). This scene wants frames only while the caravan
walks, a fire burns or an event plays; never when it is paused, with
animations off, or when nobody has looked for a minute.

The scene knows no date and no clock of its own: the time of day, the time to
show and the way that is done (progress 0..1) are in the Moment. The same
Moment at the same host.now() is the same picture.
"""
import math
import random
from collections import deque
from dataclasses import dataclass, replace
from itertools import starmap

import pixel
from day.scenes import digits, figures, land, places
from day.scenes.cells import Sheet, blank, box, halo, join
from day.scenes.hours import AMBER, FIRE, GLOW, TEAL, colours, mix, rgb, step_of
from day.scenes.plates import fit_text, plate, write

STATES = ("idle", "running", "paused", "break", "rest", "done")
WALK_MS, FIRE_MS, BUSY_MS = 333, 500, 125       # between two frames: walking, by the fire, events
REST_AFTER = 60                     # seconds without anyone looking until it stands still
FIRES_S, RUKH_S = 6.0, 7.0          # how long the two events take
ART_W = 180                         # the picture is about this many art pixels wide
MOST_ROWS = 640
KEEP = 48                           # parts of the picture that are kept, all ten last digits too
NIGHT = step_of(22)


@dataclass(frozen=True)
class Moment:
    """What the scene shows. Odd values are repaired, never an error."""
    time: str = "25:00"         # the digits: m:ss, mm:ss or h:mm:ss (in "done" any short text)
    name: str = ""              # what is being done
    state: str = "idle"         # one of STATES; "rest" is a day off, "done" the goal reached
    progress: float = 0.0       # 0..1, how far the caravan is
    hour: float = 12.0          # the time of day, 18.5 is half past six in the evening
    place: object = None        # 1..20 or a name from story.md; anything else: only sand
    foot: int = None            # screen pixels under the road that the page wants for buttons


def _number(value, default):
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return value if math.isfinite(value) else default


def tidy(m):
    """The Moment with every field usable."""
    state = m.state if m.state in STATES else "idle"
    time = digits.clean(m.time)
    if state == "done":
        time = " ".join(str(m.time or "").split())[:12]
    foot = _number(m.foot, None)
    return replace(m, state=state, time=time, name=" ".join(str(m.name or "").split())[:80],
                   progress=min(1.0, max(0.0, _number(m.progress, 0.0))),
                   hour=step_of(_number(m.hour, 12.0)) / 12, place=places.number(m.place),
                   foot=None if foot is None else max(0, int(foot)))


class Layout:
    """Where things are, in art pixels."""

    def __init__(self, w, h, s, m):
        self.w, self.h, self.s = w, h, s
        foot = round(h * 0.24) if m.foot is None else round(m.foot / s)
        self.road = max(1, h - min(foot, h * 2 // 3))
        by_fire = m.state in ("break", "rest")
        self.name, self.name_k = fit_text(m.name, w - 16, 2)
        self.name_h = 7 * self.name_k if self.name else 0
        room = 48 if by_fire else 31                    # between the digits and the road
        top = 6 + self.name_h + 8
        want = digits.fit(m.time if m.state != "done" else "00:00", w - 10, max(5, h * 3 // 10))
        # A low card: no pool, then no caravan, then no name. The time stays.
        for room, self.people, top in ((room, True, top), (30, True, top), (24, True, top),
                                       (6, False, top), (3, False, 4), (0, False, 1)):
            if not self.people:                 # the digits may have that room
                want = digits.fit(m.time if m.state != "done" else "00:00", w - 10, h)
            k = min(want, (self.road - room - top) // 5)
            if k >= want * 0.75:
                break
        if top <= 4:
            self.name = ""
        self.k = max(1, k)
        self.bottom = self.road - room                  # the first row under the digits
        self.top = self.bottom - 5 * self.k
        self.wide = digits.width(m.time, self.k) if m.state != "done" else 0
        self.x = max(0, (w - self.wide - digits.gap(self.k)) // 2 + (1 if self.k > 5 else 0))
        self.name_y = max(6, min(self.top - 69, h // 3)) if self.name else 0
        if self.name and self.top - 8 - self.name_h < self.name_y:
            self.name_y = max(1, self.top - 8 - self.name_h)
        self.pool = by_fire and room >= 40
        self.water = self.bottom + 6, self.road - 4, round(w * 0.47)    # from, to, half its width
        self.horizon = max(4, self.bottom - 12)
        self.landmark = (self.people and m.place is not None and not by_fire
                         and m.state != "done" and w >= 90)
        end = w - (places.WIDE + 4 if self.landmark else 4)
        self.walkers = next((n for n in (4, 3, 2) if figures.LENGTH[n - 1] + 16 <= end), 1)
        first = min(end - 15, figures.LENGTH[self.walkers - 1] - 11)
        self.leader = first + round((end - 15 - first) * m.progress)

    def key(self):
        return self.w, self.h, self.s, self.road, self.bottom, self.k


class JourneyScene:
    """The scene for the timer page. The interface is the one in scenes.py, plus show()."""

    def __init__(self, host):
        self.host = host
        self.moment = tidy(Moment())
        self.progress = (0, 0)          # (tasks done, total) of the old pages; not shown here
        self.active = False
        self.seen = host.now()
        self.event = None               # (name, when it began)
        self.steps = 0                  # frames walked, for the marks in the sand
        self._kept = {}                 # name → (key, Sheet): parts that stay the same
        self._line = (None, None)       # (for which layout, the road's height by column)
        self._last = None

    # what to show
    def show(self, moment):
        """Set the Moment. True if the picture is different now and must be drawn again."""
        before, self.moment = self.moment, tidy(moment)
        return self.moment != before

    # frames
    def start(self):
        self.active = True
        self.noticed()

    def stop(self):
        self.active = False
        self.event = None

    def noticed(self):
        self.seen = self.host.now()

    def _animated(self):
        return self.active and self.host.look().anim

    def _lively(self):
        """Does something move by itself (apart from events)?"""
        return (self._animated() and self.moment.state in ("running", "break", "rest")
                and self.host.now() - self.seen < REST_AFTER)

    def interval(self):
        if not self._animated():
            return None
        if self._playing():
            return BUSY_MS
        if not self._lively():
            return None
        return WALK_MS if self.moment.state == "running" else FIRE_MS

    def tick(self):
        frame = self._frame()
        if frame == self._last:
            return False
        self._last = frame
        if frame[0] == "running":
            self.steps += 1
        return True

    def _frame(self):
        """What the moving parts depend on: the same answer means the same picture."""
        now = self.host.now()
        beat = None
        if self._lively():
            beat = int(now * 1000 / (WALK_MS if self.moment.state == "running" else FIRE_MS))
        event = self._playing()
        return (self.moment.state if beat is not None else None, beat,
                (event, int((now - self.event[1]) * 1000 / BUSY_MS)) if event else None)

    # events: short, played once, and skip() ends them
    def _playing(self):
        """The name of the event that plays now, or None."""
        if self.event is None or not self._animated():
            return None
        name, begin = self.event
        if not 0 <= self.host.now() - begin < (FIRES_S if name == "fires" else RUKH_S):
            return None
        return name

    def _begin(self, name):
        if not self._animated() or self._playing():
            return False
        self.event = (name, self.host.now())
        self.noticed()
        return True

    def goal_reached(self):
        """Fires of the people who come to meet the caravan. False if it can't be shown now."""
        return self._begin("fires")

    def rukh(self):
        """The Rukh flies across the moon. False when there is no moon, or no animations."""
        return self._light().moon_at is not None and self._begin("rukh")

    def skip(self):
        """End the event. True if one was playing."""
        playing = self._playing() is not None
        self.event = None
        return playing

    def arrive(self):
        self.noticed()

    def task_done(self):
        self.noticed()

    def day_done(self):
        self.noticed()
        self.goal_reached()

    # drawing
    def _grid(self):
        """(columns, rows, size of an art pixel), or None without any room."""
        w, h = (int(v) for v in self.host.size())
        if w < 1 or h < 1:
            return None
        s = max(1, round(w / ART_W), -(-h // MOST_ROWS))
        return -(-w // s), -(-h // s), s

    def _light(self):
        """The colours of this hour. The goal is a picture of the seventh night."""
        return colours(NIGHT if self.moment.state == "done" else step_of(self.moment.hour))

    def _keep(self, name, key, make, behind=None):
        """The Sheet that make(sheet) drew, made again only when the key is another one.
        behind: the cover of a sheet on top of it, part of the key."""
        key = self._grid(), key, behind and tuple(behind)
        kept = self._kept.pop(name, (None, None))
        if kept[0] != key:
            sheet = Sheet(*key[0])
            make(sheet)
            kept = key, sheet.close(behind)
        self._kept[name] = kept             # at the end: the first one was not used for longest
        if len(self._kept) > KEEP:
            del self._kept[next(iter(self._kept))]
        return kept[1]

    def draw(self, cr):
        grid = self._grid()
        if grid is None:
            return
        width, height = (int(v) for v in self.host.size())
        cr.save()
        steps = 3 if min(grid[:2]) >= 12 else 0
        pixel.stepped_rect(cr, 0, 0, width, height, grid[2], steps=steps)
        cr.clip()
        cr.set_source_rgb(*self._light().dune[3][1])
        cr.paint()
        for sheet in self._sheets(*grid):
            put(cr, sheet)
        cr.restore()

    def _sheets(self, w, h, s):
        m, c = self.moment, self._light()
        lay = Layout(w, h, s, m)
        base = (lay.key(), step_of(c.hour), m.state in ("break", "rest"), m.state == "done")
        tint = TEAL if m.state == "break" else AMBER
        light = 1.0 if m.state in ("running", "break", "done") else 0.6
        event, playing = self._playing(), 0.0
        if event:
            playing = self.host.now() - self.event[1]
            playing = int(playing * 1000 / BUSY_MS) * BUSY_MS / 1000
        town = m.state == "done"
        road = self._keep("road", (base, m.place if lay.landmark else None),
                          lambda sheet: _road(sheet, c, lay, m.place))
        near = self._keep("near", (base, m.state, tint, light, lay.x, [ch == ":" for ch in m.time]),
                          lambda sheet: _near(sheet, c, lay, m, tint, light), road.cover)
        out = [self._keep("sky", (base, lay.name_y, lay.name_h),
                          lambda sheet: _back(sheet, c, lay), near.cover)]
        if event == "rukh":
            out.append(self._keep("rukh", playing,
                                  lambda sheet: _fly(sheet, c, lay, playing / RUKH_S)))
        if town:
            out.append(self._keep("town", base, lambda sheet: _town(sheet, c, lay), near.cover))
            lit = min(1.0, playing / FIRES_S * 1.4) if event == "fires" else 1.0
            out.append(self._keep("fires", (base, lit), lambda sheet: _fires(sheet, lay, lit)))
        else:
            spots = digits.spots(m.time, lay.x, lay.k)          # each one apart: most of them
            key, at = (base, tint, light), (lay.top, lay.k)     # stay the same every second
            out += [self._keep(("shine", ch, x), key, lambda sheet: digits.shine(
                sheet, m.time, i, lay.x, *at, tint, light), near.cover)
                for i, (ch, x) in enumerate(spots)]
            out += [self._keep(("time", ch, x), key, lambda sheet: digits.build(
                sheet, ch, x, *at, c, tint, light), near.cover) for ch, x in spots]
        out.append(near)
        if lay.pool:
            out.append(self._keep("mirror", (base, m.time, tint, lay.x),
                                  lambda sheet: _mirror(sheet, c, lay, m.time, tint)))
        out.append(road)
        if event == "fires" and not town:
            out.append(self._keep("meet", playing,
                                  lambda sheet: _come_to_meet(sheet, c, lay, playing / FIRES_S)))
        if lay.people:
            out += self._people(c, lay)
        if lay.name:
            out.append(self._keep("name", (lay.name, lay.name_y, m.state == "break", step_of(c.hour)),
                                  lambda sheet: _name(sheet, c, lay, m.state == "break")))
        if town and m.time:
            out.append(self._keep("sum", (m.time, lay.road), lambda sheet: _sum(sheet, c, lay, m.time)))
        return out

    def _people(self, c, lay):
        m = self.moment
        beat = self._frame()[1]
        if m.state in ("break", "rest"):
            flicker = 0 if beat is None else beat % 3
            return [self._keep(("camp", flicker), (lay.key(), step_of(c.hour)),
                               lambda sheet: _camp(sheet, c, self._ground(lay), flicker))]
        pose = 0 if beat is None else beat % 4 + 1
        return [self._keep("marks", (lay.key(), step_of(c.hour), self.steps),
                           lambda sheet: _marks(sheet, c, lay, self._ground(lay), self.steps)),
                self._keep(("walk", pose), (lay.key(), step_of(c.hour), lay.leader, lay.walkers),
                           lambda sheet: _walk(sheet, c, self._ground(lay), lay, pose))]

    def _ground(self, lay):
        """Where feet stand, by column."""
        if self._line[0] != lay.key():
            self._line = lay.key(), _road_line(lay)
        return self._line[1]


def put(cr, sheet):
    """Draw a Sheet through the calls in scenes.DRAW_CALLS."""
    rectangle = cr.rectangle
    for colour, cells in sheet.steps:
        cr.set_source_rgba(*colour)
        deque(starmap(rectangle, cells), maxlen=0)
        cr.fill()


# ───────────────────────── the parts of the picture ─────────────────────────

def moon_place(c, lay):
    """(x, y, r) of the moon, from the right side of the sky to the left, or None."""
    return None if c.moon_at is None else _in_the_sky(c.moon_at, lay, 0.066)


def _in_the_sky(t, lay, size):
    r = max(3, min(14, round(lay.w * size)))
    under = lay.name_y + lay.name_h + r + 3 if lay.name else r + 6
    y = max(round(lay.h * 0.16), under)
    if lay.name and lay.name_y > 2 * r + 12:            # a tall card: above the name
        y = min(round(lay.h * 0.16), lay.name_y - r - 6)
    if y + r > lay.top - 6:                 # no room between the name and the digits
        x, y = lay.w * (0.88 - 0.06 * t), r + 4
        if lay.name:                        # beside the name
            end = (lay.w + pixel.text_size(lay.name, lay.name_k)[0]) // 2
            x = min(max(x, end + r + 3), lay.w - 2)
    else:
        x = lay.w * (0.86 - 0.72 * t)
    y += (lay.horizon - y) * abs(2 * t - 1) ** 12
    return round(x), round(y), r


def _back(sheet, c, lay):
    """The sky, and the dunes far away."""
    hz = lay.horizon
    land.sky(sheet, c, hz + 4)
    land.stars(sheet, c, max(1, round(hz * 0.8)))
    if c.moon_at is not None:
        land.moon(sheet, c, *moon_place(c, lay))
    if c.sun_at is not None:
        land.sun(sheet, c, *_in_the_sky(c.sun_at, lay, 0.078))
    far = [mix(d, s, 0.35) for d, s in zip(c.dune[0], (c.sky[5], c.sky[4]))]
    land.dunes(sheet, 6, hz + 3, 13, 62, *far)
    land.dunes(sheet, 11, hz + 8, 9, 80, *c.dune[1])


def _name(sheet, c, lay, resting):
    ink = mix(TEAL, (1, 1, 1), 0.7) if resting else c.ink
    x = (sheet.w - pixel.text_size(lay.name, lay.name_k)[0]) // 2
    write(sheet, lay.name, x, lay.name_y, lay.name_k, ink, c.shadow)


def _sum(sheet, c, lay, text):
    """What was reached, in big letters under the road."""
    text, k = fit_text(text, sheet.w - 12, 3)
    y = min(sheet.h - 8 * k, lay.road + (sheet.h - lay.road - 7 * k) // 2 + 4)
    write(sheet, text, (sheet.w - pixel.text_size(text, k)[0]) // 2, y, k, c.ink, c.shadow)


def _road_line(lay):
    return [round(y) for y in land.ridge(lay.w, 31, lay.road, 6, 110)[0]]


def _near(sheet, c, lay, m, tint, light):
    """The sand at the feet of the digits, and the pool."""
    if m.state == "done":
        return
    lit, shade = c.dune[1]
    w, h, k = sheet.w, sheet.h, lay.k
    cover = (k - digits.lane_width(k)) // 2             # sand may lie on so many rows
    land.dunes(sheet, 23, lay.bottom + 5, 7, 64, lit, shade, rim=c.rim, highest=lay.bottom - cover)
    keep = blank(h)
    for ch, x in digits.spots(m.time, lay.x, k):
        keep = join(keep, box(h, x, 0, digits.width(ch, k), lay.bottom - cover))
    land.heaps(sheet, [(lay.x - 3, 13, 8), (lay.x + lay.wide * 0.31, 9, 6),
                       (lay.x + lay.wide + 3, 12, 7)], lay.bottom + 1, lit, shade, keep)
    if light > 0.9:
        keep = join(keep, box(h, lay.x, 0, lay.wide, lay.bottom))
        land.shine(sheet, w / 2, lay.bottom + 5, w / 2, 13, tint, 0.5, keep)
    if lay.pool:
        land.dunes(sheet, 33, lay.bottom + 5, 2, 60, lit, shade, highest=lay.bottom - cover,
                   rim=mix(TEAL, c.rim, 0.4) if m.state == "break" else c.rim)
        land.pool(sheet, c, *lay.water)


def _mirror(sheet, c, lay, time, tint):
    land.mirror(sheet, c, digits.shapes(sheet.h, time, lay.x, lay.top, lay.k), *lay.water, tint)


def _road(sheet, c, lay, place):
    """The place where the caravan goes, the road, and the dune in front of all."""
    if lay.pool:
        figures.palm(sheet, c, 12, lay.road - 8, 28)
        figures.palm(sheet, c, 27, lay.road - 5, 19)
    if lay.landmark:
        x = sheet.w - places.WIDE - 3
        places.draw(sheet, c, place, x, min(_road_line(lay)[x:x + places.WIDE]) + 1)
    land.dunes(sheet, 31, lay.road, 6, 110, *c.dune[2], rim=c.rim)
    sheet.cells([(x - 12, y, n, 1) for x, y, n in
                 land.ripples(lay.road + 12, min(sheet.h, lay.road + 34), sheet.w + 16)],
                c.dune[1][0], 0.35)
    foot = sheet.h - lay.road
    if foot >= 16:
        land.dunes(sheet, 47, lay.road + foot * 0.62, min(8, foot * 0.15), 120, *c.dune[3])


def _marks(sheet, c, lay, ground, steps):
    """A few lines in the sand at their feet, which move back while the caravan walks."""
    wide, y = sheet.w + 16, max(ground) + 3
    sheet.cells([((i * 23 - steps) % wide - 12, y + i % 3 * 2, 4 + i % 4, 1)
                 for i in range(wide // 23)], c.dune[1][0], 0.6)


def _walk(sheet, c, ground, lay, pose):
    x, y = figures.lamp(ground, lay.leader)
    land.lantern(sheet, x, y)
    figures.caravan(sheet, c, lay.leader, ground, lay.walkers, pose)


def _camp(sheet, c, ground, flicker):
    """A camel, two travellers, a tent and a fire."""
    w = sheet.w
    x = round(w * 0.64) if w >= 150 else max(16, min(w // 2, w - 40))
    at = ground[min(w - 1, x + 2)]
    land.lantern(sheet, x + 2, at - 4, 38, (0.95, 0.88, 0.92)[flicker])
    look = figures.palette(c)
    look.update(c=mix(c.robe, rgb("C07A5E"), 0.55), b=mix(c.hide, rgb("9A6A5A"), 0.45),
                n=mix(c.hide, rgb("9A6A5A"), 0.45))

    def foot(col):
        return ground[max(0, min(w - 1, col))]

    def stand(lines, x0, a, flip=False):
        y = foot(x0 + len(lines[0]) // 2) - len(lines) + 2
        figures.sprite(sheet, lines, x0, y, look, flip)
        if a:
            figures.rim(sheet, lines, x0, y, a, flip)

    if w >= 100:
        stand(figures.rows(figures.TENT), x + 28, 0)
        stand(figures.camel(), x - 58, 0.5)
    stand(figures.rows(figures.SITTER), x - 17, 0.8)
    stand(figures.rows(figures.SITTER), x + 12, 0, flip=True)
    figures.fire(sheet, x, at, flicker)


def _fly(sheet, c, lay, t):
    """The Rukh, from right to left; half way it is in front of the moon."""
    x, y, r = moon_place(c, lay)
    big = min(1.0, max(0.35, r / 12))
    way = sheet.w + 80 * big
    if lay.name:                            # its head stays under the name
        y = max(y, lay.name_y + lay.name_h + round(18 * big))
    figures.rukh(sheet, round(x + (0.5 - t) * way * 1.15), round(y + math.sin(t * 9) * 2),
                 round(math.sin(t * 2 * math.pi * 5), 1), big)


def _town(sheet, c, lay):
    """The town of the goal, on its hill."""
    line = land.dunes(sheet, 26, lay.horizon + 10, 9, 70, *c.dune[1], rim=mix(c.rim, c.wall, 0.4))
    x0 = sheet.w // 2 - 90
    for x, w, tall in ((66, 10, 26), (78, 14, 44), (94, 11, 32), (108, 9, 22), (54, 9, 18)):
        x += x0
        if 0 <= x < sheet.w:
            land.tower(sheet, c, x, line[x] + 3, w, min(tall, max(6, lay.horizon - 24)))


def _flames(sheet, spots, a=1.0):
    m = blank(sheet.h)
    for x, y in spots:
        if 0 <= y < sheet.h:
            m[y] |= 1 << x
    sheet.light(halo(m, sheet.w, lambda d: 0.6 * 0.78 ** d, 9, 5), GLOW, 0.55 * a)
    sheet.cells([(x, y - 2, 1, 3) for x, y in spots], GLOW, a)
    sheet.cells([(x, y - 1, 1, 2) for x, y in spots], mix(FIRE, (1, 1, 1), 0.4), a)


def _fires(sheet, lay, share):
    """Fires all over the hill; share: how many of them burn already."""
    line, _peaks = land.ridge(sheet.w, 26, lay.horizon + 10, 9, 70)
    r = random.Random(7)
    spots = []
    for _ in range(max(4, sheet.w * 46 // 180)):
        x = r.randrange(min(4, sheet.w - 1), max(5, sheet.w - 4))
        spots.append((min(x, sheet.w - 1), round(line[min(x, sheet.w - 1)]) + r.randrange(1, 13)))
    _flames(sheet, spots[:round(len(spots) * min(1.0, share))])


def _come_to_meet(sheet, c, lay, t):
    """While the time runs: people with fires come over the sand, from the right, and go."""
    r = random.Random(9)
    room = max(1, min(12, lay.road - lay.bottom - 14))
    spots = sorted((min(sheet.w - 1, i * 9 + r.randrange(7)), lay.bottom + 9 + r.randrange(room))
                   for i in range(max(3, (sheet.w - lay.landmark * (places.WIDE + 10)) // 9)))[::-1]
    spots = spots[:math.ceil(len(spots) * min(1.0, t * 2))]
    a = min(1.0, (1 - t) * 5)
    sheet.cells([(x + 2, y - 2, 2, 4) for x, y in spots[::2]], c.robe, a)
    sheet.cells([(x + 2, y - 4, 2, 2) for x, y in spots[::2]], c.turban, a)
    _flames(sheet, spots, a)
    sheet.cells([(x - 1, y - 1, 3, 2) for x, y in spots], GLOW, a)
    sheet.cells([(x, y - 1, 1, 2) for x, y in spots], FIRE, a)


# ───────────────────────── the mini mode ─────────────────────────

class MiniJourney(JourneyScene):
    """The low window: who walks, the name, the time and a button. Same Moment, same rules."""

    def _grid(self):
        w, h = (int(v) for v in self.host.size())
        if w < 1 or h < 1:
            return None
        s = max(1, h // 30)
        return -(-w // s), -(-h // s), s

    def button(self):
        """(x, y, w, h) of the button in screen pixels."""
        w, h, s = self._grid() or (1, 1, 1)
        x, y, bw, bh = self._button(w, h)
        return x * s, y * s, bw * s, bh * s

    @staticmethod
    def _button(w, h):
        bh = max(1, min(18, h - 12))
        return max(0, w - 28), max(0, (h - bh) // 2 - 1), 22, bh

    def _sheets(self, w, h, s):
        m, c = self.moment, self._light()
        bx, by, bw, bh = self._button(w, h)
        k = max(1, min(3, (h - 16) // 7))
        while k > 1 and pixel.text_size(m.time, k)[0] > w - 28 - 40:
            k -= 1
        tw = pixel.text_size(m.time, k)[0]
        panel = max(0, min(round(w * 0.42), bx - tw - 13))
        ground = [round(y) for y in land.ridge(w, 12, h - 5, 3, 60)[0]]
        n = 2 if panel >= 50 else 1
        x = 34 + round(max(0, panel - 50) * m.progress) if n == 2 else \
            round(max(0, panel - 16) * m.progress)

        def back(sheet):
            land.sky(sheet, c, h - 4)
            land.stars(sheet, c, max(1, h - 8), seed=3)
            land.dunes(sheet, 12, h - 5, 3, 60, *c.dune[1], rim=c.rim)
        out = [self._keep("sky", step_of(c.hour), back)]
        beat = self._frame()[1]

        def people(sheet, pose):
            if m.state in ("break", "rest"):
                land.lantern(sheet, x + 10, ground[max(0, min(w - 1, x + 10))] - 3)
                figures.sprite(sheet, figures.rows(figures.SITTER), x - 8,
                               ground[max(0, min(w - 1, x))] - 9, figures.palette(c))
                figures.fire(sheet, x + 8, ground[max(0, min(w - 1, x + 10))], pose)
            else:
                land.lantern(sheet, *figures.lamp(ground, x))
                figures.caravan(sheet, c, x, ground, n, pose)
        if panel >= 15:
            pose = 0 if beat is None else beat % 3 if m.state != "running" else beat % 4 + 1
            out.append(self._keep(("walk", pose), (step_of(c.hour), x, n,
                                                   m.state in ("break", "rest")),
                                  lambda sheet: people(sheet, pose)))

        def words(sheet):
            land.dunes(sheet, 14, h + 1, 2, 50, *c.dune[3])
            sheet.rect(panel, 0, w - panel, h, mix(c.shadow, (0, 0, 0), 0.4), 0.72)
            ink = mix(TEAL, (1, 1, 1), 0.7) if m.state == "break" else \
                mix(rgb("FFE2B0"), (1, 1, 1), 0.2)
            name, _k = fit_text(m.name, bx - panel - 10, 1)
            left = panel + 8
            y = max(0, (h - 7 * k - (9 if name else 0)) // 2)
            if name:
                write(sheet, name, left, y, 1, ink)
            write(sheet, m.time, left, y + (9 if name else 0), k, ink)
            plate(sheet, bx, by, bw, bh, "pause" if m.state == "running" else "play",
                  TEAL if m.state == "break" else AMBER, k=2 if bh >= 16 else 1)
        out.append(self._keep("words", (replace(m, progress=0), panel), words))
        return out
