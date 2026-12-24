"""Room over drivable faces: bodies of the original track that hang or stand where a figure drives. Whole numbers
and fractions only.

- A body lies between an underside, a polygon that shows down and is a leaf of an object's edge tree behind
  +0x40, and the object's own cap over it (+0x3C). Without a cap there, as on walls, it reaches up to the top of
  the object's box.
- A body that ends at most STEP_WARN over the face at a point is no matter there: figures drive over such steps, and
  the slab of the road at the foot of a ramp is one.
- Objects without any underside are not looked at: from below nothing says where they begin.
"""
from . import gt, objects
from .sections import CLEAR, EDGE, STEP_WARN, _all, _edge, _minus, _normal, _outline, _plane

HEAD = 255                  # a figure's head over its feet, measured in the game
# A cap up to this far under the underside lies on it: sheets with rounded corners. On the 41 tracks most of them are
# at most 1 apart, on the steep rims of FLUME's gutter up to 12.6. No figure fits into such a gap anyway.
SKIN = 13
HANGS, STANDS = "hangs", "stands"


def _leaves(o, field, base, polys):
    """[(ring, normal, stored normal z)] of the polygons at the leaves of an object's tree, but for upright ones."""
    nodes, out = o.trees.get(field, ()), []
    leaves = {nodes[k][2 if side == "a" else 3] & 0xFFFF for f, k, side in o.leaves if f == field}
    for leaf in sorted(leaves):
        p = polys.get(base + 4 * leaf)
        v = p.vertices if p else []
        ring = v if len(v) != 4 else [v[0], v[1], v[3], v[2]]
        n = _normal(*v[:3]) if p else (0, 0, 0)                 # the game's plane, as in ground.py
        if n[2] and p.normal[2]:
            out.append((ring, n, p.normal[2]))
    return out


def _apart(a, b):
    """True when two rings share no area because of their boxes."""
    return any(max(p[k] for p in a) <= min(p[k] for p in b) or min(p[k] for p in a) >= max(p[k] for p in b)
               for k in (0, 1))


def _less(f, g, more=0):
    """f - g + more of two functions (a, b, c)."""
    return f[0] - g[0], f[1] - g[1], f[2] - g[2] + more


class Bodies:
    def __init__(self, track):
        self.ground = track.ground
        polys = objects._poly_at(gt.Geometry(track.payload))
        self.all = []               # (box, [(ring, plane, outline) of the undersides], the same of the caps)
        for o in objects.read(track.payload):
            if 0x40 in o.trees:
                base = objects._base(track.secs[o.section])
                under, caps = ([(r, _plane(r[0], n), _outline(r)) for r, n, z in _leaves(o, f, base, polys)
                                if (z > 0) == (f == 0x40)] for f in (0x40, 0x3C))
                if under:
                    self.all.append((o.bbox, under, caps))

    def over(self, ring):
        """What reaches into the room between a face and HEAD over it, more than EDGE inside its outline: HANGS when
        a figure can pass below it anywhere there (at least CLEAR over the ground), else STANDS; None: nothing."""
        face = _plane(ring[0], _normal(ring[0], ring[1], ring[-1]))                 # as in drive.clearance
        whole = [p[:2] for p in ring], []
        sides = list(zip(ring, ring[1:] + ring[:1]))
        inner = _all(whole, [(_edge(p, q, EDGE), False) for p, q in sides]) or _all(
            whole, [(_edge(p, q), False) for p, q in sides])
        lo, hi = ([f(p[k] for p in ring) for k in (0, 1)] for f in (min, max))
        out = None
        for box, unders, caps in self.all:
            if any(box[k + 3] <= lo[k] or box[k] >= hi[k] for k in (0, 1)) or box[2] >= max(p[2] for p in ring):
                continue
            for under, plane, outline in unders:
                piece = None if _apart(under, ring) else _all(
                    inner, [(f, False) for f in outline]
                    + [(_less(plane, face, HEAD), True), (_less(face, (0, 0, box[2]), -STEP_WARN), False)])
                pieces = [piece] if piece else []
                for cap, top, edges in caps:        # from the underside to a cap no more than a step over the face
                    if pieces and not _apart(cap, under):
                        low = [_less(top, face, STEP_WARN), _less(plane, top, SKIN)]
                        pieces = _minus(pieces, [(f, True) for f in edges + low])
                if pieces and self._hangs(pieces, plane, [cap for cap, _, _ in caps]):
                    return HANGS
                out = STANDS if pieces else out
        return out

    def _hangs(self, pieces, plane, own):
        """True when somewhere in the pieces no ground lies less than CLEAR below the plane. own: the caps of the
        object: those that lie on the plane (SKIN) are the top of the body itself, no ground."""
        points = [p for piece in pieces for p in piece[0]]
        lo, hi = ([f(p[k] for p in points) for k in (0, 1)] for f in (min, max))
        for floor, n in self.ground.over([int(v) for v in lo], [-int(-v) for v in hi]):
            z = _plane(floor[0], n)
            pieces = _minus(pieces, [(f, True) for f in _outline(floor)]
                            + [(_less(plane, z, CLEAR), False),
                               (_less(z, plane, -SKIN), False) if floor in own else (_less(z, plane), True)])
        return bool(pieces)
