"""A small picture for each of the 20 steps of Night Rain (docs/design/story-noir.md): things
that stand on the window sill, or in the street before the start. No UI imports."""
from parasang.scenes.city import CAT_SLEEPS, CAT_SMALL
from parasang.scenes.hours import rgb
from parasang.scenes.pen import GOLD, Places

RED, DEEP, FLAME = rgb("D2222E"), rgb("8A1420"), rgb("FF6A58")
PAPER, LINE, WHITE = rgb("F4EFE4"), rgb("8C93A4"), rgb("F0ECE4")
WOOD, WOOD_DARK, STEEL = rgb("8A5A3C"), rgb("50342A"), rgb("5C6A80")
NIGHT, NIGHT_LIGHT, WARM = rgb("141E34"), rgb("4A6C98"), rgb("FFC860")
SKIN, HAIR, PULLOVER = rgb("B07E62"), rgb("15131A"), rgb("4A5668")
BLACK, EYE, RIM = rgb("05060A"), rgb("FFE27A"), rgb("6C7E9C")


def cat(p, x, y, flip=False):
    p.art(CAT_SMALL, x, y, {"#": BLACK, "e": EYE}, flip)
    p.bars(RIM, *((x + (7 if flip else 1), y + i, 1, 1) for i in range(0, 5)))


def asleep(p, x, y, flip=False):
    p.art(CAT_SLEEPS, x, y, {"#": BLACK, "w": WHITE}, flip)
    p.bars(RIM, (x + (5 if not flip else 6), y + 5, 5, 1))


def eyes(p, x, y):
    p.bars(EYE, (x, y, 2, 2), (x + 4, y, 2, 2), light=True)


def sheet_of(p, x, y, w, h, lines=True):
    p.bars(PAPER, (x, y, w, h))
    if lines:
        p.bars(LINE, *((x + 2, y + q, w - 4 - q % 4, 1) for q in range(2, h - 1, 2)))


def folder(p):
    """Eighty empty pages."""
    p.bars(PAPER, (6, 2, 19, 21))
    p.bars(DEEP, (3, 0, 23, 2), (3, 0, 2, 22))
    p.bars(RED, (5, 0, 20, 19), (5, 19, 8, 2))
    p.bars(FLAME, (5, 18, 20, 1), (5, 20, 8, 1))
    p.bars(PAPER, (10, 9, 10, 5))
    p.bars(LINE, (12, 11, 6, 1))


def first_page(p):
    """Two yellow eyes saw it."""
    p.bars(NIGHT, (13, 8, 16, 17), (15, 6, 12, 1), (15, 25, 12, 1))
    eyes(p, 18, 17)
    sheet_of(p, 2, 0, 15, 20)
    p.bars(RED, (4, 16, 3, 2))


def open_window(p):
    """Only the rain comes in."""
    p.bars(WOOD, (2, 0, 20, 25))
    p.bars(NIGHT_LIGHT, (4, 2, 16, 21))
    p.bars(PAPER, *((x, y, 1, 3) for x, y in ((6, 18), (9, 12), (15, 19), (17, 14), (7, 6))))
    p.bars(WOOD_DARK, (22, 1, 7, 22))
    p.bars(NIGHT, (23, 3, 5, 18))
    p.bars(WOOD, (22, 12, 7, 1), (1, 0, 22, 2))
    cat(p, 9, 2)


def wet_paws(p):
    """Small wet paws. But nobody is here."""
    p.bars(WOOD, (0, 0, 30, 14))
    p.bars(WOOD_DARK, (0, 4, 30, 1), (0, 9, 30, 1), (8, 0, 1, 4), (20, 5, 1, 4), (12, 10, 1, 4))
    for x, y in ((2, 1), (10, 5), (17, 1), (24, 8)):
        p.bars(rgb("A8D4F0"), (x, y, 4, 2), (x - 1, y + 3, 1, 1), (x + 1, y + 4, 1, 1),
               (x + 3, y + 3, 1, 1))
    p.bars(NIGHT, (20, 14, 10, 11))
    p.bars(WOOD, (19, 14, 1, 11))


def cold_tea(p):
    """With a black hair in it."""
    p.bars(PAPER, (5, 3, 16, 14), (7, 1, 12, 2), (21, 12, 4, 2), (24, 7, 2, 6), (21, 6, 4, 2))
    p.bars(LINE, (5, 3, 3, 12), (2, 0, 22, 1))
    p.bars(rgb("9A5A2C"), (6, 16, 14, 1))
    p.bars(BLACK, (12, 17, 1, 3), (13, 20, 1, 2), (14, 22, 3, 1), (17, 21, 1, 1))


def lights_out(p):
    """The cat can see me."""
    p.bars(BLACK, (1, 0, 28, 24))
    p.bars(STEEL, (1, 24, 28, 1), (1, 0, 1, 24))
    p.bars(STEEL, (15, 19, 1, 5), (13, 17, 5, 2), (14, 15, 3, 2))
    eyes(p, 12, 6)


def the_chair(p):
    """My chair is taken."""
    p.bars(WOOD_DARK, (4, 10, 3, 15), (4, 0, 2, 10), (22, 0, 2, 10))
    p.bars(WOOD, (4, 22, 4, 3), (4, 16, 4, 2), (4, 8, 21, 2))
    asleep(p, 8, 10)
    p.bars(EYE, (21, 13, 1, 1), light=True)


def red_sofa(p):
    """Half of it has a new owner."""
    p.bars(DEEP, (3, 2, 24, 15))
    p.bars(RED, (4, 9, 22, 8), (0, 2, 5, 10), (25, 2, 5, 10), (4, 4, 22, 4))
    p.bars(FLAME, (4, 16, 22, 1), (0, 11, 5, 1), (25, 11, 5, 1), (5, 7, 20, 1))
    p.bars(DEEP, (15, 8, 1, 8), (15, 4, 1, 3))
    p.bars(BLACK, (3, 0, 2, 2), (25, 0, 2, 2))
    asleep(p, 10, 8)


def taxi(p):
    """Through the rain, to buy some paper."""
    yellow = rgb("F0B830")
    p.bars(yellow, (0, 3, 30, 6), (7, 9, 15, 5))
    p.bars(rgb("FFE08A"), (0, 8, 30, 1), (7, 13, 15, 1))
    p.bars(NIGHT, (9, 9, 5, 4), (15, 9, 5, 4))
    p.bars(BLACK, (4, 0, 6, 5), (20, 0, 6, 5), *((x, 6, 2, 1) for x in range(1, 28, 4)))
    p.bars(STEEL, (6, 1, 2, 2), (22, 1, 2, 2))
    p.bars(PAPER, (12, 14, 5, 2), (28, 5, 2, 2), light=True)
    p.bars(RED, (0, 5, 1, 2), light=True)
    p.bars(rgb("A8D4F0"), *((x, y, 1, 3) for x, y in ((3, 20), (9, 17), (16, 21), (22, 18), (27, 22))))


def other_window(p):
    """Somebody else is working late. We wave."""
    p.bars(STEEL, (3, 0, 24, 25))
    p.bars(WARM, (5, 2, 20, 21), light=True)
    p.bars(rgb("4A2A4A"), (10, 2, 10, 8))
    p.bars(SKIN, (12, 10, 6, 5), (20, 13, 2, 3))
    p.bars(rgb("4A2A4A"), (18, 8, 3, 2), (20, 9, 2, 4))
    p.bars(rgb("6A2E1E"), (11, 14, 8, 3), (11, 9, 2, 6))
    p.bars(STEEL, (5, 18, 20, 1))


def lost_page(p):
    """The cat is lying on it."""
    p.bars(PAPER, (0, 0, 29, 3), (2, 3, 26, 1))
    p.bars(LINE, (1, 1, 10, 1), (14, 1, 11, 1))
    p.bars(LINE, (1, 12, 1, 1))
    p.art(CAT_SLEEPS, 6, 4, {"#": BLACK, "w": WHITE})
    p.bars(RIM, (11, 9, 5, 1))
    p.bars(EYE, (19, 7, 1, 1), light=True)
    p.bars(RED, *((13, y, 2, h) for y, h in ((16, 2), (19, 3))), (11, 24, 4, 2), (15, 21, 2, 3),
           (9, 22, 2, 2))


def thunder(p):
    """Something warm is under my desk."""
    p.bars(STEEL, (6, 20, 18, 4), (9, 24, 11, 2), (4, 20, 22, 2))
    p.bars(rgb("FFF0A0"), (16, 17, 3, 3), (14, 14, 5, 3), (15, 12, 2, 2), (14, 11, 1, 1), light=True)
    p.bars(WOOD, (0, 9, 13, 2), (18, 9, 12, 2))
    p.bars(WOOD_DARK, (1, 0, 2, 9), (27, 0, 2, 9), (13, 9, 5, 2))
    p.bars(BLACK, (9, 0, 10, 4), (16, 2, 6, 5), (16, 7, 1, 1), (20, 7, 1, 1))
    p.bars(EYE, (17, 4, 1, 1), (20, 4, 1, 1), light=True)


def halfway(p):
    """The cat sleeps through all of them."""
    p.bars(RED, (0, 0, 30, 2))
    p.bars(PAPER, (1, 2, 28, 7))
    p.bars(LINE, *((1, y, 28, 1) for y in (3, 5, 7)))
    p.bars(FLAME, (0, 9, 30, 1))
    asleep(p, 7, 10)
    p.bars(PAPER, (2, 20, 4, 1), (4, 21, 1, 1), (3, 22, 1, 1), (2, 23, 4, 1), (8, 18, 1, 1))


def open_door(p):
    """The cat looks out, and stays."""
    p.bars(WOOD_DARK, (3, 0, 18, 26))
    p.bars(WARM, (5, 0, 14, 24), light=True)
    p.bars(WOOD, (19, 0, 9, 23), (28, 1, 1, 21))
    p.bars(WOOD_DARK, (21, 13, 5, 7), (21, 3, 5, 7))
    p.bars(GOLD, (26, 11, 1, 2))
    cat(p, 7, 0)


def the_paw(p):
    """A paw lies on my hand."""
    sheet_of(p, 1, 0, 28, 7, False)
    p.bars(LINE, (4, 2, 9, 1), (4, 4, 14, 1), (18, 2, 7, 1))
    p.bars(PULLOVER, (0, 7, 11, 7))
    p.bars(SKIN, (11, 7, 8, 5), (19, 7, 4, 2), (19, 10, 3, 1))
    p.bars(BLACK, (16, 11, 6, 4), (18, 15, 6, 4), (20, 19, 7, 4), (23, 22, 6, 4))
    p.bars(WHITE, (15, 11, 2, 1), (15, 13, 2, 1))
    p.bars(RIM, (17, 15, 1, 2), (19, 19, 1, 2))


def the_scarf(p):
    """It is purring."""
    p.bars(DEEP, (1, 0, 28, 4), (3, 4, 24, 3))
    p.bars(RED, (2, 1, 12, 3), (16, 1, 12, 3), (4, 5, 9, 3), (15, 5, 11, 3), (7, 9, 16, 2))
    p.bars(FLAME, (3, 3, 10, 1), (17, 3, 10, 1), (5, 7, 7, 1), (16, 7, 9, 1), (8, 10, 14, 1))
    p.bars(BLACK, (9, 11, 11, 5), (10, 16, 9, 2), (10, 18, 2, 2), (17, 18, 2, 2))
    p.bars(EYE, (12, 14, 2, 1), (16, 14, 2, 1), light=True)
    p.bars(RED, (0, 0, 2, 1), (28, 0, 2, 2), (29, 2, 1, 2))


def quiet_hour(p):
    """Four in the morning."""
    p.discs(STEEL, (10, 15, 9))
    p.discs(PAPER, (10, 15, 7.5))
    p.bars(BLACK, (9, 15, 1, 6), *((9 + i, 14 - i // 2, 1, 1) for i in range(5)), (9, 8, 1, 1))
    p.bars(STEEL, (4, 4, 2, 3), (14, 4, 2, 3))
    asleep(p, 13, 0)
    p.bars(PAPER, (24, 12, 3, 1), (25, 13, 1, 1), (24, 14, 3, 1), (27, 18, 2, 1))


def way_up(p):
    """The whole city shines."""
    for x, h in ((0, 8), (6, 13), (24, 10)):
        p.bars(NIGHT, (x, 0, 6, h))
        p.bars(WARM, *((x + 1 + 2 * i, y, 1, 1) for i in range(2) for y in range(1, h - 1, 3)),
               light=True)
    p.bars(STEEL, (12, 0, 12, 14))
    p.bars(LINE, (12, 13, 12, 1))
    p.bars(WOOD, (14, 0, 1, 16), (19, 0, 1, 16), *((14, y, 6, 1) for y in range(2, 14, 3)))
    cat(p, 13, 14)


def lamp_out(p):
    """Nobody waits under it any more."""
    p.bars(BLACK, (11, 0, 4, 3), (12, 0, 2, 24), (12, 23, 9, 1), (18, 21, 5, 2))
    p.bars(RIM, (12, 3, 1, 20), (12, 23, 9, 1))
    p.bars(STEEL, (19, 20, 3, 1), (2, 0, 26, 1))
    p.bars(rgb("A8D4F0"), (16, 0, 9, 1), (4, 0, 5, 1))
    p.bars(PAPER, *((x, y, 1, 2) for x, y in ((4, 18), (7, 10), (25, 14), (28, 7), (17, 12))))


def first_light(p):
    """I cannot move, the cat is asleep."""
    p.bars(rgb("E8583C"), (1, 3, 28, 7), light=True)
    p.bars(rgb("FF9A5A"), (3, 10, 24, 5), light=True)
    p.bars(rgb("FFC88A"), (6, 15, 18, 5), light=True)
    p.bars(rgb("FFF0C0"), (10, 3, 11, 9), (12, 12, 7, 2), light=True)
    p.bars(NIGHT, (0, 0, 30, 3), (1, 3, 5, 7), (24, 3, 5, 9))
    p.bars(WARM, (3, 7, 1, 1), (26, 9, 1, 1), (26, 5, 1, 1), light=True)
    asleep(p, 7, 3)


PLACES = Places(
    ("red folder", folder), ("first page", first_page), ("open window", open_window),
    ("wet paws", wet_paws), ("cold tea", cold_tea), ("lights out", lights_out), ("chair", the_chair),
    ("red sofa", red_sofa), ("taxi", taxi), ("other window", other_window), ("lost page", lost_page),
    ("thunder", thunder), ("halfway", halfway), ("open door", open_door), ("paw", the_paw),
    ("scarf", the_scarf), ("quiet hour", quiet_hour), ("way up", way_up), ("street lamp", lamp_out),
    ("first light", first_light))
