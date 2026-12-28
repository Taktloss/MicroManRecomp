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
        "busch": "e8b4b8b88adc1c16",
        "rennstrecke": "a84fcf299ab7e4cf", "landstrasse": "71fa2a7029bb8fa7",
        "asphalt": "40b6d069b436cff6", "fliesen": "6ab082e1377f908d", "parkett": "53ed0b266d6f2982",
        "dachziegel": "16bcd4b8eb70eaee", "kies": "07486f60dacf1043", "schnee": "e2e31611bffdd131",
        "erde": "7f733924ab84ee9d", "lava": "94baf6e799f7d6a0", "wasser": "a5a77be3efbf2491",
        "eis": "d776e5303e8fd675", "schokolade": "ced38d0a585e8ce5", "kaese": "9af2ad3453d3d6a1",
        "waffel": "8f230885c2331725", "regenbogen": "51c7ae3db98968b2", "sterne": "2713781846820dbb",
        "platine": "6727a2c41f1bd3e4", "noppen": "4d1a48449c64ca4d", "teppich": "f79b6cf4e4a5917e",
        "zeitung": "8f361ee4c3b10a6a", "bonbons": "6f86143834b91c2f", "leopard": "0fd255216f8e8e28",
        "honigwabe": "a23e8c7b5ebed395", "neon": "24b6b6ba1dfb59c0", "warnstreifen": "2e5732628d90d415",
        "schienen": "637ec8f9f904a304", "tastatur": "11e1d0a555466829"}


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
