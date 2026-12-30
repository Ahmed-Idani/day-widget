"""day_widget.py: a new version stays only if it still answers after a minute."""
import os
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import day_widget  # noqa: E402
from parasang.system import updates  # noqa: E402
from parasang.system import install  # noqa: E402


@pytest.fixture
def settled(monkeypatch):
    calls = []
    monkeypatch.setattr(day_widget, "ON_TRIAL", 0.05)
    monkeypatch.setattr(updates, "can_self_update", lambda *_: True)
    monkeypatch.setattr(install, "settle", lambda: calls.append(1))
    return calls


def test_a_program_that_answers_stays(settled):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    day_widget.settle_later()
    until = time.monotonic() + 5
    while not settled and time.monotonic() < until:
        app.processEvents()
        time.sleep(0.01)
    assert settled == [1]


def test_a_program_that_hangs_does_not(settled):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    day_widget.settle_later()
    time.sleep(0.5)                 # its event loop does not run
    assert settled == []
    app.processEvents()


def test_a_clone_is_never_on_trial(settled, monkeypatch):
    monkeypatch.setattr(updates, "can_self_update", lambda *_: False)
    day_widget.settle_later()
    time.sleep(0.2)
    QtWidgets.QApplication.instance().processEvents()
    assert settled == []
