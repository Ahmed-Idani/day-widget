"""What a page draws on: a Sheet of art pixels with words, plates and signs, and the places where
something can be clicked. No UI toolkit.

All sizes are in art pixels. A name the pixel font can't write (Arabic, Japanese) becomes a Label:
the UI writes it with a font of the system, in the same place and size.
"""
from dataclasses import dataclass

from parasang.art import pixel
from parasang.scenes.cells import Sheet
from parasang.scenes.hours import AMBER, TEAL, mix, rgb
from parasang.scenes.plates import fit_text, plate, write

INK, DARK = rgb("FFE2B0"), rgb("0A0618")
RED = rgb("FF9A7A")
SIGNS = {
    "clock": "..#####.. .#.....#. #...#...# #...#...# #...###.# #.......# #.......# .#.....#. ..#####..",
    "bars": ".......## .......## ....##.## ....##.## ....##.## .##.##.## .##.##.## .##.##.## .##.##.##",
    "people": ".##...##. .##...##. ......... .##...##. ######### ######### ######### ##.###.## ##.###.##",
    "gear": "..#.#.#.. .#######. ###...### .#.....#. ##.....## .#.....#. ###...### .#######. ..#.#.#..",
    "small": "######### #.......# #.......# #..####.# #..####.# #..####.# #.......# ######### .........",
    "big": "####.#### #.......# #.......# #.......# ......... #.......# #.......# #.......# ####.####",
    "glass": "####### .#...#. .#.#.#. ..###.. ...#... ..#.#.. .#.#.#. .#####. #######",
    "pen": "......##. .....#### ....#.### ...#...#. ..#...#.. .#...#... #.#.#.... ##.#..... ###......",
    "ok": "......... .......## ......##. #....##.. ##..##... .####.... ..##..... ......... .........",
    "up": "...#... ..###.. .##.##. ##.#.## ...#... ...#... ...#... ...#... .......",
    "down": "....#.... ....#.... ....#.... .#..#..#. ..#.#.#.. ...###... ....#.... ......... #########",
    "dots": "......... ......... ......... ##..#..## ##..#..## ......... ......... ......... .........",
    "left": "...# ..## .### ### .### ..## ...#",
    "right": "#... ##.. ###. #### ###. ##.. #...",
    "back": "....#.... ...##.... ..####### .######## ..####### ...##.... ....#.... ......... .........",
}
# Small letters for the words under the signs, three wide and five high.
SMALL = {" ": "... ... ... ... ...", "E": "### #.. ##. #.. ###", "G": "### #.. #.# #.# ###", "I": "### .#. .#. .#. ###",
         "M": "#.# ### ### #.# #.#", "N": "##. #.# #.# #.# #.#", "O": "### #.# #.# #.# ###", "P": "### #.# ### #.. #..",
         "R": "##. #.# ##. #.# #.#", "S": "### #.. ### ..# ###", "T": "### .#. .#. .#. .#.", "U": "#.# #.# #.# #.# ###",
         "Y": "#.# #.# ### .#. .#."}
PLAY = "#.. ##. ### ##. #.."


@dataclass(frozen=True)
class Spot:
    """Something to click. run() does it. key stays the same from one drawing to the next, so the
    keyboard's place is not lost. says: for screen readers, and shown when the mouse rests."""
    key: str
    box: tuple                      # (x, y, w, h) in art pixels
    says: str
    run: object
    back: object = None             # a click with the other button, if it can go back


@dataclass(frozen=True)
class Label:
    text: str
    box: tuple
    colour: tuple
    align: str                      # "left", "center" or "right"
    k: int                          # as high as pixel letters of this size


@dataclass(frozen=True)
class Field:
    """A line to type in. There is at most one. run(text) takes it (Enter), leave() ends it (Esc)."""
    key: str
    box: tuple
    text: str                       # what is in it at first
    hint: str
    says: str
    run: object
    leave: object
    most: int = 200                 # letters
    align: str = "center"
    typed: object = None            # typed(text) after each key; may answer with another text
    keep: bool = False              # another click takes what was typed, too
    enter: object = None            # enter(text), if Enter does more than a click elsewhere


@dataclass(frozen=True)
class Slider:
    """Something to pull up and down. grab(y, first): the mouse is there, first when it was just
    pressed. True if that changed something."""
    box: tuple
    grab: object


@dataclass(frozen=True)
class Image:
    name: str                       # a file in assets/
    box: tuple                      # in pixels of the screen: x, y, w, h


def odd(text):
    """Whether the pixel font lacks letters of this text."""
    return pixel.UNKNOWN in pixel.normalize(text)


def wrap(text, room):
    """The text in lines of at most so many letters."""
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > room:
            lines.append("")
        lines[-1] = (lines[-1] + " " + word).strip()
        while len(lines[-1]) > room:
            lines[-1:] = [lines[-1][:room], lines[-1][room:]]
    return [line for line in lines if line]


class Paper:
    """c: the colours of the hour (src/parasang/scenes/hours.py). rim: how wide a border the scene has."""

    def __init__(self, w, h, s, c, awake=True, rim=0):
        self.sheet, self.w, self.h, self.s, self.c = Sheet(w, h, s), w, h, s, c
        self.rim = rim
        self.bright = getattr(c, "light", False) is True        # a page of light paper: dark letters
        self.ink = rgb("3A1A12") if self.bright else INK        # for what stands on the bare picture
        self.awake = awake          # somebody points at the card: faint things show themselves
        self.spots, self.labels, self.images, self.field, self.slider = [], [], [], None, None

    # ── words ──
    def text(self, text, x, y, k=1, colour=INK, align="left", room=None, shadow=True):
        """Write a line. x: its left, middle or right. Returns its width."""
        room = room or {"left": self.w - x, "right": x}.get(align, 2 * min(x, self.w - x))
        if odd(text):
            left = x - {"left": 0, "center": room // 2, "right": room}[align]
            self.labels.append(Label(" ".join(text.split()), (left, y - 1, room, 7 * k + 2), colour, align, k))
            return room
        text, k = fit_text(text, room, k)
        wide = pixel.text_size(text, k)[0]
        write(self.sheet, text, x - {"left": 0, "center": wide // 2, "right": wide}[align], y, k, colour,
              DARK if shadow else None)
        return wide

    def lines(self, text, x, y, room, colour=INK, align="center", step=11):
        """Write a text over several lines. Returns the y after it."""
        for line in wrap(text, (room + 1) // pixel.ADVANCE):
            self.text(line, x, y, 1, colour, align, room)
            y += step
        return y

    def height(self, text, room, step=11):
        return step * len(wrap(text, (room + 1) // pixel.ADVANCE))

    # ── things to click ──
    def spot(self, key, box, says, run, back=None):
        self.spots.append(Spot(key, box, says, run, back))

    def plate(self, key, label, x, y, w, h, says, run, on=True, colour=AMBER, k=2):
        """A button. on: the lit one, of which a page has one at most."""
        if not on:                      # by day the sand behind it is as bright as the letters
            self.panel(x, y, w, h, 0.5 * (1 - self.c.stars) + 0.08)
        plate(self.sheet, x, y, w, h, label, colour if on else INK, on, k)
        self.spot(key, (x, y, w, h + (3 if on else 0)), says, run)

    def pair(self, y, *buttons, h=13, gap=5):
        """Buttons side by side in the middle: (key, word, says, run, on)."""
        wide = [pixel.text_size(word, 1)[0] + 14 for _key, word, *_ in buttons]
        x = (self.w - sum(wide) - gap * (len(wide) - 1)) // 2
        for w, (key, word, says, run, on) in zip(wide, buttons):
            self.plate(key, word, x, y, w, h, says, run, on, k=1)
            x += w + gap

    def picture(self, name, x, y, colour=INK, a=1.0):
        """One of SIGNS. Returns its width."""
        rows = SIGNS[name].split()
        self.sheet.cells([(x + i, y + j, 1, 1) for j, row in enumerate(rows)
                          for i, ch in enumerate(row) if ch == "#"], colour, a)
        return len(rows[0])

    def sign(self, key, name, x, y, says, run, colour=None, a=1.0, room=6, word=""):
        """word: stands under it."""
        colour, a = colour or self.ink, min(1.0, a * (1.7 - 0.7 * self.c.stars))
        w = self.picture(name, x, y, colour, a)
        if word:
            wide = 4 * len(word) - 1
            self.sheet.cells([(x + w // 2 - wide // 2 + 4 * n + i, y + 12 + j, 1, 1) for n, ch in enumerate(word.upper())
                              for j, row in enumerate(SMALL[ch].split()) for i, dot in enumerate(row) if dot == "#"],
                             colour, a)
            self.spot(key, (x + w // 2 - 15, y - 4, 31, 24), says, run)
            return
        self.spot(key, (x - room, y - room, w + 2 * room, 9 + 2 * room), says, run)

    def panel(self, x, y, w, h, a=0.88):
        """Something to read stands on this."""
        self.sheet.cells(((x + 1, y, w - 2, 1), (x, y + 1, w, h - 2), (x + 1, y + h - 1, w - 2, 1)), DARK, a)

    def entry(self, *args, **more):
        self.field = Field(*args, **more)
        x, y, w, h = self.field.box
        self.sheet.rect(x, y, w, h, DARK, 0.75)
        self.sheet.rect(x, y + h - 1, w, 1, AMBER)

    def close(self):
        self.sheet.close()
        return self


def dim(colour, a=0.6):
    return mix(DARK, colour, a)


__all__ = ["AMBER", "DARK", "INK", "RED", "TEAL", "Field", "Image", "Label", "Paper", "Spot", "dim",
           "fit_text", "odd", "wrap"]
