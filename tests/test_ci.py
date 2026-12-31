"""CI checks (no display): releases still run every check, and only a docs-only
pull request may skip the slow GUI jobs."""
import os
import re
import subprocess

import pytest

yaml = pytest.importorskip("yaml")

ROOT = os.path.join(os.path.dirname(__file__), "..")
NEEDS_GUI = os.path.join(ROOT, ".github", "needs-gui.sh")


def _workflow(name):
    with open(os.path.join(ROOT, ".github", "workflows", name), encoding="utf-8") as f:
        wf = yaml.safe_load(f)
    wf["on"] = wf.pop(True, wf.get("on"))       # YAML 1.1 reads the key `on` as True
    return wf


def _needs_gui(event, files=""):
    out = subprocess.run(["bash", NEEDS_GUI, event], input=files,
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


def test_ci_runs_on_main_pull_requests_releases_and_by_hand():
    on = _workflow("ci.yml")["on"]
    assert on["push"]["branches"] == ["main"]
    assert "pull_request" in on
    assert "workflow_call" in on            # release.yml calls it
    assert "workflow_dispatch" in on


def test_release_calls_ci_before_publishing():
    jobs = _workflow("release.yml")["jobs"]
    assert jobs["ci"]["uses"] == "./.github/workflows/ci.yml"
    assert jobs["release"]["needs"] == "ci"


def test_only_main_can_publish_the_server_image():
    wf = _workflow("image.yml")
    assert wf["on"]["push"]["branches"] == ["main"] and wf["permissions"] == {}
    assert "pull_request_target" not in wf["on"] and "workflow_dispatch" not in wf["on"]
    for name, job in wf["jobs"].items():
        if "write" in job["permissions"].values():
            assert job["if"] == "github.event_name == 'push' && github.ref == 'refs/heads/main'", name
            assert set(job["needs"]) == {"scan", "check"}, name


def test_everything_from_elsewhere_is_pinned():
    """A tag can be moved to something else overnight, a checksum can't."""
    folder = os.path.join(ROOT, ".github", "workflows")
    for name in sorted(os.listdir(folder)):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            text = f.read()
        for used in re.findall(r"uses: +(\S+)", text):
            assert used.startswith("./") or re.search(r"@[0-9a-f]{40}$", used), (name, used)
        assert "secrets." not in text.replace("secrets.GITHUB_TOKEN", ""), name


def test_only_pull_requests_are_cancelled():
    conc = _workflow("ci.yml")["concurrency"]
    assert conc["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
    assert "github.run_id" in conc["group"]      # main and releases: a group of their own


def test_slow_jobs_depend_only_on_the_changes_job():
    jobs = _workflow("ci.yml")["jobs"]
    for name in ("systems", "qt", "windows"):
        assert jobs[name]["needs"] == "changes", name
        assert jobs[name]["if"] == "needs.changes.outputs.gui == 'true'", name
    assert "fast" in jobs and "if" not in jobs["fast"]     # always runs
    steps = " ".join(s.get("run", "") for s in jobs["changes"]["steps"])
    assert "needs-gui.sh" in steps


def test_the_installer_is_tried_on_clean_systems():
    job = _workflow("ci.yml")["jobs"]["systems"]
    systems = {s.split(":")[0] for s in job["strategy"]["matrix"]["system"]}
    assert systems == {"ubuntu", "debian", "fedora"}
    assert "clean_system.sh" in " ".join(s.get("run", "") for s in job["steps"])


def test_the_names_the_rule_on_main_waits_for():
    """A matrix reports "name (value)", so a required check may not be one: it would never arrive."""
    jobs = _workflow("ci.yml")["jobs"]
    for name in ("fast", "server", "changes", "qt", "install", "windows"):
        assert "strategy" not in jobs[name] and "name" not in jobs[name], name


@pytest.mark.parametrize("changes, systems, green", [
    ("success", "success", True), ("success", "skipped", True), ("success", "failure", False),
    ("success", "cancelled", False), ("failure", "skipped", False), ("cancelled", "skipped", False)])
def test_install_is_green_only_if_all_systems_are(changes, systems, green):
    job = _workflow("ci.yml")["jobs"]["install"]
    assert job["if"] == "always()" and job["needs"] == ["changes", "systems"]
    done = subprocess.run(["bash", "-e", "-c", job["steps"][0]["run"]], env=dict(os.environ, CHANGES=changes, SYSTEMS=systems))
    assert (done.returncode == 0) == green


def test_fast_job_runs_test_files_that_exist():
    run = " ".join(s.get("run", "") for s in _workflow("ci.yml")["jobs"]["fast"]["steps"])
    files = re.findall(r"tests/test_\w+\.py", run)
    assert "tests/test_ci.py" in files and "tests/test_core.py" in files
    for f in files:
        assert os.path.exists(os.path.join(ROOT, f)), f


# Test files that need PySide6: they run in the qt job (elsewhere they skip themselves).
# Every other test file runs in the fast job.
NEEDS_QT = {"tests/test_qt_painter.py",
            "tests/test_qt_ui.py",
            "tests/test_qt_pages.py",
            "tests/test_qt_repaint.py",
            "tests/test_qt_sync.py",
            "tests/test_qt_tray.py",
            "tests/test_qt_tray_bus.py",
            "tests/test_qt_stage.py",
            "tests/test_qt_entry.py"}


def _test_files(job):
    run = " ".join(s.get("run", "") for s in _workflow("ci.yml")["jobs"][job]["steps"])
    return set(re.findall(r"tests/test_\w+\.py", run))


def test_every_test_file_runs_somewhere():
    """A new test file must join the fast or the qt job, not be skipped."""
    fast = _test_files("fast")
    every = {"tests/" + f for f in os.listdir(os.path.join(ROOT, "tests"))
             if re.fullmatch(r"test_\w+\.py", f)}
    assert every - NEEDS_QT == fast, (
        f"not in the fast job: {sorted(every - NEEDS_QT - fast)}; "
        f"listed but missing: {sorted(fast - every)}")
    assert _test_files("qt") == NEEDS_QT


@pytest.mark.parametrize("event", ["push", "workflow_call", "workflow_dispatch", "schedule"])
def test_anything_but_a_pull_request_runs_everything(event):
    assert _needs_gui(event, "README.md\n") == "true"


@pytest.mark.parametrize("files, gui", [
    ("README.md\n", "false"),
    ("README.md\nCONTRIBUTING.md\ndocs/desert.png\n.github/ISSUE_TEMPLATE/bug.md\n", "false"),
    ("site/index.html\nsite/app.js\n", "false"),
    ("README.md\nday_core.py\n", "true"),
    ("tests/test_core.py\n", "true"),
    ("install.sh\n", "true"),
    ("themes.py\n", "true"),
    ("start.sh\n", "true"),
    ("assets/logo/icon.svg\n", "true"),
    (".github/workflows/ci.yml\n", "true"),
    (".github/needs-gui.sh\n", "true"),
    ("something/new.txt\n", "true"),           # unknown files run everything
    ("diff failed\n", "true"),
    ("", "true"),                              # no file list: run everything
])
def test_pull_request_skips_gui_only_for_docs(files, gui):
    assert _needs_gui("pull_request", files) == gui
