"""What your time says about you: pure functions over tasks and entries. No UI.

Everything here is counted, never guessed: the small AI (day/ai.py) only puts
these results into words. Nothing is claimed from too little data: each
finding has a minimum, and stays silent below it.

`days`      {"2026-12-29": [task, ...]}, as in data.json
`entries`   [timelog.Entry]
`tz`        the zone days are counted in, None for the system's
"""
import datetime as dt
import re
from collections import Counter, defaultdict
from statistics import median
from typing import NamedTuple

from day.timelog import duration

UNTAGGED = "no category"
OTHER = "everything else"
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

_TAG_RE = re.compile(r"(?<!\S)#([^\W\d_][\w-]{0,29})")
_WORD_RE = re.compile(r"[^\W\d_]{3,}")


class Task(NamedTuple):
    """One task over all the days it rolled through."""
    id: str                        # root id
    title: str
    prio: int
    done: bool
    first: dt.date
    last: dt.date                  # the last day it was on
    tags: tuple


class Piece(NamedTuple):
    """Part of an entry within one hour of one day."""
    title: str
    task: str                      # root id, or None
    day: dt.date
    hour: int
    secs: float


class Finding(NamedTuple):
    kind: str
    text: str
    weight: float                  # the higher, the more worth reading


# ── tasks and time ──

def tags_of(title):
    """'fix the #Login bug #work' -> ('login', 'work')"""
    return tuple(dict.fromkeys(t.lower() for t in _TAG_RE.findall(title)))


def tasks_by_root(days, roots):
    out = {}
    for key in sorted(days):
        day = dt.date.fromisoformat(key)
        for t in days[key]:
            root = roots.get(t["id"], t["id"])
            first = out[root].first if root in out else day
            out[root] = Task(root, t["title"], t["prio"], t["done"], first, day,
                             tags_of(t["title"]))
    return out


def pieces(entries, tz=None):
    """Entries cut at every full hour, so also at midnight."""
    out = []
    for s in entries:
        at, left = s.start.astimezone(dt.timezone.utc), s.secs
        while left > 0:
            local = at.astimezone(tz)
            to_hour = 3600 - local.minute * 60 - local.second - local.microsecond / 1e6
            step = min(left, max(1.0, to_hour))
            out.append(Piece(s.title, s.task, local.date(), local.hour, step))
            at += dt.timedelta(seconds=step)
            left -= step
    return out


def between(parts, first, last):
    return [p for p in parts if first <= p.day <= last]


def total(parts):
    return sum(p.secs for p in parts)


def per_day(parts, first, last):
    """[(day, secs)] for every day from first to last, empty ones too."""
    sums = Counter()
    for p in parts:
        sums[p.day] += p.secs
    return [(first + dt.timedelta(days=i), sums[first + dt.timedelta(days=i)])
            for i in range((last - first).days + 1)]


def per_week(parts, first, last):
    """[(first day, secs)] in steps of seven days that end on `last`; the oldest may be short."""
    days, out = per_day(parts, first, last), []
    while days:
        week, days = days[-7:], days[:-7]
        out.append((week[0][0], sum(s for _d, s in week)))
    return out[::-1]


def per_tag(parts, keep=None):
    """[(category, secs)], most first. An entry with two tags counts for its first one,
    so the parts always add up to the whole. More than `keep`: the rest is OTHER."""
    sums = Counter()
    for p in parts:
        tags = tags_of(p.title)
        sums[f"#{tags[0]}" if tags else UNTAGGED] += p.secs
    ranked = sums.most_common()
    if keep and len(ranked) > keep:
        ranked = ranked[:keep - 1] + [(OTHER, sum(s for _t, s in ranked[keep - 1:]))]
    return ranked


def per_prio(parts, tasks):
    """{1: secs, 2: secs, 3: secs}. Time without a task has no priority."""
    sums = {1: 0.0, 2: 0.0, 3: 0.0}
    for p in parts:
        if p.task in tasks:
            sums[tasks[p.task].prio] += p.secs
    return sums


def heatmap(parts):
    """[weekday 0..6][hour 0..23] -> secs"""
    grid = [[0.0] * 24 for _ in range(7)]
    for p in parts:
        grid[p.day.weekday()][p.hour] += p.secs
    return grid


# ── estimates ──

def estimate_pairs(tasks, entries, estimates, first=None, last=None):
    """[(task, minutes estimated, minutes needed)] for finished tasks with both."""
    needed = Counter()
    for s in entries:
        needed[s.task] += s.secs
    return [(t, estimates[root], needed[root] / 60) for root, t in tasks.items()
            if t.done and root in estimates and needed[root] >= 60
            and (first is None or first <= t.last <= last)]


def estimate_factor(pairs, at_least=5):
    """How many times longer than planned tasks take (the median), or None."""
    return median(real / plan for _t, plan, real in pairs) if len(pairs) >= at_least else None


def suggest_estimate(title, tasks, entries, at_least=3):
    """Minutes similar finished tasks took (the median), or None. Statistics, no AI.

    Similar: half of the longer words in common, or, failing that, the same category.
    """
    needed = Counter()
    for s in entries:
        needed[s.task] += s.secs
    done = [(t, needed[root] / 60) for root, t in tasks.items() if t.done and needed[root] >= 60]
    words, tags = _words(title), set(tags_of(title))
    alike = [m for t, m in done if words and len(words & _words(t.title)) * 2 >= len(words)]
    if len(alike) < at_least:
        alike = [m for t, m in done if tags & set(t.tags)]
    if len(alike) < at_least:
        return None
    value = median(alike)
    return max(5, round(value / 5) * 5)


def _words(title):
    return {w.lower() for w in _WORD_RE.findall(_TAG_RE.sub(" ", title))}


# ── findings ──

def share(part, whole):
    return round(100 * part / whole) if whole else 0


def _quote(title, limit=32):
    return f"“{title if len(title) <= limit else title[:limit - 1].rstrip() + '…'}”"


def findings(days, roots, entries, estimates, first, last, tz=None):
    """What stands out between two days, most worth reading first."""
    tasks = tasks_by_root(days, roots)
    everything = pieces(entries, tz)
    parts = between(everything, first, last)
    span = (last - first).days + 1
    now, out = total(parts), []
    if now < 1800:
        return out                                 # half an hour says nothing yet

    before = total(between(everything, first - dt.timedelta(days=span),
                           first - dt.timedelta(days=1)))
    if before >= 3600 and now >= 3600:
        change = round(100 * (now - before) / before)
        text = f"You tracked {duration(now)}, "
        text += (f"about the same as the {span} days before." if abs(change) < 10 else
                 f"{abs(change)}% {'more' if change > 0 else 'less'} than the {span} days before.")
        out.append(Finding("trend", text, 40 + min(40, abs(change) / 2)))

    prios = per_prio(parts, tasks)
    high = [t for t in tasks.values() if t.prio == 1 and t.last >= first and t.first <= last]
    if now >= 2 * 3600 and high:
        pct = share(prios[1], now)
        out.append(Finding("priority", f"High priority (!!!) tasks got {pct}% of your time.",
                           85 if pct < 25 else 45))

    pairs = estimate_pairs(tasks, entries, estimates, first, last)
    factor = estimate_factor(pairs)
    if factor is not None:
        if 0.85 <= factor <= 1.15:
            out.append(Finding("estimates", "Your estimates are about right.", 35))
        else:
            out.append(Finding("estimates", f"Tasks take {factor:.1f}× what you estimate.",
                               70 if factor > 1.15 else 50))

    needed = Counter()
    for s in entries:
        needed[s.task] += s.secs
    rolling = [t for t in tasks.values() if not t.done and t.last == last
               and (t.last - t.first).days >= 3 and needed[t.id] < 900]
    if rolling:
        t = min(rolling, key=lambda t: (t.first, t.prio))
        spent = duration(needed[t.id]) if needed[t.id] >= 60 else "no time"
        out.append(Finding("rolling", f"{_quote(t.title)} has rolled over for "
                           f"{(t.last - t.first).days} days and got {spent}.", 80))

    inside = [s for s in entries if first <= s.start.astimezone(tz).date() <= last]
    worked_days = {p.day for p in parts}
    if len(inside) >= 10 and len(worked_days) >= 5:
        hours = Counter()
        for p in parts:
            hours[p.hour] += p.secs
        best = max(range(23), key=lambda h: hours[h] + hours[h + 1])
        pct = share(hours[best] + hours[best + 1], now)
        if pct >= 25:
            out.append(Finding("hours", f"{pct}% of your work happens between "
                               f"{best}:00 and {best + 2}:00.", 55))
        typical = median(s.secs for s in inside)
        out.append(Finding("sessions", f"You work {duration(typical)} at a time, "
                           f"{duration(max(s.secs for s in inside))} at most.", 30))

    tags = per_tag(parts)
    if now >= 2 * 3600 and tags[0][0] != UNTAGGED and len(tags) > 1:
        pct = share(tags[0][1], now)
        out.append(Finding("category", f"{tags[0][0]} took {pct}% of your time.",
                           60 if pct >= 60 else 42))
    return sorted(out, key=lambda f: -f.weight)


def switches_per_day(entries, first, last, tz=None):
    """How often you moved to something else, per day you worked; None without data."""
    by_day = defaultdict(list)
    for s in sorted(entries, key=lambda s: s.start):
        day = s.start.astimezone(tz).date()
        if first <= day <= last:
            by_day[day].append(s.task or s.title)
    if not by_day:
        return None
    return sum(sum(a != b for a, b in zip(ts, ts[1:])) for ts in by_day.values()) / len(by_day)
