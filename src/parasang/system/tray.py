"""The icon in the bar beside the other programs' icons: what it shows and what its
menu holds, as plain data. No UI imports.

Timer is the one place where the icon meets the focus timer.
"""
import os
from dataclasses import dataclass

from parasang import NAME
from parasang.timer import focus
from parasang.system.assets import asset
from parasang.timer.timelog import duration

IDLE, RUNNING, PAUSED, BREAK = "idle", "running", "paused", "break"     # also in the file names
RECENT = 3                          # things to start with one click
LONGEST = 40                        # letters of a name in the menu
FRONT_FOR = 1.0                     # a click on the bar has already taken the focus from Parasang
GONE_AFTER = 5                      # seconds without a bar before Parasang comes back: panels restart
LOCKED_AGAIN = 60                   # seconds until the next look while the screen is locked
ICONS = asset("logo")
SIZES = (16, 20, 22, 24, 28, 32, 40, 44, 48)    # 16, 22 and 24 px bars at 100 to 200 %


@dataclass(frozen=True)
class Now:
    state: str = IDLE
    title: str = ""
    secs: int = 0


@dataclass(frozen=True)
class Item:
    """A line of the menu. Without text it is a separator."""
    text: str = ""
    action: str = ""
    arg: str = ""


class Timer:
    """What the icon asks the focus timer, and tells it. desk: src/parasang/pages/desk.py"""

    def __init__(self, desk):
        self.desk = desk

    def now(self):
        f = self.desk.focus.view()
        if f.state == focus.BREAK:
            return Now(BREAK, "", f.left)
        if f.state == focus.READY:
            return Now()
        return Now(RUNNING if f.state == focus.RUN else PAUSED, f.title, f.worked)

    def recent(self):
        """What was done last and what is done most, without the one that is paused."""
        now = self.now().title.casefold()
        return tuple(name for name in self.desk.focus.usual(RECENT + 1)
                     if name.casefold() != now)[:RECENT]

    def start(self, name=""):
        """Only while nothing runs, like everywhere."""
        return self.desk.do("start", name)

    def pause(self):
        return self.desk.do("pause")

    def resume(self):
        return self.desk.do("resume")

    def stop(self):
        return self.desk.do("stop")


def shorten(name):
    return name if len(name) <= LONGEST else name[:LONGEST - 1].rstrip() + "…"


def headline(now):
    """'write report · 42m', 'Paused · write report · 42m', or "" while nothing goes on."""
    if now.state == IDLE:
        return ""
    before = {PAUSED: "Paused", BREAK: "Break"}.get(now.state)
    return " · ".join(filter(None, (before, shorten(now.title), duration(now.secs))))


def tooltip(now):
    return headline(now) or NAME


def menu(now, recent, visible):
    """The Items of the menu, top to bottom. recent: names. visible: whether the widget is on
    the desktop."""
    # Desktops draw a line that does nothing very pale, so this one opens the page.
    timer = [Item(headline(now), "time")] if now.state != IDLE else []
    if now.state == RUNNING:
        timer.append(Item("Pause", "pause"))
    elif now.state == PAUSED:
        timer.append(Item("Resume", "resume"))
    if now.state != IDLE:
        timer.append(Item("Stop", "stop"))
    begin = []
    if now.state in (IDLE, PAUSED):     # one thing at a time
        begin = [Item("▶ " + shorten(name), "start", name) for name in recent]
    if now.state == IDLE:
        begin.insert(0, Item("Start", "start"))
    # It lies behind the other windows, so "Show" makes sense while it is there, too.
    day = [Item(f"Show {NAME}", "show")] + [Item(f"Hide {NAME}", "hide")] * visible + \
        [Item("Settings", "settings")]
    out = []
    for group in (timer, begin, day, [Item("Remove this icon", "remove"), Item("Quit", "quit")]):
        if group:
            out += ([Item()] if out else []) + group
    return tuple(out)


def label(text, system):
    """The text for Qt, where & means "underline the next letter".

    Over D-Bus Qt turns the first & into _, and GNOME drops the first _. An & at
    the start keeps both of them away from the & and _ in a name.
    """
    return "&" + text if system.startswith("linux") else text.replace("&", "&&")


def click(visible, front_ago):
    """What a click on the icon does. front_ago: seconds since Parasang was in front, 0 if it is."""
    return "hide" if visible and front_ago < FRONT_FOR else "show"


def without_bar(visible, locked):
    """The bar is gone, and with it the menu: "show" Parasang, look again "later", or ""."""
    if visible:
        return ""
    return "later" if locked else "show"    # GNOME takes the icons away while the screen is locked


def ink(bar_is_light):
    """Which set of pictures: a light one for a dark bar. Colours can be seen on both,
    but less well, so they are for when nobody knows (None)."""
    return {True: "dark", False: "light", None: "color"}[bar_is_light]


def icon_files(state, ink, folder=ICONS):
    """{size: path} of the pictures there are for a state."""
    paths = {size: os.path.join(folder, f"tray-{state}-{ink}-{size}.png") for size in SIZES}
    return {size: path for size, path in paths.items() if os.path.isfile(path)}

