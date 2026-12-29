"""`day-widget --new` on an installed Day (day/preview.py). No Qt, no GTK, no network."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import updates  # noqa: E402
from day import preview  # noqa: E402

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="install.sh is for Linux")


@pytest.fixture
def app(tmp_path):
    """An installed app folder with a venv beside it, made from the same requirements."""
    for folder in ("app", "venv"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "requirements.txt").write_text("PySide6_Essentials==1.0\n")
    (tmp_path / "venv" / "bin").mkdir()
    python = tmp_path / "venv" / "bin" / "python"
    python.write_text("#!/bin/sh\n")
    python.chmod(0o755)
    return tmp_path / "app"


@pytest.fixture
def started(monkeypatch):
    """What would have been started, instead of starting it."""
    class Started(Exception):
        pass

    def exec_(_file, command):
        raise Started(command)
    monkeypatch.setattr(os, "execvp", exec_)
    monkeypatch.setattr(preview, "limited", lambda: ["cap", "--"])
    monkeypatch.setenv(preview.RESTARTED, "")       # so monkeypatch puts the real one back
    monkeypatch.delenv(preview.RESTARTED)
    return Started


def test_it_starts_again_with_the_venvs_python(app, started):
    with pytest.raises(started) as e:
        preview.enter_venv(["day_widget.py", "--new"], str(app))
    assert e.value.args[0] == ["cap", "--", str(app.parent / "venv" / "bin" / "python"),
                               "day_widget.py", "--new"]


def test_without_a_venv_it_says_how_to_get_one(tmp_path, started, capsys):
    with pytest.raises(SystemExit) as e:
        preview.enter_venv(["day_widget.py", "--new"], str(tmp_path / "app"))
    assert e.value.code == 1
    err = capsys.readouterr().err
    assert err == preview.MISSING + "\n" and "install.sh" in err and "--new" in err


def test_a_venv_that_does_not_take_is_not_started_for_ever(app, started, monkeypatch, capsys):
    monkeypatch.setenv(preview.RESTARTED, "1")
    with pytest.raises(SystemExit):
        preview.enter_venv(["day_widget.py", "--new"], str(app))
    assert capsys.readouterr().err == preview.BROKEN + "\n"


@pytest.mark.parametrize("wanted, line", [("PySide6_Essentials==1.0  # same\n", ""),
                                          ("PySide6_Essentials==2.0\n", preview.OUTDATED + "\n")])
def test_inside_the_venv_it_goes_on_and_tells_when_it_is_outdated(app, monkeypatch, capsys,
                                                                  wanted, line):
    monkeypatch.setattr(sys, "prefix", str(app.parent / "venv"))
    monkeypatch.setattr(preview.importlib.util, "find_spec", lambda _n: object())
    (app / "requirements.txt").write_text(wanted)
    preview.enter_venv(["day_widget.py", "--new"], str(app))
    assert capsys.readouterr().err == line


def test_a_venv_without_pyside_says_how_to_repair_it(app, monkeypatch, capsys):
    monkeypatch.setattr(sys, "prefix", str(app.parent / "venv"))
    monkeypatch.setattr(preview.importlib.util, "find_spec", lambda _n: None)
    with pytest.raises(SystemExit):
        preview.enter_venv(["day_widget.py", "--new"], str(app))
    assert capsys.readouterr().err == preview.BROKEN + "\n"


def _release(folder, version, requirements):
    os.makedirs(folder)
    for name, text in (("day_widget.py", f'__version__ = "{version}"\n'),
                       ("MANIFEST.txt", "*.py\nrequirements.txt\n"),
                       ("requirements.txt", requirements)):
        with open(os.path.join(folder, name), "w") as f:
            f.write(text)


def test_an_update_and_a_rollback_are_noticed(tmp_path):
    """The updater swaps app/ and leaves the venv: `--new` must see that they differ."""
    app = str(tmp_path / "home" / "app")
    _release(app, "1.0.0", "PySide6_Essentials==1.0\n")
    _release(str(tmp_path / "new"), "1.1.0", "PySide6_Essentials==2.0\n")
    venv = tmp_path / "home" / "venv"
    venv.mkdir()
    (venv / "requirements.txt").write_text("PySide6_Essentials==1.0\n")
    assert not preview.outdated(app)
    result = updates.install(str(tmp_path / "new"), app)
    assert result.ok and result.deps_changed and preview.outdated(app)
    assert (venv / "requirements.txt").exists()
    result = updates.rollback(app)
    assert result.ok and result.deps_changed and not preview.outdated(app)


def _fake_systemd_run(tmp_path, monkeypatch, script):
    tool = tmp_path / "systemd-run"
    tool.write_text("#!/bin/sh\n" + script)
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + ":/usr/bin:/bin")
    monkeypatch.setattr(sys, "platform", "linux")


def test_the_limits_are_used_where_they_work(tmp_path, monkeypatch):
    _fake_systemd_run(tmp_path, monkeypatch, "exit 0\n")
    command = preview.limited()
    assert command[:3] == ["systemd-run", "--user", "--scope"]
    assert "MemoryMax=400M" in command and "CPUQuota=100%" in command


@pytest.mark.parametrize("script", ["exit 1\n", "exec sleep 30\n"])
def test_a_systemd_that_does_not_work_never_stops_day(tmp_path, monkeypatch, script):
    _fake_systemd_run(tmp_path, monkeypatch, script)
    assert preview.limited() == []


def test_no_systemd_at_all(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert preview.limited() == []


def test_new_needs_no_gtk(tmp_path):
    """The real program, from a copy without a venv: one line, not a GTK import error."""
    for rel in updates.app_files(ROOT):
        target = tmp_path / "app" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(os.path.join(ROOT, rel), "rb") as f:
            target.write_bytes(f.read())
    (tmp_path / "app" / "gi.py").write_text("raise ImportError('no GTK here')\n")
    out = subprocess.run([sys.executable, str(tmp_path / "app" / "day_widget.py"), "--new"],
                         env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)},
                         capture_output=True, text=True, timeout=20)
    assert (out.returncode, out.stderr) == (1, preview.MISSING + "\n")


def test_requirements_are_pinned_with_checksums():
    with open(os.path.join(ROOT, "requirements.txt"), encoding="utf-8") as f:
        text = f.read()
    entries = [e for e in updates.requirement_lines(ROOT) if not e.startswith("--hash")]
    assert [e.split("==")[0] for e in entries] == ["PySide6_Essentials", "shiboken6"]
    assert len({e.split("==")[1] for e in entries}) == 1        # they only work as a pair
    assert text.count("--hash=sha256:") >= 2 * 5                # Linux, Windows and macOS files
