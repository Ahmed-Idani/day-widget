"""The charts and icons, in art pixels. No GTK, no Qt.

Drawn like the scenes, with the calls in scenes.DRAW_CALLS only.
"""
import pixel

LABEL = 2                          # size of the weekdays' pixels


def fit_labels(labels, slot):
    """The weekdays, so that no two of them touch: "TUE", "TU" or "T"."""
    for n in (3, 2):
        if max((pixel.text_size(t[:n], LABEL)[0] for t in labels), default=0) + 3 * LABEL <= slot:
            return [t[:n] for t in labels]
    return [t[:1] for t in labels]


def week(cr, W, H, s, bars, picked, color, muted, hot=-1):
    """A column for each day. bars: [(label, secs)]; picked: the lit one, -1 is all of them;
    hot: the one under the pointer. Returns the marks as [(x, y, w, h, index)]."""
    slot, foot = W / max(1, len(bars)), 7 * LABEL + 8
    floor, top = H - foot, max(3600, max((secs for _l, secs in bars), default=0))
    wide, hits = max(s, pixel.snap(slot * 0.62, s)), []
    labels = fit_labels([label for label, _s in bars], slot)
    for i, (_label, secs) in enumerate(bars):
        middle, lit = slot * (i + 0.5), picked in (-1, i)
        x = round(middle - wide / 2)
        if secs > 0:
            h = max(s, pixel.snap((floor - s) * secs / top, s))
            cr.set_source_rgba(*color, 1.0 if lit else 0.65 if hot == i else 0.4)
            if h >= 2 * s and wide >= 4 * s:            # a stepped top, like the card's corners
                cr.rectangle(x + s, floor - h, wide - 2 * s, s)
                cr.rectangle(x, floor - h + s, wide, h - s)
            else:
                cr.rectangle(x, floor - h, wide, h)
            cr.fill()
        cr.set_source_rgba(*muted, 0.25)
        cr.rectangle(round(slot * i) + 2, floor, round(slot) - 4, 1)
        cr.fill()
        tw, _th = pixel.text_size(labels[i], LABEL)
        ink = (*color, 1) if picked == i else (*muted, 0.9 if hot == i else 0.55)
        pixel.draw_text(cr, labels[i], round(middle - tw / 2), floor + 7, LABEL, ink)
        hits.append((slot * i, 0, slot, H, i))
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


_GEAR = (".#.#.#.", "#######", ".#...#.", "##...##", ".#...#.", "#######", ".#.#.#.")


_PEN = (".....##", "....###", "...###.", "..###..", ".###...", "##.....", "#......")


def icon(cr, W, H, s, name, color, alpha):
    """▶ play, ▮▮ pause, a gear and a pen, on a 7x7 grid."""
    x, y = (W - 7 * s) // 2, (H - 7 * s) // 2
    cr.set_source_rgba(*color, alpha)
    if name == "pause":
        cr.rectangle(x + s, y, 2 * s, 7 * s)
        cr.rectangle(x + 4 * s, y, 2 * s, 7 * s)
    elif name in ("gear", "pen"):
        for r, line in enumerate(_GEAR if name == "gear" else _PEN):
            for c, on in enumerate(line):
                if on == "#":
                    cr.rectangle(x + c * s, y + r * s, s, s)
    else:
        for r, w in enumerate((1, 2, 3, 4, 3, 2, 1)):
            cr.rectangle(x + 2 * s, y + r * s, w * s, s)
    cr.fill()
