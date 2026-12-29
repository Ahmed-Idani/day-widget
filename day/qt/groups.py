"""The GROUPS page: signing in, all your groups, one of them, and the account.

What it shows comes from day.teams; the network calls are in day.account and
run on a thread (Net), so the widget never waits for them.
"""
import threading

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from day import charts, teams
from day.account import AccountError
from day.qt.painter import PainterCanvas
from day.qt.widgets import (Button, Clickable, Elided, InputBox, PixelText, fill_list, footer,
                            font, muted, px, qcolor, scroll_list, text_label)

LIST_MAX_H = 300
SURE_MS = 4000


class Net(QObject):
    """Runs account calls on a thread, one after the other, and brings the answer back."""
    _done = Signal(object, object, object)

    def __init__(self, parent):
        super().__init__(parent)
        self.lock = threading.Lock()
        self.closing = False
        self._done.connect(lambda then, answer, wrong: self.closing or then(answer, wrong))

    def run(self, work, then):
        """then(answer, "" or what is wrong), on the UI's thread."""
        def go():
            answer, wrong = None, ""
            with self.lock:
                try:
                    answer = work()
                except AccountError as e:
                    wrong = str(e)
                except Exception:               # an answer that makes no sense
                    wrong = "That did not work. Try again later."
            if not self.closing:
                self._done.emit(then, answer, wrong)
        threading.Thread(target=go, daemon=True).start()


class GrowBar(QWidget):
    """A horizontal bar that grows to its length, unless animations are off."""

    def __init__(self, look, frac, color, animate):
        super().__init__()
        self.look, self.frac, self.color = look, frac, color
        self.grow = 0.0 if animate else 1.0
        self.setFixedHeight(4 * look.px)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._step)
        if animate and frac > 0:
            self.timer.start(30)

    def _step(self):
        self.grow = min(1.0, self.grow + 0.06)
        if self.grow >= 1.0:
            self.timer.stop()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        eased = 1 - (1 - self.grow) ** 3
        charts.hbar(PainterCanvas(p), self.width(), self.height(), self.look.px,
                    self.frac * eased, self.color, self.look.theme["text"])
        p.end()


class MemberRow(QWidget):
    def __init__(self, look, m, animate):
        super().__init__()
        T = look.theme
        color = qcolor(T["accent"] if m.you else T["text"])
        row = QHBoxLayout(self)
        row.setContentsMargins(0, px(look, 6), 0, px(look, 6))
        row.setSpacing(12)
        place = PixelText(look, 2, "accent" if m.place == "1" or m.you else "text")
        place.set_text(m.place)
        place.setMinimumWidth(px(look, 22))
        row.addWidget(place, 0, Qt.AlignmentFlag.AlignVCenter)
        middle = QVBoxLayout()
        middle.setSpacing(3)
        name = QHBoxLayout()
        name.addWidget(Elided(m.name + (" (you)" if m.you else ""), font(look, 14), color), 1)
        name.addWidget(text_label(look, m.tasks, 11, muted(look, 0.55)))
        middle.addLayout(name)
        middle.addWidget(GrowBar(look, m.frac, T["accent"] if m.you else T["text"], animate))
        row.addLayout(middle, 1)
        time = text_label(look, m.time, 13, color)
        time.setFixedWidth(time.fontMetrics().horizontalAdvance("100h 00m"))   # all bars equally long
        time.setAlignment(Qt.AlignmentFlag.AlignRight)
        row.addWidget(time, 0, Qt.AlignmentFlag.AlignVCenter)

    def mousePressEvent(self, e):
        e.accept()


class GroupRow(QWidget):
    """One of your groups (teams.GroupCard). A click opens it."""

    def __init__(self, look, g, animate, on_click):
        super().__init__()
        self.look, self.g, self.on_click = look, g, on_click
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        T = look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(0, px(look, 9), px(look, 6), px(look, 10))
        v.setSpacing(px(look, 3))
        top, low = QHBoxLayout(), QHBoxLayout()
        top.addWidget(Elided(g.name, font(look, 15, QFont.Weight.DemiBold), qcolor(T["text"])), 1)
        top.addWidget(text_label(look, "▸", 13, qcolor(T["accent"])))
        low.addWidget(text_label(look, g.about, 12, qcolor(T["accent"])), 1)
        low.addWidget(text_label(look, g.time, 12, muted(look, 0.65)))
        v.addLayout(top)
        v.addLayout(low)
        if g.goal >= 0:
            v.addWidget(GrowBar(look, g.goal, T["accent"], animate))

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            QTimer.singleShot(0, self.on_click)     # it rebuilds the list, this row included

    def paintEvent(self, _e):
        line, la = self.look.theme["line"]
        p = QPainter(self)
        p.fillRect(0, self.height() - 1, self.width(), 1, qcolor(line, la))
        p.end()


class GroupsPage(QWidget):
    """win: the DayWindow (store, log, look, scene, account, net, club).

    place: "list" (all groups), "board" (win.group) or "account".
    mode: what the line to type in is for, a key of teams.ASK, or None.
    """

    def __init__(self, win):
        super().__init__()
        self.win, self.look = win, win.look
        self.dragging, self.editing = False, None
        self.place, self.mode, self.wrong, self.sure = "list", None, "", None
        self.asking = False                       # showing what sync sends, before it is turned on
        look, T = self.look, self.look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(px(look, 20), px(look, 20), px(look, 20), px(look, 12))
        v.setSpacing(0)
        self.title = PixelText(look, 2, "accent")
        self.big = PixelText(look, 3, "text")
        for text in (self.title, self.big):
            v.addWidget(text)
            v.addSpacing(5)
        self.goal_row = QVBoxLayout()
        v.addLayout(self.goal_row)
        self.goal_bar = None
        self.left = text_label(look, "", 12, muted(look, 0.6))
        v.addWidget(self.left)

        self.gap = QWidget()                      # the scene's strip
        self.gap.setFixedHeight(T["gap"](look.px))
        self.gap.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        v.addWidget(self.gap)

        self.scroll, self.list, self.rows = scroll_list(look)
        v.addWidget(self.scroll)
        self.text = text_label(look, "", 13, muted(look, 0.8))
        self.text.setWordWrap(True)
        self.text.setContentsMargins(0, 6, 0, 6)
        v.addWidget(self.text)
        self.sign_in = Button(look, "SIGN IN WITH GOOGLE", self._sign_in)
        v.addWidget(self.sign_in)
        self.private = text_label(look, teams.PRIVACY, 11, muted(look, 0.6))
        self.private.setWordWrap(True)
        self.private.setContentsMargins(0, 8, 0, 0)
        v.addWidget(self.private)

        # the line to type in, with its button
        self.links = {}
        v.addSpacing(px(look, 8))
        self.form = InputBox(look, "", self._on_enter)
        self.entry = self.form.entry
        self.enter = Button(look, "", self._on_enter)
        self.form.row.addWidget(self.enter)
        v.addWidget(self.form)
        self.problem = text_label(look, "", 11, qcolor(T["prio"][1]))
        self.problem.setWordWrap(True)
        v.addWidget(self.problem)

        self.buttons = QWidget()
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, px(look, 10), 0, 0)
        row.setSpacing(px(look, 10))
        for name, strong in (("new", True), ("join", False), ("invite", True)):
            self.links[name] = Button(look, "", lambda n=name: self._link(n), strong)
            row.addWidget(self.links[name], 1)
        v.addWidget(self.buttons)

        self.sync_text = text_label(look, "", 11, muted(look, 0.8))
        self.sync_text.setWordWrap(True)
        self.sync_text.setContentsMargins(0, px(look, 10), 0, 0)
        for names in (("goal", "leave", "cancel"), ("rename", "out", "delete"), ("sync", "erase")):
            if "sync" in names:
                v.addWidget(self.sync_text)
            line = QHBoxLayout()
            line.setContentsMargins(0, px(look, 8), 0, 0)
            line.setSpacing(14)
            for name in names:
                self.links[name] = Clickable(look, "", 12, muted(look, 0.8),
                                             lambda n=name: self._link(n))
                line.addWidget(self.links[name])
            line.addStretch(1)
            v.addLayout(line)
        foot, (self.back, self.other) = footer(look, [("", self._back), ("", self._other)])
        v.addLayout(foot)
        self.update_from_server()

    # ── where the scene draws ──
    def horizon(self, card):
        return self.gap.mapTo(card, QPoint(0, self.gap.height())).y() - 12

    def ring_center(self, card):
        p = self.big.mapTo(card, self.big.rect().center())
        return p.x(), p.y()

    # ── content ──
    def tick(self):
        pass                                      # the window's own timer asks the server

    def refresh(self, animate=True):
        look, club, today = self.look, self.win.club, self.win.store.clock()
        signed_in = self.win.account.signed_in
        groups = club["groups"] if signed_in and club else []
        board = club["board"] if groups else None
        if not signed_in or self.place == "board" and club and self.win.group not in \
                [g["id"] for g in groups]:
            self.place = "list"                   # signed out, or not in that group any more
        here = self.place
        view = teams.group_view(board, today) if here == "board" and board \
            and board["id"] == self.win.group else None
        animate = animate and look.anim and not self.win.preview

        self.title.set_text(view.name if view else "Your account" if here == "account"
                            else "This week" if groups else "Together")
        self.big.set_text(view.together if view else
                          teams.nickname(club) if here == "account" and club else "Groups")
        self.left.setText(view.days_left if view else teams.days_left(today) if groups else "")
        self.left.setVisible(bool(self.left.text()) and here != "account")
        self._goal(view, animate)
        rows = [MemberRow(look, m, animate) for m in view.members] if view else \
            [GroupRow(look, g, animate, lambda i=g.id: self.open(i))
             for g in teams.group_cards(groups)] if here == "list" else []
        fill_list(self.scroll, self.list, self.rows, rows, LIST_MAX_H)
        self.text.setText(teams.WHAT if not signed_in else "Asking the server…" if not club else
                          view.nudge if view else "Asking the server…" if here == "board" else
                          "" if here == "account" or groups else teams.ALONE)
        self.text.setVisible(bool(self.text.text()))
        self.sign_in.setVisible(not signed_in)
        self.sign_in.setText("WAITING FOR YOUR BROWSER: CANCEL" if self.win.signing_in
                             else "SIGN IN WITH GOOGLE")
        self.private.setVisible(not signed_in)

        typing = bool(signed_in and club and self.mode)
        self.form.setVisible(typing)
        if typing:
            self.entry.setPlaceholderText(teams.ASK[self.mode])
            self.enter.setText(teams.GO[self.mode])
        self.problem.setText(self.wrong)
        self.problem.setVisible(bool(self.wrong))
        self._links(club if signed_in else None, view, typing)
        self.back.setText("[ < TRACK ]" if here == "list" else "[ < GROUPS ]")
        self.other.setText("" if not signed_in or here == "account" else "[ ACCOUNT ]")
        self.win.scene.progress = self.win.store.progress()
        self.win.card.update()

    def _goal(self, view, animate):
        if self.goal_bar is not None:
            self.goal_row.removeWidget(self.goal_bar)
            self.goal_bar.hide()
            self.goal_bar.deleteLater()
            self.goal_bar = None
        if view and view.goal >= 0:
            self.goal_bar = GrowBar(self.look, view.goal, self.look.theme["accent"], animate)
            self.goal_row.addWidget(self.goal_bar)
            self.goal_bar.show()

    def _links(self, club, view, typing):
        """The buttons and links that make sense here and now."""
        words, sync_text = {}, ""
        if typing:
            words = {"cancel": "cancel"}
        elif self.place == "list" and club:
            words = {"new": "NEW GROUP", "join": "JOIN WITH A CODE"}
        elif view:
            words = {"invite": f"COPY INVITE {view.invite}", "leave": "leave this group",
                     "goal": ("change the goal" if view.goal >= 0 else "set a goal")
                     if view.owner else ""}
        if self.place == "account":
            if not typing:
                words = {"out": "sign out", **({"rename": "change my name",
                                                "delete": "delete account"} if club else {})}
            sync_text, words["sync"], words["erase"] = self.win.syncing.sync.words(self.asking)
        self.sync_text.setText(sync_text)
        self.sync_text.setVisible(bool(sync_text))
        for name, link in self.links.items():
            text = words.get(name, "")
            link.setText(f"sure? {text}" if text and self.sure == name else text)
            link.setVisible(bool(text))
        self.buttons.setVisible(any(words.get(n) for n in ("new", "join", "invite")))

    def update_from_server(self):
        if self.win.account.signed_in:
            self.win.share()

    # ── from one place to another ──
    def go(self, place):
        self.place, self.mode, self.wrong, self.sure, self.asking = place, None, "", None, False
        self.entry.clear()
        self.refresh()

    def open(self, group):
        """Show one group; its ranking comes from the server if it is not here yet."""
        self.win.group = group
        self.go("board")
        self.win.share()

    def _back(self):
        if self.place == "list":
            self.win.show_page("track")
        else:
            self.go("list")

    def _other(self):
        if self.other.text():
            self.go("account")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.mode:
            self._link("cancel")
        else:
            super().keyPressEvent(e)

    # ── what the user does ──
    def _sign_in(self):
        if self.win.signing_in:
            self.win.signing_in = False
        else:
            self.win.sign_in(lambda url: QDesktopServices.openUrl(QUrl(url)))
        self.wrong = ""
        self.refresh(animate=False)

    def _do(self, work, after=lambda: None):
        """Something on the server, then a fresh look at it."""
        def then(_answer, wrong):
            if not wrong:
                after()
            self.win.share(wrong)
        self.wrong = ""
        self.win.net.run(work, then)

    def _on_enter(self):
        text, account, club, mode = self.entry.text().strip(), self.win.account, self.win.club, self.mode
        if not text or not mode or not club:
            return

        def done():                               # what was typed stays there if it did not work
            self.mode = None
            self.entry.clear()
        if mode == "goal":
            minutes, board = teams.goal_minutes(text), club["board"]
            if minutes is None:
                self.wrong = "Write the hours, like 20."
                self.refresh(animate=False)
                return
            self._do(lambda: account.call("PATCH", f"/groups/{board['id']}",
                                          {"name": board["name"], "goal": minutes}), done)
        elif mode == "rename":
            self._do(lambda: account.call("PATCH", "/me", {"nickname": text}), done)
        else:
            path, body = ("/groups", {"name": text}) if mode == "new" else \
                ("/groups/join", {"invite": text[:40]})

            def enter():
                self.win.group = account.call("POST", path, body)["id"]

            def entered():                        # straight to the new group, and its invite code
                done()
                self.place = "board"
            self._do(enter, entered)

    def _type(self, mode):
        self.mode, self.wrong = mode, ""
        # The code that was just copied is most likely the one to join with.
        self.entry.setText(teams.code_in(QGuiApplication.clipboard().text()) if mode == "join" else "")
        self.refresh(animate=False)
        self.entry.setFocus()

    def _link(self, name):
        account, club, syncing = self.win.account, self.win.club, self.win.syncing
        if name == "erase" and self.asking:
            self.asking = False                   # "no"
        elif name in ("leave", "delete", "erase") and self.sure != name:
            self.sure = name                      # a second click within a few seconds does it
            QTimer.singleShot(SURE_MS, self, self._not_sure)
        elif name == "invite":
            QGuiApplication.clipboard().setText(club["board"]["invite"])
            self.links["invite"].setText("COPIED: SEND IT TO A FRIEND")
            QTimer.singleShot(SURE_MS, self, lambda: self.refresh(animate=False))
            return
        elif name in ("new", "join", "goal", "rename"):
            self._type(name)
            return
        elif name == "cancel":
            self.mode, self.wrong = None, ""
            self.entry.clear()
        elif name == "sync":
            if syncing.sync.on:
                syncing.turn_off()
            elif self.asking:
                self.asking = False
                syncing.turn_on()
            else:
                self.asking, self.sure = True, None
        elif name == "erase":
            self.sure, self.wrong = None, ""
            syncing.erase(self.win.show_problem)
        elif name == "leave":
            self.sure = None
            tid = club["board"]["id"]
            self._do(lambda: account.call("DELETE", f"/groups/{tid}/members/me"),
                     lambda: setattr(self, "place", "list"))
        elif name == "delete":
            self.sure = None
            self._do(account.delete, syncing.sync.erased)
        else:
            self.sure = None
            self._do(account.sign_out)
        self.refresh(animate=False)

    def _not_sure(self):
        if self.sure:
            self.sure = None
            self.refresh(animate=False)
