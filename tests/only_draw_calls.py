"""A canvas for the tests of the scenes."""
from parasang.art.repaint import DRAW_CALLS


class OnlyDrawCalls:
    """A drawing context with nothing but DRAW_CALLS: anything else fails."""

    def __init__(self):
        self.calls = []
        self.depth = 0

    def __getattr__(self, name):
        raise AssertionError(f"scenes may not call cr.{name}(); allowed: {DRAW_CALLS}")

    def _record(self, name, *args):
        assert all(isinstance(a, (int, float)) for a in args), (name, args)
        self.calls.append(name)

    def rectangle(self, x, y, w, h):
        self._record("rectangle", x, y, w, h)

    def fill(self):
        self._record("fill")

    def set_source_rgb(self, r, g, b):
        self._record("set_source_rgb", r, g, b)

    def set_source_rgba(self, r, g, b, a):
        self._record("set_source_rgba", r, g, b, a)

    def save(self):
        self.depth += 1
        self._record("save")

    def restore(self):
        assert self.depth > 0, "restore() without save()"
        self.depth -= 1
        self._record("restore")

    def paint(self):
        self._record("paint")

    def clip(self):
        self._record("clip")
