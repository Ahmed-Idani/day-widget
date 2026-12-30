"""What lies on the desk: the timer page and the small window, as plain data. No UI.

    desk = Desk(store, log)
    desk.view()             what to show: the Moment of the scene, the buttons, a question
    desk.do("main")         the big button; the other words are in ACTIONS
    desk.tick(idle)         time passes
    desk.take_news()        what has just happened: "done", "rested" or "goal", each once

The rules of the time itself are in src/parasang/timer/focus.py, those of the goal in
src/parasang/timer/progress.py. Here is what a person sees of them, and when: one thing at a time,
never twice, and never in the way.

    - It counts up. Counting down is a choice behind the hourglass.
    - A question stands over the scene. The timer never waits for it.
    - The goal is celebrated once a day: at once in the scene, and with a picture of its own as
      soon as nothing runs.
    - Two clicks in a row are one: START turns into a pause under the pointer.
"""
from dataclasses import dataclass, replace

from parasang import NAME
from parasang.timer.focus import AWAY, BREAK, NO_DISK, NO_NAME, PAUSE, READY, RETRY, RUN, Focus, digits, spoken
from parasang.timer.progress import progress, short, story
from parasang.scenes import theme_of
from parasang.scenes.stage import Moment
from parasang.timer.stories import DESERT
from parasang.timer.timelog import clean_title
from parasang.timer.values import MAX_MINUTES

LENGTHS = (0, 25, 50, 90)           # 0 counts up, as usual; the others count down
NAMES = 3                           # things to start with one click
TWICE = 0.4                         # seconds in which a second click is the same click
EVENING = 18
PARTY = 20                          # seconds the picture of the goal stays, if nobody clicks
MOVED = f"{NAME} is a focus timer now. Your old tasks are still saved."
DAMAGED = "Your data could not be read. A copy is kept beside it."


@dataclass(frozen=True)
class Note:
    """Something said over the scene. what: "problem", "away", "tasks" or "damaged"."""
    what: str
    text: str
    buttons: tuple = ()             # ((word, action), ...)


ASK = "What's next?"                # stands where the name will be


@dataclass(frozen=True)
class Length:
    minutes: int
    text: str                       # "25", "" counts up
    on: bool


@dataclass(frozen=True)
class DeskView:
    moment: Moment
    main: str                       # the big button: "start", "pause", "play", or "" for none
    says: str                       # the same in words
    stop: str                       # what the other button ends, or ""
    name: str                       # what is being done, or will be with START
    unnamed: bool                   # it has no name of its own yet
    naming: bool                    # it can get a name now
    names: tuple                    # things to start with one click
    lengths: tuple                  # Length: while they are being chosen, else ()
    minutes: int                    # of the next session
    note: object                    # a Note, or None
    party: bool                     # the picture of the goal is shown: any click ends it


class Desk:
    def __init__(self, store, log):
        self.store, self.log, self.focus = store, log, Focus(store, log)
        self.choosing = False       # the lengths are shown
        self.saved = ""             # what the last STOP kept, in words
        self.planned = ""           # the name of the next session, given before START
        self.problem = ""
        self.damaged = bool(store.recovered_from or log.recovered_from)
        self.news = []
        self.party_day = None       # the day whose goal still gets its picture
        self.party_since = None     # when it was shown first
        self._pressed = float("-inf")
        self._counted = None
        if not self.has_tasks():
            self.saving(lambda: store.note_seen("tasks"))
        self.count()

    # ── counting ──
    def has_tasks(self):
        """Tasks of the versions before 1.0. They stay in the file; nothing here changes them."""
        return any(self.store.data["days"].values())

    def count(self):
        """Read every entry again: after a change, and once a minute while something runs."""
        self.places = theme_of(self.store.settings["theme"]).places
        self.sums = progress(self.store, self.log)
        self.story = story(self.store, self.log, self.places or DESERT)
        self._counted = self._when()
        today = self.store.key
        if self.sums.reached and self.store.seen("goal") != today:
            self.party_day = today
            self.news.append("goal")
            self.saving(lambda: self.store.note_seen("goal", today))

    def _when(self):
        return self.store.key, int(self.log.seconds() // 60) if self.log.running else None

    def saving(self, work):
        """Do something that saves. On a full disk it counts all the same, and is saved later."""
        try:
            done = work()
        except OSError:
            self.problem, self._again = NO_DISK, self.log.seconds() + RETRY
            return True
        self.problem = ""
        return done

    # ── time passes ──
    def tick(self, idle=0):
        """idle: seconds since somebody touched the computer, 0 if nobody knows."""
        if self.problem and self.log.seconds() >= self._again:
            self.saving(self.store.save)
        news = self.focus.tick(idle if self.store.settings["away"] else 0)
        if news:
            self.news.append(news)
        if news or self._when() != self._counted:
            self.count()
        if self.party(self.focus.view().state):
            self.party_since = self.party_since or self.log.seconds()
            if self.log.seconds() - self.party_since >= PARTY:
                self.end_party()

    def until_change(self):
        """Seconds until the time on the page is another one; None while it stands still."""
        return self.focus.until_change()

    def take_news(self):
        news, self.news = self.news, []
        return news

    # ── what the user does ──
    def do(self, action, arg=None):
        """One of ACTIONS. True if something is different now."""
        done = ACTIONS[action](self, *(() if arg is None else (arg,)))
        self.count()
        return done

    def _twice(self):
        """Is this the second half of a double click?"""
        now, before = self.log.seconds(), self._pressed
        self._pressed = now
        return 0 <= now - before < TWICE

    def main(self):
        if self._twice():
            return False
        state = self.focus.view().state
        if self.party(state):
            return self.end_party()
        if state == RUN:
            return self.focus.pause()
        if state in (PAUSE, AWAY):
            return self.focus.resume()
        return self.focus.again() if state == BREAK else self.start(again=True)

    def start(self, name="", again=False):
        """Start this, or something without a name. Not while something runs. again: the double
        click was looked for already."""
        if not again and self._twice():
            return False
        if self.focus.view().state in (RUN, AWAY) or not \
                self.focus.start(name or self.planned, self.store.settings["minutes"] or None):
            return False
        self.choosing, self.party_day, self.planned = False, None, ""
        return True

    def stop(self):
        """The time stays, and `saved` says so."""
        if self._twice():
            return False
        f = self.focus.view()
        self.saved = f"Saved: {f.title}, {spoken(f.worked)}" if f.state in (RUN, PAUSE, AWAY) else ""
        return self.focus.stop()

    def pause(self):
        return self.focus.pause()

    def resume(self):
        return self.focus.resume()

    def rename(self, name):
        """Before START it is the name of what comes; an empty one takes it back."""
        if self.focus.view().state == READY:
            self.planned = clean_title(name)
            return True
        return self.focus.rename(name)

    def choose(self):
        """Show the lengths, or put them away."""
        if self._twice() or self.focus.view().state != READY:
            return False
        self.choosing = not self.choosing
        return True

    def length(self, minutes):
        """How long the next session is. Text, as typed, is fine; nonsense changes nothing."""
        try:
            minutes = int(minutes)
        except (TypeError, ValueError):
            return False
        if not 0 <= minutes <= MAX_MINUTES:
            return False
        self._pressed = self.log.seconds()
        self.choosing = False
        return self.saving(lambda: self.store.set("minutes", minutes))

    def dismiss(self, what):
        """The note was read."""
        if what == "tasks":
            self.saving(lambda: self.store.note_seen("tasks"))
        elif what == "damaged":
            self.damaged = False
        return True

    def end_party(self):
        self.party_day = self.party_since = None
        return True

    # ── what is shown ──
    def party(self, state):
        return self.party_day == self.store.key and state in (READY, BREAK)

    def hour(self):
        """The time of the day, 18.5 is half past six in the evening."""
        now = self.log.now()
        return now.hour + now.minute / 60

    def _resting(self):
        """A day off: nothing today, and it is evening or yesterday was one, too."""
        days = self.sums.days
        return not days[-1].secs and self.story.hours > 0 and \
            (not days[-2].secs or self.hour() >= EVENING)

    def _note(self, f):
        problem = f.problem or self.problem
        if problem:
            return Note("problem", problem)
        if f.away:
            return Note("away", f.away, (("KEEP", "keep"), ("REMOVE", "remove")))
        if self.damaged:
            return Note("damaged", DAMAGED, (("OK", "ok"),))
        if not self.store.seen("tasks") and self.has_tasks():
            return Note("tasks", MOVED, (("EXPORT", "export"), ("OK", "ok")))
        return None

    def _moment(self, f, minutes):
        way = f.worked % 3600 / 3600 if f.state in (RUN, PAUSE, AWAY) and not f.minutes else f.frac
        what = dict(hour=self.hour(), place=self.story.place)
        if f.state == READY:
            return Moment(digits(60 * minutes), self.planned or ASK, "rest" if self._resting() else "idle", 0.5, **what)
        if f.state == BREAK:
            return Moment(f.clock, "Break", "break", 0, **what)
        return Moment(f.clock, f.title, "running" if f.state == RUN else "paused", way, **what)

    def view(self):
        """Changes nothing. After tick() it is up to date."""
        f, minutes = self.focus.view(), self.store.settings["minutes"]
        ready, active = f.state == READY, f.state in (RUN, PAUSE, AWAY)
        party = self.party(f.state)
        moment = self._moment(f, minutes)
        if party:
            moment = Moment(short(self.sums.today), "", "done", 0.75, moment.hour)
        note = None if party else self._note(f)
        if note and note.what != "problem":
            moment = replace(moment, name="")       # the question stands in its place
        return DeskView(
            moment=moment, party=party,
            main="" if party else "start" if ready else "pause" if f.state == RUN else "play",
            says="Start" if ready else "Pause" if f.state == RUN else
                 "Start again" if f.state == BREAK else "Go on",
            stop="" if ready or party else "End the break" if f.state == BREAK else "Stop",
            name=f.title if active else self.planned if ready and not party else "",
            unnamed=active and f.title == NO_NAME, naming=active or ready and not party,
            names=tuple(self.focus.usual(NAMES)) if ready and not party and not self.choosing else (),
            lengths=self._lengths(minutes) if self.choosing and ready and not party else (),
            minutes=minutes, note=note)

    @staticmethod
    def _lengths(minutes):
        return tuple(Length(n, str(n or ""), n == minutes) for n in LENGTHS)


ACTIONS = {"main": Desk.main, "stop": Desk.stop, "pause": Desk.pause, "resume": Desk.resume,
           "start": Desk.start, "rename": Desk.rename, "choose": Desk.choose, "length": Desk.length,
           "keep": lambda desk: desk.focus.keep_away(), "remove": lambda desk: desk.focus.remove_away(),
           "ok": Desk.dismiss, "party": Desk.end_party}
