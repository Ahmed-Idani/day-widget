"""Starting the Qt UI: one copy at a time, or a picture of it (--snapshot).

    python -m day.qt.app                         # from the repository root
    python -m day.qt.app --snapshot out.png      # render to a PNG and quit

Settings are still missing (issue #2).
"""
import datetime as dt
import os
import signal
import socket
import sys
import time

from PySide6.QtCore import QPoint, QSocketNotifier, QTimer
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRegion
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QWidget

from day_core import Store
from day import onlyone
from day.platform import data_path
from day.qt.window import DayWindow

USAGE = """usage: python -m day.qt.app [--snapshot OUT.png [today|history|track|summary|stats]]

Env: DAY_WIDGET_DATA=path/to/data.json  DAY_WIDGET_THEME=desert|nightshift
     DAY_WIDGET_SIZE=s|m|l  DAY_WIDGET_PIXEL=2|3|4  DAY_WIDGET_EVENT=worm|done
     DAY_WIDGET_TODAY=YYYY-MM-DD
     (these override the saved settings in snapshots only)"""


def _server_name():
    user = os.environ.get("USERNAME") or os.environ.get("USER") or "user"
    return f"day-widget-{user}"


def snapshot(path, view="today"):
    """Render the widget over a wallpaper-like backdrop to a PNG (previews, tests).

    The same environment overrides as day_widget.py --snapshot. Returns 0, or 2
    for a view this UI does not have yet.
    """
    if view not in ("today", "history", "track", "summary", "stats"):
        print(f"the Qt UI can show today, history, track, summary and stats so far, not {view!r}",
              file=sys.stderr)
        return 2
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    clock = None
    if os.environ.get("DAY_WIDGET_TODAY"):
        today = dt.date.fromisoformat(os.environ["DAY_WIDGET_TODAY"])
        clock = lambda: today      # noqa: E731
    app = QApplication.instance() or QApplication(sys.argv[:1])
    store = Store(data_path(), clock=clock)
    overrides = {"theme": os.environ.get("DAY_WIDGET_THEME")}
    for key, env in (("size", "DAY_WIDGET_SIZE"), ("pixel", "DAY_WIDGET_PIXEL")):
        if os.environ.get(env):
            overrides[key] = int(os.environ[env]) if key == "pixel" else os.environ[env]
    for key, value in overrides.items():
        if value is not None:
            store.settings[key] = value         # preview only: not validated or saved
    win = DayWindow(store, preview=True)
    win.show()
    if view in ("history", "track", "summary"):
        win.show_page(view)
    elif view == "stats":
        win.show_stats()
        win.stats.set_span(int(os.environ.get("DAY_WIDGET_SPAN", "7")))
    event = os.environ.get("DAY_WIDGET_EVENT")
    if event == "worm":
        QTimer.singleShot(300, lambda: (win.scene.task_done(), win.frames.wake()))
    elif event == "done":
        QTimer.singleShot(300, lambda: (win.scene.day_done(), win.page.ring.pulse(),
                                        win.frames.wake()))

    def shoot():
        if view == "stats":
            win.stats.grab().save(path)
            app.quit()
            return
        w, h = win.card.width() + 80, win.card.height() + 80
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        p = QPainter(img)
        grad = QLinearGradient(0, 0, w, h)
        grad.setColorAt(0, QColor.fromRgbF(0.47, 0.16, 0.36))   # Ubuntu-ish aubergine → orange
        grad.setColorAt(0.6, QColor.fromRgbF(0.80, 0.30, 0.25))
        grad.setColorAt(1, QColor.fromRgbF(0.96, 0.55, 0.30))
        p.fillRect(0, 0, w, h, grad)
        win.card.render(p, QPoint(40, 40), QRegion(), QWidget.RenderFlag.DrawChildren)
        p.end()
        img.save(path)
        app.quit()
    QTimer.singleShot(1150 if event else 900, shoot)
    app.exec()
    return 0


def older_day_closed():
    """Close a GTK Day from before day/onlyone.py (0.3.0): it holds no lock, only a D-Bus name.

    False if it is still there after a while.
    """
    if not sys.platform.startswith("linux") or os.environ.get("DAY_WIDGET_DATA"):
        return True                 # another data file: no business of ours
    from PySide6.QtDBus import QDBusConnection
    bus = QDBusConnection.sessionBus().interface()
    name, asked = "io.github.ahmed_idani.DayWidget", False
    for _ in range(60):
        if bus is None or not bus.isServiceRegistered(name).value():
            return True
        if not asked:
            asked = onlyone.ask_to_close(bus.servicePid(name).value())
        time.sleep(0.05)
    return False


def close_on_sigterm(win):
    """Asked to close by the other interface, the installer or a logout: save, then go.

    Python handles a signal only when Python code runs, which may take a minute
    in an idle Qt program, so the signal also wakes Qt up through a socket.
    """
    if sys.platform == "win32":
        return None
    ours, pythons = socket.socketpair()
    pythons.setblocking(False)
    signal.signal(signal.SIGTERM, lambda *_: None)
    signal.set_wakeup_fd(pythons.fileno())
    wake = QSocketNotifier(ours.fileno(), QSocketNotifier.Type.Read)
    wake.activated.connect(lambda *_: (win.close(), QApplication.quit()))
    return wake, ours, pythons      # the caller keeps them as long as the program runs


def main(args):
    if args[:1] in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if len(args) >= 2 and args[0] == "--snapshot":
        return snapshot(args[1], args[2] if len(args) > 2 else "today")
    if sys.platform.startswith("linux") and os.environ.get("WAYLAND_DISPLAY"):
        # As in GTK: Wayland does not let a window place itself, and Day must
        # remember where it was put. XWayland does.
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Day")

    # One Day at a time: starting it again brings the running one forward.
    name = _server_name()
    probe = QLocalSocket()
    probe.connectToServer(name)
    if probe.waitForConnected(300):
        probe.write(b"show")
        probe.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(name)           # left over from a crash
    server = QLocalServer()
    # Only this user may knock; without it any user of the computer could.
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    server.listen(name)

    if not onlyone.take(data_path()) or not older_day_closed():
        print(onlyone.BUSY, file=sys.stderr)
        return 1
    win = DayWindow(Store(data_path()))
    win.on_sigterm = close_on_sigterm(win)

    def knock():
        conn = server.nextPendingConnection()
        conn.disconnectFromServer()
        conn.deleteLater()
        win.present()
    server.newConnection.connect(knock)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
