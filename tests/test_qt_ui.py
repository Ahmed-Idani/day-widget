"""The Qt UI (day/qt/), on Qt's offscreen screen: no display needed.

Skipped without PySide6.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import nightshift  # noqa: E402
import themes  # noqa: E402
from day.qt import widgets  # noqa: E402
from day.qt.window import DayWindow, window_flags  # noqa: E402
from day.viewmodels import ADD_PLACEHOLDER, FIRST_PLACEHOLDER  # noqa: E402
from day_core import Store  # noqa: E402
from look import SIZE_W  # noqa: E402

TODAY = dt.date(2026, 12, 19)


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def make(tmp_path):
    """A window over a fresh data file; `days` are keyed by days ago."""
    windows = []

    def make(days=None, settings=None, pos=None):
        path = tmp_path / "data.json"
        data = {"days": {(TODAY - dt.timedelta(days=ago)).isoformat(): tasks
                         for ago, tasks in (days or {}).items()}}
        if settings:
            data["settings"] = settings
        if pos:
            data["pos"] = pos
        path.write_text(json.dumps(data), encoding="utf-8")
        clock = [TODAY]
        win = DayWindow(Store(str(path), clock=lambda: clock[0]))
        win.clock = clock                   # tests move the day on through this
        win.show()
        QTest.qWait(10)
        windows.append(win)
        return win
    yield make
    for win in windows:
        win.frames.stop()
        win.close()
        win.deleteLater()
    QTest.qWait(10)


def rows(win):
    layout = win.page.rows
    return [layout.itemAt(i).widget() for i in range(layout.count())]


def row(win, title):
    return next(r for r in rows(win) if r.r.title == title)


def labels(widget):
    return [w.text() for w in widget.findChildren(QLabel)]


def task(title, prio=2, done=False, **kw):
    return {"id": title.replace(" ", "-"), "title": title, "prio": prio, "done": done, **kw}


def click(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    QTest.qWait(20)


def click_name(r):
    """On the name of a row, as the pointer does it."""
    QTest.mouseClick(r, Qt.MouseButton.LeftButton, pos=r.name.geometry().center())
    QTest.qWait(20)


def test_add_a_task(make):
    win = make()
    assert win.page.entry.placeholderText() == FIRST_PLACEHOLDER
    QTest.keyClicks(win.page.entry, "call the bank ~30m")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    assert [(t["title"], t["prio"]) for t in win.store.tasks] == [("call the bank ~30m", 2)]
    assert win.page.entry.text() == "" and win.page.entry.placeholderText() == ADD_PLACEHOLDER
    QTest.keyClicks(win.page.entry, "read")
    click(next(b for b in win.page.findChildren(widgets.Button) if b.text() == "ADD"))
    assert [r.r.title for r in rows(win)] == ["call the bank ~30m", "read"]


def test_the_mark_makes_the_next_task_important(make):
    win = make()
    click(win.page.important)
    for text in ("rent", "plants"):
        QTest.keyClicks(win.page.entry, text)
        QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    assert {t["title"]: t["prio"] for t in win.store.tasks} == {"rent": 1, "plants": 2}
    assert not win.page.important.on                    # for one task only


def test_the_tabs_go_everywhere(make):
    win = make({0: [task("walk")]})
    for name in ("time", "groups", "settings", "today"):
        click(win.page.tabs[name])
        assert win.page_name == name and win.page.tabs[name].here
        assert sum(t.here for t in win.page.tabs.values()) == 1
        assert win.page.width() == win.look.card_w


def test_tick_a_task(make):
    win = make({0: [task("walk"), task("read")]})
    QTest.mouseClick(row(win, "walk").check, Qt.MouseButton.LeftButton)
    QTest.qWait(200)
    assert [t["done"] for t in win.store.tasks if t["title"] == "walk"] == [True]
    assert win.page.ring.target == 0.5
    assert win.scene.worm is not None              # a worm breaches
    assert win.frames.interval == 33               # and the frames speed up for it


def test_finishing_the_day_starts_the_finale(make):
    win = make({0: [task("walk")]})
    QTest.mouseClick(row(win, "walk").check, Qt.MouseButton.LeftButton)
    assert win.scene.worm[4] is True               # the big worm
    assert win.scene.sparks
    assert win.page.ring.flash > 0


def test_no_show_and_no_timer_with_animations_off(make):
    win = make({0: [task("walk")]}, settings={"anim": False})
    assert win.frames.interval is None
    QTest.mouseClick(row(win, "walk").check, Qt.MouseButton.LeftButton)
    assert win.scene.worm is None and not win.scene.active
    assert win.frames.interval is None


def test_idle_frames_are_slow(make):
    win = make({0: [task("walk")]})
    assert win.frames.interval >= 250


def test_night_shift(make):
    win = make({0: [task("walk"), task("read")]}, settings={"theme": "nightshift", "pixel": 3})
    assert win.scene is win.scenes["nightshift"]
    assert win.page.gap.height() == 23 * 3 + 12
    assert win.frames.interval == nightshift.IDLE_MS
    QTest.mouseClick(row(win, "walk").check, Qt.MouseButton.LeftButton)
    assert win.scene.progress == (1, 2)
    assert win.frames.interval == nightshift.BUSY_MS     # Cron cheers


def test_important_or_not(make):
    win = make({0: [task("walk", prio=3)]})
    click(row(win, "walk").flag)
    assert win.store.tasks[0]["prio"] == 1 and row(win, "walk").flag.on
    click(row(win, "walk").flag)
    assert win.store.tasks[0]["prio"] == 2


def test_delete_only_while_the_row_is_hovered(make):
    win = make({0: [task("walk")]})
    r = row(win, "walk")
    QTest.mouseClick(r.dele, Qt.MouseButton.LeftButton)              # invisible: nothing
    assert win.store.tasks
    r.enterEvent(None)
    QTest.mouseClick(r.dele, Qt.MouseButton.LeftButton)
    assert win.store.tasks == []


def test_rename_and_cancel(make):
    win = make({0: [task("walk")]})
    click_name(row(win, "walk"))
    edit = row(win, "walk").edit
    assert edit.hasFocus() and edit.selectedText() == "walk"
    QTest.keyClicks(edit, "long walk")
    QTest.keyClick(edit, Qt.Key.Key_Return)
    QTest.qWait(20)
    assert win.store.tasks[0]["title"] == "long walk" and win.editing is None
    click_name(row(win, "long walk"))
    edit = row(win, "long walk").edit
    QTest.keyClicks(edit, "nope")
    QTest.keyClick(edit, Qt.Key.Key_Escape)
    QTest.qWait(20)
    assert win.store.tasks[0]["title"] == "long walk"
    assert not hasattr(row(win, "long walk"), "edit")


def test_a_name_being_typed_survives_everything_else(make):
    """Another task, the timer or another page: what was typed is kept."""
    win = make({0: [task("a"), task("b"), task("x"), task("y")]})
    for old, new, away in (("a", "a0", lambda: click(row(win, "b").flag)),
                           ("a0", "a1", lambda: win.page.delete("x")),
                           ("a1", "a", lambda: (click(row(win, "y").check), QTest.qWait(160))),
                           ("a", "a2", lambda: click_name(row(win, "b"))),
                           ("b", "b2", lambda: win.page.track("a")),
                           ("a2", "a3", lambda: win.show_page("time"))):
        if win.page.editing != old:
            click_name(row(win, old))
        row(win, old).edit.setText(new)
        away()
        QTest.qWait(20)
        assert new in [t["title"] for t in win.store.tasks]
    assert win.log.running["title"] == "a3"


def test_done_tasks_are_not_renamed(make):
    win = make({0: [task("walk", done=True)]})
    click_name(row(win, "walk"))
    assert win.editing is None


def test_dropping_a_task_on_another_moves_it(make):
    win = make({0: [task("a", prio=1), task("b", prio=1), task("c", prio=3)]})
    win.page.pending_drop = ("c", "a", True)       # what TaskRow.dropEvent records
    win.page.apply_drop()
    assert [r.r.title for r in rows(win)] == ["c", "a", "b"]
    assert win.store.find("c")["prio"] == 1       # it takes the priority of where it lands


def test_the_drag_picture_is_the_row_on_ground(make):
    win = make({0: [task("walk")]})
    r = row(win, "walk")
    picture = win.page.drag_picture(r)
    assert (picture.width(), picture.height()) == (r.width() + 16, r.height())


def test_carried_tasks_say_since_when(make):
    win = make({1: [task("bug"), task("passport", prio=1, **{"from": "2026-12-15"})]})
    assert "↪ from yesterday" in labels(row(win, "bug"))
    assert "↪ 5th day" in labels(row(win, "passport"))


def test_the_line_under_the_date(make):
    win = make()
    assert win.page.line.isHidden() and win.page.ring.isHidden()       # nothing to say
    win = make({2: [task("a", done=True)], 1: [task("b", done=True)], 0: [task("c")]})
    assert win.page.line.text() == "2 days in a row"
    win = make({0: [task("c", done=True)]})
    assert win.page.line.text() == themes.THEMES["desert"]["all_done"]


def test_markup_in_a_title_is_shown_as_text(make):
    win = make({0: [task("old & <b>markup</b>")]})
    title = row(win, "old & <b>markup</b>").findChild(widgets.Elided)
    assert title.text == "old & <b>markup</b>"


def test_long_lists_scroll_and_long_titles_are_cut(make):
    win = make({0: [task(f"{i} " + "x" * 400, prio=i % 3 + 1) for i in range(60)]})
    QTest.qWait(20)
    assert win.width() == win.look.card_w
    assert win.page.scroll.height() == 380
    assert win.height() < 800


@pytest.mark.parametrize("theme", list(themes.THEMES))
@pytest.mark.parametrize("size", list(SIZE_W))
def test_sizes(make, theme, size):
    """The old interface's pixel size is not used, and not lost."""
    win = make({0: [task("walk")]}, settings={"theme": theme, "size": size, "pixel": 4})
    assert win.width() == SIZE_W[size]
    assert win.page.gap.height() == themes.THEMES[theme]["gap"](3)
    win.set_setting("anim", False)
    assert Store(win.store.path).settings["pixel"] == 4


def test_a_removed_theme_opens_in_the_desert(make):
    win = make(settings={"theme": "frosted"})
    assert win.look.theme_key == "desert" and win.scene is win.scenes["desert"]


def test_the_scene_strip_and_ring_centre(make):
    win = make({0: [task("walk")]})
    gap = win.page.gap
    assert win.page.horizon(win.card) == gap.y() + gap.height() - 12
    cx, cy = win.page.ring_center(win.card)
    assert 0 < cx < win.width() and 0 < cy < gap.y()


def test_the_position_is_saved(make, tmp_path):
    win = make()
    win.move(123, 77)
    QTest.qWait(800)
    saved = json.loads((tmp_path / "data.json").read_text(encoding="utf-8"))
    assert saved["pos"] == [123, 77]


def test_the_saved_position_is_used_if_it_is_on_a_screen(make):
    assert make(pos=[40, 50]).pos().toTuple() == (40, 50)
    lost = make(pos=[-9000, -9000])               # a monitor that is gone
    screen = QApplication.primaryScreen().availableGeometry()
    assert lost.y() == screen.y() + 60


def test_a_new_day_carries_the_open_tasks_over(make):
    win = make({0: [task("walk"), task("read", done=True)]})
    win.clock[0] = TODAY + dt.timedelta(days=1)
    win._midnight_check()
    assert [r.r.title for r in rows(win)] == ["walk"]
    assert "↪ from yesterday" in labels(rows(win)[0])


def test_no_new_day_in_the_middle_of_a_drag(make):
    win = make({0: [task("walk")]})
    win.clock[0] = TODAY + dt.timedelta(days=1)
    win.page.dragging = True
    before = rows(win)
    win._midnight_check()
    assert rows(win) == before                    # the dragged row must survive
    win.page.dragging = False
    win._midnight_check()
    assert "↪ from yesterday" in labels(rows(win)[0])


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
    return subprocess.run([sys.executable, "-m", "day.qt.app", *args], cwd=ROOT,
                          timeout=timeout, capture_output=True,
                          env=dict(os.environ, DAY_WIDGET_DATA=str(tmp_path / "d.json"),
                                   QT_QPA_PLATFORM="offscreen", **env))


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


@pytest.mark.parametrize("theme", list(themes.THEMES))
@pytest.mark.parametrize("event", [None, "worm", "done"])
def test_snapshot(tmp_path, theme, event):
    out = tmp_path / "x.png"
    env = {"DAY_WIDGET_THEME": theme, "DAY_WIDGET_TODAY": "2026-12-19"}
    if event:
        env["DAY_WIDGET_EVENT"] = event
    assert run(["--snapshot", str(out)], tmp_path, **env).returncode == 0
    assert png_size(out)[0] == SIZE_W["m"] + 80
    if (tmp_path / "d.json").exists():                  # a preview never saves a position
        assert json.loads((tmp_path / "d.json").read_text(encoding="utf-8")).get("pos") is None


def test_snapshot_of_every_page_and_of_none(tmp_path):
    for view in ("time", "groups", "settings"):
        out = tmp_path / f"{view}.png"
        assert run(["--snapshot", str(out), view], tmp_path).returncode == 0 and png_size(out)
    done = run(["--snapshot", str(tmp_path / "x.png"), "history"], tmp_path)
    assert done.returncode == 2 and b"today" in done.stderr


def test_broken_data_file_still_opens(tmp_path):
    (tmp_path / "d.json").write_text("{oops", encoding="utf-8")
    assert run(["--snapshot", str(tmp_path / "x.png")], tmp_path).returncode == 0
    assert any(p.name.startswith("d.json.broken-") for p in tmp_path.iterdir())


def test_starting_it_again_does_not_open_a_second_one(tmp_path):
    env = dict(os.environ, DAY_WIDGET_DATA=str(tmp_path / "d.json"), QT_QPA_PLATFORM="offscreen",
               USER=f"day-test-{os.getpid()}", USERNAME=f"day-test-{os.getpid()}")
    first = subprocess.Popen([sys.executable, "-m", "day.qt.app"], cwd=ROOT, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 20
        while not (tmp_path / "d.json").exists() and time.time() < deadline:
            time.sleep(0.1)                 # it saves today's list once it is up
        time.sleep(0.5)
        second = subprocess.run([sys.executable, "-m", "day.qt.app"], cwd=ROOT, env=env,
                                timeout=20, capture_output=True)
        assert second.returncode == 0
        assert first.poll() is None         # the first one is still running
    finally:
        first.terminate()
        first.wait(10)


def test_closing_the_window_ends_the_program(tmp_path):
    # A Qt.Tool window does not count as a "last window" by default: Alt+F4
    # would leave an invisible process behind.
    driver = tmp_path / "close_soon.py"
    driver.write_text(f"""
import sys
sys.path.insert(0, {ROOT!r})
from PySide6.QtCore import QTimer
from day.qt import app, window
show = window.DayWindow.show
def show_then_close(self):
    show(self)
    QTimer.singleShot(500, self.close)
window.DayWindow.show = show_then_close
sys.exit(app.main([]))
""", encoding="utf-8")
    env = dict(os.environ, DAY_WIDGET_DATA=str(tmp_path / "d.json"), QT_QPA_PLATFORM="offscreen",
               USER=f"day-close-{os.getpid()}", USERNAME=f"day-close-{os.getpid()}")
    try:
        done = subprocess.run([sys.executable, str(driver)], env=env, timeout=20,
                              capture_output=True)
    except subprocess.TimeoutExpired:
        pytest.fail("still running after its window was closed")
    assert done.returncode == 0


@pytest.mark.skipif(sys.platform == "win32", reason="no SIGTERM there")
def test_asked_to_close_it_saves_the_running_time_and_goes(tmp_path):
    """SIGTERM comes from the GTK widget, the installer or a logout (day/onlyone.py)."""
    data = tmp_path / "data.json"
    user = f"day-term-{os.getpid()}"
    env = dict(os.environ, DAY_WIDGET_DATA=str(data), QT_QPA_PLATFORM="offscreen",
               USER=user, USERNAME=user)
    env.pop("WAYLAND_DISPLAY", None)
    driver = tmp_path / "day_widget.py"
    driver.write_text(f"""
import sys
sys.path.insert(0, {ROOT!r})
from day.qt import app, window
show = window.DayWindow.show
def show_and_track(self):
    show(self)
    self.log.start("reading")
    print("up", flush=True)
window.DayWindow.show = show_and_track
sys.exit(app.main([]))
""", encoding="utf-8")
    p = subprocess.Popen([sys.executable, str(driver)], env=env, stdout=subprocess.PIPE, text=True)
    try:
        assert p.stdout.readline().strip() == "up"
        assert (tmp_path / "data.json.lock").read_text() == str(p.pid)
        time.sleep(1.5)
        p.terminate()
        assert p.wait(5) == 0
    finally:
        p.kill()
        p.stdout.close()
    running = json.loads((tmp_path / "time.json").read_text())["running"]
    assert running["title"] == "reading" and running["secs"] >= 1
