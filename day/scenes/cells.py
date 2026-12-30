"""Masks of art pixels, and turning them into rectangles. Standard library only.

A mask is a list of integers, one a row from the top; bit x of a row is the
cell in column x. So a whole row is shifted, joined or cut in one step, and a
picture of 40 000 cells is built in milliseconds without numpy.

Soft light is dithered: `soft()` turns values 0..1 into a few masks of cells,
in the 4×4 pattern old games used, so there are no smooth gradients.
"""
import math

_BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def _patterns():
    """[level][y % 4]: which of 4 neighbouring cells are lit at level 0..16."""
    return [[sum(1 << x for x in range(4) if row[x] < level) for row in _BAYER]
            for level in range(17)]


_PATTERN = _patterns()


def dither_row(value, y, width):
    """The cells lit in row y for a value 0..1 (0: none, 1: all of them)."""
    level = min(16, max(0, math.floor(value * 16 + 0.5)))
    if level in (0, 16):
        return (1 << width) - 1 if level else 0
    return _PATTERN[level][y % 4] * (((1 << (width + 3) // 4 * 4) - 1) // 15) & ((1 << width) - 1)


def span(x0, x1):
    """The bits of columns x0 (included) to x1 (not included)."""
    x0, x1 = max(0, int(x0)), max(0, int(x1))
    return (1 << x1) - (1 << x0) if x1 > x0 else 0


def blank(h):
    return [0] * h


def box(h, x, y, w, hh):
    bits = span(x, x + w)
    return [bits if y <= r < y + hh else 0 for r in range(h)]


def join(a, b):
    return [p | q for p, q in zip(a, b)]


def both(a, b):
    return [p & q for p, q in zip(a, b)]


def cut(a, b):
    """a without b."""
    return [p & ~q for p, q in zip(a, b)]


def move(m, dx, dy):
    h = len(m)
    if dy > 0:
        m = [0] * min(dy, h) + m[:max(0, h - dy)]
    elif dy < 0:
        m = m[-dy:] + [0] * min(-dy, h)
    return [r << dx for r in m] if dx >= 0 else [r >> -dx for r in m]


def grow(m, square=False):
    """One cell more on every side (with square=True also over the corners)."""
    wide = [r | r << 1 | r >> 1 for r in m]
    side = wide if square else m
    up, down = side[1:] + [0], [0] + side[:-1]
    return [a | b | c for a, b, c in zip(wide, up, down)]


def disc(h, cx, cy, r):
    out = blank(h)
    for y in range(max(0, math.floor(cy - r)), min(h, math.ceil(cy + r) + 1)):
        left = r * r - (y + 0.5 - cy) ** 2
        if left >= 0:
            half = math.sqrt(left)
            out[y] = span(math.ceil(cx - half - 0.5), math.floor(cx + half - 0.5) + 1)
    return out


def below(h, heights, bottom=None):
    """Everything from heights[x] downwards: the body of a dune."""
    start = {}
    for x, y in enumerate(heights):
        y = max(0, y)
        start[y] = start.get(y, 0) | 1 << x
    out, bits = [], 0
    for y in range(h):
        bits |= start.get(y, 0)
        out.append(bits if bottom is None or y < bottom else 0)
    return out


def soft(w, h, x0, y0, x1, y1, value, levels):
    """[mask of the cells with strength 1/levels, 2/levels, ...] for value(x, y) 0..1."""
    masks = [blank(h) for _ in range(levels)]
    for y in range(max(0, int(y0)), min(h, int(y1))):
        order = _BAYER[y % 4]
        for x in range(max(0, int(x0)), min(w, int(x1))):
            v = value(x, y)
            if v > 0:
                v = min(1.0, v) * levels
                n = int(v)
                n += (v - n) * 16 > order[x % 4] + 0.5
                if n:
                    masks[min(n, levels) - 1][y] |= 1 << x
    return masks


def rects(mask, w, hidden=None):
    """The mask as [(x, y, width, height)]; equal runs of neighbouring rows are joined.

    hidden: cells that something else covers later. They may be painted or not, and
    painting over them often joins many small runs into one."""
    out, open_, full = [], {}, (1 << w) - 1
    for y, row in enumerate(mask):
        row &= full
        seen = row & ~hidden[y] if hidden else row
        if seen:
            row = seen | hidden[y] & full if hidden else row
        still = {}
        while seen:
            low = row & -row
            carried = row + low                     # the lowest run of ones flips over
            run = (carried ^ row) & row
            here = run & seen
            if here:
                x = (here & -here).bit_length() - 1
                still_at = (x, here.bit_length() - x)
                still[still_at] = open_.pop(still_at, y)
                seen &= ~run
            row &= carried
        for (x, n), y0 in open_.items():
            out.append((x, y0, n, y - y0))
        open_ = still
    for (x, n), y0 in open_.items():
        out.append((x, y0, n, len(mask) - y0))
    return out


class Sheet:
    """Coloured masks, one on top of the other. close() makes the rectangles of them,
    without the cells that nobody sees, so there is less to paint in every frame."""

    def __init__(self, w, h, s):
        self.w, self.h, self.s = w, h, s
        self.steps = []             # [((r, g, b, a), rectangles in screen pixels)]
        self.cover = [0] * h        # what is hidden behind this sheet
        self.kept = None            # what a Recording made of the steps
        self._layers = []           # until close(): [(colour, mask, None) or (colour, None, cells)]

    def cells(self, found, colour, a=1.0):
        """Paint rectangles given in cells."""
        colour = (*colour, min(1.0, a))
        if self._layers and self._layers[-1][0] == colour and self._layers[-1][1] is None:
            self._layers[-1][2].extend(found)
        elif a > 0:
            self._layers.append((colour, None, list(found)))

    def rect(self, x, y, w, h, colour, a=1.0):
        self.cells(((x, y, w, h),), colour, a)

    def mask(self, m, colour, a=1.0):
        if a > 0:
            self._layers.append(((*colour, min(1.0, a)), m, None))

    def light(self, masks, colour, a=1.0):
        """The masks of soft(), each a bit stronger than the one before."""
        for i, m in enumerate(masks):
            self.mask(m, colour, a * (i + 1) / len(masks))

    def close(self, behind=None):
        """Work out the steps. behind: the cover of a sheet that is painted on top of this one."""
        hidden = behind or self.cover
        for colour, m, found in reversed(self._layers):
            if m is not None:
                solid = colour[3] >= 1          # a translucent colour must not cover more
                found = rects(m, self.w, hidden) if solid else rects(cut(m, hidden), self.w)
                if solid:
                    hidden = join(hidden, m)
            done = self._on_screen(found)
            if done:
                self.steps.append((colour, done))
        self.steps.reverse()
        self.cover, self._layers = hidden, []
        return self

    def _on_screen(self, found):
        """In screen pixels; what lies outside the sheet is left out."""
        s, wide, high, out = self.s, self.w, self.h, []
        for x, y, w, h in found:
            if x < 0 or y < 0 or x + w > wide or y + h > high:
                x0, y0 = max(0, x), max(0, y)
                w, h = min(wide, x + w) - x0, min(high, y + h) - y0
                if w <= 0 or h <= 0:
                    continue
                x, y = x0, y0
            out.append((x * s, y * s, w * s, h * s))
        return out


def halo(m, w, value, rings, levels):
    """Light around a mask, like soft(): value(d) is its strength d cells away."""
    masks = [blank(len(m)) for _ in range(levels)]
    full, seen, top = (1 << w) - 1, m, len(m)
    lines = [y for y in range(top) if m[y]]
    if not lines:
        return masks
    y0, y1 = max(0, lines[0] - rings), min(top, lines[-1] + rings + 1)
    seen = m[y0:y1]
    for d in range(1, rings + 1):
        wider = grow(seen, square=d % 2 == 0)       # an eight-sided circle
        v = min(1.0, value(d)) * levels
        n = int(v)
        for i, (new, old) in enumerate(zip(wider, seen)):
            ring = new & ~old & full
            if ring:
                more = dither_row(v - n, y0 + i, w)
                if n < levels:
                    masks[n][y0 + i] |= ring & more
                if n:
                    masks[n - 1][y0 + i] |= ring & ~more if n < levels else ring
        seen = wider
    return masks
