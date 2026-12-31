"""Parasang on Windows: starting it, the Start menu, the login, and removing it.

    start.pyw                       start the app; goes back to the version before if it can't
    start.pyw --uninstall           ask what to do with the history, then remove the app
              --quiet               don't ask, keep the history
              --purge               don't ask, delete the history too

src/parasang/system/install.py uses this as a module and puts a copy beside the app as start.pyw, so both still
work when the app itself is broken. So: standard library only, and nothing from the package.

The folder is %LOCALAPPDATA%\\parasang (what is in it: src/parasang/system/updates.py). It has a Python of its own,
the signed one from python.org. There is no .exe of ours, because Windows blocks unknown ones
where Smart App Control is on. The data is in %APPDATA%\\parasang and stays when the app goes.
"""
import ctypes
import os
import subprocess
import sys
import time
import uuid

NAME = "Parasang"
HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = "@MAIN@"                     # written by install.py: what starts a version
ANSWERED = 75                       # it ended, but not because it is broken
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
SWITCHES = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
APPS = r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + NAME
QUIET = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ALONE = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


def console_python():
    """python.exe of this Python: pythonw.exe has nowhere to print to."""
    path = os.path.join(os.path.dirname(sys.executable), "python.exe")
    return path if os.path.isfile(path) else sys.executable


def windowless_python():
    path = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return path if os.path.isfile(path) else sys.executable


def data_file():
    """As in src/parasang/system/platform.py."""
    roaming = os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")
    return os.environ.get("PARASANG_DATA") or os.path.join(roaming, "parasang", "data.json")


def places(root):
    roaming = os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")
    return {"start": os.path.join(root, "start.pyw"),
            "icon": os.path.join(root, "parasang.ico"),
            "menu": os.path.join(roaming, "Microsoft", "Windows", "Start Menu", "Programs",
                                 f"{NAME}.lnk")}


def patiently(do, *args, wait=8.0):
    """Do something with files. A virus scanner may hold a new file for a moment."""
    until = time.monotonic() + wait
    while True:
        try:
            return do(*args)
        except PermissionError:
            if time.monotonic() > until:
                raise
            time.sleep(0.2)


# ── the Start menu, the login, the list of apps ────────────────────────

def _call(thing, number, *args):
    """Call a method of a COM object. args: (type, value). Raises OSError."""
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    kind = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *(t for t, _ in args))
    return kind(table[number])(thing, *(v for _, v in args))


def shortcut(path, target, arguments, folder, icon, about):
    """Write a .lnk file, through IShellLinkW and IPersistFile."""
    def guid(text):
        return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)
    text, number = ctypes.c_wchar_p, ctypes.c_int
    ole = ctypes.OleDLL("ole32")
    ole.CoInitialize(None)
    link, file = ctypes.c_void_p(), ctypes.c_void_p()
    # Held in a variable: only its address is passed on below, which keeps nothing alive.
    persist_file = guid("0000010B-0000-0000-C000-000000000046")
    ole.CoCreateInstance(guid("00021401-0000-0000-C000-000000000046"), None, 1,
                         guid("000214F9-0000-0000-C000-000000000046"), ctypes.byref(link))
    try:
        _call(link, 20, (text, target))
        _call(link, 11, (text, arguments))
        _call(link, 9, (text, folder))
        _call(link, 17, (text, icon), (number, 0))
        _call(link, 7, (text, about))
        _call(link, 0, (ctypes.c_void_p, ctypes.addressof(persist_file)),
              (ctypes.c_void_p, ctypes.addressof(file)))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        _call(file, 6, (text, path), (number, 1))
    finally:
        for thing in (file, link):
            if thing:
                table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
                ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(thing)


def _value(key, name):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def starts_at_login():
    """Whether it does. Windows keeps its own switch (Task Manager, Settings) beside the entry:
    a number that is odd when it is off."""
    switch = _value(SWITCHES, NAME)
    return _value(RUN, NAME) is not None and not (isinstance(switch, bytes) and switch and switch[0] & 1)


def start_at_login(on, root=HERE):
    """Raises OSError if it can't be set."""
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if on:
            command = subprocess.list2cmdline([windowless_python(), places(root)["start"]])
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command)
        elif _value(RUN, NAME) is not None:
            winreg.DeleteValue(key, NAME)
    if _value(SWITCHES, NAME) is not None:      # the choice made here is the newer one
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SWITCHES, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, NAME)


def write_places(root, version, first_time):
    """The Start menu, the login and Settings > Apps. start.pyw and the icon are there already."""
    import winreg
    where, python = places(root), windowless_python()
    shortcut(where["menu"], python, subprocess.list2cmdline([where["start"]]), root, where["icon"],
             "A focus timer in pixel art")
    if first_time:
        start_at_login(True, root)
    elif _value(RUN, NAME) is not None:         # not there: the user removed it
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ,
                              subprocess.list2cmdline([python, where["start"]]))
    remove = subprocess.list2cmdline([python, where["start"], "--uninstall"])
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APPS) as key:
        for name, value in (("DisplayName", NAME), ("DisplayVersion", version),
                            ("DisplayIcon", where["icon"]), ("Publisher", "Ahmed Idani"),
                            ("InstallLocation", root), ("UninstallString", remove),
                            ("QuietUninstallString", remove + " --quiet"),
                            ("URLInfoAbout", "https://github.com/Ahmed-Idani/parasang")):
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for name, value in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", 260 * 1024)):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)


def problem():
    """Why this Windows can't run it, or ""."""
    if sys.getwindowsversion().build < 17763:
        return "This Windows is too old for Parasang: it needs Windows 10 from 2018 or newer."
    return ""


# ── the running app ────────────────────────────────────────────────────

LOCK_AT = 1 << 20                   # the locked byte; the process id stands at the beginning


def lock(fd):
    """Lock an open file for this process. Raises OSError if somebody else has it."""
    import msvcrt
    os.lseek(fd, LOCK_AT, os.SEEK_SET)
    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)


def running():
    """The process id of the app that uses the data, or 0."""
    try:
        fd = os.open(data_file() + ".lock", os.O_RDWR | os.O_BINARY)
    except OSError:
        return 0
    try:
        lock(fd)
        return 0
    except OSError:
        os.lseek(fd, 0, os.SEEK_SET)
        number = os.read(fd, 20).strip()
        return int(number) if number.isdigit() else -1
    finally:
        os.close(fd)                # frees the lock, too


def ask_to_close():
    """Tell the running app to save and close (src/parasang/qt/app.py listens). False if nobody hears it."""
    try:
        with open(rf"\\.\pipe\parasang-{os.environ.get('USERNAME') or 'user'}", "r+b", buffering=0) as pipe:
            pipe.write(b"close")
        return True
    except OSError:
        return False


def _end(pid):
    """End a process that does not listen, if it is a Python."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    process = kernel.OpenProcess(0x1001, False, pid)        # end it, and ask what it is
    if not process:
        return
    process = ctypes.c_void_p(process)
    name, size = ctypes.create_unicode_buffer(1024), ctypes.c_uint(1024)
    if kernel.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size)) \
            and os.path.basename(name.value).lower().startswith("python"):
        kernel.TerminateProcess(process, 0)
    kernel.CloseHandle(process)


def close_running():
    """Ask it to close, which saves the running timer. Ended only if it does not listen."""
    for wait in (10, 3):
        pid = running()
        if not pid:
            return
        if wait == 10:
            ask_to_close()
        elif pid > 0:
            _end(pid)
        until = time.monotonic() + wait
        while running() and time.monotonic() < until:
            time.sleep(0.1)


# ── start.pyw ──────────────────────────────────────────────────────────

def say(text, kind=0x40):
    """A message box; 0x40000 keeps it in front. Returns the number of the button."""
    return ctypes.windll.user32.MessageBoxW(None, text, NAME, kind | 0x40000)


def _main_in(app):
    path = os.path.join(app, *MAIN.split("/"))
    return path if os.path.isfile(path) else None


def _remove(path):
    import shutil
    shutil.rmtree(path, ignore_errors=True)


def _go_back(root):
    app, previous, failed = (os.path.join(root, n) for n in ("app", "app.previous", "app.failed"))
    if not _main_in(previous):
        return False
    if os.path.lexists(app):
        _remove(failed)
        patiently(os.rename, app, failed)
    patiently(os.rename, previous, app)
    return True


def _alone(root):
    """A lock to hold while a version is on trial, or None if another start holds it."""
    f = open(os.path.join(root, "start.lock"), "a+b")
    try:
        lock(f.fileno())
    except OSError:
        f.close()
        return None
    return f


def start(root=HERE, args=()):
    """start.sh for Windows. An update is on trial (app/trial) until it has run for a minute."""
    app, previous = os.path.join(root, "app"), os.path.join(root, "app.previous")
    trial, errors = os.path.join(app, "trial"), os.path.join(root, "errors.txt")
    home = os.path.expanduser("~")              # not the app's folder: it could not be renamed
    news = ""
    if not _main_in(app) and not _go_back(root):
        say(f"{NAME} is not completely installed. Run the install command again.", 0x10)
        return 1
    # Somebody who clicks the icon five times makes one try, not five: the first holds this lock.
    alone = _alone(root) if os.path.isfile(trial) and _main_in(previous) and not args else None
    if alone:
        with open(trial, encoding="ascii", errors="replace") as f:
            starts = f.read().strip()
        starts = int(starts) if starts.isdigit() else 0
        if starts < 3:
            with open(trial, "w", encoding="ascii") as f:
                f.write(f"{starts + 1}\n")
            with open(errors, "wb") as f:
                code = subprocess.run([sys.executable, _main_in(app)], cwd=home, stderr=f,
                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL).returncode
            if code in (0, ANSWERED):
                if os.path.isfile(trial):       # closed early: says nothing about this version
                    with open(trial, "w", encoding="ascii") as f:
                        f.write(f"{starts}\n")
                return 0
            # Ended from outside (Task Manager) it says nothing, and only this start counts.
            crashed = os.path.getsize(errors) > 0 or code >= 0xC0000000
            if not os.path.isfile(trial) or not crashed:
                return code
        if _go_back(root):
            try:                                # beside what it is about, as on Linux
                patiently(os.replace, errors, os.path.join(root, "app.failed", "errors.txt"), wait=2)
            except OSError:
                pass
            news = f"The new {NAME} did not start, so the old one is back. Nothing is lost."
        alone.close()
    subprocess.Popen([sys.executable, _main_in(app), *args], cwd=home, creationflags=ALONE,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if news:
        say(news)
    return 0


def uninstall(root=HERE, args=()):
    """Remove the app. The history goes only if somebody says so."""
    import winreg
    purge = "--purge" in args
    if not purge and "--quiet" not in args:
        answer = say(f"Remove {NAME}?\n\nYes: remove it, and delete my history. It can't be brought back."
                     f"\nNo: remove it, and keep my history in {os.path.dirname(data_file())}"
                     "\nCancel: change nothing.",
                     0x3 | 0x20 | 0x100)        # yes, no, cancel; "no" is chosen
        if answer not in (6, 7):
            return 1
        purge = answer == 6
    close_running()
    for key, name in ((RUN, NAME), (SWITCHES, NAME)):
        if _value(key, name) is not None:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, name)
    where = places(root)
    if os.path.isfile(where["menu"]):
        os.remove(where["menu"])
    try:
        ours = [n for n in os.listdir(root) if n in ("app", "libs", "update", "update.lock", "last-check",
                "errors.txt", "start.lock", "start.pyw", "parasang.ico") or n.startswith(("app.", "python-", "download-"))]
    except OSError:
        ours = []
    for name in ours:
        path = os.path.join(root, name)
        if os.path.isdir(path) and not name.startswith("python-"):
            _remove(path)
    data = os.path.dirname(data_file())
    if purge and os.path.basename(data) == "parasang":
        _remove(data)
    else:
        try:
            os.remove(data_file() + ".lock")
        except OSError:
            pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, APPS)
    except OSError:
        pass
    # This Python can't delete itself. Something of Windows does it, once we are gone. A message of ours
    # that nobody has closed would keep Python in use, and only half of it would go: it is ended first.
    left = [os.path.join(root, n) for n in ours if os.path.lexists(os.path.join(root, n))]
    script = ("Wait-Process -Id $env:PARASANG_PID -Timeout 20 -ErrorAction SilentlyContinue; "
              "foreach ($i in 1..30) { "
              "Get-Process python, pythonw -ErrorAction SilentlyContinue | "
              "Where-Object { $_.Path -and (Split-Path (Split-Path $_.Path)) -eq $env:PARASANG_ROOT } | "
              "Stop-Process -Force -ErrorAction SilentlyContinue; Start-Sleep 1; "
              "$left = $env:PARASANG_GONE -split '\\|' | Where-Object { Test-Path -LiteralPath $_ }; "
              "if (-not $left) { break }; "
              "$left | ForEach-Object { Remove-Item -LiteralPath $_ -Recurse -Force -ErrorAction SilentlyContinue } }; "
              "if (-not (Get-ChildItem -LiteralPath $env:PARASANG_ROOT -Force)) "
              "{ Remove-Item -LiteralPath $env:PARASANG_ROOT -Force }")
    subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                     env=dict(os.environ, PARASANG_ROOT=root, PARASANG_GONE="|".join(left),
                              PARASANG_PID=str(os.getpid())),
                     cwd=os.environ.get("SystemRoot"), creationflags=QUIET, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--uninstall"]:
        sys.exit(uninstall(args=sys.argv[2:]))
    sys.exit(start(args=sys.argv[1:]))
