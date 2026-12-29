"""The timer in the Qt UI: the ▶ of a task, the TRACK page, the statistics window.

On Qt's offscreen screen. Skipped without PySide6.
"""
import datetime as dt
import json
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import themes  # noqa: E402
from day.qt.stats import Chart  # noqa: E402
from day.qt.track import EntryRow, PickRow  # noqa: E402
from day.qt.widgets import Button, Clickable, Elided, TaskRow  # noqa: E402
from day.qt.window import DayWindow  # noqa: E402
from day_core import Store  # noqa: E402

LEFT = Qt.MouseButton.LeftButton


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def make(tmp_path):
    windows = []

    def make(tasks=(), entries=(), settings=None):
        """entries: (title, days ago, minutes, task id)"""
        noon = dt.datetime.now().astimezone().replace(hour=12, minute=0, second=0, microsecond=0)
        (tmp_path / "data.json").write_text(json.dumps({
            "days": {dt.date.today().isoformat(): list(tasks)}, "settings": settings or {}}))
        (tmp_path / "time.json").write_text(json.dumps({"entries": [
            {"id": f"e{i}", "title": title, "task": task, "secs": minutes * 60,
             "start": (noon - dt.timedelta(days=ago)).isoformat()}
            for i, (title, ago, minutes, task) in enumerate(entries)]}))
        win = DayWindow(Store(str(tmp_path / "data.json")))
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


def task(title, **kw):
    return {"id": title, "title": title, "prio": 2, "done": False, **kw}


def rows(win, kind):
    layout = win.page.rows
    found = [layout.itemAt(i).widget() for i in range(layout.count())]
    return [w for w in found if isinstance(w, kind)]


def link(widget, text):
    return next(w for w in widget.findChildren(Clickable) if text in w.text())


def click(widget):
    QTest.mouseClick(widget, LEFT)
    QTest.qWait(5)


def texts(widget):
    return " | ".join(w.text() for w in widget.findChildren(QLabel))


def test_a_task_is_tracked_from_its_row(make):
    win = make([task("walk"), task("read")])
    assert not win._beat.isActive()                     # nothing runs, no timer
    click(rows(win, TaskRow)[0].play)
    assert win.log.is_running("walk") and win._beat.isActive()
    assert [r.play.name for r in rows(win, TaskRow)] == ["pause", "play"]
    assert "▮▮ <1m" in win.page.track_link.text()
    click(rows(win, TaskRow)[1].play)
    assert win.log.is_running("read")
    click(rows(win, TaskRow)[1].play)
    assert win.log.running is None and not win._beat.isActive()
    assert win.page.track_link.text() == "[ TRACK ]"


def test_ticking_a_task_stops_its_timer(make):
    win = make([task("walk")])
    click(rows(win, TaskRow)[0].play)
    win.log.running["secs"] = 600.0
    click(rows(win, TaskRow)[0].check)
    QTest.qWait(180)
    assert win.log.running is None and not win._beat.isActive()
    assert [(e.title, e.secs) for e in win.log.entries] == [("walk", 600)]


def test_deleting_a_task_keeps_its_time(make):
    win = make([task("walk")], [("walk", 1, 30, "walk")])
    win.page.delete("walk")
    win.show_page("track")
    assert [(r.r.title, r.r.length, r.r.note) for r in rows(win, EntryRow)] == [("walk", "30m", "")]


def test_a_planned_time_is_typed_with_the_task(make):
    win = make()
    QTest.keyClicks(win.page.entry, "!!! call the bank ~30m")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    t = win.store.tasks[0]
    assert (t["title"], t["prio"], win.log.estimates) == ("call the bank", 1, {t["id"]: 30})


def test_to_the_track_page_and_back(make):
    win = make([task("walk")])
    click(link(win.page, "TRACK"))
    assert win.page_name == "track" and "or start one of today's tasks" in texts(win.page)
    click(link(win.page, "TODAY"))
    assert win.page_name == "today" and len(rows(win, TaskRow)) == 1


def test_track_something_that_is_not_a_task(make):
    win = make()
    win.show_page("track")
    QTest.keyClicks(win.page.entry, "reading #fun")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    assert win.log.running["title"] == "reading #fun" and win.page.now.isVisible()
    assert win.page.entry.text() == ""
    win.log.running["secs"] = 300.0
    click(win.page.pause)
    assert not win.page.now.isVisible() and rows(win, EntryRow)[0].r.length == "5m"
    click(rows(win, EntryRow)[0].play)                  # go on with it
    assert win.log.running["title"] == "reading #fun"


def test_a_mistake_is_explained_and_the_text_kept(make):
    win = make()
    win.show_page("track")
    QTest.keyClicks(win.page.entry, "9:00-10:00")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    assert win.page.problem.text() and win.page.entry.text() == "9:00-10:00"


@pytest.mark.parametrize("key, title", [(Qt.Key.Key_Return, "reading"), (Qt.Key.Key_Escape, "read")])
def test_edit_an_entry(make, key, title):
    win = make(entries=[("read", 1, 30, None)])
    win.show_page("track")
    QTest.mouseDClick(rows(win, EntryRow)[0], LEFT, pos=QPoint(100, 12))
    QTest.qWait(20)
    row = rows(win, EntryRow)[0]
    row.fields[0].setText("reading")
    QTest.keyClick(row.fields[1], key)
    QTest.qWait(20)
    assert win.log.entries[0].title == title and win.page.editing is None
    assert win.log.entries[0].secs == 1800


def test_the_cross_deletes_only_while_hovered(make):
    win = make(entries=[("read", 1, 30, None)])
    win.show_page("track")
    click(rows(win, EntryRow)[0].dele)
    assert len(win.log.entries) == 1
    rows(win, EntryRow)[0].hovered = True
    click(rows(win, EntryRow)[0].dele)
    assert win.log.entries == []


def test_after_sleep_the_next_beat_ends_the_entry(make):
    win = make([task("walk")])
    click(rows(win, TaskRow)[0].play)
    win.log.running["secs"] = 600.0
    win.log.running["beat"] -= dt.timedelta(hours=8)
    win._on_beat()
    assert win.log.running is None and not win._beat.isActive()
    assert rows(win, TaskRow)[0].play.name == "play"


def test_a_minute_does_not_disturb_an_edit(make):
    win = make(entries=[("read", 1, 30, None)])
    win.log.start("other")
    win.show_page("track")
    win.page.editing = "e0"
    win.page.refresh()
    row = rows(win, EntryRow)[0]
    win._on_beat()
    assert rows(win, EntryRow)[0] is row
    win.page.editing = None


@pytest.mark.parametrize("anim", [True, False])
@pytest.mark.parametrize("theme", list(themes.THEMES))
def test_statistics(make, theme, anim):
    win = make([task("walk")], [(f"t{i} #c{i % 8}", i, 40, None) for i in range(1, 60)],
               {"theme": theme, "anim": anim})
    assert win.stats is None                            # costs nothing until opened
    click(link(win.page, "STATS"))              # first the page in the widget
    assert win.page_name == "summary" and win.stats is None
    click(link(win.page, "BIGGER"))
    stats = win.stats
    assert stats.testAttribute(Qt.WidgetAttribute.WA_X11NetWmWindowTypeDialog)   # or GNOME hides it
    assert stats.isVisible()
    for span in (30, 90, 7):
        click(link(stats, f"{span} DAYS"))
        assert stats.view.span == span and not stats.grab().isNull()
    charts = stats.body.widget().findChildren(Chart)
    assert any(c.timer.isActive() for c in charts) == anim
    QTest.qWait(900 if anim else 0)
    assert not any(c.timer.isActive() for c in charts)  # and then it stands still
    bars = charts[0]
    x, y, w, h, i = bars.hits[-2]
    assert "40m" in bars.tip(i)
    QTest.keyClick(stats, Qt.Key.Key_Escape)
    assert not stats.isVisible() and win.isVisible()


def test_the_page_and_the_window_say_the_same(make):
    win = make(entries=[("read #biology", 1, 40, None), ("mail", 2, 20, None)])
    win.show_page("summary")
    assert win.page.total.text.lower() == "1h 00m"
    for text in ("#biology", "no category"):
        assert text in [name.text for name in win.page.body.findChildren(Elided)]
    click(link(win.page, "90 days"))
    assert win.page.span == 90 and win.page.total.text.lower() == "1h 00m"
    win.page.tick()
    assert not any(c.timer.isActive() for c in win.page.body.findChildren(Chart))


def test_statistics_without_any_time(make):
    win = make()
    win.show_stats()
    assert "No time tracked" in texts(win.stats)


def test_a_snapshot_never_starts_the_beat(tmp_path):
    win = DayWindow(Store(str(tmp_path / "data.json")), preview=True)
    win.log.start("x")
    win.watch_timer()
    assert not win._beat.isActive()
    win.deleteLater()


def test_a_title_with_markup_stays_text(make):
    win = make(entries=[("<b>x</b>", 1, 30, None)])
    win.show_page("track")
    win.show_stats()
    assert rows(win, EntryRow)[0].r.title == "<b>x</b>"


def test_a_list_has_room_for_its_rows_after_every_change(make):
    """Rows added to a visible list were measured as empty, and the list vanished."""
    win = make([task("walk")], [(f"e{i}", i, 30, None) for i in range(1, 4)])

    def fits():
        QTest.qWait(20)
        need = win.page.list.sizeHint().height()
        assert need > 20 and win.page.scroll.height() == min(need, 360)
    QTest.keyClicks(win.page.entry, "second")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    fits()
    win.show_page("track")
    fits()
    win.page.refresh()
    fits()
    win.show_page("today")
    fits()


def test_the_running_name_can_be_changed(make):
    win = make([task("write")])
    win.show_page("track")
    click(win.page.list.findChildren(PickRow)[0])
    QTest.qWait(20)
    root = win.log.running["task"]
    assert root and win.page.now.isVisible() and not win.page.list.findChildren(PickRow)
    click(win.page.now_name)
    assert win.page.now_edit.isVisible() and win.page.now_edit.hasFocus()
    win.page.tick()                                     # a minute later it is still being typed
    win.page.now_edit.setText("write #work")
    click(win.page.now_link)
    assert win.log.running["title"] == "write #work" and win.log.running["task"] == root
    assert win.page.now_name.isVisible() and win.page.now_name.text == "write #work"
    click(win.page.now_link)
    win.page.now_edit.setText("no")
    QTest.keyClick(win.page.now_edit, Qt.Key.Key_Escape)
    assert win.log.running["title"] == "write #work"
    click(win.page.now_link)
    win.log.pause()
    win.tracked()
    assert win.page.editing is None and win.page.now.isHidden()


def test_the_buttons_do_what_enter_does(make):
    win = make()
    QTest.keyClicks(win.page.entry, "walk")
    click(next(b for b in win.page.findChildren(Button) if b.text() == "ADD"))
    assert [t["title"] for t in win.store.tasks] == ["walk"]
    win.show_page("track")
    QTest.keyClicks(win.page.entry, "read")
    click(win.page.go)
    assert win.log.running["title"] == "read"
