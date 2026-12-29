"""The TIME page: what runs, how long you worked each day, and on what.

What it shows comes from day.tracking.time_view(); this only turns that into
widgets and passes clicks on.
"""
import datetime as dt

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from day import charts
from day import tracking as tr
from day.qt.page import Page
from day.qt.widgets import (Bar, Button, Chart, Clickable, DeleteMark, EditLine, Elided, IconButton,
                            InputBox, PixelText, Row, fill_list, font, muted, plain_entry, px,
                            qcolor, scroll_list, set_color, text_label)

LIST_MAX_H = 230
NOW = "now"                         # TimePage.editing while the running name is changed
CENTER = Qt.AlignmentFlag.AlignVCenter


class EditField(QLineEdit):
    """One of the two fields of an entry being edited. Esc cancels, leaving both saves."""

    def __init__(self, text, row):
        super().__init__(text)
        self.row = row
        self.returnPressed.connect(lambda: row.finish(True))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.row.finish(False)
            return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        QTimer.singleShot(0, self.row, self.row.left)


class EntryRow(Row):
    """Something done on the chosen day (tracking.WorkRow). A click on it changes it."""

    def __init__(self, page, r):
        super().__init__(page.look)
        self.page, self.r, self.fields = page, r, ()
        look, ink = self.look, qcolor(self.look.theme["text"])
        row = QHBoxLayout(self)
        row.setContentsMargins(0, px(look, 6), px(look, 6), px(look, 6))
        row.setSpacing(px(look, 7))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        row.addLayout(texts, 1)
        if not r.id:                    # a task that was finished without a timer
            texts.addWidget(Elided(r.title, font(look, 14, strike=True), muted(look, 0.5)))
            row.addWidget(text_label(look, "✓", 14, qcolor(look.theme["done"]),
                                     QFont.Weight.Bold))
            return
        if page.editing == r.id:
            self.fields = tuple(plain_entry(look, EditField(text, self))
                                for text in (r.title, r.times.split(" ")[0]))
            for field in self.fields:
                texts.addWidget(field)
            QTimer.singleShot(0, self.fields[0], self.fields[0].setFocus)
        else:
            texts.addWidget(Elided(r.title, font(look, 14), ink))
            texts.addWidget(text_label(look, r.times, 11, muted(look, 0.55)))
            self.setCursor(Qt.CursorShape.IBeamCursor)
            self.setToolTip(tr.EDIT)
        self.dele = DeleteMark(self, look, lambda: self.hovered and page.delete(r.id))
        row.addWidget(self.dele, 0, CENTER)
        row.addWidget(text_label(look, r.length, 13, ink), 0, CENTER)
        self.play = IconButton(look, "play", lambda: page.again(r.id), "Go on with this")
        if page.log.running:
            self.play.set_off()
        row.addWidget(self.play, 0, CENTER)

    def left(self):
        if self.fields and not any(f.hasFocus() for f in self.fields):
            self.finish(True)

    def finish(self, keep):
        if self.page.editing == self.r.id:
            self.page.save_entry(self.r.id, *(f.text() for f in self.fields), keep)

    def mouseReleaseEvent(self, e):
        if self.r.id and not self.fields and e.button() == Qt.MouseButton.LeftButton \
                and self.rect().contains(e.position().toPoint()):
            QTimer.singleShot(0, self.page, lambda: self.page.edit(self.r.id))

    def near(self, near):
        super().near(near)
        if self.r.id:
            self.dele.refresh()


class NameLine(QWidget):
    """How long one thing took in the seven days (tracking.NameRow)."""

    def __init__(self, look, r):
        super().__init__()
        self.r = r
        v = QVBoxLayout(self)
        v.setContentsMargins(0, px(look, 6), px(look, 8), px(look, 4))
        v.setSpacing(px(look, 3))
        row = QHBoxLayout()
        row.addWidget(Elided(r.title, font(look, 14), qcolor(look.theme["text"])), 1)
        row.addWidget(text_label(look, r.length, 13, muted(look, 0.8)))
        v.addLayout(row)
        v.addWidget(Bar(look, r.frac, look.theme["accent"]))


class TimePage(Page):
    name = "time"

    def fill(self, v):
        self.day, self.week = None, False       # the chosen day (None: today), or all seven
        look, T = self.look, self.look.theme
        self.small.set_text("Your time")

        self.box = InputBox(look, tr.START_PLACEHOLDER, self._on_enter)   # nothing runs
        self.entry = self.box.entry
        self.go = Button(look, "START", self._on_enter)
        self.box.row.addWidget(self.go)
        v.addWidget(self.box)
        self.now = InputBox(look, "", lambda: self.finish(True))          # something does
        self.now.entry.hide()
        self.pause = IconButton(look, "pause", self._pause, "Pause", lit=True)
        self.now_name = Elided("", font(look, 15, QFont.Weight.Bold), qcolor(T["accent"]), wide=False)
        self.pen = IconButton(look, "pen", self.rename, tr.RENAME)
        self.now_edit = plain_entry(look, EditLine("", self.finish))
        self.now_edit.returnPressed.connect(lambda: self.finish(True))
        self.save = Button(look, "SAVE", lambda: self.finish(True))
        self.now_time = PixelText(look, 2, "accent")
        self.now.mousePressEvent = lambda e: e.accept()
        self.now.mouseReleaseEvent = lambda e: self.editing != NOW and \
            self.now_name.geometry().contains(e.position().toPoint()) and self.rename()
        self.now_name.setCursor(Qt.CursorShape.IBeamCursor)
        for widget, wide in ((self.pause, 0), (self.now_name, 0), (self.pen, 0), (self.now_edit, 1)):
            self.now.row.addWidget(widget, wide)
        self.now.row.addStretch(0)
        self.now.row.addWidget(self.save)
        self.now.row.addWidget(self.now_time)
        self.now.row.addSpacing(px(look, 6))
        self.now.setFixedHeight(self.box.sizeHint().height())
        v.addWidget(self.now)
        self.problem = text_label(look, "", 11, qcolor(T["prio"][1]))
        v.addWidget(self.problem)

        self.stats = QWidget()                    # everything below the timer
        v.addWidget(self.stats)
        v = QVBoxLayout(self.stats)
        v.setContentsMargins(0, px(look, 8), 0, 0)
        v.setSpacing(0)
        row = QHBoxLayout()
        row.setSpacing(px(look, 4))
        self.older, self.newer = (Clickable(look, text, 15, qcolor(T["accent"]),
                                            lambda n=days: self._turn(n))
                                  for text, days in (("◂", -7), ("▸", 7)))
        self.chart = Chart(px(look, 104), lambda cr, w, h, hot: charts.week(
            cr, w, h, look.px, [(b.label, b.secs) for b in self.view.bars], self.view.picked,
            T["accent"], T["text"], hot), lambda i: self.view.bars[i].tip,
            lambda i: self.show_day(self.view.bars[i].day))
        for widget, wide in ((self.older, 0), (self.chart, 1), (self.newer, 0)):
            row.addWidget(widget, wide)
        v.addLayout(row)
        row = QHBoxLayout()
        row.setContentsMargins(0, px(look, 10), 0, px(look, 4))
        row.setSpacing(px(look, 6))
        self.one = Button(look, "", lambda: self.show_day(self.day), tight=True)
        self.all = Button(look, "", self.show_week, tight=True)
        row.addWidget(self.one, 1)
        row.addWidget(self.all, 1)
        v.addLayout(row)
        self.scroll, self.list, self.rows = scroll_list(look)
        v.addWidget(self.scroll)

    # ── content ──
    def refresh(self, animate=True):
        if tr.follow(self.store, self.log):
            self.win.watch_timer()
        look, T = self.look, self.look.theme
        view = self.view = tr.time_view(self.store, self.log, self.day, self.week)
        if self.editing == NOW and not view.running:
            self.editing = None                 # it ended meanwhile
        self.big.set_text(view.total)
        self.box.setVisible(not view.running)
        self.now.setVisible(bool(view.running))
        typing = self.editing == NOW
        for widget in (self.now_name, self.pen, self.now_time):
            widget.setVisible(not typing)
        for widget in (self.now_edit, self.save):
            widget.setVisible(typing)
        self.now_name.set_text(view.running)
        self.now_time.set_text(view.elapsed)
        self.problem.setText(self.wrong)
        self.problem.setVisible(bool(self.wrong))
        self.stats.setVisible(bool(view.bars))
        for arrow, on in ((self.older, view.older), (self.newer, view.newer)):
            set_color(arrow, qcolor(T["accent"]) if on else muted(look, 0.15))
        self.one.setText(view.day_name.upper())
        self.all.setText(view.week_name.upper())
        self.one.set_kind("flat" if self.week else "soft")
        self.all.set_kind("soft" if self.week else "flat")
        rows = [NameLine(look, r) for r in view.names] if self.week else \
            [EntryRow(self, r) for r in view.rows]
        at = self.scroll.verticalScrollBar().value()
        fill_list(self.scroll, self.list, self.rows, rows, px(look, LIST_MAX_H))
        self.scroll.verticalScrollBar().setValue(at)
        self.chart.update()
        super().refresh()

    def tick(self):
        if self.editing is None:
            self.refresh()

    # ── which days ──
    def show_day(self, day):
        self.commit()
        today = self.store.clock()
        self.day, self.week = None if day is None or day >= today else day, False
        self.refresh()

    def show_week(self):
        self.commit()
        self.week = True
        self.refresh()

    def _turn(self, days):
        """To the seven days before or after these."""
        if self.view.older if days < 0 else self.view.newer:
            self.commit()
            today = self.store.clock()
            day = (self.day or today) + dt.timedelta(days=days)
            self.day = None if day >= today else day
            self.refresh()

    # ── the timer ──
    def _on_enter(self):
        if tr.start_entry(self.store, self.log, self.entry.text()):
            self.entry.clear()
            self.win.tracked()

    def _pause(self):
        self.commit()                           # a name that is being typed counts
        self.log.pause()
        self.win.tracked()

    def again(self, eid):
        tr.again(self.log, eid)
        self.win.tracked()

    def rename(self):
        """Change the name of what runs, in its place. Enter or leaving saves, Esc does not."""
        self.commit()
        self.editing = NOW
        self.now_edit.setText(self.log.running["title"])
        self.refresh()
        self.now_edit.setFocus()
        self.now_edit.selectAll()

    def finish(self, keep):
        if self.editing != NOW:
            return                              # already finished
        self.editing = None
        if keep:
            tr.rename_running(self.store, self.log, self.now_edit.text())
        self.refresh()

    # ── entries ──
    def edit(self, eid):
        self.commit()
        self.editing = eid
        self.refresh()

    def save_entry(self, eid, title, times, keep):
        self.wrong = tr.edit_entry(self.store, self.log, eid, title, times) if keep else ""
        if self.wrong:                          # what was typed stays there, to be corrected
            self.problem.setText(self.wrong)
            self.problem.show()
            return
        self.editing = None
        QTimer.singleShot(0, self, self.refresh)    # the row is still at work

    def commit(self):
        if self.editing == NOW:
            self.finish(True)
        elif self.editing is not None:
            row = next((w for w in (self.rows.itemAt(i).widget() for i in range(self.rows.count()))
                        if isinstance(w, EntryRow) and w.fields), None)
            if row is not None:
                row.finish(True)
            self.editing, self.wrong = None, ""     # nonsense is not kept

    def delete(self, eid):
        self.commit()
        self.log.delete(eid)
        self.win.tracked()
