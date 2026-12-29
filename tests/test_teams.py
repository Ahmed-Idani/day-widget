"""What a group gets to know, and what the GROUPS page shows."""
import datetime as dt
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from day import teams  # noqa: E402
from day.timelog import TimeLog  # noqa: E402
from day_core import Store  # noqa: E402

WED = dt.date(2026, 12, 30)


def board(*people, goal=0, owner=False):
    """people: (nickname, minutes, tasks), most minutes first; "me" is the user."""
    return {"id": "g", "name": "Study", "goal": goal, "invite": "ABCDEFGHJK", "owner": owner,
            "week": "2026-12-28", "minutes": sum(p[1] for p in people),
            "members": [{"id": n, "nickname": n, "minutes": m, "tasks": t, "you": n == "me"}
                        for n, m, t in people]}


def test_only_minutes_and_counts_leave_the_computer(tmp_path):
    task = {"id": "a", "title": "secret plan", "done": True, "prio": 1}
    (tmp_path / "data.json").write_text(json.dumps({
        "days": {"2026-12-30": [task, {**task, "id": "b", "done": False}], "2026-12-01": [task]},
        "settings": {"tz": "UTC"}}))
    (tmp_path / "time.json").write_text(json.dumps({"entries": [
        {"id": "x", "title": "secret work", "task": None, "secs": 5430, "start": "2026-12-29T09:00:00+00:00"},
        {"id": "y", "title": "old", "task": None, "secs": 600, "start": "2026-12-20T09:00:00+00:00"}]}))
    store = Store(str(tmp_path / "data.json"), clock=lambda: WED)
    sent = teams.totals(store, TimeLog(str(tmp_path / "time.json")))
    assert [t["day"] for t in sent] == [f"2026-12-{d}" for d in range(24, 31)]
    assert sent[5] == {"day": "2026-12-29", "minutes": 90, "tasks": 0}
    assert sent[6] == {"day": "2026-12-30", "minutes": 0, "tasks": 1}
    assert "secret" not in json.dumps(sent)


@pytest.mark.parametrize("day, monday", [(WED, "2026-12-28"), (dt.date(2027, 1, 3), "2026-12-28"),
                                         (dt.date(2027, 1, 4), "2027-01-04")])
def test_a_week_starts_on_monday(day, monday):
    assert teams.week_of(day) == monday


def test_places_and_shares():
    v = teams.group_view(board(("ann", 120, 4), ("bob", 120, 0), ("me", 60, 1), ("cat", 0, 0)), WED)
    assert [m.place for m in v.members] == ["1", "1", "3", "-"]
    assert [m.frac for m in v.members] == [1, 1, 0.5, 0]
    assert v.members[2].you and v.members[0].tasks == "4 done" and v.members[1].tasks == ""
    assert v.invite == "ABCDE-FGHJK" and v.days_left == "5 days left" and v.goal == -1


@pytest.mark.parametrize("people, goal, says", [
    ([("me", 0, 0)], 0, "Send the invite code"),
    ([("ann", 90, 0), ("me", 0, 0)], 0, "Track something"),
    ([("ann", 200, 0), ("bob", 90, 0), ("me", 65, 0)], 0, "25m more and you catch up with bob."),
    ([("me", 90, 0), ("bob", 30, 0)], 0, "You lead by 1h."),
    ([("bob", 90, 0), ("me", 90, 0)], 0, "a tie"),
    ([("ann", 90, 0), ("me", 30, 0)], 120, "reached the goal")])
def test_the_line_that_makes_you_go_on(people, goal, says):
    assert says in teams.group_view(board(*people, goal=goal), WED).nudge


def test_the_goal():
    v = teams.group_view(board(("me", 90, 0), goal=600), WED)
    assert v.goal == 0.15 and v.together == "1h 30m of 10h"
    assert teams.group_view(board(("me", 900, 0), goal=600), WED).goal == 1
    assert teams.group_view(board(("me", 0, 0)), dt.date(2027, 1, 3)).days_left == "last day of the week"


@pytest.mark.parametrize("text, minutes", [("20", 1200), ("20h", 1200), (" 7,5 ", 450), ("0", 0),
                                           ("", None), ("x", None), ("-1", None), ("nan", None),
                                           ("inf", None), ("1001", None)])
def test_goals_as_people_write_them(text, minutes):
    assert teams.goal_minutes(text) == minutes


def test_what_does_not_fit_is_cut():
    long = {**board(("me", 59_999, 0), goal=60_000), "name": "The very long name of a study group"}
    v = teams.group_view(long, WED)
    assert v.name == "The very long.." and v.together == "999h of 1000h"
    assert teams.group_view(board(("me", 0, 0)), WED).members[0].time == "0m"


def test_all_groups_at_a_glance():
    groups = [{"id": str(i), "name": "G", "goal": goal, "people": people, "minutes": 300, "place": place}
              for i, (goal, people, place) in enumerate(((600, 5, 2), (0, 3, 0), (0, 1, 1), (0, 20, 11)))]
    a, b, c, d = teams.group_cards(groups)
    assert (a.about, a.time, a.goal) == ("you are 2nd of 5", "5h of 10h", 0.5)
    assert (b.about, b.goal, c.about, d.about) == ("3 people", -1, "only you so far", "you are 11th of 20")
    old = teams.group_cards([{"id": "g", "name": "G", "goal": 0}])[0]       # an older server
    assert old.about == ""


@pytest.mark.parametrize("text, code", [(" abcde-fghjk\n", "ABCDE-FGHJK"), ("ABCDEFGHJK", "ABCDEFGHJK"),
                                        ("my password", ""), ("", ""), (None, "")])
def test_only_a_code_is_taken_from_the_clipboard(text, code):
    assert teams.code_in(text) == code
