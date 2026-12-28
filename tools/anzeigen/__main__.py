"""python3 -m tools.anzeigen <disc.cue> <folder>: draws the displays and puts the pictures there, named as the game
looks for them. Only our own drawings go into them, from the disc come nothing but the names."""
import argparse
import os

from tools.mmtrack import png

from . import osd, zeichen


def pictures(o, scale=zeichen.SCALE):
    """{file name: (w, h, rows of RGBA bytes)}"""
    out = {}
    for f in zeichen.fields():
        rows = []
        for row in f.paint(scale):
            b = bytearray()
            for level, visible in row:
                # half transparent: 143 is what the game's own texels with that bit have in dumps
                rgb = level if isinstance(level, tuple) else (level,) * 3
                b += bytes([int(v * 255 + 0.5) for v in rgb] + [143 if f.light else 255]) if visible else b"\0\0\0\0"
            rows.append(bytes(b))
        for clut in f.cluts:
            for name, (x, y, w, h) in o.names(f.x, f.y, f.w, f.h, clut, f.light):
                if name in out:
                    raise ValueError("twice: %s, %s" % (f.name, name))
                out[name] = (w * scale, h * scale, [r[x * scale * 4:(x + w) * scale * 4]
                                                    for r in rows[y * scale:(y + h) * scale]])
    return out


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m tools.anzeigen", description=__doc__)
    p.add_argument("cue")
    p.add_argument("folder")
    a = p.parse_args(argv)
    os.makedirs(a.folder, exist_ok=True)
    made = pictures(osd.Osd.of(a.cue))
    for name, (w, h, rows) in made.items():
        png.write_raw(os.path.join(a.folder, name), w, h, rows, 9)
    print("%d Bilder" % len(made))


if __name__ == "__main__":
    main()
