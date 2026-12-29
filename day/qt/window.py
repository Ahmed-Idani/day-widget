"""The widget's window: a frameless card with the scene behind the page.

It places itself (where it was left, or top centre), remembers where it is
moved to, stays behind other windows and runs the scene's frames. The scene
says how often it wants a frame and whether a frame changed the picture
(scenes.py); the window owns the timer, so with animations off no timer runs.
"""
import os
import sys
import time

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QPainter, QRegion
from PySide6.QtWidgets import QLayout, QVBoxLayout, QWidget

from look import look_from_settings
from scenes import SCENES
from day import teams
from day.account import Account
from day.qt.groups import GroupsPage, Net
from day.qt.history import HistoryPage
from day.qt.painter import Picture
from day.qt.settings import SettingsPage
from day.qt.stats import StatsWindow
from day.qt.summary import SummaryPage
from day.qt.syncing import Syncing
from day.qt.today import TodayPage
from day.qt.track import TrackPage
from day.timelog import BEAT_EVERY, TimeLog, path_beside

PAGES = {"today": TodayPage, "history": HistoryPage, "track": TrackPage, "groups": GroupsPage,
         "summary": SummaryPage, "settings": SettingsPage}
SHARE_EVERY = 10 * 60 * 1000        # a signed-in Day tells its groups this often


class SceneHost:
    """What a scene may ask the window (the host in scenes.py)."""

    def __init__(self, win):
        self.win = win

    def look(self):
        return self.win.look

    def size(self):
        return self.win.card.width(), self.win.card.height()

    def horizon(self):
        return self.win.page.horizon(self.win.card)

    def ring_center(self):
        return self.win.page.ring_center(self.win.card)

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


class Card(QWidget):
    """The widget's body: the scene paints it; grabbing an empty spot moves the window."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self._grab = None
        self.picture = Picture()

    def next_frame(self):
        """The scene moved on: repaint what changed, and nothing else."""
        region = self.picture.record(self.win.scene.draw)
        if region is None:
            self.update()
        elif not region.isEmpty():
            self.update(region)

    def paintEvent(self, e):
        region = e.region()
        if self.picture.now is None or region == QRegion(self.rect()):
            self.picture.record(self.win.scene.draw)
        p = QPainter(self)
        self.picture.paint(p, region)
        p.end()

    def enterEvent(self, _e):
        self.win.scene.noticed()        # the scene rests while nobody looks
        self.win.frames.wake()

    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        handle = self.window().windowHandle()
        if handle is None or not handle.startSystemMove():
            self._grab = e.globalPosition().toPoint() - self.window().pos()

    def mouseMoveEvent(self, e):
        if self._grab is not None:
            self.window().move(e.globalPosition().toPoint() - self._grab)

    def mouseReleaseEvent(self, _e):
        self._grab = None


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
        # the GTK widget, it lowers itself when it loses focus instead.
        flags |= Qt.WindowType.Tool
    return flags


def keep_on_desktop(win):
    """Windows: make the desktop the window's owner, so "show desktop" might leave it visible.

    An EXPERIMENT for testing on a real Windows machine, switched on with
    DAY_WIDGET_DESKTOP=owner. Kept only if it turns out to work.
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


class DayWindow(QWidget):
    """preview: rendering a picture (--snapshot), not running for real."""

    def __init__(self, store, preview=False):
        super().__init__(None, window_flags())
        self.store = store
        self.log = TimeLog(path_beside(store.path))
        self.preview = preview
        self.account = Account(os.path.join(os.path.dirname(os.path.abspath(store.path)),
                                            "account.json"))
        self.net = Net(self)
        self.club = None                # what the server said last: me, groups, board
        self.group = None               # id of the group to show; None: the first
        self.signing_in = False
        self.syncing = Syncing(self)
        self.page_name = "today"
        self.stats = None               # the statistics window, once opened
        self._day = store.key
        self._owned = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Qt does not count a Qt.Tool window as the last window: without this,
        # closing it (Alt+F4) would leave the program running unseen.
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose)
        self.setWindowTitle("Day")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.card = Card(self)
        outer.addWidget(self.card)
        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(0, 0, 0, 0)

        # Every scene is made once and keeps its state across settings changes.
        self.look = look_from_settings(store.settings)
        host = SceneHost(self)
        self.scenes = {name: make(host) for name, make in SCENES.items()}
        self.scene = self.scenes[self.look.theme["scene"]]
        self.frames = SceneFrames(self.card)
        self.page = None
        self._beat = QTimer(self)       # runs only while something is tracked
        self._beat.setInterval(BEAT_EVERY * 1000)
        self._beat.timeout.connect(self._on_beat)
        self.apply_settings()
        self.watch_timer()

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(600)
        self._save_timer.timeout.connect(self._save_pos)
        self._midnight = QTimer(self)
        self._midnight.timeout.connect(self._midnight_check)
        self._midnight.start(30_000)
        self._share = QTimer(self)
        self._share.timeout.connect(self.share)
        self._watch_account()
        self._place()

    @property
    def editing(self):
        return self.page.editing if self.page else None

    def apply_settings(self, announce=False):
        """Read the saved settings and build the widget to match."""
        look = self.look = look_from_settings(self.store.settings)
        self.card.setFixedWidth(look.card_w)
        self._build_page()
        self.frames.stop()
        self.scene = self.scenes[look.theme["scene"]]
        if look.anim:                       # animations off: no scene timer at all
            self.frames.run(self.scene)
            if announce:
                self.scene.arrive()
                self.frames.wake()
        self.page.refresh(animate=False)
        self.card.update()
        if self.stats is not None and self.stats.isVisible():
            self.stats.refresh()

    # ── pages and the timer ──
    def _build_page(self):
        if self.page is not None:
            self.card_layout.removeWidget(self.page)
            self.page.hide()
            self.page.deleteLater()
        self.page = PAGES[self.page_name](self)
        self.card_layout.addWidget(self.page)
        self.page.show()

    def show_page(self, name):
        self.page_name = name
        self._build_page()
        self.page.refresh(animate=False)

    def show_account(self):
        self.show_page("groups")
        if self.account.signed_in:
            self.page.go("account")

    def set_setting(self, key, value):
        if self.store.settings.get(key) == value and \
                type(self.store.settings.get(key)) is type(value):
            return
        if self.store.set(key, value):
            if key == "tz":
                self._day = self.store.key
            self.apply_settings(announce=key == "theme")

    def show_stats(self):
        if self.stats is None:
            self.stats = StatsWindow(self)
        else:
            self.stats.refresh()
        self.stats.show()
        self.stats.raise_()
        self.stats.activateWindow()

    def watch_timer(self):
        """Beat while something is tracked, and only then."""
        if self.log.running and not self.preview:
            if not self._beat.isActive():
                self._beat.start()
        else:
            self._beat.stop()

    def tracked(self):
        """The timer or an entry changed."""
        self._beat.stop()               # a new entry's minutes count from its own start
        self.watch_timer()
        self.page.refresh()
        if self.stats is not None and self.stats.isVisible():
            self.stats.refresh()

    # ── the account: nothing here runs before the user signs in ──
    def _watch_account(self):
        if self.account.signed_in and not self.preview:
            if not self._share.isActive():
                self._share.start(SHARE_EVERY)
                self.share()
        else:
            self._share.stop()
        self.syncing.watch()

    def share(self, wrong=""):
        """Tell the groups the minutes of the last days, and get their boards."""
        def then(club, problem):
            if club is not None:
                self.club = club
            if not self.account.signed_in:
                self.club = self.group = None
            self._watch_account()
            self.show_problem(wrong or problem)
        if not self.account.signed_in or self.preview:
            then(None, "")
            return
        days, week = teams.totals(self.store, self.log), teams.week_of(self.store.clock())
        self.net.run(lambda: self.account.exchange(days, week, self.group), then)

    def sign_in(self, open_browser):
        def then(_answer, problem):
            self.signing_in = False
            self._watch_account()
            self.show_problem("" if problem.endswith("cancelled.") else problem)
        self.signing_in = True
        self.net.run(lambda: self.account.sign_in(open_browser, lambda: not self.signing_in), then)

    def show_problem(self, wrong):
        """The answer to something the user did on the GROUPS page; "" if all went well."""
        if self.page_name == "groups":
            self.page.wrong = wrong
            self.page.refresh()

    def _on_beat(self):
        if self.log.beat():
            self.page.tick()
        else:                           # the computer slept: the entry has ended
            self.tracked()

    def closeEvent(self, e):
        if not self.preview:
            self.log.beat()             # keep the last seconds; reopened soon, it goes on
            self.syncing.close()
        self.net.closing, self.signing_in = True, False
        if self.stats is not None:
            self.stats.close()
        super().closeEvent(e)

    def celebrate(self, done, total, day_done):
        """A task was ticked: the scene makes a show of it (only with animations on)."""
        self.scene.progress = (done, total)
        if not self.look.anim:
            return
        if day_done:
            self.scene.day_done()
        else:
            self.scene.task_done()
        self.frames.wake()

    def _midnight_check(self):
        if self.page.dragging:
            return                      # rows must not be rebuilt mid-drag; next check then
        if self.store.key != self._day:
            self._day = self.store.key
            self.store.ensure_today()
            self.page.refresh()

    # ── staying on the desktop ──
    def _place(self):
        pos = self.store.position
        if pos and QGuiApplication.screenAt(QPoint(pos[0] + 60, pos[1] + 20)) is not None:
            self.move(pos[0], pos[1])
        else:
            # Top centre: desktop icons usually live along the edges.
            screen = QGuiApplication.primaryScreen().availableGeometry()
            self.move(screen.x() + (screen.width() - self.look.card_w) // 2, screen.y() + 60)

    def moveEvent(self, e):
        super().moveEvent(e)
        if not self.preview:
            self._save_timer.start()

    def _save_pos(self):
        self.store.set_position(self.x(), self.y())

    def changeEvent(self, e):
        super().changeEvent(e)
        # Back behind the other windows once the user clicks elsewhere.
        if e.type() == QEvent.Type.ActivationChange and not self.isActiveWindow() \
                and self.editing is None and not self.preview:
            self.lower()

    def showEvent(self, e):
        super().showEvent(e)
        if self.preview:
            return
        if sys.platform == "win32" and os.environ.get("DAY_WIDGET_DESKTOP") == "owner" \
                and not self._owned:
            self._owned = keep_on_desktop(self)
        QTimer.singleShot(300, self.lower)

    def present(self):
        """Started again: show the widget in front until the user clicks elsewhere."""
        self.show()
        self.raise_()
        self.activateWindow()
