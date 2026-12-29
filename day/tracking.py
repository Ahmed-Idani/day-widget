"""What the TRACK page and the statistics window show, as plain data. No GTK, no Qt.

Like day/viewmodels.py, for the time tracker: every rule about what to show is
here and is tested without a screen.
"""
import datetime as dt
from dataclasses import dataclass

from day import analytics as an
from day.timelog import duration, parse_span, split_estimate
from day_core import nice_day, parse_task, zone

TRACK_PLACEHOLDER = "What are you working on?"
SWITCH_PLACEHOLDER = "Switch to something else"
RENAME = "Click to change the name"
TRACK_HINT = ("Enter starts the timer · #tag makes a category\n"
              "Add past work with its times: write report 9:00-10:30")
TAG_HINT = "Add #study to a name to give it a category."
LONG_HINT = "Running for a long time. Forgot to pause? Pause it, then double-click the entry to correct it."
EMPTY = "Nothing tracked yet. Type what you are doing and press START."
PICK = "or start one of today's tasks"
PICKS = 4
DAYS_SHOWN = 14                    # older entries are in the statistics
SPANS = (7, 30, 90)


def tz_of(store):
    return zone(store.settings.get("tz"))


def tasks_of(store):
    return an.tasks_by_root(dict(store.history()), store.roots())


def follow(store, log):
    """Let the entries keep up with the tasks: call it after anything changed there."""
    roots = store.roots()
    open_now = {roots[t["id"]] for t in store.tasks if not t["done"]}
    titles = {root: t.title for root, t in tasks_of(store).items()}
    return log.follow(titles, open_now)


# ── what the user does ──

def add_task(store, log, text, prio):
    """The new-task line: '!!! call the bank ~30m'. Returns the task or None."""
    text, minutes = split_estimate(text)
    title, prio = parse_task(text, prio)
    task = store.add(title, prio) if title else None
    if task and minutes:
        log.set_estimate(task["id"], minutes)
    return task


def toggle_task(store, log, tid):
    """The ▶ / ▮▮ of a task row."""
    task = store.find(tid)
    if not task or task["done"]:
        return False
    root = store.roots()[tid]
    if log.is_running(root):
        log.pause()
        return False
    return log.start(task["title"], root)


def start_entry(store, log, text):
    """The line on the TRACK page. Starts the timer, or adds past work if it has times.

    Text that names an open task belongs to that task. Returns "" or what is wrong.
    """
    title, span = parse_span(text)
    if not title:
        return "" if not (text or "").strip() else "Give it a name, too."
    roots = store.roots()
    task = next((roots[t["id"]] for t in store.ordered()
                 if not t["done"] and t["title"].casefold() == title.casefold()), None)
    if span is None:
        log.start(title, task)
        return ""
    start, secs = between(store.clock(), *span, tz_of(store))
    return "" if log.add(title, start, secs, task) else "That is in the future."


def between(day, begin, end, tz):
    """(start, secs) from one time to another on a day; past midnight if `end` is earlier."""
    start = _local(day, begin, tz)
    stop = _local(day if end > begin else day + dt.timedelta(days=1), end, tz)
    return start, int((stop - start).total_seconds())


def _local(day, at, tz):
    moment = dt.datetime.combine(day, at)
    moment = moment.replace(tzinfo=tz) if tz else moment.astimezone()
    return moment.astimezone(dt.timezone(moment.utcoffset()))


def edit_entry(store, log, eid, title, times):
    """Save an edited entry; `times` as shown, '9:14-9:39'. Returns "" or what is wrong."""
    entry = log.find(eid)
    if entry is None:
        return "It is gone."
    tz = tz_of(store)
    start = secs = None
    if times.replace(" ", "") != span_text(entry, tz).replace(" ", ""):
        _rest, span = parse_span(times)
        if span is None:
            return "Write the times like 9:00-10:30."
        start, secs = between(entry.start.astimezone(tz).date(), *span, tz)
    if not title.strip():
        return "Give it a name."
    return "" if log.edit(eid, title, start, secs) else "That is in the future."


# ── the TRACK page ──

def span_text(entry, tz):
    a, b = entry.start.astimezone(tz), entry.end.astimezone(tz)
    return f"{a.hour}:{a:%M}-{b.hour}:{b:%M}"


@dataclass(frozen=True)
class EntryRow:
    id: str
    title: str
    times: str                     # "9:14-9:39"
    length: str                    # "25m"
    note: str                      # "", "1h 20m of 30m", "1h 20m in all"; with a ✓ once done


@dataclass(frozen=True)
class EntryDay:
    name: str                      # "Today", "Yesterday", "Mon 14 Dec"
    total: str
    rows: tuple


@dataclass(frozen=True)
class TrackView:
    today: str                     # "2h 10m"
    week: str                      # "9h 20m this week · +25%"
    running: str                   # the name of what runs, or ""
    elapsed: str                   # "42m"
    long: bool                     # so long that it may have been forgotten
    days: tuple                    # EntryDay, newest first
    picks: tuple                   # (id, title) of open tasks to start; none while something runs
    bars: tuple                    # (secs) of the last seven days
    finding: str                   # one line worth reading, or ""
    empty: str


def _note(entry, tasks, spent, estimates):
    """All the time of the entry's task, when that says more than the entry itself."""
    task = tasks.get(entry.task)
    if task is None:
        return ""
    took, plan = duration(spent[entry.task]), estimates.get(entry.task)
    if plan:
        text = f"{took} of {duration(plan * 60)}"
    else:
        text = f"{took} in all" if spent[entry.task] != entry.secs else ""
    return f"✓ {text}".strip() if task.done else text


def track_view(store, log):
    tz, today = tz_of(store), store.clock()
    tasks, entries = tasks_of(store), log.everything()
    parts = an.pieces(entries, tz)
    spent = {}
    for e in entries:
        spent[e.task] = spent.get(e.task, 0) + e.secs
    by_day = {}
    for e in reversed(log.entries):
        by_day.setdefault(e.start.astimezone(tz).date(), []).append(e)
    days = tuple(
        EntryDay(nice_day(day.isoformat(), today),
                 duration(sum(e.secs for e in entries if e.start.astimezone(tz).date() == day)),
                 tuple(EntryRow(e.id, e.title, span_text(e, tz), duration(e.secs),
                                _note(e, tasks, spent, log.estimates)) for e in es))
        for day, es in sorted(by_day.items(), reverse=True)[:DAYS_SHOWN])
    week = an.between(parts, today - dt.timedelta(days=6), today)
    before = an.total(an.between(parts, today - dt.timedelta(days=13),
                                 today - dt.timedelta(days=7)))
    now = an.total(week)
    text = f"{duration(now)} in 7 days" if now else ""
    if before >= 3600 and now >= 3600:
        text += f" · {100 * (now - before) / before:+.0f}%"
    found = an.findings(dict(store.history()), store.roots(), entries, log.estimates,
                        today - dt.timedelta(days=6), today, tz)
    return TrackView(
        today=duration(an.total(an.between(parts, today, today))) if parts else
        duration(0) if log.running else "0m",
        week=text if days or before else "",          # else it is what the line above says
        running=log.running["title"] if log.running else "",
        elapsed=duration(log.running_secs()) if log.running else "", long=log.long_running,
        days=days, picks=() if log.running else tuple(
            (t["id"], t["title"]) for t in store.ordered() if not t["done"])[:2 if days else PICKS],
        bars=tuple(s for _d, s in an.per_day(week, today - dt.timedelta(days=6), today)),
        finding=found[0].text if found else TAG_HINT if parts and not any(
            an.tags_of(p.title) for p in parts) else "", empty="" if days or log.running or any(
            not t["done"] for t in store.tasks) else EMPTY)


# ── the statistics window ──

@dataclass(frozen=True)
class Tile:
    name: str
    value: str
    note: str = ""


@dataclass(frozen=True)
class Bar:
    label: str                     # under the bar, or ""
    secs: float
    tip: str


@dataclass(frozen=True)
class Line:
    """A name, a length and its share: categories, priorities."""
    name: str
    value: str
    frac: float                    # of the longest one, 0..1
    tip: str
    prio: int = 0


@dataclass(frozen=True)
class StatsView:
    span: int
    period: str
    tiles: tuple = ()
    bars_title: str = ""
    bars: tuple = ()
    heat: tuple = ()               # [weekday][hour] -> secs
    tags: tuple = ()
    tag_hint: str = ""             # how to make a category, while there is none
    prios: tuple = ()
    estimates: tuple = ()          # (title, planned, took, over?)
    findings: tuple = ()
    empty: str = ""


def _day(d):
    return f"{d:%a} {d.day} {d:%b}"


def _bars(parts, first, last, span):
    if span == 90:
        return tuple(Bar(f"{d.day}/{d.month}" if i % 2 == 0 else "", s,
                         f"Week from {_day(d)}: {duration(s) if s else 'nothing'}")
                     for i, (d, s) in enumerate(an.per_week(parts, first, last)))
    every = 1 if span == 7 else 5
    return tuple(Bar("" if (last - d).days % every else f"{d:%a}" if span == 7 else str(d.day),
                     s, f"{_day(d)}: {duration(s) if s else 'nothing'}")
                 for d, s in an.per_day(parts, first, last))


def stats_view(store, log, span=7):
    tz, last = tz_of(store), store.clock()
    first = last - dt.timedelta(days=span - 1)
    period = f"{first.day} {first:%b} - {last.day} {last:%b} {last.year}"
    tasks, entries = tasks_of(store), log.everything()
    parts = an.between(an.pieces(entries, tz), first, last)
    now = an.total(parts)
    if not now:
        return StatsView(span, period, empty="No time tracked in these days.")

    worked = len({p.day for p in parts})
    inside = [e.secs for e in entries if first <= e.start.astimezone(tz).date() <= last]
    switches = an.switches_per_day(entries, first, last, tz)
    pairs = an.estimate_pairs(tasks, entries, log.estimates, first, last)
    factor = an.estimate_factor(pairs)
    tiles = (
        Tile("tracked", duration(now), f"on {worked} of {span} days"),
        Tile("a working day", duration(now / worked)),
        Tile("in one go", duration(an.median(inside)) if inside else "-",
             f"{duration(max(inside))} at most" if inside else ""),
        Tile("switches", f"{switches:.1f}" if switches is not None else "-", "a day"),
        Tile("vs estimate", f"{factor:.1f}×" if factor else "-",
             f"{len(pairs)} tasks" if factor else f"{len(pairs)} of 5 tasks needed"),
    )
    tags = an.per_tag(parts, keep=6)
    untagged = [t for t, _s in tags] == [an.UNTAGGED]       # one full bar would say nothing
    prios = an.per_prio(parts, tasks)
    top, top_prio = max(s for _t, s in tags), max(max(prios.values()), 1)
    found = an.findings(dict(store.history()), store.roots(), entries, log.estimates,
                        first, last, tz)
    return StatsView(
        span=span, period=period, tiles=tiles,
        bars_title="hours a week" if span == 90 else "hours a day",
        bars=_bars(parts, first, last, span), heat=tuple(tuple(r) for r in an.heatmap(parts)),
        tags=() if untagged else tuple(Line(t, duration(s), s / top, f"{t}: {an.share(s, now)}% of your time")
                   for t, s in tags),
        tag_hint=TAG_HINT if untagged else "",
        prios=tuple(Line({1: "High", 2: "Medium", 3: "Low"}[p], duration(s) if s else "0m",
                         s / top_prio, f"{an.share(s, now)}% of your time", p)
                    for p, s in prios.items()) if any(prios.values()) else (),
        estimates=tuple((t.title, duration(plan * 60), duration(real * 60), real > plan * 1.15)
                        for t, plan, real in sorted(pairs, key=lambda x: x[0].last)[::-1][:6]),
        findings=tuple(f.text for f in found[:4]))
