"""The current look of the widget, built from the saved settings. No GTK, no Qt.

One `Look` holds everything the drawing code needs to know about the user's
choices: the theme palette, the size of an art pixel, the text scale, the
card width and whether animations run. The UI builds a new one whenever the
settings change and hands it to whatever draws (widgets, scenes, CSS), so
nothing reads the look from module globals.
"""
from dataclasses import dataclass

import themes

SIZE_W = {"s": 296, "m": 330, "l": 380}        # card width, in screen pixels
SIZE_SCALE = {"s": 0.9, "m": 1.0, "l": 1.15}   # text and ring size
DEFAULT_SIZE = "m"
DEFAULT_PIXEL = 3


@dataclass(frozen=True, eq=False)
class Look:
    theme_key: str      # key in themes.THEMES, always a known one
    theme: dict         # that theme's palette (themes.THEMES[theme_key])
    px: int             # size of one art "pixel", in screen pixels
    scale: float        # text and ring size
    card_w: int         # card width, in screen pixels
    anim: bool          # animations on?


def look_from_settings(settings):
    """The Look for a settings dict (Store.settings). Missing or unknown values
    fall back to the defaults, so an old or odd file still gets a usable look."""
    settings = settings if isinstance(settings, dict) else {}
    key = settings.get("theme")
    if key not in themes.THEMES:
        key = themes.DEFAULT
    size = settings.get("size")
    if size not in SIZE_W:
        size = DEFAULT_SIZE
    px = settings.get("pixel")
    if not isinstance(px, int) or isinstance(px, bool) or px < 1:
        px = DEFAULT_PIXEL
    anim = settings.get("anim", True)
    return Look(theme_key=key, theme=themes.get(key), px=px, scale=SIZE_SCALE[size],
                card_w=SIZE_W[size], anim=bool(anim))
