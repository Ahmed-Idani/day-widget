"""The timer page, the small window and the window itself on Qt's offscreen screen."""
import datetime as dt
import json
import os
import random
import subprocess
import sys
import time

import pytest
from qt_day import ROOT
from PySide6.QtCore import QRect, Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication

from parasang import NAME
from parasang.art.look import SIZES
from parasang.qt import app, window
from parasang.qt.window import window_flags
from parasang.scenes import THEMES

SRC = os.path.join(ROOT, "src")


def test_the_first_page_has_one_big_button(make):
    pc = make()
    assert pc.win.windowTitle() == NAME == "Parasang"
    assert set(pc.spots) == {"main", "choose", "name", "timer", "time", "groups", "settings", "mini"}
    assert not pc.line.isVisible() and not QApplication.focusWidget().inherits("QAbstractButton")


def test_a_name_and_enter_start_it(make):
    pc = make()
    pc.click("name")
    assert pc.line.placeholderText() == "What will you do?" and pc.line.text() == ""
    assert not pc.line.alignment() & Qt.AlignmentFlag.AlignHCenter      # Qt shows no hint in a centred line
    pc.type("Thesis")
    assert pc.log.running["title"] == "Thesis" and not pc.line.isVisible()
    pc.click("name")
    pc.type("Reading")                              # while it runs, Enter only changes the name
    assert pc.log.running["title"] == "Reading" and pc.win.view.moment.state == "running"


def test_stop_says_that_the_time_is_saved(make):
    pc = make()
    pc.click("name")
    pc.type("Thesis")
    pc.wait(125)
    pc.click("stop")
    assert pc.win.said == "Saved 2 min: Thesis" and "name" not in pc.spots
    pc.click("said")
    assert pc.win.said == "" and "name" in pc.spots
    pc.click("start Thesis")
    pc.wait(10)
    pc.click("stop")
    assert pc.win.said.startswith("Saved 1") and pc.win.said.endswith(" s: Thesis")
    pc.click("main")                                # it is never in the way
    assert pc.win.said == "" and pc.log.running


def test_what_was_just_done_can_go_on_with_one_click(make):
    pc = make()
    for name in ("Thesis", "Reading", "Email"):
        for ago in (1, 2, 3):
            pc.did(name, ago, 30)
    pc.click("name")
    pc.type("Write chapter 2")
    pc.wait(60)
    pc.click("stop")
    pc.click("said")
    assert "start Write chapter 2" in pc.spots and sum(key.startswith("start ") for key in pc.spots) >= 2
    pc.click("start Write chapter 2")
    assert pc.log.running["title"] == "Write chapter 2"


def test_a_name_is_set_with_the_button_beside_it(make):
    pc = make()
    pc.click("name")
    pc.type("Thesis", enter=False)
    pc.click("named")
    assert not pc.log.running and pc.win.view.name == "Thesis" and not pc.line.isVisible()
    pc.click("name")
    pc.type("Reading", enter=False)
    pc.click("main")                                # START takes what is being typed
    assert pc.log.running["title"] == "Reading"
    pc.click("name")
    pc.click("named")                               # nothing changed
    assert pc.log.running["title"] == "Reading" and "named" not in pc.spots


def test_a_whole_session_with_the_mouse(make):
    pc = make()
    pc.store.set("minutes", 25)
    pc.click("main")
    assert pc.log.running and pc.win.view.moment.state == "running"
    pc.click("name")
    pc.type("Thesis")
    assert pc.log.running["title"] == "Thesis" and not pc.line.isVisible()
    pc.click("main")
    assert not pc.log.running and pc.win.view.main == "play"
    pc.click("main")
    pc.wait(25 * 60)
    assert pc.win.view.moment.state == "break"
    pc.click("main")
    assert pc.log.running["title"] == "Thesis"
    pc.click("stop")
    pc.click("start Thesis")
    assert pc.log.running["title"] == "Thesis"


def test_a_length(make):
    pc = make()
    pc.click("choose")
    pc.click("90 minutes")
    assert pc.win.view.moment.time == "1:30:00"
    pc.click("choose")
    pc.click("own")
    pc.type("40")
    assert pc.win.view.moment.time == "40:00"
    pc.click("choose")
    pc.click("own")
    pc.type("abc")
    assert pc.win.view.moment.time == "40:00" and pc.win.view.lengths
    pc.click("own")
    pc.press(Qt.Key.Key_Escape)
    assert not pc.line.isVisible() and pc.win.view.lengths
    pc.press(Qt.Key.Key_Escape)
    assert not pc.win.view.lengths


def test_what_is_typed_is_not_lost_by_a_click(make):
    pc = make()
    pc.click("main")
    pc.click("name")
    pc.type("half a na", enter=False)
    pc.wait(3)                                      # the digits go on
    assert pc.line.isVisible() and pc.line.text() == "half a na"
    pc.win.set_awake(True)
    pc.win.changed.emit()
    assert pc.line.text() == "half a na"
    pc.click("main")
    assert pc.win.view.name == "half a na" and pc.win.view.main == "play"
    pc.click("name")
    pc.type("not this", enter=False)
    QTest.keyClick(pc.line, Qt.Key.Key_Escape)
    pc.settle()
    assert pc.win.view.name == "half a na" and not pc.line.isVisible()
    pc.click("name")
    pc.type("at the end", enter=False)
    pc.restart()
    assert pc.win.view.name == "at the end"         # closing counts, too


def test_double_clicks(make):
    pc = make()
    pc.click("main")
    pc.click("main", wait=0.05)
    pc.click("stop", wait=0.05)
    pc.click("main", wait=0.05)
    assert pc.win.view.moment.state == "running"
    pc.click("main")
    pc.click("main", wait=0.05)
    assert pc.win.view.moment.state == "paused"
    pc.click("stop")
    pc.click("main", wait=0.05)                     # START has come under the pointer
    assert pc.win.view.main == "start"


def test_everything_with_the_keyboard(make):
    pc = make()
    pc.press(Qt.Key.Key_Space)
    assert pc.win.view.moment.state == "running"
    pc.press(Qt.Key.Key_Return)
    assert pc.win.view.moment.state == "paused"
    reached = set()
    for _ in range(12):
        pc.press(Qt.Key.Key_Tab)
        hot = QApplication.focusWidget()
        if isinstance(hot, QAbstractButton):
            reached.add(hot.spot.key)
    assert reached == set(pc.spots)
    while QApplication.focusWidget().spot.key != "stop":
        pc.press(Qt.Key.Key_Tab)
    pc.press(Qt.Key.Key_Space)
    assert pc.win.view.main == "start"
    assert not isinstance(QApplication.focusWidget(), QAbstractButton)   # that one is gone


def test_a_held_key_is_one_press(make):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    pc = make()
    pc.wait(1)
    for i in range(4):
        QApplication.sendEvent(pc.win.card, QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " ", i > 0))
        pc.wait(1)
    assert pc.win.view.moment.state == "running"


@pytest.mark.parametrize("page", ["timer", "time", "groups", "settings"])
def test_every_button_says_what_it_is(make, page):
    pc = make()
    pc.did("Thesis", 0, 50)
    if page != "timer":
        pc.click(page)
    shown = [h for h in pc.win.card.hots.values() if h.isVisible()]
    assert len(shown) >= 5 and all(len(h.accessibleName()) > 1 and h.toolTip() for h in shown)
    w, h = pc.win.card.width(), pc.win.card.height()
    assert all(b.x() >= -8 and b.y() >= -8 and b.geometry().right() < w + 8 and b.geometry().bottom() < h + 8
               and b.width() >= 20 and b.height() >= 20 for b in shown)


def test_away(make):
    pc = make()
    pc.click("main")
    pc.wait(120)
    pc.wait(15 * 60, away=True)
    pc.wait(40)
    assert {"note keep", "note remove", "main", "stop"} <= set(pc.spots)
    pc.click("note keep")
    assert "note keep" not in pc.spots and pc.win.view.moment.state == "running"


def test_the_small_window(make):
    pc = make()
    pc.click("main")
    pc.click("mini")
    assert pc.win.size().toTuple() == SIZES["m"].mini and pc.win.page.name == "mini"
    pc.click("main")
    assert pc.win.view.moment.state == "paused"
    pc.wait(30)
    pc.restart()
    assert pc.win.page.name == "mini"               # remembered
    QTest.mouseDClick(pc.win.card, Qt.MouseButton.LeftButton, pos=pc.win.card.rect().center())
    pc.settle()
    assert pc.win.page.name == "timer" and pc.win.size().toTuple() == SIZES["m"].card
    pc.restart()
    assert pc.win.page.name == "timer"


def test_the_goal(make):
    pc = make()
    pc.store.set_goal(30)
    pc.did("a", 0, 25, hour=7)
    pc.click("main")
    pc.wait(6 * 60)
    assert pc.win.scene._playing() == "goal"
    pc.click("stop")
    assert list(pc.spots) == ["main"] and pc.win.view.party
    pc.wait(19)
    assert pc.win.view.party
    pc.wait(2)
    assert "choose" in pc.spots                     # it goes by itself, and with a click
    pc.desk.party_day = pc.store.key
    pc.win.refresh()
    pc.click("main")
    assert "choose" in pc.spots


def test_old_tasks_are_told_once_and_exported(make, tmp_path):
    days = {"2026-12-28": [{"id": "a", "title": "Écrire", "prio": 1, "done": False}]}
    (tmp_path / "data.json").write_text(json.dumps({"days": days, "settings": {}}))
    pc = make()
    pc.win.ask_path = lambda name: ""
    pc.click("note export")
    assert "note export" in pc.spots                # changed their mind: it is still there
    pc.win.ask_path = lambda name: str(tmp_path / name)
    pc.click("note export")
    assert "Écrire" in (tmp_path / "parasang-tasks-2026-12-29.csv").read_text(encoding="utf-8-sig")
    assert "note export" not in pc.spots
    for page in ("time", "groups", "settings", "timer"):
        pc.click(page)
    pc.click("main")
    pc.wait(26 * 60)
    pc.sleep(2 * 86400)
    pc.wait(60)
    pc.restart(60)
    assert "note export" not in pc.spots
    assert json.loads((tmp_path / "data.json").read_text())["days"] == days


def test_nothing_about_tasks_is_left(make):
    """No word of it on any page, once the message is gone."""
    pc = make()
    said = []
    for page in ("time", "groups", "settings", "timer"):
        pc.click(page)
        said += [s.says for s in pc.spots.values()]
    assert not [s for s in said if "task" in s.lower().replace("taskbar", "")]


@pytest.mark.parametrize("name", ["كتابة الرسالة", "日本語", "Žluťoučký kůň", "x" * 300, "a  b\tc", "<b>&amp;</b>", "🐪"])
def test_any_name(make, name):
    pc = make()
    pc.click("main")
    pc.click("name")
    pc.line.setText(name)
    QTest.keyClick(pc.line, Qt.Key.Key_Return)
    pc.settle()
    assert pc.win.view.name
    odd = name in ("كتابة الرسالة", "日本語", "🐪")
    assert bool(pc.win.card.paper.labels) == odd     # written by the system, not as boxes
    pc.click("mini")
    assert bool(pc.win.card.paper.labels) == odd
    pc.click("big")
    pc.wait(120)
    pc.click("stop")
    assert bool(pc.win.card.paper.labels) == odd
    pc.click("time")
    pc.click("settings")


@pytest.mark.parametrize("size", ["s", "m", "l"])
@pytest.mark.parametrize("theme", list(THEMES))
def test_sizes_and_themes(make, size, theme):
    pc = make()
    pc.did("Thesis", 1, 100)
    pc.win.set_setting("size", size)
    pc.win.set_setting("theme", theme)
    assert pc.win.size().toTuple() == SIZES[size].card
    for page in ("time", "groups", "settings", "timer"):
        pc.click(page)
    pc.click("main")
    pc.click("mini")
    assert pc.win.size().toTuple() == SIZES[size].mini


def test_no_frames_with_animations_off(make):
    pc = make()
    pc.click("main")
    assert pc.win.frames.interval is not None
    pc.win.set_setting("anim", False)
    assert pc.win.frames.interval is None
    pc.wait(3)
    assert pc.win.frames.interval is None
    pc.win.set_setting("anim", True)
    assert pc.win.frames.interval is not None


def test_frames_only_while_something_can_be_seen(make):
    pc = make()
    pc.click("main")
    pc.click("time")
    assert pc.win.frames.interval is None
    pc.click("timer")
    assert pc.win.frames.interval is not None
    pc.win.put_away()
    assert pc.win.frames.interval is None
    pc.win.present()
    assert pc.win.frames.interval is not None


def test_how_often_it_looks_at_the_clock(make):
    pc = make()
    pc.store.set("minutes", 25)
    assert pc.win._second.interval() == window.SLOWLY
    pc.click("main")
    assert pc.win._second.interval() <= 1015
    pc.win.put_away()
    assert pc.win._second.interval() == window.UNSEEN
    pc.wait(24 * 60 + 53)
    assert 0 < pc.win._second.interval() < 8000      # the end comes on time
    pc.win.present()


def test_the_clock_runs_at_once_after_another_page(make):
    pc = make()
    pc.click("main")
    for page in ("time", "groups", "settings"):
        pc.click(page)
        pc.wait(1)
        assert pc.win._second.interval() == window.UNSEEN
        pc.click("timer")
        assert pc.win._second.interval() <= 1015, page      # not only when the 15 seconds are over


def test_the_clock_goes_on_while_nobody_draws(make):
    pc = make()
    pc.store.set("minutes", 25)
    pc.click("main")
    pc.win.put_away()
    pc.wait(26 * 60)
    pc.win.present()
    assert pc.win.view.moment.state == "break"


# ── the world is not always kind ──

def test_sleep_and_midnight(make):
    pc = make(start=dt.datetime(2026, 12, 29, 23, 50, tzinfo=dt.timezone.utc))
    pc.click("main")
    pc.wait(300)
    pc.sleep(3 * 3600)
    pc.wait(20)
    assert "note keep" in pc.spots
    pc.click("note remove")
    pc.click("stop")
    pc.click("time")
    assert pc.win.page._ago() == 0
    pc.sleep(86400)
    pc.wait(40)
    pc.click("timer")


def test_the_clock_goes_back(make):
    pc = make()
    pc.click("main")
    pc.wait(300)
    pc.sleep(-7200)
    pc.wait(60)
    pc.click("stop")
    pc.sleep(-3 * 86400)
    pc.wait(60)
    for page in ("time", "timer"):
        pc.click(page)
    pc.click("main")
    assert pc.log.running


def test_a_full_disk(make, monkeypatch):
    pc = make()
    pc.click("main")

    def full(*_a):
        raise OSError(28, "No space left on device")
    real = os.replace
    monkeypatch.setattr(os, "replace", full)
    pc.wait(70)
    assert pc.win.view.note.what == "problem" and pc.win.view.moment.state == "running"
    for page in ("time", "settings"):
        pc.click(page)
    for key in ("anim", "sounds", "goal", "theme", "size"):
        pc.click(key)
    pc.click("timer")
    pc.click("mini")
    pc.click("big")
    pc.click("main")
    pc.click("main")
    monkeypatch.setattr(os, "replace", real)
    pc.wait(130)
    assert pc.win.view.note is None


@pytest.mark.parametrize("text", ["{oops", "[]", '{"days": 5}', "", "null"])
def test_broken_files(make, tmp_path, text):
    for name in ("data.json", "time.json", "account.json", "sync.json"):
        (tmp_path / name).write_text(text)
    pc = make()
    pc.click("main")
    assert pc.log.running


@pytest.mark.parametrize("seed", range(6))
def test_anything_in_any_order(make, seed, monkeypatch):
    """Clicks, keys, time and sleep at random. Nothing may go wrong, and no time may be lost."""
    r = random.Random(seed)
    pc = make()
    pc.win.ask_path = lambda _name: ""
    pc.win.account = Nobody()
    pc.did("Thesis", 2, 100)
    pc.did("كتابة", 1, 30)
    keys = [Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Escape, Qt.Key.Key_Tab, Qt.Key.Key_Left,
            Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_A, Qt.Key.Key_1, Qt.Key.Key_Backspace]
    for _ in range(260):
        what = r.random()
        if what < 0.55:
            shown = [k for k, h in pc.win.card.hots.items() if h.isVisible()]
            pc.click(r.choice(shown), wait=r.choice((0, 0.1, 1, 1)))
        elif what < 0.8:
            QTest.keyClick(QApplication.focusWidget() or pc.win.card, r.choice(keys))
        elif what < 0.9:
            pc.wait(r.choice((1, 40, 700)), away=r.random() < 0.3)
        elif what < 0.93:
            pc.sleep(r.choice((100, 4000, 90000, -500)))
        elif what < 0.95:
            pc.restart(r.choice((1, 5000)))
            pc.win.ask_path = lambda _name: ""
            pc.win.account = Nobody()
        elif what < 0.97:
            pc.win.put_away()
            pc.wait(5)
            pc.win.present()
        else:
            pc.win.card.next_frame()
        pc.settle()
        assert not pc.log.running or pc.win.desk.focus.view().state == "run"
    assert not pc.store.data["days"]


class Nobody:
    """An account nobody signs in to."""
    signed_in, token = False, None

    def sign_in(self, *_a):
        pass


# ── the window ──

def test_the_position_is_saved(make, tmp_path):
    pc = make()
    pc.win.move(123, 77)
    data_file = tmp_path / "data.json"
    deadline = time.monotonic() + 5
    saved_pos = None
    while time.monotonic() < deadline:
        try:
            saved_pos = json.loads(data_file.read_text(encoding="utf-8")).get("pos")
        except (OSError, json.JSONDecodeError):
            pass
        if saved_pos == [123, 77]:
            break
        QTest.qWait(20)
    assert saved_pos == [123, 77]
    pc.restart()
    assert pc.win.pos().toTuple() == (123, 77)
    pc.store.set_position(-9000, -9000)             # a monitor that is gone
    pc.restart()
    assert pc.win.y() == QApplication.primaryScreen().availableGeometry().y() + 60


class Small:
    """A screen of this many pixels, as Windows with 150 % scaling on a small laptop."""

    def __init__(self, w, h):
        self.room = QRect(0, 0, w, h)

    def availableGeometry(self):
        return self.room


@pytest.mark.parametrize("room, card", [
    ((1280, 752), (540, 657)),          # all of L
    ((910, 480), (360, 438)),           # 1366 x 768 with 150 %
    ((640, 376), (300, 368)),           # 1280 x 800 with 200 %
    ((320, 200), (300, 368)),           # nothing fits: the smallest, with its top
])
def test_all_of_it_is_on_a_small_screen(make, monkeypatch, room, card):
    monkeypatch.setattr(window.QGuiApplication, "screenAt", lambda _p: Small(*room))
    pc = make()
    pc.store.set("size", "l")
    pc.store.set_position(room[0] - 100, room[1] - 60)
    pc.restart()
    assert pc.win.card.size().toTuple() == card and pc.store.settings["size"] == "l"
    assert pc.win.pos().toTuple() == (room[0] - card[0], max(0, room[1] - card[1]))
    for on in (True, False):
        pc.win.mini(on)
        assert pc.win.x() + pc.win.card.width() <= room[0]


def test_the_scaling_changes_while_it_is_open(make, monkeypatch):
    pc = make()
    pc.win.set_setting("size", "l")
    pc.win.move(200, 100)
    monkeypatch.setattr(window.QGuiApplication, "screenAt", lambda _p: Small(910, 480))
    QApplication.primaryScreen().availableGeometryChanged.emit(QRect(0, 0, 910, 480))
    pc.settle(700)
    assert pc.win.card.size().toTuple() == (360, 438)
    assert pc.win.pos().toTuple() == (200, 42)


@pytest.mark.parametrize("system, tool, bottom", [
    ("linux", True, False),          # GNOME: never "stays on bottom" (AGENTS.md)
    ("win32", True, True),
    ("darwin", False, True),         # a Tool window hides when the app is inactive
])
def test_window_kind_per_system(system, tool, bottom):
    flags = window_flags(system)
    assert bool(flags & Qt.WindowType.FramelessWindowHint)
    assert (flags & Qt.WindowType.Tool == Qt.WindowType.Tool) == tool
    assert bool(flags & Qt.WindowType.WindowStaysOnBottomHint) == bottom


# ───────────────────────── the program ─────────────────────────

def run(args, tmp_path, timeout=60, **env):
    return subprocess.run([sys.executable, "-m", "parasang.qt.app", *args], cwd=SRC,
                          timeout=timeout, capture_output=True,
                          env=dict(os.environ, PARASANG_DATA=str(tmp_path / "d.json"),
                                   QT_QPA_PLATFORM="offscreen", **env))


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


@pytest.mark.parametrize("theme", list(THEMES))
@pytest.mark.parametrize("event", [None, "goal", "rare"])
def test_snapshot(tmp_path, theme, event):
    out = tmp_path / "x.png"
    env = {"PARASANG_THEME": theme, "PARASANG_NOW": "2026-12-19T21:00"}
    if event:
        env["PARASANG_EVENT"] = event
    assert run(["--snapshot", str(out)], tmp_path, **env).returncode == 0
    assert png_size(out)[0] == SIZES["m"].card[0] + 80
    assert not (tmp_path / "d.json").exists()           # a picture saves nothing


def test_snapshot_of_every_page_and_of_none(tmp_path):
    for view in ("mini", "time", "groups", "settings"):
        out = tmp_path / f"{view}.png"
        assert run(["--snapshot", str(out), view], tmp_path).returncode == 0 and png_size(out)
    done = run(["--snapshot", str(tmp_path / "x.png"), "history"], tmp_path)
    assert done.returncode == 2 and b"timer" in done.stderr


def test_broken_data_file_still_opens(tmp_path):
    (tmp_path / "d.json").write_text("{oops", encoding="utf-8")
    assert run(["--snapshot", str(tmp_path / "x.png")], tmp_path).returncode == 0
    assert any(p.name.startswith("d.json.broken-") for p in tmp_path.iterdir())


def test_starting_it_again_does_not_open_a_second_one(tmp_path):
    env = dict(os.environ, PARASANG_DATA=str(tmp_path / "d.json"), QT_QPA_PLATFORM="offscreen",
               USER=f"day-test-{os.getpid()}", USERNAME=f"day-test-{os.getpid()}")
    first = subprocess.Popen([sys.executable, "-m", "parasang.qt.app"], cwd=SRC, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 20
        while not (tmp_path / "d.json").exists() and time.time() < deadline:
            time.sleep(0.1)                 # it saves today's list once it is up
        time.sleep(0.5)
        second = subprocess.run([sys.executable, "-m", "parasang.qt.app"], cwd=SRC, env=env,
                                timeout=20, capture_output=True)
        assert second.returncode == 0
        assert first.poll() is None         # the first one is still running
    finally:
        first.terminate()
        first.wait(10)


def tell(name, *words):
    """What another program does: connect, write, go."""
    conn = QLocalSocket()
    conn.connectToServer(name)
    assert conn.waitForConnected(2000)
    for word in words:
        conn.write(word)
        conn.waitForBytesWritten(300)
    return conn


class Window:
    def __init__(self):
        self.did = []

    def present(self):
        self.did.append("shown")

    def close(self):
        self.did.append("closed")


@pytest.mark.parametrize("words, does", [
    ((b"close",), "closed"), ((b"cl", b"ose"), "closed"), ((b"close\n",), "closed"), ((b"show",), "shown"),
    ((b"closet",), "shown"), ((b"\xff\x00" * 5000,), "shown"), ((), "shown")])
@pytest.mark.parametrize("stays", [True, False])
def test_what_a_knock_asks_for(make, words, does, stays):
    make()                                          # there is an app
    server, win, name = QLocalServer(), Window(), f"day-knock-{os.getpid()}"
    QLocalServer.removeServer(name)
    assert server.listen(name)
    app.answer_knocks(server, win)
    conn = tell(name, *words)
    if not stays:
        conn.disconnectFromServer()
    end = time.time() + 5
    while not win.did and time.time() < end:
        QTest.qWait(10)
    QTest.qWait(50)
    assert win.did == [does]                        # once
    server.close()


def test_closing_the_window_ends_the_program(tmp_path):
    # A Qt.Tool window does not count as a "last window" by default: Alt+F4
    # would leave an invisible process behind.
    driver = tmp_path / "close_soon.py"
    driver.write_text(f"""
import sys
sys.path.insert(0, {os.path.join(ROOT, 'src')!r})
from PySide6.QtCore import QTimer
from parasang.qt import app, window
show = window.Window.show
def show_then_close(self):
    show(self)
    QTimer.singleShot(500, self.close)
window.Window.show = show_then_close
sys.exit(app.main([]))
""", encoding="utf-8")
    env = dict(os.environ, PARASANG_DATA=str(tmp_path / "d.json"), QT_QPA_PLATFORM="offscreen",
               USER=f"day-close-{os.getpid()}", USERNAME=f"day-close-{os.getpid()}")
    try:
        done = subprocess.run([sys.executable, str(driver)], env=env, timeout=20,
                              capture_output=True)
    except subprocess.TimeoutExpired:
        pytest.fail("still running after its window was closed")
    assert done.returncode == 0


@pytest.mark.parametrize("how", ["SIGTERM", "close"])
def test_asked_to_close_it_saves_the_running_time_and_goes(tmp_path, how):
    if how == "SIGTERM" and sys.platform == "win32":
        pytest.skip("Windows has none")
    # SIGTERM comes from the installer or a logout (src/parasang/system/onlyone.py), the word from Windows' installer.
    data = tmp_path / "data.json"
    user = f"day-term-{os.getpid()}"
    env = dict(os.environ, PARASANG_DATA=str(data), QT_QPA_PLATFORM="offscreen",
               USER=user, USERNAME=user)
    env.pop("WAYLAND_DISPLAY", None)
    driver = tmp_path / "parasang/__main__.py"
    driver.parent.mkdir()
    driver.write_text(f"""
import sys
sys.path.insert(0, {os.path.join(ROOT, 'src')!r})
from parasang.qt import app, window
show = window.Window.show
def show_and_track(self):
    show(self)
    self.log.start("reading")
    print("up", flush=True)
window.Window.show = show_and_track
sys.exit(app.main([]))
""", encoding="utf-8")
    p = subprocess.Popen([sys.executable, str(driver)], env=env, stdout=subprocess.PIPE, text=True)
    try:
        assert p.stdout.readline().strip() == "up"
        pid = (tmp_path / "data.json.lock").read_text().strip()
        assert pid == str(p.pid) or sys.platform == "win32" and pid.isdigit()   # there, a venv's python starts another
        time.sleep(1.5)
        if how == "SIGTERM":
            p.terminate()
        else:
            tell(f"parasang-{user}", b"close")
        assert p.wait(5) == 0
    finally:
        p.kill()
        p.stdout.close()
    running = json.loads((tmp_path / "time.json").read_text())["running"]
    assert running["title"] == "reading" and running["secs"] >= 1


@pytest.mark.parametrize("theme", ["desert", "sea", "forest", "wonders", "nightrain"])
def test_the_pencil_is_only_where_a_name_is(make, theme):
    pc = make()
    pc.win.set_setting("theme", theme)
    pc.click("main")
    assert "name" in pc.spots
    pc.win.scene.rare()                             # some of these pictures have no name
    pc.win.card.next_frame()
    assert ("name" in pc.spots) == (pc.win.scene.name_at is not None)
