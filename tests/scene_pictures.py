"""Pictures of the journey scenes without the app, a screen or a toolkit.

    PYTHONPATH=. python tests/scene_pictures.py OUT_FOLDER [name ...]

Bitmap offers the calls in scenes.DRAW_CALLS and paints them into plain bytes;
png() writes them down. Without names every picture in PICTURES is made.
"""
import os
import struct
import sys
import zlib

from day.scenes.journey import JourneyScene, MiniJourney, Moment
from look import look_from_settings


class Host:
    """A UI stand-in: a fixed size and a clock that is moved by hand."""

    def __init__(self, size=(540, 636), anim=True, now=1000.0, **settings):
        self.size_, self.t = size, now
        self.look_ = look_from_settings(dict(settings, anim=anim))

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
    """A Bitmap of the scene; event: "goal_reached" or "rukh", seen `after` seconds later."""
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
PICTURES = {
    # the approved pictures in docs/design (d_*.png)
    "focus": dict(moment=Moment(**FOCUS)),
    "start": dict(moment=Moment("25:00", state="idle", progress=0.8, hour=6.25, foot=207)),
    "break": dict(moment=Moment("4:38", "Break", "break", hour=22, foot=138)),
    "done": dict(moment=Moment("4h", state="done", progress=0.75, foot=162)),
    "phone": dict(moment=Moment("25:00", "Thesis", "idle", 0.8, 10, foot=402), size=(540, 1170)),
    "mini": dict(moment=Moment(**FOCUS), size=MINI, make=MiniJourney),
    # the other states
    "paused": dict(moment=Moment("24:13", "Thesis", "paused", 0.4, 10.5, 7, 153)),
    "rest": dict(moment=Moment("25:00", "Day off", "rest", 0, 20, foot=138)),
    "still": dict(moment=Moment(**FOCUS), anim=False),
    "goal": dict(moment=Moment(**dict(FOCUS, hour=20.5)), event="goal_reached", after=3.5),
    "rukh": dict(moment=Moment(**dict(FOCUS, hour=23)), event="rukh", after=3.6),
    "mini-break": dict(moment=Moment("4:38", "Break", "break", hour=22), size=MINI,
                       make=MiniJourney),
    "mini-paused": dict(moment=Moment("1:24:13", "Thesis", "paused", 0.4, 10), size=MINI,
                        make=MiniJourney),
    "long": dict(moment=Moment("1:24:13", "Écrire la thèse", "running", 0.5, 9, 3, 153)),
}
for _hour in range(0, 24, 2):
    PICTURES[f"hour-{_hour:02}"] = dict(moment=Moment(**dict(FOCUS, hour=_hour, place=7)))
for _place in range(1, 21):
    PICTURES[f"place-{_place:02}"] = dict(moment=Moment(**dict(
        FOCUS, hour=(7, 10, 18.75, 22)[_place % 4], place=_place, progress=0.6)))
for _w, _h in ((296, 360), (330, 400), (380, 460), (330, 260), (200, 160), (120, 90), (900, 700)):
    PICTURES[f"size-{_w}x{_h}"] = dict(moment=Moment(**dict(FOCUS, foot=None, place=7)),
                                       size=(_w, _h))


def main(args):
    if not args:
        print(__doc__)
        return 2
    folder, names = args[0], args[1:] or list(PICTURES)
    os.makedirs(folder, exist_ok=True)
    for name in names:
        png(picture(**PICTURES[name]), os.path.join(folder, f"{name}.png"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
