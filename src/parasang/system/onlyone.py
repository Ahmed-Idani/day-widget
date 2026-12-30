"""One Parasang at a time on a data file. Standard library only.

It keeps the data in memory and writes the whole file, so two of them on one
data.json would undo each other's changes. So whoever shows the window holds a
lock on data.json.lock. The kernel frees it when that program ends, even in a
crash. A second one asks the first to close (SIGTERM) and waits for the lock:
the last one opened wins. Every change is saved when it is made, so closing
loses nothing.
"""
import os
import signal
import time

from parasang import NAME
from parasang.system import windows

try:
    import fcntl
except ImportError:                 # Windows: windows.lock() does it
    fcntl = None

BUSY = f"Another {NAME} is using your data and did not close. Close it and start again."
PROGRAMS = (b"parasang/__main__.py", b"-m\0parasang")
_held = {}                          # path of a lock -> its open file, until this program ends


def ask_to_close(pid):
    """Ask the Parasang with this process id to close. False if it is not one."""
    if fcntl is None:
        return windows.ask_to_close()
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            command = f.read()
        if pid == os.getpid() or not any(p in command for p in PROGRAMS):
            return False            # an old number that belongs to something else now
        os.kill(pid, signal.SIGTERM)
        return True
    except OSError:
        return False


def _owner(fd):
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        return int(os.read(fd, 20))
    except ValueError:              # it has the lock but did not write its number yet
        return 0


def take(data_path, wait=8.0):
    """Become the one Parasang that uses this data file. False if another one stays.

    A place where locks don't work (some network folders) does not stop it.
    """
    path = os.path.abspath(data_path) + ".lock"
    if path in _held:
        return True
    try:
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    except OSError:
        return True
    asked, until = set(), time.monotonic() + wait
    while True:
        try:
            if fcntl is None:
                windows.lock(fd)
            else:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except (BlockingIOError, PermissionError):
            pid = _owner(fd)
            if pid and pid not in asked:
                asked.add(pid)
                ask_to_close(pid)
            if time.monotonic() > until:
                os.close(fd)
                return False
            time.sleep(0.05)
        except OSError:
            break
    _held[path] = fd
    try:
        if fcntl is None:           # Windows can't shorten a file that is locked: spaces over the old number
            number = b"%-20d" % os.getpid()
        else:
            os.ftruncate(fd, 0)
            number = b"%d" % os.getpid()
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, number)
    except OSError:
        pass                        # disk full: the lock itself still holds
    return True
