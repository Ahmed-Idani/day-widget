"""The Qt canvas (day/qt/painter.py) must draw the pixel art exactly as cairo does.

Every scene, the pixel font, the checkbox and the ring are drawn twice, with
cairo and through PainterCanvas on a QImage, and the pixels are compared. If
a scene starts using another drawing call, or the two drift apart, this fails.
Skipped without PySide6 or pycairo.
"""
import os
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.byteorder != "little", reason="compares BGRA bytes")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
cairo = pytest.importorskip("cairo")
QtGui = pytest.importorskip("PySide6.QtGui")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pixel  # noqa: E402
import themes  # noqa: E402
from day.qt.painter import PainterCanvas  # noqa: E402
from look import SIZE_W, look_from_settings  # noqa: E402
from scenes import DRAW_CALLS, SCENES  # noqa: E402

# Which pixels get covered, and how opaque they are, must match exactly. The
# colour channels may differ a little: cairo rounds a translucent colour down
# to 8 bits, Qt to the nearest value (0.24 × 174 = 41.8: cairo 41, Qt 42), and
# where two translucent layers overlap that adds up to 2.
COLOUR_TOLERANCE = 2
CARD_H = 430


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    # A QApplication, not a QGuiApplication: test_qt_ui.py may run in the same
    # process and needs one that can make widgets.
    yield QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class Host:
    """A UI stand-in (see scenes.py): fixed card, a clock the test moves by hand."""

    def __init__(self, theme, px, size, t=1000.0):
        self.look_ = look_from_settings({"theme": theme, "pixel": px, "size": size})
        self.t = t

    def look(self):
        return self.look_

    def size(self):
        return self.look_.card_w, CARD_H

    def horizon(self):
        return 20 + 64 + self.look_.theme["gap"](self.look_.px) - 12

    def ring_center(self):
        return self.look_.card_w - 50, 50

    def now(self):
        return self.t


def with_cairo(w, h, draw):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    draw(cairo.Context(surf))
    surf.flush()
    stride, data = surf.get_stride(), bytes(surf.get_data())
    return b"".join(data[y * stride:y * stride + w * 4] for y in range(h))


def with_qt(w, h, draw):
    img = QtGui.QImage(w, h, QtGui.QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    painter = QtGui.QPainter(img)
    draw(PainterCanvas(painter))
    painter.end()
    stride, data = img.bytesPerLine(), bytes(img.constBits())
    return b"".join(data[y * stride:y * stride + w * 4] for y in range(h))


def assert_same(w, h, draw):
    a, b = with_cairo(w, h, draw), with_qt(w, h, draw)
    assert len(a) == len(b) == w * h * 4
    assert any(a), "nothing was drawn"
    if a == b:
        return
    # B, G, R, A on little-endian machines
    alpha_off = sum(x != y for x, y in zip(a[3::4], b[3::4]))
    assert alpha_off == 0, f"{alpha_off} pixels differ in coverage or opacity"
    worst = max(abs(x - y) for x, y in zip(a, b))
    assert worst <= COLOUR_TOLERANCE, f"colours differ by up to {worst}"


def test_the_canvas_has_exactly_the_draw_calls():
    own = {n for n in vars(PainterCanvas) if not n.startswith("_")}
    assert own == set(DRAW_CALLS)


def test_any_other_call_fails_loudly():
    img = QtGui.QImage(4, 4, QtGui.QImage.Format.Format_ARGB32_Premultiplied)
    painter = QtGui.QPainter(img)
    try:
        with pytest.raises(AttributeError):
            PainterCanvas(painter).arc(1, 1, 1, 0, 3)
    finally:
        painter.end()


# ───────────────────────── scenes ─────────────────────────

# (name, what happens first): the moments a scene can be in
STATES = {
    "calm": lambda sc: setattr(sc, "progress", (2, 5)),
    "nothing planned": lambda sc: setattr(sc, "progress", (0, 0)),
    "task done": lambda sc: (setattr(sc, "progress", (3, 5)), sc.task_done()),
    "day done": lambda sc: (setattr(sc, "progress", (5, 5)), sc.day_done()),
    "arrive": lambda sc: (setattr(sc, "progress", (1, 9)), sc.arrive()),
}


@pytest.mark.parametrize("state", list(STATES))
@pytest.mark.parametrize("size", list(SIZE_W))
@pytest.mark.parametrize("px", [2, 3, 4])
@pytest.mark.parametrize("name", list(SCENES))
def test_scenes_draw_alike(name, px, size, state):
    theme = next(k for k, t in themes.THEMES.items() if t["scene"] == name)
    host = Host(theme, px, size)
    scene = SCENES[name](host)
    scene.start()
    STATES[state](scene)
    w, h = host.size()
    for step in range(12):                  # into the event, frame by frame
        host.t += 0.09
        scene.tick()
        if step in (3, 11):
            assert_same(w, h, scene.draw)


# ───────────────────────── pieces of the UI ─────────────────────────

@pytest.mark.parametrize("scale", [2, 3, 4])
def test_pixel_text(scale):
    text = "SATURDAY 19 DECEMBER 2/5 ↪ ÄÖÜ"
    w, h = pixel.text_size(text, scale)
    assert_same(w + scale, h + scale, lambda cr: pixel.draw_text(
        cr, text, 0, 0, scale, (0.92, 0.84, 0.68, 1), shadow=(0, 0, 0, 0.35)))


@pytest.mark.parametrize("theme", list(themes.THEMES))
@pytest.mark.parametrize("prio", [1, 2, 3])
@pytest.mark.parametrize("done, hover", [(False, False), (False, True), (True, False)])
def test_checkbox(theme, prio, done, hover):
    T = themes.THEMES[theme]
    assert_same(25, 25, lambda cr: pixel.draw_check(cr, 25, 25, T["prio"][prio], done, hover,
                                                    T["ground"]))


@pytest.mark.parametrize("theme", list(themes.THEMES))
@pytest.mark.parametrize("size, px", [(20, 3), (49, 2), (54, 3), (62, 4)])
@pytest.mark.parametrize("value, flash", [(0.0, 0.0), (0.4, 0.0), (1.0, 0.7)])
def test_ring(theme, size, px, value, flash):
    T = themes.THEMES[theme]
    track, ta = T["track"]
    colour = T["done"] if value >= 1 else T["accent"]
    text = "2/5" if size >= 30 else ""
    assert_same(size, size, lambda cr: pixel.draw_ring(cr, size, size, value, flash, text, px,
                                                       colour, track, ta, T["text"]))
