"""The focus timer: count down or up, a break, and what happens while nobody is there. No UI.

    focus = Focus(store, log)
    focus.start("thesis", 25)      focus.start("", None) counts up
    focus.pause()  focus.resume()  focus.stop()  focus.rename("reading")
    focus.tick(idle)               every second: seconds without mouse or keyboard, 0 if unknown
    focus.view()                   what to show

How the time is kept
    A session is a plan, not a time: its minutes are ordinary entries of src/parasang/timer/timelog.py, and
    everything that counts time (history, groups, sync, older versions) reads only those.

    A pause ends the entry; going on starts a new one with the same name. So an entry never has
    a hole in it: `start + secs` is its end. That is what Day 0.4 and the other computers in
    sync take for granted, when they cut a day at midnight and count overlaps once. One entry
    with "paused: 600" in it would show them wrong times of the day and wrong totals.

    The session itself (how long, which entries, the break) is "focus" in time.json. It is
    written together with the entries, so they can't disagree after a crash. It stays on this
    computer, like the running timer. If it gets lost, no minute is lost with it.

Nobody there
    Parasang knows only for how long nobody touched mouse or keyboard, never what was typed.
    - Idle for AWAY_AFTER: the timer goes on, since reading a book looks the same. Then the
      question: "You were away 40 min. Keep it or remove it?" No answer keeps it.
    - The computer slept, or Parasang was closed or died, for more than MAX_GAP: the entry ends at the
      last sign of life and the session waits (state "away"). The same question; no answer leaves
      it out. Shorter gaps count, as they always did.
    - After AWAY_MOST the session is over, a paused one too. Nobody wants last night's timer.
    A countdown never counts more than its length: the question is only about the time until its end.
"""
import datetime as dt
from contextlib import contextmanager
from dataclasses import dataclass, field

from parasang.timer.timelog import MAX_ENTRY, MAX_GAP, clean_title, duration, read_moment, whole
from parasang.timer.tracking import tz_of
from parasang.timer.values import MAX_MINUTES

LENGTHS = (25, 50, 90)             # minutes, one click each
RESTS = {25: 5, 50: 10, 90: 20}    # the break after each
NO_NAME = "Focus"                  # what a session is called until it gets a name
AWAY_AFTER = 10 * 60               # seconds without a touch that are worth a question
AWAY_MOST = 4 * 3600
USUAL_DAYS = 30                    # what counts as lately
RETRY = 60                         # seconds until a failed save is tried again
NO_DISK = "Can't save your time. Is the disk full?"

READY, RUN, PAUSE, AWAY, BREAK = "ready", "run", "pause", "away", "break"
DONE, RESTED = "done", "rested"    # what tick() tells: the countdown ended, the break ended


def rest_minutes(minutes):
    """How long a break to take after so many minutes of focus."""
    return RESTS.get(minutes) or min(30, max(1, round(minutes / 5)))


@dataclass
class _Away:
    start: dt.datetime
    end: dt.datetime = None        # None: still away
    missing: dt.datetime = None    # the time from here to the end is in no entry


@dataclass
class _Session:
    state: str
    title: str
    target: int                    # seconds, 0 counts up
    ids: list                      # of its entries; the last one is the newest
    since: dt.datetime             # when this state began
    rest: int = 0                  # seconds of the break
    away: list = field(default_factory=list)
    more: dict = field(default_factory=dict)        # fields of a newer Parasang


@dataclass(frozen=True)
class FocusView:
    state: str                     # "ready", "run", "pause", "away" or "break"
    title: str                     # of the session, or of the last one; "" before the first
    minutes: int                   # its length, 0 if it counts up
    worked: int                    # seconds
    left: int                      # seconds of the countdown or the break; 0 if it counts up
    clock: str                     # the big digits: "24:13", counting up "1:02:03"
    frac: float                    # how much of the countdown or break is over, 0..1
    away: str                      # the question to ask, or ""
    problem: str                   # "" or why nothing can be saved


def digits(secs):
    secs = max(0, int(secs))
    hours, minutes = secs // 3600, secs // 60 % 60
    return f"{hours}:{minutes:02d}:{secs % 60:02d}" if hours else f"{minutes}:{secs % 60:02d}"


def spoken(secs):
    """"12 s", "42 min", "1h 05m"."""
    if secs < 60:
        return f"{int(max(0, secs))} s"
    return f"{int(secs) // 60} min" if secs < 3600 else duration(secs)


class Focus:
    """One session at a time. Clocks and saving are those of the TimeLog."""

    def __init__(self, store, log):
        self.store, self.log = store, log
        self.problem = ""
        self._news = ""             # for the next tick
        self._seen = 0              # seconds of the running entry at the last look
        self._retry = None          # when to try saving again
        log.zone = lambda: tz_of(store)
        self._s = _read(log.focus)
        with self._step():
            pass

    # ── saving ──
    @contextmanager
    def _step(self, idle=0):
        """Do something to the session as it is now, and save everything at once."""
        try:
            with self.log.together():
                self._catch_up(idle)
                yield
                self._check_end()
                plan = _write(self._s)
                if plan != self.log.focus:
                    self.log.focus = plan
                    self.log.save(tell=False)
                if self._retry is not None and self.log.seconds() >= self._retry:
                    self.log.save()
                wanted = self.log.waiting()
        except OSError:             # it is all in memory: go on, and try again
            self.problem, self._retry = NO_DISK, self.log.seconds() + RETRY
        else:
            if wanted:
                self.problem, self._retry = "", None

    # ── what the user does ──
    def start(self, title="", minutes=LENGTHS[0]):
        """Focus on this from now on. minutes: None or 0 counts up. False if it makes no sense,
        or if something runs: that is stopped first, so no timer ends unseen."""
        if minutes and not whole(minutes, 1, MAX_MINUTES):
            return False
        with self._step():
            if self.log.running:
                return False
            self._s = _Session(READY, clean_title(title) or NO_NAME, (minutes or 0) * 60, [],
                               self.log.now())
            self._go()
        return True

    def pause(self):
        with self._step():
            if self._s and self._s.state == RUN:
                self._end(PAUSE)
                return True
        return False

    def resume(self):
        """Go on after a pause. After being away it leaves the question open."""
        with self._step():
            if self._s and self._s.state in (PAUSE, AWAY):
                self._go()
                return True
        return False

    def stop(self):
        """End the session, or the break. The time stays."""
        with self._step():
            if self._s and self._s.state != READY:
                self._end(READY)
                return True
        return False

    def take_break(self):
        """End the session and rest, as long as fits what was worked."""
        with self._step():
            if self._s and self._s.state in (RUN, PAUSE, AWAY):
                self._end(BREAK)
                self._s.rest = 60 * rest_minutes(round(self._worked() / 60))
                return True
        return False

    def again(self):
        """The same thing once more, for as long as last time. Ends a break."""
        s = self._s
        return bool(s) and self.start(s.title, s.target // 60)

    def rename(self, title):
        """Another name for the whole session, also for the part before a pause."""
        title = clean_title(title)
        with self._step():
            if title and self._s and self._s.state != READY:
                self._s.title = title
                self.log.rename(self._s.ids, title)
                return True
        return False

    def keep_away(self):
        """"Keep it": the time away was work, too."""
        return self._answer(True)

    def remove_away(self):
        """"Remove it": the time away doesn't count."""
        return self._answer(False)

    def _answer(self, keep):
        with self._step():
            s, log = self._s, self.log
            asked = [a for a in s.away if a.end] if s else []
            if not asked:
                return False
            s.away = [a for a in s.away if not a.end]
            for a in asked:
                if not keep:
                    s.ids[:0] = log.cut(s.ids, a.start, a.end)
                elif a.missing:
                    e = log.add(s.title, a.missing, round((a.end - a.missing).total_seconds()))
                    if e:
                        s.ids.insert(0, e.id)
            if log.running:
                s.since = log.running["start"]      # cut() may have moved it
            if s.state == AWAY:
                if s.target and self._worked() >= s.target:
                    self._done(asked[-1].end)
                else:
                    self._go()
            return True

    # ── time passes ──
    def tick(self, idle=0):
        """Call it every second, or at least once a minute. idle: for how many seconds nobody has
        touched the computer. Returns "done" when a countdown ended, "rested" when a break did,
        else "". It saves once a minute and when something happens."""
        with self._step(idle):
            pass
        news, self._news = self._news, ""
        return news

    def _catch_up(self, idle):
        log, s = self.log, self._s
        if log.due():
            log.beat()
        run = log.running
        if run and not (s and s.state == RUN and run["id"] in s.ids):
            # Started by a Parasang that knows no sessions, or on another page: it counts up.
            s = self._s = _Session(RUN, run["title"], 0, [run["id"]], run["start"])
            self._seen = log.running_secs()
        elif run and run["title"] != s.title:
            s.title = run["title"]
        elif s and s.state == RUN and not run:
            self._stopped()
        self._look_who_is_there(idle)
        self._check_end()
        if s and s.state in (PAUSE, AWAY) and (log.now() - s.since).total_seconds() > AWAY_MOST:
            s.state = READY
        if s and s.state == BREAK:
            passed = (log.now() - s.since).total_seconds()
            if passed < 0:                      # the clock was set back
                s.since = log.now()
            elif passed >= s.rest:
                s.state, self._news = READY, self._news or RESTED

    def _stopped(self):
        """The entry has ended without us: nobody was there, or it was paused somewhere else."""
        s, now = self._s, self.log.now()
        entry = self.log.find(s.ids[-1]) if s.ids else None
        end = entry.end if entry else s.since       # none: it was too short to keep
        left = s.target - self._worked() if s.target else AWAY_MOST
        gap = (now - end).total_seconds()
        if left <= 0:
            self._done(end)
        elif gap <= MAX_GAP:                        # or the clock was set back: nobody can know
            self._back(end)
            s.state, s.since = PAUSE, now
        elif gap > AWAY_MOST:
            self._back(end)
            s.state, s.since = READY, now
        else:
            open_ = s.away.pop() if s.away and s.away[-1].end is None else None
            s.away.append(_Away(open_.start if open_ else end,
                                end + dt.timedelta(seconds=min(gap, left)), end))
            s.state, s.since = AWAY, now

    def _look_who_is_there(self, idle):
        s = self._s
        if not s or s.state != RUN:
            return
        now, is_open = self.log.now(), bool(s.away) and s.away[-1].end is None
        if idle < AWAY_AFTER:
            if is_open:
                self._back(now - dt.timedelta(seconds=max(0, idle)))
        elif not is_open:
            start = max(now - dt.timedelta(seconds=min(idle, MAX_ENTRY)), s.since)
            if (now - start).total_seconds() >= AWAY_AFTER:
                s.away.append(_Away(start))
        elif (now - s.away[-1].start).total_seconds() >= AWAY_MOST:
            self._end(READY)

    def _back(self, at):
        """Somebody is there again, since `at`. What is left is the question."""
        s = self._s
        if s.away and s.away[-1].end is None:
            if (at - s.away[-1].start).total_seconds() >= 60:
                s.away[-1].end = at
            else:
                s.away.pop()

    def _go(self):
        """Start the next entry of the session."""
        s = self._s
        self.log.start(s.title)
        s.ids.append(self.log.running["id"])
        s.state, s.since, self._seen = RUN, self.log.running["start"], 0

    def _end(self, state, less=0):
        """Leave the present state for another one. The running entry ends."""
        s, at = self._s, self.log.now() - dt.timedelta(seconds=less)
        if s.state == RUN:
            self._back(at)
            self.log.pause(less)
        s.state, s.since = state, at

    def _check_end(self):
        """The countdown is over: what ran since then doesn't count, however late we look."""
        s = self._s
        if not s or s.state != RUN:
            return
        secs, too_many = self.log.running_secs(), self._worked() - s.target
        if s.target and too_many >= 0:
            self._done(less=min(too_many, max(0, secs - self._seen)))
        self._seen = secs

    def _done(self, at=None, less=0):
        s = self._s
        self._end(BREAK, less)
        s.since, s.rest = at or s.since, 60 * rest_minutes(s.target // 60)
        self._news = DONE

    def _worked(self):
        """Seconds in the session's entries, with whatever was corrected by hand or by sync."""
        s, run = self._s, self.log.running
        ids, secs = set(s.ids), 0
        for e in reversed(self.log.entries):
            if e.id in ids:
                secs += e.secs
                ids.discard(e.id)
                if not ids:
                    break
        return secs + (self.log.running_secs() if run and run["id"] in ids else 0)

    # ── what to show ──
    def view(self):
        """Changes nothing. After tick() it is up to date."""
        s = self._s
        if s is None:
            return FocusView(READY, "", LENGTHS[0], 0, LENGTHS[0] * 60, digits(LENGTHS[0] * 60),
                             0.0, "", self.problem)
        whole, worked = s.target, 0
        if s.state == BREAK:
            whole = s.rest
            past = min(whole, max(0, int((self.log.now() - s.since).total_seconds())))
        elif s.state == READY:
            past = 0
        else:
            past = worked = self._worked()
        left = max(0, whole - past)
        away = sum((a.end - a.start).total_seconds() for a in s.away if a.end)
        return FocusView(s.state, s.title, s.target // 60, worked, left,
                         digits(left if whole else past), min(1.0, past / whole) if whole else 0.0,
                         f"You were away {spoken(away)}. Keep it or remove it?" if away else "",
                         self.problem)

    def until_change(self):
        """Seconds until view().clock shows something else, or None while it stands still."""
        s = self._s
        if s and s.state == RUN:
            return self.log.to_next_second()
        if s and s.state == BREAK:
            return 1 - (self.log.now() - s.since).total_seconds() % 1
        return None

    def usual(self, most=4):
        """For one click each: what was done last, then the names used most in the last days."""
        now, found = self.log.now(), {}
        for e in reversed(self.log.entries):                # the newest spelling wins
            name = e.title.casefold()
            days = found.setdefault(name, (e.title, e.start, set()))[2]
            if e.title != NO_NAME and now - e.start <= dt.timedelta(days=USUAL_DAYS):
                days.add(e.start.date())
        ranked = sorted((v for v in found.values() if v[0] != NO_NAME),
                        key=lambda v: (len(v[2]), v[1]), reverse=True)
        last = max((v[1] for v in ranked), default=None)
        ranked.sort(key=lambda v: v[1] != last)             # the others keep their order
        return [title for title, _start, _days in ranked[:most]]


# ── the session in the file ──

def _write(s):
    if s is None:
        return None
    return {**s.more, "state": s.state, "title": s.title, "target": s.target, "ids": list(s.ids),
            "since": s.since.isoformat(), "rest": s.rest,
            "away": [[t and t.isoformat() for t in (a.start, a.end, a.missing)] for a in s.away]}


def _read(raw):
    """The session in time.json, or None if it makes no sense."""
    if not isinstance(raw, dict) or not isinstance(raw.get("title"), str):
        return None
    title, since, ids = clean_title(raw["title"]), read_moment(raw.get("since")), raw.get("ids")
    if raw.get("state") not in (READY, RUN, PAUSE, AWAY, BREAK) or not title or since is None \
            or not whole(raw.get("target"), 0, MAX_MINUTES * 60) or raw["target"] % 60 \
            or not whole(raw.get("rest"), 0, 3600) \
            or not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        return None
    away = []
    for a in raw["away"] if isinstance(raw.get("away"), list) else ():
        start, end, missing = map(read_moment, a) if isinstance(a, list) and len(a) == 3 else (None,) * 3
        if start and (end is None or end >= start):
            away.append(_Away(start, end, missing))
    if raw["state"] == AWAY and not any(a.end for a in away):
        raw = {**raw, "state": PAUSE}           # nothing to ask
    known = ("state", "title", "target", "ids", "since", "rest", "away")
    return _Session(raw["state"], title, raw["target"], list(ids), since, raw["rest"], away,
                    {k: v for k, v in raw.items() if k not in known})
