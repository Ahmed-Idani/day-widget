"""The focus timer (src/parasang/timer/focus.py), with clocks and a computer the tests move by hand."""
import datetime as dt
import json
import os
import random
import subprocess
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from parasang.timer import focus as fo  # noqa: E402
from parasang.timer.focus import AWAY_AFTER, AWAY_MOST, Focus, digits, rest_minutes  # noqa: E402
from parasang.timer.timelog import MIN_ENTRY, TimeLog  # noqa: E402
from parasang.timer.store import Store  # noqa: E402

TZ = dt.timezone(dt.timedelta(hours=1))
START = dt.datetime(2026, 12, 29, 9, 0, tzinfo=TZ)
MIN, HOUR = 60, 3600


class Computer:
    """One computer with Day on it. Nothing is real but the files."""

    def __init__(self, folder, start=START, mono_sleeps=True):
        self.folder, self.wall, self.mono, self.mono_sleeps = str(folder), start, 1000.0, mono_sleeps
        self.touched = self.mono
        self.open()

    def open(self):
        self.store = Store(os.path.join(self.folder, "data.json"), clock=lambda: self.wall.date())
        self.log = TimeLog(os.path.join(self.folder, "time.json"), now=lambda: self.wall,
                           mono=lambda: self.mono)
        self.focus = Focus(self.store, self.log)

    def sleep(self, secs):
        """Time passes and Day doesn't run: asleep, closed or killed."""
        self.wall += dt.timedelta(seconds=secs)
        self.mono += 0 if self.mono_sleeps else secs
        self.touched = self.mono

    def restart(self, secs=0):
        self.sleep(secs)
        self.open()

    def pass_(self, secs, step=20, away=False):
        """Time passes with Day running. away: nobody touches anything. Returns what tick() told."""
        news = []
        while secs > 0:
            now = min(secs, step)
            secs -= now
            self.wall += dt.timedelta(seconds=now)
            self.mono += now
            if not away:
                self.touched = self.mono
            news.append(self.focus.tick(self.mono - self.touched))
        return [n for n in news if n]

    @property
    def view(self):
        return self.focus.view()

    def times(self):
        """[(name, minutes after 9:00, minutes)]"""
        return [(e.title, round((e.start - START).total_seconds() / 60), round(e.secs / 60))
                for e in self.log.entries]


@pytest.fixture
def pc(tmp_path):
    return Computer(tmp_path)


# ── the plain way ──

def test_the_clock_says_when_it_changes(tmp_path):
    pc = Computer(tmp_path)
    assert pc.focus.until_change() is None
    pc.focus.start("read", 25)
    pc.pass_(10.25, step=0.25)
    assert pc.focus.until_change() == pytest.approx(0.75) and pc.view.clock == "24:50"
    pc.pass_(0.8)
    assert pc.view.clock == "24:49"
    pc.focus.pause()
    assert pc.focus.until_change() is None
    pc.focus.take_break()
    pc.pass_(1.5, step=0.5)
    assert pc.focus.until_change() == pytest.approx(0.5)


@pytest.mark.parametrize("minutes, rest", [(25, 5), (50, 10), (90, 20), (12, 2), (1, 1), (600, 30)])
def test_a_countdown_then_a_break_then_ready(pc, minutes, rest):
    assert pc.focus.start("thesis", minutes)
    assert pc.view.clock == digits(minutes * 60) and pc.view.state == "run"
    assert pc.pass_(minutes * 60 - 20) == []
    assert pc.pass_(20) == ["done"]
    assert pc.view.state == "break" and pc.view.clock == f"{rest}:00"
    assert pc.times() == [("thesis", 0, minutes)] and rest_minutes(minutes) == rest
    assert pc.pass_(rest * 60) == ["rested"]
    assert pc.view.state == "ready" and pc.view.minutes == minutes
    assert pc.times() == [("thesis", 0, minutes)]                    # a break is no work


def test_what_the_clock_shows(pc):
    assert (pc.view.state, pc.view.clock, pc.view.title) == ("ready", "25:00", "")
    pc.focus.start("thesis", 25)
    pc.pass_(47)
    v = pc.view
    assert (v.clock, v.left, v.worked) == ("24:13", 25 * 60 - 47, 47)
    assert v.frac == pytest.approx(47 / 1500)
    pc.focus.stop()
    pc.focus.start("thesis", None)
    pc.pass_(HOUR + 2 * MIN + 3)
    assert (pc.view.clock, pc.view.left, pc.view.minutes) == ("1:02:03", 0, 0)


def test_counting_up_never_ends_by_itself(pc):
    pc.focus.start("read", 0)
    assert pc.pass_(5 * HOUR) == [] and pc.view.state == "run"
    pc.focus.stop()
    assert pc.times() == [("read", 0, 300)] and pc.view.state == "ready"


def test_a_break_after_counting_up_fits_the_work(pc):
    assert pc.focus.take_break() is False
    pc.focus.start("read", None)
    pc.pass_(50 * MIN)
    assert pc.focus.take_break() and pc.view.clock == "10:00"
    assert pc.focus.again() and (pc.view.title, pc.view.minutes) == ("read", 0)
    pc.pass_(20)
    assert pc.times() == [("read", 0, 50)]


def test_a_pause_is_a_hole_between_two_entries(pc):
    pc.focus.start("thesis", 25)
    pc.pass_(10 * MIN)
    assert pc.focus.pause() and pc.view.state == "pause" and pc.view.clock == "15:00"
    pc.pass_(HOUR)
    assert pc.view.clock == "15:00"
    assert pc.focus.resume()
    assert pc.pass_(15 * MIN) == ["done"]
    assert pc.times() == [("thesis", 0, 10), ("thesis", 70, 15)]
    assert all(e.end <= pc.wall for e in pc.log.entries)


def test_buttons_that_make_no_sense_do_nothing(pc):
    f = pc.focus
    assert not any((f.pause(), f.resume(), f.stop(), f.rename("x"), f.take_break(), f.again(),
                    f.keep_away(), f.remove_away()))
    for wrong in (-1, 601, 2.5, "25", True):
        assert f.start("a", wrong) is False
    f.start("a", 25)
    assert not f.start("b", 25) and not f.resume() and not f.rename("  ")
    f.pause()
    assert not f.pause()
    assert f.start("b", 25) and pc.view.title == "b"
    assert not os.path.exists(pc.store.path)


def test_without_a_name_it_is_focus_and_a_name_can_come_later(pc):
    pc.focus.start()
    assert pc.view.title == "Focus"
    pc.pass_(5 * MIN)
    pc.focus.pause()
    pc.focus.resume()
    pc.pass_(5 * MIN)
    assert pc.focus.rename("  my   thesis ")
    pc.pass_(5 * MIN)
    pc.restart(30)
    assert pc.view.title == "my thesis"
    pc.focus.stop()
    assert {t for t, _a, _m in pc.times()} == {"my thesis"}


def test_the_usual_things(pc):
    def did(title, days_ago, minutes=30):
        assert pc.log.add(title, pc.wall - dt.timedelta(days=days_ago, hours=1), minutes * 60)
    assert pc.focus.usual() == []
    for d in (3, 2, 1):
        did("Emails", d)
    did("emails", 0)
    did("thesis", 1)
    did("Focus", 1)
    did("cook", 2)
    did("last year", 300)
    assert pc.focus.usual() == ["emails", "thesis", "cook", "last year"]
    assert pc.focus.usual(1) == ["emails"]


def test_a_late_look_does_not_count_past_the_end(pc):
    pc.focus.start("thesis", 25)
    assert pc.pass_(26 * MIN, step=50) == ["done"]
    assert pc.log.entries[0].secs == 1500 and pc.view.clock == "4:00"   # the break runs since 9:25


def test_correcting_an_entry_by_hand_takes_nothing_from_what_runs(pc):
    pc.focus.start("thesis", 25)
    pc.pass_(5 * MIN)
    pc.focus.pause()
    pc.pass_(HOUR)
    pc.focus.resume()
    pc.pass_(10 * MIN)
    pc.log.edit(pc.log.entries[0].id, secs=30 * 60)
    assert pc.pass_(1) == ["done"]
    assert pc.log.entries[0].secs == 1800 and pc.log.entries[1].secs in (600, 601)


# ── closing, dying, sleeping ──

@pytest.mark.parametrize("gap", [0, 5, 170])
def test_a_short_absence_goes_on(pc, gap):
    pc.focus.start("thesis", 25)
    pc.pass_(10 * MIN)
    pc.restart(gap)
    assert pc.view.state == "run" and not pc.view.away and pc.view.worked == 600 + gap
    assert pc.pass_(15 * MIN - gap, step=10) == ["done"]
    assert pc.times() == [("thesis", 0, 25)]


@pytest.mark.parametrize("mono_sleeps", [True, False])
@pytest.mark.parametrize("dies", [True, False])
@pytest.mark.parametrize("keep", [True, False])
def test_forty_minutes_asleep_or_closed(tmp_path, dies, keep, mono_sleeps):
    pc = Computer(tmp_path, mono_sleeps=mono_sleeps)
    pc.focus.start("read", None)
    pc.pass_(10 * MIN)
    if dies:
        pc.restart(40 * MIN)
    else:
        pc.sleep(40 * MIN)
        pc.focus.tick(0)
    assert pc.view.state == "away" and pc.view.worked == 600
    assert pc.view.away == "You were away 40 min. Keep it or remove it?"
    pc.pass_(2 * MIN)                                       # the question waits, nothing runs
    assert pc.view.worked == 600
    pc.restart(10)                                          # and is still there after a restart
    assert (pc.focus.keep_away if keep else pc.focus.remove_away)()
    assert pc.view.state == "run" and not pc.view.away
    pc.pass_(5 * MIN)
    pc.focus.stop()
    assert sum(e.secs for e in pc.log.entries) == (55 if keep else 15) * 60


def test_the_seconds_after_the_last_beat_are_part_of_the_question(pc):
    pc.focus.start("read", None)
    pc.pass_(10 * MIN + 40)
    pc.restart(HOUR)
    pc.focus.keep_away()
    pc.focus.stop()
    assert sum(e.secs for e in pc.log.entries) == 10 * 60 + 40 + HOUR


@pytest.mark.parametrize("keep", [True, False])
def test_a_countdown_that_ended_while_the_computer_slept(pc, keep):
    pc.focus.start("thesis", 25)
    pc.pass_(10 * MIN)
    pc.sleep(2 * HOUR)
    pc.focus.tick()
    assert pc.view.away == "You were away 15 min. Keep it or remove it?"       # more it can't count
    if keep:
        pc.focus.keep_away()
        assert pc.focus.tick() == "done" and pc.view.state == "ready"       # the break is long over
        assert sum(e.secs for e in pc.log.entries) == 1500
    else:
        pc.focus.remove_away()
        assert pc.view.state == "run" and pc.view.clock == "15:00"


def test_no_answer_after_sleep_leaves_the_time_out(pc):
    pc.focus.start("thesis", 25)
    pc.pass_(10 * MIN)
    pc.sleep(HOUR)
    assert pc.focus.resume()
    assert pc.view.away and pc.pass_(15 * MIN) == ["done"]
    assert sum(e.secs for e in pc.log.entries) == 1500
    pc.focus.keep_away()                                    # it was work after all
    assert sum(e.secs for e in pc.log.entries) == 1500 + 15 * 60


def test_last_nights_timer_is_over(pc):
    pc.focus.start("read", None)
    pc.pass_(10 * MIN)
    pc.restart(14 * HOUR)
    assert (pc.view.state, pc.view.away) == ("ready", "") and pc.times() == [("read", 0, 10)]
    pc.focus.start("read", 25)
    pc.pass_(5 * MIN)
    pc.focus.pause()
    pc.restart(14 * HOUR)
    assert pc.view.state == "ready"


def test_a_break_goes_on_while_day_is_closed(pc):
    pc.focus.start("a", 25)
    pc.pass_(25 * MIN)
    pc.restart(2 * MIN)
    assert pc.view.state == "break" and pc.view.clock == "3:00"
    pc.restart(HOUR)
    assert pc.view.state == "ready" and pc.focus.tick() == "rested"


def test_a_killed_process_loses_nothing(tmp_path):
    """A real one, killed while its timer runs."""
    code = ("import sys, os, signal; sys.path.insert(0, sys.argv[1])\n"
            "from parasang.timer.focus import Focus\nfrom parasang.timer.timelog import TimeLog\n"
            "from parasang.timer.store import Store\n"
            "d = sys.argv[2]\nf = Focus(Store(d + '/data.json'), TimeLog(d + '/time.json'))\n"
            "f.start('thesis', 25)\nos.kill(os.getpid(), signal.SIGKILL)\n")
    assert subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "src"), str(tmp_path)]).returncode == -9
    log = TimeLog(str(tmp_path / "time.json"))
    f = Focus(Store(str(tmp_path / "data.json")), log)
    assert f.view().state == "run" and f.view().title == "thesis" and log.entries == []
    assert 0 <= f.view().worked < 60


# ── nobody touches the computer ──

@pytest.mark.parametrize("keep", [True, False, None])
def test_away_from_a_computer_that_stays_on(pc, keep):
    pc.focus.start("read", None)
    pc.pass_(10 * MIN)
    pc.pass_(40 * MIN, away=True)
    assert pc.view.state == "run" and not pc.view.away       # nobody there to ask
    pc.pass_(5 * MIN, step=1)
    assert pc.view.away == "You were away 40 min. Keep it or remove it?"
    if keep is not None:
        assert (pc.focus.keep_away if keep else pc.focus.remove_away)()
        assert not pc.view.away
    pc.pass_(5 * MIN)
    pc.focus.stop()
    if keep is False:
        assert pc.times() == [("read", 0, 10), ("read", 50, 10)]
    else:
        assert pc.times() == [("read", 0, 60)]


def test_a_countdown_goes_on_after_the_time_away_is_removed(pc):
    pc.focus.start("read", 90)
    pc.pass_(10 * MIN, step=1)
    pc.pass_(40 * MIN, away=True)
    pc.pass_(1)
    pc.focus.remove_away()
    assert pc.view.worked == 600 and pc.view.clock == "1:20:00"     # both parts are still its own
    assert pc.pass_(80 * MIN + 30, step=50) == ["done"]
    assert sum(e.secs for e in pc.log.entries) == 90 * 60


def test_removed_time_does_not_come_back_with_the_next_question(pc):
    """Found by the storm, seed 735: asleep seconds after the answer, the gap began too early."""
    pc.focus.start("read", None)
    pc.pass_(10 * MIN, step=1)
    pc.pass_(20 * MIN, away=True)
    pc.focus.remove_away()
    pc.sleep(40 * MIN)
    pc.focus.tick()
    assert pc.view.away == "You were away 40 min. Keep it or remove it?"
    pc.focus.keep_away()
    pc.focus.stop()
    assert pc.times() == [("read", 0, 10), ("read", 30, 40)]


def test_a_short_break_from_the_keyboard_asks_nothing(pc):
    pc.focus.start("read", None)
    pc.pass_(AWAY_AFTER - 20, away=True)
    pc.pass_(MIN)
    assert not pc.view.away


def test_the_countdown_ends_while_nobody_is_there(pc):
    pc.focus.start("thesis", 25)
    pc.pass_(10 * MIN)
    assert pc.pass_(40 * MIN, away=True) == ["done", "rested"]
    assert pc.view.away == "You were away 15 min. Keep it or remove it?"
    pc.restart(HOUR)
    pc.focus.remove_away()
    assert pc.times() == [("thesis", 0, 10)] and pc.view.state == "ready"


def test_two_times_away_are_one_question(pc):
    pc.focus.start("read", None)
    for _ in range(2):
        pc.pass_(10 * MIN, step=1)
        pc.pass_(20 * MIN, away=True)
    pc.pass_(1)
    assert pc.view.away == "You were away 40 min. Keep it or remove it?"
    pc.focus.remove_away()
    pc.focus.stop()
    assert [m for _t, _a, m in pc.times()] == [10, 10]


def test_away_and_then_asleep_is_one_question(pc):
    pc.focus.start("read", None)
    pc.pass_(10 * MIN)
    pc.pass_(15 * MIN, away=True)
    pc.sleep(25 * MIN)
    pc.focus.tick(0)
    assert pc.view.away == "You were away 40 min. Keep it or remove it?"
    pc.focus.remove_away()
    pc.focus.stop()
    assert pc.times() == [("read", 0, 10)]


def test_a_night_with_the_computer_on(pc):
    pc.focus.start("read", None)
    pc.pass_(10 * MIN)
    pc.pass_(12 * HOUR, away=True)
    assert pc.view.state == "ready" and pc.view.away.startswith("You were away 4h")
    pc.focus.remove_away()
    assert pc.times() == [("read", 0, 10)]


def test_starting_something_new_answers_the_question(pc):
    pc.focus.start("read", None)
    pc.pass_(20 * MIN, away=True)
    pc.pass_(20)
    assert pc.view.away and pc.focus.stop() and pc.view.away
    pc.focus.start("cook", 25)
    assert not pc.view.away and pc.times()[0] == ("read", 0, 20)


# ── clocks ──

def test_the_clock_is_set_back_while_it_runs(pc):
    pc.focus.start("thesis", 25)
    pc.pass_(10 * MIN)
    pc.wall -= dt.timedelta(hours=1)
    assert pc.pass_(15 * MIN) == ["done"]
    assert pc.log.entries[0].secs == 1500


def test_the_clock_is_set_back_in_the_break(pc):
    pc.focus.start("thesis", 25)
    pc.pass_(26 * MIN)
    pc.wall -= dt.timedelta(hours=1)
    pc.focus.tick()
    assert pc.view.clock == "5:00" and pc.pass_(5 * MIN) == ["rested"]


def test_the_clock_jumps_ahead(pc):
    """It looks like sleep, so Day asks and adds nothing by itself."""
    pc.focus.start("read", None)
    pc.pass_(10 * MIN)
    pc.wall += dt.timedelta(hours=1)
    pc.pass_(20)
    assert pc.view.state == "away" and pc.view.worked == 600
    pc.focus.remove_away()
    pc.focus.stop()
    assert pc.times() == [("read", 0, 10)]


def test_the_clock_is_set_back_while_day_is_closed(pc):
    pc.focus.start("read", None)
    pc.pass_(10 * MIN)
    pc.restart(-5 * HOUR)
    assert pc.view.state == "pause" and not pc.view.away and pc.view.worked == 600


@pytest.mark.parametrize("at", [dt.datetime(2027, 3, 28, 0, 50, tzinfo=dt.timezone.utc),
                                dt.datetime(2026, 10, 25, 0, 50, tzinfo=dt.timezone.utc),
                                dt.datetime(2026, 12, 31, 22, 50, tzinfo=dt.timezone.utc)])
def test_summer_time_midnight_and_new_year(tmp_path, at):
    from zoneinfo import ZoneInfo
    pc = Computer(tmp_path, at)
    pc.store.set("tz", "Europe/Paris")
    pc.focus.start("night", 50)
    assert pc.log.running["start"].utcoffset() == at.astimezone(ZoneInfo("Europe/Paris")).utcoffset()
    pc.pass_(20 * MIN)
    pc.restart(60)
    pc.store.set("tz", "Asia/Tokyo")                        # and a journey in the middle
    assert pc.pass_(29 * MIN) == ["done"]
    assert [e.secs for e in pc.log.entries] == [3000]


# ── files ──

def test_a_full_disk_stops_nothing(pc, monkeypatch):
    pc.focus.start("thesis", 25)
    pc.pass_(5 * MIN)

    def full(*_a):
        raise OSError(28, "No space left on device")
    with monkeypatch.context() as m:
        m.setattr(os, "fsync", full)
        pc.pass_(5 * MIN)
        assert "disk" in pc.view.problem
        assert pc.focus.pause() and pc.focus.resume() and pc.focus.rename("t")
        pc.pass_(5 * MIN)
        assert pc.view.worked == 900
    pc.pass_(2 * MIN)
    assert pc.view.problem == ""
    pc.restart(5)
    assert pc.view.worked == 1025 and pc.view.title == "t"


def test_a_pause_that_was_not_saved_is_saved_later(pc, monkeypatch):
    pc.focus.start("thesis", 25)
    pc.pass_(5 * MIN)
    with monkeypatch.context() as m:
        m.setattr(os, "replace", lambda *_a: (_ for _ in ()).throw(OSError(28, "full")))
        pc.focus.pause()
    pc.pass_(2 * MIN)
    pc.restart()
    assert pc.view.state == "pause" and pc.view.worked == 300


@pytest.mark.parametrize("text", ["", "{", "[]", "null", '{"focus": 5}', '{"focus": {}}',
                                  '{"entries": 3, "focus": []}', "\x00" * 50])
def test_a_broken_file_starts_empty(tmp_path, text):
    (tmp_path / "time.json").write_text(text)
    pc = Computer(tmp_path)
    assert pc.view.state == "ready" and pc.focus.start("a", 25)


GOOD = {"state": "pause", "title": "a", "target": 1500, "ids": ["x"], "since": START.isoformat(),
        "rest": 0, "away": []}


@pytest.mark.parametrize("wrong", [
    {"state": "flying"}, {"title": " "}, {"title": 4}, {"target": -60}, {"target": 61},
    {"target": 10 ** 9}, {"target": "x"}, {"ids": 4}, {"ids": [4]}, {"since": "2026-12-29"},
    {"since": None}, {"rest": -1}, {"rest": True}, {"state": None}])
def test_a_session_that_makes_no_sense_is_dropped(tmp_path, wrong):
    (tmp_path / "time.json").write_text(json.dumps({"focus": {**GOOD, **wrong}}))
    assert Computer(tmp_path).view.title == ""


@pytest.mark.parametrize("away", [3, [3], [[1, 2, 3]], [["x", "y", None]], [[None, None, None]], [[]],
                                  [[START.isoformat(), (START - dt.timedelta(1)).isoformat(), None]]])
@pytest.mark.parametrize("state", ["away", "run", "break", "ready", "pause"])
def test_nonsense_about_being_away_is_dropped(tmp_path, away, state):
    (tmp_path / "time.json").write_text(json.dumps({"focus": {**GOOD, "state": state, "away": away}}))
    pc = Computer(tmp_path)
    assert not pc.view.away and pc.view.state != "away"
    pc.pass_(MIN)


def test_the_files_of_every_older_day(tmp_path):
    """0.2 had only data.json, with the theme on top; 0.4 has time.json without "focus"."""
    from parasang.timer.progress import progress, story
    task = {"title": "call mum", "prio": 1, "done": False}
    (tmp_path / "data.json").write_text(json.dumps({"days": {"2026-12-16": [task]}, "theme": "desert"}))
    pc = Computer(tmp_path)
    assert progress(pc.store, pc.log).week == 0 and story(pc.store, pc.log).place == 1
    entry = {"id": "e", "title": "write", "task": "a1", "start": (START - dt.timedelta(hours=3)).isoformat(),
             "secs": 7200}
    (tmp_path / "time.json").write_text(json.dumps({"entries": [entry], "estimates": {"a1": 30}}))
    pc.open()
    assert progress(pc.store, pc.log).today == 7200 and story(pc.store, pc.log).place == 2
    pc.focus.start("thesis", 25)
    pc.pass_(25 * MIN)
    pc.store.set_goal(60)
    pc.restart(5)
    assert [t["title"] for t in pc.store.data["days"]["2026-12-16"]] == ["call mum"]    # still saved
    assert pc.store.settings["theme"] == "desert" and pc.log.estimates == {"a1": 30}
    assert [e.title for e in pc.log.entries] == ["write", "thesis"]


def test_fields_of_a_newer_session_stay(tmp_path):
    (tmp_path / "time.json").write_text(json.dumps({"focus": {**GOOD, "song": "oud"}}))
    pc = Computer(tmp_path)
    pc.focus.resume()
    assert json.loads((tmp_path / "time.json").read_text())["focus"]["song"] == "oud"


def test_after_a_day_that_knows_no_sessions(pc):
    """0.4 saves time.json without "focus": the entries and the running one are all there."""
    pc.focus.start("thesis", 25)
    pc.pass_(5 * MIN)
    path = pc.log.path
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    assert set(raw) == {"entries", "estimates", "running", "focus"}
    assert set(raw["running"]) == {"id", "title", "task", "start", "secs", "beat"}      # as in 0.4
    del raw["focus"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(raw, f)
    pc.restart(20)
    assert (pc.view.state, pc.view.title, pc.view.minutes, pc.view.worked) == ("run", "thesis", 0, 320)


def test_the_time_page_of_04_starts_and_pauses(pc):
    """The pages that exist now use the TimeLog directly."""
    pc.log.start("write")
    pc.pass_(5 * MIN)
    assert pc.view.state == "run" and pc.view.title == "write" and pc.view.worked == 300
    pc.log.rename_running("draw")
    pc.pass_(20)
    assert pc.view.title == "draw"
    pc.log.pause()
    pc.pass_(20)
    assert pc.view.state == "pause" and not pc.view.away
    assert pc.focus.resume() and pc.view.worked == 320


def test_a_pause_from_outside_minutes_before_the_next_tick(pc):
    """sync ended the entry (its task was done elsewhere) and nobody ticked for a while."""
    pc.focus.start("a", None)
    pc.pass_(5 * MIN)
    pc.log.pause()
    pc.focus.tick()
    assert pc.view.state == "pause"


def test_two_copies_of_day_count_nothing_twice(tmp_path):
    """The lock (src/parasang/system/onlyone.py) prevents it. If it fails, time may be missing, never doubled."""
    a = Computer(tmp_path)
    a.focus.start("a", None)
    a.pass_(5 * MIN)
    b = Computer(tmp_path, a.wall)
    b.mono = a.mono
    b.focus.tick()
    for _ in range(10):
        for pc in (a, b):
            pc.pass_(30)
        a.wall = b.wall = max(a.wall, b.wall)
    a.focus.stop()
    b.focus.stop()
    c = Computer(tmp_path, a.wall)
    assert len(c.log.entries) == 1 and c.log.entries[0].secs <= 10 * 60


def test_ticking_saves_once_a_minute(pc, monkeypatch):
    saves, real = [], os.replace
    pc.focus.start("a", None)
    monkeypatch.setattr(os, "replace", lambda *a: (saves.append(1), real(*a)))
    pc.pass_(10 * MIN, step=1)
    assert len(saves) == 10
    pc.focus.pause()
    saves.clear()
    pc.pass_(10 * MIN, step=1)
    assert saves == []


# ── random things in random order ──

def storm(folder, seed, steps=120, jumps=False, disk=None):
    """What a person does and what the computer does to them, against a diary of the true time.

    certain:  worked, with Day running, and never taken away
    possible: that, and every stretch the timer had a reason to count
    """
    rnd = random.Random(seed)
    pc = Computer(folder, mono_sleeps=rnd.random() < 0.5)
    begin, certain, possible, slack = pc.wall, 0.0, [], 0.0

    def work(secs, away=False):
        nonlocal certain, slack
        v, start = pc.view, pc.wall
        pc.pass_(secs, step=rnd.choice((1, 7, 30, 60)) if secs < 900 else 60, away=away)
        if v.state != "run":
            return
        counted = min(secs, v.left) if v.minutes else secs
        possible.append((start, start + dt.timedelta(seconds=counted)))
        if away:
            slack += counted + 60               # whether it stays depends on the answer
        certain += counted
        slack += MIN_ENTRY

    def gone(secs, dies):
        nonlocal slack
        v, start = pc.view, pc.wall
        if dies:
            pc.restart(secs)
        else:
            pc.sleep(secs)
            pc.focus.tick(0)
        if v.state == "run":
            slack += 62                         # since the last beat
            left = v.left if v.minutes else secs
            possible.append((start - dt.timedelta(seconds=62),
                             start + dt.timedelta(seconds=min(secs, left + 62))))
    for _ in range(steps):
        before = pc.view
        what = rnd.randrange(14)
        if disk:
            disk(rnd.random() < 0.3)
        if what < 8:
            pc.touched = pc.mono
        if what == 0:
            pc.focus.start(rnd.choice(("a", "b", "")), rnd.choice((None, 1, 25, 50, 90)))
        elif what == 1:
            pc.focus.pause()
        elif what == 2:
            pc.focus.resume()
        elif what == 3 and rnd.random() < 0.4:
            pc.focus.stop()
        elif what == 4:
            pc.focus.keep_away()
        elif what == 5:
            pc.focus.remove_away()
        elif what == 6:
            pc.focus.rename(rnd.choice(("c", "d")))
        elif what == 7:
            pc.focus.take_break() if rnd.random() < 0.3 else pc.focus.again()
        elif what == 8:
            gone(rnd.choice((0, 3, 100, 179, 181, 2400, 6 * HOUR)), dies=not disk and rnd.random() < 0.5)
        elif what == 9:
            work(rnd.choice((300, 900, 2400, 5 * HOUR)), away=True)
        elif what == 10 and jumps:
            pc.wall += dt.timedelta(seconds=rnd.choice((-86400, -3600, -5, 5, 3600, 86400)))
            pc.focus.tick()
        else:
            work(rnd.choice((1, 4, 59, 61, 600, 1500, 3000)))
        v, entries = pc.view, pc.log.everything()
        assert v.worked >= 0 and v.left >= 0 and 0 <= v.frac <= 1, before
        assert not v.minutes or v.state != "run" or v.worked < v.minutes * 60
        assert (v.state == "run") == bool(pc.log.running)
        assert all(0 <= e.secs <= 24 * HOUR for e in entries)
        assert all(e.secs >= MIN_ENTRY for e in pc.log.entries)
        assert len({e.id for e in entries}) == len(entries)
        if jumps:
            continue
        entries.sort(key=lambda e: e.start)
        second = dt.timedelta(seconds=2)
        for a, b in zip(entries, entries[1:]):
            assert a.end <= b.start + second, "a minute twice"
        for e in entries:                       # no time that nobody had a reason to count
            at = e.start
            for start, end in sorted(possible):
                if start - second <= at <= end + second:
                    at = max(at, end)
            assert e.end <= at + second, f"invented: {e}"
        total = sum(e.secs for e in entries)
        assert total <= (pc.wall - begin).total_seconds()
        assert total >= certain - slack, f"lost {certain - slack - total}"
    if disk:
        disk(False)
        pc.pass_(2 * MIN)
    shown = {(e.id, e.secs) for e in pc.log.entries}
    pc.focus.pause()
    pc.focus.stop()
    pc.restart()
    assert shown <= {(e.id, e.secs) for e in pc.log.entries}


@pytest.mark.parametrize("seed", range(60))
def test_random_things(tmp_path, seed):
    storm(tmp_path, seed)


@pytest.mark.parametrize("seed", range(40))
def test_random_things_with_a_clock_that_jumps(tmp_path, seed):
    storm(tmp_path, 1000 + seed, jumps=True)


@pytest.mark.parametrize("seed", range(20))
def test_random_things_with_a_disk_that_fills_up(tmp_path, seed, monkeypatch):
    full, real = [False], os.fsync

    def fsync(fd):
        if full[0]:
            raise OSError(28, "No space left on device")
        real(fd)
    monkeypatch.setattr(os, "fsync", fsync)
    storm(tmp_path, 2000 + seed, disk=lambda on: full.__setitem__(0, on))


def test_the_engine_is_private():
    """It gets a number of seconds. Nothing here could see what is typed."""
    assert "key" not in " ".join(vars(fo)).lower()
    assert AWAY_MOST > AWAY_AFTER


if __name__ == "__main__":               # python tests/test_focus.py FROM TO [jumps]
    import tempfile
    for number in range(int(sys.argv[1]), int(sys.argv[2])):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                storm(tmp, number, 300, jumps="jumps" in sys.argv)
            except BaseException:
                print("seed", number)
                raise
    print("fine")
