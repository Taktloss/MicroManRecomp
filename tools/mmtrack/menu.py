"""A circuit in the track selection of the game: its name, its turning outline and its picture.

The names lie in the program, SLES_019.21: a table of 41 {pointer to the name, pointer to the file name, u32}. The
file name follows the name directly, so both share their room: a longer name moves the file name and its pointer.
Outlines and pictures lie in MANIACS/DATA/TRACKSEL.MNG, both in the order of that table: a list of {"SPL", 0, count, 16,
count x (x, y, z, 0)}, then a list of {length, picture (mdec.py)}. Everything is replaced in its place, with the same
length. Found and tried out in the game on 2026-12-27."""
import os
import struct
import unicodedata
from dataclasses import dataclass, replace

from . import images, limits, mdec, portrait, road as roads
from .sprache import T

EXE, MNG = "SLES_019.21", "TRACKSEL.MNG"
LOAD, HEAD = 0x80010000, 0x800          # where the program is loaded to, and where its bytes begin in the file
TABLE, COUNT = 0x8006581C, 41
SHAPES = 0x25F8                         # of the list of outlines, in the data block of the MUNG file
SECTOR = 2048
LONGEST, WIDEST = 19, 183.0             # the widest name of the game has 182; from about 194 on it leaves the screen
RADIUS = 8100                           # of an outline; the largest of the game has 8160
OVERLAP = 3                             # points of an outline that close the ring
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
class Entry:
    """What a package changes for the track selection."""
    patches: list               # [(address, old bytes, new bytes)] in the program
    overlays: list              # [(file in the package, place on the disc, old bytes, new bytes)]


@dataclass(frozen=True)
class Extra:
    """What an own circuit beside the 41 brings along for the track selection (mods/plugins/mmr_extra.c)."""
    name: str
    track: str                  # file name of its template
    number: int                 # of the template in the table
    record: int                 # to beat at first, in 1/1000 s
    outline: bytes              # points of 8 bytes
    picture: bytes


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
        raise MenuError([T("%s ist nicht die des Spiels: kein Text bei 0x%08x.") % (EXE, address)])
    return exe[at:end].decode("latin-1")


def _names(exe):
    """[(address of the name, address of the file name, name, file name)]"""
    try:
        rows = [struct.unpack_from("<2I", exe, TABLE - LOAD + HEAD + 12 * i) for i in range(COUNT)]
    except struct.error:
        raise MenuError([T("%s ist nicht die des Spiels: zu kurz.") % EXE])
    return [(n, f, _text(exe, n), _text(exe, f)) for n, f in rows]


def _slots(mng):
    """([(place, number of points)] of the outlines, [(place, length)] of the pictures)"""
    broken = MenuError([T("%s ist nicht die des Spiels.") % MNG])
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
        raise MenuError([T("%s steht nicht in der Streckenauswahl.") % track])
    name_at, file_at, name, _ = names[i]
    size = file_at - name_at + -(-(len(track) + 1) // 4) * 4
    texts = exe[name_at - LOAD + HEAD:][:size]
    if not len(name) < file_at - name_at <= 32 or \
            texts.rstrip(b"\0") != name.encode("latin-1").ljust(file_at - name_at, b"\0") + track.encode():
        raise MenuError([T("%s ist nicht die des Spiels: %s liegt anders als erwartet.") % (EXE, track)])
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
        return [T("Der Name für die Streckenauswahl ist leer. Es gehen A bis Z, Ziffern und ! \" - . / : ?")]
    if len(name) > places.room:
        return [T("Der Name „%s“ ist zu lang für die Streckenauswahl: %d Zeichen, auf dem Platz von %s gehen %d.")
                % (name, len(name), places.track, places.room)]
    if width(name) > WIDEST:
        return [T("Der Name „%s“ ist zu breit für die Streckenauswahl. Schmalere Buchstaben oder einen kürzeren Namen "
                  "wählen.") % name]
    return []


def shorten(name, places):
    """The longest beginning of a clean name that fits."""
    while name and fits(name, places):
        name = name[:-1].rstrip()
    return name


def patches(places, name):
    """[(address, old bytes, new bytes)] in the program."""
    wrong = fits(name, places) if name == clean(name) else [T("Der Name „%s“ hat Zeichen, die das Spiel nicht kennt.")
            % name]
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
    """The middle of the road as an outline of count points. The game draws a curve without its two ends and does not
    join them, so the last three points are the first three again."""
    spots = [road.at(road.length * i / (count - OVERLAP)) for i in range(count - OVERLAP)]
    middle = [(min(c) + max(c)) / 2 for c in zip(*spots)]
    spots = [[c - m for c, m in zip(p, middle)] for p in spots]
    k = RADIUS / max((x * x + y * y) ** .5 for x, y, _ in spots)
    k = min(k, 32000 / max(1, *(abs(p[2]) for p in spots)))
    return b"".join(struct.pack("<4h", *(round(c * k) for c in p), 0) for p in spots + spots[:OVERLAP])


# ---- a track folder

def wanted(j):
    """(name or None, file of the picture or None) of the field "menue" of a track.json."""
    menue, errors = j.get("menue", {}), []
    if not isinstance(menue, dict):
        raise MenuError([T("menue muss ein Objekt mit name und bild sein (%r).") % (menue,)])
    name, picture = menue.get("name"), menue.get("bild")
    if name is not None and not isinstance(name, str):
        errors.append(T("menue: name muss ein Text sein (%r).") % (name,))
    if picture is not None and (not isinstance(picture, str) or picture in ("", ".", "..")
                                or any(c in picture for c in "/\\:\0")):
        errors.append(T("menue: bild muss der Name eines PNG im Streckenordner sein (%r).") % (picture,))
    if not isinstance(menue.get("zusaetzlich", False), bool):
        errors.append(T("menue: zusaetzlich muss true oder false sein (%r).") % (menue["zusaetzlich"],))
    if errors:
        raise MenuError(errors)
    return name, picture


def beside(j):
    """Whether the track goes beside the circuits of the game and does not replace its template. The bonus circuits
    always do: they are no laps, and there is no .TT on the disc without which the time trial does not load."""
    menue = j.get("menue")
    return isinstance(menue, dict) and menue.get("zusaetzlich") is True and j.get("track") not in limits.BONUS


def choose(name, places, *others):
    """(name for the menu, hints). name: the wanted one or None; others: names to take instead, cut where they are
    too long. The first of them that has a character of the game counts."""
    if name is not None:
        text = clean(name)
        wrong = fits(text, places)
        if wrong:
            raise MenuError(wrong)
        return text, []
    text = next(filter(None, map(clean, others)), "NEUE STRECKE")
    short = shorten(text, places)
    return short, [] if short == text else [
        T("Streckenauswahl: Der Name „%s“ passt nicht ganz hinein und heißt dort „%s“.") % (text, short)]


def picture(folder, own, road=None, j=None):
    """The rows of the picture: the own PNG, or the road of the track.json j, drawn."""
    if own is not None:
        return portrait.soften(portrait.own(os.path.join(folder, own)))
    looks = roads.styles(j["strasse"])
    used = {s[len(images.STYLE):] for styles in looks.values() for s in styles if s.startswith(images.STYLE)}
    files = {n: e["file"] for n, e in (j.get("images") or {}).items() if n in used}
    return portrait.soften(portrait.draw(road, looks, {n: portrait.mean(os.path.join(folder, f))
                                                       for n, f in files.items()}))


def own(j, folder):
    """The track has a name of its own: a new one, and a circuit of the game changed in the editor."""
    return "strasse" in j or os.path.isfile(os.path.join(folder, "editor.json"))


def entry(folder, j, places, mng, mng_at, name):
    """(Entry or None, hints) for the package of a track folder. j: its track.json; mng: the bytes of the file on the
    disc, which begins at mng_at; name: that of the package, if it has one. A changed circuit of the game only gets
    what "menue" names, and its name from the editor (own); a new track gets everything."""
    text, shown = wanted(j)
    new, hints, out = "strasse" in j, [], Entry([], [])
    road = roads.read(j["strasse"]) if new else None

    def replace(asset, at, data):
        out.overlays.append((asset, mng_at + at, mng[at:at + len(data)], data))
    if text is not None or own(j, folder):
        text, hints = choose(text, places, name or "", os.path.basename(os.path.abspath(folder)))
        out.patches.extend(patches(places, text))
    if new:
        replace("assets/umriss.bin", places.outline_at, outline(road, places.points))
    if shown is not None or new:
        try:
            replace("assets/bild.bin", places.picture_at,
                    mdec.encode(picture(folder, shown, road, j), places.picture_room))
        except (portrait.PortraitError, mdec.MdecError) as e:
            raise MenuError([str(e)])
    return (out if out.patches or out.overlays else None), hints


def extra(folder, j, places, mng, name, record):
    """(Extra, hints) for a circuit beside the originals. What the track does not bring is that of its template."""
    text, shown = wanted(j)
    text, hints = choose(text, replace(places, room=LONGEST), name or "", os.path.basename(os.path.abspath(folder)))
    line = mng[places.outline_at:][:8 * places.points]
    image = mng[places.picture_at:][:places.picture_room]
    road = None
    if "strasse" in j:
        road = roads.read(j["strasse"])
        line = outline(road, places.points)
    if shown is not None or road:
        try:
            image = mdec.encode(picture(folder, shown, road, j), places.picture_room)
        except (portrait.PortraitError, mdec.MdecError) as e:
            raise MenuError([str(e)])
    return Extra(text, places.track, (places.entry - TABLE) // 12, record, line, image), hints


def preview(folder, j, road, places, title):
    """For the editor: {"name" as the game shows it, "laenge", "hoechstens" its length, "meldungen", "bild": rows as
    they come out of the package, None while there is no road}. places: None without the disc."""
    text, own = wanted(j)
    if places and beside(j):
        places = replace(places, room=LONGEST)
    out = {"laenge": 0, "hoechstens": places and places.room, "meldungen": [], "bild": None}
    if text is not None:
        name = clean(text)
        out["meldungen"] += fits(name, places) if places else []
    elif places:
        name, out["meldungen"] = choose(None, places, title, os.path.basename(os.path.abspath(folder)))
    else:
        name = clean(title)
    out.update(name=name, laenge=len(name))
    try:
        if own is not None or road is not None:
            rows = picture(folder, own, road, j)
            out["bild"] = mdec.decode(mdec.encode(rows, places.picture_room)) if places else rows
    except (portrait.PortraitError, mdec.MdecError) as e:
        out["meldungen"].append(str(e))
    return out
