"""The groups: everybody of one group walks to its town, as far as they worked. No UI toolkit.

What the server said is turned into words by src/parasang/online/teams.py.
"""
import zlib

from parasang.online import teams
from parasang.pages.page import FOOT, Listing, Page
from parasang.pages.paper import AMBER, INK, RED, Image, dim
from parasang.scenes import pages as pictures
from parasang.scenes.hours import colours, step_of

ROW = 28
GOOGLE = (180, 40)                  # the size of Google's own button; it is never drawn otherwise


def google(p, app, y):
    """Google's button, or what to do while the browser is open. y in art pixels. Returns the y after it."""
    if app.signing_in:
        y = p.lines("Go on in your browser.", p.w // 2, y, p.w - 24)
        p.pair(y + 3, ("cancel", "CANCEL", "Cancel", app.sign_in, False))
        return y + 24
    w, h = GOOGLE
    x = (p.w * p.s - w) // 2
    p.images.append(Image("google", (x, y * p.s, w, h)))
    p.spot("google", (x // p.s, y, w // p.s, h // p.s), "Sign in with Google", app.sign_in)
    return y + h // p.s + 8


class GroupsPage(Page):
    """mode: what is asked instead of the groups ("menu" or a key of teams.SCREENS), or None."""
    name = "groups"

    def __init__(self, app):
        super().__init__(app)
        self.mode, self.at, self.people = None, 0, Listing()
        self.text, self.wrong, self.busy, self.copied = "", "", False, False

    @property
    def editing(self):
        return self.mode in ("join", "new", "goal")

    def colours(self):
        return colours(step_of(22))

    @property
    def view(self):
        return teams.groups_view(self.app.club if self.app.signed_in else None)

    # ── what the user does ──
    def key(self, name):
        if name == "escape" and self.mode:
            self.ask(None if self.mode == "menu" or not self.view.groups else "menu")
            return True
        if name in ("left", "right") and not self.mode:
            self._other(-1 if name == "left" else 1)
            return True
        if name in ("up", "down"):
            return self.scroll(-1 if name == "up" else 1)
        return super().key(name)

    def scroll(self, steps):
        return not self.mode and self.people.move(steps)

    def leave(self):
        self.mode = None

    def ask(self, mode):
        self.mode, self.wrong, self.text = mode, "", ""
        if mode == "join":                      # what was just copied is most likely the code
            self.text = teams.code_in(self.app.clipboard()).replace("-", "")

    def _other(self, step):
        n = len(self.view.groups)
        self.at, self.people.first, self.copied = (self.at + step) % n if n else 0, 0, False

    def _copy(self, group):
        self.app.copy(group.invite)
        self.copied = True

    def _group(self):
        groups = self.view.groups
        self.at = min(self.at, max(0, len(groups) - 1))
        return groups[self.at] if groups else None

    def _typed(self, text):
        self.text = teams.code_typed(text, self.text) if self.mode == "join" else text
        return self.text

    def _send(self, text=None):
        """The button of a form."""
        if text is not None:
            self._typed(text)
        text, group, call = self.text.strip(), self._group(), self.app.call
        if self.busy or not self.mode:
            return
        if self.mode == "leave":
            work = (lambda: call("DELETE", f"/groups/{group.id}/members/me"))
        elif self.mode == "goal":
            minutes = teams.goal_minutes(text)
            if minutes is None:
                self.wrong = "Write the hours, like 20."
                return
            work = (lambda: call("PATCH", f"/groups/{group.id}", {"name": group.name, "goal": minutes}))
        elif self.mode == "new":
            if not text:
                return
            work = (lambda: call("POST", "/groups", {"name": text}))
        elif len(text) == teams.CODE_LEN:
            work = (lambda: call("POST", "/groups/join", {"invite": text}))
        else:
            self.wrong = "A code has ten letters."
            return
        mode, self.busy, self.wrong = self.mode, True, ""

        def then(_answer, wrong):
            self.busy, self.wrong = False, wrong
            if not wrong and self.mode == mode:
                self.mode = None
                if mode in ("new", "join"):
                    self.at = 99                # the new one is the last
                self.app.share()
        self.app.run(work, then)

    # ── what is shown ──
    def paint(self, p):
        view, group = self.view, self._group()
        if self.mode in ("goal", "leave", "menu") and not group or not self.app.signed_in:
            self.mode = None
        if self.mode:
            pictures.quiet(p.sheet, p.c, p.h - 53)
            (self._menu if self.mode == "menu" else self._form)(p, group)
        elif group is None:
            self._nobody(p, view)
        else:
            self._everybody(p, view, group)
        self.tabs(p)

    def _nobody(self, p, view):
        app, room, mid = self.app, p.w - 24, p.w // 2
        pictures.group(p.sheet, p.c, p.h - 81, 16, [(0.45, False), (0.7, True)], [1, 0], True)
        p.panel(6, 24, p.w - 12, p.h - (141 if p.h > 197 else 115), a=0.7)
        if not app.signed_in:
            y = p.lines("Focus together. Your friends see your hours.", mid, 31, room - 6)
            y = google(p, app, y + 4)
            text = self.app.wrong
            if text:
                p.lines(text, mid, y, room, RED)
            elif p.h > 197:
                p.lines("Nobody sees what you do.", mid, y, room, dim(INK, 0.8))
        elif not app.club:
            p.lines(self.app.wrong or "Asking the server..", mid, 42, room, RED if self.app.wrong else INK)
        else:
            y = p.lines("Start a group, or join one with a code.", mid, 34, room)
            p.pair(y + 6, ("new", "NEW", "New group", lambda: self.ask("new"), True),
                   ("join", "JOIN", "Join a group", lambda: self.ask("join"), False), h=17)
            if self.app.wrong:
                p.lines(self.app.wrong, mid, y + 32, room, RED)

    def _everybody(self, p, view, group):
        mid, strip = p.w // 2, p.h - FOOT - 5
        top = 78 if p.h > 197 else 70
        room = (strip - top) // ROW
        members = self.people.cut(group.members, room)
        seeds = [zlib.crc32(m.name.encode()) for m in members]
        pictures.group(p.sheet, p.c, top, ROW, [(m.frac, m.you) for m in members], seeds, group.goal >= 0,
                       [18 + min(p.w // 2, 6 * len(m.name)) for m in members])
        several = len(view.groups) > 1
        p.text(group.name, mid, 9, 1, INK, "center", p.w - 70)
        p.text(teams.hours(group), mid, 20, 3, INK, "center")
        if group.goal >= 0:
            wide = 60
            p.sheet.rect(mid - wide // 2, 46, wide, 2, INK, 0.2)
            p.sheet.rect(mid - wide // 2, 46, round(wide * group.goal), 2, AMBER)
        for i, m in enumerate(members):
            y = top + i * ROW + 11
            ink = AMBER if m.you else INK
            edge = 20 if self.people.most else 12
            wide = p.text(m.time, p.w - edge, y, 1, ink, "right")
            p.text(m.name, 12, y, 1, ink, room=p.w - 22 - edge - wide)
        if not members:
            y = p.lines("Send this code to a friend:", mid, top + 12, p.w - 24)
            p.text(group.invite, mid, y + 4, 2 if p.w > 150 else 1, AMBER, "center")
            p.pair(y + 28, ("copy", "COPIED" if self.copied else "COPY", f"Copy the code {group.invite}",
                            lambda: self._copy(group), True), h=17)
        self.people.bar(p, top + 4, room * ROW - 6)
        p.sheet.rect(0, strip, p.w, p.h - strip, p.c.dune[3][1])
        if several:
            p.sign("before", "left", 10, 9, "The group before", lambda: self._other(-1), a=0.8)
            p.sign("next", "right", p.w - 30, 9, "The next group", lambda: self._other(1), a=0.8)
        p.sign("menu", "dots", p.w - 16, 8, "More", lambda: self.ask("menu"), a=0.8)
        if self.app.wrong:
            p.panel(6, 50, p.w - 12, 24)
            p.lines(self.app.wrong, mid, 53, p.w - 20, RED)

    def _menu(self, p, group):
        view, mid = self.view, p.w // 2
        p.text(group.name, mid, 14, 1, AMBER, "center", p.w - 50)
        p.sign("back", "back", 12, 13, "Back", lambda: self.ask(None), a=0.8)
        rows = [("copy", "Copied" if self.copied else f"Code {group.invite}", "Copy the code for a friend",
                 lambda: self._copy(group))]
        if group.owner:
            rows.append(("goal", "Goal", "How many hours a week, all together", lambda: self.ask("goal")))
        if view.room:
            rows += [("new", "New group", "Make another group", lambda: self.ask("new")),
                     ("join", "Join a group", "Join another group", lambda: self.ask("join"))]
        rows.append(("leave", "Leave", "Leave this group", lambda: self.ask("leave")))
        y = 34
        for key, text, says, run in rows:
            p.plate(key, text, 14, y, p.w - 28, 17, says, run, on=False, k=1)
            y += 21

    def _form(self, p, group):
        mid, room = p.w // 2, p.w - 28
        title, todo, go = teams.SCREENS[self.mode]
        p.text(title, mid, 16, 2, INK, "center")
        p.sign("back", "back", 12, 9, "Back", lambda: self.key("escape"), a=0.8)
        y = p.lines(teams.leaving(group) if self.mode == "leave" else todo, mid, 42, room)
        if self.editing:
            p.entry(self.mode, (14, y + 4, p.w - 28, 19), self.text, teams.ASK.get(self.mode, ""), title,
                    self._send, lambda: self.key("escape"), most=60, typed=self._typed)
            y += 24
        p.pair(y + 8, ("send", "WAIT.." if self.busy else go, go.capitalize(), self._send, True), h=19)
        if self.wrong:
            p.lines(self.wrong, mid, y + 36, room, RED)
