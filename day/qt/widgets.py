"""The small pieces of the Qt UI: fonts and colours from the look, pixel text,
the progress ring, the checkbox, clickable labels and the task row.

Sizes follow the GTK layout (layout_css in day_widget.py): a number here is the
Medium size in pixels, scaled for Small and Large with px(look, n).
"""
from PySide6.QtCore import QMimeData, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QDrag, QFont, QFontMetrics, QPainter, QPalette
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLineEdit, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

import pixel
from day import charts
from day.qt.painter import Picture
from day.viewmodels import LET_GO, LET_GO_HINT, prio_hint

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
    """What a page wants you to do: a filled block with cut corners. strong: the first choice."""

    def __init__(self, look, text, on_click, strong=True):
        T = look.theme
        super().__init__(look, text, 13, qcolor(T["ground"] if strong else T["accent"]), on_click,
                         QFont.Weight.Bold)
        self.look, self.strong, self.hover = look, strong, False
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setContentsMargins(px(look, 12), px(look, 7), px(look, 12), px(look, 7))

    def enterEvent(self, _e):
        self.hover = True
        self.update()

    def leaveEvent(self, _e):
        self.hover = False
        self.update()

    def paintEvent(self, e):
        fill = (1.0 if self.hover else 0.9) if self.strong else 0.28 if self.hover else 0.16
        p = QPainter(self)
        s, w, h = self.look.px, self.width(), self.height()
        color = qcolor(self.look.theme["accent"], fill)
        p.fillRect(s, 0, w - 2 * s, s, color)
        p.fillRect(0, s, w, h - 2 * s, color)
        p.fillRect(s, h - s, w - 2 * s, s, color)
        p.end()
        super().paintEvent(e)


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
        s, w, h = self.look.px, self.width(), self.height()
        color = qcolor(self.look.theme["text"], 0.09)
        p.fillRect(s, 0, w - 2 * s, s, color)
        p.fillRect(0, s, w, h - 2 * s, color)
        p.fillRect(s, h - s, w - 2 * s, s, color)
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
    """One line of text that ends in … when it does not fit."""

    def __init__(self, text, qfont, color):
        super().__init__()
        self.text, self.color = text, color
        self._fits = self._line = None
        self.setFont(qfont)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(QFontMetrics(qfont).height())

    def set_text(self, text):
        self.text = text
        self.update()

    def set_color(self, color):
        self.color = color
        self.update()

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(fm.horizontalAdvance(self.text), fm.height())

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
    """▶ or ▮▮. Faint until the pointer is near, never shown or hidden (see DeleteMark)."""

    def __init__(self, look, name, on_click, tip=""):
        super().__init__()
        self.look, self.name, self.on_click = look, name, on_click
        self.near = self.hover = False
        self.setFixedSize(22, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tip)

    def set_near(self, near):
        self.near = near
        self.update()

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
            self.on_click()

    def shows(self):
        return self.name, self.near, self.hover

    def draw(self, cr):
        T = self.look.theme
        lit = self.hover or self.name in ("pause", "gear")
        charts.icon(cr, self.width(), self.height(), 2, self.name,
                    T["accent"] if lit else T["text"], 1.0 if lit else 0.6 if self.near else 0.25)


def footer(look, links):
    """The line of [ LINKS ] under a page: (layout, labels). links: [(text, on_click)]"""
    line, labels = QHBoxLayout(), []
    line.setContentsMargins(0, px(look, 10), 0, 0)
    for i, (text, on_click) in enumerate(links):
        if i:
            line.addStretch(1)
        labels.append(Clickable(look, text, 13, qcolor(look.theme["accent"]), on_click,
                                QFont.Weight.Bold))
        line.addWidget(labels[-1])
    return line, labels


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

class TaskRow(QWidget):
    """One task, from its row in the view model (day/viewmodels.TaskRowView).

    page: the TodayPage, which owns the store and rebuilds the rows.
    """

    def __init__(self, page, r):
        super().__init__()
        self.page, self.r = page, r
        look = self.look = page.look
        self._press = None
        self.setAcceptDrops(True)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, px(look, 9), 0, px(look, 9))
        row.setSpacing(10)

        self.check = Check(look, r.prio, r.done, self.toggle, round(22 * look.scale))
        row.addWidget(self.check, 0, Qt.AlignmentFlag.AlignVCenter)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        if page.editing == r.id:
            self.edit = plain_entry(look, EditLine(r.title, self.finish_edit))
            self.edit.returnPressed.connect(lambda: self.finish_edit(True))
            texts.addWidget(self.edit)
            QTimer.singleShot(0, self._focus_edit)
        else:
            texts.addWidget(Elided(r.title, font(look, 14, strike=r.done),
                                   muted(look, 0.40) if r.done else qcolor(look.theme["text"])))
            if r.carried:
                texts.addLayout(self._carried_line())
        row.addLayout(texts, 1)

        if not r.done:
            running = page.is_running(r.id)
            self.play = IconButton(look, "pause" if running else "play",
                                   lambda: page.track(r.id),
                                   "Pause the timer" if running else "Track time on this")
            row.addWidget(self.play, 0, Qt.AlignmentFlag.AlignVCenter)
            mark = Clickable(look, r.mark, 13, qcolor(look.theme["prio"][r.prio]),
                             lambda: page.cycle_prio(r.id), QFont.Weight.Bold)
            mark.setToolTip(prio_hint(r.prio))
            mark.setFixedWidth(mark.fontMetrics().horizontalAdvance("!!!") + 2)
            mark.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(mark, 0, Qt.AlignmentFlag.AlignVCenter)

        self.hovered = False
        self.dele = DeleteMark(self, look, lambda: self.hovered and page.delete(r.id))
        row.addWidget(self.dele, 0, Qt.AlignmentFlag.AlignVCenter)

    def _carried_line(self):
        """'↪ from yesterday', '↪ 3rd day', then once stale: '↪ 4th day · let go'."""
        look, r = self.look, self.r
        line = QHBoxLayout()
        line.setSpacing(4)
        if not r.stale:
            line.addWidget(text_label(look, r.carried, 11, muted(look, 0.5)))
        else:
            accent = qcolor(look.theme["accent"])
            line.addWidget(text_label(look, r.carried, 11, accent))
            go = Clickable(look, LET_GO, 11, accent, lambda: self.page.delete(r.id),
                           QFont.Weight.Bold)
            go.setToolTip(LET_GO_HINT)
            line.addWidget(go)
        line.addStretch(1)
        return line

    # rename
    def _focus_edit(self):
        self.edit.setFocus()
        self.edit.selectAll()

    def finish_edit(self, keep):
        if self.page.editing != self.r.id:
            return                      # already finished (Enter, then focus moved away)
        if keep:
            self.page.store.rename(self.r.id, self.edit.text())
        self.page.editing = None
        QTimer.singleShot(0, self.page.refresh)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.r.editable:
            self.page.editing = self.r.id
            QTimer.singleShot(0, self.page.refresh)

    def toggle(self):
        if not self.page.store.toggle(self.r.id):
            return
        self.check.done = not self.r.done
        self.check.update()
        if self.check.done:
            self.page.task_done()
        QTimer.singleShot(140, self.page.refresh)

    # hover: the × fades in
    def enterEvent(self, _e):
        self._near(True)

    def leaveEvent(self, _e):
        self._near(False)

    def _near(self, near):
        self.hovered = near
        self.dele.refresh()
        if not self.r.done:
            self.play.set_near(near)

    def paintEvent(self, e):
        below = QRect(0, self.height() - 1, self.width(), 1)
        if not e.region().intersects(below):
            return                      # sand moved behind the text, not behind the line
        line, la = self.look.theme["line"]
        p = QPainter(self)
        p.fillRect(below, qcolor(line, la))
        p.end()

    # drag and drop: drop a task on another to move it there (and take its priority)
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._press = e.position().toPoint()
        e.accept()                      # a row is not a handle for moving the window

    def mouseReleaseEvent(self, _e):
        self._press = None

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
        QTimer.singleShot(0, self.page.apply_drop)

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
