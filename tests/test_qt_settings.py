"""The SETTINGS page on Qt's offscreen screen. Skipped without PySide6."""
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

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
    win.show_page("settings")
    yield win
    win.frames.stop()
    win.close()
    win.deleteLater()
    QTest.qWait(10)


def click(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    QTest.qWait(30)


def test_every_choice_is_saved_and_shown(win):
    for key, value in (("theme", "nightshift"), ("size", "l"), ("anim", False), ("size", "s"),
                       ("theme", "desert"), ("anim", True)):
        click(win.page.chips[key, value])
        assert win.store.settings[key] == value and win.page_name == "settings"
        assert [k[1] for k, chip in win.page.chips.items()
                if k[0] == key and chip.kind == "strong"] == [value]
    assert win.width() == SIZE_W["s"]


def test_settings_that_are_gone_still_work(tmp_path):
    """The time zone and the pixel size of an old file stay as they were."""
    (tmp_path / "data.json").write_text('{"settings": {"tz": "Asia/Tokyo", "pixel": 2}}')
    win = DayWindow(Store(str(tmp_path / "data.json")))
    win.show_page("settings")
    win.set_setting("size", "l")
    settings = Store(win.store.path).settings
    assert (settings["tz"], settings["pixel"], settings["size"]) == ("Asia/Tokyo", 2, "l")
    win.frames.stop()
    win.close()


def test_signed_out_there_is_no_word_of_sync(win):
    assert win.page.chips["in"].text() == "SIGN IN"
    assert not any(win.page.chips[k].isVisible() for k in ("name", ("sync", True)))
    assert win.page.erase.isHidden() and win.page.delete.isHidden()


@pytest.mark.parametrize("size", SIZE_W)
def test_nothing_widens_the_card(win, size):
    win.set_setting("size", size)
    QTest.qWait(30)
    assert win.page.width() == win.width() == SIZE_W[size]
    for lab in win.page.findChildren(QLabel):
        if lab.isVisible() and not lab.wordWrap():
            assert lab.width() >= lab.sizeHint().width(), lab.text()
