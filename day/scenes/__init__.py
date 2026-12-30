"""The new scenes of the timer page: the journeys of Ibn Battuta. No UI toolkit, no timers.

A page uses one class per theme and the Moment: journey.py (the desert), sea.py,
forest.py, wonders.py (the painted book), nightrain.py (no journey, a rainy city).
stage.py has what they share. The rest is drawing: cells.py (bit masks and
dithering), hours.py (the sky and all colours by the hour), land.py (sky, dunes,
water), digits.py (the time as a building), pen.py (small drawings), figures.py
(people and camels), ships.py, trees.py, animals.py, painting.py, city.py, plates.py
(names and buttons), and places.py, sea_places.py, forest_places.py,
wonders_places.py, nightrain_places.py (a landmark for each of the 20 places of
a story).

Not in scenes.SCENES yet: the old scenes stay what the app shows for now.
"""
