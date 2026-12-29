"""The GROUPS page: signing in, the week's ranking and the goal of a private group.

What it shows comes from day.teams; the network calls are in day.account and
run on a thread (Net), so the widget never waits for them.
"""
import threading

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from day import charts, teams
from day.account import AccountError
from day.qt.painter import PainterCanvas
from day.qt.widgets import (Clickable, Elided, PixelText, fill_list, footer, font, muted,
                            plain_entry, px, qcolor, scroll_list, text_label)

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


class GroupsPage(QWidget):
    """win: the DayWindow (store, log, look, scene, account, net, club)."""

    def __init__(self, win):
        super().__init__()
        self.win, self.look = win, win.look
        self.dragging, self.editing = False, None
        self.mode, self.wrong, self.sure = "join", "", None
        self.asking = False                       # showing what sync sends, before it is turned on
        look, T = self.look, self.look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(px(look, 20), px(look, 20), px(look, 20), px(look, 12))
        v.setSpacing(0)
        head = QHBoxLayout()
        self.title = PixelText(look, 2, "accent")
        head.addWidget(self.title)
        head.addStretch(1)
        self.next = Clickable(look, "", 12, muted(look, 0.75), self._next_group)
        head.addWidget(self.next)
        v.addLayout(head)
        v.addSpacing(5)
        self.together = PixelText(look, 3, "text")
        v.addWidget(self.together)
        v.addSpacing(6)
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
        self.sign_in = Clickable(look, "[ SIGN IN WITH GOOGLE ]", 14, qcolor(T["accent"]),
                                 self._sign_in, QFont.Weight.Bold)
        v.addWidget(self.sign_in)
        self.private = text_label(look, teams.PRIVACY, 11, muted(look, 0.6))
        self.private.setWordWrap(True)
        self.private.setContentsMargins(0, 8, 0, 0)
        v.addWidget(self.private)
        self.entry = plain_entry(look, QLineEdit())
        self.entry.returnPressed.connect(self._on_enter)
        v.addWidget(self.entry)
        self.problem = text_label(look, "", 11, qcolor(T["prio"][1]))
        self.problem.setWordWrap(True)
        v.addWidget(self.problem)

        self.links = {}
        self.sync_text = text_label(look, "", 11, muted(look, 0.8))
        self.sync_text.setWordWrap(True)
        self.sync_text.setContentsMargins(0, px(look, 8), 0, 0)
        for names in (("invite", "new", "goal"), ("rename", "leave", "out", "delete"),
                      ("sync", "erase")):
            if "sync" in names:
                v.addWidget(self.sync_text)
            line = QHBoxLayout()
            line.setContentsMargins(0, px(look, 6), 0, 0)
            line.setSpacing(14)
            for name in names:
                self.links[name] = Clickable(look, "", 11, muted(look, 0.75),
                                             lambda n=name: self._link(n))
                line.addWidget(self.links[name])
            line.addStretch(1)
            v.addLayout(line)
        v.addLayout(footer(look, [("[ < TRACK ]", lambda: win.show_page("track")),
                                  ("[ STATS ]", lambda: win.show_page("summary"))])[0])
        self.update_from_server()

    # ── where the scene draws ──
    def horizon(self, card):
        return self.gap.mapTo(card, QPoint(0, self.gap.height())).y() - 12

    def ring_center(self, card):
        p = self.together.mapTo(card, self.together.rect().center())
        return p.x(), p.y()

    # ── content ──
    def tick(self):
        pass                                      # the window's own timer asks the server

    def refresh(self, animate=True):
        look, club = self.look, self.win.club
        signed_in = self.win.account.signed_in
        board = club["board"] if signed_in and club else None
        view = teams.group_view(board, self.win.store.clock()) if board else None
        animate = animate and look.anim and not self.win.preview
        self.title.set_text(view.name if view else "Groups")
        self.together.set_text(view.together if view else "Together")
        self.left.setText(view.days_left if view else "")
        self.left.setVisible(bool(view))
        ids = [g["id"] for g in club["groups"]] if view else []
        self.next.setText(f"group {ids.index(board['id']) + 1} of {len(ids)} >"
                          if len(ids) > 1 and board["id"] in ids else "")
        if self.goal_bar is not None:
            self.goal_row.removeWidget(self.goal_bar)
            self.goal_bar.hide()
            self.goal_bar.deleteLater()
            self.goal_bar = None
        if view and view.goal >= 0:
            self.goal_bar = GrowBar(look, view.goal, look.theme["accent"], animate)
            self.goal_row.addWidget(self.goal_bar)
            self.goal_bar.show()
        fill_list(self.scroll, self.list, self.rows,
                  [MemberRow(look, m, animate) for m in view.members] if view else [], LIST_MAX_H)
        self.text.setText(view.nudge if view else teams.WHAT if not signed_in else
                          teams.ALONE if club else "Asking the server…")
        self.sign_in.setVisible(not signed_in)
        self.sign_in.setText("[ WAITING FOR YOUR BROWSER: CANCEL ]" if self.win.signing_in
                             else "[ SIGN IN WITH GOOGLE ]")
        self.private.setVisible(not signed_in)
        self.entry.setVisible(bool(signed_in and club))
        self.entry.setPlaceholderText(teams.ASK[self.mode])
        self.problem.setText(self.wrong)
        self.problem.setVisible(bool(self.wrong))
        words = {"invite": f"copy invite {view.invite}" if view else "",
                 "new": "new group" if self.mode != "new" else "join a group",
                 "goal": "goal" if view and view.owner else "", "leave": "leave" if view else "",
                 "rename": "rename me",
                 "out": "sign out", "delete": "delete account"}
        text, words["sync"], words["erase"] = self.win.syncing.sync.words(self.asking)
        self.sync_text.setText(text)
        self.sync_text.setVisible(bool(signed_in and text))
        for name, link in self.links.items():
            text = words[name] if signed_in and (club or name in ("out", "sync", "erase")) else ""
            link.setText(f"sure? {text}" if self.sure == name else text)
            link.setVisible(bool(text))
        self.win.scene.progress = self.win.store.progress()
        self.win.card.update()

    def update_from_server(self):
        if self.win.account.signed_in:
            self.win.share()

    def _next_group(self):
        ids = [g["id"] for g in self.win.club["groups"]]
        self.win.group = ids[(ids.index(self.win.club["board"]["id"]) + 1) % len(ids)]
        self.win.share()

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
        text, account, club = self.entry.text().strip(), self.win.account, self.win.club
        if not text:
            return
        if self.mode == "goal":
            minutes, board = teams.goal_minutes(text), club["board"]
            if minutes is None:
                self.wrong = "Write the hours, like 20."
                self.refresh(animate=False)
                return
            self._do(lambda: account.call("PATCH", f"/groups/{board['id']}",
                                          {"name": board["name"], "goal": minutes}))
        elif self.mode == "rename":
            self._do(lambda: account.call("PATCH", "/me", {"nickname": text}))
        else:
            path, body = ("/groups", {"name": text}) if self.mode == "new" else \
                ("/groups/join", {"invite": text[:40]})

            def enter():
                self.win.group = account.call("POST", path, body)["id"]
            self._do(enter)
        self.entry.clear()
        self.mode = "join"

    def _link(self, name):
        account, club, syncing = self.win.account, self.win.club, self.win.syncing
        if name == "erase" and self.asking:
            self.asking = False                   # "no"
        elif name in ("leave", "delete", "erase") and self.sure != name:
            self.sure = name                      # a second click within a few seconds does it
            QTimer.singleShot(SURE_MS, self, self._not_sure)
        elif name == "invite":
            QGuiApplication.clipboard().setText(club["board"]["invite"])
            self.links["invite"].setText("copied: send it to a friend")
            return
        elif name in ("new", "goal", "rename"):
            self.mode = "join" if self.mode == name else name
            self.entry.setFocus()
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
            self._do(lambda: account.call("DELETE", f"/groups/{tid}/members/me"))
        elif name == "delete":
            self.sure = None
            self._do(account.delete, syncing.sync.erased)
        else:
            self.sure = None
            self._do(account.sign_out)
        self.refresh(animate=False)

    def _not_sure(self):
        self.sure = None
        self.refresh(animate=False)
