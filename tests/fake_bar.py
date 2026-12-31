"""A pretend desktop for tests/test_qt_tray_bus.py: the D-Bus service that shows icons
in the bar (org.kde.StatusNotifierWatcher), the one that says the screen is locked, or the one
of GNOME that says how long nobody touched the computer: the milliseconds in a file.

    python tests/fake_bar.py [lock | idle FILE]       until it is stopped

It prints "ready", and then the bus name of every icon that says hello.
"""
import sys

from PySide6.QtCore import ClassInfo, QCoreApplication, QObject, Slot
from PySide6.QtDBus import QDBusConnection


def say(line):
    print(line, flush=True)


@ClassInfo({"D-Bus Interface": "org.kde.StatusNotifierWatcher"})
class Watcher(QObject):
    @Slot(str)
    def RegisterStatusNotifierItem(self, service):
        say(service)


@ClassInfo({"D-Bus Interface": "org.gnome.ScreenSaver"})
class Lock(QObject):
    @Slot(result=bool)
    def GetActive(self):
        return True


@ClassInfo({"D-Bus Interface": "org.gnome.Mutter.IdleMonitor"})
class Idle(QObject):
    @Slot(result="qulonglong")
    def GetIdletime(self):
        with open(sys.argv[2], encoding="utf-8") as f:
            return int(f.read())


def main():
    app, bus = QCoreApplication([]), QDBusConnection.sessionBus()
    name, path, thing = ("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", Lock()) \
        if "lock" in sys.argv else (
            "org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core", Idle()) \
        if "idle" in sys.argv else ("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher", Watcher())
    if not bus.registerObject(path, thing, QDBusConnection.RegisterOption.ExportAllSlots) \
            or not bus.registerService(name):
        sys.exit(f"cannot be {name}")
    say("ready")
    app.exec()


if __name__ == "__main__":
    main()
