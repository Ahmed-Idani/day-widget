"""The statistics window: a window next to the widget, with more room than its STATS page.

What it shows comes from day.tracking.stats_view(); day/charts.py draws the
charts. Hovering any mark tells its exact value.
"""
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QScrollArea, QToolTip,
                               QVBoxLayout, QWidget)

from day import charts
from day import tracking as tr
from day.analytics import WEEKDAYS
from day.qt.painter import PainterCanvas
from day.qt.widgets import (Clickable, Elided, PixelText, clear_scroll, font, muted, px,
                            qcolor, text_label)
from day.timelog import duration

WIDTH, HEIGHT = 940, 760


class Chart(QWidget):
    """Draws with a function from day/charts.py; shows the tip of the mark under the pointer.

    draw(canvas, w, h, hot, grow) -> hits; tip(index) -> text. animate: it comes up in
    about half a second, then the timer stops.
    """

    def __init__(self, height, draw, tip, animate=False, on_click=None):
        super().__init__()
        self.on_click = on_click            # on_click(index) of the mark that was clicked
        self.draw, self.tip, self.hits, self.hot = draw, tip, [], -1
        self.setFixedHeight(height)
        self.setMouseTracking(True)
        self.grow = 0.0 if animate else 1.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._step)
        if animate:
            self.timer.start(25)

    def _step(self):
        self.grow = min(1.0, self.grow + 0.05)
        if self.grow >= 1.0:
            self.timer.stop()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        self.hits = self.draw(PainterCanvas(p), self.width(), self.height(), self.hot,
                              self.grow) or []
        p.end()

    def mouseMoveEvent(self, e):
        at = e.position()
        hot = next((i for x, y, w, h, i in self.hits
                    if x <= at.x() < x + w and y <= at.y() < y + h), -1)
        if hot != self.hot:
            self.hot = hot
            self.update()
        if hot >= 0:
            QToolTip.showText(e.globalPosition().toPoint() + QPoint(0, 12), self.tip(hot), self)
        else:
            QToolTip.hideText()

    def mousePressEvent(self, e):
        e.setAccepted(self.on_click is not None)

    def mouseReleaseEvent(self, e):
        if self.on_click and e.button() == Qt.MouseButton.LeftButton and self.hot >= 0:
            self.on_click(self.hot)

    def leaveEvent(self, _e):
        self.hot = -1
        self.update()


def share_lines(look, lines, color_of, animate):
    """tracking.Line as names with a bar: categories, priorities."""
    box = QVBoxLayout()
    box.setSpacing(3)
    for line in lines:
        row = QHBoxLayout()
        row.addWidget(Elided(line.name, font(look, 13), qcolor(look.theme["text"])), 1)
        row.addWidget(text_label(look, line.value, 13, muted(look, 0.75)))
        box.addLayout(row)
        color = color_of(line)
        bar = Chart(px(look, 7), lambda c, w, h, hot, grow, f=line.frac, col=color: (
            charts.hbar(c, w, h, look.px, f * grow, col, look.theme["text"], 1),
            [(0, 0, w, h, 0)])[1], lambda _i, tip=line.tip: tip, animate)
        box.addWidget(bar)
    box.addStretch(1)
    return box


class StatsWindow(QWidget):
    def __init__(self, win):
        super().__init__(None, Qt.WindowType.Window)
        self.win, self.span = win, tr.SPANS[0]
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        # GNOME keeps a Tool window, which the widget is, in front of the program's normal
        # windows whatever it asks for, but not in front of its dialogs.
        self.setAttribute(Qt.WidgetAttribute.WA_X11NetWmWindowTypeDialog)
        self.setWindowTitle("Day - statistics")
        self.look = win.look
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.body = None
        room = QGuiApplication.primaryScreen().availableGeometry()
        self.setMinimumWidth(min(760, room.width()))
        self.resize(min(WIDTH, room.width() - 40), min(HEIGHT, room.height() - 80))
        self.refresh(animate=True)

    def paintEvent(self, _e):
        T, s = self.look.theme, self.look.px
        p = QPainter(self)
        p.fillRect(self.rect(), qcolor(T["ground"]))
        for i, c in enumerate(T["sky"]):              # the scene's sky, as a quiet header
            p.fillRect(0, i * 2 * s, self.width(), 2 * s, qcolor(c))
        p.end()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def set_span(self, span):
        self.span = span
        self.refresh(animate=True)

    def refresh(self, animate=False):
        look = self.look = self.win.look
        self.animate = animate and look.anim and not self.win.preview
        view = self.view = tr.stats_view(self.win.store, self.win.log, self.span)
        old, at = self.body, 0
        if old is not None:
            at = old.verticalScrollBar().value()
            self.outer.removeWidget(old)
            old.hide()
            old.deleteLater()
        inside = QWidget()
        v = QVBoxLayout(inside)
        v.setContentsMargins(28, 10 * look.px + 18, 28, 24)
        v.setSpacing(0)
        v.addLayout(self._head(view))
        v.addSpacing(20)
        if view.empty:
            v.addWidget(text_label(look, view.empty, 14, muted(look, 0.6)))
        else:
            self._fill(v, view)
        v.addStretch(1)
        self.body = QScrollArea()
        self.body.setFrameShape(QFrame.Shape.NoFrame)
        self.body.setWidgetResizable(True)
        self.body.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.body.setWidget(inside)
        clear_scroll(look, self.body, inside)
        self.outer.addWidget(self.body)
        self.body.show()
        self.body.verticalScrollBar().setValue(at)
        self.update()

    # ── the parts ──
    def _head(self, view):
        look = self.look
        row = QHBoxLayout()
        texts = QVBoxLayout()
        texts.setSpacing(6)
        name = PixelText(look, 3, "text")
        name.set_text("Your time")
        texts.addWidget(name)
        texts.addWidget(text_label(look, view.period, 13, muted(look, 0.6)))
        row.addLayout(texts, 1)
        for span in tr.SPANS:
            on = span == self.span
            chip = Clickable(look, f"[ {span} DAYS ]", 13,
                             qcolor(look.theme["accent"]) if on else muted(look, 0.5),
                             lambda s=span: self.set_span(s),
                             QFont.Weight.Bold if on else QFont.Weight.Normal)
            row.addWidget(chip, 0, Qt.AlignmentFlag.AlignTop)
            row.addSpacing(8)
        return row

    def _title(self, text):
        return text_label(self.look, text, 13, qcolor(self.look.theme["accent"]),
                          QFont.Weight.Bold)

    def _fill(self, v, view):
        look, T = self.look, self.look.theme
        s, accent, ink = look.px, T["accent"], T["text"]

        if view.findings:
            for text in view.findings:
                line = text_label(look, f"◆ {text}", 14, qcolor(ink))
                line.setWordWrap(True)
                v.addWidget(line)
                v.addSpacing(4)
            v.addSpacing(18)

        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        for t in view.tiles:
            box = QVBoxLayout()
            box.setSpacing(4)
            box.addWidget(text_label(look, t.name, 12, muted(look, 0.6)))
            box.addWidget(text_label(look, t.value, 22, qcolor(ink), QFont.Weight.Bold))
            box.addWidget(text_label(look, t.note, 11, muted(look, 0.5)))
            tiles.addLayout(box, 1)
        v.addLayout(tiles)
        v.addSpacing(24)

        grid = QGridLayout()
        grid.setHorizontalSpacing(40)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        v.addLayout(grid)

        values, labels = [b.secs for b in view.bars], [b.label for b in view.bars]
        grid.addWidget(self._title(view.bars_title), 0, 0)
        grid.addWidget(Chart(190, lambda c, w, h, hot, grow: charts.bars(
            c, w, h, s, values, labels, accent, ink, hot, grow),
            lambda i: view.bars[i].tip, self.animate), 1, 0)

        grid.addWidget(self._title("by category"), 0, 1)
        tags = share_lines(look, view.tags, lambda _l: accent, self.animate)
        if view.tag_hint:
            tags.insertWidget(tags.count() - 1, text_label(look, view.tag_hint, 12, muted(look, 0.6)))
        grid.addLayout(tags, 1, 1)

        def heat_tip(i):
            day, hour = divmod(i, 24)
            secs = view.heat[day][hour]
            return f"{WEEKDAYS[day]} {hour}:00-{hour + 1}:00: {duration(secs) if secs else 'nothing'}"
        grid.setRowMinimumHeight(2, 14)
        grid.addWidget(self._title("when you work"), 3, 0)
        grid.addWidget(Chart(190, lambda c, w, h, hot, grow: charts.heat(
            c, w, h, view.heat, WEEKDAYS, accent, ink, hot, grow),
            heat_tip, self.animate), 4, 0)
        if view.prios:
            grid.addWidget(self._title("by priority of the task"), 3, 1)
            grid.addLayout(share_lines(look, view.prios, lambda line: T["prio"][line.prio],
                                       self.animate), 4, 1)

        if view.estimates:
            v.addSpacing(24)
            v.addWidget(self._title("planned and taken"))
            v.addSpacing(6)
            for title, plan, took, over in view.estimates:
                row = QHBoxLayout()
                row.setSpacing(14)
                row.addWidget(Elided(title, font(look, 13), qcolor(ink)), 1)
                row.addWidget(text_label(look, f"planned {plan}", 13, muted(look, 0.6)))
                row.addWidget(text_label(look, f"took {took}" + (" ▲" if over else ""), 13,
                                         qcolor(ink)))
                v.addLayout(row)
                v.addSpacing(4)
