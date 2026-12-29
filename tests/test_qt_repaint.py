"""Repainting only what changed must leave the same pixels as painting everything.

The window's real contents (what Qt keeps of it, not a new rendering) are
compared, pixel by pixel, after many partial repaints and after a whole one at
the same moment. And a whole one must be what the scene draws on PainterCanvas,
which tests/test_qt_painter.py compares with cairo. Skipped without PySide6.
"""
import datetime as dt
import json
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtGui import QImage, QPainter, QRegion  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from day.qt.painter import PainterCanvas, Picture  # noqa: E402
from day.qt.window import DayWindow  # noqa: E402
from day_core import Store  # noqa: E402

TODAY = dt.date(2026, 12, 19)
TASKS = [{"id": f"t{i}", "title": f"task {i}, with a long name that is cut", "prio": i % 3 + 1,
          "done": i == 2} for i in range(5)]


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def make(tmp_path):
    """A shown window whose frames and clock the test moves by hand."""
    windows = []

    def make(**settings):
        path = tmp_path / "data.json"
        path.write_text(json.dumps({"days": {TODAY.isoformat(): TASKS}, "settings": settings}),
                        encoding="utf-8")
        win = DayWindow(Store(str(path), clock=lambda: TODAY))
        win.t = 1000.0
        for scene in win.scenes.values():
            scene.host.now = lambda: win.t
            scene.t0 = scene._last = scene.seen = win.t
        win.frames.timer.start = lambda ms: None
        win.frames.timer.stop()
        win.show()
        settle(win)
        windows.append(win)
        return win
    yield make
    for win in windows:
        win.close()
        win.deleteLater()


def settle(win):
    win.page.ring.timer.stop()          # it moves by itself: only the scene may here
    win.page.ring.value = win.page.ring.target
    win.page.ring.update()
    for _ in range(3):
        QApplication.processEvents()


def frames(win, n, step):
    for _ in range(n):
        win.t += step
        win.frames._tick()
        QApplication.processEvents()


def contents(win):
    """The pixels of the window as they are, without painting anything."""
    img = win.screen().grabWindow(win.winId()).toImage()
    return img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


def assert_same_as_whole(win):
    partly = contents(win)
    win.card.update()
    QApplication.processEvents()
    whole = contents(win)
    assert partly.size() == win.size()
    if partly != whole:
        off = [(x, y) for y in range(whole.height()) for x in range(whole.width())
               if partly.pixel(x, y) != whole.pixel(x, y)]
        pytest.fail(f"{len(off)} pixels differ, the first at {off[0]}")


@pytest.mark.parametrize("theme", ["desert", "nightshift"])
@pytest.mark.parametrize("size, px", [("s", 2), ("m", 3), ("l", 4)])
@pytest.mark.parametrize("event", [None, "task_done", "day_done", "arrive"])
def test_partial_repaints_leave_the_same_pixels(make, theme, size, px, event):
    win = make(theme=theme, size=size, pixel=px)
    if event:
        getattr(win.scene, event)()
    before = contents(win)
    for _ in range(6):                  # into the event, through it, and after it
        frames(win, 11, 0.06 if event else 0.25)
        assert_same_as_whole(win)
    assert contents(win) != before


@pytest.mark.parametrize("theme", ["desert", "nightshift"])
@pytest.mark.parametrize("event", [None, "day_done"])
def test_a_kept_picture_is_what_the_scene_draws(make, theme, event):
    win = make(theme=theme)
    if event:
        getattr(win.scene, event)()
    picture = Picture()
    for _ in range(12):
        win.t += 0.2
        win.scene.tick()
        picture.record(win.scene.draw)
        images = []
        for kept in (True, False):
            img = QImage(win.card.size(), QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(0)
            p = QPainter(img)
            if kept:
                picture.paint(p, win.card.visibleRegion())
            else:
                win.scene.draw(PainterCanvas(p))
            p.end()
            images.append(img)
        assert images[0] == images[1]


def test_a_kept_picture_treats_odd_input_like_the_canvas():
    """Colours out of range, halves of pixels, overlaps and filling nothing."""
    def draw(cr):
        cr.set_source_rgba(1.5, 0.5, -0.2, 1)
        cr.fill()
        cr.rectangle(1, 1, 6, 6)
        cr.fill()
        cr.set_source_rgba(0.2, 0.9, 0.4, 0.4)
        cr.rectangle(2, 2, 8, 8)
        cr.rectangle(5, 5, 8, 8)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(8.5, 1.5, 3.2, 3)
        cr.fill()
    images = []
    for kept in (True, False):
        img = QImage(16, 16, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        if kept:
            picture = Picture()
            picture.record(draw)
            picture.paint(p, QRegion(0, 0, 16, 16))
        else:
            draw(PainterCanvas(p))
        p.end()
        images.append(img)
    assert images[0] == images[1]


def test_nothing_is_left_over_after_a_change(make):
    """Another theme, size, pixel size, page or progress: the old picture is not used again."""
    win = make(theme="desert")
    frames(win, 5, 0.25)
    for key, value in (("theme", "nightshift"), ("size", "l"), ("pixel", 4),
                       ("theme", "desert"), ("size", "s"), ("pixel", 2)):
        win.store.settings[key] = value
        win.apply_settings()
        settle(win)
        frames(win, 5, 0.25)
        assert_same_as_whole(win)
    for page in ("track", "groups", "today"):
        win.show_page(page)
        for _ in range(3):
            QApplication.processEvents()
        frames(win, 5, 0.25)
        assert_same_as_whole(win)
    win.store.settings["theme"] = "nightshift"
    win.apply_settings()
    lamps = contents(win)
    win.store.toggle("t0")
    win.page.refresh(animate=False)
    settle(win)
    assert contents(win) != lamps
    assert_same_as_whole(win)


def test_a_calm_frame_does_not_repaint_the_card(make):
    win = make(theme="desert")
    whole, draws = [], []
    paint, draw = win.card.picture.paint, win.scene.draw
    win.card.picture.paint = lambda p, region: (
        whole.append(region.boundingRect() == win.card.rect() and region.rectCount() == 1),
        paint(p, region))
    win.scene.draw = lambda cr: (draws.append(1), draw(cr))
    frames(win, 10, 0.25)
    assert whole == [False] * 10
    assert len(draws) == 10             # once a frame: painting does not draw it again
