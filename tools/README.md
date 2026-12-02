# Tools

Helper scripts for this game repository. Python 3, standard library only.
None of them ship or embed game data: they read files from your own disc.

| Script | Purpose |
|---|---|
| `sync_symbols.py` | `symbols.toml` → `psx_symbols.h` (see `psxrecomp/docs/SYMBOLS.md`) |
| `mung.py` | List, unpack and repack the game's MUNG data containers |
| `mm_model.py` | Export characters, animations and circuits to OBJ, PNG and JSON |

## `mung.py` — MUNG containers

Most game data lives in MUNG containers: `DATA/*.MNG`, `DATA/*.GC` (characters),
`TRACK/*.GT` (circuits) and `TRACK/*.TT`, plus `BIN/*.MNG`. Each entry holds up to
three blocks: VRAM tiles (textures), SPU-ADPCM sounds and a chunked data block.
The file layout is documented at the top of the script.

```bash
python3 tools/mung.py info  <disc>/MANIACS/DATA/FE.MNG
python3 tools/mung.py unpack <disc>/MANIACS/DATA/FE.MNG --out fe/   # blocks, VRAM preview PNG, WAVs
python3 tools/mung.py repack fe/ --out FE.MNG                       # byte-identical if unchanged
python3 tools/mung.py check <files...>                              # unpack + repack + compare
```

`unpack` writes `mung.json` (entry list, tile list, padding) plus one file per
block, a PNG preview of the VRAM page and each sound as a WAV at the sample rate
from the entry's sound table. `repack` rebuilds the container from that folder.

Verified on the PAL disc (SLES-01921): `check` over all 97 MUNG files of the disc
reports 0 mismatches.

## `mm_model.py` — models, animations, circuits

Reads a data block written by `mung.py unpack` (`NN_data.bin`, next to its
`mung.json` and `NN_vram.bin`).

```bash
python3 tools/mung.py unpack <disc>/MANIACS/DATA/RUN.GC --out run/
python3 tools/mm_model.py anims  run/00_data.bin                         # animation tracks
python3 tools/mm_model.py export run/00_data.bin --out run_obj/          # rest pose
python3 tools/mm_model.py export run/00_data.bin --out run_obj/ --track 3 --frame 5
python3 tools/mm_model.py strip  run/00_data.bin --out run_strip.png --track 3

python3 tools/mung.py unpack <disc>/MANIACS/TRACK/BATH.GT --out bath/
python3 tools/mm_model.py track  bath/00_data.bin --out bath_obj/
```

- `export`: one character as OBJ + MTL, one PNG per texture page and palette, and
  a preview PNG, in any pose of any animation track.
- `track`: the circuit as a textured OBJ with vertex colours, a collision OBJ with
  one group per surface flag value, the racing line (OBJ polyline + JSON) and
  overhead previews.

The record layouts are documented at the top of the script. Still open: the
meaning of the surface flag bits, the circuits' spatial index, the smaller
chunks and the `.TT` files. The joint rotation follows the game (about Y, then X, then Z).

Keep unpacked and exported output outside the repository: it is game data.
