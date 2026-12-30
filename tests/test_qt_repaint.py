"""Repainting only what changed must leave the same pixels as painting everything.

The window's real contents (what Qt keeps of it, not a new rendering) are
compared, pixel by pixel, after many partial repaints and after a whole one at
the same moment. And a whole one must be what the scene draws on PainterCanvas,
which tests/test_qt_painter.py compares with cairo. Skipped without PySide6.
"""
import datetime as dt
import os
import sys
import time

import pytest
from qt_day import QApplication  # first: it chooses the screen

pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtGui import QImage, QPainter, QRegion  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parasang.qt.painter import PainterCanvas, Picture  # noqa: E402
from parasang.scenes import THEMES  # noqa: E402

THEME = pytest.mark.parametrize("theme", list(THEMES))
EVENT = pytest.mark.parametrize("event", [None, "goal", "rare"])
EVENING = dt.datetime(2026, 12, 29, 21, 0, tzinfo=dt.timezone.utc)      # the hour of the rare sights


@pytest.fixture
def running(make):
    """A shown window with a session, whose frames the test runs by hand."""
    def running(event=None, **settings):
        pc = make(start=EVENING)
        for key, value in settings.items():
            pc.win.set_setting(key, value)
        pc.click("main")
        win = pc.win
        win.t = time.monotonic()
        win.scene.host.now = lambda: win.t
        win.scene.noticed()
        win.frames.timer.stop()
        win.frames.timer.start = lambda ms: None
        if event:
            assert win.scene.goal_reached() if event == "goal" else win.scene.rare()
        return win
    return running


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
    k = partly.width() / win.width()                # the screen may be scaled
    assert k in (1, win.devicePixelRatioF())
    if partly != whole:
        off = [(x, y) for y in range(whole.height()) for x in range(whole.width())
               if partly.pixel(x, y) != whole.pixel(x, y)]
        pytest.fail(f"{len(off)} pixels differ, the first at {off[0]}")


@THEME
@pytest.mark.parametrize("size", ["s", "m", "l"])
@EVENT
def test_partial_repaints_leave_the_same_pixels(running, theme, size, event):
    if event == "rare" and theme == "nightshift":
        pytest.skip("the robot has none")
    win = running(event, theme=theme, size=size)
    before, moved = contents(win), False
    for _ in range(6):                  # into the event, through it, and after it
        frames(win, 11, 0.12 if event else 0.25)
        assert_same_as_whole(win)
        frames(win, 2, 0.12 if event else 0.25)
        moved |= contents(win) != before
    if (theme, size, event) != ("wonders", "s", None):    # its small page has no room for walkers
        assert moved


@THEME
def test_the_small_window_too(running, theme):
    win = running(theme=theme)
    win.mini(True)
    QApplication.processEvents()
    for _ in range(4):
        frames(win, 7, 0.25)
        assert_same_as_whole(win)


@pytest.mark.parametrize("page", ["time", "groups", "settings", "timer"])
def test_a_page_leaves_nothing_behind(running, page):
    win = running()
    for name in ("time", "settings", "groups", page):
        win.go(name)
        QApplication.processEvents()
        assert_same_as_whole(win)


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


def test_nothing_is_left_over_after_a_change(running):
    """Another theme or size: the old picture is not used again."""
    win = running()
    for key, value in (("theme", "nightshift"), ("size", "l"), ("theme", "sea"), ("size", "s"),
                       ("theme", "desert")):
        win.set_setting(key, value)
        win.scene.host.now = lambda: win.t
        QApplication.processEvents()
        frames(win, 5, 0.25)
        assert_same_as_whole(win)


def test_a_calm_frame_does_not_repaint_the_card(running):
    win = running()
    whole, draws = [], []
    paint, draw = win.card.back.paint, win.scene.draw
    win.card.back.paint = lambda p, region: (
        whole.append(region.boundingRect() == win.card.rect() and region.rectCount() == 1),
        paint(p, region))
    win.scene.draw = lambda cr: (draws.append(1), draw(cr))
    frames(win, 10, 0.25)
    assert whole and not any(whole)
    assert len(draws) <= 10             # once a frame: painting does not draw it again
