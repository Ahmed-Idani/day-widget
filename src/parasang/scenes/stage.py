"""What all scenes of the timer page share: the Moment, frames, events, kept parts. No UI imports.

    scene = JourneyScene(host)
    scene.show(Moment(time="24:13", name="Thesis", state="running",
                      progress=0.4, hour=18.6, place=7))
    scene.draw(cr)

show() is all the page has to call when something is different (once a second
while the time runs). A scene never starts a timer itself: the UI owns it, asks
interval() for the milliseconds until the next frame (None: no timer) and calls
tick(), which is True when the picture is another one. A scene wants frames only while somebody travels,
a fire burns or an event plays; never when it is paused, with animations off,
or when nobody has looked for a minute.

A scene knows no date and no clock of its own: the time of day, the time to
show and the way that is done (progress 0..1) are in the Moment. The same
Moment at the same host.now() is the same picture.

The host is what the UI gives a scene:
    host.look()     the current look.Look (px: how big an art pixel is; anim: moving or not)
    host.size()     (width, height) of the card, in screen pixels
    host.now()      a clock that only goes forward, in seconds

draw(cr) may use the calls in repaint.DRAW_CALLS and nothing else. It draws the whole picture
every time; the UI finds out by itself which part changed (repaint.py).
"""
import math
from collections import deque
from dataclasses import dataclass, replace
from itertools import starmap

from parasang.art import pixel
from parasang.scenes import digits, land
from parasang.scenes.cells import Sheet
from parasang.scenes.hours import AMBER, TEAL, mix, rgb, step_of
from parasang.scenes.plates import fit_text, plate, write

STATES = ("idle", "running", "paused", "break", "rest", "done")
WALK_MS, FIRE_MS, BUSY_MS = 333, 500, 125       # between two frames: walking, by the fire, events
REST_AFTER = 60                     # seconds without anyone looking until it stands still
GOAL_S, RARE_S = 6.0, 7.0           # how long the two events take
ART_W = 180                         # the picture is about this many art pixels wide
MOST_ROWS = 640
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


def tidy(m, place_number):
    """The Moment with every field usable. place_number: the theme's, see Stage."""
    state = m.state if m.state in STATES else "idle"
    time = digits.clean(m.time)
    if state == "done":
        time = " ".join(str(m.time or "").split())[:12]
    foot = _number(m.foot, None)
    return replace(m, state=state, time=time, name=" ".join(str(m.name or "").split())[:80],
                   progress=min(1.0, max(0.0, _number(m.progress, 0.0))),
                   hour=step_of(_number(m.hour, 12.0)) / 12, place=place_number(m.place),
                   foot=None if foot is None else max(0, int(foot)))


class Layout:
    """Where things are, in art pixels. A theme says in rooms() how much it needs under the
    digits, and works out the rest in more()."""

    first = 6                           # the highest row for the name
    head = 0                            # what stands above the digits: masts, tree tops
    side, name_room = 10, 66            # cells that the time and the name leave free; beside the
                                        # name are a pencil and the signs in the corners
    least = 0.75                        # how much smaller the time may get for the people's sake
    under_name = 69                     # from the top of the name to the digits, if there is room

    def __init__(self, w, h, s, m):
        self.w, self.h, self.s = w, h, s
        foot = round(h * 0.24) if m.foot is None else round(m.foot / s)
        self.road = max(1, h - min(foot, h * 2 // 3))   # where the travellers walk
        self.name, self.name_k = fit_text(m.name, w - (self.name_room if w >= 100 else 16), 2)
        self.name_h = 7 * self.name_k if self.name else 0
        time = m.time if m.state != "done" else "00:00"
        top = self.first + self.name_h + 8 + self.head
        want = self.want = digits.fit(time, w - self.side, max(5, h * 3 // 10))
        for self.room, self.people, named in self.rooms(m):
            if not self.people:                 # the digits may have that room
                want = digits.fit(time, w - self.side, h)
            above = top if named else 1 + 3 * (self.room > 0)
            k = min(want, (self.road - self.room - above) // 5)
            if k >= want * self.least:
                break
        if not named:
            self.name = ""
        self.k = max(1, k)
        self.bottom = self.road - self.room             # the first row under the digits
        self.top = self.bottom - 5 * self.k
        self.wide = digits.width(m.time, self.k) if m.state != "done" else 0
        self.x = max(0, (w - self.wide - digits.gap(self.k)) // 2 + (1 if self.k > 5 else 0))
        self.name_y = max(self.first, min(self.top - self.under_name, h // 3)) if self.name else 0
        if self.name and self.top - self.head - 8 - self.name_h < self.name_y:
            self.name_y = max(1, self.top - self.head - 8 - self.name_h)
        self.more(m)

    def rooms(self, m):
        """[(rows between the digits and the road, room for people?, room for the name?)],
        the best first. A low card takes a later one; the time stays."""
        raise NotImplementedError

    def more(self, m):
        """Whatever else this theme has to place."""

    def in_the_sky(self, at, long):
        """(x, y, radius) of the sun or the moon, at: its way over the sky, 0 to 1."""
        return land.in_the_sky(at, self, long)

    def with_landmark(self, m):
        return self.people and m.place is not None and m.state != "done" and self.w >= 90

    def key(self):
        return self.w, self.h, self.s, self.road, self.bottom, self.k


def name_on(sheet, c, lay, resting):
    if pixel.UNKNOWN in lay.name:           # letters the pixel font does not have: the page
        return                              # writes them in its place, with a font of the system
    ink = mix(TEAL, (1, 1, 1), 0.7) if resting else c.ink
    x = (sheet.w - pixel.text_size(lay.name, lay.name_k)[0]) // 2
    write(sheet, lay.name, x, lay.name_y, lay.name_k, ink, c.shadow)


def sum_on(sheet, c, lay, text):
    """What was reached, in big letters under the road."""
    text, k = fit_text(text, sheet.w - 12, 3)
    y = min(sheet.h - 8 * k, lay.road + (sheet.h - lay.road - 7 * k) // 2 + 4)
    write(sheet, text, (sheet.w - pixel.text_size(text, k)[0]) // 2, y, k, c.ink, c.shadow)


def time_on(sheet, c, text):
    """The time in small letters at the top, while a rare sight has the whole picture."""
    text, k = fit_text(text, sheet.w - 16, 2)
    write(sheet, text, (sheet.w - pixel.text_size(text, k)[0]) // 2, min(8, sheet.h // 12), k,
          c.ink, c.shadow)


class Stage:
    """What every scene for the timer page has: the Moment, the frames, the two events and
    the parts that are kept. The interface is described at the top of this file.

    A scene says in _sheets() what lies on top of what, and has its own colours() and
    place_number(). It needs nobody who walks: that is the business of _sheets()."""

    # module functions of the theme, wrapped in staticmethod
    colours = None                      # step of the day → everything that has a colour
    place_number = None                 # 1..20, a name from the story → number, else None
    rim = 0                             # a border around the card, in art pixels: signs keep away
    done_at = NIGHT                     # the goal is a picture of the night
    name_at = None                      # (y, size) of the name in art pixels, None if there is none
    solid = False                       # True: by day the line in the digits is not lit until
    #                                     the time runs, if c.dark does not say otherwise
    whole = False                       # True: the whole digits shine, not only the line in them
    tint = AMBER                        # the light in the digits
    keep = 48                           # parts of the picture that are kept, all ten last digits too

    def __init__(self, host):
        self.host = host
        self.moment = tidy(Moment(), self.place_number)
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
        before, self.moment = self.moment, tidy(moment, self.place_number)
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
        if not 0 <= self.host.now() - begin < (GOAL_S if name == "goal" else RARE_S):
            return None
        if name == "rare" and not self._rare_now():     # the night ended while it played
            return None
        return name

    def _begin(self, name):
        if not self._animated() or self._playing():
            return False
        self.event = (name, self.host.now())
        self.noticed()
        return True

    def goal_reached(self):
        """People come and celebrate, for a few seconds. False if it can't be shown now."""
        return self._begin("goal")

    def rare(self):
        """The rare sight of this theme. False when this is not the hour for it."""
        return self._rare_now() and self._begin("rare")

    def _rare_now(self):
        """Is it the right hour? Many a sight needs the night."""
        return True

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
        """The colours of this hour."""
        return self.colours(self.done_at if self.moment.state == "done"
                            else step_of(self.moment.hour))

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
        if len(self._kept) > self.keep:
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
        cr.set_source_rgb(*self._light().ground)
        cr.paint()
        for sheet in self._sheets(*grid):
            put(cr, sheet)
        cr.restore()

    def _sheets(self, w, h, s):
        """The Sheets of this picture, from the back to the front."""
        raise NotImplementedError

    @staticmethod
    def _shines(spots):
        """[(what the light around a character depends on, its place)] for digits.shine(whole)."""
        chars = [("", 0), *spots, ("", 0)]
        return [((("shine", ch, x), near[0], after[0]), i) for i, (near, (ch, x), after) in
                enumerate(zip(chars, chars[1:], chars[2:]))]

    def _event(self):
        """(name of the event that plays, how far it is 0..1), in steps of its frames."""
        name = self._playing()
        if not name:
            return None, 0.0
        gone = int((self.host.now() - self.event[1]) * 1000 / BUSY_MS) * BUSY_MS / 1000
        return name, gone / (GOAL_S if name == "goal" else RARE_S)

    def _tint(self):
        """(the light in the digits, how strong it is: 0 when it is not lit)"""
        state = self.moment.state
        dim = 0 if self.solid and not self._light().dark else 0.6
        return TEAL if state == "break" else self.tint, \
            1.0 if state in ("running", "break", "done") else dim


def put(cr, sheet):
    """Draw a Sheet through the calls in scenes.DRAW_CALLS, or at once where that is possible."""
    again = getattr(type(cr), "again", None)    # only a Recording has it (src/parasang/art/repaint.py)
    if again:
        again(cr, sheet, sheet.steps)
        return
    rectangle = cr.rectangle
    for colour, cells in sheet.steps:
        cr.set_source_rgba(*colour)
        deque(starmap(rectangle, cells), maxlen=0)
        cr.fill()


class MiniStage(Stage):
    """The low window: a small view, the name, the time and a button. Same Moment, same rules.
    A theme mixes it in before its own scene and says in _view() what is seen on the left."""

    ART_H = 30                          # about so many art pixels high
    name_at = (0, 0, 1)                 # x, y and room of the name in screen pixels, once drawn

    def _grid(self):
        w, h = (int(v) for v in self.host.size())
        if w < 1 or h < 1:
            return None
        s = max(1, h // self.ART_H)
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

    def _view(self, c, w, h, panel):
        """The Sheets of the picture on the left, which is `panel` cells wide."""
        raise NotImplementedError

    def _behind_words(self, sheet, c, panel):
        """What lies under the name and the time."""
        sheet.rect(panel, 0, sheet.w - panel, sheet.h, mix(c.shadow, (0, 0, 0), 0.4), 0.72)

    _plate = staticmethod(plate)

    def _sheets(self, w, h, s):
        m, c = self.moment, self._light()
        bx, by, bw, bh = self._button(w, h)
        k = max(1, min(3, (h - 16) // 7))
        while k > 1 and pixel.text_size(m.time, k)[0] > w - 28 - 40:
            k -= 1
        tw = pixel.text_size(m.time, k)[0]
        panel = max(0, min(round(w * 0.42), bx - tw - 13))

        def words(sheet):
            self._behind_words(sheet, c, panel)
            ink = mix(TEAL, (1, 1, 1), 0.7) if m.state == "break" else \
                mix(rgb("FFE2B0"), (1, 1, 1), 0.2)
            name, _k = fit_text(m.name, bx - panel - 10, 1)
            left = panel + 8
            y = max(0, (h - 7 * k - (9 if name else 0)) // 2)
            self.name_at = left * s, y * s, max(1, bx - panel - 10) * s
            if name and pixel.UNKNOWN not in name:
                write(sheet, name, left, y, 1, ink)
            write(sheet, m.time, left, y + (9 if name else 0), k, ink)
            self._plate(sheet, bx, by, bw, bh, "pause" if m.state == "running" else "play",
                        TEAL if m.state == "break" else AMBER, k=2 if bh >= 16 else 1)
        return self._view(c, w, h, panel) + [
            self._keep("words", (replace(m, progress=0), panel), words)]
