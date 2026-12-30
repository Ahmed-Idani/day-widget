#!/usr/bin/env python3
"""Parasang: a focus timer on the desktop. It was called Day before.

Entry point only: it finds the libraries that were installed for this version
and starts src/parasang/qt/app.py. It keeps the old name: launchers and login
entries of every version since 0.2.0 run this file, and the updater reads the
version from it.
"""
import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

__version__ = "1.0.0"

USAGE = """usage: day_widget.py [--version]
       day_widget.py --snapshot OUT.png [PAGE]      a picture of the program, without a window

Env: DAY_WIDGET_DATA=path/to/data.json  another file for the data
     DAY_WIDGET_THEME, DAY_WIDGET_SIZE=s|m|l, DAY_WIDGET_TODAY=YYYY-MM-DD: snapshots only"""

ON_TRIAL = 60                       # seconds a new version has to run until it stays
ANSWERED = 75                       # start.sh: it ended, but not because it is broken


def settle_later():
    """After an update: once this version ran for a minute and still answers, it stays."""
    from parasang.system import updates
    if not updates.can_self_update():
        return
    from parasang.system.install import settle

    def ask():
        from PySide6.QtCore import QCoreApplication, QTimer
        app = QCoreApplication.instance()
        if app is not None:         # through the event loop: a window that hangs never gets there
            QTimer.singleShot(0, app, lambda: threading.Thread(target=settle, daemon=True).start())
    timer = threading.Timer(ON_TRIAL, ask)
    timer.daemon = True
    timer.start()


def main(args):
    if args[:1] in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if args[:1] == ["--version"]:
        print(__version__)
        return 0
    if args[:1] == ["--install"]:   # run by install.sh and by an older version
        from parasang.system import install
        return install.main(args[1:])
    if args[:1] == ["--new"]:       # opened the preview in 0.4
        args = args[1:]
    from parasang.system import updates
    sys.path.insert(1, updates.library_folder(updates.HERE))        # a clone uses its own .venv
    try:
        __import__("PySide6.QtCore")
    except ImportError:
        repair = updates.COMMAND if updates.can_self_update() \
            else f"pip install --require-hashes -r {updates.REQUIREMENTS}"
        line = f"Parasang's libraries are missing. Repair it with: {repair}"
        print(line, file=sys.stderr)
        if not args:
            try:
                subprocess.run(["notify-send", "-a", "Parasang", "Parasang", line], check=False)
            except OSError:
                pass
        return 1
    from parasang.qt.app import main as run
    if args:
        return run(args)
    settle_later()
    return ANSWERED if run(args) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
