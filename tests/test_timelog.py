"""The time tracker (day/timelog.py), with clocks the tests move by hand."""
import datetime as dt
import json
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from day.timelog import (BEAT_EVERY, LONG_AFTER, TimeLog, duration,  # noqa: E402
                         path_beside, split_estimate)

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
    return [(s.task, s.secs) for s in log.sessions]


def test_start_work_pause(open_log, clock):
    log = open_log()
    assert log.toggle("a") is True
    clock.work(25 * 60, log)
    assert log.running_secs() == log.total("a") == 1500
    assert log.toggle("a") is False
    assert secs(log) == [("a", 1500)] and log.running is None
    assert log.sessions[0].start == START
    assert log.sessions[0].end == START + dt.timedelta(minutes=25)


def test_only_one_task_runs(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    log.start("b")
    assert not log.is_running("a") and log.is_running("b")
    clock.work(300, log)
    log.pause()
    assert secs(log) == [("a", 600), ("b", 300)]


def test_starting_the_running_task_again_changes_nothing(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    log.start("a")
    clock.work(600, log)
    log.pause()
    assert secs(log) == [("a", 1200)]


def test_paused_time_is_not_counted(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    log.pause()
    clock.work(3600)
    log.start("a")
    clock.work(60, log)
    log.pause()
    assert log.total("a") == 660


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
    assert log.is_running("b") == (after == "start other")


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
    assert again.is_running("a")
    clock.work(60, again)
    again.pause()
    assert again.total("a") == 700


def test_the_clock_set_back_does_not_lose_or_invent_time(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    clock.wall -= dt.timedelta(hours=3)
    clock.work(600, log)
    log.pause()
    assert log.total("a") == 1200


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
    assert log.total("a") == 3600


def test_a_misclick_leaves_nothing(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(3)
    log.pause()
    assert log.sessions == []


def test_a_forgotten_timer_is_noticed_and_can_be_shortened(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(LONG_AFTER - 60, log)
    assert not log.long_running
    clock.work(3600, log)
    assert log.long_running
    assert log.shorten_last("a", 1800) is True
    assert secs(log) == [("a", 1800)] and log.running is None
    assert log.shorten_last("a", 7200) is False      # it can't grow
    assert log.shorten_last("zzz", 0) is False
    assert log.shorten_last("a", 0) is True
    assert log.sessions == []


def test_shorten_only_touches_the_last_session_of_that_task(open_log, clock):
    log = open_log()
    for task in ("a", "a", "b"):
        log.start(task)
        clock.work(600, log)
        log.pause()
    log.shorten_last("a", 60)
    assert secs(log) == [("a", 600), ("a", 60), ("b", 600)]


def test_everything_survives_a_restart(open_log, clock):
    log = open_log()
    log.start("a")
    clock.work(600, log)
    log.pause()
    log.set_estimate("a", 30)
    again = open_log()
    assert again.sessions == log.sessions and again.estimates == {"a": 30}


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
    assert log.sessions == [] and log.recovered_from
    with open(log.recovered_from, encoding="latin-1") as f:
        assert f.read() == text


def test_odd_entries_are_dropped_and_good_ones_kept(path, open_log):
    good = {"task": "a", "start": START.isoformat(), "secs": 60}
    bad = [None, 5, {}, {**good, "secs": -1}, {**good, "secs": "60"}, {**good, "secs": True},
           {**good, "secs": 10 ** 9}, {**good, "start": "yesterday"}, {**good, "task": ""},
           {**good, "start": "2026-12-29T09:00:00"}, {**good, "task": 3}]
    with open(path, "w") as f:
        json.dump({"sessions": bad + [good], "estimates": {"a": 30, "b": "x", "c": -1},
                   "running": {"task": "a"}}, f)
    log = open_log()
    assert secs(log) == [("a", 60)] and log.estimates == {"a": 30} and log.running is None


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


def test_the_times_sit_next_to_the_tasks():
    assert path_beside("/x/day-widget/data.json") == "/x/day-widget/time.json"
    assert path_beside("/tmp/x.json") == "/tmp/x.time.json"
