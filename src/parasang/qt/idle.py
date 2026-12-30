"""GNOME tells how long nobody has touched the computer (see src/parasang/timer/idle.py)."""
from PySide6.QtCore import QObject
from PySide6.QtDBus import QDBusConnection, QDBusMessage, QDBusPendingCallWatcher     # only on Linux

NAME, PATH = "org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core"


class Mutter(QObject):
    """Asks without waiting: a call gives the answer to the question before."""

    def __init__(self, parent, bus):
        super().__init__(parent)
        self.bus, self.last, self.waiting = bus, 0, None

    def __call__(self):
        if self.waiting is None:
            ask = QDBusMessage.createMethodCall(NAME, PATH, NAME, "GetIdletime")
            self.waiting = QDBusPendingCallWatcher(self.bus.asyncCall(ask, 2000), self)
            self.waiting.finished.connect(self._answer)
        return self.last

    def _answer(self, call):
        said = call.reply().arguments()
        self.last = said[0] / 1000 if not call.isError() and said else 0
        self.waiting = None
        call.deleteLater()


def mutter(parent):
    """The source, or None if this is no GNOME."""
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected() or not bus.interface().isServiceRegistered(NAME).value():
        return None
    return Mutter(parent, bus)
