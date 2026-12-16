# Strecken-Editor Teil 5 (sichtbare Hindernisse, Variante A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Jedes Hindernis aus `blocks` (Teil 4) bekommt beim `build` sichtbare, texturierte
Wände und einen Deckel, die genau zur Kollision passen.

**Architecture:**
- Ein Spike (Task 1) klärt, wie neue Polygone in die Rasterzellen kommen, damit das Spiel sie
  zeichnet, welche Art und Vorlage Originalwände haben, Texeldichte, Helligkeit, Rückseiten,
  Höhe und Grenzen. Danach Halt mit Bericht.
- `insert.add_to_cell` hängt Polygone an die Liste einer Zelle oder legt in einer leeren Zelle
  eine neue Liste an (auf `insert.add_polys` aufbauend).
- `visual.py` erzeugt aus Grundriss, Boden, Höhe und Textur die Flächen (Wandkacheln, Deckel
  aus den konvexen Stücken von Teil 4), Farben aus der Umgebung.
- `blocks.apply` ruft das für sichtbare Hindernisse; das Add-on bekommt Textur-Auswahl,
  Schalter „sichtbar“ und eine Klotz-Vorschau.

**Tech Stack:**
- Python 3 (`tools/mmtrack`, nur Standardbibliothek, `unittest`).
- Blender-Add-on `tools/blender/mmtrack_blender`, gesteuert über den MCP-Server `blender`.
- Spieltests: Hilfsskripte in `.superpowers/tools/` (`dbg.py`, `nav.py`, `run5.sh`,
  `findplayer.py`, `stopgame.sh`, `t7.sh`, `np2vs.sh`, `np8vs.sh`, `np8rest.sh`, `poll.py`,
  `heap.py`, `gdis.py`, `game.bin`). Gast für 2 Peers: `build-release/peerB`.

**Nach dem Spike (Nutzer-OK 2026-12-16), gilt vor allen Texten unten:** `texture`/`mm_texture` heißt
`style`/`mm_style`; Werte: Texturname einer texturierten Originalwand oder `beleuchtet` (Art 4,
ohne Textur). `visual.wall_textures` → `visual.wall_styles(geo) -> dict[str, Template]`,
`nearest_wall_texture` → `nearest_wall_style`; `TILE_WORLD` entfällt, Kachelgröße = Weltgröße
der Vorlage (`Template.size`). Farben kommen aus der Vorlage, `visual.shade` entfällt.
`MAX_VISIBLE_HEIGHT = 3000`. `add_to_cell`: leere Zelle vor der Basis → Liste vor die alte
Basisliste. Index über 0x7FFF → `gt.FormatError` (Test `test_index_limit_raises` in Task 2).

**Spec:** `docs/superpowers/specs/2026-12-16-strecken-editor-teil5-sichtbare-hindernisse-design.md`

## Global Constraints

- Nie Spieldaten, Disc-Images, gebaute `.GT`, Pakete oder Disc-Auszüge committen. Unit-Tests
  sind synthetisch (`tools/mmtrack/tests/synth.py`), Disc-Prüfungen laufen lokal.
- Nur PAL SLES-01921. Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.
- **Originale bleiben bytegleich:** `check` bleibt `GT ok 41/41`; Export → Build ohne `blocks`
  ergibt für alle 41 Strecken die Original-Bytes.
- Deterministisch: gleicher Ordner → bytegleiche `.GT` und bytegleiches Paket.
- Bild und Kollision kommen aus demselben Grundriss (Ring nach `blocks.clean`).
- `visible` fehlt → sichtbar; `visible: false` → Verhalten wie Teil 4 (bytegleich zu Teil 4).
- Angeboten/erlaubt werden nur Texturen, die Originalwände der Strecke benutzen, keine
  halbtransparenten.
- Nicht einhängbar (Sektion ohne Raster, Zelle nicht nutzbar) → Build bricht mit Meldung ab.
- Höhe sichtbarer Hindernisse höchstens `MAX_VISIBLE_HEIGHT` (aus dem Spike), sonst Meldung.
- Die Mittelpunkt-Regel des Rasters: Jede Liste, die in einer Zelle hängt, bleibt nach dem
  Build in derselben Zelle (Zelle aus dem Mittelpunkt aller Ecken). Die Trägerliste aus Teil 4
  hängt weiterhin in keiner Zelle.
- Größengrenze prüft nur `pack` (2 MB / 8 MB). Bildzeit im Spiel unverändert (`perf`).
- Meldungen an den Bauenden auf Deutsch. Unbelegtes nach NOTES.md „Offene Fragen“.
- Spieltests: nach dem Laden sofort Start drücken, keine langen festen Wartezeiten; Bilder nur
  über `screenshot_file` des Debug-Servers.
- Commits enden mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; vorher
  `git status` und `.gitignore` prüfen; Push erst nach OK; nach Task 1 und nach dem Plan
  Statusbericht und auf OK warten.
- Tests: `python3 -m unittest discover -s tools/mmtrack/tests` und
  `python3 -m unittest discover -s tools/blender/tests`.

## Review Focus

1. **Sehr kurze Kanten** (kürzer als eine Kachel, z. B. 3 Einheiten): ergeben eine schmale
   Kachel mit passend gekürzter UV, keine leere oder umgedrehte Fläche. Test in Task 3.
2. **Konkaves L:** Die Wände an der Innenecke zeigen nach außen (weg vom Hindernis), der Deckel
   deckt genau den Grundriss. Test in Task 3.
3. **Viele Hindernisse in einer Zelle** (mehrere kleine Klötze nahe beieinander): alle hängen
   an derselben Liste, Mittelpunkt bleibt in der Zelle oder klare Meldung mit Ort. Test in Task 2/4.
4. **Hindernis direkt an einer Originalwand** (gleiche Kante): baut, keine Doppelung im Index,
   Wände bleiben zuordenbar (`poly_info` zählt neue Flächen nicht als Wand-Grundrisse). Test in Task 4.
5. **Unbekannte oder ungeeignete Textur** (Tippfehler, Decal-Textur, halbtransparent): Meldung
   mit Hindernisnummer und Namen, nichts gebaut. Test in Task 4.

---

### Task 1: Spike – sichtbare Flächen im Spiel (Halt danach)

Forschung, kein Produktionscode. Wegwerf-Skript `spike5.py` im Workspace des Plans baut eine
`.GT` mit einem handgemachten texturierten Klotz in RATMAZE1, Sektion 1 (Boden z = -4194).

**Files:**
- Create (nicht committet): `<workspace>/tools/spike5.py` (Workspace: `sdd-workspace`)
- Modify: `NOTES.md` (neuer Abschnitt „Strecken-Editor Teil 5: Spike“)

**Interfaces:**
- Produces (in NOTES.md, verbindlich für Task 2–6):
  - Einhängeweg: an Zell-Liste anhängen (als neue Gruppe am Listenende vor `FFFF FFFF`) und/oder
    neue Liste in leerer Zelle (wo in der Sektion, welche Felder nachgezogen werden);
  - Polygonart(en) für Wand und Deckel (Erwartung: 12 flach oder 28 Gouraud, Vierecke) mit
    Record-Vorlage: welche Bytes aus einer Originalwand übernommen werden (GPU-Code, Flags,
    Texturseite `tpage`, Palette `clut`, Normale);
  - Drehrichtung (Rückseiten weggelassen ja/nein, welche Eckenfolge zeigt nach außen);
  - Texeldichte der Originalwände (Welteinheiten je Texel in Länge und Höhe) = `TILE_WORLD`;
  - Helligkeitsregel (Farben aus Nachbarwänden: Mittel, nächste Wand, oder fest);
  - `MAX_VISIBLE_HEIGHT`, Grenzen (Polygone je Liste, Primitive je Bild), Bildzeit.

- [ ] **Step 1: Originalwände vermessen (Disc, alle 41 Strecken)**
  - Für alle Polygone der Arten 8/12/24/28 mit zwei Ecken auf Bodenhöhe und zwei darüber
    (senkrechte Wände): Art, GPU-Code, Texturen (`vram.texture_key`), UV-Spanne gegen Weltlänge
    und Höhe (Texeldichte), Farben, Eckenfolge relativ zur Wandseite mit Fahrbahn.
  - Welche Texturen sind Wandtexturen (Häufigkeit je Strecke), welche halbtransparent
    (Semi-Transparenz-Bit im GPU-Code)?
- [ ] **Step 2: Einhängen**
  - Variante A: 1 Klotz (5 Flächen, Textur der Endwand) als neue Gruppe an die Liste der Zelle
    unter dem Klotz anhängen. Prüfen: Mittelpunkt der Liste bleibt in der Zelle?
  - Variante B: derselbe Klotz als neue Liste in einer leeren Zelle (falls auf RATMAZE1 Sektion 1
    eine leere Zelle auf der Fahrbahn liegt; sonst eine andere Strecke).
  - Je Variante packen (`python3 -m tools.mmtrack pack … --id mmtrack.spike5`), Einzelrennen,
    `screenshot_file` vor, neben und hinter dem Klotz. Bildzeit (`perf`) gegen Lauf ohne Mod.
- [ ] **Step 3: Rand, Tiefe, Höhe, Grenzen**
  - Klotz über eine Zellgrenze (2048) legen: verschwindet er beim Fahren teilweise?
  - Figur fährt dicht vorbei und dahinter: Flackern, Durchscheinen?
  - Klotz mit Höhe 754, 1500 und 3000: gezeichnet und nicht abgeschnitten? → `MAX_VISIBLE_HEIGHT`.
  - Viele Flächen (100, 500, 2000 Kacheln an einer Liste): fehlen Originalpolygone, Absturz,
    Bildzeit? → Grenze für Polygone je Liste/Sektion.
  - Rückseiten: Klotz mit umgekehrter Eckenfolge → sichtbar oder nicht.
- [ ] **Step 4: NOTES.md „Strecken-Editor Teil 5: Spike“** mit allen Zahlen aus Interfaces,
  Commit `notes: track editor part 5 spike results`.
- [ ] **Step 5: Halt.** Statusbericht an den Nutzer; Planänderungen (z. B. nur ein
  Einhängeweg, Rückfall ohne Textur) vorschlagen und auf OK warten, dann Plan anpassen.

### Task 2: Polygone in eine Rasterzelle hängen

**Files:**
- Modify: `tools/mmtrack/insert.py`
- Test: `tools/mmtrack/tests/test_insert.py`

**Interfaces:**
- Consumes: `insert.add_polys(payload, section, polys) -> (bytes, offsets)`, `spatial.sections`,
  `spatial.build`, `gt.Geometry`.
- Produces: `insert.add_to_cell(payload, section, polys: list[gt.Poly]) -> (bytes, offsets)`:
  Zelle aus dem Mittelpunkt der Ecken von `polys` (Welt→lokal, /2048, geklemmt); belegt → an
  deren Liste anhängen (Einhängeweg laut Spike), leer → neue Liste und Zelleintrag. Danach muss
  jede Liste in ihrer Zelle bleiben, sonst `gt.FormatError` mit Zelle und Grund. Polygon- und
  Baumindizes hinter der Einfügestelle werden wie in `add_polys` nachgezogen.

- [ ] **Step 1: Tests schreiben** (`synth.section` mit Raster 2×1, eine Liste in Zelle 0):
  - `test_append_to_occupied_cell`: Poly mit Mittelpunkt in Zelle 0 → Liste von Zelle 0 hat
    eine Gruppe mehr, `spatial.build(gt.Geometry(new))` ergibt dieselbe Zelltabelle wie `new`.
  - `test_new_list_in_empty_cell`: Mittelpunkt in Zelle 1 → Zelle 1 zeigt auf neue Liste mit
    genau diesen Polygonen; Zelle 0 unverändert.
  - `test_center_leaves_cell_raises`: Anhängen, das den Listenmittelpunkt in Zelle 1 schiebt,
    während Zelle 1 belegt ist → `gt.FormatError`, Meldung enthält „Zelle“.
  - `test_tree_indices_follow`: Quader mit Baum auf ein Polygon hinter der Einfügestelle →
    `objects.read(new)[k].refs` zeigt weiter auf dasselbe Polygon (gleiche Bytes).
  - `test_no_grid_raises`: Sektion mit nx = 0 → `gt.FormatError`.
- [ ] **Step 2:** Tests laufen lassen. Expected: FAIL (`add_to_cell` fehlt).
- [ ] **Step 3:** `add_to_cell` umsetzen (Einhängeweg und nachzuziehende Felder aus NOTES „Teil 5: Spike“).
- [ ] **Step 4:** Alle mmtrack-Tests. Expected: OK.
- [ ] **Step 5: Disc-Lauf (lokal):** In jeder gerasterten Sektion aller 41 Strecken ein Quadrat
  100 × 100 in die Zelle der ersten Liste hängen; `gt.read`/`write` bytegleich zum Ergebnis,
  `spatial.build` gleich, keine Ausnahme außer gemeldeten Zell-Wechseln (Anzahl in den Ledger).
- [ ] **Step 6: Commit** `mmtrack: attach polygons to a grid cell`.

### Task 3: Sichtbare Flächen aus dem Grundriss

**Files:**
- Create: `tools/mmtrack/visual.py`
- Test: `tools/mmtrack/tests/test_visual.py`

**Interfaces:**
- Consumes: `blocks.clean`, `blocks.decompose`, Record-Vorlage und `TILE_WORLD` aus dem Spike,
  `gt.Poly`, `vram.texture_key`.
- Produces:
  - `visual.wall_textures(geo: gt.Geometry) -> dict[str, Template]`: Name (wie `textures` in
    track.json, `trackdir._key_name`) → Vorlage (Art, Record-Bytes einer Originalwand mit dieser
    Textur, UV-Rechteck), nur nicht halbtransparente Wandtexturen; Reihenfolge deterministisch.
  - `visual.nearest_wall_texture(geo, ring) -> str | None`: Textur der Originalwand mit dem
    kleinsten Abstand zum Grundriss-Mittelpunkt (Gleichstand: kleinerer Name).
  - `visual.shade(geo, ring) -> tuple[int, int, int]`: Farbe nach der Spike-Regel.
  - `visual.faces(ring, floor_z, height, tmpl, rgb) -> list[gt.Poly]`: je Kante Kacheln der
    Breite `TILE_WORLD[0]` und Höhe `TILE_WORLD[1]` (Rest als schmalere Kachel, UV anteilig),
    Außenseite nach außen; Deckel aus `blocks.decompose(ring)` (Vierecke, Dreiecke falls nötig)
    auf `floor_z - height`, nach oben zeigend. Normale wie Spike.

- [ ] **Step 1: Tests schreiben**
  - `test_square_faces`: Quadrat 1000 × 1000, Höhe 754 → Anzahl Wandkacheln =
    `4 * ceil(1000 / TILE_WORLD[0]) * ceil(754 / TILE_WORLD[1])` plus Deckel 1; alle Ecken
    z ∈ {floor_z, floor_z - 754} bzw. Zwischenstufen der Kacheln.
  - `test_short_edge_tile` (Review Focus 1): Kante 3 lang → eine Kachel, UV-Breite ≥ 1 und
    ≤ `ceil(3 / TILE_WORLD[0] * Texturbreite)`, keine Fläche mit Fläche 0.
  - `test_walls_face_outward` (Review Focus 2): L-Grundriss → für jede Wandkachel zeigt die
    Normale (aus der Eckenfolge nach Spike-Regel) vom Grundriss weg (Punkt Normale·10 vor der
    Kachelmitte liegt außerhalb des Rings).
  - `test_cap_covers_footprint`: Summe der Deckelflächen = Fläche des Rings.
  - `test_deterministic`: zweimal gleich → gleiche `raw`-Bytes.
  - `test_wall_textures_excludes_semitransparent` und `test_nearest_wall_texture` auf
    synthetischer Geometrie mit zwei Wänden.
- [ ] **Step 2:** Tests laufen lassen. Expected: FAIL (Modul fehlt).
- [ ] **Step 3:** `visual.py` umsetzen.
- [ ] **Step 4:** mmtrack-Tests. Expected: OK.
- [ ] **Step 5: Commit** `mmtrack: visible faces for obstacles`.

### Task 4: Build – sichtbare Hindernisse

**Files:**
- Modify: `tools/mmtrack/blocks.py`, `tools/mmtrack/trackdir.py`
- Test: `tools/mmtrack/tests/test_blocks.py`, `tools/mmtrack/tests/test_trackdir.py`

**Interfaces:**
- Consumes: Task 2 `add_to_cell`, Task 3 `visual.*`.
- Produces: `blocks.apply(payload, blocks, errors)` (Signatur unverändert) liest je Block
  zusätzlich `visible` (bool, Standard `true`) und `texture` (str, optional). Sichtbar: nach
  dem Quader (Teil 4) `visual.faces` und `add_to_cell`. Konstante `MAX_VISIBLE_HEIGHT` in
  `blocks.py`. `trackdir.poly_info` zählt die neuen Flächen nicht als Wände.

- [ ] **Step 1: Tests schreiben**
  - `test_visible_default`: Block ohne `visible` → Zell-Liste hat neue Flächen;
    `spatial.build(gt.Geometry(new))` = Zelltabelle von `new`.
  - `test_invisible_like_part4`: `visible: false` → Zelltabelle und alle Zell-Listen
    bytegleich zum Original, nur Trägerliste und Quader neu (wie Teil 4). Die vorhandenen
    Teil-4-Tests in `test_blocks.py`/`test_trackdir.py`, die Bytes oder Listen zählen, bekommen
    `visible: false` (Ruling im Ledger), damit sie Teil 4 weiter prüfen.
  - `test_unknown_texture` (Review Focus 5): `texture: "ffff_ffff"` → Fehler
    „Hindernis 1: Textur ffff_ffff …“, Payload unverändert.
  - `test_too_high_visible`: `height: MAX_VISIBLE_HEIGHT + 1` → Meldung mit Grenze;
    unsichtbar mit derselben Höhe baut.
  - `test_visible_not_bool`: `visible: "ja"` → Meldung.
  - `test_two_blocks_one_cell` (Review Focus 3): zwei kleine Klötze nebeneinander → beide an
    derselben Liste, Index stimmt.
  - `test_next_to_original_wall` (Review Focus 4): Klotz an der Kante einer Originalwand →
    baut; `poly_info(...)["walls"]` unverändert gegenüber dem Original plus Trägerpolygone.
  - Build-Test in `test_trackdir.py`: Ordner mit sichtbarem Block zweimal gebaut → bytegleich.
- [ ] **Step 2:** Tests laufen lassen. Expected: FAIL.
- [ ] **Step 3:** Umsetzen.
- [ ] **Step 4:** mmtrack-Tests OK; Disc: `check` 41/41, Export/Build ohne `blocks` 41/41
  bytegleich; RATMAZE1 mit sichtbarem Klotz zweimal bytegleich, `pack` ok.
- [ ] **Step 5: Commit** `mmtrack: build visible obstacles`.

### Task 5: Blender – Textur, Sichtbarkeit, Vorschau

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py`, `tools/blender/mmtrack_blender/ops.py`
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

**Interfaces:**
- Consumes: track.json `blocks[i].texture/visible`, `textures`, Materialien `mm_tex_…` (Teil 2).
- Produces: Objekt-Eigenschaften `mm_texture` (str, Name aus `textures`) und `mm_visible`
  (0/1, Standard 1); `convert.blocks_from_meshes` gibt `texture`/`visible: false` nur aus, wenn
  gesetzt; Import zeigt sichtbare Hindernisse als Klotz (Grundriss extrudiert auf `height`,
  Material `mm_tex_<name>`), unsichtbare als flache Fläche. Das Extrudieren ist nur Vorschau:
  Export liest weiter nur die Grundfläche (Teil-4-Regel: waagrechte Flächen, Doppelte entfallen).
- [ ] **Step 1: Tests:** `test_block_texture_roundtrip`, `test_invisible_roundtrip`,
  `test_preview_solid_exports_footprint` (extrudierter Klotz → genau ein Block).
- [ ] **Step 2:** FAIL. **Step 3:** umsetzen; Panel: Auswahl der Textur (Liste aus
  `textures`, nur Wandtexturen laut `track.json`-Feld oder alle mit Hinweis), Schalter sichtbar.
- [ ] **Step 4:** Blender-Tests OK; `blender_smoke.py` um sichtbaren Block erweitern, SMOKE OK;
  über MCP: RATMAZE1 importieren, Klotz zeichnen, Textur wählen, `look`, Mod bauen.
- [ ] **Step 5: Commit** `blender: texture and visibility for obstacles`.

### Task 6: Belege im Spiel

**Files:** Modify: `NOTES.md`

- [ ] **Step 1:** RATMAZE1-Ordner mit drei sichtbaren Hindernissen (Querwand, Schräge, L wie
  Teil 4, verschiedene Texturen), zweimal `pack`: bytegleich (sha256 in NOTES).
- [ ] **Step 2:** Einzelrennen: Bilder von vorn, seitlich, beim Vorbeifahren und dahinter;
  Figur hält an der sichtbaren Wand (Position = Wandflucht ± 30); Bildzeit gegen ohne Mod.
- [ ] **Step 3:** Netplay 2 Peers (Zweikampf): beide halten, `desync 0`, `core_desync 0`.
- [ ] **Step 4:** Netplay 8 Peers (`np8vs.sh`): Tail sinkt genau um den Datenblock-Zuwachs,
  `desync 0`.
- [ ] **Step 5:** NOTES „Strecken-Editor Teil 5: Belege“, Commit `notes: part 5 in-game evidence`.

### Task 7: Anleitung und Abschluss

**Files:** Modify: `docs/strecken-editor.md`, `NOTES.md`

- [ ] **Step 1:** Abschnitt „Hindernisse sichtbar machen“: Standard sichtbar, Textur wählen,
  `visible: false`, Höhengrenze, Meldungen und Abhilfe; Teil-4-Abschnitt anpassen („unsichtbar“
  → Standard sichtbar).
- [ ] **Step 2:** Alle Tests grün; `check` 41/41, Export/Build 41/41; NOTES: Stand, nächster
  Schritt (Variante B: frei modellierte Geometrie), offene Fragen.
- [ ] **Step 3:** Commit `docs: track editor part 5 guide, notes`. Statusbericht, auf OK warten.
