"""What the icon in the bar shows and what its menu holds (day/tray.py). No screen needed."""
import datetime as dt
import os
import re
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import updates  # noqa: E402
from day import tray  # noqa: E402
from day.timelog import TimeLog  # noqa: E402
from day.tray import BREAK, IDLE, PAUSED, RUNNING, Now  # noqa: E402
from day_core import Store  # noqa: E402


@pytest.fixture
def day(tmp_path):
    """(store, log, timer, wait): a Day whose clock moves only with wait(seconds)."""
    at = [0.0]
    start = dt.datetime(2026, 12, 29, 9, tzinfo=dt.timezone.utc)
    store = Store(str(tmp_path / "data.json"), clock=lambda: start.date())
    log = TimeLog(str(tmp_path / "time.json"), now=lambda: start + dt.timedelta(seconds=at[0]),
                  mono=lambda: at[0])

    def wait(seconds):
        at[0] += seconds
    return store, log, tray.Timer(store, log), wait


def work(log, wait, title, task=None, seconds=60):
    log.start(title, task)
    wait(seconds)
    log.pause()


def actions(items):
    return [i.action for i in items]


# ── the timer ──

def test_start_pause_resume_stop(day):
    _store, log, timer, wait = day
    assert timer.now() == Now(IDLE)
    log.start("write")
    wait(120)
    assert timer.now() == Now(RUNNING, "write", 120)
    timer.pause()
    assert timer.now() == Now(PAUSED, "write", 120) and not log.running
    timer.resume()
    assert timer.now().state == RUNNING and log.running["title"] == "write"
    wait(60)
    timer.stop()
    assert timer.now() == Now(IDLE)
    assert [e.secs for e in log.entries] == [120, 60]       # stopping keeps the time


def test_paused_in_the_window_is_paused_here(day):
    _store, log, timer, wait = day
    log.start("write")
    timer.now()                     # the window tells the icon after every change
    wait(60)
    log.pause()
    assert timer.now().state == PAUSED


def test_what_is_deleted_or_done_is_not_paused(day):
    store, log, timer, wait = day
    log.start("write")
    wait(60)
    timer.pause()
    log.delete(log.entries[0].id)
    assert timer.now().state == IDLE and not timer.resume()

    task = store.add("call mum", 2)
    log.start("call mum", store.roots()[task["id"]])
    wait(60)
    timer.pause()
    assert timer.now().state == PAUSED
    store.toggle(task["id"])
    assert timer.now().state == IDLE


def test_a_misclick_leaves_nothing_behind(day):
    _store, log, timer, wait = day
    log.start("write")
    wait(1)                         # shorter than MIN_ENTRY: not kept
    timer.pause()
    assert timer.now().state == IDLE


def test_recent_things_once_each_newest_first(day):
    store, log, timer, wait = day
    done, still = store.add("done", 2), store.add("open", 2)
    roots = store.roots()
    for title in ("one", "two", "three", "Two"):
        work(log, wait, title)
    work(log, wait, "open", roots[still["id"]])
    work(log, wait, "done", roots[done["id"]])
    store.toggle(done["id"])
    assert [name for _id, name in timer.recent()] == ["open", "Two", "three"]
    assert timer.start(timer.recent()[1][0]) and log.running["title"] == "Two"


def test_what_is_paused_is_not_offered_twice(day):
    _store, log, timer, wait = day
    work(log, wait, "one")
    log.start("two")
    wait(60)
    timer.pause()
    assert [name for _id, name in timer.recent()] == ["one"]


def test_one_thing_at_a_time(day):
    _store, log, timer, wait = day
    work(log, wait, "one")
    old = log.entries[0].id
    log.start("two")
    assert not timer.start(old) and log.running["title"] == "two"


def test_an_entry_that_is_gone_starts_nothing(day):
    assert not day[2].start("no such entry") and not day[2].resume()


# ── the menu ──

ALWAYS = ["", "show", "hide", "settings", "", "remove", "quit"]


@pytest.mark.parametrize("now, recent, expected", [
    (Now(), (), ["new", *ALWAYS]),
    (Now(), (("a", "x"), ("b", "y")), ["start", "start", "new", *ALWAYS]),
    (Now(RUNNING, "w", 60), (("a", "x"),), ["time", "pause", "stop", *ALWAYS]),
    (Now(PAUSED, "w", 60), (("a", "x"),), ["time", "resume", "stop", "", "start", *ALWAYS]),
    (Now(BREAK, "", 60), (("a", "x"),), ["time", "stop", *ALWAYS]),
])
def test_the_menu_holds_only_what_fits(now, recent, expected):
    assert actions(tray.menu(now, recent, True)) == expected


def test_a_hidden_day_can_only_be_shown():
    assert "hide" not in actions(tray.menu(Now(), (), False))
    assert "show" in actions(tray.menu(Now(), (), False))


def test_words():
    assert tray.headline(Now(RUNNING, "write", 42 * 60)) == "write · 42m"
    assert tray.headline(Now(PAUSED, "write", 65 * 60)) == "Paused · write · 1h 05m"
    assert tray.headline(Now(BREAK, "", 300)) == "Break · 5m"
    assert tray.tooltip(Now()) == "Day"
    assert tray.menu(Now(), (("a", "x"),), True)[0] == tray.Item("▶ x", "start", "a")
    long = tray.headline(Now(RUNNING, "word " * 50, 60))
    assert len(long) < 50 and "…" in long
    assert "taskbar" in tray.setting_name("win32") and "top bar" in tray.setting_name("linux")


def test_a_name_with_odd_letters_reads_the_same():
    def gnome(text):                # what Qt does to it, and then GNOME's extension
        return re.sub("_([^_])", r"\1", text.replace("&", "_", 1), count=1)
    for name in ("R&D of a_b", "_x", "a__b", "Q&A & more"):
        assert gnome(tray.label(name, "linux")) == name
        assert tray.label(name, "win32").replace("&&", "&") == name


# ── the window ──

def test_a_click():
    assert tray.click(visible=False, front_ago=99) == "show"
    assert tray.click(visible=True, front_ago=99) == "show"     # behind the other windows
    assert tray.click(visible=True, front_ago=0) == "hide"
    assert tray.click(visible=True, front_ago=0.3) == "hide"    # the click itself took the focus


def test_without_a_bar_day_is_never_lost():
    assert tray.without_bar(visible=True, locked=False) == ""
    assert tray.without_bar(visible=False, locked=False) == "show"
    assert tray.without_bar(visible=False, locked=True) == "later"


# ── the pictures ──

def test_every_picture_is_there_and_gets_installed():
    installed = set(updates.app_files(ROOT))
    for state in (IDLE, RUNNING, PAUSED, BREAK):
        for bar in (True, False, None):
            files = tray.icon_files(state, tray.ink(bar))
            assert {16, 22, 24, 32, 48} <= set(files)
            assert {os.path.relpath(p, ROOT).replace(os.sep, "/") for p in files.values()} <= installed
