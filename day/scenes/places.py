"""A small landmark for each of the 20 places on the road (docs/design/story.md).

Each one is at most WIDE × TALL art pixels and stands on the road where the
caravan is going. One idea per place, big enough to know it at once. No UI imports.
"""
from day.scenes.cells import disc, join
from day.scenes.figures import SITTER, camel, palette, rows, sprite
from day.scenes.hours import FIRE, GLOW, lit, mix, rgb

WIDE, TALL = 30, 26

_SALT, _SALT_SHADE = rgb("F4F0F6"), rgb("B4B0CC")
_WOOD, _DARK = rgb("8A5A34"), rgb("2A1614")
_LEAF, _LEAF_SHADE = rgb("5C9A50"), rgb("34683E")
_WATER, _SHINE = rgb("3C86A0"), rgb("BFEFF0")
_RED, _GOLD, _BREAD = rgb("C8482C"), rgb("F0C050"), rgb("DCA05A")
_STONE, _STONE_SHADE = rgb("A89C94"), rgb("6C625E")
_BARK, _BARK_SHADE = rgb("9A7458"), rgb("664838")
_LAMP = rgb("FFE9A8")


class _Pen:
    """Draws with x from the landmark's left edge and y upwards from the ground."""

    def __init__(self, sheet, c, x, ground):
        self.sheet, self.c, self.x, self.ground = sheet, c, x, ground

    def bar(self, x, y, w, h, colour, light=False):
        """light: it shines by itself and keeps its colour at night."""
        self.sheet.rect(self.x + x, self.ground - y - h + 1, w, h,
                        colour if light else lit(self.c, colour))

    def bars(self, colour, *them, light=False):
        self.sheet.cells([(self.x + x, self.ground - y - h + 1, w, h) for x, y, w, h in them],
                         colour if light else lit(self.c, colour))

    def discs(self, colour, *them):
        m = [0] * self.sheet.h
        for x, y, r in them:
            m = join(m, disc(self.sheet.h, self.x + x, self.ground - y, r))
        self.sheet.mask(m, lit(self.c, colour))

    def art(self, text, x, y, colours, flip=False):
        """Rows of letters, the lowest row y above the ground."""
        lines = rows(text) if isinstance(text, str) else text
        sprite(self.sheet, lines, self.x + x, self.ground - y - len(lines) + 1,
               {k: lit(self.c, v) for k, v in colours.items()}, flip=flip)

    def house(self, x, w, h, wall=None, side=None, edge=None, teeth=True):
        c = self.c
        wall, side, edge = wall or c.wall, side or c.side, edge or c.edge
        put = self.sheet.rect
        top = self.ground - h + 1
        put(self.x + x, top, w, h, wall)
        put(self.x + x + w - max(1, w // 5), top, max(1, w // 5), h, side)
        put(self.x + x, top, w, 1, edge, 0.7)
        if teeth:
            self.sheet.cells([(self.x + x + i, top - 1, 2, 1) for i in range(0, w - 1, 3)], wall)

    def palm(self, x, h):
        self.bars(_BARK_SHADE, *((x + (i > h * 0.6), i, 2, 1) for i in range(h)))
        self.bars(_LEAF, (x - 5, h, 5, 1), (x + 2, h, 6, 1), (x - 3, h + 1, 9, 1),
                  (x - 6, h - 2, 2, 2), (x + 7, h - 2, 2, 2), (x - 1, h + 2, 4, 1))
        self.bars(_LEAF_SHADE, (x - 2, h - 2, 1, 2), (x + 4, h - 2, 1, 2), (x, h, 2, 1))


_MAN = {"c": rgb("8A4A3A"), "d": rgb("54282A"), "t": rgb("FFF0D8"), "f": rgb("7A4A30"),
        "s": _WOOD}


def sijilmasa(p):
    """The last town: a gate between two towers, and palms."""
    p.palm(3, 13)
    p.house(21, 8, 18)
    p.house(15, 7, 14)
    p.house(8, 8, 22)
    p.bars(_DARK, (16, 0, 5, 8), (17, 8, 3, 1), (11, 9, 2, 3), (11, 15, 2, 3), (25, 11, 1, 2))
    p.bars(_LAMP, (17, 0, 3, 6), (11, 15, 1, 2), (11, 9, 1, 2), (25, 11, 1, 1), light=True)
    p.bars(_WOOD, (24, 18, 1, 7))
    p.bars(_RED, (25, 22, 4, 3))


def open_sand(p):
    """A hill of sand, and the wind that takes it away."""
    c = p.c
    lit_side, shade = c.dune[0]
    for i in range(20):
        back, front = 1 + int(i * 0.75), 25 - int(i * 0.42)
        crest = 21 - int(i * 0.25) - (i % 7 > 3)
        p.sheet.rect(p.x + back, p.ground - i, crest - back, 1, mix(lit_side, c.rim, 0.25))
        p.sheet.rect(p.x + crest, p.ground - i, front - crest + 1, 1, mix(shade, c.shadow, 0.25))
    p.sheet.cells([(p.x + a, p.ground - b, w, 1) for a, b, w in
                   ((16, 20, 5), (19, 21, 3), (23, 20, 4), (21, 18, 3), (26, 18, 4), (24, 22, 3),
                    (22, 15, 2), (28, 21, 2), (26, 14, 3))], c.rim)


def taghaza(p):
    """Houses and a mosque of white salt, roofs of camel skin."""
    def salt(x, w, h):
        p.bar(x, 0, w, h, _SALT)
        p.bars(_SALT_SHADE, (x + w - 2, 0, 2, h),
               *((x + i, y, 1, 1) for y in range(2, h, 3) for i in range(y % 2 * 2, w - 2, 4)))
    salt(20, 6, 22)
    p.bars(_SALT, (19, 21, 8, 1), (21, 22, 4, 2), (22, 24, 2, 1))
    p.bars(_DARK, (22, 16, 2, 3))
    salt(1, 11, 9)
    salt(11, 11, 12)
    p.bars(rgb("A0683C"), (0, 9, 13, 2), (2, 11, 9, 1), (10, 12, 13, 2), (12, 14, 9, 1))
    p.bars(rgb("6E4026"), (4, 9, 2, 2), (9, 9, 2, 1), (14, 12, 3, 2), (19, 12, 2, 1))
    p.bars(_DARK, (4, 0, 4, 6), (15, 0, 4, 7))


def salt_mine(p):
    """Slabs of salt, a pick, and the way down."""
    p.bars(_STONE_SHADE, (0, 0, 15, 5), (1, 5, 13, 4), (3, 9, 9, 3))
    p.bars(_STONE, (0, 0, 2, 4), (1, 4, 2, 4), (3, 9, 6, 1), (3, 10, 1, 2))
    p.bars(_DARK, (4, 0, 8, 6), (5, 6, 6, 2))
    p.bars(_WOOD, (3, 0, 1, 8), (12, 0, 1, 8), (3, 8, 10, 1))
    for x, y in ((16, 0), (17, 4), (16, 8)):
        p.bar(x, y, 12, 4, _SALT)
        p.bars(_SALT_SHADE, (x, y, 12, 1), (x + 10, y, 2, 4), (x + 5, y + 1, 1, 3))
    p.bars(_WOOD, *((19 + i, 12 + i, 2, 1) for i in range(8)))
    p.bars(_STONE, (22, 20, 7, 1), (28, 18, 1, 2), (20, 19, 3, 1), (29, 16, 1, 2))


def rain_pools(p):
    """A cloud in the desert, and water on the ground."""
    p.discs(rgb("C4CCE0"), (9, 20, 4), (15, 21, 5), (21, 20, 4))
    p.bars(rgb("C4CCE0"), (6, 16, 19, 3))
    p.bars(rgb("8890B4"), (6, 16, 19, 1), (12, 17, 4, 1))
    p.bars(_SHINE, *((x, y, 1, 3) for x, y in ((8, 11), (12, 8), (16, 11), (20, 8), (23, 12),
                                             (10, 5), (18, 5))))
    p.bars(_WATER, (2, 0, 26, 2), (4, 2, 22, 1))
    p.bars(_SHINE, (7, 2, 7, 1), (17, 1, 6, 1), (4, 0, 4, 1))
    p.bars(_LEAF, (1, 0, 1, 6), (3, 1, 1, 4), (0, 3, 1, 3), (27, 1, 1, 6), (29, 0, 1, 5),
           (25, 2, 1, 3))


def lost_man(p):
    """A stick with a cloth in the wind, and footprints that stop coming back."""
    p.bars(_WOOD, (6, 0, 2, 21))
    p.bars(rgb("FFF0D8"), (8, 17, 5, 4), (13, 16, 4, 4), (17, 17, 4, 3), (21, 16, 3, 2))
    p.bars(rgb("C8A890"), (8, 17, 5, 1), (13, 16, 4, 1), (17, 17, 3, 1), (11, 19, 2, 1))
    p.sheet.cells([(p.x + a, p.ground - b, 2, 1) for a, b in
                   ((11, 1), (14, 3), (17, 2), (20, 4), (23, 4), (26, 6))], p.c.shadow)


def tisarahla(p):
    """The well: a ring of stones, a rope, a bucket."""
    p.bars(_STONE, (4, 0, 18, 7), (3, 6, 20, 2))
    p.bars(_STONE_SHADE, (4, 3, 18, 1), (8, 0, 1, 3), (15, 0, 1, 3), (11, 4, 1, 2), (19, 0, 3, 6),
           (5, 5, 1, 1))
    p.bars(_WOOD, (5, 7, 2, 15), (19, 7, 2, 15), (3, 21, 20, 2))
    p.bars(_BARK_SHADE, (10, 20, 6, 4), (12, 16, 1, 4))
    p.bars(_BREAD, (12, 11, 1, 9))
    p.bars(_WOOD, (10, 8, 5, 4))
    p.bars(_DARK, (10, 9, 5, 1))
    p.bars(_WATER, (10, 12, 5, 1))
    p.bars(rgb("7A4430"), (24, 0, 5, 5), (25, 5, 3, 2), (26, 7, 1, 2))      # a full waterskin
    p.bars(rgb("A8684A"), (24, 2, 1, 3), (25, 5, 1, 1))


def messenger(p):
    """One man on a camel, alone and in a hurry."""
    p.sheet.cells([(p.x + a, p.ground - b, w, 1) for a, b, w in
                   ((-3, 5, 4), (-5, 9, 5), (-2, 13, 4), (-4, 17, 3))], p.c.rim, 0.8)
    lines = [r.translate(str.maketrans("qQkK", "bbbb")) for r in camel(3)]
    look = dict(palette(p.c), b=mix(p.c.hide, rgb("A8785A"), 0.35),
                n=mix(p.c.hide, rgb("A8785A"), 0.35))
    sprite(p.sheet, lines, p.x + 1, p.ground - 19, look)
    p.art("""
...tt...
..tttt..
..ttff..
.tccc...
tcccccf.
.ccccc..
.ccccc..
.rrrrrr.
gggggggg
""", 8, 12, dict(_MAN, c=rgb("3E7A9A"), r=_RED, g=_GOLD))


def guide(p):
    """The guide who can hardly see looks up, and knows the way by a star."""
    p.bars(FIRE, (22, 21, 1, 5), (20, 23, 5, 1), (21, 22, 3, 3), light=True)
    art = """
......ttttt.....
.....ttttttt....
.....tttttt..c..
.....tkkkkf..f..
....tt.ffff.cc..
....t..ff..cc...
.....cccccccc...
....ccccccc.....
...cccdccc......
...cc.dccc......
...cc.dccc......
...ff.dccc......
...s.cdccc......
...s.cdccc......
...s.cdcccc.....
...s.cdcccc.....
...s.cdcccc.....
...s..ff.ff.....
"""
    p.art(art, 2, 0, dict(_MAN, k=_DARK))


def fires(p):
    """People came out to meet us, with fires."""
    man = "..tt.. .tttt. ..fff. .cccc. ccccff ccccc. .cccc. .cccc. .cccc. .cccc. ..f.f.".split()
    p.art(man, 12, 5, dict(_MAN, c=rgb("5A7AA0")))
    p.art(man, 1, 2, dict(_MAN, c=rgb("B8643C")))
    p.art(man, 23, 3, dict(_MAN, c=rgb("A04A5A")), flip=True)
    for x, y, tall in ((7, 0, 10), (18, 0, 12), (27, 0, 6), (0, 0, 5)):
        p.bars(GLOW, (x, y, 4, tall - 3), (x + 1, y, 2, tall), light=True)
        p.bars(FIRE, (x + 1, y, 2, tall - 4), light=True)


def walata(p):
    """Clay houses with a painted door, and watermelons under a palm."""
    p.house(10, 19, 14)
    p.house(17, 11, 20)
    p.bars(rgb("FFF0E0"), (13, 0, 7, 9), (14, 9, 5, 1), (21, 14, 4, 4))
    p.bars(_RED, (14, 0, 5, 8), (22, 15, 2, 2))
    p.bars(_DARK, (15, 0, 3, 6))
    p.bars(rgb("FFF0E0"), (23, 9, 1, 1), (22, 8, 1, 1), (24, 8, 1, 1),
           (23, 7, 1, 1), (23, 5, 1, 1), (22, 4, 1, 1), (24, 4, 1, 1), (23, 3, 1, 1))
    p.palm(4, 15)
    p.discs(_LEAF_SHADE, (3, 1.5, 2.6), (9, 1.5, 2.6))
    p.bars(rgb("9AD070"), (2, 0, 1, 4), (4, 1, 1, 3), (8, 0, 1, 4), (10, 1, 1, 3))


def great_trees(p):
    """A baobab: a trunk like a tower, and shade for a whole caravan."""
    _baobab(p)
    p.art(rows(SITTER), 1, 0, _MAN)


def _baobab(p):
    p.bars(_BARK, (10, 0, 12, 14), (9, 0, 14, 3), (11, 14, 10, 2), (8, 15, 5, 2), (18, 15, 6, 2))
    p.bars(_BARK_SHADE, (19, 0, 3, 14), (13, 2, 1, 9), (16, 5, 1, 7), (22, 0, 1, 2))
    p.discs(_LEAF_SHADE, (6, 18, 4.5), (15, 19, 5.5), (24, 18, 4.5))
    p.discs(_LEAF, (6, 20, 3.5), (14, 21, 4.5), (23, 20, 3.5))


def weaver(p):
    """A man sits inside a hollow tree and makes cloth."""
    p.bars(_BARK, (4, 0, 22, 17), (2, 0, 26, 3), (6, 17, 18, 2),
           (5, 18, 3, 5), (13, 18, 4, 5), (22, 18, 3, 5))
    p.bars(_BARK_SHADE, (22, 0, 4, 17), (6, 4, 1, 9))
    p.bars(_DARK, (8, 0, 14, 13), (10, 13, 10, 2))
    p.discs(_LEAF_SHADE, (5, 22, 4.2), (15, 22.5, 4.8), (25, 22, 4.2))
    p.discs(_LEAF, (5, 23, 3), (14, 24, 3.2), (24, 23, 3))
    p.art(rows(SITTER), 8, 0, dict(_MAN, c=rgb("B8643C")))
    p.bars(_WOOD, (18, 0, 1, 9), (22, 0, 1, 9), (18, 9, 5, 1))
    for i, colour in enumerate((_RED, _GOLD, rgb("5CB0B0"), _RED, _GOLD, rgb("5CB0B0"), _RED)):
        p.bar(19, 1 + i, 3, 1, colour)


def great_river(p):
    """The little boat by the river bank has teeth."""
    green, dark = rgb("86B45C"), rgb("3E6434")
    p.bars(_LEAF, (1, 6, 1, 13), (4, 8, 1, 12), (26, 9, 1, 10), (29, 6, 1, 14))
    p.bars(_BARK, (0, 17, 3, 4), (3, 18, 3, 4), (25, 17, 3, 4), (28, 18, 2, 4))
    p.bars(_WATER, (0, 0, 30, 6))
    p.bars(_SHINE, (1, 1, 6, 1), (12, 0, 7, 1), (23, 2, 6, 1), (0, 4, 3, 1))
    p.bars(green, (4, 5, 15, 5), (1, 6, 4, 2), (0, 7, 2, 1), (18, 5, 11, 2), (17, 8, 4, 4),
           (20, 9, 9, 2))
    p.bars(dark, (4, 4, 24, 1), *((5 + i * 3, 10, 2, 1) for i in range(4)), (20, 7, 1, 2))
    p.bars(_SALT, *((21 + i * 2, 8, 1, 1) for i in range(4)), *((22 + i * 2, 7, 1, 1)
                                                              for i in range(4)))
    p.bars(_GOLD, (18, 10, 2, 1), light=True)
    p.bars(_DARK, (19, 10, 1, 1))


def poets(p):
    """Two poets dressed as birds: a mask with a beak, and a coat of feathers."""
    art = """
....r.r.......
...rrrrr......
..gwwwwwg.....
..gwkwwwyyyy..
..gwwwwwyy....
...gfffg......
....fff.......
..gggggggg....
.gbgbgbgbgg...
ggbgbgbgbggg..
gbgbgbgbgbgfs.
ggbgbgbgbg..s.
.gbgbgbgbg..s.
rggbgbgbgg..s.
rrgggggggg..s.
.rrr.ccc....s.
..rr.ccc....s.
....cc.cc...s.
"""
    birds = {"r": _RED, "g": rgb("3E9A8A"), "b": rgb("9AE8CC"), "w": rgb("FFF4DC"), "k": _DARK,
             "y": _GOLD, "f": _MAN["f"], "c": _MAN["f"], "s": _WOOD}
    p.art(art, 16, 1, birds, flip=True)
    p.art(art, 0, 0, dict(birds, g=rgb("C8702C"), b=rgb("FFD078"), r=rgb("7A66C0")))


def gift(p):
    """Three breads, a piece of beef and a bowl of sour milk."""
    p.bars(_RED, (0, 0, 30, 3))
    p.bars(_GOLD, *((x, 1, 2, 1) for x in range(1, 29, 4)))
    for x, y in ((0, 3), (8, 3), (4, 8)):
        p.bars(rgb("8A5028"), (x, y, 8, 5))
        p.bars(_BREAD, (x, y + 1, 7, 3), (x + 1, y + 4, 6, 1))
        p.bars(rgb("FFE4B4"), (x + 2, y + 3, 1, 1), (x + 4, y + 3, 1, 1))
    p.bars(_BARK, (19, 4, 10, 4), (20, 3, 8, 1), (18, 7, 12, 1))
    p.bars(_BARK_SHADE, (27, 4, 2, 3), (20, 3, 8, 1))
    p.bars(_SALT, (19, 8, 10, 1), (21, 9, 6, 1))
    p.bars(rgb("9A3E2E"), (12, 9, 8, 5), (13, 8, 6, 7))
    p.bars(rgb("E08468"), (13, 11, 4, 2))
    p.bars(_SALT, (20, 13, 3, 1), (22, 14, 2, 1), (22, 12, 2, 1))


def moonlit_river(p):
    """Hippos: not elephants. They walk into the river."""
    hide, dark = rgb("A08A9C"), rgb("6A566C")
    p.bars(hide, (1, 5, 13, 8), (3, 13, 9, 2), (12, 7, 8, 7), (13, 14, 5, 2), (17, 6, 4, 6))
    p.bars(dark, (1, 5, 13, 2), (13, 16, 2, 1), (17, 16, 1, 1), (17, 6, 4, 1), (19, 11, 1, 1),
           (12, 7, 1, 4))
    p.bars(_DARK, (16, 13, 1, 1))
    p.bars(hide, (22, 5, 7, 4), (23, 9, 3, 2), (28, 5, 2, 3))
    p.bars(dark, (23, 11, 1, 1), (26, 10, 1, 1), (29, 8, 1, 1))
    p.bars(_DARK, (25, 9, 1, 1))
    p.bars(_WATER, (0, 0, 30, 5))
    p.bars(_SHINE, (0, 5, 3, 1), (13, 5, 5, 1), (20, 4, 4, 1), (4, 2, 8, 1), (17, 1, 9, 1))


def timbuktu(p):
    """The mosque of clay, and the boat made of one tree."""
    c = p.c
    wall, side = mix(c.wall, c.rim, 0.25), c.side
    for x, w, base, tall in ((3, 24, 5, 9), (10, 12, 14, 6), (12, 8, 20, 5)):
        p.sheet.rect(p.x + x, p.ground - base - tall + 1, w, tall, wall)
        p.sheet.rect(p.x + x + w - 3, p.ground - base - tall + 1, 3, tall, side)
        p.sheet.rect(p.x + x, p.ground - base - tall + 1, w, 1, c.edge, 0.8)
        p.bars(_DARK, *((x + i, base + tall - 3, 1, 1) for i in range(2, w - 1, 4)))
    p.bars(_DARK, (17, 5, 4, 6))
    p.bars(_WATER, (0, 0, 30, 5))
    p.bars(_SHINE, (0, 1, 5, 1), (18, 0, 8, 1), (26, 3, 4, 1))
    p.bars(rgb("F0BC7C"), (3, 3, 24, 3), (0, 5, 5, 2), (25, 5, 5, 2))
    p.bars(rgb("7A4626"), (4, 2, 22, 1), (6, 5, 18, 1))
    man = "..tt.. .tttt. ..fff. .cccc. ccccff ccccc.".split()
    p.art(man, 6, 6, dict(_MAN, c=rgb("3E7A9A")))
    p.bars(_WOOD, *((12 + i // 3, 12 - i, 1, 1) for i in range(12)))


def takedda(p):
    """The Sultan's letter: come home. It leans on bars of copper."""
    paper, shade, ink = rgb("FFF0CC"), rgb("D0A878"), rgb("6A4638")
    p.bars(paper, (3, 7, 22, 14))
    p.bars(shade, (1, 20, 26, 3), (1, 5, 26, 3))
    p.bars(rgb("8A5C38"), (0, 20, 2, 3), (26, 20, 2, 3), (0, 5, 2, 3), (26, 5, 2, 3))
    p.bars(ink, (6, 18, 16, 1), (5, 16, 13, 1), (7, 14, 14, 1), (5, 12, 9, 1), (5, 10, 7, 1))
    p.bars(_RED, (17, 3, 2, 6), (20, 2, 2, 7), (17, 8, 5, 6), (16, 9, 7, 4))
    p.bars(rgb("FF9A7A"), (18, 11, 2, 1), (18, 12, 1, 1))
    for x, y in ((1, 0), (8, 0), (23, 0)):
        p.bar(x, y, 6, 4, rgb("E08448"))
        p.bars(rgb("FFC890"), (x, y + 3, 5, 1))
        p.bars(rgb("8A3E22"), (x + 5, y, 1, 3))


def fez(p):
    """Snow in the mountains, then home: a gate and a green roof."""
    for x, top in ((8, 23), (22, 20)):
        for i in range(top):
            half = (top - i) * 5 // 9
            p.bars(rgb("8A8CB4"), (x - half, i, 2 * half + 1, 1))
            p.bars(rgb("6A6A98"), (x + 1, i, half, 1))
            if i > top - 9 - (i % 2):
                p.bars(rgb("FFFFFF"), (x - half, i, 2 * half + 1, 1))
                p.bars(rgb("C8CCE8"), (x + 1, i, half, 1))
    p.house(3, 24, 9)
    p.house(20, 6, 17)
    p.bars(rgb("3E8A6A"), (19, 17, 8, 2), (21, 19, 4, 1), (22, 20, 2, 1), (9, 9, 9, 2), (11, 11, 5, 1))
    p.bars(_DARK, (11, 0, 5, 6), (12, 6, 3, 1))
    p.bars(_LAMP, (12, 0, 3, 5), (22, 11, 2, 3), (6, 4, 1, 2), (18, 4, 1, 2), light=True)


PLACES = (
    ("sijilmasa", sijilmasa), ("open sand", open_sand), ("taghaza", taghaza),
    ("salt mine", salt_mine), ("rain pools", rain_pools), ("lost man", lost_man),
    ("tisarahla", tisarahla), ("messenger", messenger), ("guide", guide), ("fires", fires),
    ("walata", walata), ("great trees", great_trees), ("weaver", weaver),
    ("great river", great_river), ("king's poets", poets), ("gift", gift),
    ("moonlit river", moonlit_river), ("timbuktu", timbuktu), ("takedda", takedda), ("fez", fez))
_NUMBER = {name: i + 1 for i, (name, _draw) in enumerate(PLACES)}


def number(place):
    """1 to 20 for a place given by its number or its name in story.md, else None."""
    if isinstance(place, str):
        name = " ".join(place.lower().replace("\N{RIGHT SINGLE QUOTATION MARK}", "'").split())
        return _NUMBER.get(name.removeprefix("the "))
    if isinstance(place, int) and not isinstance(place, bool) and 1 <= place <= len(PLACES):
        return place
    return None


def draw(sheet, c, place, x, ground):
    """The landmark of place 1..20 with its left edge at x, standing at y = ground."""
    PLACES[place - 1][1](_Pen(sheet, c, x, ground))

