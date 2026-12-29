"""Writes menu/mm_preview_floor.inc: one picture of our own (tools/mmtrack/texturen), sharp and as the game stores it.

    python3 tools/menue_belag.py
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SHARP, ORIGINAL = (180, 200), (32, 36)


def lines(name: str, data: bytes) -> str:
    rows = [",".join(map(str, data[i:i + 32])) for i in range(0, len(data), 32)]
    return f"static const unsigned char {name}[{len(data)}] = {{\n" + ",\n".join(rows) + "};\n"


def main() -> None:
    wall = Image.open(ROOT / "tools/mmtrack/texturen/bruchsteinmauer.webp").convert("RGB")
    w, h = wall.size
    wall = wall.crop((0, 0, h * SHARP[0] // SHARP[1], h))
    out = "/* made by tools/menue_belag.py from our own picture bruchsteinmauer */\n"
    for name, size, colours in (("Sharp", SHARP, 256), ("Original", ORIGINAL, 16)):
        p = wall.resize(size, Image.LANCZOS).quantize(colours, dither=Image.Dither.NONE)
        table = bytes(p.getpalette()[:colours * 3]).ljust(colours * 3, b"\0")
        out += f"static const int k{name}W = {size[0]}, k{name}H = {size[1]};\n"
        out += lines(f"k{name}Colours", table) + lines(f"k{name}Dots", p.tobytes())
    (ROOT / "menu/mm_preview_floor.inc").write_text(out)


if __name__ == "__main__":
    main()
