"""Counting time (day/analytics.py) and what the pages show (day/tracking.py). No screen."""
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
    assert [(p.day.day, p.hour, p.secs) for p in parts] == [(28, 23, 3600), (29, 0, 1800)]


def test_pieces_follow_the_chosen_time_zone():
    from zoneinfo import ZoneInfo
    parts = an.pieces([entry(0, 23, 30)], ZoneInfo("Asia/Tokyo"))
    assert [(p.day, p.hour) for p in parts] == [(dt.date(2026, 12, 30), 8)]


def test_pieces_lose_no_time_when_summer_time_starts():
    from zoneinfo import ZoneInfo
    start = dt.datetime(2027, 3, 28, 0, 30, tzinfo=UTC)          # 1:30 in Paris, then 3:00
    parts = an.pieces([Entry("e", "x", None, start, 7200)], ZoneInfo("Europe/Paris"))
    assert sum(p.secs for p in parts) == 7200
    assert [p.hour for p in parts] == [1, 3, 4]


def test_every_sum_agrees():
    entries = [entry(d, h, 50, f"t{d} #tag{d % 3}") for d in range(9) for h in (8, 13, 23)]
    parts = an.pieces(entries, UTC)
    first, last = TODAY - dt.timedelta(days=20), TODAY + dt.timedelta(days=1)
    whole = 9 * 3 * 50 * 60
    assert an.total(parts) == whole
    assert sum(s for _d, s in an.per_day(parts, first, last)) == whole
    assert sum(s for _d, s in an.per_week(parts, first, last)) == whole
    assert sum(s for _t, s in an.per_tag(parts)) == whole
    assert sum(s for _t, s in an.per_tag(parts, keep=2)) == whole
    assert sum(map(sum, an.heatmap(parts))) == whole


def test_empty_days_are_there_too():
    days = an.per_day(an.pieces([entry(2, 9, 60)], UTC), TODAY - dt.timedelta(days=3), TODAY)
    assert [s for _d, s in days] == [0, 3600, 0, 0]


# ── categories ──

@pytest.mark.parametrize("title, want", [
    ("fix #Login #work", ("login", "work")), ("no tag", ()), ("issue #42", ()),
    ("a#b", ()), ("#été plan", ("été",)), ("#work #WORK", ("work",)),
])
def test_tags(title, want):
    assert an.tags_of(title) == want


def test_small_categories_are_folded_together():
    parts = an.pieces([entry(0, 8 + i, 10 * (i + 1), f"x #t{i}") for i in range(5)], UTC)
    assert [t for t, _s in an.per_tag(parts, keep=3)] == ["#t4", "#t3", an.OTHER]


# ── estimates ──

def done_task(i, title):
    return an.Task(f"r{i}", title, 2, True, TODAY, TODAY, an.tags_of(title))


def test_the_estimate_factor_needs_five_tasks():
    tasks = {f"r{i}": done_task(i, "x") for i in range(5)}
    entries = [entry(0, 8 + i, 45, "x", f"r{i}") for i in range(5)]
    plans = {f"r{i}": 30 for i in range(5)}
    pairs = an.estimate_pairs(tasks, entries, plans)
    assert an.estimate_factor(pairs) == 1.5
    assert an.estimate_factor(pairs[:4]) is None


def test_estimates_are_suggested_from_similar_tasks():
    tasks = {f"r{i}": done_task(i, t) for i, t in enumerate(
        ["weekly report", "weekly report", "report draft", "gym #sport", "run #sport", "swim #sport"])}
    entries = [entry(0, 8 + i, m, "x", f"r{i}") for i, m in enumerate((40, 52, 61, 30, 31, 90))]
    assert an.suggest_estimate("weekly report", tasks, entries) == 50
    assert an.suggest_estimate("yoga #sport", tasks, entries) == 30
    assert an.suggest_estimate("call the bank", tasks, entries) is None


# ── findings ──

def find(entries, days=None, estimates=None, span=7):
    days = days or {}
    roots = {t["id"]: t.get("was", t["id"]) for ts in days.values() for t in ts}
    return {f.kind: f.text for f in an.findings(days, roots, entries, estimates or {},
                                                TODAY - dt.timedelta(days=span - 1), TODAY, UTC)}


def test_too_little_data_says_nothing():
    assert find([]) == {} and find([entry(0, 9, 29)]) == {}
    assert find([entry(0, 9, 45)]) == {}


def test_the_trend_compares_with_the_days_before():
    assert "50% more than the 7 days before" in find([entry(1, 9, 90), entry(8, 9, 60)])["trend"]
    assert "about the same" in find([entry(1, 9, 62), entry(8, 9, 60)])["trend"]
    assert "trend" not in find([entry(1, 9, 90), entry(8, 9, 59)])


def test_priorities_rolling_tasks_and_categories():
    def t(tid, title, prio, **kw):
        return {"id": tid, "title": title, "prio": prio, "done": False, **kw}
    old = (TODAY - dt.timedelta(days=5)).isoformat()
    days = {old: [t("a", "Fix the bike", 1, moved=True)],
            TODAY.isoformat(): [t("b", "Fix the bike", 1, was="a"), t("c", "Mail #work", 2)]}
    found = find([entry(0, 9, 180, "Mail #work", "c"), entry(1, 9, 20, "read #fun")], days)
    assert found["priority"] == "High priority (!!!) tasks got 0% of your time."
    assert found["rolling"] == "“Fix the bike” has rolled over for 5 days and got no time."
    assert found["category"] == "#work took 90% of your time."


def test_best_hours_need_ten_entries_on_five_days():
    many = [entry(d, h, 50) for d in range(5) for h in (9, 10)]
    assert find(many)["hours"] == "100% of your work happens between 9:00 and 11:00."
    assert "hours" not in find(many[:9])


# ── the TRACK page ──

def test_nothing_tracked_yet(world):
    view = tr.track_view(*world)
    assert view.today == "0m" and view.days == () and view.empty == tr.EMPTY
    assert view.running == view.finding == view.week == ""


def test_it_says_how_to_make_a_category_until_there_is_one(world):
    store, log = world
    log.start("read")
    view = tr.track_view(store, log)
    assert view.today == view.elapsed == "<1m"      # not "0m" next to a running timer
    log.running["secs"] = 1200.0
    assert tr.track_view(store, log).finding == tr.TAG_HINT
    assert tr.stats_view(store, log, 7).tag_hint == tr.TAG_HINT
    log.start("read #study")
    log.running["secs"] = 1200.0
    assert tr.track_view(store, log).finding != tr.TAG_HINT
    assert tr.stats_view(store, log, 7).tag_hint == ""


def test_a_task_with_an_estimate_from_start_to_done(world):
    store, log = world
    task = tr.add_task(store, log, "!!! write report ~30m", 2)
    assert (task["title"], task["prio"], log.estimates) == ("write report", 1, {task["id"]: 30})
    assert tr.toggle_task(store, log, task["id"]) is True
    log.running["secs"] = 1200.0
    assert tr.track_view(store, log).running == "write report"
    assert tr.toggle_task(store, log, task["id"]) is False
    row = tr.track_view(store, log).days[0].rows[0]
    assert (row.title, row.length, row.note) == ("write report", "20m", "20m of 30m")
    store.toggle(task["id"])
    tr.follow(store, log)
    assert tr.track_view(store, log).days[0].rows[0].note == "✓ 20m of 30m"
    assert tr.toggle_task(store, log, task["id"]) is False and log.running is None


def test_deleting_a_task_keeps_the_time_under_its_name(world):
    store, log = world
    task = store.add("call mum")
    tr.toggle_task(store, log, task["id"])
    log.running["secs"] = 600.0
    store.delete(task["id"])
    assert tr.follow(store, log) is True
    row = tr.track_view(store, log).days[0].rows[0]
    assert (row.title, row.length, row.note) == ("call mum", "10m", "")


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


def test_the_line_starts_adds_and_finds_tasks(world):
    store, log = world
    task = store.add("Call Mum")
    assert tr.start_entry(store, log, "call mum") == "" and log.is_running(task["id"])
    assert tr.start_entry(store, log, "reading #fun") == "" and log.running["task"] is None
    assert tr.start_entry(store, log, "report 9:00-10:30") == ""
    e = log.entries[0]
    assert (e.title, e.start, e.secs) == ("report", at(0, 9), 5400)
    assert tr.start_entry(store, log, "x 19:00-20:00") == "That is in the future."
    assert tr.start_entry(store, log, "9:00-10:00") and tr.start_entry(store, log, " ") == ""


def test_editing_an_entry(world):
    store, log = world
    e = log.add("report", at(0, 9), 5430)               # 9:00:00 to 10:30:30
    assert tr.edit_entry(store, log, e.id, "report 2", "9:00-10:30") == ""
    assert log.entries[0].secs == 5430                  # untouched times keep their seconds
    assert tr.edit_entry(store, log, e.id, "report", "8:30-9:00") == ""
    assert (log.entries[0].start, log.entries[0].secs) == (at(0, 8, 30), 1800)
    assert tr.edit_entry(store, log, e.id, "report", "soon") != ""
    assert tr.edit_entry(store, log, e.id, " ", "8:30-9:00") != ""
    assert tr.edit_entry(store, log, e.id, "report", "17:00-9:00") == "That is in the future."
    assert tr.edit_entry(store, log, "nope", "a", "8:30-9:00") != ""


def test_the_page_lists_days_newest_first(world):
    store, log = world
    fill(log, [entry(1, 9, 60, "a"), entry(0, 9, 30, "b"), entry(0, 11, 15, "c")])
    view = tr.track_view(store, log)
    assert [(d.name, d.total, [r.title for r in d.rows]) for d in view.days] == \
        [("Today", "45m", ["c", "b"]), ("Yesterday", "1h 00m", ["a"])]
    assert view.today == "45m" and view.week == "1h 45m in 7 days"
    assert view.bars == (0, 0, 0, 0, 0, 3600, 2700)


# ── the statistics window ──

@pytest.mark.parametrize("span, bars", [(7, 7), (30, 30), (90, 13)])
def test_statistics_for_each_span(world, span, bars):
    store, log = world
    assert tr.stats_view(store, log, span).empty
    fill(log, [entry(d, 9, 50, "a #work") for d in range(0, 80, 3)])
    view = tr.stats_view(store, log, span)
    assert view.empty == "" and len(view.bars) == bars and view.span == span
    inside = len(range(0, min(span, 80), 3))
    assert sum(b.secs for b in view.bars) == inside * 3000
    assert view.tags[0].name == "#work" and view.tags[0].frac == 1
    assert any(b.label for b in view.bars)


def test_a_year_of_entries_is_quick(world):
    import time
    store, log = world
    log.entries = [entry(d, h, 50, f"t #c{h}") for d in range(365) for h in range(8, 18)]
    start = time.perf_counter()
    tr.track_view(store, log)
    tr.stats_view(store, log, 90)
    assert time.perf_counter() - start < 2


# ── the labels under the bars ──

def test_labels_never_touch():
    from day import charts
    week = ["Mon", "Tue", "Wed"]
    assert charts.fit_labels(week, 60) == week
    assert charts.fit_labels(week, 33) == ["Mo", "Tu", "We"]
    assert charts.fit_labels(week, 5) == ["M", "T", "W"]
    assert charts.fit_labels(["1/10", "8/10", "15/10", "22/10"], 40) == ["", "8/10", "", "22/10"]
    assert charts.fit_labels(["", "9", ""], 1) == ["", "9", ""] and charts.fit_labels([], 9) == []
