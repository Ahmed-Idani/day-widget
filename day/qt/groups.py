"""The GROUPS page: signing in, and all your groups with everybody in them.

What it shows comes from day.teams; the network calls are in day.account and
run on a thread (Net), so the widget never waits for them.
"""
import threading

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QMenu, QVBoxLayout, QWidget

import pixel
from day import teams
from day.account import AccountError
from day.qt.page import Page
from day.qt.painter import PainterCanvas
from day.qt.widgets import (Bar, Button, Clickable, Elided, InputBox, PixelText, fill_list, font,
                            muted, px, qcolor, scroll_list, text_label)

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
    """One group (teams.Group): how it is doing and who is in it, or how to get somebody in."""

    def __init__(self, page, g):
        super().__init__()
        self.g = g
        look, T = page.look, page.look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(0, px(look, 4), px(look, 8), px(look, 14))
        v.setSpacing(px(look, 4))
        top = QHBoxLayout()
        top.setSpacing(px(look, 8))
        top.addWidget(Elided(g.name, font(look, 15, QFont.Weight.Bold), qcolor(T["accent"])), 1)
        self.invite = Button(look, "INVITE" if g.members else "COPY", lambda: page.invite(self),
                             "soft" if g.members else "strong", tight=True)
        self.invite.setToolTip(f"Copies the code {g.invite}, to send to a friend")
        self.more = Clickable(look, "⋯", 16, muted(look, 0.8), lambda: page.menu(self),
                              QFont.Weight.Bold)
        if g.members:
            top.addWidget(self.invite)
        top.addWidget(self.more)
        v.addLayout(top)
        v.addWidget(text_label(look, g.info, 12, muted(look, 0.7)))
        if g.goal >= 0:
            goal = QHBoxLayout()
            goal.setSpacing(px(look, 8))
            goal.addWidget(Bar(look, g.goal, T["done"]), 1)
            goal.addWidget(text_label(look, g.together, 12, qcolor(T["done"])))
            v.addLayout(goal)
        self.members = [MemberLine(look, m) for m in g.members]
        for line in self.members:
            v.addLayout(line)
        if not g.members:
            v.addSpacing(px(look, 2))
            v.addWidget(text_label(look, teams.SEND, 12, qcolor(T["text"])))
            box = InputBox(look, "", lambda: None)          # the same box, with nothing to type
            box.entry.hide()
            code = PixelText(look, 2, "text")
            code.set_text(g.invite)
            box.row.addWidget(code)
            box.row.addStretch(1)
            box.row.addWidget(self.invite)
            v.addWidget(box)


class CodeField(QLineEdit):
    """Ten boxes for the ten letters of an invite code. Typing and pasting work as in any field."""

    def __init__(self, look, on_enter, on_change):
        super().__init__()
        self.look, self.code, self.on_change = look, "", on_change
        self.setFrame(False)
        self.setFixedHeight(px(look, 36))
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.returnPressed.connect(on_enter)
        self.textChanged.connect(self._changed)
        self.cursorPositionChanged.connect(lambda _a, _b: self.end(False))   # letters go at the end

    def _changed(self, text):
        self.code = teams.code_typed(text, self.code)
        if text != self.code:
            self.setText(self.code)         # comes back here
            return
        self.update()
        self.on_change()

    def paintEvent(self, _e):
        look, T, n = self.look, self.look.theme, teams.CODE_LEN
        s, dash, gap, big = look.px, px(look, 12), 3, 3
        room = self.width() - dash - (n - 2) * gap      # for the ten boxes
        edge = [room * i // n + i * gap + (dash - gap if i >= n // 2 else 0) for i in range(n)]
        p = QPainter(self)
        cr = PainterCanvas(p)
        for i in range(n):
            x, w = edge[i], room * (i + 1) // n - room * i // n
            p.fillRect(x, 0, w, self.height(), qcolor(T["text"], 0.09))
            here = i == len(self.code) and self.hasFocus()
            p.fillRect(x, self.height() - s, w, s, qcolor(T["accent"], 1 if here else 0.25))
            if i < len(self.code):
                tw, th = pixel.text_size(self.code[i], big)
                pixel.draw_text(cr, self.code[i], x + (w - tw) // 2, (self.height() - s - th) // 2,
                                big, (*T["text"], 1))
        p.fillRect(edge[n // 2] - (dash + 6) // 2, self.height() // 2 - 1, 6, s,
                   muted(look, 0.5))
        p.end()


class GroupsPage(Page):
    """mode: the screen that is shown instead of the groups, a key of teams.SCREENS, or None.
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

        inside = QVBoxLayout()                  # join, new, goal, leave: one thing to do
        inside.setContentsMargins(0, px(look, 4), 0, 0)
        inside.setSpacing(px(look, 10))
        self.code = CodeField(look, self._on_enter, self._typed)
        self.form = InputBox(look, "", self._on_enter)
        self.form.row.setContentsMargins(px(look, 10), px(look, 8), px(look, 10), px(look, 8))
        self.entry = self.form.entry
        self.entry.textChanged.connect(self._typed)
        self.enter = Button(look, "", self._on_enter)
        self.back = Button(look, "BACK", lambda: self.ask(None), "flat", tight=True)
        self.problem = text_label(look, "", 12, qcolor(look.theme["prio"][1]))
        self.problem.setWordWrap(True)
        for widget in (self.code, self.form, self.problem, self.enter, self.back):
            inside.addWidget(widget)
        v.addLayout(inside)
        self.new = Button(look, "NEW GROUP", lambda: self.ask("new"))
        self.join = Button(look, "JOIN A GROUP", lambda: self.ask("join"), "soft")
        row = QHBoxLayout()
        row.setSpacing(px(look, 8))
        for button in (self.new, self.join):
            row.addWidget(button, 1)
        inside.addLayout(row)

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
        title, todo, go = teams.SCREENS.get(self.mode, ("", "", ""))
        self.small.set_text("Groups" if self.mode else "This week" if view.groups else "Together")
        self.big.set_text(title or view.mine or "Groups")
        fill_list(self.scroll, self.list, self.rows,
                  [] if self.mode else [GroupBlock(self, g) for g in view.groups],
                  px(self.look, LIST_MAX_H))
        self.text.setText(teams.WHAT if not signed_in else "Asking the server…" if not club else
                          teams.leaving(self.target) if self.mode == "leave" else
                          todo if self.mode else
                          "" if view.groups else teams.ALONE)
        self.text.setVisible(bool(self.text.text()))
        self.sign_in.setText(WAITING if self.win.signing_in else SIGN_IN)
        self.sign_in.setVisible(not signed_in)
        self.private.setVisible(not signed_in)
        for button in (self.enter, self.back):
            button.setVisible(bool(self.mode))
        self.code.setVisible(self.mode == "join")
        self.form.setVisible(self.mode in ("new", "goal"))
        self.entry.setPlaceholderText(teams.ASK.get(self.mode, ""))
        self.enter.setText(go)
        self._typed()
        self.problem.setText(self.wrong)
        self.problem.setVisible(bool(self.wrong))
        for button in (self.new, self.join):
            button.setVisible(bool(club) and not self.mode and view.room)
        super().refresh()

    def _ready(self):
        """Whether there is enough typed to press the button."""
        return self.mode == "leave" or bool(self.entry.text().strip()) if self.mode != "join" \
            else len(self.code.code) == teams.CODE_LEN

    def _typed(self, _text=""):
        self.enter.set_kind("strong" if self._ready() else "soft")

    # ── what the user does ──
    def ask(self, mode, target=None):
        """Show the screen for this; None goes back to the groups."""
        self.mode, self.target, self.wrong = mode, target, ""
        self.entry.clear()
        # The code that was just copied is most likely the one to join with.
        self.code.setText(teams.code_in(QGuiApplication.clipboard().text()) if mode == "join" else "")
        self.refresh()
        if mode in ("join", "new", "goal"):
            (self.code if mode == "join" else self.entry).setFocus()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.mode:
            self.ask(None)
        else:
            super().keyPressEvent(e)

    def invite(self, block):
        if block.invite.text() == "COPIED":
            return
        before = block.invite.text()
        QGuiApplication.clipboard().setText(block.g.invite)
        block.invite.setText("COPIED")
        QTimer.singleShot(COPIED_MS, block.invite, lambda: block.invite.setText(before))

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
                self.code.clear()
            self.win.share(wrong)
        self.wrong = ""
        self.win.net.run(work, then)

    def _on_enter(self):
        text, call, g = self.entry.text().strip(), self.win.account.call, self.target
        if not self.mode or not self._ready():
            return
        if self.mode == "leave":
            self._do(lambda: call("DELETE", f"/groups/{g.id}/members/me"))
        elif self.mode == "goal":
            minutes = teams.goal_minutes(text)
            if minutes is None:
                self.wrong = "Write the hours, like 20."
                self.refresh()
                return
            self._do(lambda: call("PATCH", f"/groups/{g.id}", {"name": g.name, "goal": minutes}))
        elif self.mode == "new":
            self._do(lambda: call("POST", "/groups", {"name": text}))
        else:
            code = self.code.code
            self._do(lambda: call("POST", "/groups/join", {"invite": code}))
