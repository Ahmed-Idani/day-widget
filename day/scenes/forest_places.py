"""A small landmark for each of the 20 places in the forest (docs/design/story-forest.md).
No UI imports."""
from day.scenes.animals import FUR, GREY_ONE, MONKEY, elephant
from day.scenes.figures import SITTER, fire
from day.scenes.hours import lit, rgb
from day.scenes.pen import (BARK, BARK_SHADE, DARK, GOLD, LEAF, LEAF_SHADE, MAN, RED, SALT, SHINE,
                            STONE, STONE_SHADE, WATER, WOOD, Places)

DEEP, FRESH = rgb("24503A"), rgb("8CC85C")
REED, REED_SHADE = rgb("C8B45C"), rgb("8A7C3C")
CLAY, CLAY_SHADE, CLAY_EDGE = rgb("B8683C"), rgb("7C402A"), rgb("E09C64")
CLOUD, CLOUD_SHADE = rgb("E8EEF8"), rgb("B4C4DC")
STANDING = """
..tt..
.tttt.
..fff.
.cccc.
cccccf
cdcccf
.dccc.
.dccc.
.dccc.
.f..f.
"""


def man(p, x, y, robe, fold, flip=False):
    p.art(STANDING, x, y, dict(MAN, c=rgb(robe), d=rgb(fold)), flip)


def reeds(p, *xs, y=0):
    for i, x in enumerate(xs):
        tall = 16 + (i * 7) % 8
        p.bars(REED if i % 3 else REED_SHADE, (x, y, 1, tall), (x + (1 if i % 2 else -1), y + 6, 1, 5))
        p.bars(BARK_SHADE, (x, y + tall, 1, 3))


def lebanon(p):
    """A mountain with cedar trees, and a spring."""
    for i in range(24):
        half = max(1, round((24 - i) * 0.62))
        p.bars(rgb("7C9C8C"), (16 - half, i, 2 * half, 1))
        p.bars(rgb("56786E"), (17 + i % 3, i, max(1, half - 1 - i % 3), 1))
    p.bars(SALT, (15, 21, 2, 3), (14, 19, 4, 2), (13, 18, 2, 1))
    for x, y in ((3, 1), (10, 7), (22, 1), (16, 11)):
        p.bars(BARK_SHADE, (x + 3, y, 1, 3))
        p.bars(LEAF_SHADE, (x, y + 3, 7, 1), (x + 1, y + 5, 5, 1), (x + 2, y + 7, 3, 1))
        p.bars(LEAF, (x + 1, y + 4, 5, 1), (x + 2, y + 6, 3, 1), (x + 3, y + 8, 1, 1))
    p.bars(SHINE, (14, 0, 2, 3), (13, 3, 2, 3), (14, 6, 1, 3))


def alanya(p):
    """So much wood, and a ship that waits for it."""
    p.bars(WATER, (0, 0, 14, 2))
    p.bars(rgb("6E3E28"), (2, 2, 11, 1), (1, 3, 13, 1), (0, 4, 15, 2))
    p.bars(DARK, (7, 6, 1, 17))
    p.bars(SALT, *((8, 9 + i, max(1, 6 - i // 2), 1) for i in range(12)))
    p.bars(SHINE, (0, 0, 4, 1), (8, 1, 5, 1))
    for x, y in ((14, 0), (20, 0), (26, 0), (17, 5), (23, 5), (20, 10)):
        p.discs(BARK_SHADE, (x + 2, y + 2.5, 3))
        p.discs(rgb("E8BC80"), (x + 2, y + 2.5, 2))
        p.bars(BARK, (x + 2, y + 2, 1, 1))


def reed_forest(p):
    """The reeds are higher than us. A rhinoceros!"""
    reeds(p, 1, 4, 27, 24, 29)
    hide, dark = rgb("8C8A94"), rgb("5C5A68")
    p.bars(hide, (6, 5, 16, 8), (8, 13, 12, 1), (20, 6, 6, 7), (24, 5, 4, 5))
    p.bars(dark, (7, 0, 4, 6), (17, 0, 4, 6), (6, 5, 16, 2), (20, 6, 1, 7), (12, 7, 1, 6))
    p.bars(hide, (7, 0, 3, 6), (17, 0, 3, 6))
    p.bars(SALT, (27, 10, 2, 2), (28, 12, 1, 4), (25, 10, 1, 2))
    p.bars(DARK, (25, 9, 1, 1), (22, 13, 1, 2))
    reeds(p, 13, 3)


def hiding_place(p):
    """Somebody hides in the reeds until the sun goes down."""
    p.discs(rgb("F08848"), (7, 17, 5))
    reeds(p, 1, 5, 9, 25, 29)
    p.art(SITTER, 11, 2, MAN)
    reeds(p, 11, 15, 21, 23, 18)
    p.bars(LEAF_SHADE, (0, 0, 30, 3), (3, 3, 4, 1), (12, 3, 7, 1), (22, 3, 5, 1))


def thorn_bush(p):
    """Good berries and long thorns."""
    p.discs(LEAF_SHADE, (9, 8, 9), (20, 8, 9), (15, 13, 9))
    p.discs(LEAF, (8, 10, 6), (19, 10, 6), (14, 15, 6))
    p.bars(SALT, *((x, y, 3, 1) for x, y in ((0, 14), (27, 13), (5, 19), (22, 19))),
           *((x, y, 1, 3) for x, y in ((9, 20), (15, 22), (20, 20), (12, 9), (24, 6), (4, 6))))
    for x, y in ((5, 10), (11, 14), (17, 17), (20, 11), (14, 6), (23, 9), (8, 4), (10, 18)):
        p.bars(rgb("B82A5A"), (x, y, 3, 2), (x + 1, y - 1, 1, 4))
        p.bars(rgb("FF9AB8"), (x, y + 1, 1, 1))


def green_room(p):
    """Trees that grow together like a room, with a pool inside."""
    p.bars(DEEP, (4, 0, 22, 20))
    p.bars(BARK, (1, 0, 3, 18), (26, 0, 3, 18), (4, 14, 2, 4), (24, 14, 2, 4))
    p.bars(BARK_SHADE, (3, 0, 1, 18), (28, 0, 1, 18))
    p.discs(LEAF, (5, 20, 5), (12, 22, 4), (19, 22, 4), (26, 20, 4))
    p.discs(FRESH, (4, 22, 2), (13, 23, 2), (24, 22, 2))
    p.bars(WATER, (8, 1, 15, 3), (6, 1, 19, 2))
    p.bars(SHINE, (10, 3, 5, 1), (16, 1, 4, 1))
    p.bars(rgb("FFF0B0"), (14, 6, 2, 11), (13, 5, 4, 1))
    p.bars(FRESH, (5, 0, 1, 4), (24, 0, 1, 4), (7, 0, 1, 2), (22, 0, 1, 3))


def jar(p):
    """He sleeps in a big jar, and a bird sits on it."""
    p.bars(CLAY, (9, 0, 13, 1), (7, 1, 17, 2), (5, 3, 21, 9), (6, 12, 19, 2), (8, 14, 15, 1),
           (10, 15, 11, 2), (9, 17, 13, 2))
    p.bars(CLAY_SHADE, (21, 3, 5, 9), (20, 1, 4, 2), (20, 12, 5, 2), (18, 15, 3, 2), (18, 0, 4, 1))
    p.bars(CLAY_EDGE, (6, 6, 2, 5), (8, 12, 3, 1), (9, 18, 13, 1), (5, 9, 21, 1))
    p.bars(DARK, (11, 2, 8, 6), (12, 8, 6, 1))
    p.bars(MAN["t"], (12, 4, 4, 3))
    p.bars(MAN["f"], (15, 3, 2, 2))
    p.bars(rgb("4E9CC8"), (13, 20, 6, 3), (17, 22, 3, 3), (10, 21, 3, 1))
    p.bars(GOLD, (20, 23, 2, 1), (14, 19, 1, 1), (16, 19, 1, 1))
    p.bars(DARK, (18, 23, 1, 1))


def joyous_heart(p):
    """A stranger carries me on his back."""
    look = dict(MAN, c=rgb("3E6A8A"), d=rgb("24405A"), f=rgb("4A2C20"))
    p.art("""
        ....ttt.....
        ...tttttt...
        ....ffff....
        ...cccccc...
        ..cccccccff.
        ..ccdcccc...
        ..ccdcccc...
        ..ccdcccc...
        ..ccdcccc...
        ..ccdcccc...
        ..ccdcccc...
        ..ccdcccc...
        ..ff...ff...""", 11, 0, look)
    p.bars(MAN["c"], (6, 8, 8, 6), (4, 6, 5, 4), (12, 11, 5, 2))
    p.bars(MAN["d"], (6, 8, 7, 1), (5, 6, 1, 3))
    p.bars(MAN["f"], (4, 3, 2, 3), (9, 15, 3, 2), (16, 10, 2, 2))
    p.bars(MAN["t"], (7, 16, 5, 4), (6, 17, 7, 2))
    p.bars(rgb("FF6A5A"), (23, 20, 2, 2), (26, 20, 2, 2), (23, 19, 5, 1), (24, 18, 3, 1),
           (25, 17, 1, 1), light=True)


def shady_road(p):
    """A bench and a well in the shade."""
    p.bars(BARK, (13, 0, 4, 14))
    p.bars(BARK_SHADE, (15, 0, 2, 14))
    p.discs(LEAF_SHADE, (8, 17, 6), (22, 17, 6), (15, 19, 7))
    p.discs(LEAF, (7, 19, 4), (20, 19, 4), (14, 21, 4.5))
    p.bars(WOOD, (0, 4, 11, 2), (1, 0, 2, 4), (8, 0, 2, 4))
    p.bars(STONE, (19, 0, 10, 5))
    p.bars(STONE_SHADE, (19, 2, 10, 1), (22, 0, 1, 2), (26, 0, 1, 2), (24, 3, 1, 2), (28, 0, 1, 5))
    p.bars(WOOD, (19, 5, 1, 6), (28, 5, 1, 6), (18, 11, 12, 1))
    p.bars(WATER, (21, 5, 6, 1))


def pepper_garden(p):
    """Pepper climbs up the palm trees like a vine."""
    for x, h in ((7, 17), (21, 14)):
        p.palm(x, h)
        for i in range(0, h - 2, 3):
            side = -2 if i % 2 else 2
            p.bars(FRESH, (x + side, i + 1, 3, 2), (x + side // 2, i, 2, 1))
            p.bars(rgb("C83A2A") if i % 2 else rgb("3A6A2A"), (x - side, i, 1, 3),
                   (x - side + 1, i, 1, 2))
    p.bars(rgb("241A18"), *((12 + i * 2, 0, 1, 1) for i in range(4)), (13, 1, 5, 1), (15, 2, 1, 1))


def cinnamon_river(p):
    """We cook on a fire of cinnamon wood."""
    p.bars(WATER, (0, 0, 9, 2), (0, 2, 5, 1))
    p.bars(SHINE, (1, 1, 4, 1))
    p.bars(DARK, (10, 0, 1, 14), (21, 0, 1, 14), (9, 14, 14, 1), (15, 11, 1, 3))
    p.bars(rgb("3A2E34"), (12, 7, 8, 4), (13, 6, 6, 1), (11, 11, 10, 1))
    p.bars(SALT, (14, 16, 1, 3), (16, 18, 1, 4), (18, 15, 1, 3))
    for x, y in ((23, 0), (27, 0), (25, 3), (23, 6)):
        p.bars(rgb("A8582C"), (x, y, 3, 3))
        p.bars(rgb("E8A060"), (x + 1, y + 1, 1, 1))
    fire(p.sheet, p.x + 13, p.ground - 1)


def bamboo_raft(p):
    """We cross the river on bamboo."""
    p.bars(WATER, (0, 0, 30, 4))
    p.bars(SHINE, (1, 3, 5, 1), (23, 2, 6, 1), (9, 0, 7, 1))
    for i in range(3):
        p.bars((REED, FRESH, REED_SHADE)[i], (2 + i, 3 + i, 24, 1))
    p.bars(BARK_SHADE, (6, 3, 1, 3), (14, 3, 1, 3), (22, 3, 1, 3))
    man(p, 9, 6, "8A3426", "4A1A1C")
    man(p, 17, 6, "3E7A6A", "24504A", True)
    p.bars(REED, *((25 - i // 5, i + 2, 1, 1) for i in range(23)))
    for x in (0, 28):
        p.bars(FRESH, (x, 4, 1, 20), (x + 1, 4, 1, 14))
        p.bars(LEAF, (x - (x > 0), 20, 3, 1), (x, 15, 2, 1), (x - (x > 0), 23, 3, 1))


def elephants(p):
    """They look at us, and let us walk."""
    grey = [lit(p.c, v) for v in GREY_ONE]
    elephant(p.sheet, p.x + 11, p.ground, 0.44, grey)
    p.bars(LEAF, (0, 0, 1, 3), (6, 0, 1, 2), (17, 0, 1, 3), (26, 0, 1, 4), (28, 0, 1, 2),
           (23, 0, 1, 2))


def monkeys(p):
    """Their chief wears a crown of leaves."""
    p.bars(BARK, (0, 11, 30, 2), (3, 0, 3, 11))
    p.bars(BARK_SHADE, (0, 11, 30, 1), (5, 0, 1, 11))
    p.discs(LEAF_SHADE, (2, 15, 3), (28, 15, 2))
    p.art(MONKEY, 6, 13, FUR)
    p.art("""
        ..g..g..g..
        ..ggggggg..
        ...bbbbb...
        ..bfffffb..
        ..bfefefb..
        ...ffwff.q.
        ..bbwwwbbq.
        .bbbbwbbbq.
        .bbbbbbbbq.
        .bbbbbbbq..
        .bb...bb...""", 14, 13, dict(FUR, g=FRESH, w=SALT))
    p.bars(FUR["b"], (21, 6, 1, 5), (22, 5, 2, 1), (10, 7, 1, 4))


def lemon(p):
    """A lemon against the small leeches."""
    yellow, dark = rgb("FFE048"), rgb("D8A028")
    p.bars(dark, (6, 5, 19, 8), (8, 3, 15, 12), (3, 7, 3, 4), (25, 7, 3, 4), (11, 2, 9, 14))
    p.bars(yellow, (6, 7, 17, 7), (8, 5, 13, 10), (4, 8, 2, 3), (25, 9, 2, 2), (11, 4, 8, 12))
    p.bars(rgb("FFF8C0"), (9, 11, 4, 2), (12, 13, 4, 1))
    p.bars(LEAF, (24, 14, 5, 2), (26, 16, 4, 2), (23, 12, 2, 2))
    for x in (1, 11, 21):
        p.bars(rgb("4A2430"), (x, 0, 5, 1), (x + 4, 1, 2, 1), (x + 5, 2, 1, 1))
    p.bars(rgb("7A3A4A"), (12, 1, 2, 1), (2, 1, 2, 1))


def ten_chains(p):
    """Steps in the rock, and iron chains."""
    for i in range(6):
        p.bars(STONE, (5 + i * 4, 0, 25 - i * 4, 4 * i + 4))
        p.bars(STONE_SHADE, (5 + i * 4, 4 * i + 1, 1, 3), (8 + i * 4, 0, 1, 4 * i + 1))
        p.bars(rgb("D0C8C0"), (5 + i * 4, 4 * i + 3, 25 - i * 4, 1))
    p.bars(rgb("3A3844"), *((3 + i * 2, 9 + i * 2 - (i % 4 == 2), 2, 1) for i in range(8)),
           *((4 + i * 2, 10 + i * 2 - (i % 4 == 2), 1, 1) for i in range(8)))
    p.bars(DARK, (2, 0, 1, 11), (18, 20, 1, 5))
    man(p, 8, 8, "8A3426", "4A1A1C")


def above_the_clouds(p):
    """The clouds are under us."""
    for i in range(22):
        half = max(3, round((22 - i) * 0.6) + 2)
        p.bars(rgb("4E7A8A"), (15 - half, i, 2 * half, 1))
        p.bars(rgb("355A72"), (16 + i % 3, i, max(1, half - 1 - i % 3), 1))
    p.bars(LEAF_SHADE, (9, 12, 4, 2), (17, 15, 3, 1), (11, 17, 2, 1))
    p.bars(MAN["c"], (14, 21, 3, 3))
    p.bars(MAN["t"], (14, 24, 3, 1))
    p.discs(CLOUD, (4, 5, 4), (11, 4, 4), (19, 5, 4), (26, 4, 3.5))
    p.bars(CLOUD_SHADE, (0, 0, 30, 3), (3, 3, 8, 1), (17, 3, 7, 1))


def walking_tree(p):
    """From above it looks far, from below it looks near."""
    p.bars(BARK, (12, 5, 6, 10), (8, 3, 5, 3), (17, 3, 5, 3), (6, 0, 3, 4), (21, 0, 3, 4),
           (4, 0, 3, 1), (22, 0, 5, 1), (13, 0, 3, 5), (13, 0, 5, 1))
    p.bars(BARK_SHADE, (16, 5, 2, 10), (20, 3, 2, 2), (11, 3, 2, 1))
    p.discs(LEAF_SHADE, (6, 16, 5), (24, 16, 5), (15, 18, 7))
    p.discs(LEAF, (5, 18, 3.5), (22, 18, 3.5), (13, 20, 4.5))
    p.bars(FRESH, (4, 20, 3, 1), (12, 23, 4, 1), (21, 20, 3, 1))
    p.bars(FRESH, (28, 8, 2, 1), (27, 7, 1, 1))


def four_men(p):
    """The old man sent them."""
    for x, robe, fold in ((0, "8A5A34", "543420"), (7, "3E6A8A", "24405A"),
                          (14, "5A7A3E", "34502A"), (21, "8A3A5A", "54243A")):
        man(p, x, 0, robe, fold)
    p.bars(WOOD, (27, 0, 1, 15), (6, 0, 1, 13))
    p.bars(rgb("FFE9A8"), (26, 15, 3, 3), light=True)
    p.bars(LEAF_SHADE, (0, 0, 1, 2), (12, 0, 1, 3), (19, 0, 1, 2), (29, 0, 1, 3))


def cave(p):
    """The old man gives me his own coat."""
    p.discs(STONE, (15, 7, 14.5))
    p.bars(STONE, (0, 0, 30, 8))
    p.discs(STONE_SHADE, (20, 7, 10))
    p.discs(rgb("C4B8AE"), (8, 15, 3))
    p.bars(DARK, (7, 0, 17, 11), (9, 11, 13, 2), (11, 13, 9, 1))
    p.bars(LEAF, (3, 17, 6, 2), (19, 19, 6, 2), (12, 21, 5, 1), (0, 0, 3, 3), (27, 0, 3, 2))
    p.bars(rgb("FFB65C"), (14, 10, 3, 2), light=True)
    look = dict(MAN, c=rgb("E8DCC8"), d=rgb("B0A088"), t=SALT)
    p.art(SITTER, 7, 0, look)
    p.bars(RED, (18, 2, 4, 5), (17, 5, 6, 2))
    p.bars(GOLD, (18, 2, 4, 1), (20, 3, 1, 4))


PLACES = Places(
    ("mount lebanon", lebanon), ("alanya", alanya), ("reed forest", reed_forest),
    ("hiding place", hiding_place), ("thorn bush", thorn_bush), ("green room", green_room),
    ("big jar", jar), ("joyous heart", joyous_heart), ("shady road", shady_road),
    ("pepper garden", pepper_garden), ("cinnamon river", cinnamon_river),
    ("bamboo raft", bamboo_raft), ("elephants", elephants), ("monkeys", monkeys),
    ("lemon", lemon), ("ten chains", ten_chains), ("above the clouds", above_the_clouds),
    ("walking tree", walking_tree), ("four men", four_men), ("cave", cave))
