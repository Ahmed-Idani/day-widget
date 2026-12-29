"""The charts of the statistics window, in art pixels. No GTK, no Qt.

Drawn like the scenes, with the calls in scenes.DRAW_CALLS only. Each chart
returns its marks as [(x, y, w, h, index)], so the UI can show what is under
the pointer. One colour each: length and strength carry the numbers.
"""
import math

import pixel

AXIS = 2                           # size of the axis text's pixels
HEAT_STEPS = (0.22, 0.42, 0.62, 0.81, 1.0)


def nice_top(secs):
    """The top of a time axis, in hours: 1, 2, 4, 6, 8, 12, 16 …"""
    hours = secs / 3600
    for top in (1, 2, 4, 6, 8, 12, 16, 24, 32, 40, 60, 80, 120, 168):
        if hours <= top:
            return top
    return math.ceil(hours / 24) * 24


def fit_labels(labels, slot, gap=4 * AXIS):
    """The labels, so that no two of them touch: weekdays get shorter ("WE", then "W"),
    and of dates every second, third … one stays, counted from the last."""
    named = [i for i, text in enumerate(labels) if text]
    if len(named) < 2:
        return list(labels)
    room = slot * min(b - a for a, b in zip(named, named[1:])) - gap

    def wide(texts):
        return max(pixel.text_size(t, AXIS)[0] for t in texts if t)
    if all(labels[i].isalpha() for i in named):
        shorter = [list(labels), [t[:2] for t in labels], [t[:1] for t in labels]]
        return next((texts for texts in shorter if wide(texts) <= room), shorter[-1])
    step = math.ceil((wide(labels) + gap) / (room + gap))
    keep = set(named[::-1][::step])
    return [t if i in keep else "" for i, t in enumerate(labels)]


def bars(cr, W, H, s, values, labels, color, muted, hot=-1, grow=1.0):
    """Columns of seconds with an hour axis. hot: the index under the pointer.
    grow: 0..1 while the chart comes up."""
    top = nice_top(max(values, default=0))
    left, foot = pixel.text_size(f"{top}H", AXIS)[0] + 10, 7 * AXIS + 8
    x0, y0, plot_w, plot_h = left, 8, W - left, H - foot - 8
    for part in (0, 0.5, 1):
        y = round(y0 + plot_h * (1 - part))
        cr.set_source_rgba(*muted, 0.30 if part == 0 else 0.12)
        cr.rectangle(x0, y, plot_w, 1)
        cr.fill()
        value = top * part
        if part and value == int(value):
            text = f"{int(value)}H"
            tw, th = pixel.text_size(text, AXIS)
            pixel.draw_text(cr, text, left - 10 - tw, y - th // 2, AXIS, (*muted, 0.55))
    n, hits = max(1, len(values)), []
    slot = plot_w / n
    labels = fit_labels(labels, slot)
    bar_w = max(s, min(9 * s, pixel.snap(slot - max(2, s), s)))
    for i, v in enumerate(values):
        cx = x0 + slot * (i + 0.5)
        x = round(cx - bar_w / 2)
        h = pixel.snap(plot_h * v * _ease(grow, i / n) / (top * 3600), s)
        if v > 0:
            h = max(h, s)
            cr.set_source_rgba(*color, 1.0 if hot in (-1, i) else 0.55)
            if h >= 3 * s and bar_w >= 4 * s:          # a stepped top, like the card's corners
                cr.rectangle(x + s, y0 + plot_h - h, bar_w - 2 * s, s)
                cr.rectangle(x, y0 + plot_h - h + s, bar_w, h - s)
            else:
                cr.rectangle(x, y0 + plot_h - h, bar_w, h)
            cr.fill()
        if labels[i]:
            tw, _th = pixel.text_size(labels[i], AXIS)
            pixel.draw_text(cr, labels[i], round(min(max(cx - tw / 2, x0), W - tw)),
                            H - 7 * AXIS, AXIS, (*muted, 0.55))
        hits.append((x0 + slot * i, 0, slot, H, i))
    return hits


def _ease(grow, late):
    """How far a mark has come up; the later ones (late: 0..1) start after the first."""
    t = min(1.0, max(0.0, (grow * 1.5 - late * 0.5)))
    return 1 - (1 - t) ** 3


def heat_level(value, top):
    """0 for nothing, else 1..5."""
    return 0 if value <= 0 or top <= 0 else max(1, math.ceil(len(HEAT_STEPS) * value / top))


def heat(cr, W, H, grid, names, color, muted, hot=-1, grow=1.0):
    """Weekday by hour, coming in from the left. Index: weekday * 24 + hour."""
    left = pixel.text_size("WWW", AXIS)[0] + 10
    foot = 7 * AXIS + 8
    cw, ch = (W - left) / 24, (H - foot) / 7
    top, hits = max(max(row) for row in grid), []
    for d in range(7):
        pixel.draw_text(cr, names[d], 0, round(ch * d + (ch - 7 * AXIS) / 2), AXIS, (*muted, 0.55))
        for h in range(24):
            level = heat_level(grid[d][h], top) if h < 24 * grow else 0
            x, y = round(left + cw * h), round(ch * d)
            w, hh = round(left + cw * (h + 1)) - x - 2, round(ch * (d + 1)) - y - 2
            if level:
                cr.set_source_rgba(*color, HEAT_STEPS[level - 1])
            else:
                cr.set_source_rgba(*muted, 0.07)
            cr.rectangle(x, y, w, hh)
            cr.fill()
            if hot == d * 24 + h:
                cr.set_source_rgba(*muted, 0.9)
                for box in ((x, y, w, 1), (x, y + hh - 1, w, 1), (x, y, 1, hh), (x + w - 1, y, 1, hh)):
                    cr.rectangle(*box)
                cr.fill()
            hits.append((x, y, w + 2, hh + 2, d * 24 + h))
    for h in range(0, 24, 6):
        pixel.draw_text(cr, f"{h}:00", round(left + cw * h), H - 7 * AXIS, AXIS, (*muted, 0.55))
    return hits


def hbar(cr, W, H, s, frac, color, muted, thick=2):
    """One horizontal bar on its track, `thick` art pixels high."""
    y, h = (H - thick * s) // 2, thick * s
    cr.set_source_rgba(*muted, 0.10)
    cr.rectangle(0, y, W, h)
    cr.fill()
    if frac > 0:
        cr.set_source_rgba(*color, 1)
        cr.rectangle(0, y, max(s, pixel.snap(W * min(1.0, frac), s)), h)
        cr.fill()


def spark(cr, W, H, s, values, color, muted):
    """Seven tiny columns, the last one is today."""
    top, slot = max(max(values, default=0), 1), W // max(1, len(values))
    for i, v in enumerate(values):
        h = max(s, pixel.snap(H * v / top, s)) if v > 0 else s
        if v > 0:
            cr.set_source_rgba(*color, 1.0 if i == len(values) - 1 else 0.55)
        else:
            cr.set_source_rgba(*muted, 0.18)
        cr.rectangle(i * slot, H - h, slot - 2, h)
        cr.fill()


_MARKS = {"moved": ("..#..", "...#.", "#####", "...#.", "..#.."),
          "work": ("..#..", "..#..", "#####", "..#..", "..#..")}
MARK = 5                           # a mark is 5x5 of its pixels


def mark_px(s):
    """The size of a mark's pixels: readable, whatever the size of the art's."""
    return max(2, s - 1)


def mark(cr, x, y, u, state, color, muted):
    """One task: done is a full block, open an empty one, moved an arrow, work a plus."""
    n = MARK * u
    if state == "done":
        cr.set_source_rgba(*color, 1)
        pixel.stepped_rect(cr, x, y, n, n, u // 2, steps=1)
    elif state == "open":
        cr.set_source_rgba(*muted, 0.55)
        for box in ((x, y, n, 1), (x, y + n - 1, n, 1), (x, y, 1, n), (x + n - 1, y, 1, n)):
            cr.rectangle(*box)
    else:
        cr.set_source_rgba(*muted, 0.75 if state == "moved" else 0.45)
        for r, line in enumerate(_MARKS[state]):
            for c, on in enumerate(line):
                if on == "#":
                    cr.rectangle(x + c * u, y + r * u, u, u)
    cr.fill()


def marks(cr, W, H, s, tasks, colors, muted):
    """A day as a row of marks. tasks: [(state, prio)]. Many of them stand closer, then overlap."""
    u = mark_px(s)
    step = min((MARK + 2) * u, (W - MARK * u) / max(1, len(tasks) - 1))
    for i, (state, prio) in enumerate(tasks):
        mark(cr, round(i * step), (H - MARK * u) // 2, u, state, colors.get(prio, muted), muted)


CAL_GAP, CAL_FOOT = 3, 7 * AXIS + 5


def calendar_weeks(W, H):
    """How many weeks fit next to each other."""
    return max(1, int((W + CAL_GAP) // ((H - CAL_FOOT) / 7)))


def calendar(cr, W, H, days, color, muted, hot=-1, grow=1.0):
    """A square a day, a column a week, the newest on the right. days: [(value, any, month)] from a
    Monday to today, value 0..1 the strength; any: something happened that day;
    month: its name, under the week it starts."""
    step, weeks = (H - CAL_FOOT) / 7, math.ceil(len(days) / 7)
    size, left, hits = round(step) - CAL_GAP, W + CAL_GAP - weeks * step, []
    for i, (value, happened, month) in enumerate(days):
        week, weekday = divmod(i, 7)
        x, y = round(left + week * step), round(weekday * step)
        if value > 0 and week < weeks * grow:
            cr.set_source_rgba(*color, HEAT_STEPS[heat_level(value, 1) - 1])
        else:
            cr.set_source_rgba(*muted, 0.24 if happened else 0.08)
        cr.rectangle(x, y, size, size)
        cr.fill()
        if hot == i:
            cr.set_source_rgba(*muted, 0.9)
            for box in ((x, y, size, 1), (x, y + size - 1, size, 1), (x, y, 1, size),
                        (x + size - 1, y, 1, size)):
                cr.rectangle(*box)
            cr.fill()
        if month and x + pixel.text_size(month, AXIS)[0] <= W:
            pixel.draw_text(cr, month, x, H - 7 * AXIS, AXIS, (*muted, 0.55))
        hits.append((x, y, size + CAL_GAP, size + CAL_GAP, i))
    return hits


_GEAR = (".#.#.#.", "#######", ".#...#.", "##...##", ".#...#.", "#######", ".#.#.#.")


def icon(cr, W, H, s, name, color, alpha):
    """▶ play, ▮▮ pause, a gear, on a 7x7 grid."""
    x, y = (W - 7 * s) // 2, (H - 7 * s) // 2
    cr.set_source_rgba(*color, alpha)
    if name == "pause":
        cr.rectangle(x + s, y, 2 * s, 7 * s)
        cr.rectangle(x + 4 * s, y, 2 * s, 7 * s)
    elif name == "gear":
        for r, line in enumerate(_GEAR):
            for c, on in enumerate(line):
                if on == "#":
                    cr.rectangle(x + c * s, y + r * s, s, s)
    else:
        for r, w in enumerate((1, 2, 3, 4, 3, 2, 1)):
            cr.rectangle(x + 2 * s, y + r * s, w * s, s)
    cr.fill()
