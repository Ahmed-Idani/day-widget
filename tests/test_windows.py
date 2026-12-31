"""src/parasang/system/windows.py: the rules that need no Windows, and the rest on a real one (CI has it)."""
import ast
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
from parasang.system import windows  # noqa: E402

only_windows = pytest.mark.skipif(sys.platform != "win32", reason="needs Windows")
# These change the registry of the person who runs them, who may have Parasang installed.
throwaway_windows = pytest.mark.skipif(sys.platform != "win32" or not os.environ.get("CI"),
                                       reason="only on a Windows nobody uses: set CI=1 there")


def script():
    with open(os.path.join(ROOT, "install.ps1"), encoding="utf-8") as f:
        return f.read()


# ── start.pyw stands alone ──

def test_it_imports_only_the_standard_library():
    with open(windows.__file__, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert names <= set(sys.stdlib_module_names)


def test_it_finds_the_data_where_the_app_keeps_it(monkeypatch):
    from parasang.system.platform import data_path
    monkeypatch.delenv("PARASANG_DATA", raising=False)
    monkeypatch.setenv("APPDATA", r"C:\Users\Zoé Ben Ali\AppData\Roaming")
    same = data_path(system="win32", home=r"C:\Users\Zoé Ben Ali")
    assert windows.data_file().replace("/", "\\") == same


# ── a new version on trial ──

@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(windows, "MAIN", "src/parasang/__main__.py")
    if sys.platform != "win32":
        import fcntl
        monkeypatch.setattr(windows, "lock", lambda fd: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB))
    for name in ("app", "app.previous"):
        (tmp_path / name / "src" / "parasang").mkdir(parents=True)
        (tmp_path / name / "src/parasang/__main__.py").write_text(name)
    (tmp_path / "app" / "trial").write_text("0\n")
    monkeypatch.said = []
    monkeypatch.opened = []
    monkeypatch.setattr(windows, "say", lambda text, kind=0: monkeypatch.said.append(text))
    monkeypatch.setattr(subprocess, "Popen", lambda command, **k: monkeypatch.opened.append(command[1]))
    return tmp_path


def ends(monkeypatch, code, errors=b"", settled=False):
    def run(command, stderr, **_):
        stderr.write(errors)
        if settled:
            os.remove(os.path.join(command[1][:-len(windows.MAIN)], "trial"))
        return subprocess.CompletedProcess(command, code)
    monkeypatch.setattr(subprocess, "run", run)


def which(root):
    return (root / "app" / "src/parasang/__main__.py").read_text()


@pytest.mark.parametrize("code, errors", [(1, b"Traceback ..."), (0xC0000005, b"")])
def test_a_new_version_that_crashes_goes_and_the_old_one_opens(root, monkeypatch, code, errors):
    ends(monkeypatch, code, errors)
    assert windows.start(str(root)) == 0
    assert which(root) == "app.previous" and (root / "app.failed" / "errors.txt").read_bytes() == errors
    assert monkeypatch.opened == [str(root / "app" / "src/parasang/__main__.py")]
    assert "the old one is back" in monkeypatch.said[0]


@pytest.mark.parametrize("code", [0, windows.ANSWERED])
def test_closing_it_early_says_nothing_about_it(root, monkeypatch, code):
    ends(monkeypatch, code)
    windows.start(str(root))
    assert which(root) == "app" and (root / "app" / "trial").read_text().strip() == "0"


def test_ended_in_the_task_manager_is_no_crash_but_the_start_counts(root, monkeypatch):
    ends(monkeypatch, 1)
    windows.start(str(root))
    assert which(root) == "app" and (root / "app" / "trial").read_text().strip() == "1"


def test_three_starts_without_a_minute_are_enough(root, monkeypatch):
    ends(monkeypatch, 1)
    for _ in range(4):
        windows.start(str(root))
    assert which(root) == "app.previous"


def test_clicking_the_icon_many_times_is_one_try(root, monkeypatch):
    def run(command, stderr, **_):              # while the first one runs, five more
        for _i in range(5):
            assert windows.start(str(root)) == 0
        assert (root / "app" / "trial").read_text() == "1\n"
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(subprocess, "run", run)
    windows.start(str(root))
    assert which(root) == "app" and monkeypatch.said == []
    assert monkeypatch.opened == [str(root / "app" / "src/parasang/__main__.py")] * 5


def test_what_breaks_after_the_trial_is_not_the_update(root, monkeypatch):
    ends(monkeypatch, 1, b"Traceback ...", settled=True)
    assert windows.start(str(root)) == 1
    assert which(root) == "app" and not monkeypatch.said


def test_an_update_that_was_cut_short_is_repaired(root, monkeypatch):
    os.rename(root / "app", root / "app.new")
    windows.start(str(root))
    assert which(root) == "app.previous" and monkeypatch.opened


def test_nothing_left_to_start(root, monkeypatch):
    for name in ("app", "app.previous"):
        os.remove(root / name / "src/parasang/__main__.py")
    assert windows.start(str(root)) == 1 and "install command" in monkeypatch.said[0]


def test_a_virus_scanner_is_waited_for():
    tries = []

    def held():
        tries.append(1)
        if len(tries) < 3:
            raise PermissionError
        return "done"
    assert windows.patiently(held) == "done"
    with pytest.raises(PermissionError):
        windows.patiently(lambda: (_ for _ in ()).throw(PermissionError()), wait=0.1)


# ── install.ps1 ──

def test_the_command_installs_the_python_it_checked():
    text = script()
    assert re.search(r"\$sum = '[0-9a-f]{64}'", text)
    assert "https://www.python.org/ftp/python/$version/" in text
    assert "http://" not in text


def test_the_command_works_where_powershell_is_limited():
    """Smart App Control may allow only the language itself: no .NET, no COM, nothing added."""
    code = "\n".join(line.split("  #")[0] for line in script().splitlines() if not line.startswith("#"))
    assert not re.search(r"\]::|New-Object|Add-Type|Start-Process|-Verb|Set-ExecutionPolicy", code)


def test_the_command_never_closes_the_window_and_never_weakens_windows():
    code = "\n".join(line for line in script().splitlines() if not line.startswith("#"))
    assert not re.search(r"^\s*exit\b", code, re.M)
    assert not re.search(r"Defender|MpPreference|SmartScreen|Unblock-File|Bypass", code)


def test_the_command_starts_what_the_release_has():
    from parasang.system import updates
    assert "$main = '{}'".format(updates.MAIN.replace("/", "\\")) in script()
    assert updates.REPO in script()


# ── on a real Windows ──

@throwaway_windows
def test_the_shortcut_and_the_login(tmp_path):
    for i in range(50):                         # once it worked only by luck: a freed address was used
        link = tmp_path / "Zoé & co" / f"Parasang {i}.lnk"
        windows.shortcut(str(link), sys.executable, '"a b.pyw"', str(tmp_path), sys.executable, "about")
        assert link.read_bytes()[:4] == b"L\0\0\0"
    before = windows.starts_at_login()
    try:
        windows.start_at_login(True, str(tmp_path))
        assert windows.starts_at_login()
        windows.start_at_login(False, str(tmp_path))
        assert not windows.starts_at_login()
    finally:
        assert not before


@only_windows
def test_only_one_has_the_data(tmp_path, monkeypatch):
    monkeypatch.setenv("PARASANG_DATA", str(tmp_path / "data.json"))
    assert windows.running() == 0
    code = ("import sys, time; sys.path.insert(0, sys.argv[1]); from parasang.system import onlyone;"
            "print(onlyone.take(sys.argv[2]), flush=True); time.sleep(60)")
    other = subprocess.Popen([sys.executable, "-c", code, os.path.join(ROOT, "src"), str(tmp_path / "data.json")],
                             stdout=subprocess.PIPE, text=True)
    try:
        assert other.stdout.readline().strip() == "True"
        assert windows.running() > 0
        from parasang.system import onlyone
        assert not onlyone.take(str(tmp_path / "data.json"), wait=0.3)
    finally:
        other.kill()
        other.wait()
    assert windows.running() == 0


@throwaway_windows
def test_the_switch_in_the_settings(tmp_path, monkeypatch):
    from parasang.system.platform import Login
    env = {"LOCALAPPDATA": str(tmp_path)}
    assert Login(env=env).on is None            # not installed
    (tmp_path / "parasang").mkdir()
    (tmp_path / "parasang" / "start.pyw").write_text("")
    login = Login(env=env)
    assert login.on is False
    try:
        login.set(True)
        assert login.on is True
    finally:
        login.set(False)
    assert login.on is False


@throwaway_windows
def test_uninstalling_ends_a_message_that_nobody_closed(tmp_path):
    """It ran in Parasang's own Python, which stayed in use, so half of it was left over."""
    import shutil
    import subprocess
    import time
    here = os.path.dirname(sys.executable)
    if not os.path.isfile(os.path.join(here, "python314._pth")):
        pytest.skip("needs the Python that Parasang installs")
    root = tmp_path / "parasang"
    shutil.copytree(here, root / "python-0")
    python = str(root / "python-0" / "python.exe")
    message = subprocess.Popen([python, "-c", "import time; time.sleep(120)"])
    shutil.copy(windows.__file__, root / "start.pyw")
    env = dict(os.environ, APPDATA=str(tmp_path / "data"), LOCALAPPDATA=str(tmp_path))
    try:
        subprocess.run([python, str(root / "start.pyw"), "--uninstall", "--quiet"], env=env, check=True, timeout=60)
        for _ in range(60):
            if not root.exists():
                break
            time.sleep(0.5)
        assert not root.exists() and message.wait(5) is not None
    finally:
        message.kill()


def test_the_command_looks_whether_python_is_whole():
    assert "if (-not (Test-Python))" in script() and '-c "import ' in script()
