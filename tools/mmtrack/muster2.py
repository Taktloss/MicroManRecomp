"""More patterns that come with the editor (part 25), drawn like those of muster.py: whole numbers only, 128 x 128, seamless.
Each maker gives rows of (r, g, b); whatever is put on a sheet goes on at the other rim. The light comes from the upper left."""
from .muster import SIDE, _cells, _cloud, _dice, _pick, _shades

BLACK, WHITE = (20, 20, 24), (244, 244, 240)


def _sheet(at):
    return [[at(x, y) for x in range(SIDE)] for y in range(SIDE)]


def _box(rows, x, y, w, h, c):
    for q in range(y, y + h):
        for p in range(x, x + w):
            rows[q % SIDE][p % SIDE] = c


def _line(rows, x, y, x2, y2, c, wide=1):
    n = max(abs(x2 - x), abs(y2 - y), 1)
    for i in range(n + 1):
        _box(rows, x + ((x2 - x) * i * 2 + n) // (2 * n), y + ((y2 - y) * i * 2 + n) // (2 * n), wide, wide, c)


def _oval(rows, x, y, a, b, paint):
    """paint(dx, dy, d) gives the colour or None; d: 0 in the middle, 255 at the rim."""
    for q in range(-b, b + 1):
        for p in range(-a, a + 1):
            d = (p * p * b * b + q * q * a * a) * 256 // (a * a * b * b)
            c = paint(p, q, d) if d < 256 else None
            if c:
                rows[(y + q) % SIDE][(x + p) % SIDE] = c


def _ball(rows, x, y, a, b, shades):
    """A round thing with light and shade."""
    _oval(rows, x, y, a, b, lambda p, q, d: _pick(shades, 150 - 60 * p // a - 80 * q // b - d // 8))


def _flat(rows, x, y, r, c):
    _oval(rows, x, y, r, r, lambda p, q, d: c)


def _spread(step, seed, loose):
    """(x, y, number) of places strewn over the sheet, every second row half a step on."""
    for j in range(SIDE // step):
        for i in range(SIDE // step):
            k = j * 64 + i
            yield (i * step + j % 2 * step // 2 + _dice(k, 0, seed) * loose // 256,
                   j * step + _dice(k, 1, seed) * loose // 256, k)


def _hills(step, seed):
    """rows of 0..255 like _cloud, but without its edges."""
    n = SIDE // step
    ease = [u * u * (3 * step - 2 * u) * 256 // step ** 3 for u in range(step)]
    top = [[_dice(i, j, seed) for i in range(n)] for j in range(n)]
    wide = [[row[x // step] * (256 - ease[x % step]) + row[(x // step + 1) % n] * ease[x % step] for x in range(SIDE)]
            for row in top]
    return [[(a * (256 - ease[y % step]) + b * ease[y % step]) >> 16 for a, b in zip(wide[y // step], wide[(y // step + 1) % n])]
            for y in range(SIDE)]


def _slope(hills, x, y, n):
    """Above 0 where the ground turns to the light."""
    return hills[(y + n) % SIDE][(x + n) % SIDE] - hills[y][x]


def _asphalt():
    tar = _shades((58, 60, 66), (92, 94, 100), 5)
    rows = _sheet(lambda x, y: _pick(tar, 60 + _cloud(x, y, 32, 60) // 3 + _dice(x // 2, y // 2, 61) // 5))
    for x, y, k in _spread(8, 62, 8):
        light = _dice(k, 2, 62)
        w = 1 + (light > 90) + (light > 225)
        _box(rows, x + 1, y + 1, w, w, (44, 46, 50))
        _box(rows, x, y, w, w, (150, 150, 152) if light % 3 else (118, 120, 126))
    return rows


def _road(curbs):
    """A road seen in driving direction: an own picture lies once over its whole width, so that the rims fit."""
    tar, chalk = _shades((58, 60, 66), (92, 94, 100), 5), _shades((206, 206, 202), (240, 240, 236), 2)
    red, white = _shades((168, 30, 28), (208, 48, 42), 2), _shades((214, 212, 208), (244, 244, 240), 2)

    def at(x, y):
        side, worn = min(x, SIDE - 1 - x), _dice(x, y, 64)
        if side < curbs:
            if side == curbs - 1 or y % 16 == 0:
                return tar[0]
            return _pick(red if y // 16 % 2 else white, worn // 3 + (128 if 2 < y % 16 < 9 else 40))
        if curbs + 3 <= side < curbs + 6 or not curbs and side > 61 and 16 <= y % 64 < 48:
            return _pick(chalk, worn)
        track = 14 * (24 <= side <= 42)             # darker where the tyres run
        return _pick(tar, 60 + _cloud(x, y, 32, 60) // 3 + _dice(x // 2, y // 2, 61) // 5 - track)
    return _sheet(at)


def _rennstrecke():
    return _road(11)


def _landstrasse():
    return _road(0)


def _fliesen():
    def at(x, y):
        u, v = x % 32, y % 32
        a, b = min(u, 32 - u), min(v, 32 - v)
        if a + b < 9:
            return (40, 92, 168) if a + b > 6 else (92, 150, 214) if (u + 16) % 32 + (v + 16) % 32 < 32 else (62, 118, 192)
        if a < 1 or b < 1 or a + b < 11:
            return (150, 156, 160)
        if u < 3 or v < 3 or (u + v < 14):
            return (255, 255, 255)
        if u > 29 or v > 29 or u + v > 52:
            return (188, 200, 208)
        return (240, 244, 246) if 24 < u + v < 30 else (222, 230, 234)
    return _sheet(at)


def _parkett():
    oak = _shades((104, 62, 30), (214, 156, 92), 11)

    def at(x, y):
        i, j = x // 16, y // 16
        d = (i - j) % 8
        if d < 4:                               # lies across, else upright
            along, over, k = d * 16 + x % 16, y % 16, ((i - d) % 8, j, 0)
        else:
            along, over, k = (7 - d) * 16 + y % 16, x % 16, (i, (j - 7 + d) % 8, 1)
        if over == 15 or along == 63:
            return oak[0]
        if over == 0 or along == 0:
            return oak[10]
        tone = _dice(k[0], k[1], 63 + k[2])
        return _pick(oak, 78 + tone // 3 + _dice(along // 12 + over // 2 * 3, over // 2, tone) // 5)
    return _sheet(at)


def _dachziegel():
    clay = _shades((104, 32, 20), (232, 122, 72), 9)

    def at(x, y):
        row, v = y // 16, y % 16
        u = (x + 16 * ((row + 1) % 2)) % 32 - 16
        if u * u + v * v < 250:                 # the round end of the tile above
            k, deep, rim = (x + 16 * ((row + 1) % 2)) % SIDE // 32, v + 16, 250 - u * u - v * v
            if rim < 44:
                return clay[8] if u < 3 else clay[6]
        else:
            u = (x + 16 * (row % 2)) % 32 - 16
            k, deep = (x + 16 * (row % 2)) % SIDE // 32, v
            row += 1
            if abs(u) < 1 or abs(u) > 15:
                return clay[0]
            if deep < 16 and (16 - abs(u)) ** 2 + v * v < 400:
                return clay[1]
        return _pick(clay, 74 + _dice(k, row % 8, 64) // 5 + deep * 2 - u * 2)
    return _sheet(at)


def _kies():
    rows = _sheet(lambda x, y: (52, 48, 46))
    kinds = [_shades((92, 88, 86), (206, 202, 196), 5), _shades((104, 84, 66), (214, 190, 158), 5),
             _shades((70, 76, 88), (164, 172, 184), 4)]
    for step, seed, a in (16, 65, 6), (16, 67, 8):
        for x, y, k in _spread(step, seed, 10):
            t = _dice(k, 2, seed)
            _ball(rows, x, y, a + t % 3, a - 1 + t // 8 % 3, kinds[t // 32 % 3])
    return rows


def _schnee():
    snow, big, low = _shades((150, 182, 220), (252, 253, 255), 8), _hills(64, 68), _hills(32, 69)
    rows = _sheet(lambda x, y: _pick(snow, 170 + _slope(big, x, y, 8) + _slope(low, x, y, 5) * 3 // 2))
    for x, y, k in _spread(32, 69, 28):
        _line(rows, x - 2, y, x + 2, y, (255, 255, 255))
        _line(rows, x, y - 2, x, y + 2, (255, 255, 255))
    return rows


def _erde():
    soil = _shades((62, 40, 26), (134, 94, 60), 7)
    rows = _sheet(lambda x, y: _pick(soil, 20 + _cloud(x, y, 16, 70) // 2 + _dice(x // 2, y // 2, 71) // 4))
    for x, y, k in _spread(16, 72, 14):
        r = 2 + _dice(k, 2, 72) % 4
        _oval(rows, x + 1, y + 2, r + 1, r, lambda p, q, d: soil[0])
        _ball(rows, x, y, r + 1, r, soil[2:] if k % 5 else _shades((110, 104, 98), (186, 180, 170), 4))
    return rows


def _lava():
    cells, fire = _cells(32, 73), _shades((60, 10, 12), (240, 90, 16), 4) + [(255, 160, 30), (255, 226, 96)]
    crust, hills = _shades((30, 22, 26), (96, 74, 72), 5), _hills(16, 75)

    def at(x, y):
        a, b, k = cells[x, y]
        gap = b - a + _dice(x // 3, y // 3, 74) // 3
        if gap < 300:
            return fire[5 - gap // 50]
        return _pick(crust, 110 + _slope(hills, x, y, 3) * 2)
    return _sheet(at)


def _wasser():
    cells, sea = _cells(32, 76), _shades((20, 84, 168), (74, 172, 226), 6)
    east, south = _hills(16, 77), _hills(16, 78)

    def at(x, y):
        a, b, _ = cells[(x + east[y][x] // 14) % SIDE, (y + south[y][x] // 14) % SIDE]
        gap = b - a
        return (232, 250, 255) if gap < 40 else (150, 220, 244) if gap < 110 else _pick(sea, 250 - gap // 4)
    return _sheet(at)


def _eis():
    ice = _shades((132, 196, 226), (214, 240, 250), 6)
    rows = _sheet(lambda x, y: _pick(ice, 40 + _cloud(x, y, 64, 79) // 2 + 60 * ((x + y) % 64 < 14)
                                     + 40 * (20 < (x + y) % 64 < 25)))
    for path in (((0, 20), (30, 34), (52, 28), (90, 52), (128, 20)), ((52, 28), (60, 70), (44, 100), (52, 156)),
                 ((60, 70), (100, 88), (128, 80), (172, 100)), ((90, 52), (100, 88), (92, 120)), ((30, 34), (14, 62))):
        for p, q in zip(path, path[1:]):
            _line(rows, p[0] + 1, p[1] + 2, q[0] + 1, q[1] + 2, (84, 150, 196))
            _line(rows, *p, *q, (255, 255, 255), 2)
    return rows


def _schokolade():
    def at(x, y):
        u, v = x % 32, y % 32
        a, b = min(u, v), 31 - max(u, v)
        if min(a, b) < 1:
            return (44, 22, 14)
        if min(a, b) < 6:
            return ((156, 98, 62) if u > v else (136, 82, 50)) if a < b else (62, 32, 20) if v > u else (74, 40, 26)
        if min(a, b) < 7:
            return (74, 40, 26) if a < b else (136, 82, 50)
        return (122, 72, 44) if 24 < u + v < 29 else (108, 62, 38)
    return _sheet(at)


def _kaese():
    rows = _sheet(lambda x, y: _pick([(244, 190, 52), (250, 204, 72), (254, 216, 94)], _cloud(x, y, 32, 80)))

    def hole(p, q, d):
        if d > 190:
            return (178, 116, 20) if p + q < 0 else (255, 240, 164)
        return (196, 134, 28) if p + q < -2 else (216, 154, 38)
    for x, y, r in ((22, 24, 15), (70, 14, 8), (102, 38, 17), (52, 56, 10), (18, 78, 9), (78, 84, 16), (116, 88, 7),
                    (42, 108, 13), (108, 116, 10), (4, 52, 5), (76, 48, 4), (56, 82, 4), (14, 112, 5), (74, 116, 5)):
        _oval(rows, x, y, r, r - r // 6, hole)
    return rows


def _waffel():
    def at(x, y):
        a, b = (x + y) % 32, (x - y) % 32
        if a < 10 or b < 10:
            if a in (0, 1) and b > 9 or b in (8, 9) and a > 9:
                return (250, 206, 122)
            if a in (8, 9) and b > 9 or b in (0, 1) and a > 9:
                return (188, 118, 46)
            return (232, 172, 84) if _dice(x // 2, y // 2, 81) > 60 else (222, 158, 72)
        deep = min(a - 10, 31 - b)              # the wall towards the light lies in the shade
        return (118, 62, 20) if deep < 5 else (146, 82, 28) if deep < 9 else (170, 100, 36)
    return _sheet(at)


def _regenbogen():
    band = [(232, 52, 56), (246, 136, 40), (252, 216, 56), (98, 196, 74),
            (52, 190, 196), (56, 116, 220), (128, 78, 200), (238, 116, 180)]

    def at(x, y):
        u = x % 64 - 32
        bow = (1024 - u * u) // 85 * (1 if x < 64 else -1)
        v = (y + bow) % SIDE
        return WHITE if v % 16 == 0 else band[v // 16]
    return _sheet(at)


def _sterne():
    sky = [(14, 16, 46), (22, 24, 66), (36, 30, 88), (56, 38, 108)]
    rows = _sheet(lambda x, y: _pick(sky, _cloud(x, y, 32, 82) * 3 // 4 + _cloud(x, y, 16, 83) // 4))
    for x, y, k in _spread(16, 84, 14):
        _box(rows, x, y, 1 + k % 2, 1 + k % 2, (170, 184, 240) if k % 3 else WHITE)
    for x, y, r in (22, 20, 7), (84, 44, 5), (40, 72, 5), (108, 104, 7), (62, 112, 4), (110, 12, 4), (8, 108, 4):
        for i in range(-r, r + 1):
            w = (r - abs(i)) // 3
            _line(rows, x + i, y - w, x + i, y + w, (255, 226, 110))
            _line(rows, x - w, y + i, x + w, y + i, (255, 226, 110))
        _flat(rows, x, y, max(1, r // 3), WHITE)
    _ball(rows, 80, 82, 11, 11, _shades((150, 60, 70), (250, 170, 110), 4))
    _oval(rows, 80, 82, 19, 5, lambda p, q, d: (240, 210, 170) if d > 150 and (q > 0 or abs(p) > 10) else None)
    return rows


def _platine():
    rows = _sheet(lambda x, y: (18, 98, 58) if (x // 8 + y // 8) % 2 else (22, 106, 62))
    lane, gold = (92, 184, 104), (236, 196, 84)
    for path in (((0, 8), (40, 8), (52, 20), (52, 40)), ((0, 16), (32, 16), (44, 28), (44, 40)),
                 ((84, 48), (100, 48), (128, 20), (128, 8)),
                 ((84, 56), (104, 56), (128, 32), (152, 32), (160, 40)),
                 ((52, 72), (52, 88), (32, 108), (32, 128), (32, 144), (24, 152)),
                 ((60, 72), (60, 92), (44, 108), (44, 128), (44, 136)), ((68, 72), (68, 136)),
                 ((76, 40), (76, 24), (92, 8), (128, 8)),
                 ((76, 72), (76, 84), (88, 96)), ((36, 48), (16, 48), (8, 56), (8, 96), (24, 112)),
                 ((36, 56), (20, 56), (20, 88)),
                 ((112, 116), (128, 116), (144, 116)), ((104, 84), (104, 72), (112, 64), (128, 64), (136, 56))):
        for p, q in zip(path, path[1:]):
            _line(rows, *p, *q, lane, 2)
        for x, y in path[0], path[-1]:
            _flat(rows, x + 1, y + 1, 3, gold)
            _box(rows, x, y, 2, 2, (30, 44, 40))
    for x, y, w, h in (40, 44, 40, 24), (92, 88, 24, 24):
        for i in range(x + 3, x + w - 2, 8):
            _box(rows, i, y - 4, 3, h + 8, (206, 210, 214))
        _box(rows, x, y, w, h, BLACK)
        _box(rows, x, y, w, 2, (92, 94, 104))
        _box(rows, x + 2, y + 4, w - 4, h - 7, (44, 46, 54))
        _flat(rows, x + 6, y + 8, 2, (120, 122, 130))
    return rows


def _noppen():
    kinds = [_shades(*c, 3) for c in (((150, 20, 26), (246, 92, 84)), ((18, 66, 150), (84, 156, 244)),
                                      ((196, 140, 10), (255, 232, 90)), ((20, 108, 48), (96, 206, 104)))]

    def at(x, y):
        row, u, v = y // 32, (x + 32 * (y // 32 % 2)) % SIDE, y % 32
        dark, base, light = kinds[(u // 64 + row * 2 + row // 2) % 4]
        if u % 64 == 63 or v == 31:
            return BLACK
        a, b = u % 16 - 8, v % 16 - 8
        d = a * a + b * b
        if d < 34:
            return base if d < 18 else light if a + b < 2 else dark
        if (a - 2) ** 2 + (b - 2) ** 2 < 36:
            return dark
        return light if u % 64 == 0 or v == 0 else dark if u % 64 == 62 or v == 30 else base
    return _sheet(at)


def _teppich():
    red, blue, cream, gold = (((150, 28, 40), (128, 20, 34)), ((34, 48, 100), (26, 38, 84)),
                              ((236, 216, 176), (212, 190, 150)), ((222, 158, 60), (196, 134, 46)))

    def at(x, y):
        u, v = abs(x % 64 - 32), abs(y % 64 - 32)
        d, e = u // 2 * 2 + v // 2 * 2, max(u, v) // 2 * 2
        if d > 52:                              # the flower between four diamonds
            kind = cream if d > 58 else blue
        elif d > 32:
            kind = gold if 38 < d < 42 else cream if d in (34, 48) else red
        elif d > 26:
            kind = blue
        else:
            kind = gold if e < 4 else blue if d < 12 else cream if d < 16 or min(u, v) < 2 else red
        return kind[y // 2 % 2 ^ x // 2 % 2]
    return _sheet(at)


def _zeitung():
    ink, grey, paper = (52, 50, 50), (138, 134, 128), (232, 226, 210)
    rows = _sheet(lambda x, y: paper if _cloud(x, y, 32, 85) > 90 else (224, 217, 200))

    def text(x, y, w, n):
        for i in range(n):
            p, end = x, x + w - (w // 3 if i == n - 1 else 0)
            while p < end:
                word = min(3 + _dice(p, y + i, 86) % 8, end - p)
                _box(rows, p, y + i * 4, word, 2, grey)
                p += word + 2
    _box(rows, 4, 4, 88, 8, ink)
    _box(rows, 98, 4, 26, 8, ink)
    _box(rows, 4, 16, 120, 1, ink)
    text(4, 21, 36, 11)
    text(88, 21, 36, 7)
    _box(rows, 46, 21, 36, 42, ink)             # a picture: the sun over two hills
    _box(rows, 47, 22, 34, 40, (190, 186, 178))
    _flat(rows, 70, 32, 5, WHITE)
    for p in range(34):
        for top, c in (46 - min(p, abs(30 - p)) * 3 // 4 + 4, grey), (58 - max(0, 14 - abs(p - 24)), (90, 88, 86)):
            _box(rows, 47 + p, top, 1, 62 - top, c)
    _box(rows, 88, 53, 36, 5, ink)
    text(88, 61, 36, 15)
    _box(rows, 4, 69, 78, 6, ink)
    text(4, 79, 36, 11)
    text(46, 79, 36, 4)
    _box(rows, 46, 97, 36, 24, ink)
    _box(rows, 48, 99, 32, 20, paper)
    _flat(rows, 64, 109, 8, grey)
    _flat(rows, 64, 109, 4, ink)
    return rows


def _bonbons():
    rows = _sheet(lambda x, y: (252, 196, 214) if (x + y) // 16 % 2 else (250, 208, 224))
    kinds = [((224, 40, 60), WHITE), ((40, 150, 220), (255, 226, 80)), ((70, 180, 80), WHITE), ((150, 80, 200), (255, 226, 80))]
    shade = (206, 140, 170)
    for x, y, k, flip in (26, 22, 0, 0), (88, 28, 1, 1), (24, 86, 3, 1), (92, 92, 2, 0):
        c, c2 = kinds[k]
        for low, a, b in (3, shade, shade), (0, c, c2):
            for i in range(9):                  # the two ends of the paper
                for s in -1, 1:
                    for j in range(-i - 1, i + 2):
                        p, q = s * (12 + i), j
                        if flip:
                            p, q = q, p
                        _box(rows, x + p + low, y + q + low, 1, 1, b if j % 5 == 0 else a)
            _oval(rows, x + low, y + low, 14, 14, lambda p, q, d: a if (p + (-q if flip else q)) // 6 % 2 else b)
        _oval(rows, x - 5, y - 6, 4, 3, lambda p, q, d: WHITE)
    for x, y, r, k in (58, 56, 8, 1), (122, 60, 7, 0), (58, 120, 7, 2), (122, 124, 6, 3), (58, 4, 4, 0), (56, 88, 4, 0):
        _flat(rows, x + 2, y + 2, r, shade)
        _flat(rows, x, y, r, kinds[k][0])
        _box(rows, x - r // 2, y - r // 2, 2, 2, WHITE)
    return rows


def _leopard():
    fur, dark = _shades((214, 150, 70), (242, 192, 112), 4), (60, 34, 20)
    rows = _sheet(lambda x, y: _pick(fur, _cloud(x, y, 32, 87) * 3 // 4 + _dice(x, y // 4, 88) // 4))
    for i, j in ((i, j) for j in range(4) for i in range(4)):
        k = j * 64 + i
        turn = _dice(k, 4, 89)
        x, y = i * 32 + j % 2 * 14 + _dice(k, 0, 89) // 32, j * 32 + i % 2 * 13 + _dice(k, 1, 89) // 32

        def spot(p, q, d):
            part = (p > 0) * 2 + (q > 0) + 4 * (abs(p) > abs(q))
            if d > 110:
                return None if part in (turn % 8, turn // 8 % 8) else dark
            return (186, 114, 48)
        _oval(rows, x, y, 10 + turn % 3, 10 + turn // 4 % 3, spot)
        _oval(rows, x + 16, y + 3 + turn % 5, 3 + turn % 2, 4, lambda p, q, d: dark)
        _oval(rows, x + turn % 6, y + 17, 4, 2 + turn // 2 % 2, lambda p, q, d: dark)
    return rows


def _honigwabe():
    honey = _shades((196, 104, 10), (252, 186, 40), 5)

    def at(x, y):
        near = sorted(((8 * (x - p)) ** 2 + (7 * (y - q)) ** 2, x - p, y - q, p % SIDE // 16 + q % SIDE)
                      for j in (y // 32 - 1, y // 32, y // 32 + 1, y // 32 + 2) for q in (j * 32,)
                      for i in (x // 32 - 1, x // 32, x // 32 + 1) for p in (i * 32 + 16 * (j % 2),))
        (a, u, v, k), b = near[0], near[1][0]
        gap = (b - a) // 256                    # 0 at the wall, 64 in the middle
        if gap < 8:
            return (255, 226, 130) if gap < 4 else (232, 178, 70)
        if gap < 14:
            return (138, 66, 6) if u + v < 0 else (250, 200, 80)
        if _dice(k, 0, 90) < 60:
            return (138, 66, 6) if gap < 24 and u + v < 4 else (164, 84, 8)
        if -11 < u < -4 and -9 < v < -5:
            return (255, 246, 200)
        return _pick(honey, 128 + 5 * (u + v))
    return _sheet(at)


def _neon():
    night = [(16, 10, 34), (24, 14, 50)]

    def glow(d, c):
        return None if d > 5 else (255, 255, 255) if d < 1 else c if d < 2 else tuple(p * (7 - d) // 9 for p in c)

    def at(x, y):
        a, b = min(x % 32, 32 - x % 32), min(y % 32, 32 - y % 32)
        return glow(min(a, b), (255, 60, 200) if a < b else (40, 220, 255)) or night[(x // 32 + y // 32) % 2]
    return _sheet(at)


def _warnstreifen():
    def at(x, y):
        v = (x + y) % 64
        if v < 32:
            return (206, 160, 24) if v > 28 else (255, 232, 120) if v < 3 else (246, 196, 28)
        return (62, 62, 66) if v < 35 else (30, 30, 34)
    rows = _sheet(at)
    for x, y, k in _spread(32, 91, 24):         # scratches
        n = 3 + _dice(k, 2, 91) % 8
        for i in range(n):
            for q, on in (0, ((206, 160, 24), (62, 62, 66))), (1, ((255, 232, 120), (30, 30, 34))):
                _box(rows, x + i * 2, y + i + q, 2, 1, on[(x + i * 2 + y + i) % 64 > 31])
    return rows


def _schienen():
    rows = _sheet(lambda x, y: (70, 66, 64))
    grit = _shades((86, 80, 76), (166, 158, 150), 4)
    for x, y, k in _spread(8, 93, 6):
        _ball(rows, x, y, 4, 3 + k % 2, grit)
    wood = _shades((66, 40, 24), (138, 92, 56), 4)
    for y in range(8, SIDE, 32):
        _box(rows, 10, y + 2, 110, 16, (44, 40, 40))
        for q in range(16):
            for x in range(8, 120):
                grain = 50 + _dice(x // 16, y * 16 + q // 2, 94) // 2
                rows[y + q][x] = wood[3] if q < 2 else wood[0] if q > 13 else _pick(wood, grain)
    for x in 28, 92:
        _box(rows, x + 9, 0, 3, SIDE, (44, 40, 40))
        for i, w, c in (0, 8, (96, 104, 114)), (1, 2, (232, 238, 244)), (3, 2, (190, 198, 208)), (5, 1, (142, 150, 160)):
            _box(rows, x + i, 0, w, SIDE, c)
        for y in range(8, SIDE, 32):
            for p in x - 5, x + 10:
                _box(rows, p, y + 5, 4, 5, (96, 104, 114))
                _box(rows, p, y + 5, 3, 3, (190, 198, 208))
    return rows


def _tastatur():
    rows = _sheet(lambda x, y: (34, 36, 42))
    kinds = {"w": ((160, 166, 178), (218, 222, 228), (250, 251, 252)), "g": ((70, 76, 88), (118, 126, 140), (164, 172, 184)),
             "r": ((160, 40, 34), (232, 84, 66), (255, 146, 122)), "b": ((26, 90, 158), (62, 150, 226), (134, 200, 250))}
    for j, line in enumerate(("r2 w2 w2 w2 w2 g2", "g3 w2 w2 w2 b3", "w2 w2 b2 w2 w2 w2", "w2 w2 w2 w2 g4", "g2 b2 w6 g2",
                              "w2 w2 w2 r2 w2 w2")):
        n, top = j % 2, j * 64 // 3             # n counts halves of a key, twelve a row
        high = (j + 1) * 64 // 3 - top
        for key in line.split():
            (dark, base, light), x = kinds[key[0]], n * 32 // 3
            n += int(key[1])
            w = n * 32 // 3 - x
            _box(rows, x + 1, top + 1, w - 2, high - 2, dark)
            _box(rows, x + 3, top + 1, w - 6, high - 6, light)
            _box(rows, x + 4, top + 3, w - 7, high - 8, base)
    return rows


DRAW = {"rennstrecke": _rennstrecke, "landstrasse": _landstrasse, "asphalt": _asphalt, "fliesen": _fliesen, "parkett": _parkett, "dachziegel": _dachziegel, "kies": _kies,
        "schnee": _schnee, "erde": _erde, "lava": _lava, "wasser": _wasser, "eis": _eis, "schokolade": _schokolade,
        "kaese": _kaese, "waffel": _waffel, "regenbogen": _regenbogen, "sterne": _sterne, "platine": _platine,
        "noppen": _noppen, "teppich": _teppich, "zeitung": _zeitung, "bonbons": _bonbons, "leopard": _leopard,
        "honigwabe": _honigwabe, "neon": _neon, "warnstreifen": _warnstreifen, "schienen": _schienen, "tastatur": _tastatur}
