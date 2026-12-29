"""The TRACK page: what you work on now, and what you worked on before.

What it shows comes from day.tracking.track_view(); this only turns that into
widgets and passes clicks on.
"""
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from day import charts
from day import tracking as tr
from day.qt.painter import PainterCanvas
from day.qt.widgets import (Button, Clickable, DeleteMark, Elided, IconButton, InputBox,
                            PixelText, fill_list, footer, font, muted, plain_entry,
                            px, qcolor, scroll_list, text_label)

LIST_MAX_H = 360
NOW = "now"                         # TrackPage.editing while the running name is changed


class Spark(QWidget):
    """The last seven days, tiny."""

    def __init__(self, look):
        super().__init__()
        self.look, self.values = look, ()
        self.setFixedSize(7 * 3 * look.px, 14 * look.px)
        self.setToolTip("The last seven days")

    def set(self, values):
        self.values = values
        self.update()

    def paintEvent(self, _e):
        T = self.look.theme
        p = QPainter(self)
        charts.spark(PainterCanvas(p), self.width(), self.height(), self.look.px, self.values,
                     T["accent"], T["text"])
        p.end()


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
        QTimer.singleShot(0, self.row.left)


class EntryRow(QWidget):
    """One entry (tracking.EntryRow)."""

    def __init__(self, page, r):
        super().__init__()
        self.page, self.r = page, r
        look = self.look = page.look
        self.fields = ()
        self.hovered = False
        row = QHBoxLayout(self)
        row.setContentsMargins(0, px(look, 7), 0, px(look, 7))
        row.setSpacing(10)
        self.play = IconButton(look, "play", lambda: page.again(r.id), "Go on with this")
        row.addWidget(self.play, 0, Qt.AlignmentFlag.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        if page.editing == r.id:
            title, times = plain_entry(look, EditField(r.title, self)), \
                plain_entry(look, EditField(r.times, self))
            self.fields = (title, times)
            texts.addWidget(title)
            texts.addWidget(times)
            QTimer.singleShot(0, title.setFocus)
        else:
            texts.addWidget(Elided(r.title, font(look, 14), qcolor(look.theme["text"])))
            sub = r.times + (f" · {r.note}" if r.note else "")
            texts.addWidget(Elided(sub, font(look, 11), muted(look, 0.55)))
        row.addLayout(texts, 1)
        row.addWidget(text_label(look, r.length, 13, qcolor(look.theme["text"])), 0,
                      Qt.AlignmentFlag.AlignVCenter)
        self.dele = DeleteMark(self, look, lambda: self.hovered and page.delete(r.id))
        row.addWidget(self.dele, 0, Qt.AlignmentFlag.AlignVCenter)
        self.setToolTip("" if self.fields else "Double-click to edit the name and the times")

    def left(self):
        if self.fields and not any(f.hasFocus() for f in self.fields):
            self.finish(True)

    def finish(self, keep):
        if self.page.editing != self.r.id:
            return                      # already finished
        self.page.editing = None
        if keep:
            self.page.save_edit(self.r.id, self.fields[0].text(), self.fields[1].text())
        QTimer.singleShot(0, self.page.refresh)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and not self.fields:
            self.page.editing = self.r.id
            QTimer.singleShot(0, self.page.refresh)

    def mousePressEvent(self, e):
        e.accept()                      # a row is not a handle for moving the window

    def enterEvent(self, _e):
        self.hovered = True
        self.dele.refresh()
        self.play.set_near(True)

    def leaveEvent(self, _e):
        self.hovered = False
        self.dele.refresh()
        self.play.set_near(False)

    def paintEvent(self, _e):
        line, la = self.look.theme["line"]
        p = QPainter(self)
        p.fillRect(0, self.height() - 1, self.width(), 1, qcolor(line, la))
        p.end()


class NowName(Elided):
    """The name of what runs."""
    clicked = None

    def __init__(self, *args):
        super().__init__(*args)
        self.setCursor(Qt.CursorShape.IBeamCursor)

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked()


class PickRow(QWidget):
    """An open task of today: a click starts the timer on it."""

    def __init__(self, look, title, on_click):
        super().__init__()
        self.on_click = on_click
        row = QHBoxLayout(self)
        row.setContentsMargins(0, px(look, 5), 0, px(look, 5))
        row.setSpacing(10)
        self.play = IconButton(look, "play", self._start)
        row.addWidget(self.play)
        self.name = Elided(title, font(look, 14), qcolor(look.theme["text"]))
        row.addWidget(self.name, 1)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _start(self):
        QTimer.singleShot(0, self.on_click)     # it rebuilds the list, this row included

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self._start()

    def enterEvent(self, _e):
        self.play.set_near(True)

    def leaveEvent(self, _e):
        self.play.set_near(False)


class TrackPage(QWidget):
    """win: the DayWindow (store, log, look, scene)."""

    def __init__(self, win):
        super().__init__()
        self.win, self.store, self.log, self.look = win, win.store, win.log, win.look
        self.editing = None             # id of the entry being edited
        self.dragging = False
        look, T = self.look, self.look.theme
        v = QVBoxLayout(self)
        v.setContentsMargins(px(look, 20), px(look, 20), px(look, 20), px(look, 12))
        v.setSpacing(0)

        head = QHBoxLayout()
        head.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        name = PixelText(look, 2, "accent")
        name.set_text("Tracked today")
        self.px_today = PixelText(look, 3, "text")
        left = Qt.AlignmentFlag.AlignLeft         # or, with nothing wider below, they are centred
        texts.addWidget(name, 0, left)
        texts.addSpacing(5)
        texts.addWidget(self.px_today, 0, left)
        texts.addSpacing(6)
        self.week = text_label(look, "", 12, muted(look, 0.6))
        texts.addWidget(self.week)
        texts.addSpacing(2)
        head.addLayout(texts, 1)
        self.spark = Spark(look)
        head.addWidget(self.spark, 0, Qt.AlignmentFlag.AlignVCenter)
        v.addLayout(head)

        self.gap = QWidget()                      # the scene's strip
        self.gap.setFixedHeight(T["gap"](look.px))
        self.gap.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        v.addWidget(self.gap)

        self._running_line(v)
        box = InputBox(look, tr.TRACK_PLACEHOLDER, self._on_enter)
        self.entry = box.entry
        self.entry.setToolTip(tr.TRACK_HINT)
        self.go = Button(look, "START", self._on_enter)
        box.row.addWidget(self.go)
        v.addWidget(box)
        self.problem = text_label(look, "", 11, qcolor(T["prio"][1]))
        v.addWidget(self.problem)

        self.scroll, self.list, self.rows = scroll_list(look)
        v.addWidget(self.scroll)
        self.empty = text_label(look, "", 13, muted(look, 0.5))
        self.empty.setWordWrap(True)
        self.empty.setContentsMargins(0, 6, 0, 4)
        v.addWidget(self.empty)
        self.finding = text_label(look, "", 12, muted(look, 0.75))
        self.finding.setWordWrap(True)
        self.finding.setContentsMargins(0, px(look, 10), 0, 0)
        v.addWidget(self.finding)
        v.addLayout(footer(look, [("[ < TODAY ]", lambda: win.show_page("today")),
                                  ("[ GROUPS ]", lambda: win.show_page("groups")),
                                  ("[ STATS ]", lambda: win.show_page("summary"))])[0])

    def _running_line(self, v):
        """What runs now, first of all: pause, its name (a click changes it), its time."""
        look = self.look
        self.now = QWidget()
        now = QHBoxLayout(self.now)
        now.setContentsMargins(0, 0, 0, px(look, 10))
        now.setSpacing(10)
        self.pause = IconButton(look, "pause", self._pause, "Pause")
        now.addWidget(self.pause)
        self.now_name = NowName("", font(look, 15, QFont.Weight.Bold), qcolor(look.theme["accent"]))
        self.now_name.clicked = self.rename
        self.now_name.setToolTip(tr.RENAME)
        now.addWidget(self.now_name, 1)
        self.now_edit = plain_entry(look, EditField("", self))
        self.now_edit.hide()
        now.addWidget(self.now_edit, 1)
        self.now_link = Clickable(look, "rename", 12, muted(look, 0.6), self._rename_or_save)
        now.addWidget(self.now_link)
        self.now_time = PixelText(look, 2, "accent")
        now.addWidget(self.now_time)
        v.addWidget(self.now)

    # ── where the scene draws ──
    def horizon(self, card):
        return self.gap.mapTo(card, QPoint(0, self.gap.height())).y() - 12

    def ring_center(self, card):
        p = self.spark.mapTo(card, self.spark.rect().center())
        return p.x(), p.y()

    # ── content ──
    def refresh(self, animate=True):
        view = tr.track_view(self.store, self.log)
        self.win.scene.progress = self.store.progress()
        self.px_today.set_text(view.today)
        self.week.setText(view.week)
        self.week.setVisible(bool(view.week))
        self.spark.set(view.bars)
        self._show_running(view)
        rows = []
        if view.picks:
            pick = text_label(self.look, tr.PICK, 12, muted(self.look, 0.6))
            pick.setContentsMargins(0, px(self.look, 10), 0, px(self.look, 2))
            rows = [pick] + [PickRow(self.look, title, lambda i=tid: self._pick(i))
                             for tid, title in view.picks]
        for day in view.days:
            rows += [self._day_head(day)] + [EntryRow(self, r) for r in day.rows]
        fill_list(self.scroll, self.list, self.rows, rows, LIST_MAX_H)
        self.empty.setText(view.empty)
        self.empty.setVisible(bool(view.empty))
        self.finding.setText(view.finding)
        self.finding.setVisible(bool(view.finding))
        self.problem.setVisible(bool(self.problem.text()))
        self.win.card.update()

    def _show_running(self, view):
        if self.editing == NOW and not view.running:
            self.editing = None                 # it ended meanwhile
        editing = self.editing == NOW
        self.now.setVisible(bool(view.running))
        self.now_name.setVisible(not editing)
        self.now_edit.setVisible(editing)
        self.now_link.setText("save" if editing else "rename")
        self.entry.setPlaceholderText(tr.SWITCH_PLACEHOLDER if view.running else tr.TRACK_PLACEHOLDER)
        self.now_name.set_text(view.running)
        self.now_time.color_key = "accent"
        self.now_time.set_text(view.elapsed)
        T = self.look.theme
        self.now_name.set_color(qcolor(T["prio"][1] if view.long else T["accent"]))
        self.now.setToolTip(tr.LONG_HINT if view.long else "")

    def tick(self):
        """A minute has passed."""
        if self.editing is None:
            self.refresh()

    def _day_head(self, day):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, px(self.look, 12), px(self.look, 26), px(self.look, 2))
        h.addWidget(text_label(self.look, day.name, 12, qcolor(self.look.theme["accent"]),
                               QFont.Weight.Bold), 1)
        h.addWidget(text_label(self.look, day.total, 12, muted(self.look, 0.6)))
        return w

    # ── what the user does ──
    def _on_enter(self):
        text = self.entry.text()
        wrong = tr.start_entry(self.store, self.log, text)
        self.problem.setText(wrong)
        if not wrong:
            self.entry.clear()
        self.win.tracked()

    def rename(self):
        """Change the name of what runs, in its place. Enter or leaving saves, Esc does not."""
        self.editing = NOW
        self.now_edit.setText(self.log.running["title"])
        self.refresh()
        self.now_edit.setFocus()
        self.now_edit.selectAll()

    def _rename_or_save(self):
        if self.editing == NOW:
            self.finish(True)
        else:
            self.rename()

    def left(self):
        if self.editing == NOW and not self.now_edit.hasFocus():
            self.finish(True)

    def finish(self, keep):
        if self.editing != NOW:
            return                              # already finished
        self.editing = None
        if keep:
            self.log.rename_running(self.now_edit.text())
        self.win.tracked()

    def _pick(self, tid):
        tr.toggle_task(self.store, self.log, tid)
        self.win.tracked()

    def _pause(self):
        self.log.pause()
        self.win.tracked()

    def again(self, eid):
        self.log.again(eid)
        self.win.tracked()

    def delete(self, eid):
        self.log.delete(eid)
        self.win.tracked()

    def save_edit(self, eid, title, times):
        self.problem.setText(tr.edit_entry(self.store, self.log, eid, title, times))


