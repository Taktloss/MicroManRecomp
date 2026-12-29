"""Noto Sans (SIL Open Font License 1.1) -> menu/fonts/*.inc: two fixed weights, only the letters the menu needs.

    python3 tools/menu/fonts.py /usr/share/fonts/google-noto-vf
"""
import io
import os
import sys

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "menu", "fonts")
LETTERS = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E,
           0x2026, 0x202F, 0x20AC]


def write(source, weight, name):
    font = instantiateVariableFont(TTFont(source), {"wght": weight, "wdth": 100} if "wdth" in
                                   [a.axisTag for a in TTFont(source)["fvar"].axes] else {"wght": weight})
    options = subset.Options()
    options.layout_features, options.hinting, options.name_IDs = [], False, [0, 13, 14]
    s = subset.Subsetter(options)
    s.populate(unicodes=LETTERS)
    s.subset(font)
    out = io.BytesIO()
    font.save(out)
    data = out.getvalue()
    lines = [",".join(map(str, data[i:i + 32])) for i in range(0, len(data), 32)]
    with open(os.path.join(OUT, name + ".inc"), "w", encoding="ascii", newline="\n") as fh:
        fh.write("/* Noto Sans, SIL Open Font License 1.1 (OFL.txt); made by tools/menu/fonts.py */\n" + ",\n".join(lines) + "\n")
    print(name, len(data))


write(os.path.join(sys.argv[1], "NotoSans-Italic[wght].ttf"), 850, "bold_italic")
write(os.path.join(sys.argv[1], "NotoSans[wght].ttf"), 620, "text")
