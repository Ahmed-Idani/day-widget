"""Tests for look.py: the Look built from the settings (no GTK, no display)."""
import glob
import os
import re
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
import themes  # noqa: E402
from day_core import DEFAULT_SETTINGS, PIXELS, SIZES, clean_settings  # noqa: E402
from look import SIZE_SCALE, SIZE_W, Look, look_from_settings  # noqa: E402


def test_defaults():
    look = look_from_settings(DEFAULT_SETTINGS)
    assert isinstance(look, Look)
    assert look.theme_key == themes.DEFAULT
    assert look.theme is themes.THEMES[themes.DEFAULT]
    assert (look.px, look.scale, look.card_w, look.anim) == (3, 1.0, 330, True)


@pytest.mark.parametrize("settings", [{}, None, "oops", [], {"theme": None, "size": None}])
def test_nothing_saved_gives_the_default_look(settings):
    look = look_from_settings(settings)
    default = look_from_settings(DEFAULT_SETTINGS)
    assert (look.theme_key, look.px, look.scale, look.card_w, look.anim) == (
        default.theme_key, default.px, default.scale, default.card_w, default.anim)


@pytest.mark.parametrize("key", ["nope", "frosted", "midnight", "", 3])
def test_unknown_theme_falls_back_to_the_default(key):
    look = look_from_settings(dict(DEFAULT_SETTINGS, theme=key))
    assert look.theme_key == themes.DEFAULT
    assert look.theme is themes.THEMES[themes.DEFAULT]


@pytest.mark.parametrize("key", list(themes.THEMES))
def test_every_theme(key):
    look = look_from_settings(dict(DEFAULT_SETTINGS, theme=key))
    assert look.theme_key == key and look.theme is themes.THEMES[key]


@pytest.mark.parametrize("size", SIZES)
def test_every_size(size):
    look = look_from_settings(dict(DEFAULT_SETTINGS, size=size))
    assert look.card_w == SIZE_W[size] and look.scale == SIZE_SCALE[size]


def test_sizes_grow():
    widths = [look_from_settings({"size": s}).card_w for s in ("s", "m", "l")]
    scales = [look_from_settings({"size": s}).scale for s in ("s", "m", "l")]
    assert widths == sorted(widths) and scales == sorted(scales)


def test_every_size_the_store_accepts_has_a_width():
    assert set(SIZES) == set(SIZE_W) == set(SIZE_SCALE)


@pytest.mark.parametrize("size", ["xxl", "", None, 1])
def test_unknown_size_falls_back_to_medium(size):
    look = look_from_settings({"size": size})
    assert (look.card_w, look.scale) == (SIZE_W["m"], SIZE_SCALE["m"])


@pytest.mark.parametrize("px", PIXELS)
def test_every_pixel_size(px):
    assert look_from_settings(dict(DEFAULT_SETTINGS, pixel=px)).px == px


@pytest.mark.parametrize("px", [None, "3", True, 0, -2, 2.5])
def test_odd_pixel_size_falls_back(px):
    assert look_from_settings({"pixel": px}).px == 3


@pytest.mark.parametrize("anim", [True, False])
def test_animations(anim):
    assert look_from_settings(dict(DEFAULT_SETTINGS, anim=anim)).anim is anim


def test_a_settings_file_from_the_future_still_gets_a_look():
    look = look_from_settings(clean_settings({"theme": "neon", "size": "xxl", "anim": "maybe",
                                              "pixel": 9, "tz": "Moon/Base"}))
    assert (look.theme_key, look.px, look.card_w, look.anim) == (themes.DEFAULT, 3, 330, True)


def test_installer_copies_every_module():
    """Every .py next to day_widget.py is imported by the app: install.sh must copy it."""
    with open(os.path.join(ROOT, "install.sh"), encoding="utf-8") as f:
        installed = set(re.search(r"^for f in (.+?); do$", f.read(), re.M).group(1).split())
    modules = {os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "*.py"))}
    assert installed == modules - {"day_widget.py"}
