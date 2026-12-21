# Strecken-Editor Teil 12: Block-Paletten – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eigene Bilder mit 16 Farben können je Block von 64 × 64 Bildpunkten eine eigene Palette bekommen (`"bloecke": true`); der Build schneidet jede Fläche mit so einem Bild an den Blockgrenzen.

**Architecture:** `images.quantize_blocks` rechnet Paletten je Block (mit 8 Bildpunkten Rand) und eine Indexmatrix fürs ganze Bild; `images.layout` legt eine Palette je Block in die normalen 16-Farben-Paletten-Kacheln, `Slot` trägt die CLUTs je Block. Ein neues Modul `blockcut.py` schneidet fertige Polygone (Deko, Wände, Deckel) im UV-Raum an den Blockgrenzen. `cli pack` ergänzt Speicher-Meldungen um einen Hinweis. Blender bekommt zwei weitere Stufen.

**Tech Stack:** Python 3 (nur Standardbibliothek), Blender-Add-on (bpy), Spieltests über `.superpowers/tools` (Debug-Server).

**Spec:** `docs/superpowers/specs/2026-12-21-strecken-editor-teil12-block-paletten-design.md`

## Global Constraints

- Ohne `bloecke` baut jede Strecke aus Teil 10/11 bytegleich (Paletten, Kacheln, Polygone).
- `bloecke`: true/false (kein anderer Typ), fehlt → false. Kombinierbar mit `raster`. Mit `farben: 256` → Fehler.
- Blöcke 64 × 64 ab links oben, Rand- und Eckblöcke kleiner; Reihenfolge zeilenweise; höchstens 16 (bei MAX_SIDE 256 automatisch).
- Palette je Block: Median-Cut (Teil 10) mit 15 Farben über Block + 8 Bildpunkte Rand (`BLOCK_MARGIN = 8`, auf das Bild beschnitten). Zuordnung gegen die Palette des eigenen Blocks (Quadratabstand 5 Bit, kleinster Index bei Gleichstand, Alpha < 128 → 0).
- Raster: Floyd-Steinberg wie Teil 11, einmal über das ganze Bild, je Bildpunkt gegen die Palette seines Blocks; der Fehler läuft über Blockgrenzen weiter.
- Schneiden: je Polygon im UV-Raum an u = slot.u0 + 64·k und v = slot.v0 + 64·k; Schnittpunkt einer Kante aus ihren Endpunkten in fester Reihenfolge, `Fraction`, Python-`round` (wie `visual._cut`); erst nach allen Schnitten werden die UVs jedes Stücks in sein Blockrechteck geklemmt (dadurch 64·k − 1 / 64·k). Stück-Art = Art des Eingangspolygons; Windung, Normale und übrige Bytes bleiben, nur Ecken, UVs und CLUT ändern sich.
- Meldungen (wörtlich): „Bild x: bloecke muss true oder false sein.“, „Bild x: bloecke geht nur mit 16 Farben.“, Pack-Hinweis „Bilder mit Blöcken brauchen viele Flächen; weniger Blockbilder, kleinere Bilder oder 16 Farben ohne Blöcke verwenden.“
- `build` prüft keinen Speicher; nur `pack` (bestehend) und der Hinweis, wenn `pack` einen Ordner mit Blockbildern bekommt.
- Kein numpy. Determinismus: keine set/dict-Iteration ohne Sortierung, die Bytes erreicht.

## Review Focus

1. Gespiegelte UVs (u fällt über die Fläche, z. B. Rückseite der Deko): Stücke landen im richtigen Block, UVs im Blockrechteck. → `test_split_mirrored` (Task 3).
2. Fläche ganz in einem Block: genau ein Stück, Bytes gleich bis auf die CLUT. → `test_split_single_block` (Task 3).
3. Bildgröße kein Vielfaches von 64 (100 × 70): 2 × 2 Blöcke, Randblöcke kleiner, 4 Paletten, Schnitt nur bei 64. → `test_blocks_odd_size` (Task 1), `test_split_odd_size` (Task 3).
4. Risse: Jede Schnittkante hat in beiden Nachbarstücken exakt dieselben ganzzahligen Endpunkte. → `test_split_no_cracks` (Task 3).
5. Dreieck als Viereck mit doppelter Ecke (Deko auf Viereck-Vorlage): keine Stücke mit Fläche 0, Summe der Stückflächen = Fläche des Originals (± Rundung). → `test_split_degenerate_quad` (Task 3).

---

### Task 1: Paletten je Block und Feld `bloecke`

**Files:**
- Modify: `tools/mmtrack/images.py`
- Test: `tools/mmtrack/tests/test_images.py`

**Interfaces:**
- Produces:
  - `BLOCK = 64`, `BLOCK_MARGIN = 8` in `images.py`.
  - `quantize_blocks(rows, block=BLOCK, margin=BLOCK_MARGIN, dither=False) -> (palettes: list[list[int]], index: list[list[int]])`; jede Palette 16 Halbwörter wie bei `quantize`.
  - `Prepared` bekommt als letzte Felder `palettes: list = None` und `block: int = 0`. Bei Blockbildern: `block == 64`, `palettes` = alle Blockpaletten, `palette == palettes[0]`, `bits == 4`.
  - `prepare` liest `bloecke`.

- [ ] **Step 0:** Vor jeder Änderung Vergleichs-Build anlegen: `$SP/t11/st` (Teil 11, drei Stufen) mit dem aktuellen Code bauen → `$SP/t12/st_t11.gt` (`python3 -m tools.mmtrack build "$CUE" $SP/t11/st --out $SP/t12/st_t11.gt`).
- [ ] **Step 1: Tests schreiben** (Klasse `QuantizeBlocks`):
  - `test_single_block_equals_quantize`: Bild 64 × 64 mit ≥ 100 Farben → `quantize_blocks(rows) == ([pal], idx)` mit `(pal, idx) = quantize(rows)`; ebenso mit `dither=True` gegen `quantize(rows, dither=True)`.
  - `test_blocks_exact`: Bild 128 × 64, linke Hälfte 8 verschiedene Rottöne, rechte 7 verschiedene Blautöne → 2 Paletten; jeder Bildpunkt hat über `palettes[block][index]` exakt seine 15-Bit-Farbe (mit Rand 15 Farben je Block, also exakt).
  - `test_blocks_odd_size`: Bild 100 × 70 → 4 Paletten, `len(index) == 70`, `len(index[0]) == 100`; ein Bildpunkt bei (99, 69) wird gegen Palette 3 gerundet (Farbe nur dort vorhanden → exakt).
  - `test_blocks_transparent`: Alpha < 128 → Index 0 in allen Blöcken, auch mit `dither=True`.
  - `test_blocks_dither_crosses`: Bild 128 × 64 mit glattem waagrechtem Grauverlauf, `dither=True` → mittlere Helligkeit je 8-Spalten-Streifen weicht höchstens 4 (8-Bit) vom Original ab, auch in den Streifen direkt an der Blockgrenze x 56..71.
  - `test_prepare_blocks`: `"bloecke": True` → `block == 64`, `len(palettes) == 16` bei 256 × 256, `palette == palettes[0]`; mit `"raster": True` gleich `quantize_blocks(rows, dither=True)`; `"bloecke": 1` → „Bild x: bloecke muss true oder false sein.“; `"farben": 256, "bloecke": True` → „Bild x: bloecke geht nur mit 16 Farben.“; ohne Feld → `block == 0`, `palettes is None`.
- [ ] **Step 2:** `python3 -m unittest tools.mmtrack.tests.test_images -v` → Expected: FAIL/ERROR (`quantize_blocks` fehlt).
- [ ] **Step 3:** Umsetzen. `quantize` so aufteilen, dass Palettenbau (Median-Cut auf gezählten Farben) und Zuordnung/Raster getrennt nutzbar sind; das Raster bekommt je Bildpunkt die Palette (Farbkanäle + Cache) seines Blocks (`(y // block) * cols + x // block`). `quantize` selbst liefert danach unverändert dieselben Ergebnisse.
- [ ] **Step 4:** `python3 -m unittest discover -s tools/mmtrack/tests` → Expected: OK.
- [ ] **Step 5:** `git add tools/mmtrack && git commit -m "images: palettes per 64x64 block"`

### Task 2: Platz für Blockpaletten, CLUT je Block

**Files:**
- Modify: `tools/mmtrack/images.py`
- Test: `tools/mmtrack/tests/test_images.py`, `tools/mmtrack/tests/test_trackdir.py`

**Interfaces:**
- Consumes: `Prepared.palettes`, `Prepared.block` (Task 1).
- Produces: `Slot` bekommt als letzte Felder `cluts: tuple = ()` und `block: int = 0`. Bei Blockbildern `cluts` = CLUT je Block in Blockreihenfolge, `clut == cluts[0]`, `block == 64`. `layout` unverändert in der Signatur.

- [ ] **Step 1: Tests schreiben:**
  - `test_layout_block_palettes`: ein Blockbild 256 × 256 (16 Paletten) + zwei normale 4-Bit-Bilder → Paletten laufen fortlaufend durch die Paletten-Kachel (Bild in Namensreihenfolge wie bisher, Blockpaletten eines Bildes hintereinander); jede `cluts[i]` zeigt auf die Zeile, in der `palettes[i]` steht (Halbwörter aus den Kacheln lesen); `slot.cluts` hat 16 Einträge, alle verschieden.
  - `test_layout_block_palettes_span_tiles`: 5 Blockbilder 256 × 256 (80 Paletten) → 2 Paletten-Kacheln, kein Fehler, wenn Platz; zu wenig Platz → Meldung „Bilder: n Kacheln fehlen …“ mit den Paletten-Kacheln mitgerechnet.
  - `test_layout_no_blocks_unchanged`: vorhandene Layout-Tests bleiben grün (keine Änderung nötig).
  - `test_trackdir` (`ImagesTest`): ein Bild mit `"bloecke": true` baut; Deko-Fläche damit vorhanden (Schnitt kommt in Task 3, hier reicht: Build läuft, Kachelzahl = Bild + Paletten-Kachel).
- [ ] **Step 2:** Tests → Expected: FAIL.
- [ ] **Step 3:** Umsetzen in `layout`: Palettenzähler über alle 4-Bit-Bilder (normales Bild 1, Blockbild `len(palettes)`); Bedarf an Paletten-Kacheln = ⌈Summe / 64⌉; Lage der j-ten Palette wie bisher für k (`tx + 16 * (j % 2)`, `ty + (j % 64) // 2` in Kachel `j // 64`). Für Bilder ohne Blöcke ist j gleich dem bisherigen k.
- [ ] **Step 4:** `python3 -m unittest discover -s tools/mmtrack/tests` → Expected: OK. Dann `python3 -m tools.mmtrack build "$CUE" $SP/t11/st --out $SP/t12/st_t12.gt && cmp $SP/t12/st_t11.gt $SP/t12/st_t12.gt` → Expected: keine Ausgabe (bytegleich).
- [ ] **Step 5:** `git add tools/mmtrack && git commit -m "images: one palette per block, clut per block in the slot"`

### Task 3: Flächen an Blockgrenzen schneiden

**Files:**
- Create: `tools/mmtrack/blockcut.py`
- Modify: `tools/mmtrack/decor.py`, `tools/mmtrack/blocks.py`
- Test: `tools/mmtrack/tests/test_blockcut.py`, `tools/mmtrack/tests/test_trackdir.py`

**Interfaces:**
- Consumes: `Slot.cluts`, `Slot.block`, `slot.u0/v0/w/h` (Task 2); `gt.Poly` (`vertices`, `uv`, `kind`, `raw`, `nv`).
- Produces: `blockcut.split(polys: list[gt.Poly], slot: images.Slot) -> list[gt.Poly]`. `slot.block == 0` → Liste unverändert zurück (dieselben Objekte).

- [ ] **Step 1: Tests schreiben** (`test_blockcut.py`; Hilfsfunktion baut ein Viereck kind 12 bzw. Dreieck kind 8 mit gegebenen Ecken/UVs aus einer Vorlage, z. B. `synth.py`, und einen Slot 256 × 256 bei u0 = v0 = 0 mit 16 verschiedenen CLUTs):
  - `test_split_whole_image`: Wand-Viereck 1024 × 1024, UVs 0..255 → 16 Stücke; jedes Stück hat die CLUT des Blocks, in dem seine UV-Mitte liegt; alle UVs eines Stücks in `[64·bx, 64·bx + 63] × [64·by, 64·by + 63]`; an einer Schnittlinie u = 64 hat das linke Stück 63, das rechte 64.
  - `test_split_single_block`: Fläche mit UVs 70..120 → genau ein Stück; `raw` gleich dem Original bis auf die 2 CLUT-Bytes.
  - `test_split_no_cracks`: für `test_split_whole_image` und ein schräges Dreieck: jede Kante eines Stücks, die auf einer Schnittlinie liegt, kommt mit denselben ganzzahligen Endpunkten (auch zerlegt in Teilkanten: jeder Endpunkt einer Schnittkante liegt im Nachbarstück als Ecke vor) auch im Nachbarstück vor.
  - `test_split_mirrored`: dieselbe Wand mit u von 255 nach 0 → 16 Stücke, Blöcke und Klemmung richtig (rechts liegt Block 0).
  - `test_split_degenerate_quad`: Dreieck als Viereck mit v3 == v2 → keine Stücke mit Fläche 0; Summe der 3D-Flächen der Stücke = Fläche des Dreiecks ± 1 %.
  - `test_split_odd_size`: Slot 100 × 70, Viereck UVs 0..99 × 0..69 → 4 Stücke, Schnitte nur bei u 64 / v 64.
  - `test_split_kind_kept`: Eingang kind 8 → nur kind 8; Eingang kind 12 → nur kind 12; Stück mit 5+ Ecken wird Fächer (bei kind 12 Vierecke `[0, i, i+1, i+2]`, letztes ggf. mit doppelter Ecke; gespeichert in Reihenfolge 0-1-3-2 wie die Vorlage).
  - `test_split_no_blocks`: `slot.block == 0` → Eingang unverändert.
  - `test_trackdir` (`ImagesTest`): Deko-Fläche mit Blockbild 256 × 256, UV ganz → 32 Polygone (16 Stücke × 2 Seiten) mit 16 verschiedenen CLUTs; Hindernis mit `bild:`-Blockbild, Wand 1024 lang → Wandstücke je 16 Stücke; Deckel ebenso.
- [ ] **Step 2:** `python3 -m unittest tools.mmtrack.tests.test_blockcut -v` → Expected: ERROR (Modul fehlt).
- [ ] **Step 3:** `blockcut.py` umsetzen:
  - Ein Polygon wird so zerlegt, wie die GPU es zeichnet: kind mit 3 Ecken als ein Dreieck; mit 4 Ecken (gespeichert v0..v3) – sind Ecken und UVs je ein Parallelogramm (`p0 + p3 == p1 + p2` für Ecken und UVs), als ein Polygon im Ring 0-1-3-2, sonst als Dreiecke (v0, v1, v2) und (v1, v3, v2).
  - Jedes Teil wird mit Ecke = (x, y, z, u, v) an allen Linien u = u0 + 64·k (k ≥ 1, innerhalb der UV-Spanne) und dann v = v0 + 64·k geclippt (Sutherland-Hodgman wie `visual._clip`); Schnittpunkt: Endpunkte sortieren, `t = Fraction(L - a, b - a)` auf der Schnittachse, alle anderen 4 Werte `a + round((b - a) * t)`.
  - Stücke mit Fläche 0 fallen weg; Block eines Stücks aus der Mitte seiner UVs; dann UVs in das Blockrechteck klemmen; CLUT = `slot.cluts[by * cols + bx]`.
  - Ausgabe: neue `gt.Poly(p.kind, bytes(p.raw))`, Ecken/UVs/CLUT gesetzt (CLUT wie in `images.retarget` per `struct.pack_into` bei `_tex() + 2`), Reihenfolge der Stücke fest (Teil, dann Zeile, dann Spalte).
  - Einbau: `decor.apply` ruft `blockcut.split(faces(...), slot)` für `bild:`-Stile; `blocks.py` ruft es auf das Ergebnis von `visual.faces(...)`, wenn der Stil ein Bild ist (Slot dort merken).
- [ ] **Step 4:** `python3 -m unittest discover -s tools/mmtrack/tests` → Expected: OK. Bytegleichheit wie Task 2 Step 4 → Expected: keine Ausgabe.
- [ ] **Step 5:** `git add tools/mmtrack && git commit -m "blockcut: cut faces with block images at block borders"`

### Task 4: Hinweis beim Packen

**Files:**
- Modify: `tools/mmtrack/cli.py`
- Test: `tools/mmtrack/tests/test_cli.py`

**Interfaces:**
- Produces: `cli._has_block_images(folder) -> bool` (liest `track.json`; true, wenn irgendein `images.<n>.bloecke is True`); `cli.BLOCK_HINT` = Pack-Hinweis aus den Global Constraints.

- [ ] **Step 1: Tests schreiben:** `test_has_block_images` (Ordner mit/ohne `bloecke`, ohne `images`, kaputtes `images` → false ohne Ausnahme); `test_pack_block_hint`: `pack.pack` per Monkeypatch so, dass es `PackError("…zu groß…")` wirft, `cmd_pack` mit einem Ordner mit Blockbild (Build per Monkeypatch von `_build`) → stderr enthält Fehler und `BLOCK_HINT`; ohne Blockbild → kein Hinweis; das gleiche für den 8-MB-Hinweis (Manifest mit `[[requirement]]`).
- [ ] **Step 2:** Tests → Expected: FAIL.
- [ ] **Step 3:** In `cmd_pack` nur im Ordner-Zweig merken, ob Blockbilder da sind; bei `PackError` und beim 8-MB-Hinweis `BLOCK_HINT` in einer eigenen Zeile anhängen.
- [ ] **Step 4:** `python3 -m unittest discover -s tools/mmtrack/tests` → Expected: OK.
- [ ] **Step 5:** `git add tools/mmtrack && git commit -m "pack: hint at block images when the circuit grows too big"`

### Task 5: Blender

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py`, `tools/blender/mmtrack_blender/ops.py`
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

**Interfaces:**
- Produces: `convert.IMAGE_LEVELS = ("16", "16R", "16B", "16BR", "256")`; `image_level(entry)`: `farben == 256` → `"256"`; sonst `bloecke is True` → `"16BR"` bei `raster is True`, sonst `"16B"`; sonst wie bisher. `from_meshes`: `"16B"` → `"bloecke": True`; `"16BR"` → `"bloecke": True, "raster": True`. `Material.mm_farben` bekommt `16B` „16 Farben Blöcke“ und `16BR` „16 Farben Blöcke gerastert“ (zwischen `16R` und `256`).

- [ ] **Step 1: Tests schreiben:** `ImageLevelTest` um die neuen Fälle (auch `{"farben": 256, "bloecke": True}` → `"256"`); `from_meshes` für `16B`/`16BR`. Smoke: Material auf `16B` → `track.json` mit `"bloecke": true`, Build OK; Material löschen, Import → `16B`; Material behalten, `track.json` von Hand auf `bloecke` + `raster`, Import → `16BR`.
- [ ] **Step 2:** `python3 -m unittest discover -s tools/blender/tests` und `timeout 180 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py` → Expected: FAIL.
- [ ] **Step 3:** Enum-Einträge und Zuordnungen ergänzen (Panel unverändert).
- [ ] **Step 4:** Beide Befehle → Expected: OK bzw. `SMOKE OK`.
- [ ] **Step 5:** `git add tools/blender && git commit -m "blender: block palette levels"`

### Task 6: Im Spiel prüfen

**Files:**
- Modify: `NOTES.md`

- [ ] **Step 1:** Headless-Blender mit echter Disc (Vorlage `$SP/t11/st.py`): RATMAZE1 mit dem Testbild aus dem Spike (`$SP/t12/spike.py`, 256 × 256) als Schild `16B`, dasselbe als `16BR`, dazu ein Hindernis mit Stil `bild:` (Blockbild) und sichtbarem Deckel. Export → Build → Pack `t12.st`. Bauzeit messen. Expected: Build < 30 s.
- [ ] **Step 2:** `FILT=0` und `FILT=1` mit `PSX_INTERNAL_RESOLUTION=4x` (`$SP/t12/runhi.sh st st 4`): Schilder glatt, keine Risse oder Lücken zwischen Stücken, keine farbigen Säume, Wand und Deckel zeigen das Bild richtig ausgerichtet. VRAM-Abzug (`vramdump.py`) bytegleich zum Build.
- [ ] **Step 3:** SCALECTR mit einem Blockbild 128 × 128 auf Deko (Paket verlangt 8 MB; Ablauf wie die 8-MB-Läufe aus Teil 3b): Bild sichtbar, Pack-Ausgabe zeigt den 8-MB-Hinweis mit `BLOCK_HINT`.
- [ ] **Step 4:** Zweikampf mit 8 Peers (`np8vs.sh`, wie Teil 11 Task 5) mit `t12.st`: `desync 0`, `core_desync 0`, neue Kacheln auf Peer 0 und 7 bytegleich.
- [ ] **Step 5:** Aufräumen (`stopgame.sh`, `build-release/mods/installed/t12.*` löschen, `state.toml` aus `$SP/t12/state.before.toml`). NOTES.md: Abschnitt „Teil 12: Belege“ mit Screenshot-Pfaden, Bauzeit.

```bash
git add NOTES.md && git commit -m "notes: part 12 in-game evidence"
```

### Task 7: Doku und Abschluss

**Files:**
- Modify: `docs/strecken-editor.md`, `NOTES.md`

- [ ] **Step 1:** `docs/strecken-editor.md`: Tabelle in „Farbstufen (Teil 11)“ um „16 Farben Blöcke“ und „… gerastert“ ergänzen (Platz: wie 16 Farben + eine Palette je Block; gut für: Fotos auf wenig Platz; `"bloecke": true`), Absatz „Blöcke“ (64 × 64, Flächen werden geschnitten, kostet Flächen/Speicher; DOMESTIC weiter ohne Bilder), Meldungen; „Noch nicht eingebaut“-Satz zu Block-Paletten entfernen; Stand auf Teil 12. NOTES.md: Kopfzeile Teil 12 aktualisieren.
- [ ] **Step 2:** Alle Testbefehle und `python3 -m tools.mmtrack check "$CUE"` → Expected: OK, OK, `SMOKE OK`, `GT ok 41/41`, `tiles ok 184`.
- [ ] **Step 3:** `.gitignore` und `git status` prüfen (keine Spieldaten), dann `git add docs/strecken-editor.md NOTES.md && git commit -m "docs, notes: part 12"`.
