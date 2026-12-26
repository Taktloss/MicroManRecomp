"""The racing line node that each cell of the second grids names, for grids that name none yet (base.py)."""
from .line import _grids, _segment_d2

AHEAD = 400                 # so far before a node a cell names the one after it. A computer driver steers at the node
                            # until its cell names another: without this one circled around a node (laps.pass_on)


def label(payload, nodes):
    """payload with the node in every cell: the end of the piece of the line nearest to its centre in x/y, from AHEAD
    before that end on the next one. Every node so gets a stretch as long as a piece."""
    out, ends = bytearray(payload), [(n.x, n.y) for n in nodes]
    for at, centre, local in _grids(payload):
        points = [local((x, y, 0)) for x, y in ends]
        i = min(range(len(nodes)), key=lambda k: (_segment_d2(centre, points[k], points[nodes[k].next]), k))
        a, b = points[i], points[nodes[i].next]
        dx, dy = b[0] - a[0], b[1] - a[1]
        rest = (b[0] - centre[0]) * dx + (b[1] - centre[1]) * dy        # to the end along the piece, times its length
        near = rest < 0 or rest * rest < AHEAD * AHEAD * (dx * dx + dy * dy)
        out[at + 2] = nodes[nodes[i].next].next if near else nodes[i].next
    return bytes(out)
