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


SIZES = {"s": Size(2, (300, 354), (300, 60)),
         "m": Size(2, (360, 424), (352, 64)),
         "l": Size(3, (540, 636), (528, 96))}


@dataclass(frozen=True, eq=False)
class Look:
    key: str                        # in scenes.THEMES, always a known one
    size: Size
    anim: bool
    theme: dict                     # the colours of the robot's room

    @property
    def px(self):
        return self.size.s


def look_of(settings):
    """Missing or unknown values are the usual ones."""
    key = settings.get("theme")
    return Look(key if key in THEMES else "desert", SIZES.get(settings.get("size")) or SIZES["m"],
                bool(settings.get("anim", True)), robot_colours.COLOURS)
