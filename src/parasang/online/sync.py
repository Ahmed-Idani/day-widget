"""Sync: the same tasks and tracked time on all of a user's computers. No UI.

Off until the user turns it on, because it sends the names of tasks (ASK says so).
Settings, the window's position and the running timer stay on their computer.

What is sent
    One item per *task*, not per copy. A task that rolls over gets a new copy, with
    a new id, on each computer by itself. Sending copies would show it twice, so
    the item is the whole chain, under the id of its first copy (Store.roots()):

        {"v": 1, "title": ["call mum", ms], "prio": [2, ms], "pos": [17.5, ms],
         "end": [null, ms],                       open, or ["2026-12-29", true]: done that
                                                  day, or [day, false]: dropped, last seen then
         "days": ["2026-12-27", "7"], "from": …}  the days it was on: first day, then bits

    One per time entry: {"what": [[title, task], ms], "when": [[start, seconds], ms]}, and
    one per estimate: {"minutes": [30, ms]}. A deleted item has no body.

How two versions become one (merge)
 1. Each field has the time of its last change, and the later one wins, field by field:
    a tick here and a new name there both stay.
 2. Rolling over is nobody's change, so it has no time. The days of both are joined.
 3. Done beats rolled over: a task ticked on Monday goes from the other computer's Tuesday.
 4. Deleting or dropping a task wins over what was changed before, and loses to a name,
    priority or tick that is newer: then somebody still wants the task.
 5. With equal times done beats open, open beats dropped, a task beats its deletion.
 The result does not depend on who comes first, and merging twice changes nothing.

What the lists show (view)
    An open task is on today's list, whatever day the other computer has; its days before
    today are "moved" copies. The lists are made from the items after every merge, so a task
    can't be in two places. The last copy has the task's name; those of the days before keep the
    name they had on this computer.

What must never happen is that a task gets lost, so
 - a task that is missing from data.json counts as deleted only if Store.delete() wrote it
   down ("gone"). Otherwise the file was damaged or replaced, and the task comes back;
 - changes are found by comparing the lists with what the last merge left (view on `day`),
   so whatever changed while the network was busy is seen before the answer is merged;
 - an item counts as sent only when the server shows it to us (`has`). If anything stops
   on the way it is sent again, which changes nothing;
 - data.json and time.json are saved before sync.json. After a crash in between, what came
   in comes in once more;
 - times are the server's (`offset`), and a change is always later than what it changes. A
   clock that is hours off does no harm; one that is off by days stops the sync;
 - what the server sends is checked like a file nobody trusts (read).

The UI's thread calls note(), begin() and finish(); exchange() does the network and touches
neither Store nor TimeLog.
"""
import datetime as dt
import json
import os
import time

from parasang.timer import timelog, tracking
from parasang.online.exchange import Job, KINDS, MAX_BODY, OTHER
from parasang.online.items import (
    FIELDS, MAX_POS, NOWHERE, body, cap, chains, day_ms, is_day, is_id, latest, merge, print_of, read,
    read_later, read_ms, read_rising, read_what, read_when, shown, title_of, view, wire)
from parasang.timer.values import TASK_FIELDS, new_id, unknown

ASK = ("Sync sends your tasks and your tracked time, with their names, to our server, "
       "where whoever runs it can read them.")
DAMAGED = "The file of the sync was damaged. Turn sync on again: nothing is lost."
NO_DISK = "Can't save your tasks. Is the disk full?"
MAX_FILE = 128 * 1024 * 1024
STEPS = 6                                       # sends of one round; the rest waits for the next


# ── this computer ──

class Record:
    """An item, and what the server has of it: `at`, its time there, and `has`, a print of the body."""
    __slots__ = ("kind", "item", "at", "has", "_print", "_fits")
    NEWER = "newer"                 # written by a newer Parasang: leave it alone

    def __init__(self, kind, item, at=0, has=""):
        self.kind, self.at, self.has = kind, at, has
        self.put(item)

    def put(self, item):
        self.item, self._print = item, None

    @property
    def print(self):
        if self._print is None:
            text = body(self.kind, self.item)
            self._print, self._fits = print_of(text), len(text or "") <= MAX_BODY
        return self._print

    @property
    def dirty(self):
        return self.has not in (self.print, self.NEWER) and self._fits


class Sync:
    def __init__(self, path, store, log, wall=time.time):
        self.path, self.store, self.log, self.wall = path, store, log, wall
        self.problem = ""               # for the user, or ""
        self._job = self._session = None
        self._checked = None            # the session whose account is known to be the right one
        self._unsaved = False           # data.json or time.json is behind sync.json
        self._saved = None              # a print of what sync.json has
        self._reset()
        self.on = False
        try:
            self._load()
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError,
                RecursionError):
            self._reset()
            self.on, self.problem = False, DAMAGED
            try:
                os.replace(path, f"{path}.broken-{time.strftime('%Y%m%d-%H%M%S')}")
            except OSError:
                pass
        if self.on or any(self.records.values()):
            self._write_down_deletions()

    def _reset(self):
        self.records = {kind: {} for kind in KINDS}
        self.cursor, self.copy, self.who, self.offset = 0, None, None, 0
        self.day = None                 # the "today" the lists were last made for
        self.looked = None              # the day we last looked at everything the server has

    def _write_down_deletions(self):
        self.store.data.setdefault("gone", [])
        if self.log.gone is None:
            self.log.gone = []

    # ── file ──
    def _load(self):
        if os.path.getsize(self.path) > MAX_FILE:
            raise ValueError("too large")
        with open(self.path, encoding="utf-8") as f:
            raw = json.load(f)
        self.cursor, self.copy, self.who = read_ms(raw["cursor"]), raw["copy"], raw["who"]
        self.offset, self.day, self.looked = int(raw["offset"]), raw["day"], raw["looked"]
        if not (self.copy is None or read_ms(self.copy) >= 0) or not isinstance(self.who, (str, type(None))) \
                or not (self.day is None or is_day(self.day)):
            raise ValueError("not a sync file")
        for kind in KINDS:
            for iid, (at, has, item) in raw["items"][kind].items():
                item = read(kind, item)
                if item is None or not is_id(iid) or not isinstance(has, str):
                    raise ValueError("not an item")
                self.records[kind][iid] = Record(kind, item, read_ms(at), has)
        self.on = raw["on"] is True

    def save(self):
        if self._unsaved:               # never let this file know more than the lists
            self.store.save()
            self.log.save()
            self._unsaved = False
        raw = {"v": 1, "on": self.on, "who": self.who, "copy": self.copy, "cursor": self.cursor,
               "offset": self.offset, "day": self.day, "looked": self.looked,
               "items": {kind: {iid: [r.at, r.has, wire(kind, r.item)] for iid, r in records.items()}
                         for kind, records in self.records.items()}}
        text = json.dumps(raw, separators=(",", ":"), ensure_ascii=False)
        if print_of(text) == self._saved:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), mode=0o700, exist_ok=True)
        tmp = self.path + ".tmp"
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w",
                       encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        self._saved = print_of(text)

    # ── the user's choice ──
    def turn_on(self):
        self.on, self.problem, self._checked = True, "", None
        self._write_down_deletions()
        self._unsaved = True
        self.save()

    def turn_off(self):
        """Stop at once, also if an answer is on its way. The server keeps its copy, and this
        computer remembers what it had."""
        self.on, self.problem, self._job = False, "", None
        self.save()

    def erased(self):
        """The server's copy is gone (erase): turned on again, everything is sent again."""
        self._server_has_nothing()
        self.who = None
        self.turn_off()

    def _server_has_nothing(self):
        self.cursor, self.copy, self.looked = 0, None, None
        for records in self.records.values():
            for r in records.values():
                r.at, r.has = 0, ""

    @property
    def copy_left(self):
        """Whether the server may still have something of this computer."""
        return self.who is not None

    # ── one round: begin(), then exchange() and finish() until there is no next job ──
    @property
    def busy(self):
        return self._job is not None

    def begin(self, account):
        """The first job of a round: only look what is new. None if there is nothing to do.

        The first round of a day looks at everything. That costs little, and finds whatever
        the cursor missed: the server may have gone back to a backup.
        """
        if not self.on or self.busy or not account.signed_in:
            return None
        self._session = account.token
        return self._next((), cursor=self.cursor if self.looked == self.store.key else 0)

    def _next(self, send, step=0, cursor=None):
        self._job = Job(self.cursor if cursor is None else cursor, self.copy, self.who,
                        self._checked != self._session, tuple(send), step, self.wall)
        return self._job

    def give_up(self, job, wrong):
        """The exchange broke down."""
        if job is self._job:
            self._job, self.problem = None, wrong

    def finish(self, a):
        """Merge an answer. Returns (whether the lists changed, the next job or None)."""
        if a.job is not self._job:
            return False, None                  # turned off (and maybe on again) meanwhile
        self._job, self.problem = None, a.wrong or a.off
        if a.offset is not None:
            self.offset = a.offset
        if a.off:
            if a.off == OTHER:
                self._reset()
            else:
                self._server_has_nothing()
                self.who = None
            self.on = False
            self.save()
            return False, None
        if a.who is not None:
            self.who, self._checked = a.who, self._session
        self.copy = a.copy
        try:
            self._absorb()
            for row in a.rows:
                self._take(*row)
            changed = self._apply()
            seen = {row[:2] for row in a.rows}
            self.cursor = a.cursor
            if a.job.cursor == 0 and not a.wrong:       # we have seen all there is
                self.looked = self.store.key
                for kind, records in self.records.items():
                    for iid, r in records.items():
                        if (kind, iid) not in seen:
                            r.at, r.has = 0, ""
            sent = {(ch["kind"], ch["id"]) for ch in a.job.send}
            unseen = not a.wrong and bool(sent - seen)
            if unseen:
                self.looked = None      # refused, or the server went back to a backup: look at all of it
            self.save()
        except OSError:
            self.problem = NO_DISK
            return True, None
        if a.wrong or unseen or a.job.step >= STEPS:
            return changed, None
        send = self.changes()
        return changed, self._next(send, a.job.step + 1) if send else None

    def changes(self):
        """What the server doesn't have yet: deletions first (they make room), then open tasks,
        other tasks, estimates and entries, the newest first."""
        out = []
        for n, (kind, records) in enumerate(self.records.items()):
            for iid, r in records.items():
                if r.dirty:
                    at = max(latest(r.item), r.at + 1)
                    gone, closed = "gone" in r.item, bool(r.item.get("end", [None])[0])
                    out.append(((not gone, n, closed, -at),
                                {"kind": kind, "id": iid, "changed": at, "body": body(kind, r.item)}))
        out.sort(key=lambda pair: pair[0])
        return [change for _order, change in out]

    def _take(self, kind, iid, at, text):
        """Something the server has."""
        r, has = self.records[kind].get(iid), print_of(text)
        item = {"gone": at}
        if text is not None:
            try:
                raw = json.loads(text)
                if isinstance(raw["v"], int) and raw["v"] > 1:
                    has, raw = Record.NEWER, None
            except (ValueError, KeyError, TypeError, RecursionError):
                raw = None
            item = read(kind, raw)
        if item is None:                        # nonsense: if we know better, we send it again
            if r:
                r.at, r.has = at, has
            return
        item = cap(item, at)
        if r is None:
            self.records[kind][iid] = Record(kind, item, at, has)
            return
        mine = cap(r.item, at) if r.print == has else r.item
        r.put(merge(mine, item))
        r.at, r.has = at, has

    # ── from the lists to the items ──
    def now(self):
        return max(0, int(self.wall() * 1000) + self.offset)

    def _stamp(self, item):
        """Now, but later than everything the user saw when making the change."""
        return max(self.now(), latest(item) + 1)

    def note(self):
        """Something changed here: write down what and when. True if there is something to send."""
        self._absorb()
        self._apply()
        self.save()
        return any(r.dirty for records in self.records.values() for r in records.values())

    def _absorb(self):
        self.store.ensure_today()
        tracking.follow(self.store, self.log)
        self._absorb_tasks()
        self._absorb_log("entry", self._entries(), "")
        self._absorb_log("estimate", self._estimates(), "~")

    def _absorb_tasks(self):
        today, records, now = self.store.key, self.records["task"], self.now()
        found, fresh = chains(self.store.data["days"]), set()
        places = {}
        for root, copies in found.items():
            day = copies[-1][0]
            places[day] = places.get(day, -1) + 1
            r = records.get(root)
            if r is None:
                records[root] = Record("task", self._first_look(copies, today, now, places[day]))
                fresh.add(root)
                continue
            item, new, chain = r.item, {}, shown(copies)
            at = self._stamp(item)
            if "gone" in item:                  # deleted, and back: from a backup, by hand
                item = self._first_look(copies, today, now, places[day])
                new = {k: [item[k][0], at] for k in FIELDS["task"]}
                was = chain
            else:
                was = view(item, self.day or today)
            # When a task has just been dropped, its last copy is an older one, with an older name.
            if chain.state != "dropped" or (was.state, was.days) == ("dropped", chain.days):
                if chain.title != was.title:
                    new["title"] = [chain.title, at]
                if chain.prio != was.prio:
                    new["prio"] = [chain.prio, at]
            if chain.state != was.state or chain.state != "open" and chain.days[-1] != was.days[-1]:
                new["end"] = [_end_of(chain), at]
            days = set(chain.days) - set(was.days) - item["days"]
            if days:
                new["days"] = item["days"] | days
            if new:
                r.put({**item, **new})
        root_of = {id(t): root for root, copies in found.items() for _day, t in copies}
        self._keep_order([root_of[id(t)] for t in self.store.data["days"][today] if id(t) in root_of],
                         fresh)
        for root in self.store.data.get("gone", ()):
            r = records.get(root)
            if root in found or not is_id(root):
                continue
            if r is None and self.cursor == 0:  # the server may know it, we don't (yet)
                records[root] = Record("task", {"gone": now})
            elif r is not None and "gone" not in r.item:
                r.put({"gone": self._stamp(r.item)})

    @staticmethod
    def _first_look(copies, today, now, place):
        """The item of a task seen for the first time. When its fields changed is not known, only
        the earliest it can have been: a task made on Monday and ticked on Tuesday was ticked on
        Tuesday or later. So whatever another computer knows better wins."""
        chain, last = shown(copies), copies[-1][1]
        if chain.state == "open" and chain.days[-1] < today:
            chain = chain._replace(state="dropped")     # left behind long ago: don't dig it out
        first = min(now, day_ms(chain.days[0]))
        ended = first if chain.state == "open" else \
            min(now, day_ms(read_later(chain.days[-1], chain.state == "dropped")))
        start = copies[0][1].get("from")
        return {"title": [title_of(last["title"]), first], "prio": [last["prio"], first],
                "end": [_end_of(chain), ended], "pos": [day_ms(chain.days[-1]) + place, first],
                "days": frozenset(chain.days), "from": start if is_day(start) else None}

    def _keep_order(self, order, fresh):
        """order: today's tasks. Give a new place to those that are new, or were moved."""
        records = self.records["task"]

        def pos(root):
            return records[root].item["pos"][0]

        def put(root, place):
            item = records[root].item
            at = item["pos"][1] if root in fresh else self._stamp(item)
            records[root].put({**item, "pos": [place, at]})
        known = [root for root in order if root not in fresh]
        kept = {known[i] for i in read_rising([(pos(root), root) for root in known])}
        if len(kept) == len(order):
            return
        above = []                              # for each task, the next place below it
        for root in reversed(order):
            above.append(pos(root) if root in kept else above[-1] if above else None)
        low = None
        for root, high in zip(order, reversed(above)):
            if root not in kept:
                place = (max(self.now(), low + 1) if high is None else (low + high) / 2) \
                    if low is not None else self.now() if high is None else high - 1000
                if low is not None and not (low < place and (high is None or place < high)):
                    for i, other in enumerate(order):   # no room left between two: spread them all
                        put(other, self.now() + 1000 * i)
                    return
                put(root, place)
            low = pos(root)

    def _entries(self):
        """{id: ({field: value}, the earliest time it can be from)}"""
        out = {}
        for e in self.log.entries:
            try:
                out[e.id] = ({"what": read_what([e.title, e.task if is_id(e.task) else None]),
                              "when": read_when([e.start.isoformat(), e.secs])}, int(e.end.timestamp() * 1000))
            except (ValueError, OverflowError):
                pass                            # a time that no other computer would take
        return {iid: v for iid, v in out.items() if is_id(iid)}

    def _estimates(self):
        return {root: ({"minutes": m}, 0) for root, m in self.log.estimates.items() if is_id(root)}

    def _absorb_log(self, kind, found, mark):
        records, now = self.records[kind], self.now()
        for iid, (fields, since) in found.items():
            r = records.get(iid)
            if r is None:
                at = max(0, min(now, since))
                records[iid] = Record(kind, {k: [v, at] for k, v in fields.items()})
                continue
            new = {k: [v, self._stamp(r.item)] for k, v in fields.items()
                   if r.item.get(k, [None])[0] != v}
            if "what" in new and "what" in r.item:
                (title, task), (title0, task0) = new["what"][0], r.item["what"][0]
                if task0 and (task == task0 or (task, title) == (None, title0)):
                    # TimeLog.follow() did that, not the user, and does it on every computer:
                    # it must not win over a change by hand, or bring back a deleted entry.
                    new["what"][1] = latest(r.item) + 1
            if new:
                r.put({**({} if "gone" in r.item else r.item), **new})
        for name in self.log.gone or ():
            iid = name[len(mark):]
            if not name.startswith(mark) or iid in found or not is_id(iid):
                continue
            r = records.get(iid)
            if r is None and self.cursor == 0:
                records[iid] = Record(kind, {"gone": now})
            elif r is not None and "gone" not in r.item:
                r.put({"gone": self._stamp(r.item)})

    # ── from the items to the lists ──
    def _apply(self):
        """Make the lists show the items. Returns True if they changed; saves them then."""
        today = self.store.key
        changed = self._apply_tasks(today)
        changed = self._apply_log() or changed
        self.day = today
        if changed:
            self._unsaved = True
            tracking.follow(self.store, self.log)
        # What the server knows by now needs no note here any more.
        for records, notes, mark in ((self.records["task"], self.store.data["gone"], ""),
                                     (self.records["entry"], self.log.gone, ""),
                                     (self.records["estimate"], self.log.gone, "~")):
            done = {mark + iid for iid, r in records.items() if "gone" not in r.item or not r.dirty}
            notes[:] = [n for n in notes if n not in done]
        return changed

    def _apply_tasks(self, today):
        days, records = self.store.data["days"], self.records["task"]
        found = chains(days)
        old, new = set(), {}                    # ids of the copies to take out; {day: copies to add}
        for root, r in records.items():
            copies, want = found.get(root, []), view(r.item, today)
            if want == (shown(copies) if copies else NOWHERE):
                continue
            old.update(id(t) for _day, t in copies)
            for day, t in self._copies(root, r.item, want, dict(copies)):
                new.setdefault(day, []).append(t)
        touched_days = {day for day, tasks in days.items() if any(id(t) in old for t in tasks)}
        for day in touched_days | set(new):
            days[day] = [t for t in days.get(day, ()) if id(t) not in old] + new.get(day, [])
        place = {id(copies[i][1]): (records[root].item["pos"][0], root)
                 for root, copies in chains(days).items() for i in range(len(copies))}
        moved = False
        for day in touched_days | set(new) | {today}:
            if day in days:
                ordered = sorted(days[day], key=lambda t: place.get(id(t), (-MAX_POS, "")))
                moved = moved or ordered != days[day]
                days[day] = ordered
                if not ordered and day != today:
                    del days[day]
        return bool(old or new or moved)

    @staticmethod
    def _copies(root, item, want, had):
        """The copies of one task, day by day. Those this computer had keep their id and old name."""
        out, before = [], None
        for day in want.days:
            old, last = had.get(day, {}), day == want.days[-1]
            iid = root if before is None else old["id"] if old.get("id", root) != root else new_id()
            t = {**unknown(old, TASK_FIELDS), "id": iid, "title": item["title"][0], "prio": item["prio"][0],
                 "done": last and want.state == "done"}
            if old and not last:
                t.update(title=old["title"], prio=old["prio"])
            start = item["from"] or (want.days[0] if before else None)
            if start:
                t["from"] = start
            if before:
                t["was"] = before
            elif old.get("id") == root and "was" in old:
                t["was"] = old["was"]
            if not last or want.state == "dropped":
                t["moved"] = True
            out.append((day, t))
            before = iid
        return out

    def _apply_log(self):
        """The same for the time entries and the estimates."""
        log, changed = self.log, False
        found, entries = self._entries(), {e.id: e for e in log.entries}
        for iid, r in self.records["entry"].items():
            have = found.get(iid, ({}, 0))[0]
            if "gone" in r.item:
                changed = entries.pop(iid, None) is not None or changed
            elif have != {k: v[0] for k, v in r.item.items()} \
                    and not (log.running and log.running["id"] == iid):
                (title, task), (start, secs) = r.item["what"][0], r.item["when"][0]
                entries[iid] = timelog.Entry(iid, title, task, dt.datetime.fromisoformat(start), secs)
                changed = True
        estimates = dict(log.estimates)
        for root, r in self.records["estimate"].items():
            if "gone" in r.item:
                estimates.pop(root, None)
            else:
                estimates[root] = r.item["minutes"][0]
        changed = changed or estimates != log.estimates
        if changed:
            log.entries = sorted(entries.values(), key=lambda e: e.start)
            log.estimates = estimates
        return changed


def _end_of(chain):
    return None if chain.state == "open" else [chain.days[-1], chain.state == "done"]
