"""Installing, going back, removing: install.sh, src/parasang/system/install.py and start.sh, for real.

Everything happens in a temporary home with pretend versions: the real files of
this repository, but a __main__.py that only writes down that it was started.
Nothing reaches the network, a screen, or the real installation.
tests/clean_system.sh does the same with the real program on fresh systems.
"""
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import zipfile

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
from parasang.system import updates  # noqa: E402
from parasang.system import install  # noqa: E402

pytestmark = [
    pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the installer is for Linux"),
    pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="it refuses to run as root")]

APP_ID = "io.github.ahmed_idani.Parasang"
REQS = "PySide6_Essentials==1.0 --hash=sha256:%s\n" % ("0" * 64)
OLD_DATA = '{"days": {"2026-12-29": [{"id": "a", "title": "keep me", "done": true}]}}'

# What every pretend version does. MODE is a line in the same file.
PRETEND = '''
import os, sys, time
sys.path[0] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from parasang import __version__
home, args = os.environ["HOME"], sys.argv[1:]
def log(text):
    with open(os.path.join(home, "log"), "a") as f:
        f.write(f"{__version__} {text}\\n")
if args[:1] == ["--install"]:
    from parasang.system import install
    sys.exit(install.main(args[1:]))
if args[:1] == ["--snapshot"]:
    data = os.environ["PARASANG_DATA"]
    assert "keep me" in open(data).read() and home not in data
    open(data, "w").write("only a copy")
    if MODE == "bad":
        sys.exit("it does not draw")
    open(args[1], "w").write("a picture")
    sys.exit(0)
log("started")
if MODE == "crash":
    raise RuntimeError("oops")
if MODE == "hang":
    os.kill(os.getpid(), 15)          # nobody can use it, and logs out
if MODE == "stay":
    import signal
    signal.signal(signal.SIGTERM, lambda *_: (log("closed"), os._exit(0)))
    time.sleep(60)
'''


def release(folder, version, mode="good", reqs=REQS):
    """A release with this version number."""
    names = ["MANIFEST.txt", "start.sh", "install.sh", "assets/logo/icon.svg"]
    names += [f"src/parasang/system/{n}.py" for n in ("__init__", "updates", "install", "former", "platform", "windows")]
    for name in names:
        os.makedirs(os.path.dirname(os.path.join(folder, name)), exist_ok=True)
        shutil.copy(os.path.join(ROOT, name), os.path.join(folder, name))
    for name, text in (("requirements.txt", reqs), (updates.MAIN, f'MODE = "{mode}"\n{PRETEND}'),
                       (updates.VERSION_FILE, f'NAME = "Parasang"\n__version__ = "{version}"\n')):
        with open(os.path.join(folder, name), "w") as f:
            f.write(text)
    return folder


class Home:
    """A person's home folder, and what can be done there."""

    def __init__(self, path):
        self.path = path
        self.root = path / ".local" / "share" / "parasang"
        self.data = self.root / "data.json"
        self.start = path / ".local" / "bin" / "parasang"
        self.menu = path / ".local" / "share" / "applications" / f"{APP_ID}.desktop"
        self.day = self.root.with_name("day-widget")
        self.login = path / ".config" / "autostart" / f"{APP_ID}.desktop"
        self.tools = path / "tools"
        os.makedirs(self.tools)
        for tool in ("sudo", "curl", "notify-send", "ldd", "sleep", "update-desktop-database",
                     "gtk-update-icon-cache"):
            self.tool(tool, "exit 0" if tool != "curl" else "exit 1")
        self.env = {"HOME": str(path), "PATH": f"{self.tools}:/usr/bin:/bin", "LANG": "C.UTF-8"}
        self.env.update({k: v for k, v in os.environ.items() if k.startswith("COVERAGE_")})

    def tool(self, name, script):
        (self.tools / name).write_text("#!/bin/sh\n" + script + "\n")
        os.chmod(self.tools / name, 0o755)

    def with_version(self, version="0.9.0", mode="good"):
        """An earlier Parasang, with a history."""
        release(self.root / "app", version, mode)
        self.data.write_text(OLD_DATA)
        (self.root / "time.json").write_text('{"entries": []}')
        (self.root / "account.json").write_text('{"token": "secret"}')
        (self.root / "data-before-cleanup.json").write_text("mine")
        (self.root / "data.json.broken-20261201-101010").write_text("{oops")
        (self.root / "my-notes.txt").write_text("not ours")
        for path in (self.start, self.menu, self.login):
            os.makedirs(path.parent, exist_ok=True)
        self.start.write_text(f'#!/bin/sh\nexec /usr/bin/env python3 "{self.root}/app/{updates.MAIN}" "$@"\n')
        os.chmod(self.start, 0o755)
        entry = f"[Desktop Entry]\nType=Application\nName=Before\nComment=Old\nExec={self.start}\n"
        self.menu.write_text(entry)
        self.login.write_text(entry + "X-GNOME-Autostart-enabled=true\n")
        return self

    def with_day(self):
        """Day 0.4.1, open, with its preview and a history."""
        os.makedirs(self.day / "app" / "day")
        (self.day / "app" / "day_widget.py").write_text(
            'import os, signal, sys, time\n'
            'def close(*_):\n'
            f'    open({str(self.day / "time.json")!r}, "w").write("saved when it was closed")\n'
            '    os._exit(0)\n'
            'signal.signal(signal.SIGTERM, close)\nprint("open", flush=True)\ntime.sleep(60)\n')
        for name, text in (("data.json", OLD_DATA), ("time.json", "from before"), ("account.json", "secret"),
                           ("data.json.broken-1", "{oops"), ("data.json.lock", "1"), ("last-check", "{}"),
                           ("libs/x/a", ""), ("venv/bin/python", ""), ("backup/before-0.4.1/data.json", "older")):
            (self.day / name).parent.mkdir(parents=True, exist_ok=True)
            (self.day / name).write_text(text)
        os.chmod(self.day / "account.json", 0o600)
        self.of_day = [self.start.with_name("day-widget"),
                       *(folder / f"io.github.ahmed_idani.DayWidget{more}.desktop" for folder, more in (
                           (self.menu.parent, ""), (self.menu.parent, ".New"), (self.login.parent, "")))]
        for path in self.of_day:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Name=Day")
        return self

    def with_libraries(self, reqs=REQS):
        """PySide6 is there already, so nothing is downloaded."""
        name = hashlib.sha256("\n".join(" ".join(line.split()) for line in reqs.splitlines())
                              .encode()).hexdigest()[:12]
        os.makedirs(self.root / "libs" / name / "PySide6", exist_ok=True)
        return self

    def run(self, *command, **env):
        return subprocess.run([str(c) for c in command], env={**self.env, **env}, cwd=self.path,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120,
                              start_new_session=True)         # no /dev/tty: nobody can be asked

    def install(self, source, *args, **env):
        return self.run(sys.executable, source / updates.MAIN, "--install", *args, **env)

    def sh(self, *args, script=None, **env):
        return self.run("bash", script or os.path.join(ROOT, "install.sh"), *args, **env)

    def login_now(self):
        """What the computer does at a login. Returns the versions that were started."""
        (self.path / "log").write_text("")
        out = self.run(self.start)
        return (self.path / "log").read_text().split("\n")[:-1], out

    def version(self, folder="app"):
        return updates.version_in(str(self.root / folder))

    def files(self):
        """The person's own files in the folder, with their contents."""
        return {p.name: p.read_text() for p in self.root.iterdir() if p.is_file()
                and p.name not in ("update.lock", "last-check")}


@pytest.fixture
def home(tmp_path):
    return Home(tmp_path / "home")


@pytest.fixture
def new(tmp_path):
    return release(tmp_path / "new", "1.0.0")


# ───────────────────────── all is well ─────────────────────────

def test_a_first_installation(home, new):
    home.with_libraries()
    home.data.write_text(OLD_DATA)              # kept by an earlier --uninstall
    out = home.install(new)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "called Parasang now" not in out.stdout                 # they never had it
    assert home.login_now()[0] == ["1.0.0 started"]
    assert not (home.root / "app" / "trial").exists()              # nothing to go back to
    entry = home.login.read_text()
    assert "Name=Parasang\n" in entry and "X-GNOME-Autostart-enabled=true\n" in entry
    assert f"Exec={home.start}\n" in home.menu.read_text()
    assert "<svg" in (home.path / ".local/share/icons/hicolor/scalable/apps" / f"{APP_ID}.svg").read_text()


def test_an_update(home, new):
    home.with_version().with_libraries()
    before = home.files()
    out = home.install(new)
    assert out.returncode == 0, out.stdout + out.stderr
    assert (home.version(), home.version("app.previous")) == ("1.0.0", "0.9.0")
    assert home.login_now()[0] == ["1.0.0 started"]
    assert home.files() == before
    assert "Name=Parasang\n" in home.menu.read_text()
    kept = home.root / "backup" / "before-1.0.0"
    assert sorted(p.name for p in kept.iterdir()) == ["data-before-cleanup.json", "data.json", "time.json"]
    assert (kept / "data.json").read_text() == OLD_DATA


# ───────────────────────── it was called Day ─────────────────────────

def of_day(home):
    """All that is left in Day's folder."""
    return {str(p.relative_to(home.day)): p.read_text() for p in home.day.rglob("*") if p.is_file()}


KEPT = {"data.json": OLD_DATA, "account.json": "secret", "data.json.broken-1": "{oops",
        "backup/before-0.4.1/data.json": "older", "data.json.lock": "1"}


def test_the_history_of_day_comes_along_and_its_program_goes(home, new):
    home.with_day().with_libraries()
    day = subprocess.Popen([sys.executable, str(home.day / "app" / "day_widget.py")], stdout=subprocess.PIPE)
    try:
        day.stdout.readline()
        out = home.install(new)
        assert out.returncode == 0, out.stdout + out.stderr
        assert day.wait(5) == 0
    finally:
        day.kill()
        day.stdout.close()
    assert out.stdout.count("Day is called Parasang now") == 1 and str(home.day) in out.stdout
    brought = home.files()
    assert brought == {"data.json": OLD_DATA, "account.json": "secret", "data.json.broken-1": "{oops",
                       "time.json": "saved when it was closed"}          # the minutes that were still running, too
    assert os.stat(home.root / "account.json").st_mode & 0o777 == 0o600
    assert of_day(home) == {**KEPT, "time.json": "saved when it was closed"}
    assert not any(p.exists() for p in home.of_day)
    assert home.login_now()[0] == ["1.0.0 started"] and home.login.exists()

    home.data.write_text("newer keep me")       # an update, or installing it again, brings nothing again
    for _ in range(2):
        out = home.install(new)
        assert out.returncode == 0 and "called Parasang now" not in out.stdout
        assert home.files() == {**brought, "data.json": "newer keep me"}


def test_a_history_of_its_own_is_never_replaced_by_the_one_of_day(home, new):
    home.with_day().with_libraries()
    home.data.write_text(OLD_DATA.replace("2026", "2027"))      # kept by an earlier --uninstall
    assert home.install(new).returncode == 0
    assert home.files() == {"data.json": OLD_DATA.replace("2026", "2027")}
    assert of_day(home)["data.json"] == OLD_DATA


def test_purge_says_where_the_files_of_day_are(home, new):
    home.with_day().with_libraries()
    assert home.install(new).returncode == 0
    out = home.sh("--purge")
    assert out.returncode == 0 and str(home.day) in out.stdout
    assert not home.root.exists() and of_day(home)["data.json"] == OLD_DATA


@pytest.mark.parametrize("what", ["kill", "full"])
def test_stopped_at_any_step_the_history_of_day_is_safe(tmp_path, new, what):
    driver = tmp_path / "driver.py"
    driver.write_text(DRIVER)
    total = steps(Home(tmp_path / "count").with_day().with_libraries(), new, driver)
    for n in range(1, total + 1):
        home = Home(tmp_path / f"home-{n}").with_day().with_libraries()
        home.run(sys.executable, driver, new, n, what)
        assert {**of_day(home), **KEPT} == of_day(home), n
        again = home.install(new)
        assert again.returncode == 0, (n, again.stdout + again.stderr)
        assert home.login_now()[0] == ["1.0.0 started"], n
        assert home.data.read_text() == OLD_DATA and home.files()["time.json"] == "from before", n
        assert not any(p.exists() for p in home.of_day) and not (home.day / "app").exists(), n
        shutil.rmtree(home.path)


def test_the_backup_is_from_before_the_first_try(home, new):
    home.with_version().with_libraries()
    assert home.install(new).returncode == 0
    home.data.write_text(OLD_DATA + " ")        # the new version saved something
    assert home.install(new).returncode == 0
    assert (home.root / "backup" / "before-1.0.0" / "data.json").read_text() == OLD_DATA


@pytest.mark.parametrize("old, new_text", [
    ("Name=Before\nExec=/x\nX-GNOME-Autostart-enabled=false\n",
     "Name=Parasang\nExec=/x\nX-GNOME-Autostart-enabled=false\n"),
    ("Name=Before\nComment=a\nExec=/x\nHidden=true", "Name=Parasang\nComment=C\nExec=/x\nHidden=true"),
    ("", "Name=Parasang\nComment=C\nExec=/x\nX-GNOME-Autostart-enabled=true\n"),      # damaged
])
def test_login_entry(old, new_text):
    assert install.login_entry(old, "Name=Parasang\nComment=C\nExec=/x\n") == new_text


def test_the_login_entry_stays_as_the_person_left_it(home, new):
    home.with_version().with_libraries()
    off = home.login.read_text().replace("enabled=true", "enabled=false")
    home.login.write_text(off)
    for _ in range(2):
        assert home.install(new).returncode == 0
        assert home.login.read_text() == off.replace("Name=Before", "Name=Parasang").replace(
            "Comment=Old", "Comment=A focus timer in pixel art")
    os.remove(home.login)
    for _ in range(2):
        assert home.install(new).returncode == 0
        assert not home.login.exists()


def test_the_open_version_is_closed_and_the_new_one_opened(home, new):
    home.with_version(mode="stay").with_libraries()
    old = subprocess.Popen([str(home.start)], env=home.env)
    other = subprocess.Popen(["tail", "-f", str(home.root / "app" / updates.MAIN)],    # not ours
                             stdout=subprocess.DEVNULL)
    try:
        while not (home.path / "log").exists():
            time.sleep(0.05)
        out = home.install(new, DISPLAY=":987", QT_QPA_PLATFORM="nonsense")
        assert out.returncode == 1 and "does not start here" in out.stdout      # Qt finds no screen
        assert old.poll() is None                                               # so it goes on
        assert home.install(new).returncode == 0
        assert old.wait(5) == 0 and other.poll() is None
        assert (home.path / "log").read_text().split("\n")[:2] == ["0.9.0 started", "0.9.0 closed"]
    finally:
        old.kill()
        other.kill()


def test_after_a_minute_the_way_back_is_removed(home, new, monkeypatch):
    home.with_version().with_libraries()
    os.makedirs(home.root / "libs" / "older")
    assert home.install(new).returncode == 0
    before = home.files()
    home.login_now()
    assert (home.root / "app.previous").exists()
    with updates.only_one(str(home.root)):
        install.settle(str(home.root))          # another update is running: not now
    assert (home.root / "app.previous").exists()
    install.settle(str(home.root))
    assert sorted(p.name for p in home.root.iterdir() if p.is_dir()) == ["app", "backup", "libs"]
    assert [p.name for p in (home.root / "libs").iterdir()] != ["older"]
    assert len(list((home.root / "libs").iterdir())) == 1
    assert not (home.root / "app" / "trial").exists()
    assert home.files() == before


# ───────────────────────── a new version that does not work ─────────────────────────

def test_a_release_that_can_not_draw_changes_nothing(home, tmp_path):
    home.with_version().with_libraries()
    before, start = home.files(), home.start.read_text()
    out = home.install(release(tmp_path / "new", "1.0.0", "bad"))
    assert out.returncode == 1 and "it does not draw" in out.stdout
    assert "Nothing was changed." in out.stdout.splitlines()[-1]
    assert home.version() == "0.9.0" and not (home.root / "app.new").exists()
    assert home.start.read_text() == start and home.files() == before
    assert "Name=Before\n" in home.menu.read_text()


def test_one_that_crashes_is_replaced_at_once(home, tmp_path):
    home.with_version().with_libraries()
    home.tool("notify-send", f'echo "$@" >> {home.path}/told')
    assert home.install(release(tmp_path / "new", "1.0.0", "crash")).returncode == 0
    started, out = home.login_now()
    assert started == ["1.0.0 started", "0.9.0 started"] and out.returncode == 0
    assert "Nothing is lost" in (home.path / "told").read_text()
    assert "oops" in (home.root / "app.failed" / "errors.txt").read_text()
    assert home.login_now()[0] == ["0.9.0 started"]
    assert home.files()["data.json"] == OLD_DATA
    # the corrected release goes in as if nothing had happened
    assert home.install(release(tmp_path / "newer", "1.0.1")).returncode == 0
    assert home.login_now()[0] == ["1.0.1 started"] and not (home.root / "app.failed").exists()


def test_one_that_never_lasts_a_minute_is_replaced_at_the_fourth_start(home, tmp_path):
    home.with_version().with_libraries()
    assert home.install(release(tmp_path / "new", "1.0.0", "hang")).returncode == 0
    assert [home.login_now()[0] for _ in range(5)] == [["1.0.0 started"]] * 3 + [["0.9.0 started"]] * 2


def test_opening_and_closing_it_often_is_no_failure(home, new):
    home.with_version().with_libraries()
    assert home.install(new).returncode == 0
    assert all(home.login_now()[0] == ["1.0.0 started"] for _ in range(6))


def test_clicking_the_icon_many_times_is_one_try(home, tmp_path):
    home.with_version().with_libraries()
    assert home.install(release(tmp_path / "new", "1.0.0", "stay")).returncode == 0
    threads = [threading.Thread(target=home.run, args=(home.start,)) for _ in range(6)]
    for t in threads:
        t.start()
    log, end = home.path / "log", time.monotonic() + 30
    while not (log.exists() and log.read_text().count("started") == 6):
        assert time.monotonic() < end
        time.sleep(0.05)
    assert (home.root / "app" / "trial").read_text() == "1\n" and home.version() == "1.0.0"
    subprocess.run(["pkill", "-9", "-f", str(home.root / "app")])
    for t in threads:
        t.join(20)
    assert home.version() == "1.0.0"


def test_what_breaks_after_the_first_minute_does_not_go_back(home, tmp_path):
    home.with_version().with_libraries()
    assert home.install(release(tmp_path / "new", "1.0.0", "crash")).returncode == 0
    install.settle(str(home.root))
    started, out = home.login_now()
    assert started == ["1.0.0 started"] and out.returncode != 0 and home.version() == "1.0.0"


def test_a_logout_in_the_first_minute_does_not_go_back(home, tmp_path):
    """X11 programs end with an error when the screen goes away."""
    home.with_version().with_libraries()
    assert home.install(release(tmp_path / "new", "1.0.0", "crash")).returncode == 0
    out = home.run(home.start, DISPLAY=":987")
    assert out.returncode != 0 and home.version() == "1.0.0"


def test_a_version_on_trial_never_replaces_the_one_that_works(home, tmp_path):
    home.with_version().with_libraries()
    assert home.install(release(tmp_path / "a", "1.0.0", "crash")).returncode == 0
    assert home.install(release(tmp_path / "b", "1.0.1", "crash")).returncode == 0
    assert (home.version(), home.version("app.previous")) == ("1.0.1", "0.9.0")
    assert home.login_now()[0] == ["1.0.1 started", "0.9.0 started"]


def test_start_repairs_an_update_that_was_cut_short(home, new):
    home.with_version().with_libraries()
    assert home.install(new).returncode == 0
    shutil.rmtree(home.root / "app")
    assert home.login_now()[0] == ["0.9.0 started"]
    shutil.rmtree(home.root / "app")
    out = home.login_now()[1]
    assert out.returncode == 1 and "Run the install command again" in out.stderr


# ───────────────────────── killed, and a full disk, at every single step ─────────────────────────

DRIVER = '''
import os, sys
HOME, N, WHAT = os.environ["HOME"], int(sys.argv[2]), sys.argv[3]
CHANGES = {"os.rename", "os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.kill"}
seen = 0
def hook(event, args):
    global seen
    if not (event in CHANGES or event == "open" and isinstance(args[1], str) and args[1][0] in "wa"):
        return
    if event != "os.kill" and not str(args[0]).startswith(HOME):
        return
    seen += 1
    if seen == N or WHAT == "full" and seen > N and event in ("open", "os.mkdir"):
        if WHAT == "kill":
            os._exit(9)
        if event in ("open", "os.mkdir"):       # the calls that need space
            raise OSError(28, "No space left on device", args[0])
sys.path.insert(0, sys.argv[1] + "/src")
from parasang.system import install
install.updates.HERE = sys.argv[1]
sys.addaudithook(hook)
code = install.main(["--no-start"])
print("steps", seen)
sys.exit(code)
'''


def steps(home, new, driver):
    out = home.run(sys.executable, driver, new, 0, "kill")
    assert out.returncode == 0, out.stdout + out.stderr
    return int(out.stdout.split()[-1])


@pytest.mark.parametrize("what, before", [("kill", "0.9.0"), ("full", "0.9.0"), ("kill", "1.0.0 on trial")])
def test_stopped_at_any_step_a_version_starts_and_the_data_is_safe(tmp_path, new, what, before):
    driver = tmp_path / "driver.py"
    driver.write_text(DRIVER)

    def fresh(n):
        home = Home(tmp_path / f"home-{n}").with_version().with_libraries()
        if "trial" in before:
            assert home.install(new).returncode == 0
        return home
    total = steps(fresh("count"), new, driver)
    assert total > 40
    for n in range(1, total + 1):
        home = fresh(n)
        out = home.run(sys.executable, driver, new, n, what)
        if what == "kill":
            assert out.returncode == 9, (n, out.stdout + out.stderr)
        elif out.returncode:
            assert "The disk is full. Nothing was changed." in out.stdout, (n, out.stdout + out.stderr)
        for _ in range(2):
            started, result = home.login_now()
            assert started in (["0.9.0 started"], ["1.0.0 started"]) and result.returncode == 0, (
                n, started, result.stderr)
        assert home.data.read_text() == OLD_DATA and home.login.exists(), n
        again = home.install(new)
        assert again.returncode == 0, (n, again.stdout + again.stderr)
        assert home.login_now()[0] == ["1.0.0 started"], n
        assert home.version("app.previous") == "0.9.0", n
        assert (home.root / "backup" / "before-1.0.0" / "data.json").read_text() == OLD_DATA, n
        install.settle(str(home.root))
        assert sorted(p.name for p in home.root.iterdir() if p.is_dir()) == ["app", "backup", "libs"], n
        shutil.rmtree(home.path)


# ───────────────────────── the libraries ─────────────────────────

class Net:
    """PyPI, as far as it is needed. `broken`: a part of a url -> what comes instead."""

    def __init__(self, broken=None):
        self.asked, self.broken = [], broken or {}
        self.wheels = {}
        for name in ("PySide6_Essentials", "shiboken6"):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as z:
                for path in (f"{name.split('_')[0]}/__init__.py", "../outside.py"):
                    z.writestr(zipfile.ZipInfo(path), "")       # no time in it: always the same checksum
            self.wheels[name] = data.getvalue()
        self.reqs = "".join(f"{n}==1.0 \\\n  --hash=sha256:{self.sum(n)} \\\n  --hash=sha256:{'1' * 64}\n"
                            for n in self.wheels)

    def sum(self, name):
        return hashlib.sha256(self.wheels[name]).hexdigest()

    def open(self, request, timeout=None):
        url = request.full_url
        self.asked.append(request)
        for part, answer in self.broken.items():
            if part in url:
                if isinstance(answer, Exception):
                    raise answer
                return io.BytesIO(answer)
        name = next(n for n in self.wheels if n in url)
        if url.endswith("/json"):
            assert url == f"https://pypi.org/pypi/{name}/1.0/json"
            files = [("1" * 64, "win_amd64"), ("2" * 64, "manylinux_2_34_x86_64"),      # not pinned
                     (self.sum(name), "manylinux_2_34_x86_64"), ("1" * 64, "manylinux_2_39_aarch64")]
            return io.BytesIO(json.dumps({"urls": [
                {"filename": f"{name}-1.0-cp310-abi3-{tag}.whl", "digests": {"sha256": s},
                 "size": len(self.wheels[name]), "url": f"https://files.invalid/{name}/{s}"}
                for s, tag in files]}).encode())
        assert self.sum(name) in url
        return io.BytesIO(self.wheels[name])


def get(tmp_path, net):
    source = tmp_path / "source"
    if not source.exists():
        release(source, "1.0.0", reqs=net.reqs)
    said = []
    return install.get_libraries(str(tmp_path / "root"), str(source), said.append, net), said


@pytest.fixture(autouse=True)
def x86(monkeypatch):
    monkeypatch.setattr(install.platform, "machine", lambda: "x86_64")


def test_the_libraries_come_from_pypi_and_only_once(tmp_path):
    net = Net()
    folder, said = get(tmp_path, net)
    assert sorted(os.listdir(folder)) == ["PySide6", "outside.py", "shiboken6"]     # not above it
    assert said[-1] == 100 and len(net.asked) == 4
    assert {r.get_header("User-agent") for r in net.asked} == {"Parasang/1.0.0"}
    assert get(tmp_path, net)[0] == folder and len(net.asked) == 4
    assert os.listdir(tmp_path / "root" / "libs") == [os.path.basename(folder)]


@pytest.mark.parametrize("broken, reason", [
    ({"/json": urllib.error.URLError("no network")}, "Could not download"),
    ({"/shiboken6/1.0/json": b"<html>a login page of a hotel"}, "Could not download"),
    ({"files.invalid/shiboken6": ConnectionResetError()}, "Could not download"),
    ({"files.invalid/PySide6": b"something else"}, "wrong checksum"),
    ({"/json": b'{"urls": []}'}, "no PySide6_Essentials for this computer"),
])
def test_a_download_that_fails_leaves_nothing(tmp_path, broken, reason):
    with pytest.raises(install.Stop, match=reason) as e:
        get(tmp_path, Net(broken))
    assert "Nothing was changed" in str(e.value)
    assert os.listdir(tmp_path / "root" / "libs") == []
    get(tmp_path, Net())                        # and the next time it works


def test_this_repository_pins_files_for_both_processors():
    pins = install.pinned(ROOT)
    assert [name for name, *_ in pins] == ["PySide6_Essentials", "shiboken6"]
    assert all(len(sums) == 5 for *_, sums in pins)
    with pytest.raises(install.Stop):
        install.pinned("/nonexistent")
    x86, arm = "a-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl", "a-6-cp310-abi3-manylinux_2_39_aarch64.whl"
    assert install.fits(x86, "x86_64") and install.fits(arm, "aarch64")
    assert not install.fits(x86, "aarch64") and not install.fits("a-6-cp310-abi3-win_amd64.whl", "x86_64")


def test_looking_first(tmp_path, new, monkeypatch):
    def reason():
        with pytest.raises(install.Stop) as e:
            install.look(str(tmp_path), str(new))
        return str(e.value)
    monkeypatch.setattr(install.os, "confstr", lambda name: "glibc 2.39")
    install.look(str(tmp_path), str(new))
    monkeypatch.setattr(install.shutil, "disk_usage", lambda path: shutil._ntuple_diskusage(9, 9, 100 * 1024**2))
    assert "needs 450 MB of free space, there are 100. Nothing" in reason()
    os.makedirs(install.libraries_of(str(tmp_path), str(new)))
    install.look(str(tmp_path), str(new))                       # PySide6 is there: 50 are enough
    monkeypatch.setattr(install.os, "confstr", lambda name: "glibc 2.31")
    assert "glibc 2.31, it needs 2.34" in reason()
    monkeypatch.setattr(install.os, "confstr", lambda name: None)
    assert "needs a system with glibc" in reason()
    monkeypatch.setattr(install.platform, "machine", lambda: "riscv64")
    assert "processor" in reason()


# ───────────────────────── install.sh ─────────────────────────

SERVE = '''out="" url=""
while [ $# -gt 0 ]; do
  case "$1" in -o) out="$2"; shift ;; https://*) url="$1" ;; esac; shift
done
echo "$url" >> "$HOME/asked"
case "$url" in
  */releases/latest) printf '%s' "https://github.com/x/releases/tag/$(cat "$SERVED/latest")" ;;
  *) cp "$SERVED/$(basename "$url")" "$out" ;;
esac'''


def serve(home, tmp_path, *versions, latest=None):
    """GitHub with these releases, for the installer's curl."""
    served = tmp_path / "served"
    served.mkdir()
    for version in versions:
        src = release(tmp_path / f"src-{version}", version)
        name = f"parasang-v{version}.tar.gz"
        with tarfile.open(served / name, "w:gz") as tar:
            tar.add(src, f"parasang-v{version}")
        with open(served / "SHA256SUMS", "a") as f:
            f.write(f"{hashlib.sha256((served / name).read_bytes()).hexdigest()}  {name}\n")
    (served / "latest").write_text(latest or f"v{versions[-1]}")
    home.tool("curl", SERVE)
    home.env["SERVED"] = str(served)
    return served


def piped(home, *args, script=None, **env):
    if script is None:
        with open(os.path.join(ROOT, "install.sh"), encoding="utf-8") as f:
            script = f.read()
    return subprocess.run(["bash", "-s", "--", *args], input=script, env={**home.env, **env},
                          cwd=home.path, capture_output=True, text=True, timeout=60,
                          start_new_session=True)


def test_the_install_command_updates_it(home, tmp_path):
    home.with_version().with_libraries()
    serve(home, tmp_path, "1.0.0")
    out = piped(home)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Downloading v1.0.0" in out.stdout and "Done" in out.stdout
    assert home.login_now()[0] == ["1.0.0 started"]


@pytest.mark.parametrize("break_it, reason", [
    (lambda s: (s / "latest").unlink(), "Could not reach GitHub"),
    (lambda s: (s / "SHA256SUMS").unlink(), "Could not download"),
    (lambda s: (s / "SHA256SUMS").write_text("0" * 64 + "  parasang-v1.0.0.tar.gz\n"), "checksum is wrong"),
    (lambda s: (s / "parasang-v1.0.0.tar.gz").write_bytes(b"half"), "checksum is wrong"),
])
def test_a_download_that_fails_changes_nothing(home, tmp_path, break_it, reason):
    home.with_version()
    break_it(serve(home, tmp_path, "1.0.0"))
    before = home.files()
    out = piped(home)
    assert out.returncode == 1 and reason in out.stderr and "Nothing was changed" in out.stderr
    assert home.login_now()[0] == ["0.9.0 started"] and home.files() == before


def test_half_an_installer_does_nothing(home, tmp_path):
    serve(home, tmp_path, "1.0.0")
    with open(os.path.join(ROOT, "install.sh"), encoding="utf-8") as f:
        script = f.read()
    out = piped(home, script=script[:script.index("# ── installing it")])
    assert out.returncode != 0 and "Installing" not in out.stdout
    assert not (home.path / "asked").exists() and not home.root.exists()


def test_missing_system_libraries_are_installed_once_and_asked_for_once(home, tmp_path):
    home.with_version().with_libraries()
    serve(home, tmp_path, "1.0.0")
    home.tool("ldd", 'test -e "$HOME/packages" || echo "	libxcb-cursor.so.0 => not found"')
    home.tool("sudo", 'exit 1')
    out = piped(home)
    assert out.returncode == 1 and "Nothing was changed" in out.stderr and home.version() == "0.9.0"
    home.tool("sudo", 'case "$*" in *install*|*-S*) touch "$HOME/packages";; esac')
    out = piped(home)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "libxcb-cursor.so.0" in out.stdout and home.version() == "1.0.0"


def test_a_python_that_is_too_old(home, tmp_path):
    script = open(os.path.join(ROOT, "install.sh"), encoding="utf-8").read()
    out = piped(home, script=script.replace("sys.version_info < (3, 10)", "sys.version_info < (4, 10)"))
    assert out.returncode == 1 and "needs Python 3.10 or newer, this system has 3." in out.stderr


# ───────────────────────── removing it ─────────────────────────

def leftovers(home):
    return sorted(str(p.relative_to(home.path)) for p in home.path.rglob("*")
                  if not p.is_dir() and home.tools not in p.parents and p.name not in ("log", "asked"))


STATES = ["half an update", "on trial", "1.0.0"]


def in_state(home, new, state):
    home.with_version().with_libraries()
    assert home.install(new).returncode == 0
    (home.root / "data.json.lock").write_text("1")
    if state == "half an update":
        os.rename(home.root / "app", home.root / "app.new")
    if state == "1.0.0":
        install.settle(str(home.root))


@pytest.mark.parametrize("state", STATES)
def test_uninstall_keeps_the_data_when_nobody_can_be_asked(home, new, state):
    in_state(home, new, state)
    before = home.files()
    before.pop("data.json.lock", None)
    out = home.sh("--uninstall")
    assert out.returncode == 0 and "still in" in out.stdout, out.stderr
    assert home.files() == before
    kept = {f".local/share/parasang/{name}" for name in before}
    assert {f for f in leftovers(home) if "/backup/" not in f} == kept
    again = home.sh("--uninstall")
    assert again.returncode == 0 and home.files() == before


@pytest.mark.parametrize("state", STATES)
def test_purge_leaves_nothing(home, new, state):
    in_state(home, new, state)
    out = home.sh("--purge")
    assert out.returncode == 0, out.stderr
    assert leftovers(home) == [] and not home.root.exists()


@pytest.mark.parametrize("answer, kept", [("y", False), ("Yes", False), ("n", True), ("", True), ("yo", True)])
def test_uninstall_asks_before_the_data_is_deleted(home, new, answer, kept):
    import pty
    in_state(home, new, "1.0.0")
    pid, terminal = pty.fork()
    if pid == 0:
        os.execve("/bin/bash", ["bash", os.path.join(ROOT, "install.sh"), "--uninstall"], home.env)
    seen = b""
    while b"[y/N]" not in seen:
        seen += os.read(terminal, 1000)
    assert home.version() == "1.0.0"            # nothing happens before the answer
    os.write(terminal, answer.encode() + b"\n")
    try:
        while os.read(terminal, 1000):
            pass
    except OSError:
        pass
    assert os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) == 0
    assert home.data.exists() is kept and not (home.root / "app").exists()


def test_uninstall_closes_the_program_first(home):
    home.with_version(mode="stay")
    day = subprocess.Popen([str(home.start)], env=home.env)
    while not (home.path / "log").exists():
        time.sleep(0.05)
    assert home.sh("--uninstall").returncode == 0
    assert day.wait(5) == 0 and "0.9.0 closed" in (home.path / "log").read_text()


def test_with_another_xdg_data_home(home, new):
    """The app follows XDG_DATA_HOME, the data never did."""
    env = {"XDG_DATA_HOME": str(home.path / "xdg")}
    app = home.path / "xdg" / "parasang"
    os.makedirs(home.root)
    home.data.write_text(OLD_DATA)
    shutil.copytree(home.with_libraries().root / "libs", app / "libs")
    assert home.install(new, **env).returncode == 0
    assert (app / "app" / updates.MAIN).exists() and not (home.root / "app").exists()
    assert (home.root / "backup" / "before-1.0.0" / "data.json").exists()
    assert home.login_now()[0] == ["1.0.0 started"]
    shutil.rmtree(home.root / "libs")
    assert home.sh("--purge", **env).returncode == 0
    assert leftovers(home) == []


def test_signals_are_the_ones_start_sh_knows():
    with open(os.path.join(ROOT, "start.sh"), encoding="utf-8") as f:
        text = f.read()
    codes = [128 + s for s in (signal.SIGHUP, signal.SIGINT, signal.SIGKILL, signal.SIGTERM)]
    assert " | ".join(map(str, codes)) in text and "0 | 75)" in text
