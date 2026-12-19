"""Tests for the Night Shift robot (no GTK, no display)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import nightshift as ns  # noqa: E402
import themes  # noqa: E402
from look import look_from_settings  # noqa: E402


class Host:
    """What the UI gives a scene (see scenes.py)."""
    _look = look_from_settings({"theme": "nightshift"})

    def look(self):
        return self._look

    def size(self):
        return 330, 400

    def horizon(self):
        return 150

    def ring_center(self):
        return 280, 50

    def now(self):
        return 1000.0


@pytest.fixture
def scene():
    return ns.NightScene(Host())


@pytest.mark.parametrize("done, total, expected", [
    (0, 0, (0, 0)), (1, 5, (1, 5)), (8, 8, (8, 8)),
    (1, 60, (1, 8)),            # something done: at least one lamp is lit
    (59, 60, (7, 8)),           # something left: at least one lamp is not
    (60, 60, (8, 8)), (0, 60, (0, 8)),
])
def test_lamps(done, total, expected):
    assert ns.lamp_count(done, total) == expected


@pytest.mark.parametrize("sit", [False, True])
@pytest.mark.parametrize("arms", ["up", "down"])
@pytest.mark.parametrize("face", list(ns.FACES))
def test_robot_stands_on_the_floor_and_fits(face, arms, sit):
    cells = ns.robot_cells(face, arms, sit)
    assert all(w > 0 and h > 0 for _x, _y, w, h, _t in cells)
    assert max(y + h for _x, y, _w, h, _t in cells) == 0
    assert min(y for _x, y, _w, _h, _t in cells) >= -22
    assert all(-10 <= x and x + w <= 10 for x, _y, w, _h, _t in cells)


@pytest.mark.parametrize("px", [2, 3, 4])
def test_robot_does_not_reach_into_the_text_above(px):
    top = min(y for arms in ("up", "down") for _x, y, _w, _h, _t in ns.robot_cells(arms=arms, lift=1))
    floor = themes.THEMES["nightshift"]["gap"](px) - 12     # DayWindow._horizon
    assert floor + top * px >= 0


def test_faces_stay_on_the_screen():
    for name, cells in ns.FACES.items():
        assert all(0 <= x and x + w <= 10 and 0 <= y and y + h <= 5 for x, y, w, h in cells), name


def test_mood_follows_the_tasks(scene):
    now = scene.t0 + 1

    def mood():
        (face, _arms, sit, _lift), _beat, _progress = scene._picture(now)
        return ("asleep" if face == "asleep" else "awake"), sit
    assert mood() == ("asleep", True)            # nothing planned
    scene.progress = (1, 3)
    assert mood() == ("awake", False)
    scene.progress = (3, 3)
    assert mood() == ("asleep", True)            # day complete
    scene.cheer_from = now
    assert scene._picture(now)[0][:2] == ("happy", "up")
