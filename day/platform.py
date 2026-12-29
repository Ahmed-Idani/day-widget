"""Per-OS facts. Standard library only.

So far: where the data file lives. Start at login and self-update come with
the installers.
"""
import ntpath
import os
import posixpath
import sys


def data_path(env=None, system=None, home=None):
    """Where the tasks are kept: DAY_WIDGET_DATA if set, else the usual place per OS.

        Linux:   ~/.local/share/day-widget/data.json
        Windows: %APPDATA%\\day-widget\\data.json
        macOS:   ~/Library/Application Support/day-widget/data.json

    Linux keeps the path every install has used so far, whatever XDG_DATA_HOME
    says, so nobody's tasks seem to vanish. env, system (sys.platform) and home
    are for tests.
    """
    env = os.environ if env is None else env
    system = sys.platform if system is None else system
    home = os.path.expanduser("~") if home is None else home
    if env.get("DAY_WIDGET_DATA"):
        return env["DAY_WIDGET_DATA"]
    if system == "win32":
        roaming = env.get("APPDATA") or ntpath.join(home, "AppData", "Roaming")
        return ntpath.join(roaming, "day-widget", "data.json")
    if system == "darwin":
        return posixpath.join(home, "Library", "Application Support", "day-widget", "data.json")
    return posixpath.join(home, ".local", "share", "day-widget", "data.json")
