"""When the Qt window syncs, and that it never disturbs the user. Skipped without PySide6."""
import datetime as dt
import os
import threading
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from parasang.online.account import AccountError  # noqa: E402
from parasang.qt import syncing  # noqa: E402
from parasang.qt.window import Window  # noqa: E402
from parasang.timer.store import Store  # noqa: E402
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
        win = Window(Store(str(tmp_path / name / "data.json")))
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
            w.syncing.soon.isActive() or w.syncing.sync.busy for w in WINDOWS) or (
            time.monotonic() < end and any(t.name == "net" for t in threading.enumerate())):
        QTest.qWait(10)
    QTest.qWait(ms)


def add(win, title):
    """Half an hour for `title`, and a task of an older version."""
    now = dt.datetime.now().astimezone()
    win.log.add(title, now - dt.timedelta(hours=2), 1800)
    win.store.add(title)


def titles(win):
    assert sorted({e.title for e in win.log.entries}) == sorted(t["title"] for t in win.store.tasks)
    return sorted({e.title for e in win.log.entries})


def click(win, key):
    win.card.hots[key].click()
    settle()


def account_page(win):
    win.go("settings")
    click(win, "account")


def test_a_change_reaches_the_other_window(make, server):
    home, uni = make("home"), make("uni")
    uni.go("time")
    add(home, "from home")
    settle()
    assert len(server.items()) == 2
    uni.syncing.go()
    settle()
    assert titles(uni) == ["from home"] and uni.desk.sums.week == 1800      # two hours ago may be yesterday
    sent = len(home.account.sent)
    settle(400)
    assert len(home.account.sent) == sent               # and then it is quiet
    assert home.syncing.regular.isActive() and home.syncing.regular.interval() == syncing.EVERY_MS


def test_the_page_is_left_alone_while_the_user_types(make):
    home, uni = make("home"), make("uni")
    add(uni, "mine")
    add(home, "news")
    settle()
    uni.do("start", "writing")
    uni.refresh()
    uni.card.hots["name"].click()                       # not click(): sync waits while somebody types
    uni.card.line.setText("mine, renamed")
    uni.syncing.go()
    QTest.qWait(400)
    assert titles(uni) == ["mine"] and uni.card.line.text() == "mine, renamed"
    QTest.keyClick(uni.card.line, Qt.Key.Key_Return)
    settle()
    assert titles(uni) == ["mine", "news"] and uni.log.running["title"] == "mine, renamed"


def test_nothing_is_sent_until_the_second_click(make, server):
    win = make("home", on=False)
    add(win, "secret")
    settle()
    account_page(win)
    assert "erase" not in win.card.hots or not win.card.hots["erase"].isVisible()
    click(win, "sync")
    assert win.page.where == "sync" and not win.syncing.sync.on
    click(win, "no")
    assert not win.syncing.sync.on and win.page.where == "account"
    click(win, "sync")
    win.go("time")                                      # neither yes nor no: no
    assert not win.syncing.sync.on
    assert not any(path == "/sync" for _m, path, _b in win.account.sent)
    account_page(win)
    click(win, "sync")
    click(win, "yes")
    assert win.syncing.sync.on and len(server.items()) == 2 and win.page.where == "account"


def test_turning_it_off_and_erasing(make, server):
    win = make("home")
    add(win, "a")
    settle()
    account_page(win)
    click(win, "sync")
    assert not win.syncing.sync.on and len(server.items()) == 2 and not win.syncing.regular.isActive()
    win.account.online = False
    click(win, "erase")
    assert "still on the server" in win.wrong and win.card.hots["erase"].isVisible()
    win.account.online = True
    click(win, "erase")
    assert server.items() == {} and not win.card.hots["erase"].isVisible() and not win.wrong
    assert titles(win) == ["a"]


def test_deleting_the_account_turns_it_off(make, server):
    win = make("home")
    add(win, "a")
    settle()
    account_page(win)
    click(win, "delete")
    assert server.users
    click(win, "yes")
    assert not win.syncing.sync.on and not win.syncing.sync.copy_left and server.users == {}
    assert titles(win) == ["a"] and win.card.hots["google"].isVisible()


def test_closing_notes_the_last_change(make, tmp_path):
    win = make("home")
    win.syncing.soon.setInterval(60_000)
    add(win, "last words")
    win.close()
    with open(tmp_path / "home" / "sync.json", encoding="utf-8") as f:
        assert "last words" in f.read()


def test_a_picture_never_syncs(tmp_path, server):
    store = Store(str(tmp_path / "data.json"))
    win = Window(store, preview=True)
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
    account_page(win)

    def refuse(*_a):
        raise AccountError("Sign in again.", 401)
    monkeypatch.setattr(server, "call", refuse)
    win.syncing.go()
    settle()
    assert win.wrong == "Sign in again." and win.card.hots["google"].isVisible()
    assert win.syncing.sync.on and not win.syncing.regular.isActive()
