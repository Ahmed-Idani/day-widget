"""Starts the real GTK widget and renders it to a PNG.

Needs a display (use `xvfb-run` on CI) and the system GTK bindings;
skipped otherwise.
"""
import json
import shutil
import os
import struct
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
APP = os.path.join(ROOT, "day_widget.py")

needs_display = pytest.mark.skipif(
    not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")),
    reason="no display")


def has_gtk():
    try:
        subprocess.run([sys.executable, "-c",
                        "import gi; gi.require_version('Gtk','3.0'); "
                        "from gi.repository import Gtk; import cairo"],
                       check=True, capture_output=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


pytestmark = [needs_display,
              pytest.mark.skipif(not has_gtk(), reason="python3-gi / gi-cairo not installed")]


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", head[16:24])


def snapshot(tmp_path, data, view, theme="desert", event=None):
    data_file = tmp_path / "data.json"
    data_file.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / f"{view}.png"
    env = dict(os.environ, DAY_WIDGET_DATA=str(data_file), DAY_WIDGET_THEME=theme)
    if event:
        env["DAY_WIDGET_EVENT"] = event
    subprocess.run([sys.executable, APP, "--snapshot", str(out), view],
                   check=True, timeout=30, env=env, capture_output=True)
    return out


@pytest.mark.parametrize("theme", ["desert", "nightshift"])
@pytest.mark.parametrize("view", ["today", "history", "settings"])
@pytest.mark.parametrize("data", [
    {"days": {}},
    {"days": {"2020-01-01": [{"id": "a", "title": "old & <b>markup</b> ünïcode 🫀",
                              "prio": 1, "done": False}]}},
    {"days": {"2020-01-01": [{"id": str(i), "title": "x" * 400, "prio": i % 3 + 1,
                              "done": i % 2 == 0} for i in range(60)]}},
], ids=["empty", "markup-and-carry-over", "sixty-long-tasks"])
def test_widget_renders(tmp_path, data, view, theme):
    out = snapshot(tmp_path, data, view, theme)
    w, h = png_size(out)
    assert 300 < w < 600            # long titles must ellipsize, not stretch the card
    assert 150 < h < 1000           # long lists scroll instead of growing forever


def test_broken_data_file_still_opens(tmp_path):
    data_file = tmp_path / "data.json"
    data_file.write_text("{oops", encoding="utf-8")
    out = tmp_path / "x.png"
    env = dict(os.environ, DAY_WIDGET_DATA=str(data_file))
    subprocess.run([sys.executable, APP, "--snapshot", str(out), "today"],
                   check=True, timeout=30, env=env, capture_output=True)
    assert out.exists()
    assert any(p.name.startswith("data.json.broken-") for p in tmp_path.iterdir())


@pytest.mark.parametrize("theme", ["desert", "nightshift"])
@pytest.mark.parametrize("event", ["worm", "done"])
def test_scene_animations_render(tmp_path, event, theme):
    data = {"days": {}}
    out = snapshot(tmp_path, data, "today", theme, event)
    assert png_size(out)[0] > 300


@pytest.mark.parametrize("gone", ["frosted", "midnight"])
@pytest.mark.parametrize("view", ["today", "history", "settings"])
def test_saved_removed_theme_still_opens(tmp_path, gone, view):
    """A data.json saved while Frosted or Midnight existed must keep working."""
    data_file = tmp_path / "data.json"
    data_file.write_text(json.dumps({"days": {}, "settings": {"theme": gone}}), encoding="utf-8")
    out = tmp_path / "x.png"
    env = {k: v for k, v in os.environ.items() if k != "DAY_WIDGET_THEME"}
    env["DAY_WIDGET_DATA"] = str(data_file)
    subprocess.run([sys.executable, APP, "--snapshot", str(out), view],
                   check=True, timeout=30, env=env, capture_output=True)
    assert png_size(out)[0] > 300
    assert json.loads(data_file.read_text())["settings"]["theme"] == gone   # not rewritten


def test_unknown_theme_falls_back(tmp_path):
    out = snapshot(tmp_path, {"days": {}, "theme": "nope"}, "today", "nope")
    assert out.exists()


@pytest.mark.parametrize("size, lo, hi", [("s", 290, 400), ("m", 330, 440), ("l", 380, 500)])
@pytest.mark.parametrize("px", ["2", "4"])
def test_sizes_and_pixels(tmp_path, monkeypatch, size, lo, hi, px):
    monkeypatch.setenv("DAY_WIDGET_SIZE", size)
    monkeypatch.setenv("DAY_WIDGET_PIXEL", px)
    out = snapshot(tmp_path, {"days": {}}, "today", "desert")
    w, _h = png_size(out)
    assert lo + 80 <= w <= hi + 80            # snapshot adds a 40 px margin each side


def test_settings_file_from_the_future_still_opens(tmp_path):
    data = {"days": {}, "settings": {"theme": "neon", "size": "xxl", "anim": "maybe",
                                     "pixel": 9, "tz": "Moon/Base"}}
    out = snapshot(tmp_path, data, "settings", "neon")
    assert out.exists()


@pytest.mark.skipif(not shutil.which("xdotool") or not os.environ.get("DISPLAY"),
                    reason="needs xdotool and an X display")
@pytest.mark.parametrize("theme", ["desert", "nightshift"])
def test_no_hover_flicker_anywhere_on_a_row(tmp_path, theme):
    """Resting the mouse on any part of a task must not loop enter/leave events
    (that made the cursor twitch: the × appeared/disappeared under it)."""
    probe = os.path.join(os.path.dirname(__file__), "hover_probe.py")
    out = subprocess.run([sys.executable, probe, str(tmp_path / "d.json"), theme],
                         check=True, timeout=60, capture_output=True, text=True,
                         env=dict(os.environ, DAY_WIDGET_DATA=str(tmp_path / "d.json")))
    assert int(out.stdout.strip().splitlines()[-1]) <= 2


TIMER_PROBE = """
import json, sys
sys.path.insert(0, sys.argv[1])
json.dump({"days": {}, "settings": {"theme": sys.argv[3], "anim": sys.argv[4] == "on"}},
          open(sys.argv[2], "w"))
import day_widget as w
from gi.repository import GLib
app = w.DayApp(unique=False)

def go(_a):
    app.do_activate()
    win = app.win
    def check():
        win.store.add("Something", 2)
        win.refresh()
        win._task_done()                     # an event must not start a timer either
        active = [n for n, s in win.scenes.items() if s.active]
        print(win.frames._source is not None, ",".join(active) or "-")
        app.quit()
        return False
    GLib.timeout_add(300, check)
app.connect("activate", go)
app.run([sys.argv[0]])
"""


@pytest.mark.parametrize("theme", ["desert", "nightshift"])
@pytest.mark.parametrize("anim", ["on", "off"])
def test_animations_off_runs_no_scene_timer(tmp_path, theme, anim):
    data = tmp_path / "d.json"
    out = subprocess.run([sys.executable, "-c", TIMER_PROBE, ROOT, str(data), theme, anim],
                         check=True, timeout=30, capture_output=True, text=True,
                         env=dict(os.environ, DAY_WIDGET_DATA=str(data)))
    timer, active = out.stdout.split()
    if anim == "on":
        assert (timer, active) == ("True", theme)       # only the shown scene runs
    else:
        assert (timer, active) == ("False", "-")
