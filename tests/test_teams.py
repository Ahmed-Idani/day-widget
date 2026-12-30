"""What a group gets to know, and what the GROUPS page shows."""
import datetime as dt
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from parasang.online import teams  # noqa: E402
from parasang.timer.timelog import TimeLog  # noqa: E402
from parasang.timer.store import Store  # noqa: E402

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
    assert sent[6] == {"day": "2026-12-30", "minutes": 0, "tasks": 0}   # no page shows them
    assert "secret" not in json.dumps(sent)


@pytest.mark.parametrize("day, monday", [(WED, "2026-12-28"), (dt.date(2027, 1, 3), "2026-12-28"),
                                         (dt.date(2027, 1, 4), "2027-01-04")])
def test_a_week_starts_on_monday(day, monday):
    assert teams.week_of(day) == monday


def club(*boards, **me):
    return {"me": {"nickname": "Nomad 1", **me}, "boards": list(boards)}


def test_everybody_in_a_group():
    view = teams.groups_view(club(board(("ann", 120, 4), ("me", 60, 1), ("cat", 0, 0), owner=True)))
    g = view.groups[0]
    assert [(m.name, m.time, m.frac, m.you) for m in g.members] == \
        [("ann", "2h", 1, False), ("You", "1h", 0.5, True), ("cat", "0m", 0, False)]
    assert (g.invite, g.goal, g.together, g.owner) == ("ABCDE-FGHJK", -1, "", True)
    assert (view.name, view.mine, view.room) == ("Nomad 1", "1h", True)


def test_before_and_without_a_group():
    assert teams.groups_view(None) == teams.GroupsView("", "", (), False)
    view = teams.groups_view(club())
    assert view.mine == "" and view.groups == () and view.room


def test_room_for_one_more():
    three = [board(("me", 0, 0))] * 3
    assert not teams.groups_view(club(*three)).room
    assert teams.groups_view(club(*three, limits={"groups": 20})).room


def test_the_goal():
    def of(*people, goal):
        return teams.groups_view(club(board(*people, goal=goal))).groups[0]
    assert (of(("me", 90, 0), goal=600).goal, of(("me", 90, 0), goal=600).together) == (0.15, "1h 30m of 10h")
    assert of(("me", 900, 0), goal=600).goal == 1 and of(("me", 0, 0), goal=600).goal == 0


@pytest.mark.parametrize("text, minutes", [("20", 1200), ("20h", 1200), (" 7,5 ", 450), ("0", 0),
                                           ("", None), ("x", None), ("-1", None), ("nan", None),
                                           ("inf", None), ("1001", None)])
def test_goals_as_people_write_them(text, minutes):
    assert teams.goal_minutes(text) == minutes


@pytest.mark.parametrize("text, code", [(" abcde-fghjk\n", "ABCDE-FGHJK"), ("ABCDEFGHJK", "ABCDEFGHJK"),
                                        ("my password", ""), ("", ""), (None, "")])
def test_only_a_code_is_taken_from_the_clipboard(text, code):
    assert teams.code_in(text) == code


def test_overlapping_time_is_sent_once(tmp_path):
    (tmp_path / "data.json").write_text('{"settings": {"tz": "UTC"}}')
    entry = {"title": "a", "task": None, "secs": 3600, "start": "2026-12-29T09:00:00+00:00"}
    (tmp_path / "time.json").write_text(json.dumps({"entries": [entry, {**entry, "title": "b"}]}))
    store = Store(str(tmp_path / "data.json"), clock=lambda: WED)
    assert teams.totals(store, TimeLog(str(tmp_path / "time.json")))[5]["minutes"] == 60


def test_what_is_said_about_a_group():
    def of(*people, goal=0):
        return teams.groups_view(club(board(*people, goal=goal))).groups[0]
    pair = of(("ann", 120, 0), ("me", 60, 0))
    assert pair.info == "2 people · 3h this week" and "stays" in teams.leaving(pair)
    assert of(("ann", 120, 0), ("me", 60, 0), goal=600).info == "2 people"       # the goal says it
    alone = of(("me", 5, 0))
    assert alone.info == "Only you so far · 5m this week" and alone.members == ()
    assert "deleted" in teams.leaving(alone)
    assert teams.groups_view(club(board(("me", 5, 0)))).mine == "5m"


@pytest.mark.parametrize("text, before, code", [
    ("ab", "a", "AB"), ("AB-c d", "ABC", "ABCD"), ("", "A", ""),
    ("ABCDEFGHJKL", "ABCDEFGHJK", "ABCDEFGHJK"),                  # an eleventh letter
    ("ABCDEFGHJKK7MPQ-XR4TW", "ABCDEFGHJK", "K7MPQXR4TW"),        # pasted over another code
    ("K7K7MPQ-XR4TW", "K7", "K7MPQXR4TW"), ("K7k7mpqxr4tw", "K7", "K7MPQXR4TW"),
    ("Join us: K7MPQ-XR4TW !", "", "K7MPQXR4TW")])
def test_the_code_field(text, before, code):
    assert teams.code_typed(text, before) == code
