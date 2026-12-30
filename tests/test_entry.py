"""src/parasang/__main__.py as launchers call it. No screen, no network."""
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
from parasang.system import updates  # noqa: E402

BARE = {"PATH": "/usr/bin:/bin", "QT_QPA_PLATFORM": "offscreen"}


def run(folder, *args, home, **env):
    return subprocess.run([sys.executable, "-S", os.path.join(folder, "src/parasang/__main__.py"), *args],
                          env={**BARE, "HOME": str(home), "PARASANG_DATA": str(home / "d.json"), **env},
                          capture_output=True, text=True, timeout=60)


def test_version_and_help_need_no_libraries(tmp_path):
    version = updates.version_in(ROOT)
    assert run(ROOT, "--version", home=tmp_path).stdout == version + "\n"
    assert "usage" in run(ROOT, "--help", home=tmp_path).stdout


def test_it_keeps_the_path_of_a_python_that_does_not_add_the_scripts_folder():
    """The Python that Windows gets has its own library first in the path, not this folder."""
    entry = os.path.join(ROOT, "src", "parasang", "__main__.py")
    look = ("import runpy, sys\nbefore = list(sys.path)\nsys.argv = ['x', '--version']\n"
            f"try:\n    runpy.run_path({entry!r}, run_name='__main__')\nexcept SystemExit:\n    pass\n"
            "print(sys.path[1:] == before)")
    out = subprocess.run([sys.executable, "-I", "-S", "-c", look], capture_output=True, text=True, timeout=60)
    assert out.stdout.splitlines()[-1:] == ["True"], out.stderr


def copy_to(app):
    for rel in updates.app_files(ROOT):
        target = app / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(os.path.join(ROOT, rel), "rb") as f:
            target.write_bytes(f.read())
    return str(app)


def test_without_libraries_it_says_how_to_repair_it(tmp_path):
    installed = copy_to(tmp_path / ".local" / "share" / "parasang" / "app")
    for folder, repair in ((installed, "install.sh"), (ROOT, "pip install")):
        for args in ((), ("--snapshot", "x.png")):
            out = run(folder, *args, home=tmp_path, PATH=str(tmp_path))     # no notify-send either
            assert out.returncode == 1 and out.stderr.count("\n") == 1, out.stderr
            assert repair in out.stderr


def test_it_uses_the_libraries_of_its_own_requirements(tmp_path):
    """Not those of another version that is still there, and not the system's."""
    app = tmp_path / "app"
    copy_to(app)
    (app / "src" / "parasang" / "qt" / "app.py").write_text(
        "import sys, PySide6\ndef main(args):\n    print(PySide6.__file__, args)\n    return 1\n")
    libs = updates.library_folder(str(app))
    assert os.path.dirname(libs) == str(tmp_path / "libs")
    for folder in (libs, str(tmp_path / "libs" / "another")):
        os.makedirs(os.path.join(folder, "PySide6"))
        for name in ("__init__.py", "QtCore.py"):
            open(os.path.join(folder, "PySide6", name), "w").close()
    out = run(str(app), home=tmp_path)
    assert out.stdout == os.path.join(libs, "PySide6", "__init__.py") + " []\n"
    assert out.returncode == 75                 # it decided to end; start.sh must not go back


def test_requirements_are_pinned_with_checksums():
    with open(os.path.join(ROOT, "requirements.txt"), encoding="utf-8") as f:
        text = f.read()
    entries = [e for e in updates.requirement_lines(ROOT) if not e.startswith("--hash")]
    assert [e.split("==")[0] for e in entries] == ["PySide6_Essentials", "shiboken6"]
    assert len({e.split("==")[1].split()[0] for e in entries}) == 1     # they only work as a pair
    assert text.count("--hash=sha256:") >= 2 * 5                # Linux, Windows and macOS files
