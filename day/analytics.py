"""Counting tracked time: pure functions over entries. No UI.

`entries`   [timelog.Entry]
`tz`        the zone days are counted in, None for the system's
"""
import datetime as dt
from collections import defaultdict
from typing import NamedTuple


class Piece(NamedTuple):
    """The part of an entry that lies on one day."""
    title: str
    task: str                      # root id, or None
    day: dt.date
    secs: float


def moment(day, at, tz):
    """A day and a time on it, as a moment with a fixed offset. tz None: the system's zone."""
    local = dt.datetime.combine(day, at)
    local = local.replace(tzinfo=tz) if tz else local.astimezone()
    return local.astimezone(dt.timezone(local.utcoffset()))


def merged(entries):
    """The time worked, each minute once: entries that overlap become one, without a name."""
    out = []
    for e in sorted(entries, key=lambda e: e.start):
        if out and e.start <= out[-1].end:
            last = out[-1]
            secs = (max(last.end, e.end) - last.start).total_seconds()
            out[-1] = last._replace(secs=int(secs))
        else:
            out.append(e._replace(title="", task=None))
    return out


def pieces(entries, tz=None):
    """Entries cut at midnight."""
    out = []
    for e in entries:
        at, left = e.start.astimezone(dt.timezone.utc), e.secs
        while left > 0:
            day = at.astimezone(tz).date()
            midnight = moment(day + dt.timedelta(days=1), dt.time(), tz)
            step = min(left, max(1.0, (midnight - at).total_seconds()))
            out.append(Piece(e.title, e.task, day, step))
            at += dt.timedelta(seconds=step)
            left -= step
    return out


def between(parts, first, last):
    return [p for p in parts if first <= p.day <= last]


def total(parts):
    return sum(p.secs for p in parts)


def per_day(parts, first, last):
    """[(day, secs)] for every day, the empty ones too."""
    secs = defaultdict(float)
    for p in parts:
        secs[p.day] += p.secs
    return [(d, secs[d]) for d in (first + dt.timedelta(days=i)
                                   for i in range((last - first).days + 1))]


def per_name(parts):
    """[(name, secs)], the longest first. "Emails" and "emails" are the same work."""
    secs, names = defaultdict(float), {}
    for p in parts:
        key = p.title.casefold()
        secs[key] += p.secs
        names[key] = p.title
    return sorted(((names[k], s) for k, s in secs.items()), key=lambda x: (-x[1], x[0]))
