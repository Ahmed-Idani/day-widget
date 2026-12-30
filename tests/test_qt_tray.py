"""The icon in the bar on a pretend system: no D-Bus, no taskbar. Skipped without PySide6.

tests/test_qt_tray_bus.py has the real thing on Linux. Windows can only be pretended here.
"""
import ctypes
import datetime as dt
import json
import os
import subprocess
import sys
from ctypes import wintypes

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QObject, Signal  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QSystemTrayIcon  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from parasang.system import platform  # noqa: E402
from parasang.system import tray as rules  # noqa: E402
from parasang.qt import tray  # noqa: E402
from parasang.qt.window import DayWindow  # noqa: E402
from parasang.timer.store import Store  # noqa: E402

Reason = QSystemTrayIcon.ActivationReason


class FakeIcon(QObject):
    """A QSystemTrayIcon on a system that has room for one."""
    activated = Signal(object)
    ActivationReason = Reason
    there = True

    def __init__(self, parent):
        super().__init__(parent)
        self.pictures, self.tip, self.shown = [], "", False

    @classmethod
    def isSystemTrayAvailable(cls):
        return cls.there

    def setIcon(self, icon):
        self.pictures.append(icon)

    def toolTip(self):
        return self.tip

    def setToolTip(self, tip):
        self.tip = tip

    def setContextMenu(self, menu):
        self.menu = menu

    def isVisible(self):
        return self.shown

    def show(self):
        self.shown = True

    def hide(self):
        self.shown = False


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def make(tmp_path, monkeypatch):
    """(window, its Tray) as on Windows; `entries`: names of what was tracked before.

    make.light is what the taskbar's switch says.
    """
    monkeypatch.setattr(tray, "QSystemTrayIcon", FakeIcon)
    monkeypatch.setattr(FakeIcon, "there", True)
    windows = []

    def make(settings=None, entries=(), system="win32"):
        (tmp_path / "data.json").write_text(json.dumps({"days": {}, "settings": settings or {}}))
        (tmp_path / "time.json").write_text(json.dumps({"entries": [
            {"id": name, "title": name, "start": (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=9 - i)).isoformat(), "secs": 600}
            for i, name in enumerate(entries, 1)]}))
        win = DayWindow(Store(str(tmp_path / "data.json")))
        win.show()
        windows.append(win)
        return win, tray.Tray(win, system=system)
    make.light = False
    monkeypatch.setattr(platform, "bar_is_light", lambda system, light: make.light)
    yield make
    for win in windows:
        win.frames.stop()
        win.close()
        win.deleteLater()
    QTest.qWait(10)


def lines(icon):
    return [a.text() for a in icon.menu.actions() if a.text()]


def choose(icon, text):
    icon.win.desk._pressed = float("-inf")          # long after the last click
    next(a for a in icon.menu.actions() if a.text() == text).trigger()
    QTest.qWait(20)


def test_the_timer_from_the_menu(make):
    win, icon = make(entries=["read", "R&D"])
    assert icon.icon.shown and icon.icon.tip == "Parasang" and lines(icon)[:3] == ["Start", "▶ R&&D", "▶ read"]
    choose(icon, "▶ read")
    assert win.log.running["title"] == "read" and "Pause" in lines(icon)
    assert icon.icon.tip == "read · <1m"
    win.log.running["secs"] = 600.0
    choose(icon, "Pause")
    assert not win.log.running and icon.icon.tip == "Paused · read · 10m"
    choose(icon, "Resume")
    win.log.running["secs"] = 600.0
    choose(icon, "Stop")
    assert not win.log.running and icon.icon.tip == "Parasang"
    assert len(icon.icon.pictures) == 5             # one per change of state


def test_what_happens_in_the_window_shows_in_the_bar(make):
    win, icon = make()
    win.card.hots["main"].click()
    assert icon.shown == ("running", "light")
    win.log.running["secs"] = 600.0
    win.desk._pressed = float("-inf")               # not a double click
    win.card.hots["main"].click()
    assert icon.shown == ("paused", "light")


def test_the_break_shows_too(make):
    win, icon = make()
    win.do("start", "write")
    win.log.running["secs"] = 25 * 60.0
    win.tick()
    assert icon.shown == ("break", "light") and icon.icon.tip == "Break · 5m"
    choose(icon, "Stop")
    assert icon.shown == ("idle", "light")


def test_a_passed_minute_changes_the_time_and_nothing_else(make):
    win, icon = make()
    win.do("start", "write")
    menu, pictures = icon.menu.actions(), len(icon.icon.pictures)
    win.log.running["secs"] = 300.0
    win.tick()
    assert icon.icon.tip == "write · 5m" and lines(icon)[0] == "write · 5m"
    assert icon.menu.actions() == menu and len(icon.icon.pictures) == pictures


def test_the_time_is_right_when_the_menu_opens(make):
    win, icon = make()
    win.do("start", "write")
    win.go("settings")
    win.log.running["secs"] = 120.0
    icon.menu.aboutToShow.emit()
    assert lines(icon)[0] == "write · 2m"
    choose(icon, "write · 2m")
    assert win.page.name == "timer" and win.log.running


def test_start_while_it_is_hidden_and_the_settings(make):
    win, icon = make()
    choose(icon, "Hide Parasang")
    choose(icon, "Start")
    assert not win.isVisible() and win.log.running
    choose(icon, "Settings")
    assert win.isVisible() and win.page.name == "settings"


def test_hiding_rests_the_scene_and_showing_wakes_it(make):
    win, icon = make()
    assert win.frames.interval is None              # nothing moves before you start
    win.do("start", "write")
    assert win.frames.interval is not None
    choose(icon, "Hide Parasang")
    assert not win.isVisible() and win.frames.interval is None and "Hide Parasang" not in lines(icon)
    choose(icon, "Show Parasang")
    assert win.isVisible() and win.frames.interval is not None and "Hide Parasang" in lines(icon)


def test_a_click_on_windows(make):
    win, icon = make()
    win.activateWindow()
    QTest.qWait(20)
    icon.icon.activated.emit(Reason.Trigger)
    assert not win.isVisible()
    icon.icon.activated.emit(Reason.Trigger)
    assert win.isVisible()
    icon.icon.activated.emit(Reason.Context)        # the right button: the menu
    icon.icon.activated.emit(Reason.DoubleClick)    # comes after the first Trigger
    assert win.isVisible()


def test_remove_it_and_get_it_back(make):
    win, icon = make()
    old = icon.icon
    win.do("start", "write")
    win.refresh()
    win.card.hots["name"].click()
    win.card.line.setText("half a na")
    icon.do("remove")
    assert icon.icon is None and not old.shown and win.isVisible()
    assert win.card.line.text() == "half a na"      # what is being typed is still there
    assert Store(win.store.path).settings["tray"] is False
    win.go("settings")
    win.card.hots["tray"].click()
    assert icon.icon.shown and win.store.settings["tray"] is True


def test_removed_while_hidden_the_window_comes_back(make):
    win, icon = make()
    choose(icon, "Hide Parasang")
    choose(icon, "Remove this icon")
    assert icon.icon is None and win.isVisible()


def test_removed_last_time_it_does_not_come(make):
    assert make({"tray": False})[1].icon is None
    assert make({"tray": "nonsense"})[1].icon is not None


class FakeBar:
    """Linux: the desktop's program that shows icons, and whether the screen is locked."""
    there = lock = False

    def __init__(self, _parent, changed):
        self.changed = changed

    def turn(self, there):
        self.there = there
        self.changed()
        QTest.qWait(30)

    def locked(self):
        return self.lock


def test_a_bar_that_comes_and_goes(make, monkeypatch):
    monkeypatch.setattr(tray, "Bar", FakeBar)
    monkeypatch.setattr(rules, "GONE_AFTER", 0)
    win, icon = make(system="linux")
    win.do("start", "write")
    assert icon.icon is None and win.isVisible()
    icon.bar.turn(True)
    assert icon.icon.shown and icon.shown == ("running", "light")
    choose(icon, "&Hide Parasang")
    icon.bar.lock = True
    icon.bar.turn(False)
    assert not win.isVisible() and icon.lost.isActive()     # nobody is looking: later
    icon.bar.lock = False
    icon._still_lost()
    assert win.isVisible()


def test_windows_gets_its_icon_even_before_there_is_a_taskbar(make, monkeypatch):
    monkeypatch.setattr(FakeIcon, "there", False)
    assert make()[1].icon.shown                     # Qt adds it when the taskbar comes


def test_the_taskbar_becomes_light(make):
    """Windows broadcasts WM_SETTINGCHANGE; other messages are not looked at."""
    _win, icon = make()

    def message(number, kind=b"windows_generic_MSG"):
        msg = wintypes.MSG(message=number)
        assert icon.settings.nativeEventFilter(kind, ctypes.addressof(msg)) is False
        QTest.qWait(10)
    make.light = True
    message(0x0200)                                 # the mouse moved
    assert icon.shown == ("idle", "light")
    message(0x001A)
    assert icon.shown == ("idle", "dark")
    make.light = None                               # e.g. a panel nobody knows
    icon.refresh()
    assert icon.shown == ("idle", "color")


def test_a_closed_menu_does_not_end_day(tmp_path):
    """Hidden, Day has no window; Qt must not take the menu for the last one."""
    driver = tmp_path / "driver.py"
    driver.write_text(f"""
import sys
sys.path.insert(0, {os.path.join(ROOT, 'src')!r})
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMenu
from parasang.qt import app, window
show = window.DayWindow.show
def go(self):
    show(self)
    self.test_menu = QMenu()
    self.test_menu.addAction("x")
    QTimer.singleShot(200, self.put_away)
    QTimer.singleShot(400, lambda: self.test_menu.popup(self.pos()))
    QTimer.singleShot(600, self.test_menu.close)
    QTimer.singleShot(1500, lambda: (print("alive", flush=True), self.close(), sys.exit(0)))
window.DayWindow.show = go
sys.exit(app.main([]))
""", encoding="utf-8")
    user = f"day-menu-{os.getpid()}"
    done = subprocess.run([sys.executable, str(driver)], timeout=30, capture_output=True, text=True,
                          env=dict(os.environ, DAY_WIDGET_DATA=str(tmp_path / "d.json"), USER=user,
                                   USERNAME=user, QT_QPA_PLATFORM="offscreen"))
    assert "alive" in done.stdout, done.stderr


# ── the pictures ──

STATES = (rules.IDLE, rules.RUNNING, rules.PAUSED, rules.BREAK)
DARK, LIGHT = 0.007, 0.9            # how bright: Ubuntu's top bar (#131313), a light taskbar


def brightness(color):
    def part(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * part(color.redF()) + 0.7152 * part(color.greenF()) + 0.0722 * part(color.blueF())


def pixels(state, ink, size=16):
    img = tray.picture(state, ink).pixmap(size, size).toImage()
    assert img.width() == size
    return [img.pixelColor(x, y) for y in range(size) for x in range(size)]


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("ink, bar, contrast", [
    ("light", DARK, 7), ("dark", LIGHT, 7), ("color", DARK, 3), ("color", LIGHT, 2)])
def test_it_can_be_seen_on_a_dark_and_on_a_light_bar(state, ink, bar, contrast):
    seen = 0
    for c in pixels(state, ink):
        if c.alpha() > 128:
            low, high = sorted((brightness(c), bar))
            seen += (high + 0.05) / (low + 0.05) >= contrast
    assert seen >= 30


@pytest.mark.parametrize("ink", ["light", "dark", "color"])
def test_every_state_looks_different_at_the_smallest_size(ink):
    images = [[c.rgba() for c in pixels(s, ink)] for s in STATES]
    assert all(a != b for i, a in enumerate(images) for b in images[i + 1:])


@pytest.mark.parametrize("size", rules.SIZES)
def test_no_size_is_blurred(size):
    """100 to 200 % scaling: every size has the same few colours as the smallest one."""
    def colors(n):
        return {c.rgba() for c in pixels("running", "light", n) if c.alpha()}
    assert colors(size) <= colors(16)
