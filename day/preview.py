"""`day-widget --new`: the Qt interface on an installed Day. Standard library only.

An installed Day opens the GTK interface. `install.sh --new` adds a venv with
PySide6 next to the app, and `--new` starts this program again with that
venv's Python. Nothing here downloads anything.

The venv keeps a copy of the requirements.txt it was made from. After an update
or a rollback that wants other versions the two differ, and Day says so.
"""
import importlib.util
import os
import shutil
import subprocess
import sys

import updates

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GET = "curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh" \
      " | bash -s -- --new"
MISSING = f"The new Day is not set up yet. Get it with: {GET}"
BROKEN = f"The new Day's libraries are damaged or incomplete. Repair them with: {GET}"
OUTDATED = f"This version of Day wants other libraries for the new interface. Get them with: {GET}"

# More than Day ever needs; a bug may slow Day down, never the computer.
LIMITS = ("-p", "MemoryMax=400M", "-p", "CPUQuota=100%")
RESTARTED = "DAY_WIDGET_RESTARTED"      # set for the second start, so there is never a third


def venv_dir(app_dir=APP_DIR):
    return os.path.join(os.path.dirname(app_dir), "venv")


def outdated(app_dir=APP_DIR):
    """Whether the venv was made for another requirements.txt than the app's."""
    try:
        return updates.requirement_lines(app_dir) != updates.requirement_lines(venv_dir(app_dir))
    except OSError:
        return True


def say(line):
    """One line in the terminal; started from the app menu, one notification instead."""
    print(line, file=sys.stderr)
    from_menu = os.environ.get("GIO_LAUNCHED_DESKTOP_FILE", "").endswith(".New.desktop")
    if from_menu and not sys.stderr.isatty() and shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "Day", "Day", line], check=False)


def limited():
    """The command that puts a program under LIMITS, or [] where that doesn't work.

    Tried first on a program that does nothing: no systemd, no user session or
    an old version must not keep Day from starting.
    """
    if not sys.platform.startswith("linux") or not shutil.which("systemd-run"):
        return []
    command = ["systemd-run", "--user", "--scope", "--quiet", "--collect", *LIMITS, "--"]
    try:
        tried = subprocess.run([*command, "true"], stdin=subprocess.DEVNULL, timeout=3,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return command if tried.returncode == 0 else []


def enter_venv(argv, app_dir=APP_DIR):
    """Start `argv` (this program) again with the venv's Python; returns only once inside it.

    Exits with one line saying what to do when there is no usable venv.
    """
    venv = venv_dir(app_dir)
    restarted = os.environ.pop(RESTARTED, None)
    if os.path.realpath(sys.prefix) == os.path.realpath(venv):
        if importlib.util.find_spec("PySide6") is None:
            say(BROKEN)             # half installed, or the system's Python changed version
            sys.exit(1)
        if outdated(app_dir):
            say(OUTDATED)           # it most likely still works, so go on
        return
    python = os.path.join(venv, "bin", "python")
    if restarted or not os.access(python, os.X_OK):
        say(BROKEN if os.path.isdir(venv) else MISSING)
        sys.exit(1)
    command = [*limited(), python, *argv]
    os.environ[RESTARTED] = "1"
    os.execvp(command[0], command)
