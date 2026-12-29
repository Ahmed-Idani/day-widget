"""What every page has: the head, the scene's strip and the four tabs.

A page builds what is between them in fill(), and shows the present in refresh().
"""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from day.qt.widgets import (Clickable, IconButton, PixelText, muted, px, qcolor, text_label)

TABS = (("today", "TASKS"), ("time", "TIME"), ("groups", "GROUPS"))


class Tab(Clickable):
    """One of the places at the foot of the widget; the lit one is where you are."""

    def __init__(self, look, text, here, on_click):
        super().__init__(look, text, 13, qcolor(look.theme["accent"]) if here else muted(look, 0.6),
                         on_click, QFont.Weight.Bold)
        self.look, self.here, self.live = look, here, False
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setContentsMargins(0, px(look, 11), 0, px(look, 6))

    def set_live(self, live):
        """▮▮ behind the text: the timer runs."""
        if live != self.live:
            self.live = live
            self.update()

    def paintEvent(self, e):
        T, s = self.look.theme, self.look.px
        p = QPainter(self)
        p.fillRect(0, 0, self.width(), s, qcolor(T["accent"]) if self.here else qcolor(T["text"], 0.10))
        if self.live:
            x = (self.width() + self.fontMetrics().horizontalAdvance(self.text())) // 2 + 6
            y = self.contentsRect().center().y() - 4
            for left in (x, x + 5):
                p.fillRect(left, y, 3, 9, qcolor(T["accent"]))
        p.end()
        super().paintEvent(e)


class Page(QWidget):
    """win: the DayWindow (store, log, look, scene, account).

    name: its key in window.PAGES. editing, dragging, pending_drop: what the user is in the
    middle of, so the window and the sync leave the page alone.
    """
    name = ""

    def __init__(self, win):
        super().__init__()
        self.win, self.store, self.log, self.look = win, win.store, win.log, win.look
        self.editing = self.pending_drop = None
        self.dragging, self.wrong = False, ""
        look = self.look
        self.body = v = QVBoxLayout(self)
        v.setContentsMargins(px(look, 20), px(look, 20), px(look, 20), px(look, 10))
        v.setSpacing(0)
        self.head = QHBoxLayout()
        self.head.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        left = Qt.AlignmentFlag.AlignLeft
        self.small, self.big = PixelText(look, 2, "accent"), PixelText(look, 3, "text")
        self.line = text_label(look, "", 12, qcolor(look.theme["accent"]), QFont.Weight.DemiBold)
        self.line.hide()
        for widget, space in ((self.small, 5), (self.big, 6), (self.line, 2)):
            texts.addWidget(widget, 0, left)
            texts.addSpacing(space)
        self.head.addLayout(texts, 1)
        v.addLayout(self.head)
        self.gap = QWidget()                      # the scene's strip (dunes, the robot)
        self.gap.setFixedHeight(look.theme["gap"](look.px))
        self.gap.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        v.addWidget(self.gap)
        self.fill(v)
        v.addSpacing(px(look, 14))
        v.addLayout(self._tabs())

    def _tabs(self):
        row, self.tabs = QHBoxLayout(), {}
        row.setSpacing(0)
        for name, text in (*TABS, ("settings", "")):
            self.tabs[name] = tab = Tab(self.look, text, name == self.name,
                                        lambda n=name: self.win.show_page(n))
            row.addWidget(tab, 3 if text else 2)
        gear = IconButton(self.look, "gear", lambda: self.win.show_page("settings"), "Settings",
                          lit=self.name == "settings")
        inside = QHBoxLayout(tab)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.addWidget(gear, 0, Qt.AlignmentFlag.AlignCenter)
        return row

    # ── where the scene draws ──
    def horizon(self, card):
        """y of the bottom of the scene's strip, in the card's coordinates (minus 12, as GTK)."""
        return self.gap.mapTo(card, QPoint(0, self.gap.height())).y() - 12

    def ring_center(self, card):
        """Where the big worm's sparks come from."""
        p = self.big.mapTo(card, self.big.rect().center())
        return p.x(), p.y()

    # ── content ──
    def fill(self, v):
        raise NotImplementedError

    def refresh(self, animate=True):
        self.tabs["time"].set_live(bool(self.log.running))
        self.win.scene.progress = self.store.progress()
        self.win.card.update()

    def arrive(self):
        """The user has come to this page."""

    def tick(self):
        """A minute has passed while something runs."""

    def commit(self):
        """Keep what is being typed: another page comes, or something else is clicked."""
