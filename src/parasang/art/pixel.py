"""Pixel-art helpers for every theme. No UI imports.

A 5×7 bitmap font and stepped "pixel" shapes. Everything snaps to a grid of
`s`-sized pixels. Drawing goes through the calls in repaint.DRAW_CALLS only.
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
