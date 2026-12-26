import itertools
import os
import struct
import sys
import unittest
import unittest.mock
from fractions import Fraction

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "blender"))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import bridge, decor, drive, gt, ground, headroom, insert, objects, sections, spatial  # noqa: E402
from mmtrack_blender import convert  # noqa: E402
import synth  # noqa: E402
import test_decor  # noqa: E402

GROUND = -100
TOP = GROUND - 400
UPPER = (-1000, -1000, -2000, -1000)        # z of the section corners 0-3
LOWER = (10, 20, 35, 30)                    # z of the section corners 4-7
CAP = [(100, 100, -100), (300, 100, -100), (100, 300, -100), (300, 300, -100)]    # as the game stores a cap


# surface types (chunk 20): 0 none, 1 deadly everywhere, 2 deadly in the parts of column 3, 3 jump
PATTERNS = bytes(64) + b"\x01" * 64 + bytes([0, 0, 0, 44, 0, 0, 0, 0]) * 8 + b"\x2d" * 64


# racing line: a ring of 8 nodes
NODES = [gt.RacingNode(0, 0, 0, 0, (i + 1) % 8, -1, 0, 0, 0) for i in range(8)]


def _flagged(raw, flags):
    raw = bytearray(raw)
    struct.pack_into("<H", raw, 0x1E, flags)
    return bytes(raw)


def _cell2(c):
    flags, node, pattern = c if isinstance(c, tuple) else (0, 0, c)
    return bytes([flags, 0, node, pattern, 0, 0, 0, 0])


def _section(x0, quads=True, planes=None, grid2=(-1000, -1000, 1024, 1024, 8, 6), low=GROUND, search=1, cells2=None):
    """Grid of 3 x 2 x 2 cells from (x0, 0) to (x0 + 6144, 4096), z -4096..0; plane at GROUND under x0..x0 + 4096.
    grid2: second grid (x, y from x0, cell width, height, columns, rows) at height low; search: +0xC2,
    whether the game's search over all sections looks at it; cells2: {cell: pattern}, or one for all cells;
    instead of a pattern also (flags, node, pattern)."""
    cells = {7: [_flagged(synth.poly0([(x0 + 2100 + x, y, z) for x, y, z in CAP[:3]]), 0x5041)]}
    if quads:
        cells[6] = [_flagged(synth.poly4([(x0 + x, y, z) for x, y, z in CAP]), 0x5041)]
    if planes is None:
        planes = [synth.plane(GROUND, (x0, 0, 4096, 4096))]
    count = grid2[4] * grid2[5]
    patterns = cells2 if isinstance(cells2, dict) else dict.fromkeys(range(count), cells2 or 0)
    p = bytearray(synth.section((3, 2, 2), cells, translation=(-x0, 0, 4096), objects=planes,
                                grid2=b"".join(_cell2(patterns.get(k, 0)) for k in range(count))))
    for k, z in enumerate(UPPER + LOWER):
        struct.pack_into("<hhh", p, 0x5C + 8 * k, x0 + 6144 * (k & 1), 2048 * (k & 2), z)
    struct.pack_into("<4H", p, 0xB0, *grid2[2:])
    struct.pack_into("<4h", p, 0xBC, -grid2[0], -grid2[1], -4096 - low, search)
    return bytes(p)


def payload(**kw):
    """Section 0 at x 0 with a type-3 plane, section 1 at x 20000 without any object."""
    return _section(0, **kw) + _section(20000, planes=())


def up(pts):
    """Ring as Blender exports a face seen from above: clockwise in the game's x/y."""
    pts = [list(p) for p in pts]
    a = sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))
    return pts if a < 0 else pts[::-1]


def sq(x, y, z, n=1000):
    return up([(x, y, z), (x + n, y, z), (x + n, y + n, z), (x, y + n, z)])


def entry(name, *rings, **kw):
    return dict({"name": name, "faces": [{"v": r} for r in rings]}, **kw)


def run(*entries, pay=None, materials=3, patterns=PATTERNS):
    pay = payload() if pay is None else pay
    errors = []
    return pay, drive.apply(pay, list(entries), materials, errors, patterns, NODES), errors


def make_gt(geo):
    return synth.make_gt(geo=geo, nodes=[(0, 0, 0, n.next) for n in NODES],
                         extra_chunks=[synth.chunk(20, len(PATTERNS) // 64, PATTERNS)])


def build_hints(gtb, j):
    """The hints of a build of the .GT bytes with the "befahrbar" and "floors" of track.json j."""
    t, chosen, errors = gt.read(gtb), [], []
    pay, patterns, nodes = t.chunk(0, 0).payload, t.chunk(0, 20).payload, t.racing_line(0)
    pay = objects.set_floors(pay, j.get("floors", []), errors)
    drive.apply(pay, j.get("befahrbar"), 3, errors, patterns, nodes, chosen)
    found = drive.check_bridges(pay, chosen, patterns, nodes, errors)
    assert not errors, errors
    return list(drive.step_hints(pay, j.get("befahrbar"), chosen, patterns, nodes, found).values())


def new_objects(before, after):
    old = {(o.section, o.index) for o in objects.read(before)}
    return [o for o in objects.read(after) if (o.section, o.index) not in old]


def carrier(out, o):
    return objects._poly_at(gt.Geometry(out))[o.refs[0]]


def corners(p, section):
    s = spatial.sections(p)[section]
    return tuple(struct.unpack_from("<h", p, s.offset + 0x60 + 8 * k)[0] for k in range(8))


class ChainTest(unittest.TestCase):
    def test_cap_chain(self):
        self.assertEqual(drive.cap_chain(7, 4), [(7, 0x144, -1, 1), (7, 0x45, -1, 2), (7, 0x46, -1, 3), (7, 0x16F, -1, 7)])
        self.assertEqual(drive.cap_chain(7, 3), [(7, 0x104, -1, 1), (7, 0x05, -1, 2), (7, 0x2E, -1, 7)])
        self.assertEqual(drive.cap_chain(0x8000, 3)[-1], (0x8000, 0x2E, -1, -0x8000))

    def test_surface_word(self):
        self.assertEqual(drive.surface_word(45, 2), 0xC000 | 2 << 6 | 45)


class FacesTest(unittest.TestCase):
    def rings(self, *rings):
        errors = []
        return drive.drivable_faces(entry("x", *rings), "Befahrbar x", errors), errors

    def cube(self):
        """Blender's own cube (vertex and face order of primitive_cube_add), 1 x 1 x 1, through the export."""
        verts = [(x, y, z) for x in (0.0, 1.0) for y in (-1.0, 0.0) for z in (0.1, 1.1)]
        rings = [[0, 1, 3, 2], [2, 3, 7, 6], [6, 7, 5, 4], [4, 5, 1, 0], [2, 6, 4, 0], [7, 3, 1, 5]]
        m = convert.MeshData("mm_drive_q", verts, rings, uv=[None] * 6, material=[None] * 6)
        return convert.drive_from_meshes({}, [m], {})[0]

    def test_blender_cube_top_only(self):
        errors = []
        got = drive.drivable_faces(self.cube(), "Befahrbar q", errors)
        self.assertEqual(errors, [])
        self.assertEqual([sorted(r) for r in got],
                         [[(0, 0, -1100), (0, 1000, -1100), (1000, 0, -1100), (1000, 1000, -1100)]])

    def test_box_mesh_top_only(self):
        pay, out, e = run(self.cube())
        self.assertEqual(e, [])
        self.assertEqual([o.bbox for o in new_objects(pay, out)], [(0, 0, -1100, 1000, 1000, GROUND)])

    def test_slope_limit(self):
        # 60 degrees: rise 1732 on 1000 is just under, 1733 just over
        self.assertEqual(len(self.rings(up([(0, 0, 0), (1000, 0, -1732), (1000, 900, -1732), (0, 900, 0)]))[0]), 1)
        self.assertEqual(self.rings(up([(0, 0, 0), (1000, 0, -1733), (1000, 900, -1733), (0, 900, 0)]))[0], [])

    def test_bent_quad_split(self):
        ring = up([(0, 0, 0), (1000, 0, 0), (1000, 1000, -300), (0, 1000, 0)])
        got, e = self.rings(ring)
        self.assertEqual(e, [])
        p = [tuple(v) for v in ring]
        self.assertEqual([sorted(r) for r in got], [sorted([p[0], p[1], p[2]]), sorted([p[0], p[2], p[3]])])

    def test_rounded_quad_stays_quad(self):
        got, _ = self.rings(up([(0, 0, 0), (1000, 0, -100), (1000, 1000, -101), (0, 1000, 0)]))
        self.assertEqual([len(r) for r in got], [4])

    def test_tapered_quad_split(self):
        # flat on corners 1-2-3, but the game takes the height from the corners 1, 2, 4: 100 off at corner 3
        ring = [[0, 10, 1], [1000, 1000, 0], [1000, 0, 0], [0, 0, 0]]
        self.assertEqual([len(r) for r in self.rings(ring)[0]], [3, 3])
        for k in range(4):              # wherever the ring starts, a quad's corners lie on its stored plane
            for r in self.rings(ring[k:] + ring[:k])[0]:
                if len(r) == 4:
                    n = sections._normal(r[0], r[1], r[3])
                    off = sum(n[i] * (r[2][i] - r[0][i]) for i in range(3))
                    self.assertLessEqual(off * off, sum(v * v for v in n))

    def test_rounded_rectangles_stay_quads(self):
        for i in range(4):
            for d in (-1, 1):
                for slope in (0, -500):
                    p = [[0, 0, 0], [1000, 0, slope], [1000, 700, slope], [0, 700, 0]]
                    p[i][2] += d
                    self.assertEqual([len(r) for r in self.rings(up(p))[0]], [4], p)

    def test_concave_quad_covers_only_itself(self):
        for k in range(4):              # the reflex corner at every place of the ring
            ring = up([(0, 0, 0), (1000, 0, 0), (300, 300, 0), (0, 1000, 0)])
            got, e = self.rings(ring[k:] + ring[:k])
            self.assertEqual(e, [])
            self.assertEqual([len(r) for r in got], [3, 3])
            area = sum(abs((r[1][0] - r[0][0]) * (r[2][1] - r[0][1]) - (r[1][1] - r[0][1]) * (r[2][0] - r[0][0]))
                       for r in got)
            self.assertEqual(area, 600000)

    def test_straight_corner(self):
        for k in range(4):
            ring = up([(0, 0, 0), (500, 0, 0), (1000, 0, 0), (0, 1000, 0)])
            got, e = self.rings(ring[k:] + ring[:k])
            self.assertEqual(e, [])
            self.assertTrue(got and all(len(r) == 3 for r in got))

    def test_crossed_quad_error(self):
        _, e = self.rings([[0, 0, 0], [1000, 1000, 0], [1000, 0, 0], [0, 1000, 0]])
        self.assertEqual(e, ["Befahrbar x, Fläche 1: Die Kanten kreuzen sich."])

    def test_bad_corners(self):
        for v in (None, [[0, 0, 0]] * 2, [[0, 0, 0], [1, 0, 0], [0, 1, True]], [[0, 0, 0], [1, 0, 0], [0, 1, 40000]]):
            _, e = self.rings(v)
            self.assertEqual(e, ["Befahrbar x, Fläche 1: v muss 3 oder 4 Ecken [x, y, z] mit ganzen Zahlen haben."])


def height(tri, x, y):
    """z of the triangle at (x, y) (exact), None beside it."""
    a, b, c = tri
    area = sections._turn(a, b, c)
    if not area:
        return None
    w = [Fraction(sections._turn(p, q, (x, y)), area) for p, q in ((b, c), (c, a), (a, b))]
    return sum(k * p[2] for k, p in zip(w, tri)) if min(w) >= 0 else None


class DrawnTest(unittest.TestCase):
    """What decor draws of a drivable face lies on its floor."""
    TEX = {"quad": "0015_7fc0", "triangle": "0016_7fc0"}
    RECT = [8, 16, 64, 32]
    CONCAVE = [[0, 0, -60], [0, 900, -60], [300, 300, -60], [900, 0, -60]]
    BENT = [[0, 0, 0], [0, 900, 0], [900, 900, -300], [900, 0, 0]]

    def polys(self, tmpl, v, **face):
        """Drawn polygons of the face with a quad or triangle template."""
        style = self.TEX[tmpl]
        pay, e = test_decor.payload(), []
        out = decor.apply(pay, [], {style: {"rect": self.RECT}}, e, cut=drive.cut,
                          drawn=[("Befahrbar x", {"faces": [dict(face, v=v, style=style)]})])
        self.assertEqual(e, [])
        got = test_decor.new_polys(pay, out)
        self.assertEqual({p.nv for p in got}, {4 if tmpl == "quad" else 3})
        return got

    def cases(self):
        for k in range(4):
            yield "concave %d" % k, self.CONCAVE[k:] + self.CONCAVE[:k]
            yield "bent %d" % k, self.BENT[k:] + self.BENT[:k]

    def test_drawn_on_the_floor(self):
        for name, v in self.cases():
            e = []
            floor = [t for r in drive.drivable_faces(entry("x", v), "x", e)
                     for t in ([r] if len(r) == 3 else [[r[0], r[1], r[3]], [r[1], r[2], r[3]]])]
            self.assertEqual(e, [])
            for tmpl in self.TEX:
                drawn = [t for p in self.polys(tmpl, v) for q in [p.vertices]
                         for t in ([q] if p.nv == 3 else [q[:3], q[1:]])]             # as the GPU draws a quad
                for x in range(7, 900, 40):
                    for y in range(11, 900, 40):
                        want = {h for h in (height(t, x, y) for t in floor) if h is not None}
                        got = {h for h in (height(t, x, y) for t in drawn) if h is not None}
                        self.assertEqual(got, want, (name, tmpl, x, y))

    def test_uvs_on_their_corners(self):
        u0, v0, w, h = self.RECT
        whole = [[u0, v0], [u0 + w - 1, v0], [u0 + w - 1, v0 + h - 1], [u0, v0 + h - 1]]    # once over the face
        own = [[10, 20], [30, 21], [31, 40], [12, 41]]
        for name, v in self.cases():
            for tmpl in self.TEX:
                for face, uvs in (({}, whole), ({"uv": own}, own)):
                    want = {tuple(p): tuple(u) for p, u in zip(v, uvs)}
                    seen = set()
                    for p in self.polys(tmpl, v, **face):
                        for q, u in zip(p.vertices, p.uv):
                            self.assertEqual(u, want[q], (name, tmpl))
                            seen.add(q)
                    self.assertEqual(seen, set(want))

    def test_whole_quads_stay_whole(self):
        side = [[0, 0, 0], [0, 0, -500], [900, 0, -500], [900, 0, 0]]          # upright: nothing to match, not cut
        for v in (sq(0, 0, -60), side, side[::-1]):
            self.assertEqual(drive.cut(v), [[0, 1, 2, 3]])
            self.assertEqual(len(self.polys("quad", v)), 2)                    # one per side

    def test_flat_corner(self):
        for k in range(4):                          # three corners on a line: one piece has no area
            v = [[0, 0, -60], [0, 300, -60], [0, 600, -60], [600, 0, -60]]
            self.assertTrue(self.polys("quad", v[k:] + v[:k]))

    def test_edge_limit_judges_the_face(self):
        v = [[0, 0, 0], [0, 1024, 0], [1000, 1000, -200], [1024, 0, 0]]        # cut line 1428 long
        self.assertEqual(len(drive.cut(v)), 2)
        self.polys("quad", v)


class ApplyTest(unittest.TestCase):
    def test_no_entries_identical(self):
        for none in ([], None):
            e = []
            self.assertEqual(drive.apply(payload(), none, 3, e, PATTERNS, NODES), payload())
            self.assertEqual(e, [])

    def test_plateau_object(self):
        pay, out, e = run(entry("a", sq(1000, 1000, GROUND - 60)))
        self.assertEqual(e, [])
        o, = new_objects(pay, out)
        self.assertEqual((o.section, o.type, o.bbox), (0, 1, (1000, 1000, GROUND - 60, 2000, 2000, GROUND)))
        self.assertEqual(struct.unpack_from("<II", out, o.offset + 0x3C), (0x44, 0))
        i = (o.refs[0] - objects._base(spatial.sections(out)[0])) // 4
        self.assertEqual(o.trees, {0x3C: drive.cap_chain(i, 4)})
        p = carrier(out, o)
        self.assertEqual((p.kind, p.surface, p.surface_flags), (4, (0, 0), 0xC000))
        # stored like an original cap: counter-clockwise on 0-1-3-2, normal up (z < 0)
        self.assertTrue(all(s > 0 for s in objects._cross_signs(p.vertices)))
        self.assertEqual(p.normal, (0, 0, -4096))
        self.assertEqual(corners(out, 0), corners(pay, 0))
        self.assertEqual(out[spatial.sections(out)[1].offset:], pay[spatial.sections(pay)[1].offset:])

    def test_triangle_object(self):
        pay, out, e = run(entry("a", up([(1000, 1000, -100), (2000, 1000, -400), (1000, 2000, -100)])))
        self.assertEqual(e, [])
        o, = new_objects(pay, out)
        self.assertEqual(o.bbox, (1000, 1000, -400, 2000, 2000, GROUND))
        self.assertEqual([n[1] for n in o.trees[0x3C]], [0x104, 0x05, 0x2E])
        p = carrier(out, o)
        self.assertEqual((p.kind, p.surface_flags), (0, 0xC000))
        self.assertEqual(p.normal, (-1177, 0, -3923))       # 4096 * (-300, 0, -1000) / 1044.03
        a, b, c = p.vertices
        self.assertGreater((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]), 0)

    def test_surface_values(self):
        for spezial, a in (("normal", 0), ("schanze", 45), ("schanze2", 46), ("schanze3", 47), ("toedlich", 1)):
            for ring in (sq(1000, 1000, -160), sq(1000, 1000, -160)[:3]):
                pay, out, e = run(entry("a", ring, spezial=spezial, material=2))
                self.assertEqual(e, [])
                self.assertEqual(carrier(out, new_objects(pay, out)[0]).surface_flags, 0xC000 | 2 << 6 | a)

    def test_steep_ignored(self):
        steep = up([(1000, 1000, -100), (1100, 1000, -375), (1100, 1500, -375), (1000, 1500, -100)])   # 70 degrees
        pay, out, e = run(entry("x", steep))
        self.assertEqual(e, ["Befahrbar x: keine Fläche ist befahrbar (flacher als 60° und nach oben)"])
        self.assertEqual(out, pay)
        pay, out, e = run(entry("x", steep, sq(1100, 1000, -375)))
        self.assertEqual((e, len(new_objects(pay, out))), ([], 1))

    def test_shared_edge_ok(self):
        r = sq(1000, 1000, -160)
        pay, out, e = run(entry("a", r[:3], [r[0], r[2], r[3]]))
        self.assertEqual((e, len(new_objects(pay, out))), ([], 2))

    def test_corner_touch_ok(self):
        pay, out, e = run(entry("a", sq(1000, 1000, -160)), entry("b", sq(2000, 2000, -160)))
        self.assertEqual((e, len(new_objects(pay, out))), ([], 2))

    # ---- two own floors above each other ----

    ROOM = "Befahrbar %s: Über %s sind nur %d Einheiten Platz, nötig sind 246; höher legen oder dicke verringern."
    SOLID = "Befahrbar %s: steht massiv auf %s; Rampe neben der Fläche beginnen lassen oder unten offen setzen."
    THREE = "Befahrbar %s: mehr als zwei eigene Böden übereinander gehen nicht."

    def said(self, *entries):
        """The errors of these entries, the same in any order of them; nothing is built when there are any."""
        pay, out, e = run(*entries)
        self.assertEqual(out == pay, bool(e))
        for other in itertools.permutations(entries):
            self.assertEqual(run(*other)[2], e)
        return e

    def test_overlap_error(self):
        a = entry("a", sq(1000, 1000, -160))
        self.assertEqual(self.said(a, entry("b", sq(1500, 1000, -900))), [self.SOLID % ("b", "a")])
        self.assertEqual(self.said(a, entry("b", sq(1200, 1200, -161, 100))), [self.SOLID % ("b", "a")])    # inside
        self.assertEqual(self.said(a, entry("b", sq(1200, 1200, -160, 100))), [self.ROOM % ("b", "a", 0)])  # in it

    def test_room_246_is_fine(self):
        for lower in ({}, {"offen": True}, {"spezial": "toedlich"}):
            pay, out, e = run(entry("a", sq(1000, 1000, -500), **lower),
                              entry("b", sq(1500, 1000, -500 - 246 - 70), offen=True, dicke=70))
            self.assertEqual(e, [])
            under = [o.bbox[5] for o in new_objects(pay, out) if o.bbox[2] == -816]
            self.assertEqual(under, [-746])

    def test_room_245_is_an_error(self):
        a = entry("a", sq(1000, 1000, -500))
        self.assertEqual(self.said(a, entry("b", sq(1500, 1000, -815), offen=True, dicke=70)),
                         [self.ROOM % ("b", "a", 245)])
        self.assertEqual(self.said(a, entry("b", sq(1500, 1000, -550), offen=True)), [self.ROOM % ("b", "a", 0)])

    def test_room_where_they_overlap(self):
        """The lower face counts only in the common part, there with its highest point; the upper one with its level
        underside. Parts of a unit are missing room."""
        def ramp(z):
            return up([(1000, 1000, -160), (2000, 1000, z), (2000, 2000, z), (1000, 2000, -160)])
        plate = entry("b", sq(500, 1000, -756), offen=True)                                 # over x 1000 to 1500
        self.assertEqual(self.said(entry("a", ramp(-660)), plate), [])                      # -410 at x 1500
        self.assertEqual(self.said(entry("a", ramp(-661)), plate), [self.ROOM % ("b", "a", 245)])   # -410.5
        # the underside lies under the lowest point of the face, also where that is beside the lower one
        slope = up([(500, 1000, -600), (1500, 1000, -900), (1500, 2000, -900), (500, 2000, -600)])
        self.assertEqual(self.said(entry("a", sq(1400, 1000, -260)), entry("b", slope, offen=True)),
                         [self.ROOM % ("b", "a", 240)])

    def test_block_over_floor(self):
        a = entry("a", sq(1000, 1000, -500), offen=True)
        self.assertEqual(self.said(a, entry("b", sq(1500, 1000, -1500))), [self.SOLID % ("b", "a")])
        # its entry is open, but there is no room over the ground of the track
        low = entry("a", sq(1000, 1000, GROUND - 5))
        self.assertEqual(self.said(low, entry("b", sq(1500, 1000, -400), offen=True)), [self.SOLID % ("b", "a")])

    def test_block_in_a_section_of_its_own(self):
        """With an underside of its own it still is a solid face."""
        es = [entry("a", sq(2500, 1000, -200)),
              entry("b", up([(1000, 1000, GROUND), (3000, 1000, -900), (3000, 1500, -900), (1000, 1500, GROUND)]),
                    offen=True, dicke=1000)]
        pay, e, made = payload(), [], []
        own = drive.own_sections(pay, drive.faces(es), [([1], [1])], e)
        drive.apply(pay, es[1:], 3, e, PATTERNS, NODES, made, own._replace(sections={0: 2}))
        self.assertEqual((e, [f.slab for f in made]), ([], [False]))
        self.assertEqual(drive.apply(pay, es, 3, e, PATTERNS, NODES, own=own), pay)
        self.assertEqual(e, [self.SOLID % ("b", "a")])

    def test_slab_over_plateau(self):
        pay, out, e = run(entry("a", sq(1000, 1000, -300)), entry("b", sq(1000, 1000, -900), offen=True))
        self.assertEqual(e, [])
        self.assertEqual(sorted((o.bbox[2], o.bbox[5], 0x40 in o.trees) for o in new_objects(pay, out)),
                         [(-900, -800, True), (-300, GROUND, False)])

    def test_planes_cross(self):
        rise = up([(1000, 1000, -500), (2000, 1000, -1000), (2000, 2000, -1000), (1000, 2000, -500)])
        for kw in ({}, {"offen": True}):
            self.assertEqual(self.said(entry("a", rise, **kw), entry("b", sq(1000, 1000, -700), **kw)),
                             [self.ROOM % ("a", "b", 0)])
        # beside the common part they may cross
        self.assertEqual(self.said(entry("a", rise), entry("b", sq(500, 1000, -1097), offen=True)), [])

    def test_three_levels(self):
        es = [entry(n, sq(x, 1000, z), offen=True) for n, x, z in (("b", 1000, -500), ("c", 1300, -1000),
                                                                   ("a", 1600, -1500))]
        self.assertEqual(self.said(*es), [self.THREE % "a"])
        # every two of them overlap, but nowhere all three
        es[0]["faces"], es[2]["faces"] = ([{"v": sq(x, y, z, 500)} for x, y in at] for z, at in (
            (-500, ((1000, 1000), (2250, 1000))), (-1500, ((1500, 1000), (2350, 1000)))))
        self.assertEqual(self.said(*es), [])

    def test_three_with_a_common_point_only(self):
        es = [entry("a", sq(1000, 1000, -500, 500), sq(1500, 1500, -500, 500), offen=True),
              entry("b", sq(1000, 1000, -1000), offen=True), entry("c", sq(1500, 1000, -1500, 500), offen=True)]
        self.assertEqual(self.said(*es), [])

    def test_ramp_starts_at_the_edge(self):
        rise = up([(2000, 1000, -500), (3000, 1000, -1000), (3000, 2000, -1000), (2000, 2000, -500)])
        self.assertEqual(self.said(entry("a", sq(1000, 1000, -500)), entry("b", rise)), [])
        back = up([(2000, 1000, -500), (1000, 1000, -1000), (1000, 2000, -1000), (2000, 2000, -500)])
        self.assertEqual(self.said(entry("a", sq(1000, 1000, -500)), entry("b", back)), [self.SOLID % ("b", "a")])

    def test_same_entry(self):
        low = sq(1000, 1000, -500)
        self.assertEqual(self.said(entry("a", low, sq(1500, 1000, -900), offen=True)), [])
        self.assertEqual(self.said(entry("a", low, sq(1500, 1000, -800), offen=True)), [self.ROOM % ("a", "a", 200)])
        self.assertEqual(self.said(entry("a", low, sq(1500, 1000, -900))), [self.SOLID % ("a", "a")])

    def test_one_message_for_two_entries(self):
        """The least room of all their faces; a solid face has less than any other."""
        low = entry("a", sq(1000, 1000, -500), sq(3000, 1000, -500))
        es = [sq(1000, 1000, -800), sq(3000, 1000, -790)]
        self.assertEqual(self.said(low, entry("b", *es, offen=True)), [self.ROOM % ("b", "a", 190)])
        self.assertEqual(self.said(low, entry("b", *es)), [self.SOLID % ("b", "a")])
        unnamed = {"faces": [{"v": es[0]}], "offen": True}
        self.assertEqual(run(low, unnamed)[2], [self.ROOM % ("2", "a", 200)])

    def test_overlap_after_other_errors(self):
        a, b = entry("a", sq(1000, 1000, -500)), entry("b", sq(1500, 1000, -900))
        self.assertEqual(run(a, b, entry("c", sq(3000, 1000, -500), material=9))[2],
                         ["Befahrbar c: material 9 gibt es nicht (Strecke hat 0 bis 2)."])

    def test_material_errors(self):
        def one(**kw):
            pay, out, e = run(entry("a", sq(1000, 1000, -160), **kw))
            self.assertEqual(out, pay)
            return e
        self.assertEqual(one(material=3), ["Befahrbar a: material 3 gibt es nicht (Strecke hat 0 bis 2)."])
        self.assertEqual(one(material=-1), ["Befahrbar a: material -1 gibt es nicht (Strecke hat 0 bis 2)."])
        for bad in (True, "2", 1.0, None):
            self.assertEqual(one(material=bad), ["Befahrbar a: material muss eine ganze Zahl sein (%r)." % (bad,)])
        self.assertEqual(run(entry("a", sq(1000, 1000, -160), material=64), materials=100)[2],
                         ["Befahrbar a: material 64 gibt es nicht (Strecke hat 0 bis 63)."])
        for bad in ("Schanze", True, []):
            self.assertEqual(one(spezial=bad), [
                "Befahrbar a: spezial muss normal, schanze, schanze2, schanze3 oder toedlich sein."])

    def test_malformed(self):
        e = []
        self.assertEqual(drive.apply(payload(), {"a": 1}, 3, e, PATTERNS, NODES), payload())
        self.assertEqual(e, ["befahrbar muss eine Liste sein."])
        self.assertEqual(run(7, {"name": "b"})[2], ["Befahrbar 1: Feld faces (Liste von Flächen) fehlt.",
                                                   "Befahrbar b: Feld faces (Liste von Flächen) fehlt."])
        self.assertIn("visible muss true oder false sein", run(entry("a", sq(1000, 1000, -160), visible=1))[2][0])
        self.assertIn("section muss eine ganze Zahl sein", run(entry("a", sq(1000, 1000, -160), section=True))[2][0])
        self.assertIn("Sektion 9", run(entry("a", sq(1000, 1000, -160), section=9))[2][0])

    def test_outside_track(self):
        pay, out, e = run(entry("a", sq(9000, 1000, -160), sq(11000, 1000, -160)))
        self.assertEqual(e, ["Befahrbar a: liegt außerhalb der Strecke."])
        self.assertEqual(out, pay)

    def test_section_by_hand(self):
        pay = _section(0) + _section(0, planes=())
        for sec in (0, 1):
            _, out, e = run(entry("a", sq(1000, 1000, -160), section=sec), pay=pay)
            o, = new_objects(pay, out)
            self.assertEqual((e, o.section, o.bbox[5]), ([], sec, GROUND))      # ground: planes of every section

    def test_section_of_the_plane_below(self):
        pay = _section(0, planes=(), low=0) + _section(0)       # hull without a plane, floor section
        _, out, e = run(entry("a", sq(1000, 1000, GROUND - 3000)), pay=pay)
        o, = new_objects(pay, out)
        self.assertEqual((e, o.section, o.bbox[5]), ([], 1, GROUND))
        n = spatial.sections(pay)[1].offset
        self.assertEqual(out[:n], pay[:n])
        self.assertEqual(corners(out, 1)[:4], (GROUND - 1240, GROUND - 1240, -2000, GROUND - 1240))

    def test_nearest_grid_below_decides_the_section(self):
        planes = [[synth.plane(z, (0, 0, 4096, 4096))] for z in (GROUND, -1000, -3000, -1000)]
        pay = b"".join(_section(0, planes=p, low=z) for p, z in zip(planes, (GROUND, -1000, -3000, -1000)))
        for z, want in ((-500, (0, GROUND)), (-2000, (1, -1000)), (-1000, (1, -999))):      # equal: lowest number
            _, out, e = run(entry("a", sq(1000, 1000, z)), pay=pay)
            o, = new_objects(pay, out)
            self.assertEqual((e, (o.section, o.bbox[5])), ([], want))

    def test_plane_section_without_polygons(self):
        bare = synth.section((0, 0, 0), {}, objects=[synth.plane(GROUND, (0, 0, 4096, 4096))])
        pay = bare + _section(0, planes=())
        _, out, e = run(entry("a", sq(1000, 1000, -160)), pay=pay)
        o, = new_objects(pay, out)
        self.assertEqual((e, o.section, o.bbox[5]), ([], 1, GROUND))

    def test_beyond_section(self):
        # the game tests a section from corner 0 - 490 to corner 7 + 490, both included (0x80088E70)
        def e(x0, y0, x1, y1, **kw):
            z = -160
            return run(entry("a", up([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]), **kw))[2]
        self.assertEqual(e(-490, -490, 6634, 4586), [])
        msg = ["Befahrbar a: ragt über Sektion 0 hinaus; Fläche teilen oder section angeben."]
        for r in ((-491, 0, 1000, 1000), (0, -491, 1000, 1000), (5000, 0, 6635, 1000), (0, 3000, 1000, 4587)):
            self.assertEqual(e(*r), msg)
        # by hand: "section angeben" would be no advice
        self.assertEqual(e(1000, 1000, 2000, 2000, section=1),
                         ["Befahrbar a: ragt über Sektion 1 hinaus; Fläche teilen, andere section angeben oder "
                          "weglassen."])

    NO_GRID = ("Befahrbar a: Sektion %d hat hier kein Bodenraster (die Figur hätte keinen Halt); andere section "
               "angeben oder Fläche verschieben.")
    NOWHERE = ("Befahrbar a: keine Sektion trägt die ganze Fläche (die Figur hätte keinen Halt); Fläche teilen "
               "oder verschieben.")

    def chosen(self, pay, ring, **kw):
        """Section of the only new floor, or the messages."""
        _, out, e = run(entry("a", ring, **kw), pay=pay)
        return e or [o.section for o in new_objects(pay, out)][0]

    def test_grid2_ends(self):
        # 0x800276AC: 0 <= local < cell size * cells, the end is outside
        pay = _section(0, grid2=(1000, 500, 500, 300, 4, 5))            # x 1000..2999, y 500..1999
        def rect(x0, y0, x1, y1):
            return up([(x0, y0, -160), (x1, y0, -160), (x1, y1, -160), (x0, y1, -160)])
        self.assertEqual(self.chosen(pay, rect(1000, 500, 2999, 1999)), 0)
        self.assertEqual(self.chosen(pay, rect(1000, 500, 2999, 1999), section=0), 0)
        for r in ((999, 500, 2999, 1999), (1000, 499, 2999, 1999), (1000, 500, 3000, 1999), (1000, 500, 2999, 2000)):
            self.assertEqual(self.chosen(pay, rect(*r)), [self.NOWHERE])
            self.assertEqual(self.chosen(pay, rect(*r), section=0), [self.NO_GRID % 0])

    def test_grid2_turned(self):
        # local (x, y) = world (y, -z): the height counts, 40 above the face (0x80094070)
        p = bytearray(_section(0, grid2=(0, 0, 1000, 100, 3, 2)))
        struct.pack_into("<9h", p, 0x3C, 0, 4096, 0, 0, 0, -4096, 4096, 0, 0)
        struct.pack_into("<3i", p, 0x50, 0, 0, 0)
        for z, ok in ((41, False), (40, True), (-159, True), (-160, False)):
            self.assertEqual(self.chosen(bytes(p), sq(1000, 1000, z), section=0), 0 if ok else [self.NO_GRID % 0])

    HALF = (-1000, -1000, 520, 1024, 5, 6)               # x -1000..1599: ends in the face x 1000..2000

    def test_fallback_grid(self):
        # beside its own grid the game takes the highest grid at or below the figure's point: contact
        # stays down to 57 under it (0x800940F0), the point is 40 above the face
        def e(z, low=GROUND, **kw):
            pay = _section(0, grid2=self.HALF) + _section(0, planes=(), low=low, **kw)
            return self.chosen(pay, sq(1000, 1000, z), section=0)
        self.assertEqual(e(GROUND - 17), 0)
        self.assertEqual(e(GROUND - 18), [self.NO_GRID % 0])
        self.assertEqual(e(-200, low=-240), 0)                          # level with the point
        self.assertEqual(e(-200, low=-241), [self.NO_GRID % 0])         # above it: not looked at
        self.assertEqual(e(GROUND - 17, search=0), [self.NO_GRID % 0])  # +0xC2 = 0: not looked at
        self.assertEqual(e(GROUND - 17, grid2=(1600, 0, 1024, 1024, 4, 4)), 0)          # meets the first grid
        self.assertEqual(e(GROUND - 17, grid2=(1601, 0, 1024, 1024, 4, 4)), [self.NO_GRID % 0])     # x 1600 left

    def test_fallback_of_several_grids(self):
        def pay(*grids):
            return b"".join([_section(0, grid2=self.HALF)] + [_section(0, planes=(), grid2=g) for g in grids])
        left, right = (1600, 0, 1024, 1500, 4, 1), (1600, 1500, 1024, 1500, 4, 1)
        self.assertEqual(self.chosen(pay(left, right), sq(1000, 1000, -110), section=0), 0)
        self.assertEqual(self.chosen(pay(left), sq(1000, 1000, -110), section=0), [self.NO_GRID % 0])

    def test_slope_loses_contact_at_one_end(self):
        def ramp(top):
            return up([(1000, 1000, GROUND), (2000, 1000, top), (2000, 2000, top), (1000, 2000, GROUND)])
        pay = _section(0, grid2=self.HALF) + _section(0, planes=())
        # on a slope the rounded point may lie up to 2 + slope units off: refused that much early
        self.assertEqual(self.chosen(pay, ramp(GROUND - 14), section=0), 0)
        self.assertEqual(self.chosen(pay, ramp(GROUND - 60), section=0), [self.NO_GRID % 0])
        down = up([(1000, 1000, GROUND - 60), (2000, 1000, GROUND), (2000, 2000, GROUND), (1000, 2000, GROUND - 60)])
        self.assertEqual(self.chosen(pay, down, section=0), [self.NO_GRID % 0])        # 24 up where the grid ends
        self.assertEqual(self.chosen(pay, ramp(GROUND - 60)), 1)                       # by itself: the whole grid

    def test_section_by_hand_not_replaced(self):
        far = (9000, 0, 1024, 1024, 6, 4)
        pay = _section(0, grid2=far) + _section(0)
        self.assertEqual(self.chosen(pay, sq(1000, 1000, -160), section=0), [self.NO_GRID % 0])
        self.assertEqual(self.chosen(pay, sq(1000, 1000, -160)), 1)
        # contact by the other grid, but its own does not reach the face at all
        self.assertEqual(self.chosen(pay, sq(1000, 1000, GROUND), section=0), [self.NO_GRID % 0])

    def test_nearest_grid_below(self):
        # SCAFFOLD: of several grids under the face the highest wins (0x800279D0), equal: the first section
        pay = b"".join(_section(0, planes=(), low=z, search=k) for z, k in
                       ((3000, 1), (0, 1), (-150, 0), (-100, 1), (-100, 1), (-900, 1)))
        self.assertEqual(self.chosen(pay, sq(1000, 1000, -160)), 3)

    DEAD = "Befahrbar a: Der Untergrund der Strecke ist hier tödlich (Sektion %d); Fläche verschieben%s."

    def test_deadly_ground_other_section(self):
        # 0x80093470: a normal floor takes the type of the cell in its section's grid
        pay = _section(0, cells2=1) + _section(0, planes=(), low=GROUND + 500)
        face = sq(1000, 1000, -160)
        self.assertEqual(self.chosen(pay, face), 1)
        self.assertEqual(self.chosen(pay, face, section=0), [self.DEAD % (0, " oder andere section angeben")])
        self.assertEqual(self.chosen(pay, face, section=0, spezial="toedlich"), 0)
        self.assertEqual(self.chosen(pay, face, spezial="toedlich"), 0)
        self.assertEqual(self.chosen(pay, face, spezial="schanze"), 1)      # the figure is in the air there too

    def test_deadly_ground_everywhere(self):
        pay = _section(0, cells2=1)
        self.assertEqual(self.chosen(pay, sq(1000, 1000, -160)), [self.DEAD % (0, "")])
        self.assertEqual(self.chosen(pay, sq(1000, 1000, -160), section=0), [self.DEAD % (0, "")])

    STRIPE = {k: 2 for k in range(48)}          # deadly for local x 384..511 of every 1024: x 1432..1559 from x -1000

    def test_deadly_part_exact(self):
        def rect(x0, x1):
            return up([(x0, 1000, -160), (x1, 1000, -160), (x1, 1300, -160), (x0, 1300, -160)])
        pay = _section(0, cells2=self.STRIPE)
        for x0, x1, ok in ((1000, 1431, True), (1000, 1432, False), (1559, 1900, False), (1560, 1900, True)):
            self.assertEqual(self.chosen(pay, rect(x0, x1)), 0 if ok else [self.DEAD % (0, "")])

    def test_uneven_cell_parts(self):
        # cells of 100: part k holds the local x with x * 8 // 100 == k, part 3 is 38..49
        pay = _section(0, grid2=(0, 0, 100, 1024, 60, 4), cells2=2)
        for x0, x1, ok in ((1000, 1037, True), (1000, 1038, False), (1049, 1060, False), (1050, 1060, True)):
            face = up([(x0, 1000, -160), (x1, 1000, -160), (x1, 1300, -160), (x0, 1300, -160)])
            self.assertEqual(self.chosen(pay, face), 0 if ok else [self.DEAD % (0, "")])

    def test_deadly_ground_beside_keeps_the_section(self):
        pay = _section(0, cells2=self.STRIPE) + _section(0, planes=(), low=GROUND + 500)
        face = up([(1000, 1000, -160), (1431, 1000, -160), (1431, 1300, -160), (1000, 1300, -160)])
        self.assertEqual(self.chosen(pay, face), 0)

    def test_acting_ground_comes_later(self):
        far = _section(0, planes=(), low=GROUND + 500)
        face = sq(1000, 1000, -160)
        self.assertEqual(self.chosen(_section(0, cells2=3) + far, face), 1)
        self.assertEqual(self.chosen(_section(0, cells2=3), face), 0)
        self.assertEqual(self.chosen(_section(0, cells2=1) + _section(0, planes=(), cells2=3), face), 1)

    CUT, STAYS = (0x20, 5, 0), (0, 5, 0)            # cells that name node 5: a shortcut, or only not followed

    def test_shortcut_section_comes_later(self):
        # WEBWARS: the nearest grid names node 5 with bit 5 where the ground names 0
        ground, face = _section(0, low=GROUND + 500), sq(1000, 1000, -160)
        for near, want in (((0x20, 0, 0), 1), (self.CUT, 0), (self.STAYS, 0), ((0x20, 255, 0), 0)):
            self.assertEqual(self.chosen(ground + _section(0, planes=(), cells2=near), face), want, near)
        self.assertEqual(self.chosen(ground + _section(0, planes=(), cells2=self.CUT), face, section=1), 1)
        self.assertEqual(self.chosen(ground + _section(0, planes=(), cells2=self.CUT), face, spezial="toedlich"), 1)

    def test_order_of_the_reasons(self):
        ground = bytearray(_section(0, low=GROUND + 900))
        for k in range(8):                                              # its corners do not reach the face
            struct.pack_into("<h", ground, 0x5C + 8 * k, 400 * (k & 1))
        face = sq(1000, 1000, -160)
        steps = [0, (0, 0, 3), (0x20, 1, 0), self.STAYS, self.CUT, 1]   # best to worst; node 1 is a neighbour
        for i, good in enumerate(steps):
            for bad in steps[i + 1:]:
                for pair in ((bad, good), (good, bad)):                 # the first one is nearer
                    pay = bytes(ground) + b"".join(_section(0, planes=(), low=GROUND + 100 * k, cells2=c)
                                                   for k, c in enumerate(pair))
                    self.assertEqual(self.chosen(pay, face), 1 + pair.index(good), pair)

    def test_no_ground_no_nodes(self):
        near, far = _section(0, planes=(), cells2=self.CUT), _section(0, planes=(), low=GROUND + 500)
        face = sq(1000, 1000, -160)
        self.assertEqual(self.chosen(near + far, face), 0)
        plane = synth.plane(GROUND, (0, 0, 4096, 4096))
        lost = _section(0, planes=[plane], low=GROUND + 900, cells2=(0, 255, 0))        # its node is none
        self.assertEqual(self.chosen(near + far + lost, face), 0)
        above = [synth.plane(-160 - 76, (0, 0, 4096, 4096))]                            # not what one stands on
        self.assertEqual(self.chosen(near + far + _section(0, planes=above, low=GROUND + 900), face), 0)
        above = [synth.plane(-160 - 75, (0, 0, 4096, 4096))]
        self.assertEqual(self.chosen(near + far + _section(0, planes=above, low=GROUND + 900), face), 1)
        for depth, want in ((1000, 1), (1001, 0)):                                      # too far down to come from
            below = [synth.plane(-160 + depth, (0, 0, 4096, 4096))]
            self.assertEqual(self.chosen(near + far + _section(0, planes=below, low=GROUND + 2000), face), want)
        deadly = _section(0, low=GROUND + 900, cells2=1)                                # nobody stands there
        self.assertEqual(self.chosen(near + far + deadly, face), 0)

    def test_neighbours_both_ways(self):
        nodes = [gt.RacingNode(0, 0, 0, 0, n, b, 0, 0, 0)
                 for n, b in ((1, 4), (2, -1), (0, -1), (0, -1), (5, -1), (4, -1))]
        t = sections._Track(payload(), PATTERNS, nodes)
        self.assertEqual([[b for b in range(8) if t.neighbours(a, b)] for a in range(6)],
                         [[0, 1, 2, 3, 4], [0, 1, 2], [0, 1, 2], [0, 3], [0, 4, 5], [4, 5]])

    def test_unknown_pattern_is_deadly(self):
        self.assertEqual(self.chosen(_section(0, cells2=4), sq(1000, 1000, -160)), [self.DEAD % (0, "")])

    def test_deadly_fallback_grid(self):
        # x 1600..2000 of the face: the type comes from the grid the game falls back to
        def e(pattern):
            pay = _section(0, grid2=self.HALF) + _section(0, planes=(), cells2=pattern)
            return self.chosen(pay, sq(1000, 1000, GROUND - 17), section=0)
        self.assertEqual(e(0), 0)
        self.assertEqual(e(1), [self.DEAD % (0, "")])

    def test_slope_on_deadly_ground(self):
        ramp = up([(1000, 1000, GROUND), (1400, 1000, -300), (1400, 1300, -300), (1000, 1300, GROUND)])
        self.assertEqual(self.chosen(_section(0, cells2=self.STRIPE), ramp), 0)
        self.assertEqual(self.chosen(_section(0, cells2=1), ramp), [self.DEAD % (0, "")])

    def test_plane_section_without_grid2(self):
        far = (9000, 0, 1024, 1024, 6, 4)
        pay = _section(0, planes=()) + _section(0, grid2=far)
        _, out, e = run(entry("a", sq(1000, 1000, -160)), pay=pay)
        o, = new_objects(pay, out)
        self.assertEqual((e, o.section, o.bbox[5]), ([], 0, GROUND))        # the ground stays the plane

    def test_small_first_section_does_not_refuse(self):
        # JAP: decor.section_of finds a small section, a larger one behind it holds the face
        small = bytearray(_section(0, planes=()))
        for k in range(8):
            struct.pack_into("<hh", small, 0x5C + 8 * k, 1500 * (k & 1), 750 * (k & 2))
        pay = bytes(small) + _section(0, planes=())
        _, out, e = run(entry("a", sq(1000, 1000, -160)), pay=pay)
        self.assertEqual((e, [o.section for o in new_objects(pay, out)]), ([], [1]))

    def test_below_section(self):
        # down to corner 7 (z 30) + 980, included (0x80088EE8); the lowest point of the face counts
        def e(low):
            return run(entry("a", up([(1000, 1000, 900), (2000, 1000, low), (2000, 2000, low), (1000, 2000, 900)])))[2]
        self.assertEqual(e(1010), [])
        self.assertEqual(e(1011), ["Befahrbar a: ragt über Sektion 0 hinaus; Fläche teilen oder section angeben."])

    def test_corners_raised(self):
        top = GROUND - 3000
        pay, out, e = run(entry("a", sq(1000, 1000, top), sq(2000, 1000, -160)))
        self.assertEqual(e, [])
        want = top + 1960 - 200
        self.assertEqual(corners(out, 0), (want, want, -2000, want) + LOWER)
        self.assertEqual(out[spatial.sections(out)[1].offset:], pay[spatial.sections(pay)[1].offset:])
        self.assertEqual(run(entry("a", sq(1000, 1000, top), sq(2000, 1000, -160)))[1], out)

    def test_corners_at_limit(self):
        z = -1000 - 1960 + 200
        self.assertEqual(corners(run(entry("a", sq(1000, 1000, z)))[1], 0)[:4], UPPER)
        self.assertEqual(corners(run(entry("a", sq(1000, 1000, z - 1)))[1], 0)[:4], (-1001, -1001, -2000, -1001))

    def test_no_type3_floor(self):
        for x, sec in ((5000, 0), (21000, 1)):          # beside the plane; section without objects
            pay, out, e = run(entry("a", sq(x, 1000, -160)))
            self.assertEqual(e, [])
            o, = new_objects(pay, out)
            self.assertEqual((o.section, o.bbox[2], o.bbox[5]), (sec, -160, 35))

    def test_nearest_plane_below(self):
        planes = [synth.plane(z, (0, 0, 4096, 4096)) for z in (-50, -1000, -300)]
        pay = payload(planes=planes)
        out = run(entry("a", sq(1000, 1000, -500)), pay=pay)[1]
        self.assertEqual(new_objects(pay, out)[0].bbox[5], -300)

    def test_box_holds_the_whole_face(self):
        r = up([(1000, 1000, -300), (2000, 1000, -20), (2000, 2000, -20), (1000, 2000, -300)])   # dips under the plane
        pay, out, e = run(entry("a", r))
        self.assertEqual((e, new_objects(pay, out)[0].bbox[2::3]), ([], (-300, -20)))
        pay, out, _ = run(entry("a", sq(1000, 1000, GROUND)))                                    # flush with it
        self.assertEqual(new_objects(pay, out)[0].bbox[2::3], (GROUND, GROUND + 1))

    def test_track_without_quad_template(self):
        pay, out, e = run(entry("a", sq(1000, 1000, -160)), pay=_section(0, quads=False))
        self.assertEqual(e, [])
        self.assertEqual([carrier(out, o).kind for o in new_objects(pay, out)], [0, 0])

    def test_object_limit(self):
        pay = payload(planes=[synth.plane(GROUND, (0, 0, 4096, 4096))] * (objects.MAX_OBJECTS - 1))
        self.assertEqual(run(entry("a", sq(1000, 1000, -160)), pay=pay)[2], [])
        _, out, e = run(entry("a", sq(1000, 1000, -160)), entry("b", sq(2000, 1000, -160)), pay=pay)
        self.assertEqual(e, ["Befahrbar b: Sektion 0 hätte 1001 Objekte (Grenze 1000)."])
        self.assertEqual(out, pay)

    def test_existing_objects_kept(self):
        pay, out, e = run(entry("a", sq(1000, 1000, -160)))
        pay2, out2, e2 = out, *run(entry("b", sq(2000, 1000, -160)), pay=out)[1:]
        a, = new_objects(pay, out)
        b = [o for o in objects.read(out2) if (o.section, o.index) == (a.section, a.index)][0]
        self.assertEqual((e2, b.bbox, carrier(out2, b).raw), ([], a.bbox, carrier(out, a).raw))

    def test_deterministic(self):
        es = [entry("a", sq(1000, 1000, -160)), entry("b", sq(21000, 1000, -3160)), entry("c", sq(2000, 1000, -160)[:3])]
        self.assertEqual(run(*es)[1], run(*es)[1])


class OpenTest(unittest.TestCase):
    """Entries with "offen": slabs with an underside where there is room below, else blocks."""
    ROOM = GROUND - 246 - 100           # height of a level face of the standard thickness with just enough room

    def one(self, ring, pay=None, **kw):
        pay, out, e = run(entry("a", ring, **dict({"offen": True}, **kw)), pay=pay)
        self.assertEqual(e, [])
        o, = new_objects(pay, out)
        return out, o

    def polys(self, out, o):
        """(top, underside) polygons of an object."""
        at, base = objects._poly_at(gt.Geometry(out)), objects._base(spatial.sections(out)[o.section])
        return [at[base + 4 * o.trees[f][0][0]] for f in (0x3C, 0x40)]

    def assert_slab(self, out, o, ring, bottom, word=0xC000):
        """The object is the slab of the ring (counter-clockwise, as drivable_faces gives it)."""
        n = len(ring)
        self.assertEqual(o.type, 1)
        self.assertEqual(o.bbox, tuple(min(v[k] for v in ring) for k in range(3))
                         + (max(v[0] for v in ring), max(v[1] for v in ring), bottom))
        self.assertEqual(struct.unpack_from("<II", out, o.offset + 0x3C), (0x44, 0x44 + 8 * n))
        self.assertEqual(struct.unpack_from("<H", out, o.offset + 0x0E)[0], 0)
        base = objects._base(spatial.sections(out)[o.section])
        self.assertEqual(len(o.refs), 2)
        top, below = self.polys(out, o)
        i, k = o.trees[0x3C][0][0], o.trees[0x40][0][0]
        self.assertEqual(o.trees[0x3C], drive.cap_chain(i, n))
        flags = (0x48, 0x49, 0x4A, 0xDF) if n == 4 else (0x08, 0x09, 0x1E)
        self.assertEqual(o.trees[0x40], [(k, f, k if j == n - 1 else j + 1, -1) for j, f in enumerate(flags)])
        self.assertEqual({base + 4 * i, base + 4 * k}, set(o.refs))

        def walked(p):
            return [p.vertices[j] for j in ((0, 1, 3, 2) if n == 4 else (0, 1, 2))]
        self.assertEqual(walked(top), list(ring))
        self.assertEqual(walked(below), [(x, y, bottom) for x, y, _ in ring[:1] + ring[:0:-1]])
        self.assertEqual((top.kind, below.kind), (4 if n == 4 else 0,) * 2)
        self.assertEqual((top.surface_flags, below.surface_flags), (word, 0xC000))
        self.assertEqual(below.surface[0], 0)
        self.assertEqual(below.normal, (0, 0, 4096))
        self.assertLess(top.normal[2], 0)

    def rings(self, *faces):
        e = []
        out = drive.drivable_faces(entry("x", *faces), "x", e)
        self.assertEqual(e, [])
        return out

    def clear(self, ring, thickness=100, pay=None):
        track = sections._Track(payload() if pay is None else pay, PATTERNS, NODES)
        r, = self.rings(ring)
        return drive.clearance(track, r, thickness)

    def test_clearance(self):
        self.assertEqual(drive.CLEAR, 246)
        self.assertEqual(self.clear(sq(1000, 1000, -1000)), 800)
        self.assertEqual(self.clear(sq(1000, 1000, -1000), 20), 880)
        slope = up([(1000, 1000, -1000), (2000, 1000, -700), (2000, 2000, -700), (1000, 2000, -1000)])
        self.assertEqual(self.clear(slope), 500)                                    # from its lowest point
        self.assertIsNone(self.clear(sq(5000, 1000, -1000)))                        # beside the plane

    def test_clearance_highest_ground(self):
        def pay(*rects):
            return payload(planes=[synth.plane(z, r) for z, r in rects])
        step = pay((GROUND, (0, 0, 4096, 4096)), (-400, (1500, 1500, 100, 100)))    # between the corners
        self.assertEqual(self.clear(sq(1000, 1000, -1000), pay=step), 500)
        deep = pay((GROUND, (0, 0, 4096, 4096)), (600, (1500, 1500, 100, 100)))     # the lower floor is hidden
        self.assertEqual(self.clear(sq(1000, 1000, -1000), pay=deep), 800)
        part = pay((GROUND, (0, 0, 1100, 4096)))                                    # under a part of the face only
        self.assertEqual(self.clear(sq(1000, 1000, -1000), pay=part), 800)

    def planes(self, *rects):
        """Payload with the floor planes (z, (x, y, width, depth)) over the usual one."""
        return payload(planes=[synth.plane(z, r) for z, r in rects] + [synth.plane(GROUND, (0, 0, 4096, 4096))])

    def test_clearance_flush_ground(self):
        """Ground that only touches the outline does not count: a bridge that joins a plateau stays open."""
        face = sq(1000, 1000, -1000)
        for rect in ((0, 0, 1000, 4096), (2000, 0, 500, 4096), (0, 0, 4096, 1000), (0, 2000, 4096, 500)):
            self.assertEqual(self.clear(face, pay=self.planes((-1000, rect))), 800, rect)
        for x in (0, 2000):                                                         # corners
            for y in (0, 2000):
                self.assertEqual(self.clear(face, pay=self.planes((-1000, (x, y, 1000, 1000)))), 800, (x, y))
        r = sq(1000, 1000, -500)                                                    # a slanting edge, a floor polygon
        pay = run(entry("g", [r[0], r[2], r[3]]))[1]
        self.assertEqual(self.clear([p[:2] + [-500] for p in r[:3]], pay=pay), 300)
        out, o = self.one(face, pay=self.planes((-1000, (0, 0, 1000, 4096))))
        self.assert_slab(out, o, self.rings(face)[0], -900)

    def test_clearance_overlap_at_the_edge(self):
        """Ground counts when it reaches more than EDGE units into the face, at right angles to the edge."""
        face = sq(1000, 1000, -1000)
        for d, want in ((1, 800), (2, 800), (3, -100)):
            for rect in ((0, 0, 1000 + d, 4096), (2000 - d, 0, 500, 4096), (0, 0, 4096, 1000 + d),
                         (0, 2000 - d, 4096, 500), (0, 0, 1000 + d, 1000 + d), (2000 - d, 2000 - d, 500, 500),
                         (2000 - d, 0, 500, 1000 + d), (0, 2000 - d, 1000 + d, 500), (0, 0, 1000 + d, 1500)):
                self.assertEqual(self.clear(face, pay=self.planes((-1000, rect))), want, rect)
        out, o = self.one(face, pay=self.planes((-1000, (0, 0, 1002, 4096))))
        self.assert_slab(out, o, self.rings(face)[0], -900)

    def test_clearance_slanting_edge_rounded(self):
        """A corner on a slanting edge of the ground (y 1083.25 at x 1250), rounded into it."""
        floor = up([(1000, 1000, -500), (2000, 1333, -500), (2000, 2000, -500), (1000, 2000, -500)])
        pay = run(entry("g", floor))[1]
        for y, want in ((1083, 300), (1084, 300), (1085, 300), (1090, -100)):
            face = up([(1250, y, -500), (2000, 1333, -500), (2000, 600, -500), (1250, 600, -500)])
            self.assertEqual(self.clear(face, pay=pay), want, y)

    def test_clearance_edge_of_short_slants(self):
        """The margin is 2 to under 3 units on edges of any length, exactly 2 on upright ones."""
        for dx, dy in ((1, 0), (0, 7), (100, 0), (1, 1), (2, 1), (3, 1), (3, 4), (7, 5), (300, 299)):
            p, q = (1000, 1000), (1000 + dx, 1000 + dy)
            f = drive._edge(p, q, drive.EDGE)
            at = Fraction(-(f[0] * p[0] + f[1] * p[1] + f[2])) ** 2 / (dx * dx + dy * dy)       # distance squared
            self.assertTrue(at == 4 if 0 in (dx, dy) else 4 <= at < 9, (dx, dy, at))

    def test_clearance_narrow_face(self):
        """A face without anything inside the margin counts as a whole."""
        for w, x0, want in ((4, 1000, -100), (4, 1003, -100), (3, 1000, -100), (1, 1000, -100), (5, 1003, 800),
                            (5, 1002, -100)):
            face = up([(1000, 1000, -1000), (1000 + w, 1000, -1000), (1000 + w, 2000, -1000), (1000, 2000, -1000)])
            self.assertEqual(self.clear(face, pay=self.planes((-1000, (x0, 0, 500, 4096)))), want, (w, x0))
        face = up([(1000, 1000, -160), (1004, 1000, -160), (1004, 2000, -160), (1000, 2000, -160)])
        self.assertEqual(set(self.one(face)[1].trees), {0x3C})

    def test_clearance_highest_place_up_to_the_edge(self):
        """The margin decides only whether ground counts, not how high it is."""
        floor = up([(900, 900, -600), (2100, 900, 0), (2100, 2100, 0), (900, 2100, -600)])
        pay = run(entry("g", floor))[1]
        self.assertEqual(self.clear(sq(1000, 1000, -1000), pay=pay), 350)           # -550 at x 1000

    def test_clearance_narrow_ground(self):
        face = sq(1000, 1000, -1000)
        for rect in ((1505, 0, 40, 4096), (1555, 1555, 40, 40), (1777, 1333, 1, 1)):
            self.assertEqual(self.clear(face, pay=self.planes((-700, rect))), 200, rect)

    def test_clearance_slope_over_slope(self):
        face = up([(1000, 1030, -1000), (2000, 1030, -700), (2000, 1900, -700), (1000, 1900, -1000)])
        floor = up([(900, 1010, -500), (2100, 1010, -500), (2100, 1990, -207), (900, 1990, -207)])
        pay = run(entry("g", floor))[1]
        self.assertEqual(self.clear(face, pay=pay), 105)                # -494.02 at y 1030: the smaller room

    def test_clearance_storey_limit_across_the_face(self):
        floor = up([(1000, 900, -1100), (2000, 900, -1500), (2000, 2100, -1500), (1000, 2100, -1100)])
        pay = run(entry("g", floor))[1]
        self.assertEqual(self.clear(sq(1000, 1000, -1000), pay=pay), -346)          # up to 246 above, at x 1365
        self.assertEqual(self.clear(sq(1365, 1000, -1000, 600), pay=pay), 800)      # exactly from there on
        self.assertEqual(self.clear(sq(1363, 1000, -1000, 600), pay=pay), 800)      # only in the margin
        self.assertEqual(self.clear(sq(1362, 1000, -1000, 600), pay=pay), -346)

    def test_clearance_ground_at_or_above_the_face(self):
        self.assertEqual(self.clear(sq(1000, 1000, GROUND)), -100)
        self.assertEqual(self.clear(sq(1000, 1000, GROUND + 50)), -150)
        self.assertEqual(self.clear(sq(1000, 1000, GROUND + 245)), -345)
        foot = up([(1000, 1000, GROUND + 20), (2000, 1000, -900), (2000, 2000, -900), (1000, 2000, GROUND + 20)])
        self.assertLess(self.clear(foot), 0)

    def test_clearance_other_storey(self):
        """Ground CLEAR or more above the face is another storey: a figure fits between."""
        def pay(z, x0=0, x1=4096, low=True):
            return payload(planes=[synth.plane(z, (x0, 0, x1 - x0, 4096))]
                           + [synth.plane(GROUND, (0, 0, 4096, 4096))] * low)
        face = sq(1000, 1000, -1000)
        self.assertEqual(self.clear(face, pay=pay(-1246)), 800)                     # the ground far below counts
        self.assertEqual(self.clear(face, pay=pay(-1245)), -345)
        self.assertIsNone(self.clear(face, pay=pay(-1246, low=False)))
        self.assertEqual(self.clear(face, pay=pay(-1246, low=False), thickness=20), None)
        slope = up([(1000, 1000, -1000), (2000, 1000, -700), (2000, 2000, -700), (1000, 2000, -1000)])
        self.assertEqual(self.clear(slope, pay=pay(-1246)), 500)
        self.assertEqual(self.clear(slope, pay=pay(-1245)), -645)                   # near at the high end only
        self.assertEqual(self.clear(slope, pay=pay(-1000, 1000, 1100)), -400)       # touches the high end
        self.assertEqual(self.clear(slope, pay=pay(-1000, 1900, 2000)), 500)        # as high, over the low end
        # between whole numbers: the face is at -1000 + 1/3 there, the storey 245 1/3 above it
        third = up([(1000, 1000, -1000), (1150, 1000, -999), (1150, 1300, -999), (1000, 1300, -1000)])
        self.assertLess(self.clear(third, pay=pay(-1245, 1050, 1051)), 0)

    def test_storey_builds_a_slab(self):
        ring = sq(1000, 1000, -1000)
        for z, bottom in ((-1246, -900), (-1245, GROUND)):
            pay = payload(planes=[synth.plane(h, (0, 0, 4096, 4096)) for h in (z, GROUND)])
            out, o = self.one(ring, pay=pay)
            self.assertEqual((o.bbox[5], 0x40 in o.trees), (bottom, bottom == -900))
            if bottom == -900:
                self.assert_slab(out, o, self.rings(ring)[0], bottom)

    def test_clearance_on_floor_polygons(self):
        pay = run(entry("g", sq(1200, 1200, -500, 300)))[1]                         # a floor like the game's
        self.assertEqual(self.clear(sq(1000, 1000, -1000), pay=pay), 400)

    def test_limit(self):
        ring = sq(1000, 1000, self.ROOM)
        out, o = self.one(ring)
        self.assert_slab(out, o, self.rings(ring)[0], self.ROOM + 100)
        out, o = self.one(sq(1000, 1000, self.ROOM + 1))
        self.assertEqual((o.bbox[5], set(o.trees)), (GROUND, {0x3C}))
        out, o = self.one(sq(1000, 1000, self.ROOM + 1), dicke=99)
        self.assertEqual((o.bbox[5], set(o.trees)), (self.ROOM + 100, {0x3C, 0x40}))

    def test_slope_and_triangle(self):
        slope = up([(1000, 1000, -1000), (2000, 1000, -700), (2000, 2000, -700), (1000, 2000, -1000)])
        for ring in (slope, slope[:3]):
            out, o = self.one(ring, dicke=150, spezial="schanze", material=2)
            self.assert_slab(out, o, self.rings(ring)[0], -550, 0xC000 | 2 << 6 | 45)
        at = self.ROOM + 1                      # the lowest point decides, the middle has room
        out, o = self.one(up([(1000, 1000, -900), (2000, 1000, at), (2000, 2000, at), (1000, 2000, -900)]))
        self.assertEqual(set(o.trees), {0x3C})

    def test_no_ground_is_open(self):
        ring = sq(5000, 1000, -160)
        out, o = self.one(ring)
        self.assert_slab(out, o, self.rings(ring)[0], -60)

    def test_block_as_without(self):
        foot = up([(1000, 1000, -100), (2000, 1000, -400), (2000, 2000, -400), (1000, 2000, -100)])
        for rings in ([sq(1000, 1000, self.ROOM + 1)], [foot], [foot[:3], sq(2000, 1000, -400)]):
            self.assertEqual(run(entry("a", *rings, offen=True))[1:], run(entry("a", *rings))[1:])

    def test_closed_is_the_default(self):
        ring = sq(1000, 1000, -1000)
        want = run(entry("a", ring))[1]
        for kw in ({"offen": False}, {"dicke": 20}, {"offen": False, "dicke": 1000}):
            self.assertEqual(run(entry("a", ring, **kw))[1:], (want, []))

    def test_closed_asks_nothing_new(self):
        old, drive.clearance = drive.clearance, None
        try:
            self.assertEqual(run(entry("a", sq(1000, 1000, -1000), dicke=20))[2], [])
        finally:
            drive.clearance = old

    def test_several_in_a_section(self):
        """Quads, triangles, slabs and blocks mixed: every object finds its own polygons."""
        q, t = sq(1000, 1000, -1000), sq(2000, 1000, -900)[:3]
        low, q2 = sq(3000, 1000, -160), sq(1000, 2000, -1100)
        entries = [entry("c", sq(2000, 2000, -700)), entry("a", t, low, q, offen=True, material=1),
                   entry("b", q2, offen=True, dicke=20)]
        pay, out, e = run(*entries)
        self.assertEqual(e, [])
        got = {o.bbox[:3]: o for o in new_objects(pay, out)}
        self.assertEqual(len(got), 5)
        for ring, bottom, word in ((t, -800, 0xC040), (q, -900, 0xC040), (q2, -1080, 0xC000)):
            r, = self.rings(ring)
            self.assert_slab(out, got[tuple(min(v[k] for v in r) for k in range(3))], r, bottom, word)
        for at in ((3000, 1000, -160), (2000, 2000, -700)):
            self.assertEqual((set(got[at].trees), got[at].bbox[5]), ({0x3C}, GROUND))
            self.assertEqual(carrier(out, got[at]).vertices[0][2], at[2])
        self.assertEqual(run(*entries)[1], out)

    def test_track_without_quad_template(self):
        ring = sq(1000, 1000, -1000)
        pay = _section(0, quads=False)
        chosen, e = [], []
        out = drive.apply(pay, [entry("a", ring, offen=True)], 3, e, PATTERNS, NODES, chosen)
        self.assertEqual(e, [])
        r, = self.rings(ring)
        for o, t in zip(new_objects(pay, out), ([r[0], r[1], r[2]], [r[0], r[2], r[3]]), strict=True):
            self.assert_slab(out, o, t, -900)
        self.assertEqual(chosen, [("Befahrbar a", r, 0, True, False, True, False)])        # the undivided ring

    def test_undivided_ring_decides(self):
        """Without a quad template both halves of a quad become the same, by its lowest point."""
        at = self.ROOM + 1
        slope = up([(1000, 1000, -900), (2000, 1000, -900), (2000, 2000, at), (1000, 2000, at)])
        corner = up([(1000, 1000, -1000), (2000, 1000, -900), (2000, 2000, -800), (1000, 2000, -900)])
        pay = _section(0, quads=False)
        for ring, bottom in ((slope, GROUND), (corner, -700)):
            _, out, e = run(entry("a", ring, offen=True), pay=pay)
            self.assertEqual((e, [o.bbox[5] for o in new_objects(pay, out)]), ([], [bottom] * 2))

    def test_chosen(self):
        a, b, c, d = sq(21000, 1000, -160), sq(1000, 1000, -160), sq(2000, 1000, -1000), sq(3000, 1000, -160)
        chosen, e = [], []
        es = [entry("a", a, b), entry("b", c, d, offen=True, spezial="toedlich")]
        pay = payload()
        out = drive.apply(pay, es, 3, e, PATTERNS, NODES, chosen)
        (ra, rb), (rc, rd) = self.rings(a, b), self.rings(c, d)
        self.assertEqual({o.bbox[0]: 0x40 in o.trees for o in new_objects(pay, out)},
                         {21000: False, 1000: False, 2000: True, 3000: False})
        self.assertEqual(e, [])
        self.assertEqual(chosen, [
            ("Befahrbar a", ra, 1, False, False, False, False), ("Befahrbar a", rb, 0, False, False, False, False),
            ("Befahrbar b", rc, 0, True, True, True, False), ("Befahrbar b", rd, 0, True, True, False, False)])
        chosen = []
        drive.apply(payload(), es + [entry("c", c)], 3, e, PATTERNS, NODES, chosen)
        self.assertEqual((len(e), chosen), (1, []))                                 # nothing built

    def test_format_error_changes_nothing(self):
        add, calls = objects.add_object, []

        def fail(*args):
            calls.append(args)
            if len(calls) == 2:                                                     # section 0 is built already
                raise gt.FormatError("voll")
            return add(*args)
        pay, chosen, e = payload(), ["alt"], []
        es = [entry("a", sq(1000, 1000, -1000), sq(21000, 1000, -1000), offen=True)]
        with unittest.mock.patch.object(objects, "add_object", fail):
            out = drive.apply(pay, es, 3, e, PATTERNS, NODES, chosen)
        self.assertEqual((len(calls), out, chosen, e), (2, pay, ["alt"], ["Befahrbar: voll"]))

    OPEN = "Befahrbar a: offen muss true oder false sein."
    THICK = "Befahrbar a: dicke muss eine ganze Zahl von 20 bis 1000 sein."

    def test_bad_values(self):
        def errors(**kw):
            pay, out, e = run(entry("a", sq(1000, 1000, -1000), **kw))
            self.assertEqual(out, pay)
            with self.assertRaises(convert.ConvertError) as c:                      # the same words in Blender
                convert.drive_props({"befahrbar": [entry("a", sq(1000, 1000, -1000), **kw)]})
            self.assertEqual(c.exception.messages, e)
            return e
        for bad in (1, 0, "ja", None, [], 1.0):
            self.assertEqual(errors(offen=bad), [self.OPEN])
        for bad in (100.0, True, "100", 19, 1001, None, [], -100):
            for kw in ({"offen": True}, {"offen": False}, {}):
                self.assertEqual(errors(dicke=bad, **kw), [self.THICK])
        self.assertEqual(errors(offen=1, dicke=19), [self.OPEN, self.THICK])
        for good in (20, 1000):
            self.assertEqual(run(entry("a", sq(5000, 1000, -1000), offen=True, dicke=good))[2], [])

    def test_underside_out_of_range(self):
        pay = bytearray(payload())
        for k in range(4, 8):
            struct.pack_into("<h", pay, 0x60 + 8 * k, 32700)
        pay = bytes(pay)
        ring = sq(5000, 1000, 32000)
        self.assertEqual(run(entry("a", ring, offen=True, dicke=767), pay=pay)[2], [])
        other = sq(5000, 2000, 32000)
        _, out, e = run(entry("a", ring, other, offen=True, dicke=768), pay=pay)
        self.assertEqual((out, e), (pay, ["Befahrbar a: Die Unterseite läge mit z 32768 außerhalb -32768..32767; "
                                          "Fläche höher legen oder dicke verringern."]))
        self.assertEqual(run(entry("a", ring, other, dicke=768), pay=pay)[2], [])

    def test_limits_still_hold(self):
        pay = payload(planes=[synth.plane(GROUND, (0, 0, 4096, 4096))] * (objects.MAX_OBJECTS - 1))
        a, b = (entry(n, sq(x, 1000, -1000), offen=True) for n, x in (("a", 1000), ("b", 2000)))
        self.assertEqual(run(a, pay=pay)[2], [])                                    # a slab is one object
        self.assertEqual(run(a, b, pay=pay)[2], ["Befahrbar b: Sektion 0 hätte 1001 Objekte (Grenze 1000)."])
        self.assertEqual(run(a, entry("b", sq(1500, 1000, -160)))[2], [])
        self.assertEqual(run(a, entry("b", sq(1500, 1000, -655)))[2],
                         ["Befahrbar a: Über b sind nur 245 Einheiten Platz, nötig sind 246; höher legen oder dicke "
                          "verringern."])
        z = -1000 - 1960 + 200
        self.assertEqual(corners(run(entry("a", sq(1000, 1000, z - 1), offen=True))[1], 0)[:4],
                         (-1001, -1001, -2000, -1001))


class StepHintsTest(unittest.TestCase):
    def hints(self, *entries, **j):
        return build_hints(make_gt(payload()), dict(j, befahrbar=list(entries)))

    def test_step_hints(self):
        h = self.hints(entry("a", sq(1000, 1000, GROUND - 300)))
        self.assertEqual(len(h), 1)
        self.assertRegex(h[0], r"^Befahrbar a: Kante bei \(\d+, \d+\) liegt 300 über dem Boden und wirkt als Wand\.$")
        self.assertEqual(self.hints(entry("a", sq(1000, 1000, GROUND - 60))), [])
        self.assertEqual(self.hints(entry("a", sq(1000, 1000, GROUND - 75))), [])
        self.assertEqual(len(self.hints(entry("a", sq(1000, 1000, GROUND - 76)))), 1)
        self.assertEqual(build_hints(make_gt(payload()), {}), [])

    def test_shared_edge_no_hint(self):
        # the plateau's first edge is the one the ramp meets
        r = [list(p) for p in ((1000, 1000, -400), (1000, 2000, -400), (2000, 2000, -400), (2000, 1000, -400))]
        ramp = up([(0, 1000, -100), (1000, 1000, -400), (1000, 1500, -400), (0, 1500, -100)])
        self.assertIn("(1000, 1500)", self.hints(entry("a", r))[0])
        h = self.hints(entry("a", r), entry("r", ramp))
        self.assertEqual(len(h), 1)                     # the free sides of the plateau stay, the ramp is silent
        self.assertNotIn("(1000, 1500)", h[0])
        low = [[x, y, z + 100 * (z == -400)] for x, y, z in ramp]       # ends 100 under the plateau
        self.assertIn("(1000, 1500)", self.hints(entry("a", r), entry("r", low))[0])
        aside = up([(0, 1000, -400), (1000, 1000, -400), (1000, 2000, -100), (0, 2000, -100)])  # falls along the edge
        self.assertIn("(1000, 1500)", self.hints(entry("a", r), entry("r", aside))[0])
        gap = up([(0, 1000, -400), (999, 1000, -400), (999, 2000, -400), (0, 2000, -400)])
        self.assertIn("(1000, 1500)", self.hints(entry("a", r), entry("r", gap))[0])

    def test_moved_floor_counts(self):
        a = entry("a", sq(1000, 1000, GROUND - 60))
        self.assertIn("260 über", self.hints(a, floors=[{"section": 0, "index": 0, "z": GROUND + 200}])[0])

    def test_plane_of_another_section_counts(self):
        # RATMAZE1: faces go to the hull section 0, the floor plane belongs to section 1
        geo = _section(0, planes=()) + _section(0)
        h = build_hints(make_gt(geo), {"befahrbar": [entry("a", sq(1000, 1000, GROUND - 300))]})
        self.assertEqual(len(h), 1)

    BESIDE = "Befahrbar a: Neben der Fläche ist der Untergrund tödlich; die Figur kann beim Herunterfahren ausscheiden."

    def beside(self, *faces, pay=None, **kw):
        pay = _section(0, cells2=ApplyTest.STRIPE) if pay is None else pay
        return build_hints(make_gt(pay), {"befahrbar": [entry("a", *faces, **kw)]})

    def test_deadly_beside_hint(self):
        def rect(x0, x1):
            return up([(x0, 1000, -160), (x1, 1000, -160), (x1, 1300, -160), (x0, 1300, -160)])
        self.assertEqual(self.beside(rect(1000, 1031)), [])             # type 44 also acts in the air
        self.assertEqual(self.beside(rect(1000, 1032)), [self.BESIDE])
        self.assertEqual(self.beside(rect(1000, 1032), rect(1200, 1300)), [self.BESIDE])     # one per entry
        self.assertEqual(self.beside(rect(1000, 1032), spezial="toedlich"), [])

    CONTACT = {k: 1 for k in range(48) if k % 8 == 3}       # type 1 from x 2072 to 3095

    def test_beside_counts_the_real_ground(self):
        # SCALECTR: type 1 in the face's section needs contact, but one lands on the ground of another
        face = sq(1000, 1000, -160)
        plain = _section(0, low=GROUND + 500)
        self.assertEqual(self.beside(face, pay=_section(0, cells2=self.CONTACT)), [self.BESIDE])
        self.assertEqual(self.beside(face, pay=plain + _section(0, planes=(), cells2=self.CONTACT)), [])
        # JAP: the other way round
        self.assertEqual(self.beside(face, pay=_section(0, low=GROUND + 500, cells2=self.CONTACT)
                                     + _section(0, planes=())), [self.BESIDE])
        # a deep fall is no surprise
        for deep, want in ((1000, [self.BESIDE]), (1001, [])):
            floor = synth.plane(-160 + deep, (0, 0, 4096, 4096))
            pay = _section(0, planes=[floor], low=-160 + deep, cells2=self.CONTACT)
            hints = self.beside(face, pay=pay + _section(0, planes=()))
            self.assertEqual([h for h in hints if "Kante" not in h], want)
        # another face covers it, but for the part beyond y 2200
        pay = _section(0, low=GROUND + 500, cells2=self.CONTACT) + _section(0, planes=())
        for y1, want in ((2500, []), (2200, [self.BESIDE])):
            cover = entry("b", up([(2000, 500, -160), (2500, 500, -160), (2500, y1, -160), (2000, y1, -160)]),
                          spezial="toedlich")
            self.assertEqual(build_hints(make_gt(pay), {"befahrbar": [entry("a", face), cover]}), want)

    def test_beside_deadly_polygon(self):
        pay = run(entry("x", sq(2100, 1000, GROUND - 10), spezial="toedlich"))[1]      # as the game's own floors
        self.assertEqual(self.beside(sq(1000, 1000, -160), pay=pay), [self.BESIDE])
        self.assertEqual(self.beside(sq(500, 1000, -160), pay=pay), [])

    CUT = ("Befahrbar a: Das Spiel kann die Fahrt über diese Fläche als Abkürzung werten, die Figur scheidet dann "
           "aus; Fläche verschieben%s.")

    def test_shortcut_hint(self):
        face, ground = sq(1000, 1000, -160), _section(0, low=GROUND + 500)
        near = _section(0, planes=(), cells2=ApplyTest.CUT)
        self.assertEqual(self.beside(face, pay=ground + near), [])
        self.assertEqual(self.beside(face, pay=ground + near, section=1),
                         [self.CUT % ", teilen oder andere section angeben"])
        self.assertEqual(self.beside(face, pay=ground + near, section=1, spezial="toedlich"), [])
        # the ground's own grid ends in the face: only the near section holds it
        half = _section(0, low=GROUND + 500, grid2=ApplyTest.HALF)
        for kw in ({}, {"section": 1}):
            self.assertEqual(self.beside(face, pay=half + near, **kw), [self.CUT % " oder teilen"])
        stays = _section(0, planes=(), cells2=ApplyTest.STAYS)
        self.assertEqual(self.beside(face, pay=half + stays), [])

    def test_unknown_pattern_beside(self):
        cells = {k: 4 for k in range(48) if k % 8 == 3}
        pay = _section(0, low=GROUND + 500) + _section(0, planes=(), cells2=cells)
        self.assertEqual(self.beside(sq(1000, 1000, -160), pay=pay), [self.BESIDE])

    def test_no_grid_beside_hint(self):
        # without any grid under it a figure is out as well (0x800940D4)
        pay = _section(0, grid2=(0, 0, 1024, 1024, 4, 3))
        self.assertEqual(self.beside(sq(1000, 1000, -160), pay=pay), [])
        self.assertEqual(self.beside(sq(300, 1000, -160), pay=pay), [self.BESIDE])

    def test_partly_drivable_hint(self):
        # cut into a flat triangle and one that falls 2500 over 707: steeper than 60 degrees
        v = [[1000, 1000, -100], [1000, 2000, -100], [2000, 2000, 2400], [2000, 1000, -100]]
        v = v[1:] + v[:1]
        want = "Befahrbar a: Fläche 2 ist nur zum Teil befahrbar (ein Teil ist steiler als 60°)."
        self.assertEqual([h for h in self.hints(entry("a", sq(3000, 1000, -100), v)) if "Teil" in h], [want])
        steep = entry("a", sq(3000, 1000, -100), v[1:] + v[:1])                 # cut the other way: both too steep
        self.assertEqual([h for h in self.hints(steep) if "Teil" in h], [])

    def test_box_no_partly_hint(self):
        self.assertEqual([h for h in self.hints(FacesTest().cube()) if "Teil" in h], [])

    def test_no_plane_no_hint(self):
        self.assertEqual(self.hints(entry("a", sq(21000, 1000, -900))), [])


def ramp_up(z=TOP):
    """From the ground at x 100 to height z at x 1000."""
    return up([(100, 1000, GROUND), (1000, 1000, z), (1000, 1500, z), (100, 1500, GROUND)])


def slab(x0=1000, x1=3000, z=TOP):
    return up([(x0, 1000, z), (x1, 1000, z), (x1, 1500, z), (x0, 1500, z)])


class BridgeTest(unittest.TestCase):
    """Entries with "offen" and the drive over them (bridge.py): choice, error and hints."""
    ROAD = {k: (0x20, 7 if k % 8 < 2 else 3, 0) for k in range(48)}      # 7 up to x 1047, then 3: another road
    KILLED = ("Befahrbar %s: Das Spiel wertet die Fahrt über diese Brücke als Abkürzung und die Figur scheidet aus; "
              "meist führt sie über einen anderen Teil der Strecke. Brücke verschieben oder Rampen feiner teilen.")
    LONELY = ("Befahrbar %s: Die Brücke hat keine Auffahrt; ob das Spiel sie als Abkürzung wertet, ist nicht geprüft. "
              "Lücke zwischen Rampe und Platte schließen oder die Stelle zur Probe fahren.")
    FULL = ("Befahrbar %s: Unter keiner Fläche sind 246 Einheiten Platz; alles bleibt massiv. Brücke höher legen oder "
            "dicke verringern.")
    THIN = "Befahrbar %s: dicke unter 100; nach einem Sturz aus großer Höhe kann die Figur durchfallen."
    MISSED = ("Befahrbar %s: Vor dieser Brücke kann die Figur auf %s ausscheiden; die Flächen dahinter sind nicht "
              "geprüft.")
    CUT = ("Befahrbar %s: Das Spiel kann die Fahrt über diese Fläche als Abkürzung werten, die Figur scheidet dann "
           "aus; Fläche verschieben oder teilen.")

    def crossing(self, *secs):
        return _section(0, cells2=self.ROAD, low=GROUND + 1000) + b"".join(secs)

    def built(self, pay, *entries):
        """(payload, [(section, where)], errors of check_bridges)"""
        chosen, e = [], []
        out = drive.apply(pay, list(entries), 3, e, PATTERNS, NODES, chosen)
        self.assertEqual(e, [])
        drive.check_bridges(pay, chosen, PATTERNS, NODES, e)
        return out, [f.section for f in chosen], e

    def test_section_by_the_drive(self):
        # the nearest grid names the road below as the ground does (part 13), the farther one goes on with 7
        pay = self.crossing(_section(0, planes=(), cells2=self.ROAD), _section(0, planes=(), cells2=(0, 7, 0),
                                                                              low=GROUND + 200))
        es = [entry("r", ramp_up()), entry("p", slab(), offen=True)]
        self.assertEqual(self.built(pay, es[0], entry("p", slab()))[1:], ([1, 1], []))
        out, secs, e = self.built(pay, *es)
        self.assertEqual((secs, e), ([1, 2], []))
        self.assertEqual([(o.section, 0x40 in o.trees) for o in new_objects(pay, out)], [(1, False), (2, True)])
        # by hand it stays and is refused, a deadly face keeps the choice of part 13
        self.assertEqual(self.built(pay, es[0], entry("p", slab(), offen=True, section=1))[1:],
                         ([1, 1], [self.KILLED % "p"]))
        with unittest.mock.patch.object(bridge, "choose", wraps=bridge.choose) as choose:
            self.built(pay, es[0], entry("p", slab(), offen=True, spezial="toedlich"))
        faces = choose.call_args[0][1]
        self.assertEqual([(f.where, f.open, f.deadly, f.section) for f in faces],
                         [("Befahrbar r", False, False, 1), ("Befahrbar p", True, True, 1)])

    def test_only_with_open_entries(self):
        with unittest.mock.patch.object(bridge, "choose", None), unittest.mock.patch.object(bridge, "verdict", None):
            self.built(self.crossing(), entry("r", ramp_up()), entry("p", slab()))
            pay, chosen, e = payload(), [], []
            drive.apply(pay, [entry("p", slab(9000, 9500), offen=True)], 3, e, PATTERNS, NODES, chosen)
        self.assertEqual((e, chosen), (["Befahrbar p: liegt außerhalb der Strecke."], []))

    def test_without_a_choice_the_first_one_stays(self):
        # cannot happen (what _place takes is usable), but must not end in a traceback
        with unittest.mock.patch.object(bridge, "choose", side_effect=lambda t, faces: [None] * len(faces)):
            self.assertEqual(self.built(payload(), entry("p", slab(), offen=True))[1:], ([0], []))

    def test_block_down_to_the_ground_of_its_section(self):
        # floor polygons but no plane: the lower corners of the section that is taken in the end count
        floor = up([(0, 0, GROUND), (4000, 0, GROUND), (4000, 4000, GROUND), (0, 4000, GROUND)])
        _, ground, e = run(entry("g", floor), pay=_section(0, planes=(), cells2=self.ROAD, low=GROUND + 1000))
        self.assertEqual(e, [])
        far = bytearray(_section(0, planes=(), cells2=(0, 7, 0), low=GROUND + 200))
        for k in range(4, 8):
            struct.pack_into("<h", far, 0x60 + 8 * k, 60)
        pay = ground + _section(0, planes=(), cells2=self.ROAD) + bytes(far)
        low = GROUND - 200
        out, secs, e = self.built(pay, entry("r", ramp_up(low)), entry("p", slab(z=low), offen=True))
        self.assertEqual((secs, e), ([1, 2], []))
        self.assertEqual([(o.section, o.bbox[5], set(o.trees)) for o in new_objects(pay, out)],
                         [(1, 35, {0x3C}), (2, 60, {0x3C})])

    def test_error_once_per_open_entry(self):
        pay = self.crossing(_section(0, planes=(), cells2=self.ROAD))
        pieces = [slab(1000, 2000), slab(2000, 3000)]
        halves = [up([(1000, y, TOP), (3000, y, TOP), (3000, y + 250, TOP), (1000, y + 250, TOP)])
                  for y in (1000, 1250)]
        for faces in (pieces, halves):
            got = self.built(pay, entry("r", ramp_up()), entry("p", *faces, offen=True))[2]
            self.assertEqual(got, [self.KILLED % "p"])
        self.assertEqual(self.built(pay, entry("p", *pieces, ramp_up(), offen=True))[2], [self.KILLED % "p"])
        # solid at the same place: the hint of part 13 or none, never an error
        self.assertEqual(self.built(pay, entry("p", *pieces, ramp_up()))[2], [])

    def hints(self, pay, *entries):
        return build_hints(make_gt(pay), {"befahrbar": list(entries)})

    def test_hint_no_room(self):
        low, high = slab(z=GROUND - 60), slab(3000, 4000)
        self.assertEqual(self.hints(payload(), entry("p", low, offen=True)), [self.FULL % "p"])
        self.assertEqual(self.hints(payload(), entry("p", low)), [])
        self.assertEqual(self.hints(payload(), entry("p", low, high, offen=True)), [self.LONELY % "p"])
        self.assertEqual(self.hints(payload(), entry("p", low, offen=True, dicke=20)),      # nothing there is thin
                         [self.FULL % "p"])

    def test_hint_thin(self):
        def on(**kw):
            return self.hints(payload(), entry("p", ramp_up(), slab(), slab(3000, 3500), **kw))
        self.assertEqual(on(offen=True, dicke=99), [self.THIN % "p"])
        self.assertEqual(on(offen=True, dicke=100), [])
        self.assertNotIn(self.THIN % "p", on(dicke=99))

    STEP = "Befahrbar p: Kante bei (%d, %d) liegt %d über dem Boden und wirkt als Wand."

    def test_hint_no_way_up(self):
        def on(gap):
            return self.hints(payload(), entry("r", ramp_up()),
                              *(entry(n, slab(x + gap, x + 400), slab(x + 400, x + 800), offen=True)
                                for n, x in (("p", 1000), ("q", 1800))))
        self.assertEqual([h for h in on(8) if "Kante" not in h], [])
        self.assertEqual([h for h in on(9) if "Kante" not in h], [self.LONELY % "p", self.LONELY % "q"])
        self.assertEqual([h for h in self.hints(payload(), entry("p", slab())) if "Kante" not in h], [])

    BLIND = ("Befahrbar %s: Von einer Seite konnte der Build die Auffahrt nicht prüfen; dort kann die Figur "
             "ausscheiden. Die Stelle von dieser Seite zur Probe fahren.")

    def test_hint_one_side_not_checked(self):
        down = up([(3000, 1000, TOP), (3900, 1000, GROUND), (3900, 1500, GROUND), (3000, 1500, TOP)])

        def on(near, far, *entries):
            cells = {k: (0, near if k % 8 < 4 else far, 0) for k in range(48)}      # they change at x 3096
            pay = _section(0, cells2=cells) + _section(0, planes=(), cells2=(0, 7, 0), low=GROUND - 1)
            return [h for h in self.hints(pay, *entries) if "Kante" not in h]
        one = entry("p", ramp_up(), slab(), down, offen=True)
        self.assertEqual(on(7, 7, one), [])
        self.assertEqual(on(7, 20, one), [self.BLIND % "p"])                # the line has 8 nodes
        self.assertEqual(on(20, 7, one), [self.BLIND % "p"])
        self.assertEqual(on(20, 20, one), [self.LONELY % "p"])
        self.assertEqual(on(7, 20, entry("p", ramp_up(), slab(), down)), [])
        parts = [entry("r", ramp_up()), entry("p", slab(1000, 2000), offen=True),
                 entry("q", slab(2000, 3000), offen=True), entry("s", down)]
        other = entry("x", up([(100, 2000, GROUND), (1000, 2000, TOP), (1000, 2500, TOP), (100, 2500, GROUND)]),
                      offen=True)
        got = on(7, 20, *parts, other)                              # a ramp of its own; it stays solid at its foot
        self.assertEqual([h for h in got if "Seite" in h], [self.BLIND % "p", self.BLIND % "q"])

    def test_hint_edge_joined(self):
        """An edge that the drive takes for joined (JOIN) is no wall; between solid entries it stays as it was."""
        low = GROUND - 100

        def on(gap, other=False, **kw):
            ramp = up([(100, 1000, GROUND), (1000, 1000, low), (1000, 1500, low), (100, 1500, GROUND)])
            es = [entry("p", ramp, **kw)]
            es.append(entry("q", up([(1000 + gap, 1000, low), (2000, 1000, low), (2000, 1500, low),
                                     (1000 + gap, 1500, low)]), offen=other))
            return self.STEP % (1000, 1250, 100) in self.hints(payload(), *es)
        self.assertEqual([on(g, offen=True) for g in (0, 1, 8, 9)], [False, False, False, True])
        self.assertEqual([on(g, True) for g in (0, 1, 8, 9)], [False, False, False, True])
        self.assertEqual([on(g) for g in (0, 1, 8, 9)], [False, True, True, True])

    def test_hint_edge(self):
        # a slab is no wall, a face that stays solid is one
        self.assertEqual(self.hints(payload(), entry("p", slab(), offen=True)), [self.LONELY % "p"])
        self.assertEqual(self.hints(payload(), entry("p", slab())), [self.STEP % (2000, 1500, 400)])
        low = slab(3100, 3900, GROUND - 100)
        self.assertEqual(self.hints(payload(), entry("p", ramp_up(), slab(), low, offen=True)),
                         [self.LONELY % "p", self.STEP % (3500, 1500, 100)])

    def test_hint_shortcut_only_when_solid(self):
        # the plate's only section names another node than the ground below, but the one that is brought along
        pay = bytearray(self.crossing())
        for k in range(8):                                              # its corners do not reach the plate
            struct.pack_into("<h", pay, 0x5C + 8 * k, 400 * (k & 1))
        near = _section(0, planes=(), cells2=(0x20, 7, 0))
        got = [self.hints(bytes(pay) + near, entry("r", ramp_up()), entry("p", slab(), offen=o)) for o in (False, True)]
        self.assertEqual([self.CUT % "p" in h for h in got], [True, False])

    def test_hint_shortcut_by_the_drive(self):
        # the solid end of a bridge: the ground below names its nodes too, only the drive shows it
        pay = self.crossing(_section(0, planes=(), cells2=self.ROAD), _section(0, planes=(), cells2=(0, 7, 0),
                                                                              low=GROUND + 200))
        es = entry("r", ramp_up()), entry("p", slab(1000, 2000), offen=True), entry("s", slab(2000, 3000))
        got = self.hints(pay, *es)
        self.assertEqual([h for h in got if "Kante" not in h], [self.CUT % "s"])

    def test_hint_not_reached(self):
        cells = {k: (0x20, 3, 0) for k in range(48)}
        pay = _section(0, cells2=(0, 7, 0), low=GROUND + 1000) + _section(0, planes=(), cells2=cells)
        es = [entry("r", ramp_up(), section=1), entry("p", slab(1000, 2000), slab(2000, 3000), offen=True, section=0)]
        got = [h for h in self.hints(pay, *es) if "Kante" not in h]
        self.assertEqual([h for h in got if "Abkürzung" not in h], [self.MISSED % ("p", "Befahrbar r")])
        self.assertEqual(len(got), 2)                                       # and the one of the ramp itself
        down = entry("s", up([(3000, 1000, TOP), (3900, 1000, GROUND), (3900, 1500, GROUND), (3000, 1500, TOP)]))
        self.assertNotIn(self.MISSED % ("p", "Befahrbar r"), self.hints(pay, *es, dict(down, section=0)))
        self.assertIn(self.MISSED % ("p", "Befahrbar r und Befahrbar s"), self.hints(pay, *es, dict(down, section=1)))

    def test_limits_as_in_blender(self):
        self.assertEqual((drive.THICK_MIN, drive.THICK_MAX, drive.THICK), (20, 1000, 100))
        self.assertEqual((convert.THICK_MIN, convert.THICK_MAX, convert.THICK),
                         (drive.THICK_MIN, drive.THICK_MAX, drive.THICK))


def with_body(pay, under, top=None, high=None, section=0):
    """pay with one more original object: under: ring (x, y, z) of its underside, which shows down (+0x40); top:
    ring of its cap (+0x3C) or None; high: z of the top of its box."""
    raw = [synth.poly0(r[:3]) if len(r) == 3 else synth.poly4([r[0], r[1], r[3], r[2]]) for r in (under, top or under)]
    polys = [drive._carrier(under[:1] + under[:0:-1], raw[0], 0xC000)]
    polys += [drive._carrier(top, raw[1], 0xC000)] if top else []
    out, offs = insert.add_polys(pay, section, polys)
    base, ring = objects._base(spatial.sections(out)[section]), under + (top or [])
    cap = drive.cap_chain((offs[1] - base) // 4, len(top)) if top else []
    head = bytearray(objects.BOX_HEAD)
    struct.pack_into("<hhh", head, 0, min(p[0] for p in ring), min(p[1] for p in ring),
                     min(p[2] for p in ring) if high is None else high)
    struct.pack_into("<hhh", head, 8, *(max(p[k] for p in ring) for k in range(3)))
    if top:
        struct.pack_into("<I", head, 0x3C, len(head))
    struct.pack_into("<I", head, 0x40, len(head) + 8 * len(cap))
    chain = objects._chain_tree([(offs[0], 4 if len(under) == 4 else 0, k) for k in range(len(under))], base)
    return objects.add_object(out, section, head, cap + chain)


def level(x0, y0, x1, y1, z, z1=None):
    """Counter-clockwise rectangle, from height z at x0 to z1 at x1."""
    z1 = z if z1 is None else z1
    return [(x0, y0, z), (x1, y0, z1), (x1, y1, z1), (x0, y1, z)]


class HeadroomTest(unittest.TestCase):
    """Parts of the original track in the room a figure needs over the faces of entries open below."""
    HANGS = ("Befahrbar %s: Über der Brücke ist zu wenig Platz; ein Teil der Strecke hängt 255 Einheiten oder "
             "weniger über der Fläche, die Figur bleibt hängen oder scheidet aus. Brücke verschieben oder niedriger "
             "bauen.")
    STANDS = "Befahrbar %s: Auf der Brücke steht ein Hindernis im Weg."
    Z = GROUND - 400                    # height of the face, 1000..2000 in x and y

    def said(self, pay, *entries, **kw):
        """(errors, hints about obstacles)"""
        entries = entries or (entry("a", sq(1000, 1000, self.Z), **dict({"offen": True}, **kw)),)
        chosen, e = [], []
        out = drive.apply(pay, list(entries), 3, e, PATTERNS, NODES, chosen)
        if e:
            self.assertEqual((out, chosen), (pay, []))
            return e, []
        found = drive.check_bridges(pay, chosen, PATTERNS, NODES, e)
        self.assertEqual(e, [])
        hints = drive.step_hints(pay, list(entries), chosen, PATTERNS, NODES, found).values()
        return [], [h for h in hints if "Hindernis" in h]

    def hanging(self, under, rect=(1200, 1200, 1400, 1400), thick=800, **kw):
        """A body with a cap over the rectangle, its underside at height under."""
        return with_body(payload(**kw), level(*rect, under), level(*rect, under - thick))

    def test_head(self):
        self.assertEqual(headroom.HEAD, 255)
        self.assertEqual(self.said(payload()), ([], []))
        self.assertEqual(self.said(self.hanging(self.Z - 256)), ([], []))
        self.assertEqual(self.said(self.hanging(self.Z - 255)), ([self.HANGS % "a"], []))
        self.assertEqual(self.said(self.hanging(self.Z + 100)), ([self.HANGS % "a"], []))       # through the face

    def test_step(self):
        """What ends at most STEP_WARN over the face is driven over: the top is that of the cap over the point."""
        for top, want in ((self.Z, []), (self.Z - 75, []), (self.Z - 76, [self.HANGS % "a"])):
            pay = with_body(payload(), level(1200, 1200, 1400, 1400, GROUND - 300), level(1200, 1200, 1400, 1400, top))
            self.assertEqual(self.said(pay), (want, []), top)
            # the box reaches far up elsewhere
            pay = with_body(payload(), level(1200, 1200, 1400, 1400, GROUND - 300),
                            level(1200, 1200, 1400, 1400, top), high=-2000)
            self.assertEqual(self.said(pay), (want, []), top)
            # standing
            pay = with_body(payload(), level(1200, 1200, 1400, 1400, GROUND), level(1200, 1200, 1400, 1400, top))
            self.assertEqual(self.said(pay), ([], [self.STANDS % "a"] if want else []), top)

    def test_step_at_the_point(self):
        """On a ramp the step is measured over the face at the same place, not over its lowest point."""
        ramp = entry("a", up([(1000, 1000, -300), (2000, 1000, -700), (2000, 2000, -700), (1000, 2000, -300)]),
                     offen=True)
        for x0, x1, want in ((1800, 1900, []), (1000, 1100, [self.HANGS % "a"]), (1000, 1900, [self.HANGS % "a"])):
            for cap in (True, False):                           # 390 over the low end, 70 at x 1800
                pay = with_body(payload(), level(x0, 1200, x1, 1400, GROUND - 246),
                                level(x0, 1200, x1, 1400, -690) if cap else None, -2000 if cap else -690)
                self.assertEqual(self.said(pay, ramp), (want, []), (x0, x1, cap))

    def test_no_cap_over_the_point(self):
        """Walls: the body reaches up to the top of its box."""
        for high, want in ((self.Z - 75, []), (self.Z - 76, [self.HANGS % "a"])):
            pay = with_body(payload(), level(1200, 1200, 1400, 1400, GROUND - 300), high=high)
            self.assertEqual(self.said(pay), (want, []), high)
        # the cap lies beside the face
        pay = with_body(payload(), level(1900, 1200, 2400, 1400, GROUND - 300), level(2100, 1200, 2400, 1400, -450),
                        high=-900)
        self.assertEqual(self.said(pay), ([self.HANGS % "a"], []))

    def test_cap_under_the_underside(self):
        """A lower storey of the same object is not the top of the body over it."""
        pay = with_body(payload(), level(1200, 1200, 1400, 1400, self.Z - 100),
                        level(1200, 1200, 1400, 1400, GROUND - 50), high=-1500)
        self.assertEqual(self.said(pay), ([self.HANGS % "a"], []))

    def test_sheet(self):
        """The body's own cap lies on its underside, or by rounding up to SKIN under it: it is not the ground below."""
        rect = (1200, 1200, 1400, 1400)
        for dz in (-1, 0, 1, 13, 14):                               # 14: a storey of its own
            pay = with_body(payload(), level(*rect, self.Z - 100), level(*rect, self.Z - 100 + dz), high=-1500)
            self.assertEqual(self.said(pay), ([], [self.STANDS % "a"]) if dz > 13 else ([self.HANGS % "a"], []), dz)
        # it stands on real ground all the same, that of another object at the height of the underside too
        for floor in (self.Z - 100, self.Z - 90, self.Z + 145):
            planes = [synth.plane(z, (0, 0, 4096, 4096)) for z in (GROUND, floor)]
            pay = with_body(payload(planes=planes), level(*rect, self.Z - 100), level(*rect, self.Z - 100), high=-1500)
            self.assertEqual(self.said(pay), ([], [self.STANDS % "a"]), floor)

    def test_sheet_under_the_face(self):
        """Such a cap is the top of the body, not the top of the box: nothing reaches over the face."""
        rect = (1200, 1200, 1400, 1400)
        for dz, want in ((0, []), (1, []), (13, []), (14, [self.STANDS % "a"])):    # 14: a storey, which holds it up
            pay = with_body(payload(), level(*rect, self.Z + 50), level(*rect, self.Z + 50 + dz), high=-1500)
            self.assertEqual(self.said(pay), ([], want), dz)

    def test_lower_storey_is_ground(self):
        """A cap of the same object further down is ground: less than CLEAR below the body stands."""
        rect = (1200, 1200, 1400, 1400)
        for gap, want in ((245, ([], [self.STANDS % "a"])), (246, ([self.HANGS % "a"], []))):
            pay = with_body(payload(), level(*rect, self.Z - 100), level(*rect, self.Z - 100 + gap), high=-1500)
            self.assertEqual(self.said(pay), want, gap)

    def test_bent_quad(self):
        """The game takes the plane from the corners 0, 1 and 2 as stored, the ring's 0, 1 and 3."""
        for bent in (-796, -754):
            under = [(1200, 1200, -756), (1400, 1200, -756), (1400, 1400, bent), (1200, 1400, -756)]
            pay = with_body(payload(), under, high=-1500)
            v = headroom.Bodies(sections._Track(pay, PATTERNS, NODES)).all[0][1][0]
            p = objects._poly_at(gt.Geometry(pay))[objects.read(pay)[-1].refs[0]].vertices
            self.assertTrue(all(v[1][0] * x + v[1][1] * y + v[1][2] == z for x, y, z in p[:3]), bent)

    def test_shows_up(self):
        """A polygon behind +0x40 that shows up is no underside."""
        pay = with_body(payload(), level(1200, 1200, 1400, 1400, self.Z - 100)[::-1], high=-1500)
        self.assertEqual(self.said(pay), ([], []))

    def test_every_face_and_object(self):
        a = entry("a", sq(1000, 1000, self.Z), sq(2000, 1000, self.Z), offen=True)
        self.assertEqual(self.said(self.hanging(self.Z - 100, (2200, 1200, 2400, 1400)), a),
                         ([self.HANGS % "a"], []))
        self.assertEqual(self.said(self.hanging(GROUND, (2200, 1200, 2400, 1400)), a), ([], [self.STANDS % "a"]))
        low = with_body(self.hanging(GROUND), level(1600, 1600, 1800, 1800, GROUND - 100),
                        level(1600, 1600, 1800, 1800, GROUND - 200), high=-1500)
        self.assertEqual(self.said(low), ([], [self.STANDS % "a"]))

    def test_hangs_or_stands(self):
        for gap, want in ((0, ([], [self.STANDS % "a"])), (245, ([], [self.STANDS % "a"])),
                          (246, ([self.HANGS % "a"], []))):
            self.assertEqual(self.said(self.hanging(GROUND - gap)), want, gap)

    def test_ground_right_below(self):
        """The highest ground under the body counts, not the one over it or far below."""
        def pay(*floors):
            return self.hanging(GROUND - 300, planes=[synth.plane(z, (0, 0, 4096, 4096)) for z in floors])
        self.assertEqual(self.said(pay(GROUND)), ([self.HANGS % "a"], []))
        self.assertEqual(self.said(pay(GROUND, GROUND - 100)), ([], [self.STANDS % "a"]))
        self.assertEqual(self.said(pay(GROUND + 1500)), ([self.HANGS % "a"], []))

    def test_ground_under_a_part(self):
        """It hangs where nothing is under it, though it stands beside that."""
        pay = with_body(payload(), level(1200, 1200, 1600, 1400, GROUND, GROUND - 300),
                        level(1200, 1200, 1600, 1400, -900))
        self.assertEqual(self.said(pay), ([self.HANGS % "a"], []))

    def test_margin(self):
        """As for the ground: more than EDGE units into the face."""
        for d, want in ((0, []), (2, []), (3, [self.HANGS % "a"])):
            for rect in ((500, 1200, 1000 + d, 1400), (2000 - d, 1200, 2500, 1400), (1200, 500, 1400, 1000 + d),
                         (1200, 2000 - d, 1400, 2500), (500, 500, 1000 + d, 1000 + d)):
                self.assertEqual(self.said(self.hanging(self.Z - 100, rect)), (want, []), (d, rect))

    def test_height_at_the_point(self):
        """On a slope and under a slanting underside the heights over each other count."""
        slope = up([(1000, 1000, -300), (2000, 1000, -700), (2000, 2000, -700), (1000, 2000, -300)])
        ramp = entry("a", slope, offen=True)
        for x, under, want in ((1000, -600, []), (1700, -600, [self.HANGS % "a"]), (1700, -900, [])):
            self.assertEqual(self.said(self.hanging(under, (x, 1200, x + 100, 1400)), ramp), (want, []), (x, under))
        for z0, z1, want in ((-1000, -756, []), (-1000, -754, [self.HANGS % "a"]), (-754, -1000, [self.HANGS % "a"])):
            pay = with_body(payload(), level(1200, 1200, 1400, 1400, z0, z1), level(1200, 1200, 1400, 1400, -1500))
            self.assertEqual(self.said(pay), (want, []), (z0, z1))

    def test_triangle(self):
        """The outline of the underside, not its box."""
        under = [(1900, 1900, self.Z - 100), (2600, 1900, self.Z - 100), (1900, 2600, self.Z - 100)]
        self.assertEqual(self.said(with_body(payload(), under, high=-1500)), ([self.HANGS % "a"], []))
        under = [(2600, 1900, self.Z - 100), (2600, 2600, self.Z - 100), (1900, 2600, self.Z - 100)]
        self.assertEqual(self.said(with_body(payload(), under, high=-1500)), ([], []))

    def test_only_open_entries(self):
        for pay in (self.hanging(self.Z - 100), self.hanging(GROUND)):
            self.assertEqual(self.said(pay, offen=False), ([], []))
            face = entry("a", sq(1000, 1000, self.Z))
            self.assertEqual(self.said(pay, face, entry("b", sq(2500, 1000, self.Z), offen=True)), ([], []))

    def test_solid_ramp_of_an_open_entry(self):
        ramp = up([(1000, 1000, GROUND), (1300, 1000, -200), (1300, 2000, -200), (1000, 2000, GROUND)])
        pay = self.hanging(-400, (1100, 1200, 1200, 1400))
        self.assertEqual(self.said(pay, entry("a", ramp, offen=True)), ([self.HANGS % "a"], []))

    def test_once_per_entry(self):
        def two(under):
            pay = self.hanging(under)
            return with_body(pay, level(1600, 1600, 1800, 1800, under), level(1600, 1600, 1800, 1800, under - 800))
        a = entry("a", sq(1000, 1000, self.Z), sq(2000, 1000, self.Z), offen=True)
        b = entry("b", sq(1000, 2000, self.Z), offen=True)
        self.assertEqual(self.said(two(self.Z - 100), a, b), ([self.HANGS % "a"], []))
        self.assertEqual(self.said(two(GROUND), a, b), ([], [self.STANDS % "a"]))
        both = with_body(two(GROUND), level(1200, 2200, 1400, 2400, self.Z - 100), high=-1500)
        self.assertEqual(self.said(both, a, b), ([self.HANGS % "b"], []))
        # hanging and standing over the same entry: the error
        both = with_body(self.hanging(GROUND), level(1600, 1600, 1800, 1800, self.Z - 100), high=-1500)
        self.assertEqual(self.said(both), ([self.HANGS % "a"], []))

    def test_other_section(self):
        """The game tests the objects of every section."""
        pay = with_body(payload(), level(1200, 1200, 1400, 1400, self.Z - 100), high=-1500, section=1)
        self.assertEqual(self.said(pay), ([self.HANGS % "a"], []))

    def test_no_underside(self):
        """Objects with only a cap are left out."""
        _, pay, e = run(entry("o", sq(1200, 1200, self.Z - 100)))
        self.assertEqual(e, [])
        self.assertEqual(self.said(pay), ([], []))


class SectionsTest(unittest.TestCase):
    def test_usable_order(self):
        def usable(*secs):
            return sections.usable(sections._Track(b"".join(secs), PATTERNS, NODES), sq(1000, 1000, -160))
        far, near = _section(0, planes=(), low=GROUND + 500), _section(0, planes=(), low=GROUND + 100)
        deadly = _section(0, planes=(), cells2=1)                       # the nearest of the three
        self.assertEqual(usable(far, deadly, near), [2, 0])
        self.assertEqual(usable(near, deadly, far, near), [0, 3, 2])    # equal: lowest number
        self.assertEqual(usable(deadly, _section(20000), _section(0, grid2=(9000, 0, 1024, 1024, 6, 4))), [])
        # its grid holds the face up to x 2000, but the game tests the section only up to reach + 490
        for reach, want in ((1510, [0, 1]), (1509, [1])):
            short = bytearray(near)
            for k in range(8):
                struct.pack_into("<hh", short, 0x5C + 8 * k, reach * (k & 1), 2048 * (k & 2))
            self.assertEqual(usable(bytes(short), far), want)
        self.assertEqual(usable(far, _section(0, planes=(), low=GROUND + 100, cells2=3)), [1, 0])       # acts, holds


class GroundTest(unittest.TestCase):
    def test_planes_and_polygons(self):
        cap = up([(1000, 1000, -300), (2000, 1000, -500), (2000, 2000, -500), (1000, 2000, -300)])
        pay = run(entry("a", cap, spezial="schanze"))[1]                # a floor polygon like the game's
        g = ground.Ground(pay)
        self.assertEqual(g.column(1500, 1500), [(-400, 0, 45), (GROUND, 0, 0)])
        self.assertEqual(g.column(1000, 1000), [(-300, 0, 45), (GROUND, 0, 0)])        # edges belong to it
        self.assertEqual(g.column(999, 1000), [(GROUND, 0, 0)])
        self.assertEqual(g.column(4097, 1000), [])
        self.assertEqual(g.under(1500, 1500, -400, 0), (-400, 0, 45))
        self.assertEqual(g.under(1500, 1500, -399, 0), (GROUND, 0, 0))
        self.assertEqual(g.under(1500, 1500, -390, 10), (-400, 0, 45))
        self.assertIsNone(g.under(1500, 1500, GROUND + 1, 0))

    def test_cell_of_a_floor(self):
        far = (9000, 0, 1024, 1024, 6, 4)
        pay = _section(0, grid2=far) + b"".join(
            _section(0, low=z, search=k, cells2=(0x20, n, n))
            for n, (z, k) in enumerate(((0, 1), (-100, 1), (-100, 0), (-900, 1))))
        t = sections._Track(pay, PATTERNS, NODES)
        self.assertEqual(sections._cell(t, 0, (1000, 1000, -160)), (0x20, 1, 1))       # the highest at or below
        self.assertEqual(sections._cell(t, 1, (1000, 1000, -160)), (0x20, 0, 0))       # its own first
        self.assertIsNone(sections._cell(t, 0, (8000, 1000, -160)))

    def test_endless_plane(self):
        def plane(*normal):
            return struct.pack("<3hHiI", *normal, 0x0282, 400, 0)
        pay = _section(0, planes=[plane(0, 0, -4096)])
        g = ground.Ground(pay)
        self.assertEqual(g.column(-490, 4586), [(-400, 0, 0)])
        self.assertEqual(g.column(-491, 0), [])
        self.assertEqual(ground.Ground(_section(0, planes=[plane(0, 4096, 0)])).column(0, 0), [])


class OwnTest(unittest.TestCase):
    """What trackdir needs from drive for bridges with a section of their own (part 15)."""
    ROAD = BridgeTest.ROAD
    KILLED = BridgeTest.KILLED
    STRAYS = ("Befahrbar %s: Die Figur scheidet auf dieser Brücke trotz eigenem Abschnitt aus. Meist hat die Fahrlinie "
              "dort zu viele Punkte: weiter auseinander setzen oder einige löschen; bei einem Umweg die Füße näher "
              "zusammen. Sonst stoßen an einem Fuß zwei Straßen aneinander: Fuß verschieben oder schmaler bauen.")

    def road(self):
        """Section 0 has the ground; over the plate its cells and those of section 1 name another road."""
        return _section(0, cells2=self.ROAD, low=GROUND + 1000) + _section(0, planes=(), cells2=self.ROAD)

    def test_faces_are_numbered_as_built(self):
        bent = up([(0, 3000, TOP), (900, 3000, TOP), (900, 3900, TOP - 300), (0, 3900, TOP)])
        wall = [[0, 0, 0], [0, 0, -500], [500, 0, -500], [500, 0, 0]]
        es = [entry("a", wall, bent, slab()), entry("t", slab(4000, 5000), offen=True, spezial="toedlich"),
              entry("b", ramp_up(), offen=True, section=1)]
        chosen, e = [], []
        drive.apply(self.road(), es, 3, e, PATTERNS, NODES, chosen)
        self.assertEqual(e, [])
        self.assertEqual([(f.where, f.ring, f.open, f.deadly) for f in drive.faces(es)],
                         [(f.where, f.ring, f.open, f.deadly) for f in chosen])
        self.assertEqual([f.section for f in drive.faces(es)], [None] * 4 + [1])

    def test_bridges(self):
        es = [entry("r", ramp_up()), entry("p", slab(), offen=True), entry("q", slab(4500, 5000), offen=True),
              entry("t", slab(3000, 3500), offen=True, spezial="toedlich")]
        self.assertEqual(drive.bridges(es, {1: "x"}), [([0, 1], [1], None)])
        self.assertEqual(drive.bridges(es, [2, 1]), [([0, 1], [1], None), ([2], [2], None)])
        es[1]["section"] = 0
        self.assertEqual(drive.bridges(es, [1]), [([0, 1], [1], "Befahrbar p: Diese Brücke braucht einen eigenen "
                                                   "Streckenabschnitt; dafür section weglassen.")])

    def test_drawn_into(self):
        bent = up([(0, 3000, TOP), (900, 3000, TOP), (900, 3900, TOP - 300), (0, 3900, TOP)])       # two pieces
        wall = [[0, 0, 0], [0, 0, -500], [500, 0, -500], [500, 0, 0]]
        es = [entry("u", slab(), visible=False), entry("a", wall, bent, slab()), entry("b", slab())]
        self.assertEqual(drive.drawn_into(es, {0: 7, 1: 8, 2: 8, 4: 9}), {(0, 1): 8, (1, 0): 9})
        self.assertEqual(drive.drawn_into(es, {}), {})

    def test_lost(self):
        """Faces that no section holds: by number, unless they are solid, deadly, by hand or beside the track."""
        far = up([(1000, 4200, TOP), (1500, 4200, TOP), (1500, 4900, TOP), (1000, 4900, TOP)])
        pay, held = payload(), "ragt über Sektion 0 hinaus; Fläche teilen oder section angeben."

        def on(*entries):
            chosen, e, lost = [], [], {}
            out = drive.apply(pay, list(entries), 3, e, PATTERNS, NODES, chosen, lost=lost)
            self.assertEqual((out, chosen), (pay, []))
            return e, lost
        solid = entry("s", slab())
        # the overlap waits until all faces have a section
        twice = [solid, entry("a", slab(1000, 2000), far, offen=True)]
        self.assertEqual(on(*twice), ([], {2: "Befahrbar a: " + held}))
        e = []
        own = drive.own_sections(pay, drive.faces(twice), [([1], [1]), ([2], [2])], e)
        self.assertEqual(drive.apply(pay, twice, 3, e, PATTERNS, NODES, own=own, lost={}), pay)
        self.assertEqual(e, ["Befahrbar s: Über a sind nur 0 Einheiten Platz, nötig sind 246; höher legen oder dicke "
                             "verringern."])
        self.assertEqual(on(solid, entry("a", far, offen=True)), ([], {1: "Befahrbar a: " + held}))
        for kw in ({}, {"offen": True, "spezial": "toedlich"}):
            self.assertEqual(on(entry("a", far, **kw)), (["Befahrbar a: " + held], {}))
        e, lost = on(entry("a", far, offen=True, section=0))
        self.assertEqual((len(e), lost), (1, {}))
        self.assertEqual(on(entry("a", slab(9000, 9500), offen=True)),
                         (["Befahrbar a: liegt außerhalb der Strecke."], {}))

    def test_own_section(self):
        """The plate is built in the new section; the other bridge is chosen as without it."""
        pay = self.road()
        es = [entry("r", ramp_up()), entry("p", slab(), offen=True), entry("q", slab(4500, 5000), offen=True)]
        plain, chosen, e = [], [], []
        drive.apply(pay, es, 3, e, PATTERNS, NODES, plain)
        own = drive.own_sections(pay, drive.faces(es), [([0, 1], [1])], e)
        self.assertEqual((e, own.sections, own.payload[4:len(pay)]), ([], {1: 2}, pay[4:]))
        out = drive.apply(pay, es, 3, e, PATTERNS, NODES, chosen, own)
        self.assertEqual(e, [])
        self.assertEqual([f.section for f in chosen], [plain[0].section, 2, plain[2].section])
        self.assertEqual([o.section for o in new_objects(own.payload, out)], sorted(f.section for f in chosen))
        gt.Geometry(out)

    def bottoms(self, pay, es, under):
        """Bottoms of the boxes of the faces, all solid and in one new section. under: whether they have undersides."""
        e, chosen, numbers = [], [], list(range(len(drive.faces(es))))
        own = drive.own_sections(pay, drive.faces(es), [(numbers, numbers)], e)
        out = drive.apply(pay, es, 3, e, PATTERNS, NODES, chosen, own)
        self.assertEqual(e, [])
        self.assertEqual({f.slab for f in chosen}, {False})     # to the hints they are solid all the same
        got, polys = new_objects(own.payload, out), objects._poly_at(gt.Geometry(out))
        for o, f in zip(got, chosen):
            self.assertEqual((o.section, set(o.trees)), (1, {0x3C, 0x40} if under else {0x3C}))
            self.assertLess(o.bbox[2], o.bbox[5])
            down = [polys[r] for r in o.refs if polys[r].normal[2] > 0]
            self.assertEqual(len({id(q) for q in down}), under)
            for q in down:
                self.assertEqual(sorted(q.vertices), sorted((x, y, o.bbox[5]) for x, y, _ in f.ring))
        return [o.bbox[5] for o in got]

    def blocks(self, floor, *faces, under=False, **kw):
        """bottoms over a floor polygon without any plane."""
        _, pay, e = run(entry("g", up(floor)), pay=_section(0, planes=(), low=GROUND + 1000))
        self.assertEqual(e, [])
        return self.bottoms(pay, [entry("p", *faces, offen=True, **kw)], under)

    def test_block_in_its_own_section(self):
        """A solid face reaches down to the ground, also to one that lies lower than the whole bridge."""
        level = [(0, 0, GROUND), (4000, 0, GROUND), (4000, 4000, GROUND), (0, 4000, GROUND)]
        self.assertEqual(self.blocks(level, slab(z=GROUND - 345)), [GROUND])
        self.assertEqual(self.blocks(level, slab(z=GROUND - 265), dicke=20), [GROUND])
        self.assertEqual(self.blocks(level, slab(z=GROUND - 60), ramp_up(GROUND - 60)), [GROUND] * 2)

    def test_block_over_sloping_ground(self):
        def slope(z0, z1):
            return [(0, 0, z0), (4000, 0, z1), (4000, 4000, z1), (0, 4000, z0)]
        # 200 lower under the far end, all of it at most thickness and CLEAR under the face: no gap
        bottom, = self.blocks(slope(GROUND - 100, GROUND + 300), slab(z=GROUND - 60))
        self.assertIn(bottom, (GROUND + 199, GROUND + 200))
        # 600 lower: the last point near enough, at x 1950, counts; behind it there is room below
        self.assertEqual(self.blocks(slope(GROUND - 300, GROUND + 900), slab(z=GROUND - 60), under=True),
                         [GROUND + 285])

    def over_two_roads(self, apart, thick, beside, *faces, under=False):
        """bottoms over a road that ends at x 3000 - beside, with another one below it."""
        pay = _section(0, planes=[synth.plane(GROUND, (0, 0, 3000 - beside, 4096)),
                                  synth.plane(GROUND + apart, (0, 0, 4096, 4096))])
        return self.bottoms(pay, [entry("p", *(faces or (slab(z=GROUND - 60),)), offen=True, dicke=thick)], under)

    def test_block_stops_at_the_upper_storey(self):
        """The road below stays free, though the face reaches a bit over the edge of the upper one."""
        for apart in (300, 400, 500, 900):
            for thick in (100, 400):
                for beside in (0, 1, 2):
                    self.assertEqual(self.over_two_roads(apart, thick, beside), [GROUND], (apart, thick, beside))
                # far over the edge the lower road counts where a slab would leave no room above it
                counts = 60 + apart < thick + 246
                self.assertEqual(self.over_two_roads(apart, thick, 200, under=not counts),
                                 [GROUND + apart if counts else GROUND], (apart, thick))
        # 245 of room is a wall in the game, with 246 a figure passes
        self.assertEqual(self.over_two_roads(285, 100, 200), [GROUND + 285])
        self.assertEqual(self.over_two_roads(286, 100, 200, under=True), [GROUND])

    def test_underside_over_the_edge_of_a_table(self):
        """Most of the face hangs over the lower road: without an underside every jump there would lift the figure."""
        foot = up([(1000, 1000, GROUND), (3000, 1000, GROUND - 300), (3000, 1500, GROUND - 300), (1000, 1500, GROUND)])
        for apart in (400, 700):
            self.assertEqual(self.over_two_roads(apart, 100, 1900, under=True), [GROUND])
            self.assertEqual(self.over_two_roads(apart, 100, 1900, foot, under=True), [GROUND])
            self.assertEqual(self.over_two_roads(apart, 100, 0, foot), [GROUND])        # all of it on the table

    def test_underside_without_ground(self):
        """Over nothing the box ends at the lowest point of the face, 1 below when it is level."""
        pay = _section(0, planes=(), low=GROUND + 1000)
        self.assertEqual(self.bottoms(pay, [entry("p", slab(z=TOP))], True), [TOP + 1])
        for steep in ([(1000, 1000, TOP), (2000, 1000, TOP), (2000, 2000, TOP + 300), (1000, 2000, TOP + 300)],
                      [(1000, 1000, TOP), (2000, 1000, TOP + 200), (1000, 2000, TOP + 300)]):
            self.assertEqual(self.bottoms(pay, [entry("p", up(steep))], True), [TOP + 300])

    def test_block_without_a_point_inside(self):
        # nothing of it lies EDGE inside: it ends at its lowest point, or 1 below when it is level
        narrow = up([(1000, 1000, GROUND - 60), (1003, 1000, GROUND - 60), (1003, 1500, GROUND - 30),
                     (1000, 1500, GROUND - 30)])
        self.assertEqual(self.over_two_roads(400, 100, 0, narrow), [GROUND - 30])
        level = up([(x, y, GROUND - 60) for x, y in ((1000, 1000), (1003, 1000), (1003, 1500), (1000, 1500))])
        self.assertEqual(self.over_two_roads(400, 100, 0, level), [GROUND - 59])
        # one that is narrower than the grid of points has some all the same
        wide = up([(x, y, GROUND - 60) for x, y in ((1001, 1001), (1009, 1001), (1009, 1040), (1001, 1040))])
        self.assertEqual(self.over_two_roads(400, 100, 0, wide), [GROUND])

    def test_check_bridges(self):
        """An elimination is lost where a section of its own may help, else an error, there on solid faces too."""
        pay = self.road()
        es = [entry("r", ramp_up()), entry("p", slab(1000, 2000), slab(2000, 3000), offen=True),
              entry("s", slab(3000, 3500))]
        chosen, e = [], []
        drive.apply(pay, es, 3, e, PATTERNS, NODES, chosen)

        def on(**kw):
            e = []
            return drive.check_bridges(pay, chosen, PATTERNS, NODES, e, **kw)[0], e
        killed, said = on()
        self.assertEqual((killed, said), ({1}, [self.KILLED % "p"]))
        lost = {}
        self.assertEqual(on(lost=lost), (killed, []))
        self.assertEqual(lost, {1: self.KILLED % "p"})
        lost = {}
        self.assertEqual(on(own={0, 1, 2, 3}, lost=lost), (killed, [self.STRAYS % "p"]))
        self.assertEqual(lost, {})
        with unittest.mock.patch.object(bridge, "verdict", lambda *_: ({0, 3}, set(), {}, set())):
            self.assertEqual(on(own={0, 1, 2, 3}, lost=lost)[1], [
                "Befahrbar p: Auf Befahrbar %s scheidet die Figur aus; für eine Kreuzung müssen auch die Rampen unten "
                "offen sein." % n for n in "rs"])
            self.assertEqual((on(lost=lost)[1], lost), ([], {}))


if __name__ == "__main__":
    unittest.main()
