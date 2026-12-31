"""A small landmark for each of the 20 places at sea (docs/design/story-sea.md). No UI imports."""
from parasang.scenes.figures import SITTER
from parasang.scenes.hours import FIRE, mix, rgb
from parasang.scenes.pen import (BARK_SHADE, DARK, GOLD, LAMP, LEAF, LEAF_SHADE, MAN, RED, SALT,
                            SALT_SHADE, SHINE, STONE, STONE_SHADE, WATER, WOOD, Places)

SAND, SAND_SHADE = rgb("E8CC94"), rgb("BC9864")
CORAL, CORAL_SHADE = rgb("F0DCC0"), rgb("B89C88")
HULL, PLANK, CLOTH = rgb("6E3E28"), rgb("B87844"), rgb("F4E8D0")
CLOUD, CLOUD_SHADE = rgb("8A94B0"), rgb("5C6688")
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


def beach(p, x=0, w=30, h=3):
    """A piece of sand with its foot in the water."""
    p.bars(SAND, (x + 2, h - 1, w - 4, 1), (x, 0, w, h - 1))
    p.bars(SAND_SHADE, (x, 0, w, 1), (x + w // 2, 1, w // 3, 1))


def hull(p, x, y, w, h=4):
    """A wooden boat: higher at both ends."""
    p.bars(HULL, *((x + i, y + h - 1 - i, w - 2 * i, 1) for i in range(h)))
    p.bars(PLANK, (x, y + h - 1, w, 1))
    p.bars(HULL, (x, y + h, 3, 1), (x + w - 3, y + h, 3, 2))


def jidda(p):
    """White houses with wooden balconies, and the boat full of camels."""
    p.house(19, 10, 22, CORAL, CORAL_SHADE)
    p.bars(WOOD, (20, 13, 5, 5), (20, 6, 3, 3))
    p.bars(DARK, (21, 14, 1, 3), (23, 14, 1, 3), (24, 0, 3, 6), (26, 15, 1, 2))
    hull(p, 0, 0, 20)
    hide = rgb("A8703C")
    for x in (2, 9):
        p.bars(hide, (x, 5, 5, 3), (x + 1, 8, 3, 1), (x + 2, 9, 1, 1), (x + 5, 6, 1, 6),
               (x + 5, 12, 3, 2))
        p.bars(RED, (x + 1, 7, 3, 1))
        p.bars(DARK, (x + 6, 13, 1, 1))


def red_sea(p):
    """The storm: black clouds, lightning, and a wave like a wall."""
    p.discs(CLOUD, (7, 21, 4), (14, 22, 4), (22, 21, 4))
    p.bars(CLOUD, (3, 17, 24, 3))
    p.bars(CLOUD_SHADE, (3, 17, 24, 2), (10, 19, 6, 1))
    p.bars(rgb("FFF3A8"), (21, 14, 2, 3), (19, 12, 3, 2), (20, 9, 2, 3), (19, 7, 1, 2), light=True)
    p.bars(WATER, (0, 0, 30, 4), (0, 4, 14, 2), (1, 6, 11, 2), (2, 8, 9, 2), (4, 10, 9, 2),
           (7, 12, 7, 1))
    p.bars(rgb("245E7A"), (0, 0, 30, 1), (6, 4, 6, 2), (7, 6, 4, 2), (8, 8, 3, 1))
    p.bars(SHINE, (7, 13, 6, 1), (12, 12, 3, 1), (13, 10, 2, 2), (4, 11, 3, 1), (2, 9, 2, 1),
           (15, 4, 5, 1), (23, 3, 6, 1))


def hut(p):
    """A hut of reeds, and ostrich eggs full of water."""
    beach(p)
    reed, shade = rgb("D8B064"), rgb("946C34")
    p.bars(reed, *((3 + i // 2, 3 + i, 18 - i // 2 * 2, 1) for i in range(12)))
    p.bars(shade, *((x, 3, 1, 9) for x in range(5, 20, 3)), (5, 10, 14, 1), (4, 6, 16, 1))
    p.bars(reed, (2, 14, 20, 2), (4, 16, 16, 2), (7, 18, 10, 2), (10, 20, 4, 1))
    p.bars(shade, (2, 14, 20, 1), (8, 17, 1, 2), (13, 16, 1, 3))
    p.bars(DARK, (9, 3, 6, 8))
    for x, y in ((21, 2), (26, 2)):
        p.bars(rgb("FFF6E0"), (x, y + 1, 4, 3), (x + 1, y, 2, 5))
        p.bars(rgb("C8B496"), (x + 3, y + 1, 1, 2), (x + 1, y, 2, 1))


def rocks(p):
    """Rocks that wait under the water."""
    for x, w, h in ((14, 13, 20), (2, 10, 13), (24, 6, 8)):
        for i in range(h):
            n = max(1, round(w * (1 - i / h) ** 0.7))
            left = x + (w - n) * 2 // 5
            p.bars(STONE_SHADE, (left, i, n, 1))
            p.bars(STONE, (left, i, max(1, n * 2 // 5 - i % 3 // 2), 1))
    p.bars(DARK, (19, 6, 1, 5), (7, 4, 1, 3), (21, 2, 3, 1))
    p.bars(SHINE, (0, 1, 13, 1), (2, 2, 3, 1), (12, 2, 6, 1), (15, 1, 14, 1), (24, 3, 5, 1),
           (13, 4, 2, 1), (10, 3, 2, 1))


def mogadishu(p):
    """Young men come out in little boats, with covered dishes."""
    p.house(20, 9, 13, CORAL, CORAL_SHADE)
    p.house(23, 4, 22, CORAL, CORAL_SHADE)
    p.bars(DARK, (24, 17, 1, 2), (21, 8, 1, 2), (26, 8, 1, 2))
    hull(p, 0, 0, 24, 3)
    p.art(STANDING, 2, 4, dict(MAN, c=rgb("3E8A7A"), d=rgb("245A52")))
    p.art(STANDING, 11, 4, dict(MAN, c=rgb("C8683C"), d=rgb("8A3E2A")))
    for x in (7, 16):
        p.bars(GOLD, (x, 9, 5, 1), (x + 1, 10, 3, 1), (x + 2, 11, 1, 1))


def mombasa(p):
    """Bananas, lemons, and a mosque of wood."""
    beach(p)
    p.bars(WOOD, (13, 3, 15, 9))
    p.bars(rgb("5E3A24"), *((x, 3, 1, 9) for x in range(15, 28, 3)))
    p.bars(DARK, (18, 3, 5, 6), (19, 9, 3, 1))
    p.bars(rgb("B08850"), *((11 + i, 12 + i, 19 - 2 * i, 1) for i in range(7)))
    p.bars(rgb("7A5630"), (11, 12, 19, 1), (14, 15, 13, 1))
    p.bars(GOLD, (20, 19, 1, 3), (19, 21, 3, 1))
    p.bars(BARK_SHADE, (5, 2, 2, 12))
    p.bars(LEAF, (0, 15, 6, 2), (6, 15, 6, 2), (3, 17, 6, 2), (1, 13, 2, 2), (10, 13, 2, 2),
           (4, 19, 2, 2))
    p.bars(LEAF_SHADE, (2, 15, 4, 1), (6, 15, 4, 1))
    p.bars(rgb("FFE04A"), (3, 10, 2, 4), (7, 9, 2, 4), (1, 3, 2, 2), (9, 3, 2, 2))


def kilwa(p):
    """The big stone town, and rain, and rain."""
    p.house(4, 23, 12, CORAL, CORAL_SHADE)
    p.discs(CORAL, (15.5, 13, 5))
    p.bars(CORAL_SHADE, (17, 13, 3, 3), (4, 11, 23, 1))
    p.bars(DARK, *((x, 0, 3, 6) for x in (6, 11, 16, 21)), *((x + 1, 6, 1, 1) for x in
                                                         (6, 11, 16, 21)))
    p.discs(CLOUD, (6, 23, 2.5), (13, 23, 3), (23, 23, 3))
    p.bars(CLOUD, (3, 21, 24, 2))
    p.bars(SHINE, *((x, y, 1, 3) for x, y in ((2, 14), (5, 17), (9, 14), (12, 18), (19, 17),
                                             (23, 14), (26, 17), (28, 12), (2, 7), (28, 5))))


def zafar(p):
    """A cow that eats sardines."""
    beach(p)
    hide, dark = rgb("E8D8C4"), rgb("8A4E34")
    p.bars(hide, (9, 9, 17, 8), (24, 10, 4, 5), (4, 7, 6, 5), (2, 6, 5, 4),
           (10, 3, 2, 6), (14, 3, 2, 6), (21, 3, 2, 6), (25, 3, 2, 7))
    p.bars(dark, (12, 12, 5, 5), (20, 9, 4, 4), (14, 3, 2, 3), (25, 3, 2, 3), (28, 6, 1, 8))
    p.bars(rgb("F0A898"), (1, 6, 2, 3), (17, 7, 4, 2))
    p.bars(DARK, (5, 10, 1, 1), (10, 3, 2, 1), (21, 3, 2, 1))
    p.bars(CLOTH, (5, 12, 1, 3), (9, 12, 1, 3))
    for x, y in ((0, 3), (4, 3), (2, 4), (7, 3), (0, 5)):
        p.bars(rgb("9CC8DC"), (x, y, 4, 1))
        p.bars(rgb("4E7E9C"), (x + 3, y, 1, 1))


def birds(p):
    """An island where only birds live."""
    p.bars(STONE_SHADE, (1, 0, 28, 3), (4, 3, 22, 3), (8, 6, 15, 3), (12, 9, 8, 2))
    p.bars(STONE, (1, 1, 9, 2), (4, 4, 7, 2), (8, 7, 6, 2), (12, 10, 4, 1))
    for x, y in ((2, 3), (6, 6), (10, 9), (14, 11), (18, 11), (21, 9), (24, 6), (27, 3), (14, 6),
                 (19, 6), (11, 3), (17, 2), (22, 2)):
        p.bars(rgb("FFFFFF"), (x, y, 3, 1), (x + 2, y + 1, 1, 2))
        p.bars(GOLD, (x + 3, y + 2, 1, 1))
    for x, y in ((2, 17), (9, 22), (17, 18), (24, 22), (26, 15)):
        p.bars(rgb("FFFFFF"), (x, y + 1, 1, 1), (x + 1, y, 1, 1), (x + 2, y + 1, 1, 1),
               (x + 3, y + 1, 1, 1))


def calicut(p):
    """A giant ship from China, with a garden on board."""
    p.bars(HULL, *((2 + i, 6 - i, 26 - 2 * i, 1) for i in range(7)))
    p.bars(HULL, (0, 7, 7, 4), (24, 7, 6, 3))
    p.bars(PLANK, (0, 10, 7, 1), (24, 9, 6, 1), (6, 6, 19, 1))
    p.bars(LAMP, *((x, 3, 2, 1) for x in range(6, 24, 4)), light=True)
    for x, h in ((9, 12), (16, 15), (22, 10)):
        p.bars(DARK, (x, 7, 1, h + 3))
        p.bars(rgb("A8442C"), *((x - 3 - i // 5, 9 + h - i, 6 + i // 5, 1) for i in range(h)))
        p.bars(rgb("5E2620"), *((x - 3 - i // 5, 9 + h - i, 6 + i // 5, 1)
                                for i in range(0, h, 3)))
    p.bars(LEAF, (1, 11, 2, 2), (4, 11, 2, 3), (25, 10, 2, 2), (28, 10, 1, 3))


def carpet(p):
    """All that is left: a carpet and ten coins."""
    beach(p)
    p.palm(21, 17)
    red, pale = rgb("B83E30"), rgb("F0C878")
    p.bars(red, *((1 + i // 2, 3 + i, 19, 1) for i in range(7)))
    p.bars(pale, (3, 4, 17, 1), (5, 8, 16, 1), (7, 6, 2, 1), (11, 6, 2, 1), (15, 6, 2, 1))
    p.bars(pale, *((x + i // 2, 3 + i, 1, 1) for i in range(0, 7, 2) for x in (0, 20)))
    p.bars(rgb("FFE07A"), (21, 3, 2, 1), (21, 5, 2, 1), (24, 3, 2, 1), (27, 4, 2, 1), (25, 5, 2, 1),
           light=True)


def rings(p):
    """An island like a ring, and palms on it."""
    p.bars(rgb("5CD0C8"), (5, 4, 20, 5), (8, 3, 14, 7))
    p.bars(SAND, (4, 0, 22, 2), (1, 2, 5, 3), (24, 2, 5, 3), (0, 5, 4, 4), (26, 5, 4, 4),
           (2, 9, 6, 2), (22, 9, 6, 2), (6, 10, 18, 2))
    p.bars(LEAF, (6, 1, 5, 1), (18, 1, 5, 1), (1, 6, 2, 3), (27, 6, 2, 3), (9, 11, 5, 1),
           (18, 11, 4, 1))
    for x, y, h in ((5, 10, 9), (14, 11, 11), (23, 10, 8)):
        p.bars(BARK_SHADE, (x, y, 1, h))
        p.bars(LEAF, (x - 4, y + h, 9, 1), (x - 3, y + h + 1, 3, 1), (x + 1, y + h + 1, 3, 1),
               (x - 5, y + h - 1, 2, 1), (x + 4, y + h - 1, 2, 1))
        p.bars(LEAF_SHADE, (x - 2, y + h - 1, 1, 1), (x + 2, y + h - 1, 1, 1))


def judge(p):
    """He sits on a carpet under a roof of leaves, with a book."""
    beach(p)
    for x in (3, 25):
        p.bar(x, 3, 2, 15, WOOD)
    p.bars(LEAF, *((1 + i, 18 + i, 28 - 2 * i, 1) for i in range(5)))
    p.bars(LEAF_SHADE, (1, 18, 28, 1), *((x, 17, 1, 1) for x in range(2, 28, 3)))
    p.bars(rgb("B83E30"), (6, 3, 18, 2))
    p.bars(GOLD, (6, 3, 18, 1))
    p.art(SITTER, 8, 5, dict(MAN, c=rgb("3E5A9A"), d=rgb("26386A")))
    p.bars(CLOTH, (18, 7, 5, 3))
    p.bars(DARK, (20, 7, 1, 3), (18, 5, 5, 2))


def little_island(p):
    """One house, one boat, a few palms."""
    p.bars(SAND, (4, 0, 22, 3), (7, 3, 16, 1))
    p.bars(SAND_SHADE, (4, 0, 22, 1))
    p.palm(7, 16)
    p.palm(22, 13)
    p.bars(rgb("D8B064"), (11, 4, 9, 6))
    p.bars(rgb("946C34"), (9, 10, 13, 2), (11, 12, 9, 2), (13, 14, 5, 1))
    p.bars(DARK, (14, 4, 3, 4))
    hull(p, 0, 0, 9, 2)
    p.bars(SHINE, (24, 0, 6, 1), (9, 0, 5, 1))


def mountain(p):
    """A mountain like a column of smoke, out of the clouds."""
    for i in range(24):
        half = max(1, round((24 - i) * 0.42 + (3 if i < 6 else 0)))
        p.bars(rgb("4E7A8A"), (15 - half, i, 2 * half, 1))
        p.bars(rgb("355A72"), (15 + (i % 3), i, max(1, half - i % 3), 1))
    p.bars(LEAF_SHADE, (6, 1, 5, 2), (10, 4, 3, 2), (17, 2, 6, 1))
    p.discs(rgb("E8EEF8"), (5, 11, 3), (10, 10, 3), (22, 13, 3), (26, 12, 2.5))
    p.bars(rgb("B4C4DC"), (2, 8, 12, 1), (19, 10, 9, 1))
    p.bars(SHINE, (0, 0, 5, 1), (24, 0, 6, 1))


def wreck(p):
    """The ship lies on its side. One man waits for the morning."""
    p.bars(HULL, *((1 + i, 8 - i, 22 - i, 1) for i in range(9)))
    p.bars(PLANK, (1, 8, 22, 1), (4, 5, 17, 1))
    p.bars(DARK, (11, 1, 5, 4), (12, 5, 2, 1), (17, 6, 3, 2))
    p.bars(WOOD, *((14 + i // 2, 9 + i, 2, 1) for i in range(14)), (20, 23, 1, 2), (23, 10, 5, 1))
    p.bars(CLOTH, (17, 14, 5, 4), (18, 12, 3, 2), (19, 18, 3, 2))
    p.bars(rgb("B8A48C"), (17, 14, 5, 1), (18, 12, 1, 1))
    p.art("..tt. .tttt ..fff .cccc ccccc cdccc".split(), 4, 9, MAN)
    p.bars(SHINE, (0, 0, 8, 1), (20, 0, 9, 1), (23, 2, 5, 1))


def drums(p):
    """A ship with a drum: this is how ships say hello here."""
    hull(p, 0, 0, 29, 5)
    skin, red = rgb("FFF0D0"), rgb("B83E30")
    p.bars(red, (12, 6, 13, 9), (11, 8, 15, 5))
    p.bars(skin, (12, 14, 13, 2), (13, 16, 11, 1))
    p.bars(GOLD, (11, 13, 15, 1), (12, 6, 13, 1), *((13 + i * 3, 8 + i % 2 * 3, 2, 1)
                                                   for i in range(4)))
    p.art(STANDING, 3, 6, dict(MAN, c=rgb("3E7A9A"), d=rgb("24506A")))
    p.bars(WOOD, *((8 + i, 12 + i, 2, 1) for i in range(5)))
    p.bars(rgb("FFE9A8"), (17, 19, 1, 3), (12, 18, 2, 1), (11, 19, 1, 2), (22, 18, 2, 1),
           (24, 19, 1, 2), light=True)


def sumatra(p):
    """Green hills, and a boat full of coconuts."""
    p.discs(LEAF_SHADE, (20, 3, 10), (9, 2, 7))
    p.discs(LEAF, (18, 5, 8), (8, 3, 5.5))
    p.bars(WATER, (0, 0, 30, 2))
    for x, y, h in ((12, 9, 8), (22, 11, 9)):
        p.bars(BARK_SHADE, (x, y, 1, h))
        p.bars(rgb("7CBC5C"), (x - 3, y + h, 7, 1), (x - 4, y + h - 1, 2, 1), (x + 3, y + h - 1, 2, 1),
               (x - 1, y + h + 1, 3, 1))
    hull(p, 0, 0, 20, 3)
    nut = rgb("8A5630")
    p.bars(nut, (5, 3, 3, 3), (9, 3, 3, 3), (13, 3, 3, 3), (7, 6, 3, 2), (11, 6, 3, 2))
    p.bars(rgb("D8A868"), (5, 5, 1, 1), (9, 5, 1, 1), (13, 5, 1, 1), (7, 7, 1, 1), (11, 7, 1, 1))


def quiet_sea(p):
    """No wind. The sails hang down, and many men pull the oars."""
    p.bars(rgb("3C86A0"), (0, 0, 30, 3))
    p.bars(HULL, *((1 + i, 8 - i, 28 - 2 * i, 1) for i in range(5)))
    p.bars(PLANK, (1, 8, 28, 1), (0, 9, 4, 2), (26, 9, 4, 2))
    p.bars(DARK, (15, 9, 1, 15))
    p.bars(CLOTH, (10, 20, 11, 1), (11, 16, 4, 4), (16, 15, 4, 5), (12, 14, 2, 2))
    p.bars(rgb("B8A48C"), (14, 16, 1, 4), (19, 15, 1, 4))
    for x in range(5, 26, 4):
        p.bars(MAN["t"], (x, 10, 2, 1))
        p.bars(MAN["f"], (x, 9, 2, 1))
        p.bars(WOOD, *((x - i // 2, 6 - i, 1, 1) for i in range(6)))
    p.bars(SHINE, *((x, 0, 3, 1) for x in range(1, 28, 5)))


def zaitun(p):
    """The great harbour: a tower with many roofs, and masts, and masts."""
    red, roof = rgb("B84A34"), rgb("3E8A7A")
    for i in range(5):
        half = 6 - i
        p.bars(red, (22 - half + 1, i * 4, 2 * half - 2, 3))
        p.bars(roof, (22 - half - 1, i * 4 + 3, 2 * half + 2, 1))
        p.bars(LAMP, (21, i * 4 + 1, 2, 1), light=True)
    p.bars(GOLD, (22, 20, 1, 4))
    for x, h in ((1, 14), (5, 18), (9, 15), (13, 19)):
        p.bars(DARK, (x, 4, 1, h))
        p.bars(rgb("D8784A"), *((x + 1, 7 + i, 3 - (i > h - 9), 1) for i in range(h - 6)))
        p.bars(rgb("7A3428"), *((x + 1, 7 + i, 3, 1) for i in range(0, h - 7, 3)))
    hull(p, 0, 0, 18, 4)
    p.bars(SALT, (4, 2, 1, 1), (8, 2, 1, 1), (12, 2, 1, 1))
    p.bars(SALT_SHADE, (0, 0, 4, 1), (26, 0, 4, 1))
    p.bars(mix(FIRE, RED, 0.4), (1, 18, 2, 1), (5, 22, 2, 1), (9, 19, 2, 1), (13, 23, 2, 1))


PLACES = Places(
    ("jidda", jidda), ("red sea", red_sea), ("hut on the beach", hut), ("rocks", rocks),
    ("mogadishu", mogadishu), ("mombasa", mombasa), ("kilwa", kilwa), ("zafar", zafar),
    ("island of birds", birds), ("calicut", calicut), ("beach", carpet), ("rings", rings),
    ("judge", judge), ("little island", little_island), ("mountain", mountain),
    ("broken ship", wreck), ("river of drums", drums), ("sumatra", sumatra),
    ("quiet sea", quiet_sea), ("zaitun", zaitun))
