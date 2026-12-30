"""What the GROUPS page shows, and what a group gets to know. No UI imports, no network."""
import datetime as dt
import re
from dataclasses import dataclass

from parasang.timer import analytics as an
from parasang.timer.progress import short
from parasang.timer.timelog import duration
from parasang.timer.tracking import tz_of

WHAT = "See how much your friends work this week, and show them yours."
PRIVACY = "They see a nickname and your hours. Never your tasks."
ALONE = "Start a group and send its code to your friends, or join theirs."
SEND = "Send this code to a friend:"
# Everything one can do with a group has a screen of its own: title, what to do, button.
SCREENS = {"join": ("Join", "Type or paste the code a friend sent you.", "JOIN"),
           "new": ("New group", "Give it a name. You get a code to send to your friends.", "CREATE"),
           "goal": ("Goal", "How many hours a week, all together? 0 takes the goal away.", "SET"),
           "leave": ("Leave", "", "LEAVE")}
ASK = {"new": "Exam week", "goal": "20", "rename": "Your new name"}      # in the empty field
CODE_LEN = 10


def leaving(group):
    """The question before leaving a group."""
    return f"Leave {group.name}? " + ("Your hours there go, the group stays." if group.members else
                                      "Nobody else is in it, so it will be deleted.")

MAX_GOAL_HOURS = 1000

_CODE_WITHIN = re.compile(r"[A-Z2-9]{5}-[A-Z2-9]{5}\b")
_CODE = re.compile(r"\s*[A-Z2-9]{5}-?[A-Z2-9]{5}\s*", re.I)


def _long(secs):
    return duration(secs).removesuffix(" 00m") if secs else "0m"      # "10h", not "10h 00m"


def _hours(minutes):
    return f"{minutes // 60}h" if minutes >= 600 else _long(minutes * 60)


def totals(store, log):
    """The last seven days as the server wants them: minutes, and nothing else.

    It has a place for finished tasks. No page shows them any more, so they stay here.
    """
    today = store.clock()
    first = today - dt.timedelta(days=6)
    parts = an.between(an.pieces(an.merged(log.everything()), tz_of(store)), first, today)
    return [{"day": day.isoformat(), "minutes": min(1440, int(secs) // 60), "tasks": 0}
            for day, secs in an.per_day(parts, first, today)]


def week_of(day):
    """The Monday, as the server wants it."""
    return (day - dt.timedelta(days=day.weekday())).isoformat()


def goal_minutes(text):
    """'20', '20h', '7.5' hours -> minutes. None: not a goal. 0 takes the goal away."""
    try:
        hours = float((text or "").strip().lower().rstrip("h").replace(",", "."))
    except ValueError:
        return None
    return round(hours * 60) if 0 <= hours <= MAX_GOAL_HOURS else None


def code_in(text):
    """The invite code, if that is all the text is (what the user copied), or ""."""
    return text.strip().upper() if isinstance(text, str) and _CODE.fullmatch(text) else ""


def code_typed(text, before=""):
    """What the code field shows after a change: at most ten letters and digits, no dash.

    A pasted code replaces the one before; an eleventh letter does nothing.
    """
    found = _CODE_WITHIN.findall(text.upper())
    if found:
        return found[-1].replace("-", "")
    clean = re.sub(r"[^A-Z0-9]", "", text.upper())
    if len(clean) <= CODE_LEN:
        return clean
    return clean[-CODE_LEN:] if len(clean) - len(before) >= CODE_LEN else before


@dataclass(frozen=True)
class Member:
    name: str                      # "You" for the user
    time: str
    frac: float                    # of the longest time, 0..1
    you: bool


@dataclass(frozen=True)
class Group:
    id: str
    name: str
    invite: str                    # "ABCDE-FGHJK"
    goal: float                    # 0..1, or -1 without a goal
    together: str                  # "21h of 30h", or "" without a goal
    info: str                      # "4 people · 21h this week"
    members: tuple                 # Member, most time first; nobody while the user is alone
    owner: bool                    # may change the goal
    minutes: int = 0               # of all together this week


@dataclass(frozen=True)
class GroupsView:
    name: str                      # the user's nickname, or "" while it is not known
    mine: str                      # the user's own time this week, or "" without a group
    groups: tuple
    room: bool                     # whether there may be one group more


def groups_view(club):
    """club: what Account.exchange() brought, or None."""
    if not club:
        return GroupsView("", "", (), False)
    me, groups = club["me"], tuple(_group(b) for b in club["boards"])
    mine = next((_long(p["minutes"] * 60) for b in club["boards"] for p in b["members"] if p["you"]),
                "")
    most = (me.get("limits") or {}).get("groups", 3)
    return GroupsView(me.get("nickname") or "You", mine, groups, len(groups) < most)


def _group(board):
    """board: the server's answer to /groups/…/board."""
    people, total, goal = board["members"], board["minutes"], board["goal"]
    top = max((p["minutes"] for p in people), default=0)
    alone = len(people) == 1
    info = "Only you so far" if alone else f"{len(people)} people"
    return Group(
        id=board["id"], name=board["name"], invite=f"{board['invite'][:5]}-{board['invite'][5:]}",
        goal=min(1.0, total / goal) if goal else -1.0,
        together=f"{_hours(total)} of {_hours(goal)}" if goal else "",
        info=info if goal else f"{info} · {_hours(total)} this week",
        members=() if alone else tuple(
            Member("You" if p["you"] else p["nickname"], _long(p["minutes"] * 60),
                   p["minutes"] / top if top else 0.0, p["you"]) for p in people),
        owner=board["owner"], minutes=total)


def hours(group):
    """The big letters of a group: '38H'."""
    return short(group.minutes * 60) if group.minutes < 600 else f"{group.minutes // 60}H"
