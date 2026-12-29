"""What the GROUPS page shows, and what a group gets to know. No GTK, no Qt, no network."""
import datetime as dt
import re
from dataclasses import dataclass

from day import analytics as an
from day.timelog import duration
from day.tracking import tz_of

WHAT = "See how much your friends work this week, and show them yours."
PRIVACY = "They see a nickname and your hours. Never your tasks."
ALONE = "Start a group and send its code to your friends, or join theirs."
ASK = {"join": "Paste an invite code", "new": "Name of the group",
       "goal": "Hours a week, together", "rename": "Your new name"}
GO = {"join": "JOIN", "new": "CREATE", "goal": "SET", "rename": "SAVE"}
MAX_GOAL_HOURS = 1000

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
    members: tuple                 # Member, most time first
    owner: bool                    # may change the goal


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
    mine = next((m.time for g in groups for m in g.members if m.you), "")
    most = (me.get("limits") or {}).get("groups", 3)
    return GroupsView(me.get("nickname") or "You", mine, groups, len(groups) < most)


def _group(board):
    """board: the server's answer to /groups/…/board."""
    people, total, goal = board["members"], board["minutes"], board["goal"]
    top = max((p["minutes"] for p in people), default=0)
    return Group(
        id=board["id"], name=board["name"], invite=f"{board['invite'][:5]}-{board['invite'][5:]}",
        goal=min(1.0, total / goal) if goal else -1.0,
        together=f"{_hours(total)} of {_hours(goal)}" if goal else "",
        members=tuple(Member("You" if p["you"] else p["nickname"], _long(p["minutes"] * 60),
                             p["minutes"] / top if top else 0.0, p["you"]) for p in people),
        owner=board["owner"])
