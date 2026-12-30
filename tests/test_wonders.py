"""The Book of Wonders: what only this theme has. The rest is in test_stage.py."""
import os
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parasang.scenes import painting  # noqa: E402
from parasang.scenes.cells import blank, box, cut, join  # noqa: E402
from parasang.scenes.hours import STEPS, contrast, step_of  # noqa: E402
from parasang.scenes.stage import GOAL_S  # noqa: E402
from parasang.scenes.wonders import WondersScene, colours  # noqa: E402
from test_stage import NOW, SIZES, card, drawing, layout  # noqa: E402


def moving(scene, host, seconds=6):
    """The names of the parts that change while time goes by, and how many pictures there are."""
    before, seen, parts = set(scene._kept), set(), set()
    for _ in range(int(seconds * 4)):
        host.t += 0.25
        seen.add(str(drawing(scene)))
    parts = {key[0] for key in set(scene._kept) - before}
    return parts, len(seen)


def test_the_page_is_calm():
    """Only those who walk move; in a break only the steam of the tea."""
    for state, name in (("running", "walk"), ("break", "tea"), ("rest", "tea")):
        scene, host = card("wonders", replace(NOW, state=state))
        drawing(scene)
        parts, pictures = moving(scene, host)
        assert parts == {name} and 1 < pictures <= 5, state


def test_the_page_is_light_by_day_and_dark_at_night():
    assert contrast(colours(step_of(12)).paper, (0, 0, 0)) > 14
    assert contrast(colours(step_of(23)).paper, (0, 0, 0)) < 1.6
    changes = sum(colours(s).light != colours(s - 1 if s else STEPS - 1).light for s in range(STEPS))
    assert changes == 2                             # once in the morning, once in the evening


@pytest.mark.parametrize("size", SIZES, ids=str)
@pytest.mark.parametrize("state", ["running", "break"])
def test_the_picture_is_under_the_time_and_on_the_page(size, state):
    lay = layout(card("wonders", replace(NOW, state=state), size)[0])
    if not lay.people:
        return
    x, y, w, h = lay.frame
    assert x >= lay.edge and x + w <= lay.w - lay.edge
    assert lay.bottom < y and y + h == lay.road and h >= 30
    assert x < lay.leader - 10 and lay.leader + 10 < x + w


def test_they_walk_to_the_right_and_stay_away_from_the_landmark():
    lays = [layout(card("wonders", replace(NOW, progress=p / 50))[0]) for p in range(51)]
    at = [lay.leader for lay in lays]
    assert at == sorted(at) and at[-1] - at[0] > 20
    x, _y, w, _h = lays[0].frame
    assert at[-1] + 10 < x + w - 35


def test_sun_and_moon_are_not_behind_those_who_drink_tea():
    for hour in range(0, 24):
        lay = layout(card("wonders", replace(NOW, state="break", hour=hour))[0])
        c, (x0, w) = colours(step_of(hour)), lay.frame[::2]
        for at in (c.sun_at, c.moon_at):
            if at is not None:
                x, _y, r = lay.in_the_sky(at)
                assert abs(x - (x0 + w * 0.45)) > 22 + r, hour


def test_the_rukh_leaves_a_hole_and_flies_over_the_frame():
    scene, host = card("wonders")
    assert scene.rare()
    frames = []
    for _ in range(8):
        host.t += 0.7
        frames.append(str(drawing(scene)))
    assert len(set(frames)) == 8
    names = [key if isinstance(key, str) else key[0] for key in scene._kept]
    assert "empty picture" in names and "rukh" in names


def test_the_rukh_is_one_bird():
    parts = painting.rukh(120, 60, 60, 1.0)
    seen = blank(120)
    for m in parts.values():
        assert cut(m, seen) == m                    # no cell in two colours
        seen = join(seen, m)
    assert sum(row.bit_count() for row in seen) > 1500
    assert painting.rukh(120, 60, 60, 1.0, 1) != parts


def test_the_golden_sun_gets_its_rays_one_after_another():
    scene, host = card("wonders", replace(NOW, time="4H", state="done"))
    everything = drawing(scene)
    scene.goal_reached()
    host.t += 0.5
    assert drawing(scene) != everything
    host.t += GOAL_S
    assert drawing(scene) == everything


def test_the_gold_stars_are_never_on_the_time():
    scene, host = card("wonders")
    scene.goal_reached()
    host.t += GOAL_S * 0.7
    drawing(scene)
    lay, s = layout(scene), layout(scene).s
    time = box(lay.h, 0, lay.top, lay.w, 5 * lay.k)
    steps = [sheet.steps for key, (_k, sheet) in scene._kept.items() if key == "stars"][0]
    cells = [r for _colour, rs in steps for r in rs]
    assert len(cells) > 20
    for x, y, w, h in cells:
        star = box(lay.h, x // s, y // s, w // s, h // s)
        assert cut(star, time) == star


def test_the_colours_are_kept():
    assert WondersScene.colours is colours and colours(5) is colours(5)
