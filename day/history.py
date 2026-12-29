"""What the HISTORY page shows, as plain data. No GTK, no Qt.

Like day/viewmodels.py, for the days behind you: what was on each day, how much
of it got done, and the time that went into it, if any was tracked.

A task that rolled over is on every day it was open, but it is counted once, on
the day it was finished or is still open (Store.day_stats). Its time is shown on
the day it was worked on, so a day adds up and nothing is counted twice.
"""
import datetime as dt
from collections import Counter
from dataclasses import dataclass

from day import analytics as an
from day.timelog import duration
from day.tracking import tz_of
from day_core import nice_day

DAYS_SHOWN = 14                    # and as many more with every click on "show more"
EMPTY = "Nothing yet.\nYour days will show up here."
MOVED = "moved on ↪"
OTHER_WORK = "other work"


@dataclass(frozen=True)
class HistoryRow:
    title: str
    prio: int                      # 1 high, 2 medium, 3 low; 0: no task (OTHER_WORK)
    done: bool
    note: str                      # "", "25m", "moved on ↪" or "25m ↪"
    tip: str = ""                  # "1h 20m in all", when it took more than this day


@dataclass(frozen=True)
class HistoryDay:
    key: str                       # "2026-12-28"
    name: str                      # "Yesterday", "Mon 14 Dec", "31 Dec 2025"
    count: str                     # "2/3 · 1 ↪", "1 moved on ↪" or ""
    time: str                      # "1h 20m", or "" when nothing was tracked
    frac: float                    # how much of the day got done, 0..1
    rows: tuple


@dataclass(frozen=True)
class HistoryView:
    summary: str                   # "12 of 15 tasks done · 8 days"
    tracked: str                   # "9h 20m tracked", or ""
    days: tuple                    # HistoryDay, newest first, at most as many as asked for
    more: str                      # "show more · 351 older days", or ""
    empty: str


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _name(key, today):
    """nice_day(), but another year's date goes without its weekday: a narrow card
    has no room for "Thu 31 Dec 2025" next to the counts and the time."""
    day = dt.date.fromisoformat(key)
    name = nice_day(key, today)
    return name if day.year == today.year or name == "Yesterday" else \
        f"{day.day} {day:%b} {day.year}"


def _count(done, kept, moved):
    if not kept:
        return f"{moved} {MOVED}" if moved else ""
    return f"{done}/{kept}" + (f" · {moved} ↪" if moved else "")


def _rows(tasks, roots, spent, whole):
    """The tasks of one day, done ones first. spent: {root id: secs} on this day;
    whole: the same over all days."""
    rows, left = [], dict(spent)
    for t in sorted(tasks, key=lambda t: (not t["done"], t["prio"])):
        root = roots[t["id"]]
        secs = left.pop(root, 0)
        moved = bool(t.get("moved")) and not t["done"]
        if secs:
            note = duration(secs) + (" ↪" if moved else "")
        else:
            note = MOVED if moved else ""
        tip = f"{duration(whole[root])} in all" if secs and whole[root] - secs >= 60 else ""
        rows.append(HistoryRow(t["title"], t["prio"], t["done"], note, tip))
    if left:                       # no task, or one that is no longer on this day
        rows.append(HistoryRow(OTHER_WORK, 0, False, duration(sum(left.values()))))
    return tuple(rows)


def history_view(store, log, shown=DAYS_SHOWN):
    """The newest `shown` days that had tasks or tracked time."""
    store.ensure_today()           # what rolled over since yesterday has moved on
    today, roots = store.clock(), store.roots()
    by_day, whole = {}, Counter()
    for p in an.pieces(log.everything(), tz_of(store)):
        by_day.setdefault(p.day.isoformat(), Counter())[p.task] += p.secs
        whole[p.task] += p.secs
    listed = dict(store.history())
    keys = sorted({*listed, *by_day}, reverse=True)
    if not keys:
        return HistoryView("", "", (), "", EMPTY)
    days = []
    for key in keys[:shown]:
        tasks, spent = listed.get(key, []), by_day.get(key, {})
        done, kept, moved = store.day_stats(tasks)
        days.append(HistoryDay(
            key=key, name=_name(key, today), count=_count(done, kept, moved),
            time=duration(sum(spent.values())) if spent else "",
            frac=done / kept if kept else 0.0, rows=_rows(tasks, roots, spent, whole)))
    done, total, _days = store.totals()
    left = len(keys) - len(days)
    return HistoryView(
        summary=f"{done} of {_plural(total, 'task')} done · {_plural(len(keys), 'day')}",
        tracked=f"{duration(sum(whole.values()))} tracked" if whole else "",
        days=tuple(days), more=f"show more · {_plural(left, 'older day')}" if left else "",
        empty="")
