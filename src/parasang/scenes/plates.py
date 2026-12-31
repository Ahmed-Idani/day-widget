"""Text and buttons in the style of the scenes. No UI imports."""
from parasang.art import pixel
from parasang.scenes.cells import blank, box, cut, halo, join, move, span
from parasang.scenes.hours import AMBER, WHITE, mix, rgb

ICONS = {
    "pause": ["##..##"] * 8,
    "stop": ["######"] * 6,
    "play": ["##....", "####..", "######", "######", "####..", "##...."]}
INK = {AMBER: rgb("2A1008")}


def write(sheet, text, x, y, k, colour, shadow=None):
    """Pixel letters, k cells for a dot. shadow: the colour of a thin outline, which keeps
    them readable on a bright sky and in front of the moon."""
    lit = pixel.runs(pixel.text_cells(text))
    if shadow is not None:
        m = blank(sheet.h)
        for col, row, n in lit:
            for yy in range(y + row * k - 1, y + row * k + k + 2):
                if 0 <= yy < sheet.h:
                    m[yy] |= span(x + col * k - 1, x + (col + n) * k + 1 + (yy > y + row * k))
        sheet.mask(m, shadow, 0.85)
    sheet.cells([(x + col * k, y + row * k, n * k, k) for col, row, n in lit], colour)


def fit_text(text, room, k):
    """(text, k) that fits into so many cells: smaller letters first, then a shorter text."""
    text = pixel.normalize(text)
    while k > 1 and pixel.text_size(text, k)[0] > room:
        k -= 1
    if pixel.text_size(text, k)[0] > room:
        keep = max(0, (room + k) // (pixel.ADVANCE * k) - 2)
        text = text[:keep].rstrip() + ".." if keep else ""
    return text, k


def plate(sheet, x, y, w, h, label, colour=AMBER, on=True, k=2):
    """A button: a lit plate that lies in the sand. label: an icon's name or a text."""
    m = join(join(box(sheet.h, x + 2, y, w - 4, h), box(sheet.h, x + 1, y + 1, w - 2, h - 2)),
             box(sheet.h, x, y + 2, w, h - 4))
    top = cut(m, move(m, 0, 1))
    if on:
        sheet.light(halo(m, sheet.w, lambda d: 0.55 * 0.8 ** d, 9, 5), colour, 0.6)
        sheet.mask(move(m, 0, 3), mix((0, 0, 0), colour, 0.35))
        sheet.mask(m, colour)
        sheet.mask(top, mix(colour, WHITE, 0.6))
        sheet.mask(cut(m, move(m, 0, -2)), mix((0, 0, 0), colour, 0.72))
        ink = INK.get(colour, rgb("06302C"))
    else:
        sheet.mask(m, colour, 0.13)
        sheet.mask(top, colour, 0.35)
        ink = colour
    if label in ICONS:
        icon = ICONS[label]
        x0, y0 = x + (w - len(icon[0]) * k) // 2, y + (h - len(icon) * k) // 2
        sheet.cells([(x0 + i * k, y0 + j * k, k, k) for j, row in enumerate(icon)
                     for i, ch in enumerate(row) if ch == "#"], ink)
    elif label:
        label, k = fit_text(label, w - 6, k)
        tw, th = pixel.text_size(label, k)
        write(sheet, label, x + (w - tw + 1) // 2, y + (h - th) // 2, k, ink)
