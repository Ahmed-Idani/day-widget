"""The TASKS page: the date, the ring, today's tasks and the line to add one.

What it shows comes from day.viewmodels.today_view(); this only turns that
into widgets and passes clicks on to the Store.
"""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPainter, QPixmap

import pixel
from day import tracking as tr
from day.qt.page import Page
from day.qt.painter import PainterCanvas
from day.qt.widgets import (Button, Flag, InputBox, Ring, TaskRow, fill_list, px, scroll_list)
from day.timelog import duration
from day.viewmodels import ADD_PLACEHOLDER, FIRST_PLACEHOLDER, today_view

LIST_MAX_H = 380                   # taller lists scroll


class TodayPage(Page):
    name = "today"

    def fill(self, v):
        look = self.look
        self.ring = Ring(look, round(54 * look.scale))
        self.head.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignVCenter)
        self.scroll, self.list, self.rows = scroll_list(look)
        v.addWidget(self.scroll)
        v.addSpacing(px(look, 10))
        add = InputBox(look, ADD_PLACEHOLDER, self._on_add)
        self.entry = add.entry
        self.important = Flag(look, False, True, self._flag_new)
        add.row.addWidget(self.important)
        add.row.addWidget(Button(look, "ADD", self._on_add))
        v.addWidget(add)

    def ring_center(self, card):
        if not self.ring.isVisible():
            return self.look.card_w - 50, 50
        r = self.ring.width() // 2
        p = self.ring.mapTo(card, QPoint(r, r))
        return p.x(), p.y()

    # ── content ──
    def refresh(self, animate=True):
        self.store.ensure_today()
        if tr.follow(self.store, self.log):
            self.win.watch_timer()
        view = today_view(self.store, self.look)
        self.small.set_text(view.weekday)
        self.big.set_text(view.date)
        self.line.setText(view.praise)
        self.line.setVisible(bool(view.praise))
        self.ring.setVisible(view.ring_shown)
        self.ring.set(*view.ring, animate and self.look.anim)
        self.entry.setPlaceholderText(ADD_PLACEHOLDER if view.rows else FIRST_PLACEHOLDER)
        self.roots = self.store.roots()
        fill_list(self.scroll, self.list, self.rows, [TaskRow(self, r) for r in view.rows],
                  px(self.look, LIST_MAX_H))
        self.tick()
        super().refresh()

    def tick(self):
        for i in range(self.rows.count()):
            row = self.rows.itemAt(i).widget()
            if row.time:
                row.time.setText(duration(self.log.running_secs()))

    def commit(self):
        for i in range(self.rows.count()):
            row = self.rows.itemAt(i).widget()
            if self.editing == row.r.id:
                row.finish_edit(True)
                return

    def _flag_new(self):
        self.important.on = not self.important.on
        self.important.show_faint(True)

    def _on_add(self):
        self.commit()
        # "! call mum" makes it important, too.
        if tr.add_task(self.store, self.entry.text(), self.important.on) and self.important.on:
            self._flag_new()
        self.entry.clear()
        self.refresh()

    # ── the timer ──
    @property
    def busy(self):
        return bool(self.log.running)

    def is_running(self, tid):
        return self.busy and self.log.is_running(self.roots.get(tid))

    def track(self, tid):
        tr.toggle_task(self.store, self.log, tid)
        self.win.tracked()

    # ── what the rows ask for ──
    def task_done(self):
        """A task was ticked: the scene makes a show of it, the ring glows at the end."""
        done, total = self.store.progress()
        day_done = bool(total) and done == total
        self.win.celebrate(done, total, day_done)
        if day_done and self.look.anim:
            self.ring.pulse()

    def flag(self, tid, on):
        self.commit()
        self.store.set_prio(tid, tr.IMPORTANT if on else tr.NORMAL)
        self.refresh()

    def delete(self, tid):
        self.commit()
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
