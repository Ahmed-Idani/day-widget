"""The card: the scene, the page on top of it, a real button on every Spot and one line to type in.

What is on a page and what a click does comes from src/parasang/pages/. Buttons and the line are kept and
used again: a click changes the page it is on, and Qt must not delete a widget that is at work.
"""
from parasang.art import pixel
from PySide6.QtCore import QEvent, QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QAbstractButton, QLineEdit, QWidget

from parasang.system.assets import asset
from parasang.pages.paper import AMBER, INK, Paper
from parasang.qt.painter import Picture
from parasang.scenes.stage import put

ALIGN = {"left": Qt.AlignmentFlag.AlignLeft, "center": Qt.AlignmentFlag.AlignHCenter,
         "right": Qt.AlignmentFlag.AlignRight}
KEYS = {Qt.Key.Key_Return: "enter", Qt.Key.Key_Enter: "enter", Qt.Key.Key_Space: "enter",
        Qt.Key.Key_Escape: "escape", Qt.Key.Key_Up: "up", Qt.Key.Key_Down: "down",
        Qt.Key.Key_Left: "left", Qt.Key.Key_Right: "right"}


def colour(c, a=1.0):
    return QColor.fromRgbF(*(min(1.0, max(0.0, v)) for v in c), a)


def letters(size):
    """A font of the system, for what the pixel font can't write and for typing."""
    font = QFont()
    font.setPixelSize(max(6, round(size)))
    font.setWeight(QFont.Weight.DemiBold)
    return font


class Hot(QAbstractButton):
    """A button without a picture of its own: that is painted by the page. It shows where the
    mouse and the keyboard are."""

    def __init__(self, card):
        super().__init__(card)
        self.card, self.spot = card, None
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.clicked.connect(lambda: self.card.run(self.spot.run))

    def show_spot(self, spot, s):
        if self.spot is None or spot.says != self.spot.says:
            self.setAccessibleName(spot.says)
            self.setToolTip(spot.says)
        self.spot = spot
        box = QRect(*(v * s for v in spot.box))
        if self.geometry() != box:
            self.setGeometry(box)
        if self.isHidden():
            self.show()

    def paintEvent(self, _e):
        s, whole = self.card.s, self.size() == self.card.size()
        p = QPainter(self)
        if self.isDown() and not whole:
            p.fillRect(self.rect(), QColor(0, 0, 0, 60))
        elif self.underMouse() and not whole:
            p.fillRect(self.rect(), QColor(255, 255, 255, 22))
        if self.hasFocus():
            w, h = self.width(), self.height()
            for box in ((0, 0, w, s), (0, h - s, w, s), (0, s, s, h - 2 * s), (w - s, s, s, h - 2 * s)):
                p.fillRect(*box, colour(AMBER))
        p.end()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not e.isAutoRepeat():
                self.click()
        elif KEYS.get(e.key()) in ("up", "down", "left", "right"):
            e.ignore()                          # they are for the page, not for the next button
        else:
            super().keyPressEvent(e)

    def contextMenuEvent(self, _e):
        if self.spot.back:
            self.card.run(self.spot.back)


class Line(QLineEdit):
    """The line to type in, for the Field of a page."""

    def __init__(self, card):
        super().__init__(card)
        self.card, self.field = card, None
        self.setFrame(False)
        self.hide()
        self.returnPressed.connect(self._enter)
        self.textEdited.connect(self._typed)
        palette = self.palette()
        role = QPalette.ColorRole
        for which, c in ((role.Base, QColor(0, 0, 0, 0)), (role.Text, colour(INK)),
                         (role.PlaceholderText, colour(INK, 0.4)), (role.Highlight, colour(AMBER)),
                         (role.HighlightedText, QColor(20, 10, 10))):
            palette.setColor(which, c)
        self.setPalette(palette)

    def show_field(self, field, s):
        new = self.isHidden() or self.field is None or self.field.key != field.key
        self.field = field
        self.setGeometry(QRect(*(v * s for v in field.box)))
        self.setFont(letters(min(9 * s, field.box[3] * s * 0.62)))
        if new:
            self.setAlignment(ALIGN[field.align] | Qt.AlignmentFlag.AlignVCenter)
            self.setMaxLength(field.most)
            self.setAccessibleName(field.says)
            self.setPlaceholderText(field.hint)
            self.setText(field.text)
            self.show()
            self.raise_()
            self.setFocus()
            self.selectAll()

    def put_away(self):
        if not self.isHidden():
            had, self.field = self.hasFocus(), None
            self.hide()
            if had:
                self.card.setFocus()

    def _enter(self):
        if self.field:
            self.card.run(lambda f=self.field, text=self.text(): (f.enter or f.run)(text), keep=False)

    def _typed(self, text):
        if self.field and self.field.typed:
            wanted = self.field.typed(text)
            if wanted is not None and wanted != text:
                self.setText(wanted)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.field:
            self.card.run(self.field.leave, keep=False)
        else:
            super().keyPressEvent(e)
            e.accept()                          # or Enter would press the page's big button, too


class Card(QWidget):
    """The body of the window. Grabbing an empty place moves it."""

    def __init__(self, win):
        super().__init__()
        self.win, self.s = win, 1
        self.back, self.front = Picture(), Picture()        # the scene, and the page on it
        self.paper, self.hots = None, {}
        self._name_at = None
        self._grab = self._slide = None
        self._turned = 0                # of the wheel, that is no whole row yet
        self.line = Line(self)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    # ── drawing ──
    def next_frame(self):
        """The scene moved on: paint what changed, and nothing else."""
        self._update(self.back.record(self.win.scene.draw))
        if self.win.scene.name_at != self._name_at:     # the pencil goes where the name goes
            self.redraw()

    def _update(self, region):
        if region is None:
            self.update()
        elif not region.isEmpty():
            self.update(region)

    def redraw(self):
        """Draw the page again, and put the buttons where they are now."""
        win, page = self.win, self.win.page
        self.s = s = win.look.size.s
        if page.live:
            self._update(self.back.record(win.scene.draw))
            c = win.scene._light()
            self._name_at = win.scene.name_at
        else:
            c = page.colours()
            self._update(self.back.record(lambda cr: self._ground(cr, c)))
        before = self.paper
        self.paper = Paper(-(-self.width() // s), -(-self.height() // s), s, c, win.awake,
                           win.scene.rim if page.live and page.name != "mini" else 0)
        page.paint(self.paper)
        self.paper.close()
        self._update(self.front.record(lambda cr: self._page(cr, page.live)))
        extra = [(o.labels, o.images) if o else ([], []) for o in (before, self.paper)]
        if extra[0] != extra[1]:                # words in a font of the system, and pictures
            for labels, images in extra:
                for box in [tuple(v * s for v in x.box) for x in labels] + [x.box for x in images]:
                    self.update(QRect(*box))
        self._place()

    def _shape(self, cr):
        w, h = self.width(), self.height()
        pixel.stepped_rect(cr, 0, 0, w, h, self.s, steps=3 if min(w, h) >= 12 * self.s else 0)
        cr.clip()

    def _ground(self, cr, c):
        cr.save()
        self._shape(cr)
        cr.set_source_rgb(*c.ground)
        cr.paint()
        cr.restore()

    def _page(self, cr, live):
        cr.save()
        if not live:
            self._shape(cr)
        put(cr, self.paper.sheet)
        cr.restore()

    def _place(self):
        spots = {spot.key: spot for spot in self.paper.spots}
        for key, hot in self.hots.items():
            if key not in spots and not hot.isHidden():
                if hot.hasFocus():
                    self.setFocus()
                hot.hide()
        last = None
        for key, spot in spots.items():
            hot = self.hots.get(key)
            if hot is None:
                hot = self.hots[key] = Hot(self)
            hot.show_spot(spot, self.s)
            if last is not None and last.nextInFocusChain() is not hot:
                QWidget.setTabOrder(last, hot)
            last = hot
        if self.paper.field:
            self.line.show_field(self.paper.field, self.s)
        else:
            self.line.put_away()

    def forget(self):
        """Another page: its buttons can go once Qt is done with them."""
        for hot in self.hots.values():
            hot.hide()
            hot.deleteLater()
        self.hots = {}
        self.setFocus()                 # else the first button of the next page has it

    def paintEvent(self, e):
        if self.paper is None:
            return
        p = QPainter(self)
        for picture in (self.back, self.front):
            p.save()
            picture.paint(p, e.region())
            p.restore()
        for label in self.paper.labels:
            self._write(p, label)
        for image in self.paper.images:
            self._show(p, image)
        p.end()

    def _write(self, p, label):
        box = QRect(*(v * self.s for v in label.box))
        font = letters(box.height() * 0.8)
        p.setFont(font)
        p.setPen(colour(label.colour))
        text = QFontMetrics(font).elidedText(label.text, Qt.TextElideMode.ElideRight, box.width())
        p.drawText(box, ALIGN[label.align] | Qt.AlignmentFlag.AlignVCenter
                   | Qt.AlignmentFlag.AlignAbsolute, text)

    def _show(self, p, image):
        n = next((n for n in (1, 2, 4) if n >= self.devicePixelRatioF()), 4)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QRect(*image.box), QPixmap(asset("google", f"{image.name}-{n}x.png")))

    # ── what the user does ──
    def run(self, what, keep=True):
        """Do what a click asks for. keep: what was being typed counts first."""
        if keep:
            self.commit()
        what()
        self.win.refresh()

    def commit(self):
        """What is typed counts, if it is of the kind that another click finishes."""
        field = self.line.field
        if field and field.keep and not self.line.isHidden() and self.line.text() != field.text:
            field.run(self.line.text())

    def keyPressEvent(self, e):
        name = KEYS.get(e.key())
        if e.isAutoRepeat() and name not in ("up", "down"):
            name = None                         # a key that is held is one press
        if name and self.win.page.key(name):
            self.win.refresh()
        else:
            super().keyPressEvent(e)

    def wheelEvent(self, e):
        # Two rows for a click of the wheel. A touchpad sends many small turns: they add up.
        self._turned -= e.angleDelta().y()
        rows = int(self._turned / 60)
        self._turned -= rows * 60
        if rows and self.win.page.scroll(rows):
            self.win.refresh()

    def enterEvent(self, _e):
        self.win.scene.noticed()        # the scene rests while nobody looks
        self.win.frames.wake()
        self.win.set_awake(True)

    def leaveEvent(self, _e):
        self.win.set_awake(False)

    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        self.setFocus()
        at, slider = e.position() / self.s, self.paper.slider
        if slider and QRect(*slider.box).contains(at.toPoint()):
            self._slide = slider
            self.commit()
            if slider.grab(at.y(), True):
                self.win.refresh()
            return
        handle = self.window().windowHandle()
        # In the small window the system's move would swallow the double click.
        if self.win.page.name == "mini" or handle is None or not handle.startSystemMove():
            self._grab = e.globalPosition().toPoint() - self.window().pos()

    def mouseMoveEvent(self, e):
        if self._slide:
            if self._slide.grab(e.position().y() / self.s, False):
                self.win.refresh()
            return
        if self._grab is None:
            return
        to = e.globalPosition().toPoint() - self._grab
        if (to - self.window().pos()).manhattanLength() > 3:
            self.window().move(to)

    def mouseReleaseEvent(self, _e):
        self._grab = self._slide = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.win.page.name == "mini":
            self._grab = None
            self.win.mini(False)

    def event(self, e):
        if e.type() == QEvent.Type.DevicePixelRatioChange:
            self.update()
        return super().event(e)
