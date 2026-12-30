"""QPainter as a drawing context for the pixel art (scenes, src/parasang/art/pixel.py).

The scenes and src/parasang/art/pixel.py draw through a few cairo-style calls only, the ones in
scenes.DRAW_CALLS. `PainterCanvas(qpainter)` offers exactly those:

    rectangle, fill, clip, paint, save, restore, set_source_rgb, set_source_rgba

Anything else raises AttributeError, so a scene that starts using another call
fails loudly instead of drawing something different. tests/test_qt_painter.py
draws every scene through cairo and through this and compares the pixels.

Antialiasing stays off: the art is whole pixels. As in cairo, the rectangles
of one fill are joined (winding rule), so where they overlap a translucent
colour is not applied twice.
"""
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QRegion

from parasang.art.repaint import Recording, changed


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


class Picture:
    """Something drawn with the canvas calls, kept as steps to paint it (or a part
    of it) again without running the drawing code (see src/parasang/art/repaint.py).

    It holds the rectangles, no pixels.
    """

    def __init__(self):
        self.now = None                 # the Recording on screen; None: draw it anew

    def record(self, draw):
        """Run draw(cr). Returns the QRegion that changed, None for everything."""
        before, self.now = self.now, Recording()
        draw(self.now)
        rects = changed(before, self.now) if before is not None else None
        if rects is None:
            return None
        region = QRegion()
        whole = _whole_pixels(rects)
        for r in rects:
            region += QRect(*r) if whole else QRectF(*r).toAlignedRect()
        return region

    def paint(self, painter, region):
        """Paint what lies in the region; the painter is clipped to it already."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(Qt.PenStyle.NoPen)
        for step in self.now.steps:
            if step.kind == "fill":
                _fill(painter, step, region)
            elif step.kind == "paint":
                painter.fillRect(region.boundingRect(), _colour(step.colour))
            elif step.kind == "clip":
                painter.setClipPath(_path(step.rects), Qt.ClipOperation.IntersectClip)
            elif step.kind == "save":
                painter.save()
            else:
                painter.restore()


def _colour(c):
    if max(c) > 1 or min(c) < 0:
        c = map(_unit, c)
    return QColor.fromRgbF(*c)


def _fill(painter, step, region):
    solid = step.colour[3] >= 1
    if step.made is None or step.made[0] != solid:
        step.made = (solid, *_shape(step.rects, solid))
    _solid, shape, bounds = step.made
    if not region.intersects(bounds):
        return
    colour = _colour(step.colour)
    if isinstance(shape, list):
        painter.setBrush(colour)
        painter.drawRects(shape)
    else:
        painter.fillPath(shape, colour)


def _shape(rects, solid):
    """(what to paint, its bounds). Joining rectangles into a path is slow and only
    matters for a translucent colour, where an overlap must not be painted twice."""
    if solid and _whole_pixels(rects):
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        return [QRect(*r) for r in rects], QRect(x0, y0, x1 - x0, y1 - y0)
    path = _path(rects)
    return path, path.controlPointRect().toAlignedRect()


def _whole_pixels(rects):
    return isinstance(sum(map(sum, rects)), int)        # one float makes the sum a float


def _path(rects):
    path = PainterCanvas._new_path()
    for r in rects:
        path.addRect(QRectF(*r))
    return path
