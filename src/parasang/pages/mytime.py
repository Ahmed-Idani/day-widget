"""My time: a day, its week as seven towers, and what the time went into. No UI toolkit.

A tower chooses its day, a name shows its entries, an entry can be corrected. The story has a
page of its own behind one line.
"""
import datetime as dt

from parasang.timer import tracking
from parasang.pages.page import FOOT, Listing, Page
from parasang.pages.paper import AMBER, DARK, INK, RED, dim
from parasang.timer.progress import names_of, short
from parasang.scenes import pages as pictures
from parasang.scenes import theme_of
from parasang.scenes.hours import colours, mix, step_of

DUSK, NIGHT = step_of(18.5), step_of(22)
ROW = 15


class TimePage(Page):
    name = "time"

    def __init__(self, app):
        super().__init__(app)
        self.day = None             # the chosen one, None is today
        self.names, self.entries = Listing(), Listing()
        self.inside = None          # a name whose entries are shown
        self.entry = None           # the id of the entry that is corrected
        self.typing = None          # "title" or "times"
        self.wrong = ""
        self.typed = {}
        self.place = None           # the place of the story that is shown, 1 to 20

    @property
    def editing(self):
        return self.typing is not None

    def colours(self):
        return colours(NIGHT if self.place else DUSK)

    # ── what the user does ──
    def key(self, name):
        if name == "escape":
            if self.typing:
                self.typing = None
            elif self.entry:
                self.entry = None
            elif self.inside is not None:
                self.inside = None
            elif self.place:
                self.place = None
            else:
                return super().key(name)
            return True
        if name in ("left", "right"):
            step = -1 if name == "left" else 1
            if self.place:
                self._go_to(self.place + step)
            elif self.inside is None:
                self._pick(self._today() - dt.timedelta(days=self._ago() - step))
            return True
        if name in ("up", "down"):
            return self.scroll(-1 if name == "up" else 1)
        return False

    def scroll(self, steps):
        if self.place or self.entry:
            return False
        return (self.names if self.inside is None else self.entries).move(steps)

    def leave(self):
        self.typing = None

    def _today(self):
        return self.store.clock()

    def _ago(self):
        return min(6, max(0, (self._today() - (self.day or self._today())).days))

    def _pick(self, day):
        today = self._today()
        day = min(today, max(today - dt.timedelta(days=6), day))
        self.day = None if day == today else day
        self.inside, self.names.first = None, 0

    def _open(self, name):
        self.inside, self.entries.first = name, 0

    def _go_to(self, place):
        self.place = min(self.desk.story.place, max(1, place))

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
            if not any(e.title.casefold() == self.inside.casefold() for e in self._day_entries()):
                self.inside = None

    def _delete(self):
        self.app.saving(lambda: self.log.delete(self.entry) and "")
        self.entry = None
        if not self._entries():
            self.inside = None

    # ── what is shown ──
    def _day_entries(self):
        tz, day = tracking.tz_of(self.store), self.day or self._today()
        return [e for e in reversed(self.log.entries) if e.start.astimezone(tz).date() == day]

    def _entries(self):
        return [e for e in self._day_entries() if e.title.casefold() == self.inside.casefold()]

    def paint(self, p):
        if self.day and not 0 < (self._today() - self.day).days <= 6:
            self._pick(self._today())           # the week went on
        if self.entry and self.log.find(self.entry) is None:
            self.entry = self.typing = None     # deleted on another computer
        if self.place:
            self._story(p)
        elif self.entry:
            self._form(p)
        else:
            self._week(p)

    def _week(self, p):
        sums, picked = self.desk.sums, 6 - self._ago()
        strip = p.h - FOOT - 5                          # the dark strip with the signs
        room = 3 if p.h > 190 else 2
        foot = strip - room * ROW - ROW - 22
        most = max([d.secs for d in sums.days] + [sums.goal, 1])
        towers = pictures.week(p.sheet, p.c, foot, 50, [(d.secs / most, d.reached) for d in sums.days],
                               sums.goal / most, picked)
        p.text(short(sums.days[picked].secs), p.w // 2, 11, 3, INK, "center")
        for i, (box, d) in enumerate(zip(towers, sums.days)):
            x = box[0] + box[2] // 2
            p.text(d.label, x, foot + 10, 1, AMBER if i == picked else mix(p.c.dune[2][0], INK, 0.55), "center")
            p.spot(f"day {i}", box, f"{d.day:%A}, {short(d.secs)}" + (", goal reached" if d.reached else ""),
                   lambda day=d.day: self._pick(day))
        shades = (mix(p.c.dune[1][0], AMBER, 0.12), mix(p.c.dune[2][0], p.c.dune[1][1], 0.4), p.c.dune[3][0],
                  p.c.dune[3][1])
        y = foot + 22
        listing = self.names if self.inside is None else self.entries
        if self.inside is None:
            rows = [(name, short(secs), lambda n=name: self._open(n), f"{name}, {short(secs)}")
                    for name, secs in names_of(self.store, self.log, self.day or self._today())]
        else:
            tz = tracking.tz_of(self.store)
            rows = [(tracking.span_text(e, tz), short(e.secs) if e.secs >= 60 else f"{e.secs}S",
                     lambda e=e: self._correct(e), "Correct it") for e in self._entries()]
            if self.log.running and self.log.running["title"].casefold() == self.inside.casefold() \
                    and not self.day:
                rows.insert(0, ("now", short(self.log.running_secs()), lambda: self.app.go("timer"), "Runs now"))
        shown = listing.cut(rows, room)
        for i in range(room):
            pictures.layer(p.sheet, p.c, y + i * ROW, shades[i], 40 + i)
        for i, (left, right, run, says) in enumerate(shown):
            at = y + i * ROW + 5
            wide = p.text(right, p.w - 14, at, 1, INK, "right")
            p.text(left, 14, at, 1, INK, room=p.w - 34 - wide)
            p.spot(f"row {listing.first + i}", (8, at - 4, p.w - 16, ROW - 1), says, run)
        if not rows:
            p.text("Nothing yet" if not self.day else "A day off", p.w // 2, y + 5, 1, INK, "center")
        listing.bar(p, p.w - 6, y + 3, room * ROW - 5)
        self._last_row(p, y + room * ROW, shades[-1])
        p.sheet.rect(0, strip, p.w, p.h - strip, p.c.dune[3][1])
        self.tabs(p)

    def _last_row(self, p, y, colour):
        """The way back from the entries of a name, or the way to the story."""
        pictures.layer(p.sheet, p.c, y, mix(colour, DARK, 0.35), 47)
        if self.inside is not None:
            p.sign("back", "back", 13, y + 3, "Back to the day", lambda: self.key("escape"), a=0.8, room=4)
            p.text(self.inside, 28, y + 5, 1, AMBER, room=p.w - 42)
            return
        story = self.desk.story
        if theme_of(self.store.settings["theme"]).places and story.hours > 0:
            p.text(story.name, 14, y + 5, 1, AMBER, room=p.w - 40)
            p.picture("right", p.w - 18, y + 5, AMBER)
            p.spot("story", (8, y + 1, p.w - 16, ROW - 1), f"The story: {story.name}",
                   lambda: self._go_to(story.place))

    def _form(self, p):
        """One entry: its name, its times, and the way to throw it away."""
        pictures.quiet(p.sheet, p.c, p.h - 46)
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

    def _story(self, p):
        story, all_places = self.desk.story, theme_of(self.store.settings["theme"])
        self.place = min(self.place, story.place)
        hours, name, line = all_places.places[self.place - 1]
        ground = p.h - 80
        pictures.landmark(p.sheet, p.c, all_places.sights, self.place, ground)
        p.sign("back", "back", 12, 9, "Back", lambda: self.key("escape"), a=0.8)
        p.text(name, p.w // 2, 30, 2 if len(name) * 12 < p.w - 20 else 1, INK, "center")
        y = ground + 14
        p.lines(line, p.w // 2, y, p.w - 24)
        here = self.place == story.place
        gone = int(story.hours) if here else hours
        p.text(f"{gone} parasang{'s' * (gone != 1)}", p.w // 2, 50, 1, AMBER, "center")
        if self.place > 1:
            p.sign("earlier", "left", 12, ground - 18, "The place before", lambda: self._go_to(self.place - 1), a=0.8, room=8)
        if not here:
            p.sign("later", "right", p.w - 16, ground - 18, "The next place", lambda: self._go_to(self.place + 1), a=0.8, room=8)
        self.tabs(p)
