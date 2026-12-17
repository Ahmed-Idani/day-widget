"""Helper for test_ui_smoke: parks the mouse on a task row (with xdotool) and
prints how many enter/leave events arrive while it stays still. Should be 0."""
import collections
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import day_widget as w  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402

json.dump({"days": {}, "settings": {"theme": sys.argv[2], "anim": False}},
          open(sys.argv[1], "w"))
counts = collections.Counter()
app = w.DayApp(unique=False)


def walk(wd):
    yield wd
    if isinstance(wd, Gtk.Container):
        for c in wd.get_children():
            yield from walk(c)


def go(_a):
    app.do_activate()
    win = app.win
    win.store.add("Hover me", 2)
    win.refresh()
    win.move(100, 100)

    def start():
        for wd in walk(win):
            for sig in ("enter-notify-event", "leave-notify-event"):
                try:
                    wd.connect(sig, lambda *_: counts.update(["x"]) or False)
                except TypeError:
                    pass
        row = win.list.get_children()[0]
        wx, wy = win.get_position()
        y = row.translate_coordinates(win, 0, row.get_allocated_height() // 2)[1] + wy
        x0 = row.translate_coordinates(win, 0, 0)[0] + wx
        xs = list(range(x0 + 5, x0 + row.get_allocated_width() - 2, 8))
        worst = [0]

        def step(i=0):
            if i == len(xs):
                print(worst[0])
                app.quit()
                return False
            subprocess.run(["xdotool", "mousemove", str(xs[i]), str(y)])
            GLib.timeout_add(120, settle, i)
            return False

        def settle(i):
            counts.clear()                         # now count while it stays still
            GLib.timeout_add(250, measure, i)
            return False

        def measure(i):
            worst[0] = max(worst[0], counts["x"])
            step(i + 1)
            return False
        step()
        return False
    GLib.timeout_add(800, start)


app.connect("activate", go)
app.run([sys.argv[0]])
