"""A small landmark for each of the 20 places in the Book of Wonders
(docs/design/story-wonders.md). No UI imports."""
from parasang.scenes.animals import FUR, MONKEY, elephant
from parasang.scenes.figures import SITTER, fire
from parasang.scenes.hours import FIRE, GLOW, lit, rgb
from parasang.scenes.pen import (BARK, BARK_SHADE, DARK, GOLD, LEAF, LEAF_SHADE, MAN, RED, SALT,
                            SALT_SHADE, SHINE, STONE, STONE_SHADE, WATER, WOOD, Places)

BLUE, NAVY, TEAL = rgb("2A54A8"), rgb("1C2C6C"), rgb("2A928A")
PALE, FEATHER = rgb("FFF4DC"), rgb("C0482C")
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


def man(p, x, y, robe="8A3426", fold="4A1A1C", flip=False):
    p.art(STANDING, x, y, dict(MAN, c=rgb(robe), d=rgb(fold)), flip)


def star(p, x, y, colour=GOLD, big=False):
    """A painted star that shines."""
    p.bars(colour, (x - 1, y, 3, 1), (x, y - 1, 1, 3), light=True)
    if big:
        p.bars(colour, (x - 3, y, 7, 1), (x, y - 3, 1, 7), (x - 1, y - 1, 3, 3), light=True)


def eagle(p, x, y, colour, tip):
    p.bars(colour, (x, y, 5, 2), (x - 5, y + 1, 5, 2), (x + 5, y + 1, 5, 2), (x - 7, y + 3, 4, 1),
           (x + 8, y + 3, 4, 1), (x + 1, y - 2, 3, 2))
    p.bars(tip, (x + 2, y + 2, 2, 1), (x - 7, y + 3, 2, 1), (x + 10, y + 3, 2, 1), (x + 1, y - 2, 3, 1))


def first_page(p):
    """An open book, and wonders come out of it."""
    p.bars(rgb("8E2C24"), (0, 0, 30, 2), (1, 2, 28, 1))
    p.bars(PALE, (2, 2, 12, 6), (16, 2, 12, 6), (3, 8, 10, 1), (17, 8, 10, 1))
    p.bars(SALT_SHADE, (14, 2, 2, 5), (12, 2, 2, 6), (16, 2, 2, 6))
    p.bars(BLUE, *((4, y, 7, 1) for y in (6, 4)), *((19, y, 7, 1) for y in (6, 4)))
    star(p, 15, 18, big=True)
    star(p, 7, 14)
    star(p, 23, 13)
    star(p, 10, 21, rgb("5CD8C8"))
    star(p, 21, 22, rgb("F08858"))


def two_doors(p):
    """The head of a fish, like a hill. People walk in one eye."""
    bone, shade = rgb("E8E0CC"), rgb("B4A890")
    p.bars(bone, (0, 0, 28, 9), (0, 9, 26, 3), (1, 12, 24, 3), (2, 15, 22, 2), (4, 17, 18, 1),
           (6, 18, 14, 1), (9, 19, 8, 1), (24, 0, 6, 5))
    p.bars(shade, (0, 0, 28, 1), (22, 5, 5, 1), (2, 13, 4, 1), (20, 14, 3, 1))
    p.bars(DARK, (10, 0, 8, 9), (11, 9, 6, 2), (24, 2, 6, 1))
    p.bars(SALT, *((x, 3, 1, 2) for x in (24, 26, 28)), *((x, 0, 1, 2) for x in (25, 27, 29)))
    p.bars(rgb("FFB65C"), (13, 5, 2, 4), light=True)
    man(p, 11, 0, "2A54A8", "1C2C6C")


def climbing_fish(p):
    """A fish climbs a palm tree and drinks."""
    p.bars(WATER, (0, 0, 12, 3), (0, 3, 6, 1))
    p.bars(SHINE, (1, 2, 5, 1), (7, 1, 4, 1))
    p.palm(16, 20)
    fish = rgb("F08848")
    p.bars(fish, (10, 6, 5, 9), (11, 15, 4, 2), (9, 8, 1, 5), (10, 3, 2, 3), (13, 3, 2, 3),
           (9, 2, 2, 1), (14, 2, 2, 1))
    p.bars(rgb("FFD08A"), (13, 7, 2, 7), (11, 9, 1, 1), (11, 11, 1, 1), (11, 13, 1, 1))
    p.bars(DARK, (12, 15, 1, 1))
    p.bars(BARK, (24, 0, 4, 1), (22, 1, 2, 1))


def burning_sea(p):
    """The waves shine like fire."""
    p.bars(NAVY, (0, 0, 30, 5))
    for x, h in ((0, 9), (11, 13), (22, 10)):
        p.bars(rgb("B8402C"), *((x + i // 2, i, 8 - i // 2, 1) for i in range(h)))
        p.bars(FIRE, *((x + 1 + i // 2, i, max(1, 5 - i // 2), 1) for i in range(h - 1)), light=True)
        p.bars(GLOW, (x + h // 2, h, 3, 1), (x + h // 2 + 2, h - 1, 2, 1), (x + 2, 2, 3, 1),
               light=True)
    p.bars(rgb("6E3E28"), (8, 13, 13, 1), (7, 14, 15, 2))
    p.bars(DARK, (14, 16, 1, 9))
    p.bars(PALE, *((15, 17 + i, 6 - i // 2, 1) for i in range(8)))


def helper(p):
    """The blacksmith's helper is a monkey."""
    p.house(17, 13, 17, rgb("C8784A"), rgb("8E4C30"), rgb("F0B078"), teeth=False)
    p.bars(DARK, (19, 0, 9, 9), (20, 9, 7, 2))
    fire(p.sheet, p.x + 21, p.ground)
    p.bars(STONE_SHADE, (10, 0, 5, 3), (8, 4, 9, 3), (10, 3, 5, 1))
    p.bars(STONE, (7, 6, 10, 1))
    p.bars(FIRE, (9, 7, 5, 1), light=True)
    p.art(MONKEY, 0, 1, FUR)
    p.bars(FUR["b"], (5, 7, 3, 1))
    p.bars(WOOD, (8, 7, 1, 6))
    p.bars(rgb("5C5A68"), (6, 12, 5, 3))
    star(p, 13, 12)


def island(p):
    """The island wakes up and swims away."""
    p.bars(TEAL, (4, 2, 18, 3), (5, 5, 16, 2), (7, 7, 12, 2), (9, 9, 8, 1))
    p.bars(rgb("1A5A60"), (4, 4, 18, 1), (8, 2, 1, 6), (13, 2, 1, 8), (18, 2, 1, 6))
    p.bars(GOLD, (9, 10, 8, 1), (7, 9, 2, 1), (17, 9, 2, 1))
    p.bars(rgb("5CBC9A"), (22, 5, 7, 5), (21, 3, 4, 3))
    p.bars(DARK, (26, 7, 2, 2))
    p.bars(LEAF, (10, 11, 1, 6), (8, 17, 5, 1), (7, 16, 2, 1), (12, 16, 2, 1), (9, 18, 3, 1))
    fire(p.sheet, p.x + 14, p.ground - 11)
    p.bars(BLUE, (0, 0, 30, 3))
    p.bars(SHINE, (0, 2, 5, 1), (9, 2, 6, 1), (23, 2, 6, 1), (4, 0, 7, 1), (18, 0, 6, 1))


def garden(p):
    """All the flowers of the year, and all of silk."""
    for x, h, colour in ((2, 9, "E8587A"), (8, 14, "F0C050"), (14, 10, "7A8AE8"), (20, 15, "E87848"),
                         (26, 9, "C87AD0")):
        p.bars(LEAF_SHADE, (x + 1, 0, 1, h))
        p.bars(LEAF, (x - 1, h // 2 - 1, 2, 2), (x + 2, h // 2 + 1, 2, 2))
        p.bars(rgb(colour), (x - 1, h, 5, 5), (x, h - 1, 3, 7))
        p.bars(PALE, (x + 1, h + 2, 1, 1), (x, h + 5, 2, 1))
        p.bars(GOLD, (x, h + 1, 3, 1), (x + 1, h, 1, 3))
    p.bars(rgb("B8402C"), (0, 0, 30, 2))
    p.bars(GOLD, (0, 1, 30, 1))


def magnets(p):
    """The mountains pull everything that is made of iron."""
    for x, h in ((0, 22), (19, 17)):
        for i in range(h):
            half = max(1, round(5.5 * (1 - i / h) ** 0.6))
            p.bars(rgb("5C5A78"), (x + 5 - half, i, half * 2, 1))
            p.bars(rgb("8A88A8"), (x + 5 - half, i, max(1, half // 2 + i % 2), 1))
    p.bars(RED, (0, 0, 10, 3), (19, 0, 10, 3))
    p.bars(SALT, (3, 0, 4, 3), (22, 0, 4, 3))
    iron = rgb("76809C")
    for x, y in ((11, 15), (15, 7)):                    # a horseshoe, and nails
        p.bars(iron, (x, y, 1, 3), (x + 3, y, 1, 3), (x + 1, y + 3, 2, 1))
    for x, y in ((14, 20), (12, 11), (17, 13)):
        p.bars(iron, (x, y, 4, 1), (x, y - 1, 1, 3))


def talking_tree(p):
    """Its fruits have faces, and voices."""
    p.bars(BARK, (13, 0, 4, 12), (11, 0, 8, 1))
    p.bars(BARK_SHADE, *((13, y, 4, 1) for y in range(1, 12, 3)))
    p.discs(rgb("1E6A5C"), (7, 14, 6.5), (22, 14, 6.5), (15, 18, 7.5))
    p.bars(rgb("7AD0B4"), *((x, y, 1, 1) for x, y in ((4, 18), (11, 23), (19, 22), (25, 18), (15, 14),
                                                     (3, 11), (26, 11), (9, 19), (21, 17))))
    for x, y in ((4, 12), (12, 17), (21, 11), (19, 18)):
        p.bars(rgb("F09040"), (x, y, 5, 5), (x + 1, y - 1, 3, 7))
        p.bars(rgb("FFD98A"), (x + 1, y + 4, 2, 1))
        p.bars(DARK, (x + 1, y + 3, 1, 1), (x + 3, y + 3, 1, 1), (x + 1, y + 1, 3, 1))


def fire_bird(p):
    """It flies into the fire, and does not burn."""
    for i, h in enumerate((6, 9, 7, 11, 13, 12, 14, 11, 12, 8, 10, 6)):
        p.bars(rgb("E0602C"), (3 + i * 2, 0, 2, h), light=True)
        p.bars(GLOW, (3 + i * 2, 0, 2, h - 4), light=True)
    p.bars(BARK_SHADE, (2, 0, 26, 2))
    p.bars(rgb("B8283C"), (12, 11, 6, 6), (13, 17, 4, 3), (14, 20, 3, 2))
    p.bars(PALE, (13, 12, 3, 4))
    p.bars(rgb("2A9A5C"), (6, 14, 6, 2), (4, 16, 7, 2), (3, 18, 5, 2), (18, 14, 6, 2), (19, 16, 7, 2),
           (22, 18, 5, 2))
    p.bars(BLUE, (7, 13, 4, 1), (5, 15, 4, 1), (19, 13, 4, 1), (21, 15, 4, 1), (15, 22, 1, 3),
           (17, 22, 1, 2))
    p.bars(GOLD, (17, 20, 2, 1))
    p.bars(DARK, (15, 20, 1, 1))


def diamonds(p):
    """Only the eagles can go down there."""
    p.bars(rgb("A8683C"), *((0, i, max(2, 11 - i // 3), 1) for i in range(20)),
           *((30 - max(2, 11 - i // 3), i, max(2, 11 - i // 3), 1) for i in range(20)))
    p.bars(rgb("7A4428"), *((max(2, 11 - i // 3) - 2, i, 2, 1) for i in range(20)),
           (0, 6, 5, 1), (24, 10, 5, 1), (0, 13, 4, 1))
    p.bars(rgb("D89458"), (0, 19, 5, 1), (25, 19, 5, 1))
    for x, y in ((11, 0), (15, 1), (18, 0), (13, 3)):
        p.bars(rgb("BFF4FF"), (x, y, 2, 2), light=True)
        p.bars(rgb("FFFFFF"), (x, y + 1, 1, 1), light=True)
    eagle(p, 12, 19, rgb("6A3E2A"), GOLD)
    p.bars(rgb("BFF4FF"), (13, 14, 3, 3), light=True)
    p.bars(rgb("FFFFFF"), (13, 16, 2, 1), light=True)


def house_of_sun(p):
    """An island that shines all night."""
    for i in range(7):
        p.bars(rgb("FFD060") if i % 2 else rgb("F09A40"), (14 - 2 * i - (i > 4), 9 + i % 3, 1, 1),
               light=True)
    p.discs(rgb("F0A040"), (15, 11, 9))
    p.discs(rgb("FFE08A"), (15, 11, 6.5))
    p.bars(GOLD, (14, 21, 2, 4), (3, 11, 3, 2), (24, 11, 3, 2), (6, 18, 2, 2), (22, 18, 2, 2),
           (4, 20, 2, 2), (24, 20, 2, 2), light=True)
    p.bars(DARK, (11, 11, 3, 1), (17, 11, 3, 1), (13, 8, 4, 1))
    p.bars(TEAL, (3, 2, 24, 3), (6, 5, 18, 2), (9, 7, 12, 1))
    p.bars(LEAF_SHADE, (3, 2, 24, 1))
    p.bars(BLUE, (0, 0, 30, 2))
    p.bars(SHINE, (2, 1, 6, 1), (19, 1, 8, 1))


def darkness(p):
    """You leave your goods. In the morning, furs lie next to them."""
    p.bars(rgb("0E1230"), (1, 0, 28, 20), (3, 20, 24, 2), (7, 22, 16, 1))
    for x, y in ((5, 17), (22, 19), (12, 15), (26, 12)):
        p.bars(PALE, (x, y, 1, 1), light=True)
    for x, y in ((9, 10), (18, 12)):
        p.bars(rgb("FFE08A"), (x, y, 2, 1), (x + 3, y, 2, 1), light=True)
    p.bars(rgb("B8402C"), (3, 1, 9, 5), (4, 6, 7, 1))
    p.bars(GOLD, (3, 3, 9, 1), (7, 1, 1, 6))
    p.bars(rgb("B87848"), (16, 1, 11, 4), (17, 5, 9, 1), (14, 2, 3, 2), (26, 4, 2, 2))
    p.bars(PALE, (18, 1, 7, 1), (17, 3, 2, 2), (26, 1, 3, 1))


def kind_elephant(p):
    """It brings the lost old man home."""
    grey = [lit(p.c, rgb(v)) for v in ("8A9AB0", "64748E", "C4D0DC", "4C5A74")]
    elephant(p.sheet, p.x + 11, p.ground, 0.38, grey)
    p.bars(RED, (6, 13, 8, 5))
    p.bars(GOLD, (6, 12, 8, 1))
    p.bars(BLUE, (7, 18, 6, 4))
    p.bars(MAN["f"], (9, 22, 3, 2))
    p.bars(SALT, (8, 23, 5, 2), (11, 20, 2, 2))


def man_in_the_air(p):
    """He sits in the air, and nothing holds him."""
    p.bars(rgb("B8402C"), (4, 0, 22, 2))
    p.bars(GOLD, (4, 1, 22, 1), *((x, 0, 1, 1) for x in range(5, 26, 3)))
    p.bars(NAVY, (11, 2, 9, 1))
    p.art(SITTER, 10, 11, dict(MAN, c=TEAL, d=rgb("1A5A60")))
    star(p, 4, 18)
    star(p, 26, 14)
    star(p, 24, 22, rgb("5CD8C8"))
    p.bars(PALE, *((x, y, 1, 2) for x, y in ((11, 7), (15, 5), (19, 7), (13, 4), (17, 8))), light=True)


def rope(p):
    """A rope into the sky, and a boy who climbs."""
    p.discs(SALT, (9, 23, 3), (15, 24, 2.5), (21, 23, 3))
    p.bars(SALT_SHADE, (6, 20, 18, 1))
    p.bars(rgb("C89850"), *((15 + (i // 4) % 2, i + 1, 1, 1) for i in range(20)))
    p.bars(rgb("C89850"), (12, 0, 8, 1), (13, 1, 6, 1))
    p.bars(FEATHER, (13, 13, 3, 4), (12, 11, 2, 3))
    p.bars(MAN["f"], (13, 17, 3, 2), (16, 15, 1, 1))
    p.bars(DARK, (13, 19, 3, 1))
    man(p, 3, 0, "2A54A8", "1C2C6C")
    man(p, 22, 0, flip=True)


def water_tank(p):
    """A tank that is one feather of a bird."""
    p.bars(rgb("F4C258"), *((3 + i, 1 + i * i // 40, 1, max(2, 7 - i // 5)) for i in range(25)))
    p.bars(FEATHER, *((4 + i, 1 + i * i // 40, 1, 2) for i in range(0, 23, 2)))
    p.bars(PALE, *((3 + i, 4 + i * i // 40, 1, 1) for i in range(26)))
    p.bars(WATER, (5, 6, 11, 2), (4, 7, 11, 1))
    p.bars(SHINE, (6, 8, 7, 1))
    man(p, 7, 9)
    p.bars(SHINE, (15, 11, 1, 3), (16, 9, 1, 2))


def ride(p):
    """He holds on to the leg of a giant bird."""
    p.bars(FEATHER, (11, 17, 9, 5), (20, 19, 4, 3), (7, 18, 4, 3))
    p.bars(rgb("F4C258"), (0, 21, 10, 2), (2, 23, 7, 1), (20, 21, 9, 2), (21, 23, 7, 1),
           (23, 19, 3, 2), (4, 17, 3, 2))
    p.bars(TEAL, (3, 20, 7, 1), (20, 20, 3, 1), (12, 18, 6, 1))
    p.bars(rgb("C8502C"), (26, 19, 3, 1), (13, 13, 1, 4), (17, 13, 1, 4))
    p.bars(DARK, (24, 20, 1, 1))
    man(p, 11, 4, "2A54A8", "1C2C6C")
    p.bars(MAN["f"], (13, 13, 1, 1), (16, 12, 1, 2))
    p.bars(BLUE, (0, 0, 30, 2))
    p.bars(SHINE, (3, 1, 6, 1), (17, 1, 5, 1))
    p.bars(TEAL, (22, 1, 6, 1), (24, 2, 3, 1))


def sea_mountain(p):
    """There is no mountain in this sea. But look!"""
    for i in range(21):
        half = max(2, round(11 * (1 - i / 21) ** 0.7))
        p.bars(rgb("7A5A8A"), (18 - half, 2 + i, half * 2, 1))
        p.bars(rgb("54407A"), (18 + i % 3, 2 + i, max(1, half - i % 3), 1))
    p.bars(GOLD, (16, 22, 4, 1), (13, 16, 2, 1), (21, 13, 2, 1))
    p.bars(BLUE, (0, 0, 30, 3))
    p.bars(SHINE, (0, 2, 4, 1), (20, 2, 8, 1), (10, 0, 7, 1))
    p.bars(rgb("6E3E28"), (0, 3, 9, 1), (0, 4, 10, 1))
    p.bars(DARK, (4, 5, 1, 9))
    p.bars(PALE, *((5, 6 + i, 4 - i // 2, 1) for i in range(7)))


def rukh(p):
    """The mountain rises, and there is light under it."""
    p.bars(rgb("FFE9A8"), (3, 3, 24, 2), (7, 5, 16, 1), light=True)
    p.bars(BLUE, (0, 0, 30, 3))
    p.bars(SHINE, (2, 2, 5, 1), (12, 1, 7, 1), (23, 2, 5, 1))
    p.bars(FEATHER, (12, 9, 6, 9), (6, 13, 6, 5), (18, 13, 6, 5), (3, 16, 5, 5), (22, 16, 5, 5),
           (12, 7, 1, 2), (14, 6, 2, 3), (17, 7, 1, 2))
    p.bars(rgb("F4C258"), (1, 20, 4, 4), (25, 20, 4, 4), (13, 18, 4, 4), (3, 15, 2, 2), (25, 15, 2, 2),
           (6, 12, 3, 1), (21, 12, 3, 1), (13, 11, 4, 1), (13, 13, 4, 1), (13, 15, 4, 1))
    p.bars(TEAL, (6, 16, 2, 4), (22, 16, 2, 4), (9, 14, 2, 3), (19, 14, 2, 3))
    p.bars(rgb("C8502C"), (17, 19, 2, 1), (13, 22, 1, 3), (15, 22, 1, 2))
    p.bars(DARK, (15, 20, 1, 1))


PLACES = Places(
    ("first page", first_page), ("house with two doors", two_doors),
    ("climbing fish", climbing_fish), ("burning sea", burning_sea),
    ("blacksmith's helper", helper), ("island that woke up", island), ("garden of silk", garden),
    ("magnet mountains", magnets), ("fruit that speaks", talking_tree), ("fire bird", fire_bird),
    ("valley of diamonds", diamonds), ("house of the sun", house_of_sun),
    ("land of darkness", darkness), ("kind elephant", kind_elephant),
    ("man in the air", man_in_the_air), ("rope", rope), ("water tank", water_tank), ("ride", ride),
    ("mountain in the sea", sea_mountain), ("rukh", rukh))
