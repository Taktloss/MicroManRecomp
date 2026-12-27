import os
import random
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import mdec  # noqa: E402

W, H = mdec.SIZE


def flat(c):
    return [[c] * W for _ in range(H)]


def gradient():
    return [[(x * 2, y * 4, 40) if x < 90 else (220, 30, 30) for x in range(W)] for y in range(H)]


def noise():
    r = random.Random(1)
    return [[tuple(r.randrange(256) for _ in range(3)) for _ in range(W)] for _ in range(H)]


def apart(a, b):
    d = [abs(p - q) for ra, rb in zip(a, b) for u, v in zip(ra, rb) for p, q in zip(u, v)]
    return max(d), sum(d) / len(d)


def coarse(data):
    return struct.unpack_from("<H", data, 4)[0]


class Mdec(unittest.TestCase):
    def test_round_trip_flat(self):
        for c in (0, 128, 232), (255, 255, 255), (0, 0, 0), (200, 30, 90):
            self.assertLessEqual(apart(flat(c), mdec.decode(mdec.encode(flat(c), 1900)))[0], 4, c)

    def test_round_trip_gradient(self):
        back = mdec.decode(mdec.encode(gradient(), 1900))
        self.assertEqual((len(back), {len(r) for r in back}), (H, {W}))
        self.assertLessEqual(apart(gradient(), back)[1], 6)

    def test_fills_room(self):
        data = mdec.encode(gradient(), 1900)
        n, magic, q, version = struct.unpack_from("<4H", data)
        self.assertEqual((len(data), magic, version, n % 32), (1900, 0x3800, 3, 0))
        self.assertTrue(1 <= q <= 63 and n)

    def test_noise_gets_coarser(self):
        data = mdec.encode(noise(), 1900)
        self.assertEqual(len(data), 1900)
        self.assertGreater(coarse(data), coarse(mdec.encode(gradient(), 1900)))
        mdec.decode(data)

    def test_room_too_small(self):
        with self.assertRaises(mdec.MdecError):
            mdec.encode(noise(), 40)

    def test_broken_data(self):
        data = mdec.encode(gradient(), 1900)
        for bad in data[:300], data[:5], b"", data[:2] + b"\0\0" + data[4:], data[:8] + b"\0" * 1892:
            with self.assertRaises(mdec.MdecError):
                mdec.decode(bad)


if __name__ == "__main__":
    unittest.main()
