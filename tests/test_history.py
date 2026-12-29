"""Tests for day/history.py: what the HISTORY page shows (no UI, no display)."""
import datetime as dt
import json
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from day.history import DAYS_SHOWN, EMPTY, MOVED, OTHER_WORK, history_view  # noqa: E402
from day.timelog import TimeLog  # noqa: E402
from day_core import Store  # noqa: E402

UTC = dt.timezone.utc
TODAY = dt.date(2026, 12, 19)


def task(title, prio=2, done=False, **kw):
    return {"id": title, "title": title, "prio": prio, "done": done, **kw}


def entry(start, minutes, task=None, title="x"):
    return {"id": f"{start}{task}", "title": title, "task": task, "secs": minutes * 60,
            "start": start if "+" in start else start + "+00:00"}


class World:
    """A store and a time log in UTC, and the day it is."""

    def __init__(self, folder, days, entries, today, tz):
        self.today = today
        (folder / "data.json").write_text(json.dumps(
            {"days": days, "settings": {"tz": tz}}), encoding="utf-8")
        (folder / "time.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")
        self.store = Store(str(folder / "data.json"), clock=lambda: self.today)
        self.log = TimeLog(str(folder / "time.json"), now=lambda: dt.datetime(
            self.today.year, self.today.month, self.today.day, 23, tzinfo=UTC))

    def view(self, *args):
        return history_view(self.store, self.log, *args)


@pytest.fixture
def world(tmp_path):
    return lambda days=None, entries=(), today=TODAY, tz="UTC": World(
        tmp_path, days or {}, list(entries), today, tz)


def shown(day):
    return [(r.title, r.note) for r in day.rows]


def test_no_history(world):
    view = world().view()
    assert (view.summary, view.tracked, view.days, view.more, view.empty) == ("", "", (), "", EMPTY)


def test_days_newest_first_with_counts(world):
    view = world({"2026-12-19": [task("a", done=True), task("b")],
                  "2026-12-18": [task("c", done=True)],
                  "2026-12-14": [task("d", done=True)]}).view()
    assert view.summary == "3 of 4 tasks done · 3 days" and view.empty == view.more == ""
    assert [(d.name, d.count) for d in view.days] == [
        ("Today", "1/2"), ("Yesterday", "1/1"), ("Mon 14 Dec", "1/1")]


def test_one_of_each_is_not_a_plural(world):
    assert world({"2026-12-19": [task("a")]}).view().summary == "0 of 1 task done · 1 day"


def test_done_first_then_by_priority(world):
    day = world({"2026-12-18": [task("low", 3, True), task("open", 1, moved=True),
                                task("high", 1, True)]}).view().days[0]
    assert [(r.title, r.prio, r.state) for r in day.rows] == [
        ("high", 1, "done"), ("low", 3, "done"), ("open", 1, "moved")]


def test_without_a_tracker_nothing_speaks_of_time(world):
    view = world({"2026-12-18": [task("a", done=True)]}).view()
    assert view.tracked == view.days[0].time == view.days[0].rows[0].note == ""


def test_time_per_day_and_per_task(world):
    view = world({"2026-12-18": [task("a", done=True), task("b", done=True)]},
                 [entry("2026-12-18T09:00", 25, "a"), entry("2026-12-18T10:00", 40, "a"),
                  entry("2026-12-18T12:00", 15)]).view()
    assert (view.tracked, view.days[0].time) == ("1h 20m tracked", "1h 20m")
    assert shown(view.days[0]) == [("a", "1h 05m"), ("b", ""), (OTHER_WORK, "15m")]
    assert view.days[0].rows[-1].prio == 0


def test_a_day_without_tasks(world):
    """Not listed, unless time was tracked on it."""
    view = world({"2026-12-18": [], "2026-12-17": [task("a", done=True)]},
                 [entry("2026-12-16T09:00", 30)]).view()
    assert [d.key for d in view.days] == ["2026-12-17", "2026-12-16"]
    day = view.days[1]
    assert (day.count, day.time) == ("", "30m") and day.rows[0].state == "work"
    assert shown(day) == [(OTHER_WORK, "30m")]
    assert view.summary == "1 of 1 task done · 2 days"


def test_a_rolled_over_task_counts_once_and_its_time_adds_up(world):
    w = world(today=dt.date(2026, 12, 17))
    first = w.store.add("essay")["id"]
    for day in (17, 18, 19):
        w.today = dt.date(2026, 12, day)
        copy = w.store.tasks[0]
        assert w.store.roots()[copy["id"]] == first
        w.log.add("essay", dt.datetime(2026, 12, day, 9, tzinfo=UTC), day * 60, first)
    w.store.toggle(copy["id"])
    view = w.view()
    assert view.summary == "1 of 1 task done · 3 days" and view.tracked == "54m tracked"
    assert [(d.name, d.count, d.time) for d in view.days] == [
        ("Today", "1/1", "19m"), ("Yesterday", "0/1", "18m"),
        ("Thu 17 Dec", "0/1", "17m")]
    assert [shown(d) for d in view.days] == [
        [("essay", "19m")], [("essay", "18m")], [("essay", "17m")]]
    assert [d.rows[0].state for d in view.days] == ["done", "moved", "moved"]
    assert [d.rows[0].tip for d in view.days] == ["54m in all"] + 2 * [f"{MOVED}\n54m in all"]


def test_moved_without_time_and_next_to_finished_ones(world):
    day = world({"2026-12-18": [task("a", done=True), task("b", moved=True)]}).view().days[0]
    assert day.count == "1/2" and [(r.state, r.tip) for r in day.rows] == [("done", ""), ("moved", MOVED)]


def test_opening_it_on_a_new_day_runs_the_carry_over_first(world):
    view = world({"2026-12-18": [task("walk")]}).view()
    assert [(d.name, d.count) for d in view.days] == [("Today", "0/1"), ("Yesterday", "0/1")]


def test_time_on_a_task_that_is_not_on_that_day(world):
    """Work added for a day before the task was planned still counts for that day."""
    view = world({"2026-12-18": [task("a", done=True)], "2026-12-17": [task("b", done=True)]},
                 [entry("2026-12-17T09:00", 30, "a")]).view()
    assert shown(view.days[0]) == [("a", "")]
    assert shown(view.days[1]) == [("b", ""), (OTHER_WORK, "30m")]


def test_the_running_entry_counts(world):
    w = world({"2026-12-19": [task("a")]})
    w.log.start("a", "a")
    w.log.running["secs"] = 600.0
    assert w.view().days[0].time == "10m" and shown(w.view().days[0]) == [("a", "10m")]


@pytest.mark.parametrize("tz, times", [
    ("UTC", {"2026-12-18": "1h 00m"}),
    ("Asia/Tokyo", {"2026-12-19": "1h 00m"}),             # 07:30 the next morning
    ("Europe/Paris", {"2026-12-18": "30m", "2026-12-19": "30m"}),
])
def test_time_zones_decide_the_day(world, tz, times):
    view = world(entries=[entry("2026-12-18T22:30", 60)], tz=tz).view()
    assert {d.key: d.time for d in view.days} == times


def test_new_year(world):
    """Work through midnight belongs to both years; an older year is named."""
    view = world({"2027-01-01": [task("a", done=True)], "2026-12-31": [task("b", done=True)],
                  "2026-12-30": [task("c", done=True)], "2025-12-31": [task("d", done=True)]},
                 [entry("2026-12-31T23:30", 90)], today=dt.date(2027, 1, 1)).view()
    assert [(d.name, d.time) for d in view.days] == [
        ("Today", "1h 00m"), ("Yesterday", "30m"), ("30 Dec 2026", ""), ("31 Dec 2025", "")]


def test_a_year_is_shown_in_parts_and_quickly(world):
    days, entries = {}, []
    for ago in range(365):
        day = (TODAY - dt.timedelta(days=ago)).isoformat()
        days[day] = [task(f"{day}-{i}", i % 3 + 1, done=True) for i in range(8)]
        entries += [entry(f"{day}T{8 + i:02}:20", 50, f"{day}-{i}") for i in range(8)]
    w = world(days, entries, tz="")
    assert len(w.log.entries) == 8 * 365
    took = []
    for _ in range(3):
        begin = time.perf_counter()
        view = w.view()
        took.append(time.perf_counter() - begin)
    assert min(took) < 0.1
    assert len(view.days) == DAYS_SHOWN
    assert view.more == f"show more · {365 - DAYS_SHOWN} older days"
    assert view.summary == "2920 of 2920 tasks done · 365 days"
    assert w.view(364).more == "show more · 1 older day" and w.view(365).more == ""
    assert len(w.view(1000).days) == 365


def test_the_calendar(world):
    view = world({"2026-12-19": [task("a", done=True), task("b", done=True), task("c")],
                  "2026-12-14": [task("d", done=True)], "2026-12-13": [task("e", moved=True)]},
                 [entry("2026-12-12T09:00", 30)]).view()
    days = {d.key: d for d in view.calendar}
    assert dt.date.fromisoformat(view.calendar[0].key).weekday() == 0
    assert view.calendar[-1].key == "2026-12-19" and len(days) == len(view.calendar)
    assert [days[f"2026-12-{d}"].value for d in (19, 14, 13, 12, 11)] == [1, 0.5, 0, 0, 0]
    assert [days[f"2026-12-{d}"].happened for d in (19, 14, 13, 12, 11)] == [True] * 4 + [False]
    assert days["2026-12-19"].tip == "Today · 2 of 3 done"
    assert days["2026-12-13"].tip == "Sun 13 Dec · 0 of 1 done · 1 moved on"
    assert days["2026-12-12"].tip == "Sat 12 Dec · 30m" and days["2026-12-11"].tip == "Fri 11 Dec"
    assert days["2026-12-07"].month == "Dec" and days["2026-12-14"].month == ""
    assert world().view().calendar == ()
