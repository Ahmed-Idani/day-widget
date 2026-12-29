"""When the Qt window syncs, and that it never disturbs the user. Skipped without PySide6."""
import os
import sys
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))
from day import sync  # noqa: E402
from day.qt import syncing  # noqa: E402
from day.qt.widgets import TaskRow  # noqa: E402
from day.qt.window import DayWindow  # noqa: E402
from day_core import Store  # noqa: E402
from sync_world import PretendServer, Session  # noqa: E402


class Now:
    """The world of sync_world.py, at the real time."""
    t = property(lambda self: time.time())


class Account(Session):
    """Also in no group."""

    def exchange(self, *_a):
        return {"me": {}, "boards": []}

    def sign_out(self):
        self.token = None

    def delete(self):
        self.server.users.pop(self.token)
        self.token = None


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def server():
    return PretendServer(Now())


@pytest.fixture
def make(tmp_path, monkeypatch, server):
    monkeypatch.setattr(syncing, "SOON_MS", 20)
    monkeypatch.setattr(syncing, "HANDS_MS", 20)
    made = WINDOWS
    made.clear()

    def make(name, on=True):
        win = DayWindow(Store(str(tmp_path / name / "data.json")))
        win.account = Account(server, "ann")
        win.show()
        made.append(win)
        if on:
            win.syncing.turn_on()
        settle()
        return win
    yield make
    for win in made:
        win.frames.stop()
        win.close()
        win.deleteLater()
    made.clear()
    QTest.qWait(10)


WINDOWS = []


def settle(ms=60):
    """Until no window has anything left to do; at most ten seconds, on a busy computer."""
    end = time.monotonic() + 10
    QTest.qWait(ms)
    while time.monotonic() < end and any(
            w.syncing.soon.isActive() or w.syncing.sync.busy or w.net.lock.locked() for w in WINDOWS):
        QTest.qWait(10)
    QTest.qWait(ms)


def add(win, title):
    win.page.entry.setText(title)
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)


def titles(win):
    return [r.r.title for r in win.page.list.findChildren(TaskRow) if r.isVisible()]


def click(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    settle()


def switch(win, on):
    click(win.page.chips["sync", on])


def test_a_change_reaches_the_other_window(make, server):
    home, uni = make("home"), make("uni")
    add(home, "from home")
    settle()
    assert len(server.items()) == 1
    uni.syncing.go()
    settle()
    assert titles(uni) == ["from home"]
    sent = len(home.account.sent)
    settle(400)
    assert len(home.account.sent) == sent               # and then it is quiet
    assert home.syncing.regular.isActive() and home.syncing.regular.interval() == syncing.EVERY_MS


@pytest.mark.parametrize("busy", ["editing", "dragging"])
def test_the_page_is_left_alone_while_the_user_is_busy(make, busy):
    home, uni = make("home"), make("uni")
    add(uni, "mine")
    add(home, "news")
    settle()
    row = uni.page.list.findChildren(TaskRow)[0]
    if busy == "editing":
        uni.page.editing = row.r.id
        uni.page.refresh()
        field = uni.page.list.findChildren(TaskRow)[-1].edit
    else:
        uni.page.dragging = True
    uni.syncing.go()
    QTest.qWait(400)
    assert [t["title"] for t in uni.store.tasks] == ["mine"]
    if busy == "editing":
        field.setText("mine, renamed")
        QTest.keyClick(field, Qt.Key.Key_Return)
    else:
        uni.page.dragging = False
    settle()
    assert sorted(titles(uni)) == ["mine, renamed" if busy == "editing" else "mine", "news"]


def test_nothing_is_sent_until_the_second_click(make, server):
    win = make("home", on=False)
    add(win, "secret")
    settle()
    win.show_page("settings")
    settle()
    assert win.page.text.isHidden() and win.page.erase.isHidden()
    switch(win, True)
    assert win.page.text.text() == sync.ASK and win.page.text.isVisible()
    click(win.page.no)
    assert not win.syncing.sync.on and win.page.text.isHidden() and win.page.choice.isHidden()
    switch(win, True)
    win.show_page("today")                              # neither yes nor no: no
    win.show_page("settings")
    settle()
    assert win.page.choice.isHidden() and not win.syncing.sync.on
    assert not any(path == "/sync" for _m, path, _b in win.account.sent)
    switch(win, True)
    click(win.page.yes)
    assert win.syncing.sync.on and len(server.items()) == 1
    assert win.page.chips["sync", True].kind == "strong" and win.page.text.isHidden()


def test_turning_it_off_and_erasing(make, server):
    win = make("home")
    add(win, "a")
    settle()
    win.show_page("settings")
    settle()
    switch(win, False)
    assert not win.syncing.sync.on and len(server.items()) == 1 and not win.syncing.regular.isActive()
    win.account.online = False
    click(win.page.erase)
    assert win.page.erase.text().startswith("sure?") and len(server.items()) == 1
    click(win.page.erase)
    assert "still on the server" in win.page.text.text() and win.page.erase.isVisible()
    win.account.online = True
    click(win.page.erase)
    click(win.page.erase)
    assert server.items() == {} and win.page.erase.isHidden() and win.page.text.isHidden()
    assert [t["title"] for t in win.store.tasks] == ["a"]


def test_deleting_the_account_turns_it_off(make, server):
    win = make("home")
    add(win, "a")
    settle()
    win.show_page("settings")
    settle()
    click(win.page.delete)
    assert server.users and win.page.delete.text().startswith("sure?")
    click(win.page.delete)
    assert not win.syncing.sync.on and not win.syncing.sync.copy_left and server.users == {}
    assert [t["title"] for t in win.store.tasks] == ["a"] and win.page.delete.isHidden()


def test_done_elsewhere_stops_the_timer_here(make):
    home, uni = make("home"), make("uni")
    add(home, "write")
    settle()
    uni.syncing.go()
    settle()
    uni.page.track(uni.store.tasks[0]["id"])
    assert uni._beat.isActive()
    home.store.toggle(home.store.tasks[0]["id"])
    settle()
    uni.syncing.go()
    settle()
    assert not uni.log.running and not uni._beat.isActive()


def test_closing_notes_the_last_change(make, tmp_path):
    win = make("home")
    win.syncing.soon.setInterval(60_000)
    add(win, "last words")
    win.close()
    with open(tmp_path / "home" / "sync.json", encoding="utf-8") as f:
        assert "last words" in f.read()


def test_a_picture_never_syncs(tmp_path, server):
    store = Store(str(tmp_path / "data.json"))
    win = DayWindow(store, preview=True)
    win.account = Account(server, "ann")
    win.syncing.sync.on = True
    win.syncing.watch()
    store.add("a")
    settle(100)
    assert win.account.sent == [] and not win.syncing.regular.isActive()
    win.frames.stop()
    win.close()


def test_signed_out_by_the_server(make, server, monkeypatch):
    win = make("home")
    win.show_page("settings")
    settle()

    def refuse(*_a):
        raise sync.AccountError("Sign in again.", 401)
    monkeypatch.setattr(server, "call", refuse)
    win.syncing.go()
    settle()
    assert win.page.text.text() == "Sign in again." and win.page.text.isVisible()
    assert win.page.chips["in"].text() == "SIGN IN"
    assert win.syncing.sync.on and not win.syncing.regular.isActive()
