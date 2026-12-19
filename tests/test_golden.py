"""Reference images: the widget must look the same as tests/golden/*.png.

Renders the real widget with a pinned date, fixed tasks and animations off,
and compares it with the saved picture, pixel by pixel, with a small tolerance
for font rendering differences between Ubuntu releases.

Changed the look on purpose? Regenerate the pictures, look at them, and put a
before/after in the pull request:

    DAY_WIDGET_UPDATE_GOLDEN=1 xvfb-run -a python3 -m pytest -q tests/test_golden.py
"""
import json
import os
import shutil
import subprocess
import sys

import pytest

from test_ui_smoke import APP, has_gtk, needs_display

GOLDEN = os.path.join(os.path.dirname(__file__), "golden")
UPDATE = os.environ.get("DAY_WIDGET_UPDATE_GOLDEN") == "1"
TODAY = "2026-12-16"
CHANNEL_TOLERANCE = 8          # a channel this close counts as the same
MAX_DIFFERENT = 0.005          # share of pixels allowed to differ
# The reference images are made on this system. Other releases ship another GTK
# and other font files, which lay text out a few pixels differently (Ubuntu
# 22.04 makes every view shorter), so no tolerance can compare them fairly.
REFERENCE_OS = ("ubuntu", "24.04")


def has_ubuntu_mono():
    if not shutil.which("fc-list"):
        return False
    out = subprocess.run(["fc-list", "Ubuntu Mono", "family"],
                         capture_output=True, text=True).stdout
    return "Ubuntu Mono" in out


def os_release():
    """(ID, VERSION_ID) from /etc/os-release, e.g. ("ubuntu", "24.04")."""
    info = {}
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                key, _, value = line.strip().partition("=")
                info[key] = value.strip('"')
    except OSError:
        pass
    return info.get("ID", ""), info.get("VERSION_ID", "")


pytestmark = [
    needs_display,
    pytest.mark.skipif(not has_gtk(), reason="python3-gi / gi-cairo not installed"),
    pytest.mark.skipif(not has_ubuntu_mono(),
                       reason='the "Ubuntu Mono" font is missing (apt install fonts-ubuntu): '
                              "text would render differently from the reference images"),
    pytest.mark.skipif(os_release() != REFERENCE_OS,          # also for updating them
                       reason="reference images are made on Ubuntu %s; this is %s %s "
                              "(other GTK and font versions lay text out differently)"
                              % (REFERENCE_OS[1], *os_release())),
]


def task(tid, title, prio, done=False, **extra):
    return {"id": tid, "title": title, "prio": prio, "done": done, **extra}


# Today is TODAY. Yesterday left one task open; it is carried into today.
DATA = {
    "days": {
        "2026-12-10": [task("d1", "Book the train tickets", 1, True),
                       task("d2", "Clean the oven", 3, True)],
        "2026-12-12": [task("c1", "Write the quarterly report", 1, True),
                       task("c2", "Buy a birthday present", 2, True),
                       task("c3", "Sort old photos", 3, False)],
        "2026-12-14": [task("b1", "Read two chapters", 2, True),
                       task("b2", "Reply to Sam", 2, True)],
        "2026-12-15": [task("a1", "Pay the electricity bill", 1, False),
                       task("a2", "Water the plants", 3, True)],
        TODAY: [task("t1", "Ship the release notes", 1),
                task("t2", "Morning run", 2, True),
                task("t3", "Call the dentist", 2),
                task("t4", "Fix the bike light", 3)],
    },
    "settings": {"anim": False, "tz": "UTC", "size": "m", "pixel": 3},
}


def render(tmp_path, theme, view):
    data_file = tmp_path / "data.json"
    data_file.write_text(json.dumps(DATA), encoding="utf-8")
    out = tmp_path / f"{theme}-{view}.png"
    env = {k: v for k, v in os.environ.items() if not k.startswith("DAY_WIDGET_")}
    env.update(DAY_WIDGET_DATA=str(data_file), DAY_WIDGET_THEME=theme, DAY_WIDGET_TODAY=TODAY)
    subprocess.run([sys.executable, APP, "--snapshot", str(out), view],
                   check=True, timeout=30, env=env, capture_output=True)
    return out


def pixels(path):
    import cairo
    surf = cairo.ImageSurface.create_from_png(str(path))
    surf.flush()
    w, h, stride = surf.get_width(), surf.get_height(), surf.get_stride()
    rows = bytes(surf.get_data())
    return w, h, b"".join(rows[y * stride:y * stride + 4 * w] for y in range(h))


def count_different(a, b, tol=CHANNEL_TOLERANCE):
    if a == b:
        return 0
    n = 0
    for i in range(0, len(a), 4):
        if (abs(a[i] - b[i]) > tol or abs(a[i + 1] - b[i + 1]) > tol
                or abs(a[i + 2] - b[i + 2]) > tol or abs(a[i + 3] - b[i + 3]) > tol):
            n += 1
    return n


@pytest.mark.parametrize("view", ["today", "history", "settings"])
@pytest.mark.parametrize("theme", ["desert", "nightshift"])
def test_looks_like_the_golden_image(tmp_path, theme, view):
    actual = render(tmp_path, theme, view)
    golden = os.path.join(GOLDEN, f"{theme}-{view}.png")
    if UPDATE:
        os.makedirs(GOLDEN, exist_ok=True)
        shutil.copyfile(actual, golden)
        return
    assert os.path.exists(golden), (
        f"no reference image {golden}; create it with DAY_WIDGET_UPDATE_GOLDEN=1")
    gw, gh, gpx = pixels(golden)
    aw, ah, apx = pixels(actual)
    where = f"\n  expected: {golden}\n  actual:   {actual}"
    assert (aw, ah) == (gw, gh), f"size changed: {aw}×{ah}, expected {gw}×{gh}{where}"
    diff = count_different(gpx, apx)
    assert diff <= MAX_DIFFERENT * gw * gh, (
        f"{diff} of {gw * gh} pixels differ ({100 * diff / (gw * gh):.2f}%, "
        f"allowed {100 * MAX_DIFFERENT:.1f}%){where}")


@pytest.mark.parametrize("theme", ["desert", "nightshift"])
def test_rendering_is_deterministic(tmp_path, theme):
    """The same input twice gives the very same picture, byte for byte."""
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    assert pixels(render(first, theme, "today")) == pixels(render(second, theme, "today"))
