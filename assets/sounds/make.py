"""Makes the sounds of the app: python assets/sounds/make.py [FOLDER]

A plucked string (Karplus and Strong, 1983): noise goes around a loop that is as long as one
wave, and gets a little softer each time. All of it is ours; no recording is used.
"""
import array
import os
import random
import sys
import wave

RATE = 22050
LOUD = 0.22                         # of the loudest possible: these are meant to be quiet
D4, F4, G4, A4, D5 = 293.66, 349.23, 392.0, 440.0, 587.33
# name: [(when it is plucked, in seconds, and its note)]
SOUNDS = {"done": [(0, D4), (0.22, A4), (0.44, D5)],                # the focus is over
          "rested": [(0, D5), (0.25, A4)],                          # the break is over
          "goal": [(0, D4), (0.16, F4), (0.32, A4), (0.48, D5), (0.8, A4), (0.96, D5)]}
RINGS = 1.4                         # seconds after the last note


def string(note, seconds):
    """One string, as a list of numbers from -1 to 1."""
    r = random.Random(int(note * 100))
    size = round(RATE / note)
    loop = [r.uniform(-1, 1) for _ in range(size)]
    for _ in range(2):                              # softer fingers
        loop = [(loop[i] + loop[i - 1]) / 2 for i in range(size)]
    out = []
    for i in range(int(seconds * RATE)):
        now = loop[i % size]
        loop[i % size] = 0.4985 * (now + loop[(i + 1) % size])
        out.append(now)
    return out


def sound(notes):
    long = max(at for at, _note in notes) + RINGS
    mixed = [0.0] * int(long * RATE)
    for at, note in notes:
        first = int(at * RATE)
        for i, v in enumerate(string(note, long - at)[:len(mixed) - first]):
            mixed[first + i] += v
    top, fade = max(map(abs, mixed)), RATE // 5
    return [v / top * LOUD * min(1, (len(mixed) - 1 - i) / fade) for i, v in enumerate(mixed)]


def write(path, samples):
    data = array.array("h", (round(v * 32767) for v in samples))
    if sys.byteorder == "big":
        data.byteswap()
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(data.tobytes())


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    for name, notes in SOUNDS.items():
        write(os.path.join(folder, f"{name}.wav"), sound(notes))
