"""What the GROUPS page shows, and what a group gets to know. No GTK, no Qt, no network."""
import datetime as dt
from dataclasses import dataclass

from day import analytics as an
from day.timelog import duration
from day.tracking import tz_of

WHAT = ("Study or work next to each other. A private group sees who did how much this week, "
        "and works on a goal together.")
PRIVACY = ("Your group sees your nickname, your minutes and how many tasks you finished. "
           "Never what they are. Nothing is sent before you sign in.")
ALONE = "You are in no group yet.\nPaste an invite code, or start your own."
ASK = {"join": "> paste an invite code_", "new": "> name of the new group_",
       "rename": "> your nickname_", "goal": "> hours a week, together_"}
MAX_GOAL_HOURS = 1000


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
    left = 7 - today.weekday()
    return GroupView(
        name=_short(board["name"]), invite=f"{board['invite'][:5]}-{board['invite'][5:]}",
        together=_hours(total) + (f" of {_hours(goal)}" if goal else " together"),
        goal=min(1.0, total / goal) if goal else -1.0, nudge=_nudge(people, total, goal),
        days_left="last day of the week" if left == 1 else f"{left} days left",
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
