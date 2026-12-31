"""My time, groups and settings on Qt's offscreen screen, with a pretend server."""
import datetime as dt
import json
import threading
import time

import pytest
from qt_day import QTest, Qt
from PySide6.QtCore import QPoint, QPointF  # noqa: E402
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtWidgets import QApplication

from parasang.online import sync
from parasang.online.account import OFFLINE, AccountError
from parasang.system.assets import asset
from parasang.art.look import SIZES
from parasang.qt import window
from parasang.scenes import THEMES
from test_teams import board


class Server:
    """Stands in for parasang.online.account.Account."""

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


@pytest.fixture
def online(make):
    """online(server) → a Day on the page of the groups, signed in to it."""
    def online(server, page="groups", size="m"):
        pc = make()
        pc.win.set_setting("size", size)
        pc.win.account = server
        pc.win._watch_account()
        settle(pc)
        pc.click(page)
        return pc
    return online


def settle(pc):
    """Until the threads have answered."""
    end = time.monotonic() + 10
    while time.monotonic() < end and any(t.name == "net" for t in threading.enumerate()):
        QTest.qWait(5)
    pc.settle(20)


def click(pc, key):
    pc.click(key)
    settle(pc)


def says(pc, word):
    """Is a word among what is written on the page? Asks the page to paint on a paper that listens."""
    return word.lower() in " ".join(texts(pc)).lower()


def texts(pc):
    from parasang.pages import paper
    said, text = [], paper.Paper.text

    def listen(self, words, *args, **kw):
        said.append(str(words))
        return text(self, words, *args, **kw)
    paper.Paper.text = listen
    try:
        pc.win.refresh()
    finally:
        paper.Paper.text = text
    return said


# ── my time ──

def rows(pc):
    return [key for key in pc.spots if key.startswith("row ")]


def test_everything_that_was_done_is_one_list(make):
    pc = make()
    pc.did("Thesis", 1, 100, hour=6)
    pc.did("Reading", 0, 25, hour=6)
    pc.win.tracked()
    pc.click("time")
    assert says(pc, "Today") and says(pc, "Reading") and says(pc, "Yesterday") and says(pc, "Thesis")
    pc.click("day 5")
    assert pc.win.page._ago() == 1 and says(pc, "1h 40") and not says(pc, "Reading")
    pc.press(Qt.Key.Key_Right)
    assert says(pc, "Reading")
    for _ in range(9):
        pc.press(Qt.Key.Key_Left)
    assert pc.win.page._ago() == 6
    pc.press(Qt.Key.Key_Escape)
    assert pc.win.page.name == "timer"


def test_an_entry_is_corrected(make):
    pc = make(start=dt.datetime(2026, 12, 29, 20, 0, tzinfo=dt.timezone.utc))
    pc.did("Thesis", 0, 60, hour=9)
    pc.click("time")
    pc.click("row 1")
    pc.click("title")
    pc.type("Écriture")
    pc.click("times")
    pc.type("9:00-9:3x")
    pc.click("save")
    assert pc.win.page.wrong and pc.log.entries[0].title == "Thesis"
    pc.click("times")
    pc.type("9:00-9:30", enter=False)
    pc.click("save")                                # what is being typed counts
    e = pc.log.entries[0]
    assert (e.title, e.secs) == ("Écriture", 1800) and pc.win.page.entry is None


def test_an_entry_is_deleted(make):
    pc = make()
    pc.did("Thesis", 1, 60, hour=6)
    pc.click("time")
    pc.click("day 5")
    click(pc, rows(pc)[0])
    pc.click("delete")
    assert pc.log.entries == [] and says(pc, "A day off") and not rows(pc)


def test_what_runs_now_is_in_the_list(make):
    pc = make()
    pc.click("main")
    pc.wait(90)
    pc.click("time")
    assert says(pc, "now") and says(pc, "Focus")
    pc.click("row 1")
    assert pc.win.page.name == "timer"


def many(pc, days=40):
    for ago in range(days):
        for i in range(3):
            pc.did(f"Thing {ago} {i}", ago, 10 + i, hour=1 + i)
    pc.win.tracked()
    pc.desk.end_party()
    pc.click("time")


def drag(pc, *ys):
    """Press the mouse at the first of these places of the slider (0 to 1), and pull it along the others."""
    card, (x, y, w, h) = pc.win.card, pc.win.card.paper.slider.box
    at = [QPoint((x + w // 2) * card.s, round((y + to * (h - 1)) * card.s)) for to in ys]
    QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=at[0])
    for to in at[1:]:
        QTest.mouseMove(card, to)
    QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=at[-1])
    pc.settle()


def test_the_slider_goes_back_to_the_first_day(make):
    pc = make()
    many(pc)
    page, where = pc.win.page, pc.win.pos()
    drag(pc, 0.05, 0.5)
    assert 0.3 * page.list.most < page.list.first < 0.7 * page.list.most and page._ago() > 6
    drag(pc, 0.5, 0.8, 3)                               # further than there is
    assert page.list.first == page.list.most and says(pc, "Thing 39 0")
    drag(pc, 1, -2)
    assert page.list.first == 0 and page.day is None and pc.win.pos() == where
    drag(pc, 0.95)                                      # a click beside the handle goes there
    assert page.list.first > 0.8 * page.list.most


def test_the_wheel_and_a_touchpad(make):
    pc = make()
    many(pc)
    page = pc.win.page

    def turn(by):
        at = QPointF(100, 300)
        QApplication.sendEvent(pc.win.card, QWheelEvent(at, at, QPoint(), QPoint(0, by), Qt.MouseButton.NoButton,
                                                        Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    turn(-120)
    assert page.list.first == 2
    for _ in range(30):                                 # many small ones add up
        turn(-4)
    assert page.list.first == 4
    turn(12000)
    assert page.list.first == 0


# ── groups ──

def test_signed_out_nothing_is_sent(online):
    server = Server(token=None)
    pc = online(server)
    pc.win.share()
    settle(pc)
    assert server.calls == [] and not pc.win._share.isActive()
    assert set(pc.spots) == {"google", "timer", "time", "groups", "settings"}


def test_googles_button_is_googles(online):
    pc = online(Server(token=None))
    hot, image = pc.win.card.hots["google"], pc.win.card.paper.images[0]
    assert hot.accessibleName() == "Sign in with Google" and image.box[2:] == (180, 40)
    shown, real = pc.win.card.grab().toImage(), QImage(asset("google", "google-1x.png"))
    k = shown.width() / pc.win.card.width()         # the screen may be scaled
    x, y = image.box[:2]
    for at in ((18, 20), (5, 20), (90, 6)):
        a, b = shown.pixelColor(round((x + at[0]) * k), round((y + at[1]) * k)), real.pixelColor(*at)
        assert max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) < 12


def test_signing_in_shows_everybody(online):
    pc = online(Server(token=None))
    seen = []
    pc.win.sign_in(seen.append)
    settle(pc)
    assert seen == ["https://server/auth/start"] and pc.win._share.isActive()
    assert says(pc, "ann") and says(pc, "You") and "google" not in pc.spots


def test_waiting_for_the_browser_can_be_cancelled(online):
    pc = online(Server(token=None))
    pc.win.signing_in = True
    pc.win.refresh()
    assert "google" not in pc.spots
    pc.click("cancel")
    assert not pc.win.signing_in and "google" in pc.spots


def test_people_see_hours_and_no_tasks(online):
    pc = online(Server())
    said = texts(pc)
    assert {"ann", "You", "1h 30m", "30m"} <= set(said) and not [t for t in said if "task" in t.lower()]


def test_join_create_and_goal(online):
    server = Server()
    pc = online(server)
    QApplication.clipboard().setText("")
    for key, text, call in (
            ("join", "abcde-fghjk", ("POST", "/groups/join", {"invite": "ABCDEFGHJK"})),
            ("new", "Exam", ("POST", "/groups", {"name": "Exam"})),
            ("goal", "20", ("PATCH", "/groups/g", {"name": "Study", "goal": 1200}))):
        pc.click("menu")
        pc.click(key)
        assert pc.line.hasFocus()
        sent = len(server.calls)
        click(pc, "send")                           # nothing typed yet: nothing happens
        assert len(server.calls) == sent and pc.win.page.mode == key
        QTest.mouseClick(pc.line, Qt.MouseButton.LeftButton)
        pc.type(text)
        settle(pc)
        assert call in server.calls and pc.win.page.mode is None


def test_the_copied_code_is_already_there(online):
    pc = online(Server())
    QApplication.clipboard().setText("abcde-fghjk")
    pc.click("menu")
    pc.click("join")
    assert pc.line.text() == "ABCDEFGHJK"
    pc.press(Qt.Key.Key_Escape)
    pc.press(Qt.Key.Key_Escape)
    QApplication.clipboard().setText("my secret diary")
    if pc.win.page.mode != "menu":
        pc.click("menu")
    pc.click("join")
    assert pc.line.text() == ""


def test_a_wrong_code_is_said_and_stays(online):
    server = Server()
    pc = online(server)
    QApplication.clipboard().setText("")
    pc.click("menu")
    pc.click("join")
    server.fail = AccountError("No group has this code.", 404)
    pc.type("abcdefghjk")
    settle(pc)
    assert pc.win.page.wrong == "No group has this code." and pc.win.page.text == "ABCDEFGHJK"


def test_offline_keeps_the_last_board(online):
    server = Server()
    pc = online(server)
    server.fail = AccountError(OFFLINE)
    pc.win.share()
    settle(pc)
    assert pc.win.wrong == OFFLINE and says(pc, "ann")


def test_leaving_asks_first(online):
    server = Server()
    pc = online(server)
    leave = ("DELETE", "/groups/g/members/me", None)
    pc.click("menu")
    pc.click("leave")
    assert says(pc, "Leave Study?") and leave not in server.calls
    pc.click("back")
    assert leave not in server.calls
    if pc.win.page.mode != "menu":
        pc.click("menu")
    pc.click("leave")
    click(pc, "send")
    assert leave in server.calls and pc.win.page.mode is None


def test_only_the_owner_sets_the_goal_and_three_groups_are_enough(online):
    server = Server()
    server.boards = [board(("me", 30, 1), ("ann", 20, 1))] * 3
    pc = online(server)
    pc.click("menu")
    assert not {"goal", "new", "join"} & set(pc.spots) and "leave" in pc.spots
    pc.click("back")
    pc.click("next")
    assert pc.win.page.at == 1


def test_a_group_with_only_me_shows_its_code(online):
    server = Server()
    server.boards = [board(("me", 30, 1), owner=True)]
    pc = online(server)
    assert says(pc, "ABCDE-FGHJK")
    pc.click("copy")
    assert QApplication.clipboard().text() == "ABCDE-FGHJK" and pc.win.page.copied


def test_no_group_yet(online):
    server = Server()
    server.boards = []
    pc = online(server)
    assert {"new", "join"} <= set(pc.spots)


@pytest.mark.parametrize("size", ["s", "m", "l"])
def test_long_names_and_many_people(online, size):
    server = Server()
    people = [("W" * 24, 6000, 2), ("كتابة", 500, 1)] + [(f"p{i}", 50, 1) for i in range(18)]
    server.boards = [{**board(*people, ("me", 0, 1), goal=60_000, owner=True), "name": "W" * 40}]
    pc = online(server, size=size)
    assert pc.win.size().toTuple() == SIZES[size].card and pc.win.card.paper.labels
    for _ in range(25):
        pc.press(Qt.Key.Key_Down)
    assert says(pc, "You")


# ── settings and the account ──

def test_every_setting_is_one_click_and_saved(make, tmp_path):
    pc = make()
    pc.click("settings")
    rows = [k for k in pc.spots if k not in ("timer", "time", "groups", "settings")]
    assert rows == ["theme", "size", "anim", "sounds", "goal", "away", "tray", "updates", "account", "export"]
    played = []
    window.sound.play, real = played.append, window.sound.play
    try:
        for key in rows[:-2]:
            pc.click(key)
    finally:
        window.sound.play = real
    saved = json.loads((tmp_path / "data.json").read_text())["settings"]
    assert saved["theme"] == "sea" and saved["size"] == "l" and pc.store.goal == 180
    assert (saved["anim"], saved["sounds"], saved["away"], saved["tray"], saved["updates"]) == \
        (False, True, False, False, False)
    assert played == ["rested"]


def test_export(make, tmp_path):
    pc = make()
    pc.did("Thesis, part 1", 1, 60)
    pc.click("settings")
    pc.win.ask_path = lambda name: str(tmp_path / name)
    pc.click("export")
    text = (tmp_path / "parasang-time-2026-12-29.csv").read_text(encoding="utf-8-sig")
    assert "Thesis, part 1" in text and says(pc, "Saved.")
    pc.win.ask_path = lambda name: str(tmp_path / "no" / "such" / "folder.csv")
    pc.click("export")
    assert says(pc, "Can't save")


def test_a_new_name_sync_and_signing_out(online):
    server = Server()
    pc = online(server, "settings")
    pc.click("account")
    assert says(pc, "Nomad 1") and "erase" not in pc.spots
    pc.click("name")
    pc.type("Zed")
    settle(pc)
    assert ("PATCH", "/me", {"nickname": "Zed"}) in server.calls and pc.win.page.where == "account"
    pc.click("sync")
    assert " ".join(sync.ASK.split()) in " ".join(" ".join(texts(pc)).split()) and not pc.win.sync_on
    pc.click("no")
    assert not pc.win.sync_on
    click(pc, "out")
    assert not server.signed_in and pc.win.club is None and "google" in pc.spots


def test_deleting_the_account_asks_first(online):
    server = Server()
    pc = online(server, "settings")
    pc.click("account")
    pc.click("delete")
    assert server.signed_in and says(pc, "Your time on this computer stays")
    pc.click("no")
    assert server.signed_in
    pc.click("delete")
    click(pc, "yes")
    assert not server.signed_in


# ── a new version ──

class Updater:
    newest, answer = "1.0.1", ""

    def __init__(self):
        self.asked = []

    def check(self, on):
        self.asked.append(on)
        return self.newest if on else None

    def install(self, progress):
        progress("Half of it")
        return self.answer


def test_a_new_version_is_a_small_sign(make):
    updater = Updater()
    pc = make(updater=updater)
    pc.win.look_for_updates()
    settle(pc)
    assert pc.win.newer == "1.0.1" and "update" in pc.spots
    updater.answer = "There is no room on the disk."
    click(pc, "update")
    assert says(pc, "no room on the disk") and not pc.win.updating
    pc.win.set_setting("updates", False)
    settle(pc)
    asked = len(updater.asked)
    pc.win.look_for_updates()
    settle(pc)
    assert "update" not in pc.spots and len(updater.asked) == asked


def test_without_the_updater_there_is_no_sign(make):
    pc = make(updater=None)
    pc.win.look_for_updates()
    assert pc.win.newer == "" and "update" not in pc.spots


def test_a_picture_never_touches_the_network(make):
    pc = make(preview=True, updater=Updater())
    pc.win.account = server = Server()
    pc.click("groups")
    pc.win._watch_account()
    pc.win.share()
    pc.win.look_for_updates()
    settle(pc)
    assert server.calls == [] and pc.win.updater.asked == []


# ── nothing is crowded ──

def crowded(pc):
    """Buttons that lie on one another or outside of the card, in art pixels."""
    found, card = [], pc.win.card.paper
    boxes = [(s.key, s.box) for s in card.spots]
    for key, (x, y, w, h) in boxes:
        if x < 0 or y < 0 or x + w > card.w or y + h > card.h + 1:
            found.append((key, "outside", (x, y, w, h)))
    for i, (one, (x, y, w, h)) in enumerate(boxes):
        for other, (a, b, c, d) in boxes[i + 1:]:
            wide, high = min(x + w, a + c) - max(x, a), min(y + h, b + d) - max(y, b)
            if min(wide, high) > 3:                 # the rims of two may touch
                found.append((one, other, (wide, high)))
    return found


@pytest.mark.parametrize("size", ["s", "m", "l"])
@pytest.mark.parametrize("theme", list(THEMES))
def test_no_page_is_crowded(online, size, theme):
    server = Server()
    pc = online(server, "settings", size)
    pc.win.set_setting("theme", theme)
    for ago in range(4):
        pc.did("A long name for a thing", ago, 100, hour=6)
        pc.did("Reading", ago, 30, hour=4)
    pc.win.tracked()
    pc.desk.end_party()
    walk = {"timer": (), "choose": ("choose",), "running": ("25 minutes", "main"), "break": (),
            "mini": ("mini",), "time": ("big", "time"), "entry": ("day 5", "row"),
            "groups": ("back", "groups"), "menu": ("menu",), "join": ("join",),
            "settings": ("settings",), "account": ("account",), "sync": ("sync",), "delete": ("no", "delete")}
    pc.click("timer")
    wrong = {}
    for name, keys in walk.items():
        for key in keys:
            pc.click(key if key != "row" else rows(pc)[0])
        if name == "break":
            pc.wait(25 * 60 + 5)
        if crowded(pc):
            wrong[name] = crowded(pc)
    assert not wrong
