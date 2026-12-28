"""The patterns that come with the editor (muster.py)."""
import hashlib
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from mmtrack import images, muster, schmuck  # noqa: E402

SUMS = {"ziegel": "02a9722a90fb1b3c", "holz": "84238265c3457243", "stein": "1421a397507904b2",
        "pflaster": "79cb24efc26a65ad", "gras": "1824b51dcd91cc29", "sand": "ea224926f87d89d2",
        "blech": "082f38d7b0ed81b0", "karo": "ddfc3a07e290be5a", "laub": "0a2120fc3bdabfc8",
        "busch": "e8b4b8b88adc1c16"}


class PatternTest(unittest.TestCase):
    def test_size_colours_and_always_the_same(self):
        for name in muster.NAMES:
            w, h, rows = muster.draw(name)
            self.assertEqual((w, h), (128, 32 if name == "karo" else 128))
            self.assertEqual((len(rows), {len(r) for r in rows}), (h, {w}))
            self.assertLessEqual(len({images._c15(p) for r in rows for p in r if p[3]}), 15, name)
            self.assertEqual({p[3] for r in rows for p in r} - {0, 255}, set())
            self.assertEqual(hashlib.sha256(bytes(c for r in rows for p in r for c in p)).hexdigest()[:16], SUMS[name], name)

    def test_rims_meet(self):
        """Across the rim the colours differ no more than between two rows inside."""
        def far(a, b):
            return sum(abs(p - q) for u, v in zip(a, b) for p, q in zip(u, v))
        for name in muster.NAMES.keys() - {"laub", "busch", "karo"}:
            _, _, rows = muster.draw(name)
            for lines in rows, [list(c) for c in zip(*rows)]:
                inside = [far(a, b) for a, b in zip(lines, lines[1:])]
                self.assertLessEqual(far(lines[-1], lines[0]), max(inside) * 1.05, name)

    def test_plants_have_clear_rims(self):
        for name in "laub", "busch":
            _, _, rows = muster.draw(name)
            self.assertFalse([p for r in rows for p in (r[0], r[-1]) if p[3]] + [p for p in rows[0] if p[3]])
            self.assertTrue([p for p in rows[-1] if p[3]], "it stands on the ground")

    def test_presets_of_the_parts_are_there(self):
        for part in schmuck.PARTS.values():
            for style in part.looks.values():
                self.assertTrue(style.startswith("farbe:") or style.removeprefix("bild:muster_") in muster.NAMES)
        with self.assertRaises(KeyError):
            muster.draw("ufo")


if __name__ == "__main__":
    unittest.main()
