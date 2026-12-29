"""A circuit of the game as data for the editor (umbau.py)."""
import copy
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
from mmtrack import blocks, gt, objects, project, stand, trackdir, umbau  # noqa: E402
from test_schmuck import entry  # noqa: E402
from test_stand import flat, ground  # noqa: E402

LAP = [(1000, 1000, -300, 1), (5000, 1000, -300, 2), (5000, 3000, -300, 3), (1000, 3000, -300, 0)]
PICTURE = {"file": "textures/eigene/a.png", "size": [64, 64]}
CAMERA = synth.chunk(5, 1, bytes.fromhex("9909660e00020000"))


def circuit(payload=None, lap=LAP):
    return synth.make_gt([CAMERA, synth.start_chunk(1000, 1000, -300)], geo=payload or ground([flat(-300)]), nodes=lap)


def exported(orig, **more):
    with tempfile.TemporaryDirectory() as d:
        trackdir.export(gt.read(orig), "SLICDICE", "ab" * 32, d)
        return dict(trackdir.read_json(d), **more)


def through_json(x):
    return json.loads(json.dumps(x))


def box(x, y, **more):
    return dict({"mitte": [x / 1000, -y / 1000], "drehung": 0.0, "breite": 300, "laenge": 300, "form": None, "hoehe": 300,
                 "stil": None, "unten": None, "eintrag": None}, **more)


def old(x, y, **more):
    return dict({"polygon": [[x, y], [x + 300, y], [x + 300, y + 300], [x, y + 300]], "height": 300, "visible": False}, **more)


class UmbauTest(unittest.TestCase):
    def opened(self, orig, j=None, side=None, **more):
        p = project.opened(j or exported(orig, **more), side, lambda track: orig)
        self.assertIsInstance(p, umbau.Umbau)
        self.assertEqual(p.notes, [])
        return p

    def again(self, orig, p, state):
        return self.opened(orig, *through_json(p.result(state)))

    def with_things(self, p, *boxes, **more):
        return dict(through_json(p.state()), hindernisse=[dict(b, stil="bild:a") for b in boxes], bilder={"a": PICTURE}, **more)

    def test_nothing_changed_nothing_written(self):
        orig = circuit()
        j = exported(orig)
        p = self.opened(orig, copy.deepcopy(j))
        s = p.state()
        self.assertEqual((s["art"], s["stuetzen"], s["einstellungen"]),
                         ("umbau", [], {"linie": "auto", "menuname": None, "menubild": None, "zusaetzlich": False}))
        self.assertEqual(p.result(s)[0], j)
        self.assertFalse(p.changed(s))
        shown = p.shape(s)
        self.assertTrue(shown["gueltig"], shown["fehler"])
        self.assertEqual((shown["art"], len(shown["linie"]), shown["start"]["ort"][:2]), ("umbau", 4, [1.0, -1.0]))
        for key in "mitte", "links", "rechts", "waende", "kreuzungen", "stuetzen":
            self.assertEqual(shown[key], [])

    def test_the_page_shows_where_it_will_stand(self):
        for payload, x, z in ((ground([flat(-300)]), 3000, -300), (ground([flat(-300)], planes=[-2000]), 3000, -300),
                              (ground([flat(-300, z1=-1500)]), 3000, -900), (ground(endless=-300), 5000, -300)):
            orig = circuit(payload, [(a, b, round(-300 - (a if payload == ground([flat(-300, z1=-1500)]) else 0) / 5), n) for a, b, _, n in LAP])
            p = self.opened(orig)
            state = self.with_things(p, box(x, 1000))
            shown = p.shape(state)
            self.assertEqual(shown["fehler"], [])
            j = p.result(state)[0]
            errors = []
            built = objects.read(blocks.apply(gt.read(orig).chunk(0, 0).payload, [dict(b, visible=False) for b in j["blocks"]], errors))[-1].bbox
            self.assertEqual(errors, [])
            body, = shown["hindernisse"]
            self.assertAlmostEqual(-1000 * body["unten"], built[5], delta=1)
            self.assertAlmostEqual(-1000 * body["oben"], built[2], delta=1)
            self.assertAlmostEqual(built[5], z, delta=40)
            self.assertEqual(j["linie"], "auto")
            self.assertFalse(self.again(orig, p, state).changed(self.again(orig, p, state).state()))

    def test_the_choice_of_two_floors_is_kept(self):
        payload = ground([flat(-300)], planes=[-2000, 3000])            # the third is only the floor of the room
        orig = circuit(payload, [(1000, 1000, -300, 1), (5000, 1000, -300, 2), (5000, 1200, -2000, 3), (1000, 1200, -2000, 0)])
        p = self.opened(orig)
        for unten, z, darunter in ((None, -300, True), (True, -300, True), (False, -2000, False)):
            state = self.with_things(p, box(3000, 1000, unten=unten))
            body, = p.shape(state)["hindernisse"]
            self.assertEqual((body["unten"], body["darunter"], body["ebenen"]), (-z / 1000, darunter, 2))
            q = self.again(orig, p, state)
            self.assertEqual(q.j["blocks"][0]["bodenhoehe"], z)
            self.assertNotIn("ebene", q.j["blocks"][0])
            body, = q.shape(q.state())["hindernisse"]
            self.assertEqual((body["unten"], body["darunter"]), (-z / 1000, darunter))
            moved = q.state()
            moved["hindernisse"][0]["mitte"][0] += .5
            self.assertEqual(q.result(moved)[0]["blocks"][0]["bodenhoehe"], z)
        fresh = box(3000, 1000)                                         # as the page sets one: it does not say which
        del fresh["unten"]
        body, = p.shape(self.with_things(p, fresh))["hindernisse"]
        self.assertEqual((body["unten"], body["darunter"]), (.3, True))
        one = self.opened(circuit(payload))
        self.assertEqual(one.shape(self.with_things(one, box(3000, 1000)))["hindernisse"][0]["ebenen"], 1)

    def test_what_blender_built_stays(self):
        orig = circuit(ground([flat(-300)], planes=[-300]))
        j = exported(orig, blocks=[old(3000, 900), old(4000, 900, boden="deck"), old(2000, 900)], befahrbar=[
            {"name": "deck", "faces": [{"v": [[3900, 800, -300], [4400, 800, -300], [4400, 1300, -300], [3900, 1300, -300]]}]}],
            start={"x": 1200, "y": 1000, "z": -300, "angle": 0.0}, fremdes=5)
        j["racing_line"][1]["x"] = 4800
        j["lists"][0]["polys"][0]["v"][0][2] += 1
        p = self.opened(orig, copy.deepcopy(j))
        state = through_json(p.state())
        self.assertEqual((state["einstellungen"]["linie"], len(state["hindernisse"])), ("eigen", 2))
        self.assertEqual(p.result(state)[0], j)
        self.assertEqual(len(p.foreign()), 2)
        self.assertEqual(p.shape(state)["linie"][1][0], 4.8)
        self.assertEqual(p.shape(state)["start"]["ort"][0], 1.2)
        state["hindernisse"][0]["mitte"][0] += .5
        got = p.result(state)[0]
        self.assertEqual({k: v for k, v in got.items() if k != "blocks"}, {k: v for k, v in j.items() if k != "blocks"})
        self.assertEqual(got["blocks"][1:], j["blocks"][1:])
        self.assertEqual((got["blocks"][0]["bodenhoehe"], min(got["blocks"][0]["polygon"])), (-300, [3500, 900]))
        state["hindernisse"][1]["hoehe"] = 100                      # not moved: it stands as it stood
        self.assertEqual(p.result(state)[0]["blocks"][2], dict(j["blocks"][2], height=100))

    def test_line(self):
        orig = circuit()
        p = self.opened(orig)
        state = self.with_things(p, box(3000, 1000))
        state["einstellungen"]["linie"] = "aus"
        self.assertNotIn("linie", p.result(state)[0])
        self.assertEqual(self.again(orig, p, state).state()["einstellungen"]["linie"], "aus")
        follow = p.follow(state, None)
        self.assertEqual((follow["umweg"], len(follow["linie"])), (False, 4))
        state["einstellungen"]["linie"] = "auto"
        self.assertEqual(p.follow(state, None)["umweg"], True)
        q = self.again(orig, p, state)
        self.assertEqual(q.state()["einstellungen"]["linie"], "auto")
        state = q.state()
        state["einstellungen"]["linie"] = "aus"
        self.assertNotIn("linie", q.result(state)[0])
        for wrong in ("eigen", "immer", None):
            with self.assertRaises(project.ProjectError):
                p.shape(dict(state, einstellungen=dict(state["einstellungen"], linie=wrong)))

    def test_what_is_wrong_is_said(self):
        p = self.opened(circuit(ground([flat(-300, x1=5200)])))
        got = p.shape(self.with_things(p, box(3000, 1000), box(5200, 2000), box(1000, 1000)))
        self.assertFalse(got["gueltig"])
        self.assertEqual([m["hindernisse"] for m in got["fehler"]], [[1], [2]])
        self.assertIn("liegt nicht ganz auf der Straße", got["fehler"][0]["text"])
        self.assertIn("Startplatz", got["fehler"][1]["text"])
        self.assertEqual([h["fehler"] for h in got["hindernisse"]], [False, True, True])

    def test_a_circuit_without_a_wall_to_copy(self):
        p = self.opened(circuit())
        state = self.with_things(p, box(3000, 1000))
        self.assertEqual(p.shape(state)["fehler"], [])
        for style in None, "farbe:112233", "0008_0000":
            state["hindernisse"][0]["stil"] = style
            got, = p.shape(state)["fehler"]
            self.assertRegex(got["text"], "^Hindernis 1: .*(Muster oder eigenes Bild|gibt es auf dieser Strecke nicht)")

    def test_an_old_one_deep_below_the_road(self):
        orig = circuit(ground([flat(-2000)], planes=[-300]), [(x, y, -2000, n) for x, y, _, n in LAP])
        p = self.opened(orig, blocks=[old(3000, 900)])
        state = p.state()
        self.assertEqual(p.shape(state)["hindernisse"][0]["unten"], .3)
        text, = [m for m in p.follow(state, None)["hinweise"] if "hindernisse" in m]
        self.assertEqual((text["text"], text["hindernisse"]), (umbau.DEEP % 1, [0]))
        state["hindernisse"][0]["mitte"][0] += .1
        self.assertEqual(p.shape(state)["hindernisse"][0]["unten"], 2)
        self.assertEqual([m for m in p.follow(state, None)["hinweise"] if "hindernisse" in m], [])

    def test_beside_the_originals(self):
        orig = circuit()
        p = self.opened(orig)
        state = through_json(p.state())
        state["einstellungen"]["zusaetzlich"] = True
        self.assertTrue(p.changed(state))
        self.assertEqual(p.result(state)[0]["menue"], {"zusaetzlich": True})
        q = self.again(orig, p, state)
        back = through_json(q.state())
        self.assertIs(back["einstellungen"]["zusaetzlich"], True)
        back["einstellungen"]["zusaetzlich"] = False
        self.assertNotIn("menue", q.result(back)[0])
        back["einstellungen"]["zusaetzlich"] = "ja"
        self.assertRaises(project.ProjectError, q.result, back)

    def test_decor_and_name(self):
        orig = circuit()
        p = self.opened(orig)
        state = dict(through_json(p.state()), deko=[entry("haus", mitte=(3.0, -1.9)), entry("kiste", mitte=(3.0, -1.0))])
        for e in state["deko"]:
            e["stile"] = dict.fromkeys(e["stile"], "farbe:112233")
        state["einstellungen"]["menuname"] = "NEU"
        shown = p.shape(state)
        self.assertEqual((shown["fehler"], shown["deko"][0]["ort"]), ([], [3.0, -1.9, .3]))
        j = p.result(state)[0]
        self.assertEqual(([d["name"] for d in j["decor"]], j["menue"]), (["haus_1", "kiste_1"], {"name": "NEU"}))
        q = self.again(orig, p, state)
        self.assertFalse(q.changed(q.state()))
        self.assertEqual([e["art"] for e in q.state()["deko"]], ["haus", "kiste"])
        self.assertTrue(any("ragt in die Fahrbahn" in m["text"] and m["deko"] == [1] for m in p.follow(state, None)["hinweise"]))
        self.assertIn("haus", str(dict(p.message("Deko haus_1 ist zu nah (3000, 1000)", state), art=0)).lower())

    def test_exchange(self):
        import test_trackdir
        maker = test_trackdir.ExchangeTest()
        orig, name = maker.track(), maker.NAME
        p = self.opened(orig)
        state = dict(through_json(p.state()), tausch={name: "bild:a"}, bilder={"a": PICTURE})
        self.assertEqual(p.shape(state)["fehler"], [])
        j = p.result(state)[0]
        self.assertEqual((j["tausch"], j["images"]), ({name: "bild:a"}, {"a": PICTURE}))
        q = self.again(orig, p, state)
        self.assertEqual(q.state()["tausch"], {name: "bild:a"})
        self.assertNotIn("tausch", q.result(dict(q.state(), tausch={}))[0])
        for wrong in ({"0000_0000": "bild:a"}, {name: "bild:b"}):
            self.assertIn("Textur", p.shape(dict(state, tausch=wrong))["fehler"][0]["text"])
        for wrong in ([], {name: "farbe:112233"}, {name: 5}):
            with self.assertRaises(project.ProjectError):
                p.shape(dict(state, tausch=wrong))

    def test_without_the_disc(self):
        orig = circuit()
        p = project.opened(exported(orig), None, lambda track: None)
        self.assertEqual(p.notes, [umbau.NO_DISC])
        state = self.with_things(p, box(3000, 1000))
        self.assertEqual(p.shape(state)["hindernisse"][0]["unten"], .3)
        self.assertEqual(p.result(state)[0]["blocks"][0]["bodenhoehe"], -300)
        p.follow(state, None)

    def test_files_that_cannot_be_opened(self):
        for j in ({"track": 5}, {}, {"track": "../X"}):
            with self.assertRaises(project.ProjectError):
                project.opened(j, None)
        got = project.opened({"format": 1, "track": "DIY", "lists": []}, None)         # as good as it goes
        got.shape(got.state()), got.follow(got.state(), None)


if __name__ == "__main__":
    unittest.main()
