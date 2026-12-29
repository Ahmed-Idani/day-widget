"""Tests for day/platform.py: per-OS facts (no UI, no display)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from day.platform import data_path  # noqa: E402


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
