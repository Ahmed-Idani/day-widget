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
MOVED = "Not finished that day: it moved to the next one"
LEGEND = (("done", "done"), ("moved", "moved to the next day"), ("open", "open"))
CALENDAR_WEEKS = 26                # at most; the page shows as many as fit
OTHER_WORK = "other work"


@dataclass(frozen=True)
class HistoryRow:
    title: str
    prio: int                      # 1 high, 2 medium, 3 low; 0: no task (OTHER_WORK)
    state: str                     # "done", "moved", "open" or "work" (OTHER_WORK)
    note: str                      # its time on this day, or ""
    tip: str = ""                  # MOVED; "1h 20m in all", when it took more than this day


@dataclass(frozen=True)
class HistoryDay:
    key: str                       # "2026-12-28"
    name: str                      # "Yesterday", "Mon 14 Dec", "31 Dec 2025"
    count: str                     # "2/3" or ""
    time: str                      # "1h 20m", or "" when nothing was tracked
    rows: tuple


@dataclass(frozen=True)
class CalendarDay:
    key: str
    value: float                   # tasks done, compared with the best day shown: 0..1
    happened: bool                 # there were tasks or tracked time
    month: str                     # "Dec" on the Monday of a month's first full week, or ""
    tip: str                       # "Mon 14 Dec · 2 of 3 done · 1 moved on · 1h 20m"


@dataclass(frozen=True)
class HistoryView:
    summary: str                   # "12 of 15 tasks done · 8 days"
    tracked: str                   # "9h 20m tracked", or ""
    days: tuple                    # HistoryDay, newest first, at most as many as asked for
    calendar: tuple                # CalendarDay, from a Monday to today; () without history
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


def _rows(tasks, roots, spent, whole):
    """The tasks of one day, done ones first. spent: {root id: secs} on this day;
    whole: the same over all days."""
    rows, left = [], dict(spent)
    for t in sorted(tasks, key=lambda t: (not t["done"], t["prio"])):
        root = roots[t["id"]]
        secs = left.pop(root, 0)
        state = "done" if t["done"] else "moved" if t.get("moved") else "open"
        tip = [MOVED] if state == "moved" else []
        if secs and whole[root] - secs >= 60:
            tip.append(f"{duration(whole[root])} in all")
        rows.append(HistoryRow(t["title"], t["prio"], state, duration(secs) if secs else "",
                               "\n".join(tip)))
    if left:                       # no task, or one that is no longer on this day
        rows.append(HistoryRow(OTHER_WORK, 0, "work", duration(sum(left.values()))))
    return tuple(rows)


def _month(key):
    day = dt.date.fromisoformat(key)
    return f"{day:%b}" if day.weekday() == 0 and day.day <= 7 else ""


def _calendar(store, listed, by_day, today):
    first = today - dt.timedelta(days=today.weekday() + 7 * (CALENDAR_WEEKS - 1))
    days, best = [], 1
    for i in range((today - first).days + 1):
        key = (first + dt.timedelta(days=i)).isoformat()
        tasks, secs = listed.get(key, []), sum(by_day.get(key, {}).values())
        done, _kept, moved = store.day_stats(tasks)
        best = max(best, done)
        tip = " · ".join(filter(None, (
            _name(key, today), f"{done} of {len(tasks)} done" if tasks else "",
            f"{moved} moved on" if moved else "", duration(secs) if secs else "")))
        days.append((key, done, bool(tasks or secs), tip))
    return tuple(CalendarDay(key, done / best, some, _month(key), tip) for key, done, some, tip in days)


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
        return HistoryView("", "", (), (), "", EMPTY)
    days = []
    for key in keys[:shown]:
        tasks, spent = listed.get(key, []), by_day.get(key, {})
        done = store.day_stats(tasks)[0]
        days.append(HistoryDay(
            key=key, name=_name(key, today), count=f"{done}/{len(tasks)}" if tasks else "",
            time=duration(sum(spent.values())) if spent else "",
            rows=_rows(tasks, roots, spent, whole)))
    done, total, _days = store.totals()
    left = len(keys) - len(days)
    return HistoryView(
        summary=f"{done} of {_plural(total, 'task')} done · {_plural(len(keys), 'day')}",
        tracked=f"{duration(sum(whole.values()))} tracked" if whole else "",
        days=tuple(days), calendar=_calendar(store, listed, by_day, today), more=f"show more · {_plural(left, 'older day')}" if left else "",
        empty="")
