"""Pixel-art helpers for every theme. No GTK, no Qt.

A 5×7 bitmap font, stepped "pixel" shapes, dune silhouettes, the sandworm's
flight path, and the checkbox and progress ring both UIs draw. Everything
snaps to a grid of `s`-sized pixels. Drawing goes through the calls in
scenes.DRAW_CALLS only: a cairo context in GTK, day/qt/painter.py in Qt.
"""
import math
import unicodedata

# 5×7 glyphs, '#' = lit pixel.
_GLYPHS = """
A .###. #...# #...# ##### #...# #...# #...#
B ####. #...# #...# ####. #...# #...# ####.
C .###. #...# #.... #.... #.... #...# .###.
D ####. #...# #...# #...# #...# #...# ####.
E ##### #.... #.... ####. #.... #.... #####
F ##### #.... #.... ####. #.... #.... #....
G .###. #...# #.... #.### #...# #...# .####
H #...# #...# #...# ##### #...# #...# #...#
I .###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.
J ..### ...#. ...#. ...#. ...#. #..#. .##..
K #...# #..#. #.#.. ##... #.#.. #..#. #...#
L #.... #.... #.... #.... #.... #.... #####
M #...# ##.## #.#.# #.#.# #...# #...# #...#
N #...# #...# ##..# #.#.# #..## #...# #...#
O .###. #...# #...# #...# #...# #...# .###.
P ####. #...# #...# ####. #.... #.... #....
Q .###. #...# #...# #...# #.#.# #..#. .##.#
R ####. #...# #...# ####. #.#.. #..#. #...#
S .#### #.... #.... .###. ....# ....# ####.
T ##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..
U #...# #...# #...# #...# #...# #...# .###.
V #...# #...# #...# #...# #...# .#.#. ..#..
W #...# #...# #...# #.#.# #.#.# #.#.# .#.#.
X #...# #...# .#.#. ..#.. .#.#. #...# #...#
Y #...# #...# .#.#. ..#.. ..#.. ..#.. ..#..
Z ##### ....# ...#. ..#.. .#... #.... #####
0 .###. #...# #..## #.#.# ##..# #...# .###.
1 ..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.
2 .###. #...# ....# ...#. ..#.. .#... #####
3 ####. ....# ....# .###. ....# ....# ####.
4 ...#. ..##. .#.#. #..#. ##### ...#. ...#.
5 ##### #.... ####. ....# ....# #...# .###.
6 ..##. .#... #.... ####. #...# #...# .###.
7 ##### ....# ...#. ..#.. .#... .#... .#...
8 .###. #...# #...# .###. #...# #...# .###.
9 .###. #...# #...# .#### ....# ...#. .##..
/ ....# ....# ...#. ..#.. .#... #.... #....
- ..... ..... ..... .###. ..... ..... .....
: ..... ..#.. ..#.. ..... ..#.. ..#.. .....
! ..#.. ..#.. ..#.. ..#.. ..#.. ..... ..#..
. ..... ..... ..... ..... ..... ..... ..#..
? .###. #...# ....# ...#. ..#.. ..... ..#..
< ...#. ..#.. .#... #.... .#... ..#.. ...#.
> .#... ..#.. ...#. ....# ...#. ..#.. .#...
+ ..... ..#.. ..#.. ##### ..#.. ..#.. .....
' ..#.. ..#.. .#... ..... ..... ..... .....
" .#.#. .#.#. ..... ..... ..... ..... .....
, ..... ..... ..... ..... ..... ..#.. .#...
; ..... ..#.. ..... ..... ..... ..#.. .#...
( ...#. ..#.. .#... .#... .#... ..#.. ...#.
) .#... ..#.. ...#. ...#. ...#. ..#.. .#...
[ .###. .#... .#... .#... .#... .#... .###.
] .###. ...#. ...#. ...#. ...#. ...#. .###.
% ##..# ##..# ...#. ..#.. .#... #..## #..##
& .##.. #..#. #.#.. .#... #.#.# #..#. .##.#
= ..... ..... ##### ..... ##### ..... .....
_ ..... ..... ..... ..... ..... ..... #####
* ..... #.#.# .###. ##### .###. #.#.# .....
# .#.#. .#.#. ##### .#.#. ##### .#.#. .#.#.
@ .###. #...# #.### #.#.# #.### #.... .###.
¿ ..#.. ..... ..#.. .#... #.... #...# .###.
¡ ..#.. ..... ..#.. ..#.. ..#.. ..#.. ..#..
€ ..### .#... ####. .#... ####. .#... ..###
Ł .#... .#... .#.#. .##.. ##... .#... .####
ẞ .###. #...# #..#. #.##. #...# #...# #.##.
Œ .#### #.#.. #.#.. #.##. #.#.. #.#.. .####
Æ .#### #.#.. #.#.. ####. #.#.. #.#.. #.###
"""

# Letters that carry a mark are five rows high, so letter and mark fit into 5×7.
_LOW = """
A .###. #...# ##### #...# #...#
C .#### #.... #.... #.... .####
E ##### #.... ####. #.... #####
G .#### #.... #..## #...# .####
I .###. ..#.. ..#.. ..#.. .###.
N #...# ##..# #.#.# #..## #...#
O .###. #...# #...# #...# .###.
S .#### #.... .###. ....# ####.
U #...# #...# #...# #...# .###.
Y #...# .#.#. ..#.. ..#.. ..#..
Z ##### ...#. ..#.. .#... #####
"""
# (rows above the letter, rows below it, the letters)
_MARKS = (
    ("...#. ..#..", "", "A Á C Ć E É I Í N Ń O Ó S Ś U Ú Y Ý Z Ź"),
    (".#... ..#..", "", "A À E È I Ì O Ò U Ù"),
    ("..#.. .#.#.", "", "A Â E Ê I Î O Ô U Û"),
    (".#.#. .....", "", "A Ä E Ë I Ï O Ö U Ü Y Ÿ"),
    (".##.# #.##.", "", "A Ã N Ñ O Õ"),
    ("..#.. .....", "", "I İ Z Ż"),
    (".#.#. ..#..", "", "G Ğ"),
    ("", "..#.. .##..", "C Ç S Ş"),
    ("", "...#. ...##", "A Ą E Ę"),
)

FONT = {" ": ["....."] * 7}
for _line in _GLYPHS.strip().splitlines():
    _ch, *_rows = _line.split()
    FONT[_ch] = _rows
_low = {line.split()[0]: line.split()[1:] for line in _LOW.strip().splitlines()}
for _above, _under, _pairs in _MARKS:
    _pairs = _pairs.split()
    for _base, _ch in zip(_pairs[::2], _pairs[1::2]):
        FONT[_ch] = _above.split() + _low[_base] + _under.split()

UNKNOWN = "\N{REPLACEMENT CHARACTER}"     # a letter the font does not have: an empty box
FONT[UNKNOWN] = ["#####"] + ["#...#"] * 5 + ["#####"]

GLYPH_W, GLYPH_H, ADVANCE = 5, 7, 6

# Signs that phones and word processors put in, drawn as their plain cousins. ß would
# become SS in capitals.
_PLAIN = str.maketrans({"ß": "ẞ", "’": "'", "‘": "'", "“": '"', "”": '"', "„": '"', "«": '"',
                        "»": '"', "–": "-", "—": "-", "−": "-", "·": "."})


def normalize(text):
    """The text in the letters of the font: capitals, with the accents of French, Spanish,
    German, Portuguese, Turkish and Polish. An accent the font lacks is left out (Č is C);
    a letter it lacks (日, Arabic, an emoji) becomes UNKNOWN."""
    out = []
    text = "" if text is None else str(text)
    for ch in unicodedata.normalize("NFC", text).translate(_PLAIN).upper():
        if ch in FONT:
            out.append(ch)
        elif unicodedata.category(ch) in ("Mn", "Me", "Cf"):    # marks and joiners alone
            continue
        elif ch.isspace():
            out.append(" ")
        else:
            plain = [c for c in unicodedata.normalize("NFKD", ch).upper() if c in FONT]
            out += plain or [UNKNOWN]
    return "".join(out)


def text_size(text, s):
    n = len(normalize(text))
    return (max(0, n * ADVANCE - 1) * s, GLYPH_H * s)


def text_cells(text):
    """[(col, row)] of lit pixels, in font units."""
    cells = []
    for i, ch in enumerate(normalize(text)):
        for r, row in enumerate(FONT[ch]):
            for c, bit in enumerate(row):
                if bit == "#":
                    cells.append((i * ADVANCE + c, r))
    return cells


def runs(cells):
    """[(col, row, width)]: neighbouring cells of a row joined, so there is less to paint."""
    out = []
    for c, r in sorted(cells, key=lambda cell: (cell[1], cell[0])):
        if out and out[-1][1] == r and out[-1][0] + out[-1][2] == c:
            out[-1] = (out[-1][0], r, out[-1][2] + 1)
        else:
            out.append((c, r, 1))
    return out


def draw_text(cr, text, x, y, s, rgba, shadow=None):
    lit = runs(text_cells(text))
    if shadow:
        cr.set_source_rgba(*shadow)
        for c, r, n in lit:
            cr.rectangle(x + c * s + s, y + r * s + s, n * s, s)
        cr.fill()
    cr.set_source_rgba(*rgba)
    for c, r, n in lit:
        cr.rectangle(x + c * s, y + r * s, n * s, s)
    cr.fill()


def snap(v, s):
    return math.floor(v / s) * s


def disc_cells(cx, cy, r, s):
    """Grid cells (top-left corners) covering a filled circle."""
    cells = []
    x0, x1 = snap(cx - r, s), snap(cx + r, s)
    y0, y1 = snap(cy - r, s), snap(cy + r, s)
    y = y0
    while y <= y1:
        x = x0
        while x <= x1:
            if (x + s / 2 - cx) ** 2 + (y + s / 2 - cy) ** 2 <= r * r:
                cells.append((x, y))
            x += s
        y += s
    return cells


def disc(cr, cx, cy, r, s):
    """The cells of disc_cells(), one rectangle a row (a disc has no gaps)."""
    rows = {}
    for x, y in disc_cells(cx, cy, r, s):       # left to right
        rows[y] = (rows[y][0] if y in rows else x, x + s)
    for y, (x0, x1) in rows.items():
        cr.rectangle(x0, y, x1 - x0, s)


def stepped_rect(cr, x, y, w, h, s, steps=3):
    """A rectangle whose corners are cut into a pixel staircase."""
    cr.rectangle(x, y + steps * s, w, h - 2 * steps * s)
    for i in range(steps):
        inset = (steps - i) * s
        cr.rectangle(x + inset, y + i * s, w - 2 * inset, s)
        cr.rectangle(x + inset, y + h - (i + 1) * s, w - 2 * inset, s)


def stepped_outline(W, H, s, steps=3):
    """1-px border following the stepped card shape: [(x, y, w, h)]."""
    out = [(steps * s, 0, W - 2 * steps * s, 1), (steps * s, H - 1, W - 2 * steps * s, 1),
           (0, steps * s, 1, H - 2 * steps * s), (W - 1, steps * s, 1, H - 2 * steps * s)]
    for i in range(steps):
        x = (steps - i) * s                     # inner edge of the stair at band i
        ytop, ybot = i * s, H - (i + 1) * s
        out += [(x, ytop, 1, s), (W - x - 1, ytop, 1, s),
                (x, ybot, 1, s), (W - x - 1, ybot, 1, s)]
        if i > 0:
            out += [(x, ytop, s, 1), (W - x - s, ytop, s, 1),
                    (x, ybot + s - 1, s, 1), (W - x - s, ybot + s - 1, s, 1)]
    out += [(0, steps * s, s, 1), (W - s, steps * s, s, 1),
            (0, H - steps * s - 1, s, 1), (W - s, H - steps * s - 1, s, 1)]
    return out


def dune_line(xs, t, base, amp, seed=0.0):
    """Heights of a rolling dune line at each x (pixels), drifting slowly with time t."""
    sin, drift, out = math.sin, t * 0.05, []
    for x in xs:
        u = x / 52.0 + drift + seed
        out.append(base - amp * (0.55 * sin(u) + 0.30 * sin(u * 2.3 + 1.7 + seed)
                                 + 0.15 * sin(u * 5.1 + 0.4)))
    return out


def dune_y(x, t, base, amp, seed=0.0):
    """The height at one x."""
    return dune_line((x,), t, base, amp, seed)[0]


def dune_steps(W, s, t, base, amp, seed=0.0):
    """A dune line across W pixels as [(x, y, width)]: neighbours of one height joined."""
    steps, x0, last = [], 0, None
    xs = range(0, W + s, s)
    for x, y in zip(xs, dune_line(xs, t, base, amp, seed)):
        y = math.floor(y / s)
        if y != last:
            if last is not None:
                steps.append((x0, last * s, x - x0))
            x0, last = x, y
    steps.append((x0, last * s, xs[-1] + s - x0))
    return steps


def worm_segments(u_head, x0, x1, base, height, radius, n=16, spacing=0.034):
    """Body of a breaching sandworm as [(x, y, r)], tail first.

    u_head runs 0 → 1 + n*spacing: the head leaves the sand at x0, arcs up
    `height` pixels and dives back at x1; the tail follows the same arc.
    Segments still under the sand (outside 0..1) are left out.
    """
    segs = []
    for i in range(n - 1, -1, -1):
        u = u_head - i * spacing
        if not 0.0 <= u <= 1.0:
            continue
        x = x0 + (x1 - x0) * u
        y = base - height * 4 * u * (1 - u)
        r = radius * (1.0 - 0.55 * i / max(1, n - 1))
        segs.append((x, y, r))
    return segs


def ring_blocks(cx, cy, r, count):
    """Centres of `count` blocks spaced round a circle, starting at 12 o'clock."""
    return [(cx + r * math.sin(2 * math.pi * i / count),
             cy - r * math.cos(2 * math.pi * i / count)) for i in range(count)]


def draw_check(cr, W, H, color, done, hover, ground, s=2):
    """The pixel checkbox in a W×H box: an 8×8 frame, filled with a tick when done.

    color: the priority's colour; hover: tint an open box; ground: the tick's colour.
    """
    n = 8                                   # box is 8×8 pixels
    x0, y0 = (W - n * s) // 2, (H - n * s) // 2
    cr.set_source_rgba(*color, 1)
    if done:
        stepped_rect(cr, x0, y0, n * s, n * s, s, steps=1)
        cr.fill()
        cr.set_source_rgba(*ground, 1)
        for c, r in ((1, 4), (2, 5), (3, 6), (4, 5), (5, 4), (6, 3), (6, 2)):
            cr.rectangle(x0 + c * s, y0 + (r - 1) * s, s, s)
        cr.fill()
    else:
        for i in range(1, n - 1):
            for (c, r) in ((i, 0), (i, n - 1), (0, i), (n - 1, i)):
                cr.rectangle(x0 + c * s, y0 + r * s, s, s)
        cr.fill()
        if hover:
            cr.set_source_rgba(*color, 0.35)
            cr.rectangle(x0 + 2 * s, y0 + 2 * s, (n - 4) * s, (n - 4) * s)
            cr.fill()


def draw_ring(cr, W, H, v, flash, text, px, color, track, track_alpha, text_color):
    """The progress ring in a W×H box: blocks lit up to v (0..1), the text in the middle.

    flash (0..1) makes the lit blocks glow (the end of the day); px is the art
    pixel size. Small rings (under 30 px, the history list) use fewer, smaller
    blocks and no text.
    """
    s = 2 if W < 30 else px
    count = 12 if W < 30 else 20
    r = min(W, H) / 2 - s * 1.5
    blocks = ring_blocks(W / 2, H / 2, r, count)
    lit = round(v * count)
    for i, (bx, by) in enumerate(blocks):
        on = i < lit
        if on:
            glow = 0.25 + 0.75 * flash
            cr.set_source_rgba(*color, 1)
            cr.rectangle(snap(bx - s, 1), snap(by - s, 1), 2 * s, 2 * s)
            cr.fill()
            if flash > 0:
                cr.set_source_rgba(1, 0.9, 0.6, glow * 0.6)
                cr.rectangle(snap(bx - s, 1), snap(by - s, 1), s, s)
                cr.fill()
        else:
            cr.set_source_rgba(*track, track_alpha + 0.08)
            cr.rectangle(snap(bx - s, 1), snap(by - s, 1), 2 * s, 2 * s)
            cr.fill()
    if text and W >= 30:
        tw, th = text_size(text, 2)
        draw_text(cr, text, round((W - tw) / 2), round((H - th) / 2), 2, (*text_color, 1))
