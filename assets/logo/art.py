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

# the letters of the wordmark: heavy, corners cut in steps. Every A is a gate, and in one of them stands the sun
def letter(ch, body, sun=None, w=11, h=12, s=3):
    g = Grid(w, h); c = s-1; m = (h-s)//2                                                     # m: the middle bar
    def bar(x, y, bw, bh): g.rect(x, y, bw, bh, body)
    def cut(x, y, dx, dy, n=c):                                                               # a corner, seen from outside
        for j in range(n):
            for i in range(n-j): g.px(x+i*dx, y+j*dy, None)
    def soft(x, y): g.px(x, y, body)                                                          # and one cell inside it
    r, b = w-1, h-1
    if ch == 'A':
        bar(0, 0, s, h); bar(w-s, 0, s, h); bar(0, 0, w, s); y = h*3//5; bar(0, y, w, s-1 or 1)
        cut(0, 0, 1, 1); cut(r, 0, -1, 1); soft(s, s); soft(r-s, s)
        if sun:
            i = w-2*s; g.rect(s, y-2, i, 2, sun)
            if y-s > 3: g.rect(s+1, y-3, i-2, 1, sun)
    elif ch in 'PR':
        bar(0, 0, s, h); bar(0, 0, w, s); bar(0, m+1, w, s); bar(w-s, 0, s, m+1+s)
        cut(r, 0, -1, 1); cut(r, m+s, -1, -1); soft(r-s, s); soft(r-s, m)
        if ch == 'R':
            bar(w-s, m+s+1, s, h-m-s-1); g.px(w-s-1, m+s+1, body); g.px(w-s, m+s, body)
    elif ch == 'S':
        bar(0, 0, w, s); bar(0, 0, s, m+s); bar(0, m, w, s); bar(w-s, m, s, h-m); bar(0, h-s, w, s)
        cut(0, 0, 1, 1); cut(r, 0, -1, 1, c-1); cut(0, m+s-1, 1, -1); cut(r, m, -1, 1); cut(r, b, -1, -1); cut(0, b, 1, -1, c-1)
        soft(s, s); soft(r-s, h-s-1)
    elif ch == 'N':
        bar(0, 0, s, h); bar(w-s, 0, s, h); n = w-2*s
        for j in range(h):
            x = s+(j-2)*n/(h-5)
            for i in range(s, w-s):
                if x-s <= i < x+.5: g.px(i, j, body)
    elif ch == 'G':
        bar(0, 0, w, s); bar(0, 0, s, h); bar(0, h-s, w, s); bar(w-s, m+1, s, h-m-1); bar(w//2, m+1, w-w//2, s-1 or 1)
        cut(0, 0, 1, 1); cut(r, 0, -1, 1, c-1); cut(0, b, 1, -1); cut(r, b, -1, -1, c-1); soft(s, s); soft(s, h-s-1)
    else: raise ValueError(f'the wordmark has no letter {ch!r} yet')
    return g

def word(name, body, sun=None, sun_in=None, k=1, gap=2, **size):
    """sun_in: which letter the sun stands in, counted from 0"""
    ls = [letter(ch, body, sun if i == sun_in else None, **size) for i, ch in enumerate(name)]
    g = Grid(sum(l.w+gap for l in ls)*k-gap*k, ls[0].h*k); x = 0
    for l in ls: g.over(l, x, 0, k); x += (l.w+gap)*k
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
# idle: no sun yet, only the camel's own small hump
LOAD16 = {'idle': ["", "", "", "....###", "...#####", "..#######"],
          'running': ["...ssss", "..ssssss", ".ssssssss", ".ssssssss", ".ssssssss"],
          'paused': ["..ss..ss", "..ss..ss", "..ss..ss", "..ss..ss", "..ss..ss"]}
STAND16 = ["..##....##......", "..#......#......", "..#......#......", "..#......#......"]
WALK16 = ["..##....###.....", "..#......#.##...", ".#.......#..#...", ".#.......#......"]
# on a break the sun is put down: only the camel's own small hump, legs folded
REST16 = ["............##..", "............####", ".....##.....####", "....####....##..", "...######...##..", "..########.###..",
          ".#############..", "#############...", "#.##########....", "..####..####....", ".######..######."]

HEAD22 = ["................###...", "................#####.", "................#####.", "................###...", "................##....",
          "................##....", "................##....", "................##....", "..###########..###....", ".##################...",
          "##.###############....", "#..##############.....", "...#############......"]
LOAD22 = {'idle': ["", "", "", "", ".......###", "......#####", ".....#######", "....#########"],
          'running': [".....sssss", "...sssssssss", "...sssssssss", "..sssssssssss", "..sssssssssss", "..sssssssssss", "..sssssssssss"],
          'paused': ["...sss...sss"]*7}
STAND22 = ["...###.....###........", "...##.......##........", "...##.......##........", "...##.......##........", "...##.......##........", "...##.......##........"]
WALK22 = ["...###.....###........", "...##.......####......", "..###.......##.##.....", "..##........##..##....", ".##.........##........", ".##.........##........"]
WALK24 = ["...###.....###........", "..###......#####......", "..##.......##..##.....", ".##........##.........", ".##........##........."]   # one row shorter, in the tile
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
    g.poly([(46, 14), (48, 12), (53, 12), (56, 14), (60, 15), (61, 17), (60, 20), (57, 20), (52, 19), (50, 21), (47, 21)], d)            # head
    g.rect(45, 11, 2, 3, d); g.rect(47, 12, 1, 1, d); g.rect(6, 32, 2, 9, d); g.rect(5, 40, 2, 4, d)                                       # ear, tail
    g.rect(50, 18, 8, 2, d); g.px(52, 14, HOT); g.rect(55, 14, 1, 6, 'B8321E'); g.rect(48, 20, 7, 1, 'B8321E'); g.px(55, 17, AMBER)            # eye and bridle
    g.rect(9, 30, 30, 2, AMBER); g.rect(9, 32, 30, 6, 'B8321E')                                                  # the cloth
    for x in range(9, 39): g.px(x, 33+abs((x-9) % 6-3), AMBER)                                                  # a woven zigzag
    for x in range(9, 39, 2): g.px(x, 38, AMBER)
    for y in range(20, 33): 
        x = next((i for i in range(40, 52) if g.c[y][i] == d), None)
        if x: g.px(x, y, 'D8602C')                                                                                # sun on the neck
    return g

class Idea:
    TRAY22 = None
    @classmethod
    def mono(cls, col):
        g = Grid(64); r = cls.TRAY['running']; g.rows(r, 8, 8, {'#': col, 's': col}, 3); return g

class camel(Idea):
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
        elif n == 24: g.rows([r for i, r in enumerate(camel_rows(LOAD22['running'], WALK24, HEAD22)) if i != 7], 1, 4, CPAL); g.rect(4, 11, 10, 1, 'B8321E')
        elif n == 32: g.rows(CAMEL32, 3, 7, CPAL)
        else: g = camel64()
        return g
    @staticmethod
    def mono(col):
        """one colour, the sun cut free from the back"""
        g = camel64()
        g.c = [[col if v and v != HOT and not 29 <= y <= 31 or v == DARK or (v and 20 < y < 29) else None for v in r] for y, r in enumerate(g.c)]
        return g


# ───────── B  the lamp in front ─────────
def rows16(top, *mid):
    return pad(top+list(mid), 16, 16)

class lamp(Idea):
    letter, name, line = 'B', 'The lamp in front', 'The first traveller carries the light. Focus lights the lamp, stopping puts it out.'
    @staticmethod
    def _t(inner):
        t = [".########.......", ".#......#.......", ".#....#####.....", ".#...#######....", ".#..#.......#..."]
        t += [".#..#"+r+"#..." for r in inner]+[".#..#.......#...", ".#...#######....", ".#....#####.....", ".#..............", ".#.............."]
        return pad(t, 16, 16)
    TRAY = {'idle': _t.__func__(["......."]*4), 'running': _t.__func__(["...s...", "..sss..", ".sssss.", "..sss.."]),
            'paused': _t.__func__([".ss.ss."]*4), 'break': _t.__func__([".......", ".......", ".......", ".sssss."])}
    @staticmethod
    def ground(n, feet=None, w=None):
        g = sky(n, NIGHT, w)
        if n >= 32: stars(g, 'CFE0FF')
        c = (g.w*.6, n*.52) if not w else (n*.47, n*.63)
        g.disc(*c, n*.42, '4A3478'); g.disc(*c, n*.33, '6E4274')
        dune(g, feet or round(n*.88), n//32, '1C1440', '120C2C', '6A5A9A' if n >= 32 else None)
        return g
    @staticmethod
    def motif(n):
        g = Grid(n); W, F = 'F0C48A', 'E07A3A'
        if n < 32:
            k = 1 if n == 16 else 2; L = 6 if n == 16 else 9; w = 7 if n == 16 else 11; x0, y0 = n//8, n//8; h = 5 if n == 16 else 7
            b = round(n*.88)
            g.rect(x0, y0, k, b-y0, W); g.rect(x0, y0, L+w//2-x0+1, k, W); g.rect(L+w//2, y0+k, 1, k, W)
            y = y0+2*k; g.rect(L+2, y, w-4, 1, F); g.rect(L+1, y+1, w-2, 1, F)
            g.rect(L, y+2, w, h, AMBER); g.rect(L+w//2-(k-1)-1, y+3, 2*k+1, h-2, HOT); g.rect(L, y+2+h, w, 1, F); g.rect(L+2, y+3+h, w-4, 1, F)
            return g
        u = n//32
        g.rect(5*u, 5*u, 2*u, 23*u, W); g.rect(6*u, 4*u, 14*u, 2*u, W)
        g.rect(19*u, 5*u, u, 3*u, W)
        g.poly([(18*u, 8*u), (21*u, 8*u), (26*u, 12*u), (13*u, 12*u)], F); g.rect(12*u, 12*u, 15*u, u, F)
        g.rect(13*u, 13*u, 13*u, 9*u, AMBER)
        g.disc(19.5*u, 18*u, 4.3*u, SUN, 22*u); g.disc(19.5*u, 18.6*u, 2.6*u, HOT, 21*u); g.rect(19*u, 14*u, u, 3*u, HOT)
        for x in (13, 25): g.rect(x*u, 13*u, u, 9*u, F)
        g.rect(12*u, 22*u, 15*u, u, F); g.rect(14*u, 23*u, 11*u, u, 'A84A2A')
        return g


# ───────── C  the gate of sand ─────────
class gate(Idea):
    letter, name, line = 'C', 'The gate', 'A giant building of sand, lit from inside. It is the D of our first name, Day.'
    @staticmethod
    def _t(inner):
        t = ["##.##.##........", "##########......", "###########.....", "###......###...."]
        return pad(t+["##"+r+"##...." for r in inner]+["###......###....", "###########.....", "##########......"], 16, 16)
    TRAY = {'idle': _t.__func__(["........"]*6), 'running': _t.__func__([".sssss..", ".ssssss.", ".ssssss.", ".ssssss.", ".ssssss.", ".sssss.."]),
            'paused': _t.__func__([".ss..ss."]*6), 'break': _t.__func__(["........"]*3+[".ssssss.", ".ssssss.", ".sssss.."])}
    @staticmethod
    def ground(n, feet=None, w=None):
        g = sky(n, ['35225C', '66306E', 'A54770', 'DE7568', 'F8B57C'], w)
        dune(g, feet or round(n*.84), n//16, 'A05A56', '6A3650', 'FFD9A8' if n >= 32 else None)
        return g
    @staticmethod
    def motif(n):
        g = Grid(n); u = n/64; r = lambda v: round(v*u); T, S, L = 'FFDDA8', '4A2440', '8A3A2E'
        x0, x1, y0, y1 = r(12), r(52), r(13), r(56); s = max(3, r(12)); c = r(12)
        def D(dx, inset, col):
            a, b, t, z, k = x0+inset+dx, x1-inset+dx, y0+inset, y1-inset, c-inset*.4
            g.poly([(a, t), (b-k, t), (b, t+k), (b, z-k), (b-k, z), (a, z)], col)
        if n >= 32: D(r(3), 0, S)
        D(0, 0, T)
        for x in range(x0, x1-c, max(2, r(8))): g.rect(x, y0-r(4), max(1, r(4)), r(4), T)
        hole = Grid(n); inside = [(x0+s, y0+s), (x1-s-c*.35, y0+s), (x1-s, y0+s+c*.35), (x1-s, y1-s-c*.35), (x1-s-c*.35, y1-s), (x0+s, y1-s)]
        g.poly(inside, L); hole.poly(inside, L)
        if n >= 32: 
            m = Grid(n); m.poly([(x+(r(2) if x < n/2 else -r(2)), y+(r(3) if y < n/2 else 0)) for x, y in inside], AMBER); g.over(m)
            for y in range(y0+r(6), y1-r(4), r(8)): g.rect(x0+r(2), y, r(2), r(1), 'C8805A')
            for x in range(x0+r(10), x1-c, r(8)): g.rect(x, y0+r(4), r(2), r(1), 'C8805A')
        else: g.poly(inside, 'B8321E')
        return g


# ───────── D  the clock comes up like the sun ─────────
class clock(Idea):
    letter, name, line = 'D', 'The clock at sunrise', 'A giant clock stands half in the sand, and rises like the sun.'
    TRAY = {'idle': rows16([".....######.....", "...##......##...", "..#..........#..", ".#............#.", ".#............#.", "#..............#", "#..............#", "................", "################"]),
            'running': rows16([".....ssssss.....", "...ssss.sssss...", "..sssss.ssssss..", ".ssssss.sssssss.", ".ssssss.sssssss.", "sssssss....sssss", "ssssssssssssssss", "................", "################"]),
            'paused': rows16([".....ssssss.....", "...ssssssssss...", "..sss..ss..sss..", ".ssss..ss..ssss.", ".ssss..ss..ssss.", "sssss..ss..sssss", "ssssssssssssssss", "................", "################"]),
            'break': rows16([".....ssssss.....", "...ssssssssss...", "..ssssssssssss..", "................", "################"])}
    @staticmethod
    def ground(n, feet=None, w=None):
        g = sky(n, DAY, w); u = 1 if n >= 64 else .5
        if feet: g.rect(0, feet-round(16*u), g.w, n, 'E8A860'); g.rect(0, feet-round(4*u), g.w, n, 'B8743E')
        return g
    @staticmethod
    def motif(n):
        g = Grid(n); u = n/64; cx, cy, R = n/2, round(45*u), 25*u
        g.disc(cx, cy, R, 'C8603A'); g.disc(cx, cy, R-max(1, 3*u), HOT)
        for a in range(0, 181, 30 if n >= 32 else 90):
            x, y = cx-math.cos(math.radians(a))*R*.74, cy-math.sin(math.radians(a))*R*.74
            if n >= 24: k = max(1, round(2*u)); g.rect(math.floor(x-k/2+.5), math.floor(y-k/2+.5), k, k, 'C8603A')
        k = max(1, round(3*u)); c = int(cx-k/2)
        g.rect(c, cy-R*.62, k, R*.62, DARK); g.rect(c, cy-k-round(5*u), round(12*u)+k, k, DARK)
        top = round(46*u)
        for x in range(n):
            h = round(math.sin(x/n*math.pi*1.25-.5)*4*u); g.rect(x, top-h, 1, n, 'E8A860'); g.rect(x, top-h, 1, max(1, u), 'FFE0A0')
            s = round(56*u+math.sin(x/n*math.pi*1.4+2)*5*u); g.rect(x, s, 1, n, 'B8743E')
        return g


# ───────── E  the hourglass camp ─────────
class tent(Idea):
    letter, name, line = 'E', 'The hourglass camp', 'Time runs through the glass, and the sand below becomes the tent where you rest.'
    @staticmethod
    def _t(up, low):
        t = ["############"]+["."+r+"." for r in up]+["."+r+"." for r in low]+["############"]
        return pad(t, 16, 16)
    TRAY = {'idle': _t.__func__(["#........#", "#........#", ".#......#.", "..#....#..", "...#..#..."], ["...#..#...", "..#....#..", ".#......#.", "#........#", "#........#"]),
            'running': _t.__func__(["#........#", "#.ssssss.#", ".#.ssss.#.", "..#.ss.#..", "...#..#..."], ["...#ss#...", "..#.ss.#..", ".#.ssss.#.", "#.ssssss.#", "#........#"]),
            'paused': _t.__func__(["#........#", ".#......#.", "..........", "..ss..ss..", "..ss..ss.."], ["..ss..ss..", "..ss..ss..", "..........", ".#......#.", "#........#"]),
            'break': _t.__func__(["#........#", "#........#", ".#......#.", "..#....#..", "...#..#..."], ["...####...", "..######..", ".########.", "####..####", "####..####"])}
    @staticmethod
    def ground(n, feet=None, w=None):
        g = sky(n, ['0F2A3E', '14384C', '1A4A5C', '22606C'], w)
        if n >= 32: stars(g, 'BFF0E0')
        return g
    @staticmethod
    def motif(n):
        g = Grid(n); u = n/64; r = lambda v: round(v*u); W, G = 'F0C48A', '0A1C2C'
        a, b, t, z, m = r(14), r(50), r(11), r(53), r(32); k = max(1, r(2)); q = max(1, r(3))
        g.poly([(a+k, t), (b-k, t), (b-k, t+r(6)), (m+q, m), (b-k, z-r(6)), (b-k, z), (a+k, z), (a+k, z-r(6)), (m-q, m), (a+k, t+r(6))], G)
        g.poly([(a+r(6), t+r(9)), (b-r(6), t+r(9)), (m+k, m), (m-k, m)], SUN)
        g.rect(m-max(1, r(1)), m, 2*max(1, r(1)), r(10), SUN)
        g.poly([(m, m+r(5)), (b-r(2), z), (a+r(2), z)], 'D8502C')
        if n >= 32:
            g.poly([(m, m+r(5)), (b-r(8), z), (a+r(8), z)], 'FFDDA8'); g.poly([(m, m+r(5)), (b-r(12), z), (a+r(12), z)], 'D8502C')
        g.poly([(m, m+r(11)), (m+r(5), z), (m-r(5), z)], HOT)
        for y in (t-r(4), z): g.rect(a-r(2), y, b-a+2*r(2), max(2, r(4)), W)
        return g
