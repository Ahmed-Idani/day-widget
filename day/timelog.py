"""The time tracker: what you worked on, and for how long. No GTK, no Qt.

An entry stands on its own: it has a name and a time, and may belong to a task.
Tasks are what you plan, entries are what you did, so an entry outlives its task.

One entry runs at a time. It is started and paused by hand; it ends by itself
only when it has to (its task is done or gone, the computer slept, Day died).

Everything is in time.json, next to data.json:

    {
      "running": {"id": "0f…", "title": "write #work", "task": "a1b2c3d4",
                  "start": "2026-12-29T09:14:03+01:00",
                  "secs": 1260, "beat": "2026-12-29T09:35:03+01:00"},
      "entries": [{"id": "3c…", "title": "call mum", "task": null,
                   "start": "2026-12-29T08:00:00+01:00", "secs": 1500}],
      "estimates": {"a1b2c3d4": 30},
      "gone": ["3c…", "~a1b2c3d4"]
    }

Why its own file: Day 0.3 and older drop fields they don't know when they save
data.json, so going back to an older version would erase the times.

task:  the id of the *first* copy of a task (Store.roots()), so its time stays
       together while it rolls over from day to day. null: no task.
title: the entry's own name. It follows the task's name while there is one.
secs:  time worked. start + secs is when the entry ended.
beat:  the last sign of life of a running entry. The UI calls beat() every
       BEAT_EVERY seconds. If a beat is more than MAX_GAP late, the computer
       slept or Day was not running, and the entry ends at the last beat.
       That needs no suspend or lock hooks, so it works the same on every OS.
gone:  deleted entries, and estimates (~), that the other computers don't know
       about yet. Only there once sync was turned on (see day/sync.py).
"""
import datetime as dt
import json
import os
import re
import time
import uuid
from typing import NamedTuple

BEAT_EVERY = 60                    # seconds between beats
MAX_GAP = 180                      # a later beat than this means: nobody was working
LONG_AFTER = 2 * 3600              # a timer running this long may have been forgotten
MIN_ENTRY = 5                      # shorter ones are a misclick
MAX_ENTRY = 24 * 3600
MAX_TITLE = 500
MAX_ESTIMATE = 24 * 60             # minutes
MAX_FILE = 32 * 1024 * 1024
MAX_GONE = 10_000

_ESTIMATE_RE = re.compile(r"~(?:(\d{1,2})h(\d{1,2})?m?|(\d{1,4})m(?:in)?)", re.I)
_SPAN_RE = re.compile(r"(?<!\S)(\d{1,2}:\d\d)\s?[-–]\s?(\d{1,2}:\d\d)(?!\S)")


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


def same_work(a, b):
    """Whether two names differ in their #tags only."""
    return _without_tags(a) == _without_tags(b)


def _without_tags(title):
    return " ".join(w for w in title.split() if not w.startswith("#")) or title


def parse_span(text):
    """'write report 9:00-10:30' -> ('write report', (9:00, 10:30)); no times: (text, None)."""
    m = _SPAN_RE.search(text or "")
    if not m:
        return clean_title(text), None
    try:
        span = parse_clock(m[1]), parse_clock(m[2])
    except ValueError:
        return clean_title(text), None
    return clean_title(text[:m.start()] + " " + text[m.end():]), span


def parse_clock(text):
    """'9:05' -> dt.time(9, 5), or ValueError."""
    hour, minute = text.strip().split(":")
    return dt.time(int(hour), int(minute))


def split_estimate(text):
    """'call the bank ~30m' -> ('call the bank', 30). Also ~2h, ~1h30. None without one."""
    words, minutes = [], None
    for word in (text or "").split():
        m = _ESTIMATE_RE.fullmatch(word)
        if m and minutes is None:
            hours, extra, mins = m.groups()
            value = int(hours) * 60 + int(extra or 0) if hours else int(mins)
            if 0 < value <= MAX_ESTIMATE:
                minutes = value
                continue
        words.append(word)
    return " ".join(words), minutes


def duration(secs):
    """'<1m', '42m', '1h 05m'. Minutes are enough, and need one repaint a minute."""
    minutes = int(max(0, secs)) // 60
    if minutes < 1:
        return "<1m"
    return f"{minutes}m" if minutes < 60 else f"{minutes // 60}h {minutes % 60:02d}m"


def _moment(value):
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        m = dt.datetime.fromisoformat(value)
    except ValueError:
        return None
    return m if m.tzinfo else None


def _whole(value, low, high):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def _clean_entry(raw):
    if not isinstance(raw, dict) or not isinstance(raw.get("title"), str):
        return None
    title, start, task = clean_title(raw["title"]), _moment(raw.get("start")), raw.get("task")
    if not title or start is None or not _whole(raw.get("secs"), 0, MAX_ENTRY):
        return None
    eid = raw.get("id")
    return Entry(eid if isinstance(eid, str) and eid else new_id(), title,
                 task if isinstance(task, str) and task else None, start, raw["secs"])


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
        self.on_save = None             # called after each save, except of a beat
        self.recovered_from = None      # path of a backup made from an unreadable file
        self._last = self._mono()
        self._load()

    def _now(self):
        """The wall clock with a fixed offset: Python subtracts two times of the same
        *named* zone by their hands, which is an hour off when summer time starts."""
        now = self._wall()
        return now.astimezone(dt.timezone(now.utcoffset()))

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
        seen = set()
        for e in map(_clean_entry, entries if isinstance(entries, list) else []):
            if e and e.secs:
                self._insert(e._replace(id=new_id()) if e.id in seen else e)
                seen.add(self.entries[-1].id if e.id in seen else e.id)
        estimates = raw.get("estimates")
        self.estimates = {k: v for k, v in (estimates if isinstance(estimates, dict) else {}).items()
                          if _whole(v, 1, MAX_ESTIMATE)}
        if isinstance(raw.get("gone"), list):
            self.gone = [i for i in raw["gone"] if isinstance(i, str)
                         and 0 < len(i) <= 65][-MAX_GONE:]
        run = raw.get("running")
        entry, beat = _clean_entry(run), _moment(run.get("beat")) if isinstance(run, dict) else None
        if entry and beat:
            self.running = {**entry._asdict(), "beat": beat}
            self._resume()

    def _resume(self):
        """Day started with a timer running: a quick restart goes on, anything else ends it."""
        gap = (self._now() - self.running["beat"]).total_seconds()
        if 0 <= gap <= MAX_GAP:
            self.running["secs"] += int(gap)
            self.running["beat"] = self._now()
        else:
            self._finish()
            self.save()

    def save(self, tell=True):
        run = self.running
        data = {"entries": [{**e._asdict(), "start": e.start.isoformat()} for e in self.entries],
                "estimates": self.estimates}
        if self.gone is not None:
            data["gone"] = self.gone
        if run:
            data["running"] = {**run, "start": run["start"].isoformat(), "secs": int(run["secs"]),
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
        run, mono, now = self.running, self._mono(), self._now()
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

    def start(self, title, task=None):
        """Work on this from now on. Whatever ran before is paused. False without a name."""
        title = clean_title(title)
        if not title:
            return False
        if task and self.is_running(task) and self._advance():
            return True
        self.pause()
        now = self._now()
        self._last = self._mono()
        self.running = {"id": new_id(), "title": title, "task": task, "start": now,
                        "secs": 0.0, "beat": now}
        self.save()
        return True

    def pause(self):
        """Stop the running entry, if any, and keep its time."""
        if self.running:
            if self._advance():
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
        if not same_work(title, self.running["title"]):
            self.running["task"] = None         # as in edit()
        self.running["title"] = title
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

    @property
    def long_running(self):
        """Started by hand, so it can be forgotten: worth a second look."""
        return self.running_secs() >= LONG_AFTER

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
        if not same_work(new.title, old.title):
            new = new._replace(task=None)       # it says something else than the task now
        self.entries.remove(old)
        self._insert(new)
        self.save()
        return True

    def _possible(self, start, secs):
        return (isinstance(start, dt.datetime) and start.tzinfo is not None
                and _whole(secs, 1, MAX_ENTRY)
                and start + dt.timedelta(seconds=secs) <= self._now() + dt.timedelta(minutes=1))

    def delete(self, eid):
        old = self.find(eid)
        if old:
            self.entries.remove(old)
            self._forget(eid)
            self.save()
        return old

    def set_estimate(self, task, minutes):
        """Minutes, or None to forget it."""
        if minutes is None:
            if self.estimates.pop(task, None):
                self._forget("~" + task)
        elif _whole(minutes, 1, MAX_ESTIMATE):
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
