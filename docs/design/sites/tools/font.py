"""Day's 5x7 pixel letters (pixel.py) as a small web font of our own: art/day.woff.

    PYTHONPATH=<a folder with fontTools> python3 docs/design/sites/tools/font.py

One art pixel is a tenth of the font size: use 20px, 30px, 40px, and every pixel stays whole.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../.."))
import pixel  # noqa: E402
from fontTools.fontBuilder import FontBuilder  # noqa: E402
from fontTools.pens.ttGlyphPen import TTGlyphPen  # noqa: E402

MORE = {
    "'": ["..#..", "..#..", ".....", ".....", ".....", ".....", "....."],
    ",": [".....", ".....", ".....", ".....", ".....", "..#..", ".#..."],
    "%": ["##..#", "##..#", "...#.", "..#..", ".#...", "#..##", "#..##"],
    "&": [".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"],
    "(": ["...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."],
    ")": [".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."],
    "#": [".#.#.", ".#.#.", "#####", ".#.#.", "#####", ".#.#.", ".#.#."],
}
U = 100


def glyph(rows):
    pen = TTGlyphPen(None)
    for r, row in enumerate(rows):
        c = 0
        while c < len(row):
            if row[c] != "#":
                c += 1
                continue
            end = c
            while end < len(row) and row[end] == "#":
                end += 1
            x0, x1, y1 = c * U, end * U, (7 - r) * U
            pen.moveTo((x0, y1 - U))
            pen.lineTo((x0, y1))
            pen.lineTo((x1, y1))
            pen.lineTo((x1, y1 - U))
            pen.closePath()
            c = end
    return pen.glyph()


letters = {**pixel.FONT, **MORE}
names = {ch: f"u{ord(ch):04X}" for ch in letters}
cmap = {ord(ch): n for ch, n in names.items()}
cmap.update({ord(ch.lower()): n for ch, n in names.items() if ch.isalpha()})
cmap[0x2019] = names["'"]
# Thin letters stand closer, digits all take the same room
wide = {}
for ch in "I!.,:'()":
    rows = letters[ch]
    left = min(r.index("#") for r in rows if "#" in r)
    letters[ch] = [r[left:].ljust(5, ".") for r in rows]
    wide[names[ch]] = max(r.rfind("#") for r in letters[ch]) + 2
fb = FontBuilder(10 * U, isTTF=True)
fb.setupGlyphOrder([".notdef", *names.values()])
fb.setupCharacterMap(cmap)
fb.setupGlyf({".notdef": glyph(letters["?"]), **{names[c]: glyph(r) for c, r in letters.items()}})
fb.setupHorizontalMetrics({n: (wide.get(n, pixel.ADVANCE) * U, 0) for n in fb.font.getGlyphOrder()})
fb.setupHorizontalHeader(ascent=8 * U, descent=-2 * U)
fb.setupNameTable({"familyName": "Day Pixel", "styleName": "Regular"})
fb.setupOS2(sTypoAscender=8 * U, sTypoDescender=-2 * U, usWinAscent=8 * U, usWinDescent=2 * U)
fb.setupPost(keepGlyphNames=False)
fb.font.flavor = "woff"
out = os.path.join(HERE, "../art/day.woff")
fb.save(out)
print(os.path.getsize(out), "bytes")
