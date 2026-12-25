import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import stand  # noqa: E402


def face(x0, y0, x1, y1, z0, z1=None):
    """Seen from above, as Blender exports it; z0 at y0, z1 at y1."""
    z1 = z0 if z1 is None else z1
    return {"v": [[x0, y0, z0], [x0, y1, z1], [x1, y1, z1], [x1, y0, z0]]}


def entry(name, *faces, **kw):
    return dict({"name": name, "faces": list(faces)}, **kw)


def block(x0, y0, x1, y1, boden="deck"):
    return {"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "boden": boden}


OTHER = entry("davor", face(5000, 0, 5500, 500, -50), face(5000, 500, 5500, 900, -50))
WALL = {"v": [[0, 0, 0], [0, 0, -400], [1000, 0, -400], [1000, 0, 0]]}


class OnFloorTest(unittest.TestCase):
    def on(self, b, *entries):
        on, problem = stand.on_floor(b, list(entries))
        self.assertIsNone(problem)
        return on

    def problem(self, b, *entries):
        on, problem = stand.on_floor(b, list(entries))
        self.assertIsNone(on)
        return problem

    def test_flat(self):
        on = self.on(block(100, 100, 400, 300), OTHER, entry("deck", WALL, face(0, 0, 1000, 1000, -400)))
        self.assertEqual((on.name, on.faces, on.plane, on.low, on.high), ("deck", [2], (0, 0, -400), -400, -400))
        self.assertEqual(on.at(-9000, 70), -400)

    def test_ramp(self):
        deck = entry("deck", face(0, 0, 1000, 1200, 0, -600))
        on = self.on(block(100, 300, 400, 600), deck)
        self.assertEqual((on.low, on.high, on.low - on.high), (-150, -300, 150))
        self.assertEqual((on.at(0, 300), on.at(0, 301), on.at(0, 302)), (-150, -151, -151))      # rounded down

    def test_two_faces_one_plane(self):
        deck = entry("deck", face(0, 0, 1000, 500, 0, -250), face(0, 500, 1000, 1200, -250, -600),
                     face(0, 1200, 1000, 1500, -600, -750))
        on = self.on(block(100, 300, 400, 600), OTHER, deck)
        self.assertEqual((on.faces, on.low, on.high), ([2, 3], -150, -300))

    def test_rounded_corners_are_one_plane(self):
        # -1000 over 1700 in three parts, their corners rounded
        deck = entry("deck", face(0, 0, 1000, 567, 0, -334), face(0, 567, 1000, 1133, -334, -666),
                     face(0, 1133, 1000, 1700, -666, -1000))
        self.assertEqual(self.on(block(0, 0, 1000, 1700), deck).faces, [0, 1, 2])

    def test_whole_face_and_edge_beside_a_bend(self):
        # up to the edges and to the bend: the face behind it is only touched
        deck = entry("deck", face(0, 0, 1000, 1200, 0, -600), face(0, 1200, 1000, 2000, -600))
        self.assertEqual(self.on(block(0, 0, 1000, 1200), deck).faces, [0])
        self.assertEqual(self.on(block(0, 1200, 1000, 2000), deck).faces, [1])

    def test_concave_outline_around_a_hole(self):
        deck = entry("deck", face(0, 0, 1000, 500, -400), face(0, 500, 500, 1000, -400))
        ell = {"polygon": [[0, 0], [1000, 0], [1000, 500], [500, 500], [500, 1000], [0, 1000]], "boden": "deck"}
        self.assertEqual(self.on(ell, deck).faces, [0, 1])
        self.assertIn("liegt nicht ganz auf deck", self.problem(block(0, 0, 1000, 1000), deck))

    def test_unknown_name(self):
        for boden in ("Deck", "1", 1, "davor "):
            self.assertEqual(self.problem(block(100, 100, 400, 300, boden), OTHER),
                             "Den Boden %s gibt es nicht." % boden)
        self.assertEqual(stand.on_floor(block(0, 0, 9, 9), None), (None, "Den Boden deck gibt es nicht."))

    def test_number_of_an_unnamed_entry_is_no_name(self):
        nameless = {"faces": [face(0, 0, 1000, 1000, -400)]}
        self.assertEqual(self.problem(block(100, 100, 400, 300, "1"), nameless), "Den Boden 1 gibt es nicht.")
        named = entry("1", face(0, 0, 1000, 1000, -90))
        self.assertEqual(self.on(block(100, 100, 400, 300, "1"), nameless, named).faces, [1])

    def test_name_twice(self):
        self.assertEqual(self.problem(block(100, 100, 400, 300), entry("deck", face(0, 0, 1000, 1000, -400)),
                                      entry("deck", face(2000, 0, 3000, 1000, -400))),
                         "Der Name deck kommt mehrmals vor; Boden umbenennen.")

    def test_not_wholly_on_it(self):
        text = "liegt nicht ganz auf deck; verschieben oder kleiner machen."
        one = entry("deck", face(0, 0, 1000, 500, -400))
        self.assertEqual(self.problem(block(100, 100, 400, 501), one), text)
        self.assertEqual(self.problem(block(100, 2100, 400, 2500), one), text)
        # all four corners on it, a gap of 1 between the faces
        gap = entry("deck", face(0, 0, 1000, 500, -400), face(0, 501, 1000, 1000, -400))
        self.assertEqual(self.problem(block(100, 100, 400, 900), gap), text)

    def test_bend(self):
        deck = entry("deck", face(0, 0, 1000, 1200, 0, -600), face(0, 1200, 1000, 2000, -600))
        self.assertEqual(self.problem(block(100, 1000, 400, 1400), deck),
                         "liegt über einem Knick von deck; dort teilen.")
        step = entry("deck", face(0, 0, 1000, 500, -400), face(0, 500, 1000, 1000, -403))
        self.assertIn("Knick", self.problem(block(100, 100, 400, 900), step))
        step["faces"][1] = face(0, 500, 1000, 1000, -401)
        self.assertEqual(self.on(block(100, 100, 400, 900), step).low, -400)


if __name__ == "__main__":
    unittest.main()
