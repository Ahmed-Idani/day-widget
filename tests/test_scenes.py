"""Tests for the scenes and the interface a UI drives them through (no GTK, no display)."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
import themes  # noqa: E402
from look import look_from_settings  # noqa: E402
from scenes import DRAW_CALLS, SCENES  # noqa: E402
import desert  # noqa: E402
import nightshift  # noqa: E402


class Host:
    """A UI stand-in: fixed card size, a clock the test moves by hand."""

    def __init__(self, theme, px=3, anim=True, size=(330, 420), t=1000.0):
        self.look_ = look_from_settings({"theme": theme, "pixel": px, "anim": anim})
        self.size_, self.t = size, t

    def look(self):
        return self.look_

    def size(self):
        return self.size_

    def horizon(self):
        return self.look_.theme["gap"](self.look_.px) + 80

    def ring_center(self):
        return self.size_[0] - 50, 50

    def now(self):
        return self.t


class OnlyDrawCalls:
    """A drawing context with nothing but scenes.DRAW_CALLS: anything else fails.

    The Qt UI will draw scenes through a QPainter adapter with these same calls,
    so a scene that needs another one must add it there too (and here)."""

    def __init__(self):
        self.calls = []
        self.depth = 0

    def __getattr__(self, name):
        raise AssertionError(f"scenes may not call cr.{name}(); allowed: {DRAW_CALLS}")

    def _record(self, name, *args):
        assert all(isinstance(a, (int, float)) for a in args), (name, args)
        self.calls.append(name)

    def rectangle(self, x, y, w, h):
        self._record("rectangle", x, y, w, h)

    def fill(self):
        self._record("fill")

    def set_source_rgb(self, r, g, b):
        self._record("set_source_rgb", r, g, b)

    def set_source_rgba(self, r, g, b, a):
        self._record("set_source_rgba", r, g, b, a)

    def save(self):
        self.depth += 1
        self._record("save")

    def restore(self):
        assert self.depth > 0, "restore() without save()"
        self.depth -= 1
        self._record("restore")

    def paint(self):
        self._record("paint")

    def clip(self):
        self._record("clip")


def test_the_fake_context_has_exactly_the_allowed_calls():
    own = {n for n in vars(OnlyDrawCalls) if not n.startswith("_")}
    assert own == set(DRAW_CALLS)


@pytest.mark.parametrize("key", list(themes.THEMES))
def test_every_theme_has_a_scene(key):
    assert themes.THEMES[key]["scene"] in SCENES


# Things that can be on screen at once: (name, what to do to the scene first)
STATES = [
    ("idle", lambda sc, h: None),
    ("some done", lambda sc, h: setattr(sc, "progress", (2, 5))),
    ("all done", lambda sc, h: setattr(sc, "progress", (5, 5))),
    ("many tasks", lambda sc, h: setattr(sc, "progress", (3, 60))),
    ("arrive", lambda sc, h: sc.arrive()),
    ("task done", lambda sc, h: sc.task_done()),
    ("day done", lambda sc, h: (setattr(sc, "progress", (4, 4)), sc.day_done())),
]


@pytest.mark.parametrize("anim", [True, False])
@pytest.mark.parametrize("px", [2, 3, 4])
@pytest.mark.parametrize("state", [s[0] for s in STATES])
@pytest.mark.parametrize("name", list(SCENES))
def test_scenes_draw_only_through_the_allowed_calls(name, state, px, anim):
    theme = next(k for k, t in themes.THEMES.items() if t["scene"] == name)
    host = Host(theme, px=px, anim=anim)
    scene = SCENES[name](host)
    scene.start()
    dict(STATES)[state](scene, host)
    for step in range(0, 40):                  # through the whole event, frame by frame
        host.t += 0.1
        scene.tick()
        if step % 4 == 0:
            cr = OnlyDrawCalls()
            scene.draw(cr)
            assert cr.depth == 0, "save() without restore()"
            assert "fill" in cr.calls and "paint" in cr.calls


@pytest.mark.parametrize("name", list(SCENES))
def test_a_stopped_scene_wants_no_frames(name):
    scene = SCENES[name](Host("desert"))
    assert scene.interval() is None             # made, never started
    scene.start()
    assert isinstance(scene.interval(), int) and scene.interval() > 0
    scene.task_done()
    scene.stop()
    assert scene.interval() is None


@pytest.mark.parametrize("name", list(SCENES))
def test_idle_frames_are_slow(name):
    """Idle CPU stays near zero: a few frames a second while nothing happens."""
    host = Host("desert")
    scene = SCENES[name](host)
    scene.start()
    assert scene.interval() >= 250


@pytest.mark.parametrize("name", list(SCENES))
def test_a_scene_nobody_looks_at_rests(name):
    """Behind other windows the widget costs nothing: after a minute no timer runs."""
    host = Host("desert")
    scene = SCENES[name](host)
    scene.progress = (1, 3)
    scene.start()
    host.t += 59
    scene.tick()
    assert scene.interval() is not None
    host.t += 2
    scene.tick()
    assert scene.interval() is None
    scene.noticed()                              # the pointer comes over the card
    assert scene.interval() is not None
    host.t += 61
    scene.tick()
    scene.task_done()                            # so does finishing a task
    assert scene.interval() < 50


def test_desert_frames_speed_up_for_the_worm_and_slow_down_after():
    host = Host("desert")
    scene = SCENES["desert"](host)
    scene.start()
    assert scene.interval() == desert.IDLE_MS
    scene.task_done()
    assert scene.interval() == desert.BUSY_MS
    for _ in range(30):
        host.t += 0.1
        assert scene.tick() is True              # the sand always drifts
    assert scene.worm is None and scene.interval() == desert.IDLE_MS


def test_robot_frames_speed_up_while_cheering_and_slow_down_after():
    host = Host("nightshift")
    scene = SCENES["nightshift"](host)
    scene.progress = (1, 3)
    scene.start()
    assert scene.interval() == nightshift.IDLE_MS
    scene.task_done()
    assert scene.interval() == nightshift.BUSY_MS
    host.t += 0.5
    assert scene.tick() is True                  # cheering: every frame is new
    host.t += nightshift.CHEER_S
    scene.tick()                                 # done cheering: back to idle
    assert scene.interval() == nightshift.IDLE_MS


def test_robot_only_redraws_when_the_picture_changes():
    host = Host("nightshift")
    scene = SCENES["nightshift"](host)
    scene.progress = (1, 3)
    scene.start()
    scene.draw(OnlyDrawCalls())
    assert scene.tick() is False                 # same instant: nothing new to show


def test_robot_events_while_stopped_do_not_ask_for_fast_frames():
    scene = SCENES["nightshift"](Host("nightshift"))
    scene.task_done()
    scene.day_done()
    assert scene.interval() is None


def test_scenes_need_no_gtk_and_no_glib():
    """Scenes are shared with the Qt UI: importing them must not pull in gi."""
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import scenes, look; "
            "print('gi' in sys.modules)")
    out = subprocess.run([sys.executable, "-c", code, ROOT],
                         check=True, capture_output=True, text=True).stdout
    assert out.strip() == "False"
