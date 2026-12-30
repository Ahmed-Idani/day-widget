"""Sounds, being away, the look and the pictures that come from others. No screen."""
import array
import hashlib
import importlib.util
import os
import sys
import wave

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
GOOGLE = ["64cbfc1f786e", "38949b075b40", "1c8c1b947274"]
from parasang.system import updates  # noqa: E402
from parasang.system import sound  # noqa: E402
from parasang.timer import idle  # noqa: E402
from parasang.art.look import SIZES, look_of  # noqa: E402
from parasang.timer.store import DEFAULT_SETTINGS  # noqa: E402


# ── away ──

def test_the_answer_is_used_for_a_while():
    now, asked = [0.0], []

    def source():
        asked.append(now[0])
        return 5 + now[0]
    who = idle.Idle(source, clock=lambda: now[0])
    assert who.seconds() == 5
    now[0] = 9
    assert who.seconds() == 5 and len(asked) == 1
    now[0] = 10
    assert who.seconds() == 15 and len(asked) == 2


@pytest.mark.parametrize("answer", [None, -1, "x"])
def test_no_answer_is_nobody_away(answer):
    assert idle.Idle(lambda: answer).seconds() == 0
    assert idle.Idle(None).seconds() == 0


def test_a_source_that_fails():
    def source():
        raise OSError("gone")
    assert idle.Idle(source).seconds() == 0


def test_which_source():
    def gnome():
        return 1
    assert idle.source(gnome, "linux") is gnome
    assert idle.source(gnome, "darwin") is None
    assert idle.x11({"DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"}) is None and idle.x11({}) is None


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs an X server")
def test_a_real_x_server():
    ask = idle.x11({"DISPLAY": os.environ["DISPLAY"]})
    if ask is None:
        pytest.skip("this X server has no screen saver extension")
    assert 0 <= ask() < 3600


# ── sounds ──

def samples(path):
    with wave.open(path) as f:
        assert (f.getnchannels(), f.getsampwidth(), f.getframerate()) == (1, 2, 22050)
        return array.array("h", f.readframes(f.getnframes()))


@pytest.mark.parametrize("name", sound.NAMES)
def test_a_sound_is_short_quiet_and_ours(name):
    spec = importlib.util.spec_from_file_location("make", os.path.join(sound.FOLDER, "make.py"))
    make = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(make)
    data = samples(os.path.join(sound.FOLDER, f"{name}.wav"))
    assert 1 < len(data) / 22050 < 3 and max(map(abs, data)) < 0.25 * 32767 and abs(data[-1]) < 50
    again = make.sound(make.SOUNDS[name])
    assert all(abs(a - b * 32767) <= 2 for a, b in zip(data, again))


@pytest.mark.skipif(sys.platform != "linux", reason="Linux")
def test_playing(monkeypatch):
    started = []
    monkeypatch.setattr(sound, "player", lambda: ("paplay",))
    assert sound.play("done", start=lambda command, **_k: started.append(command))
    assert started == [["paplay", os.path.join(sound.FOLDER, "done.wav")]]
    assert not sound.play("../make", start=None)
    monkeypatch.setattr(sound, "player", lambda: None)
    assert not sound.play("done", start=None)


def test_the_first_player_there_is():
    assert sound.player("linux", find=lambda name: name == "aplay") == ("aplay", "-q")
    assert sound.player("linux", find=lambda name: None) is None


# ── the look ──

def test_the_look():
    look = look_of(DEFAULT_SETTINGS)
    assert (look.key, look.size, look.anim) == ("desert", SIZES["m"], True)
    assert look_of({"theme": "x", "size": 5}).key == "desert"


# ── what gets installed ──

def test_pictures_and_sounds_are_installed():
    files = set(updates.app_files(ROOT))
    assert {f"assets/sounds/{n}.wav" for n in sound.NAMES} <= files
    assert {f"assets/google/google-{n}x.png" for n in (1, 2, 4)} <= files


def test_the_google_button_is_googles_own_file():
    """Their rules: not redrawn, not recoloured. From signin-assets.zip: dark, square."""
    def print_of(n):
        with open(os.path.join(ROOT, "assets", "google", f"google-{n}x.png"), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:12]
    assert [print_of(n) for n in (1, 2, 4)] == GOOGLE
