# Strecken-Editor Teil 6: farbige Hindernisse – Implementierungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sichtbare Hindernisse bekommen den Wandstil `farbe:RRGGBB`: deckende Art-20-Flächen in frei gewählter Farbe, Seiten schattiert.

**Architecture:** `visual.py` sucht je Strecke eine deckende Art-20-Vorlage, baut die Flächen wie in Teil 5 (Kacheln, Deckel-Fächer) und färbt sie ganzzahlig schattiert. `blocks.apply` erkennt den neuen Stil und nimmt ihn als Standard, wenn die Strecke keinen Originalwand-Stil hat. Blender bekommt „Farbe“ im Stil-Menü.

**Tech Stack:** Python 3 (Standardbibliothek), Blender-Add-on (bpy), unittest.

**Spec:** `docs/superpowers/specs/2026-12-19-strecken-editor-teil6-farbige-hindernisse-design.md`

## Global Constraints

- Stilwert: `farbe:` + genau 6 Hex-Ziffern, Groß-/Kleinschreibung egal; gespeichert/verglichen klein.
- Vorlage: Art 20, Byte 43 (GPU-Code des ersten Farbworts) == `0x38`; erst senkrechte (visual._vertical), sonst irgendeine, jeweils erste in Listen-/Gruppenreihenfolge.
- Vierte Eckfarbe: raw[6:8] = (r, g), raw[14:16] = (b, 0). Farbwörter raw[40:43], raw[44:47], raw[48:51]; Code-Bytes 43/47/51 bleiben aus der Vorlage.
- Kachelgröße farbig: (1024, 1024); `uv` None.
- Schattierung: Deckel f = 256; Wand `light = (3*nx + 4*ny) // 5`, `f = 140 + (90 * (light + 4096)) // 8192`; Kanal `c * f // 256`.
- Standardfarbe ohne Originalwand-Stil: `farbe:a0a0a0`.
- Meldungen deutsch. Keine Änderungen an `psxrecomp/`, `recomp-ui/`. Keine Spieldaten committen.
- Tests: `python3 -m unittest discover -s tools/mmtrack/tests`, `python3 -m unittest discover -s tools/blender/tests`, `timeout 180 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py`.

## Review Focus

1. `farbe:` mit falscher Länge/Nicht-Hex (`farbe:12345`, `farbe:gg0000`, `farbe:`) → klare Meldung, kein Absturz.
2. Strecke ohne Art-20-Vorlage und mit `farbe:` → Meldung statt Absturz; ohne Stil und ohne jede Vorlage → bisherige Teil-5-Meldung.
3. Mehrere farbige Klötze plus texturierte in einer Sektion → Build bytegleich, Zellenregel hält.
4. Blender: Farbwahl → Export schreibt `farbe:rrggbb`; Import eines Ordners mit `farbe:` zeigt Vorschaufarbe.
5. Großer Klotz (Höhe 3000, lange Kante) → Kacheln ≤ 1024, keine Fläche größer.

---

### Task 1: Farbstil in `visual.py`

**Files:**
- Modify: `tools/mmtrack/visual.py`, `tools/mmtrack/tests/synth.py`
- Test: `tools/mmtrack/tests/test_visual.py`

**Interfaces:**
- Produces: `visual.COLOR = "farbe:"`, `visual.DEFAULT_COLOR = "farbe:a0a0a0"`,
  `visual.parse_color(style: str) -> tuple | None` (None wenn kein `farbe:`-Stil; ValueError mit deutscher Meldung bei falschem Wert),
  `visual.color_template(geo) -> Template | None`,
  `visual.shade(normal) -> int`,
  `visual.faces(ring, floor_z, height, tmpl, rgb=None) -> [gt.Poly]` (rgb gesetzt: jede Fläche gefärbt).
- `synth.section` akzeptiert in `cells` neben rohen Records auch `(kind, raw)`-Tupel (nötig, weil Art 12 und 20 beide 52 Bytes haben).

- [ ] Step 1: Tests schreiben: `ColorTest` mit
  - `test_parse_color`: `"farbe:C05030"` → (0xc0, 0x50, 0x30); `"beleuchtet"` → None; `"farbe:12345"`, `"farbe:gg0000"`, `"farbe:"` → ValueError.
  - `test_color_template_prefers_vertical`: Geometrie mit flachem und senkrechtem deckenden Art-20 und einem halbtransparenten (0x3A) senkrechten → Vorlage ist das senkrechte 0x38, size (1024, 1024), uv None; ohne Art 20 → None.
  - `test_shade`: (0,0,-4096) → 256; (0,4096,0) → 140 + 90*(3277+4096)//8192; (0,-4096,0) → 140 + 90*(−3277+4096)//8192 (ganzzahlig, Python-`//`).
  - `test_colored_faces`: `faces(SQUARE, FLOOR, 754, tmpl, (200,100,50))` → alle Art 20; Deckel-Farben überall (200,100,50) inkl. raw[6:8] == bytes((200,100)), raw[14:16] == bytes((50,0)); Wandfarbe = c*shade//256; Code-Bytes 43/47/51 wie Vorlage; alle Kacheln ≤ 1024 lang und hoch.
  - `test_colored_deterministic`: zweimal gleiche raw-Bytes.
- [ ] Step 2: Tests laufen lassen → FAIL (fehlende Namen).
- [ ] Step 3: Implementieren; `synth.section` um `(kind, raw)` erweitern (eine Art je Liste wie bisher).
- [ ] Step 4: `python3 -m unittest discover -s tools/mmtrack/tests` → alles OK.
- [ ] Step 5: Commit `mmtrack: coloured wall style (kind 20)`.

### Task 2: `blocks.apply` und `poly_info`

**Files:**
- Modify: `tools/mmtrack/blocks.py`, `tools/mmtrack/trackdir.py`
- Test: `tools/mmtrack/tests/test_blocks.py`, `tools/mmtrack/tests/test_trackdir.py`

**Interfaces:**
- Consumes: Task 1.
- Produces: `poly_info(...)["color"] -> bool` (Strecke hat Farbvorlage).

- [ ] Step 1: Tests (`ColorBlockTest`, Sektion aus `vsec`-Muster plus deckendes senkrechtes Art-20):
  - `test_color_style_adds_kind20_in_cell`: `style "farbe:c05030"` → letzte Gruppe der Zelle Art 20, Deckel-Farbe (0xc0,0x50,0x30), `cells_ok`.
  - `test_bad_color_message`: `"farbe:xyz"` → Fehler enthält „farbe:“ und „RRGGBB“.
  - `test_color_without_template`: Sektion ohne Art 20 → Fehler „keine Vorlage für farbige Wände“.
  - `test_default_grey_without_wall_style`: nur Art-20-Vorlage, kein Originalwand-Stil, Klotz ohne style → Art 20 grau (Deckel a0a0a0), keine Fehler.
  - `test_no_template_at_all_keeps_part5_message`: weder Wandstil noch Art 20 → bisherige Meldung.
  - `test_color_build_twice_identical`: zweimal bytegleich.
  - trackdir: `test_poly_info_color_flag`.
- [ ] Step 2: FAIL prüfen.
- [ ] Step 3: Implementieren: Stil-Auswahl in `apply` (Farbe zuerst prüfen; Vorlage einmal aus `orig`), Meldungen:
  - falsch: „%s: Stil %r: Farbe als farbe:RRGGBB angeben (6 Hex-Ziffern).“
  - ohne Vorlage: „%s: Die Strecke hat keine Vorlage für farbige Wände; anderen Stil wählen oder visible: false setzen.“
- [ ] Step 4: Suite OK.
- [ ] Step 5: Commit `mmtrack: coloured obstacles in builds`.

### Task 3: Blender

**Files:**
- Modify: `tools/blender/mmtrack_blender/ops.py`, `tools/blender/mmtrack_blender/convert.py` (nur Doku/Prüfung falls nötig)
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

- [ ] Step 1: Tests: convert reicht `mm_style "farbe:c05030"` als `style` durch (`test_color_style_passthrough`); Smoke: Farbe setzen → Export enthält `farbe:` und Material `mm_farbe_c05030` existiert.
- [ ] Step 2: FAIL prüfen.
- [ ] Step 3: Implementieren: Import speichert `mm_styles` und `mm_color_ok`; Stil-Menü bekommt `("FARBE", "Farbe …", …)` wenn `mm_color_ok`; Operator `MMTRACK_OT_set_color` (FloatVectorProperty COLOR_GAMMA, Dialog) setzt `mm_style = "farbe:%02x%02x%02x"`; `_block_look` färbt Material `mm_farbe_rrggbb`.
- [ ] Step 4: Blender-Tests + Smoke OK.
- [ ] Step 5: Commit `blender: colour style for obstacles`.

### Task 4: Belege, Doku, Notizen

- [ ] Step 1: Disc-Durchlauf: je Strecke ein farbiger 400er-Klotz auf der ersten Bodenebene → bauen, wieder einlesen; Zählung ok/Meldung/kein Boden, kein Absturz.
- [ ] Step 2: RATMAZE1 im Spiel: farbiger Klotz vor dem Start, Screenshot deckend; Halt-Position wie unsichtbar; Netplay 2 und 8 Peers desync 0.
- [ ] Step 3: `docs/strecken-editor.md`: Abschnitt „Farbige Hindernisse (Teil 6)“, Einleitung aktualisieren (nicht mehr „Stand Teil 2“). NOTES.md: Status Teil 6, Belege, Teil 5 als gemergt.
- [ ] Step 4: Commit `docs, notes: part 6`.
