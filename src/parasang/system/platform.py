"""Per-OS facts. Standard library only.

Where the data file lives, whether the bar with the icons is dark, and starting at login.
"""
import ntpath
import os
import posixpath
import sys

from parasang import NAME
from parasang.system import windows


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


# ── start at login ──
APP_ID = "io.github.ahmed_idani.DayWidget"
ENTRY = """[Desktop Entry]
Type=Application
Name={name}
Exec={launcher}
Icon={id}
Terminal=false
"""


class Login:
    """Whether the installed app starts at login. None where it is not installed.

    On Windows the switch is in the registry (windows.py), and Windows has one of its own beside
    it. On Linux it is the file that desktops read, and Hidden=true in it, which is how their own
    settings turn a program off, too. So an update that finds the file can see the choice.
    """

    def __init__(self, env=None, system=None, home=None):
        env = os.environ if env is None else env
        system = sys.platform if system is None else system
        home = os.path.expanduser("~") if home is None else home
        config = env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
        self.path = os.path.join(config, "autostart", f"{APP_ID}.desktop")
        self.launcher = os.path.join(home, ".local", "bin", "day-widget")
        self.windows = system == "win32"
        if self.windows:
            self.root = os.path.join(env.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local"), "day-widget")
            self.launcher = windows.places(self.root)["start"]
        self.there = (self.windows or system.startswith("linux")) and not env.get("DAY_WIDGET_DATA") \
            and os.path.isfile(self.launcher)

    def _lines(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return f.read().splitlines()
        except (OSError, ValueError):
            return []

    @property
    def on(self):
        """True, False, or None if it can't be set here."""
        if not self.there:
            return None
        if self.windows:
            return windows.starts_at_login()
        lines = [line.replace(" ", "").lower() for line in self._lines()]
        return bool(lines) and not {"hidden=true", "x-gnome-autostart-enabled=false"} & set(lines)

    def set(self, on):
        """Raises OSError if it can't be saved."""
        if not self.there:
            return
        if self.windows:
            return windows.start_at_login(on, self.root)
        lines = self._lines() or ENTRY.format(name=NAME, launcher=self.launcher, id=APP_ID).splitlines()
        lines = [line for line in lines if not line.lower().startswith(
            ("hidden", "x-gnome-autostart-enabled"))]
        if not on:
            lines.append("Hidden=true")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + ".tmp", "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(self.path + ".tmp", self.path)
