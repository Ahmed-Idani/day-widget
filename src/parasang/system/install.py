"""Putting a release in place: `python3 day_widget.py --install`, run from the release itself.

install.sh runs it after downloading a release, and so does the running program
when somebody clicks update (updates.Updater). Standard library only.

At every moment a complete version is installed and the data is safe, also if this
is killed or the disk gets full. Everything is made ready beside the version in use:

1. look: Python, the C library, the free space
2. get the libraries (PySide6, from PyPI, checksums from requirements.txt)
3. copy the release to app.new/ and try it on a copy of the data
4. copy the data to backup/before-VERSION/
5. change over: close the running one, app/ becomes app.previous/, app.new/ becomes app/
6. start it. start.sh goes back to app.previous/ if it does not start; settle()
   ends the trial after a minute and removes the version before.

What a caller may rely on, also an older version calling a newer one: every line on
stdout is for people, the last one is the reason if the exit code is not 0. With
--from-app the line updates.RESTARTING means: ready, close now.
"""
import errno
import glob
import json
import os
import platform
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

from parasang.system import updates
from parasang.system import windows
from parasang.system.platform import data_path
from parasang.system.windows import patiently

START_SCRIPT = "start.sh"            # both only in a release, not in app/
ICON = "assets/logo/icon.svg"
WINDOWS_ICON = "assets/logo/icon.ico"
WINDOWS = sys.platform == "win32"

PYPI = "https://pypi.org/pypi"
GLIBC = {"x86_64": (2, 34), "aarch64": (2, 39)}     # what the pinned PySide6 is built for
SPACE = 450                         # MB: PySide6 takes 250, its download 85
APP_ID = "io.github.ahmed_idani.DayWidget"          # Parasang was called Day: the ids stay
LOGIN_KEYS = ("Name", "GenericName", "Comment", "Icon", "Keywords")
UNCHANGED = "Nothing was changed."


class Stop(Exception):
    """The reason to stop, for people. Exit code 3: system packages are missing."""

    def __init__(self, reason, code=1):
        super().__init__(reason)
        self.code = code


# ── 1. look first ──────────────────────────────────────────────────────

def look(root, source):
    """Stop if this computer can't run the release, before anything is downloaded."""
    machine = platform.machine()
    if WINDOWS:
        why = windows.problem()
        if not why and machine != "AMD64":
            why = f"Parasang does not run on this kind of processor yet ({machine})."
        if why:
            raise Stop(f"{why} {UNCHANGED}")
        return enough_space(root, source)
    if machine not in GLIBC:
        raise Stop(f"Parasang does not run on this kind of processor ({machine}). {UNCHANGED}")
    try:
        name, version = os.confstr("CS_GNU_LIBC_VERSION").split()
        have = tuple(int(n) for n in version.split(".")[:2])
    except (AttributeError, ValueError, OSError):
        raise Stop(f"Parasang needs a system with glibc. {UNCHANGED}") from None
    if have < GLIBC[machine]:
        raise Stop("This system is too old for Parasang (glibc {}.{}, it needs {}.{}). {}".format(
            *have, *GLIBC[machine], UNCHANGED))
    enough_space(root, source)


def enough_space(root, source):
    need = 50 if os.path.isdir(libraries_of(root, source)) else SPACE
    free = shutil.disk_usage(root).free // 1024**2
    if free < need:
        raise Stop(f"Parasang needs {need} MB of free space, there are {free}. {UNCHANGED}")


# ── 2. the libraries ───────────────────────────────────────────────────

def libraries_of(root, source):
    """Where the libraries of the release in `source` are, once it is installed in root."""
    return os.path.join(root, "libs", os.path.basename(updates.library_folder(source)))


def pinned(source):
    """[(name, version, {sha256, …})] from requirements.txt."""
    text = " ".join(updates.requirement_lines(source))
    found = re.findall(r"([A-Za-z0-9_.-]+)==([0-9.]+)((?:[ \\]+--hash=sha256:[0-9a-f]{64})+)", text)
    if not found or len(found) != text.count("=="):
        raise Stop(f"The release's {updates.REQUIREMENTS} is not valid. {UNCHANGED}")
    return [(name, version, set(re.findall(r"[0-9a-f]{64}", sums))) for name, version, sums in found]


def fits(filename, machine):
    """Whether a wheel is for this kind of computer (look() checked the C library)."""
    if WINDOWS:
        return filename.endswith("-win_amd64.whl")
    return bool(re.search(r"-manylinux\w*_%s(\.\w+)*\.whl$" % re.escape(machine), filename))


def get_libraries(root, source, progress, opener=None):
    """Download and unpack what requirements.txt pins. The folder is complete or not there."""
    folder = libraries_of(root, source)
    if os.path.isdir(folder):
        return folder
    opener = opener or urllib.request.build_opener(updates._HttpsOnly)
    version = updates.version_in(source)
    part = folder + ".part"
    os.makedirs(part)
    wheels = []
    try:
        for name, wanted, sums in pinned(source):
            listing = updates._Buffer()
            updates.fetch(opener, f"{PYPI}/{name}/{wanted}/json", version, 30, 4 * 1024**2, listing)
            files = [f for f in json.loads(listing.text())["urls"]
                     if f["digests"]["sha256"] in sums and fits(f["filename"], platform.machine())]
            if not files:
                raise Stop(f"There is no {name} for this computer. {UNCHANGED}")
            wheels.append((files[0]["url"], files[0]["digests"]["sha256"], int(files[0]["size"])))
        total, before = sum(size for *_, size in wheels), 0
        for url, wanted, size in wheels:
            with tempfile.TemporaryFile(dir=part) as f:
                got = updates.fetch(opener, url, version, 30, size, f,
                                    lambda n: progress(100 * (before + n) // total))
                if got != wanted:
                    raise Stop(f"The download is damaged (wrong checksum). {UNCHANGED} Try again.")
                before += size
                with zipfile.ZipFile(f) as wheel:       # leaves out '..' and absolute paths
                    wheel.extractall(part)
        sync()                   # after a power cut a complete name means complete files
        patiently(os.rename, part, folder)
    except zipfile.BadZipFile:
        raise Stop(f"The download is damaged. {UNCHANGED} Try again.") from None
    except updates._NET_ERRORS as e:
        if getattr(e, "errno", None) in (errno.ENOSPC, errno.EDQUOT, errno.EACCES, errno.EROFS):
            raise
        raise Stop(f"Could not download PySide6. {UNCHANGED} Check your connection and try again."
                   ) from None
    finally:
        shutil.rmtree(part, ignore_errors=True)
    return folder


def missing_packages(libraries):
    """Libraries PySide6 wants from the system and doesn't find, e.g. libxcb-cursor.so.0."""
    if WINDOWS:
        return []                   # they come with PySide6
    qt = os.path.join(libraries, "PySide6")
    files = [os.path.join(qt, f) for f in (
        "QtWidgets.abi3.so", "QtNetwork.abi3.so", "QtDBus.abi3.so", "Qt/plugins/platforms/libqxcb.so")]
    try:
        out = subprocess.run(["ldd", *files], capture_output=True, text=True,
                             env=dict(os.environ, LC_ALL="C")).stdout
    except OSError:
        return []                   # no ldd: trying the release will tell
    return sorted(set(re.findall(r"^\s*(\S+) => not found", out, re.M)))


def sync():
    if hasattr(os, "sync"):           # Windows has none; NTFS keeps the order of names itself
        os.sync()


# ── 3. the release, tried ──────────────────────────────────────────────

def remove(path):
    """Remove a folder. Its name is free at once, so nobody ever finds half of it."""
    if os.path.lexists(path):
        old = path + ".old"
        shutil.rmtree(old, ignore_errors=True)
        try:
            patiently(os.rename, path, old)
        except OSError:
            old = path
        shutil.rmtree(old, ignore_errors=True)


def copy_release(source, new):
    try:
        files = updates.app_files(source)
    except ValueError as e:
        raise Stop(f"The release's file list is not valid ({e}). {UNCHANGED}") from None
    if updates.MAIN not in files:
        raise Stop(f"The release's file list leaves out {updates.MAIN}. {UNCHANGED}")
    for rel in files:
        target = os.path.join(new, *rel.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(os.path.join(source, *rel.split("/")), target)
        os.chmod(target, 0o755 if rel == updates.MAIN else 0o644)


def data_files():
    """The data, without account.json: a key to sign in is not worth a second copy."""
    folder = os.path.dirname(data_path())
    return [f for f in sorted({data_path(), *glob.glob(os.path.join(glob.escape(folder), "*.json"))})
            if os.path.isfile(f) and os.path.basename(f) != "account.json"]


def try_it(app, libraries):
    """Start the new version on a copy of the data, and Qt on the screen that is there.

    No window appears. Finds missing system libraries, a missing XWayland, and
    data that the new version can't read.
    """
    with tempfile.TemporaryDirectory(prefix="parasang-") as tmp:
        for path in data_files():
            shutil.copy(path, tmp)
        env = {k: v for k, v in os.environ.items() if not k.startswith("DAY_WIDGET_")}
        env["DAY_WIDGET_DATA"] = os.path.join(tmp, os.path.basename(data_path()))
        picture = os.path.join(tmp, "picture.png")
        tries = [[sys.executable, updates.main_file(app), "--snapshot", picture]]
        if has_screen():
            if not WINDOWS:
                env.setdefault("QT_QPA_PLATFORM", "xcb")        # as src/parasang/qt/app.py: XWayland
            tries.append([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]);"
                          "from PySide6.QtWidgets import QApplication; QApplication([])", libraries])
        for command in tries:
            try:
                out = subprocess.run(command, env=env, cwd=tmp, stdin=subprocess.DEVNULL,
                                     capture_output=True, text=True, errors="replace", timeout=90,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired:
                raise Stop(f"The new version hangs on this computer. {UNCHANGED}") from None
            if out.returncode != 0:
                said = [line for line in out.stderr.splitlines() if line.strip()]
                raise Stop("\n".join(said[-8:] + [f"The new version does not start here. {UNCHANGED}"]))
        if not os.path.isfile(picture):
            raise Stop(f"The new version does not start here. {UNCHANGED}")


# ── 4. the data ────────────────────────────────────────────────────────

def back_up(version):
    """Copy the data to backup/before-VERSION/. The first copy stays: a second run of
    the same update would save what the new version already changed."""
    folder = os.path.join(os.path.dirname(data_path()), "backup", f"before-{version}")
    files = data_files()
    if not files or os.path.isdir(folder):
        return
    part = folder + ".part"
    shutil.rmtree(part, ignore_errors=True)
    os.makedirs(part, mode=0o700)
    for path in files:
        shutil.copy2(path, part)
    patiently(os.rename, part, folder)


# ── 5. changing over ───────────────────────────────────────────────────

def places():
    """The files outside the app's folder: start script, icon, menu entry, login entry, …"""
    home = os.path.expanduser("~")
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    return {"start": os.path.join(home, ".local", "bin", "day-widget"),
            "icon": os.path.join(data, "icons", "hicolor", "scalable", "apps", f"{APP_ID}.svg"),
            "menu": os.path.join(data, "applications", f"{APP_ID}.desktop"),
            "menu of the preview": os.path.join(data, "applications", f"{APP_ID}.New.desktop"),
            "login": os.path.join(config, "autostart", f"{APP_ID}.desktop")}


def write(path, text, mode=0o644):
    """Replace a file in one step: the old text or the new one, never half."""
    path = os.path.realpath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    part = path + ".part"
    try:
        with open(part, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(part, mode)
        os.replace(part, path)
    except OSError:
        if os.path.lexists(part):
            os.remove(part)
        raise


def desktop_entry(start):
    if re.search(r"\s", start):
        start = f'"{start}"'
    return f"""[Desktop Entry]
Type=Application
Name=Parasang
GenericName=Focus timer
Comment=A focus timer in pixel art. It was called Day before.
Exec={start}
Icon={APP_ID}
Terminal=false
Categories=Utility;
Keywords=day;focus;timer;pomodoro;widget;
StartupNotify=false
"""


def login_entry(old, entry):
    """The login entry with the new texts. All the rest stays as it is: whether it is
    switched on is the user's choice."""
    if not re.search(r"^Exec=", old or "", re.M):
        return entry + "X-GNOME-Autostart-enabled=true\n"           # new, or a damaged one
    texts = dict(line.split("=", 1) for line in entry.splitlines() if "=" in line)
    return "".join(f"{key}={texts[key]}\n" if key in LOGIN_KEYS else line
                   for line in old.splitlines(keepends=True) for key in [line.split("=", 1)[0]])


def write_places(root, source, first_time):
    if WINDOWS:
        return write_windows_places(root, source, first_time)
    where = places()
    with open(os.path.join(source, START_SCRIPT), encoding="utf-8") as f:
        script = f.read()
    write(where["start"], script.replace("@ROOT@", shlex.quote(root))
          .replace("@PYTHON@", shlex.quote(sys.executable))
          .replace("@MAIN@", shlex.quote(updates.MAIN))
          .replace("@OLD_MAIN@", shlex.quote(updates.OLD_MAIN)), 0o755)
    with open(os.path.join(source, *ICON.split("/")), encoding="utf-8") as f:
        write(where["icon"], f.read())
    entry = desktop_entry(where["start"])
    write(where["menu"], entry)
    try:
        with open(where["login"], encoding="utf-8", errors="surrogateescape") as f:
            old = f.read()
    except FileNotFoundError:
        old = None
    if old is not None or first_time:       # not there after an update: the user removed it
        write(where["login"], login_entry(old, entry))
    if os.path.lexists(where["menu of the preview"]):
        os.remove(where["menu of the preview"])
    for command in (["update-desktop-database", "-q", os.path.dirname(where["menu"])],
                    ["gtk-update-icon-cache", "-q", "-t", where["icon"].rsplit("/scalable/", 1)[0]]):
        if shutil.which(command[0]):
            subprocess.run(command, check=False, capture_output=True)


def write_windows_places(root, source, first_time):
    """start.pyw is a copy of src/parasang/system/windows.py that knows the file to start."""
    where = windows.places(root)
    with open(windows.__file__, encoding="utf-8") as f:
        write(where["start"], f.read().replace("@MAIN@", updates.MAIN))
    part = where["icon"] + ".part"
    shutil.copyfile(os.path.join(source, *WINDOWS_ICON.split("/")), part)
    os.replace(part, where["icon"])
    windows.write_places(root, updates.version_in(source), first_time)


def running(root):
    """Process ids of the installed Parasang, or Day, whichever version."""
    mains = {os.fsencode(os.path.join(root, "app", name)) for name in (updates.MAIN, updates.OLD_MAIN)}
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if os.stat(f"/proc/{pid}").st_uid != os.getuid():
                continue
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                words = f.read().split(b"\0")
        except OSError:
            continue
        if len(words) > 1 and b"python" in os.path.basename(words[0]) \
                and words[1] in mains and int(pid) != os.getpid():
            found.append(int(pid))
    return found


def close_running(root):
    """Ask it to close, which saves the running timer. Killed only if it does not listen."""
    if WINDOWS:
        return windows.close_running()
    for sign, wait in ((signal.SIGTERM, 10), (getattr(signal, "SIGKILL", signal.SIGTERM), 2)):
        for pid in running(root):
            try:
                os.kill(pid, sign)
            except OSError:
                pass
        until = time.monotonic() + wait
        while running(root):
            if time.monotonic() > until:
                break
            time.sleep(0.05)
        else:
            return


def complete(app):
    """Whether a version can be started. The installers up to 0.4.1 deleted app/ first and
    copied MANIFEST.txt last, so a copy that was cut short has none (0.2.0 never had one)."""
    version = updates.parse_version(updates.version_in(app))
    return version is not None and (version < (0, 3, 0)
                                    or os.path.isfile(os.path.join(app, updates.MANIFEST)))


def change_over(root):
    """app.new/ becomes app/. start.sh finds a version to start at every point of this."""
    app, new, previous = (os.path.join(root, "app" + end) for end in ("", ".new", ".previous"))
    on_trial = os.path.exists(os.path.join(app, "trial")) and complete(previous)
    keep = complete(app) and not on_trial       # never swap a version that works for one on trial
    if keep or complete(previous):
        with open(os.path.join(new, "trial"), "w") as f:
            f.write("0\n")
    sync()                       # the new files are on the disk before their names are
    if keep:
        remove(previous)
        patiently(os.rename, app, previous)
    else:
        remove(app)
    patiently(os.rename, new, app)
    remove(os.path.join(root, "app.failed"))


# ── 6. afterwards ──────────────────────────────────────────────────────

def start():
    if WINDOWS:
        subprocess.Popen([windows.windowless_python(), windows.places(os.path.dirname(
            updates.default_app_dir()))["start"]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=windows.ALONE, cwd=os.path.expanduser("~"))
        return
    subprocess.Popen([places()["start"]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True, cwd=os.path.expanduser("~"))


def settle(root=None):
    """This version has run for a minute: it stays. Removes what only the update needed."""
    root = root or os.path.dirname(updates.default_app_dir())
    try:
        with updates.only_one(root):
            trial = os.path.join(root, "app", "trial")
            if os.path.exists(trial):
                os.remove(trial)
            clean(root, previous=True)
    except (updates.Busy, OSError):
        pass                        # the next start does it


def clean(root, previous=False):
    """Remove what updates left behind. With `previous` also the way back."""
    app = os.path.join(root, "app")
    names = ["app.new", "app.new.old", "app.old", "app.previous.old", "app.failed.old"]
    keep = [libraries_of(root, a) for a in (app, app + ".previous") if os.path.isdir(a)]
    if previous:
        names += ["app.previous", "update", "venv"]     # venv: the preview in 0.4
        keep = [libraries_of(root, app)]
    for name in names:
        remove(os.path.join(root, name))
    for path in glob.glob(os.path.join(glob.escape(root), "libs", "*")):
        if path not in keep and (previous or path.endswith((".part", ".old"))):
            remove(path)


# ── all of it ──────────────────────────────────────────────────────────

def install(source, say, progress, from_app=False, launch=True):
    """Steps 1 to 6 for the release in `source`. Raises Stop; nothing was changed then."""
    version = updates.version_in(source)
    app = updates.default_app_dir()
    root = os.path.dirname(app)
    new = app + ".new"
    try:
        os.makedirs(root, exist_ok=True)
        if updates.parse_version(version) is None:
            raise Stop(f"The release has no version number. {UNCHANGED}")
        if os.path.realpath(data_path()).startswith(os.path.realpath(app) + os.sep):
            raise Stop(f"Your data is inside the app's folder ({app}). Move it first. {UNCHANGED}")
        with updates.only_one(root):
            old = updates.version_in(app)
            first_time = not (os.path.lexists(app) or os.path.lexists(app + ".previous"))
            clean(root)
            look(root, source)
            if not os.path.isdir(libraries_of(root, source)):
                say("Downloading PySide6, what Parasang is drawn with (85 MB)")
            libraries = get_libraries(root, source, progress)
            missing = missing_packages(libraries)
            if missing:
                raise Stop(f"System libraries are missing: {' '.join(missing)}", 3)
            say("Trying the new version on a copy of your data")
            copy_release(source, new)
            try_it(new, libraries)
            back_up(version)
            if from_app:
                print(updates.RESTARTING, flush=True)
                os.dup2(os.open(os.devnull, os.O_WRONLY), 1)    # nobody reads on from here
                os.dup2(1, 2)
                time.sleep(1)                                   # the caller returns from install()
            try:
                write_places(root, source, first_time)
                close_running(root)
                change_over(root)
            except OSError:
                if launch and complete(app):
                    start()                                     # what was open before
                raise
    except updates.Busy:
        raise Stop(updates.BUSY) from None
    except OSError as e:
        shutil.rmtree(new, ignore_errors=True)
        if e.errno in (errno.ENOSPC, errno.EDQUOT):
            raise Stop(f"The disk is full. {UNCHANGED}") from None
        raise Stop(f"{e.strerror or e}: {e.filename or root}. {UNCHANGED}") from None
    except Stop:
        shutil.rmtree(new, ignore_errors=True)
        raise
    if (updates.parse_version(old) or (1,)) < (1,):
        say("Day is called Parasang now. Your history is still here.")
    if not launch:
        return
    start()
    for _ in range(12):                     # a version that crashes does it in the first seconds
        time.sleep(0.5)
        if updates.version_in(app) != version:
            raise Stop("The new Parasang did not start, so the old one is back. Nothing is lost.")


def has_screen():
    return WINDOWS or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def main(args):
    from_app = "--from-app" in args
    bullet = "" if from_app else "  • "
    shown = [-1]

    def progress(percent):
        if percent == shown[0]:
            return
        shown[0] = percent
        if from_app:
            print(f"Downloading {percent}%", flush=True)
        elif sys.stdout.isatty():
            print(f"\r{bullet}{percent}%", end="\n" if percent >= 100 else "", flush=True)

    if WINDOWS:
        sys.stdout.reconfigure(encoding="utf-8")        # updates.Updater reads it so
    launch = "--no-start" not in args and has_screen()
    try:
        install(updates.HERE, lambda text: print(bullet + text, flush=True), progress, from_app, launch)
    except Stop as stop:
        print(bullet + str(stop), flush=True)
        if from_app and stop.code == 3:
            print("The new version needs system packages, so nothing was changed. "
                  f"Install it once in a terminal: {updates.COMMAND}")
        return stop.code
    return 0
