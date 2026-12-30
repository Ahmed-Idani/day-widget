"""The pictures of the app in this folder: python docs/design/app/make.py [FOLDER]

It makes a data file for each picture in a temporary folder and calls --snapshot. Nothing else is
read or written, and no window is shown.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests")]
from computer import TZ, Computer  # noqa: E402

DAYS = ((6, 70, 40), (5, 100, 55), (4, 45, 0), (3, 150, 40), (2, 80, 45), (1, 120, 65))


def usual(pc):
    """A week of work before the day of the picture."""
    for ago, thesis, reading in DAYS:
        pc.did("Thesis", ago, thesis, 9)
        if reading:
            pc.did("Reading", ago, reading, 14)
    pc.store.note_seen("place", 99)
    pc.store.note_seen("goal", "2026-12-28")


def today(pc):
    usual(pc)
    pc.did("Thesis", 0, 55, 9)
    pc.did("Reading", 0, 25, 11)
    pc.did("Email", 0, 15, 13)


def running(pc, name="Thesis", secs=47, minutes=25):
    pc.do("length", minutes)
    pc.do("start", name)
    pc.wait(secs)


def away(pc):
    usual(pc)
    running(pc, secs=300)
    pc.wait(15 * 60, away=True)
    pc.wait(20)


def goal(pc):
    usual(pc)
    pc.did("Thesis", 0, 220, 9)
    running(pc, secs=21 * 60)
    pc.do("stop")
    pc.store.note_seen("goal", "2026-12-28")


def arrived(pc):
    pc.did("Thesis", 1, 90)
    pc.store.note_seen("place", 1)


def old(pc):
    pc.store.data["days"]["2026-12-28"] = [{"id": "a", "title": "x", "prio": 1, "done": False}]
    del pc.store.data["seen"]
    pc.store.save()


# name: (the view, the hour, what happened before, more for the environment)
PICTURES = {
    "start": ("timer", 6.3, usual, {}),
    "running": ("timer", 18.4, lambda pc: (usual(pc), running(pc)), {}),
    "paused": ("timer", 18.4, lambda pc: (usual(pc), running(pc, secs=500), pc.do("main")), {}),
    "break": ("timer", 21.5, lambda pc: (usual(pc), running(pc, secs=25 * 60 + 22)), {}),
    "lengths": ("timer", 10, lambda pc: (usual(pc), pc.store.set("minutes", 50)), {"PARASANG_EVENT": "choose"}),
    "away": ("timer", 15, away, {}),
    "place": ("timer", 18.8, arrived, {}),
    "goal": ("timer", 20, goal, {}),
    "moved": ("timer", 12, old, {}),
    "arabic": ("timer", 18.4, lambda pc: (usual(pc), running(pc, "كتابة الرسالة")), {}),
    "mini": ("mini", 18.4, lambda pc: (usual(pc), running(pc)), {}),
    "mini-away": ("mini", 18.4, away, {}),
    "time": ("time", 15, today, {}),
    "settings": ("settings", 15, today, {}),
    "groups": ("groups", 15, today, {}),
    "sea": ("timer", 18.4, lambda pc: (usual(pc), running(pc)), {"PARASANG_THEME": "sea"}),
    "forest": ("timer", 15, lambda pc: (usual(pc), running(pc)), {"PARASANG_THEME": "forest"}),
    "wonders": ("timer", 11, lambda pc: (usual(pc), running(pc)), {"PARASANG_THEME": "wonders"}),
    "nightrain": ("timer", 22, lambda pc: (usual(pc), running(pc)), {"PARASANG_THEME": "nightrain"}),
    "nightrain-start": ("timer", 22, usual, {"PARASANG_THEME": "nightrain"}),
    "robot": ("timer", 18.4, lambda pc: (usual(pc), running(pc, secs=700)), {"PARASANG_THEME": "nightshift"}),
    "small": ("timer", 6.3, usual, {"PARASANG_SIZE": "s"}),
    "large": ("timer", 6.3, usual, {"PARASANG_SIZE": "l"}),
    "small-time": ("time", 15, today, {"PARASANG_SIZE": "s"}),
    "small-settings": ("settings", 15, today, {"PARASANG_SIZE": "s"}),
}


def make(name, folder):
    view, hour, before, env = PICTURES[name]
    with tempfile.TemporaryDirectory() as tmp:
        pc = Computer(tmp, dt.datetime(2026, 12, 29, tzinfo=TZ) + dt.timedelta(hours=hour))
        before(pc)
        for file in ("data.json", "time.json"):
            assert not os.path.exists(os.path.join(tmp, file)) or json.load(open(os.path.join(tmp, file)))
        subprocess.run([sys.executable, "-m", "parasang.qt.app", "--snapshot",
                        os.path.join(folder, f"{name}.png"), view], cwd=os.path.join(ROOT, "src"), check=True, env={
                            **os.environ, "PARASANG_DATA": os.path.join(tmp, "data.json"), "TZ": "Etc/GMT-1",
                            "QT_QPA_PLATFORM": "offscreen", "PARASANG_NOW": pc.wall.isoformat(), **env})


CLUB = [("Mira", 1210, 0), ("me", 890, 0), ("Jonas", 640, 0), ("Lea", 215, 0)]
# The pages behind the pages: a click after the other, with a pretend server.
DEEPER = {"day": ("time", "day 5"), "entries": ("time", "row 0"), "entry": ("time", "row 0", "row 0"),
          "story": ("time", "story"), "people": ("groups",), "more": ("groups", "menu"),
          "join": ("groups", "menu", "join"), "account": ("settings", "account"),
          "sync": ("settings", "account", "sync")}


def deeper(name, folder, clicks=None, hour=15, theme="desert", size="m"):
    from parasang.qt.app import photo
    from qt_day import QApplication, Day
    from test_qt_pages import Server, board, settle
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        pc = Day(tmp, dt.datetime(2026, 12, 29, tzinfo=TZ) + dt.timedelta(hours=hour), preview=True)
        pc.win.set_setting("theme", theme)
        pc.win.set_setting("size", size)
        today(pc)
        server = Server()
        server.boards = [board(*CLUB, goal=4800, owner=True)]
        pc.win.account, pc.win.club = server, server.exchange({}, "")
        pc.win.tracked()
        for key in clicks if clicks is not None else DEEPER[name]:
            pc.click(key)
        settle(pc)
        photo(pc.win).save(os.path.join(folder, f"{name}.png"))
        pc.close()
    app.processEvents()


if __name__ == "__main__":
    where, names = (sys.argv[1] if len(sys.argv) > 1 else HERE), sys.argv[2:] or [*PICTURES, *DEEPER]
    os.makedirs(where, exist_ok=True)
    for one in names:
        (make if one in PICTURES else deeper)(one, where)
