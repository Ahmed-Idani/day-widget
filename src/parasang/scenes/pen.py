"""What the small pictures of the places are drawn with. No UI imports.

Each place of a story has a landmark, at most WIDE × TALL art pixels, that
stands where the travellers are going. One idea per place, big enough to know
it at once. places.py has those of the desert.
"""
from parasang.scenes.cells import disc, join
from parasang.scenes.figures import rows, sprite
from parasang.scenes.hours import lit, mix, rgb

WIDE, TALL = 30, 26

SALT, SALT_SHADE = rgb("F4F0F6"), rgb("B4B0CC")
WOOD, DARK = rgb("8A5A34"), rgb("2A1614")
LEAF, LEAF_SHADE = rgb("5C9A50"), rgb("34683E")
WATER, SHINE = rgb("3C86A0"), rgb("BFEFF0")
RED, GOLD, BREAD = rgb("C8482C"), rgb("F0C050"), rgb("DCA05A")
STONE, STONE_SHADE = rgb("A89C94"), rgb("6C625E")
BARK, BARK_SHADE = rgb("9A7458"), rgb("664838")
LAMP = rgb("FFE9A8")


MAN = {"c": rgb("8A4A3A"), "d": rgb("54282A"), "t": rgb("FFF0D8"), "f": rgb("7A4A30"),
        "s": WOOD}


class Pen:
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
        if wall is None:
            wall, side, edge = c.wall, c.side, c.edge
        else:
            wall, side, edge = (lit(c, v) for v in (wall, side, edge or mix(wall, (1, 1, 1), 0.4)))
        put = self.sheet.rect
        top = self.ground - h + 1
        put(self.x + x, top, w, h, wall)
        put(self.x + x + w - max(1, w // 5), top, max(1, w // 5), h, side)
        put(self.x + x, top, w, 1, edge, 0.7)
        if teeth:
            self.sheet.cells([(self.x + x + i, top - 1, 2, 1) for i in range(0, w - 1, 3)], wall)

    def palm(self, x, h):
        self.bars(BARK_SHADE, *((x + (i > h * 0.6), i, 2, 1) for i in range(h)))
        self.bars(LEAF, (x - 5, h, 5, 1), (x + 2, h, 6, 1), (x - 3, h + 1, 9, 1),
                  (x - 6, h - 2, 2, 2), (x + 7, h - 2, 2, 2), (x - 1, h + 2, 4, 1))
        self.bars(LEAF_SHADE, (x - 2, h - 2, 1, 2), (x + 4, h - 2, 1, 2), (x, h, 2, 1))


class Places:
    """The 20 places of one story, in order: (name without "The", its drawing(pen))."""

    def __init__(self, *places):
        self.all = places
        self._number = {name: i + 1 for i, (name, _draw) in enumerate(places)}

    def number(self, place):
        """1 to 20 for a place given by its number or its name in the story, else None."""
        if isinstance(place, str):
            name = " ".join(place.lower().replace("\N{RIGHT SINGLE QUOTATION MARK}", "'").split())
            return self._number.get(name.removeprefix("the "))
        if isinstance(place, int) and not isinstance(place, bool) and 1 <= place <= len(self.all):
            return place
        return None

    def draw(self, sheet, c, place, x, ground):
        """The landmark of place 1..20 with its left edge at x, standing at y = ground."""
        self.all[place - 1][1](Pen(sheet, c, x, ground))
