"""The widget's window: a frameless card that stays on the desktop, and everything around the pages.

It is the `app` that the pages in src/parasang/pages/ talk to. It asks the desk (src/parasang/pages/desk.py) once a second
while time runs and twice a minute else, passes the news on, and runs the frames of the scene. It
places itself (where it was left, or top centre) and stays behind other windows.
"""
import os
import sys
import time
from dataclasses import replace

from parasang.system import updates
from PySide6.QtCore import QEvent, QLocale, QPoint, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QFileDialog, QLayout, QVBoxLayout, QWidget

from parasang import NAME
from parasang.online import teams
from parasang.pages import choices
from parasang.system import sound
from parasang.timer import export
from parasang.online.account import Account
from parasang.pages.desk import Desk
from parasang.timer.idle import Idle, source
from parasang.art.look import look_of
from parasang.pages.groups import GroupsPage
from parasang.pages.mytime import TimePage
from parasang.pages.settings import SettingsPage
from parasang.pages.timer import BELOW, MiniPage, TimerPage
from parasang.system.platform import Login
from parasang.timer.progress import rare_shown
from parasang.qt.card import Card
from parasang.qt.net import Net
from parasang.qt.syncing import Syncing
from parasang.scenes import THEMES
from parasang.timer.timelog import TimeLog, path_beside
from parasang.timer.tracking import tz_of

PAGES = {page.name: page for page in (TimerPage, TimePage, GroupsPage, SettingsPage)}
SHARE_EVERY = 10 * 60 * 1000        # someone signed in tells the groups this often
UPDATES_EVERY = 5 * 60 * 1000       # the Updater itself asks GitHub at most every 30 minutes
SLOWLY = 30_000                     # ms between two looks at the clock while no time runs
UNSEEN = 15_000                     # the same while it runs and nobody can see it
SAID_MS = 5000


class SceneHost:
    """What a scene may ask the window."""

    def __init__(self, win):
        self.win = win

    def look(self):
        return self.win.look

    def size(self):
        return self.win.card.width(), self.win.card.height()

    def now(self):
        return time.monotonic()


class SceneFrames:
    """Runs the shown scene's frames with a QTimer, at the pace the scene asks for."""

    def __init__(self, card):
        self.card, self.scene = card, None
        self.timer = QTimer(card)
        self.timer.timeout.connect(self._tick)
        self._ms = None

    def run(self, scene):
        self.stop()
        self.scene = scene
        scene.start()
        self.wake()

    def stop(self):
        if self.scene is not None:
            self.scene.stop()
        self._set(None)

    def wake(self):
        """Ask the scene again how fast it wants frames: after start or an event."""
        self._set(self.scene.interval() if self.scene is not None else None)

    @property
    def interval(self):
        return self._ms

    def _set(self, ms):
        if ms == self._ms:
            return
        self._ms = ms
        if ms is None:
            self.timer.stop()
        else:
            self.timer.start(ms)

    def _tick(self):
        if self.scene.tick():
            self.card.next_frame()
        self._set(self.scene.interval())


def window_flags(system=None):
    system = sys.platform if system is None else system
    flags = Qt.WindowType.FramelessWindowHint
    if system == "win32":
        # No taskbar button, and kept below other windows.
        flags |= Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnBottomHint
    elif system == "darwin":
        # A Tool window would hide whenever another app is active. (Not tried on a Mac.)
        flags |= Qt.WindowType.WindowStaysOnBottomHint
    else:
        # Not "stays on bottom": on GNOME that puts the widget under the
        # desktop-icons window, which then takes every click (AGENTS.md). Like
        # all versions, it lowers itself when it loses focus instead.
        flags |= Qt.WindowType.Tool
    return flags


def keep_on_desktop(win):
    """Windows: make the desktop the window's owner, so "show desktop" might leave it visible.

    An EXPERIMENT for testing on a real Windows machine, switched on with
    PARASANG_DESKTOP=owner. Kept only if it turns out to work.
    """
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    desktop = user32.FindWindowW("Progman", None)
    if desktop:
        GWLP_HWNDPARENT = -8
        user32.SetWindowLongPtrW(int(win.winId()), GWLP_HWNDPARENT, desktop)
    return bool(desktop)


class Window(QWidget):
    """preview: rendering a picture (--snapshot), not running for real. log, updater: for tests."""
    changed = Signal()                  # the timer, a setting, or whether it is on the desktop

    def __init__(self, store, preview=False, log=None, updater=None):
        super().__init__(None, window_flags())
        self.store, self.preview = store, preview
        self.log = log or TimeLog(path_beside(store.path))
        self.desk = Desk(store, self.log)
        self.view = self.desk.view()
        self.account = Account(os.path.join(os.path.dirname(os.path.abspath(store.path)), "account.json"))
        self.club, self.wrong = None, ""    # what the server said last: the groups, or what is wrong
        self.signing_in = False
        self.said, self.awake = "", False   # said: a text to show for a moment
        self.net, self.other_net = Net(self), Net(self)     # the server; updates
        if updater is None and not preview:
            updater = getattr(updates, "Updater", lambda: None)()
        self.updater, self.newer, self.updating = updater, "", False
        self.login_switch = Login()
        self.login = self.login_switch.on
        self.idle = Idle(None if preview else source(self._gnome()))
        self._owned = False
        self._sink = True               # go behind the other windows once shown
        self._drawn = self._shown = self._told = None       # what the page and the icon show
        self.left_at = float("-inf")    # when it was last in front (time.monotonic)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Qt does not count a Qt.Tool window as the last window: without this,
        # closing it (Alt+F4) would leave the program running unseen.
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose)
        self.setWindowTitle(NAME)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.card = Card(self)
        outer.addWidget(self.card)
        self.card.setFocus()            # else the first button has it at the start

        self.scenes, self.frames = {}, SceneFrames(self.card)
        self.syncing = Syncing(self)
        self._second = self._once(self.tick)            # the next look at the clock
        self._save_timer = self._once(self._save_pos, 600)
        self._quiet = self._once(lambda: self.say(""), SAID_MS)
        self._share = self._every(SHARE_EVERY, self.share)
        self._news = self._every(UPDATES_EVERY, self.look_for_updates)
        self.page = MiniPage(self) if store.settings["mini"] else TimerPage(self)
        self.apply_look()
        self._watch_account()
        self._place()
        self._screens = self._once(self._fit, 500)
        if not preview:
            self._watch_screens()
            self._news.start()
            QTimer.singleShot(5000, self, self.look_for_updates)
        self.tick()

    def _once(self, then, ms=0):
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(ms)
        timer.timeout.connect(then)
        return timer

    def _every(self, ms, then):
        timer = QTimer(self)
        timer.setInterval(ms)
        timer.setTimerType(Qt.TimerType.VeryCoarseTimer)
        timer.timeout.connect(then)
        return timer

    # ── the look and the pages ──
    @property
    def page_name(self):
        return self.page.name

    def apply_look(self):
        """The saved theme, size and animations, and the window for this page."""
        small = self.page.name == "mini"
        room = None if self.preview else self._screen().availableGeometry().size().toTuple()
        look = self.look = look_of(self.store.settings, room, small)
        self.card.setFixedSize(*(look.size.mini if small else look.size.card))
        self.layout().activate()            # the window follows at once, not after the next event
        key = look.key, small
        if key not in self.scenes:
            theme = THEMES[look.key]
            self.scenes[key] = (theme.mini if small else theme.scene)(SceneHost(self))
        self.scene = self.scenes[key]
        self._drawn = None
        self.refresh()
        self._run_frames()

    def _run_frames(self):
        """Frames only while the scene is seen, and none at all with animations off."""
        if self.page.live and self.look.anim and self.isVisible():
            if self.frames.scene is not self.scene:
                self.frames.run(self.scene)
            else:
                self.frames.wake()
        elif self.frames.scene is not None:
            self.frames.stop()
            self.frames.scene = None

    def go(self, name):
        """Show a page. The timer page is the small window, if that is the choice."""
        if name == self.page.name or name == "timer" and self.page.name == "mini":
            return
        self.card.commit()
        self.page.leave()
        self.card.line.put_away()
        self.card.forget()
        self.page = PAGES[name](self)
        self.said = ""
        if name == "groups" and self.account.signed_in:
            self.share()
        if name == "settings":
            self.login = self.login_switch.on
        self.apply_look()
        self._plan()                    # the look planned for the page before may be 15 seconds away

    def mini(self, on):
        """The small window, or back."""
        self.card.commit()
        self.desk.saving(lambda: self.store.set("mini", on))
        self.page.leave()
        self.card.line.put_away()
        self.card.forget()
        self.page = MiniPage(self) if on else TimerPage(self)
        self.apply_look()
        self._stay_inside()

    def refresh(self):
        """Draw the page with what is true now."""
        self.view = self.desk.view()
        self.scene.show(self._moment())
        self._drawn = replace(self.view, moment=None), self.view.moment.state
        self.card.redraw()
        self.frames.wake()

    def _moment(self):
        moment = self.view.moment
        if self.page.name == "mini":            # no room there to ask for a name
            return moment if self.view.name or moment.state == "break" else replace(moment, name="")
        return replace(moment, foot=BELOW * self.look.size.s)

    def set_awake(self, awake):
        if awake != self.awake:
            self.awake = awake
            if self.page.live:
                self.refresh()

    # what a page asks about the scene, in art pixels or pixels of the screen
    def name_at(self):
        return self.scene.name_at

    def scene_button(self):
        return self.scene.button()

    # ── time ──
    def _gnome(self):
        """GNOME's idle time, or None. Only Linux has the bus it needs."""
        if not sys.platform.startswith("linux"):
            return None
        from parasang.qt.idle import mutter
        return mutter(self)

    def tick(self):
        """Look at the clocks. Runs once a second while time runs, else twice a minute."""
        desk = self.desk
        desk.tick(self.idle.seconds() if self.log.running and self.store.settings["away"] else 0)
        news = desk.take_news()
        for what in news:
            self._happened(what)
        self.view = desk.view()
        seen = self.isVisible() or self.preview
        if seen and self.page.live:
            if self._drawn != (replace(self.view, moment=None), self.view.moment.state):
                self.refresh()
            elif self.scene.show(self._moment()):
                self.card.next_frame()
            self._rare()
        elif seen and self.page.name == "time" and self._minute() != self._shown:
            self.refresh()
        self._shown = self._minute()
        if news or self._icon() != self._told:
            self._told = self._icon()
            self.changed.emit()
        self._plan()

    def _minute(self):
        return self.store.key, self.log.running and int(self.log.running_secs() // 60)

    def _icon(self):
        f = self.desk.focus.view()
        return f.state, f.title, (f.left if f.state == "break" else f.worked) // 60

    def _plan(self):
        """When to look again: just after the digits change, or rarely if they don't or nobody sees them."""
        if self.preview:
            return
        until, seen = self.desk.until_change(), self.isVisible() and self.page.live
        if until is None:
            ms, kind = SLOWLY, Qt.TimerType.CoarseTimer
        elif seen:
            ms, kind = int(until * 1000) + 15, Qt.TimerType.PreciseTimer
        else:
            left = self.desk.focus.view().left
            ms, kind = min(UNSEEN, left * 1000 + 50 if left else UNSEEN), Qt.TimerType.CoarseTimer
        self._second.setTimerType(kind)
        self._second.start(max(20, ms))

    def _happened(self, what):
        if self.preview:
            return
        if what == "goal" and self.isVisible() and self.page.live and self.look.anim:
            self.scene.goal_reached()
            self.frames.wake()
        if self.store.settings["sounds"]:
            sound.play(what)

    def _rare(self):
        """The rare sight, when it is due and this is the hour for it."""
        if self.desk.story.rare and self.view.moment.state == "running" and self.look.anim \
                and not self.preview and self.scene.rare():
            self.desk.saving(lambda: rare_shown(self.store, self.log))
            self.desk.count()
            self.frames.wake()

    # ── what the pages ask for ──
    def do(self, action, arg=None):
        if not self.updating:
            self.said = ""
        done = self.desk.do(action, arg)
        if action == "stop" and done and self.page.name == "timer" and not self.desk.view().party:
            self.say(self.desk.saved)
        self.tick()
        self.changed.emit()
        return done

    def tracked(self):
        """The timer or an entry changed somewhere else: in the menu of the icon, or by sync."""
        self.desk.count()
        self.tick()
        self.refresh()
        self.changed.emit()

    def saving(self, work):
        """Change an entry: work() answers what is wrong, or ""."""
        wrong = self.desk.saving(work)
        self.desk.count()
        self.tick()
        return self.desk.problem if wrong is True else wrong or ""

    def change(self, key, back=False):
        """A click on a line of the settings."""
        if key == "login":
            try:
                self.login_switch.set(not self.login)
            except OSError:
                self.say("Can't change that.")
            self.login = self.login_switch.on
            return
        found = choices.change(self.store, key, back)
        if found is None:
            return
        key, value = found
        if key == "goal":
            self.desk.saving(lambda: self.store.set_goal(value))
            self.desk.count()
        else:
            self.set_setting(key, value)

    def set_setting(self, key, value):
        if self.store.settings.get(key) == value and type(self.store.settings.get(key)) is type(value):
            return
        self.desk.saving(lambda: self.store.set(key, value))
        if key in ("theme", "size", "anim"):
            self.desk.count()
            self.apply_look()
            self._stay_inside()
        elif key == "updates":
            self.newer = ""
            self.look_for_updates()
        elif key == "sounds" and value and not self.preview:
            sound.play("rested")            # so one knows how loud they are
        self.changed.emit()
        self.refresh()

    def say(self, text):
        """Show a text for a moment."""
        self.said = text
        if text:
            self._quiet.start()
        self.refresh()

    def ask_path(self, name):
        """Where to save a file, or "". Tests put their own here."""
        folder = os.path.join(os.path.expanduser("~"), name)
        return QFileDialog.getSaveFileName(self, "Save", folder, "CSV (*.csv)")[0]

    def export(self, what):
        """what: "time" or "tasks"."""
        path = self.ask_path(f"parasang-{what}-{self.store.key}.csv")
        if not path:
            return
        sep = export.separator(QLocale.system().decimalPoint())
        text = export.tasks_text(self.store.data["days"], sep) if what == "tasks" else \
            export.csv_text(self.log.entries, tz_of(self.store), sep)
        try:
            export.write(path, text)
        except OSError:
            self.say("Can't save it there.")
            return
        if what == "tasks":
            self.desk.do("ok", "tasks")
        self.say("Saved.")

    def copy(self, text):
        QGuiApplication.clipboard().setText(text)

    def clipboard(self):
        return QGuiApplication.clipboard().text()

    # ── a new version ──
    def look_for_updates(self):
        if self.updater is None or self.preview or self.updating or not self.store.settings["updates"]:
            return

        def then(version, _wrong):
            newer = version if self.store.settings["updates"] and version else ""
            if newer != self.newer:
                self.newer = newer
                self.refresh()
        self.other_net.run(lambda: self.updater.check(True), then)

    def install_update(self):
        if self.updating or not self.newer:
            return
        self.updating = True
        steps = self.other_net

        def progress(text):
            steps._done.emit(lambda words, _wrong: self.updating and self._step(words), text, "")

        def then(answer, wrong):
            self.updating = False
            self.say(answer or wrong or "Ready. It opens again in a moment.")
        self._step("Getting it..")
        steps.run(lambda: self.updater.install(progress), then)

    def _step(self, text):
        self._quiet.stop()
        self.said = text
        self.refresh()

    # ── the account: nothing here runs before the user signs in ──
    @property
    def signed_in(self):
        return self.account.signed_in

    @property
    def sync_on(self):
        return self.syncing.sync.on

    @property
    def sync_problem(self):
        return self.syncing.sync.problem

    @property
    def copy_left(self):
        return self.syncing.sync.copy_left

    def call(self, *args):
        """For run(): one call to the server, on the thread."""
        return self.account.call(*args)

    def run(self, work, then):
        def done(answer, wrong):
            then(answer, wrong)
            self.refresh()
        self.net.run(work, done)

    def _watch_account(self):
        if self.account.signed_in and not self.preview:
            if not self._share.isActive():
                self._share.start()
                self.share()
        else:
            self._share.stop()
        self.syncing.watch()

    def share(self, wrong=""):
        """Tell the groups the minutes of the last days, and get everybody's."""
        def then(club, problem):
            if club is not None:
                self.club = club
            if not self.account.signed_in:
                self.club = None
            self._watch_account()
            self.show_problem(wrong or problem)
        if not self.account.signed_in or self.preview:
            then(None, "")
            return
        days, week = teams.totals(self.store, self.log), teams.week_of(self.store.clock())
        self.net.run(lambda: self.account.exchange(days, week), then)

    def sign_in(self, open_browser=None):
        """The button that signs in, or stops waiting for the browser."""
        if self.signing_in:
            self.signing_in = False
            self.refresh()
            return
        open_browser = open_browser or (lambda url: QDesktopServices.openUrl(QUrl(url)))

        def then(_answer, problem):
            self.signing_in = False
            self._watch_account()
            self.show_problem("" if problem.endswith("cancelled.") else problem)
        self.signing_in = True
        self.net.run(lambda: self.account.sign_in(open_browser, lambda: not self.signing_in), then)
        self.show_problem("")

    def sign_out(self, delete=False):
        def then(_answer, problem):
            if delete and not problem:
                self.syncing.sync.erased()
            self.share(problem)
        self.net.run(self.account.delete if delete else self.account.sign_out, then)

    def delete_account(self):
        self.sign_out(delete=True)

    def sync_turn(self, on):
        self.wrong = ""
        self.syncing.turn_on() if on else self.syncing.turn_off()

    def sync_erase(self):
        self.syncing.erase(self.show_problem)

    def show_problem(self, wrong):
        """The answer to something the user did with the account; "" if all went well."""
        self.wrong = wrong
        if self.page.name in ("groups", "settings"):
            self.refresh()

    # ── the end ──
    def leave(self):
        """The app ends: save what is not saved yet."""
        if not self.preview and not self.net.closing:
            self.card.commit()
            self.desk.saving(self.log.beat)     # keep the last seconds; opened again soon, it goes on
            self.syncing.close()
        self.net.closing = self.other_net.closing = True
        self.signing_in = False

    def closeEvent(self, e):
        self.leave()
        super().closeEvent(e)

    # ── staying on the desktop ──
    def _screen(self):
        """The screen it is on, or will be once it is placed."""
        pos = self.pos().toTuple() if self.isVisible() else self.store.position
        return pos and QGuiApplication.screenAt(QPoint(pos[0] + 60, pos[1] + 20)) \
            or QGuiApplication.primaryScreen()

    def _place(self):
        pos = self.store.position
        if pos and QGuiApplication.screenAt(QPoint(pos[0] + 60, pos[1] + 20)) is not None:
            self.move(pos[0], pos[1])
        else:
            # Top centre: desktop icons usually live along the edges.
            screen = QGuiApplication.primaryScreen().availableGeometry()
            self.move(screen.x() + (screen.width() - self.card.width()) // 2, screen.y() + 60)
        self._stay_inside()

    def _stay_inside(self):
        """All of it on the screen, or its top left corner if the screen is smaller."""
        if self.preview:
            return
        room = (QGuiApplication.screenAt(self.pos() + QPoint(60, 20)) or self._screen()).availableGeometry()
        x, y = (max(low, min(at, low + there - own)) for at, low, there, own in (
            (self.x(), room.x(), room.width(), self.card.width()),
            (self.y(), room.y(), room.height(), self.card.height())))
        if (x, y) != self.pos().toTuple():
            self.move(x, y)

    def _watch_screens(self):
        """Another resolution, another scaling, a monitor more or less."""
        app = QGuiApplication.instance()

        def watch(screen):
            screen.availableGeometryChanged.connect(self._screens.start)
            self._screens.start()
        for screen in app.screens():
            screen.availableGeometryChanged.connect(self._screens.start)
        app.screenAdded.connect(watch)
        app.screenRemoved.connect(self._screens.start)

    def _fit(self):
        self.apply_look()
        self._stay_inside()

    def moveEvent(self, e):
        super().moveEvent(e)
        if not self.preview:
            self._save_timer.start()

    def _save_pos(self):
        self.desk.saving(lambda: self.store.set_position(self.x(), self.y()))

    def changeEvent(self, e):
        super().changeEvent(e)
        # Back behind the other windows once the user clicks elsewhere.
        if e.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.left_at = time.monotonic()
            if not self.page.editing and not self.preview:
                self.lower()

    def showEvent(self, e):
        super().showEvent(e)
        self._run_frames()
        if self.preview:
            return
        if sys.platform == "win32" and os.environ.get("PARASANG_DESKTOP") == "owner" \
                and not self._owned:
            self._owned = keep_on_desktop(self)
        if self._sink:
            QTimer.singleShot(300, self, self.lower)

    def present(self, front=True):
        """Show the widget: started again, or asked for in the menu of its icon.

        front: before the other windows, until the user clicks elsewhere.
        """
        if not self.isVisible():
            self._sink = not front
            self.apply_look()           # the screen may be another one by now
            self._place()
            self.show()
            self.tick()
            self._sink = True
            self.changed.emit()
        if front:
            self.raise_()
            self.activateWindow()

    def put_away(self):
        """Take the widget off the desktop. The timer goes on.

        Only for who can bring it back: the menu of the icon (src/parasang/qt/tray.py).
        """
        self.card.commit()
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save_pos()
        self.hide()
        self._run_frames()              # nobody sees the scene
        self._plan()
        self.changed.emit()
