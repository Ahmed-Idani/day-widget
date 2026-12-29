"""The GROUPS page on Qt's offscreen screen, with a pretend server. Skipped without PySide6."""
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))
from day.account import OFFLINE, AccountError  # noqa: E402
from day.qt.groups import GrowBar, MemberRow  # noqa: E402
from day.qt.window import DayWindow  # noqa: E402
from day_core import Store  # noqa: E402
from test_teams import board  # noqa: E402


class Server:
    """Stands in for day.account.Account."""

    def __init__(self, token="t"):
        self.token, self.calls, self.fail = token, [], None
        self.board = board(("ann", 90, 2), ("me", 30, 1), goal=600, owner=True)

    signed_in = property(lambda self: bool(self.token))

    def call(self, method, path, body=None):
        self.calls.append((method, path, body))
        if self.fail:
            raise self.fail
        return {"id": "g"}

    def exchange(self, totals, week, group=None):
        self.call("PUT", "/totals", totals)
        return {"me": {"nickname": "Nomad 1"}, "board": self.board,
                "groups": [self.board] if self.board else []}

    def sign_in(self, open_browser, cancelled):
        open_browser("https://server/auth/start")
        self.token = "t"

    def sign_out(self):
        self.token = None

    delete = sign_out


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def make(tmp_path):
    made = []

    def make(server, **settings):
        store = Store(str(tmp_path / "data.json"))
        store.settings.update(settings)
        win = DayWindow(store)
        win.account = server
        win.show()
        win.show_page("groups")
        settle(win)
        made.append(win)
        return win
    yield make
    for win in made:
        win.frames.stop()
        win.close()
        win.deleteLater()
    QTest.qWait(10)


def settle(win):
    for _ in range(5):
        QTest.qWait(15)


def click(win, name):
    QTest.mouseClick(win.page.links[name], Qt.MouseButton.LeftButton)
    settle(win)


def shown(win):
    return {n for n, link in win.page.links.items() if link.isVisible()}


def test_signed_out_nothing_is_sent_and_it_says_what_would_be(make):
    server = Server(token=None)
    win = make(server)
    win.share()
    settle(win)
    assert server.calls == [] and not win._share.isActive() and shown(win) == set()
    assert win.page.sign_in.isVisible() and "minutes" in win.page.private.text()


def test_signing_in_shows_the_board(make):
    win = make(Server(token=None))
    seen = []
    win.sign_in(seen.append)
    settle(win)
    assert seen == ["https://server/auth/start"] and win._share.isActive()
    rows = win.page.list.findChildren(MemberRow)
    assert len(rows) == 2 and win.page.scroll.height() > 40
    assert "catch up with ann" in win.page.text.text() and not win.page.sign_in.isVisible()


def test_join_create_goal_and_rename(make):
    server = Server()
    win = make(server)
    for mode, text, call in ((None, "abcde-fghjk", ("POST", "/groups/join", {"invite": "abcde-fghjk"})),
                             ("new", "Exam", ("POST", "/groups", {"name": "Exam"})),
                             ("goal", "20", ("PATCH", "/groups/g", {"name": "Study", "goal": 1200})),
                             ("rename", "Zed", ("PATCH", "/me", {"nickname": "Zed"}))):
        if mode:
            click(win, mode)
        win.page.entry.setText(text)
        QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
        settle(win)
        assert call in server.calls and win.page.mode == "join"


def test_a_wrong_code_is_said(make):
    server = Server()
    win = make(server)
    fine = server.call

    def call(method, path, body=None):
        if path == "/groups/join":
            raise AccountError("No group has this code.", 404)
        return fine(method, path, body)
    server.call = call
    win.page.entry.setText("nope")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    settle(win)
    assert win.page.problem.text() == "No group has this code." and win.page.problem.isVisible()


def test_offline_keeps_the_last_board(make):
    server = Server()
    win = make(server)
    server.fail = AccountError(OFFLINE)
    win.share()
    settle(win)
    assert win.page.problem.text() == OFFLINE and len(win.page.list.findChildren(MemberRow)) == 2


def test_leaving_and_deleting_take_two_clicks(make):
    server = Server()
    win = make(server)
    click(win, "leave")
    assert ("DELETE", "/groups/g/members/me", None) not in server.calls
    click(win, "leave")
    assert ("DELETE", "/groups/g/members/me", None) in server.calls
    click(win, "delete")
    assert server.signed_in
    click(win, "delete")
    assert not server.signed_in and win.club is None and win.page.sign_in.isVisible()


def test_no_group_yet(make):
    server = Server()
    server.board = None
    win = make(server)
    assert "no group yet" in win.page.text.text() and shown(win) == {"new", "rename", "out", "delete", "sync"}


def test_bars_stand_still_with_animations_off(make):
    for on in (True, False):
        win = make(Server(), anim=on)
        assert win.look.anim is on
        win.page.refresh()
        bars = win.page.list.findChildren(GrowBar)
        assert {b.timer.isActive() for b in bars if b.isVisible()} == {on}


def test_a_picture_never_touches_the_network(tmp_path):
    win = DayWindow(Store(str(tmp_path / "data.json")), preview=True)
    win.account = server = Server()
    win.show_page("groups")
    win._watch_account()
    settle(win)
    assert server.calls == []
    win.frames.stop()
    win.close()


def test_bars_can_be_compared_and_the_code_is_whole(make):
    server = Server()
    server.board = {**board(("ann", 6000, 2), ("me", 0, 1), goal=60_000, owner=True),
                    "name": "W" * 40}
    win = make(server)
    assert len({b.width() for b in win.page.list.findChildren(GrowBar)}) == 1
    link = win.page.links["invite"]
    assert link.text() == "copy invite ABCDE-FGHJK" and link.width() >= link.sizeHint().width()
    assert win.page.width() == win.card.width() == win.look.card_w


def test_with_more_groups_it_says_which_one_and_goes_on(make):
    server = Server()
    first, second = dict(server.board, id="g1"), dict(server.board, id="g2")
    server.exchange = lambda _t, _w, group=None: {
        "me": {"nickname": "Nomad 1"}, "groups": [first, second],
        "board": second if group == "g2" else first}
    win = make(server)
    seen = [win.page.next.text()]
    for _ in range(2):
        QTest.mouseClick(win.page.next, Qt.MouseButton.LeftButton)
        settle(win)
        seen.append(win.page.next.text())
    assert seen == ["group 1 of 2 >", "group 2 of 2 >", "group 1 of 2 >"]
