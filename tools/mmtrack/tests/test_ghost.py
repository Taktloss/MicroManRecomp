import math
import os
import struct
import sys
import unittest
from collections import namedtuple

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
import mung  # noqa: E402
from mmtrack import ghost  # noqa: E402

Node = namedtuple("Node", "x y z next distance")
SQUARE = [Node(4000, 4000, -800, 1, 8000), Node(6000, 4000, -800, 2, 2000),
          Node(6000, 6000, -800, 3, 4000), Node(4000, 6000, -800, 0, 6000)]


def stock(motions=((3, 8), (3, 8)), kind=0, four=20000, count=20):
    """A .TT with two entries; motions: (motion, frames) per entry, after five samples of motion 5."""
    blocks = []
    for motion, frames in motions:
        s = [ghost.Sample(8 * i, 80, -80, 15, 17, 1, 9, 5, 2, 1, 1) for i in range(5)]
        s += [ghost.Sample(8 * i, 80, -80, 16, 16, 0, 9, motion, i % frames, 0, 0) for i in range(count - 5)]
        p = struct.pack("<HHHBB", 7, count, four, kind << 1 | 1, 0x52) + b"".join(map(ghost.encode, s))
        blocks.append((b"", b"", struct.pack("<iII", 0, 1, 12 + 24008) + p.ljust(24008, b"\x77") + b"\xff" * 4))
    return mung.build([0, 4], blocks, [])


def entries(tt):
    return [d[12:-4] for _, _, d in mung.parse(tt)["blocks"]]


class GhostTest(unittest.TestCase):
    def test_target(self):
        self.assertEqual(ghost.target(27536, "RATMAZE1"), 1620)
        self.assertEqual(ghost.target(17800, "SK8BOARD"), 1000)
        self.assertEqual(ghost.target(17800, "sk8board"), 1000)
        self.assertEqual(ghost.target(17000, "DIY"), 1000)

    def test_a_bee_is_faster_and_flies_over_the_line(self):
        self.assertEqual(ghost.target(25500, "FLYONBEE"), 1000)
        on, over = (ghost.samples(entries(ghost.build(stock(), SQUARE, 1000, track))[0]) for track in ("DIY", "FLYONBEE"))
        self.assertEqual({a.z - b.z for a, b in zip(on, over)}, {1400})
        self.assertEqual([a[:2] for a in on], [b[:2] for b in over])

    def test_sample_layout(self):
        s = ghost.Sample(8, 16, -24, 16, 17, 1, 64, 3, 5, 2, 1)
        raw = ghost.encode(s)
        want = (1 | 2 << 13 | 3 << 26 | 16 << 39 | 17 << 44 | 1 << 49 | 64 << 54 | 3 << 62 | 5 << 69 | 2 << 75 | 1 << 79)
        self.assertEqual(int.from_bytes(raw, "little"), want)
        self.assertEqual(ghost.decode(raw), s)

    def test_count_is_the_target_time(self):
        a, b = entries(ghost.build(stock(), SQUARE, 1000))
        self.assertEqual(struct.unpack_from("<H", a, 2)[0] * 4, 1000)
        self.assertEqual(struct.unpack_from("<H", b, 2)[0] * 4, 1180)
        self.assertEqual(len(ghost.samples(a)), 250)

    def test_drives_the_line_evenly_from_node_0(self):
        for p in entries(ghost.build(stock(), SQUARE, 1000)):
            s = ghost.samples(p)
            self.assertEqual((s[0].x, s[0].y, s[0].z), (4000, 4000, -800))
            for i, q in enumerate(s):
                side, t = divmod(8000 * i / len(s), 2000)
                x, y = ((4000 + t, 4000), (6000, 4000 + t), (6000 - t, 6000), (4000, 6000 - t))[int(side)]
                self.assertLessEqual(max(abs(q.x - x), abs(q.y - y), abs(q.z + 800)), 8)
            self.assertFalse(any(q.hidden for q in s))
            self.assertEqual([q.frame for q in s[:10]], [0, 1, 2, 3, 4, 5, 6, 7, 0, 1])
            self.assertEqual([s[len(s) * k // 8].heading for k in (1, 3, 5, 7)], [64, 0, 192, 128])

    def test_follows_next_not_the_list(self):
        nodes = [SQUARE[0]._replace(next=2), SQUARE[2]._replace(next=3), SQUARE[1]._replace(next=1), SQUARE[3]]
        self.assertEqual(ghost.build(stock(), nodes, 1000), ghost.build(stock(), SQUARE, 1000))

    def test_heading_against_the_angle(self):
        for k in range(3600):
            a = math.radians(k / 10 + 0.03)
            dx, dy = round(1e6 * math.cos(a)), round(1e6 * math.sin(a))
            self.assertEqual(ghost.heading(dx, dy), math.floor(64 - (k / 10 + 0.03) * 256 / 360) % 256, k)
        self.assertEqual([ghost.heading(*d) for d in ((0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0),
                                                      (-1, 1))], [0, 32, 64, 96, 128, 160, 192, 224])

    def test_size_and_header_stay(self):
        old = stock(kind=2, four=24680)
        new = ghost.build(old, SQUARE, 1000)
        self.assertEqual(len(new), len(old))
        self.assertEqual(new[:2048], old[:2048])
        for p in entries(new):
            self.assertEqual(len(p), 24008)
            played, _, four, bits, version = struct.unpack_from("<HHHBB", p)
            self.assertEqual((played, four, bits, version), (0, 24680, 2 << 1, 0x52))
            self.assertFalse(any(p[8 + 10 * len(ghost.samples(p)):]))

    def test_motion_of_the_stock_ghost(self):
        a, b = entries(ghost.build(stock(((75, 1), (80, 13))), SQUARE, 1000))
        self.assertEqual({(q.motion, q.frame) for q in ghost.samples(a)}, {(75, 0)})
        self.assertEqual({(q.motion, q.frame) for q in ghost.samples(b)}, {(80, i) for i in range(13)})

    def test_longest_time(self):
        # the second entry is 18 % longer, but no longer than the file can hold
        for time, counts in (8136, (2034, 2400)), (8140, (2035, 2400)), (9600, (2400, 2400)):
            self.assertEqual(ghost._counts(time), counts)
        with self.assertRaises(ghost.GhostError) as e:
            ghost._counts(9604)
        self.assertIn("höchstens 96,00 s", str(e.exception))
        with self.assertRaises(ghost.GhostError):
            ghost.build(stock(), SQUARE, 0)

    def test_broken_line(self):
        for nodes in ([], [SQUARE[0], SQUARE[1]._replace(next=1)], [SQUARE[0]._replace(next=9)],
                      [SQUARE[0]._replace(next=0)], [n._replace(z=80) for n in SQUARE],
                      [n._replace(x=n.x - 5000) for n in SQUARE]):
            with self.assertRaises(ghost.GhostError):
                ghost.build(stock(), nodes, 1000)

    def test_broken_stock(self):
        good = stock()
        one = mung.build([0, 4], mung.parse(good)["blocks"][:1], [])
        short = mung.build([0, 4], [(b"", b"", d[:12]) for _, _, d in mung.parse(good)["blocks"]], [])
        for tt in (b"", b"NOPE" * 1000, good[:-2048], one, short):
            with self.assertRaises(ghost.GhostError):
                ghost.build(tt, SQUARE, 1000)


if __name__ == "__main__":
    unittest.main()
