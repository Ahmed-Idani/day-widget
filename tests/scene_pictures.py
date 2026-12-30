"""Pictures of the journey scenes without the app, a screen or a toolkit.

    PYTHONPATH=src python tests/scene_pictures.py OUT_FOLDER [desert|sea|forest|wonders|nightrain] [name ...]

Bitmap offers the calls in parasang.art.repaint.DRAW_CALLS and paints them into plain bytes;
png() writes them down. Without names all pictures of the theme are made.
"""
import os
import struct
import sys
import zlib
from dataclasses import replace

from parasang.scenes.forest import ForestScene, MiniForest
from parasang.scenes.journey import JourneyScene, MiniJourney, Moment
from parasang.scenes.nightrain import MiniNightRain, NightRainScene
from parasang.scenes.sea import MiniSea, SeaScene
from parasang.scenes.wonders import MiniWonders, WondersScene
from parasang.art.look import look_of


class Host:
    """A UI stand-in: a fixed size and a clock that is moved by hand."""

    def __init__(self, size=(540, 636), anim=True, now=1000.0, **settings):
        self.size_, self.t = size, now
        self.look_ = look_of(dict(settings, anim=anim))

    def look(self):
        return self.look_

    def size(self):
        return self.size_

    def horizon(self):
        return self.size_[1] // 2

    def ring_center(self):
        return self.size_[0] // 2, self.size_[1] // 3

    def now(self):
        return self.t


class Bitmap:
    """A canvas of bytes: whole pixels, no smooth edges."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.rows = [bytearray(3 * w) for _ in range(h)]
        self.colour, self.path, self.area = (0, 0, 0, 1), [], None
        self.saved = []

    def set_source_rgb(self, r, g, b):
        self.colour = (r, g, b, 1)

    def set_source_rgba(self, r, g, b, a):
        self.colour = (r, g, b, a)

    def rectangle(self, x, y, w, h):
        self.path.append((x, y, w, h))

    def save(self):
        self.saved.append((self.colour, self.area))

    def restore(self):
        self.colour, self.area = self.saved.pop()

    def clip(self):
        self.area, self.path = self._covered(), []

    def paint(self):
        self.path = [(0, 0, self.w, self.h)]
        self.fill()

    def _covered(self):
        """The path as a number a row: bit x is column x."""
        out = [0] * self.h
        for x, y, w, h in self.path:
            x0, x1 = max(0, int(x)), min(self.w, int(x + w))
            if x1 > x0:
                bits = (1 << x1) - (1 << x0)
                for r in range(max(0, int(y)), min(self.h, int(y + h))):
                    out[r] |= bits
        if self.area is not None:
            out = [a & b for a, b in zip(out, self.area)]
        return out

    def fill(self):
        r, g, b, a = self.colour
        rgb = [min(1.0, max(0.0, v)) * 255 for v in (r, g, b)]
        solid = bytes(round(v) for v in rgb)
        keep = 1 - a
        tables = [bytes(min(255, round(old * keep + v * a)) for old in range(256)) for v in rgb]
        for row, bits in zip(self.rows, self._covered()):
            while bits:
                low = bits & -bits
                more = bits + low
                x0 = low.bit_length() - 1
                x1 = (more ^ bits).bit_length() - 1
                if a >= 1:
                    row[3 * x0:3 * x1] = solid * (x1 - x0)
                else:
                    for i in range(3):
                        part = slice(3 * x0 + i, 3 * x1 + i, 3)
                        row[part] = row[part].translate(tables[i])
                bits &= more
        self.path = []

    def pixel(self, x, y):
        return tuple(self.rows[y][3 * x:3 * x + 3])


def png(bitmap, path):
    raw = zlib.compress(b"".join(b"\0" + bytes(r) for r in bitmap.rows), 6)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", bitmap.w, bitmap.h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


def picture(moment, size=(540, 636), anim=True, event=None, after=0.0, now=1000.0,
            make=JourneyScene):
    """A Bitmap of the scene; event: "goal_reached" or "rare", seen `after` seconds later."""
    host = Host(size, anim, now)
    scene = make(host)
    scene.start()
    scene.show(moment)
    if event:
        getattr(scene, event)()
    host.t += after
    scene.tick()
    canvas = Bitmap(*size)
    scene.draw(canvas)
    return canvas


FOCUS = dict(time="24:13", name="Thesis", state="running", progress=0.75, hour=18.75, foot=153)
MINI = (528, 96)
SIZES = ((296, 360), (330, 400), (380, 460), (330, 260), (200, 160), (120, 90), (900, 700))
# theme → (scene, mini mode, what is different in the approved pictures: feet, hours, progress)
THEMES = {
    "desert": (JourneyScene, MiniJourney, {}),
    "sea": (SeaScene, MiniSea, dict(focus=dict(foot=138, progress=0.7), start=dict(foot=189),
                                    phone=dict(foot=372), **{"break": dict(foot=174)})),
    "forest": (ForestScene, MiniForest, dict(
        focus=dict(foot=168, progress=0.61), start=dict(foot=198, progress=0.66),
        done=dict(foot=123), phone=dict(foot=396, progress=0.66), **{"break": dict(foot=168)})),
    "wonders": (WondersScene, MiniWonders, dict(
        focus=dict(foot=144, progress=0.7), start=dict(foot=192, place=9),
        done=dict(foot=72, progress=0.7), phone=dict(foot=360, place=14), **{
            "break": dict(foot=120)})),
    "nightrain": (NightRainScene, MiniNightRain, dict(
        start=dict(foot=180, hour=22), done=dict(foot=162), phone=dict(foot=336, hour=6.25),
        focus=dict(foot=138, hour=21), **{"break": dict(foot=114)})),
}


def pictures(theme):
    """name → what picture() needs, for one theme. The first six are in docs/design."""
    scene, mini, own = THEMES[theme]
    focus = dict(FOCUS, **own.get("focus", {}))
    foot = focus["foot"]
    out = {
        "focus": dict(moment=Moment(**focus)),
        "start": dict(moment=Moment("25:00", state="idle", progress=0.8, hour=6.25, foot=207)),
        "break": dict(moment=Moment("4:38", "Break", "break", hour=22, foot=138)),
        "done": dict(moment=Moment("4h", state="done", progress=0.75, foot=162)),
        "phone": dict(moment=Moment("25:00", "Thesis", "idle", 0.8, 10, foot=402),
                      size=(540, 1170)),
        "mini": dict(moment=Moment(**focus), size=MINI, make=mini),
        # the other states
        "paused": dict(moment=Moment("24:13", "Thesis", "paused", 0.4, 10.5, 7, foot)),
        "rest": dict(moment=Moment("25:00", "Day off", "rest", 0, 20, foot=138)),
        "still": dict(moment=Moment(**focus), anim=False),
        "goal": dict(moment=Moment(**dict(focus, hour=20.5)), event="goal_reached", after=3.5),
        "rare": dict(moment=Moment(**dict(focus, hour=23)), event="rare", after=3.6),
        "mini-break": dict(moment=Moment("4:38", "Break", "break", hour=22), size=MINI, make=mini),
        "mini-paused": dict(moment=Moment("1:24:13", "Thesis", "paused", 0.4, 10), size=MINI,
                            make=mini),
        "long": dict(moment=Moment("1:24:13", "Écrire la thèse", "running", 0.5, 9, 3, foot)),
    }
    for hour in range(0, 24, 2):
        out[f"hour-{hour:02}"] = dict(moment=Moment(**dict(focus, hour=hour, place=7)))
        out[f"idle-{hour:02}"] = dict(moment=Moment(**dict(focus, state="idle", hour=hour)))
    for place in range(1, 21):
        out[f"place-{place:02}"] = dict(moment=Moment(**dict(
            focus, hour=(7, 10, 18.75, 22)[place % 4], place=place, progress=0.6)))
    for w, h in SIZES:
        out[f"size-{w}x{h}"] = dict(moment=Moment(**dict(focus, foot=None, place=7)), size=(w, h))
    for name, what in out.items():
        what.setdefault("make", scene)
        if name in own:
            what["moment"] = replace(what["moment"], **own[name])
    return out


PICTURES = pictures("desert")


def main(args):
    if not args:
        print(__doc__)
        return 2
    folder, names = args[0], args[1:]
    theme = names.pop(0) if names and names[0] in THEMES else "desert"
    os.makedirs(folder, exist_ok=True)
    every = pictures(theme)
    for name in names or every:
        png(picture(**every[name]), os.path.join(folder, f"{name}.png"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
