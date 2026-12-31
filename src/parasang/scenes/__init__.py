"""The scenes, and the one list that knows them all. No UI toolkit, no timers.

THEMES maps the setting "theme" to what the UI needs: a scene for the timer page, one for the
small window and the places of its story. Another theme is one more line here.

stage.py has what a page needs to know: the Moment, and what every scene can do. The scenes are
journey.py (the desert), sea.py, forest.py, wonders.py (the painted book), nightrain.py (a rainy
city) and shift.py (the robot). The rest is drawing: cells.py (bit masks and dithering), hours.py
(the sky and all colours by the hour), land.py (sky, dunes, water), digits.py (the time as a
building), pen.py (small drawings), figures.py (people and camels), ships.py, trees.py, animals.py,
painting.py, city.py, plates.py (names and buttons), pages.py (the towers of the week, the road of a
group), and places.py with sea_, forest_, wonders_ and nightrain_places.py (a landmark for each of
the 20 places of a story).
"""
from typing import NamedTuple

from parasang.scenes import forest_places, nightrain_places, places, sea_places, wonders_places
from parasang.scenes.forest import ForestScene, MiniForest
from parasang.scenes.journey import JourneyScene, MiniJourney
from parasang.scenes.nightrain import MiniNightRain, NightRainScene
from parasang.scenes.sea import MiniSea, SeaScene
from parasang.scenes.shift import MiniShift, ShiftScene
from parasang.scenes.wonders import MiniWonders, WondersScene
from parasang.timer.stories import DESERT, FOREST, NIGHT_RAIN, SEA, WONDERS


class Theme(NamedTuple):
    name: str
    scene: type                     # a Stage
    mini: type                      # a MiniStage
    places: tuple = ()              # its story: (hours, name, line)
    sights: object = None           # its landmarks: draw(sheet, c, place, x, ground)


THEMES = {
    "desert": Theme("Desert", JourneyScene, MiniJourney, DESERT, places.PLACES),
    "sea": Theme("Sea", SeaScene, MiniSea, SEA, sea_places.PLACES),
    "forest": Theme("Forest", ForestScene, MiniForest, FOREST, forest_places.PLACES),
    "wonders": Theme("Wonders", WondersScene, MiniWonders, WONDERS, wonders_places.PLACES),
    "nightrain": Theme("Night rain", NightRainScene, MiniNightRain, NIGHT_RAIN, nightrain_places.PLACES),
    "nightshift": Theme("Robot", ShiftScene, MiniShift),
}


def theme_of(key):
    """The Theme for a saved setting; one that is unknown here is the desert."""
    return THEMES.get(key) or THEMES["desert"]
