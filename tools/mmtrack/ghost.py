"""Target time and generated ghost of a new track: its .TT file (part 17; format read from the game code,
0x800B78DC, and compared with all 37 files on the disc).

MUNG container, two entries (0: time trial of the tournament, 1: time trial of the race), each one chunk
{type 0, count 1} with 24,008 bytes:
  +0 u16  samples played, set to 0 by the game after loading
  +2 u16  number of samples; one sample lasts 40 ms, so this is also the target time
  +4 u16  not understood
  +6 u8   bit 0 playing (set by the game), bits 1-3 kind of figure, bits 4-7 figure
  +7 u8   low nibble 2: always visible, 3: each sample says so, others: no ghost
  +8      samples, 10 bytes each (FIELDS, lowest bit first)
The size of the payload also limits the recording of the player's own ghost, so it stays.

The generated ghost starts at node 0 of the racing line, where the game starts to play it, and drives one lap at
constant speed, upright. Everything not named here comes from the stock file.

Every machine has to give the same bytes: only basic arithmetic and sqrt, and no sum() over floats, whose
rounding differs between Python versions. Messages are German."""
import math
import struct
from collections import Counter
from typing import NamedTuple

import mung

from .sprache import T

HEAD = struct.Struct("<HHHBB")
CHUNK = struct.Struct("<iII")
PAYLOAD = 24008
SAMPLE = 10
TICK = 4                    # hundredths of a second per sample
LONGEST = (PAYLOAD - HEAD.size) // SAMPLE * TICK
SPEED = {"SK8BOARD": 1780, "FLYONBEE": 2550, "JETSKI": 2600}    # units per second, from the stock target times; JETSKI:
                            # 2300 there, too slow on wide canals (a steady lap makes 2740, driven)
ABOVE = {"FLYONBEE": 1400}  # so high over the ground the figures fly (NOTES.md)
ON_FOOT = 1700
RACE = 118                  # percent: the stock ghosts of entry 1 against those of entry 0
VISIBLE = 2
RASTER = 8
FAR = 8191 * RASTER         # 13 bits
FIELDS = (13, 13, 13, 5, 5, 5, 8, 7, 6, 4, 1)
# 16384 * sin(i * 360 / 256 degrees), a quarter turn
SINE = (0, 402, 804, 1205, 1606, 2006, 2404, 2801, 3196, 3590, 3981, 4370, 4756, 5139, 5520, 5897, 6270, 6639, 7005,
        7366, 7723, 8076, 8423, 8765, 9102, 9434, 9760, 10080, 10394, 10702, 11003, 11297, 11585, 11866, 12140, 12406,
        12665, 12916, 13160, 13395, 13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978, 15137, 15286, 15426, 15557,
        15679, 15791, 15893, 15986, 16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379, 16384)


class GhostError(Exception):
    pass


class Sample(NamedTuple):
    x: int          # position on the raster of 8
    y: int
    z: int
    nx: int         # ground normal, 16 = 0, flat ground: 16, 16, 0
    ny: int
    nz: int
    heading: int    # 256 = full turn, 0 = +y, 64 = +x
    motion: int
    frame: int
    rest: int       # not understood
    hidden: int


def encode(s):
    v = o = 0
    for bits, a in zip(FIELDS, (s.x // RASTER, s.y // RASTER, -s.z // RASTER) + s[3:]):
        v |= a << o
        o += bits
    return v.to_bytes(SAMPLE, "little")


def decode(raw):
    v = int.from_bytes(raw, "little")
    out = []
    for bits in FIELDS:
        out.append(v & ((1 << bits) - 1))
        v >>= bits
    return Sample(out[0] * RASTER, out[1] * RASTER, -out[2] * RASTER, *out[3:])


def samples(payload):
    n = HEAD.unpack_from(payload)[1]
    return [decode(payload[o:o + SAMPLE]) for o in range(HEAD.size, HEAD.size + n * SAMPLE, SAMPLE)]


def heading(dx, dy):
    """Heading of a direction, cut off like the game's recording does it (0x800B7CA4)."""
    if dx >= 0 and dy > 0:
        turn, a, b = 0, dx, dy
    elif dx > 0:
        turn, a, b = 64, -dy, dx
    elif dy < 0:
        turn, a, b = 128, -dx, -dy
    else:
        turn, a, b = 192, dy, -dx
    k = 0
    while k < 63 and a * SINE[63 - k] >= b * SINE[k + 1]:
        k += 1
    return turn + k


def target(length, track):
    """Target time in hundredths of a second for a lap of this length."""
    speed = SPEED.get(track.upper(), ON_FOOT)
    return (2 * length * (100 // TICK) + speed) // (2 * speed) * TICK


def _count(time, percent=100):
    return (2 * time * percent + 100 * TICK) // (200 * TICK)


def _seconds(time):
    return T("%d,%02d") % divmod(time, 100)


def _counts(time):
    """Number of samples of both entries. The race shows no target time, so its ghost may be cut short."""
    count, most = _count(time), LONGEST // TICK
    if count < 1:
        raise GhostError(T("Die Zielzeit muss mindestens %s s betragen.") % _seconds(TICK))
    if count > most:
        raise GhostError(T("Die Zielzeit %s s ist zu lang: erlaubt sind höchstens %s s. Die Runde kürzen oder eine "
                           "kürzere Zielzeit einstellen.") % (_seconds(time), _seconds(LONGEST)))
    return count, min(_count(time, RACE), most)


def _lap(nodes):
    """[(start, end, length)] of the line, once round from node 0, and the length of the lap."""
    order, i = [], 0
    while nodes and (i or not order):
        if not 0 <= i < len(nodes) or len(order) == len(nodes):
            raise GhostError(T("Die Fahrlinie ist kein geschlossener Kreis ab Punkt 0."))
        n = nodes[i]
        if not (0 <= n.x <= FAR and 0 <= n.y <= FAR and -FAR <= n.z <= 0):
            raise GhostError(T("Fahrlinie Punkt %d (%d, %d, %d) liegt außerhalb des Bereichs, den der Geist speichern "
                               "kann (x und y 0 bis %d, z %d bis 0).") % (i, n.x, n.y, n.z, FAR, -FAR))
        order.append((n.x, n.y, n.z))
        i = n.next
    pieces, total = [], 0.0
    for a, b in zip(order, order[1:] + order[:1]):
        size = math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2)
        if size:
            pieces.append((a, b, size))
            total += size
    if not pieces:
        raise GhostError(T("Die Fahrlinie hat keine Länge."))
    return pieces, total


def _drive(pieces, total, count):
    """count places at equal distances, the first one at node 0."""
    out, k, before = [], 0, 0.0
    for i in range(count):
        way = total * i / count
        while k < len(pieces) - 1 and way >= before + pieces[k][2]:
            before += pieces[k][2]
            k += 1
        a, b, size = pieces[k]
        out.append(tuple(p + (q - p) * (way - before) / size for p, q in zip(a, b)))
    return out


def _motion(old):
    """(motion, number of its frames) the stock ghost shows most: running, or standing on the board."""
    motion = min(Counter(s.motion for s in old).items(), key=lambda m: (-m[1], m[0]))[0]
    return motion, 1 + max(s.frame for s in old if s.motion == motion)


def _payload(old, pieces, total, count):
    motion, frames = _motion(samples(old))
    way = _drive(pieces, total, count)
    out = []
    for i, (p, q) in enumerate(zip(way, way[1:] + way[:1])):
        x, y, z = (round(v / RASTER) * RASTER for v in p)
        out.append(encode(Sample(x, y, z, 16, 16, 0, heading(q[0] - p[0], q[1] - p[1]), motion, i % frames, 0, 0)))
    _, _, four, bits, version = HEAD.unpack_from(old)
    head = HEAD.pack(0, count, four, bits & ~1, version & 0xF0 | VISIBLE)
    return (head + b"".join(out)).ljust(PAYLOAD, b"\x00")


def _stock_payload(data):
    end = CHUNK.size + PAYLOAD
    if len(data) < end or CHUNK.unpack_from(data) != (0, 1, end):
        raise GhostError(T("Die Zeitfahr-Datei des Originals hat einen unbekannten Aufbau."))
    payload = data[CHUNK.size:end]
    if not 0 < HEAD.unpack_from(payload)[1] <= LONGEST // TICK:
        raise GhostError(T("Die Zeitfahr-Datei des Originals enthält keinen lesbaren Geist."))
    return payload


def build(stock_tt, nodes, target, track=""):
    """The new .TT, as large as the stock one. nodes: racing line (gt.RacingNode); target: hundredths of a second,
    rounded to a whole number of samples."""
    counts = _counts(target)
    pieces, total = _lap(nodes)
    up = ABOVE.get(track.upper(), 0)
    pieces = [((*a[:2], a[2] - up), (*b[:2], b[2] - up), size) for a, b, size in pieces]
    try:
        c = mung.parse(stock_tt, ".TT")
    except (mung.InputError, struct.error) as e:
        raise GhostError(T("Die Zeitfahr-Datei des Originals ist nicht lesbar: %s") % e)
    if len(c["blocks"]) != len(counts):
        raise GhostError(T("Die Zeitfahr-Datei des Originals hat %d statt %d Einträge.")
                % (len(c["blocks"]), len(counts)))
    blocks = []
    for (v, s, d), count in zip(c["blocks"], counts):
        new = _payload(_stock_payload(d), pieces, total, count)
        blocks.append((v, s, d[:CHUNK.size] + new + d[CHUNK.size + PAYLOAD:]))
    return mung.build(c["version"], blocks, c["tiles"], c["slack"])
