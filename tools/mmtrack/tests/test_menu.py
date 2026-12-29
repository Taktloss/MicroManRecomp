import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
import mung  # noqa: E402
from mmtrack import mdec, menu, png, portrait, road  # noqa: E402

TRACKS = ["T%02d" % i for i in range(41)]
TRACKS[8], TRACKS[9], TRACKS[11], TRACKS[13], TRACKS[32] = "SLICDICE", "TOYSWEEP", "DIY", "SK8BOARD", "RATMAZE1"
NAMES = {"SLICDICE": "THIRTEEN LONG", "TOYSWEEP": "SEVENTEEN LETTERS", "DIY": "SIXTEEN LETTERS.", "SK8BOARD": "FIFTEEN LETTERS",
         "RATMAZE1": "ELEVEN LONG"}
POINTS = 45


def padded(s):
    b = s.encode() + b"\0"
    return b + b"\0" * (-len(b) % 4)


def exe():
    table, texts = b"", b""
    at = menu.TABLE + 41 * 12
    for t in TRACKS:
        name = padded(NAMES.get(t, "NAME " + t))
        table += struct.pack("<3I", at + len(texts), at + len(texts) + len(name), 7)
        texts += name + padded(t)
    return b"\0" * (menu.TABLE - menu.LOAD + 0x800) + table + texts + b"after"


def mng(points=POINTS, room=100):
    shapes = b"".join(b"SPL\0" + struct.pack("<3I", 0, points + i % 3, 16) + bytes([i]) * 8 * (points + i % 3)
                      for i in range(41))
    pictures = b"".join(struct.pack("<I", room + 4 * i) + bytes([i]) * (room + 4 * i) for i in range(41))
    data = b"\1" * menu.SHAPES + struct.pack("<3I", 1, 41, 12 + len(shapes)) + shapes
    data += struct.pack("<3I", 2, 1, 12 + len(pictures)) + pictures + b"rest"
    vram, sound = 2048, 100
    return mung.build([0, 4], [(b"\2" * vram, b"\3" * sound, data)], [0])


def places(track="RATMAZE1"):
    return menu.read(exe(), mng(), track)


class Read(unittest.TestCase):
    def test_reads_places(self):
        p, data = places(), mng()
        self.assertEqual((p.name, p.track, p.room, p.points), ("ELEVEN LONG", "RATMAZE1", 14, POINTS + 32 % 3))
        self.assertEqual(data[p.outline_at:p.outline_at + 8 * p.points], bytes([32]) * 8 * p.points)
        self.assertEqual(data[p.outline_at - 16:p.outline_at - 12], b"SPL\0")
        self.assertEqual((p.picture_room, data[p.picture_at:p.picture_at + p.picture_room]), (228, bytes([32]) * 228))

    def test_rooms_of_the_templates(self):
        self.assertEqual([places(t).room for t in ("RATMAZE1", "SLICDICE", "SK8BOARD", "TOYSWEEP", "DIY")],
                         [14, 18, 18, 19, 19])

    def test_other_disc(self):
        e, m = exe(), mng()
        for bad in ((e[:1000], m), (e, m[:5000]), (e, b""), (e, m.replace(b"SPL\0", b"SPX\0")), (b"\xff" * len(e), m),
                    (e, m[:2048 * 3 + menu.SHAPES] + b"\0" * 5000)):
            with self.assertRaises(menu.MenuError):
                menu.read(*bad, "RATMAZE1")
        with self.assertRaises(menu.MenuError):
            menu.read(e, m, "NOTHERE")


class Name(unittest.TestCase):
    def applied(self, p, name):
        data = bytearray(exe())
        for address, old, new in menu.patches(p, name):
            at = address - menu.LOAD + 0x800
            self.assertEqual((bytes(data[at:at + len(old)]), len(old)), (old, len(new)))
            data[at:at + len(new)] = new
        return bytes(data)

    def test_name_and_file_share_room(self):
        for track in "RATMAZE1", "SLICDICE", "DIY":
            p = places(track)
            for name in "A", "BERGTAL 1", "I" * p.room:
                data = self.applied(p, name)
                i = TRACKS.index(track)
                n, f, more = struct.unpack_from("<3I", data, menu.TABLE - menu.LOAD + 0x800 + 12 * i)
                self.assertEqual((f, more), (n + len(name) + 1, 7))
                rows, before = menu._names(data), menu._names(exe())
                self.assertEqual(rows[i][2:], (name, track))
                self.assertEqual(rows[:i] + rows[i + 1:], before[:i] + before[i + 1:])
                self.assertTrue(data.endswith(b"after"))

    def test_stock_name_changes_nothing(self):
        for t in TRACKS:
            self.assertEqual(menu.patches(places(t), places(t).name), [])

    def test_longest_name_and_one_too_long(self):
        p = places()
        self.assertEqual(menu.fits("BERGTAL TOUR 1", p), [])
        message, = menu.fits("BERGTAL TOUR 12", p)
        self.assertIn("14", message)
        self.assertIn("15", message)
        with self.assertRaises(menu.MenuError):
            menu.patches(p, "BERGTAL TOUR 12")

    def test_too_wide(self):
        self.assertEqual(menu.fits("I" * 14, places()), [])
        self.assertIn("breit", menu.fits("M" * 14, places())[0])
        self.assertEqual(menu.fits("YELLOW BONUS TRACK", places("DIY")), [])            # the widest of the game

    def test_never_more_than_19(self):
        self.assertEqual(menu.fits("I" * 19, places("TOYSWEEP")), [])
        self.assertTrue(menu.fits("I" * 20, places("TOYSWEEP")))

    def test_clean(self):
        for given, wanted in (("Müllers Weg", "MUELLERS WEG"), ("Straße", "STRASSE"), (" é😀 ", "E"), ("😀", ""),
                              ("Mein_Berg  2", "MEIN BERG 2"), ("Tom's, Ort\n", "TOMS ORT"), ("a\0b", "AB"),
                              ("U\u0308bung – 1", "UEBUNG - 1"), ("Smørrebrød", "SMOERREBROED")):
            self.assertEqual(menu.clean(given), wanted)
        self.assertTrue(menu.fits("", places()))

    def test_only_letters_of_the_game(self):
        for bad in "bergtal", "A,B", "A\0B", "Ä", " A":
            with self.assertRaises(menu.MenuError):
                menu.patches(places(), bad)

    def test_shorten(self):
        p = places()
        self.assertEqual(menu.shorten("BERGTAL", p), "BERGTAL")
        self.assertEqual(menu.shorten("BERGTAL TOUR 1 LANG", p), "BERGTAL TOUR 1")
        self.assertEqual(menu.shorten("BERGTAL UNTEN 12", p), "BERGTAL UNTEN")
        self.assertEqual(menu.fits(menu.shorten("M" * 30, p), p), [])


class Beside(unittest.TestCase):
    def test_beside(self):
        on = {"zusaetzlich": True}
        self.assertTrue(menu.beside({"track": "SLICDICE", "menue": on}))
        self.assertFalse(menu.beside({"track": "SLICDICE"}))
        self.assertFalse(menu.beside({"track": "BONUS1", "menue": on}))        # no lap and no time trial there


class Outline(unittest.TestCase):
    def test_outline(self):
        r = road.read(road.oval())
        for count in 45, 9, 120:
            data = menu.outline(r, count)
            spots = list(struct.iter_unpack("<4h", data))
            self.assertEqual((len(spots), len(set(spots)), spots[-3:]), (count, count - 3, spots[:3]))
            self.assertEqual({s[3] for s in spots}, {0})
            far = max((x * x + y * y) ** .5 for x, y, _, _ in spots)
            self.assertTrue(8000 <= far <= 8150, far)
            for k in range(3):
                self.assertLessEqual(abs(max(s[k] for s in spots) + min(s[k] for s in spots)), 2)

    def test_heights_keep_their_scale(self):
        s = road.oval()
        for i, p in enumerate(s["punkte"]):
            p["z"] = -300 * (i % 2)
        spots = list(struct.iter_unpack("<4h", menu.outline(road.Road(
            [(p["x"], p["y"], p["z"], 1200) for p in s["punkte"]], {"hoehe": 0, "links": False, "rechts": False}), 60)))
        high = max(p[2] for p in spots) - min(p[2] for p in spots)
        self.assertTrue(0 < high < 2000, high)


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = os.path.join(tmp.name, "Mein Hügel")
        os.makedirs(self.folder)
        png.write(os.path.join(self.folder, "menue.png"), 4, 2, [[(200, 10, 10, 255)] * 4] * 2)
        self.mng = mng(room=1800)

    def entry(self, j, name=None):
        return menu.entry(self.folder, j, menu.read(exe(), self.mng, "RATMAZE1"), self.mng, 100000, name)

    def name(self, entry):
        return entry.patches[0][2].split(b"\0")[0].decode()

    def test_new_track_gets_everything(self):
        got, hints = self.entry({"strasse": road.oval()})
        p = menu.read(exe(), self.mng, "RATMAZE1")
        self.assertEqual((self.name(got), hints, len(got.patches)), ("MEIN HUEGEL", [], 1))     # as long as the old one
        shape, shown = got.overlays
        self.assertEqual(shape[:2], ("assets/umriss.bin", 100000 + p.outline_at))
        self.assertEqual(shown[:2], ("assets/bild.bin", 100000 + p.picture_at))
        self.assertEqual((len(shape[3]), len(shown[3])), (8 * p.points, p.picture_room))
        for _, at, old, new in got.overlays:
            self.assertEqual((old, len(old)), (self.mng[at - 100000:][:len(old)], len(new)))
        self.assertNotEqual(mdec.decode(shown[3])[32][64], portrait.BLUE)

    def test_original_gets_what_it_names(self):
        self.assertEqual(self.entry({"track": "RATMAZE1"}, "Mein Paket"), (None, []))
        self.assertEqual(self.entry({"menue": {}}, "Mein Paket"), (None, []))
        got, _ = self.entry({"menue": {"name": "Berg"}}, "Mein Paket")
        self.assertEqual((self.name(got), got.overlays), ("BERG", []))
        got, _ = self.entry({"menue": {"bild": "menue.png"}}, "Mein Paket")
        self.assertEqual((got.patches, [o[0] for o in got.overlays]), ([], ["assets/bild.bin"]))
        r, g, b = mdec.decode(got.overlays[0][3])[32][64]
        self.assertTrue(r > 190 and g < 25 and b < 25)

    def test_circuit_changed_in_the_editor(self):
        """It has a name of its own there, which the page shows as that of the game."""
        with open(os.path.join(self.folder, "editor.json"), "w") as f:
            f.write("{}")
        got, _ = self.entry({}, "Wiesentisch")
        self.assertEqual((self.name(got), got.overlays), ("WIESENTISCH", []))       # the picture stays
        self.assertTrue(menu.own({}, self.folder))
        os.remove(os.path.join(self.folder, "editor.json"))
        self.assertFalse(menu.own({}, self.folder))

    def test_name_from_menue_then_option_then_folder(self):
        new = {"strasse": road.oval()}
        self.assertEqual(self.name(self.entry(dict(new, menue={"name": "Eins"}), "Zwei")[0]), "EINS")
        self.assertEqual(self.name(self.entry(dict(new, menue={"name": None}), "Zwei")[0]), "ZWEI")
        self.assertEqual(self.name(self.entry(new, "😀")[0]), "MEIN HUEGEL")
        self.assertEqual(menu.choose(None, places(), "😀", ""), ("NEUE STRECKE", []))

    def test_long_name_of_the_package_is_cut_with_hint(self):
        got, hints = self.entry({"strasse": road.oval()}, "Der lange Weg nach Hause")
        self.assertEqual(self.name(got), "DER LANGE WEG")
        self.assertIn("„DER LANGE WEG“", hints[0])

    def test_refused(self):
        for menue, text in (({"name": "Der lange Weg nach Hause"}, "zu lang"), ({"name": "😀"}, "leer"), ({"name": ""}, "leer"),
                            ({"bild": "fehlt.png"}, "fehlt.png"), (5, "menue"), ({"name": 5}, "name"), ({"bild": ""}, "bild"),
                            ({"bild": "../x.png"}, "bild"), ({"bild": "a\\b.png"}, "bild"), ({"bild": ["x"]}, "bild")):
            with self.assertRaises(menu.MenuError, msg=menue) as e:
                self.entry({"strasse": road.oval(), "menue": menue})
            self.assertIn(text, str(e.exception))


if __name__ == "__main__":
    unittest.main()
