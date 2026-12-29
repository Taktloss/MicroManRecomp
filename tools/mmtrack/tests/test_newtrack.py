"""New tracks from the folder to the package: trackdir.original, new and build, and the commands."""
import contextlib
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
import test_base  # noqa: E402
import test_ghost  # noqa: E402
import test_menu  # noqa: E402
from mmtrack import (  # noqa: E402
    base, blocks, cells, cli, course, ghost, gt, laps, line, objects, png, respawn, road, schmuck, spatial, stand, start, store, trackdir, vram, xxh3)
from mmtrack.ground import Ground  # noqa: E402

STOCK = test_base.stock()
Z = -4194


def bent(width=1200, z=lambda x, y: Z, y=0):
    s = road.oval()
    s["punkte"] = [dict(p, breite=width, z=z(p["x"], p["y"]), y=p["y"] + y) for p in s["punkte"]]
    return s


FLAT = bent()
LAP = gt.read(trackdir.original(STOCK, {"strasse": road.oval()})).racing_line(0)[0].distance
HILL = bent(z=lambda x, y: -4000 - (x - 5000) // 5)
# the sections of the road meet at x = 10886, on the straight at y = 19400; the start is on the other one
SEAM = 10886


def cell_table(payload, s):
    """The second grid of a section: where the floors, nodes and surfaces of its cells are."""
    nx, ny, grid = struct.unpack_from("<2HI", payload, s.offset + 0xB4)
    return payload[s.offset + grid:s.offset + grid + 8 * nx * ny]


def rect(x0, y0, x1, y1, **more):
    return {"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "height": 300, **more}


def strip(x0, x1, y0, y1, z0, z1, n):
    """n faces in a row along x that show up."""
    x, z = ([a + (b - a) * i // n for i in range(n + 1)] for a, b in ((x0, x1), (z0, z1)))
    return [{"v": [[x[i], y1, z[i]], [x[i + 1], y1, z[i + 1]], [x[i + 1], y0, z[i + 1]], [x[i], y0, z[i]]]}
            for i in range(n)]


BRIDGE = [{"name": "auf", "faces": strip(8000, 9200, 19100, 19700, Z, Z - 450, 2)},
          {"name": "platte", "offen": True, "faces": strip(9200, 10400, 19100, 19700, Z - 450, Z - 450, 2)},
          {"name": "ab", "faces": strip(10400, 11600, 19100, 19700, Z - 450, Z, 2)}]
ACROSS = [{"name": "quer", "offen": True, "faces": strip(9000, 9800, 18700, 19400, Z - 800, Z - 800, 1)
           + strip(9000, 9800, 19400, 20100, Z - 800, Z - 800, 1)}]


class FolderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def track(self, strasse=None, **more):
        return {"format": 1, "track": "RATMAZE1", "disc_sha256": "x", "lists": [], "floors": [], "textures": {},
                "blocks": [], "decor": [], "strasse": strasse or FLAT, **more}

    def build(self, j, hints=None):
        trackdir.write_json(os.path.join(self.dir, "track.json"), j)
        return trackdir.build(STOCK, self.dir, hints)

    def messages(self, j):
        with self.assertRaises(trackdir.BuildError) as e:
            self.build(j)
        return " ".join(e.exception.messages)

    def image(self, name, size=32):
        rows = [[(8 * x % 256, 8 * y % 256, 0, 255) for x in range(size)] for y in range(size)]
        png.write(os.path.join(self.dir, name + ".png"), size, size, rows)
        return {"file": name + ".png", "size": [size, size]}


class OriginalTest(FolderTest):
    def test_without_a_road(self):
        self.assertIs(trackdir.original(STOCK, {"track": "RATMAZE1"}), STOCK)
        j = {"racing_line": 1}
        self.assertIs(trackdir.whole(None, j), j)

    def test_only_the_road_counts_and_once(self):
        got = trackdir.original(STOCK, {"strasse": FLAT})
        self.assertEqual(got, base.build(STOCK, FLAT))
        self.assertIs(trackdir.original(STOCK, self.track(json.loads(json.dumps(FLAT)), blocks=[1])), got)
        self.assertNotEqual(trackdir.original(STOCK, {"strasse": HILL}), got)

    def test_coarse_faces_where_fine_ones_would_need_more_memory(self):
        j, fine, coarse = self.track(), base.build(STOCK, FLAT), base.build(STOCK, FLAT, tile=base.COARSE)
        size = {b: max(len(d) for _, _, d in gt.read(b).container["blocks"]) for b in (STOCK, fine, coarse)}
        self.assertLess(size[coarse], size[fine])
        for room, want, said in ((size[fine], fine, False), (size[coarse], coarse, True), (size[coarse] - 1, fine, False)):
            hints = []
            with mock.patch.object(trackdir.limits, "max_data_growth", return_value=room - size[STOCK]):
                self.assertEqual(self.build(j, hints), want)
                self.assertEqual(self.build(j), want)
            self.assertEqual(hints.count(trackdir.COARSE_NOTE), said)

    def test_errors(self):
        for strasse, text in ((bent(100), "breite"), (None, "strasse muss"), (dict(FLAT, material=True), "material")):
            with self.assertRaises(trackdir.BuildError) as e:
                trackdir.original(STOCK, {"strasse": strasse})
            self.assertIn(text.lower(), " ".join(e.exception.messages).lower())
        self.assertIn("breiter machen", self.messages(self.track(bent(100))))

    def test_pictures_need_not_be_there(self):
        s = dict(FLAT, aussehen={"boden": ["bild:a"], "wand": ["bild:b"]})
        flat = gt.read(trackdir.original(STOCK, {"strasse": FLAT}))
        t = gt.read(trackdir.original(STOCK, {"strasse": s}))
        self.assertEqual(t.racing_line(0), flat.racing_line(0))
        self.assertEqual(Ground(t.chunk(0, 0).payload).column(12000, 24600), Ground(
            flat.chunk(0, 0).payload).column(12000, 24600))
        self.assertIn("Bild a gibt es nicht", self.messages(self.track(s)))

    def test_new(self):
        out = os.path.join(self.dir, "neu")
        trackdir.new("RATMAZE1", STOCK, "x", out)
        j = trackdir.read_json(out)
        self.assertEqual((j["track"], j["disc_sha256"], j["strasse"]), ("RATMAZE1", "x", road.oval()))
        self.assertFalse({"racing_line", "start"} & set(j))
        self.assertEqual(trackdir.build(STOCK, out), trackdir.original(STOCK, j))
        for template, text in (("FLUME", "SK8BOARD"), ("RATMAZE1", "liegt schon eine Strecke")):
            with self.assertRaises(trackdir.BuildError) as e:
                trackdir.new(template, STOCK, "x", out)
            self.assertIn(text, e.exception.messages[0])


class BuildTest(FolderTest):
    def test_empty(self):
        hints = []
        built = self.build(self.track(), hints)
        self.assertEqual(built, trackdir.original(STOCK, {"strasse": FLAT}))
        self.assertEqual(len(hints), 1, hints)
        self.assertIn("Speicherkarte", hints[0])
        j = trackdir.whole(gt.read(built), self.track())
        self.assertEqual(self.build(j), built)                              # written out it is the same

    def test_fields_of_the_template(self):
        for key, v in (("lists", [{"start": 1, "polys": []}]), ("floors", [{"section": 0, "index": 0, "z": 1}]),
                       ("textures", {"0015_7fc0": {"file": "a.png", "rect": [0, 0, 1, 1]}})):
            self.assertIn(key + " leer sein", self.messages(self.track(**{key: v})))

    def boxes(self, built):
        old = {(o.section, o.index) for o in objects.read(gt.read(trackdir.original(
            STOCK, trackdir.read_json(self.dir))).chunk(0, 0).payload)}
        return [o for o in objects.read(gt.read(built).chunk(0, 0).payload) if (o.section, o.index) not in old]

    def test_obstacle(self):
        """It holds figures HOLD before what is drawn; its height counts from the road under what is drawn."""
        for s, low, high in ((FLAT, Z, Z), (HILL, -5105, -5237)):
            j = self.track(s, blocks=[rect(SEAM - 300, 19350, SEAM + 300, 19450, style="farbe:2f6fd1")])
            new = self.build(j)
            box, = self.boxes(new)
            self.assertEqual(box.bbox, (SEAM - 360, 19290, high - 300, SEAM + 360, 19510, low))
            top = {v for p in gt.Geometry(gt.read(new).chunk(0, 0).payload).polys() for v in p.vertices
                   if p.kind == 20 and {q[2] for q in p.vertices} == {high - 300}}
            self.assertEqual({(x, y) for x, y, _ in top if x in (SEAM - 300, SEAM + 300) and y in (19350, 19450)},
                             {(x, y) for x in (SEAM - 300, SEAM + 300) for y in (19350, 19450)})
            self.assertEqual([v for v in top if not (SEAM - 300 <= v[0] <= SEAM + 300 and 19350 <= v[1] <= 19450)], [])
            here, = stand.read(trackdir.original(STOCK, j), trackdir.complete(trackdir.original(STOCK, j), j))
            self.assertEqual((here.low, here.top, here.on.boxes[0][0]), (low, high - 300, box.section))
            self.assertEqual(here.on.at(SEAM + 300, 19400), high)

    def test_obstacle_over_a_bend(self):
        """Its faces go down to the road on both sides of a crest, its height counts from there."""
        s = bent(z=lambda x, y: -8000 + abs(x - 10086) // 8 if y == 19400 else -7600)
        j = self.track(s, blocks=[rect(9786, 19350, 10486, 19450)])
        orig = trackdir.original(STOCK, j)
        here, = stand.read(orig, trackdir.complete(orig, j))
        self.assertEqual((here.on.at(9786, 19400), here.on.at(10486, 19400)), (-7963, -7950))
        self.assertEqual((here.low, here.top), (-7943, -8300))
        self.build(j)

    def test_obstacle_over_two_sections(self):
        """One that sticks out too far is cut where they meet: the game tests a section only near its corners."""
        for s in (FLAT, HILL):
            j = self.track(s, blocks=[rect(SEAM - 1500, 19350, SEAM + 1500, 19450)])
            a, b = self.boxes(self.build(j))
            self.assertEqual([(o.section, o.bbox[0], o.bbox[3]) for o in (a, b)],
                             [(1, SEAM, SEAM + 1560), (2, SEAM - 1560, SEAM)])
            self.assertEqual((a.bbox[2], a.bbox[5]), (b.bbox[2], b.bbox[5]))

    def test_obstacle_at_the_edge_of_the_road(self):
        """What is drawn has to lie on the road, what holds may go on under the wall."""
        box, = self.boxes(self.build(self.track(blocks=[rect(9000, 18800, 9200, 18950)])))
        self.assertEqual(box.bbox[1], 18740)
        self.assertIn("nicht ganz auf der Straße", self.messages(self.track(blocks=[rect(9000, 18797, 9200, 18950)])))

    def test_obstacle_beside_the_road(self):
        self.assertIn("nicht ganz auf der Straße", self.messages(self.track(blocks=[rect(9000, 18700, 9200, 18900)])))

    def test_way_round(self):
        for s in (FLAT, HILL):
            for block in (rect(SEAM - 300, 19350, SEAM + 300, 19450), rect(15800, 21900, 15950, 22200)):
                j = self.track(s, blocks=[block])
                orig = trackdir.original(STOCK, j)
                j = trackdir.whole(gt.read(orig), j)
                stands = stand.read(orig, j)
                self.assertTrue(line.crossings(j["racing_line"], j["blocks"], stands))
                before, j["racing_line"] = line.rerouted(orig, j)
                new = [v for v in j["racing_line"] if "id" not in v]
                self.assertTrue(new)
                height = road.read(s).height
                self.assertTrue(all(abs(height(v["x"], v["y"]) - v["z"]) <= 2 for v in new), new)
                self.assertEqual(line.crossings(j["racing_line"], j["blocks"], stands), [])
                hints = []
                t = gt.read(self.build(j, hints))
                self.assertFalse([m for m in hints if "neben der Straße" in m])
                lap = laps._Lap(t.chunk(0, 0).payload, t.racing_line(0))
                self.assertEqual([lap.missing(r) for r in lap.rides(1, len(lap.order), 0)], [{}])

    def test_bridges(self):
        for floors, high in ((BRIDGE, Z - 450), (ACROSS, Z - 800)):
            ground = Ground(gt.read(self.build(self.track(befahrbar=floors))).chunk(0, 0).payload)
            self.assertEqual([g[0] for g in ground.column(9500, 19350)][:2], [high, Z])
        hints = []
        self.build(self.track(befahrbar=ACROSS, blocks=[rect(9300, 19300, 9500, 19400), dict(
            rect(9300, 19300, 9500, 19380), boden="quer")]), hints)
        self.assertFalse([m for m in hints if "Original" in m])

    def test_pictures(self):
        images = {"a": self.image("a"), "b": self.image("b", 64), "c": self.image("c")}
        s = dict(FLAT, aussehen={"boden": ["bild:a"], "wand": ["bild:b", "0015_7fc0"]})
        j = self.track(s, images=images, blocks=[rect(9000, 19350, 9200, 19450, style="bild:a")],
                       decor=[{"name": "d", "faces": [{"v": [[9000, 19000, -5000], [9400, 19000, -5000],
                                                             [9400, 19300, -5000]], "style": "0015_7fc0"}]}])
        t, plain = gt.read(self.build(j)), gt.read(trackdir.original(STOCK, {"strasse": FLAT}))
        self.assertEqual(self.build(j), gt.write(t))
        self.assertGreater(len(t.container["tiles"]), len(plain.container["tiles"]))
        shown = {p.clut for p in t.geometry(0).polys() if p.textured}
        self.assertEqual(len(shown), 3)                                     # a, b and that of the template

    def test_the_road_is_painted_before_the_figures_and_obstacles_after_them(self):
        t = gt.read(STOCK)
        geo = t.geometry(0)
        for i, p in enumerate(geo.polys()):                     # as on Toysweep, where the meadow came before the road
            p.raw[0x16] = 0x80 | 7 * i % 32
        for entry in t.entries:
            for k, c in enumerate(entry):
                if c.type == 0:
                    entry[k] = gt.Chunk(0, c.count, geo.encode())
        j = self.track(dict(FLAT, aussehen={"boden": ["bild:a"], "wand": ["farbe:112233", "0015_7fc0"]}), images={"a": self.image("a")},
                       blocks=[rect(9000, 19350, 9200, 19450, style="bild:a"), rect(12000, 19350, 12200, 19450, style="farbe:808080")],
                       decor=[{"name": "d", "faces": [{"v": [[9000, 19000, -5000], [9400, 19000, -5000], [9400, 19300, -5000]], "style": s}
                                                      for s in ("0015_7fc0", "farbe:112233")]}])
        trackdir.write_json(os.path.join(self.dir, "track.json"), j)
        polys = [p for p in gt.read(trackdir.build(gt.write(t), self.dir)).geometry(0).polys() if p.nc]      # what is drawn
        self.assertGreater(len({(p.kind, p.textured) for p in polys}), 1)
        def obstacle(p):
            v = p.vertices
            return (all(19350 <= q[1] <= 19450 for q in v) and any(all(x <= q[0] <= x + 200 for q in v) for x in (9000, 12000))
                    and min(q[2] for q in v) < Z - 10)
        inside = [p for p in polys if obstacle(p)]
        self.assertTrue(inside)
        self.assertEqual({p.raw[0x16] & 0x9F for p in inside}, {0x80 | 20})
        self.assertEqual({p.raw[0x16] & 0x9F for p in polys if p not in inside}, {0x80 | 15})   # 16: as the figures

    def test_a_texture_of_the_game_is_as_bright_as_in_the_choice(self):
        t = gt.read(STOCK)
        geo = t.geometry(0)
        for p in geo.polys():                                   # dark, as nearly all of them on Blade Runners
            if p.textured:
                p.colors = [(40, 50, 60)] * len(p.colors)
        for entry in t.entries:
            for k, c in enumerate(entry):
                if c.type == 0:
                    entry[k] = gt.Chunk(0, c.count, geo.encode())
        style = "0015_7fc0"
        j = self.track(dict(FLAT, aussehen={"boden": ["farbe:112233"], "wand": [style]}),
                       blocks=[rect(12000, 19350, 12200, 19450, style=style)],
                       decor=[{"name": "d", "faces": [{"v": [[9000, 19000, -5000], [9400, 19000, -5000], [9400, 19300, -5000]], "style": style}]}])
        trackdir.write_json(os.path.join(self.dir, "track.json"), j)
        polys = [p for p in gt.read(trackdir.build(gt.write(t), self.dir)).geometry(0).polys() if p.nc and p.textured]
        self.assertGreater(len(polys), 10)
        self.assertEqual({c for p in polys for c in p.colors}, {(128, 128, 128)})

    def test_decor_changes_nothing_but_what_is_drawn(self):
        r = road.read(FLAT)
        decor = []
        for i in range(20):
            art = list(schmuck.PARTS)[i % len(schmuck.PARTS)]
            part = schmuck.PARTS[art]
            e = {"art": art, "mitte": [3 + 1.3 * i, -20.0 - i % 3], "drehung": 17.0 * i, "ueber": 0,
                 "masse": {k: v[2] for k, v in part.sizes.items()}, "stile": {k: "farbe:80a0c0" for k in part.looks},
                 "wahl": {k: v[0] for k, v in part.options.items()}, "eintrag": None}
            decor.append({"name": "%s_%d" % (art, i), "faces": schmuck.build(e, r).faces})
        with_, bare = (gt.read(self.build(self.track(decor=d))) for d in (decor, []))
        a, b = (t.chunk(0, 0).payload for t in (with_, bare))
        self.assertEqual([(o.type, o.bbox) for o in objects.read(a)], [(o.type, o.bbox) for o in objects.read(b)])
        self.assertEqual(objects.floors(a), objects.floors(b))
        self.assertEqual(with_.racing_line(0), bare.racing_line(0))
        rows = [[(s.dims, cell_table(p, s)) for s in spatial.sections(p)] for p in (a, b)]
        self.assertEqual(*rows)
        self.assertEqual([(c.type, c.payload) for c in with_.entries[0] if c.type], [(c.type, c.payload) for c in bare.entries[0] if c.type])
        self.assertGreater(len(with_.geometry(0).polys()), len(bare.geometry(0).polys()) + 200)

    def test_start(self):
        s = {"x": 9000, "y": 19400, "z": Z, "angle": 180.0}
        hints = []
        self.assertEqual(start.read(gt.read(self.build(self.track(start=s), hints))), s)
        self.assertEqual(len(hints), 1, hints)                              # only the one about records
        x, y = next(ring[0] for i, side, ring, _, _ in road.read(FLAT).walls() if i == 15 and side == "rechts")
        self.assertIn("in einer Wand", self.messages(self.track(start={"x": x - 40, "y": y, "z": Z, "angle": 0.0})))
        self.assertIn("in Hindernis 1", self.messages(self.track(blocks=[rect(8000, 24500, 12800, 24700)])))

    def test_line_and_start_beside_the_road(self):
        orig = trackdir.original(STOCK, {"strasse": FLAT})
        own = trackdir.whole(gt.read(orig), {"strasse": FLAT})
        hints = []
        self.build(self.track(bent(y=-3000), racing_line=own["racing_line"], start=own["start"]), hints)
        found = [m for m in hints if "neben der Straße" in m]
        self.assertEqual(len(found), 2, hints)
        self.assertIn("Fahrlinie und Start automatisch", found[0])

    def test_crossing(self):
        """The road leads over itself: the line on both storeys is on the road, a place between them is not."""
        for name, j in test_base.StoreyTest.CASES.items():
            way = road.read(j)
            own = trackdir.whole(gt.read(trackdir.original(STOCK, {"strasse": j})), {"strasse": j})["racing_line"]
            track = self.track(j, racing_line=own)
            self.assertEqual(trackdir.off_road(way, track, ["racing_line"]), [], name)
            c = way.crossings[0]
            x, y = c.place
            low, high = (way.height(x, y, way.points[side[len(side) // 2]][2]) for side in (c.lower, c.upper))
            lost = [dict(own[0], x=round(x), y=round(y), z=round((low + high) / 2))] + own[1:]
            self.assertIn("neben der Straße", " ".join(trackdir.off_road(way, dict(track, racing_line=lost), [
                "racing_line"])), name)
            hints = []
            self.build(self.track(j), hints)
            for p in way.remarks():
                self.assertIn(p.text, " ".join(hints), name)
        self.assertTrue(any(road.read(j).remarks() for j in test_base.StoreyTest.CASES.values()))

    def test_line_against_the_road(self):
        """Nothing would count. The road that was turned round after the line was changed by hand."""
        own = trackdir.whole(gt.read(trackdir.original(STOCK, {"strasse": FLAT})), {"strasse": FLAT})["racing_line"]
        back = dict(FLAT, punkte=FLAT["punkte"][::-1])
        j = self.track(back, racing_line=own)
        found = self.messages(j)
        self.assertIn("gegen die Fahrtrichtung", found)
        self.assertIn("„Fahrlinie und Start automatisch“", found)
        self.assertIn(found, trackdir.off_road(road.read(back), j, ["racing_line"]))
        self.assertEqual(trackdir.off_road(road.read(FLAT), dict(j, strasse=FLAT), ["racing_line"]), [])
        hints = []
        self.build(self.track(racing_line=own[:4]), hints)              # and one that does not go round
        self.assertTrue([m for m in hints if "nicht genau einmal" in m], hints)

    def test_lane_without_a_node(self):
        """What the build cannot mend is said, with the place."""
        hints = []
        with mock.patch.object(cells.Cells, "faults", lambda *_: [(9000, 19400), (9100, 19400), (15000, 23000)]):
            self.build(self.track(), hints)
        found, = [m for m in hints if "zählt die Runde nicht" in m]
        self.assertIn("Bei (9000, 19400), (15000, 23000) kann", found)
        with mock.patch.object(cells.Cells, "astray", lambda *_: [(9000, 19400)]):
            self.build(self.track(), hints)
        self.assertTrue([m for m in hints if "Computerfahrer" in m and "(9000, 19400)" in m])

    def test_steep(self):
        def hints(slope):
            out = []
            self.build(self.track(bent(z=lambda x, y: -4000 - (min(max(y, 20500), 23000) - 20500) * slope // 100)), out)
            return [m for m in out if "nicht erprobt" in m]
        self.assertEqual(hints(40), [])
        steep, = hints(70)
        self.assertIn("Steiler als 30°", steep)

    def test_crest(self):
        def hints(slope):
            foot = -8000 + 3200 * slope // 100
            top = bent(z=lambda x, y: -8000 + abs(x - 10086) * slope // 100 if y == 19400 else foot)
            out = []
            self.build(self.track(top), out)
            return [m for m in out if "Kuppe" in m]
        self.assertEqual(hints(12), [])                                     # 7 degrees up, 7 down
        sharp, = hints(20)
        self.assertIn("(10086, 19400)", sharp)
        self.assertIn("eine Kuppe", sharp)                                  # and not the foot on either side


def box(x, y, a=100, b=100):
    return rect(x - a, y - b, x + a, y + b)


class WayRoundTest(FolderTest):
    """What a new track gets by itself keeps away from its obstacles."""

    WIDE = bent(1500)
    THREE = [box(12486, 24600), box(8486, 24600), box(10886, 19400)]

    def bodies(self, j):
        return [b["polygon"] for b in blocks.bodies(j["blocks"])]

    def through(self, built, j):
        return line.crossings(line.to_json(gt.read(built).racing_line(0)), blocks.bodies(j["blocks"]))

    def test_automatic_line_goes_round(self):
        j, hints = self.track(self.WIDE, blocks=self.THREE), []
        built = self.build(j, hints)
        self.assertEqual(self.through(built, j), [])
        self.assertEqual(trackdir.read_json(self.dir), j)
        self.assertEqual([m for m in hints if "Fahrlinie" in m], [])

    def test_hint_names_what_helps(self):
        """Beside an obstacle it is not the curve that has to change."""
        beside = box(12486, 24600)
        for blocks_, there, not_there in ([beside], "Das Hindernis dort", "Kurve"), ([], "Kurve", "Hindernis"):
            out = trackdir._astray_hints([(12900, 24700)], blocks_, False)
            self.assertEqual(len(out), 1)
            self.assertIn(there, out[0])
            self.assertNotIn(not_there, out[0])
        self.assertEqual(len(trackdir._astray_hints([(12900, 24700), (3000, 9000)], [beside], False)), 2)
        self.assertEqual(trackdir._astray_hints([], [beside], False), [])

    def test_the_way_round_for_the_editor(self):
        j = self.track(self.WIDE, blocks=self.THREE)
        t, got = gt.read(self.build(j)), trackdir.detour(STOCK, j)
        self.assertEqual(got["linie"], [[n.x / 1000, -n.y / 1000, -n.z / 1000] for n in t.racing_line(0)])
        self.assertEqual(got["teile"], [[x / 1000, -y / 1000, -z / 1000] for x, y, z, _ in
                                        course.ITEM.iter_unpack(t.chunk(0, 6).payload)])
        self.assertEqual(got["fehler"], [])
        j = self.track(bent(800), blocks=[box(12486, 24600)])
        got = trackdir.detour(STOCK, j)
        self.assertEqual((got["linie"], len(got["fehler"])), ([], 1))
        self.assertRegex(got["fehler"][0], "^Hindernis 1 blockiert .* verschieben oder schmaler machen oder die Straße verbreitern")
        start = road.read(self.track(self.WIDE)["strasse"]).at(0)
        got = trackdir.detour(STOCK, self.track(self.WIDE, blocks=[box(round(start[0]), round(start[1]) + 330)]))
        self.assertEqual(got["fehler"], ["Hindernis 1 steht zu nah an der Startlinie; mindestens 300 davon weg rücken."])
        self.assertEqual(trackdir.detour(None, j), {"linie": [], "teile": [], "fehler": []})
        for bad in ([5], [{"height": 5}], 5):
            self.assertEqual(trackdir.detour(STOCK, self.track(self.WIDE, blocks=bad))["linie"], [])

    def test_overlapping_bodies(self):
        j = self.track(self.WIDE, blocks=[box(12486, 24600), box(12766, 24600)])
        self.assertEqual(self.through(self.build(j), j), [])

    def test_no_room(self):
        got = self.messages(self.track(bent(800), blocks=[box(12486, 24600)]))
        self.assertTrue(got.startswith("Hindernis 1"), got)

    def test_what_is_wrong_with_an_obstacle_comes_first(self):
        got = self.messages(self.track(bent(800), blocks=[box(12486, 24600), rect(9000, 17000, 9200, 17200)]))
        self.assertIn("nicht ganz auf der Straße", got)
        self.assertNotIn("Ausweichen", got)

    def test_line_by_hand_stays(self):
        plain = line.to_json(gt.read(trackdir.original(STOCK, self.track(self.WIDE))).racing_line(0))
        j = self.track(self.WIDE, blocks=self.THREE, racing_line=plain)
        self.assertEqual(line.to_json(gt.read(self.build(j)).racing_line(0)), plain)

    def test_nobody_comes_back_in_an_obstacle(self):
        first = respawn._Entry(*list(respawn.ENTRY.iter_unpack(
            gt.read(trackdir.original(STOCK, self.track(self.WIDE))).chunk(0, 11).payload))[2])
        # in the middle of the place, and under one of its outer figures only, where the line stays as it is
        for x, y, own in ((first.x, first.y, None), (first.x - 240, first.y - 240, "line")):
            j = self.track(self.WIDE, blocks=[box(x, y, 60, 60)])
            if own:
                j["racing_line"] = line.to_json(gt.read(trackdir.original(STOCK, j)).racing_line(0))
            rows = list(respawn.ENTRY.iter_unpack(gt.read(self.build(j)).chunk(0, 11).payload))
            ring, = self.bodies(j)
            for e in [respawn._Entry(*v) for v in rows[1:-1]]:
                u, v = e.dx / 4096, e.dy / 4096
                for beside, ahead in ((0, 0), *dict(respawn.FORMATIONS)[e.word >> 24]):
                    p = e.x + ahead * u + beside * v, e.y + ahead * v - beside * u
                    self.assertFalse(line._in_ring(ring, p), (x, y, p))

    def test_items_beside_obstacles(self):
        plain = course.default_items(road.read(self.WIDE), gt.read(STOCK).chunk(0, 6).payload)
        j = self.track(self.WIDE, blocks=[box(e["x"], e["y"]) for e in plain[2:4]])
        got = [v[:2] for v in course.ITEM.iter_unpack(gt.read(self.build(j)).chunk(0, 6).payload)]
        self.assertEqual(len(got), len(plain))
        for p in got:
            for ring in self.bodies(j):
                self.assertFalse(line._in_ring(ring, p))
                self.assertGreaterEqual(min(line._segment_d2(p, a, b) for a, b in zip(ring, ring[1:] + ring[:1])), 100 ** 2)
        self.assertEqual([p for i, p in enumerate(got) if i not in (2, 3)],
                         [(e["x"], e["y"]) for i, e in enumerate(plain) if i not in (2, 3)])
        j["strasse"] = dict(self.WIDE, teile=plain)
        got = [v[:2] for v in course.ITEM.iter_unpack(gt.read(self.build(j)).chunk(0, 6).payload)]
        self.assertEqual(got, [(e["x"], e["y"]) for e in plain])


class FlyingTest(unittest.TestCase):
    """Where the figures fly the line is built round the obstacles, nothing is moved afterwards."""
    BEES = test_base.stock(**test_base.BEES)

    def test_line_and_cells_belong_together(self):
        flat = dict(FLAT, material=0, wand={"hoehe": 500, "links": False, "rechts": False})
        j = {"strasse": flat, "blocks": [dict(rect(8400, 19300, 8600, 19500), height=1500)]}
        plain, orig = (trackdir.original(self.BEES, k) for k in ({"strasse": j["strasse"]}, j))
        self.assertTrue(base.flies(self.BEES) and base.flies(orig))
        self.assertNotEqual(plain, orig)
        self.assertEqual(trackdir.complete(orig, j)["racing_line"], line.to_json(gt.read(orig).racing_line(0)))
        low = dict(j, blocks=[dict(j["blocks"][0], height=600)])                # they fly over it
        self.assertEqual(trackdir.original(self.BEES, low), plain)
        self.assertEqual(trackdir.original(STOCK, j), trackdir.original(STOCK, {"strasse": j["strasse"]}))


class JetskiTest(FolderTest):
    STOCK = test_base.stock(c13=(1, b".\\jetski4..wed v1\0"))

    def test_it_begins_as_a_canal(self):
        folder = os.path.join(self.dir, "kanal")
        trackdir.new("JETSKI", self.STOCK, "0" * 64, folder)
        j = trackdir.read_json(folder)
        self.assertEqual(j["strasse"]["aussehen"], {"boden": ["bild:muster_wasser"], "wand": ["bild:muster_fliesen"]})
        self.assertEqual(sorted(j["images"]), ["muster_fliesen", "muster_wasser"])
        for name, entry in j["images"].items():                             # just as if chosen in the editor
            self.assertEqual(store.add_pattern(folder, name[7:], j["images"]), (name, entry))

    def test_wide_bows_where_they_fit(self):
        j = {"strasse": FLAT, "blocks": [dict(rect(8400, 19350, 8600, 19550), height=300)]}
        plain, orig = (trackdir.original(self.STOCK, k) for k in ({"strasse": FLAT}, j))
        self.assertNotEqual(plain, orig)
        self.assertEqual(trackdir.complete(orig, j)["racing_line"], line.to_json(gt.read(orig).racing_line(0)))
        wide = dict(j, blocks=[dict(rect(8400, 19040, 8600, 19760), height=300)])     # no room for one: as on foot
        orig = trackdir.original(self.STOCK, wide)
        self.assertEqual(orig, plain)
        with self.assertRaises(line.LineError):
            trackdir.complete(orig, wide)


class CommandTest(FolderTest):
    def setUp(self):
        super().setUp()
        self.disc = os.path.join(self.dir, "disc")
        os.makedirs(self.disc)
        self.cue = synth.make_disc(self.disc, {"MANIACS/TRACK/RATMAZE1.GT": STOCK,
                                               "MANIACS/TRACK/RATMAZE1.TT": test_ghost.stock(),
                                               "SLES_019.21": test_menu.exe(),
                                               "MANIACS/DATA/TRACKSEL.MNG": test_menu.mng(room=1800)})
        self.folder = os.path.join(self.dir, "neu")

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def change(self, **fields):
        j = trackdir.read_json(self.folder)
        j.update(fields)
        trackdir.write_json(os.path.join(self.folder, "track.json"), j)

    def pack(self, *how):
        sha = cli.disc.image_sha256(self.cue)
        old, cli.pack.PAL_DISC_SHA256 = cli.pack.PAL_DISC_SHA256, sha
        self.addCleanup(setattr, cli.pack, "PAL_DISC_SHA256", old)
        mods = os.path.join(self.dir, "mods")
        got = self.run_cli("pack", self.cue, "RATMAZE1", self.folder, "--out", mods, "--id", "a.b", *(how or ("--ersetzen",)))
        return got, os.path.join(mods, "a.b", "1.0.0")

    def test_beside_the_originals_unless_told_otherwise(self):
        self.run_cli("new", self.cue, "RATMAZE1", self.folder)
        other = os.path.join(self.dir, "mods", "x.y", "1.0.0")
        os.makedirs(other)
        with open(os.path.join(other, "manifest.toml"), "w") as fh:
            fh.write('id = "mmr.extra.01"\n')
        for how, want in ((("--name", "Neu"), "mmr.extra.02"), (("--name", "Neu"), "mmr.extra.02"),
                          (("--platz", "9"), "mmr.extra.09")):
            (code, out, err), folder = self.pack(*how)
            self.assertEqual(code, 0, err)
            with open(os.path.join(folder, "manifest.toml"), "rb") as fh:
                m = tomllib.load(fh)
            self.assertEqual([p["id"] for p in m["plugin"]], [want])
            self.assertNotIn("Rekord", out)
        self.change(menue={})
        (code, out, err), folder = self.pack("--name", "Neu")
        self.assertEqual(code, 0, err)
        with open(os.path.join(folder, "manifest.toml"), "rb") as fh:
            self.assertIn("overlay", tomllib.load(fh))

    def test_large_pictures_beside_the_package(self):
        self.run_cli("new", self.cue, "RATMAZE1", self.folder)
        for name, side in (("gross", 1024), ("klein", 64)):
            png.write(os.path.join(self.folder, name + ".png"), side, side, [
                [(x * 255 // side, y * 255 // side, (x * x + y * y * 3) // 700 % 256, 255) for x in range(side)] for y in range(side)])
        images = {n: {"file": n + ".png", "size": [s, s]} for n, s in (("gross", 256), ("klein", 64))}
        strasse = trackdir.read_json(self.folder)["strasse"]
        self.change(images=images, strasse=dict(strasse, aussehen={"boden": ["bild:gross", "bild:klein"]}))
        (code, out, err), folder = self.pack()
        self.assertEqual(code, 0, err)
        there = os.path.join(self.dir, "mods", "a.b-hd")
        names = [n for n in os.listdir(there) if n.startswith("texupload-")]
        self.assertEqual(len(names), 16)
        self.assertEqual({png.size(os.path.join(there, n)) for n in names}, {(512, 128)})
        self.assertTrue(os.path.exists(os.path.join(there, "LIESMICH.txt")))
        with open(os.path.join(folder, "assets", "RATMAZE1.GT"), "rb") as fh:
            built = gt.read(fh.read())
        tiles = {"%016X" % xxh3.hash64(b) for v, _, _ in built.container["blocks"][:1]
                 for b in (v[i:i + vram.TILE] for i in range(0, len(v), vram.TILE))}
        self.assertEqual({n.split("-")[2] for n in names} - tiles, set())           # as the game uploads them
        self.change(strasse=dict(strasse, aussehen={"boden": ["bild:klein"]}))
        self.assertEqual(self.pack()[0][0], 0)
        self.assertFalse(os.path.exists(there))

    def test_new_builds(self):
        self.assertEqual(self.run_cli("new", self.cue, "ratmaze1", self.folder)[0], 0)
        for template, text in (("FLUME", "RATMAZE1"), ("RATMAZE1", "liegt schon eine Strecke")):
            code, _, err = self.run_cli("new", self.cue, template, self.folder)
            self.assertEqual(code, 2)
            self.assertIn(text, err)
        code, out, _ = self.run_cli("build", self.cue, self.folder, "--out", os.path.join(self.dir, "a.GT"))
        self.assertEqual((code, out.count("Speicherkarte")), (0, 0))        # beside the originals it has its own
        for time, count in ((None, ghost.target(LAP, "RATMAZE1") // 4), (2000, 500)):
            if time:
                self.change(strasse=dict(road.oval(), zielzeit=time))
            (code, out, err), folder = self.pack()
            self.assertEqual(code, 0, err)
            self.assertEqual(out.count("Speicherkarte"), 1)
            with open(os.path.join(folder, "manifest.toml"), encoding="utf-8") as fh:
                self.assertIn("RATMAZE1.TT", fh.read())
            with open(os.path.join(folder, "assets", "RATMAZE1.TT"), "rb") as fh:
                data = cli.ghost.mung.parse(fh.read(), "")["blocks"][0][2]
            self.assertEqual(struct.unpack_from("<H", data, ghost.CHUNK.size + 2)[0], count)

    def test_track_selection(self):
        self.run_cli("new", self.cue, "RATMAZE1", self.folder)
        (code, out, err), folder = self.pack()
        self.assertEqual((code, "Streckenauswahl" in out), (0, False), err)
        with open(os.path.join(folder, "manifest.toml"), "rb") as fh:
            m = tomllib.load(fh)
        self.assertEqual([o["file"] for o in m["overlay"]][-2:], ["assets/umriss.bin", "assets/bild.bin"])
        self.assertIn(b"NEU\0RATMAZE1\0".hex(" "), m["patch"][0]["replace"])
        shutil.rmtree(os.path.dirname(folder))
        self.change(menue={"name": "Viel zu lang für diesen Platz"})
        (code, _, err), folder = self.pack()
        self.assertEqual((code, os.path.exists(folder)), (2, False))
        self.assertIn("zu lang für die Streckenauswahl", err)

    def test_bad_target_time(self):
        self.run_cli("new", self.cue, "RATMAZE1", self.folder)
        for time, text in (("16", "zielzeit"), (True, "zielzeit"), (99999, "zu lang")):
            self.change(strasse=dict(road.oval(), zielzeit=time))
            (code, _, err), folder = self.pack()
            self.assertEqual(code, 2)
            self.assertIn(text, err)
            self.assertFalse(os.path.exists(folder))

    def test_line(self):
        self.run_cli("new", self.cue, "RATMAZE1", self.folder)
        path = os.path.join(self.folder, "track.json")
        with open(path, encoding="utf-8") as fh:
            before = fh.read()
        self.assertEqual(self.run_cli("line", self.cue, self.folder)[:2], (0, "0 Umweg-Punkte eingefügt, 0 entfernt\n"))
        with open(path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), before)                             # it stays automatic
        self.change(strasse=FLAT, blocks=[rect(SEAM - 300, 19350, SEAM + 300, 19450)])
        _, out, _ = self.run_cli("build", self.cue, self.folder, "--out", os.path.join(self.dir, "a.GT"))
        self.assertNotIn("läuft durch Hindernis", out)                      # it goes round by itself, and stays so
        self.assertEqual(self.run_cli("line", self.cue, self.folder)[0], 0)
        self.assertNotIn("racing_line", trackdir.read_json(self.folder))
        _, out, _ = self.run_cli("build", self.cue, self.folder, "--out", os.path.join(self.dir, "a.GT"))
        self.assertNotIn("läuft durch Hindernis 1", out)
        self.change(strasse=bent(100))
        code, _, err = self.run_cli("line", self.cue, self.folder)
        self.assertEqual(code, 2)
        self.assertIn("breiter machen", err)


if __name__ == "__main__":
    unittest.main()
