"""Starting the Qt UI: one copy at a time, or a picture of it (--snapshot).

    python -m parasang.qt.app                         # in src/; or: python3 dev.py run
    python -m parasang.qt.app --snapshot out.png      # render to a PNG and quit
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

from parasang.timer.store import Store
from parasang import NAME
from parasang.system import onlyone
from parasang.system.platform import data_path
from parasang.qt.tray import Tray
from parasang.qt.window import PAGES, DayWindow
from parasang.scenes import THEMES
from parasang.timer.timelog import TimeLog, path_beside

VIEWS = ("timer", "mini", *(name for name in PAGES if name != "timer"))
USAGE = f"""usage: python -m parasang.qt.app [--snapshot OUT.png [{'|'.join(VIEWS)}]]

Env: DAY_WIDGET_DATA=path/to/data.json
for pictures only, over the saved settings:
     DAY_WIDGET_THEME={'|'.join(THEMES)}  DAY_WIDGET_SIZE=s|m|l
     DAY_WIDGET_EVENT=goal|rare|choose  DAY_WIDGET_NOW=2026-12-30T18:30"""


def _server_name():
    user = os.environ.get("USERNAME") or os.environ.get("USER") or "user"
    return f"day-widget-{user}"


def photo(win):
    """The card on something like a wallpaper."""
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
    return img


def snapshot(path, view="timer"):
    """Render the widget over a wallpaper-like backdrop to a PNG (previews, tests).

    Nothing is saved. Returns 0, or 2 for a view there is not.
    """
    view = {"today": "timer"}.get(view, view)           # its name in older versions
    if view not in VIEWS:
        print(f"there is {', '.join(VIEWS)}, not {view!r}", file=sys.stderr)
        return 2
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    now = clock = None
    if os.environ.get("DAY_WIDGET_NOW"):
        at = dt.datetime.fromisoformat(os.environ["DAY_WIDGET_NOW"]).astimezone()
        now, clock = (lambda: at), at.date
    app = QApplication.instance() or QApplication(sys.argv[:1])
    store = Store(data_path(), clock=clock)
    log = TimeLog(path_beside(store.path), **({"now": now} if now else {}))
    store.save = log.save = lambda *_a, **_k: None
    for key, env in (("theme", "DAY_WIDGET_THEME"), ("size", "DAY_WIDGET_SIZE")):
        if os.environ.get(env):
            store.settings[key] = os.environ[env]
    store.settings["mini"] = view == "mini"
    win = DayWindow(store, preview=True, log=log)
    win.show()
    win.go("timer" if view == "mini" else view)
    event = os.environ.get("DAY_WIDGET_EVENT")
    if event == "choose":
        win.do("choose")
        win.refresh()
    if event in ("goal", "rare"):
        QTimer.singleShot(200, win, lambda: (
            win.scene.goal_reached() if event == "goal" else win.scene.rare(), win.frames.wake()))

    def shoot():
        photo(win).save(path)
        app.quit()
    QTimer.singleShot(4000 if event in ("goal", "rare") else 400, win, shoot)
    app.exec()
    return 0


def older_day_closed():
    """Close a GTK Day from before src/parasang/system/onlyone.py (0.3.0): it holds no lock, only a D-Bus name.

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
    wake.activated.connect(lambda *_: end(win))
    return wake, ours, pythons      # the caller keeps them as long as the program runs


def end(win):
    """Save the running time, then go."""
    win.close()
    QApplication.quit()


def answer_knocks(server, win):
    """Another program of this user knocks on the local socket: b"close" ends this one as SIGTERM
    does on Linux (Windows has no such signal; its installer uses this), all else shows the window.
    """
    def knock():
        while server.hasPendingConnections():
            hear(server.nextPendingConnection())

    def hear(conn):
        heard = []                              # the words so far, and None once it was answered

        def read():
            if None in heard:
                return
            heard.append(bytes(conn.readAll()))
            word = b"".join(heard).strip()
            left = conn.state() != QLocalSocket.LocalSocketState.ConnectedState
            if not left and b"close".startswith(word) and word != b"close":
                return                          # nothing yet, or half a word
            heard.append(None)
            conn.disconnectFromServer()
            conn.deleteLater()
            end(win) if word == b"close" else win.present()

        def silent():                           # connected, and never says a word
            if None not in heard:
                conn.abort()
                read()
        conn.readyRead.connect(read)
        conn.disconnected.connect(read)
        QTimer.singleShot(1000, conn, silent)
        read()                                  # it may have written and gone already
    server.newConnection.connect(knock)


def main(args):
    if args[:1] in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if len(args) >= 2 and args[0] == "--snapshot":
        return snapshot(args[1], args[2] if len(args) > 2 else "timer")
    if sys.platform.startswith("linux") and os.environ.get("WAYLAND_DISPLAY"):
        # Wayland does not let a window place itself, and it must
        # remember where it was put. XWayland does.
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    app = QApplication(sys.argv[:1])
    app.setApplicationName(NAME)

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

    answer_knocks(server, win)
    win.show()
    icon = Tray(win)
    # Qt closes only visible windows when it quits, so a hidden one saves its time here.
    app.aboutToQuit.connect(lambda: (win.leave(), icon.remove(leaving=True)))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
