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


def test_add_a_task_with_its_priority(make):
    win = make()
    QTest.keyClicks(win.page.entry, "!!! call the bank")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    assert [(t["title"], t["prio"]) for t in win.store.tasks] == [("call the bank", 1)]
    assert win.page.entry.text() == ""
    assert [r.r.title for r in rows(win)] == ["call the bank"]


def test_the_priority_picker_sets_the_next_task(make):
    win = make()
    QTest.mouseClick(win.page.prio_pick, Qt.MouseButton.LeftButton)       # !! → !
    QTest.keyClicks(win.page.entry, "water plants")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    assert win.store.tasks[0]["prio"] == 3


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


def test_change_priority(make):
    win = make({0: [task("walk", prio=2)]})
    mark = next(w for w in row(win, "walk").findChildren(widgets.Clickable) if w.text() == "!!")
    QTest.mouseClick(mark, Qt.MouseButton.LeftButton)
    assert win.store.tasks[0]["prio"] == 3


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
    QTest.mouseDClick(row(win, "walk"), Qt.MouseButton.LeftButton)
    QTest.qWait(20)
    assert win.editing == "walk"
    edit = row(win, "walk").edit
    edit.selectAll()
    QTest.keyClicks(edit, "long walk")
    QTest.keyClick(edit, Qt.Key.Key_Return)
    QTest.qWait(20)
    assert win.store.tasks[0]["title"] == "long walk"
    assert win.editing is None

    QTest.mouseDClick(row(win, "long walk"), Qt.MouseButton.LeftButton)
    QTest.qWait(20)
    edit = row(win, "long walk").edit
    QTest.keyClicks(edit, " nope")
    QTest.keyClick(edit, Qt.Key.Key_Escape)
    QTest.qWait(20)
    assert win.store.tasks[0]["title"] == "long walk"
    assert not hasattr(row(win, "long walk"), "edit")


def test_done_tasks_are_not_renamed(make):
    win = make({0: [task("walk", done=True)]})
    QTest.mouseDClick(row(win, "walk"), Qt.MouseButton.LeftButton)
    QTest.qWait(20)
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


def test_carried_and_stale_tasks(make):
    win = make({4: [task("passport", prio=1)], 1: [task("bug")]})
    assert "↪ from yesterday" in labels(row(win, "bug"))
    assert {"↪ 5th day ·", "let go"} <= set(labels(row(win, "passport")))
    go = next(w for w in row(win, "passport").findChildren(widgets.Clickable)
              if w.text() == "let go")
    QTest.mouseClick(go, Qt.MouseButton.LeftButton)
    assert [t["title"] for t in win.store.tasks] == ["bug"]


def test_status_streak_and_empty_texts(make):
    win = make()
    assert win.page.meta.text() == themes.THEMES["desert"]["fresh"]
    assert not win.page.empty.isHidden() and win.page.scroll.isHidden()
    assert win.page.ring.isHidden()
    win = make({2: [task("a", done=True)], 1: [task("b", done=True)], 0: [task("c", done=True)]})
    assert win.page.meta.text() == themes.THEMES["desert"]["all_done"]
    assert win.page.streak.text() == "◆ 3 days"


def test_markup_in_a_title_is_shown_as_text(make):
    win = make({0: [task("old & <b>markup</b>")]})
    title = row(win, "old & <b>markup</b>").findChild(widgets.Elided)
    assert title.text == "old & <b>markup</b>"


def test_long_lists_scroll_and_long_titles_are_cut(make):
    win = make({0: [task(f"{i} " + "x" * 400, prio=i % 3 + 1) for i in range(60)]})
    QTest.qWait(20)
    assert win.width() == win.look.card_w
    assert win.page.scroll.height() == 430
    assert win.height() < 800


@pytest.mark.parametrize("theme", list(themes.THEMES))
@pytest.mark.parametrize("size", list(SIZE_W))
@pytest.mark.parametrize("px", [2, 3, 4])
def test_sizes_and_pixels(make, theme, size, px):
    win = make({0: [task("walk")]}, settings={"theme": theme, "size": size, "pixel": px})
    assert win.width() == SIZE_W[size]
    assert win.page.gap.height() == themes.THEMES[theme]["gap"](px)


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


def test_snapshot_of_a_page_it_does_not_have_yet(tmp_path):
    done = run(["--snapshot", str(tmp_path / "x.png"), "settings"], tmp_path)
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
