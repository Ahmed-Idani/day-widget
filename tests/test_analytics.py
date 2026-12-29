"""Counting time (day/analytics.py) and the TIME page (day/tracking.py). No screen."""
import datetime as dt
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from day import analytics as an  # noqa: E402
from day import tracking as tr  # noqa: E402
from day.timelog import Entry, TimeLog  # noqa: E402
from day_core import Store  # noqa: E402

UTC = dt.timezone.utc
TODAY = dt.date(2026, 12, 29)                      # a Tuesday
NOW = dt.datetime(2026, 12, 29, 18, 0, tzinfo=UTC)


def at(days_ago, hour, minute=0):
    return dt.datetime.combine(TODAY - dt.timedelta(days=days_ago), dt.time(hour, minute), UTC)


def entry(days_ago, hour, minutes, title="write", task=None):
    e = Entry(f"{days_ago}-{hour}-{title}", title, task, at(days_ago, hour), int(minutes * 60))
    return e


@pytest.fixture
def world(tmp_path):
    """A store and a log with clocks that stand still, both counting in UTC."""
    store = Store(str(tmp_path / "data.json"), clock=lambda: TODAY)
    store.settings["tz"] = "UTC"
    log = TimeLog(str(tmp_path / "time.json"), now=lambda: NOW, mono=lambda: 0.0)
    return store, log


def fill(log, entries):
    for e in entries:
        assert log.add(e.title, e.start, e.secs, e.task)


# ── pieces ──

def test_an_entry_over_midnight_counts_for_both_days():
    parts = an.pieces([entry(1, 23, 90)], UTC)
    assert [(p.day.day, p.secs) for p in parts] == [(28, 3600), (29, 1800)]


def test_pieces_follow_the_chosen_time_zone():
    from zoneinfo import ZoneInfo
    parts = an.pieces([entry(0, 23, 30)], ZoneInfo("Asia/Tokyo"))
    assert [p.day for p in parts] == [dt.date(2026, 12, 30)]


@pytest.mark.parametrize("zone, start", [
    ("Europe/Paris", dt.datetime(2027, 3, 28, 0, 30, tzinfo=UTC)),       # 2:00 becomes 3:00
    ("Europe/Paris", dt.datetime(2026, 10, 24, 21, 30, tzinfo=UTC)),     # 3:00 becomes 2:00
    ("America/Havana", dt.datetime(2027, 3, 14, 3, 30, tzinfo=UTC)),     # there is no midnight
    ("America/Havana", dt.datetime(2026, 11, 1, 2, 30, tzinfo=UTC))])
def test_pieces_lose_no_time_when_the_clocks_change(zone, start):
    from zoneinfo import ZoneInfo
    parts = an.pieces([Entry("e", "x", None, start, 5 * 3600)], ZoneInfo(zone))
    assert sum(p.secs for p in parts) == 5 * 3600
    assert len({p.day for p in parts}) == len(parts) <= 2


def test_every_sum_agrees():
    entries = [entry(d, h, 50, f"t{d % 3}") for d in range(9) for h in (8, 13, 23)]
    parts = an.pieces(entries, UTC)
    whole = 9 * 3 * 50 * 60
    assert an.total(parts) == sum(s for _n, s in an.per_name(parts)) == whole
    assert sum(s for _d, s in an.per_day(parts, TODAY - dt.timedelta(days=20), TODAY)) == whole


def test_empty_days_are_there_too():
    days = an.per_day(an.pieces([entry(2, 9, 60)], UTC), TODAY - dt.timedelta(days=3), TODAY)
    assert [s for _d, s in days] == [0, 3600, 0, 0]


def test_no_minute_counts_twice():
    entries = [entry(0, 9, 60, "a"), entry(0, 9, 60, "b"),
               Entry("c", "c", None, at(0, 9, 30), 3600), entry(0, 12, 10, "d")]
    assert [(e.start, e.secs) for e in an.merged(entries)] == [(at(0, 9), 5400), (at(0, 12), 600)]
    inside = [entry(0, 9, 60, "long"), Entry("s", "short", None, at(0, 9, 10), 60)]
    assert [e.secs for e in an.merged(inside)] == [3600] and an.merged([]) == []


def test_the_same_work_is_one_name():
    parts = an.pieces([entry(1, 9, 20, "emails"), entry(0, 9, 10, "Emails"), entry(0, 11, 5, "x")], UTC)
    assert an.per_name(parts) == [("Emails", 1800), ("x", 300)]


# ── what the user does ──

@pytest.mark.parametrize("text, on, title, prio", [
    ("call", False, "call", 2), ("call", True, "call", 1), ("! call", False, "call", 1),
    ("call !!!", False, "call", 1), ("!! call", False, "call", 1), ("wow!!!", False, "wow!!!", 2),
    ("report ~30m #uni", False, "report ~30m #uni", 2)])
def test_adding_a_task(world, text, on, title, prio):
    task = tr.add_task(world[0], text, on)
    assert (task["title"], task["prio"]) == (title, prio)


@pytest.mark.parametrize("text", ["", "  ", None, "!!!", "!"])
def test_nothing_is_no_task(world, text):
    assert tr.add_task(world[0], text) is None and world[0].tasks == []


def test_one_thing_at_a_time(world):
    """While something runs, nothing else can be started: not a task, a new name or an old entry."""
    store, log = world
    a, b = store.add("a"), store.add("b")
    old = log.add("old", at(0, 9), 600)
    assert tr.toggle_task(store, log, a["id"]) is True
    assert not tr.toggle_task(store, log, b["id"])
    assert not tr.start_entry(store, log, "c") and not tr.again(log, old.id)
    assert log.running["title"] == "a" and log.entries == [old]
    assert tr.toggle_task(store, log, a["id"]) is False and log.running is None
    assert tr.again(log, old.id) and log.running["title"] == "old"


def test_the_line_starts_and_finds_tasks(world):
    store, log = world
    task = store.add("Call Mum")
    assert not tr.start_entry(store, log, "  ") and log.running is None
    assert tr.start_entry(store, log, "call  mum") and log.is_running(task["id"])
    assert log.running["title"] == "Call Mum"
    log.pause()
    assert tr.start_entry(store, log, "report 9:00-10:30") and log.running["task"] is None
    assert log.running["title"] == "report 9:00-10:30"          # only a name


def test_a_task_that_runs_has_one_name(world):
    """It was changed for the timer only, and came back when the list was read again."""
    store, log = world
    task = store.add("Lab report")
    tr.toggle_task(store, log, task["id"])
    for name in ("Lab report #uni", "Physics"):
        assert tr.rename_running(store, log, name) and tr.follow(store, log) is False
        assert log.running["title"] == store.tasks[0]["title"] == name
        assert log.is_running(task["id"])
    assert not tr.rename_running(store, log, "  ") and store.tasks[0]["title"] == "Physics"
    log.pause()
    assert not tr.rename_running(store, log, "x")
    log.start("free")
    assert tr.rename_running(store, log, "freer") and store.tasks[0]["title"] == "Physics"


def test_deleting_a_task_keeps_the_time_under_its_name(world):
    store, log = world
    task = store.add("call mum")
    tr.toggle_task(store, log, task["id"])
    log.running["secs"] = 600.0
    store.delete(task["id"])
    assert tr.follow(store, log) is True
    row = tr.time_view(store, log).rows[0]
    assert (row.title, row.length) == ("call mum", "10m") and log.entries[0].task is None


def test_time_stays_together_while_a_task_rolls_over(tmp_path):
    day = [TODAY]
    store = Store(str(tmp_path / "data.json"), clock=lambda: day[0])
    log = TimeLog(str(tmp_path / "time.json"), now=lambda: NOW, mono=lambda: 0.0)
    task = store.add("long one")
    tr.toggle_task(store, log, task["id"])
    day[0] += dt.timedelta(days=1)                      # midnight, the timer runs on
    store.ensure_today()
    copy = store.tasks[0]["id"]
    assert copy != task["id"] and tr.follow(store, log) is False
    assert log.is_running(store.roots()[copy])
    store.toggle(copy)
    tr.follow(store, log)
    assert log.running is None


def test_editing_an_entry(world):
    store, log = world
    e = log.add("report", at(0, 9), 5430)               # 9:00:00 to 10:30:30
    assert tr.edit_entry(store, log, e.id, "report 2", "9:00-10:30") == ""
    assert log.entries[0].secs == 5430                  # untouched times keep their seconds
    assert tr.edit_entry(store, log, e.id, "report", "8:30 - 9") == ""
    assert (log.entries[0].start, log.entries[0].secs) == (at(0, 8, 30), 1800)
    for times, wrong in (("soon", tr.NO_TIMES), ("10:00-9:00", tr.BACKWARDS),
                         ("9:00-9:00", tr.BACKWARDS), ("17:00-19:00", tr.FUTURE),
                         ("9:00-23:30", tr.FUTURE)):
        assert tr.edit_entry(store, log, e.id, "report", times) == wrong
    assert tr.edit_entry(store, log, e.id, " ", "8:30-9:00") == tr.NO_NAME
    assert tr.edit_entry(store, log, "nope", "a", "8:30-9:00") != ""
    assert log.entries[0].secs == 1800


def test_an_entry_may_end_after_midnight(world):
    store, log = world
    e = log.add("late", at(1, 22), 600)
    assert tr.edit_entry(store, log, e.id, "late", "23:00-1:00") == ""
    assert (log.entries[0].start, log.entries[0].secs) == (at(1, 23), 7200)
    assert tr.edit_entry(store, log, e.id, "late", "10:00-9:00") == tr.BACKWARDS    # not 23 hours


# ── the TIME page ──

def test_nothing_yet(world):
    view = tr.time_view(*world)
    assert (view.total, view.bars, view.rows, view.names) == ("0m", (), (), ())
    assert not view.older and not view.newer and view.running == ""


def test_what_runs_counts(world):
    store, log = world
    log.start("read")
    view = tr.time_view(store, log)
    assert view.total == view.elapsed == "<1m"          # not "0m" next to a running timer
    log.running["secs"] = 1200.0
    view = tr.time_view(store, log)
    assert (view.running, view.total, view.rows) == ("read", "20m", ())
    assert view.names[0].title == "read" and len(view.bars) == 7


def test_a_day_and_its_seven_days(world):
    store, log = world
    fill(log, [entry(1, 9, 60, "a"), entry(0, 9, 30, "b"), entry(0, 11, 15, "c"), entry(9, 9, 5, "z")])
    view = tr.time_view(store, log)
    assert view.total == "45m" and [r.title for r in view.rows] == ["c", "b"]
    assert (view.day_name, view.week_name, view.picked) == ("Today", "7 days", 6)
    assert [b.secs for b in view.bars] == [0, 0, 0, 0, 0, 3600, 2700]
    assert view.bars[6].label == "TUE" and view.bars[6].tip == "Tue 29 Dec: 45m"
    assert view.older and not view.newer
    view = tr.time_view(store, log, week=True)
    assert view.total == "1h 45m" and view.picked == -1
    assert [(n.title, n.length, n.frac) for n in view.names] == \
        [("a", "1h 00m", 1), ("b", "30m", 0.5), ("c", "15m", 0.25)]
    view = tr.time_view(store, log, TODAY - dt.timedelta(days=9))
    assert (view.total, view.day_name, view.week_name) == ("5m", "Sun 20 Dec", "16 - 22 Dec")
    assert view.newer and not view.older and view.picked == 4
    assert tr.time_view(store, log, TODAY + dt.timedelta(days=3)).day_name == "Today"


def test_the_seven_days_over_a_new_year(tmp_path):
    store = Store(str(tmp_path / "data.json"), clock=lambda: dt.date(2027, 1, 10))
    log = TimeLog(str(tmp_path / "time.json"), now=lambda: NOW + dt.timedelta(days=12))
    view = tr.time_view(store, log, dt.date(2027, 1, 2))
    assert view.week_name == "28 Dec - 3 Jan" and view.newer


def test_overlapping_entries_do_not_make_a_day_longer(world):
    store, log = world
    fill(log, [entry(0, 9, 60, "a"), entry(0, 9, 60, "b")])
    view = tr.time_view(store, log)
    assert view.total == "1h 00m" and view.bars[6].secs == 3600 and len(view.rows) == 2


def test_finished_tasks_are_on_their_day(world):
    store, log = world
    day = (TODAY - dt.timedelta(days=1)).isoformat()
    store.data["days"][day] = [
        {"id": "a", "title": "call", "prio": 2, "done": True}, {"id": "b", "title": "read", "prio": 2, "done": True},
        {"id": "c", "title": "gym", "prio": 2, "done": False, "moved": True},
        {"id": "d", "title": "Mail", "prio": 2, "done": True}]
    fill(log, [entry(1, 9, 30, "read", "b"), entry(1, 12, 30, "mail")])
    view = tr.time_view(store, log, TODAY - dt.timedelta(days=1))
    assert [(r.title, r.times) for r in view.rows] == \
        [("mail", "12:00-12:30"), ("read", "9:00-9:30 · done"), ("call", "")]


def test_only_tasks_and_no_timer(world):
    store, log = world
    store.toggle(store.add("walk")["id"])
    view = tr.time_view(store, log)
    assert view.total == "0m" and [r.title for r in view.rows] == ["walk"] and len(view.bars) == 7


def test_five_years_of_entries_are_quick(world):
    import time
    store, log = world
    log.entries = [entry(d, h, 50, f"t{h}") for d in range(1825, -1, -1) for h in range(8, 16)]
    start = time.perf_counter()
    tr.time_view(store, log, week=True)
    assert time.perf_counter() - start < 2


# ── the chart ──

def test_weekdays_never_touch():
    from day import charts
    week = ["MON", "TUE", "WED"]
    assert charts.fit_labels(week, 60) == week
    assert charts.fit_labels(week, 32) == ["MO", "TU", "WE"]
    assert charts.fit_labels(week, 5) == ["M", "T", "W"] and charts.fit_labels([], 9) == []
