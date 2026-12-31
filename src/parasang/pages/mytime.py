"""My time: the week as seven towers, and below it everything that was done, day after day.
No UI toolkit.

The list goes back to the first day; the tower and the big number belong to the day at its top.
A tower jumps to its day, a click on a row corrects it.
"""
import datetime as dt

from parasang.timer import tracking
from parasang.pages.page import FOOT, Listing, Page
from parasang.pages.paper import AMBER, INK, RED, dim
from parasang.timer.progress import diary, long, short
from parasang.scenes import pages as pictures
from parasang.scenes.hours import colours, mix, step_of

DUSK = step_of(18.5)
ROW = 15


class TimePage(Page):
    name = "time"

    def __init__(self, app):
        super().__init__(app)
        self.day = None             # the chosen one, None is today
        self.list, self.rows = Listing(), []        # (day, seconds, None) or (day, None, entry)
        self.sliding = False        # only the place in the list is new, not what is in it
        self.entry = None           # the id of the entry that is corrected
        self.typing = None          # "title" or "times"
        self.wrong = ""
        self.typed = {}

    @property
    def editing(self):
        return self.typing is not None

    def colours(self):
        return colours(DUSK)

    # ── what the user does ──
    def key(self, name):
        if name == "escape":
            if self.typing:
                self.typing = None
            elif self.entry:
                self.entry = None
            else:
                return super().key(name)
            return True
        if name in ("left", "right"):
            step = -1 if name == "left" else 1
            if not self.entry:
                self._pick(self._today() - dt.timedelta(days=self._ago() - step))
            return True
        if name in ("up", "down"):
            return self.scroll(-1 if name == "up" else 1)
        return False

    def scroll(self, steps):
        if self.entry or not self.list.move(steps):
            return False
        self._moved()
        return True

    def _moved(self):
        """The list was moved: its first row says which day it is."""
        self.sliding, day = True, self.rows[self.list.first][0]
        self.day = None if day == self._today() else day

    def leave(self):
        self.typing = None

    def _today(self):
        return self.store.clock()

    def _ago(self):
        """How many days ago, 0 to 6; older ones have no tower."""
        return max(0, (self._today() - (self.day or self._today())).days)

    def _pick(self, day):
        today = self._today()
        day = min(today, max(today - dt.timedelta(days=6), day))
        self.day = None if day == today else day
        self.list.first = next((i for i, row in enumerate(self.rows) if row[0] == day), 0)

    def _correct(self, entry):
        self.entry, self.wrong = entry.id, ""
        self.typed = {"title": entry.title,
                      "times": tracking.span_text(entry, tracking.tz_of(self.store))}

    def _take(self, what, text):
        self.typed[what], self.typing = text, None

    def _save(self):
        self.wrong = self.app.saving(lambda: tracking.edit_entry(
            self.store, self.log, self.entry, self.typed["title"], self.typed["times"]))
        if not self.wrong:
            self.entry = None

    def _delete(self):
        self.app.saving(lambda: self.log.delete(self.entry) and "")
        self.entry = None

    # ── what is shown ──
    def _read(self):
        """Look at everything again, except while the list is only being moved."""
        if not self.sliding:
            self.rows = [row for day, secs, entries in diary(self.store, self.log)
                         for row in ((day, secs, None), *((day, None, e) for e in entries))]
        self.sliding = False

    def _day_name(self, day):
        ago = (self._today() - day).days
        if ago in (0, 1):
            return ("Today", "Yesterday")[ago]
        return f"{day:%a} {day.day} {day:%b}" + (f" {day.year}" if day.year != self._today().year else "")

    def paint(self, p):
        if self.day and self.day >= self._today():
            self.day = None                     # the clock was set back
        if self.entry and self.log.find(self.entry) is None:
            self.entry = self.typing = None     # deleted on another computer
        if self.entry:
            self._form(p)
        else:
            self._week(p)

    def _week(self, p):
        self._read()
        sums, picked = self.desk.sums, 6 - self._ago()
        strip = p.h - FOOT - 5                          # the dark strip with the signs
        room = 5 if p.h > 197 else 4
        foot = strip - room * ROW - 22
        most = max([d.secs for d in sums.days] + [sums.goal, 1])
        towers = pictures.week(p.sheet, p.c, foot, 42 if room == 5 else 34,
                               [(d.secs / most, d.reached) for d in sums.days], sums.goal / most, picked)
        whole = next((secs for day, secs, e in self.rows if e is None and day == (self.day or self._today())), 0)
        p.text(long(whole), p.w // 2, 9 if room == 5 else 6, 3, INK, "center")
        for i, (box, d) in enumerate(zip(towers, sums.days)):
            x = box[0] + box[2] // 2
            p.text(d.label, x, foot + 10, 1, AMBER if i == picked else mix(p.c.dune[2][0], INK, 0.55), "center")
            p.spot(f"day {i}", box, f"{d.day:%A}, {short(d.secs)}" + (", goal reached" if d.reached else ""),
                   lambda day=d.day: self._pick(day))
        shades = (mix(p.c.dune[1][0], AMBER, 0.12), mix(p.c.dune[2][0], p.c.dune[1][1], 0.4), p.c.dune[3][0],
                  mix(p.c.dune[3][0], p.c.dune[3][1], 0.5), p.c.dune[3][1])
        y, tz = foot + 22, tracking.tz_of(self.store)
        shown = self.list.cut(self.rows, room)
        right = p.w - (20 if self.list.most else 14)
        for i in range(room):
            pictures.layer(p.sheet, p.c, y + i * ROW, shades[i], 40 + i)
        for i, (day, secs, e) in enumerate(shown):
            at, key = y + i * ROW + 5, f"row {self.list.first + i}"
            if e is None:
                empty = "Nothing yet" if day == self._today() else "A day off"
                wide = p.text(long(secs) if secs else empty, right, at, 1, AMBER if secs else dim(INK, 0.7), "right")
                p.text(self._day_name(day), 12, at, 1, AMBER, room=right - 18 - wide)
                continue
            runs = self.log.running is not None and e.id == self.log.running["id"]
            start = e.start.astimezone(tz)
            wide = p.text(long(e.secs), right, at, 1, INK, "right")
            p.text("now" if runs else f"{start.hour}:{start:%M}", 41, at, 1, dim(INK, 0.75), "right")
            room_for = right - 54 - wide
            end = 48 + p.text(e.title, 48, at, 1, INK, room=room_for)
            if not runs and end + 13 < right - wide:
                p.picture("pen", end + 3, at - 1, AMBER, 0.6)
            p.spot(key, (8, at - 4, right - 8, ROW - 1), "Runs now" if runs else f"{e.title}. Correct it",
                   (lambda: self.app.go("timer")) if runs else lambda e=e: self._correct(e))
        self.list.bar(p, y + 3, room * ROW - 5, self._moved)
        p.sheet.rect(0, strip, p.w, p.h - strip, p.c.dune[3][1])
        self.tabs(p)

    def _form(self, p):
        """One entry: its name, its times, and the way to throw it away."""
        pictures.quiet(p.sheet, p.c, p.h - 53)
        y = 24
        for what, label, says in (("title", "Name", "Name"), ("times", "Time", "From and to, like 9:00-10:30")):
            p.text(label, p.w // 2, y, 1, dim(INK, 0.75), "center")
            box = (14, y + 11, p.w - 28, 19)
            if self.typing == what:
                p.entry(what, box, self.typed[what], "", says, lambda t, w=what: self._take(w, t),
                        lambda: setattr(self, "typing", None), keep=True)
            else:
                p.panel(*box, a=0.5)
                p.text(self.typed[what], p.w // 2, y + 17, 1, INK, "center", p.w - 40)
                p.spot(what, box, f"{says}: {self.typed[what]}", lambda w=what: setattr(self, "typing", w))
            y += 40
        p.pair(y + 4, ("save", "SAVE", "Save it", self._save, True),
               ("delete", "DELETE", "Delete this time", self._delete, False), h=17)
        if self.wrong:
            p.lines(self.wrong, p.w // 2, y + 28, p.w - 24, RED)
        p.sign("back", "back", 12, 9, "Back", lambda: self.key("escape"), a=0.8)
        self.tabs(p)
