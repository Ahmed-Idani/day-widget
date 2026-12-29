"""The HISTORY page: every past day, what got done on it and the time it took.

What it shows comes from day.history.history_view(); this only turns that into
widgets. Only open days have rows, and older days come with "show more", so
years of history stay a handful of widgets.
"""
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from day import history as hi
from day.qt.widgets import (Clickable, Elided, PixelText, Ring, fill_list, footer, font, muted,
                            px, qcolor, scroll_list, text_label)

LIST_MAX_H = 430


class DayHead(QWidget):
    """One day (history.HistoryDay): its name, counts and time. A click opens or closes it."""

    def __init__(self, look, day, is_open, on_click):
        super().__init__()
        self.look, self.day, self.on_click = look, day, on_click
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        # Room on the right: the list's scroll bar may lie there.
        row.setContentsMargins(0, px(look, 9), px(look, 6), px(look, 9))
        row.setSpacing(px(look, 7))
        ring = Ring(look, round(20 * look.scale))
        ring.set(day.frac, animate=False)
        row.addWidget(ring)
        self.name = Elided(day.name, font(look, 14, QFont.Weight.DemiBold),
                           qcolor(look.theme["text"]))
        row.addWidget(self.name, 1)
        about = " · ".join(filter(None, (day.count, day.time)))
        row.addWidget(text_label(look, about, 11, muted(look, 0.6)))
        row.addWidget(text_label(look, "▾" if is_open else "▸", 12, muted(look, 0.6)))

    def mousePressEvent(self, e):
        e.accept()                      # a day is not a handle for moving the window

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            QTimer.singleShot(0, self.on_click)     # it rebuilds the list, this widget included

    def paintEvent(self, _e):
        line, la = self.look.theme["line"]
        p = QPainter(self)
        p.fillRect(0, self.height() - 1, self.width(), 1, qcolor(line, la))
        p.end()


class TaskLine(QWidget):
    """One task of an open day (history.HistoryRow)."""

    def __init__(self, look, r):
        super().__init__()
        self.r = r
        T = look.theme
        row = QHBoxLayout(self)
        row.setContentsMargins(px(look, 5), px(look, 3), px(look, 6), px(look, 3))
        row.setSpacing(8)
        mark = "■" if r.done else "□" if r.prio else "+"
        row.addWidget(text_label(look, mark, 11, qcolor(T["prio"][r.prio]) if r.prio
                                 else muted(look, 0.5)))
        faint = r.done or not r.prio
        self.title = Elided(r.title, font(look, 13, strike=r.done),
                            muted(look, 0.5) if faint else qcolor(T["text"]))
        row.addWidget(self.title, 1)
        row.addWidget(text_label(look, r.note, 11, muted(look, 0.6)))
        self.setToolTip(r.tip)

    def mousePressEvent(self, e):
        e.accept()


class DayTasks(QWidget):
    """What is under an open day."""

    def __init__(self, look, rows):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, px(look, 4), 0, px(look, 8))
        v.setSpacing(0)
        for r in rows:
            v.addWidget(TaskLine(look, r))


class HistoryPage(QWidget):
    """win: the DayWindow (store, log, look, scene)."""

    def __init__(self, win):
        super().__init__()
        self.win, self.look = win, win.look
        self.editing, self.dragging = None, False
        self.shown = hi.DAYS_SHOWN
        self.open = None                # keys of the open days; None: the newest one
        look, T = self.look, self.look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(px(look, 20), px(look, 20), px(look, 20), px(look, 12))
        v.setSpacing(0)

        for text, scale, color in (("Looking back", 2, "accent"), ("History", 3, "text")):
            self.heading = PixelText(look, scale, color)
            self.heading.set_text(text)
            v.addWidget(self.heading)
            v.addSpacing(5)
        self.summary = text_label(look, "", 12, muted(look, 0.6))
        self.tracked = text_label(look, "", 12, muted(look, 0.6))
        v.addWidget(self.summary)
        v.addWidget(self.tracked)

        self.gap = QWidget()                      # the scene's strip
        self.gap.setFixedHeight(T["gap"](look.px))
        self.gap.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        v.addWidget(self.gap)

        self.scroll, self.list, self.rows = scroll_list(look)
        v.addWidget(self.scroll)
        self.empty = text_label(look, "", 13, muted(look, 0.5))
        self.empty.setContentsMargins(0, 6, 0, 4)
        v.addWidget(self.empty)
        v.addLayout(footer(look, [("[ < TODAY ]", lambda: win.show_page("today")),
                                  ("[ STATS ]", lambda: win.show_page("summary"))])[0])

    # ── where the scene draws ──
    def horizon(self, card):
        return self.gap.mapTo(card, QPoint(0, self.gap.height())).y() - 12

    def ring_center(self, card):
        p = self.heading.mapTo(card, self.heading.rect().center())
        return p.x(), p.y()

    # ── content ──
    def refresh(self, animate=True):
        view = hi.history_view(self.win.store, self.win.log, self.shown)
        self.win.scene.progress = self.win.store.progress()
        for label, text in ((self.summary, view.summary), (self.tracked, view.tracked),
                            (self.empty, view.empty)):
            label.setText(text)
            label.setVisible(bool(text))
        if self.open is None and view.days:
            self.open = {view.days[0].key}
        widgets = []
        for day in view.days:
            is_open = day.key in self.open
            widgets.append(DayHead(self.look, day, is_open, lambda k=day.key: self._toggle(k)))
            if is_open:
                widgets.append(DayTasks(self.look, day.rows))
        if view.more:
            more = Clickable(self.look, view.more, 12, qcolor(self.look.theme["accent"]),
                             lambda: QTimer.singleShot(0, self._show_more), QFont.Weight.Bold)
            more.setContentsMargins(0, px(self.look, 10), 0, px(self.look, 6))
            widgets.append(more)
        fill_list(self.scroll, self.list, self.rows, widgets, LIST_MAX_H)
        self.win.card.update()

    def tick(self):
        """A minute has passed: today's time grew."""
        self.refresh()

    def _toggle(self, key):
        self.open ^= {key}
        self.refresh()

    def _show_more(self):
        self.shown += hi.DAYS_SHOWN
        self.refresh()
