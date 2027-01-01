"""Night Shift on the timer page: Cron minds his servers, and the time is lit in the window.

The room and the robot are those of src/parasang/scenes/nightshift.py. His eight lamps are the session: one goes
green for each eighth of it. He works while the time runs, sleeps in a break and before the
start, and throws confetti for the goal. In his room it is always night.
"""
from dataclasses import replace

from parasang.art import pixel
from parasang.scenes import stage
from parasang.scenes.cells import Sheet
from parasang.scenes.hours import AMBER, TEAL, mix, mixed, step_of, table
from parasang.scenes.plates import fit_text, write
from parasang.scenes.stage import MiniStage, Stage, put
from parasang.scenes.nightshift import IDLE_MS, LAMPS, NightScene, idle_face, robot_cells

_NIGHT = dict(
    sky="080C1C 0D1430 152046 1C2A58 233066 3C4488",
    dune="233066 1D2644 1D2644 171F3A 141B33 10162B 0C1122 080C18", rim="46548A",
    clay="2B3660 1D2644 46548A 233056", ink="DDE6F7 060914",
    cloth="8A93A8 5A6379 F2E8CB D8C9A3 A08F6C", moon="F3EBCF B8B49C", air="B8C4E8", stars=1.0)
_LOOKS = table(dict.fromkeys(("night", "dawn", "day", "dusk"), _NIGHT))
HEAD = 27                           # rows the robot needs over the floor


def colours(step):
    c = mixed(_LOOKS, step)
    dune = c.look["dune"]
    c.dune, c.rim = list(zip(dune[::2], dune[1::2])), c.look["rim"][0]
    c.wall, c.side, c.edge, c.spots = c.look["clay"]
    c.ground = c.dune[3][1]
    return c


class _Room:
    """The host of the old scene: its floor is the road of this one, and its clock stands still
    while nothing may move."""

    def __init__(self, stage_):
        self.stage, self.look, self.size = stage_, stage_.host.look, stage_.host.size
        self.t = stage_.host.now()

    def horizon(self):
        w, h, s = self.stage._grid() or (1, 1, 1)
        return self.stage.road(h, s) * s

    def now(self):
        if self.stage.moving():
            self.t = self.stage.host.now()
        return self.t


class ShiftScene(Stage):
    colours = staticmethod(colours)
    place_number = staticmethod(lambda _place: None)
    room = None
    name_at = 6, 2

    def __init__(self, host):
        super().__init__(host)
        self.room = NightScene(_Room(self))
        self.show(self.moment)

    def road(self, h, s):
        foot = round(h * 0.24) if self.moment.foot is None else round(self.moment.foot / s)
        return max(1, h - min(foot, h * 2 // 3))

    def moving(self):
        return self._lively() or self._playing() is not None

    def show(self, moment):
        changed = super().show(moment)
        m = self.moment
        self.room.progress = (min(LAMPS - 1, int(m.progress * LAMPS)), LAMPS) \
            if m.state in ("running", "paused") else \
            (LAMPS, LAMPS) if m.state in ("break", "rest", "done") else (0, 0)
        return changed

    def _begin(self, name):
        if not super()._begin(name):
            return False
        if name == "goal":
            self.room.goal_reached()
        return True

    def skip(self):
        self.room.party_from = -99.0
        return super().skip()

    def interval(self):
        wanted = super().interval()
        return wanted if wanted in (None, stage.BUSY_MS) else IDLE_MS

    def tick(self):
        return self.room.tick()

    def draw(self, cr):
        grid = self._grid()
        if grid is None:
            return
        self.room.draw(cr)
        put(cr, self._keep("words", replace(self.moment, hour=0, progress=0), self._words))

    def _words(self, sheet):
        """The name, and the time as lamps in the window."""
        m, c = self.moment, self._light()
        floor = self.road(sheet.h, sheet.s)
        resting = m.state == "break"
        name, k = fit_text(m.name, sheet.w - 66, 2)
        under = 6 + 7 * k if name else 4
        ink = mix(TEAL, (1, 1, 1), 0.7) if resting else c.ink
        if name and pixel.UNKNOWN not in name:
            write(sheet, name, (sheet.w - pixel.text_size(name, k)[0]) // 2, 6, k, ink, c.shadow)
        room = max(7, floor - HEAD - under - 6)
        time, k = fit_text(m.time, sheet.w - 16, max(1, min(6, room // 7)))
        w, h = pixel.text_size(time, k)
        lamp = TEAL if resting else mix(AMBER, (1, 1, 1), 0.35 if m.state == "running" else 0)
        write(sheet, time, (sheet.w - w) // 2, under + max(2, (floor - HEAD - under - h) // 2), k,
              lamp, c.shadow)


class MiniShift(MiniStage, ShiftScene):
    draw = Stage.draw

    def road(self, h, s):
        return h - 3

    def _view(self, c, w, h, panel):
        m = self.moment
        awake = m.state in ("running", "paused")
        t = self.room.host.now()

        def room(sheet: Sheet):
            for i, colour in enumerate(c.sky):
                sheet.rect(0, i * h // 6, w, h, colour)
            sheet.rect(0, h - 3, w, 3, c.dune[2][1])
            tones = self.host.look().theme
            names = {"light": "case_light", "shade": "case_shade", "dark": "metal_dark",
                     "badge": "accent", "tip": "accent"}
            face = idle_face(t) if awake else "asleep"
            for x, y, rw, rh, tone in robot_cells(face, sit=not awake):
                colour = tones.get(names.get(tone, tone), AMBER)
                sheet.rect(panel // 2 + x, h - 3 + y, rw, rh, colour)
        return [self._keep("sky", (step_of(m.hour), panel, awake, idle_face(t)), room)]
