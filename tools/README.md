# Tools

Helper scripts for this game repository. Python 3, standard library only.
None of them ship or embed game data: they read files from your own disc.

| Script | Purpose |
|---|---|
| `sync_symbols.py` | `symbols.toml` → `psx_symbols.h` (see `psxrecomp/docs/SYMBOLS.md`) |
| `mung.py` | List, unpack and repack the game's MUNG data containers |
| `mm_model.py` | Export characters, animations and circuits to OBJ, PNG and JSON |
| `mmtrack/` | Track editor in the browser (`python3 -m tools.mmtrack edit`, [quick start](../docs/track-editor-quick-start.md)), circuit library (read/write `.GT`, spatial index, racing line, walls/floors, textures), track folders and mod packing |
| `android_app.py` | Builds the Android app; the start menu calls it (Settings, Android app) |
| `blender/mmtrack_blender/` | Older Blender add-on: edit a track folder, build the mod. The editor above does not need it |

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
meaning of the surface flag bits, the smaller chunks and the `.TT` files (see
`mmtrack` below for the spatial index). The joint rotation follows the game (about Y, then X, then Z).

## `mmtrack/` — circuit library and mod packing

Core library for the track editor (parts 1 and 2). It reads every `.GT` circuit straight from
the disc image and writes it back byte-identical; unknown bytes are carried along raw.

```bash
python3 -m tools.mmtrack check  <cue>                        # all circuits: read + write + compare
python3 -m tools.mmtrack info   <cue> RATMAZE1
python3 -m tools.mmtrack export <cue> RATMAZE1 ~/tracks/ratmaze1      # track folder
python3 -m tools.mmtrack build  <cue> ~/tracks/ratmaze1 --out new.GT  # checks everything first
python3 -m tools.mmtrack pack   <cue> RATMAZE1 ~/tracks/ratmaze1 --out ~/mmtrack-out --id my.ratmaze
python3 -m unittest discover -s tools/mmtrack/tests           # synthetic tests, no game data
python3 -m unittest discover -s tools/blender/tests           # add-on conversion, no Blender needed
blender -b --factory-startup --python tools/blender/tests/blender_smoke.py
```

- Track folder: `track.json` (integers only, sorted keys: polygon lists, floor heights,
  racing line, texture rectangles) plus `textures/*.png`. `build` applies it to the original
  circuit: normals, racing-line distances, the cell index, wall boxes (`objects`) and floor
  planes follow; textures are mapped into the existing palettes. Unchanged folder → original
  bytes (all 41 circuits). Messages for the editing user are in German.
- `objects`: section objects (floor planes, wall boxes with edge trees); `trackdir.poly_info`
  names wall footprints and textures per polygon for the add-on.

- `gt.read` / `gt.write`: MUNG entries, chunk chains, polygon lists (`Geometry`, `Poly`),
  racing line (`racing_line` / `set_racing_line`, chunk 9).
- `spatial`: the chunk-0 sections and their 2048-unit cell grids; `spatial.build` recomputes
  the cell tables after vertices move (byte-identical on all 41 PAL circuits).
- `pack` builds `<out>/<id>/<version>/` (`manifest.toml` + `assets/<TRACK>.GT`), a
  file-backed disc overlay for the PAL disc (SLES-01921) only. A circuit larger than the
  original becomes a plugin package instead (plugin `mmr.track.<name>` in the game build,
  resource `gt` with size and sha256); only the data block may grow, up to the per-circuit
  limit in `mmtrack/limits.py` (measured worst case minus the heaviest character choice minus 16 KB; some circuits may not grow at all). Above that limit the package requires 8 MB RAM (`mmr.ram8`), which allows 6291456 bytes more (`limits.max_data_growth_8mb`).
  `build` still refuses circuits larger than the original. Copy the folder to `mods/installed/<id>/<version>/` next to
  the game and enable it under `[[feature]]` in `mods/state.toml`.
- The package contains the whole circuit (game data): keep `--out` outside the repository.
- For personal use. In netplay every player builds the same mod from the same source; the
  build is deterministic, and peers with different content are refused.

Field evidence and open questions: `NOTES.md`, section "Strecken-Editor – Belege".

Keep unpacked and exported output outside the repository: it is game data.
