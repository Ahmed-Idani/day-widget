"""The sea scene: what only this theme has. The rest is in test_stage.py."""
import os
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parasang.scenes.hours import STEPS, step_of  # noqa: E402
from parasang.scenes.sea import SeaScene, colours  # noqa: E402
from parasang.scenes.stage import GOAL_S  # noqa: E402
from test_stage import NOW, card, drawing, layout, time_contrast  # noqa: E402

DAY = replace(NOW, hour=12)


def test_the_sails_are_dark_by_day_and_the_line_is_lit_while_it_runs():
    line, solid = time_contrast("sea", replace(DAY, state="idle"), (180, 212))
    assert line < 2 and solid >= 3                  # one dark shape on a bright sky
    for state in ("running", "break"):
        assert time_contrast("sea", replace(DAY, state=state), (180, 212))[0] >= 3.5


def test_when_it_gets_dark_the_line_is_lit_too():
    for hour in (0, 3, 19, 22):
        assert card("sea", replace(NOW, state="paused", hour=hour))[0]._tint()[1] == 0.6
    for hour in (7, 9, 12, 16):
        assert card("sea", replace(NOW, state="paused", hour=hour))[0]._tint()[1] == 0
    changes = sum(colours(s).dark != colours(s - 1 if s else STEPS - 1).dark for s in range(STEPS))
    assert changes == 2                             # once in the morning, once in the evening


def test_the_boat_goes_to_the_right():
    at = [layout(card("sea", replace(NOW, progress=p / 50))[0]).leader for p in range(51)]
    assert at == sorted(at) and at[-1] - at[0] > 30


def test_the_ship_of_lights_comes_only_at_night():
    assert not card("sea", DAY)[0].rare()
    scene, host = card("sea", replace(NOW, hour=23))
    assert scene.rare()
    host.t += 3
    at_night = drawing(scene)
    scene.show(replace(NOW, hour=12))               # the sun came up meanwhile
    by_day, other = card("sea", DAY)
    other.t = host.t
    assert drawing(scene) == drawing(by_day) != at_night


def test_the_boats_of_the_harbour_come_one_after_another():
    scene, host = card("sea", replace(NOW, time="4h", state="done"))
    everything = drawing(scene)
    scene.goal_reached()
    host.t += 0.5
    assert len(str(drawing(scene))) < len(str(everything))
    host.t += GOAL_S
    assert drawing(scene) == everything


@pytest.mark.parametrize("state", ["running", "paused", "idle"])
def test_the_boat_moves_only_while_it_runs(state):
    scene, host = card("sea", replace(NOW, state=state))
    before = drawing(scene)
    host.t += 1.1
    assert (drawing(scene) != before) is (state == "running")


def test_night_and_day_are_different():
    assert colours(step_of(12)).stars == 0 and colours(step_of(1)).stars == 1
    assert SeaScene.colours is colours
