"""The data file: settings, days and old tasks. Standard library only.

Everything here is plain Python so it can be tested without a display.
The file format is a single JSON document:

    {
      "days": {"2026-12-16": [{"id": "a1b2c3d4", "title": "…", "prio": 1,
                               "done": false, "from": "2026-12-15", "moved": false}]},
      "pos": [x, y],
      "settings": {"theme": "desert", "tz": "", "anim": true, "size": "m", "pixel": 3,
                   "updates": true, "tray": true, "away": true, "sounds": false,
                   "mini": false, "minutes": 25},
      "last_update_check": "2026-12-19T09:00:00+00:00",
      "goals": [["2026-12-29", 120, 90]],
      "rare": 1,
      "seen": {"goal": "2026-12-29", "place": 3, "tasks": true},
      "gone": ["a1b2c3d4"]
    }

prio: 1 = high, 2 = medium, 3 = low.
from:  the day an unfinished task was first planned (set on carried copies).
moved: set on a past task once it has been carried over to a later day.
was:   the id of the task a carried copy was made from.
updates / last_update_check: whether to look for a new release once a day,
and when that last happened (optional; see src/parasang/system/updates.py).
goals: how many minutes a day the user wants to focus: [the day it was changed, the
goal from then on, the lowest one of that day]. The days before keep the goal they
had, so a new goal never takes a reached one away. Read it with goal_on().
rare:  how often the rare event of the story was shown (see src/parasang/timer/progress.py).
tray: the icon in the top bar or the taskbar (optional; only the Qt UI has one).
away, sounds, mini, minutes: Qt only. Ask about time nobody was there, make sounds, the
small window, and how long the next session is (0 counts up).
seen:  what the Qt UI has shown and does not show again: the last day whose goal was
celebrated, the last place whose line was shown, and that tasks are gone from it.
gone:  ids of deleted tasks that the other computers don't know about yet. Only
there once sync was turned on. A task that is missing without being in this
list was lost, not deleted, and src/parasang/online/sync.py brings it back.

Fields this version doesn't know, on top, in the settings or in a task, are kept as
they are: a newer Parasang wrote them, and may read them again.
"""
import bisect
import datetime as dt
import json
import os
import time

from parasang.timer.values import (
    DEFAULT_GOAL, DEFAULT_PRIO, DEFAULT_SETTINGS, MAX_GOALS, MAX_GONE, MAX_TITLE, PRIORITIES,
    STALE_AFTER, TOP_FIELDS, clean_goals, clean_moment, clean_seen, clean_settings, clean_task, new_id,
    read_minutes, unknown, valid_day, valid_pos, zone)

class Store:
    """Tasks per day, saved atomically to one JSON file.

    `clock` returns today's date; tests pass their own.
    """

    def __init__(self, path, clock=None):
        self.path = path
        self._clock = clock
        self.on_save = None              # called after each save
        self.data = {"days": {}, "pos": None, "settings": dict(DEFAULT_SETTINGS)}
        self.recovered_from = None       # path of a backup made from an unreadable file
        self._load()

    # ── file ──
    def _make_private(self):
        """Only the user may read their tasks. Day 0.3 and older left the file readable
        by others; the folder is only touched when it is Parasang's own."""
        folder = os.path.dirname(os.path.abspath(self.path))
        for path, mode in ((self.path, 0o600), (folder, 0o700)):
            if path == folder and os.path.basename(folder) != "parasang":
                continue
            try:
                if os.stat(path).st_mode & 0o077:
                    os.chmod(path, mode)
            except OSError:
                pass                    # no file yet, or not ours to change

    def _load(self):
        self._make_private()
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
        except FileNotFoundError:
            return
        except (OSError, ValueError, UnicodeDecodeError):
            self._backup_broken()
            return
        if not isinstance(raw, dict) or not isinstance(raw.get("days", {}), dict):
            self._backup_broken()
            return
        days = {}
        seen = set()
        for key, tasks in raw.get("days", {}).items():
            if not valid_day(key) or not isinstance(tasks, list):
                continue
            clean = []
            for t in tasks:
                c = clean_task(t)
                if c:
                    while c["id"] in seen:          # ids must be unique within the file
                        c["id"] = new_id()
                    seen.add(c["id"])
                    clean.append(c)
            days[key] = clean
        pos = raw.get("pos")
        if not valid_pos(pos):
            pos = None
        settings = raw.get("settings")
        if not isinstance(settings, dict) and isinstance(raw.get("theme"), str):
            settings = {"theme": raw["theme"]}       # files from v0.2 kept the theme on top
        known = clean_settings(settings)
        more = unknown(settings, known) if isinstance(settings, dict) else {}
        self.data = {"days": days, "pos": pos, "settings": {**known, **more},
                     **unknown(raw, TOP_FIELDS)}
        checked = clean_moment(raw.get("last_update_check"))
        if checked:
            self.data["last_update_check"] = checked
        goals, rare = clean_goals(raw.get("goals")), raw.get("rare")
        if goals:
            self.data["goals"] = goals
        if isinstance(rare, int) and not isinstance(rare, bool) and rare > 0:
            self.data["rare"] = rare
        seen_before = clean_seen(raw.get("seen"))
        if seen_before:
            self.data["seen"] = seen_before
        if isinstance(raw.get("gone"), list):
            self.data["gone"] = [i for i in raw["gone"] if isinstance(i, str)
                                 and 0 < len(i) <= 64][-MAX_GONE:]

    def _backup_broken(self):
        """Never silently overwrite a file we could not read: keep a copy."""
        backup = f"{self.path}.broken-{time.strftime('%Y%m%d-%H%M%S')}"
        try:
            os.replace(self.path, backup)
            self.recovered_from = backup
        except OSError:
            pass

    def save(self):
        folder = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(folder, mode=0o700, exist_ok=True)
        tmp = self.path + ".tmp"
        try:
            os.remove(tmp)              # left by a crash, maybe readable by others
        except OSError:
            pass
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with open(fd, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        if self.on_save:
            self.on_save()

    # ── settings ──
    @property
    def settings(self):
        return self.data["settings"]

    def set(self, key, value):
        """Change one setting; returns False (and changes nothing) if the value is invalid."""
        if key not in DEFAULT_SETTINGS:
            return False
        new = clean_settings({**self.settings, key: value})
        if new[key] != value or type(new[key]) is not type(value):
            return False
        self.data["settings"] = {**self.settings, **new}
        self.save()
        return True

    # ── the daily goal ──
    @property
    def goal(self):
        """Minutes of focus wanted today."""
        goals = self.data.get("goals")
        return goals[-1][1] if goals else DEFAULT_GOAL

    def goal_on(self, day):
        """The minutes that were enough on that day (a date): the lowest goal it had."""
        key, goals = day.isoformat(), self.data.get("goals", ())
        i = bisect.bisect_right(goals, key, key=lambda g: g[0])
        if not i:
            return DEFAULT_GOAL
        return goals[i - 1][2 if goals[i - 1][0] == key else 1]

    def set_goal(self, minutes):
        """Change the goal from today on. False (and no change) if it makes no sense."""
        if not read_minutes(minutes):
            return False
        lowest = min(minutes, self.goal_on(self.clock()))
        goals = [g for g in self.data.get("goals", ()) if g[0] < self.key]
        self.data["goals"] = [*goals, [self.key, minutes, lowest]][-MAX_GOALS:]
        self.save()
        return True

    def note_rare(self, times):
        """The rare event of the story was shown `times` times by now."""
        if times > self.data.get("rare", 0):
            self.data["rare"] = times
            self.save()

    # ── what was shown once ──
    def seen(self, what):
        """What note_seen() wrote down about it, or None."""
        return self.data.get("seen", {}).get(what)

    def note_seen(self, what, value=True):
        if self.seen(what) != value:
            self.data["seen"] = {**self.data.get("seen", {}), what: value}
            self.save()

    # ── window position ──
    @property
    def position(self):
        """The saved window position [x, y], or None if there is none."""
        pos = self.data.get("pos")
        return list(pos) if pos else None

    def set_position(self, x, y):
        """Remember where the window is. Returns True if it changed (and was saved).

        Anything but two ints changes nothing and returns False.
        """
        pos = [x, y]
        if not valid_pos(pos) or pos == self.data.get("pos"):
            return False
        self.data["pos"] = pos
        self.save()
        return True

    # ── update checks ──
    @property
    def last_update_check(self):
        """When Parasang last asked GitHub for a new release (ISO string), or None."""
        return self.data.get("last_update_check")

    def note_update_check(self, when):
        """Remember a check made at `when` (a datetime with a time zone). Returns False if invalid."""
        if not isinstance(when, dt.datetime) or when.tzinfo is None:
            return False
        self.data["last_update_check"] = when.isoformat()
        self.save()
        return True

    def clock(self):
        """Today's date, in the chosen time zone."""
        if self._clock:
            return self._clock()
        tz = zone(self.settings.get("tz"))
        return dt.datetime.now(tz).date() if tz else dt.date.today()

    # ── days ──
    @property
    def key(self):
        return self.clock().isoformat()

    def ensure_today(self):
        """Create today's list, carrying over the unfinished tasks of the days before.

        Returns True if today's list was created or tasks came into it.
        """
        days, key = self.data["days"], self.key
        changed = self._take_back() or key not in days
        carried = []
        # Two days, not one: the last may have been started too early (see _take_back)
        # and never reached again, with open tasks still on the day before it.
        for day in sorted(d for d in days if d < key)[-2:]:
            for t in days[day]:
                if not t["done"] and not t.get("moved"):
                    t["moved"] = True
                    carried.append({"id": new_id(), "title": t["title"],
                                    "prio": t["prio"], "done": False,
                                    "from": t.get("from", day), "was": t["id"]})
        if not changed and not carried:
            return False
        days[key] = carried + days.get(key, [])
        self.save()
        return True

    def _take_back(self):
        """Undo a carry-over that came too early. Returns True if anything changed.

        Switching to a time zone where it is already tomorrow starts the next day.
        After switching back, its copies of today's tasks return to the originals,
        so that each task is in one place again and moves on when the day really ends.
        """
        days, key = self.data["days"], self.key
        later = [d for d in days if d > key]
        last = max((d for d in days if d <= key), default=None)
        if len(later) != 1 or last is None:      # more than one: the clock is wrong, not the list
            return False
        originals = {t["id"]: t for t in days[last] if t.get("moved")}
        kept = []
        for copy in days[later[0]]:
            t = originals.get(copy.get("was"))
            if t is None or (copy["done"] and last != key):     # not done on that earlier day
                kept.append(copy)
                continue
            t.update(title=copy["title"], prio=copy["prio"], done=copy["done"])
            del t["moved"]
        if kept and len(kept) == len(days[later[0]]):
            return False
        if kept:
            days[later[0]] = kept
        else:
            del days[later[0]]
        return True

    @property
    def tasks(self):
        # Not setdefault(): an empty list made here would look like a day that has
        # already started, and ensure_today() would never carry anything into it.
        self.ensure_today()
        return self.data["days"][self.key]

    def roots(self):
        """{task id: id of its first copy}. A task gets a new id each day it rolls over;
        this keeps what belongs to it (its time) together."""
        roots, days = {}, self.data["days"]
        for day in sorted(days):
            for t in days[day]:
                roots[t["id"]] = roots.get(t.get("was"), t["id"])
        return roots

    def ordered(self):
        """Today's tasks as shown: open first, then by priority, keeping manual order."""
        return sorted(self.tasks, key=lambda t: (t["done"], t["prio"]))

    def find(self, tid):
        return next((t for t in self.tasks if t["id"] == tid), None)

    # ── edits (each saves) ──
    def add(self, title, prio=DEFAULT_PRIO):
        title = (title or "").strip()[:MAX_TITLE]
        if not title:
            return None
        t = {"id": new_id(), "title": title,
             "prio": prio if prio in PRIORITIES else DEFAULT_PRIO, "done": False}
        self.tasks.append(t)
        self.save()
        return t

    def toggle(self, tid):
        t = self.find(tid)
        if t:
            t["done"] = not t["done"]
            self.save()
        return t

    def rename(self, tid, title):
        t = self.find(tid)
        title = (title or "").strip()[:MAX_TITLE]
        if t and title:
            t["title"] = title
            self.save()
        return t

    def set_prio(self, tid, prio):
        t = self.find(tid)
        if not t or prio not in PRIORITIES or isinstance(prio, bool):
            return None
        if prio != t["prio"]:
            t["prio"] = prio
            self.save()
        return t

    def cycle_prio(self, tid):
        t = self.find(tid)
        if t:
            t["prio"] = t["prio"] % 3 + 1
            self.save()
        return t

    def delete(self, tid):
        t = self.find(tid)
        if t:
            if "gone" in self.data and self.roots()[tid] == tid:    # no older copy is left
                self.data["gone"].append(tid)
            self.tasks.remove(t)
            self.save()
        return t

    def move(self, src_id, dst_id, before=True):
        """Drop task src onto dst: it lands next to dst and takes dst's priority.

        Done tasks stay where they are. Returns True if anything changed.
        """
        if src_id == dst_id:
            return False
        src, dst = self.find(src_id), self.find(dst_id)
        if not src or not dst or src["done"] or dst["done"]:
            return False
        tasks = self.tasks
        tasks.remove(src)
        src["prio"] = dst["prio"]
        i = tasks.index(dst)
        tasks.insert(i if before else i + 1, src)
        self.save()
        return True

    # ── stats ──
    def day_complete(self, day):
        ts = self.data["days"].get(day.isoformat())
        return bool(ts) and all(t["done"] for t in ts)

    def streak(self):
        """Days in a row with every task done.

        Today counts once it is complete; an unfinished today does not break
        a streak that ran until yesterday. A day with no tasks ends it.
        """
        today = self.clock()
        n = 1 if self.day_complete(today) else 0
        d = today - dt.timedelta(days=1)
        while self.day_complete(d):
            n += 1
            d -= dt.timedelta(days=1)
        return n

    def carried_days(self, task):
        """How many days a task has been rolling over (0 if it was planned today)."""
        try:
            return max(0, (self.clock() - dt.date.fromisoformat(task.get("from", ""))).days)
        except (TypeError, ValueError):
            return 0

    def is_stale(self, task):
        """Open and carried over for STALE_AFTER days or more: time to do it or drop it."""
        return not task["done"] and self.carried_days(task) >= STALE_AFTER

    def progress(self):
        """(done, total) for today."""
        ts = self.tasks
        return sum(t["done"] for t in ts), len(ts)

    @staticmethod
    def day_stats(tasks):
        """(done, kept, moved) for one day.

        A task that rolled over to the next day is "moved", not counted as a task
        of that day: it is counted once, on the day it was finally done or dropped.
        """
        moved = sum(1 for t in tasks if t.get("moved") and not t["done"])
        done = sum(1 for t in tasks if t["done"])
        return done, len(tasks) - moved, moved

    def totals(self):
        """(done, tasks, days) over the whole history, each task counted once."""
        hist = self.history()
        stats = [self.day_stats(ts) for _k, ts in hist]
        return sum(d for d, _k, _m in stats), sum(k for _d, k, _m in stats), len(hist)

    def history(self):
        """[(day, tasks)] for days that had tasks, newest first."""
        days = self.data["days"]
        return [(k, days[k]) for k in sorted(days, reverse=True) if days[k]]
