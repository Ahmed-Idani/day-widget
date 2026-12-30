"""Day's icon on a real D-Bus: the program under X11, on a bus and a screen of its own,
in front of a pretend desktop (tests/fake_bar.py).

Nothing here touches the session of whoever runs it: the bus knows no services to
start, and HOME is a temporary folder. Skipped where a tool is missing.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

import pytest

pytest.importorskip("PySide6.QtDBus")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TOOLS = ("dbus-daemon", "Xvfb", "busctl", "xwininfo")
if not sys.platform.startswith("linux") or not all(map(shutil.which, TOOLS)):
    pytest.skip("needs " + ", ".join(TOOLS), allow_module_level=True)

BUS = """<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>session</type><listen>unix:dir={folder}</listen><auth>EXTERNAL</auth>
<policy context="default"><allow send_destination="*" eavesdrop="true"/>
<allow eavesdrop="true"/><allow own="*"/></policy></busconfig>"""


def until(check, seconds=15):
    """What check() gives as soon as it is something, or fail."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        found = check()
        if found:
            return found
        time.sleep(0.05)
    pytest.fail("it did not happen")


class Desktop:
    def __init__(self, folder):
        self.folder, self.running = folder, []
        (folder / "bus.conf").write_text(BUS.format(folder=folder))
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("WAYLAND_DISPLAY", "DISPLAY", "DBUS_SESSION_BUS_ADDRESS")
                    and not k.startswith("DAY_WIDGET")}
        user = f"day-bus-{os.getpid()}"
        self.env.update(HOME=str(folder), XDG_RUNTIME_DIR=str(folder), USER=user, USERNAME=user,
                        QT_QPA_PLATFORM="xcb", NO_AT_BRIDGE="1", PYTHONPATH=os.path.join(ROOT, "src"),
                        DAY_WIDGET_DATA=str(folder / "data.json"))
        out = subprocess.PIPE
        bus = self.run("dbus-daemon", f"--config-file={folder}/bus.conf", "--nofork",
                       "--print-address", stdout=out)
        self.env["DBUS_SESSION_BUS_ADDRESS"] = bus.stdout.readline().strip()
        screen = self.run("Xvfb", "-displayfd", "1", "-screen", "0", "1280x800x24",
                          "-nolisten", "tcp", stdout=out)
        self.env["DISPLAY"] = ":" + screen.stdout.readline().strip()

    def run(self, *command, **kw):
        with open(self.folder / "errors.txt", "a") as errors:
            p = subprocess.Popen(command, env=self.env, cwd=ROOT, stderr=errors, text=True, **kw)
        self.running.append(p)
        return p

    def bar(self):
        """Switch the bar on. Returns when it is there."""
        with open(self.folder / "bar.txt", "w") as f:
            p = self.run(sys.executable, "tests/fake_bar.py", stdout=f)
        until(lambda: "ready" in self.said())
        return p

    def said(self):
        return (self.folder / "bar.txt").read_text().split()

    def day(self):
        return self.run(sys.executable, "-m", "parasang.qt.app")

    def icon(self):
        """The bus name of the icon that said hello to the bar."""
        return until(lambda: self.said()[1:])[-1]

    def busctl(self, *args):
        done = subprocess.run(["busctl", "--user", "--json=short", f"--address={self.address}",
                               *args], env=self.env, capture_output=True, text=True, timeout=20)
        return json.loads(done.stdout)["data"] if done.returncode == 0 and done.stdout else None

    @property
    def address(self):
        return self.env["DBUS_SESSION_BUS_ADDRESS"]

    def get(self, name):
        return self.busctl("get-property", self.icon(), "/StatusNotifierItem",
                           "org.kde.StatusNotifierItem", name)

    def lines(self):
        """{text: id} of the open menu, as GNOME reads it."""
        menu = (self.icon(), "/MenuBar", "com.canonical.dbusmenu")
        self.busctl("call", *menu, "AboutToShow", "i", "0")
        layout = self.busctl("call", *menu, "GetLayout", "iias", "--", "0", "-1", "0")
        if not layout:
            return {}
        return {re.sub("_([^_])", r"\1", c["data"][1]["label"]["data"], count=1): c["data"][0]
                for c in layout[1][2] if "label" in c["data"][1]}

    def click(self, text):
        self.busctl("call", self.icon(), "/MenuBar", "com.canonical.dbusmenu", "Event", "isvu",
                    "--", str(self.lines()[text]), "clicked", "i", "0", "0")

    def on_screen(self):
        done = subprocess.run(["xwininfo", "-name", "Parasang"], env=self.env, capture_output=True,
                              text=True, timeout=20)
        return "IsViewable" in done.stdout

    def close(self):
        for p in reversed(self.running):
            p.terminate()
        for p in self.running:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
            if p.stdout:
                p.stdout.close()


@pytest.fixture
def desktop(tmp_path):
    desktop = Desktop(tmp_path)
    yield desktop
    desktop.close()


def test_the_icon_its_menu_and_a_click(desktop):
    (desktop.folder / "time.json").write_text(json.dumps({"entries": [
        {"title": "R&D of a_b", "start": "2026-01-02T10:00:00+00:00", "secs": 600}]}))
    desktop.bar()
    desktop.day()
    assert desktop.get("Status") == "Active" and desktop.get("Id") == "Parasang"
    assert {(w, h) for w, h, _ in desktop.get("IconPixmap")} >= {(16, 16), (22, 22), (32, 32)}
    before = desktop.get("IconPixmap")
    assert list(desktop.lines()) == ["Start", "▶ R&D of a_b", "Show Parasang", "Hide Parasang", "Settings",
                                     "Remove this icon", "Quit"]
    desktop.click("▶ R&D of a_b")
    until(lambda: "Pause" in desktop.lines())
    assert list(desktop.lines())[0] == "R&D of a_b · <1m"
    assert desktop.get("ToolTip")[2] == "R&D of a_b · <1m"
    assert desktop.get("IconPixmap") != before


def test_a_bar_that_comes_later_than_day(desktop):
    """At login: under X11 Qt itself would look once, and then never again."""
    day = desktop.day()
    until((desktop.folder / "data.json").exists)
    time.sleep(1)
    desktop.bar()
    assert "Show Parasang" in desktop.lines() and day.poll() is None


def test_hidden_it_goes_on_and_starting_it_again_shows_it(desktop):
    desktop.bar()
    day = desktop.day()
    desktop.click("Hide Parasang")
    until(lambda: "Hide Parasang" not in desktop.lines())
    time.sleep(1)
    assert day.poll() is None               # Qt does not take it for closed
    assert desktop.day().wait(20) == 0
    until(lambda: "Hide Parasang" in desktop.lines())


def test_quit_while_hidden_saves_the_time(desktop):
    (desktop.folder / "time.json").write_text(json.dumps({"entries": [
        {"title": "read", "start": "2026-01-02T10:00:00+00:00", "secs": 600}]}))
    desktop.bar()
    day = desktop.day()
    desktop.click("▶ read")
    until(lambda: "Pause" in desktop.lines())
    desktop.click("Hide Parasang")
    time.sleep(1.5)
    desktop.click("Quit")
    assert day.wait(10) == 0
    assert json.loads((desktop.folder / "time.json").read_text())["running"]["secs"] >= 1


def test_removed_while_hidden_it_shows_the_window_and_stays_away(desktop):
    desktop.bar()
    day, icon = desktop.day(), desktop.icon()
    desktop.click("Hide Parasang")
    until(lambda: "Hide Parasang" not in desktop.lines())
    desktop.click("Remove this icon")
    until(lambda: desktop.busctl("get-property", icon, "/StatusNotifierItem",
                                 "org.kde.StatusNotifierItem", "Status") is None)
    until(desktop.on_screen)
    assert json.loads((desktop.folder / "data.json").read_text())["settings"]["tray"] is False
    day.terminate()
    assert day.wait(10) == 0
    said = desktop.said()
    desktop.day()
    until(desktop.on_screen)
    time.sleep(1)
    assert desktop.said() == said           # no icon this time


def test_the_bar_goes_away_while_day_is_hidden(desktop):
    bar = desktop.bar()
    desktop.day()
    desktop.click("Hide Parasang")
    until(lambda: not desktop.on_screen())
    bar.terminate()
    bar.wait(10)
    time.sleep(1)
    bar = desktop.bar()                     # only a restart
    assert "Hide Parasang" not in desktop.lines()
    time.sleep(6)
    assert not desktop.on_screen()
    bar.terminate()
    until(desktop.on_screen)                # switched off: Day comes back
    desktop.bar()
    assert "Hide Parasang" in desktop.lines()    # and so does the icon


def test_a_locked_screen_does_not_bring_it_back(desktop):
    """GNOME takes its extensions away while the screen is locked."""
    bar = desktop.bar()
    desktop.run(sys.executable, "tests/fake_bar.py", "lock")
    desktop.day()
    desktop.click("Hide Parasang")
    until(lambda: not desktop.on_screen())
    bar.terminate()
    time.sleep(7)
    assert not desktop.on_screen()


def test_without_a_bar_it_is_as_before(desktop):
    day = desktop.day()
    until(desktop.on_screen)
    assert day.poll() is None


# ── GNOME says how long nobody touched the computer ──

def test_away_as_gnome_tells_it(desktop):
    """The real program, half an hour into a session: nobody was there, and it asks."""
    (desktop.folder / "idle.txt").write_text("0")
    with open(desktop.folder / "ready.txt", "w") as f:
        desktop.run(sys.executable, "tests/fake_bar.py", "idle", str(desktop.folder / "idle.txt"), stdout=f)
    until(lambda: "ready" in (desktop.folder / "ready.txt").read_text())
    driver = desktop.folder / "driver.py"
    driver.write_text(f"""
import datetime as dt
import sys
sys.path.insert(0, {os.path.join(ROOT, 'src')!r})
from PySide6.QtCore import QTimer
from parasang.timer import idle
from parasang.qt import app, window
idle.ASK_EVERY = 0.1
show = window.DayWindow.show
def go(self):
    show(self)
    self.do("start", "read")
    self.log.running["secs"] = 1200.0
    self.log.running["start"] -= dt.timedelta(minutes=20)
    self.desk.focus._s.since -= dt.timedelta(minutes=20)
    def look():
        self.tick()
        note = self.view.note
        print(self.idle.source is not None, round(self.idle.seconds()), note.what if note else "-", flush=True)
    self.test = QTimer(self)
    self.test.timeout.connect(look)
    self.test.start(300)
window.DayWindow.show = go
sys.exit(app.main([]))
""")
    with open(desktop.folder / "said.txt", "w") as f:
        desktop.run(sys.executable, str(driver), stdout=f)

    def said():
        return (desktop.folder / "said.txt").read_text().splitlines()
    until(lambda: "True 0 -" in said())
    (desktop.folder / "idle.txt").write_text(str(15 * 60 * 1000))
    until(lambda: "True 900 -" in said())           # gone, and nothing is asked yet
    (desktop.folder / "idle.txt").write_text("0")   # back again
    until(lambda: "True 0 away" in said())
