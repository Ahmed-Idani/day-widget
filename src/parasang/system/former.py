"""Parasang was called Day up to 0.4, and lived in other places. install.py uses this once:
the history is copied over, and Day's program goes. Its files with the history stay where they are.
"""
import glob
import os
import shutil

from parasang.system.platform import data_path

APP_ID = "io.github.ahmed_idani.DayWidget"


def folder():
    """Where Day kept its data, or "" if this is not the usual data file of Parasang."""
    if os.environ.get("PARASANG_DATA"):
        return ""
    return os.path.join(os.path.dirname(os.path.dirname(data_path())), "day-widget")


def program():
    """Where Day's program is. The same folder, unless XDG_DATA_HOME is set."""
    shared = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(shared, "day-widget")


def history():
    """Day's data files. Empty if there are none, or if Parasang has a history of its own."""
    where = folder()
    if not where or os.path.exists(data_path()):
        return []
    return [f for f in sorted(glob.glob(os.path.join(glob.escape(where), "*.json*")))
            if os.path.isfile(f) and not f.endswith((".lock", ".tmp", ".part"))]


def bring():
    """Copy the history. data.json comes last: once it is there, all the others are."""
    files = history()
    new = os.path.dirname(data_path())
    for path in sorted(files, key=lambda f: os.path.basename(f) == "data.json"):
        target = os.path.join(new, os.path.basename(path))
        os.makedirs(new, exist_ok=True)
        shutil.copy2(path, target + ".part")
        os.replace(target + ".part", target)
    return bool(files)


def remove():
    """Day's program, wherever a version of it left something. Never a data file."""
    home, root = os.path.expanduser("~"), program()
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    for path in (*glob.glob(os.path.join(glob.escape(root), "app*")),
                 *(os.path.join(root, name) for name in ("libs", "venv", "update"))):
        shutil.rmtree(path, ignore_errors=True)
    for path in (os.path.join(root, "update.lock"), os.path.join(root, "last-check"),
                 os.path.join(home, ".local", "bin", "day-widget"),
                 os.path.join(data, "applications", f"{APP_ID}.desktop"),
                 os.path.join(data, "applications", f"{APP_ID}.New.desktop"),
                 os.path.join(config, "autostart", f"{APP_ID}.desktop"),
                 os.path.join(data, "icons", "hicolor", "scalable", "apps", f"{APP_ID}.svg")):
        try:
            os.remove(path)
        except OSError:
            pass
