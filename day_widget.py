#!/usr/bin/env python3
"""Day — a small task widget for the Ubuntu desktop.

Today's tasks stacked by priority, unfinished tasks carried over to the
next day, a progress ring, a streak of finished days, a history view,
and three themes: Frosted, Midnight and the pixel-art Deep Desert.

Data: ~/.local/share/day-widget/data.json (override with DAY_WIDGET_DATA).
Layout: day_core.py is the data model, themes.py the palettes, pixel.py the
pixel-art helpers; this file is the GTK 3 interface.
"""
import os
import sys
import math
import random
import datetime as dt

# GNOME on Wayland does not let apps place their own windows.
# Running through XWayland lets us remember where the widget was put.
os.environ.setdefault("GDK_BACKEND", "x11")

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, Gio, GLib, Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from day_core import Store, nice_day, parse_task, TIMEZONES  # noqa: E402
import pixel  # noqa: E402
import themes  # noqa: E402

__version__ = "0.2.0"

DATA_PATH = os.environ.get(
    "DAY_WIDGET_DATA", os.path.expanduser("~/.local/share/day-widget/data.json"))

PRIO_MARK = {1: "!!!", 2: "!!", 3: "!"}
PRIO_NAME = {1: "High", 2: "Medium", 3: "Low"}
SIZE_W = {"s": 296, "m": 330, "l": 380}
SIZE_SCALE = {"s": 0.9, "m": 1.0, "l": 1.15}

# Current look; DayWindow.apply_settings() updates these from the saved settings.
T = themes.get(themes.DEFAULT)     # theme palette
PX = 3                             # size of one "pixel" in the desert theme
SCALE = 1.0                        # text and ring size
CARD_W = SIZE_W["m"]
ANIM = True                        # animations on/off
SNAPSHOT = False                   # rendering a preview image, not running for real

def layout_css(k=1.0):
    """Sizes and spacing, scaled for the Small / Medium / Large setting."""
    def f(px):
        return max(1, round(px * k))
    return f"""
window.day, window.day > box {{ background: transparent; }}
.card {{ padding: {f(20)}px {f(20)}px {f(12)}px {f(20)}px; box-shadow: none; }}
.weekday {{ font-size: {f(11)}px; font-weight: 700; letter-spacing: 1px; }}
.bigdate {{ font-size: {f(25)}px; font-weight: 600; letter-spacing: -0.4px; }}
.meta, .streak {{ font-size: {f(12)}px; }}
.streak {{ font-weight: 600; }}
list, list row, list row:hover, list row:selected, list row:focus {{
  background: transparent; box-shadow: none; outline: none; padding: 0; border: none;
}}
.task {{ padding: {f(9)}px 0; }}
.task-title {{ font-size: {f(14)}px; }}
.task-sub {{ font-size: {f(11)}px; }}
.prio {{ font-size: {f(13)}px; font-weight: 700; }}
.del {{ font-size: {f(15)}px; }}
.card .del:hover {{ color: #FF3B30; }}
.empty {{ font-size: {f(13)}px; }}
entry.add, entry.edit {{
  background: transparent; border: none; box-shadow: none; outline: none;
  font-size: {f(14)}px; padding: 0; min-height: {f(22)}px;
}}
.addrow {{ padding: {f(10)}px 0 {f(4)}px 0; }}
.plus {{ font-size: {f(19)}px; font-weight: 300; }}
button.link {{
  background: none; border: none; box-shadow: none; outline: none;
  font-size: {f(12)}px; font-weight: 600; padding: 2px 4px; min-height: 0;
}}
.footer {{ padding-top: {f(6)}px; }}
.dayhead {{ padding: {f(10)}px 0; }}
.dayname {{ font-size: {f(14)}px; font-weight: 600; }}
.daycount {{ font-size: {f(12)}px; }}
.hist-task {{ font-size: {f(13)}px; padding: 3px 0 3px 4px; }}
.hist-moved {{ font-size: {f(11)}px; }}
.dayitems {{ padding: 4px 0 8px 0; }}
.setting-name {{ font-size: {f(13)}px; }}
.note {{ font-size: {f(11)}px; }}
button.chip {{
  background-image: none; box-shadow: none; outline: none; text-shadow: none;
  padding: {f(3)}px {f(9)}px; min-height: 0; min-width: 0;
}}
button.chip label {{ font-size: {f(12)}px; }}
combobox button {{ background-image: none; box-shadow: none; padding: 2px 8px; min-height: 0; }}
combobox button label {{ font-size: {f(12)}px; }}
"""


def system_tz():
    """The system's time zone name, for the 'System (…)' choice."""
    try:
        real = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in real:
            return real.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return dt.datetime.now().astimezone().tzname() or "local"


def hexc(c):
    return "#%02x%02x%02x" % tuple(int(v * 255) for v in c)


def now_s():
    return GLib.get_monotonic_time() / 1e6


# ─────────────────────────── small widgets ───────────────────────────

def pointer_on_realize(widget):
    def realize(w):
        w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), "pointer"))
    widget.connect("realize", realize)


def clickable(child, on_click):
    box = Gtk.EventBox()
    box.set_visible_window(True)
    box.add(child)
    box.connect("button-press-event", lambda *a: True)
    box.connect("button-release-event", lambda *a: (on_click(), True)[1])
    pointer_on_realize(box)
    return box


def label(text, *classes, xalign=0.0, ellipsize=False):
    lab = Gtk.Label(label=text, xalign=xalign)
    for c in classes:
        lab.get_style_context().add_class(c)
    if ellipsize:
        lab.set_ellipsize(Pango.EllipsizeMode.END)
    return lab


class PixelText(Gtk.DrawingArea):
    """Text in the 5×7 pixel font (desert theme headings)."""

    def __init__(self, scale, color_key="text"):
        super().__init__()
        self.scale, self.color_key, self.text = scale, color_key, ""
        self.set_halign(Gtk.Align.START)
        self.connect("draw", self._draw)

    def set_text(self, text):
        self.text = text
        w, h = pixel.text_size(text, self.scale)
        self.set_size_request(w + self.scale, h + self.scale)
        self.queue_draw()

    def _draw(self, _w, cr):
        pixel.draw_text(cr, self.text, 0, 0, self.scale, (*T[self.color_key], 1),
                        shadow=(0, 0, 0, 0.35))
        return False


class Ring(Gtk.DrawingArea):
    """Progress ring, animated. Smooth in Frosted/Midnight, blocky in Desert."""

    def __init__(self, size, width, font="Ubuntu Sans Bold 10"):
        super().__init__()
        self.set_size_request(size, size)
        self.width, self.font = width, font
        self.value = self.target = 0.0
        self.text = ""
        self.flash = 0.0
        self._tick = None
        self.connect("draw", self._draw)

    def set(self, frac, text="", animate=True):
        self.target, self.text = frac, text
        if not animate:
            self.value = frac
            self.queue_draw()
        elif self._tick is None:
            self._tick = GLib.timeout_add(16, self._step)

    def _step(self):
        d = self.target - self.value
        self.flash = max(0.0, self.flash - 0.03)
        if abs(d) < 0.003 and self.flash <= 0:
            self.value, self._tick = self.target, None
            self.queue_draw()
            return False
        self.value += d * 0.16
        self.queue_draw()
        return True

    def pulse(self):
        self.flash = 1.0
        if self._tick is None:
            self._tick = GLib.timeout_add(16, self._step)

    def _draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        v = max(0.0, min(1.0, self.value))
        full = self.target >= 0.999
        color = T["done"] if full else T["accent"]
        track, ta = T["track"]
        if T["pixel"]:
            self._draw_pixel(cr, W, H, v, color, track, ta)
        else:
            cx, cy = W / 2, H / 2
            r = min(W, H) / 2 - self.width / 2 - 1
            cr.set_line_width(self.width)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_source_rgba(*track, ta)
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.stroke()
            if v > 0.002:
                cr.set_source_rgb(*color)
                cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * v)
                cr.stroke()
            if self.text:
                lay = PangoCairo.create_layout(cr)
                lay.set_font_description(Pango.FontDescription(self.font))
                lay.set_text(self.text, -1)
                tw, th = lay.get_pixel_size()
                cr.set_source_rgb(*T["text"])
                cr.move_to(cx - tw / 2, cy - th / 2)
                PangoCairo.show_layout(cr, lay)
        return False

    def _draw_pixel(self, cr, W, H, v, color, track, ta):
        s = 2 if W < 30 else PX
        count = 12 if W < 30 else 20
        r = min(W, H) / 2 - s * 1.5
        blocks = pixel.ring_blocks(W / 2, H / 2, r, count)
        lit = round(v * count)
        for i, (bx, by) in enumerate(blocks):
            on = i < lit
            if on:
                glow = 0.25 + 0.75 * self.flash
                cr.set_source_rgba(*color, 1)
                cr.rectangle(pixel.snap(bx - s, 1), pixel.snap(by - s, 1), 2 * s, 2 * s)
                cr.fill()
                if self.flash > 0:
                    cr.set_source_rgba(1, 0.9, 0.6, glow * 0.6)
                    cr.rectangle(pixel.snap(bx - s, 1), pixel.snap(by - s, 1), s, s)
                    cr.fill()
            else:
                cr.set_source_rgba(*track, ta + 0.08)
                cr.rectangle(pixel.snap(bx - s, 1), pixel.snap(by - s, 1), 2 * s, 2 * s)
                cr.fill()
        if self.text and W >= 30:
            tw, th = pixel.text_size(self.text, 2)
            pixel.draw_text(cr, self.text, round((W - tw) / 2), round((H - th) / 2), 2,
                            (*T["text"], 1))


class Check(Gtk.DrawingArea):
    """Round checkbox (or a pixel box in Desert), tinted by priority."""

    def __init__(self, prio, done, on_toggle, size=22):
        super().__init__()
        self.set_size_request(size, size)
        self.set_valign(Gtk.Align.CENTER)
        self.prio, self.done, self.hover = prio, done, False
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", lambda *a: True)
        self.connect("button-release-event", lambda *a: (on_toggle(), True)[1])
        self.connect("enter-notify-event", lambda *a: self._hov(True))
        self.connect("leave-notify-event", lambda *a: self._hov(False))
        pointer_on_realize(self)

    def _hov(self, h):
        self.hover = h
        self.queue_draw()

    def _draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        color = T["prio"][self.prio]
        if T["pixel"]:
            s = 2
            n = 8                                   # box is 8×8 pixels
            x0, y0 = (W - n * s) // 2, (H - n * s) // 2
            cr.set_source_rgba(*color, 1)
            if self.done:
                pixel.stepped_rect(cr, x0, y0, n * s, n * s, s, steps=1)
                cr.fill()
                cr.set_source_rgba(*T["ground"], 1)
                for c, r in ((1, 4), (2, 5), (3, 6), (4, 5), (5, 4), (6, 3), (6, 2)):
                    cr.rectangle(x0 + c * s, y0 + (r - 1) * s, s, s)
                cr.fill()
            else:
                for i in range(1, n - 1):
                    for (c, r) in ((i, 0), (i, n - 1), (0, i), (n - 1, i)):
                        cr.rectangle(x0 + c * s, y0 + r * s, s, s)
                cr.fill()
                if self.hover:
                    cr.set_source_rgba(*color, 0.35)
                    cr.rectangle(x0 + 2 * s, y0 + 2 * s, (n - 4) * s, (n - 4) * s)
                    cr.fill()
            return False
        cx, cy, r = W / 2, H / 2, min(W, H) / 2 - 1.5
        if self.done:
            cr.set_source_rgb(*color)
            cr.arc(cx, cy, r + 0.8, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgb(1, 1, 1)
            cr.set_line_width(2)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.move_to(cx - r * 0.42, cy + r * 0.02)
            cr.line_to(cx - r * 0.10, cy + r * 0.34)
            cr.line_to(cx + r * 0.46, cy - r * 0.32)
            cr.stroke()
        else:
            if self.hover:
                cr.set_source_rgba(*color, 0.16)
                cr.arc(cx, cy, r, 0, 2 * math.pi)
                cr.fill()
            cr.set_source_rgba(*color, 0.95)
            cr.set_line_width(1.6)
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.stroke()
        return False


# ─────────────────────────── desert scene ───────────────────────────

class DesertScene:
    """Draws the card background for pixel themes and runs its animations.

    Ambient: twinkling stars, two moons, drifting dunes and sand.
    Events: a sandworm breaches when a task is done, spice bursts when the
    day is complete, and a sandstorm sweeps through when the theme is picked.
    """

    def __init__(self, card, horizon_fn, ring_center_fn):
        self.card = card
        self.horizon_fn = horizon_fn
        self.ring_center_fn = ring_center_fn
        self.rng = random.Random(7)
        self.t0 = now_s()
        self.stars = [(self.rng.random(), self.rng.random(), self.rng.random() * 6.3)
                      for _ in range(26)]
        self.grains = [(self.rng.random(), self.rng.random()) for _ in range(90)]
        self.sand = [[self.rng.random() * CARD_W, self.rng.random(), 8 + self.rng.random() * 22,
                      self.rng.random() * 6.3] for _ in range(34)]
        self.worm = None            # (start_time, x0, x1, height, big)
        self.sparks = []            # [x, y, vx, vy, life, color]
        self.storm_until = 0.0
        self._last = now_s()
        self._timer = None
        self.active = False

    def start(self):
        self.active = True
        if self._timer is None:
            self._timer = GLib.timeout_add(50, self._tick)    # ~20 fps ambient

    def stop(self):
        self.active = False
        if self._timer is not None:
            GLib.source_remove(self._timer)
            self._timer = None

    def _busy(self):
        return self.worm is not None or self.sparks or now_s() < self.storm_until

    def _tick(self):
        if not self.active:
            self._timer = None
            return False
        t = now_s()
        dt_ = min(0.1, t - self._last)
        self._last = t
        W = self.card.get_allocated_width()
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
        self.card.queue_draw()
        # faster frames while something is happening
        want = 33 if self._busy() else 50
        if want != getattr(self, "_rate", 50):
            self._rate = want
            self._timer = GLib.timeout_add(want, self._tick)
            return False
        return True

    # events
    def breach(self, big=False):
        W = self.card.get_allocated_width()
        if big:
            x0, x1, h = W * 0.06, W * 0.94, 74
        else:
            x0 = self.rng.uniform(W * 0.08, W * 0.40)
            x1 = x0 + self.rng.uniform(120, 170)
            h = self.rng.uniform(38, 52)
        self.worm = (now_s(), x0, x1, h, big)

    def burst(self):
        cx, cy = self.ring_center_fn()
        cols = [T["accent"], T["prio"][2], (1.0, 0.85, 0.55)]
        for _ in range(70):
            a = self.rng.uniform(0, 2 * math.pi)
            sp = self.rng.uniform(40, 170)
            self.sparks.append([cx, cy, math.cos(a) * sp, math.sin(a) * sp - 60,
                                self.rng.uniform(0.9, 1.8), self.rng.choice(cols)])

    def storm(self):
        self.storm_until = now_s() + 1.4

    # drawing
    def draw(self, cr):
        W, H = self.card.get_allocated_width(), self.card.get_allocated_height()
        t = now_s() - self.t0 if ANIM else 0.0
        s = PX
        hz = pixel.snap(self.horizon_fn(), s)

        cr.save()
        pixel.stepped_rect(cr, 0, 0, W, H, s, steps=3)
        cr.clip()

        # ground
        cr.set_source_rgb(*T["ground"])
        cr.paint()
        cr.set_source_rgba(*T["grain"], 1)
        for gx, gy in self.grains:
            y = hz + gy * (H - hz)
            cr.rectangle(pixel.snap(gx * W, s), pixel.snap(y, s), s, s)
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
        for sx, sy, ph in self.stars:
            y = sy * hz * 0.6
            a = 0.25 + 0.75 * max(0.0, math.sin(t * 1.4 + ph))
            cr.set_source_rgba(1, 0.95, 0.85, a * 0.8)
            cr.rectangle(pixel.snap(sx * W, s), pixel.snap(y, s), s, s)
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
        for x in range(0, W + s, s):
            y = pixel.snap(pixel.dune_y(x, t, hz - 6, 9, seed=1.3), s)
            cr.rectangle(x, y, s, hz + s - y)
        cr.fill()

        # the worm rises between the two dune layers
        if self.worm:
            self._draw_worm(cr, t, hz, s)

        # near dunes
        cr.set_source_rgb(*T["dune_near"])
        for x in range(0, W + s, s):
            y = pixel.snap(pixel.dune_y(x, t * 1.6, hz + 2, 6, seed=4.1), s)
            cr.rectangle(x, y, s, hz + 3 * s - y)
        cr.fill()
        cr.set_source_rgb(*T["ground"])
        cr.rectangle(0, hz + 3 * s, W, H)
        cr.fill()
        # re-grain the ground under the dunes
        cr.set_source_rgba(*T["grain"], 1)
        for gx, gy in self.grains:
            y = hz + 3 * s + gy * (H - hz - 3 * s)
            cr.rectangle(pixel.snap(gx * W, s), pixel.snap(y, s), s, s)
        cr.fill()

        # drifting sand over everything
        storm = now_s() < self.storm_until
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
        cr.set_line_width(1)
        for (x, y, w, h) in self._outline(W, H, s):
            cr.rectangle(x, y, w, h)
        cr.fill()

    def _outline(self, W, H, s, steps=3):
        """1-px border following the stepped card shape: [(x, y, w, h)]."""
        out = [(steps * s, 0, W - 2 * steps * s, 1), (steps * s, H - 1, W - 2 * steps * s, 1),
               (0, steps * s, 1, H - 2 * steps * s), (W - 1, steps * s, 1, H - 2 * steps * s)]
        for i in range(steps):
            x = (steps - i) * s                     # inner edge of the stair at band i
            ytop, ybot = i * s, H - (i + 1) * s
            out += [(x, ytop, 1, s), (W - x - 1, ytop, 1, s),
                    (x, ybot, 1, s), (W - x - 1, ybot, 1, s)]
            if i > 0:
                out += [(x, ytop, s, 1), (W - x - s, ytop, s, 1),
                        (x, ybot + s - 1, s, 1), (W - x - s, ybot + s - 1, s, 1)]
        out += [(0, steps * s, s, 1), (W - s, steps * s, s, 1),
                (0, H - steps * s - 1, s, 1), (W - s, H - steps * s - 1, s, 1)]
        return out

    def _draw_worm(self, cr, t, hz, s):
        start, x0, x1, h, big = self.worm
        dur = 2.2 if big else 1.5
        n = 22 if big else 15
        p = (now_s() - start) / dur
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


# ──────────────────────────── window ────────────────────────────

DND = [Gtk.TargetEntry.new("day-task", Gtk.TargetFlags.SAME_APP, 0)]


class DayWindow(Gtk.ApplicationWindow):
    def __init__(self, app, store):
        super().__init__(application=app, title="Day")
        self.store = store
        self.new_prio = 2
        self.editing = None
        self._save_pos_id = None
        self._day = store.key
        self.theme_key = None
        self.layout_provider = Gtk.CssProvider()
        self.theme_provider = Gtk.CssProvider()
        screen = Gdk.Screen.get_default()
        Gtk.StyleContext.add_provider_for_screen(
            screen, self.layout_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Gtk.StyleContext.add_provider_for_screen(
            screen, self.theme_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

        self.get_style_context().add_class("day")
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.set_decorated(False)
        self.set_resizable(False)
        # Not keep_below: that puts us under the desktop-icons layer (DING),
        # which then swallows every click. Instead we sink to the bottom of the
        # normal layer whenever we lose focus, so we stay behind other windows.
        self.connect("focus-out-event", lambda *_: self._sink())
        self.connect("map-event", lambda *_: GLib.timeout_add(300, self._sink))
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.stick()

        outer = Gtk.Box()
        self.outer = outer
        self.add(outer)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.get_style_context().add_class("card")
        card.set_size_request(CARD_W, -1)
        self.card = card
        self.scene = DesertScene(card, self._horizon, self._ring_center)
        card.connect("draw", self._draw_card_bg)          # runs before the children
        handle = Gtk.EventBox()
        handle.set_visible_window(False)
        handle.add(card)
        handle.connect("button-press-event", self._start_move)
        outer.add(handle)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(260)
        self.stack.set_vhomogeneous(False)
        self.stack.set_interpolate_size(True)
        card.pack_start(self.stack, True, True, 0)

        self.connect("configure-event", self._on_configure)
        GLib.timeout_add_seconds(30, self._midnight_check)

        self.apply_settings()

        pos = store.data.get("pos")
        if pos and self._on_screen(*pos):
            self.move(*pos)
        else:
            # Top centre: desktop icons usually live along the edges.
            geo = self._monitor_geometry()
            self.move(geo.x + (geo.width - CARD_W) // 2, geo.y + 60)

    # ── settings ──
    def apply_settings(self, announce=False):
        """Read the saved settings and rebuild the widget to match."""
        global T, PX, SCALE, CARD_W, ANIM
        st = self.store.settings
        key = st["theme"] if st["theme"] in themes.THEMES else themes.DEFAULT
        T, self.theme_key = themes.get(key), key
        PX, ANIM = st["pixel"], st["anim"]
        SCALE, CARD_W = SIZE_SCALE[st["size"]], SIZE_W[st["size"]]
        self.layout_provider.load_from_data(layout_css(SCALE).encode())
        self.theme_provider.load_from_data(themes.css(key).encode())
        self.card.set_size_request(CARD_W, -1)
        self.stack.set_transition_duration(260 if ANIM else 0)

        page = self.stack.get_visible_child_name() or "today"
        for child in self.stack.get_children():
            self.stack.remove(child)
            child.destroy()
        self.stack.add_named(self._build_today(), "today")
        self.stack.add_named(self._build_history(), "history")
        self.stack.add_named(self._build_settings(), "settings")
        self.stack.show_all()

        pix = T["pixel"]
        for a, b in ((self.weekday, self.px_weekday), (self.bigdate, self.px_bigdate),
                     (self.hist_kicker, self.px_hist_kicker),
                     (self.hist_title, self.px_hist_title),
                     (self.set_kicker, self.px_set_kicker), (self.set_title, self.px_set_title)):
            a.set_visible(not pix)
            b.set_visible(pix)
        if pix and ANIM:
            self.scene.start()
            if announce:
                self.scene.storm()
        else:
            self.scene.stop()
        self.refresh(animate=False)
        if page == "history":
            self.show_history()
        self.stack.set_visible_child_full(page, Gtk.StackTransitionType.NONE)
        self.resize(1, 1)
        self.queue_draw()

    def set_setting(self, key, value):
        if self.store.settings.get(key) == value and type(self.store.settings.get(key)) is type(value):
            return False
        if self.store.set(key, value):
            if key == "tz":
                self._day = self.store.key
            self.apply_settings(announce=(key == "theme"))
        return False

    def _pick(self, key, value):
        # applied from idle: the clicked button is rebuilt (destroyed) by apply_settings
        GLib.idle_add(self.set_setting, key, value)

    def _chips(self, options, current, key, sensitive=True):
        box = Gtk.Box(spacing=4)
        for value, text in options:
            b = Gtk.Button(label=text)
            sc = b.get_style_context()
            sc.add_class("chip")
            if value == current and type(value) is type(current):
                sc.add_class("on")
            b.set_sensitive(sensitive)
            b.set_relief(Gtk.ReliefStyle.NONE)
            b.connect("clicked", lambda _b, v=value: self._pick(key, v))
            box.pack_start(b, False, False, 0)
        return box

    def _heading(self, kicker, title, kicker_label_attr, title_attr):
        """Kicker + title, both as a normal label and as pixel text."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        k, t = label(kicker.upper(), "weekday"), label(title, "bigdate")
        pk, pt = PixelText(2, "accent"), PixelText(3, "text")
        pk.set_text(kicker)
        pt.set_text(title)
        pt.set_margin_top(4)
        pt.set_margin_bottom(3)
        for wdg in (k, pk, t, pt):
            wdg.set_no_show_all(True)
            box.pack_start(wdg, False, False, 0)
        setattr(self, kicker_label_attr, k)
        setattr(self, "px_" + kicker_label_attr, pk)
        setattr(self, title_attr, t)
        setattr(self, "px_" + title_attr, pt)
        return box

    def _build_settings(self):
        st = self.store.settings
        pix = T["pixel"]
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        head = Gtk.Box()
        head.pack_start(self._heading("Preferences", "Settings", "set_kicker", "set_title"),
                        True, True, 0)
        done = Gtk.Button(label="[ DONE ]" if pix else "Done")
        done.get_style_context().add_class("link")
        done.set_valign(Gtk.Align.START)
        done.connect("clicked", lambda *_: self.stack.set_visible_child_name("today"))
        head.pack_end(done, False, False, 0)
        grip = Gtk.EventBox()
        grip.set_visible_window(False)
        grip.add(head)
        grip.connect("button-press-event", self._start_move)
        v.pack_start(grip, False, False, 0)
        self.set_gap = Gtk.Box()
        self.set_gap.set_size_request(-1, 44 if pix else 12)
        v.pack_start(self.set_gap, False, False, 0)

        grid = Gtk.Grid(column_spacing=14, row_spacing=10)
        rows = [
            ("Theme", self._chips([(k, themes.get(k)["short"]) for k in themes.ORDER],
                                  self.theme_key, "theme")),
            ("Size", self._chips([("s", "S"), ("m", "M"), ("l", "L")], st["size"], "size")),
            ("Animations", self._chips([(True, "On"), (False, "Off")], st["anim"], "anim")),
            ("Pixels", self._chips([(2, "2"), (3, "3"), (4, "4")], st["pixel"], "pixel",
                                   sensitive=pix)),
            ("Time zone", self._tz_combo(st["tz"])),
        ]
        for i, (name, ctrl) in enumerate(rows):
            lab = label(name, "meta", "setting-name")
            lab.set_valign(Gtk.Align.CENTER)
            ctrl.set_halign(Gtk.Align.START)
            grid.attach(lab, 0, i, 1, 1)
            grid.attach(ctrl, 1, i, 1, 1)
        v.pack_start(grid, False, False, 0)

        home = os.path.expanduser("~")
        where = DATA_PATH.replace(home, "~", 1) if DATA_PATH.startswith(home) else DATA_PATH
        if SNAPSHOT:
            where = "~/.local/share/day-widget/data.json"
        note = label(f"Pixels only change Deep Desert.\nTasks are saved in {where}\n"
                     f"Day {__version__}", "meta", "note")
        note.set_line_wrap(True)
        note.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        note.set_max_width_chars(34)
        note.set_margin_top(14)
        note.set_margin_bottom(6)
        v.pack_start(note, False, False, 0)
        return v

    def _tz_combo(self, current):
        combo = Gtk.ComboBoxText()
        zones = list(TIMEZONES)
        if current not in zones:
            zones.append(current)
        for z in zones:
            combo.append(z or "system", z.replace("_", " ") if z else f"System ({system_tz()})")
        combo.set_active_id(current or "system")

        def changed(c):
            zid = c.get_active_id()
            self._pick("tz", "" if zid == "system" else zid)
        combo.connect("changed", changed)
        return combo

    def _draw_card_bg(self, w, cr):
        if T["pixel"]:
            self.scene.draw(cr)
        return False

    def _horizon(self):
        gap = {"history": self.hist_gap, "settings": self.set_gap}.get(
            self.stack.get_visible_child_name(), self.today_gap)
        try:
            _x, y = gap.translate_coordinates(self.card, 0, gap.get_allocated_height())
            return y - 12
        except TypeError:
            return 120

    def _ring_center(self):
        try:
            r = self.ring.get_allocated_width() // 2
            x, y = self.ring.translate_coordinates(self.card, r, r)
            return x, y
        except TypeError:
            return CARD_W - 50, 50

    # ── today view ──
    def _build_today(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        head = Gtk.Box(spacing=12)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.weekday = label("", "weekday")
        self.bigdate = label("", "bigdate")
        self.px_weekday = PixelText(2, "accent")
        self.px_bigdate = PixelText(3, "text")
        self.px_bigdate.set_margin_top(4)
        self.px_bigdate.set_margin_bottom(3)
        for wdg in (self.weekday, self.bigdate, self.px_weekday, self.px_bigdate):
            wdg.set_no_show_all(True)
        metas = Gtk.Box(spacing=8)
        self.meta = label("", "meta")
        self.streak = label("", "streak")
        metas.pack_start(self.meta, False, False, 0)
        metas.pack_start(self.streak, False, False, 0)
        for wdg in (self.weekday, self.px_weekday, self.bigdate, self.px_bigdate):
            texts.pack_start(wdg, False, False, 0)
        texts.pack_start(metas, False, False, 2)
        head.pack_start(texts, True, True, 0)
        self.ring = Ring(round(54 * SCALE), 6.5 * SCALE, f"Ubuntu Sans Bold {round(10 * SCALE)}")
        self.ring.set_valign(Gtk.Align.CENTER)
        head.pack_end(self.ring, False, False, 0)

        grip = Gtk.EventBox()
        grip.set_visible_window(False)
        grip.add(head)
        grip.connect("button-press-event", self._start_move)
        self.today_head = grip
        v.pack_start(grip, False, False, 0)
        self.today_gap = Gtk.Box()
        self.today_gap.set_size_request(-1, 44 if T["pixel"] else 7)  # desert: landscape strip
        v.pack_start(self.today_gap, False, False, 0)

        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(430)
        scroll.add(self.list)
        self.scroll = scroll
        v.pack_start(scroll, True, True, 0)

        self.empty = label("", "empty", xalign=0.0)
        self.empty.set_margin_top(6)
        self.empty.set_margin_bottom(4)
        self.empty.set_no_show_all(True)
        v.pack_start(self.empty, False, False, 0)

        add = Gtk.Box(spacing=10)
        add.get_style_context().add_class("addrow")
        plus = label("+", "plus", xalign=0.5)
        plus.set_size_request(22, -1)
        add.pack_start(plus, False, False, 0)
        self.entry = Gtk.Entry()
        self.entry.get_style_context().add_class("add")
        self.entry.set_has_frame(False)
        self.entry.set_tooltip_text("Enter to add · start or end with !!! / !! / ! for priority\n"
                                    "Drag tasks to reorder · double-click to edit")
        self.entry.connect("activate", self._on_add)
        add.pack_start(self.entry, True, True, 0)
        self.prio_pick = label("", "prio", xalign=1.0)
        add.pack_end(clickable(self.prio_pick, self._cycle_new_prio), False, False, 0)
        v.pack_start(add, False, False, 0)

        pix = T["pixel"]
        foot = Gtk.Box(spacing=2)
        foot.get_style_context().add_class("footer")
        self.hist_btn = Gtk.Button(label="[ HISTORY ]" if pix else "History")
        self.hist_btn.get_style_context().add_class("link")
        self.hist_btn.connect("clicked", lambda *_: self.show_history())
        foot.pack_start(self.hist_btn, False, False, 0)
        gear = Gtk.Button(label="[ SETTINGS ]" if pix else "Settings")
        gear.get_style_context().add_class("link")
        gear.connect("clicked", lambda *_: self.stack.set_visible_child_name("settings"))
        foot.pack_end(gear, False, False, 0)
        self.entry.set_placeholder_text("> new task_" if pix else "New task")
        v.pack_start(foot, False, False, 0)
        return v

    def _monitor_geometry(self):
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        return mon.get_geometry()

    def _on_screen(self, x, y):
        """A saved position can point to a monitor that is gone."""
        disp = Gdk.Display.get_default()
        for i in range(disp.get_n_monitors()):
            g = disp.get_monitor(i).get_geometry()
            if g.x <= x + 60 < g.x + g.width and g.y <= y + 20 < g.y + g.height:
                return True
        return False

    def _sink(self):
        if self.get_window() and self.editing is None:
            self.get_window().lower()
        return False

    def _start_move(self, w, ev):
        if ev.button == 1:
            self.begin_move_drag(ev.button, int(ev.x_root), int(ev.y_root), ev.time)
        return True

    def _on_configure(self, *_):
        if self._save_pos_id:
            GLib.source_remove(self._save_pos_id)
        self._save_pos_id = GLib.timeout_add(600, self._save_pos)
        return False

    def _save_pos(self):
        self._save_pos_id = None
        pos = list(self.get_position())
        if pos != self.store.data.get("pos"):
            self.store.data["pos"] = pos
            self.store.save()
        return False

    def _midnight_check(self):
        if self.store.key != self._day:
            self._day = self.store.key
            self.store.ensure_today()
            self.refresh()
        return True

    def _cycle_new_prio(self):
        self.new_prio = self.new_prio % 3 + 1
        self._paint_new_prio()

    def _paint_new_prio(self):
        self.prio_pick.set_markup(
            f'<span foreground="{hexc(T["prio"][self.new_prio])}">{PRIO_MARK[self.new_prio]}</span>')
        self.prio_pick.get_parent() and self.prio_pick.get_parent().set_tooltip_text(
            f"{PRIO_NAME[self.new_prio]} priority for the next task · click to change")

    def _on_add(self, entry):
        # "!!! call mum" or "call mum !!!" also sets the priority.
        title, prio = parse_task(entry.get_text(), self.new_prio)
        if title:
            self.store.add(title, prio)
        entry.set_text("")
        self.refresh()

    def refresh(self, animate=True):
        self.store.ensure_today()
        tasks = self.store.tasks
        now = self.store.clock()
        pix = T["pixel"]
        self.weekday.set_text(now.strftime("%A").upper())
        self.bigdate.set_text(f"{now.day} {now:%B}")
        self.px_weekday.set_text(now.strftime("%A"))
        self.px_bigdate.set_text(f"{now.day} {now:%B}")
        done, total = self.store.progress()
        left = total - done
        # While tasks are open the ring already says "2/5": no "3 left" next to it.
        if not tasks:
            self.meta.set_text("The sands are quiet" if pix else "A fresh day")
        elif left == 0:
            self.meta.set_text("All done. The desert is yours." if pix else "All done ✓")
        else:
            self.meta.set_text("")
        self.meta.set_visible(bool(self.meta.get_text()))
        self.empty.set_text("No tasks on the horizon.\nWhat will you take on today?" if pix
                            else "Nothing planned yet.\nWhat matters today?")
        s = self.store.streak()
        self.streak.set_text((f"◆ {s} days" if pix else f"🔥 {s}-day streak") if s >= 2 else "")
        self.streak.set_visible(s >= 2)
        self.ring.set_visible(bool(tasks))
        self.ring.set(done / total if total else 0.0, f"{done}/{total}" if total else "",
                      animate and ANIM)
        self._paint_new_prio()

        for row in self.list.get_children():
            self.list.remove(row)
        for t in self.store.ordered():
            self.list.add(self._task_row(t))
        self.list.show_all()
        self.empty.set_visible(not tasks)
        self.scroll.set_visible(bool(tasks))
        self.resize(1, 1)

    def _task_done(self):
        """Celebrate a finished task (the desert theme makes a show of it)."""
        done, total = self.store.progress()
        if not ANIM:
            return
        if not T["pixel"]:
            if total and done == total:
                self.ring.pulse()
            return
        if total and done == total:
            self.scene.breach(big=True)
            self.scene.burst()
            self.ring.pulse()
        else:
            self.scene.breach()

    def _task_row(self, t):
        box = Gtk.Box(spacing=10)
        box.get_style_context().add_class("task")

        def toggle():
            if not self.store.toggle(t["id"]):
                return
            chk.done = t["done"]
            chk.queue_draw()
            if t["done"]:
                self._task_done()
            GLib.timeout_add(140, lambda: (self.refresh(), False)[1])

        chk = Check(t["prio"], t["done"], toggle, size=round(22 * SCALE))
        box.pack_start(chk, False, False, 0)

        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        texts.set_valign(Gtk.Align.CENTER)
        if self.editing == t["id"]:
            ent = Gtk.Entry()
            ent.get_style_context().add_class("edit")
            ent.set_has_frame(False)
            ent.set_text(t["title"])

            def commit(*_):
                if self.editing != t["id"]:
                    return False
                self.store.rename(t["id"], ent.get_text())
                self.editing = None
                GLib.idle_add(lambda: (self.refresh(), False)[1])
                return False

            def cancel(_w, e):
                if e.keyval == Gdk.KEY_Escape:
                    self.editing = None
                    self.refresh()
                    return True
                return False
            ent.connect("activate", commit)
            ent.connect("focus-out-event", commit)
            ent.connect("key-press-event", cancel)
            GLib.idle_add(ent.grab_focus)
            texts.pack_start(ent, False, False, 0)
        else:
            title = label(t["title"], "task-title", ellipsize=True)
            if t["done"]:
                title.get_style_context().add_class("done")
                title.set_markup(f"<s>{GLib.markup_escape_text(t['title'])}</s>")
            texts.pack_start(title, False, False, 0)
            days = self.store.carried_days(t)
            if days and not t["done"]:
                texts.pack_start(self._carried_line(t, days), False, False, 0)
        box.pack_start(texts, True, True, 0)

        # The × is always there and only fades in on hover. Showing and hiding it
        # under the pointer made X11 send leave/enter events in a loop, which
        # made the cursor twitch over the widget.
        hovered = [False]
        dele = label("×", "del", xalign=0.5)
        dele.set_size_request(16, -1)
        dele.set_opacity(0.0)
        del_box = clickable(dele, lambda: hovered[0] and self._delete(t["id"]))
        del_box.set_tooltip_text("Delete")
        box.pack_end(del_box, False, False, 0)

        if not t["done"]:
            mark = label("", "prio", xalign=1.0)
            mark.set_markup(f'<span foreground="{hexc(T["prio"][t["prio"]])}">'
                            f'{PRIO_MARK[t["prio"]]}</span>')
            pbox = clickable(mark, lambda: self._cycle_prio(t["id"]))
            pbox.set_tooltip_text(f"{PRIO_NAME[t['prio']]} priority · click to change")
            box.pack_end(pbox, False, False, 0)

        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        ev.add(box)
        ev.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)

        def hover(w, e, on):
            if not on:
                # Moving onto the ×, the ! marks or the checkbox also reports a
                # "leave": only count it if the pointer really left the row.
                a = w.get_allocation()
                if 0 <= e.x < a.width and 0 <= e.y < a.height:
                    return False
            if hovered[0] != on:
                hovered[0] = on
                dele.set_opacity(1.0 if on else 0.0)
            return False
        ev.connect("enter-notify-event", hover, True)
        ev.connect("leave-notify-event", hover, False)

        def press(_w, e):
            if e.type == Gdk.EventType._2BUTTON_PRESS and not t["done"]:
                self.editing = t["id"]
                GLib.idle_add(lambda: (self.refresh(), False)[1])
            return True
        ev.connect("button-press-event", press)

        # drag & drop: drop a task on another to move it there (and adopt its priority)
        ev.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, DND, Gdk.DragAction.MOVE)
        ev.drag_dest_set(Gtk.DestDefaults.ALL, DND, Gdk.DragAction.MOVE)
        ev.connect("drag-begin", self._drag_begin, box)
        ev.connect("drag-data-get", lambda w, c, sel, i, tm: sel.set(
            sel.get_target(), 8, t["id"].encode()))
        ev.connect("drag-data-received", lambda w, c, x, y, sel, i, tm: self._drop(
            sel.get_data().decode(), t["id"], y < w.get_allocated_height() / 2))
        return ev

    def _carried_line(self, t, days):
        """'↪ from yesterday', '↪ 3rd day', then once stale: '↪ 4th day · let go'."""
        n = days + 1
        nth = f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
        row = Gtk.Box(spacing=4)
        if not self.store.is_stale(t):
            text = "↪ from yesterday" if days == 1 else f"↪ {nth} day"
            row.pack_start(label(text, "task-sub"), False, False, 0)
            return row
        stale = label(f"↪ {nth} day ·", "task-sub", "stale")
        row.pack_start(stale, False, False, 0)
        go = label("let go", "task-sub", "stale", "let-go")
        box = clickable(go, lambda: self._delete(t["id"]))
        box.set_tooltip_text("Drop it from today. It stays in History.")
        row.pack_start(box, False, False, 0)
        return row

    def _drag_begin(self, _w, ctx, box):
        a = box.get_allocation()
        w, h = a.width + 16, a.height
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(surf)
        if T["pixel"]:
            cr.set_source_rgba(*T["ground"], 0.96)
            pixel.stepped_rect(cr, 0, 0, w, h, PX, steps=2)
        else:
            card, _a = T["card"]
            cr.set_source_rgba(*card, 0.96)
            rad = 10
            cr.new_sub_path()
            cr.arc(w - rad, rad, rad, -math.pi / 2, 0)
            cr.arc(w - rad, h - rad, rad, 0, math.pi / 2)
            cr.arc(rad, h - rad, rad, math.pi / 2, math.pi)
            cr.arc(rad, rad, rad, math.pi, 3 * math.pi / 2)
        cr.fill()
        cr.translate(8, 0)
        box.draw(cr)
        Gtk.drag_set_icon_surface(ctx, surf)

    def _drop(self, src_id, dst_id, before):
        if self.store.move(src_id, dst_id, before):
            self.refresh()

    def _cycle_prio(self, tid):
        self.store.cycle_prio(tid)
        self.refresh()

    def _delete(self, tid):
        self.store.delete(tid)
        self.refresh()

    # ── history view ──
    def _build_history(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        head = Gtk.Box()
        self.back_btn = Gtk.Button(label="[ < TODAY ]" if T["pixel"] else "‹ Today")
        self.back_btn.get_style_context().add_class("link")
        self.back_btn.connect("clicked", lambda *_: self.stack.set_visible_child_name("today"))
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.hist_kicker = label("LOOKING BACK", "weekday")
        self.hist_title = label("History", "bigdate")
        self.px_hist_kicker = PixelText(2, "accent")
        self.px_hist_kicker.set_text("Looking back")
        self.px_hist_title = PixelText(3, "text")
        self.px_hist_title.set_text("History")
        self.px_hist_title.set_margin_top(4)
        self.px_hist_title.set_margin_bottom(3)
        for wdg in (self.hist_kicker, self.px_hist_kicker, self.hist_title, self.px_hist_title):
            wdg.set_no_show_all(True)
            texts.pack_start(wdg, False, False, 0)
        self.hist_meta = label("", "meta")
        texts.pack_start(self.hist_meta, False, False, 2)
        head.pack_start(texts, True, True, 0)
        self.back_btn.set_valign(Gtk.Align.START)
        head.pack_end(self.back_btn, False, False, 0)
        grip = Gtk.EventBox()
        grip.set_visible_window(False)
        grip.add(head)
        grip.connect("button-press-event", self._start_move)
        self.hist_head = grip
        v.pack_start(grip, False, False, 0)
        self.hist_gap = Gtk.Box()
        self.hist_gap.set_size_request(-1, 44 if T["pixel"] else 7)
        v.pack_start(self.hist_gap, False, False, 0)

        self.hist_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(460)
        scroll.add(self.hist_box)
        v.pack_start(scroll, True, True, 0)
        v.pack_start(Gtk.Box(), False, False, 6)
        return v

    def show_history(self):
        for c in self.hist_box.get_children():
            self.hist_box.remove(c)
        hist = self.store.history()
        finished, total, ndays = self.store.totals()
        self.hist_meta.set_text(
            f"{finished} of {total} task{'s' if total != 1 else ''} done · "
            f"{ndays} day{'s' if ndays != 1 else ''}"
            if hist else "Nothing yet — your days will show up here.")
        for i, (k, ts) in enumerate(hist):
            self.hist_box.pack_start(self._day_block(k, ts, open_=(i == 0)), False, False, 0)
        self.hist_box.show_all()
        self.stack.set_visible_child_name("history")
        self.resize(1, 1)

    def _day_block(self, key, tasks, open_=False):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        done, kept, moved = self.store.day_stats(tasks)
        head = Gtk.Box(spacing=10)
        head.get_style_context().add_class("dayhead")
        ring = Ring(20, 3.2)
        ring.set(done / kept if kept else 0.0, "", animate=False)
        head.pack_start(ring, False, False, 0)
        head.pack_start(label(nice_day(key), "dayname"), True, True, 0)
        arrow = label("▾" if open_ else "▸", "daycount")
        head.pack_end(arrow, False, False, 0)
        count = f"{done}/{kept}" if kept else ""
        if moved:
            count = f"{count} · {moved} ↪" if count else f"{moved} moved on ↪"
        head.pack_end(label(count, "daycount"), False, False, 0)
        rev = Gtk.Revealer()
        rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        rev.set_transition_duration(200)
        items = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        items.get_style_context().add_class("dayitems")
        for t in sorted(tasks, key=lambda t: (not t["done"], t["prio"])):
            row = Gtk.Box(spacing=8)
            if T["pixel"]:
                mark = "■" if t["done"] else "□"
            else:
                mark = "●" if t["done"] else "○"
            dot = Gtk.Label(xalign=0.5)
            dot.set_markup(f'<span foreground="{hexc(T["prio"][t["prio"]])}" size="small">'
                           f'{mark}</span>')
            row.pack_start(dot, False, False, 0)
            name = label(t["title"], "hist-task", ellipsize=True)
            if t["done"]:
                name.get_style_context().add_class("done")
            row.pack_start(name, True, True, 0)
            if t.get("moved") and not t["done"]:
                row.pack_end(label("moved on ↪", "hist-moved"), False, False, 0)
            items.pack_start(row, False, False, 0)
        rev.add(items)
        rev.set_reveal_child(open_)

        def toggle():
            rev.set_reveal_child(not rev.get_reveal_child())
            arrow.set_text("▾" if rev.get_reveal_child() else "▸")
            GLib.timeout_add(230, lambda: (self.resize(1, 1), False)[1])
        v.pack_start(clickable(head, toggle), False, False, 0)
        v.pack_start(rev, False, False, 0)
        return v


class DayApp(Gtk.Application):
    def __init__(self, unique=True):
        super().__init__(application_id="io.github.ahmed_idani.DayWidget",
                         flags=Gio.ApplicationFlags.FLAGS_NONE if unique
                         else Gio.ApplicationFlags.NON_UNIQUE)
        self.win = None

    def do_activate(self):
        if self.win is None:
            self.win = DayWindow(self, Store(DATA_PATH))
            self.win.show_all()
            self.win.apply_settings()
            self.win.refresh(animate=True)
        # A real timestamp: present() alone sends 0, which GNOME logs as a buggy client.
        gdk_win = self.win.get_window()
        stamp = Gtk.get_current_event_time()
        if not stamp and gdk_win is not None:
            try:
                gi.require_version("GdkX11", "3.0")
                from gi.repository import GdkX11
                stamp = GdkX11.x11_get_server_time(gdk_win)
            except (ValueError, ImportError, TypeError):
                stamp = 0
        self.win.present_with_time(stamp)


def snapshot(path, view="today", theme=None, event=None, delay=900):
    """Render the widget over a wallpaper-like backdrop to a PNG (previews, tests).

    event: "worm" or "done" fires that animation, then shoots mid-way.
    """
    global SNAPSHOT
    SNAPSHOT = True
    app = DayApp(unique=False)

    def go(_a):
        app.do_activate()
        win = app.win
        overrides = {"theme": theme}
        for key, env in (("size", "DAY_WIDGET_SIZE"), ("pixel", "DAY_WIDGET_PIXEL")):
            if os.environ.get(env):
                overrides[key] = int(os.environ[env]) if key == "pixel" else os.environ[env]
        for key, value in overrides.items():
            if value is not None:
                win.store.settings[key] = value   # preview only: not validated or saved
        win.apply_settings()
        if view == "history":
            win.show_history()
        elif view == "settings":
            win.stack.set_visible_child_full("settings", Gtk.StackTransitionType.NONE)
        if event == "worm":
            GLib.timeout_add(300, lambda: (win.scene.breach(), False)[1])
        elif event == "done":
            GLib.timeout_add(300, lambda: (win.scene.breach(big=True), win.scene.burst(),
                                           win.ring.pulse(), False)[-1])

        def shoot():
            a = win.outer.get_allocation()
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, a.width + 80, a.height + 80)
            cr = cairo.Context(surf)
            grad = cairo.LinearGradient(0, 0, a.width + 80, a.height + 80)
            grad.add_color_stop_rgb(0, 0.47, 0.16, 0.36)   # Ubuntu-ish aubergine → orange
            grad.add_color_stop_rgb(0.6, 0.80, 0.30, 0.25)
            grad.add_color_stop_rgb(1, 0.96, 0.55, 0.30)
            cr.set_source(grad)
            cr.paint()
            cr.translate(40, 40)
            win.outer.draw(cr)
            surf.write_to_png(path)
            app.quit()
            return False
        GLib.timeout_add(delay, shoot)
    app.connect("activate", go)
    app.run([sys.argv[0]])


USAGE = """usage: day_widget.py [--version] [--snapshot OUT.png [today|history|settings]]

Env: DAY_WIDGET_DATA=path/to/data.json  DAY_WIDGET_THEME=frosted|midnight|desert
     DAY_WIDGET_SIZE=s|m|l  DAY_WIDGET_PIXEL=2|3|4  DAY_WIDGET_EVENT=worm|done
     (these override the saved settings in snapshots only)"""

if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] in (["-h"], ["--help"]):
        print(USAGE)
    elif args[:1] == ["--version"]:
        print(__version__)
    elif len(args) >= 2 and args[0] == "--snapshot":
        ev = os.environ.get("DAY_WIDGET_EVENT")
        snapshot(args[1], args[2] if len(args) > 2 else "today",
                 theme=os.environ.get("DAY_WIDGET_THEME"), event=ev,
                 delay=1150 if ev else 900)
    else:
        sys.exit(DayApp().run(sys.argv[:1]))
