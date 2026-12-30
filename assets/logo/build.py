#!/usr/bin/env python3
"""Builds every logo file from art.py. Needs pillow.   python3 build.py

Another idea is one changed word: camel, lamp, gate, clock or tent."""
CHOICE = 'camel'
NAME, SUN_IN = 'Parasang', 3       # the name, and the letter the small sun stands in (from 0; an A)

import os
from PIL import Image
import art
from art import Grid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
STATES = ('idle', 'running', 'paused', 'break')
# (body, light): the coloured set has to work on black and on white bars alike
COLOR = {'idle': ('8F8791', '8F8791'), 'running': ('C8603A', 'F2A023'), 'paused': ('C8603A', 'F2A023'), 'break': ('2F9E8C', '2F9E8C')}
ONE = {'light': 'F2F2F2', 'dark': '262626'}


def svg(g, size=None):
    """whole-pixel SVG: one path per colour, equal cells joined to rectangles"""
    paths, seen = {}, set()
    for y in range(g.h):
        for x in range(g.w):
            c = g.c[y][x]
            if not c or (x, y) in seen: continue
            w = 1
            while x+w < g.w and g.c[y][x+w] == c and (x+w, y) not in seen: w += 1
            h = 1
            while y+h < g.h and all(g.c[y+h][i] == c and (i, y+h) not in seen for i in range(x, x+w)): h += 1
            seen.update((i, j) for i in range(x, x+w) for j in range(y, y+h))
            paths[c] = paths.get(c, '')+f'M{x} {y}h{w}v{h}h-{w}z'
    s = size or g.h
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{g.w*s//g.h}" height="{s}" viewBox="0 0 {g.w} {g.h}" shape-rendering="crispEdges">'
            + ''.join(f'<path fill="#{c}" d="{d}"/>' for c, d in paths.items())+'</svg>\n')

def image(g, k=1):
    im = Image.new('RGBA', (g.w, g.h))
    im.putdata([tuple(bytes.fromhex(c))+(255,) if c else (0, 0, 0, 0) for r in g.c for c in r])
    return im.resize((g.w*k, g.h*k), Image.NEAREST)

def save(name, g, k=1, opaque=False):
    im = image(g, k); im = im.convert('RGB') if opaque else im
    im.save(os.path.join(HERE, name), optimize=True)

def text(name, s):
    with open(os.path.join(HERE, name), 'w') as f: f.write(s)

def ico(name, ims):
    ims[-1].save(os.path.join(HERE, name), format='ICO', sizes=[i.size for i in ims], append_images=ims[:-1])

# size: (grid of the tile, grid of the sign, how many screen pixels one cell is)
SIZES = {16: (16, 16, 1), 20: (20, 16, 1), 24: (24, 24, 1), 32: (32, 32, 1), 40: (40, 32, 1), 48: (24, 24, 2), 64: (64, 64, 1),
         128: (64, 64, 2), 256: (64, 64, 4), 512: (64, 64, 8)}

def placed(idea, n, m, round_=True):
    """a sign of grid m in the middle of a tile of grid n"""
    d = (n-m)//2; sign = idea.motif(m)
    g = idea.ground(n) if n == m else idea.ground(n, sign.box()[3]+d)
    g.over(sign, d, d)
    return art.tile(g) if round_ else g

def app(idea, size):
    n, m, k = SIZES[size]; return image(placed(idea, n, m), k)

def tray(idea, state, n, body, light):
    """n: 16, 22 or 24 cells"""
    rows = n > 16 and idea.TRAY22 or idea.TRAY
    rows = rows[state]; g = Grid(n); d = (n-len(rows))//2; g.rows(rows, d, d, {'#': body, 's': light}); return g

def wordmarks(idea):
    """the sign and the name; wide and square, letters for dark and for light grounds, and in one colour.
    The wide ones are 24 cells high: sharp at 24, 48, 72 pixels"""
    for name, body, sun in (('light', 'FFF0CF', 'FFB24A'), ('dark', '3A1230', 'E0782A')):
        w = art.word(NAME.upper(), body, sun, SUN_IN)
        wide = Grid(30+w.w, 24).over(placed(idea, 24, 24)).over(w, 30, 6)
        text(f'wordmark-wide-{name}.svg', svg(wide, 96)); save(f'wordmark-wide-{name}.png', wide, 8)
        sq = Grid(128).over(placed(idea, 64, 64), 32, 20).over(w, (128-w.w)//2, 94)
        text(f'wordmark-square-{name}.svg', svg(sq, 512)); save(f'wordmark-square-{name}.png', sq, 4)
        o = ONE[name]; w = art.word(NAME.upper(), o)
        one = Grid(28+w.w, 24).over(tray(idea, 'running', 24, o, o)).over(w, 28, 6)
        text(f'wordmark-one-colour-{name}.svg', svg(one, 96))
        m = idea.mono(o); text(f'sign-{name}.svg', svg(m.crop(m.box())))

def android(idea):
    """108 cells, the sign inside the safe circle of 66"""
    m = idea.motif(64); b = m.box(); dx, dy = (108-b[2]-b[0])//2, (108-b[3]-b[1])//2
    layers = {'foreground': Grid(108).over(m, dx, dy), 'background': idea.ground(108, b[3]+dy), 'monochrome': Grid(108).over(idea.mono('FFFFFF'), dx, dy)}
    for k, g in layers.items(): text(f'android-{k}.svg', svg(g, 108)); save(f'android-{k}.png', g, 4, k == 'background')

def social(idea):
    """1200 x 630 for the repo and the site"""
    g = idea.ground(126, 106, 240); m = idea.motif(64); w = art.word(NAME.upper(), 'FFF0CF', 'FFB24A', SUN_IN, 2); x, y = (240-w.w)//2, 22
    for j in range(y-3, y+w.h+5):                                                             # no stars behind the name
        for i in range(x-3, x+w.w+5):
            if g.c[j][i] in ('FFD9C0', 'CFE0FF', 'BFF0E0'): g.c[j][i] = g.c[j][i-1]
    g.over(art.word(NAME.upper(), '2A0C20', k=2), x+2, y+2).over(w, x, y).over(m, x-m.box()[0], 106-m.box()[3])
    save('social-1200x630.png', g, 5, True)

def main():
    idea = getattr(art, CHOICE)
    wordmarks(idea); android(idea); social(idea)
    text('icon.svg', svg(placed(idea, 64, 64), 512)); text('icon-small.svg', svg(placed(idea, 32, 32), 32)); text('favicon.svg', svg(placed(idea, 16, 16), 16))
    ims = {s: app(idea, s) for s in SIZES}
    for s, im in ims.items(): im.save(os.path.join(HERE, f'icon-{s}.png'), optimize=True)
    ico('icon.ico', [ims[s] for s in (16, 20, 24, 32, 40, 48, 64, 256)]); ico('favicon.ico', [ims[s] for s in (16, 32, 48)])
    save('apple-touch-icon.png', placed(idea, 36, 32, False), 5, True)

    for st in STATES:
        for name, (b, l) in [('color', COLOR[st])]+[(k, (v, v)) for k, v in ONE.items()]:
            text(f'tray-{st}-{name}.svg', svg(tray(idea, st, 16, b, l), 16))
            for px, n, k in ((16, 16, 1), (22, 22, 1), (24, 24, 1), (32, 16, 2), (44, 22, 2), (48, 24, 2)):
                save(f'tray-{st}-{name}-{px}.png', tray(idea, st, n, b, l), k)


if __name__ == '__main__': main()
