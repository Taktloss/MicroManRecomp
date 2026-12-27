"""A circuit in the track selection of the game: its name, its turning outline and its picture.

The names lie in the program, SLES_019.21: a table of 41 {pointer to the name, pointer to the file name, u32}. The
file name follows the name directly, so both share their room: a longer name moves the file name and its pointer.
Outlines and pictures lie in MANIACS/DATA/TRACKSEL.MNG, both in the order of that table: a list of {"SPL", 0, count, 16,
count x (x, y, z, 0)}, then a list of {length, picture (mdec.py)}. Everything is replaced in its place, with the same
length. Found and tried out in the game on 2026-12-27."""
import struct
import unicodedata
from dataclasses import dataclass

EXE, MNG = "SLES_019.21", "TRACKSEL.MNG"
LOAD, HEAD = 0x80010000, 0x800          # where the program is loaded to, and where its bytes begin in the file
TABLE, COUNT = 0x8006581C, 41
SHAPES = 0x25F8                         # of the list of outlines, in the data block of the MUNG file
SECTOR = 2048
LONGEST, WIDEST = 19, 183.0             # the widest name of the game has 182; from about 194 on it leaves the screen
RADIUS = 8100                           # of an outline; the largest of the game has 8160
# every character that the font of the menu has, and how far it moves on; measured in the game
WIDTHS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!\"-./:? ", (
    12.5, 10, 10.6, 11.3, 8.8, 8.1, 11.3, 10, 3.8, 6.9, 10.6, 8.1, 15, 11.3, 11.8, 9.4, 11.9, 10, 9.4, 8.8, 10.6, 11.9,
    16.3, 11.9, 11.3, 9.4, 9.4, 6.9, 8.8, 8.8, 10, 8.8, 9.4, 8.8, 9.4, 9.4, 3.8, 6.3, 5, 3.8, 5.6, 3.8, 8.1, 6.3)))
_INSTEAD = {"Ä": "AE", "Ö": "OE", "Ü": "UE", "Æ": "AE", "Ø": "OE", "Œ": "OE", "_": " ", "–": "-", "—": "-",
            "“": '"', "”": '"', "„": '"'}


class MenuError(Exception):
    def __init__(self, messages):
        self.messages = list(messages)
        super().__init__("\n".join(self.messages))


@dataclass(frozen=True)
class Places:
    """Where a circuit has its things: room in characters, outline_at and picture_at in the MUNG file."""
    track: str
    name: str
    room: int
    points: int
    outline_at: int
    picture_at: int
    picture_room: int
    entry: int                  # address of its line in the table
    name_at: int                # address of the name
    texts: bytes                # name and file name as they are, with the zeros behind them


def _text(exe, address):
    at = address - LOAD + HEAD
    end = exe.find(b"\0", at)
    if not HEAD <= at < len(exe) or not 0 <= end - at < 64:
        raise MenuError(["%s ist nicht die des Spiels: kein Text bei 0x%08x." % (EXE, address)])
    return exe[at:end].decode("latin-1")


def _names(exe):
    """[(address of the name, address of the file name, name, file name)]"""
    try:
        rows = [struct.unpack_from("<2I", exe, TABLE - LOAD + HEAD + 12 * i) for i in range(COUNT)]
    except struct.error:
        raise MenuError(["%s ist nicht die des Spiels: zu kurz." % EXE])
    return [(n, f, _text(exe, n), _text(exe, f)) for n, f in rows]


def _slots(mng):
    """([(place, number of points)] of the outlines, [(place, length)] of the pictures)"""
    broken = MenuError(["%s ist nicht die des Spiels." % MNG])
    try:
        if mng[:4] != b"MUNG" or struct.unpack_from("<H", mng, 6)[0] != 1:
            raise broken
        vram, sound = struct.unpack_from("<2I", mng, 8)         # the sizes of its only entry, see tools/mung.py
        at = SECTOR + sum(-(-size // SECTOR) * SECTOR for size in (vram, sound)) + SHAPES
        kind, count, size = struct.unpack_from("<3I", mng, at)
        if (kind, count) != (1, COUNT):
            raise broken
        end, at, outlines, pictures = at + size, at + 12, [], []       # size counts from the head on
        for _ in range(COUNT):
            magic, _, points, step = struct.unpack_from("<4s3I", mng, at)
            if magic != b"SPL\0" or step != 16 or at + 16 + 8 * points > end:
                raise broken
            outlines.append((at + 16, points))
            at += 16 + 8 * points
        kind, _, size = struct.unpack_from("<3I", mng, end)
        if at != end or kind != 2:
            raise broken
        end, at = end + size, end + 12
        for _ in range(COUNT):
            length, = struct.unpack_from("<I", mng, at)
            if at + 4 + length > min(end, len(mng)):
                raise broken
            pictures.append((at + 4, length))
            at += 4 + length
    except struct.error:
        raise broken
    return outlines, pictures


def read(exe, mng, track):
    """The Places of a circuit; exe, mng: the bytes of the two files on the disc."""
    names = _names(exe)
    i = next((i for i, row in enumerate(names) if row[3] == track), None)
    if i is None:
        raise MenuError(["%s steht nicht in der Streckenauswahl." % track])
    name_at, file_at, name, _ = names[i]
    size = file_at - name_at + -(-(len(track) + 1) // 4) * 4
    texts = exe[name_at - LOAD + HEAD:][:size]
    if not len(name) < file_at - name_at <= 32 or \
            texts.rstrip(b"\0") != name.encode("latin-1").ljust(file_at - name_at, b"\0") + track.encode():
        raise MenuError(["%s ist nicht die des Spiels: %s liegt anders als erwartet." % (EXE, track)])
    outlines, pictures = _slots(mng)
    return Places(track, name, min(LONGEST, size - len(track) - 2), outlines[i][1], outlines[i][0], *pictures[i],
                  TABLE + 12 * i, name_at, texts)


# ---- the name

def clean(name):
    """The name with the characters that the game can draw; it may be empty."""
    text = "".join(_INSTEAD.get(c, c) for c in unicodedata.normalize("NFC", name).upper())
    text = "".join(" " if c.isspace() else c for c in unicodedata.normalize("NFKD", text))
    return " ".join("".join(c for c in text if c in WIDTHS).split())


def width(name):
    return sum(WIDTHS[c] for c in name)


def fits(name, places):
    """What is wrong with a clean name on this place, as messages."""
    if not name:
        return ["Der Name für die Streckenauswahl ist leer. Es gehen A bis Z, Ziffern und ! \" - . / : ?"]
    if len(name) > places.room:
        return ["Der Name „%s“ ist zu lang für die Streckenauswahl: %d Zeichen, auf dem Platz von %s gehen %d."
                % (name, len(name), places.track, places.room)]
    if width(name) > WIDEST:
        return ["Der Name „%s“ ist zu breit für die Streckenauswahl. Schmalere Buchstaben oder einen kürzeren Namen "
                "wählen." % name]
    return []


def shorten(name, places):
    """The longest beginning of a clean name that fits."""
    while name and fits(name, places):
        name = name[:-1].rstrip()
    return name


def patches(places, name):
    """[(address, old bytes, new bytes)] in the program."""
    wrong = fits(name, places) if name == clean(name) else ["Der Name „%s“ hat Zeichen, die das Spiel nicht kennt." % name]
    if wrong:
        raise MenuError(wrong)
    if name == places.name:
        return []
    text = name.encode("ascii") + b"\0"
    new = (text + places.track.encode("ascii")).ljust(len(places.texts), b"\0")
    file_at = places.texts.index(places.track.encode("ascii") + b"\0", len(places.name) + 1)
    out = [(places.name_at, places.texts, new)]
    if file_at != len(text):
        out.append((places.entry + 4, struct.pack("<I", places.name_at + file_at),
                    struct.pack("<I", places.name_at + len(text))))
    return out


# ---- the outline

def outline(road, count):
    """The middle of the road as an outline of count points. The game joins the last one to the first."""
    spots = [road.at(road.length * i / count) for i in range(count)]
    middle = [(min(c) + max(c)) / 2 for c in zip(*spots)]
    spots = [[c - m for c, m in zip(p, middle)] for p in spots]
    k = RADIUS / max((x * x + y * y) ** .5 for x, y, _ in spots)
    k = min(k, 32000 / max(1, *(abs(p[2]) for p in spots)))
    return b"".join(struct.pack("<4h", *(round(c * k) for c in p), 0) for p in spots)
