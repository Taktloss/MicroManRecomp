# Tools

Helper scripts for this game repository. Python 3, standard library only.
None of them ship or embed game data: they read files from your own disc.

| Script | Purpose |
|---|---|
| `sync_symbols.py` | `symbols.toml` → `psx_symbols.h` (see `psxrecomp/docs/SYMBOLS.md`) |
| `mung.py` | List, unpack and repack the game's MUNG data containers |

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

Keep unpacked output outside the repository: it is game data.
