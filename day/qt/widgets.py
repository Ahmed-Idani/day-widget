"""The small pieces of the Qt UI: fonts and colours from the look, pixel text,
the progress ring, the checkbox, clickable labels and the task row.

Sizes follow the GTK layout (layout_css in day_widget.py): a number here is the
Medium size in pixels, scaled for Small and Large with px(look, n).
"""
from PySide6.QtCore import QMimeData, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QDrag, QFont, QFontMetrics, QPainter, QPalette
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLineEdit, QScrollArea,
                               QSizePolicy, QToolTip, QVBoxLayout, QWidget)

import pixel
from day import charts
from day.qt.painter import PainterCanvas, Picture
from day.viewmodels import IMPORTANT_HINT

MIME = "application/x-day-task"


# ─────────────────────────── look: fonts and colours ───────────────────────────

def qcolor(c, a=1.0):
    return QColor.fromRgbF(c[0], c[1], c[2], a)


def muted(look, a):
    return qcolor(look.theme["muted"], a)


def px(look, n):
    """A size from the Medium layout, scaled for Small / Medium / Large."""
    return max(1, round(n * look.scale))


def _families(look):
    """The theme's fonts (Linux names), then what Windows and macOS have."""
    names = [n.strip().strip('"') for n in look.theme["font"].split(",")]
    generic = names.pop() if names[-1] in ("monospace", "sans-serif") else "monospace"
    extra = (["Cascadia Mono", "Consolas", "Menlo"] if generic == "monospace"
             else ["Segoe UI", "Helvetica Neue"])
    return names + extra, generic == "monospace"


def font(look, n, weight=QFont.Weight.Normal, strike=False):
    families, mono = _families(look)
    f = QFont()
    f.setFamilies(families)
    f.setStyleHint(QFont.StyleHint.Monospace if mono else QFont.StyleHint.SansSerif)
    f.setPixelSize(px(look, n))
    f.setWeight(weight)
    f.setStrikeOut(strike)
    return f


def set_color(widget, color, role=QPalette.ColorRole.WindowText):
    pal = widget.palette()
    pal.setColor(role, color)
    widget.setPalette(pal)


def text_label(look, text, n, color, weight=QFont.Weight.Normal):
    lab = QLabel(text)
    lab.setTextFormat(Qt.TextFormat.PlainText)        # a task may contain "<b>"
    lab.setFont(font(look, n, weight))
    set_color(lab, color)
    return lab


def plain_entry(look, entry):
    """A line edit with no frame or background, in the theme's colours."""
    entry.setFrame(False)
    entry.setFont(font(look, 14))
    pal = entry.palette()
    pal.setColor(QPalette.ColorRole.Base, QColor(0, 0, 0, 0))
    pal.setColor(QPalette.ColorRole.Text, qcolor(look.theme["text"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, muted(look, 0.5))
    pal.setColor(QPalette.ColorRole.Highlight, qcolor(look.theme["accent"], 0.45))
    entry.setPalette(pal)
    entry.setMinimumHeight(px(look, 22))
    # Inside a scroll area, which has a style sheet, the palette's Base is not used.
    entry.setStyleSheet("QLineEdit { background: transparent; }")
    return entry


# ─────────────────────────── small widgets ───────────────────────────

class Clickable(QLabel):
    """A label that does something when clicked (priority marks, "let go", ×)."""

    def __init__(self, look, text, n, color, on_click, weight=QFont.Weight.Normal):
        super().__init__(text)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setFont(font(look, n, weight))
        set_color(self, color)
        self.on_click = on_click
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.on_click()


class Button(Clickable):
    """A filled block with cut corners. strong: what the page is for, or the choice that is on;
    soft: another thing to do, or a choice that is off; flat: only the text, until pointed at."""
    FILL = {"strong": (0.9, 1.0), "soft": (0.16, 0.28), "flat": (0.0, 0.16)}

    def __init__(self, look, text, on_click, kind="strong", tight=False):
        super().__init__(look, text, 13, QColor(), on_click, QFont.Weight.Bold)
        self.look, self.hover = look, False
        self.set_kind(kind)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        x, y = (8, 3) if tight else (12, 7)
        self.setContentsMargins(px(look, x), px(look, y), px(look, x), px(look, y))

    def set_kind(self, kind):
        T, self.kind = self.look.theme, kind
        set_color(self, muted(self.look, 0.55) if kind == "flat"
                  else qcolor(T["ground"] if kind == "strong" else T["accent"]))
        self.update()

    def enterEvent(self, _e):
        self.hover = True
        self.update()

    def leaveEvent(self, _e):
        self.hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        cut_block(p, self, qcolor(self.look.theme["accent"], self.FILL[self.kind][self.hover]))
        p.end()
        super().paintEvent(e)


def cut_block(p, widget, color):
    """The widget's area without its corners."""
    s, w, h = widget.look.px, widget.width(), widget.height()
    p.fillRect(s, 0, w - 2 * s, s, color)
    p.fillRect(0, s, w, h - 2 * s, color)
    p.fillRect(s, h - s, w - 2 * s, s, color)


class InputBox(QWidget):
    """The line to type in, as a box with cut corners, and what stands next to the text."""

    def __init__(self, look, placeholder, on_enter):
        super().__init__()
        self.look = look
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(px(look, 10), px(look, 4), px(look, 4), px(look, 4))
        self.row.setSpacing(px(look, 8))
        self.entry = plain_entry(look, QLineEdit())
        self.entry.setPlaceholderText(placeholder)
        self.entry.returnPressed.connect(on_enter)
        self.row.addWidget(self.entry, 1)

    def mousePressEvent(self, e):
        self.entry.setFocus()               # the whole box is the field
        e.accept()

    def paintEvent(self, _e):
        p = QPainter(self)
        cut_block(p, self, qcolor(self.look.theme["text"], 0.09))
        p.end()


class DeleteMark(Clickable):
    """The × of a row: invisible until the pointer is on the row, red on the × itself.

    It is never shown or hidden, only recoloured: showing and hiding widgets
    under the pointer makes X11 loop enter/leave events (see AGENTS.md).
    """

    def __init__(self, row, look, on_click):
        super().__init__(look, "×", 15, QColor(0, 0, 0, 0), on_click)
        self.row, self.look = row, look
        self.setFixedWidth(16)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setToolTip("Delete")

    def enterEvent(self, _e):
        set_color(self, QColor("#FF3B30"))

    def leaveEvent(self, _e):
        self.refresh()

    def refresh(self):
        set_color(self, muted(self.look, 0.35) if self.row.hovered else QColor(0, 0, 0, 0))


class Drawn(QWidget):
    """A widget of pixel art. draw(cr) paints it and shows() says what it depends on:
    it is drawn again when that changes, and otherwise painted from the last time.
    The scene moves behind these all the time, so they are painted often.
    """

    def __init__(self):
        super().__init__()
        self.picture, self._shown = Picture(), None

    def paintEvent(self, e):
        shows = (self.size(), self.shows())
        if shows != self._shown:
            self._shown = shows
            self.picture.record(self.draw)
        p = QPainter(self)
        self.picture.paint(p, e.region())
        p.end()


class Elided(QWidget):
    """One line of text that ends in … when it does not fit. wide: it takes all the room."""

    def __init__(self, text, qfont, color, wide=True):
        super().__init__()
        self.text, self.color = text, color
        self._fits = self._line = None
        self.setFont(qfont)
        self.setSizePolicy(QSizePolicy.Policy.Ignored if wide else QSizePolicy.Policy.Maximum,
                           QSizePolicy.Policy.Fixed)
        self.setFixedHeight(QFontMetrics(qfont).height())

    def set_text(self, text):
        self.text = text
        self.updateGeometry()
        self.update()

    def set_color(self, color):
        self.color = color
        self.update()

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(fm.horizontalAdvance(self.text) + 3, fm.height())

    def paintEvent(self, _e):
        if self._fits != (self.text, self.width()):         # kept: painted often, as Drawn is
            self._fits = self.text, self.width()
            self._line = self.fontMetrics().elidedText(self.text, Qt.TextElideMode.ElideRight,
                                                       self.width())
        p = QPainter(self)
        p.setPen(self.color)
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   self._line)
        p.end()


class IconButton(Drawn):
    """▶, ▮▮, a gear or a pen. set_off(): there, but neither seen nor clicked. It is never
    shown or hidden while the pointer may be on it (see DeleteMark)."""

    def __init__(self, look, name, on_click, tip="", lit=False):
        super().__init__()
        self.look, self.name, self.on_click, self.lit = look, name, on_click, lit
        self.hover = self.off = False
        self.setFixedSize(22, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tip)

    def set_off(self):
        self.off = True
        self.unsetCursor()
        self.setToolTip("")

    def enterEvent(self, _e):
        self.hover = True
        self.update()

    def leaveEvent(self, _e):
        self.hover = False
        self.update()

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        if not self.off and e.button() == Qt.MouseButton.LeftButton \
                and self.rect().contains(e.position().toPoint()):
            self.on_click()

    def shows(self):
        return self.name, self.off, self.hover, self.lit

    def draw(self, cr):
        if not self.off:
            T, bright = self.look.theme, self.hover or self.lit
            charts.icon(cr, self.width(), self.height(), 2, self.name,
                        T["accent"] if bright else T["text"], 1.0 if bright else 0.55)


class Bar(QWidget):
    """A horizontal bar on its track. frac: 0..1"""

    def __init__(self, look, frac, color):
        super().__init__()
        self.look, self.frac, self.color = look, frac, color
        self.setFixedHeight(2 * look.px)

    def paintEvent(self, _e):
        p = QPainter(self)
        charts.hbar(PainterCanvas(p), self.width(), self.height(), self.look.px, self.frac,
                    self.color, self.look.theme["text"])
        p.end()


class Chart(QWidget):
    """Draws with a function from day/charts.py; says what is under the pointer and is clicked.

    draw(canvas, w, h, hot) -> [(x, y, w, h, index)]
    """

    def __init__(self, height, draw, tip, on_click):
        super().__init__()
        self.draw, self.tip, self.on_click = draw, tip, on_click
        self.hits, self.hot = [], -1
        self.setFixedHeight(height)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _e):
        p = QPainter(self)
        self.hits = self.draw(PainterCanvas(p), self.width(), self.height(), self.hot)
        p.end()

    def at(self, point):
        return next((i for x, y, w, h, i in self.hits
                     if x <= point.x() < x + w and y <= point.y() < y + h), -1)

    def mouseMoveEvent(self, e):
        hot = self.at(e.position())
        if hot != self.hot:
            self.hot = hot
            self.update()
        if hot >= 0:
            QToolTip.showText(e.globalPosition().toPoint() + QPoint(0, 12), self.tip(hot), self)

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        i = self.at(e.position())
        if i >= 0 and e.button() == Qt.MouseButton.LeftButton:
            self.on_click(i)

    def leaveEvent(self, _e):
        self.hot = -1
        self.update()


class Row(QWidget):
    """A line of a list, with a thin line under it. It is no handle for moving the window."""

    def __init__(self, look):
        super().__init__()
        self.look, self.hovered = look, False

    def mousePressEvent(self, e):
        e.accept()

    def enterEvent(self, _e):
        self.near(True)

    def leaveEvent(self, _e):
        self.near(False)

    def near(self, near):
        self.hovered = near

    def paintEvent(self, e):
        below = QRect(0, self.height() - 1, self.width(), 1)
        if not e.region().intersects(below):
            return                      # sand moved behind the text, not behind the line
        line, la = self.look.theme["line"]
        p = QPainter(self)
        p.fillRect(below, qcolor(line, la))
        p.end()


def clear_scroll(look, scroll, inside):
    """No background, and a thin bar in the theme's colours."""
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    for name, w in (("area", scroll), ("port", scroll.viewport()), ("inside", inside)):
        w.setAutoFillBackground(False)
        w.setObjectName(name)           # by name: a bare rule would also reach the tooltips
        w.setStyleSheet(f"#{name} {{ background: transparent; }}")
    r, g, b = (round(c * 255) for c in look.theme["text"])
    scroll.verticalScrollBar().setStyleSheet(
        "QScrollBar:vertical { width: 6px; background: transparent; margin: 0; }"
        f"QScrollBar::handle:vertical {{ background: rgba({r}, {g}, {b}, 70);"
        " min-height: 24px; }"
        "QScrollBar::add-line, QScrollBar::sub-line { height: 0; }"
        "QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }")


def scroll_list(look):
    """(scroll area, its widget, its layout) for a list of rows."""
    inside = QWidget()
    rows = QVBoxLayout(inside)
    rows.setContentsMargins(0, 0, 0, 0)
    rows.setSpacing(0)
    scroll = QScrollArea()
    scroll.setWidget(inside)
    scroll.setWidgetResizable(True)
    clear_scroll(look, scroll, inside)
    return scroll, inside, rows


def fill_list(scroll, inside, rows, widgets, max_h):
    """Replace the rows of a scroll_list, which grows with them up to max_h.

    show(): Qt shows children added to a visible widget only at the next event.
    Until then they take no room, and the list would be measured as empty.
    """
    while rows.count():
        w = rows.takeAt(0).widget()
        if w is not None:
            w.hide()
            w.deleteLater()
    for w in widgets:
        rows.addWidget(w)
        w.show()
    scroll.setVisible(rows.count() > 0)
    scroll.setFixedHeight(min(inside.sizeHint().height(), max_h))


class PixelText(Drawn):
    """Text in the 5×7 pixel font (the date)."""

    def __init__(self, look, scale, color_key):
        super().__init__()
        self.look, self.scale, self.color_key, self.text = look, scale, color_key, ""

    def set_text(self, text):
        self.text = text
        w, h = pixel.text_size(text, self.scale)
        self.setFixedSize(w + self.scale, h + self.scale)
        self.update()

    def shows(self):
        return self.text

    def draw(self, cr):
        pixel.draw_text(cr, self.text, 0, 0, self.scale,
                        (*self.look.theme[self.color_key], 1), shadow=(0, 0, 0, 0.35))


class Ring(Drawn):
    """The blocky progress ring, filling up smoothly."""

    def __init__(self, look, size):
        super().__init__()
        self.look = look
        self.setFixedSize(size, size)
        self.value = self.target = self.flash = 0.0
        self.text = ""
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._step)

    def set(self, frac, text="", animate=True):
        self.target, self.text = frac, text
        if not animate:
            self.value = frac
            self.update()
        elif not self.timer.isActive():
            self.timer.start()

    def pulse(self):
        self.flash = 1.0
        if not self.timer.isActive():
            self.timer.start()

    def _step(self):
        d = self.target - self.value
        self.flash = max(0.0, self.flash - 0.03)
        if abs(d) < 0.003 and self.flash <= 0:
            self.value = self.target
            self.timer.stop()
        else:
            self.value += d * 0.16
        self.update()

    def shows(self):
        return self.value, self.target, self.flash, self.text

    def draw(self, cr):
        T = self.look.theme
        track, ta = T["track"]
        color = T["done"] if self.target >= 0.999 else T["accent"]
        pixel.draw_ring(cr, self.width(), self.height(), max(0.0, min(1.0, self.value)),
                        self.flash, self.text, self.look.px, color, track, ta, T["text"])


class Check(Drawn):
    """The pixel checkbox, tinted by priority."""

    def __init__(self, look, prio, done, on_toggle, size):
        super().__init__()
        self.look, self.prio, self.done, self.on_toggle = look, prio, done, on_toggle
        self.hover = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, _e):
        self.hover = True
        self.update()

    def leaveEvent(self, _e):
        self.hover = False
        self.update()

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.on_toggle()

    def shows(self):
        return self.prio, self.done, self.hover

    def draw(self, cr):
        T = self.look.theme
        pixel.draw_check(cr, self.width(), self.height(), T["prio"][self.prio],
                         self.done, self.hover, T["ground"])


class EditLine(QLineEdit):
    """Renaming a task in place: Enter keeps it, Esc cancels, clicking away keeps it."""

    def __init__(self, text, on_done):
        super().__init__(text)
        self.on_done = on_done

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.on_done(False)
            return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.on_done(True)


# ─────────────────────────── task row ───────────────────────────

class Flag(Clickable):
    """The ! of an important task: lit when it is on, faint when it could be."""

    def __init__(self, look, on, faint, on_click):
        super().__init__(look, "!", 15, QColor(), on_click, QFont.Weight.Bold)
        self.look, self.on = look, on
        self.setFixedWidth(px(look, 14))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setToolTip(IMPORTANT_HINT)
        self.show_faint(faint)

    def show_faint(self, faint):
        set_color(self, qcolor(self.look.theme["prio"][1]) if self.on
                  else muted(self.look, 0.45 if faint else 0))


class TaskRow(Row):
    """One task, from its row in the view model (day/viewmodels.TaskRowView).

    page: the TodayPage, which owns the store and rebuilds the rows.
    """

    def __init__(self, page, r):
        super().__init__(page.look)
        self.page, self.r = page, r
        look, T = self.look, self.look.theme
        self._press = self.flag = self.play = self.time = None
        self.setAcceptDrops(True)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, px(look, 9), px(look, 6), px(look, 9))
        row.setSpacing(px(look, 7))

        self.check = Check(look, 1 if r.important else 2, r.done, self.toggle, round(22 * look.scale))
        row.addWidget(self.check, 0, Qt.AlignmentFlag.AlignVCenter)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        if page.editing == r.id:
            self.edit = plain_entry(look, EditLine(r.title, self.finish_edit))
            self.edit.returnPressed.connect(lambda: self.finish_edit(True))
            texts.addWidget(self.edit)
            QTimer.singleShot(0, self.edit, self._focus_edit)
        else:
            self.name = Elided(r.title, font(look, 14, strike=r.done),
                               muted(look, 0.40) if r.done else qcolor(T["text"]))
            if r.editable:
                self.name.setCursor(Qt.CursorShape.IBeamCursor)
            texts.addWidget(self.name)
            if r.carried:
                texts.addWidget(text_label(look, r.since, 11,
                                           qcolor(T["accent"]) if r.stale else muted(look, 0.5)))
        row.addLayout(texts, 1)

        self.dele = DeleteMark(self, look, lambda: self.hovered and page.delete(r.id))
        row.addWidget(self.dele, 0, Qt.AlignmentFlag.AlignVCenter)
        if not r.done:
            self.flag = Flag(look, r.important, False, lambda: page.flag(r.id, not r.important))
            row.addWidget(self.flag, 0, Qt.AlignmentFlag.AlignVCenter)
            running = page.is_running(r.id)
            if running:
                self.time = text_label(look, "", 13, qcolor(T["accent"]), QFont.Weight.Bold)
                row.addWidget(self.time, 0, Qt.AlignmentFlag.AlignVCenter)
            self.play = IconButton(look, "pause" if running else "play", lambda: page.track(r.id),
                                   "Pause" if running else "Start the timer", lit=running)
            if page.busy and not running:
                self.play.set_off()             # one thing at a time: pause the other first
            row.addWidget(self.play, 0, Qt.AlignmentFlag.AlignVCenter)

    # rename
    def _focus_edit(self):
        self.edit.setFocus()
        self.edit.selectAll()

    def finish_edit(self, keep):
        if self.page.editing != self.r.id:
            return                      # already finished (Enter, then focus moved away)
        self.page.editing = None
        if keep:
            self.page.store.rename(self.r.id, self.edit.text())
        QTimer.singleShot(0, self.page, self.page.refresh)

    def toggle(self):
        self.page.commit()
        if not self.page.store.toggle(self.r.id):
            return
        self.check.done = not self.r.done
        self.check.update()
        if self.check.done:
            self.page.task_done()
        QTimer.singleShot(140, self.page, self.page.refresh)

    # hover: the × and the ! fade in
    def near(self, near):
        super().near(near)
        self.dele.refresh()
        if self.flag:
            self.flag.show_faint(near)

    # drag and drop: drop a task on another to move it there (and take its priority)
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._press = e.position().toPoint()
        e.accept()                      # a row is not a handle for moving the window

    def mouseReleaseEvent(self, e):
        """A click on the name, that did not become a drag, changes it."""
        pressed, self._press = self._press, None
        if pressed is not None and self.r.editable and self.page.editing != self.r.id \
                and self.name.geometry().contains(e.position().toPoint()):
            self.page.commit()
            self.page.editing = self.r.id
            QTimer.singleShot(0, self.page, self.page.refresh)

    def mouseMoveEvent(self, e):
        if self._press is None or not e.buttons() & Qt.MouseButton.LeftButton:
            return
        if (e.position().toPoint() - self._press).manhattanLength() \
                < QApplication.startDragDistance():
            return
        hot, self._press = self._press, None
        mime = QMimeData()
        mime.setData(MIME, self.r.id.encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(self.page.drag_picture(self))
        drag.setHotSpot(hot + QPoint(8, 0))
        self.page.dragging = True
        try:
            drag.exec(Qt.DropAction.MoveAction)
        finally:
            self.page.dragging = False
        # The rows are rebuilt only now that the drag is over: this row must
        # not be deleted while it still runs the drag.
        QTimer.singleShot(0, self.page, self.page.apply_drop)

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(MIME):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasFormat(MIME):
            e.acceptProposedAction()

    def dropEvent(self, e):
        if not e.mimeData().hasFormat(MIME):
            return
        src = bytes(e.mimeData().data(MIME)).decode()
        self.page.pending_drop = (src, self.r.id, e.position().y() < self.height() / 2)
        e.acceptProposedAction()
