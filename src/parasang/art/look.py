"""The look of the widget, from the saved settings: the theme, the size, moving or not. No UI.

A size is a number of art pixels and how big one is on the screen, so everything stays sharp.
M and L show the same picture, S a slightly smaller one.
"""
from dataclasses import dataclass

from parasang.scenes import robot_colours
from parasang.scenes import THEMES


@dataclass(frozen=True)
class Size:
    s: int                          # one art pixel, in pixels of the screen
    card: tuple                     # (width, height) of the window, in pixels of the screen
    mini: tuple                     # the same of the small window


SIZES = {"s": Size(2, (300, 368), (300, 60)),
         "m": Size(2, (360, 438), (352, 64)),
         "l": Size(3, (540, 657), (528, 96))}


@dataclass(frozen=True, eq=False)
class Look:
    key: str                        # in scenes.THEMES, always a known one
    size: Size
    anim: bool
    theme: dict                     # the colours of the robot's room

    @property
    def px(self):
        return self.size.s


def fitting(name, room, small=False):
    """The size called name, or the largest below it that fits in room (width, height).

    A big window on a small screen with 150 % scaling would have its buttons outside.
    """
    names = list(SIZES)
    name = name if name in SIZES else "m"
    for size in (SIZES[n] for n in names[names.index(name)::-1]):
        if room is None or all(a <= b for a, b in zip(size.mini if small else size.card, room)):
            return size
    return SIZES[names[0]]


def look_of(settings, room=None, small=False):
    """Missing or unknown values are the usual ones. room: the (width, height) there is on the screen."""
    key = settings.get("theme")
    return Look(key if key in THEMES else "desert", fitting(settings.get("size"), room, small),
                bool(settings.get("anim", True)), robot_colours.COLOURS)
