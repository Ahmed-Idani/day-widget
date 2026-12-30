"""What every page has: the four signs at its foot, and the way back. No UI toolkit."""
from parasang.pages.paper import AMBER, INK, Slider

TABS = (("timer", "clock", "Timer"), ("time", "bars", "My time"), ("groups", "people", "Groups"),
        ("settings", "gear", "Settings"))
FOOT = 22                           # from the top of the signs to the edge of the card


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
            mid = round(p.w / 2 + (i - 1.5) * 32)
            a = 1.0 if here and not faint else 0.45 if p.awake or not faint else 0.16
            p.sign(name, sign, mid - 4, y, says, lambda n=name: self.app.go(n), a=a, word=says)


class Listing:
    """Rows of which only some fit: which ones are shown, and signs to go on."""

    def __init__(self):
        self.first = self.most = self.room = 0

    def cut(self, rows, room):
        self.most, self.room = max(0, len(rows) - room), room
        self.first = min(max(0, self.first), self.most)
        return rows[self.first:self.first + room]

    def move(self, steps):
        before = self.first
        self.first = min(max(0, self.first + steps), self.most)
        return self.first != before

    def bar(self, p, y, h, moved=None):
        """A slider at the right edge, to see where one is and to go somewhere else. moved(): it did."""
        if not self.most:
            return
        x, size = p.w - 9, max(12, h * self.room // (self.most + self.room))
        at = y + (h - size) * self.first // self.most
        p.sheet.rect(x + 1, y, 1, h, INK, 0.3)
        p.sheet.rect(x, at, 3, size, AMBER)
        held = size / 2                         # from the top of the handle to the mouse

        def grab(to, first):
            nonlocal held
            if first:
                held = to - at if at <= to <= at + size else size / 2
            before, share = self.first, (to - held - y) / max(1, h - size)
            self.first = min(self.most, max(0, round(share * self.most)))
            if moved and self.first != before:
                moved()
            return self.first != before
        p.slider = Slider((x - 5, y, 14, h), grab)
