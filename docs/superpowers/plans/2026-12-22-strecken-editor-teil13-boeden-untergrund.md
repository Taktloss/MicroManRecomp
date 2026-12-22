# Strecken-Editor Teil 13: befahrbare Böden und Untergrund – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Meshes, die in Blender als „befahrbar“ markiert sind, werden im Spiel zu befahrbaren Plateaus und Rampen mit wählbarem Untergrund (normal/Schanze/tödlich, Material der Strecke).

**Architecture:** Neues Modul `tools/mmtrack/drive.py`: je befahrbarer Fläche ein unsichtbares Trägerpolygon (`insert.add_polys`, Oberflächenwort an `+0x1E`) und ein Typ-1-Objekt mit Kantenkette am `+0x3C` (verallgemeinerte Original-Deckelkette); Sektionsecken werden bei hohen Böden angehoben; sichtbare Flächen laufen über den vorhandenen Deko-Weg. `trackdir.build` ruft es nach `blocks.apply` auf; Blender exportiert/importiert die Liste `befahrbar`.

**Tech Stack:** Python 3 Standardbibliothek (kein numpy), unittest, Blender-Add-on (bpy), Spieltests über den Debug-Server (`.superpowers/tools`).

**Spec:** `docs/superpowers/specs/2026-12-22-strecken-editor-teil13-boeden-untergrund-design.md`

## Global Constraints

- Strecken ohne `befahrbar` bauen bytegleich; `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Deterministisch: gleiche Eingabe → gleiche Bytes auf jedem Rechner (Netplay); nur ganze Zahlen/`Fraction` in Geometrie, keine Abhängigkeit von dict-/set-Reihenfolge.
- Nur Standardbibliothek in `tools/mmtrack`.
- Meldungen auf Deutsch, Stil wie Hindernisse: Präfix `Befahrbar <name>: …`.
- Oberflächenwort `0xC000 | material << 6 | A`; `spezial`: `"normal"` → 0, `"schanze"` → 45, `"toedlich"` → 1; Standard `"normal"`, Material Standard 0.
- `material`: ganze Zahl 0 … min(63, len(Chunk 14) // 16 − 1).
- Neigung höchstens `MAX_SLOPE = 60` Grad; Stufen-Hinweis ab `STEP_WARN = 75`.
- Sektionsecken: Anheben, wenn höchste Stelle (kleinstes z) < Ecke-z − 1960 + 200 (`CORNER_REACH = 1960`, `CORNER_RESERVE = 200`); obere Ecken = Ecken 0–3 bei `+0x5C + 8·k` (x, y, z, pad je s16), z bei `+0x60 + 8·k`.
- Keine Brücken: befahrbare Flächen dürfen sich in der Draufsicht nicht mit positiver Fläche überdecken (Berühren an Kanten/Ecken erlaubt).
- Nie generierten Code ändern; nichts in `psxrecomp/`/`recomp-ui/`; keine Spieldaten committen.
- Commits enden mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tests: `python3 -m unittest discover -s tools/mmtrack/tests`, `python3 -m unittest discover -s tools/blender/tests`, `timeout 300 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py` (→ `SMOKE OK`). `CUE="$HOME/dumps/Micro Maniacs(Europe)(En,Fr,De,Es,It)/Micro Maniacs (Europe) (En,Fr,De,Es,It).cue"`.

## Ablauf und Parallelität

- **Welle A (parallel, je eigener Worktree, getrennte Dateien):** Task 1 (Spieltest-Spike, einziger mit Spiel), Task 2 (`gt.py`), Task 5 (Blender).
- **Tor nach Task 1:** Sind die Nähte nicht sauber oder geht die Dreieckskette nicht, stoppt die Ausführung; der Plan wird für Ansatz 2 (Baum je Mesh) neu geschrieben (Spec, „Entscheidungen des Nutzers“).
- **Welle B:** Task 3 (`drive.py`), danach Task 4 (Einbau in Build/cli).
- **Welle C:** Task 6 (Spieltest gesamt, Netplay), dann Task 7 (Doku/NOTES).

## Abweichung vom Spec (Plan-Entscheidung)

- Flächen, die nach unten zeigen oder steiler als 60° sind, werden **nicht gemeldet, sondern übergangen**
  (sie bleiben sichtbar, wenn `visible`). Grund: Ein in Blender modellierter Klotz hat Seiten und Boden;
  mit dem Spec-Wortlaut („zeigt nicht nach oben“ als Fehler) ließe er sich nicht bauen. Fehler nur,
  wenn ein Eintrag gar keine befahrbare Fläche hat.

## Review Focus

1. Blender-Box (geschlossenes Mesh) als befahrbar: nur die Oberseite wird Boden, Seiten und Unterseite werden ignoriert (nicht gemeldet), sichtbar bleiben alle Flächen.
2. Zwei Flächen mit gemeinsamer Kante (Rampe aus Dreiecken): keine Überdeckungs-Meldung; Flächen, die sich nur an einer Ecke berühren, ebenso.
3. Fläche über einer Sektion ohne Typ-3-Ebene (BARBEQUE): z-max = tiefste Unterkante der Sektion, kein Absturz.
4. Material außerhalb der Tabelle oder > 63, `spezial` mit Tippfehler, `true` statt Zahl: klare Meldung, kein Absturz.
5. Sehr hoher Boden (3000 über dem Grund): Ecken der gewählten Sektion angehoben, andere Sektionen unverändert; zweiter Build mit demselben Ordner bytegleich.

---

### Task 1: Spike im Spiel – Dreieckskette, Nähte, Grund ohne Typ-3, Schanzen 46/47

Wegwerf-Code unter `.superpowers/research/teil13-versuche/` (git-ignoriert); Grundlage `common.py` dort (`add_cap`, `add_obj`, `cap_tree`, `ramp_tree`, `save`, `run.sh`, `m13.py`, `tele.py`, `np13.sh`). Kein Commit außer NOTES-Eintrag am Ende.

**Interfaces:**
- Produces: im Ledger und in NOTES.md (Abschnitt „Strecken-Editor Teil 13: Spike Nähte“) die belegten **Knoten-Flags** der Kantenkette für Viereck **und** Dreieck (Tabelle Knoten n → (Polygon, Flag, a, b)), die Regel für z-max ohne Typ-3-Ebene und ob A 46/47 springen.

- [ ] **Step 1: Kettenregel ableiten.** Aus den 72 Original-Deckeln (`objects.read` über alle 41 Strecken, Typ 1, `+0x3C`-Baum mit 4 Knoten über ein Viereck) und `objects._chain_tree` (Wand-Kette, Kantentabelle `0x8001ADA0` in NOTES) die Flag-Regel je Knoten bestimmen; Deckel-Vorlage: `(i,0x144,−1,1) (i,0x45,−1,2) (i,0x46,−1,3) (i,0x16F,−1,i)`. Gibt es Original-Deckel mit 3 Knoten über einem Dreieck, deren Flags übernehmen; sonst die Regel auf 3 Kanten übertragen. Ergebnis als Python-Funktion `cap_chain(index, nv)` in `common.py`.
- [ ] **Step 2: Mods bauen** (RATMAZE1, Sektion 1, Boden z −4194) mit `cap_chain`:
  - `n1`: Rampe 0→300 über 2000 in x als **4 Dreiecks-Objekte** (Streifen in y geteilt und längs der Diagonale), dahinter Plateau 300 aus **2 Viereck-Objekten** nebeneinander (Naht quer zur Fahrtrichtung).
  - `n2`: einzelnes Dreieck-Objekt, 60 hoch, flach.
  - `n3`: Plateau 60 mit A = 46, zweites mit A = 47.
  - `n4`: BARBEQUE, eine Rampe 0→200 aus 2 Dreiecks-Objekten auf einem Polygonboden; z-max = tiefste Unterkante der Sektion (`+0x98`-Ecken, größtes z).
- [ ] **Step 3: Fahren und messen** (offscreen, `m13.py`, Start sofort nach Laden): z-Verlauf, `+0x1F4`, Tempo, `+0x35C`. Erwartet sauber: z monoton an den Nähten, kein Abheben > 40 innerhalb der Rampe, kein Halt, kein Tempoabfall > 5 %. n2 befahrbar. n3: `+0x35C` ≠ 0 beim Auffahren. n4 befahrbar.
- [ ] **Step 4: Aufräumen und NOTES.** `state.toml` zurück, `t13.*`-Mods entfernen, nur eigene Spiele beenden. NOTES-Abschnitt schreiben (Ergebnis je Versuch, „belegt“/„Vermutung“, Flag-Tabelle), committen: `notes: part 13 seam spike`.
- [ ] **Step 5: Tor.** Ledger: `Task 1: Gate: seams ok|NOT ok, triangle chain ok|NOT ok, A46 ok|no, A47 ok|no`. Bei „NOT ok“ stoppen und dem Controller melden.

### Task 2: `gt.Poly.surface_flags` liest bei Vierecken `+0x1E`

**Files:**
- Modify: `tools/mmtrack/gt.py` (`surface_flags`, `surface_group`, Docstring)
- Test: `tools/mmtrack/tests/test_gt.py`

**Interfaces:**
- Produces: `Poly.surface_flags` (u16 an `+0x1E` für alle Arten); neu `Poly.surface` → `(A, B)` und Setter `Poly.surface = (A, B)` (A 0..63, B 0..63, Bits 12–15 bleiben erhalten; ValueError sonst).

- [ ] **Step 1: Failing tests**
```python
def test_quad_surface_at_1e(self):
    p = <Art-12-Viereck aus synth oder Original-RATMAZE1>
    struct.pack_into("<H", p.raw, 0x1E, 0xC000 | 2 << 6 | 45)
    self.assertEqual(p.surface_flags, 0xC000 | 2 << 6 | 45)
    self.assertEqual(p.surface, (45, 2))
def test_surface_setter_keeps_high_bits(self):
    p = <Viereck mit +0x1E = 0xC000>; p.surface = (1, 3)
    self.assertEqual(struct.unpack_from("<H", p.raw, 0x1E)[0], 0xC000 | 3 << 6 | 1)
def test_surface_setter_range(self):
    with self.assertRaises(ValueError): p.surface = (64, 0)
```
Für Dreiecke gilt `8·nv + 6` = `+0x1E` schon; ein Test, dass Dreiecke unverändert lesen.
- [ ] **Step 2:** Tests laufen lassen → FAIL (Viereck liest `+0x26`, `surface` fehlt).
- [ ] **Step 3:** Offset für alle Arten `0x1E`; `surface` Property/Setter; Docstring von `surface_group` (alte Aussage „quads always hold 0“) berichtigen.
- [ ] **Step 4:** Suite grün; `python3 -m tools.mmtrack check "$CUE"` → `GT ok 41/41`, `tiles ok 184`.
- [ ] **Step 5: Commit** `gt: surface field of quads at +0x1E`.

### Task 3: `drive.py` – befahrbare Flächen einbauen

**Files:**
- Create: `tools/mmtrack/drive.py`
- Modify: `tools/mmtrack/objects.py` (gemeinsamen Objekt-Einfüge-Code aus `add_box` herausziehen: `add_object(payload, section, head, nodes) -> bytes`; `add_box` nutzt ihn, Ausgabe bytegleich)
- Test: `tools/mmtrack/tests/test_drive.py`, `tools/mmtrack/tests/test_objects.py`

**Interfaces:**
- Consumes: Task 1 Flag-Tabelle (`cap_chain`), Task 2 `Poly.surface`, `insert.add_polys(payload, section, polys) -> (payload, offsets)`, `decor.section_of(payload, point)`, `blocks.floors_xy(payload)`, `spatial.sections(payload)`, `objects.BOX_HEAD`, `objects.MAX_OBJECTS`.
- Produces:
  - `SPEZIAL = {"normal": 0, "schanze": 45, "toedlich": 1}` (+ `"schanze2": 46`, `"schanze3": 47` nur wenn Task 1 sie belegt)
  - `surface_word(a: int, material: int) -> int`
  - `cap_chain(index: int, nv: int) -> list[tuple]` (Knoten `(poly, flag, a, b)`)
  - `drivable_faces(entry: dict, where: str, errors: list) -> list[list[tuple]]` – Ringe (3/4 Ecken, Spielkoordinaten) der Flächen, die Boden werden (nach oben, ≤ 60°); Vierecke, die nicht eben/konvex sind, in 2 Dreiecke geteilt (gleiche Teilung wie `decor`)
  - `apply(payload: bytes, drive: list, materials: int, errors: list) -> bytes`
  - `step_hints(original: bytes, j: dict) -> list[str]`

- [ ] **Step 1: Failing tests (`test_drive.py`)**, Testdaten aus `synth` bzw. RATMAZE1-Export:
  - `test_no_entries_identical`: `apply(p, [], 3, errs) == p`, keine Fehler.
  - `test_plateau_object`: ein Viereck 1000×1000, 60 über der Typ-3-Ebene → genau 1 neues Objekt Typ 1, `+0x40` = 0, Baum an `+0x3C` = `cap_chain(i, 4)`, Rechteck z-min = Deckel-z, z-max = Ebenen-z; Trägerpolygon mit `surface == (0, 0)`.
  - `test_triangle_object`: Dreieck → Kette mit 3 Knoten.
  - `test_surface_values`: `spezial "schanze", material 2` → Träger `+0x1E == 0xC000|2<<6|45`; `"toedlich"` → A 1.
  - `test_box_mesh_top_only` (Review Focus 1): 6 Flächen eines Quaders → 1 Objekt (Oberseite), keine Fehler.
  - `test_steep_ignored`: 70°-Fläche allein → Fehler „Befahrbar x: keine Fläche ist befahrbar (flacher als 60° und nach oben)“.
  - `test_shared_edge_ok` / `test_corner_touch_ok` (Review Focus 2): 2 Dreiecke mit gemeinsamer Kante; 2 Vierecke mit gemeinsamer Ecke → keine Fehler.
  - `test_overlap_error`: zwei Vierecke, die sich halb überdecken → „Befahrbar b: überdeckt Befahrbar a (Brücken gehen noch nicht).“
  - `test_material_errors` (Review Focus 4): material 3 bei 3 Einträgen → „material 3 gibt es nicht (Strecke hat 0 bis 2).“; `True`, `"2"`, 64 → Fehler; `spezial "Schanze"` → „spezial muss normal, schanze oder toedlich sein.“
  - `test_outside_track`: Fläche außerhalb aller Raster → „liegt außerhalb der Strecke.“
  - `test_corners_raised` (Review Focus 5): Plateau 3000 über dem Grund → obere Ecken (z bei `+0x60+8k`, k 0–3) der gewählten Sektion auf `kleinstes z der Fläche + 1960 − 200` gesetzt (nur wenn das kleiner ist als der alte Wert); andere Sektionen bytegleich; zweiter `apply` auf dieselbe Originalbasis bytegleich.
  - `test_no_type3_floor` (Review Focus 3): Sektion ohne Typ-3-Ebene unter der Fläche → z-max = größtes z der Ecken 4–7.
  - `test_object_limit`: Sektion mit `MAX_OBJECTS` Objekten → Fehler mit Grenze 1000.
  - `test_step_hints`: Plateau 300 über Typ-3-Ebene, keine Rampe → ein Hinweis „Befahrbar a: Kante bei (x, y) liegt 300 über dem Boden und wirkt als Wand.“; Plateau 60 → keiner; Rampe, die an das Plateau anschließt → kein Hinweis für die gemeinsame Kante.
  - `test_deterministic`: zweimal `apply` → gleiche Bytes.
- [ ] **Step 2:** Tests → FAIL (Modul fehlt). `test_objects`: `add_object` + `add_box` bytegleich zum alten Ergebnis.
- [ ] **Step 3: Implementieren.**
  - Eingabe wie `decor`: Eintrag `{"name", "faces": [{"v", "style"?, "uv"?}], "visible"?, "spezial"?, "material"?, "section"?}`; Typprüfung wie `blocks.apply` (bool ist keine Zahl).
  - Richtung: Fläche zählt als „nach oben“, wenn ihre Normale (aus v0, v1, v2 in Exportreihenfolge) im Spiel nach oben zeigt; Vorzeichen per Test an einer Original-Deckel-Normale festlegen. Steilheit aus der Normale; Ring in die Vorlagen-Reihenfolge bringen (Viereck v0 (x0,y0), v1, v2, v3 mit Ring 0-1-3-2 wie `common.quad`; Dreieck entsprechend Task 1).
  - Sektion: `section` oder `decor.section_of(payload, Mittelpunkt)`.
  - Überdeckung: Schnittfläche zweier konvexer Ringe in x/y (exakt mit `Fraction`) > 0 → Fehler, auch über Einträge hinweg.
  - Grund: Typ-3-Ebene derselben Sektion unter dem Mittelpunkt (`blocks.floors_xy`), sonst größtes z der Ecken 4–7; Rechteck x/y = Umriss, z-min = kleinstes z der Fläche, z-max = Grund (mindestens z-min + 1).
  - Träger: Vorlage = erstes Originalpolygon der Art 4 (Viereck) bzw. 0 (Dreieck) wie `common.poly`, Normale gesetzt, `surface = (A, material)`; `insert.add_polys`; Objekt über `objects.add_object` mit `BOX_HEAD`, `+0x3C` = 0x44, `+0x40` = 0.
  - Ecken anheben nach Global Constraints, einmal je Sektion nach allen Flächen.
  - `step_hints`: Außenkanten (keine andere befahrbare Fläche teilt sie), deren tieferes Ende > 75 über der Typ-3-Ebene darunter liegt.
- [ ] **Step 4:** Suite grün; `check` 41/41.
- [ ] **Step 5: Commit** `mmtrack: drivable floors (drive.py)`.

### Task 4: Einbau in Build, Bilder, Hinweise

**Files:**
- Modify: `tools/mmtrack/trackdir.py` (nach `blocks.apply`: `drive.apply(new, j.get("befahrbar", []), materials, errors)`; sichtbare Einträge (`visible` ≠ false) als Deko-Einträge an `decor.apply` anhängen; Bildnamen aus `befahrbar`-Styles wie bei `decor`; Materialanzahl = `len(t.chunk(e, 14).payload) // 16`)
- Modify: `tools/mmtrack/cli.py` (`_hints`: `drive.step_hints(orig, j)` ausgeben)
- Test: `tools/mmtrack/tests/test_trackdir.py`, `tools/mmtrack/tests/test_cli.py`

**Interfaces:**
- Consumes: Task 3 `drive.apply`, `drive.step_hints`.
- Produces: `track.json`-Schlüssel `befahrbar` wird gebaut.

- [ ] **Step 1: Failing tests:** `test_build_befahrbar` (RATMAZE1-Export + 1 Plateau + 1 Rampe sichtbar mit `bild:`-Style → baut, neue Objekte vorhanden, Deko-Polygone vorhanden, Bild in VRAM-Kacheln); `test_build_befahrbar_invisible` (keine Zeichen-Polygone); `test_build_without_befahrbar_identical` (Export ohne Schlüssel bytegleich zum Original-Build); `test_hints_step` (cli `_hints` druckt den Stufen-Hinweis).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Einbau wie oben; Fehlerpräfix aus `drive`; `befahrbar` muss Liste sein („befahrbar muss eine Liste sein.“).
- [ ] **Step 4:** Suite grün; `check` 41/41; Teil-11/12-Ordner aus `.superpowers/sdd/2026-12-21-strecken-editor-teil12-block-paletten/gen.py` bauen bytegleich zu vorher.
- [ ] **Step 5: Commit** `trackdir, cli: build drivable floors`.

### Task 5: Blender – „Als befahrbar markieren“

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py` (`DRIVE_PREFIX = "mm_drive_"`, `drive_to_meshes(j)`, `drive_from_meshes(j, meshes, props)`; `build_json(..., drive=None)` analog `decor`)
- Modify: `tools/blender/mmtrack_blender/ops.py` (Operator „Als befahrbar markieren“ setzt `mm_drive = 1`, Name `mm_drive_<name>`; Objekt-Eigenschaften `mm_spezial` (Enum NORMAL/SCHANZE/TOEDLICH, Anzeige „Normal“, „Schanze“, „Tödlich“), `mm_material` (Int ≥ 0), `mm_visible` (Bool, Standard an); Panel zeigt sie beim aktiven befahrbaren Objekt; Import baut Meshes aus `befahrbar`, Export sammelt sie)
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

**Interfaces:**
- Produces: `track.json` `"befahrbar": [{"name", "faces": [...], "visible", "spezial", "material"}]` – `faces` exakt wie `decor_from_meshes` (Materialien/UVs eingeschlossen); `spezial` als `"normal"|"schanze"|"toedlich"`; Standardwerte werden mitgeschrieben.

- [ ] **Step 1: Failing tests:** `test_drive_roundtrip` (`drive_to_meshes` → `drive_from_meshes` ergibt denselben Eintrag inkl. spezial/material/visible), `test_drive_defaults`; Smoke: ein Quader als befahrbar (Schanze, Material 1) exportieren → `befahrbar` im JSON, `mmtrack build` läuft durch (Task 3/4 noch nicht da: Smoke-Teil prüft bis dahin nur den JSON-Inhalt; nach Welle B zusätzlich den Build – Controller ergänzt die Zeile beim Einsammeln), Re-Import ergibt Objekt mit `mm_drive = 1` und denselben Eigenschaften.
- [ ] **Step 2:** → FAIL (`enum`/Funktion fehlt).
- [ ] **Step 3:** Umsetzen nach dem Muster von Deko (`_build_decor`, `_decor_data`, `decor_from_meshes`).
- [ ] **Step 4:** Blender-Unit-Tests + Smoke grün.
- [ ] **Step 5: Commit** `blender: drivable meshes`.

### Task 6: Spieltest gesamt und Netplay

Wegwerf-Ordner im Workspace (`gen.py`-Muster: RATMAZE1-Export + `befahrbar`-Einträge direkt in `track.json`), danach Blender-Weg einmal headless (Smoke reicht nicht für Spielbild).

- [ ] **Step 1:** RATMAZE1: sichtbare Rampe (4 Dreiecke) auf Plateau 300 (Bild-Style), Schanze-Plateau 30, tödliche Fläche, Material-Fläche, unsichtbares Plateau 60, Plateau 3000 (Ecken angehoben, per Teleport). `build` + `pack`, Rennen offscreen 4x: befahrbar, Bild richtig, Schanze springt, tödlich scheidet aus, kein Hüpfen auf 3000. Screenshots in den Workspace.
- [ ] **Step 2:** BARBEQUE: Rampe 0→200 auf Polygonboden, befahrbar.
- [ ] **Step 3:** Zweikampf 2 Peers mit dem RATMAZE1-Paket: `desync 0`, `core_desync 0`.
- [ ] **Step 4:** Aufräumen (`state.toml`, Mods, nur eigene Spiele), NOTES-Abschnitt „Strecken-Editor Teil 13: Belege“, Commit `notes: part 13 in-game evidence`.

### Task 7: Doku und NOTES

**Files:** `docs/strecken-editor.md`, `NOTES.md`

- [ ] **Step 1:** Abschnitt „Befahrbare Böden und Untergrund (Teil 13)“: Bedienung in Blender, `track.json`-Format, Regeln (Oberseiten ≤ 60° werden Boden, Stufen ≤ 75, Rampen unten bündig, keine Brücken, Computerfahrer ignorieren die Böden, tödliche Flächen nicht auf Start-/Rücksetzpunkte, hohe Böden heben die Sektion an), Meldungstabelle; „Stand Teil 13“; „Noch nicht möglich“-Liste anpassen (befahrbare Böden raus, Brücken/Federn/neue Materialien rein).
- [ ] **Step 2:** NOTES: Korrektur 34er-Grenze (Teil 4) und „Vierecke immer 0“; Kopfzeile Teil 13; Belege aus `.superpowers/research/teil13-*.md` knapp übernehmen (Fahrer-Felder, Oberflächenfeld, Chunk 14 Byte 7).
- [ ] **Step 3:** Alle Testbefehle + `check` → grün, `GT ok 41/41`, `tiles ok 184`; `.gitignore` und `git status` prüfen; Commit `docs, notes: part 13`.
