"""The forest scene: what only this theme has. The rest is in test_stage.py."""
import os
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parasang.scenes import digits, trees  # noqa: E402
from parasang.scenes.animals import GREY_ONE, elephant  # noqa: E402
from parasang.scenes.cells import Sheet, both, box, cut  # noqa: E402
from parasang.scenes.forest import ForestScene, colours  # noqa: E402
from parasang.scenes.hours import STEPS, step_of  # noqa: E402
from parasang.scenes.stage import GOAL_S  # noqa: E402
from test_stage import NOW, card, drawing, layout, time_contrast  # noqa: E402

DAY = replace(NOW, hour=12)


def test_the_trees_are_dark_by_day_and_the_line_is_lit_while_it_runs():
    line, solid = time_contrast("forest", replace(DAY, state="idle"), (180, 212))
    assert line < 2 and solid >= 5                  # one dark shape in the pale mist
    for state in ("running", "break"):
        assert time_contrast("forest", replace(DAY, state=state), (180, 212))[0] >= 4


def test_when_it_gets_dark_the_line_is_lit_too():
    for hour in (0, 3, 18.75, 22):
        assert card("forest", replace(NOW, state="paused", hour=hour))[0]._tint()[1] == 0.6
    for hour in (6.25, 9, 12, 16):
        assert card("forest", replace(NOW, state="paused", hour=hour))[0]._tint()[1] == 0
    changes = sum(colours(s).dark != colours(s - 1 if s else STEPS - 1).dark for s in range(STEPS))
    assert changes == 2                             # once in the morning, once in the evening


def test_they_walk_to_the_right():
    at = [layout(card("forest", replace(NOW, progress=p / 50))[0]).leader for p in range(51)]
    assert at == sorted(at) and at[-1] - at[0] > 30


def test_nothing_grows_over_the_line():
    """Moss and creepers hang from the branches, but never in front of the light."""
    for ch in "0123456789:":
        for x in (20, 23, 31):
            sheet = Sheet(80, 90, 1)
            trees._moss(sheet, colours(step_of(12)), ch, x, 25, 10, *digits.shape(90, ch, x, 25, 10))
            lane = both(digits.shape(90, ch, x, 25, 10)[1], box(90, 0, 28, 80, 90))
            for _colour, cells in sheet.close().steps:
                for left, top, w, h in cells:
                    painted = box(90, left, top, w, h)
                    assert not any(both(painted, lane)), (ch, left, top)


def test_in_a_break_it_rains_and_the_rain_does_not_cover_the_time():
    scene, host = card("forest", replace(NOW, state="break", time="4:38"))
    seen = set()
    for _ in range(6):
        seen.add(str(drawing(scene)))
        host.t += 0.5
    assert len(seen) >= 3
    kept = [key for key in scene._kept if key[0] == "rain"]
    assert sorted(kept) == [("rain", 0), ("rain", 1), ("rain", 2)]
    lay = layout(scene)
    walls = digits.shapes(lay.h, "4:38", lay.x, lay.top, lay.k)[0]
    s = lay.s
    for key in kept:
        for _colour, cells in scene._kept[key][1].steps:
            for x, y, w, h in cells:
                drop = box(lay.h, x // s, y // s, w // s, h // s)
                assert cut(drop, walls) == drop


def test_a_day_off_is_dry():
    scene, _host = card("forest", replace(NOW, state="rest"))
    drawing(scene)
    assert not [key for key in scene._kept if key[0] == "rain"]


def test_the_elephant_walks_by_at_any_hour():
    for hour in (1, 6, 12, 19):
        scene, host = card("forest", replace(NOW, hour=hour))
        assert scene.rare()
        host.t += 2
        one = drawing(scene)
        host.t += 2
        assert drawing(scene) != one


@pytest.mark.parametrize("size", [0.2, 0.44, 1.42])
def test_the_elephant_stands_on_the_ground(size):
    sheet = Sheet(180, 120, 1)
    elephant(sheet, 80, 100, size, GREY_ONE, stones=True)
    cells = [r for _c, rs in sheet.close().steps for r in rs]
    assert max(y + h for _x, y, _w, h in cells) == 101
    assert 50 * size < 101 - min(y for _x, y, _w, _h in cells) < 62 * size + 3


def test_the_lamps_on_the_mountain_light_up_one_after_another():
    scene, host = card("forest", replace(NOW, time="4h", state="done"))
    everything = drawing(scene)
    scene.goal_reached()
    host.t += 0.5
    assert drawing(scene) != everything
    host.t += GOAL_S
    assert drawing(scene) == everything


def test_the_colours_are_kept():
    assert ForestScene.colours is colours and colours(5) is colours(5)
