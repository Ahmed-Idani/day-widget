"""Day's icon in the bar: the top bar on Linux, the taskbar's corner on Windows.

What it shows and what is in the menu comes from day/tray.py. It is up to date
when the timer or the window changes, when the menu opens, and with the
window's beat once a minute while something runs; it has no timer of its own.

On Linux the icon goes over D-Bus: a program of the desktop (a GNOME extension,
KDE's panel) calls itself WATCHER and shows it. Under XWayland Qt looks for that
program only when the icon is made, and else makes one of the kind of 1999. So
Day waits for it, which matters at login. After that Qt follows a restart.
"""
import sys
import time

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, QTimer, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from day import platform, tray

WATCHER = "org.kde.StatusNotifierWatcher"
LOCK = "org.gnome.ScreenSaver"
WM_SETTINGCHANGE = 0x001A


def picture(state, ink):
    """The QIcon of a state in one of the sets (tray.ink). A size that is not drawn is a smaller one with an empty
    edge: scaling pixel art by anything but a whole number would blur it."""
    icon, files, last = QIcon(), tray.icon_files(state, ink), None
    for size in tray.SIZES:
        drawn = QPixmap(files[size]) if size in files else None
        if drawn is None and last is None:
            continue
        if drawn is None:
            drawn = QPixmap(size, size)
            drawn.fill(Qt.GlobalColor.transparent)
            p = QPainter(drawn)
            p.drawPixmap((size - last.width()) // 2, (size - last.height()) // 2, last)
            p.end()
        else:
            last = drawn
        icon.addPixmap(drawn)
    return icon


class Bar(QObject):
    """Linux: whether something shows icons there. changed() when that changes."""

    def __init__(self, parent, changed):
        super().__init__(parent)
        from PySide6.QtDBus import QDBusConnection, QDBusServiceWatcher
        self.bus, self.there = QDBusConnection.sessionBus(), False
        if not self.bus.isConnected():
            return
        self.watch = QDBusServiceWatcher(
            WATCHER, self.bus, QDBusServiceWatcher.WatchModeFlag.WatchForOwnerChange, self)

        def tell(there):
            self.there = there
            changed()
        self.watch.serviceRegistered.connect(lambda _name: tell(True))
        self.watch.serviceUnregistered.connect(lambda _name: tell(False))
        self.there = self._has(WATCHER)

    def _has(self, name):
        return bool(self.bus.interface().isServiceRegistered(name).value())

    def locked(self):
        from PySide6.QtDBus import QDBus, QDBusMessage
        if not self.bus.isConnected() or not self._has(LOCK):
            return False
        ask = QDBusMessage.createMethodCall(LOCK, "/org/gnome/ScreenSaver", LOCK, "GetActive")
        return self.bus.call(ask, QDBus.CallMode.Block, 1000).arguments() == [True]


class SettingChanged(QAbstractNativeEventFilter):
    """Windows: calls then() after a system setting changed.

    Qt itself tells when windows become dark or light, but not when only the taskbar does.
    """

    def __init__(self, then):
        super().__init__()
        self.then = then

    def nativeEventFilter(self, kind, message):
        from ctypes import wintypes
        if kind == b"windows_generic_MSG" and \
                wintypes.MSG.from_address(int(message)).message == WM_SETTINGCHANGE:
            QTimer.singleShot(0, QApplication.instance(), self.then)
        return False


class Tray(QObject):
    """win: the DayWindow. It says with win.changed when to look again."""

    def __init__(self, win, system=None):
        super().__init__(win)
        self.win, self.timer = win, tray.Timer(win.store, win.log)
        self.icon = self.shown = None       # shown: (state, ink) of its picture
        self.items = ()
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self.fill)
        self.lost = QTimer(self)
        self.lost.setSingleShot(True)
        self.lost.timeout.connect(self._still_lost)
        self.system = sys.platform if system is None else system
        self.bar = Bar(self, self._bar_changed) if self.system.startswith("linux") else None
        self.settings = None
        if self.system == "win32":
            self.settings = SettingChanged(self.refresh)
            QApplication.instance().installNativeEventFilter(self.settings)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.refresh)
        win.changed.connect(self.refresh)
        self.refresh()

    # ── what is shown ──
    def refresh(self, *_):
        if not self.win.store.settings["tray"]:
            self.remove()
            return
        if self.icon is None:
            # On Windows Qt adds the icon by itself once there is a taskbar.
            if self.bar and not (self.bar.there and QSystemTrayIcon.isSystemTrayAvailable()):
                return
            self.icon = QSystemTrayIcon(self)
            self.icon.activated.connect(self._clicked)
        now = self.timer.now()
        shown = now.state, self._ink()
        if shown != self.shown:
            self.shown = shown
            self.icon.setIcon(picture(*shown))
        if self.icon.toolTip() != tray.tooltip(now):
            self.icon.setToolTip(tray.tooltip(now))
        self.fill()
        if not self.icon.isVisible():
            self.icon.setContextMenu(self.menu)
            self.icon.show()

    def _ink(self):
        scheme = QGuiApplication.styleHints().colorScheme()
        light = {Qt.ColorScheme.Light: True, Qt.ColorScheme.Dark: False}.get(scheme)
        return tray.ink(platform.bar_is_light(self.system, light=light))

    def fill(self):
        """Bring the menu up to date. Only its words, if it has the same lines as before:
        this runs while it opens, and a new line would not know of a quick click."""
        items = tray.menu(self.timer.now(), self.timer.recent(), self.win.isVisible())
        if items == self.items:
            return
        if [(i.action, i.arg) for i in items] != [(i.action, i.arg) for i in self.items]:
            self.menu.clear()
            for item in items:
                if not item.text:
                    self.menu.addSeparator()
                    continue
                line = self.menu.addAction("")
                # Later: it may change this very menu.
                line.triggered.connect(lambda _on=False, i=item: QTimer.singleShot(
                    0, self, lambda: self.do(i.action, i.arg)))
        for line, item in zip(self.menu.actions(), items):
            if item.text:
                line.setText(tray.label(item.text, self.system))
        self.items = items

    def remove(self, leaving=False):
        if self.icon is not None:
            self.icon.hide()                # else Windows keeps a dead one
            self.icon.deleteLater()
            self.icon = self.shown = None
            if not leaving and not self.win.isVisible():
                self.win.present()          # nobody could bring it back

    # ── what the user does ──
    def _clicked(self, reason):
        """A click on Windows and KDE, a double click on GNOME, where a click opens the menu."""
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            ago = 0 if self.win.isActiveWindow() else time.monotonic() - self.win.left_at
            self.do(tray.click(self.win.isVisible(), ago))

    def do(self, action, arg=""):
        win = self.win
        if action in ("pause", "resume", "stop", "start"):
            win.page.commit()               # a name that is being typed counts
            getattr(self.timer, action)(*[arg] if action == "start" else [])
            win.tracked()
        elif action == "hide":
            win.put_away()
        elif action == "remove":
            win.set_setting("tray", False)
        elif action == "quit":
            win.close()                     # a hidden one isn't closed by quit()
            QApplication.quit()
        else:
            win.present()
            if action == "settings":
                win.show_page("settings")
            elif action in ("time", "new"):
                win.show_page("time")
                if action == "new":
                    win.page.entry.setFocus()

    # ── the bar can go away: switched off, restarted, or the screen is locked ──
    def _bar_changed(self):
        if self.bar.there:
            self.lost.stop()
            self.refresh()
        else:
            self.lost.start(tray.GONE_AFTER * 1000)

    def _still_lost(self):
        what = tray.without_bar(self.win.isVisible(), self.bar.locked())
        if what == "later":
            self.lost.start(tray.LOCKED_AGAIN * 1000)
        elif what == "show":
            self.win.present(front=False)
