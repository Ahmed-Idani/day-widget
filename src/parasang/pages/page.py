"""What every page has: the four signs at its foot, and the way back. No UI toolkit."""
from parasang.pages.paper import AMBER, INK

TABS = (("timer", "clock", "Timer"), ("time", "bars", "My time"), ("groups", "people", "Groups"),
        ("settings", "gear", "Settings"))
FOOT = 15                           # from the top of the signs to the edge of the card


class Page:
    name = ""
    live = False                    # drawn over the scene of the timer
    editing = False                 # somebody is typing: nothing may come in between

    def __init__(self, app):
        self.app, self.store, self.log, self.desk = app, app.store, app.log, app.desk

    def paint(self, p):
        raise NotImplementedError

    def colours(self):
        """The colours behind it, or None: those of the scene."""
        return None

    # what the user does
    def key(self, name):
        """A key nobody else took: "enter", "escape", "up", "down", "left" or "right". True if it
        did something."""
        if name == "escape":
            self.app.go("timer")
            return True
        return False

    def scroll(self, steps):
        """The wheel. True if there is more to see now."""
        return False

    def leave(self):
        """Another page comes."""

    def tabs(self, p, faint=False):
        y = p.h - FOOT - p.rim
        for i, (name, sign, says) in enumerate(TABS):
            here = name == self.name
            x = round(p.w / 2 + (i - 1.5) * 30) - 4
            a = 1.0 if here and not faint else 0.45 if p.awake or not faint else 0.16
            p.sign(name, sign, x, y, says, lambda n=name: self.app.go(n), a=a)


class Listing:
    """Rows of which only some fit: which ones are shown, and signs to go on."""

    def __init__(self):
        self.first = self.most = 0

    def cut(self, rows, room):
        self.most = max(0, len(rows) - room)
        self.first = min(max(0, self.first), self.most)
        return rows[self.first:self.first + room]

    def move(self, steps):
        before = self.first
        self.first = min(max(0, self.first + steps), self.most)
        return self.first != before

    def bar(self, p, x, y, h):
        """A thin line that says where one is."""
        if self.most:
            p.sheet.rect(x, y, 1, h, INK, 0.15)
            size = max(4, h // (self.most + 1))
            p.sheet.rect(x, y + (h - size) * self.first // self.most, 1, size, AMBER, 0.8)
