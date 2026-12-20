# Strecken-Editor Teil 11: Farbstufen – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Für jedes eigene Bild drei Stufen: 16 Farben, 16 Farben gerastert oder 256 Farben (8 Bit), einstellbar in Blender und in `track.json`.

**Architecture:** `images.quantize` bekommt die Farbzahl und Floyd-Steinberg. `images.prepare` liest `farben`/`raster`. `images.layout` platziert 8-Bit-Bilder und 256er-Paletten in 8-Kachel-Streifen vor den 4-Bit-Bildern, `Slot.mode` setzt die tpage-Bits 7–8. Blender bekommt `Material.mm_farben`. Ein Wegwerf-Versuch im Spiel entscheidet vorher, ob 8-Bit-Bilder über zwei 64er-Spalten und mit u0 > 0 gehen.

**Tech Stack:** Python 3 (nur Standardbibliothek), Blender-Add-on (bpy), Spieltests über `.superpowers/tools` (Debug-Server).

**Spec:** `docs/superpowers/specs/2026-12-20-strecken-editor-teil11-farbstufen-design.md`

## Global Constraints

- Ohne `farben`/`raster` baut jede Strecke aus Teil 10 bytegleich (Paletten, Kacheln, Polygone).
- `farben`: 16 oder 256 (kein bool), fehlt → 16. `raster`: true/false, fehlt → false.
- Index 0 durchsichtig, Palette[0] = 0, 0x0000 → 0x8000, unbenutzte Einträge 0x8000. Palette 16 oder 256 Halbwörter.
- Rastern: Floyd-Steinberg, Zeilen links→rechts, ganzzahlig, Faktoren 7/3/5/1 mit `// 16` (Python-Ganzzahldivision); Rechnen in 8 Bit; Ziel begrenzt auf 0..255, dann `(v * 31 + 127) // 255` auf 5 Bit; Palettenfarbe in 8 Bit `c5 * 255 // 31`; Fehler = begrenztes Ziel − Palettenfarbe; durchsichtige Punkte nehmen keinen Fehler und geben keinen weiter.
- Nächste Farbe: Quadratabstand in 5 Bit, bei Gleichstand der kleinste Index (wie Teil 10), zwischengespeichert je 15-Bit-Farbe.
- 8 Bit: ⌈w/64⌉ × ⌈h/32⌉ Kacheln; Bild innerhalb `bx .. bx+127` mit `bx = (x // 64) * 64`, nie über x 1023; `(y % 256) + h ≤ 256`; `u0 = (x % 64) * 2`, `v0 = y % 256`. Ein Halbwort = linker Punkt im unteren Byte.
- 256er-Palette: 8 freie Kacheln nebeneinander in derselben Kachelzeile, 32 Paletten je Streifen (eine je Zeile).
- Reihenfolge: 8-Bit-Bilder (Größe absteigend, dann Name) → Streifen → 4-Bit-Bilder → 4-Bit-Paletten-Kacheln.
- Meldungen beginnen mit „Bild <name>: “, außer dem Streifen-Fehler. Wortlaute siehe Tasks.
- Kein numpy, keine Zusatzpakete. Determinismus: keine set/dict-Iteration ohne Sortierung, die Bytes erreicht.
- Nach dem Wegwerf-Versuch (Task 1) gelten dessen Einschränkungen (Entwurf, „Teilerfolg“).

## Review Focus

1. Ein 8-Bit-Bild genau 64 bzw. 65 breit (1 bzw. 2 Kachelspalten), 192 bzw. 193 breit (3 bzw. 4 Spalten; 193 passt nicht mehr bei u0 = 64): Platz und UVs bleiben in der Seite. → Test `test_layout8_widths` (Task 3).
2. Gemischte Ladung: ein 8-Bit- und mehrere 4-Bit-Bilder auf RATMAZE1, Streifen und 4-Bit-Paletten-Kachel überlappen nie Bildkacheln. → Test `test_layout_mixed_disjoint` (Task 3).
3. Gerastertes Bild mit Durchsichtigem und nur einer Farbe: kein Fehler, kein Index ≠ 0 an durchsichtigen Stellen. → Test `test_dither_transparent_and_flat` (Task 2).
4. Bild mit genau 255 bzw. 256 verschiedenen Farben bei Stufe 256: 255 → jede Farbe exakt, 256 → Median-Cut ohne Absturz. → Test `test_quantize256_exact_and_cut` (Task 2).
5. Blender: Material schon vorhanden beim Import, Stufe in `track.json` anders → Stufe wird übernommen. → Smoke-Schritt (Task 4).

---

### Task 1: Wegwerf-Versuch im Spiel (8 Bit über zwei Spalten, u0 > 0)

Nichts davon wird committet außer der Notiz in NOTES.md.

**Files:**
- Create (Scratchpad): `$SP/t11/spike.py`, `$SP/t11/t11run.sh` (Kopie von `.superpowers/tools/t10run.sh` mit `t11`/`$SP/t11` statt `t10`)
- Modify: `NOTES.md`

- [ ] **Step 1:** `spike.py` baut RATMAZE1 aus einem exportierten Ordner (wie `$SP/t10/bl`) mit zwei Deko-Schildern `bild:a`, `bild:b`, ersetzt dafür `images.layout` per Monkeypatch durch eine Hand-Platzierung: Bild a 256 × 64 (8 Bit, waagrechter Farbverlauf aus ≥ 200 Farben plus 4 senkrechte schwarze Striche bei u 0/64/128/255) an einer freien Stelle mit `x % 64 == 0`, die zwei benachbarte 64er-Spalten frei hat; Bild b 64 × 64 (8 Bit, Schachbrett mit 8-Pixel-Feldern in 2 Farben) an einer freien Stelle mit `x % 64 == 32` (u0 = 64); beide Paletten (256 Halbwörter) in einem 8-Kachel-Streifen. tpage: Seite wie in Teil 10 plus Bit 7 (= 8 Bit). Danach `pack` mit `--id t11.sp`.
- [ ] **Step 2:** `bash $SP/t11/t11run.sh sp sp 2`, Screenshots ansehen (zuschneiden, vergrößern).
  Expected: Verlauf glatt, alle 4 Striche an ihrem Platz, Schachbrett unverzerrt mit scharfen Kanten, Farben wie im PNG.
- [ ] **Step 3:** VRAM-Abzug (`vramdump.py`) gegen die gebauten Kacheln vergleichen. Expected: bytegleich.
- [ ] **Step 4:** Aufräumen (`stopgame.sh`, `build-release/mods/installed/t11.*` löschen, `state.toml` aus `$SP/t10/state.user.toml` zurück). Ergebnis in NOTES.md (Abschnitt Strecken-Editor, Teil 11) mit Screenshot-Pfad; im Ledger `Task 1: Ruling: <Einschränkung oder keine>`. Klappt beides nicht: anhalten, berichten.

```bash
git add NOTES.md && git commit -m "notes: part 11 spike, 8-bit images in game"
```

### Task 2: Farben und Rastern

**Files:**
- Modify: `tools/mmtrack/images.py`
- Test: `tools/mmtrack/tests/test_images.py`

**Interfaces:**
- Produces: `quantize(rows, colours=COLOURS, dither=False) -> (palette: list[int], index: list[list[int]])` — Palette mit `colours + 1` Einträgen, also 16 oder 256; `_median_cut(counts, n=COLOURS)`; Konstante `COLOURS8 = 255`.

- [ ] **Step 0:** Vergleichs-Build für später: `$SP/t10/bl` mit dem unveränderten Stand bauen → `$SP/t11/bl_t10.gt`.
- [ ] **Step 1: Tests schreiben** (Klasse `Quantize8`):

```python
def ramp(w=256, h=8):
    return [[(x, x, x, 255) for x in range(w)] for _ in range(h)]

def grey8(pal, i):                       # palette entry -> 8-bit grey (red channel)
    return (pal[i] & 31) * 255 // 31

def test_quantize_default_unchanged(self):           # Teil-10-Aufruf = neuer Aufruf
    rows = ramp()
    self.assertEqual(images.quantize(rows), images.quantize(rows, 15, False))
    self.assertEqual(len(images.quantize(rows)[0]), 16)

def test_quantize256_exact_and_cut(self):
    rows = [[((i * 8) & 255, (i * 8) >> 8 << 3, 0, 255) for i in range(255)]]   # 255 verschiedene 15-Bit-Farben
    pal, idx = images.quantize(rows, 255)
    self.assertEqual(len(pal), 256); self.assertEqual(pal[0], 0)
    self.assertEqual(sorted(pal[i] & 0x7FFF for i in set(idx[0])), sorted({images._c15(p) for p in rows[0]}))
    rows = [[((i * 8) & 255, (i * 8) >> 8 << 3, 0, 255) for i in range(256)]]   # 256 → Median-Cut
    pal, idx = images.quantize(rows, 255)
    self.assertEqual(len(pal), 256); self.assertTrue(all(1 <= v <= 255 for v in idx[0]))

def test_dither_tracks_brightness(self):
    rows = ramp()
    for dither, limit in ((True, 3), (False, None)):
        pal, idx = images.quantize(rows, 15, dither)
        errs = [abs(sum(grey8(pal, idx[y][x]) for y in range(8) for x in range(b, b + 16)) / 128
                    - sum(range(b, b + 16)) / 16) for b in range(0, 256, 16)]
        if dither:
            self.assertLessEqual(max(errs), limit)
        else:
            self.assertGreater(max(errs), 3)   # zeigt, dass der Test Rastern misst; schlägt das fehl, Ramp/Blockgröße im Ledger anpassen

def test_dither_transparent_and_flat(self):
    c, t = (200, 100, 50, 255), (0, 0, 0, 0)
    pal, idx = images.quantize([[c, t, c], [t, t, t]], 15, True)
    self.assertEqual(idx, [[1, 0, 1], [0, 0, 0]])
    pa, ia = images.quantize([[c, (10, 200, 30, 255), t, c]], 15, True)
    pb, ib = images.quantize([[t, t, t, c]], 15, True)
    self.assertEqual(pa[ia[0][3]], pb[ib[0][3]])      # kein Fehler über Durchsichtiges hinweg

def test_dither_speed(self):
    rows = [[((x * 7 + y * 3) & 255, (x * y) & 255, (x ^ y) & 255, 255) for x in range(256)] for y in range(256)]
    t0 = time.time(); images.quantize(rows, 255, True)
    self.assertLess(time.time() - t0, 15)
```

- [ ] **Step 2:** `python3 -m unittest discover -s tools/mmtrack/tests -p test_images.py` → Expected: FAIL/ERROR (`quantize` nimmt keine weiteren Argumente).
- [ ] **Step 3:** In `images.py` umsetzen: `_median_cut(counts, n)` statt fester `COLOURS`; `quantize` wie oben beschrieben. Ohne `dither` genau der Teil-10-Weg (nur `n` und Palettenlänge `n + 1` neu). Mit `dither`: Floyd-Steinberg nach Global Constraints, Zwischenspeicher `{c15: index}`.
- [ ] **Step 4:** Test erneut → Expected: OK; ganze Suite `python3 -m unittest discover -s tools/mmtrack/tests` → OK.
- [ ] **Step 5:** `git add tools/mmtrack/images.py tools/mmtrack/tests/test_images.py && git commit -m "images: 255 colours and Floyd-Steinberg dithering"`

### Task 3: Stufe lesen, 8-Bit-Platzierung, tpage

**Files:**
- Modify: `tools/mmtrack/images.py`
- Test: `tools/mmtrack/tests/test_images.py`, `tools/mmtrack/tests/test_trackdir.py`

**Interfaces:**
- Consumes: `quantize(rows, colours, dither)` (Task 2).
- Produces: `Prepared.bits: int = 4` (4 oder 8, als letztes Feld mit Vorgabe); `Slot.mode: int = 0` (0 = 4 Bit, 1 = 8 Bit, letztes Feld mit Vorgabe); `_tiles_of(x, y, w, h, bits=4)`; `layout(prepared, free, errors)` unverändert in der Signatur; `retarget` setzt zusätzlich `slot.mode << 7`.

- [ ] **Step 1: Tests schreiben** (Hilfsfunktion `prep(name, w, h, bits=4)` erweitern, Index-Zeilen 0..255 bei 8 Bit):
  - `test_prepare_levels`: `{"file":…, "size":…}` → `bits == 4`, Palette 16; `"farben": 256` → `bits == 8`, Palette 256; `"raster": True` → Palette 16 und Indexzeilen gleich `quantize(rows, 15, True)`; `"farben": 255`, `"farben": True`, `"raster": 1` → je ein Fehler, beginnend „Bild x: “, Text `farben muss 16 oder 256 sein.` bzw. `raster muss true oder false sein.`
  - `test_layout8_widths`: freie Kacheln = 4 Kachelspalten × 2 Zeilen einer unteren Seitenpaarung plus ein 8er-Streifen (aus `ORIGINAL_TILES` von RATMAZE1 gewählt: `images.free_tiles` des echten Containers ist nicht nötig, eine Hand-Liste genügt); Bilder 64 × 32 → 1 Kachel, 65 × 32 → 2, 256 × 64 → 8 Kacheln; jeweils `slot.mode == 1`, `slot.u0 + slot.w - 1 <= 255`, `slot.u0 == (x % 64) * 2`; ist zuerst nur eine Stelle mit `x % 64 == 32` frei, passt dort ein 192 breites Bild (u0 = 64, u1 = 255), ein 193 breites nicht (es nimmt die nächste Stelle mit `x % 64 == 0`).
  - `test_layout8_bytes`: Bild 4 × 1 mit Indizes `[1, 2, 3, 4]` → Halbwörter `0x0201, 0x0403` an (x, y); Palette Zeile: 256 Halbwörter ab Streifenanfang, `slot.clut == (cx // 16) | (cy << 6)`.
  - `test_layout8_strip_rows`: 33 kleine 8-Bit-Bilder (je 64 × 32) und genug Platz → 2 Streifen, Paletten k in Zeile `ty + k % 32`.
  - `test_layout_mixed_disjoint`: 1 × 8 Bit 256 × 128 + 3 × 4 Bit 256 × 256 auf den echten 172 freien RATMAZE1-Kacheln (Liste wie `test_layout_full`) → alle Kachelmengen (Bilder, Streifen, Paletten-Kachel) paarweise disjunkt und Teilmenge von `free`.
  - `test_layout8_no_room` / `test_layout8_no_strip`: Meldungen `Bild w (256 Farben, 256 × 256) findet keinen Platz; auf 16 Farben stellen oder kleiner machen.` bzw. `Bilder: keine 8 freien Kacheln nebeneinander für die 256-Farben-Palette; Bilder auf 16 Farben stellen.` (SCALECTR-Spalte aus `test_layout_no_piece_names_image`).
  - `test_retarget_mode`: tpage hat Bit 7 bei `mode == 1`, sonst nicht; Bits 5–6 (Halbtransparenz) unverändert.
  - `test_trackdir` (`ImagesTest`): ein Bild mit `"farben": 256` baut; ohne neue Felder sind die Bytes der vorhandenen Teil-10-Tests unverändert (vorhandene Tests bleiben grün).
- [ ] **Step 2:** Tests laufen lassen → Expected: FAIL/ERROR (fehlende Felder/Argumente).
- [ ] **Step 3:** Umsetzen in `images.py`: `prepare` liest Stufe (Fehlertexte oben); `_tiles_of` mit `bits`; `layout` nach Reihenfolge und Regeln der Global Constraints, Ankerreihenfolge `free`; Streifenanfang = erste Kachel in `free`-Reihenfolge, die mit den 7 rechts folgenden (gleiche Zeile) in `left` liegt; vorhandene Meldungen für 4 Bit unverändert; `retarget` mit `mode`. Gelten Einschränkungen aus Task 1, hier einbauen und im Ledger vermerken.
- [ ] **Step 4:** `python3 -m unittest discover -s tools/mmtrack/tests` → Expected: OK.
- [ ] **Step 5:** Echte Disc: `$SP/t10/bl` (Teil 10) bauen und packen → bytegleich zum Teil-10-Build (`cmp` gegen eine vor Task 2 gebaute Kopie `$SP/t11/bl_t10.gt`; diese Kopie vor Task 2 anlegen).
- [ ] **Step 6:** `git add tools/mmtrack && git commit -m "images: colour level per image, 8-bit placement and 256-colour palettes"`

### Task 4: Blender

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py`, `tools/blender/mmtrack_blender/ops.py`
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

**Interfaces:**
- Consumes: `track.json`-Felder aus Task 3.
- Produces: `convert.IMAGE_LEVELS = ("16", "16R", "256")`; `convert.image_level(entry: dict) -> str` (`farben == 256` → `"256"`, sonst `raster is True` → `"16R"`, sonst `"16"`); `from_meshes(..., images={name: (w, h, level)})`; `bpy.types.Material.mm_farben` (EnumProperty, Einträge `16` „16 Farben“, `16R` „16 Farben gerastert“, `256` „256 Farben“, Vorgabe `16`).

- [ ] **Step 1: Tests schreiben** (`test_convert.py`, Klasse `ImageLevelTest`): `image_level` für die drei Fälle und für `{"farben": 256, "raster": True}` → `"256"`; `from_meshes` mit Stufe `"16"` → Eintrag ohne `farben`/`raster`, `"16R"` → `"raster": True`, `"256"` → `"farben": 256`; vorhandene `ImagesTest` auf `(w, h, "16")` umstellen. Smoke (`image_smoke`): Material `mm_bild_holz` auf `256` stellen → exportiertes `track.json` hat `"farben": 256`, Build OK; Material löschen, wieder importieren → `mm_farben == "256"`; Material behalten, `track.json` von Hand auf `raster` ändern, importieren → `"16R"` (Review Focus 5).
- [ ] **Step 2:** `python3 -m unittest discover -s tools/blender/tests` und `timeout 180 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py` → Expected: FAIL.
- [ ] **Step 3:** Umsetzen: Eigenschaft in `ops.register()` anlegen, in `unregister()` entfernen; Panel zeigt `col.prop(mat, "mm_farben", text="Farben")`, wenn das aktive Objekt ein `mm_bild_`-Material hat; `collect` übergibt `(w, h, mat.mm_farben)`; `_image_material` setzt `mm_farben = convert.image_level(entry)` auch bei schon vorhandenem Material.
- [ ] **Step 4:** Beide Befehle aus Step 2 → Expected: OK bzw. `SMOKE OK`.
- [ ] **Step 5:** `git add tools/blender && git commit -m "blender: colour level per image material"`

### Task 5: Im Spiel prüfen

**Files:**
- Modify: `NOTES.md`

- [ ] **Step 1:** Headless-Blender mit echter Disc (wie Teil 10, `$SP/t10/bl.py` als Vorlage): RATMAZE1, drei Schilder: Foto-ähnliches Bild (Verlauf + Kreise, ≥ 1000 Farben) mit Stufe 256, derselbe Verlauf mit 16R, ein flaches Schild mit 16. Export → Build → Pack `t11.st`. Bauzeit messen. Expected: Build < 30 s.
- [ ] **Step 2:** `t11run.sh st st 2` → Screenshots: 256 glatt, 16R gerastert ohne Stufen, 16 wie Teil 10. VRAM-Abzug bytegleich zum Build.
- [ ] **Step 3:** Zweikampf mit 8 Peers (`np8vs.sh`, wie Teil 10 Task 5) mit `t11.st`: Bild sichtbar, `desync 0`, `core_desync 0`, Kacheln auf Peer 0 und 7 bytegleich.
- [ ] **Step 4:** Aufräumen wie Task 1 Step 4. NOTES.md: Belege, Screenshot-Pfade, Bauzeit.

```bash
git add NOTES.md && git commit -m "notes: part 11 in-game evidence"
```

### Task 6: Doku und Abschluss

**Files:**
- Modify: `docs/strecken-editor.md`, `NOTES.md`

- [ ] **Step 1:** `docs/strecken-editor.md`, Abschnitt „Eigene Bilder (Teil 10)“: Unterabschnitt „Farbstufen (Teil 11)“ mit Tabelle der drei Stufen (Platz, wofür), Blender-Feld „Farben“, `track.json`-Felder, Meldungen; Liste „Noch nicht möglich“: Eintrag „256 Farben“ streichen, „mehrere Paletten je Bild (Block-Paletten)“ ergänzen; Stand auf Teil 11.
- [ ] **Step 2:** Alle drei Testbefehle und `python3 -m tools.mmtrack check "$CUE"` → Expected: OK, OK, `SMOKE OK`, `GT ok 41/41`, `tiles ok 184`.
- [ ] **Step 3:** `.gitignore` und `git status` prüfen (keine Spieldaten), dann `git add docs/strecken-editor.md NOTES.md && git commit -m "docs, notes: part 11"`.
