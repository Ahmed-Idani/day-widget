"""The journey scene (day/scenes/): what it draws, when it wants frames, and that it survives
odd input. No toolkit, no display."""
import datetime as dt
import os
import random
import re
import subprocess
import sys
from dataclasses import replace

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from day.repaint import Recording, changed  # noqa: E402
from day.scenes import digits, figures  # noqa: E402
from day.scenes.cells import Sheet, dither_row, rects  # noqa: E402
from day.scenes.hours import AMBER, STEPS, TEAL, colours, step_of  # noqa: E402
from day.scenes.journey import (BUSY_MS, FIRES_S, REST_AFTER, RUKH_S, STATES,  # noqa: E402
                                JourneyScene, Layout, MiniJourney, Moment, tidy)
from day.scenes.pen import WIDE  # noqa: E402
from day.scenes.places import PLACES  # noqa: E402
from day.scenes.plates import fit_text, plate  # noqa: E402
from scene_pictures import PICTURES, Bitmap, Host, picture  # noqa: E402
from scenes import DRAW_CALLS  # noqa: E402
from test_scenes import OnlyDrawCalls  # noqa: E402

NOW = Moment("24:13", "Thesis", "running", 0.4, 18.75, 7)
CARD = (330, 400)
SIZES = [(296, 360), CARD, (380, 460), (540, 636), (540, 1170), (900, 300), (200, 160), (120, 90)]
ODD_SIZES = [(0, 0), (1, 1), (3, 200), (17, 9), (40, 30), (2000, 20), (30, 2000), (3000, 2000)]
SCENES = {"card": (JourneyScene, CARD), "mini": (MiniJourney, (352, 64))}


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

@pytest.mark.parametrize("which", list(SCENES))
@pytest.mark.parametrize("anim", [True, False])
@pytest.mark.parametrize("state", STATES)
def test_only_the_allowed_calls_in_whole_pixels(which, state, anim):
    make, size = SCENES[which]
    scene, host = made(replace(NOW, state=state), size, make, anim)
    if anim:
        scene.goal_reached()
    for _ in range(12):
        cr = OnlyDrawCalls()
        scene.draw(cr)
        assert cr.depth == 0 and {"fill", "paint", "clip"} <= set(cr.calls)
        host.t += 0.7
        scene.tick()
    s = scene._grid()[2]
    fills = [step for step in drawing(scene) if step[0] == "fill"]
    for _kind, colour, cells in fills:
        assert all(0 <= v <= 1 for v in colour)
        for x, y, w, h in cells:
            assert all(isinstance(v, int) and v % s == 0 for v in (x, y, w, h))
            assert x >= 0 and y >= 0 and w > 0 and h > 0
            assert x < size[0] and y < size[1]


def test_it_has_what_a_ui_calls_on_every_scene():
    scene, _host = made()
    assert scene.progress == (0, 0)
    for event in (scene.arrive, scene.noticed, scene.task_done, scene.day_done):
        event()
    scene.stop()
    assert scene.interval() is None


def test_no_toolkit_and_no_clock_of_its_own():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import day.scenes.journey; "
            "print([m for m in ('gi', 'cairo', 'PySide6', 'numpy') if m in sys.modules])")
    out = subprocess.run([sys.executable, "-c", code, ROOT], check=True, capture_output=True,
                         text=True).stdout
    assert out.strip() == "[]"
    folder = os.path.join(ROOT, "day", "scenes")
    for name in os.listdir(folder):
        if name.endswith(".py"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                assert not re.search(r"^\s*(import|from) (time|datetime|threading)\b", f.read(),
                                     re.M), name


@pytest.mark.parametrize("which", list(SCENES))
@pytest.mark.parametrize("state", STATES)
def test_the_same_input_is_the_same_picture(which, state):
    make, size = SCENES[which]
    moment = replace(NOW, state=state)
    one, other = made(moment, size, make)[0], made(moment, size, make)[0]
    other.show(Moment("1:00:00", "Something else", "break", 1, 3, 12))   # it leaves no trace
    other.draw(Recording())
    other.show(moment)
    assert drawing(one) == drawing(one) == drawing(other)


def test_what_was_shown_before_leaves_no_trace():
    """Parts of the picture are kept from frame to frame. A used scene draws what a new one does."""
    rnd = random.Random(3)
    for make, size in SCENES.values():
        used, _host = made(size=size, make=make, anim=False)
        for _ in range(80):
            moment = Moment(rnd.choice(["%d:%02d", "1:%02d:%02d"]) % (rnd.randrange(60), rnd.randrange(60)),
                            rnd.choice(["Thesis", "A", "x" * 40, ""]), rnd.choice(STATES), rnd.random(),
                            rnd.choice([1, 6.5, 12, 19]), rnd.choice([None, 3, 7]), rnd.choice([None, 80]))
            used.show(moment)
            assert drawing(used) == drawing(made(moment, size, make, anim=False)[0]), moment


def test_show_says_if_the_picture_is_another_one():
    scene, _host = made()
    assert scene.show(NOW) is False
    assert scene.show(replace(NOW, time="24:12")) is True
    assert scene.show(replace(NOW, time="24:12", hour=NOW.hour + 0.001)) is False   # same step


def test_a_new_second_changes_little():
    scene, _host = made(start=False)
    before, after = Recording(), Recording()
    scene.draw(before)
    scene.show(replace(NOW, time="24:12"))
    scene.draw(after)
    found = changed(before, after)
    assert found
    assert sum(w * h for _x, _y, w, h in found) < 0.15 * CARD[0] * CARD[1]


# ───────────────────────── frames ─────────────────────────

def test_frames_only_while_something_moves():
    for state in STATES:
        scene, _host = made(replace(NOW, state=state))
        if state in ("running", "break", "rest"):
            assert scene.interval() >= 250, state           # a few frames a second
        else:
            assert scene.interval() is None, state


@pytest.mark.parametrize("state", STATES)
def test_animations_off_is_a_complete_still_picture(state):
    scene, host = made(replace(NOW, state=state), anim=False)
    assert scene.interval() is None
    scene.start()                                           # even if somebody starts it
    assert scene.interval() is None
    still = drawing(scene)
    host.t += 5
    assert drawing(scene) == still
    assert not scene.goal_reached() and not scene.rukh()
    assert drawing(scene) == still
    assert len(still) > 60                                  # sky, digits, people: all there


def test_nobody_looks_so_it_rests():
    scene, host = made()
    host.t += REST_AFTER - 1
    scene.tick()
    assert scene.interval() is not None
    host.t += 2
    assert scene.tick() is True                             # one last frame: they stand still
    assert scene.interval() is None and scene.tick() is False
    still = drawing(scene)
    host.t += 0.4
    assert drawing(scene) == still
    assert scene.show(replace(NOW, time="24:12"))           # the time goes on
    scene.noticed()
    assert scene.interval() is not None


def test_the_same_moment_is_no_new_frame():
    scene, host = made()
    scene.tick()
    assert scene.tick() is False
    host.t += 0.4
    assert scene.tick() is True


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


def test_the_places_are_those_of_the_story():
    with open(os.path.join(ROOT, "docs", "design", "story.md"), encoding="utf-8") as f:
        names = re.findall(r"^\| (\d+) \| \d+ \| ([^|]+) \|", f.read(), re.M)
    assert len(names) == len(PLACES.all) == 20
    for number, name in names:
        assert PLACES.number(name) == PLACES.number(int(number)) == int(number), name


@pytest.mark.parametrize("place", ["", "nowhere", 0, 21, -1, 1.5, True, None, [], "tisarahla\0"])
def test_an_unknown_place_is_only_sand(place):
    assert PLACES.number(place) is None
    scene, _host = made(replace(NOW, place=place))
    assert drawing(scene) == drawing(made(replace(NOW, place=None))[0])


def test_every_place_looks_different_and_stays_in_its_box():
    seen = set()
    for place in range(1, 21):
        sheet = Sheet(80, 80, 1)
        PLACES.draw(sheet, colours(step_of(12)), place, 25, 60)
        cells = [r for _c, rs in sheet.close().steps for r in rs]
        assert min(y for _x, y, _w, _h in cells) >= 61 - 28, place          # under the digits
        assert max(x + w for x, _y, w, _h in cells) <= 25 + WIDE + 1, place
        assert min(x for x, _y, _w, _h in cells) >= 25 - 6, place
        assert sum(w * h for _x, _y, w, h in cells) > 60, place
        seen.add(tuple(cells))
    assert len(seen) == 20


# ───────────────────────── events ─────────────────────────

@pytest.mark.parametrize("event, long", [("goal_reached", FIRES_S), ("rukh", RUKH_S)])
def test_an_event_plays_once_and_ends(event, long):
    scene, host = made(replace(NOW, state="paused", hour=22))
    before = drawing(scene)
    assert getattr(scene, event)() is True
    assert getattr(scene, event)() is False                 # it plays already
    assert scene.interval() == BUSY_MS
    host.t += long / 2
    assert scene.tick() is True
    assert drawing(scene) != before
    host.t += long / 2 + 0.1
    scene.tick()
    assert drawing(scene) == before and scene.interval() is None
    assert long <= 8


@pytest.mark.parametrize("event", ["goal_reached", "rukh"])
def test_an_event_can_be_skipped(event):
    scene, host = made(replace(NOW, state="paused", hour=22))
    before = drawing(scene)
    getattr(scene, event)()
    host.t += 2
    assert scene.skip() is True and scene.skip() is False
    assert drawing(scene) == before and scene.interval() is None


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

ODD = [dict(progress=v) for v in (-3, 7, float("nan"), float("inf"), "x", None, 10 ** 400)] + \
      [dict(hour=v) for v in (-1, 24, 1e9, float("nan"), None, "noon")] + \
      [dict(time=v) for v in ("", None, ":", "::::", "abc", "-3:20", "1234:59:59", "9" * 60, 7,
                              "0:00", "٣:٤٥")] + \
      [dict(name=v) for v in (None, "", "x" * 500, "日本語", "صلاة", "a\nb\tc", "👩‍💻", 5, "\0")] + \
      [dict(state=v) for v in ("", None, "flying", 3)] + \
      [dict(foot=v) for v in (0, -5, 10 ** 6, float("nan"), "x")]


@pytest.mark.parametrize("odd", ODD, ids=lambda o: "%s=%.12r" % next(iter(o.items())))
@pytest.mark.parametrize("which", list(SCENES))
def test_odd_values_are_repaired(which, odd):
    make, size = SCENES[which]
    for state in ("running", "done"):
        scene, _host = made(replace(replace(NOW, state=state), **odd), size, make)
        assert len(drawing(scene)) > 20


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("size", ODD_SIZES, ids=str)
@pytest.mark.parametrize("make", [JourneyScene, MiniJourney])
def test_tiny_and_huge_sizes(make, size, state):
    scene, _host = made(replace(NOW, state=state, hour=22), size, make)
    scene.goal_reached()
    drawing(scene)
    scene.skip()
    scene.rukh()
    drawing(scene)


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


@pytest.mark.parametrize("size", SIZES, ids=str)
@pytest.mark.parametrize("text", ["4:38", "24:13", "1:24:13", "100:00:00"])
def test_the_time_fits_and_is_big(size, text):
    for state in STATES[:-1]:
        scene, _host = made(replace(NOW, time=text, state=state), size)
        w, h, s = scene._grid()
        lay = Layout(w, h, s, scene.moment)
        assert lay.x >= 0 and lay.x + lay.wide <= w
        assert lay.top > 0 and lay.bottom <= h
        if len(text) < 6 and size[1] >= size[0]:
            assert digits.width("00:00", lay.k) >= 0.75 * w
        assert 5 * lay.k * s >= 0.1 * min(size), "too small to read"


def test_ten_minutes_left_does_not_change_the_size():
    grid = made()[0]._grid()
    assert Layout(*grid, tidy(replace(NOW, time="10:00"))).k == \
        Layout(*grid, tidy(replace(NOW, time="9:59"))).k


def test_ten_different_digits():
    shapes = {ch: digits.shape(60, ch, 0, 0, 5) for ch in digits.BLOCKS}
    assert len({str(s) for s in shapes.values()}) == 10


# ───────────────────────── contrast ─────────────────────────

def luminance(c):
    r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """As in WCAG: 1 (the same) to 21 (black on white). Big letters need 3, small ones 4.5."""
    a, b = sorted((luminance(a), luminance(b)))
    return (b + 0.05) / (a + 0.05)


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


def test_the_mini_time_stands_out_at_every_hour():
    for hour in range(0, 24, 3):
        for state in ("running", "break"):
            m = replace(NOW, state=state, hour=hour + 0.5)
            bitmap = picture(m, (176, 32), make=MiniJourney)
            area = [luminance([v / 255 for v in bitmap.pixel(x, y)])
                    for x in range(84, 140) for y in range(3, 28)]
            assert (max(area) + 0.05) / (sorted(area)[len(area) // 2] + 0.05) >= 4.5, hour


def test_the_sky_changes_gently():
    def all_colours(step):
        c = colours(step % STEPS)
        return [v for part in (c.sky, [x for d in c.dune for x in d], [c.wall, c.side, c.edge, c.ink])
                for colour in part for v in colour]
    for step in range(STEPS):
        a, b = all_colours(step), all_colours(step + 1)
        assert max(abs(p - q) for p, q in zip(a, b)) < 0.06, step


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

def test_the_button_of_the_mini_mode_is_in_the_window():
    for size in ((352, 64), (264, 48), (176, 32), (528, 96), (90, 30), (1, 1)):
        scene, _host = made(size=size, make=MiniJourney)
        x, y, w, h = scene.button()
        assert 0 <= x and 0 <= y and w > 0 and h > 0
        if size[0] >= 90:
            assert x + w <= size[0] and y + h <= size[1]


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


@pytest.mark.parametrize("name", ["focus", "break", "done", "mini", "goal", "rukh"])
def test_the_pictures_can_be_made(name):
    bitmap = picture(**PICTURES[name])
    assert isinstance(bitmap, Bitmap)
    assert len({bitmap.pixel(x, bitmap.h // 2) for x in range(bitmap.w)}) > 5


def test_the_bitmap_has_exactly_the_draw_calls():
    assert set(DRAW_CALLS) <= {n for n in vars(Bitmap) if not n.startswith("_")}
