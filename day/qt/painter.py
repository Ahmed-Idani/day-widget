"""QPainter as a drawing context for the pixel art (scenes, pixel.py).

The scenes and pixel.py draw through a few cairo-style calls only, the ones in
scenes.DRAW_CALLS. `PainterCanvas(qpainter)` offers exactly those:

    rectangle, fill, clip, paint, save, restore, set_source_rgb, set_source_rgba

Anything else raises AttributeError, so a scene that starts using another call
fails loudly instead of drawing something different. tests/test_qt_painter.py
draws every scene through cairo and through this and compares the pixels.

Antialiasing stays off: the art is whole pixels. As in cairo, the rectangles
of one fill are joined (winding rule), so where they overlap a translucent
colour is not applied twice.
"""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath


def _unit(v):
    return min(1.0, max(0.0, float(v)))


class PainterCanvas:
    def __init__(self, painter):
        self.painter = painter
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(Qt.PenStyle.NoPen)
        self.color = QColor.fromRgbF(0, 0, 0, 1)
        self.path = self._new_path()
        self._saved = []

    @staticmethod
    def _new_path():
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.WindingFill)
        return path

    # colour and state
    def set_source_rgb(self, r, g, b):
        self.color = QColor.fromRgbF(_unit(r), _unit(g), _unit(b), 1.0)

    def set_source_rgba(self, r, g, b, a):
        self.color = QColor.fromRgbF(_unit(r), _unit(g), _unit(b), _unit(a))

    def save(self):
        self.painter.save()              # clip and transform
        self._saved.append(QColor(self.color))

    def restore(self):
        self.painter.restore()
        self.color = self._saved.pop()

    # path and painting
    def rectangle(self, x, y, w, h):
        self.path.addRect(QRectF(x, y, w, h))

    def fill(self):
        self.painter.fillPath(self.path, self.color)
        self.path = self._new_path()

    def clip(self):
        self.painter.setClipPath(self.path, Qt.ClipOperation.IntersectClip)
        self.path = self._new_path()

    def paint(self):
        """Fill everything inside the current clip."""
        inverse, _ok = self.painter.worldTransform().inverted()
        self.painter.fillRect(inverse.mapRect(QRectF(self.painter.window())), self.color)
