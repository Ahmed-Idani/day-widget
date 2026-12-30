"""Tests for timer/store.py: the data model behind the widget (no display needed)."""
import datetime as dt
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parasang.timer.store import Store, nice_day, parse_task, MAX_TITLE  # noqa: E402

D = dt.date


class Clock:
    """A clock the test can move forward."""

    def __init__(self, day):
        self.day = day

    def __call__(self):
        return self.day


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "data" / "data.json")


@pytest.fixture
def clock():
    return Clock(D(2026, 12, 16))


def store(path, clock):
    s = Store(path, clock=clock)
    s.ensure_today()
    return s


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content if isinstance(content, str) else json.dumps(content))


# ───────────────────────── parse_task ─────────────────────────

@pytest.mark.parametrize("typed, expected", [
    ("call mum", ("call mum", 2)),
    ("!!! call mum", ("call mum", 1)),
    ("call mum !!!", ("call mum", 1)),
    ("!! call mum", ("call mum", 2)),
    ("! call mum", ("call mum", 3)),
    ("call mum !", ("call mum", 3)),
    ("   lots   of    space   ", ("lots of space", 2)),
    ("!!!call mum", ("!!!call mum", 2)),        # no space: it's part of the title
    ("wow!!!", ("wow!!!", 2)),
    ("!!! !! nested", ("!! nested", 1)),        # only the first mark counts
    ("!!! ", (None, 1)),
    ("!!!", (None, 1)),
    ("!", (None, 3)),
    ("", (None, 2)),
    ("   ", (None, 2)),
    (None, (None, 2)),
    ("réviser la cardio 🫀", ("réviser la cardio 🫀", 2)),
])
def test_parse_task(typed, expected):
    assert parse_task(typed) == expected


def test_parse_task_uses_and_validates_default():
    assert parse_task("x", default_prio=1) == ("x", 1)
    assert parse_task("x", default_prio=3) == ("x", 3)
    assert parse_task("x", default_prio=9) == ("x", 2)
    assert parse_task("!!! x", default_prio=3) == ("x", 1)


def test_parse_task_truncates_huge_titles():
    title, _ = parse_task("a" * 10_000)
    assert len(title) == MAX_TITLE


# ───────────────────────── nice_day ─────────────────────────

def test_nice_day():
    ref = D(2026, 12, 16)
    assert nice_day("2026-12-16", ref) == "Today"
    assert nice_day("2026-12-15", ref) == "Yesterday"
    assert nice_day("2026-12-14", ref) == "Mon 14 Dec"
    assert nice_day("2025-12-14", ref) == "Sun 14 Dec 2025"
    assert nice_day("2025-12-14", ref, short=True) == "Sun 14 Dec"


def test_nice_day_across_new_year():
    assert nice_day("2026-12-31", D(2027, 1, 1)) == "Yesterday"
    assert nice_day("2026-12-30", D(2027, 1, 1)) == "Wed 30 Dec 2026"


# ───────────────────────── loading & saving ─────────────────────────

def test_missing_file_starts_empty_and_creates_folders(path, clock):
    s = store(path, clock)
    assert s.tasks == []
    assert os.path.exists(path)          # parent folders were created


def test_round_trip(path, clock):
    s = store(path, clock)
    s.add("Réviser 🫀", 1)
    again = Store(path, clock=clock)
    assert [(t["title"], t["prio"]) for t in again.tasks] == [("Réviser 🫀", 1)]


def test_saved_file_is_utf8_even_with_c_locale(path, clock, monkeypatch):
    monkeypatch.setenv("LC_ALL", "C")
    s = store(path, clock)
    s.add("café ☕", 2)
    with open(path, "rb") as f:
        assert "café ☕".encode("utf-8") in f.read()


def test_save_leaves_no_tmp_file(path, clock):
    s = store(path, clock)
    s.add("x")
    assert not os.path.exists(path + ".tmp")


@pytest.mark.parametrize("content", [
    "{not json",
    "",
    "[1, 2, 3]",
    '"just a string"',
    '{"days": [1, 2]}',
    b"\xff\xfe\x00garbage".decode("latin-1"),
])
def test_broken_file_is_backed_up_not_overwritten(path, clock, content):
    write(path, content)
    s = Store(path, clock=clock)
    assert s.data["days"] == {}
    assert s.recovered_from and os.path.exists(s.recovered_from)
    with open(s.recovered_from, encoding="utf-8", errors="replace") as f:
        assert f.read() == content.encode("utf-8").decode("utf-8", errors="replace")
    s.ensure_today()                      # saving now must not touch the backup
    assert os.path.exists(s.recovered_from)


def test_bad_entries_are_cleaned_up(path, clock):
    write(path, {
        "days": {
            "2026-12-15": [
                {"id": "a", "title": "ok", "prio": 1, "done": True},
                {"id": "b", "title": "   ", "prio": 1},           # empty title → dropped
                {"id": "c", "prio": 1},                           # no title → dropped
                "not a task",                                     # → dropped
                {"id": "d", "title": "bad prio", "prio": 7},      # → medium
                {"id": "a", "title": "duplicate id", "prio": 3},  # → new id
                {"title": "no id"},                               # → gets an id
            ],
            "not-a-date": [{"id": "z", "title": "x"}],            # → dropped
            "2026-12-14": "not a list",                           # → dropped
        },
        "pos": ["a", "b"],                                        # → None
    })
    s = Store(path, clock=clock)
    tasks = s.data["days"]["2026-12-15"]
    assert [t["title"] for t in tasks] == ["ok", "bad prio", "duplicate id", "no id"]
    assert tasks[1]["prio"] == 2
    ids = [t["id"] for t in tasks]
    assert len(set(ids)) == len(ids) and all(ids)
    assert set(s.data["days"]) == {"2026-12-15"}
    assert s.data["pos"] is None
    assert s.recovered_from is None


@pytest.mark.parametrize("pos, expected", [
    ([100, 200], [100, 200]),
    ([-50, 0], [-50, 0]),          # negative is valid on multi-monitor setups
    ([1, 2, 3], None),
    ([True, False], None),
    ("10,20", None),
    (None, None),
])
def test_window_position(path, clock, pos, expected):
    write(path, {"days": {}, "pos": pos})
    assert Store(path, clock=clock).data["pos"] == expected
    assert Store(path, clock=clock).position == expected


def test_position_round_trip_survives_reload(path, clock):
    s = store(path, clock)
    assert s.position is None
    assert s.set_position(120, 340) is True
    assert s.position == [120, 340]
    assert Store(path, clock=clock).position == [120, 340]


def test_position_negative_is_fine(path, clock):
    s = store(path, clock)
    assert s.set_position(-1920, -40) is True
    assert Store(path, clock=clock).position == [-1920, -40]


@pytest.mark.parametrize("x, y", [
    (True, 10), (10, False), (1.0, 2), (10, 2.5), ("10", 20), (None, 20), ([1], 2),
])
def test_position_rejects_anything_but_ints(path, clock, x, y):
    s = store(path, clock)
    s.set_position(5, 6)
    with open(path, encoding="utf-8") as f:
        before = f.read()
    assert s.set_position(x, y) is False
    assert s.position == [5, 6]
    with open(path, encoding="utf-8") as f:
        assert f.read() == before


def test_position_unchanged_does_not_rewrite_the_file(path, clock, monkeypatch):
    s = store(path, clock)
    s.set_position(7, 8)
    saves = []
    monkeypatch.setattr(s, "save", lambda: saves.append(1))
    assert s.set_position(7, 8) is False
    assert saves == []
    assert s.set_position(7, 9) is True
    assert saves == [1]


def test_position_is_a_copy(path, clock):
    s = store(path, clock)
    s.set_position(1, 2)
    s.position.append(3)
    assert s.position == [1, 2]


def test_old_file_without_position_still_loads(path, clock):
    write(path, {"days": {"2026-12-15": [{"id": "a", "title": "old", "prio": 1, "done": True}]}})
    s = Store(path, clock=clock)
    assert s.position is None
    assert [t["title"] for t in s.data["days"]["2026-12-15"]] == ["old"]
    assert s.set_position(3, 4) is True
    assert Store(path, clock=clock).position == [3, 4]


# ───────────────────────── carry-over ─────────────────────────

def test_unfinished_tasks_carry_over_to_next_day(path, clock):
    s = store(path, clock)
    s.add("done one", 1)
    s.add("open one", 2)
    s.toggle(s.tasks[0]["id"])
    clock.day = D(2026, 12, 17)
    assert s.ensure_today() is True
    assert [(t["title"], t["from"]) for t in s.tasks] == [("open one", "2026-12-16")]
    yesterday = s.data["days"]["2026-12-16"]
    assert yesterday[1]["moved"] is True and not yesterday[1]["done"]
    assert "moved" not in yesterday[0]


def test_carry_over_after_days_away_keeps_original_date(path, clock):
    s = store(path, clock)
    s.add("thesis")
    clock.day = D(2026, 12, 17)
    s.ensure_today()
    clock.day = D(2026, 12, 25)            # away for a week, nothing opened in between
    s.ensure_today()
    assert [(t["title"], t["from"]) for t in s.tasks] == [("thesis", "2026-12-16")]
    assert "2026-12-20" not in s.data["days"]


def test_carry_over_happens_once(path, clock):
    s = store(path, clock)
    s.add("x")
    clock.day = D(2026, 12, 17)
    s.ensure_today()
    assert s.ensure_today() is False       # second call the same day: nothing new
    assert len(s.tasks) == 1
    # reopening the app the same day doesn't duplicate either
    assert len(Store(path, clock=clock).tasks) == 1


def test_adding_a_task_first_thing_on_a_new_day_still_carries_over(path, clock):
    s = store(path, clock)
    s.add("open one")
    clock.day = D(2026, 12, 17)            # new day, but the widget has not checked yet
    s.add("new one")
    s.ensure_today()
    assert [t["title"] for t in s.tasks] == ["open one", "new one"]
    assert s.data["days"]["2026-12-16"][0]["moved"] is True


def test_clicking_yesterdays_row_on_a_new_day_still_carries_over(path, clock):
    s = store(path, clock)
    t = s.add("open one")
    clock.day = D(2026, 12, 17)            # the list on screen is still yesterday's
    assert s.toggle(t["id"]) is None
    s.ensure_today()
    assert [(t["title"], t["done"]) for t in s.tasks] == [("open one", False)]


def test_deleting_carried_task_today_does_not_bring_it_back(path, clock):
    s = store(path, clock)
    s.add("x")
    clock.day = D(2026, 12, 17)
    s.ensure_today()
    s.delete(s.tasks[0]["id"])
    clock.day = D(2026, 12, 18)
    s.ensure_today()
    assert s.tasks == []


# Switching to a time zone where it is already tomorrow starts the next day early;
# switching back returns to a day whose tasks have already moved on.

def days(s):
    return {k: [(t["title"], t["done"]) for t in ts] for k, ts in s.data["days"].items()}


def there_and_back(s, clock, ahead=D(2026, 12, 17), meanwhile=lambda: None):
    today = clock.day
    clock.day = ahead
    s.ensure_today()
    meanwhile()
    clock.day = today
    s.ensure_today()


def test_day_goes_back_then_changes_still_reach_the_next_day(path, clock):
    s = store(path, clock)
    a, b = s.add("finished later"), s.add("dropped later")
    s.add("renamed later")
    there_and_back(s, clock)
    s.toggle(a["id"])
    s.delete(b["id"])
    s.rename(s.tasks[1]["id"], "new name")
    s.add("added later")
    clock.day = D(2026, 12, 17)
    s.ensure_today()
    assert days(s) == {
        "2026-12-16": [("finished later", True), ("new name", False), ("added later", False)],
        "2026-12-17": [("new name", False), ("added later", False)]}
    assert s.day_stats(s.data["days"]["2026-12-16"]) == (1, 1, 2)
    assert all(t["from"] == "2026-12-16" for t in s.tasks)


def test_day_goes_back_and_forth_changes_nothing(path, clock):
    s = store(path, clock)
    s.add("x")
    before = json.dumps(s.data)
    for _ in range(3):
        there_and_back(s, clock)
        s = Store(path, clock=clock)       # also when the app restarts in between
        assert json.dumps(s.data) == before


def test_day_goes_back_keeps_what_was_done_while_ahead(path, clock):
    s = store(path, clock)
    for title in ("tick", "let go", "rename"):
        s.add(title)

    def meanwhile():
        tick, let_go, rename = s.tasks
        s.toggle(tick["id"])
        s.delete(let_go["id"])
        s.rename(rename["id"], "renamed")
        s.add("new")
    there_and_back(s, clock, meanwhile=meanwhile)
    assert [(t["title"], t["done"]) for t in s.tasks] == [
        ("tick", True), ("let go", False), ("renamed", False)]
    clock.day = D(2026, 12, 17)
    s.ensure_today()
    assert [t["title"] for t in s.tasks] == ["renamed", "new"]     # let go stays let go


def test_day_goes_back_to_a_day_that_was_skipped(path, clock):
    s = store(path, clock)
    s.add("open one")
    s.add("ticked ahead")
    clock.day = D(2026, 12, 17)            # the 17th starts without the widget…
    there_and_back(s, clock, ahead=D(2026, 12, 18),
                   meanwhile=lambda: s.toggle(s.tasks[1]["id"]))
    assert [(t["title"], t["from"]) for t in s.tasks] == [("open one", "2026-12-16")]
    # …and what was ticked on the 18th does not count as done on the 16th
    assert days(s)["2026-12-16"] == [("open one", False), ("ticked ahead", False)]
    clock.day = D(2026, 12, 18)
    s.ensure_today()
    assert [(t["title"], t["done"]) for t in s.tasks] == [("open one", False), ("ticked ahead", True)]


def test_day_goes_back_and_the_next_day_is_skipped(path, clock):
    s = store(path, clock)
    there_and_back(s, clock, meanwhile=lambda: s.add("added ahead"))
    s.add("added later")
    clock.day = D(2026, 12, 18)            # the widget did not run on the 17th
    s.ensure_today()
    assert [(t["title"], t["from"]) for t in s.tasks] == [
        ("added later", "2026-12-16"), ("added ahead", "2026-12-17")]


def test_system_clock_far_ahead_for_a_moment_loses_nothing(path, clock):
    s = store(path, clock)
    s.add("x")
    there_and_back(s, clock, ahead=D(2031, 1, 1))
    clock.day = D(2026, 12, 17)
    s.ensure_today()
    assert [t["title"] for t in s.tasks] == ["x"]


def test_system_clock_far_back_leaves_history_alone(path, clock):
    s = store(path, clock)
    s.add("x")
    for day in (17, 18, 19):
        clock.day = D(2026, 12, day)
        s.ensure_today()
    before = {k: list(map(dict, ts)) for k, ts in s.data["days"].items()}
    clock.day = D(2026, 12, 16)
    s.ensure_today()
    clock.day = D(2026, 12, 19)
    s.ensure_today()
    assert s.data["days"] == before


def test_next_day_already_started_in_an_older_version(path, clock):
    """Files written before copies knew where they came from: nothing new gets lost."""
    write(path, {"days": {
        "2026-12-16": [{"id": "a", "title": "x", "prio": 1, "done": False, "moved": True}],
        "2026-12-17": [{"id": "b", "title": "x", "prio": 1, "done": False, "from": "2026-12-16"}]}})
    s = store(path, clock)
    s.add("added later")
    clock.day = D(2026, 12, 17)
    s.ensure_today()
    assert [t["title"] for t in s.tasks] == ["added later", "x"]


def test_clock_going_backwards_does_not_carry_from_the_future(path, clock):
    s = store(path, clock)
    s.add("future task")
    clock.day = D(2026, 12, 10)            # system clock set back
    assert s.ensure_today() is True
    assert s.tasks == []


def test_new_year(path):
    clock = Clock(D(2026, 12, 31))
    s = store(path, clock)
    s.add("x")
    clock.day = D(2027, 1, 1)
    s.ensure_today()
    assert s.tasks[0]["from"] == "2026-12-31"


def test_first_day_ever_has_nothing_to_carry(path, clock):
    s = Store(path, clock=clock)
    assert s.ensure_today() is True
    assert s.tasks == []


# ───────────────────────── edits ─────────────────────────

def test_add_rejects_empty_and_fixes_priority(path, clock):
    s = store(path, clock)
    assert s.add("") is None
    assert s.add("   ") is None
    assert s.add(None) is None
    assert s.add("x", prio=42)["prio"] == 2
    assert len(s.tasks) == 1


def test_operations_on_unknown_ids_do_nothing(path, clock):
    s = store(path, clock)
    s.add("x")
    before = json.dumps(s.data)
    assert s.toggle("nope") is None
    assert s.rename("nope", "y") is None
    assert s.cycle_prio("nope") is None
    assert s.delete("nope") is None
    assert s.move("nope", s.tasks[0]["id"]) is False
    assert json.dumps(s.data) == before


def test_rename_ignores_blank(path, clock):
    s = store(path, clock)
    t = s.add("keep me")
    s.rename(t["id"], "   ")
    assert t["title"] == "keep me"
    s.rename(t["id"], "  new name ")
    assert t["title"] == "new name"


def test_set_priority(path, clock):
    s = store(path, clock)
    t = s.add("a")
    assert s.set_prio(t["id"], 1)["prio"] == 1 and store(path, clock).tasks[0]["prio"] == 1
    for bad in (0, 4, True, "1", None):
        assert s.set_prio(t["id"], bad) is None
    assert s.set_prio("nope", 1) is None and s.tasks[0]["prio"] == 1


def test_cycle_priority_wraps(path, clock):
    s = store(path, clock)
    t = s.add("x", 1)
    assert [s.cycle_prio(t["id"])["prio"] for _ in range(4)] == [2, 3, 1, 2]


def test_toggle_twice_is_undo(path, clock):
    s = store(path, clock)
    t = s.add("x")
    s.toggle(t["id"])
    s.toggle(t["id"])
    assert t["done"] is False


def test_order_open_first_then_priority_then_manual(path, clock):
    s = store(path, clock)
    s.add("low", 3)
    high_a = s.add("high a", 1)
    s.add("med", 2)
    s.add("high b", 1)
    # same priority keeps the order they were added in
    assert [t["title"] for t in s.ordered()] == ["high a", "high b", "med", "low"]
    s.toggle(high_a["id"])
    assert [t["title"] for t in s.ordered()] == ["high b", "med", "low", "high a"]


def test_drag_drop_moves_and_adopts_priority(path, clock):
    s = store(path, clock)
    a = s.add("a", 1)
    b = s.add("b", 1)
    c = s.add("c", 3)
    assert s.move(c["id"], a["id"], before=True)
    assert c["prio"] == 1
    assert [t["title"] for t in s.ordered()] == ["c", "a", "b"]
    assert s.move(c["id"], b["id"], before=False)
    assert [t["title"] for t in s.ordered()] == ["a", "b", "c"]


def test_drag_drop_refuses_done_tasks_and_self(path, clock):
    s = store(path, clock)
    a = s.add("a")
    b = s.add("b")
    s.toggle(b["id"])
    assert s.move(a["id"], a["id"]) is False
    assert s.move(a["id"], b["id"]) is False
    assert s.move(b["id"], a["id"]) is False


# ───────────────────────── streak & progress ─────────────────────────

def plan(s, clock, day, *done_flags):
    clock.day = day
    s.ensure_today()
    for t in list(s.tasks):
        s.delete(t["id"])                 # ignore carried tasks for these scenarios
    for i, done in enumerate(done_flags):
        t = s.add(f"t{i}")
        if done:
            s.toggle(t["id"])


def test_streak_counts_finished_days(path, clock):
    s = Store(path, clock=clock)
    plan(s, clock, D(2026, 12, 13), True)
    plan(s, clock, D(2026, 12, 14), True, True)
    plan(s, clock, D(2026, 12, 15), True)
    plan(s, clock, D(2026, 12, 16), False)
    assert s.streak() == 3                 # unfinished today doesn't break it
    s.toggle(s.tasks[0]["id"])
    assert s.streak() == 4                 # finished today counts


def test_streak_broken_by_unfinished_day(path, clock):
    s = Store(path, clock=clock)
    plan(s, clock, D(2026, 12, 14), True)
    plan(s, clock, D(2026, 12, 15), True, False)
    plan(s, clock, D(2026, 12, 16), True)
    assert s.streak() == 1


def test_streak_broken_by_empty_or_missing_day(path, clock):
    s = Store(path, clock=clock)
    plan(s, clock, D(2026, 12, 13), True)
    plan(s, clock, D(2026, 12, 14))        # opened, planned nothing
    plan(s, clock, D(2026, 12, 15), True)
    plan(s, clock, D(2026, 12, 16), True)
    assert s.streak() == 2


def test_streak_zero_cases(path, clock):
    s = store(path, clock)
    assert s.streak() == 0                 # nothing at all
    s.add("x")
    assert s.streak() == 0                 # today open, no past


def test_streak_across_new_year(path):
    clock = Clock(D(2026, 12, 31))
    s = Store(path, clock=clock)
    plan(s, clock, D(2026, 12, 31), True)
    plan(s, clock, D(2027, 1, 1), True)
    assert s.streak() == 2


def test_progress(path, clock):
    s = store(path, clock)
    assert s.progress() == (0, 0)
    a = s.add("a")
    s.add("b")
    s.toggle(a["id"])
    assert s.progress() == (1, 2)


def test_history_newest_first_and_skips_empty_days(path, clock):
    s = Store(path, clock=clock)
    plan(s, clock, D(2026, 12, 14), True)
    plan(s, clock, D(2026, 12, 15))
    plan(s, clock, D(2026, 12, 16), False)
    assert [k for k, _ in s.history()] == ["2026-12-16", "2026-12-14"]


# ───────────────────────── settings ─────────────────────────

from parasang.timer.store import DEFAULT_SETTINGS, clean_settings, zone  # noqa: E402


def test_default_settings(path):
    assert Store(path).settings == DEFAULT_SETTINGS


@pytest.mark.parametrize("key, good, bad", [
    ("theme", "desert", 42),
    ("size", "l", "xl"),
    ("anim", False, "no"),
    ("anim", True, 1),             # 1 is not a boolean
    ("pixel", 4, 5),
    ("pixel", 2, True),            # True == 1 in Python; must still be refused
    ("tz", "Asia/Tokyo", "Mars/Olympus_Mons"),
    ("tz", "", None),
    ("updates", False, "no"),
    ("updates", True, 1),          # 1 is not a boolean
    ("tray", False, 0),
])
def test_set_validates(path, key, good, bad):
    s = Store(path)
    assert s.set(key, good) is True
    assert s.settings[key] == good
    assert s.set(key, bad) is False
    assert s.settings[key] == good            # unchanged after a bad value
    assert Store(path).settings[key] == good  # and it was saved


def test_unknown_setting_refused(path):
    assert Store(path).set("volume", 11) is False


def test_settings_survive_garbage(path):
    write(path, {"days": {}, "settings": {"size": "huge", "pixel": "3", "anim": "yes",
                                          "tz": 5, "theme": ""}})
    assert Store(path).settings == DEFAULT_SETTINGS


def test_settings_not_a_dict(path):
    write(path, {"days": {}, "settings": [1, 2]})
    assert Store(path).settings == DEFAULT_SETTINGS


def test_old_top_level_theme_is_migrated(path):
    write(path, {"days": {}, "theme": "nightshift"})
    assert Store(path).settings["theme"] == "nightshift"


def test_clean_settings_keeps_valid_values():
    assert clean_settings({"theme": "desert", "size": "s", "anim": False, "pixel": 2,
                           "tz": "Europe/Paris", "updates": False, "tray": False, "away": False,
                           "sounds": True, "mini": True, "minutes": 0}) == {
        "theme": "desert", "size": "s", "anim": False, "pixel": 2, "tz": "Europe/Paris",
        "updates": False, "tray": False, "away": False, "sounds": True, "mini": True, "minutes": 0}


@pytest.mark.parametrize("minutes", [-1, 601, True, "25", 2.5, None])
def test_an_odd_length_is_25_minutes(minutes):
    assert clean_settings({"minutes": minutes})["minutes"] == 25


def test_the_icon_in_the_bar_is_on_in_old_and_odd_files(path):
    for settings in ({"theme": "desert"}, {"tray": "no"}, {"tray": 0}, {"tray": None}):
        write(path, {"days": {}, "settings": settings})
        assert Store(path).settings["tray"] is True


def test_zone():
    assert zone("") is None
    assert zone("Not/AZone") is None
    assert zone("../../etc/passwd") is None
    assert zone("UTC") is not None


def test_time_zone_decides_what_today_is(path, monkeypatch):
    # 23:30 in London on 31 Dec is already 1 Jan in Tokyo and still 31 Dec in New York.
    real = dt.datetime

    class Frozen(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            moment = real(2026, 12, 31, 23, 30, tzinfo=zone("UTC"))
            return moment.astimezone(tz) if tz else moment.replace(tzinfo=None)
    monkeypatch.setattr(dt, "datetime", Frozen)
    s = Store(path)
    s.set("tz", "Asia/Tokyo")
    assert s.key == "2027-01-01"
    s.set("tz", "America/New_York")
    assert s.key == "2026-12-31"


def test_switching_time_zone_forward_creates_the_new_day(path, monkeypatch):
    s = Store(path, clock=Clock(D(2026, 12, 31)))
    s.ensure_today()
    s.add("x")
    s._clock = Clock(D(2027, 1, 1))          # what a zone change ahead of midnight does
    assert s.ensure_today() is True
    assert [t["title"] for t in s.tasks] == ["x"]  # carried over, not lost


# ───────────────────────── update checks ─────────────────────────

def test_updates_are_on_by_default(path):
    assert Store(path).settings["updates"] is True
    assert Store(path).last_update_check is None


def test_old_file_without_update_fields_loads(path):
    write(path, {"days": {"2026-12-15": [{"id": "a", "title": "x", "prio": 1, "done": True}]},
                 "pos": [10, 20], "settings": {"theme": "nightshift", "anim": False}})
    s = Store(path)
    assert s.settings["updates"] is True
    assert s.settings["theme"] == "nightshift" and s.settings["anim"] is False
    assert s.last_update_check is None
    assert s.data["days"]["2026-12-15"][0]["title"] == "x"


@pytest.mark.parametrize("value", ["yes", 1, 0, None, [], {}])
def test_updates_setting_of_the_wrong_type_falls_back_to_on(path, value):
    write(path, {"days": {}, "settings": {"updates": value}})
    assert Store(path).settings["updates"] is True


def test_updates_off_is_kept(path):
    s = Store(path)
    assert s.set("updates", False) is True
    assert Store(path).settings["updates"] is False


def test_note_update_check_round_trip(path):
    s = Store(path)
    when = dt.datetime(2026, 12, 19, 9, 30, tzinfo=dt.timezone.utc)
    assert s.note_update_check(when) is True
    assert Store(path).last_update_check == "2026-12-19T09:30:00+00:00"


@pytest.mark.parametrize("when", [dt.datetime(2026, 12, 19, 9, 30), "2026-12-19T09:30:00+00:00",
                                  None, 5, dt.date(2026, 12, 19)])
def test_note_update_check_refuses_bad_values(path, when):
    s = Store(path)
    assert s.note_update_check(when) is False
    assert s.last_update_check is None
    assert not os.path.exists(path)          # nothing was saved


@pytest.mark.parametrize("value", ["yesterday", "2026-12-19", "2026-12-19T09:30:00", 5, True,
                                   None, [], "2026-13-40T00:00:00+00:00", "x" * 100])
def test_bad_last_update_check_is_dropped(path, value):
    write(path, {"days": {}, "last_update_check": value})
    s = Store(path)
    assert s.last_update_check is None
    s.save()                                 # and saving does not write the bad value back
    with open(path, encoding="utf-8") as f:
        assert "last_update_check" not in json.load(f)


def test_last_update_check_in_another_zone_loads(path):
    write(path, {"days": {}, "last_update_check": "2026-12-19T10:30:00+01:00"})
    assert Store(path).last_update_check == "2026-12-19T10:30:00+01:00"


# ───────────────────────── stale carry-overs ─────────────────────────

def test_carried_days_and_stale(path, clock):
    s = store(path, clock)
    s.add("post on reddit")
    for day, expect_days, expect_stale in ((17, 1, False), (18, 2, False),
                                           (19, 3, True), (24, 8, True)):
        clock.day = D(2026, 12, day)
        s.ensure_today()
        t = s.tasks[0]
        assert s.carried_days(t) == expect_days
        assert s.is_stale(t) is expect_stale


def test_fresh_and_done_tasks_are_never_stale(path, clock):
    s = store(path, clock)
    t = s.add("today's task")
    assert s.carried_days(t) == 0 and not s.is_stale(t)
    t["from"] = "2026-12-01"
    t["done"] = True
    assert not s.is_stale(t)


def test_carried_days_survives_a_bad_date(path, clock):
    s = store(path, clock)
    t = s.add("x")
    t["from"] = "not a date"
    assert s.carried_days(t) == 0


def test_letting_go_of_a_stale_task_keeps_it_in_history(path, clock):
    s = store(path, clock)
    s.add("post on reddit")
    clock.day = D(2026, 12, 20)
    s.ensure_today()
    s.delete(s.tasks[0]["id"])
    clock.day = D(2026, 12, 21)
    s.ensure_today()
    assert s.tasks == []
    assert s.data["days"]["2026-12-16"][0]["title"] == "post on reddit"


# ───────────────────────── history counts ─────────────────────────

def test_rolled_over_task_counts_once(path, clock):
    # the bug from the screenshot: one task, finished the day after, showed "1 of 2"
    s = store(path, clock)
    s.add("Post on reddit")
    clock.day = D(2026, 12, 17)
    s.ensure_today()
    s.toggle(s.tasks[0]["id"])
    assert s.totals() == (1, 1, 2)
    assert s.day_stats(s.data["days"]["2026-12-16"]) == (0, 0, 1)
    assert s.day_stats(s.tasks) == (1, 1, 0)


def test_task_rolling_for_days_then_dropped(path, clock):
    s = store(path, clock)
    s.add("thesis")
    s.add("done today")
    s.toggle(s.tasks[1]["id"])
    for day in (17, 18, 19):
        clock.day = D(2026, 12, day)
        s.ensure_today()
    s.delete(s.tasks[0]["id"])              # let go on the 19th
    assert s.totals() == (1, 1, 3)          # 16th-18th listed; the 19th ended empty
    assert s.day_stats(s.data["days"]["2026-12-16"]) == (1, 1, 1)


def test_day_stats_empty():
    assert Store.day_stats([]) == (0, 0, 0)


# ── private files ──

@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes")
def test_a_new_data_file_is_private(tmp_path):
    path = tmp_path / "day-widget" / "data.json"
    old = os.umask(0o002)                          # Ubuntu's default: group may write
    try:
        Store(str(path), clock=lambda: dt.date(2026, 12, 29)).add("secret plan")
    finally:
        os.umask(old)
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes")
def test_an_old_readable_data_file_becomes_private_when_day_starts(tmp_path):
    folder = tmp_path / "day-widget"
    folder.mkdir()
    folder.chmod(0o775)
    path = folder / "data.json"
    path.write_text('{"days": {}}')
    path.chmod(0o664)
    Store(str(path))
    assert path.stat().st_mode & 0o777 == 0o600
    assert folder.stat().st_mode & 0o777 == 0o700


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes")
def test_a_folder_that_is_not_days_own_keeps_its_mode(tmp_path):
    folder = tmp_path / "Documents"
    folder.mkdir()
    folder.chmod(0o755)
    Store(str(folder / "data.json")).add("a")
    assert folder.stat().st_mode & 0o777 == 0o755


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes")
def test_a_readable_temp_file_left_by_a_crash_does_not_leak(tmp_path):
    path = tmp_path / "data.json"
    tmp = tmp_path / "data.json.tmp"
    tmp.write_text("old")
    tmp.chmod(0o666)
    Store(str(path)).add("a")
    assert path.stat().st_mode & 0o777 == 0o600


def test_roots_follow_a_task_through_the_days_it_rolls_over(tmp_path):
    day = [dt.date(2026, 12, 27)]
    store = Store(str(tmp_path / "data.json"), clock=lambda: day[0])
    first = store.add("write the report")["id"]
    for _ in range(2):
        day[0] += dt.timedelta(days=1)
        store.ensure_today()
    copy = store.tasks[0]["id"]
    other = store.add("new today")["id"]
    assert copy != first
    assert store.roots()[copy] == store.roots()[first] == first
    assert store.roots()[other] == other


# ── for sync ──

def test_deleted_tasks_are_written_down_once_somebody_asks(tmp_path):
    day = [dt.date(2026, 12, 28)]
    s = Store(str(tmp_path / "d.json"), clock=lambda: day[0])
    s.delete(s.add("a")["id"])
    assert "gone" not in s.data
    s.data["gone"] = []
    b, c = s.add("b"), s.add("c")
    s.delete(b["id"])
    day[0] += dt.timedelta(days=1)
    s.delete(s.tasks[0]["id"])                           # yesterday's copy of c is still there
    assert Store(s.path).data["gone"] == [b["id"]] and s.roots()[c["id"]] == c["id"]


def test_odd_notes_of_deleted_tasks_are_dropped(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"days": {}, "gone": ["a", 5, None, "", "x" * 65]}))
    assert Store(str(p)).data["gone"] == ["a"]
    p.write_text(json.dumps({"days": {}, "gone": "a"}))
    assert "gone" not in Store(str(p)).data


def test_somebody_can_listen_to_saves(tmp_path):
    s, saves = Store(str(tmp_path / "d.json")), []
    s.on_save = lambda: saves.append(1)
    s.add("a")
    assert saves


def test_ids_are_long_enough_for_several_computers(tmp_path):
    assert len(Store(str(tmp_path / "d.json")).add("a")["id"]) == 16


# ── the daily goal, and fields of a newer Day ──

def test_the_goal_has_a_default_and_is_checked(path, clock):
    s = Store(path, clock=clock)
    assert s.goal == s.goal_on(clock()) == 120 and "goals" not in s.data
    for wrong in (0, -5, 1441, 2.5, "60", True, None):
        assert s.set_goal(wrong) is False
    assert s.set_goal(45) is True and Store(path, clock=clock).goal == 45


def test_a_new_goal_takes_nothing_from_the_days_before(tmp_path):
    day = [dt.date(2026, 12, 28)]
    s = Store(str(tmp_path / "data.json"), clock=lambda: day[0])
    s.set_goal(60)
    day[0] += dt.timedelta(days=2)
    s.set_goal(180)
    s.set_goal(200)
    assert s.goal == 200 and len(s.data["goals"]) == 2
    asked = [s.goal_on(dt.date(2026, 12, d)) for d in (27, 28, 29, 30, 31)]
    assert asked == [120, 60, 60, 60, 200]          # the 30th began with 60: that was enough
    day[0] = dt.date(2026, 12, 29)                  # the clock goes back
    s.set_goal(90)
    assert s.goal == 90 and [g[0] for g in s.data["goals"]] == ["2026-12-28", "2026-12-29"]


@pytest.mark.parametrize("goals", [5, "x", [], [5], [["2026-12-29", 60]], [["no day", 60, 60]],
                                   [["2026-12-29", 0, 0]], [["2026-12-29", True, 60]], [[None, 60, 60]]])
def test_a_damaged_goal_is_the_default(path, clock, goals):
    write(path, {"days": {}, "goals": goals, "rare": "x"})
    s = Store(path, clock=clock)
    assert s.goal == 120 and "goals" not in s.data and "rare" not in s.data


def test_fields_of_a_newer_day_stay(path, clock):
    task = {"id": "a", "title": "call", "prio": 1, "done": False, "colour": {"r": 1}}
    write(path, {"days": {clock().isoformat(): [task]}, "settings": {"sound": "oud"}, "camels": [1, 2]})
    s = Store(path, clock=clock)
    s.toggle("a")
    s.set("size", "l")
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    assert raw["camels"] == [1, 2] and raw["settings"]["sound"] == "oud" and raw["settings"]["size"] == "l"
    assert raw["days"][clock().isoformat()][0]["colour"] == {"r": 1}


def test_what_was_shown_once_is_remembered(path, clock):
    s = Store(path, clock=clock)
    assert s.seen("goal") is None
    s.note_seen("goal", "2026-12-29")
    s.note_seen("place", 3)
    s.note_seen("tasks")
    s = Store(path, clock=clock)
    assert (s.seen("goal"), s.seen("place"), s.seen("tasks")) == ("2026-12-29", 3, True)


@pytest.mark.parametrize("seen", [5, [], {"goal": 5, "place": "3", "tasks": 1}, {"goal": "soon", "place": 0}])
def test_odd_notes_are_forgotten(path, clock, seen):
    write(path, {"days": {}, "seen": seen})
    assert "seen" not in Store(path, clock=clock).data
