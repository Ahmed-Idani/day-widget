"""What the GROUPS page shows, and what a group gets to know. No GTK, no Qt, no network."""
import datetime as dt
import re
from dataclasses import dataclass

from day import analytics as an
from day.timelog import duration
from day.tracking import tz_of

WHAT = ("Study or work next to each other. A private group sees who did how much this week, "
        "and works on a goal together.")
PRIVACY = ("Your group sees your nickname, your minutes and how many tasks you finished. "
           "Never what they are. Nothing is sent before you sign in.")
ALONE = "You are in no group yet. Start one and send the code to your friends, or join theirs."
ASK = {"join": "Paste an invite code", "new": "Name of the new group",
       "rename": "Your new name", "goal": "Hours a week, together"}
GO = {"join": "JOIN", "new": "CREATE", "rename": "SAVE", "goal": "SET"}
MAX_GOAL_HOURS = 1000

_CODE = re.compile(r"\s*[A-Z2-9]{5}-?[A-Z2-9]{5}\s*", re.I)


def _long(secs):
    return duration(secs).removesuffix(" 00m") if secs else "0m"      # "10h", not "10h 00m"


def _hours(minutes):
    """For the big line, which has room for about 15 letters."""
    return f"{minutes // 60}h" if minutes >= 600 else _long(minutes * 60)


def _short(name, most=15):
    return name if len(name) <= most else name[:most - 2].rstrip() + ".."


def totals(store, log):
    """The last seven days as the server wants them: minutes and finished tasks, nothing else."""
    today = store.clock()
    first = today - dt.timedelta(days=6)
    done = {day: sum(1 for t in tasks if t["done"]) for day, tasks in store.history()}
    parts = an.between(an.pieces(log.everything(), tz_of(store)), first, today)
    return [{"day": day.isoformat(), "minutes": min(1440, secs // 60),
             "tasks": min(500, done.get(day.isoformat(), 0))}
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


def days_left(today):
    left = 7 - today.weekday()
    return "last day of the week" if left == 1 else f"{left} days left"


@dataclass(frozen=True)
class GroupCard:
    """One group in the list of all."""
    id: str
    name: str
    about: str                     # "2nd of 5"
    time: str                      # "12h 30m of 20h"
    goal: float                    # 0..1, or -1 without a goal


def nickname(club):
    return _short((club.get("me") or {}).get("nickname") or "You")


def group_cards(groups):
    """groups: the server's answer to /groups."""
    out = []
    for g in groups:
        people, place, total, goal = (g.get(k) or 0 for k in ("people", "place", "minutes", "goal"))
        about = "only you so far" if people == 1 else \
            f"you are {_nth(place)} of {people}" if place else f"{people} people" if people else ""
        out.append(GroupCard(g["id"], g["name"], about,
                             _hours(total) + (f" of {_hours(goal)}" if goal else ""),
                             min(1.0, total / goal) if goal else -1.0))
    return out


def _nth(n):
    end = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{end}"


@dataclass(frozen=True)
class Member:
    place: str                     # "1", or "-" before the first minute
    name: str
    time: str
    tasks: str                     # "3 done"
    frac: float                    # of the leader's time, 0..1
    you: bool


@dataclass(frozen=True)
class GroupView:
    name: str
    invite: str                    # "ABCDE-FGHJK"
    together: str                  # "12h 30m of 20h"
    goal: float                    # 0..1, or -1 without a goal
    nudge: str
    days_left: str
    members: tuple
    owner: bool


def group_view(board, today):
    """board: the server's answer to /groups/…/board."""
    people = board["members"]
    top = max((p["minutes"] for p in people), default=0)
    rows, place, before = [], 0, None
    for i, p in enumerate(people, 1):
        if p["minutes"] != before:              # the same time is the same place
            place, before = i, p["minutes"]
        rows.append(Member(str(place) if p["minutes"] else "-", p["nickname"],
                           _long(p["minutes"] * 60), f"{p['tasks']} done" if p["tasks"] else "",
                           p["minutes"] / top if top else 0.0, p["you"]))
    total, goal = board["minutes"], board["goal"]
    return GroupView(
        name=_short(board["name"]), invite=f"{board['invite'][:5]}-{board['invite'][5:]}",
        together=_hours(total) + (f" of {_hours(goal)}" if goal else " together"),
        goal=min(1.0, total / goal) if goal else -1.0, nudge=_nudge(people, total, goal),
        days_left=days_left(today),
        members=tuple(rows), owner=board["owner"])


def _nudge(people, total, goal):
    """One friendly line. Never says that somebody is last."""
    if goal and total >= goal:
        return "You reached the goal together!"
    you = next((i for i, p in enumerate(people) if p["you"]), None)
    if len(people) < 2 or you is None:
        return "Send the invite code to somebody: it is more fun together."
    mine = people[you]["minutes"]
    if not mine:
        return "Track something and you are on the board."
    ahead = [p for p in people if p["minutes"] > mine]
    if ahead:
        gap = ahead[-1]["minutes"] - mine
        return f"{_long(gap * 60)} more and you catch up with {ahead[-1]['nickname']}."
    behind = max(p["minutes"] for p in people if not p["you"])
    if behind == mine:
        return "It's a tie at the top."
    return f"You lead by {_long((mine - behind) * 60)}."
