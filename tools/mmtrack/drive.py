"""Drivable floors with a surface (part 13; NOTES.md, "Strecken-Editor Teil 13: Spike Nähte").

track.json "befahrbar": [{"name", "faces": [{"v": [[x, y, z]] * 3|4, ...}], "visible"?, "spezial"?,
"material"?, "section"?}]. Every face that shows upwards and is at most MAX_SLOPE steep becomes an
invisible carrier polygon and a type-1 object of its own, built like the game's one-polygon caps: an
edge chain at +0x3C (cap_chain), no wall tree, box from the highest point down to the ground.
Drawing the faces of the visible entries (drawn) is decor's job. Messages are German.

- Up: Blender exports faces turning outwards, and convert.py only rotates; a face seen from above so
  turns clockwise in the game's x/y (its right-hand normal has z < 0, z grows downwards). The game
  stores caps the other way round (counter-clockwise, normal z < 0): rings are reversed here.
- The game ignores a floor more than CORNER_REACH above the section's upper corners (the figure
  falls through and bounces for ever): those corners are raised. Nor does it look for floors more
  than CORNER_SIDE beside or CORNER_BELOW under the section: such faces are errors.
- After every contact the game looks the figure up in the second grid (+0xB0) of the floor's section,
  then in those of all sections (0x80094010); without a grid close enough below it the figure has no
  hold and the throttle does nothing. Only sections that hold the figure everywhere on the face count.
- A normal floor (surface type 0) takes the type of the grid's cell (0x80093470), which is deadly in
  many places off the road: sections with such cells under the face are out.
- The cell also names the next node of the racing line. The game follows it only to neighbouring nodes
  (0x8008FA38); a cell with bit 5 that names another one eliminates a figure with contact as if it had
  taken a shortcut. Without the bit the last node merely stays, and may be too old for the ground where
  the figure lands.
- Choice of the section (_place, _risk), the most important first: no deadly ground on the face, no
  shortcut, the nodes of the real ground under it (else neighbours), no other acting cells, the grid
  nearest below. "section" sets it by hand; it is checked likewise and never replaced.
"""
import math
import struct
from dataclasses import dataclass
from fractions import Fraction

from . import blocks, decor, gt, insert, objects, spatial
from .ground import Ground
from .gt import FormatError

SPEZIAL = {"normal": 0, "schanze": 45, "schanze2": 46, "schanze3": 47, "toedlich": 1}
MAX_SLOPE = 60              # degrees; steeper faces are walls
STEP_WARN = 75              # higher edges stop the drivers
CORNER_REACH = 1960         # of the section's upper corners
CORNER_RESERVE = 200
CORNER_SIDE = 490           # the game tests a section this far around its corners in x/y
CORNER_BELOW = 980          # and this far below its lower corners
GRID_ABOVE = 40             # the figure's point for the second grids lies this far above its feet
GRID_REACH = 57             # a grid of another section holds a figure's point this far above it
# surface types of grid cells (jump table 0x80085268). 11, 44, 52, 54 and 63 also act in the air, 30 with
# a wall touched; 48 only acts from a polygon.
DEADLY = {1, 11, 15, 20, 30, 44, 51, 52, 53, 54, 63}
ACTING = {3, 6, 8, 31, 32, 33, 34, 35, 45, 46, 47, 49}      # water, springs, jumps, current
AIR = {11, 44, 52, 54, 63}  # act without contact
ALWAYS = 11                 # stands for no grid at all and for patterns the track does not have
SHORTCUT = 0x20             # byte 0 of a cell: a node out of turn eliminates
SPACING = 50                # of the points at which the real ground is looked up
AROUND = 400                # a figure that leaves a face keeps its section until it lands
ABYSS = 1000                # ground further below a face than this is none to come from or to land on
CORNERS = 0x5C              # section header: 8 corners (x, y, z, pad s16), 0-3 upper, 4-7 lower


DEADLY_GROUND = "Der Untergrund der Strecke ist hier tödlich (Sektion %d); Fläche verschieben%s."
SHORT_CUT = ("Das Spiel kann die Fahrt über diese Fläche als Abkürzung werten, die Figur scheidet dann aus; "
             "Fläche verschieben%s.")
BEYOND = "ragt über Sektion %d hinaus; Fläche teilen%s."


def surface_word(a, material):
    return 0xC000 | material << 6 | a


def cap_chain(index, nv):
    """Edge chain (poly, flags, a, b) over one convex polygon (index from the section's polygon
    base), as on the original caps. Node k tests edge k of the ring (quads: 0-1-3-2); outside is
    free (a = -1), inside goes on to the next node, the last one holds the polygon. The polygon
    turns counter-clockwise in x/y."""
    if nv not in (3, 4):
        raise ValueError("nv must be 3 or 4")
    leaf = index if index < 0x8000 else index - 0x10000
    out = []
    for k in range(nv):
        e = k if nv == 3 else 4 + k
        fl = (e & 3) | ((e & 4) << 4) | 0x04
        if k == 0:
            fl |= 0x100
        if k == nv - 1:
            out.append((index, fl | 0x08 | 0x20 | (0x100 if nv == 4 else 0), -1, leaf))
        else:
            out.append((index, fl, -1, k + 1))
    return out


def _turn(a, b, c):
    """> 0 when a, b, c turn counter-clockwise in x/y."""
    return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])


def _normal(a, b, c):
    """Right-hand normal (b - a) x (c - a), not normalised."""
    u, w = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
    return u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]


def _drivable(ring):
    x, y, z = _normal(*ring[:3])
    return z < 0 and 4 * z * z >= x * x + y * y + z * z         # cos(MAX_SLOPE) = 1/2


def _pieces(ring):
    """(the ring, or two triangles when it is a bent or not strictly convex quad; whether its edges
    cross in x/y). A flat upright quad stays whole, it is no floor anyway. Bent by up to 1 unit still
    counts as flat (rounding), as in Blender's export; both c against the plane a-b-d, from which the
    game takes the height (_carrier stores a, d, b first), and d against a-b-c. On long thin planes the
    two differ a lot."""
    if len(ring) == 3:
        return [ring], False
    a, b, c, d = ring
    turns = [_turn(ring[i - 1], ring[i], ring[(i + 1) % 4]) for i in range(4)]
    n, m = _normal(a, b, c), _normal(a, b, d)
    off = sum(n[k] * (d[k] - a[k]) for k in range(3))           # the same for c and m, but for the sign
    if off * off <= min(sum(v * v for v in n), sum(v * v for v in m)) and (
            min(turns) > 0 or max(turns) < 0 or not any(turns)):
        return [ring], False
    crossed = sum(t > 0 for t in turns) == 2 == sum(t < 0 for t in turns)
    area = turns[1] + turns[3]
    if turns[1] * area < 0 or turns[3] * area < 0:              # reflex corner b or d: cut there
        return [[a, b, d], [b, c, d]], crossed
    return [[a, b, c], [a, c, d]], crossed                      # as decor


def cut(v):
    """Corner numbers of the pieces of a face with the corners v, cut as its floor is: for decor.apply,
    which so draws the surface that is driven on."""
    return [[p[3] for p in piece] for piece in _pieces([tuple(p) + (i,) for i, p in enumerate(v)])[0]]


def _corners(f):
    """Corners of a face of track.json as tuples, None when malformed."""
    v = f.get("v") if isinstance(f, dict) else None
    if not isinstance(v, list) or len(v) not in (3, 4) or not all(decor._int3(p) for p in v):
        return None
    return [tuple(p) for p in v]


def drivable_faces(entry, where, errors):
    """Rings (3 or 4 corners, counter-clockwise in the game's x/y) of the entry's faces that become
    floor. Faces that show down or sideways or are too steep are left out; none left is an error."""
    out, first = [], len(errors)
    for i, f in enumerate(entry["faces"], 1):
        v = _corners(f)
        if v is None:
            errors.append("%s, Fläche %d: v muss 3 oder 4 Ecken [x, y, z] mit ganzen Zahlen haben." % (where, i))
            continue
        pieces, crossed = _pieces(v)
        rings = [r[:1] + r[:0:-1] for r in pieces if _drivable(r)]
        if rings and crossed:
            errors.append("%s, Fläche %d: Die Kanten kreuzen sich." % (where, i))
        out += rings
    if not out and len(errors) == first:
        errors.append("%s: keine Fläche ist befahrbar (flacher als %d° und nach oben)" % (where, MAX_SLOPE))
    return out


def _where(n, d):
    """How messages name entry d, the n-th of "befahrbar"."""
    return "Befahrbar %s" % (d["name"] if isinstance(d, dict) and isinstance(d.get("name"), str) else n)


def drawn(drive):
    """[(where, entry)] of the entries to draw: all but "visible": false. For decor.apply (drawn) and the
    images they use; malformed entries are left out, apply reports them."""
    return [(_where(n, d), d) for n, d in enumerate(drive if isinstance(drive, list) else [], 1)
            if isinstance(d, dict) and isinstance(d.get("faces"), list) and d.get("visible") is not False]


def _entries(drive, errors):
    """[(where, entry, rings)] of the well-formed entries."""
    if drive is None:
        return []
    if not isinstance(drive, list):
        errors.append("befahrbar muss eine Liste sein.")
        return []
    out = []
    for n, d in enumerate(drive, 1):
        where = _where(n, d)
        if not isinstance(d, dict) or not isinstance(d.get("faces"), list):
            errors.append("%s: Feld faces (Liste von Flächen) fehlt." % where)
            continue
        want, vis = d.get("section"), d.get("visible", True)
        if want is not None and (isinstance(want, bool) or not isinstance(want, int)):
            errors.append("%s: section muss eine ganze Zahl sein (%r)." % (where, want))
            continue
        if not isinstance(vis, bool):
            errors.append("%s: visible muss true oder false sein (%r)." % (where, vis))
            continue
        out.append((where, d, drivable_faces(d, where, errors)))
    return out


def _centre(ring):
    return tuple(Fraction(sum(v[k] for v in ring), len(ring)) for k in range(3))


def _ground(floors, point):
    """(z, section) of the nearest horizontal floor plane (blocks.floors_xy) of any section at or below
    the point (the game tests the objects of every section), or None; equal z: lowest section."""
    x, y, z = point
    return min(((f[1], f[0]) for f in floors if f[2] <= x <= f[4] and f[3] <= y <= f[5] and f[1] >= z), default=None)


def _overlap(p, q):
    """True when two convex counter-clockwise rings share an area in x/y (no edge separates them)."""
    if any(max(v[k] for v in a) <= min(v[k] for v in b) for a, b in ((p, q), (q, p)) for k in (0, 1)):
        return False
    return not any(all(_turn(a[i - 1], a[i], v) <= 0 for v in b) for a, b in ((p, q), (q, p)) for i in range(len(a)))


def _check_overlaps(entries, errors):
    for i, (where, _, rings) in enumerate(entries):
        if any(_overlap(r, q) for k, r in enumerate(rings) for q in rings[:k]):
            errors.append("%s: überdeckt sich selbst (Brücken gehen noch nicht)." % where)
        for other, _, rings2 in entries[:i]:
            if any(_overlap(r, q) for r in rings for q in rings2):
                errors.append("%s: überdeckt %s (Brücken gehen noch nicht)." % (where, other))


def _templates(payload):
    """{kind: raw} of the first invisible triangle (0) and quad (4) of the track."""
    out = {}
    for p in gt.Geometry(payload).polys():
        if p.kind in (0, 4):
            out.setdefault(p.kind, bytes(p.raw))
    return out


def _carrier(ring, raw, word):
    """The ring as an invisible polygon with the surface word."""
    p = gt.Poly(4 if len(ring) == 4 else 0, raw)
    p.vertices = [ring[0], ring[1], ring[3], ring[2]] if len(ring) == 4 else ring
    n = _normal(*p.vertices[:3])
    n2 = sum(c * c for c in n)
    # -n * 4096 / |n|, rounded to the nearest whole number without floats
    p.normal = tuple((math.isqrt(c * c * 8192 * 8192 // n2) + 1) // 2 * (-1 if c > 0 else 1) for c in n)
    p.surface_flags = word
    return p


class _Track:
    """What the choice of a section needs to know. patterns: chunk 20; nodes: the racing line that the grid
    cells of the payload name."""

    def __init__(self, payload, patterns, nodes):
        self.payload, self.patterns = payload, patterns
        self.secs = spatial.sections(payload)
        self.grids = _grids(payload, self.secs)
        self.floors = blocks.floors_xy(payload)
        self.ground = Ground(payload)
        self.links = [{i, n.next, n.b} for i, n in enumerate(nodes)]

    def neighbours(self, a, b):
        """True when the game goes on from node a to node b (0x8008FA38; its third way, over the node it
        expects next, is left out: it depends on the drive)."""
        return b in self.links[a] or b < len(self.links) and a in self.links[b]


def _place(track, ring, want, deadly=False):
    """(section, ground z, None) for a face, or (None, None, problem). Section: want, else of those that
    hold the face without deadly ground on it the first by _risk, then the one whose second grid lies
    nearest below its centre. Ground: the floor plane under the centre, else the lowest of the section's
    lower corners. deadly: the face is deadly itself, what lies under it does not matter."""
    payload, secs, grids = track.payload, track.secs, track.grids
    centre = _centre(ring)
    at = tuple(int(v) for v in centre)
    near = [i for i, s in enumerate(secs) if any(s.cells) and _within(payload, s, [centre])]
    order = [i for _, i in sorted((_depth(grids[i], at), i) for i in near)]
    usable = (i for i in order if _within(payload, secs[i], ring) and _holds(grids, i, ring, at))
    if want is not None:
        if not _within(payload, secs[want], ring):
            return None, None, BEYOND % (want, ", andere section angeben oder weglassen")
        if not _holds(grids, want, ring, at):
            return None, None, ("Sektion %d hat hier kein Bodenraster (die Figur hätte keinen Halt); andere "
                                "section angeben oder Fläche verschieben." % want)
        if _risk(track, want, ring, deadly)[0]:
            other = not all(_risk(track, i, ring, deadly)[0] for i in usable)
            return None, None, DEADLY_GROUND % (want, " oder andere section angeben" if other else "")
        sec = want
    else:
        best = None
        for i in usable:
            risk = _risk(track, i, ring, deadly)
            if best is None or risk < best[0]:
                best = risk, i
            if not any(risk):
                break
        if best is None:
            sec = decor.section_of(payload, centre)
            near = near or [sec] * (sec is not None)
            if not near:
                return None, None, "liegt außerhalb der Strecke."
            if len(near) == 1 and not _within(payload, secs[near[0]], ring):
                return None, None, BEYOND % (near[0], " oder section angeben")
            return None, None, ("keine Sektion trägt die ganze Fläche (die Figur hätte keinen Halt); Fläche "
                                "teilen oder verschieben.")
        risk, sec = best
        if risk[0]:
            return None, None, DEADLY_GROUND % (sec, "")
    ground = _ground(track.floors, centre)
    if ground is not None:
        return sec, ground[0], None
    return sec, max(struct.unpack_from("<h", payload, _corner_z(payload, sec, k))[0] for k in range(4, 8)), None


@dataclass
class _Grid:
    """Second grid of a section. rows (m0, m1, m2, t) give 4096 * the local x, y, z of a point; it covers
    0 <= x, y < ends; search: the game's search over all sections looks at it (+0xC2). Nothing here
    depends on the section's corners, which apply raises."""
    rows: list
    ends: tuple
    search: bool
    size: tuple                 # of a cell
    cells: bytes                # 8 each; byte 3 names the pattern (chunk 20) with the types of 8 x 8 parts


def _grids(payload, secs):
    out = []
    for s in secs:
        w, h, nx, ny, cells = struct.unpack_from("<4HI", payload, s.offset + 0xB0)
        shift = struct.unpack_from("<4h", payload, s.offset + 0xBC)
        out.append(_Grid([s.rotation[3 * k:3 * k + 3] + (4096 * (s.translation[k] + shift[k]),) for k in range(3)],
                         (w * nx, h * ny), shift[3] != 0, (w, h),
                         payload[s.offset + cells:s.offset + cells + 8 * nx * ny]))
    return out


def _local(grid, point):
    """Local x, y, z in the grid of the figure's point over a point (whole numbers) of a floor."""
    x, y, z = point
    return [(m[0] * x + m[1] * y + m[2] * (z - GRID_ABOVE) + m[3]) >> 12 for m in grid.rows]


def _depth(grid, at):
    """Sort key: the grids the game's search takes come first, the nearest below the point in front
    (0x800278AC: local z <= 0, a later section only wins when it is higher)."""
    z = _local(grid, at)[2]
    return (0 if grid.search and z <= 0 else 1), abs(z)


class _Area:
    """The figure's points over a face and around it in x/y, in the face's plane. Exact but for the game's
    rounding to whole numbers, which is taken at its worst: up to 1 unit beside slanting edges and, on
    slopes, 2 units and what the slope makes of 1 unit in height (under 4.5 in all). Level rectangles
    have no such margin."""

    def __init__(self, ring, around=0):
        a, b, c = ring[0], ring[1], ring[-1]                    # the game's plane (_carrier)
        n = _normal(a, b, c)
        self.u, self.v = Fraction(-n[0], n[2]), Fraction(-n[1], n[2])       # z = u * x + v * y + z0
        self.z0 = a[2] - self.u * a[0] - self.v * a[1] - GRID_ABOVE
        self.slack = 2 + abs(self.u) + abs(self.v) if self.u or self.v else 0
        x0, y0 = (min(p[k] for p in ring) - around for k in (0, 1))
        x1, y1 = (max(p[k] for p in ring) + around for k in (0, 1))
        piece = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], []
        for i, q in enumerate(ring):
            p = ring[i - 1]
            ex, ey = q[0] - p[0], q[1] - p[1]
            if ex and ey:
                far = around * (math.isqrt(ex * ex + ey * ey) + 1)
                piece = _cut(piece, (-ey, ex, ey * p[0] - ex * p[1] + abs(ex) + abs(ey) + far), True)
        self.piece = piece

    def line(self, m, sign, plus, worst=-1):
        """sign * (row m at the figure's point) + plus as a function of x and y, at its lowest (worst -1)
        or highest (1)."""
        return (sign * (m[0] + m[2] * self.u), sign * (m[1] + m[2] * self.v),
                sign * (m[2] * self.z0 + m[3]) + plus + worst * abs(m[2]) * self.slack)

    def between(self, m, lo, hi, worst=-1):
        """Conditions for _minus: lo <= local coordinate < hi, for sure (worst -1) or possibly (1)."""
        return [(self.line(m, 1, -4096 * lo, worst), True), (self.line(m, -1, 4096 * hi, worst), False)]

    def cover(self, grid):
        return [c for m, end in zip(grid.rows, grid.ends) for c in self.between(m, 0, end)]


def _holds(grids, section, ring, at):
    """True when the figure keeps its contact everywhere on a face in the section: its grid covers the
    centre at, and every other point lies in it or in the grid of a section the game's search takes and
    at most GRID_REACH above that (0x800940F0)."""
    if not all(0 <= v < end for v, end in zip(_local(grids[section], at), grids[section].ends)):
        return False
    area = _Area(ring)
    left = _minus([area.piece], area.cover(grids[section]))
    for grid in grids:
        if not left:
            break
        if grid.search:
            left = _minus(left, area.cover(grid) + area.between(grid.rows[2], -GRID_REACH, 1))
    return not left


def _risk(track, section, ring, deadly=False):
    """What speaks against a face in the section, the worst first: deadly ground on it; a cell that makes
    the drive over it a shortcut; one that names another node than the real ground (_strays); another acting
    type. The face must hold (_holds). Nothing matters on a face that is deadly itself."""
    if deadly:
        return False, False, 0, False
    types = _types(track.grids, track.patterns, section, ring)
    return (bool(types & DEADLY), *_strays(track, section, ring), bool(types & ACTING))


def _inside(ring, x, y, around=0):
    """True when a point lies on the face or up to around (and a bit) beside its edges in x/y."""
    return all(_turn(p, q, (x, y)) >= -around * (math.isqrt((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) + 1)
               for p, q in zip(ring, ring[1:] + ring[:1]))


def _points(ring, around=0):
    """The points (x, y) every SPACING units on a face, or up to around beside it."""
    lo, hi = ([f(p[k] for p in ring) for k in (0, 1)] for f in (min, max))
    xs, ys = (range(-((around - lo[k]) // SPACING) * SPACING, hi[k] + around + 1, SPACING) for k in (0, 1))
    return [(x, y) for x in xs for y in ys if _inside(ring, x, y, around)]


def _cell(track, section, point):
    """(flags, node, surface type) of the cell the game finds for a figure on a floor of the section at the
    point (0x80094010), or None."""
    own = track.grids[section]
    local = _local(own, point)
    if not all(0 <= v < end for v, end in zip(local, own.ends)):
        found = [(at[2], -i, at) for i, g in enumerate(track.grids) if g.search for at in [_local(g, point)]
                 if at[2] <= 0 and all(0 <= v < end for v, end in zip(at, g.ends))]
        if not found:
            return None
        _, i, local = max(found)
        own = track.grids[-i]
    (x, y), (w, h) = local[:2], own.size
    k = 8 * (y // h * (own.ends[0] // w) + x // w)
    at = own.cells[k + 3] * 64 + y % h * 8 // h * 8 + x % w * 8 // w
    return own.cells[k], own.cells[k + 2], track.patterns[at] if at < len(track.patterns) else ALWAYS


def _real(track, x, y, z):
    """(height, node, surface type) of the real ground under a point: what the figure would stand on without
    the faces, from STEP_WARN above z to ABYSS below; or None. The node is None without any grid."""
    ground = track.ground.under(x, y, z, STEP_WARN)
    if ground is None or ground[0] - z > ABYSS:
        return None
    cell = _cell(track, ground[1], (x, y, ground[0])) or (0, None, 0)
    return ground[0], cell[1], ground[2] or cell[2]             # the polygon's own type goes before the cell's


def _strays(track, section, ring):
    """(whether a cell with bit 5 names a node that is no neighbour of the one the real ground below names;
    0 when all cells name the same nodes as that ground, 1 when only neighbours, 2 when others), at the
    corners, the centre and the _points of the face. Where there is no ground or a deadly one (no figure
    comes from there), or its node is none, nothing speaks against the section."""
    a, b, c = ring[0], ring[1], ring[-1]
    n = _normal(a, b, c)
    far = 0
    for x, y in [p[:2] for p in ring] + [tuple(int(v) for v in _centre(ring)[:2])] + _points(ring):
        z = a[2] - (n[0] * (x - a[0]) + n[1] * (y - a[1])) // n[2]
        real = _real(track, x, y, z)
        if real is None or real[2] in DEADLY or real[1] is None or real[1] >= len(track.links):
            continue
        cell = _cell(track, section, (x, y, z))
        if cell is None or cell[1] == real[1]:
            continue
        if track.neighbours(real[1], cell[1]):
            far = max(far, 1)
        elif cell[0] & SHORTCUT:
            return True, 2
        else:
            far = 2
    return False, far


def _deadly_beside(track, section, ring, faces):
    """True when a figure that leaves the face may be eliminated: in the air by the grids of its section
    or without any grid, or on the real ground, where none of the faces covers it."""
    if _types(track.grids, track.patterns, section, ring, AROUND) & AIR:
        return True
    top = min(v[2] for v in ring)
    for x, y in _points(ring, AROUND):
        real = _real(track, x, y, top)
        if real and real[2] in DEADLY and not any(_inside(r, x, y) for r in faces):
            return True
    return False


def _types(grids, patterns, section, ring, around=0):
    """DEADLY and ACTING types of the cells the game may take for the figure on a face in the section
    (or up to around beside it): of the section's grid, beside that of the grids found by its search.
    On the face every grid in reach counts, around it the nearest below (by their order at the centre).
    No grid at all eliminates as well (0x800940D4) and counts as ALWAYS."""
    area = _Area(ring, around)
    own = grids[section]
    out = _types_in(area, own, patterns, [area.piece], [])
    left = _minus([area.piece], area.cover(own))
    if not left:
        return out
    at = tuple(int(v) for v in _centre(ring))
    for grid in sorted((g for g in grids if g.search and g is not own), key=lambda g: _depth(g, at)):
        z = grid.rows[2]
        if around:
            below = [(area.line(z, -1, 4096), False)]
            out |= _types_in(area, grid, patterns, left, below)
            left = _minus(left, area.cover(grid) + below)
        else:
            out |= _types_in(area, grid, patterns, left, area.between(z, -GRID_REACH, 1, 1))
    return out | {ALWAYS} if around and left else out


def _types_in(area, grid, patterns, pieces, conditions):
    """DEADLY and ACTING types of the grid's cells that the pieces of the area may touch where the
    conditions hold."""
    out = set()
    pieces = [p for p in (_all(p, conditions) for p in pieces) if p]
    if not all(grid.ends):
        return out
    (w, h), columns = grid.size, grid.ends[0] // grid.size[0]
    for piece in pieces:
        # range of 8 x 8 parts under the piece; part k of cells of size n: k <= 8 * local / n < k + 1
        span = []
        for m, n, end in zip(grid.rows, grid.size, grid.ends):
            lo, hi = ([f[0] * x + f[1] * y + f[2] for x, y in piece[0]] for f in
                      (area.line(m, 1, 0), area.line(m, 1, 0, 1)))
            span.append(range(max(0, math.floor(min(lo) * 8 / (4096 * n))),
                              min(8 * end // n - 1, math.floor(max(hi) * 8 / (4096 * n))) + 1))
        for j in span[1]:
            for i in span[0]:
                at = grid.cells[8 * (j // 8 * columns + i // 8) + 3] * 64 + j % 8 * 8 + i % 8
                a = patterns[at] if at < len(patterns) else ALWAYS
                if a in out or a not in DEADLY and a not in ACTING:
                    continue
                if _all(piece, area.between(grid.rows[0], -(-i * w // 8), -(-(i + 1) * w // 8), 1)
                        + area.between(grid.rows[1], -(-j * h // 8), -(-(j + 1) * h // 8), 1)):
                    out.add(a)
    return out


def _all(piece, conditions):
    """The part of a piece where all conditions hold, or None."""
    for f, closed in conditions:
        piece = piece and _cut(piece, f, closed)
    return piece


def _cut(piece, f, closed):
    """The part of a convex piece where f = (a, b, c), a * x + b * y + c, is >= 0 (closed) or > 0, or None.
    A piece is (corners, functions > 0 in it): its edges can belong to it or not."""
    pts, strict = piece
    val = [f[0] * x + f[1] * y + f[2] for x, y in pts]
    out = []
    for i, (q, fq) in enumerate(zip(pts, val)):
        p, fp = pts[i - 1], val[i - 1]
        if (fp >= 0) != (fq >= 0):
            t = Fraction(fp) / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        if fq >= 0:
            out.append(q)
    strict = strict if closed else strict + [f]
    # every function is >= 0 in all corners: where each is > 0 in some corner, all are in their middle
    if not out or not all(any(g[0] * x + g[1] * y + g[2] > 0 for x, y in out) for g in strict):
        return None
    return out, strict


def _minus(pieces, conditions):
    """The pieces without the part where all conditions [(f, closed)] hold."""
    out = []
    for piece in pieces:
        for f, closed in conditions:
            rest = _cut(piece, tuple(-v for v in f), not closed)
            if rest:
                out.append(rest)
            piece = _cut(piece, f, closed)
            if not piece:
                break
    return out


def _within(payload, section, ring):
    """True when the game tests the section wherever the face lies: in x/y from corner 0 - CORNER_SIDE
    to corner 7 + CORNER_SIDE, down to corner 7 + CORNER_BELOW, all included (0x80088E70..0x80088EF4).
    The upper limit is met by raising the corners (apply)."""
    at = section.offset + CORNERS
    lo, hi = struct.unpack_from("<hh", payload, at), struct.unpack_from("<hhh", payload, at + 8 * 7)
    return max(v[2] for v in ring) <= hi[2] + CORNER_BELOW and all(
        lo[k] - CORNER_SIDE <= v[k] <= hi[k] + CORNER_SIDE for v in ring for k in (0, 1))


def _corner_z(payload, section, k):
    """Payload offset of the z of corner k of the section."""
    return spatial.sections(payload)[section].offset + CORNERS + 8 * k + 4


def apply(payload, drive, materials, errors, patterns, nodes):
    """payload with every drivable face built in; problems go to errors ("Befahrbar <name>: ...")
    and leave the payload unchanged. materials: entries of the track's material table
    (chunk 14); patterns: its surface types (chunk 20); nodes: the racing line its grids name."""
    if not drive and (drive is None or isinstance(drive, list)):
        return payload
    first = len(errors)
    entries = _entries(drive, errors)
    track = _Track(payload, patterns, nodes)
    secs, top = track.secs, min(63, materials - 1)
    todo = {}                                       # {section: [(where, ring, surface word, ground z)]}
    for where, d, rings in entries:
        spezial, material, want = d.get("spezial", "normal"), d.get("material", 0), d.get("section")
        if not isinstance(spezial, str) or spezial not in SPEZIAL:
            errors.append("%s: spezial muss normal, schanze, schanze2, schanze3 oder toedlich sein." % where)
            continue
        if isinstance(material, bool) or not isinstance(material, int):
            errors.append("%s: material muss eine ganze Zahl sein (%r)." % (where, material))
            continue
        if not 0 <= material <= top:
            errors.append("%s: material %d gibt es nicht (Strecke hat 0 bis %d)." % (where, material, top))
            continue
        if want is not None and (not 0 <= want < len(secs) or not any(secs[want].cells)):
            errors.append("%s: Sektion %d gibt es nicht oder sie hat keine Polygone." % (where, want))
            continue
        found = [_place(track, r, want, spezial == "toedlich") for r in rings]
        problems = list(dict.fromkeys(p for _, _, p in found if p))
        if problems:
            errors.extend("%s: %s" % (where, p) for p in problems)
            continue
        for (sec, ground, _), ring in zip(found, rings):
            todo.setdefault(sec, []).append((where, ring, surface_word(SPEZIAL[spezial], material), ground))
    _check_overlaps(entries, errors)
    if len(errors) > first:
        return payload
    templates = _templates(payload)
    if 0 not in templates:
        errors.append("Befahrbar: Die Strecke hat kein unsichtbares Dreieck als Vorlage.")
        return payload
    out = payload
    for sec, faces in sorted(todo.items()):
        if 4 not in templates:                      # JETSKI has no invisible quad
            faces = [(w, t, word, z) for w, r, word, z in faces
                     for t in ([r] if len(r) == 3 else [r[:3], [r[0], r[2], r[3]]])]
        count = struct.unpack_from("<H", payload, secs[sec].offset + 0x9E)[0]
        if count + len(faces) > objects.MAX_OBJECTS:
            errors.append("%s: Sektion %d hätte %d Objekte (Grenze %d)."
                          % (faces[objects.MAX_OBJECTS - count][0] if count < objects.MAX_OBJECTS else faces[0][0],
                             sec, count + len(faces), objects.MAX_OBJECTS))
            continue
        try:
            out, offs = insert.add_polys(out, sec, [_carrier(r, templates[4 if len(r) == 4 else 0], word)
                                                    for _, r, word, _ in faces])
            base = objects._base(spatial.sections(out)[sec])
            for (_, ring, _, ground), off in zip(faces, offs):
                lo = [min(v[k] for v in ring) for k in range(3)]
                hi = [max(v[k] for v in ring) for k in range(3)]
                hi[2] = min(32767, max(hi[2], lo[2] + 1, ground))
                head = bytearray(objects.BOX_HEAD)
                struct.pack_into("<hhh", head, 0, *lo)
                struct.pack_into("<hhh", head, 8, *hi)
                struct.pack_into("<I", head, 0x3C, len(head))
                out = objects.add_object(out, sec, head, cap_chain((off - base) // 4, len(ring)))
        except FormatError as e:
            errors.append("Befahrbar: %s" % e)
            return payload
        buf = bytearray(out)
        want = min(v[2] for _, r, _, _ in faces for v in r) + CORNER_REACH - CORNER_RESERVE
        for k in range(4):
            at = _corner_z(out, sec, k)
            struct.pack_into("<h", buf, at, min(want, struct.unpack_from("<h", out, at)[0]))
        out = bytes(buf)
    return payload if len(errors) > first else out


def _joined(a, b, c, d):
    """True when the edges a-b and c-d run along each other in x/y for a stretch and are nowhere
    there more than STEP_WARN apart in height."""
    if _turn(a, b, c) or _turn(a, b, d):
        return False
    k = 0 if a[0] != b[0] else 1
    lo, hi = max(min(a[k], b[k]), min(c[k], d[k])), min(max(a[k], b[k]), max(c[k], d[k]))

    def z(p, q, at):
        return p[2] + Fraction((q[2] - p[2]) * (at - p[k]), q[k] - p[k])
    return lo < hi and all(abs(z(a, b, at) - z(c, d, at)) <= STEP_WARN for at in (lo, hi))


def _partly(face):
    """True when only some pieces of the face become floor because another one is too steep."""
    v = _corners(face)
    pieces = _pieces(v)[0] if v else []
    return any(map(_drivable, pieces)) and any(any(_normal(*p[:3])) and not _drivable(p) for p in pieces)


def step_hints(original, j):
    """Hints for the "befahrbar" entries of track.json j: every face of which only a part is floor, and one
    per entry with a face the game may take for a shortcut, with deadly ground beside a face, and with an
    outer edge (no other drivable face joins it) that lies more than STEP_WARN above the floor plane under
    it. original: .GT bytes."""
    entries = _entries(j.get("befahrbar"), [])
    if not entries:
        return []
    t = gt.read(original)
    track = _Track(objects.set_floors(t.chunk(0, 0).payload, j.get("floors", []), []), t.chunk(0, 20).payload,
                   t.racing_line(0))
    faces = [r for _, _, rings in entries for r in rings]
    out = []
    for where, d, rings in entries:
        out += ["%s: Fläche %d ist nur zum Teil befahrbar (ein Teil ist steiler als %d°)." % (where, n, MAX_SLOPE)
                for n, f in enumerate(d["faces"], 1) if _partly(f)]
        want = d.get("section")
        if d.get("spezial") != "toedlich" and (want is None or 0 <= want < len(track.secs)):
            placed = [(s, r) for r in rings for s in [_place(track, r, want)[0]] if s is not None]
            short = [r for s, r in placed if _strays(track, s, r)[0]]
            if short:
                # the automatic choice takes such a section only when there is no better one
                best = [_place(track, r, None)[0] for r in short] if want is not None else []
                other = any(s is not None and not _strays(track, s, r)[0] for s, r in zip(best, short))
                out.append("%s: %s" % (where, SHORT_CUT % (", teilen oder andere section angeben" if other
                                                             else " oder teilen")))
            if any(_deadly_beside(track, s, r, faces) for s, r in placed):
                out.append("%s: Neben der Fläche ist der Untergrund tödlich; die Figur kann beim Herunterfahren "
                           "ausscheiden." % where)
        for ring, i in ((r, i) for r in rings for i in range(len(r))):
            a, b = ring[i - 1], ring[i]
            x, y, low = (a[0] + b[0]) // 2, (a[1] + b[1]) // 2, max(a[2], b[2])
            ground = _ground(track.floors, (x, y, low))
            if ground is None or ground[0] - low <= STEP_WARN:
                continue
            if any(_joined(a, b, r[k - 1], r[k]) for r in faces if r is not ring for k in range(len(r))):
                continue
            out.append("%s: Kante bei (%d, %d) liegt %d über dem Boden und wirkt als Wand."
                       % (where, x, y, ground[0] - low))
            break
    return out
