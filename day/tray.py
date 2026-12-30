"""The icon in the bar beside the other programs' icons: what it shows and what its
menu holds, as plain data. No GTK, no Qt.

Timer is the one place where the icon meets the time tracker. Another timer
only has to answer the same six calls.
"""
import os
import sys
from dataclasses import dataclass

from day.timelog import duration

IDLE, RUNNING, PAUSED, BREAK = "idle", "running", "paused", "break"     # also in the file names
RECENT = 3                          # things to start with one click
LONGEST = 40                        # letters of a name in the menu
FRONT_FOR = 1.0                     # a click on the bar has already taken the focus from Day
GONE_AFTER = 5                      # seconds without a bar before Day comes back: panels restart
LOCKED_AGAIN = 60                   # seconds until the next look while the screen is locked
ICONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "logo")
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
    """What the icon asks the time tracker, and tells it.

    TimeLog knows no pause: pausing ends the entry, and going on starts another
    one with its name. So what ran last while this program was open is what is
    paused, until it is stopped, deleted, or its task is done.
    """

    def __init__(self, store, log):
        self.store, self.log = store, log
        self._last = None               # id of the entry that runs, or ran last

    def _open_tasks(self):
        roots = self.store.roots()
        return {roots[t["id"]] for t in self.store.tasks if not t["done"]}

    def now(self):
        run = self.log.running
        if run:
            self._last = run["id"]
            return Now(RUNNING, run["title"], self.log.running_secs())
        entry = self.log.find(self._last) if self._last else None
        if entry and (entry.task is None or entry.task in self._open_tasks()):
            return Now(PAUSED, entry.title, entry.secs)
        self._last = None
        return Now()

    def recent(self):
        """((id, name), ...): what was worked on last, without finished tasks and what is paused."""
        now, still, found = self.now(), self._open_tasks(), {}
        for e in reversed(self.log.entries):
            name = e.title.casefold()
            if name != now.title.casefold() and (e.task is None or e.task in still):
                found.setdefault(name, (e.id, e.title))
                if len(found) == RECENT:
                    break
        return tuple(found.values())

    def start(self, eid):
        """Go on with something from before. Like everywhere, only while nothing runs."""
        return not self.log.running and self.log.again(eid)

    def pause(self):
        self.now()                      # it may have been started a moment ago
        self.log.pause()

    def resume(self):
        return bool(self._last) and self.start(self._last)

    def stop(self):
        self.log.pause()
        self._last = None


def shorten(name):
    return name if len(name) <= LONGEST else name[:LONGEST - 1].rstrip() + "…"


def headline(now):
    """'write report · 42m', 'Paused · write report · 42m', or "" while nothing goes on."""
    if now.state == IDLE:
        return ""
    before = {PAUSED: "Paused", BREAK: "Break"}.get(now.state)
    return " · ".join(filter(None, (before, shorten(now.title), duration(now.secs))))


def tooltip(now):
    return headline(now) or "Day"


def menu(now, recent, visible):
    """The Items of the menu, top to bottom. visible: whether Day is on the desktop."""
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
        begin = [Item("▶ " + shorten(name), "start", eid) for eid, name in recent]
    if now.state == IDLE:
        begin.append(Item("Start…", "new"))
    # Day lies behind the other windows, so "Show" makes sense while it is there, too.
    day = [Item("Show Day", "show")] + [Item("Hide Day", "hide")] * visible + \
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
    """What a click on the icon does. front_ago: seconds since Day was in front, 0 if it is."""
    return "hide" if visible and front_ago < FRONT_FOR else "show"


def without_bar(visible, locked):
    """The bar is gone, and with it the menu: "show" Day, look again "later", or ""."""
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


def setting_name(system=None):
    system = sys.platform if system is None else system
    return "Icon in the\ntaskbar" if system == "win32" else "Icon in the\ntop bar"
