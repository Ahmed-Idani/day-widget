"""What each page shows, as plain data. No GTK, no Qt.

A page is built from one of these objects and only turns it into widgets, so
every rule about *what* to show (the order, "↪ 3rd day", the streak) lives here
and is tested without a screen. Both UIs build their first page from
today_view(). The Qt one shows less of it: one mark for important tasks, and one
line under the date.
"""
import os
from dataclasses import dataclass

import updates
from day import tray

PRIO_MARK = {1: "!!!", 2: "!!", 3: "!"}
PRIO_NAME = {1: "High", 2: "Medium", 3: "Low"}

ADD_PLACEHOLDER = "Add a task"
ADD_HINT = ("Enter to add · start or end with !!! / !! / ! for priority\n"
            "Drag tasks to reorder · double-click to edit")
FIRST_PLACEHOLDER = "What do you have to do?"      # Qt, while the list is empty
IMPORTANT_HINT = "Important: goes to the top"
LET_GO = "let go"
LET_GO_HINT = "Drop it from today. It stays in History."


def ordinal(n):
    """1st, 2nd, 3rd, 4th … 11th, 12th, 13th … 21st, 22nd."""
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def carried_text(days, stale):
    """The line under a carried-over task: '↪ from yesterday', '↪ 3rd day'.

    A stale task ends in ' ·', and the UI puts LET_GO after it.
    """
    if stale:
        return f"↪ {ordinal(days + 1)} day ·"
    return "↪ from yesterday" if days == 1 else f"↪ {ordinal(days + 1)} day"


def prio_hint(prio):
    return f"{PRIO_NAME[prio]} priority · click to change"


def next_prio_hint(prio):
    return f"{PRIO_NAME[prio]} priority for the next task · click to change"


@dataclass(frozen=True)
class TaskRowView:
    id: str
    title: str
    prio: int           # 1 high, 2 medium, 3 low
    done: bool
    carried: str        # "" or the line under the title (see carried_text)
    stale: bool         # carried long enough to offer LET_GO

    @property
    def mark(self):
        return PRIO_MARK[self.prio]

    @property
    def important(self):
        return self.prio == 1

    @property
    def since(self):
        """The line under a carried-over task where nothing follows it: '↪ 5th day'."""
        return self.carried.removesuffix(" ·")

    @property
    def editable(self):
        return not self.done


@dataclass(frozen=True)
class TodayView:
    weekday: str        # "Saturday"
    date: str           # "19 December"
    status: str         # under the date: "The sands are quiet", "All done…", or ""
    streak: str         # "◆ 4 days", or "" below two days
    days: int           # the same as a number
    done: int
    total: int
    rows: tuple         # TaskRowView, in the order shown
    empty: str          # shown instead of the list when there are no tasks

    @property
    def ring(self):
        """(value 0..1, text) for the progress ring; it is hidden without tasks."""
        if not self.total:
            return 0.0, ""
        return self.done / self.total, f"{self.done}/{self.total}"

    @property
    def praise(self):
        """The one line under the date in the Qt UI."""
        if self.total and self.done == self.total:
            return self.status
        return f"{self.days} days in a row" if self.days >= 2 else ""

    @property
    def ring_shown(self):
        return bool(self.total)


def today_view(store, look):
    """The today page for this store and look. Reads today's list through the
    Store, so carry-over has run first."""
    theme = look.theme
    tasks = store.tasks
    day = store.clock()
    done, total = store.progress()
    if not tasks:
        status = theme["fresh"]
    elif done == total:
        status = theme["all_done"]
    else:
        status = ""             # the ring already says "2/5"
    days = store.streak()
    rows = []
    for t in store.ordered():
        carried_days = store.carried_days(t)
        carried, stale = "", False
        if carried_days and not t["done"]:
            stale = store.is_stale(t)
            carried = carried_text(carried_days, stale)
        rows.append(TaskRowView(id=t["id"], title=t["title"], prio=t["prio"], done=t["done"],
                                carried=carried, stale=stale))
    return TodayView(weekday=day.strftime("%A"), date=f"{day.day} {day:%B}", status=status,
                     streak=f"◆ {days} days" if days >= 2 else "", days=days, done=done, total=total,
                     rows=tuple(rows), empty=theme["empty"])


# ── settings ──

SETTINGS = (("size", "Size", (("s", "S"), ("m", "M"), ("l", "L"))),
            ("anim", "Animations", ((True, "On"), (False, "Off"))),
            ("tray", tray.setting_name(), ((True, "On"), (False, "Off"))))
SAME_EVERYWHERE = "Same tasks on all\nmy computers"


def version():
    """'Day 0.4.0', or 'Day'."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return f"Day {updates.read_version(os.path.join(here, updates.MAIN)) or ''}".strip()
