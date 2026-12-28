import random
import unittest

from tools.mmtrack import xxh3

FIXED = {0: 0x2D06800538D394C2, 3: 0xC3489259E968AD9E, 8: 0xB88DEE77F6BF6980, 16: 0x9DA23836ADF2BE1E,
         32: 0x99CB9AD0F1A11FBE, 100: 0x6DBB812CF19D012E, 200: 0x7C64F3B17285E96A, 512: 0xF6FE51471F2FA1EC,
         2048: 0x848D24CC268F7498, 3000: 0x6168BB188259CCCF}


class Xxh3Test(unittest.TestCase):
    def test_fixed(self):
        for n, want in FIXED.items():
            self.assertEqual(xxh3.hash64(bytes(i * 7 % 256 for i in range(n))), want, n)

    def test_against_the_library(self):
        try:
            import xxhash
        except ImportError:
            self.skipTest("xxhash is not installed")
        r = random.Random(1)
        for n in [*range(260), *(r.randrange(4097) for _ in range(200))]:
            d = r.randbytes(n)
            self.assertEqual(xxh3.hash64(d), xxhash.xxh3_64_intdigest(d), n)


if __name__ == "__main__":
    unittest.main()
