"""The settings: one line for each, a click changes it. And the account. No UI toolkit."""
from parasang.online import sync, teams
from parasang.pages.choices import choices
from parasang.pages.groups import google
from parasang.pages.page import FOOT, Page
from parasang.pages.paper import AMBER, INK, RED, TEAL, dim
from parasang.scenes import pages as pictures
from parasang.scenes.hours import colours, step_of


class SettingsPage(Page):
    """where: None, "account", "name", "sync" (what it sends, before it is on) or "sure"."""
    name = "settings"

    def __init__(self, app):
        super().__init__(app)
        self.where, self.sure = None, None      # sure: (question, word, what to do)
        self.wrong = ""

    @property
    def editing(self):
        return self.where == "name"

    def colours(self):
        return colours(step_of(22))

    def key(self, name):
        if name == "escape" and self.where:
            self._to(None if self.where == "account" else "account")
            return True
        return super().key(name)

    def leave(self):
        self.where = None

    def _to(self, where):
        self.where, self.wrong = where, ""

    def _click(self, key, back=False):
        if key == "account":
            self._to("account")
            if self.app.signed_in and not self.app.club:
                self.app.share()                # it brings the name
        elif key in ("export", "tasks"):
            self.app.export("time" if key == "export" else "tasks")
        else:
            self.app.change(key, back)

    def paint(self, p):
        pictures.quiet(p.sheet, p.c, p.h - 47)
        if self.where in ("name", "sync") and not self.app.signed_in:
            self.where = "account"
        {None: self._rows, "account": self._account, "name": self._name, "sync": self._sync,
         "sure": self._sure}[self.where](p)
        self.tabs(p)

    def _switch(self, p, x, y, on):
        p.sheet.cells(((x + 1, y, 14, 1), (x, y + 1, 16, 5), (x + 1, y + 6, 14, 1)), TEAL if on else INK,
                      0.9 if on else 0.18)
        p.sheet.rect(x + (9 if on else 1), y + 1, 6, 5, (0.03, 0.12, 0.12) if on else INK, 1 if on else 0.6)

    def _line(self, p, y, h, key, label, value, on, says, run, back=None):
        """A line: what it is on the left, how it is on the right."""
        at = y + (h - 7) // 2
        wide = 16 if on is not None else p.text(value, p.w - 14, at, 1, AMBER, "right", p.w // 2)
        if on is not None:
            self._switch(p, p.w - 30, at, on)
        p.text(label, 14, at, 1, INK, room=p.w - 34 - wide)
        p.sheet.rect(14, y + h - 1, p.w - 28, 1, INK, 0.08)
        state = "" if on is None else ": on" if on else ": off"
        p.spot(key, (8, y, p.w - 16, h), says + state, run, back)

    def _rows(self, p):
        rows = choices(self.store, self.app.login, self.app.signed_in, self.desk.has_tasks())
        room = p.h - FOOT - 14
        h = min(16, room // len(rows))
        y = 6 + (room - h * len(rows)) // 2
        for c in rows:
            self._line(p, y, h, c.key, c.label, c.value, c.on, f"{c.label} {c.value}".strip(),
                       lambda k=c.key: self._click(k), lambda k=c.key: self._click(k, back=True))
            y += h
        said = self.app.said
        if said:
            p.panel(6, p.h - FOOT - 30, p.w - 12, 24, 0.95)
            p.lines(said, p.w // 2, p.h - FOOT - 26, p.w - 24)

    def _head(self, p, title):
        p.text(title, p.w // 2, 16, 2, INK, "center")
        p.sign("back", "back", 12, 9, "Back", lambda: self.key("escape"), a=0.8)

    def _account(self, p):
        app, mid, room = self.app, p.w // 2, p.w - 28
        self._head(p, "Account")
        wrong = self.wrong or app.wrong or app.sync_problem
        if not app.signed_in:
            y = p.lines("For groups, and the same time on all your computers. You don't need it to focus.",
                        mid, 42, room)
            y = google(p, app, y + 8)
            p.lines(wrong, mid, y, room, RED)
            return
        y = 40
        rows = [("name", "Name", teams.groups_view(app.club).name or "..", None, "Your name in the groups",
                 lambda: self._to("name")),
                ("sync", "Sync", "", app.sync_on, "The same on all my computers", self._sync_click)]
        if app.copy_left and not app.sync_on:
            rows.append(("erase", "Erase the synced copy", "", None, "Erase the copy on the server", app.sync_erase))
        rows += [("out", "Sign out", "", None, "Sign out", app.sign_out),
                 ("delete", "Delete the account", "", None, "Delete the account", self._ask_delete)]
        for key, label, value, on, says, run in rows:
            self._line(p, y, 18, key, label, value, on, says, run)
            y += 18
        p.lines(wrong, mid, y + 8, room, RED)

    def _sync_click(self):
        if self.app.sync_on:
            self.app.sync_turn(False)
        else:
            self._to("sync")

    def _sync(self, p):
        self._head(p, "Sync")
        y = p.lines(sync.ASK, p.w // 2, 42, p.w - 24)

        def yes():
            self.app.sync_turn(True)
            self._to("account")
        p.pair(y + 8, ("yes", "YES", "Yes, send them", yes, True),
               ("no", "NO", "No", lambda: self._to("account"), False), h=17)

    def _ask_delete(self):
        self.sure = ("Your groups forget you, and the synced copy goes. Your time on this computer stays.",
                     "DELETE", self.app.delete_account)
        self._to("sure")

    def _sure(self, p):
        question, word, run = self.sure
        self._head(p, "Sure?")
        y = p.lines(question, p.w // 2, 42, p.w - 24)

        def yes():
            self._to("account")
            run()
        p.pair(y + 8, ("yes", word, word.capitalize(), yes, False),
               ("no", "NO", "No", lambda: self._to("account"), True), h=17)

    def _name(self, p):
        self._head(p, "Name")
        y = p.lines("Your friends see this name.", p.w // 2, 42, p.w - 24)

        def save(text):
            if text.strip():
                self.app.run(lambda: self.app.call("PATCH", "/me", {"nickname": text.strip()}), then)

        def then(_answer, wrong):
            self.wrong = wrong
            if not wrong:
                if self.where == "name":
                    self.where = "account"
                self.app.share()
        p.entry("name", (14, y + 4, p.w - 28, 19), teams.groups_view(self.app.club).name, teams.ASK["rename"],
                "Your name", save, lambda: self._to("account"), most=40)
        p.text("Enter saves it", p.w // 2, y + 32, 1, dim(INK, 0.6), "center")
        if self.wrong:
            p.lines(self.wrong, p.w // 2, y + 46, p.w - 24, RED)
