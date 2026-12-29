"""The timer in the Qt UI: the ▶ of a task and the TIME page.

On Qt's offscreen screen. Skipped without PySide6.
"""
import datetime as dt
import json
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import themes  # noqa: E402
from day import tracking as tr  # noqa: E402
from day.qt.timer import NOW, EntryRow, NameLine  # noqa: E402
from day.qt.widgets import TaskRow  # noqa: E402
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


def click(widget):
    QTest.mouseClick(widget, LEFT)
    QTest.qWait(5)


def on_time(win):
    """The same window on its TIME page."""
    win.show_page("time")
    QTest.qWait(5)
    return win


def start(win, text):
    win.page.entry.setText(text)
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    QTest.qWait(5)


# ── the ▶ of a task ──

def test_a_task_is_tracked_from_its_row(make):
    win = make([task("walk"), task("read")])
    assert not win._beat.isActive()                     # nothing runs, no timer
    click(rows(win, TaskRow)[0].play)
    assert win.log.is_running("walk") and win._beat.isActive() and win.page.tabs["time"].live
    walk, read = rows(win, TaskRow)
    assert (walk.play.name, walk.time.text()) == ("pause", "<1m")
    click(walk.play)
    assert win.log.running is None and not win._beat.isActive() and not win.page.tabs["time"].live


def test_nothing_else_can_be_started_while_something_runs(make):
    """It could, and ended the first without a word."""
    win = make([task("walk"), task("read")], [("mail", 0, 1, None)])
    click(rows(win, TaskRow)[0].play)
    win.log.running["secs"] = 600.0
    read = rows(win, TaskRow)[1]
    assert read.play.off
    click(read.play)
    win.page.track("read")
    on_time(win)
    assert win.page.box.isHidden() and win.page.now.isVisible()        # nowhere to type another
    win.page._on_enter()
    row = next(r for r in rows(win, EntryRow) if r.r.id)
    assert row.play.off
    click(row.play)
    win.page.again("e0")
    assert win.log.is_running("walk") and len(win.log.entries) == 1


def test_ticking_a_task_stops_its_timer(make):
    win = make([task("walk")])
    click(rows(win, TaskRow)[0].play)
    win.log.running["secs"] = 600.0
    click(rows(win, TaskRow)[0].check)
    QTest.qWait(180)
    assert win.log.running is None and not win._beat.isActive()
    assert [(e.title, e.secs) for e in win.log.entries] == [("walk", 600)]


def test_deleting_a_task_keeps_its_time(make):
    win = make([task("walk")], [("walk", 0, 30, "walk")])
    win.page.delete("walk")
    assert [(r.r.title, r.r.length) for r in rows(on_time(win), EntryRow)] == [("walk", "30m")]


def test_after_sleep_the_next_beat_ends_the_entry(make):
    win = make([task("walk")])
    click(rows(win, TaskRow)[0].play)
    win.log.running["secs"] = 600.0
    win.log.running["beat"] -= dt.timedelta(hours=8)
    win._on_beat()
    assert win.log.running is None and not win._beat.isActive()
    assert rows(win, TaskRow)[0].play.name == "play"


# ── what runs ──

@pytest.mark.parametrize("how", ["enter", "button"])
def test_start_pause_and_go_on(make, how):
    win = on_time(make())
    if how == "enter":
        start(win, "reading #fun")
    else:
        win.page.entry.setText("reading #fun")
        click(win.page.go)
    assert win.log.running["title"] == "reading #fun" and win.page.now_name.text == "reading #fun"
    win.log.running["secs"] = 300.0
    click(win.page.pause)
    assert win.page.now.isHidden() and win.page.entry.text() == ""
    assert rows(win, EntryRow)[0].r.length == "5m"
    click(rows(win, EntryRow)[0].play)
    assert win.log.running["title"] == "reading #fun"


def test_nothing_starts_without_a_name(make):
    win = on_time(make())
    start(win, "   ")
    assert win.log.running is None and win.page.box.isVisible()


@pytest.mark.parametrize("by", ["pen", "name"])
def test_the_running_name_can_be_changed(make, by):
    win = make([task("write")])
    win.page.track("write")
    page = on_time(win).page
    if by == "pen":
        click(page.pen)
    else:
        QTest.mouseClick(page.now, LEFT, pos=page.now_name.geometry().center())
    assert page.now_edit.hasFocus() and page.now_edit.selectedText() == "write"
    page.tick()                                         # a minute later it is still being typed
    page.now_edit.setText("write #work")
    click(page.save)
    assert win.log.running["title"] == win.store.tasks[0]["title"] == "write #work"
    assert win.log.is_running("write") and page.now_name.isVisible()
    click(page.pen)
    page.now_edit.setText("no")
    QTest.keyClick(page.now_edit, Qt.Key.Key_Escape)
    assert win.log.running["title"] == "write #work" and page.editing is None


def test_a_typed_name_is_never_lost(make):
    """Pause and another page threw it away."""
    win = on_time(make())
    start(win, "a")
    win.log.running["secs"] = 600.0
    win.page.rename()
    win.page.now_edit.setText("b")
    win.show_page("today")
    assert win.log.running["title"] == "b"
    on_time(win).page.rename()
    win.page.now_edit.setText("c")
    click(win.page.pause)
    assert [e.title for e in win.log.entries] == ["c"]


def test_it_ends_while_its_name_is_typed(make):
    win = on_time(make())
    start(win, "a")
    win.page.rename()
    assert win.page.editing == NOW
    win.log.pause()
    win.tracked()
    assert win.page.editing is None and win.page.now.isHidden() and win.page.box.isVisible()


# ── entries ──

@pytest.mark.parametrize("key, title", [(Qt.Key.Key_Return, "reading"), (Qt.Key.Key_Escape, "read")])
def test_edit_an_entry(make, key, title):
    win = on_time(make([task("read", done=True)], [("read", 0, 30, "read")]))
    assert rows(win, EntryRow)[0].r.times.endswith("done")
    click(rows(win, EntryRow)[0])
    QTest.qWait(20)
    row = rows(win, EntryRow)[0]
    assert row.fields[0].hasFocus() and "done" not in row.fields[1].text()
    row.fields[0].setText("reading")
    QTest.keyClick(row.fields[1], key)
    QTest.qWait(20)
    assert win.log.entries[0].title == title and win.page.editing is None
    assert win.log.entries[0].secs == 1800


def test_wrong_times_stay_to_be_corrected(make):
    win = on_time(make(entries=[("read", 1, 30, None)]))
    win.page.show_day(win.page.view.bars[5].day)
    win.page.edit("e0")
    row = rows(win, EntryRow)[0]
    row.fields[1].setText("soon")
    QTest.keyClick(row.fields[1], Qt.Key.Key_Return)
    QTest.qWait(20)
    assert win.page.problem.text() == tr.NO_TIMES and win.page.problem.isVisible()
    assert rows(win, EntryRow)[0] is row and row.fields[1].text() == "soon"
    row.fields[1].setText("8:00-9:00")
    QTest.keyClick(row.fields[1], Qt.Key.Key_Return)
    QTest.qWait(20)
    assert win.log.entries[0].secs == 3600 and win.page.problem.isHidden()
    win.page.edit("e0")
    rows(win, EntryRow)[0].fields[1].setText("nonsense")
    win.show_page("today")                              # and leaving is always possible
    assert win.log.entries[0].secs == 3600


def test_the_cross_deletes_only_while_hovered(make):
    win = on_time(make(entries=[("read", 0, 1, None)]))
    click(rows(win, EntryRow)[0].dele)
    QTest.qWait(20)
    assert len(win.log.entries) == 1
    win.page.commit()
    win.page.refresh()
    rows(win, EntryRow)[0].hovered = True
    click(rows(win, EntryRow)[0].dele)
    assert win.log.entries == []


def test_a_minute_does_not_disturb_an_edit(make):
    win = make(entries=[("read", 0, 1, None)])
    win.log.start("other")
    on_time(win).page.edit("e0")
    row = rows(win, EntryRow)[0]
    win._on_beat()
    assert rows(win, EntryRow)[0] is row


# ── the numbers ──

@pytest.mark.parametrize("theme", list(themes.THEMES))
def test_days_and_weeks(make, theme):
    win = on_time(make([task("walk", done=True)],
                       [("mail", 1, 20, None), ("read", 1, 40, None), ("old", 8, 30, None)],
                       {"theme": theme}))
    page = win.page
    page.chart.grab()
    x, y, w, h, i = page.chart.hits[5]                  # yesterday's bar
    QTest.mouseClick(page.chart, LEFT, pos=page.chart.rect().topLeft() + type(
        page.chart.rect().topLeft())(round(x + w / 2), round(y + h / 2)))
    assert page.day == dt.date.today() - dt.timedelta(days=1) and "40m" in page.chart.tip(5)
    assert len(rows(win, EntryRow)) == 2 and page.big.text == "40m"       # they overlap
    click(page.all)
    assert [r.r.title for r in rows(win, NameLine)] == ["read", "mail"]
    click(page.newer)
    assert page.day == dt.date.today() - dt.timedelta(days=1)       # there is nothing newer
    click(page.older)
    assert [r.r.title for r in rows(win, NameLine)] == ["old"]
    click(page.older)
    assert [r.r.title for r in rows(win, NameLine)] == ["old"]      # nor older
    click(page.newer)
    page.show_day(None)
    assert page.one.text() == "TODAY" and [r.r.title for r in rows(win, EntryRow)] == ["walk"]


def test_without_any_time_there_is_only_the_line(make):
    win = on_time(make())
    assert win.page.stats.isHidden() and win.page.box.isVisible() and win.height() < 300


def test_a_snapshot_never_starts_the_beat(tmp_path):
    win = DayWindow(Store(str(tmp_path / "data.json")), preview=True)
    win.log.start("x")
    win.watch_timer()
    assert not win._beat.isActive()
    win.deleteLater()


@pytest.mark.parametrize("size", ["s", "l"])
@pytest.mark.parametrize("name", ["<b>x</b>", "x" * 5000, "مرحبا 🎉", "a\nb"])
def test_odd_names_stay_text_and_inside_the_card(make, name, size):
    win = on_time(make([task("walk")], settings={"size": size}))
    start(win, name)
    want = " ".join(name.split())[:len(win.log.running["title"])]
    assert win.page.now_name.text == want and win.page.width() == win.width() == win.look.card_w
    win.log.running["secs"] = 60_000.0
    win.page.refresh()
    QTest.qWait(10)
    assert win.page.pen.isVisible() and win.page.pen.geometry().right() < win.page.now_time.x()


def test_a_list_has_room_for_its_rows_after_every_change(make):
    """Rows added to a visible list were measured as empty, and the list vanished."""
    win = make([task("walk")], [(f"e{i}", 0, i, None) for i in range(1, 4)])

    def fits(most):
        QTest.qWait(20)
        need = win.page.list.sizeHint().height()
        assert need > 20 and win.page.scroll.height() == min(need, most)
    start(win, "second")
    fits(380)
    on_time(win)
    fits(230)
    win.page.show_week()
    fits(230)
    win.show_page("today")
    fits(380)
