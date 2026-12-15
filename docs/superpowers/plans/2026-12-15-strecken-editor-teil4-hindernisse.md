# Strecken-Editor Teil 4 (neue Wände und Hindernisse) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In Blender gezeichnete Grundrisse werden beim `build` zu Wänden/Hindernissen, die die
Spielfiguren aufhalten (Einzelspiel, Vs, Netplay). Der Grundriss bleibt im Spiel unsichtbar.

**Architecture:**
- Jeder Grundriss wird in möglichst wenige konvexe Stücke beliebiger Eckenzahl zerlegt (`blocks.py`).
- Jedes Stück bekommt (geändert nach dem Spike, Nutzer-OK 2026-12-15):
  - unsichtbare Träger-Polygone (Fächer aus Art 4 = Viereck und Art 0 = Dreieck), die seine
    Randkanten tragen;
  - ein Quader-Objekt (Typ 1) mit einer Kette über alle Randkanten (belegt: Achteck über 3 Vierecke).
- Der Build begrenzt die Überlappung der Vorfilter auf 16 je Punkt (Spiel wertet höchstens 34 Treffer).
- Eine allgemeine Einfüge-Funktion (`insert.py`) legt Polygone in eine Sektion und zieht alle
  Offsets nach. `objects.add_box` hängt Quader an.
- `trackdir.build` ruft das für `blocks` aus `track.json` auf. Das Add-on schreibt `blocks` aus
  Objekten mit `mm_block`.
- Ein Spike (Task 1) klärt vorher die offenen Formatfragen. Danach kommt ein Halt mit Bericht an
  den Nutzer.

**Tech Stack:**
- Python 3 (`tools/mmtrack`, nur Standardbibliothek, `unittest`).
- Blender-Add-on `tools/blender/mmtrack_blender`, gesteuert über den MCP-Server `blender`
  (MCP for Blender). Ohne MCP: `blender -b --python`.
- Spieltests:
  - Debug-Server und Hilfsskripte aus `.superpowers/sdd/2026-12-14-strecken-editor-teil2/tools/`
    (`dbg.py`, `nav.py`, `run5.sh`, `drive.py`, `findplayer.py`, `stopgame.sh`, `gdis.py`, `game.bin`);
  - `quick8.sh` aus `.superpowers/sdd/2026-12-15-strecken-editor-teil3a/tools/`.

**Spec:** `docs/superpowers/specs/2026-12-15-strecken-editor-teil4-hindernisse-design.md`

## Global Constraints

- Nie Spieldaten, Disc-Images, gebaute `.GT`, Pakete oder Disc-Auszüge committen. Unit-Tests
  sind synthetisch (`tools/mmtrack/tests/synth.py`), Disc-Prüfungen laufen lokal.
- Nur PAL SLES-01921.
- Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.
- **Originale bleiben bytegleich:**
  - `python3 -m tools.mmtrack check <cue>` bleibt `GT ok 41/41`;
  - Export → Build ohne `blocks` ergibt für alle 41 Strecken die Original-Bytes.
- Deterministisch: gleicher Ordner → bytegleiche `.GT` und bytegleiches Paket.
- Das Grundriss-Polygon ist im Spiel **unsichtbar** (Nutzer, 2026-12-15). Ohne sauberen Weg
  dorthin: Halt und Bericht.
- Eine Sektion je Hindernis. Der Grundriss muss ganz auf genau einer Bodenebene liegen, sonst
  Fehler mit Sektionsnummer.
- Die Mittelpunkt-Regel des Rasters bleibt gültig: `spatial.build` muss die Zelltabelle der
  gebauten Datei weiter exakt nachbauen.
- Die Größengrenze prüft nur `pack` (2 MB / 8 MB, Teil 3a/3b). `build` darf größer werden.
- Meldungen an den Bauenden auf Deutsch. Unbelegtes kommt nach NOTES.md „Offene Fragen“.
- KI: prüft keine Wände (belegt). Kein Code dafür, nur ein Hinweis in der Anleitung.
- Spieltests: nach dem Laden sofort Start drücken, keine langen festen Wartezeiten.
- Commits:
  - enden mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`;
  - vorher `git status` und `.gitignore` prüfen;
  - Push erst nach OK;
  - nach Task 1 und nach dem Plan Statusbericht und auf OK warten.
- Tests: `python3 -m unittest discover -s tools/mmtrack/tests -t tools` und
  `python3 -m unittest discover -s tools/blender/tests -t tools`.

## Review Focus

1. **Grundriss in Blender andersherum gedreht** (Fläche gespiegelt, Normale nach unten).
   Erwartung: blockt trotzdem; die Drehrichtung wird angeglichen. Test in Task 4.
2. **Doppelte oder kollineare Punkte** (Blender-Doppelpunkte, Punkt mitten auf einer Kante).
   Erwartung: werden entfernt. Bleiben weniger als 3 Ecken, folgt eine Meldung. Test in Task 4.
3. **Grundriss ragt über die Bodenebene oder liegt zwischen zwei Sektionen.** Erwartung:
   Meldung mit Hindernisnummer und Sektion(en), keine Datei. Test in Task 5.
4. **Hindernis überlappt eine Originalwand oder ein anderes Hindernis.** Erwartung: baut, beide
   blocken. Test in Task 5 (Build ok); im Spiel in Task 7.
5. **Sehr viele Ecken** (z. B. Kreis mit 64 Punkten). Erwartung: ein Stück, ein Quader. Dichte
   Haufen kleiner Hindernisse über der Überlappungsgrenze: Meldung mit Ort. Test in Task 4/5.

---

### Task 1: Spike – Formatfragen klären (Halt danach) – erledigt, Ergebnisse NOTES „Teil 4: Spike“

Forschung, kein Produktionscode. Ein Wegwerf-Skript unter
`.superpowers/sdd/2026-12-15-strecken-editor-teil4/tools/spike.py` baut eine `.GT` mit einem
handgemachten Hindernis in RATMAZE1, Sektion 1 (Bodenebene z = -4194, Endwand Quader 4
bei x 15122–15286 als Vergleich).

**Files:**
- Create (nicht committet): `.superpowers/sdd/2026-12-15-strecken-editor-teil4/tools/spike.py`
- Modify: `NOTES.md` (neuer Abschnitt „Strecken-Editor Teil 4: Spike“)

**Interfaces:**
- Produces (in NOTES.md, verbindlich für Task 2–5):
  - Einfügeweg A oder B (siehe Step 2) mit der Liste aller Felder, die nachgezogen werden;
  - `BOX_HEAD` (die Kopf-Bytes eines Vorlagen-Quaders außer Rechteck und Baum-Offset);
  - Dreiecks-Flags (oder „nur Vierecke“);
  - Drehrichtung der Vorlagen-Grundrisse;
  - Objektgrenze je Sektion (`MAX_OBJECTS`);
  - Standardhöhe (`DEFAULT_HEIGHT`);
  - Rechteck-Felder der Bodenebene.

- [ ] **Step 1: Vorlagen vermessen (Disc, alle 41 Strecken)**
  - Über alle 368 Quader mit 4er-Vorlage:
    - welche Kopf-Bytes (`+0x00..+0x43` ohne Rechteck `+0/+8` und `+0x3C/+0x40`) gleich sind;
    - Art und Normale ihres Grundrisses;
    - `surface_flags`;
    - Vorzeichen von `objects._cross_signs` (Drehrichtung);
    - z-Spanne des Rechtecks relativ zur Bodenebene der Sektion (Median = `DEFAULT_HEIGHT`).
  - Bodenebene Typ 3: welche Felder Ursprung, Breite, Tiefe und Matrix tragen (NOTES:
    Ursprung, Breite 10485, Tiefe 5242, Matrix, Verschiebung).
  - Gibt es 3-Knoten-Bäume auf Art-0-Polygonen? Wenn ja: ihre Flags.
  - Ergebnis: Zahlen in NOTES.md.

- [ ] **Step 2: Sektionskopf-Felder bestimmen**
  - Für alle Sektionen aller 41 Strecken die u32 im Kopf `+0x00..+0xCB` ausgeben, die als
    Offset in die Sektion passen.
  - Zuordnen: was liegt dahinter (Zelltabelle, Listen, Objekttabelle `+0xAC`, zweites Raster
    `+0xB8`, anderes)?
  - Prüfen, ob andere Chunks auf Offsets in Chunk 0 zeigen: Werte in Chunk 1, 10, 12, 15, 19
    gegen Listen- und Objektanfänge abgleichen.
  - Zwei Einfügewege prüfen:
    - **A** – eine neue Liste ohne Rasterzelle, direkt hinter der letzten Liste der Sektion.
      Der Baum erreicht sie über `poly × 4` ab der Basis.
    - **B** – Polygone an die Liste der Zelle anhängen, in der der Grundriss liegt.
  - A ist bevorzugt: Es gibt keinen Konflikt mit der Mittelpunkt-Regel, und unsichtbar wird
    das Polygon ohnehin nicht über das Raster gezeichnet.

- [ ] **Step 3: Spike-Datei bauen und im Spiel testen**
  - `spike.py` baut:
    - einen Querbalken Art 4 über die Gerade vor der Endwand (Rechteck 1000 × 200, Weg A);
    - ein Dreieck Art 0 daneben;
    - Quader-Köpfe aus `BOX_HEAD`.
  - Packen mit `python3 -m tools.mmtrack pack <cue> RATMAZE1 <datei> --out build-release/mods/installed --id mmtrack.spike4`.
  - Einzelrennen Mice N Easy, Gas geradeaus (`drive.py`):
    - Die Figur stoppt am Balken: x-Wert aus `findplayer.py`, mit Screenshot.
    - Der Balken ist **nicht sichtbar**: Screenshot an der Stelle, Vergleich mit Lauf ohne Mod.
    - Dreieck: schräg anfahren, Stopp bzw. Gleiten.
  - Geht A nicht (Absturz, kein Stopp): B probieren und die Ursache in NOTES.md festhalten.

- [ ] **Step 4: Objektzahl und Speicher**
  - 50 und 200 Quader in Sektion 1 (Gitter aus kleinen Säulen):
    - Bildrate per `mod_counters` / Frame-Zeit;
    - Heap-Tail im Rennen mit `quick8.sh`.
  - Annahme prüfen: Es wächst nur der Datenblock, und genau um dessen Zuwachs.
  - Der Lader liest `+0x9E` als u16. Suchen, ob Code eine kleinere Grenze setzt (`gdis.py`
    über `0x8008746C`, Lader `0x8002740C`).
  - `MAX_OBJECTS` festlegen: die getestete Zahl, die flüssig läuft.

- [ ] **Step 5: NOTES.md schreiben, committen, Halt**
  - Abschnitt „Strecken-Editor Teil 4: Spike“ mit allen Produces-Werten und Belegen.
  - Commit `notes: track editor part 4 spike results`.
  - **Statusbericht an den Nutzer und auf OK warten.**
  - Weicht ein Ergebnis von den Annahmen in Task 2–5 ab (Weg B, keine Dreiecke, sichtbar), die
    betroffenen Tasks vor dem Weitermachen im Plan anpassen und dem Nutzer zeigen.

### Task 2: Polygone in eine Sektion einfügen (`insert.py`)

**Files:**
- Create: `tools/mmtrack/insert.py`
- Modify: `tools/mmtrack/tests/synth.py` (falls `section()` ein zweites Raster `+0xB8` braucht)
- Test: `tools/mmtrack/tests/test_insert.py`

**Interfaces:**
- Consumes: `spatial.sections`, `gt.Geometry`, `objects.read`, Feldliste aus Task 1.
- Produces: `insert.add_polys(payload: bytes, section: int, polys: list[gt.Poly]) -> tuple[bytes, list[int]]`
  – neuer Chunk-0-Payload und die Payload-Offsets der eingefügten Records.
  - Weg A: eine neue Liste (eine Gruppe je Art, Ende `FFFF FFFF`) direkt hinter der letzten
    Liste der Sektion.
  - Einfügestelle: direkt vor der Objekttabelle (`+0xAC`), belegt in Task 1.
  - Nachgezogen werden:
    - Sektionsgröße `+0x00` (nicht bei 0 in der letzten Sektion);
    - `+0xAC`, `+0xB8` (weitere Offset-Felder gibt es laut Task 1 nicht);
    - Zelleinträge hinter der Einfügestelle;
    - jeder Baumindex und jeder Blattwert, der auf ein Polygon hinter der Einfügestelle zeigt
      (Sektion für Sektion, wie `objects.update`).
  - `gt.FormatError`, wenn der Index eines neuen Polygons ≥ 0xFFFF ab der Basis läge.

- [ ] **Step 1: Failing tests schreiben**

```python
def test_add_polys_keeps_old_refs(self):
    # Sektion mit 2 Listen und einem Quader, dessen Grundriss in Liste 2 liegt
    new, offs = insert.add_polys(p, 0, [gt.Poly(4, synth.poly4(SQ))])
    o = objects.read(new)[0]
    self.assertEqual(polys_at(new)[o.refs[0]].vertices, OLD_FOOTPRINT)
    self.assertEqual(polys_at(new)[offs[0]].vertices, SQ)

def test_add_polys_updates_header_fields(self):
    # +0x00, +0xAC, +0xB8 je um len(neue Liste) größer; Sektion 2 beginnt dahinter
    ...
def test_add_polys_cells_unchanged(self):
    self.assertEqual([s.cells for s in spatial.sections(new)], [s.cells for s in spatial.sections(p)])
def test_add_polys_last_section_size_zero_stays_zero(self): ...
def test_add_polys_index_overflow_rejected(self): ...   # Basis + 4*0xFFFF überschritten
```

- [ ] **Step 2: Tests laufen lassen, FAIL erwartet** (`No module named insert`)
- [ ] **Step 3: `add_polys` implementieren** (Felder nach Task 1; Offset-Abbildung alt → neu
  einmal berechnen, dann alle Verweise darüber umschreiben)
- [ ] **Step 4: Tests grün; zusätzlich Disc-Lauf** (Skript in Scratch): Für jede der 41 Strecken
  wird in jede Sektion mit Raster ein Art-4-Quadrat eingefügt. Danach:
  - `gt.read(gt.write(t))` klappt;
  - alle alten Baumverweise treffen Polygone mit den alten Ecken;
  - die Zelltabellen sind unverändert.
- [ ] **Step 5: Commit** `mmtrack: insert polygons into a chunk-0 section`

### Task 3: Quader-Objekt anhängen (`objects.add_box`)

**Files:**
- Modify: `tools/mmtrack/objects.py`
- Test: `tools/mmtrack/tests/test_objects.py`

**Interfaces:**
- Consumes: `BOX_HEAD`, Dreiecks-Flags aus Task 1; `_base`.
- Produces: `objects.add_box(payload: bytes, section: int, chain: list[tuple[int, int, int]], bbox: tuple) -> bytes`
  - `chain`: je Randkante in Ringreihenfolge `(poly_offset, kind, k)`, k = Kante im Ring des
    Trägers (0..2 bzw. 0..3).
  - hängt einen Typ-1-Quader (Kopf 0x44 + Baum) hinter das letzte Objekt;
  - Tabelle um 4 Bytes länger, alle Tabelleneinträge +4, `+0x9E` +1;
  - `+0xB8`, Sektionsgröße und die Felder aus Task 1 nachziehen.
  - Baum (Kette, Werte aus NOTES „Teil 4: Spike“): i = (poly_offset − Basis) / 4, Kantenflag
    `0x40 | k` (Art 4) bzw. `k` (Art 0);
    - Knoten außer dem letzten: `(i, flag | 0x08, nächster Knoten, -1)`;
    - letzter Knoten: `(i, flag | 0x1C | (0x80 bei Art 4), i, -1)`;
    - ein einzelnes Viereck ergibt so genau die Vorlage `0x48, 0x49, 0x4A, 0xDF`, ein Dreieck `0x08, 0x09, 0x1E`.
  - Sektion ohne Objekttabelle: Tabelle neu anlegen.
- Konstanten: `BOX_HEAD: bytes`, `MAX_OBJECTS = 1000` (je Sektion, Werte aus Task 1).

- [ ] **Step 1: Failing tests**

```python
def test_add_box_readable(self):
    new = objects.add_box(p, 0, [(off, 4, k) for k in range(4)], (0, 0, -300, 100, 100, 0))
    o = objects.read(new)[-1]
    self.assertEqual((o.type, o.bbox, o.refs), (1, (0, 0, -300, 100, 100, 0), [off]))
    self.assertEqual(o.trees[0x40], synth.quad_tree((off - base) // 4))
def test_add_box_keeps_existing_objects(self): ...   # alte Objekte: gleiche Bytes, gleiche refs
def test_add_box_triangle_tree(self): ...      # Flags 0x08, 0x09, 0x1E
def test_add_box_chain_over_three_quads(self): ...   # Achteck: 8 Knoten, letzter 0xDF auf Polygon 3
def test_add_box_section_without_objects(self): ...
def test_add_box_over_max_objects_raises(self): ...
```

- [ ] **Step 2: FAIL erwartet**
- [ ] **Step 3: implementieren**
- [ ] **Step 4: grün**
- [ ] **Step 5: Commit** `mmtrack: append wall boxes`

### Task 4: Grundriss zerlegen (`blocks.decompose`)

**Files:**
- Create: `tools/mmtrack/blocks.py`
- Test: `tools/mmtrack/tests/test_blocks.py`

**Interfaces:**
- Produces:
  - `blocks.clean(ring: list[tuple[int, int]]) -> list[tuple[int, int]]` entfernt doppelte
    Nachbarpunkte (auch letzter = erster) und kollineare Punkte.
  - `blocks.problems(ring) -> list[str]` meldet auf Deutsch (ohne Präfix):
    - weniger als 3 Ecken;
    - Selbstschnitt;
    - Fläche 0;
    - Werte außerhalb −32768..32767.
  - `blocks.decompose(ring) -> list[list[tuple[int, int]]]` zerlegt in konvexe Stücke beliebiger
    Eckenzahl, Drehrichtung wie die Vorlagen (Ring-Vorzeichen wie in Task 1 belegt); Eingabe in
    beiden Richtungen erlaubt; deterministisch.
  - `blocks.carriers(piece) -> tuple[list[list[tuple[int, int]]], list[tuple[int, int]]]`:
    Fächer ab Ecke 0 in Vierecke (`[0, i, i+1, i+2]`), Rest ein Dreieck; dazu je Randkante in
    Ringreihenfolge `(Träger-Index, Kante k im Ring des Trägers)`.
- Verfahren: Ohrenschneiden (Ohr mit kleinstem Index zuerst), dann Hertel-Mehlhorn: Diagonalen in
  Entstehungsreihenfolge entfernen, wenn beide Nachbarn danach konvex bleiben.

- [ ] **Step 1: Failing tests**

```python
def test_square_one_piece(self):
    self.assertEqual(len(blocks.decompose(SQ)), 1)
def test_convex_circle_one_piece(self):
    self.assertEqual(len(blocks.decompose(CIRCLE64)), 1)
def test_carriers_octagon(self):
    polys, edges = blocks.carriers(OCT)
    self.assertEqual([len(q) for q in polys], [4, 4, 4]); self.assertEqual(len(edges), 8)
def test_both_windings_same_result(self):
    self.assertEqual(blocks.decompose(SQ), blocks.decompose(SQ[::-1]))
def test_l_shape_two_pieces_cover_area(self):
    parts = blocks.decompose(L)
    self.assertEqual(sum(area(p) for p in parts), area(L)); self.assertTrue(all(convex(p) for p in parts))
def test_star_concave(self): ...        # Stern mit 10 Ecken: alle Stücke konvex, Fläche gleich
def test_duplicate_and_collinear_points_removed(self):
    self.assertEqual(blocks.clean([(0,0),(0,0),(50,0),(100,0),(100,100),(0,100),(0,0)]), [(0,0),(100,0),(100,100),(0,100)])
def test_self_intersection_reported(self): ...     # Schleife (Achterform)
def test_out_of_range_reported(self): ...
def test_winding_matches_template(self):
    self.assertTrue(all(s * TEMPLATE_SIGN > 0 for p in blocks.decompose(SQ) for s in cross_signs(p)))
```

- [ ] **Step 2: FAIL erwartet**
- [ ] **Step 3: implementieren**
- [ ] **Step 4: grün**
- [ ] **Step 5: Commit** `mmtrack: decompose footprints into convex pieces`

### Task 5: `blocks` im Build

**Files:**
- Modify: `tools/mmtrack/blocks.py` (`apply`), `tools/mmtrack/trackdir.py`
- Test: `tools/mmtrack/tests/test_blocks.py`, `tools/mmtrack/tests/test_trackdir.py`

**Interfaces:**
- Consumes: Task 2, 3, 4; `objects.floors`; Rechteck-Felder der Bodenebene aus Task 1.
- Produces:
  - `track.json` lernt `"blocks": [{"polygon": [[x, y], …], "height": int (optional), "section": int (optional)}]`.
    - z entfällt gegenüber dem Entwurf: Unterkante = Bodenebene der Sektion.
    - `height` ist die Oberkante über dem Boden, Standard `DEFAULT_HEIGHT`, 1..32767.
  - `blocks.apply(payload: bytes, blocks: list, errors: list) -> bytes`
    - **Sektion:** die einzige Sektion, deren Bodenebene (Typ 3) alle Ecken in x/y enthält.
      Ist `section` angegeben, wird nur sie geprüft.
    - **Je Stück:**
      - `blocks.carriers`, dann `insert.add_polys` mit Art 4 bzw. 0, z = Boden, Normale (0, 0, 4096),
        `surface_flags` 0;
      - dann `objects.add_box` mit der Kette und dem Rechteck x/y min/max des Stücks, z von
        Boden − height bis Boden (z wächst nach unten). `DEFAULT_HEIGHT = 754`.
    - **Überlappung:** An keinem Punkt dürfen sich mehr als `MAX_OVERLAP = 16` Vorfilter-Rechtecke
      (Rechteck ±245 in x/y, alte und neue Quader der Sektion, Typ 7 zählt 2) überlappen; sonst
      Meldung mit Ort, Zahl und Grenze.
    - **Meldungen:** „Hindernis N: …“ mit den Problemen aus `blocks.problems`, dazu:
      - keine Bodenebene;
      - mehrere Sektionen (mit Nummern);
      - Sektion ohne genau eine Bodenebene;
      - zu viele Objekte (Zahl und Grenze);
      - Quader außerhalb s16.
  - `trackdir.build`:
    - ruft `blocks.apply` je MUNG-Eintrag nach `set_floors` auf;
    - die Prüfung „größer als das Original“ entfällt (das prüft `pack`).
  - `trackdir.export` schreibt `"blocks": []`. `read_json` ohne `blocks` gilt wie `[]`.

- [ ] **Step 1: Failing tests**

```python
def test_build_with_block_adds_box_and_invisible_poly(self):   # synth: Strecke mit Boden in Sektion 0
    out = trackdir.build(orig, folder_with([{"polygon": SQ}]))
    objs = objects.read(gt.read(out).chunk(0, 0).payload)
    self.assertEqual(len(objs), N_OLD + 1)
    self.assertEqual(polys_at(...)[objs[-1].refs[0]].kind, 4)
def test_build_without_blocks_identical(self): ...
def test_build_twice_identical(self): ...
def test_block_outside_floor_rejected(self):
    self.assertIn("Hindernis 1", msg); self.assertIn("Boden", msg)
def test_block_across_two_sections_rejected(self): ...   # Meldung nennt beide Sektionen
def test_block_overlapping_old_wall_builds(self): ...
def test_l_shape_gives_two_boxes(self): ...
def test_too_many_objects_rejected(self): ...           # Zahl und Grenze in der Meldung
def test_overlap_over_16_rejected(self): ...            # 17 Säulen auf einem Fleck
def test_both_entries_get_the_blocks(self): ...
def test_spatial_rebuild_still_exact(self):
    self.assertEqual(spatial.build(gt.Geometry(p)), p)
```

- [ ] **Step 2: FAIL erwartet**
- [ ] **Step 3: implementieren**
- [ ] **Step 4: grün, dann Disc-Prüfungen lokal:**
  - `check` 41/41;
  - Export → Build ohne `blocks` 41/41 bytegleich;
  - RATMAZE1 mit dem Querbalken aus Task 1 über `track.json`: zwei Builds bytegleich,
    `pack` klappt.
- [ ] **Step 5: Commit** `mmtrack: build walls and obstacles from track.json blocks`

### Task 6: Blender-Add-on: Hindernisse zeichnen

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py`, `tools/blender/mmtrack_blender/ops.py`
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

**Interfaces:**
- Consumes: `blocks`-Format aus Task 5.
- Produces:
  - `convert.blocks_to_meshes(j) -> list[MeshData]` – je Block ein Mesh `mm_block_NNN` mit einer
    Fläche, z = Boden der Sektion bzw. 0.
  - `convert.blocks_from_meshes(meshes: list[tuple[name, verts, faces, height | None]]) -> list`
    – jede Fläche wird ein Block (Ring in Flächenreihenfolge, `from_blender`, nur x/y).
    Fehler sammelt `ConvertError`.
  - `ops`:
    - Objekte mit Custom Property `mm_block = 1` (und optional `mm_height`, ganze Zahl) gehen
      nach `blocks`;
    - sie zählen nicht als „Unbekannte Streckenobjekte“;
    - Import legt für vorhandene `blocks` Objekte mit `mm_block = 1` an.

- [ ] **Step 1: Failing tests**

```python
def test_blocks_roundtrip(self):
    j = {"blocks": [{"polygon": [[0,0],[1000,0],[1000,500],[0,500]], "height": 900}]}
    self.assertEqual(convert.blocks_from_meshes(mesh_tuples(convert.blocks_to_meshes(j), 900)), j["blocks"])
def test_two_faces_two_blocks(self): ...
def test_height_not_int_rejected(self): ...
def test_block_objects_not_unknown(self): ...     # from_meshes meldet mm_block_* nicht
```

- [ ] **Step 2: FAIL erwartet**
- [ ] **Step 3: implementieren**
- [ ] **Step 4: grün.**
  - `blender_smoke.py` um einen Block erweitern und mit `blender -b --python` laufen lassen.
  - Dann über den MCP-Server `blender`:
    - Add-on verlinken;
    - RATMAZE1-Ordner importieren;
    - L-förmiges Hindernis zeichnen, `mm_block` setzen;
    - „Mod bauen“; `look` zeigt das Hindernis an der richtigen Stelle.
- [ ] **Step 5: Commit** `blender: draw walls and obstacles as mm_block objects`

### Task 7: Belege im Spiel

**Files:**
- Modify: `NOTES.md`

- [ ] **Step 1:** RATMAZE1-Ordner aus Blender (Task 6) mit drei Hindernissen:
  - gerade Querwand;
  - schräge Wand (45°);
  - konkaves L.
  - `build`/`pack`, zweimal: bytegleich (sha256 in NOTES).
- [ ] **Step 2:** Einzelrennen, Gas geradeaus bzw. gelenkt (`drive.py`):
  - Stopp an der Querwand;
  - Gleiten an der Schrägen;
  - Stopp in der Innenecke des L.
  - Jeweils Position plus Screenshot; die Grundrisse sind nicht sichtbar.
- [ ] **Step 3:** Netplay, 2 Peers (zweite Programmkopie wie in Teil 2), Zweikampf auf der Strecke:
  - beide stoppen an der Querwand;
  - `desync 0`, `core_desync 0`.
- [ ] **Step 4:** `quick8.sh`-Heaplauf mit 8 Peers. Der Tail sinkt um den Zuwachs des
  Datenblocks (± 16 Bytes), `pack` hatte die Grenze eingehalten.
- [ ] **Step 5:** NOTES.md „Strecken-Editor Teil 4: Belege“, Commit `notes: part 4 in-game evidence`.

### Task 8: Anleitung und Abschluss

**Files:**
- Modify: `docs/strecken-editor.md`, `NOTES.md`

- [ ] **Step 1:** Abschnitt „Wände und Hindernisse hinzufügen“ in der Anleitung:
  - Fläche auf dem Boden zeichnen, `mm_block = 1`, `mm_height`;
  - eine Sektion je Hindernis;
  - die KI fährt hindurch (Abhilfe: Ideallinie);
  - vom Ordner aus weiterarbeiten, nicht von der gebauten Datei;
  - die Meldungen und was man dagegen tut.
- [ ] **Step 2:**
  - Alle Tests grün;
  - `check` 41/41, Export/Build 41/41;
  - NOTES.md: Stand, nächster Schritt (Teil „sichtbare Geometrie“), offene Fragen.
- [ ] **Step 3:** Commit `docs: track editor part 4 guide, notes`. Statusbericht, auf OK warten.
