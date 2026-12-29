"""The today page: the date, the ring, today's tasks and the line to add one.

What it shows comes from day.viewmodels.today_view(); this only turns that
into widgets and passes clicks on to the Store.
"""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget

import pixel
from day_core import parse_task
from day.qt.painter import PainterCanvas
from day.qt.widgets import (Clickable, PixelText, Ring, TaskRow, muted, plain_entry, px,
                            qcolor, set_color, text_label)
from day.viewmodels import (ADD_HINT, ADD_PLACEHOLDER, PRIO_MARK, next_prio_hint,
                            today_view)

LIST_MAX_H = 430                   # taller lists scroll (as in GTK)


class TodayPage(QWidget):
    """win: the DayWindow (store, look, scene)."""

    def __init__(self, win):
        super().__init__()
        self.win, self.store, self.look = win, win.store, win.look
        self.new_prio = 2
        self.editing = None             # id of the task being renamed
        self.pending_drop = None        # (dragged id, target id, before?) until the drag ends
        self.dragging = False
        self._build()

    def _build(self):
        look, T = self.look, self.look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(px(look, 20), px(look, 20), px(look, 20), px(look, 12))
        v.setSpacing(0)

        head = QHBoxLayout()
        head.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.px_weekday = PixelText(look, 2, "accent")
        self.px_bigdate = PixelText(look, 3, "text")
        texts.addWidget(self.px_weekday)
        texts.addSpacing(5)
        texts.addWidget(self.px_bigdate)
        texts.addSpacing(6)
        metas = QHBoxLayout()
        metas.setSpacing(8)
        self.meta = text_label(look, "", 12, muted(look, 0.6))
        self.streak = text_label(look, "", 12, qcolor(T["accent"]), QFont.Weight.DemiBold)
        metas.addWidget(self.meta)
        metas.addWidget(self.streak)
        metas.addStretch(1)
        texts.addLayout(metas)
        texts.addSpacing(2)
        head.addLayout(texts, 1)
        self.ring = Ring(look, round(54 * look.scale))
        head.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignVCenter)
        v.addLayout(head)

        self.gap = QWidget()                      # the scene's strip (dunes, the robot)
        self.gap.setFixedHeight(T["gap"](look.px))
        self.gap.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        v.addWidget(self.gap)

        self.list = QWidget()
        self.rows = QVBoxLayout(self.list)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.list)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for w in (self.scroll, self.scroll.viewport(), self.list):
            w.setAutoFillBackground(False)
            w.setStyleSheet("background: transparent;")
        r, g, b = (round(c * 255) for c in T["text"])
        self.scroll.verticalScrollBar().setStyleSheet(
            "QScrollBar:vertical { width: 6px; background: transparent; margin: 0; }"
            f"QScrollBar::handle:vertical {{ background: rgba({r}, {g}, {b}, 70);"
            " min-height: 24px; }"
            "QScrollBar::add-line, QScrollBar::sub-line { height: 0; }"
            "QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }")
        v.addWidget(self.scroll)

        self.empty = text_label(look, "", 13, muted(look, 0.5))
        self.empty.setContentsMargins(0, 6, 0, 4)
        v.addWidget(self.empty)

        add = QHBoxLayout()
        add.setContentsMargins(0, px(look, 10), 0, px(look, 4))
        add.setSpacing(10)
        plus = text_label(look, "+", 19, qcolor(T["accent"]), QFont.Weight.Light)
        plus.setFixedWidth(22)
        plus.setAlignment(Qt.AlignmentFlag.AlignCenter)
        add.addWidget(plus)
        self.entry = plain_entry(look, QLineEdit())
        self.entry.setPlaceholderText(ADD_PLACEHOLDER)
        self.entry.setToolTip(ADD_HINT)
        self.entry.returnPressed.connect(self._on_add)
        add.addWidget(self.entry, 1)
        self.prio_pick = Clickable(look, "", 13, QColor(), self._cycle_new_prio,
                                   QFont.Weight.Bold)
        self.prio_pick.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        add.addWidget(self.prio_pick)
        v.addLayout(add)

    # ── where the scene draws ──
    def horizon(self, card):
        """y of the bottom of the scene's strip, in the card's coordinates (minus 12, as GTK)."""
        return self.gap.mapTo(card, QPoint(0, self.gap.height())).y() - 12

    def ring_center(self, card):
        if not self.ring.isVisible():
            return self.look.card_w - 50, 50
        r = self.ring.width() // 2
        p = self.ring.mapTo(card, QPoint(r, r))
        return p.x(), p.y()

    # ── content ──
    def refresh(self, animate=True):
        self.store.ensure_today()
        view = today_view(self.store, self.look)
        self.px_weekday.set_text(view.weekday)
        self.px_bigdate.set_text(view.date)
        self.win.scene.progress = (view.done, view.total)
        self.meta.setText(view.status)
        self.meta.setVisible(bool(view.status))
        self.streak.setText(view.streak)
        self.streak.setVisible(bool(view.streak))
        self.empty.setText(view.empty)
        self.ring.setVisible(view.ring_shown)
        self.ring.set(*view.ring, animate and self.look.anim)
        self._paint_new_prio()

        while self.rows.count():
            w = self.rows.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        for r in view.rows:
            self.rows.addWidget(TaskRow(self, r))
        self.list.adjustSize()
        self.scroll.setFixedHeight(min(self.list.sizeHint().height(), LIST_MAX_H))
        self.scroll.setVisible(bool(view.rows))
        self.empty.setVisible(not view.rows)
        self.win.card.update()

    def _paint_new_prio(self):
        self.prio_pick.setText(PRIO_MARK[self.new_prio])
        set_color(self.prio_pick, qcolor(self.look.theme["prio"][self.new_prio]))
        self.prio_pick.setToolTip(next_prio_hint(self.new_prio))

    def _cycle_new_prio(self):
        self.new_prio = self.new_prio % 3 + 1
        self._paint_new_prio()

    def _on_add(self):
        # "!!! call mum" or "call mum !!!" also sets the priority.
        title, prio = parse_task(self.entry.text(), self.new_prio)
        if title:
            self.store.add(title, prio)
        self.entry.clear()
        self.refresh()

    # ── what the rows ask for ──
    def task_done(self):
        """A task was ticked: the scene makes a show of it, the ring glows at the end."""
        done, total = self.store.progress()
        day_done = bool(total) and done == total
        self.win.celebrate(done, total, day_done)
        if day_done and self.look.anim:
            self.ring.pulse()

    def cycle_prio(self, tid):
        self.store.cycle_prio(tid)
        self.refresh()

    def delete(self, tid):
        self.store.delete(tid)
        self.refresh()

    def apply_drop(self):
        if self.pending_drop:
            src, dst, before = self.pending_drop
            self.pending_drop = None
            if self.store.move(src, dst, before):
                self.refresh()

    def drag_picture(self, row):
        """What follows the pointer while a task is dragged: the row on a bit of ground."""
        w, h = row.width() + 16, row.height()
        img = QPixmap(w, h)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        canvas = PainterCanvas(p)
        canvas.set_source_rgba(*self.look.theme["ground"], 0.96)
        pixel.stepped_rect(canvas, 0, 0, w, h, self.look.px, steps=2)
        canvas.fill()
        row.render(p, QPoint(8, 0))
        p.end()
        return img
