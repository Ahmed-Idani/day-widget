"""The five logo ideas, drawn on small grids. One cell = one art pixel.

Every idea has   ground(n)  the tile behind it, n x n
                 motif(n)   the sign alone, transparent, for n = 16, 24, 32, 64
                 TRAY       four 16-cell pictures: '#' body, 's' the light
"""
import math

NIGHT = ['1B1440', '231A52', '2E2266', '3C2C7A']
DUSK = ['56205A', '822C58', 'AC3E4C', 'D25C34', 'F08C36']
DAY = ['1D5874', '2F7C8C', '5FA7A0', '9CCAAE']
DARK, SUN, HOT, AMBER, CREAM = '1C0A16', 'FFE08A', 'FFF6D0', 'FFB24A', 'FFF0CF'


class Grid:
    def __init__(self, w, h=None):
        self.w, self.h = w, h or w
        self.c = [[None]*self.w for _ in range(self.h)]

    def px(self, x, y, col):
        if 0 <= x < self.w and 0 <= y < self.h: self.c[int(y)][int(x)] = col

    def rect(self, x, y, w, h, col):
        for j in range(int(y), int(y+h)):
            for i in range(int(x), int(x+w)): self.px(i, j, col)

    def disc(self, cx, cy, r, col, y1=999):
        for y in range(self.h):
            for x in range(self.w):
                if y < y1 and (x+.5-cx)**2+(y+.5-cy)**2 <= r*r: self.px(x, y, col)

    def poly(self, pts, col):
        for y in range(self.h):
            for x in range(self.w):
                px, py, inside = x+.5, y+.5, False
                for (ax, ay), (bx, by) in zip(pts, pts[1:]+pts[:1]):
                    if (ay > py) != (by > py) and px < (bx-ax)*(py-ay)/(by-ay)+ax: inside = not inside
                if inside: self.px(x, y, col)

    def rows(self, rows, x, y, pal, k=1):
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch in pal: self.rect(x+i*k, y+j*k, k, k, pal[ch])

    def over(self, other, dx=0, dy=0, k=1):
        for y in range(other.h):
            for x in range(other.w):
                if other.c[y][x]: self.rect(dx+x*k, dy+y*k, k, k, other.c[y][x])
        return self

    def box(self):
        ys = [y for y in range(self.h) if any(self.c[y])]
        xs = [x for x in range(self.w) if any(r[x] for r in self.c)]
        return xs[0], ys[0], xs[-1]+1, ys[-1]+1

    def crop(self, b):
        g = Grid(b[2]-b[0], b[3]-b[1]); g.c = [r[b[0]:b[2]] for r in self.c[b[1]:b[3]]]; return g


def sky(n, cols, w=None, seams=True):
    """flat bands, on big grids with one checkered row between them"""
    g = Grid(w or n, n); m = len(cols)
    for y in range(n):
        i = min(m-1, y*m//n)
        for x in range(g.w):
            nxt = min(m-1, (y+1)*m//n)
            g.px(x, y, cols[nxt] if seams and n >= 48 and nxt != i and (x+y) % 2 else cols[i])
    return g

def dune(g, y, amp, lit, shade, rim=None, peak=.62):
    """one long back, one short steep side in the shade"""
    for x in range(g.w):
        u = x/g.w; h = (u/peak)**1.6 if u < peak else max(0, 1-(u-peak)/(1-peak))**1.3
        top = round(y-amp*h)
        for j in range(top, g.h):
            g.px(x, j, shade if u > peak+(j-(y-amp))/g.h*.55 else lit)
        if rim and u <= peak: g.px(x, top, rim)

def stars(g, col='FFD9C0'):
    n = g.h
    for i in range(math.ceil(g.w/n)):
        for x, y in ((14, 7), (38, 5), (30, 11), (57, 27), (7, 17)): g.px((x+i*61)*n//64, (y+i*3)*n//64, col)

def tile(g):
    """cut the corners in whole steps"""
    n = g.h; r = n*.21
    for y in range(n):
        for x in range(g.w):
            dx = max(r-x-.5, x+.5-(g.w-r), 0); dy = max(r-y-.5, y+.5-(n-r), 0)
            if math.hypot(dx, dy) > r+.15: g.c[y][x] = None
    return g


# ───────── A  the camel carries the sun ─────────
def pad(rows, w, h):
    """rows drawn without the empty border; feet on the last line but one"""
    m = max(map(len, rows)); left = (w-m)//2
    rows = ['.'*left+r.ljust(m, '.') for r in rows]
    top = h-1-len(rows) if h-len(rows) > 1 else h-len(rows)
    return [r.ljust(w, '.') for r in ['']*top+rows+['']*(h-top-len(rows))]

def camel_rows(load, legs, back):
    """glue the load on the back of the camel: load rows, then the body rows"""
    out = []
    for i, b in enumerate(back+legs):
        l = load[i] if i < len(load) else ''
        out.append(''.join(l[k] if k < len(l) and l[k] != '.' else b[k] for k in range(len(b))))
    return out

HEAD16 = ["............##..", "............####", "............####", "............##..", "............##..", "............##..",
          ".########..###..", "#############...", "#.##########....", "..#########....."]
LOAD16 = {'idle': ["...ssss", "..s....s", ".s......s", ".s......s", ".s......s"],
          'running': ["...ssss", "..ssssss", ".ssssssss", ".ssssssss", ".ssssssss"],
          'paused': ["..ss..ss", "..ss..ss", "..ss..ss", "..ss..ss", "..ss..ss"]}
STAND16 = ["..##....##......", "..#......#......", "..#......#......", "..#......#......"]
WALK16 = ["..##....###.....", "..#.#...#.#.....", ".#..#..#...#....", ".#..#..#...#...."]
# on a break the sun is put down: only the camel's own small hump, legs folded
REST16 = ["............##..", "............####", ".....##.....####", "....####....##..", "...######...##..", "..########.###..",
          ".#############..", "#############...", "#.##########....", "..####..####....", ".######..######."]

HEAD22 = ["................###...", "................#####.", "................#####.", "................###...", "................##....",
          "................##....", "................##....", "................##....", "..###########..###....", ".##################...",
          "##.###############....", "#..##############.....", "...#############......"]
LOAD22 = {'idle': [".....sssss", "...ss.....ss", "...s.......s", "..s.........s", "..s.........s", "..s.........s", "..s.........s"],
          'running': [".....sssss", "...sssssssss", "...sssssssss", "..sssssssssss", "..sssssssssss", "..sssssssssss", "..sssssssssss"],
          'paused': ["...sss...sss"]*7}
STAND22 = ["...###.....###........", "...##.......##........", "...##.......##........", "...##.......##........", "...##.......##........", "...##.......##........"]
WALK22 = ["...###.....###........", "...####....####.......", "..##.##...##.##.......", "..##..##..##..##......", ".##...##.##...##......", ".##...##.##...##......"]
REST22 = ["................###...", "................#####.", "................#####.", "......###.......###...", ".....#####......##....",
          "....#######.....##....", "...#########....##....", "..###########..###....", ".#################....", "##.##############.....",
          "#..#############......", "...#############......", "..######....#####.....", "..########...#######.."]

CAMEL32 = [
    ".....sssss..........bbb...", "...sssssssss........bbbb..", "..sshhhhhhsss.......bebbbb", ".ssshhhhhhhsss......bbbbbb", ".sshhhhhhhhhss......bbb...",
    "ssshhhhhhhhhsss.....bbb...", "ssshhhhhhhhhsss.....bb....", "ssshhhhhhhhhsss.....bb....", "qqqqqqqqqqqqqqq....bbb....", "bQqQqQqQqQqQqQb...bbbb....",
    "bqqqqqqqqqqqqqbbbbbbb.....", "bbqqqqqqqqqqqbbbbbbbb.....", "bbbbbbbbbbbbbbbbbbbb......", "b.bbbbbbbbbbbbbbbbb.......", "b.bbbbbbbbbbbbbbbb........",
    "..bbbb......bbbbb.........", "..bbbbb.....bb.bb.........", "..bb.bb.....bb..bb........", ".bb...bb...bb...bb........", ".bb...bb...bb....bb.......", ".bb...bb...bb....bb......."]
CPAL = {'b': DARK, 's': SUN, 'h': HOT, 'q': 'B8321E', 'Q': AMBER, 'e': AMBER, '#': DARK}

def camel64():
    g = Grid(64)
    g.disc(24, 30, 13.6, AMBER, 30); g.disc(24, 30, 12.2, SUN, 30); g.disc(24, 30, 8.6, HOT, 30)
    d = DARK
    for a in ([(10, 38), (18, 38), (15, 46), (12, 54), (8, 54), (10, 46)], [(15, 38), (21, 38), (20, 45), (23, 54), (19, 54), (16, 46)],
              [(30, 38), (37, 38), (34, 46), (31, 54), (27, 54), (30, 46)], [(34, 38), (41, 38), (39, 45), (43, 54), (39, 54), (35, 46)]): g.poly(a, d)
    for x in (8, 19, 27, 39): g.rect(x, 53, 5, 2, d)                                                              # soft wide feet
    g.poly([(7, 32), (9, 30), (38, 30), (43, 33), (43, 40), (37, 43), (30, 43), (20, 41), (12, 41), (8, 38)], d)
    g.poly([(36, 34), (43, 33), (46, 29), (47, 24), (47, 15), (51, 15), (52, 24), (51, 32), (48, 38), (42, 42), (34, 43)], d)   # neck
    g.poly([(46, 13), (48, 11), (53, 11), (56, 14), (60, 15), (60, 19), (58, 20), (52, 19), (50, 21), (47, 21)], d)            # head
    g.rect(46, 10, 2, 3, d); g.rect(6, 32, 2, 9, d); g.rect(5, 40, 2, 4, d)                                       # ear, tail
    g.rect(53, 14, 2, 1, AMBER)
    g.rect(9, 30, 30, 2, AMBER); g.rect(9, 32, 30, 6, 'B8321E')                                                  # the cloth
    for x in range(10, 38, 4): g.rect(x+1, 33, 1, 1, AMBER); g.rect(x, 34, 3, 1, AMBER); g.rect(x+1, 35, 1, 1, AMBER)
    for x in range(9, 39, 2): g.px(x, 38, AMBER)
    for y in range(20, 33): 
        x = next((i for i in range(40, 52) if g.c[y][i] == d), None)
        if x: g.px(x, y, 'D8602C')                                                                                # sun on the neck
    return g

class camel:
    letter, name, line = 'A', 'The camel carries the sun', 'The hump is the sun. While you focus, the camel walks and carries the day.'
    TRAY = {s: pad(camel_rows(LOAD16[s], WALK16 if s == 'running' else STAND16, HEAD16), 16, 16) for s in LOAD16}
    TRAY['break'] = pad(REST16, 16, 16)
    TRAY22 = {s: pad(camel_rows(LOAD22[s], WALK22 if s == 'running' else STAND22, HEAD22), 22, 22) for s in LOAD22}
    TRAY22['break'] = pad(REST22, 22, 22)
    @staticmethod
    def ground(n, feet=None, w=None):
        g = sky(n, DUSK if n > 24 else DUSK[1:], w)
        if n >= 48:
            stars(g)
        dune(g, feet or {16: 14, 24: 21, 32: 29}.get(n, n*.86+1), n//32, '6A2030', '4A1428', 'FFC070' if n >= 32 else None)
        return g
    @staticmethod
    def motif(n):
        g = Grid(n)
        if n == 16:
            g.rows([".ssss.....##.", "ssssss....###", "ssssss....##.", "ssssss....#..", "#######..##..", "##########...", "#########....", "########.....",
                    "##...##......", "#.#..#.#.....", "#.#..#.#....."], 2, 3, CPAL)
        elif n == 24: g.rows([r for i, r in enumerate(camel_rows(LOAD22['running'], WALK22[:1]+WALK22[2:], HEAD22)) if i != 7], 1, 4, CPAL); g.rect(4, 11, 10, 1, 'B8321E')
        elif n == 32: g.rows(CAMEL32, 3, 7, CPAL)
        else: g = camel64()
        return g
    @staticmethod
    def mono(col):
        """one colour, the sun cut free from the back"""
        g = camel64(); g.rect(53, 14, 2, 1, None)
        g.c = [[col if v and not 29 <= y <= 31 or v == DARK else None for v in r] for y, r in enumerate(g.c)]
        return g
