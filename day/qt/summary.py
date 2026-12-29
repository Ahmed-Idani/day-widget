"""The STATS page: the week at a glance, inside the widget.

The same numbers and charts as the statistics window (day/qt/stats.py), without what
needs the room: when you work, priorities, planned and taken.
"""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from day import charts
from day import tracking as tr
from day.qt.stats import Chart, share_lines
from day.qt.widgets import (Clickable, PixelText, footer, muted, px, qcolor, set_color, text_label)

CATEGORIES = 4


class SummaryPage(QWidget):
    """win: the DayWindow (store, log, look, scene)."""

    def __init__(self, win):
        super().__init__()
        self.win, self.look = win, win.look
        self.editing, self.dragging = None, False
        self.span, self.fresh, self.body = tr.SPANS[0], True, None
        look, T = self.look, self.look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(px(look, 20), px(look, 20), px(look, 20), px(look, 12))
        v.setSpacing(0)
        name = PixelText(look, 2, "accent")
        name.set_text("Your time")
        self.total = PixelText(look, 3, "text")
        for text in (name, self.total):
            v.addWidget(text)
            v.addSpacing(5)
        self.period = text_label(look, "", 12, muted(look, 0.6))
        v.addWidget(self.period)

        self.gap = QWidget()                      # the scene's strip
        self.gap.setFixedHeight(T["gap"](look.px))
        self.gap.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        v.addWidget(self.gap)

        row = QHBoxLayout()
        row.setSpacing(px(look, 14))
        self.spans = {}
        for span in tr.SPANS:
            self.spans[span] = Clickable(look, f"{span} days", 12, muted(look, 0.5),
                                         lambda s=span: self.set_span(s), QFont.Weight.Bold)
            row.addWidget(self.spans[span])
        row.addStretch(1)
        v.addLayout(row)
        self.room = QVBoxLayout()
        v.addLayout(self.room)
        v.addLayout(footer(look, [("[ < TODAY ]", lambda: win.show_page("today")),
                                  ("[ TRACK ]", lambda: win.show_page("track")),
                                  ("[ BIGGER ]", win.show_stats)])[0])

    # ── where the scene draws ──
    def horizon(self, card):
        return self.gap.mapTo(card, QPoint(0, self.gap.height())).y() - 12

    def ring_center(self, card):
        p = self.total.mapTo(card, self.total.rect().center())
        return p.x(), p.y()

    # ── content ──
    def set_span(self, span):
        self.span, self.fresh = span, True
        self.refresh()

    def tick(self):
        """A minute has passed."""
        self.refresh()

    def refresh(self, animate=True):
        look, accent, ink = self.look, self.look.theme["accent"], self.look.theme["text"]
        grow, self.fresh = self.fresh and look.anim and not self.win.preview, False
        view = tr.stats_view(self.win.store, self.win.log, self.span)
        self.win.scene.progress = self.win.store.progress()
        self.total.set_text(view.tiles[0].value if view.tiles else "0m")
        self.period.setText(view.period)
        for span, chip in self.spans.items():
            set_color(chip, qcolor(accent) if span == self.span else muted(look, 0.5))
        if self.body is not None:
            self.room.removeWidget(self.body)
            self.body.hide()
            self.body.deleteLater()
        self.body = QWidget()
        v = QVBoxLayout(self.body)
        v.setContentsMargins(0, px(look, 10), 0, 0)
        v.setSpacing(px(look, 8))
        if view.empty:
            v.addWidget(text_label(look, view.empty, 13, muted(look, 0.5)))
        else:
            values, labels = [b.secs for b in view.bars], [b.label for b in view.bars]
            v.addWidget(Chart(px(look, 130), lambda c, w, h, hot, up: charts.bars(
                c, w, h, look.px, values, labels, accent, ink, hot, up),
                lambda i: view.bars[i].tip, grow))
            v.addLayout(share_lines(look, view.tags[:CATEGORIES], lambda _l: accent, grow))
            for text in (view.tag_hint, *view.findings[:1]):
                if text:
                    line = text_label(look, text, 12, muted(look, 0.75))
                    line.setWordWrap(True)
                    v.addWidget(line)
        self.room.addWidget(self.body)
        self.body.show()
        self.win.card.update()
