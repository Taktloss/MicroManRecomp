import os
import struct
import sys
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import blocks, bridge, drive, gt, insert, limit, objects, sections, spatial, stand  # noqa: E402
import synth  # noqa: E402
import test_drive  # noqa: E402
from test_drive import GROUND, entry, sq, up  # noqa: E402

RING = [(0, 0), (400, 0), (400, 400), (0, 400)]


def level(z, x0=-100, y0=-100, x1=500, y1=500):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


class OverTest(unittest.TestCase):
    """An obstacle on a floor at z 0, 300 high unless it says otherwise."""

    def over(self, *surfaces, top=-300, base=0, ring=RING):
        got = limit.over(ring, top, base, list(surfaces))
        self.assertEqual(limit.over(ring[::-1], top, base, [s[::-1] for s in surfaces]), got)
        return got

    def test_values(self):
        self.assertEqual((limit.REACH, limit.BELOW, limit.GAP), (1960, 245, 100))

    def test_floor_above(self):
        self.assertEqual(self.over(level(-600)), (-500, None))
        self.assertEqual(self.over(level(-350)), (-300, None))          # never below the upper edge
        self.assertEqual(self.over(level(-400)), (-300, None))
        self.assertEqual(self.over(level(-401)), (-301, None))

    def test_reach(self):
        self.assertEqual(self.over(level(-300 - 1960)), (-300 - 1860, None))
        self.assertEqual(self.over(level(-300 - 1961)), (None, None))

    def test_lower_of_two(self):
        for two in ((level(-600), level(-1200)), (level(-1200), level(-600))):
            self.assertEqual(self.over(*two), (-500, None))

    def test_ramp(self):
        # -500 at x -100 to -1100 at x 500: the lowest point over the outline is at x 0
        ramp = [(-100, -100, -500), (500, -100, -1100), (500, 500, -1100), (-100, 500, -500)]
        self.assertEqual(self.over(ramp), (-500, None))
        self.assertEqual(self.over(ramp, top=-599), (-599, None))       # above by 1 there
        self.assertEqual(self.over(ramp, top=-600), (None, 0))

    def test_passes_through(self):
        self.assertEqual(self.over(level(-300)), (None, 0))
        self.assertEqual(self.over(level(-600), level(-200)), (-500, 1))        # the one above it counts all the same
        self.assertEqual(self.over(level(-200), level(-280), level(-350)), (-300, 0))
        self.assertEqual(self.over(level(-76)), (None, 0))
        self.assertEqual(self.over(level(-600), level(-75)), (-500, None))      # what it stands on
        self.assertEqual(self.over(level(500)), (None, None))

    def test_floor_it_stands_on(self):
        # a road up to a step higher belongs to it, also when the wall is lower still
        for z in (-60, -75):
            self.assertEqual(self.over(level(z), top=-50), (None, None))
            self.assertEqual(self.over(level(z), level(-600), top=-50), (-500, None))
        self.assertEqual(self.over(level(-76), top=-50), (-50, None))

    def test_flush_beside_a_rotated_floor(self):
        # turned by 3 on 10; the rounded corners lie a fraction inside
        deck = [(0, 0, -400), (1000, 300, -400), (700, 1300, -400), (-300, 1000, -400)]
        beside = [(202, 61), (799, 240), (888, -52), (291, -231)]
        self.assertEqual(self.over(deck, ring=beside, top=-754), (None, None))
        self.assertEqual(self.over(deck, level(-1200, -500, -500, 1500, 1500), ring=beside, top=-754), (-1100, None))
        self.assertEqual(self.over(deck, ring=beside), (None, None))            # nor is it over the wall

    def test_counts_from_more_than_the_margin(self):
        for x, i, z in ((398, None, None), (397, 0, -500)):
            self.assertEqual(self.over(level(-200, x, -100, 900)), (None, i))
            self.assertEqual(self.over(level(-600, x, -100, 900)), (z, None))

    def test_edge_in_common_only(self):
        for x0, x1 in ((400, 900), (-900, 0), (401, 900)):
            self.assertEqual(self.over(level(-600, x0, -100, x1)), (None, None))
        self.assertEqual(self.over(level(-600, 390, -100, 900)), (-500, None))

    def test_part_of_the_outline(self):
        ell = [(0, 0), (400, 0), (400, 100), (100, 100), (100, 400), (0, 400)]
        self.assertEqual(self.over(level(-600, 100, 100), ring=ell), (None, None))      # in its notch
        self.assertEqual(self.over(level(-600, 90, 100), ring=ell), (-500, None))

    def test_surface_without_area(self):
        self.assertEqual(self.over(level(-600, 100, 0, 100, 400)), (None, None))


class ApplyTest(unittest.TestCase):
    """A track with a level floor at GROUND, over x/y 0..4096."""
    WALL = (1200, 1200, GROUND - 754, 1500, 1500, GROUND)

    def wall(self, pay, bbox, field=0x40):
        """pay with a wall as the original tracks have them, over the rectangle of its box."""
        x0, y0, _, x1, y1, z = bbox
        pay, (off,) = insert.add_polys(pay, 0, [gt.Poly(4, synth.poly4([(x0, y0, z), (x0, y1, z), (x1, y0, z),
                                                                        (x1, y1, z)]))])
        pay = objects.add_box(pay, 0, [(off, 4, k) for k in range(4)], bbox)
        if field != 0x40:
            o = objects.read(pay)[-1]
            pay = bytearray(pay)
            struct.pack_into("<II", pay, o.offset + 0x3C, 0x44, 0x44 if field is None else 0)
        return bytes(pay)

    def build(self, pay, boxes=(), entries=()):
        """(payload as trackdir gives it to limit.apply, that with the limits, the hints)."""
        boxes, entries, errors, made = list(boxes), list(entries), [], []
        count = [struct.unpack_from("<H", pay, s.offset + 0x9E)[0] for s in spatial.sections(pay)]
        source = gt.Geometry(pay)
        pay = blocks.apply(pay, boxes, errors)
        pay = drive.apply(pay, entries, 3, errors, test_drive.PATTERNS, test_drive.NODES, made)
        pay = blocks.apply(pay, boxes, errors, None, made, source, entries)
        self.assertEqual(errors, [])
        out, hints = limit.apply(pay, boxes, entries, count)
        self.assertEqual(len(out), len(pay))
        return pay, out, hints

    def changed(self, before, after):
        """{(section, index): new highest z of the box}; nothing else may have changed."""
        out, bare = {}, bytearray(after)
        for a, b in zip(objects.read(before), objects.read(after)):
            if a.bbox != b.bbox:
                out[a.section, a.index] = b.bbox[2]
                bare[a.offset + 4:a.offset + 6] = before[a.offset + 4:a.offset + 6]
        self.assertEqual(bytes(bare), before)
        return out

    @staticmethod
    def box_at(x, y, n=300, height=300, **kw):
        return dict({"polygon": [[x, y], [x + n, y], [x + n, y + n], [x, y + n]], "height": height,
                     "visible": False}, **kw)

    def test_obstacle_below_a_floor(self):
        pay, out, hints = self.build(test_drive.payload(), [self.box_at(1200, 1200), self.box_at(3000, 3000)],
                                     [entry("deck", sq(1000, 1000, GROUND - 600), offen=True)])
        self.assertEqual((self.changed(pay, out), hints), ({(0, 1): GROUND - 500 + 1960}, []))

    def test_obstacle_in_several_pieces(self):
        # one limit for all of them, also for those beside the floor
        ell = {"polygon": [[900, 1200], [1500, 1200], [1500, 1500], [1000, 1500], [1000, 2500], [900, 2500]],
               "height": 300, "visible": False}
        pay, out, _ = self.build(test_drive.payload(), [ell], [entry("deck", sq(1000, 1000, GROUND - 600), offen=True)])
        self.assertEqual(self.changed(pay, out), {(0, 1): GROUND + 1460, (0, 2): GROUND + 1460})

    def test_original_wall(self):
        base = self.wall(test_drive.payload(), self.WALL)
        pay, out, hints = self.build(base, (), [entry("deck", sq(1000, 1000, GROUND - 1000), offen=True)])
        self.assertEqual((self.changed(pay, out), hints), ({(0, 1): GROUND - 900 + 1960}, []))
        # it passes through, does not reach so far, stands beside it
        for z, x in ((GROUND - 600, 1000), (GROUND - 754 - 1961, 1000), (GROUND - 1000, 1500)):
            pay, out, hints = self.build(base, (), [entry("deck", sq(x, 1000, z), offen=True)])
            self.assertEqual((out, hints), (pay, []))

    def test_original_wall_through_a_ramp_below_a_floor(self):
        # RATMAZE1: it passes through the foot of a ramp; the slab further up is free of it all the same
        base = self.wall(test_drive.payload(), self.WALL)
        ramp = entry("rampe", up([(1000, 1000, GROUND), (2000, 1000, -600), (2000, 2000, -600), (1000, 2000, GROUND)]))
        slab = entry("deck", sq(1000, 1000, GROUND - 754 - 600), offen=True)
        pay, out, hints = self.build(base, (), [ramp, slab])
        self.assertEqual((self.changed(pay, out), hints), ({(0, 1): GROUND - 1254 + 1960}, []))
        pay, out, hints = self.build(base, (), [ramp])
        self.assertEqual((out, hints), (pay, []))

    def test_original_wall_of_several_polygons(self):
        # an L of two polygons: its box is larger than the wall
        pay, top = test_drive.payload(), GROUND - 754
        rects = (1200, 1200, 1800, 1400), (1200, 1400, 1400, 1800)
        pay, offs = insert.add_polys(pay, 0, [gt.Poly(4, synth.poly4([(x, y, GROUND) for x, y in (
            (x0, y0), (x0, y1), (x1, y0), (x1, y1))])) for x0, y0, x1, y1 in rects])
        base = objects._base(spatial.sections(pay)[0])
        first, second = (objects._chain_tree([(off, 4, k) for k in range(4)], base) for off in offs)
        nodes = [(i, flags & ~0x08, a, 4) for i, flags, a, _ in first]          # beside the first: on to the second
        nodes += [(i, flags, a if flags & 4 else a + 4, b) for i, flags, a, b in second]
        head = bytearray(objects.BOX_HEAD)
        struct.pack_into("<hhh", head, 0, 1200, 1200, top)
        struct.pack_into("<hhh", head, 8, 1800, 1800, GROUND)
        struct.pack_into("<I", head, 0x40, len(head))
        pay = objects.add_object(pay, 0, head, nodes)
        self.assertEqual(len(objects.read(pay)[-1].leaves), 2)
        for x, y, over in ((1400, 1400, False), (1450, 1250, True), (1250, 1450, True)):    # the notch, either leaf
            before, out, _ = self.build(pay, (), [entry("deck", sq(x, y, GROUND - 1000, 300), offen=True)])
            self.assertEqual(self.changed(before, out), {(0, 1): GROUND - 900 + 1960} if over else {})
        # through a floor with one leaf, below another one with the other
        before, out, _ = self.build(pay, (), [entry("a", sq(1600, 1200, GROUND - 400, 200)),
                                              entry("b", sq(1200, 1600, GROUND - 1000, 200), offen=True)])
        self.assertEqual(self.changed(before, out), {(0, 1): GROUND - 900 + 1960})

    def test_original_walls_can_be_left_alone(self):
        base = self.wall(test_drive.payload(), self.WALL)
        with unittest.mock.patch.object(limit, "ORIGINAL", ()):
            pay, out, _ = self.build(base, (), [entry("deck", sq(1000, 1000, GROUND - 1000), offen=True)])
        self.assertEqual(out, pay)

    def test_original_wall_below_an_original_floor(self):
        base = test_drive._section(0, planes=[synth.plane(GROUND, (0, 0, 4096, 4096)),
                                              synth.plane(GROUND - 1000, (1000, 1000, 1000, 1000))])
        pay, out, _ = self.build(self.wall(base, self.WALL), (), [entry("deck", sq(3000, 3000, GROUND - 1000))])
        self.assertEqual(out, pay)

    def test_original_with_a_cap(self):
        for field in (0x3C, None):                  # the cap alone, and with a wall chain
            base = self.wall(test_drive.payload(), self.WALL, field)
            self.assertIn(0x3C, objects.read(base)[1].trees)
            pay, out, _ = self.build(base, (), [entry("deck", sq(1000, 1000, GROUND - 1500))])
            self.assertEqual(out, pay)

    def test_other_types_stay(self):
        for kind in (6, 7):
            base = bytearray(self.wall(test_drive.payload(), self.WALL))
            at = objects.read(bytes(base))[1].offset + 6
            base[at] = base[at] & 0x80 | kind
            pay, out, _ = self.build(bytes(base), (), [entry("deck", sq(1000, 1000, GROUND - 1000), offen=True)])
            self.assertEqual(out, pay)

    def test_two_storeys(self):
        es = [entry("unten", sq(1000, 1000, -700), offen=True), entry("oben", sq(1000, 1000, -1700), offen=True)]
        pay, out, hints = self.build(test_drive.payload(), [
            self.box_at(1200, 1200, boden="oben"), self.box_at(1200, 1200, boden="unten"), self.box_at(1200, 1200)], es)
        tops = {o.bbox[2]: (o.section, o.index) for o in objects.read(pay) if list(o.trees) == [0x40]}
        self.assertEqual(self.changed(pay, out), {tops[-1000]: -1600 + 1960, tops[GROUND - 300]: -600 + 1960})
        self.assertEqual(hints, [])

    def test_obstacle_on_a_ramp(self):
        # its own floor rises by more than a step under it, and is not what it passes through
        ramp = entry("rampe", up([(1000, 1000, GROUND), (2000, 1000, -600), (2000, 2000, -600), (1000, 2000, GROUND)]))
        for more, z in ((), None), ((entry("oben", sq(1000, 1000, -1500), offen=True),), -1400 + 1960):
            pay, out, hints = self.build(test_drive.payload(), [self.box_at(1200, 1200, boden="rampe")], [ramp, *more])
            self.assertEqual((list(self.changed(pay, out).values()), hints), ([z] if z else [], []))

    def test_passes_through(self):
        es = [entry("neben", sq(3000, 3000, -400)), entry("deck", sq(1000, 1000, GROUND - 600), offen=True)]
        pay, out, hints = self.build(test_drive.payload(), [self.box_at(3000, 100), self.box_at(1200, 1200, height=754)],
                                     es)
        self.assertEqual((out, hints), (pay, ["Hindernis 2 ragt durch deck und sperrt auch oben."]))

    def test_through_one_storey_below_the_other(self):
        # the hint about the lower one, and the upper one is free
        es = [entry("unten", sq(1000, 1000, -700), offen=True), entry("oben", sq(1000, 1000, -1700), offen=True)]
        pay, out, hints = self.build(test_drive.payload(), [self.box_at(1200, 1200, height=754)], es)
        self.assertEqual((self.changed(pay, out), hints),
                         ({(0, 1): -1600 + 1960}, ["Hindernis 1 ragt durch unten und sperrt auch oben."]))

    def test_below_an_original_road(self):
        def track(z):
            return test_drive._section(0, planes=[synth.plane(0, (0, 0, 4096, 4096)),
                                                  synth.plane(z, (1000, 1000, 1000, 1000))])
        box = self.box_at(1200, 1200, height=754)
        want = {"section": 0}
        deck = [entry("deck", sq(1000, 1000, -754 - 900), offen=True)]
        # FROZENPO: the road 512 over the floor, through which it passes; no hint about what is not the user's
        for z, own, new in ((-512, None, {}), (-610, deck, {(0, 2): -1554 + 1960}),
                            (-1570, None, {(0, 2): -1470 + 1960})):                                     # BATH
            base = track(z)
            surfaces = [r for r, _ in sections.Ground(base).over((1200, 1200), (1500, 1500))]
            self.assertEqual(len(surfaces), 2)
            got = objects.add_box(*self.carried(base, box), (1200, 1200, -754, 1500, 1500, 0))
            with unittest.mock.patch.object(blocks, "_ground_under", lambda *a: (0, 0, None)):
                out, hints = limit.apply(got, [dict(box, **want)], own, [2])
            self.assertEqual((self.changed(got, out), hints), (new, []))

    @staticmethod
    def carried(pay, box):
        """The arguments of objects.add_box before the box, for a square obstacle at z 0."""
        rings, edges = blocks.carriers(blocks.decompose(box["polygon"])[0])
        pay, offs = insert.add_polys(pay, 0, [blocks._carrier_poly(r, 0) for r in rings])
        return pay, 0, [(offs[j], 4, k) for j, k in edges]

    def test_highest_value(self):
        with unittest.mock.patch.object(limit, "over", lambda *a: (31000, None)):
            pay, out, _ = self.build(test_drive.payload(), [self.box_at(1200, 1200)])
            self.assertEqual(self.changed(pay, out), {(0, 1): 32767})

    # ---- walls that stick out from under the floor of their limit ----

    BESIDE = ("Hindernis %d ragt unter %s hervor: Daneben kann man es überspringen. In zwei Hindernisse teilen, eines "
              "darunter und eines daneben.")
    WALL_BESIDE = ("Originalwand bei (%d, %d) ragt unter %s hervor: Daneben kann man sie überspringen. %s mindestens 710 "
                   "über %s legen, wenn das nicht sein soll.")

    def said(self, boxes, *entries, pay=None):
        return self.build(test_drive.payload() if pay is None else pay, boxes, entries)[2]

    def test_sticks_out(self):
        def deck(z, **kw):
            return entry("deck", sq(1000, 1000, GROUND - z), **dict({"offen": True}, **kw))
        out, text = self.box_at(1900, 1200), [self.BESIDE % (1, "deck")]
        self.assertEqual(self.said([out], deck(600)), text)
        self.assertEqual(self.said([out], deck(709)), text)
        self.assertEqual(self.said([out], deck(710)), [])               # the limit is higher than a figure jumps
        self.assertEqual(self.said([self.box_at(1200, 1200)], deck(600)), [])
        self.assertEqual(self.said([self.box_at(3000, 1200), out], deck(600)), [self.BESIDE % (2, "deck")])
        self.assertEqual(self.said([out], deck(350)), text)             # the limit is the upper edge
        self.assertEqual(self.said([out], deck(2300)), [])              # no limit

    def test_flush_with_the_edge(self):
        deck = entry("deck", sq(1000, 1000, GROUND - 600), offen=True)
        for x, hints in ((1700, []), (1702, []), (1703, [self.BESIDE % (1, "deck")])):
            self.assertEqual(self.said([self.box_at(x, 1200)], deck), hints)

    def test_below_two_floors_together(self):
        a = entry("a", sq(1000, 1000, GROUND - 600), offen=True)
        for z, hints in ((600, []), (640, []), (1200, [self.BESIDE % (1, "a")])):       # 1200: room to jump under it
            self.assertEqual(self.said([self.box_at(1900, 1200)], a, entry("b", sq(2000, 1000, GROUND - z), offen=True)),
                             hints)

    def test_below_a_ramp(self):
        # its underside is level, from its lowest point on; that of a solid one is the ground
        rise = up([(1000, 1000, GROUND - 600), (2000, 1000, GROUND - 1500), (2000, 2000, GROUND - 1500),
                   (1000, 2000, GROUND - 600)])
        for kw in ({"offen": True}, {}):
            self.assertEqual(self.said([self.box_at(1000, 1200)], entry("rampe", rise, **kw)), [])
            self.assertEqual(self.said([self.box_at(900, 1200)], entry("rampe", rise, **kw)), [self.BESIDE % (1, "rampe")])

    def test_storey_sticks_out(self):
        # on an own floor the height counts from there
        es = [entry("unten", sq(1000, 1000, -700), offen=True), entry("oben", sq(1500, 1000, -1300), offen=True)]
        self.assertEqual(self.said([self.box_at(1400, 1200, boden="unten")], *es), [self.BESIDE % (1, "oben")])

    def test_original_wall_sticks_out(self):
        pay = self.wall(test_drive.payload(), (1200, 1200, GROUND - 300, 1501, 1500, GROUND))
        text = [self.WALL_BESIDE % (1350, 1350, "deck", "deck", "den Boden der Wand")]
        for x, z, hints in ((1300, 600, text), (1300, 709, text), (1300, 710, []), (1000, 600, []), (1600, 600, [])):
            self.assertEqual(self.said((), entry("deck", sq(x, 1000, GROUND - z), offen=True), pay=pay), hints)

    def test_split_along_a_slanting_edge(self):
        # as the hint says: the rounded corners of the outer part still lie a fraction under the deck
        deck = entry("deck", up([(1500, 1000, GROUND - 600), (1200, 2000, GROUND - 600), (2116, 2275, GROUND - 600),
                                 (2416, 1275, GROUND - 600)]), offen=True)
        for y in range(1400, 1410):
            a, b = [[round(1500 - 0.3 * (v - 1000)), v] for v in (y, y + 301)]
            for ys in ((0, 1), (1, 0)):
                parts = [{"polygon": [a, [x, y], [x, y + 301], b], "height": 300, "visible": False} for x in (1700, 1100)]
                parts = [parts[k] for k in ys]
                pay, out, hints = self.build(test_drive.payload(), parts, [deck])
                self.assertEqual((self.changed(pay, out), hints), ({(0, 1 + ys.index(0)): GROUND - 500 + 1960}, []))
        whole = {"polygon": [[1100, 1400], [1700, 1400], [1700, 1701], [1100, 1701]], "height": 300, "visible": False}
        self.assertEqual(self.said([whole], deck), [self.BESIDE % (1, "deck")])

    def test_through_a_floor_and_sticks_out(self):
        # a figure on the floor it passes through starts higher than on that of the wall
        low = entry("unten", sq(1000, 1000, GROUND - 600), offen=True)
        box, through = self.box_at(1200, 1200, height=754), "Hindernis 1 ragt durch unten und sperrt auch oben."
        wall = self.wall(test_drive.payload(), (1200, 1200, GROUND - 754, 1500, 1500, GROUND))
        text = self.WALL_BESIDE % (1350, 1350, "oben", "oben", "unten")
        for x, z, out in ((1350, 400, True), (1350, 709, True), (1350, 710, False), (1000, 400, False)):
            high = entry("oben", sq(x, 1000, GROUND - 600 - z), offen=True)
            self.assertEqual(self.said([box], low, high), [through] + [self.BESIDE % (1, "oben")] * out)
            self.assertEqual(self.said((), low, high, pay=wall), [text] * out)
        # beside that floor or at most its margin inside it does not count
        for x, out in ((1498, False), (1497, True)):
            low, high = entry("unten", sq(x, 1000, GROUND - 600), offen=True), entry(
                "oben", sq(1350, 1000, GROUND - 1000), offen=True)
            self.assertEqual(self.said((), low, high, pay=wall), [text] * out)

    @staticmethod
    def ramp_and_slab(h):
        """Rings of a ramp over x 1000 to 1600 and the slab behind it, h over the ground, from y 1350 on."""
        z = GROUND - h
        return (up([(1000, 1350, GROUND), (1600, 1350, z), (1600, 2350, z), (1000, 2350, GROUND)]),
                sq(1600, 1350, z))

    def test_through_the_ramp_of_the_same_bridge(self):
        # its ramp is no place to jump from over the wall below its slab: nobody gets there from beside the bridge
        for h, tall, out in ((600, 300, True), (1000, 754, False)):
            ramp, slab = self.ramp_and_slab(h)
            pay = self.wall(test_drive.payload(), (1200, 1200, GROUND - tall, 1800, 1500, GROUND))
            box = {"polygon": [[1200, 1200], [1800, 1200], [1800, 1500], [1200, 1500]], "height": tall, "visible": False}
            for es, foot, deck in (([entry("bruecke", ramp, slab, offen=True)], "bruecke", "bruecke"),
                                   ([entry("rampe", ramp, offen=True), entry("deck", slab, offen=True)], "rampe", "deck"),
                                   ([entry("deck", slab, offen=True), entry("rampe", ramp)], "rampe", "deck")):
                text = self.WALL_BESIDE % (1500, 1350, deck, deck, "den Boden der Wand")
                self.assertEqual(self.said((), *es, pay=pay), [text] * out)
                self.assertEqual(self.said([box], *es), ["Hindernis 1 ragt durch %s und sperrt auch oben." % foot]
                                 + [self.BESIDE % (1, deck)] * out)

    def test_storeys_of_one_entry_are_two_bridges(self):
        # they do not hang together: from the lower one figures still jump
        es = [entry("beide", sq(1000, 1000, GROUND - 600), sq(1350, 1000, GROUND - 1000), offen=True)]
        self.assertEqual(bridge.groups(drive.faces(es)), [[0], [1]])
        wall = self.wall(test_drive.payload(), (1200, 1200, GROUND - 754, 1500, 1500, GROUND))
        self.assertEqual(self.said((), *es, pay=wall),
                         [self.WALL_BESIDE % (1350, 1350, "beide", "beide", "die Fläche darunter")])
        self.assertEqual(self.said([self.box_at(1200, 1200, height=754)], *es), [
            "Hindernis 1 ragt durch beide und sperrt auch oben.", self.BESIDE % (1, "beide")])

    def test_through_an_original_road_and_sticks_out(self):
        # FROZENPO: the limit is high over the floor of the wall, but not over the road
        base = test_drive._section(0, planes=[synth.plane(0, (0, 0, 4096, 4096)),
                                              synth.plane(-610, (1000, 1000, 1000, 1000))])
        box, bbox = self.box_at(1200, 1200, height=754), (1200, 1200, -754, 1500, 1500, 0)
        pay = objects.add_box(*self.carried(base, box), bbox)
        text = self.WALL_BESIDE % (1350, 1350, "deck", "deck", "die Originalstraße")
        for x, z, out in ((1350, 350, True), (1350, 709, True), (1350, 710, False), (1000, 350, False)):
            deck = [entry("deck", sq(x, 1000, -610 - z), offen=True)]
            with unittest.mock.patch.object(blocks, "_ground_under", lambda *a: (0, 0, None)):
                self.assertEqual(limit.apply(pay, [box], deck, [2])[1], [self.BESIDE % (1, "deck")] * out)
            self.assertEqual(limit.apply(pay, [], deck, [3])[1], [text] * out)

    def test_sticks_out_below_an_original_road(self):
        for x, hints in ((1000, []), (1300, [self.BESIDE % (1, "der Originalstraße")])):
            pay = test_drive._section(0, planes=[synth.plane(0, (0, 0, 4096, 4096))])
            pay = objects.add_box(*self.carried(pay, self.box_at(1200, 1200)), (1200, 1200, -300, 1500, 1500, 0))
            ring = [(x, 1000, -600), (x + 1000, 1000, -600), (x + 1000, 2000, -600), (x, 2000, -600)]
            with unittest.mock.patch.object(stand.Ground, "over", lambda *a: [(ring, (0, 0, 1))]):
                self.assertEqual(limit.apply(pay, [self.box_at(1200, 1200)], None, [1])[1], hints)

    def test_nothing_to_do(self):
        pay = self.wall(test_drive.payload(), self.WALL)
        for boxes, entries in ((None, None), ([], []), (5, 5)):
            self.assertEqual(limit.apply(pay, boxes, entries, [2, 0]), (pay, []))


if __name__ == "__main__":
    unittest.main()
