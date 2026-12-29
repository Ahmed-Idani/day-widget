"""The GROUPS page: signing in, and all your groups with everybody in them.

What it shows comes from day.teams; the network calls are in day.account and
run on a thread (Net), so the widget never waits for them.
"""
import threading

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QMenu, QVBoxLayout, QWidget

from day import teams
from day.account import AccountError
from day.qt.page import Page
from day.qt.widgets import (Bar, Button, Clickable, Elided, InputBox, fill_list, font, muted, px,
                            qcolor, scroll_list, text_label)

LIST_MAX_H = 400
COPIED_MS = 3000
SIGN_IN, WAITING = "SIGN IN WITH GOOGLE", "WAITING FOR YOUR BROWSER: CANCEL"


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


class MemberLine(QHBoxLayout):
    """One person (teams.Member): name, bar, time."""

    def __init__(self, look, m):
        super().__init__()
        self.m, T = m, look.theme
        color = T["accent"] if m.you else T["text"]
        self.setSpacing(px(look, 8))
        name = Elided(m.name, font(look, 13), qcolor(color), wide=False)
        name.setFixedWidth(px(look, 72))
        name.setToolTip(m.name)
        self.addWidget(name)
        self.addWidget(Bar(look, m.frac, color), 1)
        time = text_label(look, m.time, 12, qcolor(color))
        time.setFixedWidth(time.fontMetrics().horizontalAdvance("100h 00m"))   # all bars equally long
        time.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.addWidget(time)


class GroupBlock(QWidget):
    """One group (teams.Group) with everybody in it."""

    def __init__(self, page, g):
        super().__init__()
        self.g = g
        look, T = page.look, page.look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(0, px(look, 4), px(look, 8), px(look, 12))
        v.setSpacing(px(look, 4))
        top = QHBoxLayout()
        top.setSpacing(px(look, 8))
        top.addWidget(Elided(g.name, font(look, 15, QFont.Weight.Bold), qcolor(T["accent"])), 1)
        self.invite = Button(look, "INVITE", lambda: page.invite(self), "soft", tight=True)
        self.invite.setToolTip(f"Copies the code {g.invite}, to send to a friend")
        self.more = Clickable(look, "⋯", 16, muted(look, 0.8), lambda: page.menu(self),
                              QFont.Weight.Bold)
        top.addWidget(self.invite)
        top.addWidget(self.more)
        v.addLayout(top)
        if g.goal >= 0:
            goal = QHBoxLayout()
            goal.setSpacing(px(look, 8))
            goal.addWidget(Bar(look, g.goal, T["done"]), 1)
            goal.addWidget(text_label(look, g.together, 12, qcolor(T["done"])))
            v.addLayout(goal)
        self.members = [MemberLine(look, m) for m in g.members]
        for line in self.members:
            v.addLayout(line)


class GroupsPage(Page):
    """mode: what the line to type in is for, a key of teams.ASK, or "leave", or None.
    target: the group (teams.Group) it is about."""
    name = "groups"

    def fill(self, v):
        look = self.look
        self.mode = self.target = None
        self.scroll, self.list, self.rows = scroll_list(look)
        v.addWidget(self.scroll)
        self.text = text_label(look, "", 14, qcolor(look.theme["text"]))
        self.text.setWordWrap(True)
        v.addWidget(self.text)
        self.sign_in = Button(look, SIGN_IN, self._sign_in)
        v.addSpacing(px(look, 8))
        v.addWidget(self.sign_in)
        self.private = text_label(look, teams.PRIVACY, 12, muted(look, 0.65))
        self.private.setWordWrap(True)
        self.private.setContentsMargins(0, px(look, 10), 0, 0)
        v.addWidget(self.private)

        self.form = InputBox(look, "", self._on_enter)        # a line to type in, with its button
        self.entry = self.form.entry
        self.enter = Button(look, "", self._on_enter)
        self.form.row.addWidget(self.enter)
        v.addWidget(self.form)
        self.problem = text_label(look, "", 11, qcolor(look.theme["prio"][1]))
        self.problem.setWordWrap(True)
        v.addWidget(self.problem)
        self.new, self.join, self.leave, self.cancel = (
            Button(look, text, on_click, kind) for text, on_click, kind in (
                ("NEW GROUP", lambda: self.ask("new"), "strong"),
                ("JOIN WITH A CODE", lambda: self.ask("join"), "soft"),
                ("LEAVE", self._leave, "strong"), ("CANCEL", lambda: self.ask(None), "soft")))
        row = QHBoxLayout()
        row.setSpacing(px(look, 8))
        for button in (self.new, self.join, self.leave, self.cancel):
            row.addWidget(button, 1)
        v.addLayout(row)

    def arrive(self):
        if self.win.account.signed_in:
            self.win.share()

    # ── content ──
    def refresh(self, animate=True):
        signed_in = self.win.account.signed_in
        club = self.win.club if signed_in else None
        view = self.view = teams.groups_view(club)
        if self.mode and not club:
            self.mode = None
        self.small.set_text("This week" if view.groups else "Together")
        self.big.set_text(view.mine or "Groups")
        fill_list(self.scroll, self.list, self.rows, [GroupBlock(self, g) for g in view.groups],
                  px(self.look, LIST_MAX_H))
        self.text.setText(teams.WHAT if not signed_in else "Asking the server…" if not club else
                          f"Leave {self.target.name}?" if self.mode == "leave" else
                          "" if view.groups or self.mode else teams.ALONE)
        self.text.setVisible(bool(self.text.text()))
        self.sign_in.setText(WAITING if self.win.signing_in else SIGN_IN)
        self.sign_in.setVisible(not signed_in)
        self.private.setVisible(not signed_in)
        self.form.setVisible(self.mode in teams.ASK)
        if self.mode in teams.ASK:
            self.entry.setPlaceholderText(teams.ASK[self.mode])
            self.enter.setText(teams.GO[self.mode])
        self.problem.setText(self.wrong)
        self.problem.setVisible(bool(self.wrong))
        for button in (self.new, self.join):
            button.setVisible(bool(club) and not self.mode and view.room)
        self.leave.setVisible(self.mode == "leave")
        self.cancel.setVisible(bool(self.mode))
        super().refresh()

    # ── what the user does ──
    def ask(self, mode, target=None):
        """Show the line to type in (or, to leave, the question); None puts it away."""
        self.mode, self.target, self.wrong = mode, target, ""
        # The code that was just copied is most likely the one to join with.
        self.entry.setText(teams.code_in(QGuiApplication.clipboard().text()) if mode == "join" else "")
        self.refresh()
        if mode in teams.ASK:
            self.entry.setFocus()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.mode:
            self.ask(None)
        else:
            super().keyPressEvent(e)

    def invite(self, block):
        QGuiApplication.clipboard().setText(block.g.invite)
        block.invite.setText("COPIED")
        QTimer.singleShot(COPIED_MS, block.invite, lambda: block.invite.setText("INVITE"))

    def menu(self, block):
        menu, g = QMenu(self), block.g
        if g.owner:
            menu.addAction("Change the goal" if g.goal >= 0 else "Set a goal").triggered.connect(
                lambda: self.ask("goal", g))
        menu.addAction("Leave the group").triggered.connect(lambda: self.ask("leave", g))
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.popup(block.more.mapToGlobal(QPoint(0, block.more.height())))

    def _sign_in(self):
        self.win.toggle_sign_in()

    def _do(self, work):
        """Something on the server, then a fresh look at it. What was typed stays if it failed."""
        def then(_answer, wrong):
            if not wrong:
                self.mode = None
                self.entry.clear()
            self.win.share(wrong)
        self.wrong = ""
        self.win.net.run(work, then)

    def _on_enter(self):
        text, call, g = self.entry.text().strip(), self.win.account.call, self.target
        if not text or self.mode not in teams.ASK:
            return
        if self.mode == "goal":
            minutes = teams.goal_minutes(text)
            if minutes is None:
                self.wrong = "Write the hours, like 20."
                self.refresh()
                return
            self._do(lambda: call("PATCH", f"/groups/{g.id}", {"name": g.name, "goal": minutes}))
        elif self.mode == "new":
            self._do(lambda: call("POST", "/groups", {"name": text}))
        else:
            self._do(lambda: call("POST", "/groups/join", {"invite": text[:40]}))

    def _leave(self):
        call, g = self.win.account.call, self.target
        self._do(lambda: call("DELETE", f"/groups/{g.id}/members/me"))
