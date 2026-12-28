"""A section of its own for a bridge over another part of the track (docs/superpowers/specs, part 15).

append puts it behind the last section of chunk 0, so that all section numbers stay valid; the caller raises the
chunk's count. It is empty but for one triangle of kind 0, because drive.apply needs a section with a polygon list.
All three corners of it are the same: the game does draw kinds 0 and 4 when a grid cell holds them (NOTES.md,
"Teil 5: Spike"), and a whole triangle showed up grey on the bridge. Without an area there is nothing to see.
Then drive.apply and decor.apply work on it as on any other. The cells of its second grid name no node until
label, which has to come after line.retag. Easy to get wrong:

- +0xC4 is a group: when the game loads a track it takes the sections with one over 1 out of its chain
  (0x80027FB4), they have neither picture nor floor. 0 here.
- +0x14 is nx * ny of the grid for drawing. With 1 in a larger grid parts of the section were not drawn.
- A last section may hold the size 0. It needs its real one once another section follows.
"""
import struct

from . import insert, spatial
from .gt import FormatError, Poly
from .line import NO_NODE
from .sprache import T

CELL = 512                  # of the second grid
MARGIN = 300                # of the second grid around the faces
MOST = 56                   # sections of a track; more were never tried in the game
IDENTITY = (4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
BLANK = bytes([0, 0x10, NO_NODE, 0, 0, 0, 1, 0])        # cell: flags, direction, node, ground, camera, -, -, material


def _hull(rings):
    """(lowest, highest) x, y, z of the rings."""
    return [[f(p[k] for r in rings for p in r) for k in range(3)] for f in (min, max)]


def lattice(rings):
    """(x0, y0, nx, ny) of the second grid around the rings: the world coordinates of its corner and the number
    of cells. A point lies in the cell ((x - x0) // CELL, (y - y0) // CELL). The cells are whole: on the side of
    the high coordinates the grid may reach up to CELL - 1 further than MARGIN."""
    lo, hi = _hull(rings)
    nx, ny = (-(-(hi[k] - lo[k] + 2 * MARGIN) // CELL) for k in (0, 1))
    return lo[0] - MARGIN, lo[1] - MARGIN, nx, ny


def _empty(rings):
    """The section without any polygon: header, cell table, second grid."""
    lo, hi = _hull(rings)
    dims = [(hi[k] - lo[k]) // spatial.CELL + 1 for k in range(3)]
    _, _, nx, ny = lattice(rings)
    table = bytes(4 * dims[0] * dims[1] * dims[2])
    grid = spatial.HEADER + len(table)
    head = bytearray(spatial.HEADER)

    def put(field, fmt, *values):
        struct.pack_into("<" + fmt, head, field, *values)

    put(0x00, "I", grid + len(BLANK) * nx * ny)
    put(0x08, "5I", *dims, dims[0] * dims[1], spatial.HEADER)
    put(0x1C, "9h", *IDENTITY)                          # section -> world
    # behind both rotations: as in the section tried in the game. What they mean, or whether the game reads them,
    # is not known; the originals never hold 0 at +0x2E
    put(0x2E, "2B", 0x97, 0)
    put(0x4E, "2B", 0x10, 0x20)
    put(0x30, "3i", *lo)
    put(0x3C, "9h", *IDENTITY)                          # world -> section
    put(0x50, "3i", *(-v for v in lo))
    for k in range(8):                                  # 0-3 upper, 4-7 lower
        put(0x5C + 8 * k, "3h", *((lo, hi)[k >> axis & 1][axis] for axis in range(3)))
    put(0x9C, "H", 2048)
    put(0xA4, "IH", 0x7FFFFFFC, 0x1000)
    put(0xB0, "4HI", CELL, CELL, nx, ny, grid)
    # from the section's x, y, z to the grid's (its level is the highest face); the game's search looks at it
    put(0xBC, "3hH", MARGIN, MARGIN, 0, 1)
    put(0xC4, "I", 0)
    return bytes(head) + table + BLANK * (nx * ny)


def alone(rings, template):
    """The section as a payload of its own, with its first polygon list, see append."""
    point = Poly(0, template)
    point.vertices = [rings[0][2]] * 3
    return insert.add_to_cell(_empty(rings), 0, [point])[0]


def append(payload, rings, template):
    """(payload with a new last section around the rings, its number). template: the raw record of a triangle of
    kind 0 of the track (drive._templates); with all corners on one of the first ring it becomes the section's
    first polygon list (see above). FormatError when there would be more than MOST sections."""
    secs = spatial.sections(payload)
    if len(secs) >= MOST:
        raise FormatError(T("Die Strecke hätte mehr als %d Abschnitte; weniger Kreuzungen bauen.") % MOST)
    out = bytearray(payload)
    struct.pack_into("<I", out, secs[-1].offset, secs[-1].end - secs[-1].offset)
    return bytes(out) + alone(rings, template), len(secs)


def label(payload, section, nodes, camera, material):
    """payload with the cells of the section's second grid filled in. nodes: the node of every cell, row by row
    (iy * nx + ix, see lattice); camera and material are the same for all."""
    off = spatial.sections(payload)[section].offset
    nx, ny, grid = struct.unpack_from("<2HI", payload, off + 0xB4)
    if len(nodes) != nx * ny:
        raise ValueError("%d nodes for %d cells" % (len(nodes), nx * ny))
    out = bytearray(payload)
    for k, node in enumerate(nodes):
        at = off + grid + 8 * k
        out[at + 2], out[at + 4], out[at + 7] = node, camera, material
    return bytes(out)
