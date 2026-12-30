"""The sky and every colour by the hour of the day, and the colours of the desert. Standard library only.

Four looks (night, dawn, day, dusk) are mixed into each other, in steps of
five minutes, so the picture stays the same for a while and is not built
again all the time. The hour is passed in; the real times of sunrise, which
depend on the place and the season, are not known here.
"""
from functools import lru_cache
from types import SimpleNamespace

STEPS = 24 * 12                     # one picture every five minutes


def rgb(text):
    return tuple(int(text[i:i + 2], 16) / 255 for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


WHITE = (1.0, 1.0, 1.0)
AMBER, TEAL = rgb("FFB24A"), rgb("5CF0D0")          # the light in the walls: focus, break
FIRE, GLOW = rgb("FFE08A"), rgb("FF9A3C")

# dune: (lit side, shaded side), far to near. clay: wall, side, edge, spots.
# stars: how many and how bright. air: what the light does to other colours.
_LOOKS = {
    "night": dict(
        sky="05061A 090B26 0F1236 181A4A 26235E 3A2F70",
        dune="332C6A 28225A 2A2352 1E1942 1D173A 130F2A 110D22 0A0716",
        rim="8C86D8", clay="4A3A5E 2A2040 9A8AD0 6A5A9A", ink="FFE2B0 0A0618",
        cloth="2A2048 150F2A C8BCE0 1B1434 6A3E2A", moon="E6E8F4 9A9CC8", air="7C78C4", stars=1.0),
    "dawn": dict(
        sky="17143E 35225C 66306E A54770 DE7568 F8B57C",
        dune="C27C7C 99586E A05A66 74405A 6A3650 482440 351B34 221024",
        rim="FFD9A8", clay="74403E 4C2A3A FFC090 8E5248", ink="FFE2B0 17143E",
        cloth="4A2440 28122A FFE3C0 2E1428 6A3E2A", moon="F4DCD8 C49AAC", air="E8B4B4", stars=0.4),
    "day": dict(
        sky="1D5874 2F7C8C 5FA7A0 9CCAAE DCDCB0 F8E8BE",
        dune="EBC68A CB9E6A E0AC68 B8824C C88C4C 98643A 8A5830 5C3820",
        rim="FFF2CC", clay="784426 543220 FFE0A4 92562E", ink="FFFFFF 1D4A64",
        cloth="7A3A2C 4A2020 FFF6E0 6A4026 7A4A30", moon="F4F0E4 C8D0C8", air="FFFFFF", stars=0.0),
    "dusk": dict(
        sky="130A26 29113A 541840 8E2C3E CE5A30 F8A044",
        dune="A24A36 762E36 7E3428 541E26 54201C 34121A 2A1014 190A10",
        rim="FFB066", clay="703626 441E1E F0955A 984E32", ink="FFE2B0 0A0618",
        cloth="341620 1A0810 FFE0B0 1E0A10 6A3E2A", moon="F3E0C4 C49A8E", air="E89A7C", stars=0.5),
}


def table(looks):
    """The looks as {name: {what: [colours or numbers]}}."""
    return {name: {k: [rgb(c) for c in v.split()] if isinstance(v, str) else [(v,)]
                   for k, v in look.items()} for name, look in looks.items()}


_LOOKS = table(_LOOKS)

# Between two of these hours the looks are mixed; a look twice in a row stays.
_DAY = ((0.0, "night"), (4.75, "night"), (6.0, "dawn"), (6.5, "dawn"), (8.25, "day"),
        (16.5, "day"), (18.25, "dusk"), (19.0, "dusk"), (20.75, "night"), (24.0, "night"))

SUN_UP, SUN_DOWN = 6.75, 18.0
MOON_UP, MOON_DOWN = 17.5, 7.0      # it is seen a little at dawn and at dusk


def step_of(hour):
    """The hour (0..24, anything else is wrapped) as one of STEPS pictures."""
    return int(hour % 24 * 12) % STEPS


def mixed(looks, step):
    """The colours of this step of the day from a theme's table() of looks: what every scene
    needs has a name, `look` holds all of them."""
    hour = step / 12
    for (h0, a), (h1, b) in zip(_DAY, _DAY[1:]):
        if h0 <= hour < h1:
            break
    t = (hour - h0) / (h1 - h0)
    a, b = looks[a], looks[b]
    look = {k: [mix(p, q, t) for p, q in zip(a[k], b[k])] for k in a}
    cloth = look["cloth"]
    return SimpleNamespace(
        hour=hour, look=look, sky=look["sky"], ink=look["ink"][0], shadow=look["ink"][1],
        robe=cloth[0], fold=cloth[1], turban=cloth[2], hide=cloth[3], skin=cloth[4],
        moon=look["moon"], air=look["air"][0], stars=look["stars"][0][0],
        sun_at=_way(hour, SUN_UP, SUN_DOWN), moon_at=_way(hour, MOON_UP, MOON_DOWN))


@lru_cache(maxsize=16)
def colours(step):
    """Everything in the desert that has a colour in this step of the day."""
    c = mixed(_LOOKS, step)
    dune = c.look["dune"]
    c.dune, c.rim = list(zip(dune[::2], dune[1::2])), c.look["rim"][0]
    c.wall, c.side, c.edge, c.spots = c.look["clay"]
    c.ground = c.dune[3][1]
    return c


def _way(hour, up, down):
    """How far a sun or moon is on its way across the sky (0..1), or None when it is down."""
    long = (down - up) % 24
    gone = (hour - up) % 24
    return gone / long if gone <= long else None


def lamp(c, colour):
    """The light in the walls: paler by day, or it would drown in the sun."""
    return mix(colour, WHITE, 0.35 * (1 - c.stars))


def lit(c, colour):
    """A colour in the light of this hour, still bright enough to know the thing by it."""
    return tuple(p * (0.35 + 0.65 * q) for p, q in zip(colour, c.air))


def luminance(colour):
    """How bright a colour is for the eye, 0..1."""
    r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in colour)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """How much two colours differ for the eye, as in WCAG: 1 (the same) to 21."""
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)
