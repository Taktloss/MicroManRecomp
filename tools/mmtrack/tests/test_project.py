"""A new track as data for the editor."""
import copy
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import course, curve, project, road  # noqa: E402

STOCK = b"".join(course.ITEM.pack(0, 0, 0, art) for art in (3, 7))


def track(strasse, **more):
    return dict({"format": 1, "track": "RATMAZE1", "disc_sha256": "ab" * 32, "lists": [], "floors": [], "textures": {},
                 "blocks": [], "decor": [], "strasse": strasse}, **more)


def doubled(strasse):
    """With a cross-section in the middle of every piece: on straights the curve leaves them out."""
    ps = strasse["punkte"]
    out = []
    for a, b in zip(ps, ps[1:] + ps[:1]):
        out += [a, {k: (a[k] + b[k]) // 2 for k in a}]
    return dict(strasse, punkte=out)


def through_json(x):
    return json.loads(json.dumps(x))


def anchors(places, radius=1.0):
    """A state's points at places [(x, y)] in units of the game, all automatic."""
    return [{"ort": [x / 1000, -y / 1000, 4.0], "links": [0, 0, 0], "rechts": [0, 0, 0], "radius": radius,
             "art": ["AUTO", "AUTO"]} for x, y in places]


EIGHT = [(8000, 8000), (24000, 20000), (24000, 8000), (8000, 20000)]


class ProjectTest(unittest.TestCase):
    def opened(self, strasse=None, side=None, **more):
        return project.Project(track(strasse or road.oval(), **more), side)

    def test_name_and_picture_of_the_track_selection(self):
        p = self.opened()
        state = through_json(p.state())
        self.assertEqual([state["einstellungen"][k] for k in ("menuname", "menubild")], [None, None])
        self.assertNotIn("menue", p.result(state)[0])
        state["einstellungen"].update(menuname="Übung", menubild="menue.png")
        self.assertTrue(p.changed(state))
        self.assertEqual(p.result(state)[0]["menue"], {"name": "Übung", "bild": "menue.png"})
        for menue in ({}, {"name": None}, {"name": "", "mehr": 1}, {"bild": "a.png", "mehr": 1}):
            p = self.opened(menue=menue)
            self.assertEqual(p.result(through_json(p.state()))[0]["menue"], menue)
        state = through_json(p.state())
        state["einstellungen"].update(menubild=None)
        self.assertEqual(p.result(state)[0]["menue"], {"mehr": 1})
        for menue in 5, {"name": 5}, {"bild": "../a.png"}:
            with self.assertRaises(project.ProjectError):
                self.opened(menue=menue)
        for bad in {"menuname": 5}, {"menuname": "x" * 201}, {"menubild": "a/b.png"}, {"menubild": 5}:
            state = through_json(p.state())
            state["einstellungen"].update(bad)
            with self.assertRaises(project.ProjectError, msg=bad):
                p.result(state)

    def test_state_from_before_there_was_a_name(self):
        p = self.opened()
        state = through_json(p.state())
        for k in "menuname", "menubild":
            del state["einstellungen"][k]
        self.assertFalse(p.changed(state))

    def moved(self, p, n=2, by=1.5):
        state = through_json(p.state())
        state["stuetzen"][n]["ort"][0] += by
        state["stuetzen"] = through_json(p.shape(state)["stuetzen"])
        return state

    def test_untouched_state_changes_nothing(self):
        for s in (road.oval(), doubled(road.oval())):
            j = track(s)
            p = project.Project(copy.deepcopy(j), None)
            self.assertEqual(p.result(through_json(p.state()))[0], j)
            self.assertFalse(p.changed(through_json(p.state())))
            self.assertEqual(p.notes, [])

    def test_points_stay_where_the_user_put_them(self):
        p = self.opened()
        state = self.moved(p)
        self.assertTrue(p.changed(state))
        j, side = through_json(p.result(state))
        self.assertNotEqual(j["strasse"]["punkte"], road.oval()["punkte"])
        again = project.Project(copy.deepcopy(j), side)
        self.assertEqual(again.state(), state)
        self.assertEqual(through_json(again.result(again.state())), [j, side])
        self.assertEqual(again.notes, [])
        # the same points give the same cross-sections after every opening
        there = self.moved(again, 0)
        back = through_json(there)
        back["stuetzen"] = state["stuetzen"]
        third = project.Project(*through_json(again.result(there)))
        self.assertEqual(third.result(back)[0]["strasse"]["punkte"], j["strasse"]["punkte"])

    def test_blender_changed_the_road(self):
        p = self.opened()
        p.name, p.mod_id = "Mein Oval", "mmtrack.meinoval"
        j, side = through_json(p.result(self.moved(p)))
        self.assertEqual((side["name"], side["mod_id"]), ("Mein Oval", "mmtrack.meinoval"))
        j["strasse"]["punkte"][3]["z"] -= 40
        again = project.Project(j, side)
        self.assertEqual(len(again.notes), 1)
        self.assertEqual((again.name, again.mod_id), ("Mein Oval", "mmtrack.meinoval"))
        self.assertEqual(again.result(again.state())[0], j)
        self.assertEqual(again.state()["stuetzen"], project.Project(j, None).state()["stuetzen"])

    def test_broken_side_file(self):
        p = self.opened()
        j, side = through_json(p.result(self.moved(p)))
        sound = project.Project(j, None).state()
        bad = [{}, [], 5, {"format": 9}, dict(side, stuetzen=5), dict(side, stuetzen=side["stuetzen"][:2]),
               dict(side, breite="x"), dict(side, herkunft=None), dict(side, herkunft={"punkte": [1]})]
        for change in ({"radius": None}, {"ort": [1, 2]}, {"art": ["AUTO"]}, {"art": ["X", "AUTO"]}):
            bad.append(dict(side, stuetzen=[dict(side["stuetzen"][0], **change)] + side["stuetzen"][1:]))
        for one in bad:
            got = project.Project(j, one)
            self.assertEqual(len(got.notes), 1, one)
            self.assertEqual(got.state(), sound)

    def test_only_colours(self):
        p = self.opened(doubled(road.oval()))
        state = p.state()
        state["einstellungen"].update(boden=["farbe:00FF00", "farbe:102030"], zielzeit=1500, hoehe=300)
        j = p.result(state)[0]
        self.assertEqual(j["strasse"]["punkte"], doubled(road.oval())["punkte"])
        self.assertEqual(j["strasse"]["aussehen"], {"boden": ["farbe:00ff00", "farbe:102030"],
                                                    "wand": road.oval()["aussehen"]["wand"]})
        self.assertEqual((j["strasse"]["zielzeit"], j["strasse"]["wand"]["hoehe"]), (1500, 300))
        state["einstellungen"]["zielzeit"] = None
        self.assertNotIn("zielzeit", p.result(state)[0]["strasse"])

    def test_usual_width(self):
        p = self.opened()
        state = p.state()
        state["einstellungen"]["breite"] = 1000
        self.assertEqual({q["breite"] for q in p.result(state)[0]["strasse"]["punkte"]}, {1000})

    def test_unknown_fields_stay(self):
        s = dict(road.oval(), eigenes=[1, 2])
        p = self.opened(s, neues={"a": 1})
        j = p.result(self.moved(p))[0]
        self.assertEqual((j["neues"], j["strasse"]["eigenes"]), ({"a": 1}, [1, 2]))

    LINE = [{"id": i, "x": x, "y": y, "z": -4194} for i, (x, y) in enumerate(
        [(11000, 24600), (15700, 23000), (15759, 21197), (11000, 19400), (5213, 21197), (5583, 23528)])]

    def test_line_by_hand(self):
        begin = {"x": 10086, "y": 24600, "z": -4194, "angle": 0}
        p = self.opened(racing_line=self.LINE, start=begin)
        state = self.moved(p)
        self.assertEqual(state["einstellungen"]["linie"], "eigen")
        j = p.result(state)[0]
        self.assertEqual((j["racing_line"], j["start"]), (self.LINE, begin))
        got = p.follow(p.state(), STOCK)
        self.assertEqual(got["linie"][0], [11.0, -24.6, 4.194])
        self.assertEqual(got["start"], {"ort": [10.086, -24.6, 4.194], "richtung": [1.0, 0.0]})
        state["einstellungen"]["linie"] = "auto"
        j = p.result(state)[0]
        self.assertFalse({"racing_line", "start"} & set(j))

    def test_line_beside_the_road(self):
        off = [dict(self.LINE[0], y=22000)] + self.LINE[1:]
        p = self.opened(racing_line=off)
        hints = p.follow(p.state(), None)["hinweise"]
        self.assertEqual([m["orte"] for m in hints], [[[11.0, -22.0]]])
        self.assertEqual(self.opened(racing_line=[{"x": 1}]).follow(p.state(), None)["linie"], [])

    def test_automatic_line_and_start(self):
        p = self.opened()
        got = p.follow(p.state(), STOCK)
        first = course.line(road.read(road.oval()))[0]
        self.assertEqual(got["linie"][0], list(curve.to_view((first.x, first.y, first.z))))
        self.assertEqual(got["hinweise"], [])
        self.assertEqual(got["start"], p.shape(p.state())["start"])

    def test_items(self):
        p = self.opened()
        state = p.state()
        self.assertEqual(state["einstellungen"]["teile"], "auto")
        self.assertEqual(len(p.follow(state, STOCK)["teile"]), course.ITEMS)
        self.assertEqual(p.follow(state, None)["teile"], [])
        state["einstellungen"]["teile"] = "aus"
        self.assertEqual(p.result(state)[0]["strasse"]["teile"], [])
        self.assertEqual(p.follow(state, STOCK)["teile"], [])
        own = [{"x": 11000, "y": 24500, "z": -4194, "art": 3}]
        p = self.opened(dict(road.oval(), teile=own))
        state = p.state()
        self.assertEqual(state["einstellungen"]["teile"], "eigen")
        self.assertEqual(p.follow(state, STOCK)["teile"], [[11.0, -24.5, 4.194]])
        self.assertEqual(p.result(self.moved(p))[0]["strasse"]["teile"], own)
        state["einstellungen"]["teile"] = "auto"
        self.assertNotIn("teile", p.result(state)[0]["strasse"])

    def test_undo_after_saving_brings_back_what_was_made_by_hand(self):
        own = [{"x": 11000, "y": 24500, "z": -4194, "art": 3}]
        begin = {"x": 10086, "y": 24600, "z": -4194, "angle": 0}
        old = self.opened(dict(road.oval(), teile=own), racing_line=self.LINE, start=begin)
        before = old.state()
        state = through_json(before)
        state["einstellungen"].update(linie="auto", teile="aus")
        saved = project.Project(*through_json(old.result(state)))
        with self.assertRaises(project.ProjectError):           # never automatic without a word
            saved.result(before)
        saved.remember(old.by_hand)
        self.assertEqual(saved.state()["einstellungen"]["linie"], "auto")
        self.assertEqual(saved.shape(before)["start"], old.shape(before)["start"])
        j = saved.result(before)[0]
        self.assertEqual((j["racing_line"], j["start"], j["strasse"]["teile"]), (self.LINE, begin, own))
        other = self.opened(racing_line=self.LINE[1:])          # what the file has counts
        other.remember(old.by_hand)
        j = other.result(other.state())[0]
        self.assertEqual((j["racing_line"], "start" in j), (self.LINE[1:], False))

    def test_foreign_mod_id(self):
        for bad in ("../../x", "/tmp/x", "a/b", "a\\b", "..", "", "A", 5):
            self.assertIsNone(self.opened(side={"format": 1, "mod_id": bad}).mod_id, bad)
        self.assertEqual(self.opened(side={"format": 1, "mod_id": "von.mir-2"}).mod_id, "von.mir-2")

    # ---- the shape

    def test_shape(self):
        p = self.opened()
        got = p.shape(p.state())
        self.assertTrue(got["gueltig"])
        self.assertEqual(got["fehler"], [])
        self.assertEqual({len(got[k]) for k in ("mitte", "links", "rechts", "stuetze", "breiten")}, {34})
        self.assertEqual(len(got["waende"]), 68)
        self.assertEqual(got["laenge"], int(road.read(road.oval()).length))
        self.assertEqual(got["stuetze"][0], 0)
        self.assertEqual(got["stuetze"], sorted(got["stuetze"]))
        self.assertEqual(got["start"]["richtung"], [1.0, 0.0])
        for i, k in enumerate(got["stuetze"]):          # every anchor lies on the cross-section where its piece begins
            if not i or got["stuetze"][i - 1] != k:
                self.assertLess(math.dist(got["mitte"][i], got["stuetzen"][k]["ort"]), 0.002)
        json.dumps(got)

    def test_figure_of_eight(self):
        p = self.opened()
        state = dict(p.state(), stuetzen=anchors(EIGHT))
        got = p.shape(state)
        self.assertFalse(got["gueltig"])
        near = [m for m in got["fehler"] if len(m["stuetzen"]) == 2]
        self.assertTrue(near)
        self.assertEqual(len(near[0]["orte"]), 2)
        self.assertGreater(len(got["mitte"]), 20)
        # saved all the same, and opened again as it was
        state["stuetzen"] = got["stuetzen"]
        again = project.Project(*through_json(p.result(state)))
        self.assertEqual(again.state(), through_json(state))

    def test_anchor_on_anchor(self):
        p = self.opened()
        state = p.state()
        state["stuetzen"][1] = dict(state["stuetzen"][0])
        self.assertTrue(p.shape(state)["mitte"])
        everywhere = dict(state, stuetzen=anchors([(9000, 9000)] * 4))
        got = p.shape(everywhere)
        self.assertEqual((len(got["mitte"]), got["gueltig"], got["links"]), (1, False, []))
        self.assertTrue(got["fehler"])
        project.Project(*through_json(p.result(everywhere)))

    def test_far_outside(self):
        """Dragged off the map: messages, and it can be saved and opened."""
        p = self.opened()
        state = self.moved(p, 2, 60)
        got = p.shape(state)
        self.assertFalse(got["gueltig"])
        self.assertTrue(got["fehler"])
        self.assertFalse(any("{" in m["text"] for m in got["fehler"]))
        again = project.Project(*through_json(p.result(state)))
        self.assertEqual(again.state(), state)

    def test_messages_name_anchors(self):
        p = self.opened()
        state = p.state()
        state["stuetzen"][2]["radius"] = 0.3                    # 240 wide
        got = p.shape(state)
        self.assertEqual([m["stuetzen"] for m in got["fehler"] if "240" in m["text"]], [[2]])
        text = next(m["text"] for m in got["fehler"] if "240" in m["text"])
        self.assertTrue(text.startswith("Punkt 3: "), text)
        x, y = got["fehler"][0]["orte"][0]
        self.assertTrue(5 < x < 16 and -25 < y < -19)

    def test_steep_between_one_anchor(self):
        p = self.opened()
        state = p.state()
        state["stuetzen"][3]["ort"][2] += 6
        texts = [m["text"] for m in p.shape(state)["fehler"]]
        self.assertTrue(any("zu steil" in t for t in texts))
        for t in texts:
            self.assertNotRegex(t, r"Punkt (\d+) und Punkt \1\b")
            self.assertNotRegex(t, r"bei \(")

    def test_message_of_the_build(self):
        p = self.opened()
        got = p.message("Der Start liegt bei (10886, 24600) neben der Straße.", p.state())
        self.assertEqual(got["text"], "Der Start liegt bei (10886, 24600) neben der Straße.")
        self.assertEqual(got["orte"], [[10.886, -24.6]])
        self.assertEqual(p.message("Fertig.", p.state()), {"text": "Fertig.", "orte": [], "stuetzen": []})

    # ---- what is refused

    def test_nan_and_nonsense_state(self):
        p = self.opened()
        good = p.state()
        bad = [None, 5, {}, dict(good, stuetzen=[]), dict(good, stuetzen=good["stuetzen"][:2]),
               dict(good, stuetzen=[5] * 4), dict(good, einstellungen=None)]
        for value in (math.nan, math.inf, "1", None, True, 1e9):
            for key in ("ort", "links"):
                s = copy.deepcopy(good)
                s["stuetzen"][1][key][1] = value
                bad.append(s)
            s = copy.deepcopy(good)
            s["stuetzen"][1]["radius"] = value
            bad.append(s)
        for key, value in (("breite", 1.5), ("breite", 0), ("breite", 10 ** 6), ("hoehe", "x"), ("links", 1),
                           ("hintergrund", None), ("boden", []), ("boden", [5]), ("wand", "farbe:000000"),
                           ("zielzeit", 0), ("zielzeit", 1.5), ("teile", "x"), ("linie", None)):
            s = copy.deepcopy(good)
            s["einstellungen"][key] = value
            bad.append(s)
        for s in bad:
            for ask in (p.shape, p.result, lambda s: p.follow(s, STOCK)):
                with self.assertRaises(project.ProjectError):
                    ask(s)

    def test_files_that_cannot_be_opened(self):
        with self.assertRaises(project.ProjectError) as e:
            project.Project({"format": 1, "track": "DIY", "lists": []}, None)
        self.assertIn("nur in Blender", e.exception.messages[0])
        few = dict(road.oval(), punkte=road.oval()["punkte"][:2])
        for j in (None, [], 5, track(5), track({}), track(few), track(dict(road.oval(), wand=5)),
                  track(dict(road.oval(), punkte=[5] * 9)), track(dict(road.oval(), teile=5)),
                  track(dict(road.oval(), aussehen=5)), dict(track(road.oval()), track="ANDERE")):
            with self.assertRaises(project.ProjectError):
                project.Project(j, None)

    def test_heights_and_cuts_are_those_of_the_road(self):
        hills = road.oval()
        for i, p in enumerate(hills["punkte"]):
            p["z"] -= 60 * (i % 3)
        for wall in ({"links": True, "rechts": True}, {"links": False, "rechts": True}):
            hills["wand"].update(wall)
            p = self.opened(hills)
            s, r = p.shape(through_json(p.state())), road.read(hills)
            z = [-p[2] / 1000 for p in r.points]
            self.assertEqual(s["hoehen"], [[z[i], z[(i + 1) % len(z)]] for i, _, _, _, _ in r.walls()])
            seen = r.seen_heights()
            self.assertEqual(s["wandhoehen"], [[seen[side][k] / 1000 for k in (i, (i + 1) % len(z))] for i, side, _, _, _ in r.walls()])
            n, rings = len(s["mitte"]), []
            self.assertEqual(len(s["teilung"]), n)
            for i, cut in enumerate(s["teilung"]):
                k = (i + 1) % n
                a, b, c, d = s["links"][i], s["links"][k], s["rechts"][k], s["rechts"][i]
                rings += {0: [[a, b, c, d]], 1: [[a, b, c], [a, c, d]], 2: [[a, b, d], [b, c, d]]}[cut]
            drawn = {**dict(zip(r.left, r.seen_left)), **dict(zip(r.right, r.seen_right))}
            self.assertEqual(rings, [[list(curve.to_view(drawn[q])) for q in ring] for _, ring in r.floors()])
            self.assertEqual(s["waende"], [[list(curve.to_view((*q, 0)))[:2] for q in ring]
                                           for _, _, ring, _, _ in r.seen_walls()])
            self.assertTrue(any(s["teilung"]))

    def test_no_road_no_heights(self):
        p = self.opened()
        s = p.shape(dict(p.state(), stuetzen=anchors([(9000, 9000)] * 4)))
        self.assertEqual((s["hoehen"], s["teilung"]), ([], []))

    def test_bodies_from_blender(self):
        face = {"v": [[1000, 2000, -500], [3000, 2000, -500], [3000, 4000, -500]]}
        x, y, z = road.read(road.oval()).at(0)
        on = [[x - 50, y - 50], [x + 50, y - 50], [x + 50, y + 50], [x - 50, y + 50]]
        beside = [[1000, 2000], [3000, 2000], [3000, 4000]]
        p = self.opened(blocks=[{"polygon": on, "height": 200}, {"polygon": beside}, {"polygon": on, "boden": "weg"}, 5,
                                {"polygon": beside, "boden": "steg", "height": 100}, {"polygon": on, "height": "x"}],
                        decor=[{"name": "a", "faces": [face, {}]}], befahrbar=[{"name": "steg", "faces": [{"v": face["v"][::-1]}]}])
        state = through_json(p.state())
        got = p.follow(state, STOCK)["koerper"]
        lowest = max(q["z"] for q in road.oval()["punkte"])
        heights = [(e["unten"], e["oben"]) for e in got[:5]]
        self.assertEqual(heights, [(-z / 1000, (200 - z) / 1000), (-lowest / 1000, (754 - lowest) / 1000),
                                   (-z / 1000, (754 - z) / 1000), (.5, .6), (-z / 1000, (754 - z) / 1000)])
        self.assertEqual(got[1]["ring"], [[1.0, -2.0], [3.0, -2.0], [3.0, -4.0]])
        flat = [[1.0, -2.0, .5], [3.0, -2.0, .5], [3.0, -4.0, .5]]
        self.assertEqual(got[5:], [{"flaeche": flat}, {"flaeche": flat[::-1]}])
        everywhere = dict(state, stuetzen=anchors([(9000, 9000)] * 4))
        self.assertEqual(len(p.follow(everywhere, STOCK)["koerper"]), 7)

    def test_bodies_on_slopes_are_as_high_as_built(self):
        """Their height counts from the highest ground below them, and they reach down to the lowest."""
        slope = {"v": [[0, 1000, -7500], [2000, 1000, -6500], [2000, 0, -6500], [0, 0, -7500]]}
        block = {"polygon": [[0, 100], [2000, 100], [2000, 600], [0, 600]], "height": 300, "boden": "b"}
        got = self.opened(blocks=[block], befahrbar=[{"name": "b", "faces": [slope]}])
        body = got.follow(through_json(got.state()), STOCK)["koerper"][0]
        self.assertEqual((body["unten"], body["oben"]), (6.5, 7.8))
        block["polygon"] = [[1000, 100], [2400, 100], [2400, 600], [1000, 600]]         # over the edge
        got = self.opened(blocks=[block], befahrbar=[{"name": "b", "faces": [slope]}])
        body = got.follow(through_json(got.state()), STOCK)["koerper"][0]
        self.assertEqual((body["unten"], body["oben"]), (6.5, 7.3))
        # a hill top under the middle of the obstacle, higher than all its corners
        hill = road.oval()
        ps = hill["punkte"]
        i = next(i for i, p in enumerate(ps[1:-1], 1) if ps[i - 1]["y"] == p["y"] == ps[i + 1]["y"])
        ps[i]["z"] -= 400
        x, y, z = (ps[i][k] for k in "xyz")
        ring = [[x - 300, y - 100], [x + 300, y - 100], [x + 300, y + 100], [x - 300, y + 100]]
        p = self.opened(hill, blocks=[{"polygon": ring, "height": 200}])
        body, r = p.follow(through_json(p.state()), STOCK)["koerper"][0], road.read(hill)
        self.assertAlmostEqual(body["oben"], (200 - z) / 1000, delta=.002)
        self.assertAlmostEqual(body["unten"], -max(r.height(*q) for q in ring) / 1000, delta=.002)

    def test_corners_with_more_numbers(self):
        face = {"v": [[0, 0, -500, 0], [2000, 0, -500, 0], [2000, 1000, -500, 0]]}
        p = self.opened(blocks=[{"polygon": [[900, 100], [1100, 100], [1100, 200]], "boden": "b"}],
                        befahrbar=[{"name": "b", "faces": [face]}])
        self.assertEqual(len(p.follow(through_json(p.state()), STOCK)["koerper"]), 2)

    def test_foreign_outlines(self):
        block = {"polygon": [[1000, 2000], [3000, 2000], [3000, 4000]]}
        face = {"v": [[1000, 2000, -5], [3000, 2000, -5], [3000, 4000, -5]]}
        p = self.opened(blocks=[block, 5], decor=[{"name": "a", "faces": [face, {}]}], befahrbar=[{"name": "b", "faces": [face]}])
        self.assertEqual(p.foreign(), [[[1.0, -2.0], [3.0, -2.0], [3.0, -4.0]]] * 3)


if __name__ == "__main__":
    unittest.main()
