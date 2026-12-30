"""The journey scene, and the parts that all scenes are made of (src/parasang/scenes/). What holds for
every theme is in test_stage.py. No toolkit, no display."""
import datetime as dt
import os
import re
import subprocess
import sys
from dataclasses import replace

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from parasang.art.repaint import Recording  # noqa: E402
from parasang.scenes import digits, figures  # noqa: E402
from parasang.scenes.cells import Sheet, dither_row, rects  # noqa: E402
from parasang.scenes.hours import (AMBER, STEPS, TEAL, colours, contrast, luminance,  # noqa: E402
                              step_of)
from parasang.scenes.journey import FIRES_S, JourneyScene, Layout, Moment, tidy  # noqa: E402
from parasang.scenes.pen import WIDE  # noqa: E402
from parasang.scenes.plates import fit_text, plate  # noqa: E402
from scene_pictures import Bitmap, Host, picture  # noqa: E402
from parasang.art.repaint import DRAW_CALLS  # noqa: E402

NOW = Moment("24:13", "Thesis", "running", 0.4, 18.75, 7)
CARD = (330, 400)


def made(moment=NOW, size=CARD, make=JourneyScene, anim=True, start=True):
    host = Host(size, anim)
    scene = make(host)
    if start and anim:                      # as the UI does: animations off, no start()
        scene.start()
    scene.show(moment)
    return scene, host


def drawing(scene):
    cr = Recording()
    scene.draw(cr)
    return [(s.kind, s.colour, tuple(s.rects)) for s in cr.steps]


# ───────────────────────── the contract ─────────────────────────

def test_no_toolkit_and_no_clock_of_its_own():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import parasang.scenes.journey; "
            "print([m for m in ('gi', 'cairo', 'PySide6', 'numpy') if m in sys.modules])")
    out = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "src")], check=True, capture_output=True,
                         text=True).stdout
    assert out.strip() == "[]"
    folder = os.path.join(ROOT, "src", "parasang", "scenes")
    for name in os.listdir(folder):
        if name.endswith(".py"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                assert not re.search(r"^\s*(import|from) (time|datetime|threading)\b", f.read(),
                                     re.M), name


# ───────────────────────── frames ─────────────────────────

def test_the_caravan_walks_only_while_it_runs():
    for state, moves in (("running", True), ("paused", False), ("idle", False)):
        scene, host = made(replace(NOW, state=state))
        scene.tick()
        before = drawing(scene)
        host.t += 0.4
        scene.tick()
        assert (drawing(scene) != before) is moves, state


# ───────────────────────── the way and the places ─────────────────────────

def test_progress_moves_the_caravan_to_the_right():
    grid = made()[0]._grid()
    at = [Layout(*grid, tidy(replace(NOW, progress=p / 50))).leader for p in range(51)]
    assert at == sorted(at) and at[-1] - at[0] > 30
    assert at[-1] + 15 <= grid[0] - WIDE             # it stops before the place


# ───────────────────────── events ─────────────────────────

def test_the_rukh_leaves_when_the_moon_does():
    scene, host = made(replace(NOW, hour=5.9, state="paused"))
    while scene.rukh():                                     # the last minutes with a moon
        scene.skip()
        last = scene.moment
        scene.show(replace(last, hour=last.hour + 1 / 12))
    scene.show(last)
    assert scene.rukh() is True
    host.t += 1
    scene.show(replace(last, hour=last.hour + 1 / 12))
    drawing(scene)
    assert scene.interval() is None


def test_the_rukh_needs_a_moon():
    assert made(replace(NOW, hour=12))[0].rukh() is False
    assert made(replace(NOW, hour=1))[0].rukh() is True


def test_the_fires_of_the_goal_light_up_one_after_another():
    scene, host = made(Moment("4h", state="done"))
    everything = drawing(scene)
    scene.goal_reached()
    host.t += 0.5
    scene.tick()
    assert drawing(scene) != everything
    host.t += FIRES_S
    assert drawing(scene) == everything


# ───────────────────────── odd input ─────────────────────────

def test_the_repaired_values():
    m = tidy(Moment("12:34 ", "  a   b ", "?", 7, 25, "Tisarahla", -4))
    assert m == Moment("12:34", "a b", "idle", 1.0, 1.0, 7, 0)
    assert tidy(Moment(progress=float("nan"))).progress == 0
    assert [digits.clean(t) for t in ("9:59", "", ":", "x")] == ["9:59", "0:00", "0:00", "0:00"]


# ───────────────────────── the digits ─────────────────────────

def lane_cells(lay, text):
    walls, lane = digits.shapes(lay.h, text, lay.x, lay.top, lay.k)
    return [[(x + i, y + j) for x, y, w, h in rects(m, lay.w + 500) for i in range(w)
             for j in range(h)] for m in (walls, lane)]


def test_ten_different_digits():
    shapes = {ch: digits.shape(60, ch, 0, 0, 5) for ch in digits.BLOCKS}
    assert len({str(s) for s in shapes.values()}) == 10


# ───────────────────────── contrast ─────────────────────────

def test_the_contrast_formula():
    assert contrast((0, 0, 0), (1, 1, 1)) == pytest.approx(21)
    assert contrast((0.5, 0.2, 0.1), (0.5, 0.2, 0.1)) == 1


def test_digits_and_name_stand_out_at_every_hour():
    """The light in the walls against the wall, in every five minutes of the day."""
    for step in range(STEPS):
        c = colours(step)
        assert contrast(c.ink, c.shadow) >= 7, step
        for tint in (AMBER, TEAL):
            for light in (1.0, 0.6):
                body, middle = digits.lane_colours(10, c, tint, light)
                assert contrast(middle, c.wall) >= 4.5, (step, tint, light)
                assert contrast(body, c.wall) >= 4.5, (step, tint, light)
                thin, _none = digits.lane_colours(4, c, tint, light)
                assert contrast(thin, c.wall) >= 4.5, (step, tint, light)


@pytest.mark.parametrize("state", ["running", "paused", "break"])
@pytest.mark.parametrize("size", [(180, 212), (120, 90)], ids=str)
def test_the_contrast_in_the_finished_picture(size, state):
    """The same measured on real pixels, with sand, glow and worn clay on top."""
    for hour in range(0, 24, 3):
        m = replace(NOW, state=state, hour=hour + 0.5)
        bitmap = picture(m, size, anim=False)
        lay = Layout(*size, 1, tidy(m))
        walls, lane = lane_cells(lay, m.time)
        rest = set(walls) - set(lane)
        light = [luminance([v / 255 for v in bitmap.pixel(*p)]) for p in lane]
        wall = [luminance([v / 255 for v in bitmap.pixel(*p)]) for p in rest]
        wall = sum(wall) / len(wall) + 0.05
        assert (sum(light) / len(light) + 0.05) / wall >= 3, hour
        assert (min(light) + 0.05) / wall >= 2.5, (hour, "a covered piece of a digit")


def test_day_and_night():
    def bright(hour):
        return luminance(colours(step_of(hour)).sky[3])
    assert bright(12) > bright(6.2) > bright(1) and bright(12) > bright(18.7) > bright(23)
    assert colours(step_of(12)).moon_at is None and colours(step_of(12)).sun_at is not None
    assert colours(step_of(1)).sun_at is None and colours(step_of(1)).moon_at is not None
    assert colours(step_of(12)).stars == 0 and colours(step_of(1)).stars == 1
    assert step_of(24) == step_of(0) and step_of(-1) == step_of(23)
    evening = dt.time(18, 45)
    assert colours(step_of(evening.hour + evening.minute / 60)).hour == 18.75


# ───────────────────────── parts ─────────────────────────

def test_long_names_get_shorter():
    assert fit_text("Thesis", 164, 2) == ("THESIS", 2)
    assert fit_text("A longer name", 100, 2) == ("A LONGER NAME", 1)
    text, k = fit_text("x" * 60, 100, 2)
    assert k == 1 and text.endswith("..") and len(text) * 6 - 1 <= 100
    assert fit_text("abc", 0, 2) == ("", 1)


def test_every_plate_draws():
    for label in ("pause", "stop", "play", "Start", "Été", ""):
        for on in (True, False):
            sheet = Sheet(60, 40, 2)
            plate(sheet, 5, 5, 40, 22, label, on=on)
            assert sheet.close().steps


def test_dithering_goes_from_nothing_to_everything():
    counts = [sum(bin(dither_row(v / 16, y, 16)).count("1") for y in range(4)) for v in range(17)]
    assert counts == [v * 4 for v in range(17)]


def test_rectangles_cover_the_mask_and_may_use_hidden_cells():
    mask, hidden = [0b10101, 0b10101, 0b00001], [0b01010, 0b01010, 0]
    exact = {(x + i, y + j) for x, y, w, h in rects(mask, 5) for i in range(w) for j in range(h)}
    assert exact == {(x, y) for y in range(3) for x in range(5) if mask[y] >> x & 1}
    assert rects(mask, 5, hidden) == [(0, 0, 5, 2), (0, 2, 1, 1)]


def test_steps_of_a_walk_keep_the_feet_on_the_ground():
    for pose in range(5):
        assert len(figures.camel(pose)) == len(figures.camel()) == 21
        for body in (figures.LEADER, figures.MATE):
            assert len({len(r) for r in figures.person(body, pose)}) == 1, pose
            assert "f" in figures.person(body, pose)[-1]


def test_the_bitmap_has_exactly_the_draw_calls():
    assert set(DRAW_CALLS) <= {n for n in vars(Bitmap) if not n.startswith("_")}
