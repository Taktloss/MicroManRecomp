"""A new track as data for the editor."""
import copy
import json
import math
import os
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
import test_base  # noqa: E402
from mmtrack import blocks, course, curve, project, road, schmuck, stand, start, trackdir  # noqa: E402
from test_schmuck import entry  # noqa: E402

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


PICTURE = {"file": "textures/eigene/mauer.png", "size": [64, 64]}
BLENDER = {"name": "turm", "faces": [{"v": [[9000, 21000, -4194], [9500, 21000, -4194], [9500, 21000, -5000]], "style": "bild:alt"}]}


class DecorTest(unittest.TestCase):
    """Parts of decor and own pictures in the state (part 23)."""

    def saved(self, p, state):
        """The project as it opens after saving the state."""
        return project.Project(*through_json(p.result(state)))

    def with_parts(self, *parts, **more):
        p = project.Project(track(road.oval(), **more), None)
        return p, dict(through_json(p.state()), deko=list(parts))

    def test_put_saved_opened(self):
        p, state = self.with_parts(entry("nadelbaum"), entry("haus", mitte=(12.0, -17.0), drehung=30.0, dach="flach"),
                                   entry("nadelbaum", mitte=(4.0, -26.0)), decor=[BLENDER])
        self.assertTrue(p.changed(state))
        j, side = through_json(p.result(state))
        self.assertEqual([d["name"] for d in j["decor"]], ["turm", "nadelbaum_1", "haus_1", "nadelbaum_2"])
        self.assertEqual(j["decor"][0], BLENDER)
        self.assertEqual(j["decor"][2]["faces"], through_json(schmuck.build(state["deko"][1], road.read(road.oval())).faces))
        q = self.saved(p, state)
        self.assertEqual([dict(e, eintrag=None) for e in q.state()["deko"]], state["deko"])
        self.assertFalse(q.changed(q.state()))
        self.assertEqual(through_json(q.result(q.state())), [j, side])
        self.assertEqual(len(q.foreign()), 1)
        self.assertEqual(len(p.foreign()), 1)

    def test_deleted_and_the_names_of_the_rest(self):
        p = self.saved(*self.with_parts(*(entry("kiste", mitte=(k, -20.0)) for k in (7.0, 8.0, 9.0)), decor=[BLENDER]))
        state = through_json(p.state())
        del state["deko"][0]
        state["deko"].append(entry("kiste", mitte=(12.0, -20.0)))
        j = p.result(state)[0]
        self.assertEqual([d["name"] for d in j["decor"]], ["turm", "kiste_1", "kiste_2", "kiste_3"])
        self.assertEqual([d["faces"][0]["v"][0][0] // 1000 for d in j["decor"][1:]], [11, 7, 8])
        self.assertEqual(p.result(dict(state, deko=[]))[0]["decor"], [BLENDER])
        # a state from before the last saving: the page's undo
        old = [entry("kiste", mitte=(k, -20.0)) for k in (7.0, 8.0)]
        self.assertEqual([d["name"] for d in p.result(dict(state, deko=old))[0]["decor"]], ["turm", "kiste_1", "kiste_2"])

    def test_changed_elsewhere_belongs_to_nobody_here(self):
        j, side = through_json((lambda p, s: p.result(s))(*self.with_parts(entry("kiste"), entry("busch"))))
        j["decor"][0]["faces"][0]["v"][0][0] += 1
        p = project.Project(j, side)
        self.assertEqual([e["art"] for e in p.state()["deko"]], ["busch"])
        self.assertEqual(len(p.foreign()), len(j["decor"][0]["faces"]))
        self.assertFalse(p.changed(p.state()))
        for broken in (3, [{}], [{"name": "busch_1"}], [dict(side["deko"][1], art="ufo")], [dict(side["deko"][1], name=[])]):
            self.assertEqual(project.Project(j, dict(side, deko=broken)).state()["deko"], [])
        twice = dict(j, decor=j["decor"] + j["decor"][1:])
        self.assertEqual(project.Project(twice, side).state()["deko"], [])

    def test_the_road_moves_and_the_part_goes_with_it(self):
        p = self.saved(*self.with_parts(entry("kiste"), entry("bogen", mitte=(12.0, -19.4))))
        j, side = through_json(p.result(p.state()))
        for q in j["strasse"]["punkte"]:                        # lower, and not by the editor
            q["z"] += 100
        q = project.Project(j, side)
        self.assertFalse(q.changed(q.state()))
        self.assertEqual(q.result(q.state())[0]["decor"], j["decor"])
        state = through_json(p.state())
        for a in state["stuetzen"]:
            for place in "ort", "links", "rechts":
                a[place][2] += 0.5
        self.assertAlmostEqual(p.shape(state)["deko"][0]["ort"][2], 4.694)
        got = p.result(state)[0]["decor"]
        for old, new in zip(p.j["decor"], got):
            self.assertEqual([[v[2] - 500 for v in f["v"]] for f in old["faces"]], [[v[2] for v in f["v"]] for f in new["faces"]])

    def test_pictures_go_along_when_they_are_used(self):
        p, state = self.with_parts(entry("kiste"), images={"alt": {"file": "alt.png", "size": [8, 8], "farben": 256}})
        self.assertEqual(state["bilder"], p.j["images"])
        state["bilder"]["mauer"] = PICTURE
        self.assertNotIn("mauer", p.result(state)[0]["images"])
        for change in (lambda s: s["einstellungen"].update(wand=["bild:mauer"]), lambda s: s["einstellungen"].update(boden=["bild:mauer"]),
                       lambda s: s["deko"][0]["stile"].update(oben="bild:mauer"),
                       lambda s: s["hindernisse"].append({"mitte": [12.0, -24.6], "drehung": 0.0, "breite": 200, "laenge": 200, "form": None,
                                                          "hoehe": 200, "stil": "bild:mauer", "unten": False, "eintrag": None})):
            used = copy.deepcopy(state)
            change(used)
            self.assertEqual(p.result(used)[0]["images"], dict(p.j["images"], mauer=PICTURE))
        p, state = self.with_parts()
        self.assertNotIn("images", p.result(state)[0])

    def test_two_looks_in_turn_whatever_they_are(self):
        for pair in ["farbe:112233", "bild:a"], ["0008_21a0", "farbe:445566"], ["bild:a", "bild:b"], ["bild:a"]:
            state = project.Project(track(road.oval()), None).state()
            state["einstellungen"].update(boden=pair, wand=pair)
            j, side = through_json(project.Project(track(road.oval()), None).result(state))
            self.assertEqual(j["strasse"]["aussehen"], {"boden": pair, "wand": pair})
            again = project.Project(j, side)
            self.assertEqual([again.state()["einstellungen"][k] for k in ("boden", "wand")], [pair, pair])
            self.assertFalse(again.changed(again.state()))

    def test_a_picture_that_is_not_there(self):
        p, state = self.with_parts(entry("busch"), entry("schild"))
        state["deko"][1]["stile"]["bild"] = "bild:weg"
        state["bilder"] = {"muster_busch": PICTURE}
        got = p.shape(state)
        self.assertFalse(got["gueltig"])
        self.assertEqual([(m["text"], m["deko"]) for m in got["fehler"]],
                         [("Schild 1: Das Bild „weg“ gibt es in dieser Strecke nicht; ein anderes wählen.", [1])])
        self.assertEqual([d["fehler"] for d in got["deko"]], [False, True])

    def test_a_backup_from_before(self):
        p = self.saved(*self.with_parts(entry("kiste")))
        old = {k: v for k, v in p.state().items() if k not in ("deko", "bilder")}
        self.assertFalse(p.changed(old))
        self.assertEqual(p.result(old), p.result(p.state()))

    def test_bad_states(self):
        p, state = self.with_parts()
        for bad in ({"deko": 3}, {"deko": [{}]}, {"bilder": []}, {"bilder": {"Ä": PICTURE}}, {"bilder": {"a": {}}},
                    *({"bilder": {"a": dict(PICTURE, file=f)}} for f in ("/etc/x.png", "../x.png", "a/../../x", "C:\\x", "\\\\pc\\x"))):
            with self.assertRaises(project.ProjectError, msg=bad):
                p.shape(dict(state, **bad))

    def test_too_many_faces(self):
        many = {"breite": 30000, "laenge": 30000}
        p, state = self.with_parts(*(entry("boden", many, (16.0, -16.0)) for _ in range(3)),
                                   images={"muster_gras": PICTURE})
        got = p.shape(state)
        self.assertFalse(got["gueltig"])
        self.assertIn("höchstens 2000", got["fehler"][0]["text"])

    def test_faces_of_the_page_and_messages(self):
        sign = entry("schild")
        sign["masse"]["breite"] = 1600                          # two pieces, each with its half of the picture
        p, state = self.with_parts(sign, entry("haus", mitte=(33.0, -16.0)), images={"muster_karo": {"file": "k.png", "size": [128, 32]}, "muster_ziegel": PICTURE})
        got = p.shape(state)
        uv = [f["uv"] for f in got["deko"][0]["flaechen"] if f["uv"]]
        self.assertEqual([[[round(c, 1) for c in q] for q in f] for f in uv], [[[0, 0], [.5, 0], [.5, 1], [0, 1]], [[.5, 0], [1, 0], [1, 1], [.5, 1]]])
        self.assertEqual([m["text"] for m in got["fehler"]], ["Haus 1: ragt über den Rand der Karte hinaus; näher zur Strecke schieben."])
        self.assertEqual(got["deko"][1]["flaechen"], [])
        said = p.message("Deko haus_1, Fläche 2: geht nicht.", state)
        self.assertEqual((said["text"], said["deko"]), ("Haus 1, Fläche 2: geht nicht.", [1]))

    def test_a_road_that_cannot_be_built_keeps_the_parts(self):
        p = self.saved(*self.with_parts(entry("kiste")))
        state = through_json(p.state())
        state["stuetzen"][0]["ort"][0] += .5
        state["deko"].append(entry("busch"))
        with mock.patch.object(project.road, "survey", return_value=(None, [])):
            got = p.result(state)[0]
            self.assertEqual(got["decor"], p.j["decor"] + [{"name": "busch_1", "faces": []}])
            self.assertEqual(len(p.shape(state)["deko"]), 2)

    def test_fast(self):
        parts = [entry(list(schmuck.PARTS)[i % 9], mitte=(3 + i * .13, -16.0 - i % 9)) for i in range(100)]
        p, state = self.with_parts(*parts)
        p.shape(state)
        best = {}
        for n in (0, 100):
            for k in range(5):
                s = dict(copy.deepcopy(state), deko=copy.deepcopy(parts[:n]))
                s["stuetzen"][0]["ort"][0] += k / 100
                t = time.perf_counter()
                p.shape(s)
                best[n] = min(best.get(n, 9), time.perf_counter() - t)
        self.assertLess(best[100] - best[0], .03)       # 10 ms on the computer of the author
        if os.environ.get("MMTRACK_ZEITEN"):
            print(best)


RAUM = {"boden": "bild:gras", "wand": [["bild:zaun"]], "flecken": [[0, 0, 5000, 5000, "bild:zaun"]]}
ROOM_PICTURES = {n: {"file": "textures/eigene/%s.png" % n, "size": [64, 64]} for n in ("gras", "zaun")}


class RoomTest(unittest.TestCase):
    """The room round a track (part 31)."""

    def opened(self, raum=RAUM, **more):
        return project.Project(track(dict(road.oval(), raum=raum, hintergrund=False), images=ROOM_PICTURES), None)

    def test_untouched(self):
        p = self.opened()
        self.assertEqual(p.state()["einstellungen"]["raum"], RAUM)
        self.assertEqual(through_json(p.result(p.state())[0])["strasse"], through_json(p.j["strasse"]))

    def test_put_and_taken_away(self):
        p = project.Project(track(road.oval()), None)
        state = through_json(p.state())
        self.assertIsNone(state["einstellungen"]["raum"])
        state["einstellungen"]["raum"], state["bilder"] = RAUM, ROOM_PICTURES
        j = p.result(state)[0]
        self.assertEqual((j["strasse"]["raum"], j["strasse"]["hintergrund"], j["images"]), (RAUM, False, ROOM_PICTURES))
        q = project.Project(*through_json(p.result(state)))
        state = through_json(q.state())
        state["einstellungen"].update(raum=None, hintergrund=True)
        self.assertNotIn("raum", q.result(state)[0]["strasse"])

    def test_faults_are_messages_and_it_opens(self):
        for raum in (7, [], {"boden": "bild:weg", "wand": [["bild:zaun"]]}):
            p = self.opened(raum)
            form = p.shape(p.state())
            self.assertFalse(form["gueltig"])
            self.assertTrue(any(m["text"].startswith("Raum") for m in form["fehler"]), form["fehler"])
            self.assertEqual(p.surroundings(p.state(), None), [])

    def test_parts_behind_the_wall(self):
        p = self.opened(dict(RAUM, rand=800))
        state, right = through_json(p.state()), max(q["x"] for q in road.oval()["punkte"]) / 1000
        state["bilder"] = dict(ROOM_PICTURES, muster_holz=PICTURE)
        state["deko"] = [entry("kiste", mitte=(x, -20.0)) for x in (7.0, right + 4)]
        self.assertTrue(p.shape(state)["gueltig"])
        got, = [m for m in p.follow(state, None)["hinweise"] if "hinter der Wand" in m["text"]]
        self.assertEqual((got["deko"], got["orte"]), ([1], [[right + 4, -20.0]]))

    def test_what_is_drawn(self):
        p = self.opened()
        self.assertEqual({s["stil"] for s in p.surroundings(p.state(), None)}, {"bild:gras", "bild:zaun"})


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

    def test_cross_sections_do_not_change_ways_at_a_crossing(self):
        """Both ways are at the same height there: a message has to name the points of the right one."""
        for size in 5200, 7000, 9000:
            p = self.opened(synth.eight(lift=0, size=size))
            begins = p._draw(through_json(p.state())).begins
            self.assertLessEqual({b - a for a, b in zip(begins, begins[1:])}, {0, 1}, size)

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

    def test_surface_from_a_point_on(self):
        for s in (road.oval(), doubled(road.oval())):
            p = project.Project(track(copy.deepcopy(s)), None)
            state = through_json(p.state())
            state["stuetzen"][3]["belag"] = {"boden": "farbe:ABCDEF"}
            state["stuetzen"][4]["belag"] = {"boden": "strecke", "wand": "bild:holz"}
            self.assertTrue(p.changed(state))
            j, side = through_json(p.result(state))
            for e, anchor in zip(j["strasse"]["belag"], state["stuetzen"][3:]):
                self.assertLess(math.dist(curve.to_view(e["ab"]), anchor["ort"]), .002)
                self.assertLess(min(math.dist(e["ab"], [q[k] for k in "xyz"]) for q in j["strasse"]["punkte"]), 6)
            self.assertEqual([set(e) for e in j["strasse"]["belag"]], [{"ab", "boden"}, {"ab", "boden", "wand"}])
            styles = p.shape(state)["stile"]
            self.assertEqual({k: len(v) for k, v in styles.items()}, dict.fromkeys(("boden", "wand"), len(j["strasse"]["punkte"])))
            self.assertEqual(styles, road.styles(j["strasse"]))
            self.assertIn("farbe:abcdef", styles["boden"])
            again = project.Project(copy.deepcopy(j), side)
            self.assertEqual([e.get("belag") for e in again.state()["stuetzen"][3:5]],
                             [{"boden": "farbe:abcdef"}, {"boden": "strecke", "wand": "bild:holz"}])
            self.assertEqual(through_json(again.result(through_json(again.state()))), [j, side])
            self.assertFalse(again.changed(through_json(again.state())))
            back = through_json(again.state())
            for e in back["stuetzen"]:
                e.pop("belag", None)
            self.assertNotIn("belag", again.result(back)[0]["strasse"])

    def test_surface_from_a_file_by_hand(self):
        """One far from every point goes to the nearest, but only when the road is changed."""
        s = road.oval()
        s["belag"] = [{"ab": [11686, 24600, -4194], "boden": "farbe:000001"}, {"ab": [10086, 19400, -4194], "boden": "strecke"}]
        p = project.Project(track(copy.deepcopy(s)), None)
        self.assertEqual(sum("belag" in e for e in p.state()["stuetzen"]), 2)
        self.assertEqual(p.result(through_json(p.state()))[0]["strasse"], s)
        for belag in (5, [5], [{"ab": [1, 2, 3]}]):
            with self.assertRaises(project.ProjectError):
                project.Project(track(dict(s, belag=belag)), None)
        for bad in (5, {"boden": 5}, {"boden": ""}, {"dach": "x"}):
            state = through_json(p.state())
            state["stuetzen"][0]["belag"] = bad
            with self.assertRaises(project.ProjectError):
                p.shape(state)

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
        p = self.opened(blocks=[{"polygon": on, "height": 200}, {"polygon": on, "boden": "weg"}, 5,
                                {"polygon": beside, "boden": "steg", "height": 100}, {"polygon": on, "height": "x"}],
                        decor=[{"name": "a", "faces": [face, {}]}], befahrbar=[{"name": "steg", "faces": [{"v": face["v"][::-1]}]}])
        state = through_json(p.state())
        got = p.follow(state, STOCK)["koerper"]
        heights = [(e["unten"], e["oben"]) for e in got[:3]]
        self.assertEqual(heights, [(-z / 1000, (754 - z) / 1000), (.5, .6), (-z / 1000, (754 - z) / 1000)])
        self.assertEqual(got[1]["ring"], [[1.0, -2.0], [3.0, -2.0], [3.0, -4.0]])
        flat = [[1.0, -2.0, .5], [3.0, -2.0, .5], [3.0, -4.0, .5]]
        self.assertEqual(got[3:], [{"flaeche": flat}, {"flaeche": flat[::-1]}])
        everywhere = dict(state, stuetzen=anchors([(9000, 9000)] * 4))
        self.assertEqual(len(p.follow(everywhere, STOCK)["koerper"]), 5)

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
        body, r = p.shape(through_json(p.state()))["hindernisse"][0], road.read(hill)
        self.assertAlmostEqual(body["oben"], (200 - z) / 1000, delta=.002)
        self.assertAlmostEqual(body["unten"], -max(r.height(round(1000 * u), round(-1000 * v)) for u, v in body["sperre"]) / 1000, delta=.002)

    def test_corners_with_more_numbers(self):
        face = {"v": [[0, 0, -500, 0], [2000, 0, -500, 0], [2000, 1000, -500, 0]]}
        p = self.opened(blocks=[{"polygon": [[900, 100], [1100, 100], [1100, 200]], "boden": "b"}],
                        befahrbar=[{"name": "b", "faces": [face]}])
        self.assertEqual(len(p.follow(through_json(p.state()), STOCK)["koerper"]), 2)

    def test_foreign_outlines(self):
        block = {"polygon": [[1000, 2000], [3000, 2000], [3000, 4000]], "boden": "b"}
        face = {"v": [[1000, 2000, -5], [3000, 2000, -5], [3000, 4000, -5]]}
        p = self.opened(blocks=[block, 5], decor=[{"name": "a", "faces": [face, {}]}], befahrbar=[{"name": "b", "faces": [face]}])
        self.assertEqual(p.foreign(), [[[1.0, -2.0], [3.0, -2.0], [3.0, -4.0]]] * 3)


def rect(x, y, a, b, turn=0.0):
    """A box with the middle (x, y), 2a along turn (degrees, as on the page) and 2b across, as an outline of track.json."""
    c, n = math.cos(math.radians(turn)), -math.sin(math.radians(turn))
    return [[round(x + u * c - v * n), round(y + u * n + v * c)] for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))]


class ObstacleTest(unittest.TestCase):
    """The obstacles on the road, which are part of the state."""

    BOX = {"polygon": rect(12000, 24600, 150, 100), "height": 200}
    TURNED = {"polygon": rect(9000, 24600, 100, 60, 30), "height": 300, "style": "farbe:102030"}
    L = {"polygon": [[12000, 19300], [12300, 19300], [12300, 19400], [12100, 19400], [12100, 19500], [12000, 19500]]}
    HIDDEN = {"polygon": rect(10000, 19400, 90, 80), "height": 5000, "visible": False, "material": 7, "fremd": [1, None]}
    ABOVE = {"polygon": rect(8000, 19400, 100, 100), "boden": "steg", "height": 100}
    ALL = [BOX, ABOVE, TURNED, L, HIDDEN]

    def opened(self, *blocks_, strasse=None, side=None, **more):
        return project.Project(track(strasse or road.oval(), blocks=copy.deepcopy(list(blocks_)), **more), side)

    def again(self, p, state):
        return project.Project(*map(through_json, p.result(state)))

    def test_state(self):
        box, turned, l_shape, hidden = through_json(self.opened(*self.ALL).state())["hindernisse"]
        self.assertEqual(box, {"mitte": [12, -24.6], "drehung": 0, "laenge": 300, "breite": 200, "form": None, "hoehe": 200,
                               "stil": None, "unten": False, "eintrag": self.BOX})
        self.assertAlmostEqual(turned["drehung"], 30, delta=.6)
        self.assertAlmostEqual(turned["laenge"], 200, delta=1)
        self.assertEqual((turned["breite"], turned["stil"]), (120, "farbe:102030"))
        self.assertEqual((l_shape["mitte"], l_shape["drehung"], l_shape["hoehe"]), ([12.15, -19.4], 0, 754))
        self.assertEqual(len(l_shape["form"]), 6)
        self.assertEqual(hidden["hoehe"], 5000)

    def test_obstacles_untouched(self):
        odd = [*self.ALL, 5, {"height": 5}, {"polygon": self.BOX["polygon"], "height": "x"}]
        p = self.opened(*odd)
        state = through_json(p.state())
        self.assertEqual(p.result(state)[0]["blocks"], odd)
        self.assertFalse(p.changed(state))
        self.assertEqual(self.again(p, state).result(state)[0]["blocks"], odd)
        self.assertNotIn("hindernisse", self.opened().result(self.opened().state())[1])

    def test_outlines_as_the_page_draws_them(self):
        """The same numbers as in js/hindernisse.test.mjs."""
        with open(os.path.join(HERE, "umrisse.json"), encoding="utf-8") as fh:
            cases = json.load(fh)
        p = self.opened()
        got = p.shape({**p.state(), "hindernisse": [c["hindernis"] for c in cases]})["hindernisse"]
        self.assertEqual([e["ring"] for e in got], [c["ring"] for c in cases])

    def test_turning_many_times(self):
        for block in self.TURNED, self.L:
            p = self.opened(block)
            state = through_json(p.state())
            first = state["hindernisse"][0]
            for _ in range(360):
                state["hindernisse"][0]["drehung"] += 1
                p = self.again(p, state)
                state = through_json(p.state())
            last = state["hindernisse"][0]
            for key in "mitte", "breite", "laenge", "form":
                self.assertEqual(last[key], first[key])
            for a, b in zip(sorted(block["polygon"]), sorted(p.result(state)[0]["blocks"][0]["polygon"])):
                self.assertLessEqual(max(abs(a[0] - b[0]), abs(a[1] - b[1])), 1)

    def test_change_one(self):
        p = self.opened(*self.ALL)
        state = through_json(p.state())
        state["hindernisse"][3].update(mitte=[10.1, -19.4], hoehe=250, stil="farbe:FF0000")
        self.assertTrue(p.changed(state))
        got = p.result(state)[0]["blocks"]
        self.assertEqual(got[:4], self.ALL[:4])
        self.assertEqual(sorted(got[4].pop("polygon")), sorted(rect(10100, 19400, 90, 80)))
        self.assertEqual(got[4], {"height": 250, "style": "farbe:ff0000", "visible": False, "material": 7, "fremd": [1, None]})
        state["hindernisse"][0]["hoehe"] = 100
        self.assertEqual(p.result(state)[0]["blocks"][0], dict(self.BOX, height=100))

    def test_new_and_gone(self):
        p = self.opened(*self.ALL)
        state = through_json(p.state())
        new = {"mitte": [11, -24.6], "drehung": 0, "breite": 200, "laenge": 200, "form": None, "hoehe": 200,
               "stil": "farbe:102030", "eintrag": None}
        state["hindernisse"] = state["hindernisse"][1:] + [new]
        got = p.result(state)[0]["blocks"]
        self.assertEqual(got[:-1], [self.TURNED, self.ABOVE, self.L, self.HIDDEN])
        self.assertEqual(sorted(got[-1].pop("polygon")), sorted(rect(11000, 24600, 100, 100)))
        self.assertEqual(got[-1], {"height": 200, "style": "farbe:102030"})
        state["hindernisse"] = []
        self.assertEqual(p.result(state)[0]["blocks"], [self.ABOVE])

    def test_state_from_before_there_were_obstacles(self):
        p = self.opened(*self.ALL)
        state = through_json(p.state())
        del state["hindernisse"]
        self.assertFalse(p.changed(state))
        self.assertEqual(p.result(state)[0]["blocks"], self.ALL)

    def test_state_from_before_there_were_storeys(self):
        p = self.opened(*self.ALL)
        state = through_json(p.state())
        for h in state["hindernisse"]:
            del h["unten"]
        self.assertFalse(p.changed(state))

    def test_start_nobody_can_read(self):
        for begin in (5, [], {"x": "a"}):
            p = self.opened(self.BOX, start=begin)
            self.assertEqual([h["nummer"] for h in p.shape(through_json(p.state()))["hindernisse"]], [1])

    def test_undo_after_saving(self):
        p = self.opened(self.TURNED)
        first = through_json(p.state())
        moved = copy.deepcopy(first)
        moved["hindernisse"][0]["mitte"][0] += .5
        p = self.again(p, moved)
        self.assertFalse(p.changed(moved))
        self.assertEqual(p.result(first)[0]["blocks"], [self.TURNED])

    def test_beside_the_file_nothing_else_counts(self):
        p = self.opened(self.BOX)
        state = through_json(p.state())
        state["hindernisse"][0]["drehung"] = 10
        j, side = through_json(p.result(state))
        for spoil in ([dict(side["hindernisse"][0], breite=999)], [dict(side["hindernisse"][0], polygon=[])], 5, [5], None):
            got = project.Project(j, dict(side, hindernisse=spoil))
            self.assertEqual(got.notes, [])
            self.assertEqual(got.result(got.state())[0]["blocks"], j["blocks"])
            self.assertEqual(got.state()["hindernisse"][0]["laenge"], 300)

    def said(self, *blocks_, **more):
        p = self.opened(*blocks_, **more)
        got = p.shape(through_json(p.state()))
        return got["gueltig"], got["fehler"], [e["fehler"] for e in got["hindernisse"]]

    def test_beside_the_road(self):
        ok, faults, red = self.said(self.ABOVE, self.BOX, {"polygon": rect(9000, 24950, 100, 100)})
        self.assertEqual((ok, red), (False, [False, True]))
        self.assertEqual(faults, [{"text": "Hindernis 3: liegt nicht ganz auf der Straße; verschieben oder kleiner machen.",
                                   "orte": [[9.0, -24.95]], "stuetzen": [], "hindernisse": [1]}])
        self.assertEqual(self.said(self.BOX), (True, [], [False]))
        self.assertTrue(self.said({"polygon": rect(9000, 24880, 100, 100)})[0])        # only what holds is over the edge

    def test_on_the_grid(self):
        r = road.read(road.oval())
        x, y, _ = r.at(0)
        u, v = (c / 4096 for c in r.way(0))
        spots = start.slots({"x": x, "y": y, "angle": math.degrees(math.atan2(v, u))})
        a, b = spots[0]
        side = 1 if b > 24600 else -1
        one = {"polygon": rect(a, b - side * 85, 30, 30)}                    # only what holds reaches the figure
        ok, faults, red = self.said(one)
        self.assertEqual((ok, red, faults[0]["hindernisse"]), (False, [True], [0]))
        self.assertIn("Hindernis 1: steht auf Startplatz ", faults[0]["text"])
        orig = trackdir.original(test_base.stock(), track(road.oval(), blocks=[one]))
        self.assertTrue(start.problems(orig, trackdir.complete(orig, track(road.oval(), blocks=[one]), detour=False))[0])

    def test_far_outside(self):
        p = self.opened(self.BOX)
        state = through_json(p.state())
        state["hindernisse"][0]["mitte"] = [900, 900]
        got = p.shape(state)
        self.assertEqual((got["gueltig"], got["hindernisse"][0]["fehler"]), (False, True))
        self.assertIn("außerhalb", got["fehler"][0]["text"])

    def test_nonsense(self):
        p = self.opened(self.BOX)
        one = through_json(p.state())["hindernisse"][0]
        for bad in ({"mitte": [float("nan"), 0]}, {"mitte": [1]}, {"mitte": [2000, 0]}, {"hoehe": 0}, {"hoehe": 3001},
                    {"hoehe": 2.5}, {"breite": 0}, {"laenge": 0}, {"laenge": True}, {"drehung": None}, {"drehung": 1e9},
                    {"form": []}, {"form": [[0, 0], [1, "a"], [2, 2]]}, {"stil": 5}, {"stil": ""}, {"eintrag": 5},
                    {"eintrag": {"height": 5}}, {"eintrag": self.ABOVE}):
            with self.assertRaises(project.ProjectError, msg=bad):
                p.shape(dict(p.state(), hindernisse=[dict(one, **bad)]))
        for bad in [one] * 1001, 5, [5], None:
            with self.assertRaises(project.ProjectError):
                p.shape(dict(p.state(), hindernisse=bad))

    def test_items_keep_away_and_the_line_comes_later(self):
        p = self.opened()
        plain = p.follow(p.state(), STOCK)
        x, y, _ = plain["teile"][3]
        p = self.opened(self.ABOVE, {"polygon": rect(round(1000 * x), round(-1000 * y), 40, 40)})
        got = p.follow(p.state(), STOCK)
        self.assertEqual((got["linie"], got["umweg"], plain["umweg"]), ([], True, False))
        self.assertEqual([i for i, (a, b) in enumerate(zip(got["teile"], plain["teile"])) if a != b], [3])
        self.assertFalse(self.opened(self.ABOVE).follow(self.opened(self.ABOVE).state(), STOCK)["umweg"])

    def test_shape_is_what_is_built(self):
        hill = road.oval()
        for q in hill["punkte"]:
            q["z"] = -4000 - (q["x"] - 5000) // 5
        for strasse in road.oval(), hill:
            j = track(strasse, blocks=[self.BOX, self.L])
            orig = trackdir.original(test_base.stock(), j)
            got = self.opened(*j["blocks"], strasse=strasse)
            got = got.shape(through_json(got.state()))["hindernisse"]
            for b, e, here in zip(j["blocks"], got, stand.read(orig, trackdir.complete(orig, j, detour=False))):
                self.assertEqual(sorted(e["ring"]), sorted([x / 1000, -y / 1000] for x, y in b["polygon"]))
                self.assertEqual(sorted(e["sperre"]), sorted([x / 1000, -y / 1000] for x, y in here.ring))
                self.assertAlmostEqual(e["unten"], -here.low / 1000, delta=.0011)
                self.assertAlmostEqual(e["oben"], -here.top / 1000, delta=.0011)

    def test_message_of_the_build(self):
        p = self.opened(self.ABOVE, self.BOX, self.L)
        state = p.state()
        self.assertEqual(p.message("Hindernis 3 blockiert die Fahrlinie.", state)["hindernisse"], [1])
        self.assertNotIn("hindernisse", p.message("Hindernis 1 liegt nicht ganz auf steg.", state))


class CrossingTest(unittest.TestCase):
    def opened(self, strasse):
        p = project.Project(track(strasse), None)
        return p, through_json(p.state())

    def test_flat(self):
        p, state = self.opened(synth.eight(lift=0))
        got = through_json(p.shape(state))
        c, = got["kreuzungen"]
        self.assertEqual((c["nummer"], c["ort"], c["luft"], c["fehlt"]), (1, [16, -22], 0, 710))
        self.assertFalse(set(c["oben"]) & set(c["unten"]))
        self.assertFalse(got["gueltig"])
        self.assertEqual([f.get("kreuzung") for f in got["fehler"]], [1])

    def test_enough_room(self):
        p, state = self.opened(synth.eight(lift=800))
        got = p.shape(state)
        self.assertEqual([(c["luft"], c["fehlt"]) for c in got["kreuzungen"]], [(800, 0)])
        self.assertTrue(got["gueltig"])
        self.assertEqual(self.opened(road.oval())[0].shape(self.opened(road.oval())[1])["kreuzungen"], [])

    def test_other_messages_name_no_crossing(self):
        j = synth.eight(lift=0)
        j["punkte"][0]["breite"] = 300
        p, state = self.opened(j)
        named = [("schmal" in f["text"] or "breit" in f["text"], f.get("kreuzung")) for f in p.shape(state)["fehler"]]
        self.assertIn((True, None), named)
        self.assertIn(1, [k for _, k in named])

    def test_remarks(self):
        p, state = self.opened(synth.eight(lift=800, sides=("links",)))
        self.assertTrue([h for h in p.follow(state, STOCK)["hinweise"] if "keine Wand" in h["text"] and h["stuetzen"]])
        p, state = self.opened(synth.eight(lift=800))
        self.assertEqual([h for h in p.follow(state, STOCK)["hinweise"] if "Brücke" in h["text"]], [])

    def test_time(self):
        """With three crossings and 30 obstacles, while one point is dragged."""
        for size, count, wind, low, high, most in (8000, 24, 0, 100, 140, .03), (14000, 160, 80, 360, 560, .07):
            p, state = self.opened(road.oval())
            places = [(16000 + size * math.cos(2 * math.pi * k / count) + (wind if k % 2 else -wind),
                       16000 + size * .5 * math.sin(8 * math.pi * k / count)) for k in range(count)]
            state["stuetzen"] = anchors(places, .8)
            middle = p.shape(state)["mitte"]
            state["hindernisse"] = [
                {"mitte": q[:2], "drehung": 0, "laenge": 100, "breite": 100, "form": None, "hoehe": 200, "stil": None,
                 "unten": k % 2 == 0, "eintrag": None} for k, q in enumerate(middle[::len(middle) // 30][:30])]
            best = 9
            for k in range(6):
                state["stuetzen"][2]["ort"][0] += .01
                begin = time.perf_counter()
                got = p.shape(state)
                best = min(best, time.perf_counter() - begin)
            self.assertEqual(len(got["kreuzungen"]), 3)
            self.assertTrue(low <= len(got["mitte"]) <= high, len(got["mitte"]))
            self.assertLess(best, most)


if __name__ == "__main__":
    unittest.main()
