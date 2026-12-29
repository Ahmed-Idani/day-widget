"""The HISTORY page on Qt's offscreen screen. Skipped without PySide6."""
import datetime as dt
import json
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QWidget  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import themes  # noqa: E402
from day.history import DAYS_SHOWN  # noqa: E402
from day.qt.history import LIST_MAX_H, DayHead, TaskLine  # noqa: E402
from day.qt.widgets import Clickable  # noqa: E402
from day.qt.window import DayWindow  # noqa: E402
from day_core import Store  # noqa: E402
from look import SIZE_W  # noqa: E402

TODAY = dt.date(2027, 1, 3)
LOOKS = [(theme, size) for theme in themes.THEMES for size in SIZE_W]


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def make(tmp_path):
    windows = []

    def make(days=(), hours=0, **settings):
        """days: the tasks of today, yesterday, ... hours: tracked on every one of them."""
        keys = [(TODAY - dt.timedelta(days=ago)).isoformat() for ago in range(len(days))]
        (tmp_path / "data.json").write_text(json.dumps(
            {"days": dict(zip(keys, days)), "settings": {"tz": "UTC", **settings}}))
        (tmp_path / "time.json").write_text(json.dumps({"entries": [
            {"id": k, "title": "x", "task": None, "secs": hours * 3600,
             "start": f"{k}T01:00:00+00:00"} for k in keys if hours]}))
        win = DayWindow(Store(str(tmp_path / "data.json"), clock=lambda: TODAY))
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


def tasks(ago, n=1, **kw):
    return [{"id": f"{ago}-{i}", "title": f"task {i}", "prio": 2, "done": True, **kw}
            for i in range(n)]


def click(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    QTest.qWait(40)


def link(win, text):
    return next(w for w in win.page.findChildren(Clickable) if text in w.text())


def listed(win, kind):
    return [w for w in win.page.list.findChildren(kind) if w.isVisibleTo(win.page.list)]


def names(win):
    return [h.day.name for h in listed(win, DayHead)]


def test_there_and_back(make):
    win = make([tasks(0), tasks(1)])
    click(link(win, "HISTORY"))
    assert win.page_name == "history" and names(win) == ["Today", "Yesterday"]
    assert win.page.summary.text() == "2 of 2 tasks done · 2 days"
    assert not win.page.tracked.isVisible() and not win.page.empty.isVisible()
    click(link(win, "TODAY"))
    assert win.page_name == "today"


def test_nothing_yet(make):
    win = make()
    win.show_page("history")
    assert win.page.empty.isVisible() and "Nothing yet" in win.page.empty.text()
    assert not win.page.scroll.isVisible() and not win.page.summary.isVisible()


def test_the_newest_day_is_open_and_a_click_opens_or_closes_one(make):
    win = make([tasks(0, 2), tasks(1, 3)], hours=1)
    win.show_page("history")
    assert len(listed(win, TaskLine)) == 3                  # two tasks and the other work
    click(listed(win, DayHead)[1])
    assert len(listed(win, TaskLine)) == 7
    click(listed(win, DayHead)[0])
    assert len(listed(win, TaskLine)) == 4
    need = win.page.list.sizeHint().height()
    assert need > 100 and win.page.scroll.height() == min(need, LIST_MAX_H)


def test_years_of_history_stay_a_few_widgets(make):
    win = make([tasks(ago, 5) for ago in range(800)], hours=2)
    win.show_page("history")
    assert len(listed(win, DayHead)) == DAYS_SHOWN
    assert len(win.page.findChildren(QWidget)) < 250
    bar = win.page.scroll.verticalScrollBar()
    QTest.qWait(40)
    bar.setValue(bar.maximum())
    at = bar.value()
    assert at > 0
    click(link(win, "show more"))
    assert len(listed(win, DayHead)) == 2 * DAYS_SHOWN
    assert bar.value() == at                                # the reader keeps their place
    assert f"{800 - 2 * DAYS_SHOWN} older days" in link(win, "show more").text()


def test_open_days_stay_open_when_a_minute_passes(make):
    win = make([tasks(0), tasks(1)])
    win.show_page("history")
    click(listed(win, DayHead)[0])
    win.log.start("x")
    win.page.tick()
    assert not listed(win, TaskLine)


@pytest.mark.parametrize("theme, size", LOOKS)
def test_nothing_is_cut_off_or_widens_the_card(make, theme, size):
    """The widest there is: two digits everywhere, another year, hours of work."""
    full = [tasks(ago, 10) + [{**t, "id": t["id"] + "m", "done": False, "moved": True}
                              for t in tasks(ago, 10)] for ago in range(1, 8)]
    win = make([tasks(0, 30)] + full, hours=12, theme=theme, size=size)
    win.log.start("x")
    win.log.running["secs"] = 23 * 3600.0
    win.page.refresh()
    for page in ("today", "history"):
        if page == "history":
            win.show_page(page)
        QTest.qWait(40)
        assert win.page.width() == win.card.width() == win.width() == SIZE_W[size]
        assert win.page.minimumSizeHint().width() <= SIZE_W[size]
        for lab in win.page.findChildren(QLabel):
            if lab.isVisible() and lab.text():
                assert lab.width() >= lab.sizeHint().width(), (page, lab.text())
    heads = listed(win, DayHead)
    assert "31 Dec 2026" in names(win)
    for head in heads:
        assert head.name.width() >= head.name.sizeHint().width(), head.day.name


def test_a_click_on_the_calendar_goes_to_that_day(make):
    win = make([tasks(ago, 3) for ago in range(60)])
    win.show_page("history")
    page = win.page
    QTest.qWait(30)
    target = page.days[-31].key
    x, y, w, h, _i = next(hit for hit in page.calendar.hits if page.days[hit[4]].key == target)
    at = QPoint(round(x + w / 2), round(y + h / 2))
    QTest.mouseMove(page.calendar, at)
    QTest.mouseClick(page.calendar, Qt.MouseButton.LeftButton, pos=at)
    QTest.qWait(60)
    assert page.open == {target} and len(listed(win, TaskLine)) == 3
    head = page._head(target)
    assert 0 <= head.mapTo(page.scroll, QPoint(0, 0)).y() < 20


def test_a_day_with_nothing_opens_nothing(make):
    win = make([tasks(0)])
    win.show_page("history")
    before = set(win.page.open)
    win.page._show_day(0)
    assert win.page.open == before
