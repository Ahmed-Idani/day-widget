"""What sync sends: one item per task, estimate or time entry, and how two versions of one become
one. The rules are at the top of sync.py. Pure functions; no files, no network.
"""
import bisect
import datetime as dt
import hashlib
import json
import math
import re
from typing import NamedTuple

from parasang.timer import timelog
from parasang.timer.values import MAX_TITLE, PRIORITIES

MAX_MS = 2 ** 53
MAX_POS = 10 ** 15
MAX_SPAN = 4000                                 # days a task may roll over; later ones are left out
_ID = re.compile(r"[A-Za-z0-9_-]{1,64}", re.A)
_DAY = re.compile(r"(19[7-9]|20\d|21\d)\d-\d\d-\d\d", re.A)
_BITS = re.compile(r"[0-9a-f]{1,1000}", re.A)


# ── items: {field: [value, ms]}, for a task also "days" and "from"; or {"gone": ms} ──
# Never changed in place, always replaced.

def is_day(value):
    if not isinstance(value, str) or not _DAY.fullmatch(value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def is_id(value):
    return isinstance(value, str) and bool(_ID.fullmatch(value))


def day_ms(day):
    return (dt.date.fromisoformat(day) - dt.date(1970, 1, 1)).days * 86_400_000


def read_later(day, n):
    return (dt.date.fromisoformat(day) + dt.timedelta(days=n)).isoformat()


def text_of(value):
    """Text that can be saved and sent: half a surrogate pair would break both."""
    return value.encode("utf-8", "replace").decode()


def title_of(value):
    title = text_of(value).strip()[:MAX_TITLE].strip() if isinstance(value, str) else ""
    if not title:
        raise ValueError("no title")
    return title


def _prio(value):
    if isinstance(value, bool) or value not in PRIORITIES:
        raise ValueError("no priority")
    return int(value)


def _end(value):
    if value is None:
        return None
    day, done = value
    if not is_day(day) or not isinstance(done, bool):
        raise ValueError("no end")
    return [day, done]


def _pos(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or abs(value) > MAX_POS:
        raise ValueError("no position")
    return value


def read_what(value):
    title, task = value
    title = timelog.clean_title(title_of(title)).strip()
    if task is not None and not is_id(task):
        raise ValueError("no task")
    return [title, task]


def read_when(value):
    start, secs = value
    if not isinstance(start, str) or len(start) > 40 or not is_day(start[:10]):
        raise ValueError("no start")
    moment = dt.datetime.fromisoformat(start)
    if moment.tzinfo is None or isinstance(secs, bool) or not isinstance(secs, int) \
            or not 1 <= secs <= timelog.MAX_ENTRY:
        raise ValueError("no time")
    return [moment.isoformat(), secs]


def _minutes(value):
    if isinstance(value, bool) or not isinstance(value, int) \
            or not 1 <= value <= timelog.MAX_ESTIMATE:
        raise ValueError("no minutes")
    return value


FIELDS = {"task": {"title": title_of, "prio": _prio, "end": _end, "pos": _pos},
          "entry": {"what": read_what, "when": read_when},
          "estimate": {"minutes": _minutes}}


def read_ms(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < MAX_MS:
        raise ValueError("no time of change")
    return value


def _pack(days):
    """Days as their first one and one bit per day: a year of rolling over is 92 letters."""
    numbers = [dt.date.fromisoformat(d).toordinal() for d in days]
    first = min(numbers)
    bits = sum(1 << (n - first) for n in numbers if n < first + MAX_SPAN)
    return [dt.date.fromordinal(first).isoformat(), f"{bits:x}"]


def _unpack(raw):
    first, bits = raw
    if not is_day(first) or not isinstance(bits, str) or not _BITS.fullmatch(bits):
        raise ValueError("no days")
    number, start = int(bits, 16), dt.date.fromisoformat(first)
    days = frozenset((start + dt.timedelta(days=i)).isoformat()
                     for i in range(number.bit_length()) if number >> i & 1)
    if not days or not all(map(is_day, days)):
        raise ValueError("no days")
    return days


def read(kind, raw):
    """The item in a body (parsed), from the server or from sync.json. None if it makes no sense."""
    try:
        if "gone" in raw:
            return {"gone": read_ms(raw["gone"])}
        item = {}
        for name, check in FIELDS[kind].items():
            value, at = raw[name]
            item[name] = [check(value), read_ms(at)]
        if kind == "task":
            item["days"] = _unpack(raw["days"])
            item["from"] = raw["from"] if is_day(raw.get("from")) else None
        return item
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
        return None


def wire(kind, item):
    """What read() reads."""
    if "gone" in item:
        return item
    raw = {"v": 1, **{name: item[name] for name in FIELDS[kind]}}
    if kind == "task":
        raw["days"] = _pack(item["days"])
        if item["from"]:
            raw["from"] = item["from"]
    return raw


def body(kind, item):
    """The text for the server; None: deleted. The same item always gives the same text."""
    return None if "gone" in item else json.dumps(wire(kind, item), sort_keys=True,
                                                  ensure_ascii=False, separators=(",", ":"))


def print_of(text):
    return "-" if text is None else hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:20]


def _times(item):
    return [v[1] for k, v in item.items() if k not in ("days", "from")]


def latest(item):
    """When anything in it changed last."""
    return item["gone"] if "gone" in item else max(_times(item))


def touched(item):
    """The last change that shows somebody wants it. Its place in the list doesn't."""
    return max(v[1] for k, v in item.items() if k not in ("days", "from", "pos"))


def cap(item, most):
    """No change can be later than the server got it: a clock that is ahead must not win for ever."""
    if latest(item) <= most:
        return item
    return {k: min(v, most) if k == "gone" else v if k in ("days", "from") else [v[0], min(v[1], most)]
            for k, v in item.items()}


def _rank(name, value):
    if name == "end":
        return (1, "") if value is None else (2 if value[1] else 0, value[0])
    return json.dumps(value)


def merge(a, b):
    """Two versions of an item as one (the rules are at the top)."""
    if "gone" in a and "gone" in b:
        return a if a["gone"] >= b["gone"] else b
    if "gone" in a or "gone" in b:
        dead, alive = (a, b) if "gone" in a else (b, a)
        return alive if touched(alive) >= dead["gone"] else dead
    out = {}
    for name, mine in a.items():
        theirs = b[name]
        if name == "days":
            out[name] = mine | theirs
        elif name == "from":
            out[name] = min(filter(None, (mine, theirs)), default=None)
        else:
            out[name] = max(mine, theirs, key=lambda v: (v[1], _rank(name, v[0])))
    return out


# ── tasks as they are in the lists ──

class Chain(NamedTuple):
    """A task as one computer shows it: on the last of `days`, and "moved" on those before."""
    title: str
    prio: int
    state: str                      # "open", "done" or "dropped"
    days: tuple


NOWHERE = Chain("", 0, "", ())


def view(item, today):
    """What the lists should show of a task today."""
    if "gone" in item:
        return NOWHERE
    title, prio, (end, at), days = item["title"], item["prio"], item["end"], item["days"]
    if end and not end[1] and max(title[1], prio[1]) > at:
        end = None                              # changed after it was dropped: it is wanted
    if end is None:
        return Chain(title[0], prio[0], "open", (*sorted(d for d in days if d < today), today))
    last, done = end
    if not done:
        days = tuple(sorted(d for d in days if d <= last and d < today))
        return Chain(title[0], prio[0], "dropped", days) if days else NOWHERE
    if today < last <= read_later(today, 2):
        last = today                            # done where it is tomorrow already
    return Chain(title[0], prio[0], "done", (*sorted(d for d in days if d < min(last, today)), last))


def chains(days):
    """{id of the first copy: [(day, task), …]} of the lists, oldest copy first."""
    found, root_of = {}, {}
    for day in sorted(filter(is_day, days)):
        for t in days[day]:
            root = root_of.get(t.get("was"))
            if root:
                before, last = found[root][-1]
                if before >= day or last["done"] or not last.get("moved"):
                    root = None                 # not its next copy: a task of its own
            root = root or t["id"]
            if is_id(root):                    # an id written by hand stays on this computer
                found.setdefault(root, []).append((day, t))
                root_of[t["id"]] = root
    return found


def shown(copies):
    """The Chain that the lists show."""
    last = copies[-1][1]
    days = tuple(day for day, _t in copies)
    state = "done" if last["done"] else "dropped" if last.get("moved") else "open"
    return Chain(title_of(last["title"]), last["prio"], state, days)


def read_rising(keys):
    """Indexes of a longest rising part of `keys`: those that kept their order."""
    ends, ends_at, before = [], [], []
    for i, key in enumerate(keys):
        n = bisect.bisect_left(ends, key)
        before.append(ends_at[n - 1] if n else None)
        ends[n:n + 1], ends_at[n:n + 1] = [key], [i]
    kept, i = set(), ends_at[-1] if ends_at else None
    while i is not None:
        kept.add(i)
        i = before[i]
    return kept
