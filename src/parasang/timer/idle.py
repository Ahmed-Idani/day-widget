"""How long nobody has touched the computer. Standard library only.

It learns one number, the seconds since the last key or mouse movement, and nothing about what
was pressed or where. It is asked only while the timer runs and the setting "Ask when away" is on.

    seconds = Idle(sources(...)).seconds()

A source is a function that answers seconds, or None when it can't tell. On Linux with GNOME the
desktop itself is asked over D-Bus (src/parasang/qt/idle.py), because on Wayland a program only sees what
happens in its own window. Without any source the answer is always 0: nobody is ever away.
"""
import ctypes
import ctypes.util
import os
import sys
import time

ASK_EVERY = 10                      # seconds an answer is used again


class Idle:
    def __init__(self, source=None, clock=time.monotonic):
        self.source, self.clock = source, clock
        self._asked, self._answer = float("-inf"), 0

    def seconds(self):
        if self.source is None:
            return 0
        now = self.clock()
        if now - self._asked >= ASK_EVERY:
            self._asked = now
            try:
                answer = self.source()
            except OSError:
                answer = None
            self._answer = answer if isinstance(answer, (int, float)) and answer >= 0 else 0
        return self._answer


def x11(env=None):
    """The screen saver extension of the X server, or None. Useless under Wayland, where the X
    server only knows of its own windows."""
    env = os.environ if env is None else env
    if not env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"):
        return None

    class Info(ctypes.Structure):
        _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                    ("til_or_since", ctypes.c_ulong), ("idle", ctypes.c_ulong),
                    ("event_mask", ctypes.c_ulong)]
    try:
        xlib, xss = ctypes.CDLL("libX11.so.6"), ctypes.CDLL("libXss.so.1")
    except OSError:
        return None
    xlib.XOpenDisplay.restype = ctypes.c_void_p
    xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
    xlib.XDefaultRootWindow.restype = ctypes.c_ulong
    xlib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    xss.XScreenSaverQueryExtension.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_int)] * 2
    xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Info)]
    display = xlib.XOpenDisplay(env["DISPLAY"].encode())
    a, b, info = ctypes.c_int(), ctypes.c_int(), Info()
    if not display or not xss.XScreenSaverQueryExtension(display, ctypes.byref(a), ctypes.byref(b)):
        return None
    root = xlib.XDefaultRootWindow(display)

    def ask():
        done = xss.XScreenSaverQueryInfo(display, root, ctypes.byref(info))
        return info.idle / 1000 if done else None
    return ask


def windows():
    class Last(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]
    last = Last(ctypes.sizeof(Last), 0)
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32

    def ask():
        if not user32.GetLastInputInfo(ctypes.byref(last)):
            return None
        return (kernel32.GetTickCount() - last.time) % 2 ** 32 / 1000    # both start again after 49 days
    return ask


def source(desktop=None, system=None):
    """The best source there is, or None. desktop: the one of the desktop (GNOME), or None."""
    system = sys.platform if system is None else system
    if system == "win32":
        return windows()
    if system.startswith("linux"):
        return desktop or x11()
    return None
