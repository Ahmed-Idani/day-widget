"""The app on Qt's offscreen screen, with a computer whose clocks a test moves (tests/computer.py)."""
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = os.environ.get("DAY_TEST_PLATFORM", "offscreen")    # or xcb, on a hidden screen
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests")]
from computer import START, Computer  # noqa: E402
from parasang.qt.window import DayWindow  # noqa: E402


class Day(Computer):
    """A Computer with the window on it."""

    def __init__(self, folder, start=START, **more):
        self.more, self.win = more, None
        super().__init__(folder, start)

    def open(self):
        if self.win:
            self.close()
        super().open()
        self.win = DayWindow(self.store, log=self.log, **self.more)
        self.win._second.timeout.disconnect()       # the tests say when time passes
        self.win.idle.source, self.win.idle.clock = (lambda: self.mono - self.touched), (lambda: self.mono)
        self.desk = self.win.desk
        self.win.show()
        self.settle()

    def close(self):
        self.win.frames.stop()
        self.win.close()
        self.win.deleteLater()
        self.settle()

    @staticmethod
    def settle(ms=0):
        if ms:
            QTest.qWait(ms)
        for _ in range(3):
            QApplication.processEvents()

    def wait(self, secs, away=False):
        """Time passes in steps of the window's own timer, or at most 20 seconds."""
        while secs > 0:
            step = min(secs, 20)
            secs -= step
            self.wall += self.wall.resolution * round(step * 1e6)
            self.mono += step
            if not away:
                self.touched = self.mono
            self.win.tick()
        self.settle()

    # ── what is on the screen ──
    @property
    def spots(self):
        return {s.key: s for s in self.win.card.paper.spots}

    @property
    def line(self):
        return self.win.card.line

    def click(self, key, wait=1.0):
        """Click a real button, `wait` seconds after what was before."""
        if wait:
            self.wait(wait)
        hot = self.win.card.hots[key]
        assert hot.isVisible(), key
        QTest.mouseClick(hot, Qt.MouseButton.LeftButton)
        self.settle()

    def type(self, text, enter=True):
        assert self.line.isVisible() and self.line.hasFocus()
        QTest.keyClick(self.line, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(self.line, Qt.Key.Key_Delete)
        for c in text:
            QTest.keyClick(self.line, c) if c.isascii() else self.line.insert(c)
        if enter:
            QTest.keyClick(self.line, Qt.Key.Key_Return)
        self.settle()

    def press(self, key):
        self.wait(1)
        QTest.keyClick(QApplication.focusWidget() or self.win.card, key)
        self.settle()


def making(folder):
    """What the fixture `make` in conftest.py is: make(...) → a Day. All are closed at the end."""
    app = QApplication.instance() or QApplication([])
    made = []

    def make(folder=folder, **more):
        made.append(Day(folder, **more))
        return made[-1]
    yield make
    for day in made:
        day.close()
    app.processEvents()
