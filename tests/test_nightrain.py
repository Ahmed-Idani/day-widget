"""Night Rain: what only this theme has. The rest is in test_stage.py."""
import os
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parasang.art import pixel  # noqa: E402
from parasang.scenes import city, digits, nightrain  # noqa: E402
from parasang.scenes.cells import Sheet, box, cut, join  # noqa: E402
from parasang.scenes.hours import STEPS, step_of  # noqa: E402
from parasang.scenes.nightrain import NightRainScene, colours  # noqa: E402
from parasang.scenes.stage import GOAL_S, RARE_S  # noqa: E402
from test_stage import NOW, SIZES, card, drawing, layout  # noqa: E402

INSIDE = ("running", "break", "rest")


def painted(sheet, h):
    """All cells of a closed sheet, as a mask."""
    s, out = sheet.s, [0] * h
    for _colour, cells in sheet.steps:
        for x, y, w, hh in cells:
            out = join(out, box(h, x // s, y // s, w // s, hh // s))
    return out


def kept(scene, name):
    return {key: sheet for key, (_k, sheet) in scene._kept.items()
            if (key[0] if isinstance(key, tuple) else key) == name}


@pytest.mark.parametrize("size", SIZES, ids=str)
@pytest.mark.parametrize("state", ["idle", "running", "break"])
def test_the_rain_never_covers_the_time_or_the_name(size, state):
    scene, host = card("nightrain", replace(NOW, state=state), size)
    for _ in range(6):
        drawing(scene)
        host.t += 0.5
    lay = layout(scene)
    time = box(lay.h, lay.x, lay.top, lay.wide, 5 * lay.k)
    half = pixel.text_size(lay.name, lay.name_k)[0] // 2 if lay.name else 0
    name = box(lay.h, lay.w // 2 - half, lay.name_y, 2 * half, lay.name_h)
    pictures = kept(scene, "rain")
    assert len(pictures) == (1 if state == "idle" else city.STEPS)
    for sheet in pictures.values():
        drops = painted(sheet, lay.h)
        assert cut(drops, join(time, name)) == drops


def test_the_rain_falls_without_a_jump():
    """Every drop is a bit lower in the next picture, and the last one is followed by the first."""
    h, w = 200, 180
    everywhere = [(1 << w) - 1] * h
    masks = []
    for phase in range(city.STEPS + 1):
        sheet = Sheet(w, h, 1)
        city.rain(sheet, colours(0), phase, everywhere, h)
        masks.append(painted(sheet.close(), h))
    assert masks[0][10:] == masks[-1][10:]
    assert len({tuple(m) for m in masks[:-1]}) == city.STEPS
    for before, after in zip(masks, masks[1:]):
        rows = [row.bit_count() for row in before[30:150]]
        lower = [row.bit_count() for row in after[30 + city.FALL:150 + city.FALL]]
        assert max(abs(a - b) for a, b in zip(rows, lower)) <= 2    # some leave at the side


def test_the_rain_stops_for_the_goal():
    scene, host = card("nightrain")
    scene.goal_reached()
    host.t += 1
    drawing(scene)
    assert not kept(scene, "rain") and kept(scene, "awake") and kept(scene, "cat walks")
    host.t += GOAL_S
    drawing(scene)
    assert kept(scene, "rain")
    done, _host = card("nightrain", replace(NOW, state="done", time="4H"))
    drawing(done)
    assert not kept(done, "rain")


def test_the_cat_walks_along_the_sill_and_comes_back():
    scene, _host = card("nightrain")
    lay = layout(scene)
    at = []
    for step in range(49):
        sheet = Sheet(lay.w, lay.h, 1)
        nightrain._cat_walks(sheet, lay, step)
        mask = painted(sheet.close(), lay.h)
        assert not any(mask[lay.base + 1:])
        at.append(min((row & -row).bit_length() for row in mask if row))
    assert abs(at[0] - at[-1]) <= 1 and max(at) - at[0] > 30


def test_the_cat_moves_its_tail_only_now_and_then():
    for state in INSIDE:
        scene, host = card("nightrain", replace(NOW, state=state))
        still = 0
        for beat in range(48):
            drawing(scene)
            still += list(kept(scene, "cat"))[-1] == ("cat", 0)
            host.t += scene.interval() / 1000
            scene.noticed()
        assert 48 * 0.75 <= still < 48, state


def test_the_time_is_made_of_windows():
    for k in (1, 3, 4, 6, 9, 10, 15, 20):
        for ch in "0123456789:":
            wall = digits.shape(150, ch, 5, 8, k)[0]
            lit = [0] * 150
            for x, y, w, h in city.windows(ch, 5, 8, k):
                lit = join(lit, box(150, x, y, w, h))
            assert not any(cut(lit, wall)), (k, ch)             # nothing beside the digit
            cells = sum(r.bit_count() for r in lit) / sum(r.bit_count() for r in wall)
            assert cells >= 0.55, (k, ch)


def test_the_windows_that_wake_up_are_under_the_time():
    spots = digits.spots("24:13", 14, 10)
    for x, y, w, h in city.lower_windows(spots, 50, 10, 139):
        assert y > 101 and y + h <= 137 and 14 <= x and x + w <= 165


def test_the_folder_gets_thicker():
    pictures = [str(drawing(card("nightrain", replace(NOW, progress=p))[0])) for p in (0, 0.5, 1)]
    assert len(set(pictures)) == 3


def test_the_street_lamp_is_on_when_it_is_dark():
    on = [colours(s).dark for s in range(STEPS)]
    assert on[step_of(0)] and on[step_of(22)] and not on[step_of(12)]
    assert sum(a != b for a, b in zip(on, on[1:] + on[:1])) == 2


def test_a_tall_card_shows_the_cat_at_the_window():
    assert layout(card("nightrain", replace(NOW, state="idle"), (540, 1170))[0]).kind == "sill"
    assert layout(card("nightrain", replace(NOW, state="idle"))[0]).kind == "street"


def test_the_giant_cat_blinks_once():
    scene, host = card("nightrain")
    assert scene.rare()
    open_, seen = [], []
    while scene._playing():
        drawing(scene)
        seen.append(bool(list(kept(scene, "eyes").values())[-1].steps))
        host.t += 0.125
    open_ = [a for a, b in zip(seen, [None] + seen) if a != b]
    assert open_ == [False, True, False, True] and len(seen) > RARE_S * 7


def test_the_giant_cat_is_complete_and_fits_on_the_towers():
    for i, j in nightrain._DARK | set(nightrain._EYES) | set(nightrain._TIP):
        assert 0 <= i < nightrain.COLS and nightrain._TOPS[i // 13] < j < nightrain.ROWS - 1


def test_the_colours_are_kept():
    assert NightRainScene.colours is colours and colours(5) is colours(5)
