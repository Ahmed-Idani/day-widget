"""The page of the settings, as plain data: one line for each, and what a click on it does. No UI.

A click takes the next value and shows it at once, so nothing has to be opened or confirmed.
"""
import sys
from dataclasses import dataclass

from parasang.timer.progress import short
from parasang.scenes import THEMES

GOALS = (30, 60, 90, 120, 180, 240, 300, 360, 480)         # minutes a day
SIZES = ("s", "m", "l")
SWITCHES = ("anim", "sounds", "away", "updates", "tray")    # settings that are on or off


@dataclass(frozen=True)
class Choice:
    key: str
    label: str
    value: str                      # "DESERT", "" for a switch
    on: object = None               # True or False for a switch


def after(values, now, back=False):
    """The value next to this one, around the corner at the end. A number that is not among them
    goes to its neighbour."""
    if now in values:
        return values[(values.index(now) + (-1 if back else 1)) % len(values)]
    if isinstance(now, int):
        found = [v for v in values if (v < now if back else v > now)]
        return (found[-1] if back else found[0]) if found else values[-1 if back else 0]
    return values[0]


def choices(store, login, signed_in, tasks=False, system=None):
    """The lines, top to bottom. login: whether it starts at login, None if that can't be set.
    tasks: whether there are tasks of an older version."""
    system = sys.platform if system is None else system
    now = store.settings
    theme = THEMES.get(now["theme"], THEMES["desert"])

    def switch(key, label):
        return Choice(key, label, "", bool(now[key]))
    out = [Choice("theme", "Theme", theme.name),
           Choice("size", "Size", now["size"].upper()),
           switch("anim", "Animations"),
           switch("sounds", "Sounds"),
           Choice("goal", "Daily goal", short(60 * store.goal)),
           switch("away", "Ask when away"),
           switch("tray", "Icon in taskbar" if system == "win32" else "Icon in the bar")]
    if login is not None:
        out.append(Choice("login", "Start at login", "", login))
    out += [switch("updates", "Updates"),
            Choice("account", "Account", "Google" if signed_in else "Sign in"),
            Choice("export", "Export my time", "CSV")]
    if tasks:
        out.append(Choice("tasks", "Export old tasks", "CSV"))
    return tuple(out)


def change(store, key, back=False):
    """(setting, its next value) for a click on a line, or None if it is no setting."""
    now = store.settings.get(key)
    if key in SWITCHES:
        return key, not now
    if key == "theme":
        return key, after(tuple(THEMES), now, back)
    if key == "size":
        return key, after(SIZES, now, back)
    if key == "goal":
        return key, after(GOALS, store.goal, back)
    return None
