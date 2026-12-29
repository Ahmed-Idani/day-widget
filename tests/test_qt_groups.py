"""The GROUPS page on Qt's offscreen screen, with a pretend server. Skipped without PySide6."""
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))
from day.teams import ALONE  # noqa: E402
from day.account import OFFLINE, AccountError  # noqa: E402
from day.qt.groups import GroupBlock  # noqa: E402
from day.qt.widgets import Bar, PixelText  # noqa: E402
from day.qt.window import DayWindow  # noqa: E402
from day_core import Store  # noqa: E402
from test_teams import board  # noqa: E402


class Server:
    """Stands in for day.account.Account."""

    def __init__(self, token="t"):
        self.token, self.calls, self.fail = token, [], None
        self.boards = [board(("ann", 90, 2), ("me", 30, 1), goal=600, owner=True)]

    signed_in = property(lambda self: bool(self.token))

    def call(self, method, path, body=None):
        self.calls.append((method, path, body))
        if self.fail:
            raise self.fail
        return {"id": "g"}

    def exchange(self, totals, week):
        self.call("PUT", "/totals", totals)
        return {"me": {"nickname": "Nomad 1"}, "boards": self.boards}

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


def click(win, widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    settle(win)


def groups(win):
    layout = win.page.rows
    found = [layout.itemAt(i).widget() for i in range(layout.count())]
    return [w for w in found if isinstance(w, GroupBlock)]


def choose(win, group, text):
    """From the ⋯ menu of a group."""
    click(win, group.more)
    menu = win.page.findChildren(QMenu)[-1]
    next(a for a in menu.actions() if text in a.text()).trigger()
    menu.close()
    settle(win)


def test_signed_out_nothing_is_sent_and_it_says_what_would_be(make):
    server = Server(token=None)
    win = make(server)
    win.share()
    settle(win)
    assert server.calls == [] and not win._share.isActive()
    assert win.page.sign_in.isVisible() and "Never your tasks" in win.page.private.text()
    assert not any(b.isVisible() for b in (win.page.new, win.page.join, win.page.enter))


def test_signing_in_shows_everybody(make):
    win = make(Server(token=None))
    seen = []
    win.sign_in(seen.append)
    settle(win)
    assert seen == ["https://server/auth/start"] and win._share.isActive()
    assert not win.page.sign_in.isVisible() and win.page.new.isVisible()
    assert [line.m.name for line in groups(win)[0].members] == ["ann", "You"]
    assert win.page.scroll.height() > 40


def test_waiting_for_the_browser_can_be_cancelled(make):
    win = make(Server(token=None))
    win.signing_in = True
    win.page.refresh()
    assert "CANCEL" in win.page.sign_in.text()
    click(win, win.page.sign_in)
    assert not win.signing_in and "GOOGLE" in win.page.sign_in.text()


def test_join_create_and_goal(make):
    server = Server()
    win = make(server)
    page = win.page
    for begin, field, text, call in (
            (lambda: click(win, page.join), page.code, "abcde-fghjk",
             ("POST", "/groups/join", {"invite": "ABCDEFGHJK"})),
            (lambda: click(win, page.new), page.entry, "Exam", ("POST", "/groups", {"name": "Exam"})),
            (lambda: choose(win, groups(win)[0], "goal"), page.entry, "20",
             ("PATCH", "/groups/g", {"name": "Study", "goal": 1200}))):
        begin()
        assert field.hasFocus() and not page.new.isVisible() and not groups(win)
        sent = len(server.calls)
        click(win, page.enter)                  # nothing typed yet: nothing happens
        assert len(server.calls) == sent and page.enter.kind == "soft"
        field.clear()
        QTest.keyClicks(field, text)
        assert page.enter.kind == "strong"
        click(win, page.enter)
        assert call in server.calls and page.mode is None and not field.isVisible() and groups(win)


def test_a_goal_is_a_number_of_hours(make):
    server = Server()
    win = make(server)
    choose(win, groups(win)[0], "goal")
    win.page.entry.setText("a lot")
    click(win, win.page.enter)
    assert "hours" in win.page.problem.text() and win.page.entry.text() == "a lot"
    assert not any(method == "PATCH" for method, _p, _b in server.calls)


def test_only_the_owner_sets_the_goal(make):
    server = Server()
    server.boards = [board(("me", 30, 1))]
    win = make(server)
    click(win, groups(win)[0].more)
    menu = win.page.findChildren(QMenu)[-1]
    assert [a.text() for a in menu.actions()] == ["Leave the group"]
    menu.close()


def test_the_copied_code_is_already_there(make):
    win = make(Server())
    QApplication.clipboard().setText("abcde-fghjk")
    click(win, win.page.join)
    assert win.page.code.code == "ABCDEFGHJK"
    click(win, win.page.back)
    assert win.page.code.isHidden() and win.page.join.isVisible()
    QApplication.clipboard().setText("my secret diary")
    click(win, win.page.join)
    assert win.page.code.code == ""
    QTest.keyClick(win.page.code, Qt.Key.Key_Escape)
    settle(win)
    assert win.page.code.isHidden()


def test_the_code_field_is_like_any_field(make):
    win = make(Server())
    QApplication.clipboard().setText("")
    click(win, win.page.join)
    field = win.page.code
    QTest.keyClicks(field, "ab-c d")
    QTest.keyClick(field, Qt.Key.Key_Backspace)
    QTest.keyClick(field, Qt.Key.Key_Home)          # letters still go at the end
    QTest.keyClicks(field, "x")
    assert field.code == field.text() == "ABCX"
    QApplication.clipboard().setText("Join us: K7MPQ-XR4TW !")
    field.paste()
    assert field.code == "K7MPQXR4TW" and not field.grab().isNull()
    QTest.keyClicks(field, "z")
    assert field.code == field.text() == "K7MPQXR4TW"


def test_a_group_with_only_me_shows_its_code(make):
    server = Server()
    server.boards = [board(("me", 30, 1), owner=True)]
    win = make(server)
    g = groups(win)[0]
    assert g.members == [] and [p.text for p in g.findChildren(PixelText)] == ["ABCDE-FGHJK"]
    click(win, g.invite)
    click(win, g.invite)                            # twice: the button still finds its word back
    assert QApplication.clipboard().text() == "ABCDE-FGHJK" and g.invite.text() == "COPIED"


def test_invite_copies_the_code(make):
    win = make(Server())
    button = groups(win)[0].invite
    click(win, button)
    assert QApplication.clipboard().text() == "ABCDE-FGHJK" and button.text() == "COPIED"


def test_a_wrong_code_is_said(make):
    server = Server()
    win = make(server)
    fine = server.call

    def call(method, path, body=None):
        if path == "/groups/join":
            raise AccountError("No group has this code.", 404)
        return fine(method, path, body)
    server.call = call
    click(win, win.page.join)
    win.page.code.setText("abcde-fghjk")
    QTest.keyClick(win.page.code, Qt.Key.Key_Return)
    settle(win)
    assert win.page.problem.text() == "No group has this code." and win.page.problem.isVisible()
    assert win.page.code.code == "ABCDEFGHJK" and win.page.code.isVisible()


def test_offline_keeps_the_last_board(make):
    server = Server()
    win = make(server)
    server.fail = AccountError(OFFLINE)
    win.share()
    settle(win)
    assert win.page.problem.text() == OFFLINE and len(groups(win)[0].members) == 2


def test_leaving_asks_first(make):
    server = Server()
    win = make(server)
    leave = ("DELETE", "/groups/g/members/me", None)
    choose(win, groups(win)[0], "Leave")
    assert win.page.text.text().startswith("Leave Study?") and leave not in server.calls
    click(win, win.page.back)
    assert leave not in server.calls and win.page.enter.isHidden()
    choose(win, groups(win)[0], "Leave")
    click(win, win.page.enter)
    assert leave in server.calls and win.page.mode is None


def test_no_group_yet(make):
    server = Server()
    server.boards = []
    win = make(server)
    assert win.page.text.text() == ALONE and win.page.new.isVisible() and win.page.join.isVisible()


def test_no_room_for_another_group(make):
    server = Server()
    server.boards = server.boards * 3
    win = make(server)
    assert len(groups(win)) == 3 and win.page.new.isHidden() and win.page.join.isHidden()


def test_a_new_name_and_signing_out_in_the_settings(make):
    server = Server()
    win = make(server)
    win.show_page("settings")
    settle(win)
    assert win.page.chips["name"].text() == "Nomad 1"
    click(win, win.page.chips["name"])
    win.page.entry.setText("Zed")
    QTest.keyClick(win.page.entry, Qt.Key.Key_Return)
    settle(win)
    assert ("PATCH", "/me", {"nickname": "Zed"}) in server.calls and win.page.form.isHidden()
    click(win, win.page.chips["in"])
    assert not server.signed_in and win.club is None and win.page.chips["in"].text() == "SIGN IN"


def test_a_picture_never_touches_the_network(tmp_path):
    win = DayWindow(Store(str(tmp_path / "data.json")), preview=True)
    win.account = server = Server()
    win.show_page("groups")
    win._watch_account()
    settle(win)
    assert server.calls == []
    win.frames.stop()
    win.close()


@pytest.mark.parametrize("size", ["s", "l"])
def test_long_names_fit_and_bars_can_be_compared(make, size):
    server = Server()
    server.boards = [{**board(("W" * 24, 6000, 2), ("me", 0, 1), goal=60_000, owner=True),
                      "name": "W" * 40}]
    win = make(server, size=size)
    g = groups(win)[0]
    assert len({line.itemAt(1).widget().width() for line in g.members}) == 1
    assert all(b.width() > 30 for b in g.findChildren(Bar))
    assert g.invite.width() >= g.invite.sizeHint().width()
    assert win.page.width() == win.card.width() == win.look.card_w
