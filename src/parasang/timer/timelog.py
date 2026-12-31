"""The time tracker: what you worked on, and for how long. No UI imports.

An entry stands on its own: it has a name and a time, and may belong to a task.
Tasks are what you plan, entries are what you did, so an entry outlives its task.

One entry runs at a time. It is started and paused by hand; it ends by itself
only when it has to (its task is done or gone, the computer slept, Parasang died).

Everything is in time.json, next to data.json:

    {
      "running": {"id": "0f…", "title": "write", "task": "a1b2c3d4",
                  "start": "2026-12-29T09:14:03+01:00",
                  "secs": 1260, "beat": "2026-12-29T09:35:03+01:00"},
      "entries": [{"id": "3c…", "title": "call mum", "task": null,
                   "start": "2026-12-29T08:00:00+01:00", "secs": 1500}],
      "estimates": {"a1b2c3d4": 30},
      "gone": ["3c…", "~a1b2c3d4"],
      "focus": {…}
    }

Why its own file: Day 0.3 and older drop fields they don't know when they save
data.json, so going back to an older version would erase the times.

task:  the id of the *first* copy of a task (Store.roots()), so its time stays
       together while it rolls over from day to day. null: no task.
title: the entry's own name. It follows the task's name while there is one.
secs:  time worked. start + secs is when the entry ended.
beat:  the last sign of life of a running entry. The UI calls beat() every
       BEAT_EVERY seconds. If a beat is more than MAX_GAP late, the computer
       slept or Parasang was not running, and the entry ends at the last beat.
       That needs no suspend or lock hooks, so it works the same on every OS.
estimates: minutes planned per task. Parasang no longer asks for them; what is in the
       file stays there, and is synced.
gone:  deleted entries, and estimates (~), that the other computers don't know
       about yet. Only there once sync was turned on (see src/parasang/online/sync.py).
focus: the focus session, which belongs to src/parasang/timer/focus.py. It is in this file so that a
       session and its minutes are always saved together. Day 0.4 drops it when it
       saves; the minutes are in the entries, so nothing but the countdown is lost.

Fields this version doesn't know, on top or in an entry, are kept as they are.
"""
import datetime as dt
import json
import os
import re
import time
import uuid
from contextlib import contextmanager
from typing import NamedTuple

BEAT_EVERY = 60                    # seconds between beats
MAX_GAP = 180                      # a later beat than this means: nobody was working
MIN_ENTRY = 5                      # shorter ones are a misclick
MAX_ENTRY = 24 * 3600
MAX_TITLE = 500
MAX_ESTIMATE = 24 * 60             # minutes
MAX_FILE = 32 * 1024 * 1024
MAX_GONE = 10_000
TOP_FIELDS = ("running", "entries", "estimates", "gone", "focus")

_TIMES_RE = re.compile(r"\s*(\d{1,2})(?:[:.h](\d\d))?\s*[-–]\s*(\d{1,2})(?:[:.h](\d\d))?\s*", re.A)


class Entry(NamedTuple):
    id: str
    title: str
    task: str                      # root id of its task, or None
    start: dt.datetime             # aware
    secs: int

    @property
    def end(self):
        return self.start + dt.timedelta(seconds=self.secs)


def new_id():
    return uuid.uuid4().hex


def clean_title(text):
    return " ".join((text or "").split())[:MAX_TITLE]


def parse_times(text):
    """'9:00-10:30', '9-10' or '9.00 – 10.30' -> (9:00, 10:30), else None."""
    m = _TIMES_RE.fullmatch(text or "")
    try:
        return (dt.time(int(m[1]), int(m[2] or 0)), dt.time(int(m[3]), int(m[4] or 0))) if m else None
    except ValueError:                  # 25:00
        return None


def duration(secs):
    """'<1m', '42m', '1h 05m'. Minutes are enough, and need one repaint a minute."""
    minutes = int(max(0, secs)) // 60
    if minutes < 1:
        return "<1m"
    return f"{minutes}m" if minutes < 60 else f"{minutes // 60}h {minutes % 60:02d}m"


def read_moment(value):
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        m = dt.datetime.fromisoformat(value)
    except ValueError:
        return None
    return m if m.tzinfo else None


def whole(value, low, high):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def _clean_entry(raw):
    if not isinstance(raw, dict) or not isinstance(raw.get("title"), str):
        return None
    title, start, task = clean_title(raw["title"]), read_moment(raw.get("start")), raw.get("task")
    if not title or start is None or not whole(raw.get("secs"), 0, MAX_ENTRY):
        return None
    if not 1970 <= start.year < 2200:           # nonsense, and at the edges dates overflow
        return None
    eid = raw.get("id")
    return Entry(eid if isinstance(eid, str) and eid else new_id(), title,
                 task if isinstance(task, str) and task else None, start, raw["secs"])


def _around(start, secs, a, b):
    """How many of the seconds from start on lie before a, and how many after b."""
    before = min(secs, max(0, (a - start).total_seconds()))
    after = secs - min(secs, max(before, (b - start).total_seconds()))
    return before, after


class TimeLog:
    """Entries of work, saved atomically (and privately) to one JSON file.

    now():  the wall clock, aware. mono(): seconds that never jump.
    Both are for tests. The wall clock says when, mono says how long.
    """

    def __init__(self, path, now=None, mono=None):
        self.path = path
        self._wall = now or (lambda: dt.datetime.now().astimezone())
        self._mono = mono or time.monotonic
        self.entries = []               # [Entry], oldest first, without the running one
        self.estimates = {}             # root id -> minutes
        self.running = None             # {"id", "title", "task", "start", "secs", "beat"}
        self.gone = None                # ids of what was deleted; None: nobody asks
        self.focus = None               # what src/parasang/timer/focus.py keeps here, a dict
        self.zone = lambda: None        # the time zone new entries are written in, None: the system's
        self.on_save = None             # called after each save, except of a beat
        self.recovered_from = None      # path of a backup made from an unreadable file
        self._more, self._extra = {}, {}    # fields we don't know: {entry id: {…}}, and on top
        self._held = None               # inside together(): the saves that wait
        self._last = self._mono()
        self._load()

    def now(self):
        """The wall clock with a fixed offset: Python subtracts two times of the same
        *named* zone by their hands, which is an hour off when summer time starts."""
        now = self._wall()
        now = now.astimezone(self.zone() or now.tzinfo)
        return now.astimezone(dt.timezone(now.utcoffset()))

    def seconds(self):
        """Seconds that never jump, for measuring how long something takes."""
        return self._mono()

    # ── file ──
    def _load(self):
        try:
            if os.path.getsize(self.path) > MAX_FILE:
                raise ValueError("too large")
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict):
                raise ValueError("not an object")
        except FileNotFoundError:
            return
        except (OSError, ValueError, RecursionError):
            backup = f"{self.path}.broken-{time.strftime('%Y%m%d-%H%M%S')}"
            try:
                os.replace(self.path, backup)
                self.recovered_from = backup
            except OSError:
                pass
            return
        entries = raw.get("entries")
        self._extra = {k: v for k, v in raw.items() if k not in TOP_FIELDS}
        self.focus = raw["focus"] if isinstance(raw.get("focus"), dict) else None
        seen = set()
        for r in entries if isinstance(entries, list) else []:
            e = _clean_entry(r)
            if e and e.secs:
                if e.id in seen:
                    e = e._replace(id=new_id())
                seen.add(e.id)
                self.entries.append(e)
                self._remember(e.id, r)
        self.entries.sort(key=lambda e: e.start)
        estimates = raw.get("estimates")
        self.estimates = {k: v for k, v in (estimates if isinstance(estimates, dict) else {}).items()
                          if whole(v, 1, MAX_ESTIMATE)}
        if isinstance(raw.get("gone"), list):
            self.gone = [i for i in raw["gone"] if isinstance(i, str)
                         and 0 < len(i) <= 65][-MAX_GONE:]
        run = raw.get("running")
        entry, beat = _clean_entry(run), read_moment(run.get("beat")) if isinstance(run, dict) else None
        if entry and beat:
            if entry.id in seen:                # an id belongs to one entry
                entry = entry._replace(id=new_id())
            self.running = {**entry._asdict(), "beat": beat}
            self._remember(entry.id, run)
            self._resume()

    def _remember(self, eid, raw):
        more = {k: v for k, v in raw.items() if k not in Entry._fields and k != "beat"}
        if more:
            self._more[eid] = more

    def _resume(self):
        """Parasang started with a timer running: a quick restart goes on, anything else ends it."""
        gap = (self.now() - self.running["beat"]).total_seconds()
        if abs(gap) <= MAX_GAP:                 # below 0: the clock was put right by a little
            self.running["secs"] += max(0, int(gap))
            self.running["beat"] = self.now()
        else:
            self._finish()
            try:
                self.save()
            except OSError:
                pass                            # disk full: the next start does the same again

    @contextmanager
    def together(self):
        """Several changes, one save at the end: a crash in between must not leave half of them."""
        if self._held is not None:
            yield
            return
        self._held = []
        try:
            yield
        finally:
            waiting, self._held = self._held, None
        if waiting:
            self.save(any(waiting))

    def waiting(self):
        """Whether together() has something to save at its end."""
        return bool(self._held)

    def save(self, tell=True):
        if self._held is not None:
            self._held.append(tell)
            return
        run, more = self.running, self._more
        data = {**self._extra,
                "entries": [{**more.get(e.id, {}), **e._asdict(), "start": e.start.isoformat()}
                            for e in self.entries],
                "estimates": self.estimates}
        if self.focus is not None:
            data["focus"] = self.focus
        if self.gone is not None:
            data["gone"] = self.gone
        if run:
            data["running"] = {**more.get(run["id"], {}), **run, "start": run["start"].isoformat(), "secs": int(run["secs"]),
                               "beat": run["beat"].isoformat()}
        folder = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(folder, mode=0o700, exist_ok=True)
        tmp = self.path + ".tmp"
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w",
                       encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        if tell and self.on_save:
            self.on_save()

    def _forget(self, name):
        if self.gone is not None:
            self.gone.append(name)

    # ── the timer ──
    def _advance(self):
        """Add the time since the last beat. False if the timer ended (sleep, or a full day)."""
        run, mono, now = self.running, self._mono(), self.now()
        worked, self._last = mono - self._last, mono
        gap = (now - run["beat"]).total_seconds()
        # mono stands still during sleep on some systems and the wall clock can
        # be set by hand, so either one being late ends the entry.
        if gap > MAX_GAP or worked > MAX_GAP or run["secs"] + worked > MAX_ENTRY:
            self._finish()
            return False
        run["secs"] += max(0.0, worked)
        run["beat"] = now
        return True

    def _insert(self, entry):
        self.entries.append(entry)
        self.entries.sort(key=lambda e: e.start)

    def _finish(self):
        run, self.running = self.running, None
        if run["secs"] >= MIN_ENTRY:
            self._insert(Entry(run["id"], run["title"], run["task"], run["start"],
                               int(run["secs"])))

    def beat(self):
        """Call every BEAT_EVERY seconds. True while a timer runs."""
        if not self.running:
            return False
        going = self._advance()
        self.save(tell=not going)
        return going

    def due(self):
        """Whether it is time for a beat, for a caller that looks more often than once a minute."""
        return bool(self.running) and (
            self._mono() - self._last >= BEAT_EVERY
            or abs((self.now() - self.running["beat"]).total_seconds()) >= BEAT_EVERY)

    def start(self, title, task=None):
        """Work on this from now on. Whatever ran before is paused. False without a name."""
        title = clean_title(title)
        if not title:
            return False
        if task and self.is_running(task) and self._advance():
            return True
        self.pause()
        now = self.now()
        self._last = self._mono()
        self.running = {"id": new_id(), "title": title, "task": task, "start": now,
                        "secs": 0.0, "beat": now}
        self.save()
        return True

    def pause(self, less=0):
        """Stop the running entry, if any, and keep its time; `less` seconds too many are taken off."""
        if self.running:
            if self._advance():
                self.running["secs"] = max(0, self.running["secs"] - less)
                self._finish()
            self.save()

    def again(self, eid):
        """Go on with an old entry: a new one with the same name and task."""
        e = self.find(eid)
        return self.start(e.title, e.task) if e else False

    def rename_running(self, title):
        """Give what runs another name; the time goes on. False without a name."""
        title = clean_title(title)
        if not self.running or not title:
            return False
        self.running["title"] = title
        self.save()
        return True

    def rename(self, ids, title):
        """Give these entries, the running one too, another name. False without a name."""
        title = clean_title(title)
        if not title:
            return False
        for i, e in enumerate(self.entries):
            if e.id in ids and e.title != title:
                self.entries[i] = e._replace(title=title, task=None)
        if self.running and self.running["id"] in ids and self.running["title"] != title:
            self.running.update(title=title, task=None)
        self.save()
        return True

    def is_running(self, task):
        """Whether the running entry belongs to this task."""
        return bool(self.running) and self.running["task"] == task

    def running_secs(self):
        """How long the running entry has gone on. Changes nothing."""
        if not self.running:
            return 0
        return int(self.running["secs"] + min(MAX_GAP, max(0.0, self._mono() - self._last)))

    def to_next_second(self):
        """Seconds until running_secs() is one more, while something runs."""
        return 1 - (self.running["secs"] + self._mono() - self._last) % 1

    # ── reading ──
    def everything(self):
        """Every entry, the running one included."""
        if not self.running:
            return list(self.entries)
        run = {k: v for k, v in self.running.items() if k != "beat"}
        return self.entries + [Entry(**{**run, "secs": self.running_secs()})]

    def find(self, eid):
        return next((e for e in self.entries if e.id == eid), None)

    # ── by hand ──
    def add(self, title, start, secs, task=None):
        """An entry after the fact. None if it has no name, no length, or ends in the future."""
        title = clean_title(title)
        if not title or not self._possible(start, secs):
            return None
        entry = Entry(new_id(), title, task, start, secs)
        self._insert(entry)
        self.save()
        return entry

    def edit(self, eid, title=None, start=None, secs=None):
        """Change an entry; what is None stays. False (and no change) if it makes no sense."""
        old = self.find(eid)
        if old is None:
            return False
        new = old._replace(title=clean_title(title) if title is not None else old.title,
                           start=start if start is not None else old.start,
                           secs=secs if secs is not None else old.secs)
        if not new.title or not self._possible(new.start, new.secs):
            return False
        if new.title != old.title:
            new = new._replace(task=None)       # it says something else than the task now
        self.entries.remove(old)
        self._insert(new)
        self.save()
        return True

    def _possible(self, start, secs):
        return (isinstance(start, dt.datetime) and start.tzinfo is not None
                and whole(secs, 1, MAX_ENTRY)
                and start + dt.timedelta(seconds=secs) <= self.now() + dt.timedelta(minutes=1))

    def delete(self, eid):
        old = self.find(eid)
        if old:
            self.entries.remove(old)
            self._forget(eid)
            self.save()
        return old

    def cut(self, ids, a, b):
        """Take the time from a to b out of these entries; what runs goes on.

        Returns the ids of the entries that are new, because one became two.
        """
        new = []
        if self.running and self.running["id"] in ids and self._advance():
            run = self.running
            before, after = _around(run["start"], run["secs"], a, b)
            if before + after < run["secs"]:
                if before >= MIN_ENTRY:
                    new.append(new_id())
                    self._insert(Entry(new[-1], run["title"], run["task"], run["start"], int(before)))
                run["start"] += dt.timedelta(seconds=run["secs"] - after)
                run["secs"] = after
        for e in [e for e in self.entries if e.id in ids and e.id not in new]:
            before, after = _around(e.start, e.secs, a, b)
            if before + after >= e.secs:
                continue
            self.entries.remove(e)
            left = [e._replace(secs=int(before))] if before >= MIN_ENTRY else []
            if after >= MIN_ENTRY:
                late = e._replace(start=e.start + dt.timedelta(seconds=e.secs - int(after)),
                                  secs=int(after))
                if left:
                    late = late._replace(id=new_id())
                    new.append(late.id)
                left.append(late)
            for part in left:
                self._insert(part)
            if not left:
                self._forget(e.id)
        self.save()
        return new

    def set_estimate(self, task, minutes):
        """Minutes, or None to forget it."""
        if minutes is None:
            if self.estimates.pop(task, None):
                self._forget("~" + task)
        elif whole(minutes, 1, MAX_ESTIMATE):
            self.estimates[task] = minutes
        else:
            return False
        self.save()
        return True

    # ── tasks ──
    def follow(self, titles, open_now):
        """Keep up with the tasks. titles: {root id: name} of every task there is;
        open_now: the root ids that can be worked on today. True if anything changed.

        - done, dropped or deleted: its running entry is paused, the time stays;
        - renamed: its entries take the new name;
        - deleted: its entries keep their last name and stand alone from then on.
        """
        changed = False
        if self.running and self.running["task"] and self.running["task"] not in open_now:
            self.pause()
            changed = True
        for i, e in enumerate(self.entries):
            if e.task is None:
                continue
            new = e._replace(title=titles[e.task]) if e.task in titles else e._replace(task=None)
            if new != e:
                self.entries[i], changed = new, True
        run = self.running
        if run and run["task"] and run["title"] != titles.get(run["task"], run["title"]):
            run["title"], changed = titles[run["task"]], True
        for gone in set(self.estimates) - set(titles):
            del self.estimates[gone]
            self._forget("~" + gone)
            changed = True
        if changed:
            self.save()
        return changed


def path_beside(data_path):
    """time.json for a data.json: the same folder, and never the same file."""
    folder, name = os.path.split(data_path)
    return os.path.join(folder, "time.json" if name == "data.json"
                        else os.path.splitext(name)[0] + ".time.json")
