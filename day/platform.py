"""Per-OS facts. Standard library only.

So far: where the data file lives, and whether the bar with the icons is dark.
Start at login and self-update come with the installers.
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


def bar_is_light(system=None, env=None, light=None):
    """Whether the bar with the programs' icons is light, or None if nobody can tell.

    light: the same about the desktop's windows. GNOME's top bar is dark whatever
    they are. Windows has a switch for the taskbar alone. Other panels follow them.
    """
    system = sys.platform if system is None else system
    env = os.environ if env is None else env
    if system == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\Microsoft\\Windows"
                                "\\CurrentVersion\\Themes\\Personalize") as key:
                return bool(winreg.QueryValueEx(key, "SystemUsesLightTheme")[0])
        except OSError:
            return False                # from before the switch: the taskbar was dark
    if "GNOME" in env.get("XDG_CURRENT_DESKTOP", "").split(":"):
        return False
    return light
