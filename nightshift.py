"""The Night Shift theme: Cron, a small robot with a monitor for a head, minds the server room.

His rack has one lamp per task; finishing a task turns a lamp green. Cron looks
around while there is work left, cheers when a task is done, and sleeps once the
day is complete. Cairo and GLib only. Everything is drawn from rectangles on the
pixel grid, so it works at every pixel size.
"""
import random

from gi.repository import GLib

import pixel

CHEER_S, PARTY_S = 1.7, 3.4        # how long the robot celebrates, in seconds
LAMPS = 8                          # the rack has room for this many


def now_s():
    return GLib.get_monotonic_time() / 1e6


# ─────────────────────────── Cron, the robot ───────────────────────────

# On a 10×5 screen: [(x, y, w, h)]
FACES = {
    "normal": [(2, 1, 2, 2), (6, 1, 2, 2), (4, 4, 2, 1)],
    "left": [(1, 1, 2, 2), (5, 1, 2, 2), (3, 4, 2, 1)],
    "right": [(3, 1, 2, 2), (7, 1, 2, 2), (5, 4, 2, 1)],
    "blink": [(2, 2, 2, 1), (6, 2, 2, 1), (4, 4, 2, 1)],
    "happy": [(2, 0, 1, 1), (1, 1, 1, 1), (3, 1, 1, 1), (7, 0, 1, 1), (6, 1, 1, 1), (8, 1, 1, 1),
              (3, 3, 4, 1), (4, 4, 2, 1)],
    "asleep": [(1, 2, 3, 1), (6, 2, 3, 1)],
}


def robot_cells(face="normal", arms="down", sit=False, lift=0):
    """The robot as [(x, y, w, h, tone)] in art pixels.

    (0, 0) is the ground point between its feet, y grows downwards.
    lift: 1 raises head and body by a pixel (breathing, bouncing).
    """
    r = []
    if sit:
        r += [(-7, -2, 5, 2, "metal"), (2, -2, 5, 2, "metal"),
              (-8, -3, 2, 3, "dark"), (6, -3, 2, 3, "dark")]
        y = 2                                   # everything above sits lower
    else:
        r += [(-4, -4, 2, 3, "metal"), (2, -4, 2, 3, "metal"),
              (-5, -1, 4, 1, "dark"), (1, -1, 4, 1, "dark")]
        y = 0
    y -= lift
    # body
    r += [(-4, y - 8, 8, 5, "case"), (3, y - 8, 1, 5, "shade"), (-4, y - 4, 8, 1, "shade"),
          (-2, y - 7, 2, 1, "badge"), (-2, y - 9, 4, 1, "dark")]
    # arms
    if arms == "up":
        r += [(-6, y - 8, 2, 1, "metal"), (4, y - 8, 2, 1, "metal"),
              (-9, y - 12, 2, 4, "metal"), (7, y - 12, 2, 4, "metal"),
              (-8, y - 9, 3, 1, "metal"), (5, y - 9, 3, 1, "metal"),
              (-10, y - 14, 3, 2, "case"), (7, y - 14, 3, 2, "case")]
    else:
        r += [(-6, y - 8, 2, 4, "metal"), (4, y - 8, 2, 4, "metal"),
              (-6, y - 4, 2, 1, "case"), (4, y - 4, 2, 1, "case")]
    # head: a monitor with rabbit ears
    h = y - 19
    r += [(-2, h - 1, 1, 1, "metal"), (-3, h - 2, 1, 1, "metal"), (-4, h - 3, 1, 1, "tip"),
          (1, h - 1, 1, 1, "metal"), (2, h - 2, 1, 1, "metal"), (3, h - 3, 1, 1, "tip"),
          (-6, h, 12, 10, "case"), (-7, h + 1, 14, 8, "case"),
          (-6, h, 12, 1, "light"), (-7, h + 1, 1, 7, "light"),
          (6, h + 1, 1, 8, "shade"), (-6, h + 9, 12, 1, "shade"),
          (-5, h + 2, 10, 5, "screen"), (3, h + 8, 2, 1, "badge")]
    tone = "face_dim" if face == "asleep" else "face"
    r += [(-5 + fx, h + 2 + fy, fw, fh, tone) for fx, fy, fw, fh in FACES[face]]
    return r


def idle_face(t):
    """Where the robot looks while it waits: mostly ahead, sometimes aside, with blinks."""
    if t % 4.5 < 0.25:
        return "blink"
    beat = int(t / 3) % 6
    return {1: "left", 4: "right"}.get(beat, "normal")


def lamp_count(done, total):
    """(lit, shown) lamps. Beyond LAMPS tasks the rack shows the share that is done."""
    if total <= LAMPS:
        return done, total
    lit = done * LAMPS // total
    return (max(1, lit) if done else 0), LAMPS


# ─────────────────────────── the scene ───────────────────────────

class NightScene:
    """Draws the card background and runs the robot.

    look() returns the current look.Look (theme, pixel size, animations on?).
    While nothing happens it only redraws when the picture changes, about once
    a second.
    """

    def __init__(self, card, horizon_fn, look):
        self.card, self.horizon_fn, self.look = card, horizon_fn, look
        self.rng = random.Random(11)
        self.t0 = now_s()
        self.progress = (0, 0)
        self.stars = [(self.rng.random(), self.rng.random(), self.rng.randrange(5))
                      for _ in range(30)]
        self.houses = []                       # (x, width, height, seed) in art pixels
        x = -2
        while x < 220:
            w = self.rng.randint(5, 10)
            self.houses.append((x, w, self.rng.randint(3, 8), self.rng.randrange(1000)))
            x += w + self.rng.choice((0, 0, 1))
        self.cheer_from = self.party_from = -99.0
        self.confetti = []                     # [x, y, vx, vy, colour index]
        self.active = False
        self._timer = None
        self._fast = False
        self._last = now_s()
        self._shown = None

    def start(self):
        self.active = True
        if self._timer is None:
            self._timer = GLib.timeout_add(250, self._tick)

    def stop(self):
        self.active = False
        if self._timer is not None:
            GLib.source_remove(self._timer)
            self._timer = None

    # events
    def arrive(self):
        self.cheer_from = now_s()
        self._wake()

    def task_done(self):
        self.cheer_from = now_s()
        self._wake()

    def day_done(self):
        self.party_from = now_s()
        W = self.card.get_allocated_width()
        self.confetti = [[self.rng.uniform(0, W), self.rng.uniform(-90, 0),
                          self.rng.uniform(-12, 12), self.rng.uniform(45, 95), i % 4]
                         for i in range(70)]
        self._wake()

    def _wake(self):
        if self.active:                        # switch to fast frames right away
            if self._timer is not None:
                GLib.source_remove(self._timer)
            self._last = now_s()
            self._fast = True
            self._timer = GLib.timeout_add(40, self._tick)

    def _busy(self, now):
        return now - self.cheer_from < CHEER_S or now - self.party_from < PARTY_S

    def _tick(self):
        if not self.active:
            self._timer = None
            return False
        now = now_s()
        step, self._last = min(0.1, now - self._last), now
        if self._busy(now):
            for c in self.confetti:
                c[0] += c[2] * step
                c[1] += c[3] * step
            self.card.queue_draw()
            return True
        was_busy, self.confetti = bool(self.confetti), []
        picture = self._picture(now)
        if was_busy or picture != self._shown:
            self.card.queue_draw()
        if self._fast:                         # back to the quiet rhythm
            self._fast = False
            self._timer = GLib.timeout_add(250, self._tick)
            return False
        return True

    def _picture(self, now):
        """Everything that decides what the idle scene looks like right now."""
        t = now - self.t0 if self.look().anim else 1.0
        done, total = self.progress
        if now - self.party_from < PARTY_S:
            hop = int((now - self.party_from) * 6) % 2
            pose = ("happy", "up", False, hop)
        elif now - self.cheer_from < CHEER_S:
            hop = int((now - self.cheer_from) * 6) % 2
            pose = ("happy", "up", False, hop)
        elif total == 0 or done == total:
            pose = ("asleep", "down", True, int(t / 1.5) % 2)
        else:
            pose = (idle_face(t), "down", False, 0)
        return pose, int(t / 1.5), self.progress

    # drawing
    def draw(self, cr):
        look = self.look()
        T, s = look.theme, look.px
        W, H = self.card.get_allocated_width(), self.card.get_allocated_height()
        now = now_s()
        self._shown = self._picture(now)
        (face, arms, sit, lift), beat, (done, total) = self._shown
        floor = pixel.snap(self.horizon_fn(), s)
        sill = floor - 4 * s
        asleep = face == "asleep" and total > 0

        def box(x, y, w, h, colour, a=1.0):
            cr.set_source_rgba(*colour, a)
            cr.rectangle(x, y, w, h)
            cr.fill()

        cr.save()
        pixel.stepped_rect(cr, 0, 0, W, H, s, steps=3)
        cr.clip()
        cr.set_source_rgb(*T["ground"])
        cr.paint()

        # the window: night sky in hard bands with dithered seams
        bands = T["sky"]
        bh = sill / len(bands)
        for i, c in enumerate(bands):
            y0 = pixel.snap(i * bh, s)
            box(0, y0, W, sill - y0, c)
            if i:
                cr.set_source_rgb(*c)
                for x in range(0, W, 2 * s):
                    cr.rectangle(x, y0 - s, s, s)
                cr.fill()
        for sx, sy, ph in self.stars:
            bright = (beat + ph) % 5 != 0
            box(pixel.snap(sx * W, s), pixel.snap(sy * sill * 0.6, s), s, s,
                T["moon"], 0.55 if bright else 0.15)
        cr.set_source_rgba(*T["moon"], 0.95)
        mx, my = W * 0.51, sill - 12 * s
        pixel.disc(cr, mx, my, 3.6 * s, s)
        cr.fill()
        cr.set_source_rgb(*bands[-2])
        pixel.disc(cr, mx + 2 * s, my - s, 3 * s, s)
        cr.fill()

        # the city outside; most lights go out once the day is done
        for hx, hw, hh, seed in self.houses:
            if hx * s > W:
                break
            box(hx * s, sill - hh * s, hw * s, hh * s, T["city"])
            for k, (wx, wy) in enumerate((a, b) for b in range(1, hh - 1, 2)
                                         for a in range(1, hw - 1, 2)):
                if (seed + k * 37) % 100 < (6 if asleep else 24):
                    box((hx + wx) * s, sill - (hh - wy) * s, s, s, T["window"], 0.75)

        # wall under the window, sill, floor
        box(0, sill, W, 4 * s, T["wall"])
        box(0, sill, W, s, T["sill"])
        box(0, floor, W, s, T["sill"], 0.8)

        self._draw_rack(box, T, s, floor, done, total, beat)
        rx = pixel.snap(W * 0.66, s)
        # light of its screen on the floor
        box(rx - 9 * s, floor, 18 * s, s, T["face"], 0.10 if sit else 0.28)
        if total == 0:
            self._draw_mug(box, T, s, rx - 13 * s, floor, beat)
        tones = {"case": T["case"], "light": T["case_light"], "shade": T["case_shade"],
                 "metal": T["metal"], "dark": T["metal_dark"], "screen": T["screen"],
                 "face": T["face"], "face_dim": T["face_dim"], "badge": T["accent"],
                 "tip": T["prio"][1]}
        for x, y, w, h, tone in robot_cells(face, arms, sit, lift):
            box(rx + x * s, floor + y * s, w * s, h * s, tones[tone])
        if face == "asleep":
            for i in range(1 + beat % 3):
                size = s if i else max(1, s - 1)
                self._draw_z(cr, T, rx + (9 + 4 * i) * s, floor - (16 + 5 * i) * s, size)

        colours = (T["accent"], T["done"], T["prio"][1], T["moon"])
        for x, y, _vx, _vy, c in self.confetti:
            box(pixel.snap(x, s), pixel.snap(y, s), s, s, colours[c])

        cr.restore()
        cr.set_source_rgba(*T["sill"], 0.9)
        for rect in pixel.stepped_outline(W, H, s):
            cr.rectangle(*rect)
        cr.fill()

    def _draw_rack(self, box, T, s, floor, done, total, beat):
        x, y = 7 * s, floor - 15 * s
        box(x, y, 16 * s, 14 * s, T["rack"])
        box(x, y, 16 * s, s, T["rack_edge"])
        box(x + s, floor - s, 2 * s, s, T["rack"])
        box(x + 13 * s, floor - s, 2 * s, s, T["rack"])
        lit, shown = lamp_count(done, total)
        for i in range(LAMPS):
            col, row = divmod(i, LAMPS // 2)
            ux, uy = x + (1 + col * 7) * s, y + (2 + row * 3) * s
            box(ux, uy, 7 * s - (s if col == 0 else 0), 2 * s, T["rack_unit"])
            box(ux + 3 * s, uy + s, 2 * s, s, T["rack"])
            if i < lit:
                box(ux, uy, 2 * s, 2 * s, T["done"])
            elif i < shown:
                box(ux, uy, 2 * s, 2 * s, T["accent"], 0.85 if (beat + i) % 4 else 0.45)

    def _draw_mug(self, box, T, s, x, floor, beat):
        box(x, floor - 3 * s, 3 * s, 3 * s, T["prio"][1])
        box(x - s, floor - 3 * s, s, 2 * s, T["prio"][1], 0.7)
        for i in range(2):
            box(x + (1 + (beat + i) % 2) * s, floor - (5 + i) * s, s, s, T["moon"], 0.5 - 0.2 * i)

    def _draw_z(self, cr, T, x, y, s):
        cr.set_source_rgba(*T["text"], 0.8)
        for r, row in enumerate(("###", "..#", ".#.", "#..", "###")):
            for c, bit in enumerate(row):
                if bit == "#":
                    cr.rectangle(x + c * s, y + r * s, s, s)
        cr.fill()
