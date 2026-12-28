"""Patterns that come with the editor (part 23): drawn, not stored; whole numbers only, so that every computer draws the
same. They lie seamless beside each other, but for the two plants (their rims are transparent) and the chequers."""
from .sprache import T

NAMES = {"ziegel": T("Ziegel"), "holz": T("Holz"), "stein": T("Stein"), "pflaster": T("Pflaster"), "gras": T("Gras"),
         "sand": T("Sand"), "blech": T("Blech"), "karo": T("Karo"), "laub": T("Laub"), "busch": T("Busch"),
         "rennstrecke": T("Rennstrecke"), "landstrasse": T("Landstraße"), "asphalt": T("Asphalt"),
         "fliesen": T("Fliesen"), "parkett": T("Parkett"), "dachziegel": T("Dachziegel"), "kies": T("Kies"),
         "schnee": T("Schnee"), "erde": T("Erde"), "lava": T("Lava"), "wasser": T("Wasser"), "eis": T("Eis"),
         "schokolade": T("Schokolade"), "kaese": T("Käse"), "waffel": T("Waffel"), "regenbogen": T("Regenbogen"),
         "sterne": T("Sternenhimmel"), "platine": T("Platine"), "noppen": T("Noppensteine"), "teppich": T("Teppich"),
         "zeitung": T("Zeitung"), "bonbons": T("Bonbons"), "leopard": T("Leopard"), "honigwabe": T("Honigwabe"),
         "neon": T("Neon-Gitter"), "warnstreifen": T("Warnstreifen"), "schienen": T("Schienen"),
         "tastatur": T("Tastatur")}
SIDE = 128
CLEAR = (0, 0, 0, 0)


def _dice(x, y, seed):
    """0..255, always the same for the same three."""
    n = (x * 374761393 + y * 668265263 + seed * 1274126177) & 0xFFFFFFFF
    n = (n ^ n >> 13) * 1274126177 & 0xFFFFFFFF
    return (n ^ n >> 16) & 255


def _cloud(x, y, step, seed):
    """0..255, soft, seamless over SIDE; step divides SIDE."""
    i, j, u, v, n = x // step, y // step, x % step, y % step, SIDE // step
    a, b, c, d = (_dice((i + p) % n, (j + q) % n, seed) for p, q in ((0, 0), (1, 0), (0, 1), (1, 1)))
    return ((a * (step - u) + b * u) * (step - v) + (c * (step - u) + d * u) * v) // (step * step)


def _shades(dark, light, n):
    return [tuple(p + (q - p) * i // (n - 1) for p, q in zip(dark, light)) for i in range(n)]


def _pick(shades, v):
    return shades[max(0, min(len(shades) - 1, v * len(shades) // 256))]


RED, MORTAR = _shades((112, 40, 30), (190, 84, 60), 8), _shades((150, 142, 130), (186, 178, 164), 3)


def _ziegel(x, y):
    row = y // 16
    across = (x + 16 * (row % 2)) % SIDE
    if y % 16 < 2 or across % 32 < 2:
        return _pick(MORTAR, _dice(x, y, 1))
    light = 24 * (y % 16 < 4) - 28 * (y % 16 > 13)
    return _pick(RED, _dice(across // 32, row, 2) * 5 // 8 + _dice(x, y, 3) // 4 + 16 + light)


WOOD = _shades((74, 46, 24), (176, 124, 74), 10)


def _holz(x, y):
    board = x // 32
    if x % 32 < 2 or (y + 48 * board) % SIDE < 2:
        return WOOD[0]
    grain = _cloud(x, y // 8 * 8, 8, 4 + board) // 2 + _dice(x, y // 32, 5) // 4
    if (x % 32 in (7, 26)) and (y + 48 * board) % SIDE in (6, 7, 122, 123):
        return WOOD[1]
    return _pick(WOOD, 40 + grain + _dice(board, 0, 6) // 5)


ROCK = _shades((62, 64, 70), (168, 168, 166), 10)


def _cells(size, seed):
    """{place: (distance to the nearest of the middles, to the second, number of the nearest)} in squares, seamless."""
    n = SIDE // size
    middles = [(i * size + size // 5 + _dice(i, j, seed) * size * 3 // 5 // 256,
                j * size + size // 5 + _dice(i, j, seed + 1) * size * 3 // 5 // 256) for j in range(n) for i in range(n)]
    out = {}
    for y in range(SIDE):
        for x in range(SIDE):
            i, j, near = x // size, y // size, []
            for q in range(j - 1, j + 2):
                for p in range(i - 1, i + 2):
                    k = q % n * n + p % n
                    a, b = middles[k]
                    near.append(((a + (p - p % n) * size - x) ** 2 + (b + (q - q % n) * size - y) ** 2, k))
            near.sort()
            out[x, y] = near[0][0], near[1][0], near[0][1]
    return out


def _stein():
    cells = _cells(32, 7)

    def at(x, y):
        a, b, k = cells[x, y]
        if b - a < 90:
            return ROCK[1] if b - a < 45 else ROCK[2]
        return _pick(ROCK, 70 + _dice(k, 0, 9) // 3 + _cloud(x, y, 16, 10) // 4 + _dice(x, y, 11) // 8)
    return at


SETT = _shades((58, 54, 52), (160, 150, 140), 10)


def _pflaster(x, y):
    row = y // 16
    u, v = (x + 8 * (row % 2)) % SIDE, y % 16
    round_off = (min(u % 16, 15 - u % 16), min(v, 15 - v))
    if min(round_off) < 1 or sum(round_off) < 3:
        return SETT[0]
    light = 20 * (v < 4) - 20 * (v > 12)
    return _pick(SETT, 92 + _dice(u // 16, row, 12) // 3 + _dice(x, y, 13) // 8 + light)


GREEN = _shades((44, 92, 34), (112, 164, 62), 10)


def _gras(x, y):
    blade = _dice(x, y // 3, 14) // 3 + _dice(x, y, 15) // 5
    return _pick(GREEN, 24 + blade + _cloud(x, y, 32, 16) // 3)


DUNE = _shades((186, 152, 96), (232, 206, 150), 9)


def _sand(x, y):
    wave = (y + _cloud(x, y, 32, 17) // 8) % 16
    return _pick(DUNE, 40 + 11 * min(wave, 16 - wave) + _dice(x, y, 18) // 4 + _cloud(x, y, 64, 19) // 5)


STEEL = _shades((82, 90, 100), (196, 204, 212), 10)


def _blech(x, y):
    u, v = x % 64, y % 64
    if u == 0 or v == 0:
        return STEEL[0]
    if u == 1 or v == 1:
        return STEEL[9]
    a, b = min(u, 64 - u) - 7, min(v, 64 - v) - 7
    if a * a + b * b <= 6:
        return STEEL[8] if (u % 32 + v % 32) < 14 or a + b < 0 else STEEL[2]
    return _pick(STEEL, 120 + _dice(x // 64, y, 20) // 6 + _cloud(x, y, 64, 21) // 6)


def _karo(x, y):
    return (24, 24, 24) if (x // 16 + y // 16) % 2 else (240, 240, 240)


LEAF, BARK = _shades((28, 74, 26), (116, 168, 58), 10), _shades((66, 44, 26), (118, 82, 50), 3)


def _leaves(x, y, balls, seed):
    """The colour of the foliage at a place, None outside. balls: [(x, y, radius)]"""
    best = None
    for k, (a, b, r) in enumerate(balls):
        d = (x - a) ** 2 + (y - b) ** 2
        if d < (r - _dice(x // 4, y // 4, seed + k) // 48) ** 2:
            light = 150 - 90 * (x - a + 2 * (y - b)) // (3 * r)
            if best is None or light > best:
                best = light
    return None if best is None else _pick(LEAF, best * 3 // 4 + _dice(x // 2, y // 2, seed) // 4)


def _laub(x, y):
    got = _leaves(x, y, ((64, 34, 29), (36, 52, 27), (92, 52, 27), (50, 70, 24), (78, 70, 24), (64, 52, 30)), 30)
    if got is None and y >= 78 and abs(x - 64) < 6 + max(0, y - 116) // 2:
        return _pick(BARK, 200 - 12 * (x - 58) + _dice(x, y // 4, 40) // 4)
    return got


def _busch(x, y):
    return _leaves(x, y, ((64, 54, 40), (32, 86, 28), (96, 86, 28), (64, 98, 36), (38, 110, 24), (90, 110, 24)), 50)


def draw(name):
    """(width, height, rows of (r, g, b, a)) as png.write takes them."""
    from . import muster2                       # here, since it uses this module
    if name in muster2.DRAW:
        return SIDE, SIDE, [[(*c, 255) for c in row] for row in muster2.DRAW[name]()]
    at = {"ziegel": _ziegel, "holz": _holz, "pflaster": _pflaster, "gras": _gras, "sand": _sand, "blech": _blech,
          "karo": _karo, "laub": _laub, "busch": _busch, "stein": None}[name] or _stein()
    high = 32 if name == "karo" else SIDE
    return SIDE, high, [[CLEAR if c is None else (*c, 255) for c in (at(x, y) for x in range(SIDE))] for y in range(high)]
