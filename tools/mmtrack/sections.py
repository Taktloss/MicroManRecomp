"""Choice of the section whose object a drivable face becomes (drive.py), and what the game finds there: the
cells of the second grids and the real ground. Messages are German.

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

from . import blocks, decor, spatial
from .ground import SIDE, Ground
from .sprache import T

STEP_WARN = 75              # higher edges stop the drivers
CLEAR = 246                 # room to pass under a body: a floor holds feet up to 245 below its box (Z_ABOVE)
EDGE = 2                    # what reaches this far into a face's outline is only beside it (rounded corners)
CORNER_SIDE = SIDE          # the game tests a section this far around its corners in x/y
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


OUTSIDE = T("liegt außerhalb der Strecke.")
DEADLY_GROUND = T("Der Untergrund der Strecke ist hier tödlich (Sektion %d); Fläche verschieben.")
DEADLY_ELSE = T("Der Untergrund der Strecke ist hier tödlich (Sektion %d); Fläche verschieben oder andere section "
                "angeben.")
BEYOND = T("ragt über Sektion %d hinaus; Fläche teilen oder section angeben.")
BEYOND_ELSE = T("ragt über Sektion %d hinaus; Fläche teilen, andere section angeben oder weglassen.")


def _turn(a, b, c):
    """> 0 when a, b, c turn counter-clockwise in x/y."""
    return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])


def _normal(a, b, c):
    """Right-hand normal (b - a) x (c - a), not normalised."""
    u, w = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
    return u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]


def _centre(ring):
    return tuple(Fraction(sum(v[k] for v in ring), len(ring)) for k in range(3))


def _ground(floors, point):
    """(z, section) of the nearest horizontal floor plane (blocks.floors_xy) of any section at or below
    the point (the game tests the objects of every section), or None; equal z: lowest section."""
    x, y, z = point
    return min(((f[1], f[0]) for f in floors if f[2] <= x <= f[4] and f[3] <= y <= f[5] and f[1] >= z), default=None)


class _Track:
    """What the choice of a section needs to know. patterns: chunk 20; nodes: the racing line that the grid
    cells of the payload name."""

    def __init__(self, payload, patterns, nodes):
        self.payload, self.patterns, self.nodes = payload, patterns, nodes
        self.secs = spatial.sections(payload)
        self.grids = _grids(payload, self.secs)
        self.floors = blocks.floors_xy(payload)
        self.ground = Ground(payload)
        self.links = [{i, n.next, n.b} for i, n in enumerate(nodes)]

    def neighbours(self, a, b):
        """True when the game goes on from node a to node b (0x8008FA38; its third way, over the node it
        expects next, is left out: it depends on the drive)."""
        return b in self.links[a] or b < len(self.links) and a in self.links[b]


def _holding(track, ring):
    """(sections under the face's centre, those of them that hold the whole face), the second grid nearest
    below the centre first, then the lowest number. The latter are worked out one by one as they are taken."""
    payload, secs, grids = track.payload, track.secs, track.grids
    centre = _centre(ring)
    at = tuple(int(v) for v in centre)
    near = [i for i, s in enumerate(secs) if any(s.cells) and _within(payload, s, [centre])]
    order = [i for _, i in sorted((_depth(grids[i], at), i) for i in near)]
    return near, (i for i in order if _within(payload, secs[i], ring) and _holds(grids, i, ring, at))


def usable(track, ring):
    """The sections that hold the face without deadly ground on it, in the order of _holding."""
    return [i for i in _holding(track, ring)[1] if not _types(track.grids, track.patterns, i, ring) & DEADLY]


def _place(track, ring, want, deadly=False):
    """(section, ground z, None) for a face, or (None, None, problem). Section: want, else of those that
    hold the face without deadly ground on it the first by _risk, then the one whose second grid lies
    nearest below its centre. Ground: bottom. deadly: the face is deadly itself, what lies under it does not matter."""
    payload, secs, grids = track.payload, track.secs, track.grids
    centre = _centre(ring)
    at = tuple(int(v) for v in centre)
    near, holding = _holding(track, ring)
    if want is not None:
        if not _within(payload, secs[want], ring):
            return None, None, BEYOND_ELSE % want
        if not _holds(grids, want, ring, at):
            return None, None, (T("Sektion %d hat hier kein Bodenraster (die Figur hätte keinen Halt); andere "
                                  "section angeben oder Fläche verschieben.") % want)
        if _risk(track, want, ring, deadly)[0]:
            other = not all(_risk(track, i, ring, deadly)[0] for i in holding)
            return None, None, (DEADLY_ELSE if other else DEADLY_GROUND) % want
        sec = want
    else:
        best = None
        for i in holding:
            risk = _risk(track, i, ring, deadly)
            if best is None or risk < best[0]:
                best = risk, i
            if not any(risk):
                break
        if best is None:
            sec = decor.section_of(payload, centre)
            near = near or [sec] * (sec is not None)
            if not near:
                return None, None, OUTSIDE
            if len(near) == 1 and not _within(payload, secs[near[0]], ring):
                return None, None, BEYOND % near[0]
            return None, None, T("keine Sektion trägt die ganze Fläche (die Figur hätte keinen Halt); Fläche "
                                 "teilen oder verschieben.")
        risk, sec = best
        if risk[0]:
            return None, None, DEADLY_GROUND % sec
    return sec, bottom(track, sec, ring), None


def bottom(track, section, ring):
    """How far down a solid face in the section reaches: the floor plane under its centre, else the lowest of the
    section's lower corners."""
    ground = _ground(track.floors, _centre(ring))
    if ground is not None:
        return ground[0]
    return max(struct.unpack_from("<h", track.payload, _corner_z(track.payload, section, k))[0] for k in range(4, 8))


@dataclass
class _Grid:
    """Second grid of a section. rows (m0, m1, m2, t) give 4096 * the local x, y, z of a point; it covers
    0 <= x, y < ends; search: the game's search over all sections looks at it (+0xC2). Nothing here
    depends on the section's corners, which drive.apply raises."""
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
        a, b, c = ring[0], ring[1], ring[-1]                    # the game's plane (drive._carrier)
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
    """(flags, node, surface type) of the cell the game finds (_found), or None."""
    found = _found(track, section, point)
    return found and (found[0][0], found[0][2], found[1])


def _spot(track, section, point):
    """(number of the grid, offset of the cell in it, number of the part's pattern) of what the game finds for a
    figure on a floor of the section (None: of none) at the point (0x80094010), or None."""
    local = section is not None and _local(track.grids[section], point)
    if not local or not all(0 <= v < end for v, end in zip(local, track.grids[section].ends)):
        found = [(at[2], -i, at) for i, g in enumerate(track.grids) if g.search for at in [_local(g, point)]
                 if at[2] <= 0 and all(0 <= v < end for v, end in zip(at, g.ends))]
        if not found:
            return None
        _, i, local = max(found)
        section = -i
    own = track.grids[section]
    (x, y), (w, h) = local[:2], own.size
    k = 8 * (y // h * (own.ends[0] // w) + x // w)
    return section, k, own.cells[k + 3] * 64 + y % h * 8 // h * 8 + x % w * 8 // w


def _found(track, section, point):
    """(the 8 bytes, surface type) of the cell the game finds for a figure on a floor of the section at the
    point (_spot), or None."""
    spot = _spot(track, section, point)
    if spot is None:
        return None
    i, k, at = spot
    return track.grids[i].cells[k:k + 8], track.patterns[at] if at < len(track.patterns) else ALWAYS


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


def _plane(point, n):
    """(a, b, c): z = a * x + b * y + c on the plane through the point with the normal n."""
    a, b = Fraction(-n[0], n[2]), Fraction(-n[1], n[2])
    return a, b, point[2] - a * point[0] - b * point[1]


def _edge(p, q, margin=0):
    """(a, b, c): a * x + b * y + c is > 0 left of the edge p-q (inside a counter-clockwise ring), more than
    margin units away from it (up to 1.5 times that on very short slanting edges, exact on upright ones)."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    length = math.isqrt(dx * dx + dy * dy - 1) + 1              # rounded up
    return -dy, dx, dy * p[0] - dx * p[1] - margin * length


def _outline(ring):
    """The functions (a, b, c) > 0 inside a ring of either direction, seen from above; none on its upright edges."""
    edges = [_edge(p, q) for p, q in zip(ring, ring[1:] + ring[:1]) if p[:2] != q[:2]]
    side = 1 if sum(e[2] for e in edges) > 0 else -1            # the sum: 2 * area
    return [tuple(side * v for v in e) for e in edges]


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
    The upper limit is met by raising the corners (drive.apply)."""
    at = section.offset + CORNERS
    lo, hi = struct.unpack_from("<hh", payload, at), struct.unpack_from("<hhh", payload, at + 8 * 7)
    return max(v[2] for v in ring) <= hi[2] + CORNER_BELOW and all(
        lo[k] - CORNER_SIDE <= v[k] <= hi[k] + CORNER_SIDE for v in ring for k in (0, 1))


def _corner_z(payload, section, k):
    """Payload offset of the z of corner k of the section."""
    return spatial.sections(payload)[section].offset + CORNERS + 8 * k + 4
