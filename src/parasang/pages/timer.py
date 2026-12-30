"""The first page: one time, one button. And the small window. No UI toolkit."""
from parasang.art import pixel
from parasang.pages.page import Page
from parasang.pages.paper import AMBER, DARK, INK, TEAL, fit_text, odd

HINT = "What will you do?"
BELOW = 77                          # art pixels under the road, for the buttons


class TimerPage(Page):
    name, live = "timer", True

    def __init__(self, app):
        super().__init__(app)
        self.typing = None          # "name" or "length"

    @property
    def editing(self):
        return self.typing is not None

    def do(self, action, arg=None):
        self.typing = None
        return self.app.do(action, arg)

    def _type(self, what):
        self.typing = what

    def _stop_typing(self):
        self.typing = None

    def leave(self):
        self.typing = None

    def key(self, name):
        if name == "enter":
            self.do("main")
            return True
        if name == "escape":
            if self.typing:
                self.typing = None
            elif self.desk.choosing:
                self.app.do("choose")
            elif self.app.view.party:
                self.app.do("party")
            else:
                return False
            return True
        return False

    def paint(self, p):
        v = self.app.view
        if self.typing == "name" and not v.naming or self.typing == "length" and not v.lengths:
            self.typing = None
        if v.party:
            p.text("Today's goal reached", p.w // 2, 10 + p.rim, 1, AMBER, "center", p.w - 12)
            p.spot("main", (0, 0, p.w, p.h), "Your goal is reached. Go on", lambda: self.do("party"))
            return
        y = p.h - 67
        if v.lengths:
            self._lengths(p, v, y)
        elif v.main == "start":
            p.plate("main", "START", (p.w - 96) // 2, y, 96, 23, v.says, lambda: self.do("main"), k=2)
            x = (p.w + 96) // 2 + 7
            p.sign("choose", "glass", x, y + 7, "How long", lambda: self.do("choose"), a=0.55, room=5)
            self._names(p, v.names, y + 32 - min(1, p.rim))
        else:
            tint = TEAL if v.moment.state == "break" else AMBER
            p.plate("main", v.main, p.w // 2 - 38, y + 2, 34, 21, v.says, lambda: self.do("main"), colour=tint)
            p.plate("stop", "stop", p.w // 2 + 4, y + 2, 34, 21, v.stop, lambda: self.do("stop"), on=False)
        resting = v.main in ("start", "")
        self.tabs(p, faint=not resting)
        a = 0.45 if p.awake else 0.16
        if self.typing == "name" and v.naming and not v.note:
            self._typing_name(p, v)
            return
        p.sign("mini", "small", p.w - 16 - p.rim, 7 + p.rim, "Small window", lambda: self.app.mini(True), a=a, room=5)
        if v.note or self.app.said:
            self._note(p, v.note)
        elif self.app.newer:
            p.sign("update", "down", 8 + p.rim, 7 + p.rim, f"Version {self.app.newer} is there. Click to update",
                   self.app.install_update, colour=TEAL, a=0.9, room=5)
        if v.naming and not v.note and not self.app.said and self.app.name_at():
            self._name(p, v)

    # ── the parts ──
    def _name(self, p, v):
        """The scene wrote the name, or before START an invitation. Here: a pencil beside it, that
        says it can be changed."""
        y, k = self.app.name_at()
        if odd(v.moment.name):
            wide = p.w - 66
            p.text(v.name, p.w // 2, y, k, INK, "center", wide)
            x = (p.w + wide) // 2
        else:
            text, k = fit_text(v.moment.name, p.w - 66, k)
            wide = pixel.text_size(text, k)[0]
            x = (p.w + wide) // 2
        p.picture("pen", x + 4, y + 7 * k // 2 - 4, AMBER, 1.0 if p.awake else 0.7)
        left = x - wide - 4
        p.spot("name", (left, y - 3, x + 15 - left, 7 * k + 6),
               "Give it a name" if v.unnamed or not v.name else "Change the name", lambda: self._type("name"))

    def _typing_name(self, p, v):
        """A real line to type in, over the whole width, with a button that finishes it."""
        at, k = self.app.name_at() or (6, 1)
        x, y = 5 + p.rim, max(5 + p.rim, at + 7 * k // 2 - 8)       # where the name was
        w = p.w - 2 * x - 21
        p.panel(x - 2, y - 2, p.w - 2 * x + 4, 21, 1.0)
        p.entry("name", (x, y, w, 17), "" if v.unnamed else v.name, HINT, "Name",
                lambda text: self.do("rename", text), self._stop_typing, align="left", keep=True,
                enter=None if v.name else lambda text: self.do("start", text))
        p.plate("named", "", x + w + 3, y, 18, 15, "Done", self._stop_typing)
        p.picture("ok", x + w + 7, y + 3, DARK)

    def _names(self, p, names, y):
        """What was done last and what is done most, each a click. As many as can be read."""
        room, gap = p.w - 20, 8
        for n in range(len(names), 0, -1):
            each = (room - gap * (n - 1)) // n - 6
            wide = [max(24, pixel.text_size(name, 1)[0]) for name in names[:n]]
            if sum(wide) + 6 * n + gap * (n - 1) <= room:
                break
            wide = [min(each, w) for w in wide]
            if n == 1 or all(w <= each and (len(name) * 6 - 1 <= each or each >= 48)
                             for w, name in zip(wide, names)):
                break
        else:
            return
        x = (p.w - sum(wide) - 6 * n - gap * (n - 1)) // 2
        for name, w in zip(names, wide):
            p.sheet.cells([(x, y + 1 + j, len(r), 1) for j, r in enumerate(("#", "##", "###", "##", "#"))],
                          AMBER, 0.9)
            p.text(name, x + 6, y, 1, p.ink, room=w, shadow=not p.bright)
            p.spot(f"start {name}", (x - 3, y - 4, w + 12, 13 - min(1, p.rim)), f"Start {name}",
                   lambda n=name: self.do("start", n))
            x += w + 6 + gap

    def _lengths(self, p, v, y):
        """Count up, or down from 25, 50, 90 or an own number."""
        n, gap = len(v.lengths) + 1, 4
        w = (p.w - 16 - gap * (n - 1)) // n
        x = (p.w - w * n - gap * (n - 1)) // 2
        own = v.minutes if all(one.minutes != v.minutes for one in v.lengths) else 0
        first = x
        for one in (*v.lengths, None):
            if one is None and self.typing == "length":
                p.entry("length", (x, y, w, 21), str(own or ""), "", "Minutes",
                        lambda text: self.do("length", text) if text.strip() else self._stop_typing(),
                        self._stop_typing, most=3, keep=True)
            elif one is None:
                p.plate("own", str(own) if own else "..", x, y, w, 21, "Another number of minutes",
                        lambda: self._type("length"), on=bool(own))
            else:
                p.plate(f"{one.minutes} minutes", one.text, x, y, w, 21,
                        f"{one.minutes} minutes" if one.minutes else "Count up, without an end",
                        lambda m=one.minutes: self.do("length", m), on=one.on)
                if not one.minutes:
                    ink = (0.16, 0.06, 0.03) if one.on else INK
                    p.picture("up", x + (w - 7) // 2, y + 6, ink)
            x += w + gap
        p.text("COUNT UP", first, y + 30 - p.rim, 1, p.ink, shadow=not p.bright)
        p.text("COUNT DOWN", x - gap, y + 30 - p.rim, 1, p.ink, "right", shadow=not p.bright)

    def _note(self, p, note):
        """One thing said, over the sky: never a window, and nothing waits for it."""
        text = self.app.said or note.text
        buttons = () if self.app.said else note.buttons
        room = p.w - 26
        h = 9 + p.height(text, room, 11) + (17 if buttons else 0)
        p.panel(6, 3, p.w - 12, h, 1.0)
        y = p.lines(text, p.w // 2, 9, room, step=11)
        if self.app.said and not self.app.updating:
            p.spot("said", (6, 3, p.w - 12, h), "Put it away", lambda: self.app.say(""))
        if buttons:
            what = None if note.what == "away" else note.what
            p.pair(y + 1, *((f"note {action}", word, word.capitalize(),
                             lambda a=action: self._answer(a, what), False) for word, action in buttons))

    def _answer(self, action, what):
        if action == "export":
            self.app.export("tasks")
        elif action == "ok":
            self.do("ok", what)
        else:
            self.do(action)


class MiniPage(Page):
    """The low window: name, time, one button. A sign or a double click goes back."""
    name, live = "mini", True

    def key(self, name):
        if name == "enter":
            return self.app.do("main") or True
        if name == "escape":
            self.app.mini(False)
            return True
        return False

    def paint(self, p):
        v = self.app.view
        x, y, w, h = (n // p.s for n in self.app.scene_button())
        if v.note and v.note.what == "away":
            left = p.w - 98
            p.panel(left - 4, 2, 100, p.h - 4, 0.92)
            p.text(v.note.text.partition(".")[0].removeprefix("You were ").upper(), left + 46, 5, 1, INK, "center", 92)
            for (word, action), at, wide in zip(v.note.buttons, (left, left + 42), (38, 50)):
                p.plate(f"note {action}", word, at, 15, wide, 12, word.capitalize(),
                        lambda a=action: self.app.do(a), on=False, k=1)
            return
        p.spot("main", (x, y, w, h), "Your goal is reached. Go on" if v.party else v.says,
               lambda: self.app.do("party" if v.party else "main"))
        nx, ny, room = (v // p.s for v in self.app.name_at())
        if v.name and odd(v.name) and room:
            p.text(v.name, nx, ny, 1, INK, room=room)
        if v.note and v.note.what == "problem" and p.w > 100:
            p.panel(p.w // 3, 1, x - p.w // 3 - 4, 11)
            p.text("Can't save", p.w // 3 + 3, 3, 1, AMBER, room=x - p.w // 3 - 8)
        p.sign("big", "big", 4, 4, "Big window", lambda: self.app.mini(False),
               a=0.7 if p.awake else 0.0, room=3)
