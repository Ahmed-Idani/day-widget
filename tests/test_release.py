"""Release checks: one version number, a CHANGELOG entry for it, and an
installer that installs releases (no display, no GTK)."""
import os
import re
import subprocess

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def _version():
    m = re.search(r'^__version__ = "([^"]+)"$', _read("day_widget.py"), re.M)
    assert m, "day_widget.py has no __version__ line"
    return m.group(1)


def test_version_looks_like_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+", _version())


def test_top_changelog_entry_is_this_version():
    headings = re.findall(r"^## \[([^\]]+)\] - (\S+)$", _read("CHANGELOG.md"), re.M)
    assert headings, "CHANGELOG.md has no '## [x.y.z] - date' headings"
    version, date = headings[0]
    assert version == _version()
    assert date == "unreleased" or re.fullmatch(r"\d{4}-\d{2}-\d{2}", date)
    for _, older in headings[1:]:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", older)


def test_installer_installs_the_latest_release():
    sh = _read("install.sh")
    assert "/releases/latest" in sh
    assert "/releases/tag/" in sh
    assert "archive/refs/tags/$VERSION.tar.gz" in sh
    assert "archive/refs/heads/$BRANCH.tar.gz" in sh   # branch fallback still there


def test_installer_keeps_its_overrides():
    sh = _read("install.sh")
    for name in ("DAY_WIDGET_VERSION", "DAY_WIDGET_BRANCH", "DAY_WIDGET_LOCAL"):
        assert name in sh, name


def test_installer_is_valid_bash():
    subprocess.run(["bash", "-n", os.path.join(ROOT, "install.sh")], check=True)


def test_release_workflow_checks_the_version():
    wf = _read(".github/workflows/release.yml")
    assert "__version__" in wf
    assert "gh release create" in wf
    assert "contents: write" in wf
