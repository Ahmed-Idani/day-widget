"""What changed between two frames of a scene. No Qt.

A scene draws its whole picture every frame, but in a calm frame only a few
stars, grains of sand and dune edges are different. Instead of painting, the UI
lets the scene draw into a Recording, which offers the calls in
scenes.DRAW_CALLS and only writes them down. `changed(before, after)` compares
two recordings and names the rectangles that differ, so the UI repaints those
and leaves the rest of the window, and the text on top of it, alone.

The scene knows nothing about this.
"""


# All that a scene may call to draw, from cairo's Context. A canvas has just these (src/parasang/qt/painter.py).
DRAW_CALLS = ("rectangle", "fill", "set_source_rgb", "set_source_rgba",
              "save", "restore", "paint", "clip")


class Step:
    """One drawing step: its kind ("fill", "clip", "paint", "save" or "restore"),
    its colour (r, g, b, a) and its rectangles [(x, y, w, h)]."""

    __slots__ = ("kind", "colour", "rects", "made")

    def __init__(self, kind, colour=None, rects=()):
        self.kind, self.colour, self.rects = kind, colour, rects
        self.made = None        # what the UI built from the rectangles, to use again


class Recording:
    """A drawing context (scenes.DRAW_CALLS) that writes the steps down."""

    def __init__(self):
        self.steps = []
        self._colour = (0, 0, 0, 1)
        self._saved = []
        self._rects = []

    def rectangle(self, x, y, w, h):
        self._rects.append((x, y, w, h))

    def again(self, keeper, steps):
        """Fill a list of (colour, rectangles) that never changes. The Steps are made once and stay
        with `keeper.kept`, so the next frame neither writes nor compares them again."""
        if keeper.kept is None:
            keeper.kept = [Step("fill", colour, rects) for colour, rects in steps if rects]
        self.steps += keeper.kept

    def set_source_rgb(self, r, g, b):
        self._colour = (r, g, b, 1)

    def set_source_rgba(self, r, g, b, a):
        self._colour = (r, g, b, a)

    def _add(self, kind, colour):
        self.steps.append(Step(kind, colour, self._rects))
        self._rects = []

    def fill(self):
        if self._rects:
            self._add("fill", self._colour)

    def clip(self):
        self._add("clip", None)

    def paint(self):
        self.steps.append(Step("paint", self._colour))

    def save(self):
        self._saved.append(self._colour)
        self.steps.append(Step("save"))

    def restore(self):
        self._colour = self._saved.pop()
        self.steps.append(Step("restore"))


def _pairs(a, b):
    """Can these two steps be compared rectangle by rectangle?"""
    if a is b:
        return True
    if a.kind != b.kind:
        return False
    if a.kind == "fill":
        return a.colour == b.colour or a.rects == b.rects
    return a.colour == b.colour and a.rects == b.rects


def _add(found, rects):
    """Add the rectangles of one step, as one box when they fill most of it: the
    hundreds of cells of a camel are one place on the card, drifting sand is not."""
    if len(rects) > 8:
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        box = (x1 - x0) * (y1 - y0)
        if sum(r[2] * r[3] for r in rects) * 3 > box:
            rects = [(x0, y0, x1 - x0, y1 - y0)]
    found.update(rects)


def changed(before, after):
    """A set of rectangles that covers every difference, or None: repaint it all.

    Steps are paired from the front and from the back; what is left in the
    middle (a camel that was not there before) changed as a whole. Outside the
    returned rectangles both recordings do the same steps in the same order, so
    those pixels cannot differ. Steps that kept their rectangles also keep what
    the UI made from them.
    """
    old, new = before.steps, after.steps
    most = min(len(old), len(new))
    front = 0
    while front < most and _pairs(old[front], new[front]):
        front += 1
    back = 0
    while back < most - front and _pairs(old[-1 - back], new[-1 - back]):
        back += 1
    rects = set()
    pairs = list(zip(old[:front], new[:front]))
    if back:
        pairs += zip(old[-back:], new[-back:])
    for a, b in pairs:
        if a is b:
            continue
        if a.rects == b.rects:
            b.made = a.made
            if a.colour != b.colour:
                _add(rects, b.rects)
        else:
            _add(rects, set(a.rects).symmetric_difference(b.rects))
    for step in old[front:len(old) - back] + new[front:len(new) - back]:
        if step.kind != "fill":         # another clip or background: anything may differ
            return None
        _add(rects, step.rects)
    return rects
