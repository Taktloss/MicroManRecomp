"""XXH3-64 without a seed (Yann Collet's xxHash, 0.8), as the game names its HD textures by it. Standard library only."""
import struct

M = (1 << 64) - 1
P32 = 0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D
P64 = 0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0x85EBCA77C2B2AE63, 0x27D4EB2F165667C5
SECRET = bytes.fromhex(
    "b8fe6c3923a44bbe7c01812cf721ad1cded46de9839097db7240a4a4b7b3671fcb79e64eccc0e578825ad07dccff7221b8084674f743248e"
    "e03590e6813a264c3c2852bb91c300cb88d0658b1b532ea371644897a20df94e3819ef46a9deacd8a8fa763fe39c343ff9dcbbc7c70b4f1d"
    "8a51e04bcdb45931c89f7ec9d9787364eac5ac8334d3ebc3c581a0fffa1363eb170ddd51b7f0da49d316552629d4689e2b16be587d47a1fc"
    "8ff8b8d17ad031ce45cb3a8f95160428afd7fbcabb4b407e")
STRIPE, BLOCK = 64, (len(SECRET) - 64) // 8         # bytes; stripes until the lanes are stirred
_KEYS = [struct.unpack_from("<8Q", SECRET, 8 * i) for i in range(BLOCK)]
_STIR = struct.unpack_from("<8Q", SECRET, len(SECRET) - 64)
_LAST = struct.unpack_from("<8Q", SECRET, len(SECRET) - 64 - 7)


def _s(at, how="<Q"):
    return struct.unpack_from(how, SECRET, at)[0]


def _fold(a, b):
    p = a * b
    return (p & M) ^ (p >> 64)


def _avalanche(h):
    h ^= h >> 37
    h = h * 0x165667919E3779F9 & M
    return h ^ h >> 32


def _avalanche64(h):
    h ^= h >> 33
    h = h * P64[1] & M
    h ^= h >> 29
    h = h * P64[2] & M
    return h ^ h >> 32


def _short(d, n):
    if n > 8:
        lo = struct.unpack_from("<Q", d)[0] ^ _s(24) ^ _s(32)
        hi = struct.unpack_from("<Q", d, n - 8)[0] ^ _s(40) ^ _s(48)
        return _avalanche(n + int.from_bytes(lo.to_bytes(8, "little"), "big") + hi + _fold(lo, hi) & M)
    if n >= 4:
        a, b = struct.unpack_from("<I", d)[0], struct.unpack_from("<I", d, n - 4)[0]
        h = (b + (a << 32)) ^ _s(8) ^ _s(16)
        h ^= (h << 49 | h >> 15) & M ^ (h << 24 | h >> 40) & M
        h = h * 0x9FB21C651E98DF25 & M
        h ^= (h >> 35) + n
        h = h * 0x9FB21C651E98DF25 & M
        return h ^ h >> 28
    if n:
        v = d[0] << 16 | d[n >> 1] << 24 | d[n - 1] | n << 8
        return _avalanche64(v ^ _s(0, "<I") ^ _s(4, "<I"))
    return _avalanche64(_s(56) ^ _s(64))


def _mix(d, at, key):
    a, b = struct.unpack_from("<2Q", d, at)
    return _fold(a ^ _s(key), b ^ _s(key + 8))


def _middle(d, n):
    h = n * P64[0]
    if n <= 128:
        for i in range((n - 1) // 32, -1, -1):
            h += _mix(d, 16 * i, 32 * i) + _mix(d, n - 16 * (i + 1), 32 * i + 16)
        return _avalanche(h & M)
    h = _avalanche(h + sum(_mix(d, 16 * i, 16 * i) for i in range(8)) & M)
    h += sum(_mix(d, 16 * i, 16 * (i - 8) + 3) for i in range(8, n // 16))
    return _avalanche(h + _mix(d, n - 16, 136 - 17) & M)


def _stripe(acc, d, at, keys):
    v = struct.unpack_from("<8Q", d, at)
    for i in range(8):
        k = v[i] ^ keys[i]
        acc[i ^ 1] += v[i]
        acc[i] += (k & 0xFFFFFFFF) * (k >> 32)


def hash64(data):
    """The hash of bytes as a number."""
    d, n = bytes(data), len(data)
    if n <= 16:
        return _short(d, n)
    if n <= 240:
        return _middle(d, n)
    acc = [P32[2], P64[0], P64[1], P64[2], P64[3], P32[1], P64[4], P32[0]]
    for i in range((n - 1) // STRIPE):
        _stripe(acc, d, STRIPE * i, _KEYS[i % BLOCK])
        if i % BLOCK == BLOCK - 1:
            for k in range(8):
                a = acc[k] & M
                acc[k] = (a ^ a >> 47 ^ _STIR[k]) * P32[0] & M
    _stripe(acc, d, n - STRIPE, _LAST)
    h = n * P64[0]
    for i in range(4):
        h += _fold(acc[2 * i] & M ^ _s(11 + 16 * i), acc[2 * i + 1] & M ^ _s(19 + 16 * i))
    return _avalanche(h & M)
