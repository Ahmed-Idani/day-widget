"""What the icon in the bar shows and what its menu holds (src/parasang/system/tray.py). No screen needed."""
import os
import re
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests")]
from parasang.system import updates  # noqa: E402
from computer import Computer  # noqa: E402
from parasang.system import tray  # noqa: E402
from parasang.system.tray import BREAK, IDLE, PAUSED, RUNNING, Now  # noqa: E402


@pytest.fixture
def pc(tmp_path):
    return Computer(tmp_path)


def actions(items):
    return [i.action for i in items]


# ── the timer ──

def test_start_pause_resume_stop(pc):
    timer = tray.Timer(pc.desk)
    assert timer.now() == Now(IDLE)
    assert timer.start("write")
    pc.wait(120)
    assert timer.now() == Now(RUNNING, "write", 120)
    timer.pause()
    assert timer.now() == Now(PAUSED, "write", 120) and not pc.log.running
    timer.resume()
    assert timer.now().state == RUNNING and pc.log.running["title"] == "write"
    pc.wait(60)
    timer.stop()
    assert timer.now() == Now(IDLE)
    assert [e.secs for e in pc.log.entries] == [120, 60]    # stopping keeps the time


def test_a_pause_survives_a_restart(pc):
    timer = tray.Timer(pc.desk)
    timer.start("write")
    pc.wait(60)
    timer.pause()
    pc.restart(600)
    assert tray.Timer(pc.desk).now() == Now(PAUSED, "write", 60)


def test_the_break_and_what_is_left_of_it(pc):
    timer = tray.Timer(pc.desk)
    timer.start("write")
    pc.wait(25 * 60)
    assert timer.now() == Now(BREAK, "", 5 * 60)
    pc.wait(60)
    assert timer.now().secs == 4 * 60
    timer.stop()
    assert timer.now().state == IDLE


def test_usual_things_without_the_paused_one(pc):
    timer = tray.Timer(pc.desk)
    for days, title in ((3, "one"), (2, "two"), (1, "two"), (4, "three"), (3, "three"), (2, "three")):
        pc.did(title, days, 25)
    assert timer.recent() == ("three", "two", "one")
    timer.start("two")
    pc.wait(60)
    assert not timer.start("one") and pc.log.running["title"] == "two"      # one at a time
    timer.pause()
    assert timer.recent() == ("three", "one")


# ── the menu ──

ALWAYS = ["", "show", "hide", "settings", "", "remove", "quit"]


@pytest.mark.parametrize("now, recent, expected", [
    (Now(), (), ["start", *ALWAYS]),
    (Now(), ("x", "y"), ["start", "start", "start", *ALWAYS]),
    (Now(RUNNING, "w", 60), ("x",), ["time", "pause", "stop", *ALWAYS]),
    (Now(PAUSED, "w", 60), ("x",), ["time", "resume", "stop", "", "start", *ALWAYS]),
    (Now(BREAK, "", 60), ("x",), ["time", "stop", *ALWAYS]),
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
    assert tray.tooltip(Now()) == "Parasang"
    assert tray.menu(Now(), ("x",), True)[:2] == (
        tray.Item("Start", "start"), tray.Item("▶ x", "start", "x"))
    long = tray.headline(Now(RUNNING, "word " * 50, 60))
    assert len(long) < 50 and "…" in long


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
