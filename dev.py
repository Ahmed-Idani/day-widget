#!/usr/bin/env python3
"""Everything you need to work on Parasang. Python 3.10 or newer, nothing else.

    python3 dev.py setup              once: makes .venv and installs what is pinned
    python3 dev.py run                start the app on made-up data
    python3 dev.py run --fresh        the same, from an empty file
    python3 dev.py test [...]         the tests, without a window; the rest goes to pytest
    python3 dev.py check              what CI checks first: lint, then all tests
    python3 dev.py coverage out/      which lines the tests run: pages to read, and the badge
    python3 dev.py picture out.png    draw the app into a file [page]

It never touches a Parasang you have installed: the data, the settings and the
account of these runs live in .dev/, and they have a user name of their own.
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(ROOT, ".venv")
DEV = os.path.join(ROOT, ".dev")
WINDOWS = sys.platform == "win32"
PYTHON = os.path.join(VENV, *(("Scripts", "python.exe") if WINDOWS else ("bin", "python")))

APP = ["-m", "parasang"]
CODE = ["src", "tests", "server", "dev.py"]
SCRIPTS = ["install.sh", "start.sh", "tests/clean_system.sh", "site/build.sh"]
TOOLS = ["pytest", "pytest-cov", "pytest-xdist", "pyflakes", "httpx"]
# What Qt and the tests need from a Linux system: (a file or a command, how Ubuntu calls it)
SYSTEM = (("libxcb-cursor.so.0", "libxcb-cursor0"), ("xvfb-run", "xvfb"), ("shellcheck", "shellcheck"))


def world(folder):
    """The environment for a run that must not meet the installed app."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PARASANG_")}
    env.update(PYTHONPATH=os.path.join(ROOT, "src"),
               PARASANG_DATA=os.path.join(folder, "data.json"),
               XDG_CONFIG_HOME=os.path.join(folder, "config"),      # "Start at login" writes here
               USER="parasang-dev", USERNAME="parasang-dev")        # one app at a time per user
    # The variables above are for this run only; what somebody sets on purpose wins.
    env.update({k: v for k, v in os.environ.items()
                if k.startswith("PARASANG_") and k != "PARASANG_DATA"})
    return env


def call(*command, env=None):
    return subprocess.run(command, cwd=ROOT, env=env).returncode


def missing():
    """Ubuntu's names of the system packages that are not there."""
    if not sys.platform.startswith("linux"):
        return []
    known = subprocess.run(["/sbin/ldconfig", "-p"], capture_output=True, text=True).stdout
    return [package for what, package in SYSTEM if what not in known and not shutil.which(what)]


def setup():
    if not os.path.exists(PYTHON):
        if call(sys.executable, "-m", "venv", VENV):
            print("Python can't make a venv here. On Ubuntu: sudo apt install python3-venv")
            return 1
    pip = [PYTHON, "-m", "pip", "--disable-pip-version-check", "install", "-q"]
    if call(*pip, "--require-hashes", "-r", "requirements.txt") \
            or call(*pip, "--require-hashes", "-r", "server/requirements.txt") or call(*pip, *TOOLS):
        return 1
    wanted = missing()
    if wanted:
        print("Not here yet, on Ubuntu: sudo apt install " + " ".join(wanted))
    print("Ready. Next: python3 dev.py run")
    return 0


def run(args):
    if "--fresh" in args:
        args = [a for a in args if a != "--fresh"]
        shutil.rmtree(DEV, ignore_errors=True)
    os.makedirs(DEV, exist_ok=True)
    return call(PYTHON, *APP, *args, env=world(DEV))


def test(args):
    folder = os.path.join(DEV, "tests")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    env = world(folder)
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
        env.pop(name, None)                     # nothing may open on your screen
    env["QT_QPA_PLATFORM"] = "offscreen"
    hidden = ["xvfb-run", "-a"] if shutil.which("xvfb-run") else []
    if not args:                                # all of them: side by side, a file stays together
        args = ["-n", str(max(1, min(6, (os.cpu_count() or 2) // 2))), "--dist", "loadfile"]
    return call(*hidden, PYTHON, "-m", "pytest", "-q", *args, env=env)


def check(args):
    bad = call(PYTHON, "-m", "pyflakes", *CODE)
    if shutil.which("shellcheck"):
        bad |= call("shellcheck", *SCRIPTS)
    else:
        print("shellcheck is not here, so the shell scripts were not checked. CI does it.")
    return test(args) or bad


BADGE = """<svg xmlns="http://www.w3.org/2000/svg" width="106" height="20" role="img" aria-label="coverage: {n}%">
<title>coverage: {n}%</title><clipPath id="r"><rect width="106" height="20" rx="3"/></clipPath>
<g clip-path="url(#r)"><rect width="63" height="20" fill="#555"/><rect x="63" width="43" height="20" fill="{colour}"/></g>
<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">
<text x="32" y="14">coverage</text><text x="84" y="14">{n}%</text></g></svg>
"""


def coverage(args):
    if not args:
        print("Where to? python3 dev.py coverage out/")
        return 2
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    report = os.path.join(DEV, "coverage.json")
    os.environ.setdefault("COVERAGE_CORE", "sysmon")        # much faster, from Python 3.12 on
    bad = test(["-n", str(max(2, min(6, (os.cpu_count() or 2) // 2))), "--dist", "load", "--cov", "--cov-report", f"html:{out}",
                "--cov-report", f"json:{report}", *args[1:]])
    with open(report, encoding="utf-8") as f:
        n = int(json.load(f)["totals"]["percent_covered"])
    with open(os.path.join(out, "badge.svg"), "w", encoding="utf-8") as f:
        f.write(BADGE.format(n=n, colour="#4c9a2a" if n >= 90 else "#c96a2b" if n >= 70 else "#b03a2e"))
    print(f"The tests run {n}% of the lines. Read more in {os.path.join(out, 'index.html')}")
    return bad


def picture(args):
    if not args:
        print("Where to? python3 dev.py picture out.png")
        return 2
    os.makedirs(DEV, exist_ok=True)
    return call(PYTHON, *APP, "--snapshot", os.path.abspath(args[0]), *args[1:], env=world(DEV))


def main(args):
    what, rest = (args[0], args[1:]) if args else ("", [])
    if what == "setup":
        return setup()
    jobs = {"run": run, "test": test, "check": check, "coverage": coverage, "picture": picture}
    if what not in jobs:
        print(__doc__.strip())
        return 0 if what in ("", "-h", "--help", "help") else 2
    if not os.path.exists(PYTHON):
        print("First: python3 dev.py setup")
        return 1
    try:
        return jobs[what](rest)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
