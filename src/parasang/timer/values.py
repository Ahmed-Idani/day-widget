"""What may be in data.json: the settings and tasks, checked and repaired as they are read, and how
they are written for people. Pure functions; Store uses them.
"""
import datetime as dt
import uuid

# Settings: few, with sensible defaults. "" time zone = follow the system.
DEFAULT_SETTINGS = {"theme": "desert", "tz": "", "anim": True, "size": "m", "pixel": 3,
                    "updates": True, "tray": True, "away": True, "sounds": False,
                    "mini": False, "minutes": 25}
MAX_MINUTES = 600        # of one focus session
SIZES = ("s", "m", "l")
PIXELS = (2, 3, 4)
TIMEZONES = (
    "", "UTC", "Africa/Tunis", "Africa/Cairo", "Africa/Lagos", "Europe/London",
    "Europe/Paris", "Europe/Berlin", "Europe/Istanbul", "Asia/Dubai", "Asia/Kolkata",
    "Asia/Shanghai", "Asia/Tokyo", "Australia/Sydney", "America/Sao_Paulo",
    "America/New_York", "America/Chicago", "America/Los_Angeles",
)


def zone(name):
    """A tzinfo for an IANA name, or None (system time) if unknown/unavailable."""
    if not name:
        return None
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:          # bad name, or no tz database on this system
        return None


def clean_settings(raw):
    """Valid settings from whatever was saved; anything odd falls back to the default."""
    raw = raw if isinstance(raw, dict) else {}
    out = dict(DEFAULT_SETTINGS)
    if isinstance(raw.get("theme"), str) and raw["theme"]:
        out["theme"] = raw["theme"]          # checked against the theme list by the UI
    if isinstance(raw.get("tz"), str) and (raw["tz"] == "" or zone(raw["tz"])):
        out["tz"] = raw["tz"]
    if isinstance(raw.get("anim"), bool):
        out["anim"] = raw["anim"]
    if raw.get("size") in SIZES:
        out["size"] = raw["size"]
    if raw.get("pixel") in PIXELS and not isinstance(raw.get("pixel"), bool):
        out["pixel"] = raw["pixel"]
    for key in ("updates", "tray", "away", "sounds", "mini"):
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]
    minutes = raw.get("minutes")
    if isinstance(minutes, int) and not isinstance(minutes, bool) and 0 <= minutes <= MAX_MINUTES:
        out["minutes"] = minutes
    return out


def clean_moment(value):
    """An ISO date-time string with a time zone (as saved by Store), or None."""
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        moment = dt.datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment.isoformat() if moment.tzinfo else None


PRIORITIES = (1, 2, 3)
STALE_AFTER = 3          # days of rolling over before a task asks to be done or dropped
DEFAULT_PRIO = 2
MAX_TITLE = 500
MAX_GONE = 10_000
DEFAULT_GOAL = 120       # minutes of focus a day
MAX_GOAL = 24 * 60
MAX_GOALS = 5000         # changes of the goal that are remembered
TOP_FIELDS = ("days", "pos", "settings", "theme", "last_update_check", "goals", "rare", "seen",
              "gone")
TASK_FIELDS = ("id", "title", "prio", "done", "from", "was", "moved")


def unknown(raw, known):
    """The fields of raw that this version doesn't know."""
    return {k: v for k, v in raw.items() if k not in known}


def new_id():
    """Long enough that two computers never give two tasks the same id."""
    return uuid.uuid4().hex[:16]


def parse_task(text, default_prio=DEFAULT_PRIO):
    """Turn what the user typed into (title, prio).

    "!!! call mum" / "call mum !!!" → high, "!!" → medium, "!" → low.
    Returns (None, prio) when nothing is left to add.
    """
    text = " ".join((text or "").split())          # trim + collapse whitespace
    prio = default_prio if default_prio in PRIORITIES else DEFAULT_PRIO
    for mark, p in (("!!!", 1), ("!!", 2), ("!", 3)):
        if text == mark:
            return None, p
        if text.startswith(mark + " "):
            prio, text = p, text[len(mark) + 1:]
            break
        if text.endswith(" " + mark):
            prio, text = p, text[: -len(mark) - 1]
            break
    text = text.strip()[:MAX_TITLE]
    return (text or None), prio


def nice_day(iso, ref=None, short=False):
    """'Today', 'Yesterday', 'Mon 14 Dec', or 'Mon 14 Dec 2025' for other years."""
    ref = ref or dt.date.today()
    d = dt.date.fromisoformat(iso)
    delta = (ref - d).days
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Yesterday"
    day = f"{d:%a} {d.day} {d:%b}"
    return day if short or d.year == ref.year else f"{day} {d.year}"


def clean_task(t):
    """Return a valid task dict, or None if it is beyond repair."""
    if not isinstance(t, dict):
        return None
    title = t.get("title")
    if not isinstance(title, str) or not title.strip():
        return None
    prio = t.get("prio")
    out = {
        "id": t["id"] if isinstance(t.get("id"), str) and t["id"] else new_id(),
        "title": title.strip()[:MAX_TITLE],
        "prio": prio if prio in PRIORITIES else DEFAULT_PRIO,
        "done": bool(t.get("done", False)),
    }
    if isinstance(t.get("from"), str):
        out["from"] = t["from"]
    if isinstance(t.get("was"), str):
        out["was"] = t["was"]
    if t.get("moved"):
        out["moved"] = True
    return {**out, **unknown(t, TASK_FIELDS)}


def read_minutes(value):
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= MAX_GOAL


def clean_goals(raw):
    """The changes of the goal that make sense, one per day, oldest first."""
    good = {}
    for g in raw if isinstance(raw, list) else ():
        if isinstance(g, list) and len(g) == 3 and isinstance(g[0], str) and valid_day(g[0]) \
                and read_minutes(g[1]) and read_minutes(g[2]):
            day = dt.date.fromisoformat(g[0]).isoformat()
            good[day] = [day, g[1], min(g[1], g[2])]
    return [good[day] for day in sorted(good)][-MAX_GOALS:]


def clean_seen(raw):
    """What makes sense of "seen"; a newer Parasang's own notes stay."""
    out = dict(raw) if isinstance(raw, dict) else {}
    if not (isinstance(out.get("goal"), str) and valid_day(out["goal"])):
        out.pop("goal", None)
    if not read_minutes(out.get("place")):          # a number from 1 on
        out.pop("place", None)
    if out.get("tasks") is not True:
        out.pop("tasks", None)
    return out


def valid_pos(pos):
    """A window position is two ints (negative is fine: monitors left of or above the main one)."""
    return (isinstance(pos, list) and len(pos) == 2
            and all(isinstance(v, int) and not isinstance(v, bool) for v in pos))


def valid_day(key):
    try:
        dt.date.fromisoformat(key)
        return True
    except (TypeError, ValueError):
        return False
