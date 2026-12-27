"""Values the game data derives from geometry (NOTES.md, "Abgeleitete Werte").

The stored values were computed before the coordinates were quantised: recomputing them from
the file's integers matches only approximately (normals mostly within 2 degrees, racing
distances within 4 units). So build() keeps stored values for everything that did not change
and recomputes only what an edit really changed.
"""
import math

from .spatial import far

ONE = 4096
_SAME_DIRECTION = math.cos(math.radians(0.05))


def _round(x):
    return int(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def _cross(v):
    a = [v[1][k] - v[0][k] for k in range(3)]
    b = [v[2][k] - v[0][k] for k in range(3)]
    return [-(a[1] * b[2] - a[2] * b[1]), -(a[2] * b[0] - a[0] * b[2]), -(a[0] * b[1] - a[1] * b[0])]


def normal(vertices):
    """-(v1-v0) x (v2-v0) scaled to length 4096 (first three vertices, quads too)."""
    c = _cross(vertices)
    length = math.sqrt(sum(x * x for x in c))
    if not length:
        raise ValueError("degenerate polygon %r has no normal" % (vertices,))
    return tuple(_round(x * ONE / length) for x in c)


def update_normal(old_vertices, new_vertices, stored):
    """Stored normal while the polygon only moved; a fresh one once it turned."""
    if list(old_vertices) == list(new_vertices):
        return tuple(stored)
    a, b = _cross(old_vertices), _cross(new_vertices)
    la, lb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    if la and lb and sum(x * y for x, y in zip(a, b)) / (la * lb) >= _SAME_DIRECTION:
        return tuple(stored)
    return normal(new_vertices)


def racing_distances(nodes):
    """Distance from the start for every node along `next`, node 0 = lap length. 3D, summed as floats, floored.
    A fork (b != -1) leads straight to a node further on. The shorter way counts there, and the nodes on the longer
    one are measured back from where the ways meet (NURSERY, the only fork of the 41 tracks with two ways)."""
    out, cur, total, forks = [None] * len(nodes), 0, 0.0, []
    for _ in range(len(nodes)):
        nxt = nodes[cur].next
        if not 0 <= nxt < len(nodes):
            raise ValueError("racing line node %d points at %d, which does not exist" % (cur, nxt))
        if nodes[cur].b != -1:
            forks.append((cur, nodes[cur].b, total, []))
        total += _length(nodes, cur, nxt)
        for fork in [f for f in forks if f[1] == nxt]:
            forks.remove(fork)
            start, _, before, between = fork
            spared = total - (before + _length(nodes, start, nxt))
            if spared > 0:
                total -= spared
                for i in between:
                    out[i] -= spared
        for _, _, _, between in forks:
            between.append(nxt)
        out[nxt] = total
        cur = nxt
        if cur == 0:
            break
    if cur != 0 or None in out:
        raise ValueError("racing line is not one closed loop through all nodes")
    if forks:
        raise ValueError("racing line node %d has a fork that does not lead to a node further on" % forks[0][0])
    return [int(math.floor(d)) for d in out]


def _length(nodes, a, b):
    return far(*((nodes[i].x, nodes[i].y, nodes[i].z) for i in (a, b)))
