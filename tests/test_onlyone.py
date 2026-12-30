"""Two Parasangs must never use one data file at a time (src/parasang/system/onlyone.py). No display."""
import os
import subprocess
import sys
import time

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
from parasang.system import onlyone  # noqa: E402

pytest.importorskip("fcntl")
pytestmark = pytest.mark.skipif(not os.path.exists("/proc/self/cmdline"), reason="needs /proc")

HOLDER = """import sys, time
sys.path.insert(0, {root!r})
from parasang.system import onlyone
print(onlyone.take({data!r}), flush=True)
time.sleep(60)
"""


@pytest.fixture
def holder(tmp_path):
    """Starts a program called `name` that holds the lock on tmp_path/data.json."""
    started = []

    def start(name):
        script = tmp_path / name
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text(HOLDER.format(root=os.path.join(ROOT, "src"), data=str(tmp_path / "data.json")))
        p = subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE, text=True)
        started.append(p)
        assert p.stdout.readline().strip() == "True"
        return p
    yield start
    for p in started:
        p.kill()
        p.wait()
        p.stdout.close()


@pytest.fixture(autouse=True)
def let_go():
    yield
    while onlyone._held:
        os.close(onlyone._held.popitem()[1])


def test_the_last_one_opened_wins(tmp_path, holder):
    first = holder("src/parasang/__main__.py")
    assert onlyone.take(str(tmp_path / "data.json"))
    assert first.wait(5) == -15                 # it was asked to close, and is gone
    assert (tmp_path / "data.json.lock").read_text() == str(os.getpid())


def test_a_program_that_is_not_ours_is_never_closed(tmp_path, holder):
    other = holder("editor.py")
    assert not onlyone.take(str(tmp_path / "data.json"), wait=0.3)
    assert other.poll() is None


def test_a_crash_leaves_no_lock_behind(tmp_path, holder):
    p = holder("src/parasang/__main__.py")
    p.kill()
    p.wait()
    began = time.monotonic()
    assert onlyone.take(str(tmp_path / "data.json"))
    assert time.monotonic() - began < 1


def test_other_data_files_are_left_alone(tmp_path, holder):
    p = holder("src/parasang/__main__.py")
    assert onlyone.take(str(tmp_path / "other.json"))
    assert p.poll() is None


def test_taking_it_twice_is_fine(tmp_path):
    assert onlyone.take(str(tmp_path / "data.json"))
    assert onlyone.take(str(tmp_path / "data.json"), wait=0)


def test_only_this_user_can_read_the_lock_file(tmp_path):
    onlyone.take(str(tmp_path / "data.json"))
    assert os.stat(tmp_path / "data.json.lock").st_mode & 0o077 == 0


def test_a_folder_without_locks_does_not_stop_day(tmp_path):
    (tmp_path / "file").write_text("")
    assert onlyone.take(str(tmp_path / "file" / "data.json"))       # no folder can be made there


def test_it_never_asks_itself_or_nobody_to_close():
    assert not onlyone.ask_to_close(os.getpid())
    assert not onlyone.ask_to_close(2 ** 30)
