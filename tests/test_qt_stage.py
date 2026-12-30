"""The scenes of the timer page in Qt: the same pixels as cairo, and repainting only what changed leaves
the same picture as painting everything. Skipped without PySide6 (or pycairo)."""
import os
import sys
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("cairo")
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtGui import QImage, QPainter, QRegion  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parasang.qt.painter import Picture  # noqa: E402
from parasang.scenes.stage import STATES, Moment  # noqa: E402
from scene_pictures import THEMES, Bitmap, Host  # noqa: E402
from test_qt_painter import with_cairo, with_qt  # noqa: E402

NOW = Moment("24:13", "Thésis", "running", 0.4, 18.75, 7)
SIZE = (330, 400)
# Both round translucent colours, each in its own way (tests/test_qt_painter.py). Here
# up to five translucent layers lie on top of each other, so it adds up to a little more.
COLOUR_TOLERANCE = 4

every_theme = pytest.mark.parametrize("theme", list(THEMES))


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


def assert_same(w, h, draw):
    a, b = with_cairo(w, h, draw), with_qt(w, h, draw)
    assert any(a) and a[3::4] == b[3::4]            # what is covered, and how much
    assert max(abs(x - y) for x, y in zip(a, b)) <= COLOUR_TOLERANCE


def made(theme, moment, size=SIZE, mini=False):
    host = Host(size)
    scene = THEMES[theme][mini](host)
    scene.start()
    scene.show(moment)
    return scene, host


@every_theme
@pytest.mark.parametrize("state", STATES)
def test_qt_and_cairo_draw_alike(theme, state):
    scene, host = made(theme, replace(NOW, state=state))
    assert_same(*SIZE, scene.draw)
    scene.goal_reached()
    host.t += 3
    assert_same(*SIZE, scene.draw)


@every_theme
def test_the_mini_mode_is_alike_too(theme):
    assert_same(352, 64, made(theme, NOW, (352, 64), mini=True)[0].draw)


def paint(image, picture, region):
    p = QPainter(image)
    p.setClipRegion(region)
    picture.paint(p, region)
    p.end()


def canvas(size):
    return QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)


@every_theme
@pytest.mark.parametrize("state, event", [("running", None), ("running", "goal_reached"),
                                          ("running", "rare"), ("break", None),
                                          ("done", "goal_reached")])
def test_partial_repaints_leave_the_same_pixels(theme, state, event):
    scene, host = made(theme, replace(NOW, state=state, hour=22))
    whole, shown = QRegion(0, 0, *SIZE), canvas(SIZE)
    shown.fill(0)
    on_screen = Picture()
    on_screen.record(scene.draw)
    paint(shown, on_screen, whole)
    if event:
        assert getattr(scene, event)()
    for i in range(24):
        host.t += 0.34
        scene.tick()
        scene.show(replace(scene.moment, time=f"24:{59 - i // 3:02}", progress=0.4 + i / 60))
        region = on_screen.record(scene.draw)
        assert region is not None
        paint(shown, on_screen, region)
        new, again = canvas(SIZE), Picture()
        new.fill(0)
        again.record(scene.draw)
        paint(new, again, whole)
        assert shown == new, i


@every_theme
def test_the_picture_maker_paints_like_qt(theme):
    """tests/scene_pictures.py is what people look at, so it must tell the truth."""
    scene, _host = made(theme, NOW)
    mine, image, picture = Bitmap(*SIZE), canvas(SIZE), Picture()
    scene.draw(mine)
    image.fill(0xFF000000)
    picture.record(scene.draw)
    paint(image, picture, QRegion(0, 0, *SIZE))
    for y in range(0, SIZE[1], 7):
        for x in range(0, SIZE[0], 7):
            c = image.pixelColor(x, y)
            assert all(abs(a - b) <= 3 for a, b in
                       zip(mine.pixel(x, y), (c.red(), c.green(), c.blue()))), (x, y)
