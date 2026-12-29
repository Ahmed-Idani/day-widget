"""The time tracker (day/timelog.py), with clocks the tests move by hand."""
import datetime as dt
import json
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from day.timelog import (BEAT_EVERY, LONG_AFTER, TimeLog, duration,  # noqa: E402
                         parse_span, path_beside, split_estimate)

TZ = dt.timezone(dt.timedelta(hours=1))
START = dt.datetime(2026, 12, 29, 9, 0, tzinfo=TZ)


class Clock:
    def __init__(self):
        self.wall, self.mono = START, 1000.0

    def work(self, secs, log=None):
        """Time passes with Day running: it beats every minute."""
        while secs > 0:
            step = min(secs, BEAT_EVERY)
            self.wall += dt.timedelta(seconds=step)
            self.mono += step
            secs -= step
            if log and step == BEAT_EVERY:
                log.beat()

    def sleep(self, secs, mono_runs=False):
        """The computer sleeps. The monotonic clock stops on Linux, not on Windows."""
        self.wall += dt.timedelta(seconds=secs)
        if mono_runs:
            self.mono += secs


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "time.json")


@pytest.fixture
def open_log(path, clock):
    return lambda: TimeLog(path, now=lambda: clock.wall, mono=lambda: clock.mono)


def secs(log):
    return [(e.title, e.secs) for e in log.entries]


def running(log, title):
    return bool(log.running) and log.running["title"] == title


def spent(log, title):
    return sum(e.secs for e in log.everything() if e.title == title)


def test_start_work_pause(open_log, clock):
    log = open_log()
    assert log.start("a") is True
    clock.work(25 * 60, log)
    assert log.running_secs() == spent(log, "a") == 1500
    log.pause()
    assert secs(log) == [("a", 1500)] and log.running is None
    assert log.entries[0].start == START
    assert log.entries[0].end == START + dt.timedelta(minutes=25)


def test_only_one_task_runs(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    log.start("b")
    assert not running(log, "a") and running(log, "b")
    clock.work(300, log)
    log.pause()
    assert secs(log) == [("a", 600), ("b", 300)]


def test_starting_the_running_task_again_changes_nothing(open_log, clock):
    log = open_log()
    log.start("write", "t1")
    clock.work(600, log)
    log.start("write", "t1")
    clock.work(600, log)
    log.pause()
    assert secs(log) == [("write", 1200)]


def test_paused_time_is_not_counted(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    log.pause()
    clock.work(3600)
    log.start("a")
    clock.work(60, log)
    log.pause()
    assert spent(log, "a") == 660


@pytest.mark.parametrize("mono_runs", [False, True])
@pytest.mark.parametrize("after", ["beat", "pause", "start other"])
def test_sleep_ends_the_session_at_the_last_beat(open_log, clock, mono_runs, after):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    clock.sleep(8 * 3600, mono_runs)
    if after == "beat":
        assert log.beat() is False
    elif after == "pause":
        log.pause()
    else:
        log.start("b")
    assert secs(log) == [("a", 600)]
    assert running(log, "b") == (after == "start other")


def test_a_crash_keeps_the_time_until_the_last_beat(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(630, log)                   # 10 beats, then the power goes
    clock.sleep(3600)
    again = open_log()
    assert again.running is None and secs(again) == [("a", 600)]
    assert secs(open_log()) == [("a", 600)]          # and it was saved


def test_a_quick_restart_goes_on(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    clock.wall += dt.timedelta(seconds=40)
    clock.mono = 5.0                       # a reboot starts this clock again
    again = open_log()
    assert running(again, "a")
    clock.work(60, again)
    again.pause()
    assert spent(again, "a") == 700


def test_the_clock_set_back_does_not_lose_or_invent_time(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    clock.wall -= dt.timedelta(hours=3)
    clock.work(600, log)
    log.pause()
    assert spent(log, "a") == 1200


def test_summer_time_changes_nothing(path):
    from zoneinfo import ZoneInfo
    paris = ZoneInfo("Europe/Paris")
    utc, mono = [dt.datetime(2027, 3, 28, 0, 30, tzinfo=dt.timezone.utc)], [0.0]
    log = TimeLog(path, now=lambda: utc[0].astimezone(paris), mono=lambda: mono[0])
    log.start("a")
    for _ in range(60):                    # 01:30 to 03:30 on the wall, one hour of work
        utc[0] += dt.timedelta(minutes=1)
        mono[0] += 60
        assert log.beat()
    log.pause()
    assert spent(log, "a") == 3600


def test_a_misclick_leaves_nothing(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(3)
    log.pause()
    assert log.entries == []


def test_a_forgotten_timer_is_noticed_and_can_be_corrected(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(LONG_AFTER - 60, log)
    assert not log.long_running
    clock.work(3600, log)
    assert log.long_running
    log.pause()
    assert log.edit(log.entries[0].id, secs=1800) is True
    assert secs(open_log()) == [("a", 1800)]


def test_an_entry_needs_a_name(open_log):
    log = open_log()
    assert log.start("  ") is False
    assert log.running is None


def test_going_on_makes_a_new_entry(open_log, clock):
    log = open_log()
    log.start("write", "t1")
    clock.work(600, log)
    log.pause()
    assert log.again(log.entries[0].id) is True
    clock.work(60, log)
    log.pause()
    assert secs(log) == [("write", 600), ("write", 60)]
    assert {e.task for e in log.entries} == {"t1"} and len({e.id for e in log.entries}) == 2
    assert log.again("nope") is False


def test_adding_and_editing_by_hand(open_log):
    log = open_log()
    early = START - dt.timedelta(hours=3)
    e = log.add(" write  report ", early, 3600)
    assert e.title == "write report"
    assert log.add("late", START, 3600) is None              # ends in the future
    assert log.add("x", early, 0) is None and log.add("", early, 60) is None
    assert log.add("x", early.replace(tzinfo=None), 60) is None
    assert log.edit(e.id, title="") is False
    assert log.edit(e.id, secs=99 * 3600) is False
    assert log.edit("nope", title="x") is False
    assert log.edit(e.id, title="calls", start=early - dt.timedelta(hours=1), secs=60) is True
    assert secs(open_log()) == [("calls", 60)]
    assert log.delete(e.id).title == "calls" and open_log().entries == []


def test_renaming_an_entry_cuts_it_loose_from_its_task(open_log):
    log = open_log()
    e = log.add("write", START - dt.timedelta(hours=1), 60, task="t1")
    log.edit(e.id, secs=120)
    assert log.entries[0].task == "t1"
    log.edit(e.id, title="something else")
    assert log.entries[0].task is None


# ── entries and their tasks ──

@pytest.fixture
def tracked(open_log, clock):
    """An hour on task t1 (30 planned), then t1 running again."""
    log = open_log()
    log.start("write", "t1")
    clock.work(3600, log)
    log.pause()
    log.set_estimate("t1", 30)
    log.start("write", "t1")
    clock.work(600, log)
    return log


def test_a_finished_task_pauses_and_keeps_its_time(tracked):
    assert tracked.follow({"t1": "write"}, set()) is True
    assert tracked.running is None and spent(tracked, "write") == 4200
    assert {e.task for e in tracked.entries} == {"t1"} and tracked.estimates == {"t1": 30}


def test_a_deleted_task_leaves_its_time_behind(tracked, open_log):
    tracked.follow({}, set())
    for log in (tracked, open_log()):
        assert log.running is None and secs(log) == [("write", 3600), ("write", 600)]
        assert {e.task for e in log.entries} == {None} and log.estimates == {}


def test_a_renamed_task_renames_its_entries(tracked, open_log):
    tracked.follow({"t1": "write more"}, {"t1"})
    assert tracked.running["title"] == "write more"
    assert open_log().entries[0].title == "write more"


def test_following_changes_nothing_when_nothing_happened(tracked):
    assert tracked.follow({"t1": "write", "t2": "other"}, {"t1", "t2"}) is False
    assert tracked.is_running("t1")


def test_an_entry_without_a_task_runs_on_whatever_happens_to_tasks(open_log, clock):
    log = open_log()
    log.start("reading")
    clock.work(60, log)
    assert log.follow({}, set()) is False
    assert running(log, "reading")


def test_everything_survives_a_restart(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    log.pause()
    log.set_estimate("a", 30)
    again = open_log()
    assert again.entries == log.entries and again.estimates == {"a": 30}


@pytest.mark.parametrize("bad", [0, -5, 99999, "30", True, 1.5])
def test_estimates_must_make_sense(open_log, bad):
    log = open_log()
    assert log.set_estimate("a", bad) is False
    assert log.estimates == {}


def test_an_estimate_can_be_forgotten(open_log):
    log = open_log()
    log.set_estimate("a", 30)
    log.set_estimate("a", None)
    assert open_log().estimates == {}


@pytest.mark.parametrize("text", ["{", "[]", "null", "\xff", "[" * 100000])
def test_a_broken_file_is_kept_not_overwritten(path, open_log, text):
    with open(path, "w", encoding="latin-1") as f:
        f.write(text)
    log = open_log()
    assert log.entries == [] and log.recovered_from
    with open(log.recovered_from, encoding="latin-1") as f:
        assert f.read() == text


def test_odd_entries_are_dropped_and_good_ones_kept(path, open_log):
    good = {"id": "e1", "title": "a", "task": "t1", "start": START.isoformat(), "secs": 60}
    bad = [None, 5, {}, {**good, "secs": -1}, {**good, "secs": "60"}, {**good, "secs": True},
           {**good, "secs": 10 ** 9}, {**good, "start": "yesterday"}, {**good, "title": " "},
           {**good, "start": "2026-12-29T09:00:00"}, {**good, "title": 3}]
    with open(path, "w") as f:
        json.dump({"entries": bad + [good, {**good, "task": 7}], "estimates": {"a": 30, "b": "x", "c": -1},
                   "running": {"title": "a"}}, f)
    log = open_log()
    assert secs(log) == [("a", 60), ("a", 60)]
    assert [e.task for e in log.entries] == ["t1", None]
    assert len({e.id for e in log.entries}) == 2           # ids are unique
    assert log.estimates == {"a": 30} and log.running is None


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes")
def test_the_file_is_private(path, open_log):
    old = os.umask(0)
    try:
        open_log().start("a")
    finally:
        os.umask(old)
    assert os.stat(path).st_mode & 0o777 == 0o600


@pytest.mark.parametrize("text, want", [
    ("call the bank ~30m", ("call the bank", 30)),
    ("~2h write", ("write", 120)),
    ("!!! write ~1h30 #work", ("!!! write #work", 90)),
    ("write ~1h5m", ("write", 65)),
    ("write ~45min", ("write", 45)),
    ("write ~0m", ("write ~0m", None)),
    ("write ~99h", ("write ~99h", None)),
    ("about ~30 people", ("about ~30 people", None)),
    ("a~30m", ("a~30m", None)),
    ("x ~10m ~20m", ("x ~20m", 10)),
    ("", ("", None)), (None, ("", None)),
])
def test_split_estimate(text, want):
    assert split_estimate(text) == want


@pytest.mark.parametrize("n, want", [(0, "<1m"), (59, "<1m"), (60, "1m"), (3599, "59m"),
                                     (3600, "1h 00m"), (3900, "1h 05m"), (-5, "<1m")])
def test_duration(n, want):
    assert duration(n) == want


@pytest.mark.parametrize("text, want", [
    ("write 9:00-10:30", ("write", ((9, 0), (10, 30)))),
    ("09:15 – 9:45 call  mum", ("call mum", ((9, 15), (9, 45)))),
    ("write 25:00-26:00", ("write 25:00-26:00", None)),
    ("score 3-2", ("score 3-2", None)),
    ("write", ("write", None)), (None, ("", None)),
])
def test_parse_span(text, want):
    title, span = parse_span(text)
    assert (title, span and tuple((t.hour, t.minute) for t in span)) == want


def test_the_times_sit_next_to_the_tasks():
    assert path_beside("/x/day-widget/data.json") == "/x/day-widget/time.json"
    assert path_beside("/tmp/x.json") == "/tmp/x.time.json"


# ── for sync ──

def test_deleted_things_are_written_down_once_somebody_asks(tmp_path):
    log = TimeLog(str(tmp_path / "time.json"), now=lambda: NOW_FOR_SYNC)
    entry = log.add("a", NOW_FOR_SYNC - dt.timedelta(hours=2), 60)
    log.delete(entry.id)
    assert log.gone is None
    log.gone = []
    entry = log.add("b", NOW_FOR_SYNC - dt.timedelta(hours=2), 60)
    log.set_estimate("t1", 30)
    log.set_estimate("t2", 30)
    log.delete(entry.id)
    log.set_estimate("t1", None)
    log.set_estimate("t1", None)
    log.follow({}, set())                                # t2 is deleted, so its estimate goes
    assert TimeLog(log.path).gone == [entry.id, "~t1", "~t2"]


def test_a_beat_does_not_count_as_a_change(tmp_path):
    clock = [0.0]
    log = TimeLog(str(tmp_path / "time.json"), mono=lambda: clock[0],
                  now=lambda: NOW_FOR_SYNC + dt.timedelta(seconds=clock[0]))
    saves = []
    log.on_save = lambda: saves.append(1)
    log.start("a")
    n = len(saves)
    clock[0] += 60
    assert log.beat() and len(saves) == n
    clock[0] += 9999                                     # slept: the entry has ended
    assert not log.beat() and len(saves) == n + 1


NOW_FOR_SYNC = dt.datetime(2026, 12, 29, 12, tzinfo=dt.timezone.utc)


def test_renaming_what_runs(open_log, clock):
    log = open_log()
    assert not log.rename_running("x")
    log.start("write", "t1")
    clock.work(600, log)
    assert not log.rename_running("  ") and log.running["title"] == "write"
    assert log.rename_running("write #work") and log.is_running("t1")       # only a tag more
    assert log.rename_running("cook") and log.running["task"] is None       # something else
    assert open_log().running["title"] == "cook"
    log.pause()
    assert secs(log) == [("cook", 600)]
