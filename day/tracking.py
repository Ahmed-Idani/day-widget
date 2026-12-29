"""What the TIME page shows and what can be done there, as plain data. No GTK, no Qt.

Like day/viewmodels.py, for the time tracker: every rule about what to show is
here and is tested without a screen.

One thing runs at a time. While it does nothing else can be started: it is
paused first, so no timer ever ends without the user seeing it.
"""
import datetime as dt
from dataclasses import dataclass

from day import analytics as an
from day.timelog import clean_title, duration, parse_times
from day_core import nice_day, parse_task, zone

START_PLACEHOLDER = "What are you working on?"
RENAME = "Click to change the name"
EDIT = "Click to change the name or the times"
NO_NAME = "Give it a name."
NO_TIMES = "Write the times like 9:00-10:30."
BACKWARDS = "The end is before the start."
FUTURE = "That is in the future."
LONGEST_NIGHT = 12 * 3600          # 23:00-1:00 ends the next day; 10:00-9:00 is a mistake
IMPORTANT, NORMAL = 1, 2           # the priorities this UI sets; the file may hold a 3, too


def tz_of(store):
    return zone(store.settings.get("tz"))


def follow(store, log):
    """Let the entries keep up with the tasks: call it after anything changed there."""
    roots, titles = store.roots(), {}
    for _day, tasks in reversed(store.history()):       # the newest copy has the name
        titles.update((roots[t["id"]], t["title"]) for t in tasks)
    return log.follow(titles, {roots[t["id"]] for t in store.tasks if not t["done"]})


# ── what the user does ──

def add_task(store, text, important=False):
    """The new-task line. "!" at the start or the end makes it important, too."""
    words = (text or "").split()
    marked = bool({"!", "!!", "!!!"} & {*words[:1], *words[-1:]})
    title, _prio = parse_task(text)
    return store.add(title, IMPORTANT if important or marked else NORMAL) if title else None


def toggle_task(store, log, tid):
    """The ▶ / ▮▮ of a task row. True if it runs now."""
    task = store.find(tid)
    if not task or task["done"]:
        return False
    root = store.roots()[tid]
    if log.is_running(root):
        log.pause()
        return False
    return not log.running and log.start(task["title"], root)


def start_entry(store, log, text):
    """The line on the TIME page. True if it runs now.

    Text that names an open task belongs to that task.
    """
    title = clean_title(text)
    if not title or log.running:
        return False
    roots = store.roots()
    task = next((t for t in store.ordered()
                 if not t["done"] and t["title"].casefold() == title.casefold()), None)
    return log.start(task["title"], roots[task["id"]]) if task else log.start(title)


def again(log, eid):
    """The ▶ of an entry: go on with it."""
    return not log.running and log.again(eid)


def rename_running(store, log, title):
    """Another name for what runs. A task has one name, so it changes in the list as well."""
    title = clean_title(title)
    if not log.running or not title:
        return False
    if log.running["task"]:
        roots = store.roots()
        for t in store.tasks:
            if roots[t["id"]] == log.running["task"]:
                store.rename(t["id"], title)
    return log.rename_running(title)


def edit_entry(store, log, eid, title, times):
    """Save an edited entry; `times` as shown, '9:14-9:39'. Returns "" or what is wrong."""
    entry = log.find(eid)
    if entry is None:
        return "It is gone."
    if not title.strip():
        return NO_NAME
    tz = tz_of(store)
    start = secs = None
    if times.replace(" ", "") != span_text(entry, tz):
        span = parse_times(times)
        if span is None:
            return NO_TIMES
        start, secs = _between(entry.start.astimezone(tz).date(), *span, tz)
        if not 0 < secs <= LONGEST_NIGHT and span[1] <= span[0]:
            return BACKWARDS
    return "" if log.edit(eid, title, start, secs) else FUTURE


def _between(day, begin, end, tz):
    """(start, secs) from one time to another on a day; past midnight if `end` is earlier."""
    start = an.moment(day, begin, tz)
    stop = an.moment(day if end >= begin else day + dt.timedelta(days=1), end, tz)
    return start, int((stop - start).total_seconds())


# ── the TIME page ──

def span_text(entry, tz):
    a, b = entry.start.astimezone(tz), entry.end.astimezone(tz)
    return f"{a.hour}:{a:%M}-{b.hour}:{b:%M}"


@dataclass(frozen=True)
class DayBar:
    day: dt.date
    label: str                     # "TUE"
    secs: float
    tip: str                       # "Tue 29 Dec: 1h 45m"


@dataclass(frozen=True)
class WorkRow:
    """Something done on the chosen day: an entry, or a task finished without a timer."""
    id: str                        # of the entry; "" for a task
    title: str
    times: str                     # "9:14-9:39", "9:14-9:39 · done"
    length: str                    # "25m"


@dataclass(frozen=True)
class NameRow:
    title: str
    length: str
    frac: float                    # of the longest one, 0..1


@dataclass(frozen=True)
class TimeView:
    total: str                     # of the chosen day, or of all seven
    running: str                   # the name of what runs, or ""
    elapsed: str                   # "42m"
    bars: tuple                    # seven DayBar; () while there is nothing to show at all
    picked: int                    # index of the chosen day, -1: all seven
    day_name: str                  # "Today", "Sun 27 Dec"
    week_name: str                 # "7 days", "16 - 22 Dec"
    rows: tuple                    # WorkRow of the chosen day, newest first
    names: tuple                   # NameRow of the seven days, longest first
    older: bool                    # whether there is something before these seven days
    newer: bool


def _day(d):
    return f"{d:%a} {d.day} {d:%b}"


def _week_name(first, last, today):
    if last == today:
        return "7 days"
    return f"{first.day} - {last.day} {last:%b}" if first.month == last.month else \
        f"{first.day} {first:%b} - {last.day} {last:%b}"


def time_view(store, log, day=None, week=False):
    """day: the chosen one, None is today. week: all seven days instead of that one.

    The seven days end today, or a whole number of weeks ago.
    """
    tz, today = tz_of(store), store.clock()
    day = min(day or today, today)
    last = today - dt.timedelta(days=(today - day).days // 7 * 7)
    first = last - dt.timedelta(days=6)
    entries, history = log.everything(), dict(store.history())
    shown = an.between(an.pieces(entries, tz), first, last)
    worked = an.between(an.pieces(an.merged(entries), tz), first, last)
    done = {key: [t for t in tasks if t["done"]] for key, tasks in history.items()}
    total = an.total(worked if week else an.between(worked, day, day))
    names = an.per_name(shown)
    starts = [log.entries[0].start.astimezone(tz).date()] if log.entries else []
    starts += [dt.date.fromisoformat(key) for key, tasks in done.items() if tasks]
    return TimeView(
        total=duration(total) if total or log.running and day == today else "0m",
        running=log.running["title"] if log.running else "",
        elapsed=duration(log.running_secs()) if log.running else "",
        bars=tuple(DayBar(d, f"{d:%a}".upper(), secs, f"{_day(d)}: {duration(secs) if secs else 'nothing'}")
                   for d, secs in an.per_day(worked, first, last)) if starts or log.running else (),
        picked=-1 if week else (day - first).days,
        day_name="Today" if day == today else nice_day(day.isoformat(), today),
        week_name=_week_name(first, last, today),
        rows=_rows(store, log, day, done.get(day.isoformat(), []), tz),
        names=tuple(NameRow(name, duration(secs), secs / names[0][1]) for name, secs in names),
        older=bool(starts) and min(starts) < first, newer=last < today)


def _rows(store, log, day, done, tz):
    roots = store.roots()
    ready = {roots[t["id"]] for t in done}
    entries = [e for e in reversed(log.entries) if e.start.astimezone(tz).date() == day]
    rows = [WorkRow(e.id, e.title, span_text(e, tz) + (" · done" if e.task in ready else ""),
                    duration(e.secs)) for e in entries]
    timed = {e.task for e in entries} | {e.title.casefold() for e in entries}
    return tuple(rows + [WorkRow("", t["title"], "", "") for t in done
                         if not {roots[t["id"]], t["title"].casefold()} & timed])
