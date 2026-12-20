# Strecken-Editor Teil 10: eigene Texturen – Implementierungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deko-Flächen und sichtbare Hindernisse tragen eigene Bilder aus Blender. Der Build legt sie als 4-Bit-Kacheln mit eigener Palette in VRAM-Stellen, die andere Originalstrecken nutzen und diese Strecke frei lässt.

**Architecture:**
- Neues Modul `tools/mmtrack/images.py` ist für alles rund um die Bilder zuständig:
  - Bild lesen, verkleinern, auf 16 Farben bringen.
  - Freie Kacheln bestimmen und Bilder und Paletten platzieren.
  - Die Polygonvorlage umstellen.
  - Die neuen Kacheln in beide MUNG-Einträge einhängen.
- `trackdir.build` bereitet die Bilder vor der Geometrie vor. Es reicht die Plätze (`Slot`) an `blocks.apply` und `decor.apply` weiter und hängt die Kacheln am Ende ein.
- `pack` lässt zusätzliche Kacheln nur an freien Stellen zu.
- Das Blender-Add-on liest und schreibt `mm_bild_<name>`-Materialien und `images`.

**Tech Stack:** Python 3 (Standardbibliothek), Blender-Add-on (bpy), unittest. Das Spiel läuft offscreen über `.superpowers/tools` (`t10run.sh`, `vramdump.py`, `np8vs.sh`).

**Spec:** `docs/superpowers/specs/2026-12-20-strecken-editor-teil10-eigene-texturen-design.md` (Spike-Befunde in NOTES.md, „Teil 10: Spike eigene Texturen“)

## Global Constraints

- **`track.json` `images`:**
  - Form: `{"<name>": {"file": "textures/eigene/<name>.png", "size": [w, h]}}`.
  - Name: `[a-z0-9_]`, 1–32 Zeichen.
  - Fehlt `images` oder ist es leer, bleibt die Strecke bytegleich.
  - `export` (mmtrack) schreibt kein `images`.
- **`size`** ist die Größe nach dem Verkleinern.
  - Passt das PNG nicht dazu, bricht der Build ab: „Bild <name> hat jetzt <W> × <H>, exportiert war <w> × <h>; neu exportieren“.
  - W × H ist die verkleinerte Größe des jetzigen PNG.
- **Stil `bild:<name>`:**
  - Bei Deko: `uv` in Bildpunkten 0..w-1, 0..h-1. Ohne `uv` liegt das ganze Bild auf der Fläche.
  - Bei Hindernissen: Wände in Stücken von `visual.COLOR_TILE` (1024 × 1024), der Deckel in `CAP_TILE`-Stücken. Jedes Stück zeigt das ganze Bild.
- **Verkleinern:**
  - Nur wenn eine Seite größer als 256 ist. Die längere Seite wird 256, die kürzere `max(1, (kurz*256 + lang//2) // lang)`.
  - Box-Filter. Nur Punkte mit Alpha ≥ 128 zählen für die Farbe. Decken weniger als die Hälfte, wird der Punkt durchsichtig.
  - Ganzzahlig. Nie vergrößern.
- **Farben:**
  - Alpha < 128 ergibt Index 0 (Palette[0] = 0x0000).
  - Sonst 15 Bit (5 Bit je Kanal, `c >> 3`).
  - Höchstens 15 Farben per Median-Cut. Gleichstand fest geregelt, kein Dithering.
  - Die Palettenfarbe 0x0000 wird zu 0x8000.
- **VRAM:**
  - Kachel-Id t: x = (t & 0xFF)·32, y = (t >> 8)·32 (Halbwörter).
  - Frei = `ORIGINAL_TILES` minus Kacheln der Strecke.
  - Ein Bild braucht ⌈w/128⌉ × ⌈h/32⌉ Kacheln in einer Texturseite (64 Halbwörter × 256 Zeilen).
  - Paletten: 16 Halbwörter, in einer eigenen freien Kachel; CLUT-x ist ein Vielfaches von 16.
  - Beide Einträge bekommen dieselben neuen Kacheln.
- **Vorlage:**
  - Deckend (`not visual._semi(p)`), texturiert, Art 12 vor Art 8, erste in Listenreihenfolge.
  - tpage: Bits 0–4 werden die Bildseite, Bits 7–8 werden 0 (4 Bit). CLUT ist die Palette.
  - Farbe 128, 128, 128 (Bytes 40..42).
  - Ohne Vorlage: „keine deckende texturierte Vorlage“.
- Fehlermeldungen auf Deutsch. Bildfehler beginnen mit „Bild <name>: “.
- Deterministisch. Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.
- **Tests:**
  - `python3 -m unittest discover -s tools/mmtrack/tests`
  - `python3 -m unittest discover -s tools/blender/tests`
  - `timeout 180 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py`
- Branch `strecken-editor-teil10`. Merge und Push nur nach OK des Nutzers; danach `vr` rebasen.

## Review Focus

1. Ein Bild mit genau 128 bzw. 129 Bildpunkten Breite oder 32 bzw. 33 Zeilen belegt 1 bzw. 2 Kachelspalten bzw. -zeilen, und die UVs bleiben im Bild → Test in Task 3.
2. Ein Bild mit nur durchsichtigen Punkten oder mit nur einer Farbe ergibt eine gültige Palette (Index 0 durchsichtig, Rest gefüllt) ohne Division durch 0 → Test in Task 2.
3. Eine Strecke ohne freie Kacheln (DOMESTIC) oder ohne deckende texturierte Vorlage ergibt eine klare Fehlermeldung, keinen Traceback → Tests in Task 3 und 4.
4. Ein Bild, das in Deko und Hindernis zugleich vorkommt, wird genau einmal platziert → Test in Task 4.
5. Ein Export aus Blender ohne `mm_bild_`-Materialien lässt `images` weg, und die Strecke bleibt bytegleich → Test in Task 6.

---

### Task 1: Kacheltabelle `ORIGINAL_TILES` und `check`

**Files:**
- Create: `tools/mmtrack/images.py` (zunächst nur die Tabelle und `free_tiles`)
- Modify: `tools/mmtrack/cli.py` (`cmd_check`)
- Test: `tools/mmtrack/tests/test_images.py`

**Interfaces:**
- Produces:
  - `images.ORIGINAL_TILES: frozenset[int]` mit 184 Kachel-Ids.
  - `images.tile_union(containers) -> set[int]`: Vereinigung der Kacheln aller Einträge.
  - `images.free_tiles(container) -> list[int]`: `ORIGINAL_TILES` minus der Kacheln von Eintrag 0, sortiert nach Schlüssel `_order(t) = (y//256, x//64, y, x)`.
  - `cmd_check` gibt zusätzlich `tiles ok 184` oder `TILES MISMATCH` aus und liefert bei einer Abweichung 1.

- [ ] **Step 1:** Die Tabelle einmal von der Disc erheben. Ein Skript im Scratchpad mit `disc.list_files`/`disc.read_file`/`gt.read` bildet die Vereinigung der `container["tiles"]` aller `.GT`.
  - Erwartet: 184 Ids.
  - Das Ergebnis kommt als sortierte Literal-Liste (Hex, 8 je Zeile) in `images.py`.
- [ ] **Step 2: Tests schreiben**
  - `test_original_tiles_size`: `len == 184`; jede Id hat x ≥ 512 und y ≥ 128.
  - `test_free_tiles_excludes_own`: `synth`-Container mit Tiles `[min(ORIGINAL_TILES)]` → Ergebnis hat 183 Einträge, ohne diese Id, in `_order`-Reihenfolge.
- [ ] **Step 3:** Die Tests laufen lassen. Erwartet: FAIL (Modul fehlt).
- [ ] **Step 4:** `images.py` mit Tabelle, `tile_union`, `free_tiles` und `cmd_check`-Erweiterung umsetzen.
- [ ] **Step 5:** Tests und `python3 -m tools.mmtrack check "<cue>"` laufen lassen (cue aus CLAUDE.md). Erwartet: `GT ok 41/41` und `tiles ok 184`.
- [ ] **Step 6:** Commit `images: original tile table, check compares it with the disc`.

### Task 2: Bild aufbereiten

**Files:**
- Modify: `tools/mmtrack/images.py`
- Test: `tools/mmtrack/tests/test_images.py`

**Interfaces:**
- Produces:
  - `NAME_RE = re.compile(r"[a-z0-9_]{1,32}\Z")`, `STYLE = "bild:"`, `MAX_SIDE = 256`.
  - `target_size(w: int, h: int) -> tuple[int, int]` (Regel oben).
  - `shrink(w, h, rows) -> (w2, h2, rows2)`:
    - `rows`: Zeilen von RGBA-Tupeln wie `png.read`.
    - Zielpunkt (x, y) mittelt die Quellpunkte `[x*w//w2, (x+1)*w//w2) × [y*h//h2, (y+1)*h//h2)`.
    - Farbe ist der ganzzahlige Mittelwert (`//`) der Punkte mit Alpha ≥ 128.
    - Alpha ist 255, wenn deckende Punkte · 2 ≥ Gesamtzahl, sonst 0.
  - `quantize(rows) -> (palette: list[int] (16), index: list[list[int]])`.
  - `@dataclass Prepared(name: str, w: int, h: int, palette: list[int], index: list[list[int]])`.
  - `prepare(track_dir: str, images_json, errors: list) -> list[Prepared]`, sortiert nach Name. `images_json` None oder `{}` → `[]`.
- Median-Cut (bestimmt das Ergebnis, daher hier festgelegt):
  - Die 15-Bit-Farben (ohne durchsichtige) werden mit Häufigkeit gezählt.
  - Gibt es ≤ 15 verschiedene, wird jede ihre eigene Palettenfarbe (aufsteigend sortiert).
  - Sonst beginnt man mit einer Box. Solange es weniger als 15 Boxen gibt, wird die teilbare Box mit der größten Kanalspanne geteilt:
    - Gleichstand: mehr Punkte, dann kleinerer Index.
    - Geteilt wird am gewichteten Median des Kanals mit der größten Spanne (Gleichstand R vor G vor B).
  - Boxfarbe: gewichteter ganzzahliger Mittelwert je Kanal.
  - Palette = [0] + Boxfarben in Boxreihenfolge, 0x0000 → 0x8000, aufgefüllt mit 0x8000 auf 16.
  - Zuordnung: der nächste Index 1..15 nach Quadratabstand der 5-Bit-Kanäle, kleinster Index bei Gleichstand.

- [ ] **Step 1: Tests schreiben**
  - `test_target_size`:
    - (256, 256) → (256, 256)
    - (512, 256) → (256, 128)
    - (300, 200) → (256, 171)
    - (1000, 1) → (256, 1)
    - (10, 20) → (10, 20)
  - `test_shrink_box_average`: 4×2 mit Paaren (0,0,0)/(255,255,255) auf 2×1 → (127,127,127,255).
  - `test_shrink_alpha_half`: 2×1 mit einem durchsichtigen Punkt → deckend, Farbe nur vom deckenden Punkt; 4×1 mit drei durchsichtigen Punkten → Alpha 0.
  - `test_quantize_few_colors`:
    - 3 Farben → Palette[1..3] die 15-Bit-Werte aufsteigend.
    - Durchsichtige Punkte → Index 0.
    - Schwarz deckend wird 0x8000.
  - `test_quantize_many_colors`: 32 Graustufen → genau 15 belegte Palettenplätze. Zweimal gerechnet gleich. Jeder Index ≤ 15.
  - `test_quantize_degenerate`: alles durchsichtig → alle Indizes 0, Palette[1:] = 0x8000. Eine einzige Farbe → ein belegter Platz.
  - `test_prepare_errors`: Hier kommt ein vom Test geschriebenes PNG (`png.write`) zum Einsatz. Alle Meldungen beginnen mit „Bild x: “. Folgende Fälle ergeben je eine Meldung:
    - fehlende Datei
    - Datei ist kein lesbares PNG
    - `size` passt nicht (Text „neu exportieren“)
    - Name `A-b`
    - `images` keine Zuordnung
- [ ] **Step 2:** Die Tests laufen lassen. Erwartet: FAIL.
- [ ] **Step 3:** Umsetzen.
- [ ] **Step 4:** Die Tests und die ganze mmtrack-Suite laufen lassen. Erwartet: PASS.
- [ ] **Step 5:** Commit `images: shrink and 16-colour palette`.

### Task 3: Platzieren, Vorlage, Einhängen

**Files:**
- Modify: `tools/mmtrack/images.py`
- Test: `tools/mmtrack/tests/test_images.py`

**Interfaces:**
- Consumes: `Prepared`, `free_tiles`.
- Produces:
  - `@dataclass Slot(name, w, h, page: int, clut: int, u0: int, v0: int)`.
    - `page` sind die tpage-Bits 0–4: `(x//64) | ((y//256) << 4)`.
    - `u0 = (x % 64)·4`, `v0 = y % 256`.
  - `layout(prepared: list[Prepared], free: list[int], errors) -> tuple[dict[str, Slot], dict[int, bytes]]`. Die Bytes je Kachel sind 2048 (32 Zeilen × 64 Bytes) wie im MUNG-VRAM-Block.
    - Bilder werden nach (−Kachelzahl, Name) sortiert.
    - Je Bild nimmt man die erste freie Ankerkachel in `free`-Reihenfolge, bei der alle ⌈w/128⌉ × ⌈h/32⌉ Kacheln frei sind und in derselben Seite liegen.
    - Danach kommen die Paletten: Bild k (Reihenfolge der Platzierung) bekommt in der ersten übrigen freien Kachel x = Kachel-x + 16·(k % 2), y = Kachel-y + k // 2. Ab 64 Bildern eine weitere Kachel.
    - CLUT ist `(x//16) | (y << 6)`.
    - Ungenutzte Bildpunkte in belegten Kacheln sind Index 0.
    - Fehlt Platz: „Bilder: <n> Kacheln fehlen (frei <f>, gebraucht <g>)“; dann `({}, {})`.
  - `poly_template(geo: gt.Geometry, quad_only=False) -> gt.Poly | None` (Regel oben).
  - `retarget(p: gt.Poly, slot: Slot) -> gt.Poly`: eine Kopie mit tpage, CLUT und Farbe 128 nach der Regel oben. Die Bytes werden mit `struct.pack_into` an den Textur-Offsets aus NOTES (Art-12-Layout) geschrieben.
  - `wall_template(geo, slot) -> visual.Template | None`:
    - Nur Art 12 (`quad_only=True`), Größe `visual.COLOR_TILE`.
    - `uv`: (0,0) → (u0, v0+h−1), (1,0) → (u0+w−1, v0+h−1), (0,1) → (u0, v0), (1,1) → (u0+w−1, v0). Die Bildunterkante liegt also unten an der Wand.
  - `install(container: dict, tiles: dict[int, bytes]) -> None`: In jedem Eintrag werden die neuen Kacheln (aufsteigend nach Id) an den VRAM-Teil gehängt. Die Ids kommen in `container["tiles"]` direkt hinter die Kacheln des Eintrags. Leeres `tiles` lässt alles unverändert.

- [ ] **Step 1: Tests schreiben**
  - `test_layout_sizes`: Bilder 128×32, 129×32, 128×33 → 1, 2, 2 Kacheln. Die UVs `u0+w−1 ≤ 255` und `v0+h−1 ≤ 255` gelten.
  - `test_layout_same_page`: 256-breites Bild → Anker-x ist ein Vielfaches von 64. Alle Kacheln haben dieselbe Seite.
  - `test_layout_pixels`: Ein 4×1-Bild mit den Indizes 1,2,3,4 ergibt das erste Halbwort der Ankerkachel 0x4321. Die Palette steht an der CLUT-Stelle der Palettenkachel.
  - `test_layout_full`: Die freien Stellen einer RATMAZE1-artigen Liste (`ORIGINAL_TILES` minus 12 Ids) werden mit 10 × 256² + 256×128 + 128×96 genau voll (172 Kacheln). Ein Bild mehr ergibt die Meldung „Kacheln fehlen“.
  - `test_layout_no_free`: `free = []` → Fehler, kein Traceback.
  - `test_retarget`: Auf einem synth-Art-12-Polygon hat `p.tpage & 0x19F` die Seite und den Modus 0. Die anderen tpage-Bits bleiben gleich. `p.clut` ist die Slot-CLUT. Die Bytes 40..42 sind 128.
  - `test_poly_template`: Halbtransparent wird übersprungen, Art 12 kommt vor Art 8, ohne Vorlage gibt es None.
  - `test_install_roundtrip`: Ein synth-Container mit 2 Einträgen bekommt nach `install` und `gt.write`/`gt.read` je Eintrag dieselben neuen Ids. `vram.Vram.from_container(c, e)` liest das Testmuster an der Kachelstelle.
- [ ] **Step 2:** Die Tests laufen lassen. Erwartet: FAIL.
- [ ] **Step 3:** Umsetzen.
- [ ] **Step 4:** Tests und Suite laufen lassen. Erwartet: PASS.
- [ ] **Step 5:** Commit `images: placement, template, install`.

### Task 4: Build: Deko, Hindernisse, `trackdir`, `pack`

**Files:**
- Modify: `tools/mmtrack/decor.py`, `tools/mmtrack/blocks.py`, `tools/mmtrack/trackdir.py`, `tools/mmtrack/pack.py`
- Test: `tools/mmtrack/tests/test_decor.py`, `test_blocks.py`, `test_trackdir.py`, `test_pack.py`

**Interfaces:**
- Consumes: `images.prepare`, `layout`, `install`, `poly_template`, `retarget`, `wall_template`, `free_tiles`, `STYLE`.
- Produces:
  - `decor.apply(payload, decor, textures, errors, images=None)` und `blocks.apply(payload, blocks, errors, images=None)`. `images` ist `dict[str, Slot]`; None und `{}` verhalten sich wie bisher.
  - `pack._check_vram(name, new_container, old_container)`: PackError, wenn eine Kachel der neuen Einträge weder im Original-Eintrag liegt noch in `images.free_tiles(old_container)`. Außerdem muss jeder Eintrag die Original-Kacheln als Anfang tragen. Ersetzt die Größenprüfung des VRAM-Teils in `_check_blocks`.

- [ ] **Step 1: Tests schreiben**
  - decor:
    - `test_image_style_uv_offset`: Stil `bild:a`, `uv` [[0,0],[3,0],[3,1]] bei Slot u0=8, v0=32 → Polygon-UVs (8,32),(11,32),(11,33). tpage/CLUT kommen vom Slot.
    - `test_image_style_default_uv`: Ohne `uv` gibt es die Bildecken.
    - `test_image_uv_outside`: u = w ergibt „UV liegt außerhalb des Bildes a“.
    - `test_image_unknown`: `bild:b` ohne Slot ergibt „Bild b gibt es nicht“.
    - `test_image_no_template`: Fehlt die deckende texturierte Vorlage, kommt „keine deckende texturierte Vorlage“.
  - blocks:
    - `test_image_wall`: `style: "bild:a"`. Eine 2048 lange Wand ergibt 2 Wandstücke, jedes mit den vollen Bild-UVs. Der Deckel hat die Bild-UVs.
    - `test_image_wall_quad_only`: Gibt es nur eine Art-8-Vorlage, kommt „keine deckende texturierte Vorlage“.
  - trackdir:
    - `test_images_absent_identical`: `images` fehlt bzw. ist `{}` → die Bytes sind gleich dem Build ohne das Feld.
    - `test_images_build`:
      - Ein synth-Ordner mit einem PNG, einer Deko-Fläche `bild:a` und einem Hindernis `bild:a`.
      - Beide Einträge haben dieselben neuen Kacheln.
      - Das Bild wird nur einmal platziert (eine Ankerkachel).
      - `vram.Vram.from_container` zeigt die Palette an der CLUT.
    - `test_images_no_room`: Ist die Kacheltabelle voll belegt (Strecke nutzt alle), kommt „Kacheln fehlen“.
  - pack:
    - `test_vram_extra_free_ok`: Zusätzliche freie Kacheln werden angenommen.
    - `test_vram_extra_taken_error`: Eine Kachel außerhalb von `ORIGINAL_TILES` ergibt eine PackError mit „VRAM“.
    - `test_vram_same_unchanged`: Bisherige Mods laufen ohne Änderung durch.
- [ ] **Step 2:** Die Tests laufen lassen. Erwartet: FAIL.
- [ ] **Step 3:** Umsetzen.
  - `trackdir.build`:
    1. Vor der Eintragsschleife: `prepared = images.prepare(...)`; `slots, tiles = images.layout(prepared, images.free_tiles(t.container), errors)` nur für die Bilder, die ein Stil nennt. Ungenutzte Einträge kosten keinen Platz.
    2. In der Schleife bekommen `blocks.apply`/`decor.apply` `images=slots`.
    3. Ganz am Ende, ohne Fehler: `images.install(t.container, tiles)`, nach `_apply_textures`.
  - `decor`/`blocks`: Ein Stil mit `images.STYLE`-Präfix nimmt `retarget(poly_template(...), slot)` bzw. `wall_template`.
- [ ] **Step 4:** Tests und Suite laufen lassen. Erwartet: PASS. Dazu kommt der Bytegleich-Test: Für einen Ordner aus `export` ist `build` gleich dem Original. Er besteht schon und muss grün bleiben.
- [ ] **Step 5:** Commit `build: images on decor and obstacles, pack allows free tiles`.

### Task 5: Im Spiel prüfen (volle Ladung, Zweikampf, Netplay)

**Files:**
- Scratch: `/tmp/claude-1000/s/747474167907/scratchpad/t10/` (Testordner, Bilder)
- Werkzeuge: `.superpowers/tools/t10run.sh`, `vramdump.py`, `np8vs.sh`, `stopgame.sh`
- Modify: `NOTES.md` (Abschnitt „Teil 10: Belege“, offene Fragen)

**Interfaces:**
- Consumes: der fertige Build (Task 4).
- Produces: Belege. Hakt die volle Ladung, kommt eine Obergrenze `images.MAX_TILES` (Fehlertext „höchstens <n> Kacheln für Bilder“) mit Test in `test_images.py` dazu; das ist eine eigene Ruling-Zeile.

- [ ] **Step 1:** Vorher `state.toml` des Nutzers nach `t10/state.user.toml` sichern.
- [ ] **Step 2:** Einen Testordner für RATMAZE1 aus `export` anlegen.
  - Bilder: 10 Stück 256×256 mit gut unterscheidbaren Mustern, dazu 256×128 und 128×96.
  - Je Bild eine Deko-Platte in Sicht der Startposition, dazu ein Hindernis `bild:` mit 2048 langer Wand.
  - Mit `build` und `pack` als `t10.voll` bauen.
  - Erwartet: 172 neue Kacheln je Eintrag.
- [ ] **Step 3:** Mit `t10run.sh` Einzelrennen RATMAZE1 dreimal fahren (Start sofort drücken).
  - Erwartet: jedes Mal Rennstart. Auf dem Screenshot sind die Bilder scharf und farbrichtig, auch die Hindernis-Wände.
  - Ein `vramdump.py`-Abzug zeigt alle neuen Kacheln bytegleich zum Build.
  - Figuren, Anzeige und Menüs sind unbeschädigt (Vergleich mit dem Abzug ohne Mod).
- [ ] **Step 4:** Zweikampf mit 2 Peers und mit 8 Peers (`np8vs.sh`) fahren.
  - Erwartet: Bilder sichtbar, desync 0, core_desync 0.
- [ ] **Step 5:** Weitere Strecke SCALECTR mit 8 freien Kacheln: ein Bild 256×128 bauen und fahren.
  - Erwartet: läuft.
  - Für DOMESTIC gibt `build` die Meldung „Kacheln fehlen“.
- [ ] **Step 6: Aufräumen.**
  - `state.toml` wiederherstellen.
  - `rm -rf build-release/mods/installed/t10.*`.
  - Spiel mit `stopgame.sh` stoppen.
- [ ] **Step 7:** NOTES.md „Teil 10: Belege“ schreiben. Die offenen Fragen aus dem Spike (fremde Strecken bleiben unberührt; einmaliger Hänger) beantworten oder stehen lassen. Commit `notes: part 10 in-game evidence`.

### Task 6: Blender-Add-on

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py`, `tools/blender/mmtrack_blender/ops.py`
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

**Interfaces:**
- Consumes: `images.target_size`, `png.write` (über `core`).
- Produces:
  - `convert.IMAGE_PREFIX = "mm_bild_"`, `convert.IMAGE_STYLE = "bild:"`.
  - `convert.image_target_size(w, h)`: gleiche Regel wie `images.target_size`. Das Add-on läuft ohne Repo-Import in `convert`.
  - `_style_of`: `mm_bild_<name>` mit gültigem Namen → `bild:<name>`. `decor_material("bild:x")` → `mm_bild_x`.
  - `_rect(j, "bild:x")` → `(0, 0, w, h)` aus `j["images"]["x"]["size"]`. Damit gilt `_uv_from_clamped` für Bildpunkte.
  - `from_meshes(..., images=None)`:
    - `images` ist `{name: (orig_w, orig_h)}` der `mm_bild_`-Materialien der Szene.
    - Neues `images` enthält genau die Bilder, die Deko oder Hindernisse nennen: `{"file": "textures/eigene/<n>.png", "size": list(image_target_size(...))}`.
    - Ohne genutzte Bilder fehlt der Schlüssel.
    - Ein genutztes Bild ohne Material: ConvertError „Bild <n>: Material mm_bild_<n> mit Bild fehlt“.
  - In `ops`:
    - Export schreibt jedes genutzte Bild mit `png.write` aus `im.pixels` (Zeilen von oben, Alpha mitgenommen) in Originalgröße nach `textures/eigene/<n>.png`.
    - Import legt `mm_bild_<n>`-Materialien mit Image-Texture-Knoten (Knoten nach Typ suchen) an.
    - `coll["mm_images"]` ist die Namensliste.
    - `_style_items` bietet zusätzlich `bild:<n>` aus `mm_images` und den `mm_bild_`-Materialien.

- [ ] **Step 1: Tests schreiben** (`test_convert.py`)
  - `test_image_size_rule_matches_core`: Ein Import von `tools/mmtrack/images.py` per Pfad prüft auf den 5 Größen aus Task 2 und 50 Zufallsgrößen (fester Seed): `convert.image_target_size` ist gleich `images.target_size`.
  - `test_decor_image_roundtrip`: Eine Deko-Fläche `bild:a` mit uv [[0,0],[255,0],[255,127]] bei `size` [256,128] geht über `decor_to_meshes` → `decor_from_meshes` und ist gleich, ohne `uv` bei Vollbild.
  - `test_images_only_used`: `from_meshes` mit Bildern a (genutzt) und b (ungenutzt) → `images` hat nur a, `size` nach Regel.
  - `test_no_images_no_key`: Ohne `mm_bild_` gibt es keinen Schlüssel `images`.
  - `test_block_image_style_needs_material`: Ein Hindernis mit `mm_style` `bild:c` ohne Material ergibt eine Meldung.
- [ ] **Step 2:** Die Tests laufen lassen. Erwartet: FAIL.
- [ ] **Step 3:** `convert.py` umsetzen. Tests laufen lassen. Erwartet: PASS.
- [ ] **Step 4:** Smoke erweitern:
  - Ein Ordner mit einem 300×200-JPG-Material `mm_bild_holz` auf einem Deko-Mesh und einem Hindernis mit `bild:holz` wird exportiert.
  - Danach ist `textures/eigene/holz.png` ein PNG 300×200 und `track.json` hat `size` [256, 171].
  - `build` läuft ohne Fehler.
  - Re-Import zeigt Material und Stilmenü-Eintrag `bild:holz`.
  - Ein zweiter Export ist bytegleich.
- [ ] **Step 5:** `ops.py` umsetzen. Smoke und beide Suiten laufen lassen. Erwartet: PASS.
- [ ] **Step 6:** In der laufenden Blender-Sitzung über MCP:
  - RATMAZE1 importieren, ein Bild auf ein Deko-Mesh legen, exportieren, bauen, packen.
  - Einmal im Spiel ansehen (`t10run.sh`).
  - Danach aufräumen wie Task 5 Step 6.
- [ ] **Step 7:** Commit `blender: own images (mm_bild_ materials, images export/import)`.

### Task 7: Doku

**Files:**
- Modify: `docs/strecken-editor.md`:
  - neuer Abschnitt „Eigene Bilder (Teil 10)“ nach „Deko (Teil 9)“
  - „Noch nicht möglich“: „neue Texturseiten“ streichen, „256 Farben“ dazu
- Modify: `NOTES.md` (Stand Teil 10)

- [ ] **Step 1:** Den Abschnitt schreiben:
  - Material `mm_bild_<name>` anlegen.
  - Regeln zu Größe und Farben.
  - Platz je Strecke: RATMAZE1 172 Kacheln, etwa 10 Bilder 256 × 256; DOMESTIC keine.
  - Wandstil-Menü.
  - Fehlermeldungen mit Abhilfe.
- [ ] **Step 2:** Alle drei Testbefehle der Global Constraints laufen lassen. Erwartet: alles grün. Dazu `check` mit `GT ok 41/41` und `tiles ok 184`.
- [ ] **Step 3:** Vor dem Commit `.gitignore` und `git status` prüfen: keine PNG aus dem Scratchpad, keine Spieldaten. Commit `docs, notes: part 10`.

## Abschluss

- Abschließendes Review der ganzen Branch (frischer Reviewer, stärkstes Modell), dann ein Fix-Durchgang.
- Statusbericht an den Nutzer. Merge, Push und `vr`-Rebase erst nach seinem OK.
