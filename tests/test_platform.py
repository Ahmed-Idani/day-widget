"""Tests for src/parasang/system/platform.py: per-OS facts (no UI, no display)."""
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from parasang.system.platform import Login, bar_is_light, data_path  # noqa: E402


def test_linux_keeps_the_path_every_install_has_used():
    assert data_path(env={}, system="linux", home="/home/ana") == \
        "/home/ana/.local/share/day-widget/data.json"
    # even with XDG_DATA_HOME set: moving the file would make tasks seem lost
    assert data_path(env={"XDG_DATA_HOME": "/x"}, system="linux", home="/home/ana") == \
        "/home/ana/.local/share/day-widget/data.json"


def test_windows():
    assert data_path(env={"APPDATA": r"C:\Users\ana\AppData\Roaming"}, system="win32") == \
        r"C:\Users\ana\AppData\Roaming\day-widget\data.json"
    # no APPDATA (unusual): the same folder, found from the home folder
    assert data_path(env={}, system="win32", home=r"C:\Users\ana") == \
        r"C:\Users\ana\AppData\Roaming\day-widget\data.json"


def test_macos():
    assert data_path(env={}, system="darwin", home="/Users/ana") == \
        "/Users/ana/Library/Application Support/day-widget/data.json"


@pytest.mark.parametrize("system", ["linux", "win32", "darwin"])
def test_day_widget_data_wins_everywhere(system):
    assert data_path(env={"DAY_WIDGET_DATA": "/tmp/x.json"}, system=system) == "/tmp/x.json"


@pytest.mark.parametrize("system", ["linux", "win32", "darwin"])
def test_an_empty_day_widget_data_is_ignored(system):
    assert data_path(env={"DAY_WIDGET_DATA": ""}, system=system, home="/h").endswith("data.json")


def test_the_real_environment():
    assert data_path().endswith("data.json")


def test_the_bar_on_linux():
    for desktop in ("ubuntu:GNOME", "GNOME", "GNOME-Classic:GNOME"):
        assert bar_is_light("linux", {"XDG_CURRENT_DESKTOP": desktop}, light=True) is False
    for light in (True, False, None):
        assert bar_is_light("linux", {"XDG_CURRENT_DESKTOP": "KDE"}, light) is light
        assert bar_is_light("linux", {}, light) is light


@pytest.mark.parametrize("value, light", [(1, True), (0, False), (None, False)])
def test_the_taskbar_on_windows(monkeypatch, value, light):
    """It has a switch of its own; what windows look like does not count."""
    asked = []

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    def query(_key, name):
        asked.append(name)
        if value is None:
            raise FileNotFoundError(name)
        return value, 4
    monkeypatch.setitem(sys.modules, "winreg", types.SimpleNamespace(
        HKEY_CURRENT_USER=1, OpenKey=lambda root, path: Key(), QueryValueEx=query))
    assert bar_is_light("win32", {}, light=not light) is light
    assert asked == ["SystemUsesLightTheme"]


# ── start at login ──

@pytest.fixture
def home(tmp_path):
    (tmp_path / ".local/bin").mkdir(parents=True)
    (tmp_path / ".local/bin/day-widget").write_text("#!/bin/sh\n")
    return tmp_path


def login(home, **env):
    return Login(env=env, system="linux", home=str(home))


@pytest.mark.skipif(sys.platform == "win32", reason="the file of Linux desktops; Windows: test_windows.py")
def test_start_at_login_on_and_off(home):
    here = login(home)
    assert here.on is False
    here.set(True)
    path = home / ".config/autostart/io.github.ahmed_idani.DayWidget.desktop"
    assert here.on is True and "Name=Parasang\n" in path.read_text()
    assert f"Exec={home}/.local/bin/day-widget\n" in path.read_text()
    here.set(False)
    assert login(home).on is False and "Hidden=true" in path.read_text()
    here.set(True)
    assert here.on is True and "Hidden" not in path.read_text()


def test_the_installers_file_keeps_its_lines(home):
    path = home / ".config/autostart/io.github.ahmed_idani.DayWidget.desktop"
    path.parent.mkdir(parents=True)
    path.write_text("[Desktop Entry]\nExec=other\nX-GNOME-Autostart-enabled=false\n")
    here = login(home)
    assert here.on is False
    here.set(True)
    assert here.on is True and path.read_text() == "[Desktop Entry]\nExec=other\n"


def test_no_switch_where_it_can_not_work(home, tmp_path):
    assert login(home, DAY_WIDGET_DATA="/tmp/x.json").on is None
    assert Login(env={}, system="win32", home=str(home)).on is None
    assert Login(env={}, system="linux", home=str(tmp_path / "other")).on is None
