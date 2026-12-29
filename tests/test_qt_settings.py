"""The SETTINGS page on Qt's offscreen screen. Skipped without PySide6."""
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMenu  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from day.qt.window import DayWindow  # noqa: E402
from day_core import Store  # noqa: E402
from look import SIZE_W  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def win(tmp_path):
    win = DayWindow(Store(str(tmp_path / "data.json")))
    win.show()
    click(win.page.gear)
    yield win
    win.frames.stop()
    win.close()
    win.deleteLater()
    QTest.qWait(10)


def click(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    QTest.qWait(30)


def test_every_choice_is_saved_and_shown(win):
    assert win.page_name == "settings"
    for key, value in (("theme", "nightshift"), ("size", "l"), ("anim", False), ("pixel", 4),
                       ("size", "s"), ("theme", "desert"), ("anim", True)):
        click(win.page.chips[key, value])
        assert win.store.settings[key] == value and win.page_name == "settings"
        assert [v for (k, v), chip in win.page.chips.items() if k == key and chip.strong] == [value]
    assert win.width() == SIZE_W["s"] and win.look.px == 4
    assert Store(win.store.path).settings["pixel"] == 4


def test_the_time_zone(win):
    click(win.page.zone)
    menu = win.page.findChild(QMenu)
    next(a for a in menu.actions() if a.text() == "Asia/Tokyo").trigger()
    QTest.qWait(30)
    assert win.store.settings["tz"] == "Asia/Tokyo" and "Tokyo" in win.page.zone.text()


def test_signed_out_the_account_is_on_the_groups_page(win):
    click(win.page.account)
    assert win.page_name == "groups" and win.page.sign_in.isVisible()


@pytest.mark.parametrize("size", SIZE_W)
def test_nothing_widens_the_card(win, size):
    win.set_setting("size", size)
    win.set_setting("tz", "America/Los_Angeles")
    QTest.qWait(30)
    assert win.page.width() == win.width() == SIZE_W[size]
    for lab in win.page.findChildren(QLabel):
        if lab.isVisible() and not lab.wordWrap():
            assert lab.width() >= lab.sizeHint().width(), lab.text()
