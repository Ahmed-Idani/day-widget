"""The Deep Desert scene: stars, two moons, drifting dunes and a sandworm.

Cairo-style drawing only (see scenes.py for the calls a scene may use), no GTK,
no GLib: the UI runs the frames. Everything snaps to the pixel grid.
"""
import math
import random

import pixel

IDLE_MS, BUSY_MS = 250, 33         # frame interval: ambient / worm, sparks, storm
REST_AFTER = 60                    # seconds without anyone looking until it stands still


class DesertScene:
    """Draws the card background for the desert theme and runs its animations.

    Ambient: twinkling stars, two moons, drifting dunes and sand.
    Events: a sandworm breaches when a task is done, spice bursts when the
    day is complete, and a sandstorm sweeps through when the theme is picked.
    The interface (host, start/stop, interval, tick, draw, events) is in scenes.py.
    """

    def __init__(self, host):
        self.host = host
        self.rng = random.Random(7)
        self.t0 = host.now()
        self.stars = [(self.rng.random(), self.rng.random(), self.rng.random() * 6.3)
                      for _ in range(26)]
        self.grains = [(self.rng.random(), self.rng.random()) for _ in range(90)]
        card_w = host.look().card_w
        self.sand = [[self.rng.random() * card_w, self.rng.random(), 8 + self.rng.random() * 22,
                      self.rng.random() * 6.3] for _ in range(34)]
        self.worm = None            # (start_time, x0, x1, height, big)
        self.sparks = []            # [x, y, vx, vy, life, color]
        self.storm_until = 0.0
        self._last = host.now()
        self.active = False
        self.seen = host.now()
        self.progress = (0, 0)      # (done, total); this scene does not show it
        self._laid = (None, None)   # (for which size, _layout() of it)

    def start(self):
        self.active = True
        self.noticed()

    def noticed(self):
        self.seen = self.host.now()

    def stop(self):
        self.active = False

    def _busy(self, now):
        return self.worm is not None or self.sparks or now < self.storm_until

    def interval(self):
        """Slow ambient frames, fast ones while something is happening, none at rest."""
        if not self.active:
            return None
        now = self.host.now()
        if self._busy(now):
            return BUSY_MS
        return IDLE_MS if now - self.seen < REST_AFTER else None

    def tick(self):
        t = self.host.now()
        dt_ = min(0.3, t - self._last)
        self._last = t
        W, _H = self.host.size()
        storm = 3.5 if t < self.storm_until else 1.0
        for p in self.sand:
            p[0] -= p[2] * dt_ * storm
            if p[0] < -4:
                p[0] = W + self.rng.random() * 20
                p[1] = self.rng.random()
        for s in self.sparks:
            s[0] += s[2] * dt_
            s[1] += s[3] * dt_
            s[3] += 160 * dt_                         # gravity
            s[4] -= dt_
        self.sparks = [s for s in self.sparks if s[4] > 0]
        if self.worm and t - self.worm[0] > (2.4 if self.worm[4] else 1.7):
            self.worm = None
        return True                                   # the sand always moves

    # events
    def breach(self, big=False):
        W, _H = self.host.size()
        if big:
            x0, x1, h = W * 0.06, W * 0.94, 74
        else:
            x0 = self.rng.uniform(W * 0.08, W * 0.40)
            x1 = x0 + self.rng.uniform(120, 170)
            h = self.rng.uniform(38, 52)
        self.worm = (self.host.now(), x0, x1, h, big)

    def burst(self):
        cx, cy = self.host.ring_center()
        T = self.host.look().theme
        cols = [T["accent"], T["prio"][2], (1.0, 0.85, 0.55)]
        for _ in range(70):
            a = self.rng.uniform(0, 2 * math.pi)
            sp = self.rng.uniform(40, 170)
            self.sparks.append([cx, cy, math.cos(a) * sp, math.sin(a) * sp - 60,
                                self.rng.uniform(0.9, 1.8), self.rng.choice(cols)])

    def task_done(self):
        self.noticed()
        self.breach()

    def day_done(self):
        self.noticed()
        self.breach(big=True)
        self.burst()

    def arrive(self):
        """The theme was just picked."""
        self.noticed()
        self.storm()

    def storm(self):
        self.storm_until = self.host.now() + 1.4

    # drawing
    def _layout(self, W, H, hz, s):
        """What only moves when the card changes: (upper grains, stars, lower grains).
        Kept until then, so a calm frame does not work it out again."""
        size = (W, H, hz, s)
        if self._laid[0] != size:
            low = hz + 3 * s
            self._laid = size, (
                [(pixel.snap(gx * W, s), pixel.snap(hz + gy * (H - hz), s))
                 for gx, gy in self.grains],
                [(pixel.snap(sx * W, s), pixel.snap(sy * hz * 0.6, s), ph)
                 for sx, sy, ph in self.stars],
                [(pixel.snap(gx * W, s), pixel.snap(low + gy * (H - low), s))
                 for gx, gy in self.grains])
        return self._laid[1]

    def draw(self, cr):
        look = self.host.look()
        T, s = look.theme, look.px
        W, H = self.host.size()
        now = self.host.now()
        t = now - self.t0 if look.anim else 0.0
        hz = pixel.snap(self.host.horizon(), s)
        upper, stars, lower = self._layout(W, H, hz, s)

        cr.save()
        pixel.stepped_rect(cr, 0, 0, W, H, s, steps=3)
        cr.clip()

        # ground
        cr.set_source_rgb(*T["ground"])
        cr.paint()
        cr.set_source_rgba(*T["grain"], 1)
        for x, y in upper:
            cr.rectangle(x, y, s, s)
        cr.fill()

        # sky: hard colour bands with a dithered seam, like a palette-limited sprite
        bands = T["sky"]
        bh = hz / len(bands)
        for i, c in enumerate(bands):
            y0 = pixel.snap(i * bh, s)
            cr.set_source_rgb(*c)
            cr.rectangle(0, y0, W, pixel.snap(bh, s) + s)
            cr.fill()
            if i + 1 < len(bands):
                cr.set_source_rgb(*bands[i + 1])
                ys = pixel.snap((i + 1) * bh, s) - s
                for x in range(0, W, 2 * s):
                    cr.rectangle(x + (s if (x // (2 * s)) % 2 else 0), ys, s, s)
                cr.fill()

        # stars
        for x, y, ph in stars:
            a = 0.25 + 0.75 * max(0.0, math.sin(t * 1.4 + ph))
            cr.set_source_rgba(1, 0.95, 0.85, a * 0.8)
            cr.rectangle(x, y, s, s)
            cr.fill()

        # two moons
        mx = W * 0.56
        cr.set_source_rgba(*T["moon"], 0.92)
        pixel.disc(cr, mx, hz * 0.26, 10, s)
        cr.fill()
        cr.set_source_rgba(0.6, 0.5, 0.4, 0.35)
        cr.rectangle(pixel.snap(mx - 3, s), pixel.snap(hz * 0.26 - 3, s), s, s)
        cr.rectangle(pixel.snap(mx + 3, s), pixel.snap(hz * 0.26 + 3, s), s, s)
        cr.fill()
        cr.set_source_rgba(*T["moon"], 0.7)
        pixel.disc(cr, mx + 22, hz * 0.14, 4, s)
        cr.fill()

        # far dunes
        cr.set_source_rgb(*T["dune_far"])
        for x, y, w in pixel.dune_steps(W, s, t, hz - 6, 9, seed=1.3):
            cr.rectangle(x, y, w, hz + s - y)
        cr.fill()

        # the worm rises between the two dune layers
        if self.worm:
            self._draw_worm(cr, T, now, t, hz, s)

        # near dunes
        cr.set_source_rgb(*T["dune_near"])
        for x, y, w in pixel.dune_steps(W, s, t * 1.6, hz + 2, 6, seed=4.1):
            cr.rectangle(x, y, w, hz + 3 * s - y)
        cr.fill()
        cr.set_source_rgb(*T["ground"])
        cr.rectangle(0, hz + 3 * s, W, H)
        cr.fill()
        # re-grain the ground under the dunes
        cr.set_source_rgba(*T["grain"], 1)
        for x, y in lower:
            cr.rectangle(x, y, s, s)
        cr.fill()

        # drifting sand over everything
        storm = now < self.storm_until
        for x, fy, sp, ph in self.sand:
            y = fy * H + math.sin(t * 2 + ph) * 3
            cr.set_source_rgba(*T["sand"], 0.55 if storm else 0.22)
            cr.rectangle(pixel.snap(x, s), pixel.snap(y, s), s * (3 if storm else 1), s)
        cr.fill()

        # spice sparks
        for x, y, _vx, _vy, life, col in self.sparks:
            cr.set_source_rgba(*col, min(1.0, life))
            cr.rectangle(pixel.snap(x, s), pixel.snap(y, s), s, s)
            cr.fill()

        # pixel frame
        cr.restore()
        cr.set_source_rgba(*T["sand"], 0.28)
        for (x, y, w, h) in pixel.stepped_outline(W, H, s):
            cr.rectangle(x, y, w, h)
        cr.fill()

    def _draw_worm(self, cr, T, now, t, hz, s):
        start, x0, x1, h, big = self.worm
        dur = 2.2 if big else 1.5
        n = 22 if big else 15
        p = (now - start) / dur
        u_head = p * (1 + n * 0.034)
        radius = 11 if big else 8
        segs = pixel.worm_segments(u_head, x0, x1, hz + 4, h, radius, n=n)
        light, dark = T["worm"]
        for i, (x, y, r) in enumerate(segs):
            cr.set_source_rgb(*(light if i % 2 else dark))
            pixel.disc(cr, x, y, r, s)
            cr.fill()
        if segs and 0 <= u_head <= 1:
            x, y, r = segs[-1]                      # head: open, toothed mouth
            cr.set_source_rgb(*light)
            pixel.disc(cr, x, y, r * 1.15, s)
            cr.fill()
            cr.set_source_rgb(0.12, 0.05, 0.03)
            pixel.disc(cr, x, y, r * 0.65, s)
            cr.fill()
            cr.set_source_rgb(0.95, 0.88, 0.72)
            for k in range(8):
                a = k * math.pi / 4 + u_head * 3
                cr.rectangle(pixel.snap(x + math.cos(a) * r * 0.75, s),
                             pixel.snap(y + math.sin(a) * r * 0.75, s), s, s)
            cr.fill()
        # sand spray where it leaves and re-enters the dunes
        rng = random.Random(int(start * 1000))
        for sx, active in ((x0, 0 <= u_head < 0.35), (x1, 0.8 < u_head < 1.25)):
            if not active:
                continue
            cr.set_source_rgba(*T["sand"], 0.85)
            for _ in range(14):
                dx = rng.uniform(-16, 16)
                dy = rng.uniform(2, 22) * (0.5 + 0.5 * math.sin(t * 9 + dx))
                cr.rectangle(pixel.snap(sx + dx, s), pixel.snap(hz + 2 - dy, s), s, s)
            cr.fill()
