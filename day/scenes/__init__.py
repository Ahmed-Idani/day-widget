"""The scenes, and the one list that knows them all. No UI toolkit, no timers.

THEMES maps the setting "theme" to what the UI needs: a scene for the timer page, one for the
small window and the places of its story. Another theme is one more line here.

stage.py has what a page needs to know: the Moment, and what every scene can do. journey.py is
the desert, sea.py the sea, shift.py the robot. The rest is drawing: cells.py (bit masks and
dithering), hours.py (the sky and all colours by the hour), land.py (sky, dunes, water),
digits.py (the time as a building), pen.py (small drawings), figures.py (people and camels),
ships.py, places.py and sea_places.py (a landmark for each of the 20 places of a story),
plates.py (names and buttons) and pages.py (the towers of the week, the road of a group).
"""
from typing import NamedTuple

from day.scenes import places, sea_places
from day.scenes.journey import JourneyScene, MiniJourney
from day.scenes.sea import MiniSea, SeaScene
from day.scenes.shift import MiniShift, ShiftScene
from day.stories import DESERT, SEA


class Theme(NamedTuple):
    name: str
    scene: type                     # a Stage
    mini: type                      # a MiniStage
    places: tuple = ()              # its story: (hours, name, line)
    sights: object = None           # its landmarks: draw(sheet, c, place, x, ground)


THEMES = {
    "desert": Theme("Desert", JourneyScene, MiniJourney, DESERT, places.PLACES),
    "sea": Theme("Sea", SeaScene, MiniSea, SEA, sea_places.PLACES),
    "nightshift": Theme("Robot", ShiftScene, MiniShift),
}


def theme_of(key):
    """The Theme for a saved setting; one that is unknown here is the desert."""
    return THEMES.get(key) or THEMES["desert"]
