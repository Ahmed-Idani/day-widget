"""The time tracker: how long you worked on each task. No GTK, no Qt.

One task runs at a time. It is started and paused by hand; it ends by itself
only when it has to (the task is done or gone, the computer slept, Day died).

Everything is in time.json, next to data.json:

    {
      "running": {"task": "a1b2c3d4", "start": "2026-12-29T09:14:03+01:00",
                  "secs": 1260, "beat": "2026-12-29T09:35:03+01:00"},
      "sessions": [{"task": "a1b2c3d4", "start": "2026-12-29T08:00:00+01:00", "secs": 1500}],
      "estimates": {"a1b2c3d4": 30}
    }

Why its own file: Day 0.3 and older drop fields they don't know when they save
data.json, so going back to an older version would erase the times.

task:  the id of the *first* copy of a task (Store.roots()), so its time stays
       together while it rolls over from day to day.
secs:  time worked. start + secs is when the session ended.
beat:  the last sign of life of a running timer. The UI calls beat() every
       BEAT_EVERY seconds. If a beat is more than MAX_GAP late, the computer
       slept or Day was not running, and the session ends at the last beat.
       That needs no suspend or lock hooks, so it works the same on every OS.
"""
import datetime as dt
import json
import os
import re
import time
from typing import NamedTuple

BEAT_EVERY = 60                    # seconds between beats
MAX_GAP = 180                      # a later beat than this means: nobody was working
LONG_AFTER = 2 * 3600              # a timer running this long may have been forgotten
MIN_SESSION = 5                    # shorter ones are a misclick
MAX_SESSION = 24 * 3600
MAX_ESTIMATE = 24 * 60             # minutes
MAX_FILE = 32 * 1024 * 1024

_ESTIMATE_RE = re.compile(r"~(?:(\d{1,2})h(\d{1,2})?m?|(\d{1,4})m(?:in)?)", re.I)


class Session(NamedTuple):
    task: str                      # root id
    start: dt.datetime             # aware
    secs: int

    @property
    def end(self):
        return self.start + dt.timedelta(seconds=self.secs)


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


def _clean_session(raw):
    if not isinstance(raw, dict) or not isinstance(raw.get("task"), str) or not raw["task"]:
        return None
    start = _moment(raw.get("start"))
    if start is None or not _whole(raw.get("secs"), 1, MAX_SESSION):
        return None
    return Session(raw["task"], start, raw["secs"])


class TimeLog:
    """Sessions of work, saved atomically (and privately) to one JSON file.

    now():  the wall clock, aware. mono(): seconds that never jump.
    Both are for tests. The wall clock says when, mono says how long.
    """

    def __init__(self, path, now=None, mono=None):
        self.path = path
        self._wall = now or (lambda: dt.datetime.now().astimezone())
        self._mono = mono or time.monotonic
        self.sessions = []              # [Session], oldest first
        self.estimates = {}             # root id -> minutes
        self.running = None             # {"task", "start", "secs", "beat"} with datetimes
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
        sessions = raw.get("sessions")
        cleaned = map(_clean_session, sessions if isinstance(sessions, list) else [])
        self.sessions = sorted((s for s in cleaned if s), key=lambda s: s.start)
        estimates = raw.get("estimates")
        self.estimates = {k: v for k, v in (estimates if isinstance(estimates, dict) else {}).items()
                          if _whole(v, 1, MAX_ESTIMATE)}
        run = raw.get("running")
        if isinstance(run, dict) and isinstance(run.get("task"), str) and run["task"]:
            start, beat = _moment(run.get("start")), _moment(run.get("beat"))
            if start and beat and _whole(run.get("secs"), 0, MAX_SESSION):
                self.running = {"task": run["task"], "start": start, "secs": run["secs"],
                                "beat": beat}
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

    def save(self):
        run = self.running
        data = {"sessions": [{"task": s.task, "start": s.start.isoformat(), "secs": s.secs}
                             for s in self.sessions],
                "estimates": self.estimates}
        if run:
            data["running"] = {"task": run["task"], "start": run["start"].isoformat(),
                               "secs": int(run["secs"]), "beat": run["beat"].isoformat()}
        folder = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(folder, mode=0o700, exist_ok=True)
        tmp = self.path + ".tmp"
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w",
                       encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    # ── the timer ──
    def _advance(self):
        """Add the time since the last beat. False if the timer ended (sleep, or a full day)."""
        run, mono, now = self.running, self._mono(), self._now()
        worked, self._last = mono - self._last, mono
        gap = (now - run["beat"]).total_seconds()
        # mono stands still during sleep on some systems and the wall clock can
        # be set by hand, so either one being late ends the session.
        if gap > MAX_GAP or worked > MAX_GAP or run["secs"] + worked > MAX_SESSION:
            self._finish()
            return False
        run["secs"] += max(0.0, worked)
        run["beat"] = now
        return True

    def _finish(self):
        run, self.running = self.running, None
        if run["secs"] >= MIN_SESSION:
            self.sessions.append(Session(run["task"], run["start"], int(run["secs"])))
            self.sessions.sort(key=lambda s: s.start)

    def beat(self):
        """Call every BEAT_EVERY seconds. True while a timer runs."""
        if not self.running:
            return False
        going = self._advance()
        self.save()
        return going

    def start(self, task):
        """Work on `task` (a root id) from now on. Another running task is paused."""
        if self.running and self.running["task"] == task and self._advance():
            return
        self.pause()
        now = self._now()
        self._last = self._mono()
        self.running = {"task": task, "start": now, "secs": 0.0, "beat": now}
        self.save()

    def pause(self):
        """Stop the running timer, if any, and keep its time."""
        if self.running:
            if self._advance():
                self._finish()
            self.save()

    def toggle(self, task):
        """The ▶ / ▮▮ button. Returns True if `task` runs now."""
        if self.is_running(task):
            self.pause()
            return False
        self.start(task)
        return True

    def is_running(self, task):
        return bool(self.running) and self.running["task"] == task

    def running_secs(self):
        """How long the running session has gone on. Changes nothing."""
        if not self.running:
            return 0
        return int(self.running["secs"] + min(MAX_GAP, max(0.0, self._mono() - self._last)))

    @property
    def long_running(self):
        """Started by hand, so it can be forgotten: worth a second look."""
        return self.running_secs() >= LONG_AFTER

    # ── reading ──
    def all_sessions(self):
        """Every session, the running one included."""
        if not self.running:
            return list(self.sessions)
        now = Session(self.running["task"], self.running["start"], self.running_secs())
        return self.sessions + ([now] if now.secs else [])

    def total(self, task):
        return sum(s.secs for s in self.all_sessions() if s.task == task)

    # ── corrections ──
    def shorten_last(self, task, secs):
        """Make the last session of `task` `secs` long; 0 removes it. It can only get shorter.

        For the timer that was forgotten. A running session is paused first.
        """
        if not _whole(secs, 0, MAX_SESSION):
            return False
        if self.is_running(task):
            self.pause()
        i = next((i for i in range(len(self.sessions) - 1, -1, -1)
                  if self.sessions[i].task == task), None)
        if i is None or secs >= self.sessions[i].secs:
            return False
        if secs:
            self.sessions[i] = self.sessions[i]._replace(secs=secs)
        else:
            del self.sessions[i]
        self.save()
        return True

    def last_session(self, task):
        return next((s for s in reversed(self.all_sessions()) if s.task == task), None)

    def set_estimate(self, task, minutes):
        """Minutes, or None to forget it."""
        if minutes is None:
            self.estimates.pop(task, None)
        elif _whole(minutes, 1, MAX_ESTIMATE):
            self.estimates[task] = minutes
        else:
            return False
        self.save()
        return True


def path_beside(data_path):
    """time.json for a data.json: the same folder, and never the same file."""
    folder, name = os.path.split(data_path)
    return os.path.join(folder, "time.json" if name == "data.json"
                        else os.path.splitext(name)[0] + ".time.json")
