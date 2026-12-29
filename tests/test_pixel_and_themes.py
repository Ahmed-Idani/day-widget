"""Tests for the pixel-art helpers and the themes (cairo only, no display)."""
import os
import sys
import unicodedata

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pixel  # noqa: E402
import themes  # noqa: E402
from day_core import Store  # noqa: E402

cairo = pytest.importorskip("cairo")


# ───────────────────────── pixel font ─────────────────────────

def test_every_glyph_is_5_by_7():
    for ch, rows in pixel.FONT.items():
        assert len(rows) == 7, ch
        assert all(len(r) == 5 and set(r) <= {"#", "."} for r in rows), ch


@pytest.mark.parametrize("text, expected", [
    ("Wednesday", "WEDNESDAY"),
    ("mercredi", "MERCREDI"),
    ("Décembre", "DÉCEMBRE"),
    ("De\u0301cembre", "DÉCEMBRE"),    # the accent as a character of its own
    ("Août", "AOÛT"),
    ("Çarşamba", "ÇARŞAMBA"),          # Turkish
    ("ısı İzmir", "ISI İZMIR"),
    ("Straße", "STRAẞE"),              # as long as before, not STRASSE
    ("środa żółć", "ŚRODA ŻÓŁĆ"),
    ("L’été…", "L'ÉTÉ..."),
    ("Čapek, Å", "CAPEK, A"),          # an accent the font lacks is left out
    ("1/5", "1/5"),
    ("日曜日", 3 * pixel.UNKNOWN),       # letters it lacks become an empty box
    ("سَلام", 4 * pixel.UNKNOWN),        # vowel marks are no letters of their own
    ("👩\u200d💻", 2 * pixel.UNKNOWN),
    ("a\tb\u00a0c", "A B C"),
    ("\ud800", pixel.UNKNOWN),
    (42, "42"),
    ("", ""),
    (None, ""),
])
def test_normalize(text, expected):
    assert pixel.normalize(text) == expected


def test_all_english_day_and_month_names_drawable():
    import calendar
    for name in list(calendar.day_name) + list(calendar.month_name)[1:]:
        assert pixel.UNKNOWN not in pixel.normalize(name), name


ACCENTS = {
    "French": "àâäæçéèêëîïôöœùûüÿ", "Spanish": "áéíóúüñ¿¡", "German": "äöüß",
    "Portuguese": "áâãàçéêíóôõúü", "Turkish": "çğıİöşüâîû", "Polish": "ąćęłńóśźż"}


@pytest.mark.parametrize("language", list(ACCENTS))
def test_letters_with_accents_are_in_the_font(language):
    for ch in ACCENTS[language] + ACCENTS[language].upper():
        drawn = pixel.normalize(ch)
        assert pixel.UNKNOWN not in drawn, ch
        assert len(pixel.text_cells(ch)) >= 6, ch


def test_no_two_characters_look_the_same():
    looks = {}
    for ch, rows in pixel.FONT.items():
        looks.setdefault(tuple(rows), []).append(ch)
    assert [c for c in looks.values() if len(c) > 1] == []


def test_an_accent_changes_the_letter():
    for accented in "ÁÀÂÄÃĄÇĆÉÈÊËĘĞÍÌÎÏİŁÑŃÓÒÔÖÕŚŞÚÙÛÜÝŸŹŻ":
        plain = {"Ł": "L", "İ": "I"}.get(accented) or \
            unicodedata.normalize("NFD", accented)[0]
        assert pixel.FONT[accented] != pixel.FONT[plain], accented


def test_text_size():
    assert pixel.text_size("", 3) == (0, 21)
    assert pixel.text_size("A", 1) == (5, 7)
    assert pixel.text_size("AB", 2) == (22, 14)       # 2 glyphs, 1 gap


def test_text_cells_stay_in_their_box():
    cells = pixel.text_cells("16 DECEMBER")
    w, h = pixel.text_size("16 DECEMBER", 1)
    assert cells and all(0 <= c < w and 0 <= r < h for c, r in cells)


def test_draw_text_paints_pixels():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 40, 20)
    cr = cairo.Context(surf)
    pixel.draw_text(cr, "HI", 1, 1, 2, (1, 1, 1, 1), shadow=(0, 0, 0, 0.5))
    surf.flush()
    assert any(b != 0 for b in bytes(surf.get_data()))


# ───────────────────────── shapes ─────────────────────────

def test_snap():
    assert pixel.snap(7.9, 3) == 6
    assert pixel.snap(-0.5, 3) == -3
    assert pixel.snap(9, 3) == 9


def test_disc_is_round_and_on_grid():
    cells = pixel.disc_cells(30, 30, 9, 3)
    assert cells
    assert all(x % 3 == 0 and y % 3 == 0 for x, y in cells)
    assert all((x + 1.5 - 30) ** 2 + (y + 1.5 - 30) ** 2 <= 81 for x, y in cells)
    assert pixel.disc_cells(0, 0, 0, 3) == []


def test_stepped_rect_cuts_corners():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 30, 30)
    cr = cairo.Context(surf)
    pixel.stepped_rect(cr, 0, 0, 30, 30, 3, steps=3)
    cr.set_source_rgba(1, 1, 1, 1)
    cr.fill()
    surf.flush()
    data, stride = surf.get_data(), surf.get_stride()

    def alpha(x, y):
        return data[y * stride + x * 4 + 3]
    assert alpha(0, 0) == 0 and alpha(29, 29) == 0       # corners cut
    assert alpha(15, 0) == 255 and alpha(15, 15) == 255  # edges and middle filled
    assert alpha(0, 15) == 255


def test_dune_line_stays_in_band():
    for x in range(0, 330, 3):
        for t in (0, 10, 1000):
            y = pixel.dune_y(x, t, base=100, amp=9)
            assert 100 - 9.01 <= y <= 100 + 9.01


def test_worm_rises_and_dives_back():
    n = 15
    # before it surfaces and after it has gone under: nothing to draw
    assert pixel.worm_segments(-0.1, 0, 100, 50, 40, 8, n=n) == []
    assert pixel.worm_segments(1 + n * 0.034 + 0.01, 0, 100, 50, 40, 8, n=n) == []
    segs = pixel.worm_segments(0.5, 0, 100, 50, 40, 8, n=n)
    assert len(segs) == n
    head = segs[-1]
    assert head[0] == pytest.approx(50) and head[1] == pytest.approx(10)  # top of the arc
    assert head[2] == pytest.approx(8)                                    # head is widest
    assert all(y <= 50 for _x, y, _r in segs)                             # above the sand
    radii = [r for _x, _y, r in segs]
    assert radii == sorted(radii)                                         # tail → head grows


def test_ring_blocks_start_at_top_and_go_clockwise():
    blocks = pixel.ring_blocks(0, 0, 10, 4)
    assert blocks[0] == pytest.approx((0, -10))
    assert blocks[1] == pytest.approx((10, 0))
    assert blocks[2] == pytest.approx((0, 10))


# ───────────────────────── themes ─────────────────────────

SCENE_COLOURS = {
    "desert": ("sky", "dune_far", "dune_near", "grain", "moon", "worm", "sand"),
    "nightshift": ("sky", "moon", "city", "window", "wall", "sill", "rack", "rack_edge",
                   "rack_unit", "case", "case_light", "case_shade", "metal", "metal_dark",
                   "screen", "face", "face_dim"),
}


def test_themes_share_the_same_keys():
    base = set(themes.THEMES[themes.DEFAULT])
    for key, t in themes.THEMES.items():
        assert t["scene"] in SCENE_COLOURS, key       # every theme is a pixel scene
        common = base - set(SCENE_COLOURS[themes.THEMES[themes.DEFAULT]["scene"]])
        assert common <= set(t), (key, common - set(t))
        assert set(t["prio"]) == {1, 2, 3}, key
        for k in SCENE_COLOURS[t["scene"]]:
            assert k in t, (key, k)


@pytest.mark.parametrize("gone", ["frosted", "midnight"])
def test_removed_themes_fall_back_to_the_default(gone):
    """Frosted and Midnight were removed; people who picked them get Deep Desert."""
    assert gone not in themes.THEMES
    assert themes.get(gone) is themes.THEMES[themes.DEFAULT]


def test_order_lists_every_theme_once():
    assert sorted(themes.ORDER) == sorted(themes.THEMES)
    assert themes.DEFAULT in themes.THEMES


def test_unknown_theme_falls_back():
    assert themes.get("nope") is themes.THEMES[themes.DEFAULT]
    assert themes.get(None) is themes.THEMES[themes.DEFAULT]


@pytest.mark.parametrize("key", list(themes.THEMES))
def test_css_builds(key):
    css = themes.css(key)
    assert ".card" in css and "{" in css
    assert css.count("{") == css.count("}")


def test_rgb():
    assert themes.rgb("#FF0000") == (1.0, 0.0, 0.0)
    assert themes.rgb("00ff00") == (0.0, 1.0, 0.0)


def test_theme_choice_is_saved(tmp_path):
    path = str(tmp_path / "d.json")
    assert Store(path).set("theme", "desert")
    assert Store(path).settings["theme"] == "desert"
