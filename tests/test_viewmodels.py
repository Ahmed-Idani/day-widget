"""Tests for day/viewmodels.py: what the today page shows (no UI, no display)."""
import datetime as dt
import json
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
import themes  # noqa: E402
from day.viewmodels import (PRIO_MARK, TaskRowView, carried_text, next_prio_hint,  # noqa: E402
                            ordinal, prio_hint, today_view)
from day_core import Store  # noqa: E402
from look import look_from_settings  # noqa: E402

TODAY = dt.date(2026, 12, 19)


def make(tmp_path, days=None, theme="desert", today=TODAY):
    """A Store over a file with `days` keyed by days ago, and its Look."""
    path = tmp_path / "data.json"
    data = {"days": {(today - dt.timedelta(days=ago)).isoformat(): tasks
                     for ago, tasks in (days or {}).items()}}
    path.write_text(json.dumps(data), encoding="utf-8")
    store = Store(str(path), clock=lambda: today)
    return store, look_from_settings({"theme": theme})


def task(title, prio=2, done=False, **kw):
    return {"id": title.replace(" ", "-"), "title": title, "prio": prio, "done": done, **kw}


def ago(n):
    return (TODAY - dt.timedelta(days=n)).isoformat()


@pytest.mark.parametrize("n, text", [(1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (11, "11th"),
                                     (12, "12th"), (13, "13th"), (20, "20th"), (21, "21st"),
                                     (22, "22nd"), (23, "23rd"), (101, "101st"), (111, "111th"),
                                     (112, "112th"), (113, "113th")])
def test_ordinal(n, text):
    assert ordinal(n) == text


def test_carried_text():
    assert carried_text(1, False) == "↪ from yesterday"
    assert carried_text(2, False) == "↪ 3rd day"
    assert carried_text(3, True) == "↪ 4th day ·"
    assert carried_text(20, True) == "↪ 21st day ·"


def test_priority_hints():
    assert prio_hint(1) == "High priority · click to change"
    assert next_prio_hint(3) == "Low priority for the next task · click to change"
    assert [PRIO_MARK[p] for p in (1, 2, 3)] == ["!!!", "!!", "!"]


@pytest.mark.parametrize("theme", list(themes.THEMES))
def test_a_fresh_day(tmp_path, theme):
    store, look = make(tmp_path, theme=theme)
    view = today_view(store, look)
    assert (view.weekday, view.date) == ("Saturday", "19 December")
    assert view.status == themes.THEMES[theme]["fresh"]
    assert view.empty == themes.THEMES[theme]["empty"]
    assert view.rows == () and view.streak == ""
    assert not view.ring_shown and view.ring == (0.0, "")


def test_open_tasks_say_nothing_next_to_the_ring(tmp_path):
    store, look = make(tmp_path, {0: [task("a", done=True), task("b"), task("c")]})
    view = today_view(store, look)
    assert view.status == ""
    assert view.ring_shown and view.ring == (1 / 3, "1/3")
    assert (view.done, view.total) == (1, 3)


def test_all_done_and_the_streak(tmp_path):
    store, look = make(tmp_path, {2: [task("a", done=True)], 1: [task("b", done=True)],
                                  0: [task("c", done=True)]})
    view = today_view(store, look)
    assert view.status == themes.THEMES["desert"]["all_done"]
    assert view.streak == "◆ 3 days"
    assert view.ring == (1.0, "1/1")


def test_no_streak_text_for_a_single_day(tmp_path):
    store, look = make(tmp_path, {0: [task("c", done=True)]})
    assert today_view(store, look).streak == ""


def test_rows_open_first_then_by_priority(tmp_path):
    store, look = make(tmp_path, {0: [task("low", 3), task("done", 1, done=True), task("high", 1),
                                      task("mid", 2)]})
    rows = today_view(store, look).rows
    assert [r.title for r in rows] == ["high", "mid", "low", "done"]
    assert [r.mark for r in rows] == ["!!!", "!!", "!", "!!!"]
    assert [r.editable for r in rows] == [True, True, True, False]
    assert all(isinstance(r, TaskRowView) for r in rows)


def test_carried_rows(tmp_path):
    # Yesterday's list as the Store keeps it: copies remember the day they were planned.
    store, look = make(tmp_path, {1: [task("passport", 1, **{"from": ago(4)}),
                                      task("bank", **{"from": ago(2)}), task("bug")]})
    store.add("new", 2)
    rows = {r.title: r for r in today_view(store, look).rows}
    assert (rows["new"].carried, rows["new"].stale) == ("", False)
    assert (rows["bug"].carried, rows["bug"].stale) == ("↪ from yesterday", False)
    assert (rows["bank"].carried, rows["bank"].stale) == ("↪ 3rd day", False)
    assert (rows["passport"].carried, rows["passport"].stale) == ("↪ 5th day ·", True)


def test_a_done_carried_task_has_no_carried_line(tmp_path):
    store, look = make(tmp_path, {3: [task("old")]})
    tid = store.tasks[0]["id"]
    store.toggle(tid)
    row = today_view(store, look).rows[0]
    assert row.done and row.carried == "" and not row.stale


def test_the_view_runs_carry_over_first(tmp_path):
    """Built on a new day before anything else touched the store (see PR #1)."""
    store, look = make(tmp_path, {1: [task("walk"), task("read", done=True)]})
    view = today_view(store, look)
    assert [r.title for r in view.rows] == ["walk"]


def test_a_title_is_passed_on_as_it_is(tmp_path):
    store, look = make(tmp_path, {0: [task("a & <b>b</b>")]})
    assert today_view(store, look).rows[0].title == "a & <b>b</b>"


def test_what_the_qt_page_shows_of_it(tmp_path):
    store, look = make(tmp_path, {1: [task("passport", 1, **{"from": ago(5)})]})
    view = today_view(store, look)
    assert [(r.since, r.important) for r in view.rows] == [("↪ 6th day", True)]
    store, look = make(tmp_path, {2: [task("a", done=True)], 1: [task("b", done=True)],
                                  0: [task("c")]})
    view = today_view(store, look)
    assert view.praise == "2 days in a row"
    store.toggle(view.rows[0].id)
    assert today_view(store, look).praise == themes.THEMES["desert"]["all_done"]


def test_no_praise_for_nothing(tmp_path):
    store, look = make(tmp_path, {})
    assert today_view(store, look).praise == ""
