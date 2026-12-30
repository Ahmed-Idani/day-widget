"""The animation in the README: python site/film.py [docs/parasang.webp]

It opens the real window on a hidden screen, uses it with a mouse of its own, and takes pictures
while it moves. Needs Pillow. The data is made up, and the clock is the one of the tests.
"""
import datetime as dt
import os
import sys
import tempfile
import time

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "docs", "design", "app")]
import make  # noqa: E402  (it also makes the app and the tests importable)
from parasang.art import pixel  # noqa: E402
from qt_day import QApplication, Day  # noqa: E402
from test_qt_pages import Server, board, settle  # noqa: E402

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QImage, QPainter, QRegion  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402

FPS = 10
SIZE = (760, 478)
CARD = (20, 20)
BACK, INK, SOFT = (0x15, 0x0C, 0x15), (0xFF, 0xD9, 0x9A), (0xB0, 0x8A, 0x78)
WORLDS = (("desert", "DESERT"), ("sea", "SEA"), ("forest", "FOREST"), ("wonders", "BOOK OF WONDERS"),
          ("nightrain", "NIGHT RAIN"), ("nightshift", "NIGHT SHIFT"))
ARROW = ("1", "11", "121", "1221", "12221", "122221", "1222221", "12222221", "122222111", "1221221", "121 1221",
         "11  1221", "1    1221", "     111")


def write(im, text, x, y, s, colour):
    for col, row in pixel.text_cells(text):
        im.paste(colour, (x + col * s, y + row * s, x + col * s + s, y + row * s + s))


class Film:
    def __init__(self, day):
        self.day, self.frames, self.words = day, [], ("", ())
        self.mouse = [300.0, 330.0]

    def card(self):
        card = self.day.win.card
        img = QImage(card.width(), card.height(), QImage.Format.Format_RGB888)
        img.fill(0x150C15)
        p = QPainter(img)
        card.render(p, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
        p.end()
        return Image.frombytes("RGB", (img.width(), img.height()), bytes(img.constBits()), "raw", "RGB",
                               img.bytesPerLine())

    def shoot(self, seconds, mouse=False):
        """Let the app run, in real time."""
        for _ in range(round(seconds * FPS)):
            began = time.monotonic()
            im = Image.new("RGB", SIZE, BACK)
            im.paste(self.card(), CARD)
            big, small = self.words
            y = 239 - (28 + 26 * len(small)) // 2
            write(im, big, 416, y, 3 if len(big) > 11 else 5, INK)
            for i, line in enumerate(small):
                write(im, line, 416, y + 52 + 26 * i, 2, SOFT)
            if mouse:
                for r, row in enumerate(ARROW):
                    for c, what in enumerate(row):
                        if what != " ":
                            x, y = (int(CARD[i] + self.mouse[i]) + 2 * n for i, n in enumerate((c, r)))
                            im.paste((0, 0, 0) if what == "1" else (255, 255, 255), (x, y, x + 2, y + 2))
            self.frames.append(im)
            self.day.wait(1 / FPS)
            self.day.settle(max(1, int(1000 * (began + 1 / FPS - time.monotonic()))))

    def click(self, key, *words):
        """Move there, press, and say something else."""
        hot = self.day.win.card.hots[key].geometry().center()
        start = tuple(self.mouse)
        for i in range(1, 7):
            self.mouse = [a + (b - a) * (i / 6) ** 0.6 for a, b in zip(start, (hot.x(), hot.y()))]
            self.shoot(1 / FPS, mouse=True)
        self.shoot(0.3, mouse=True)
        self.day.click(key, wait=0)
        self.words = words
        self.shoot(0.3, mouse=True)


def film():
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        day = Day(tmp, dt.datetime(2026, 12, 29, 18, 5, tzinfo=make.TZ))
        make.today(day)
        day.store.set("size", "m")
        server = Server()
        server.boards = [board(*make.CLUB, goal=4800, owner=True)]
        day.win.account, day.win.club = server, server.exchange({}, "")
        day.win.tracked()
        settle(day)
        it = Film(day)
        it.words = ("PRESS START", ("a focus timer", "in pixel art"))
        it.shoot(1.2)
        it.click("main", "AND FOCUS", ("the time runs", "until you stop it"))
        it.shoot(3.6)
        for theme, name in WORLDS[1:]:
            day.win.set_setting("theme", theme)
            day.settle(120)
            it.words = (name, ("six worlds,", "every pixel is code"))
            it.shoot(1.5)
        day.win.set_setting("theme", "desert")
        day.settle(120)
        it.words = ("DESERT", ("six worlds,", "every pixel is code"))
        it.shoot(0.4)
        it.click("time", "YOUR WEEK", ("every day is a tower,", "and below is", "all you did"))
        it.shoot(1.8)
        it.click("groups", "TOGETHER", ("one goal for the group.", "nobody sees what", "you worked on"))
        it.shoot(2.2)
        day.close()
    app.processEvents()
    return it.frames


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "docs", "parasang.webp")
    frames = film()
    more = {"lossless": True, "quality": 100, "method": 6} if out.endswith(".webp") else {"optimize": True}
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=1000 // FPS, loop=0, **more)
    print(f"{len(frames)} frames, {os.path.getsize(out) // 1024} KB")
