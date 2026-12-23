# Strecken-Editor Teil 14: Brücken – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Befahrbare Objekte lassen sich „unten offen“ bauen: oben fahren, unten durchfahren, Kopfstoß beim Springen, und Brücken, auf denen die Figur wegen der Abkürzungsregel ausscheidet, lehnt der Build ab.

**Architecture:** Die Abschnittswahl zieht unverändert aus `drive.py` in ein eigenes Modul `sections.py`. `drive.apply` baut je Fläche mit genug Platz eine Platte (z-max = Unterkante, zusätzlich eine Unterseite am `+0x40`), sonst wie bisher einen Block. Das neue Modul `bridge.py` rechnet Punkt für Punkt nach, welche Fahrlinien-Knoten die Figur von der Auffahrt mitbringt, wählt danach die Sektionen und prüft am Ende des Builds das Ausscheiden.

**Tech Stack:** Python 3 Standardbibliothek, unittest, Blender-Add-on (bpy), Spieltests über den Debug-Server.

**Spec:** `docs/superpowers/specs/2026-12-23-strecken-editor-teil14-bruecken-design.md`

## Global Constraints

- Strecken ohne `offen` bauen bytegleich zu `master` (870a35c), auch mit `befahrbar`; `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Deterministisch: gleiche Eingabe → gleiche Bytes (Netplay); nur ganze Zahlen/`Fraction`, keine Abhängigkeit von dict-/set-Reihenfolge.
- Nur Standardbibliothek in `tools/mmtrack`. Meldungen auf Deutsch, Präfix `Befahrbar <name>: `, Wortlaut aus dem Spec.
- `offen`: true/false, Standard false. `dicke`: ganze Zahl 20 … 1000, Standard 100.
- Platte ab Platz ≥ 246 (`CLEAR = 246`): Platz = höchste Stelle des echten Bodens unter der Fläche − (tiefster Punkt der Fläche + `dicke`); kein Boden → Platte. Kleineres z ist höher.
- `+0x0E` Bit 0 bleibt aus. Unterseite: waagrecht, gleicher Grundriss, umgekehrte Drehrichtung, Kette aus `objects._chain_tree`.
- Kantentoleranz `JOIN = 8` in x/y, Höhenunterschied höchstens `STEP_WARN = 75`; Punktraster `SPACING = 50`.
- Zwei eigene Böden übereinander bleiben ein Fehler.
- Nie generierten Code ändern; nichts in `psxrecomp/`/`recomp-ui/`; keine Spieldaten committen; vor jedem Commit `.gitignore` und `git status` prüfen.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. Testbefehle: `python3 -m unittest discover -s tools/mmtrack/tests`, `python3 -m unittest discover -s tools/blender/tests`, `timeout 300 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py` (→ `SMOKE OK`). `CUE="$HOME/dumps/Micro Maniacs(Europe)(En,Fr,De,Es,It)/Micro Maniacs (Europe) (En,Fr,De,Es,It).cue"`.

## Ablauf und Parallelität

- **Welle A (parallel, eigene Worktrees außer Task 1):** Task 1 (Spiel, nur NOTES), Task 2 (`sections.py`), Task 3 (Blender).
- **Tor nach Task 1:** Desync mit Unterseite, oder die Unterseite blockiert das Durchfahren → anhalten und den Nutzer fragen (Rückfall: Ansatz A ohne Unterseite).
- **Welle B (nach Task 2, parallel in eigenen Worktrees):** Task 4 (Platten in `drive.py`), Task 5 (`bridge.py`). Danach Task 6 (Einbau).
- **Welle C:** Task 7 (Spieltest gesamt), Task 8 (Doku), Gesamtprüfung.
- Nur ein Agent startet das Spiel.

## Review Focus

1. Geschlossener Blender-Klotz mit Rampen als **ein** Objekt mit `offen`: Rampenfuß massiv, Platte offen, kein Spalt dazwischen, Seiten nur Bild.
2. Rampe ohne `offen`, Platte mit `offen` in zwei Einträgen: zählt als eine Brücke, die Rampe bleibt bytegleich zu Teil 13.
3. Rampe und Platte 1 bis 8 auseinander: verbunden; 9 auseinander: Hinweis „keine Auffahrt“, kein stiller Durchlass.
4. `dicke` als 100.0, true, "100", 19, 1001 und `offen` als 1, "ja", null: klare Meldung in Build und Blender-Import, kein Traceback.
5. Geänderte Fahrlinie (`racing_line`) unter oder über der Brücke: Die Prüfung nutzt die neuen Knoten.

---

### Task 1: Spieltest der Unterseite

**Files:** `NOTES.md` (neuer Abschnitt „Strecken-Editor Teil 14: Versuche Brücken“); Wegwerf-Skripte in `.superpowers/research/teil14-versuche/`

**Interfaces:** Produces: Freigabe oder Stopp für die Unterseite `+0x40`.

- [ ] **Step 1:** Netplay, 2 Teilnehmer, Variante B aus `bau.py`: einer fährt oben, einer unten, dazu mindestens drei Sprünge gegen die Unterseite. Erwartet: `desync 0`, `core_desync 0`, alle Prüfsummen gleich.
- [ ] **Step 2:** Schräge Platte (Rampenstück mit genug Platz, Unterseite waagrecht) quer unterfahren und darunter springen. Erwartet: frei, Kopfstoß.
- [ ] **Step 3:** Über innere Fugen zweier Platten unten hindurchfahren, längs und quer, ohne Sprung. Erwartet: kein Anstoßen.
- [ ] **Step 4:** `state.toml` zurück (`cmp`), Test-Mods weg. NOTES-Abschnitt mit den Belegen aus `teil14-versuche.md` und diesen Ergebnissen. Commit `notes: part 14 bridge spike`.

### Task 2: Abschnittswahl nach `sections.py`

**Files:** Create `tools/mmtrack/sections.py`; Modify `tools/mmtrack/drive.py`; Test `tools/mmtrack/tests/test_drive.py` (nur Verweise)

**Interfaces:** Produces, in `sections.py` mit unveränderten Namen und Signaturen: `_Track(payload, patterns, nodes)`, `_place(track, ring, want, deadly=False)`, `_risk`, `_strays`, `_holds`, `_types`, `_deadly_beside`, `_cell(track, section, point)`, `_real(track, x, y, z)`, `_points(ring, around=0)`, `_inside`, `_within`, `_corner_z`, `_centre`, `_turn`, `_normal`, `_ground` und ihre Konstanten; neu `usable(track, ring) -> [int]`: Sektionen, die `_within` und `_holds` erfüllen und keinen tödlichen Boden haben, in der Reihenfolge von `_place` (`_depth`, dann Nummer).

- [ ] **Step 1:** Reines Verschieben; `drive.py` importiert, was es braucht. Doppelte Konstanten nur zusammenlegen, wenn der Wert gleich ist (`ground.SIDE`/`CORNER_SIDE`).
- [ ] **Step 2:** Test `test_usable_order`: künstliche Strecke mit zwei tragenden Sektionen und einer tödlichen → nur die zwei, nächstes Raster zuerst. Scheitert vor der Funktion, besteht danach.
- [ ] **Step 3:** Beleg: alle Testordner aus `.superpowers/sdd/2026-12-22-strecken-editor-teil13-boeden-untergrund/game/` vor und nach dem Umzug bauen, SHA-256 gleich. Alle Tests und `check`.
- [ ] **Step 4:** Commit `mmtrack: section choice in its own module`.

### Task 3: Blender-Felder

**Files:** Modify `tools/blender/mmtrack_blender/convert.py`, `ops.py`; Test `tools/blender/tests/test_convert.py`, `blender_smoke.py`

**Interfaces:** Produces: `track.json`-Felder `"offen": true` und `"dicke": <int>`; Objekteigenschaften `mm_offen` (0/1) und `mm_dicke` (int).

- [ ] **Step 1:** Tests: `offen` true mit `dicke` 150 übersteht Import und Export; ohne `offen` stehen beide Felder nicht im Export; `mm_offen` 1 ohne `mm_dicke` → `dicke` 100; ganzer Float 150.0 wird 150; die Werte aus Review Focus 4 geben `ConvertError` mit „mm_offen muss 0 oder 1 sein“ bzw. „mm_dicke muss eine ganze Zahl von 20 bis 1000 sein“ (Import: `offen`/`dicke` im Wortlaut des Spec).
- [ ] **Step 2:** Umsetzen in `drive_props`, `drive_from_meshes`, `_build_drive`, `_drive_props`.
- [ ] **Step 3:** Panel: Schalter „Unten offen (Brücke)“; „Dicke“ nur, wenn er an ist. Alte Objekte ohne die Felder: kein Fehler, Schalter aus. Smoke-Test für Rundreise und Panel-Schalter.
- [ ] **Step 4:** Alle Blender-Tests und Smoke; Commit `blender: drivable meshes open below`.

### Task 4: Platten in `drive.py`

**Files:** Modify `tools/mmtrack/drive.py`; Test `tools/mmtrack/tests/test_drive.py`

**Interfaces:**
- Consumes: `sections.py` aus Task 2.
- Produces: `CLEAR = 246`; `clearance(track, ring, thickness) -> int | None` (None = kein Boden darunter); `apply(payload, drive, materials, errors, patterns, nodes, chosen=None)`: hängt an die Liste `chosen` je gebauter Fläche `(where, ring, section, open_entry)` an; `_entries` prüft `offen` und `dicke`.

- [ ] **Step 1:** Tests:
  - Platz 246 → Platte, 245 → Block; schräge Fläche rechnet ab ihrem tiefsten Punkt; Boden mit Stufe zählt an seiner höchsten Stelle; kein Boden → Platte.
  - Platte: Rechteck-z-max = tiefster Punkt + `dicke`; `+0x3C` = 0x44; `+0x40` = 0x44 + 8 × Knotenzahl der Oberseite; Flags der Unterseite Viereck `48 49 4A DF`, Dreieck `08 09 1E`; Ring gegenläufig, Normale z = +4096; Oberflächenwort der Unterseite mit A = 0; `+0x0E` = 0.
  - Block eines `offen`-Eintrags: gleiche Bytes wie derselbe Eintrag ohne `offen`.
  - Fehlermeldungen aus Review Focus 4 im Wortlaut des Spec.
- [ ] **Step 2:** Umsetzen. Ober- und Unterseiten einer Sektion in **einem** `insert.add_polys`-Aufruf einfügen (eine zweite Liste verschiebt die erste). Ohne unsichtbares Viereck als Vorlage (JETSKI) beide Seiten in Dreiecke teilen.
- [ ] **Step 3:** `_check_overlaps`: Text auf „(zwei eigene Böden übereinander gehen nicht).“ ändern, Test anpassen.
- [ ] **Step 4:** Alle Tests, `check`, Ordner ohne `offen` bytegleich. Commit `mmtrack: drivable faces open below`.

### Task 5: Fahrt nachrechnen in `bridge.py`

**Files:** Create `tools/mmtrack/bridge.py`; Test `tools/mmtrack/tests/test_bridge.py`

**Interfaces:**
- Consumes: `sections._Track`, `_cell`, `_real`, `_points`, `usable`, `track.neighbours(a, b)`.
- Produces:
  - `Face(where: str, ring: list, open: bool, deadly: bool, section: int | None)`; `section` fest bei Einträgen ohne `offen` und bei `section` von Hand, sonst None.
  - `groups(faces) -> [[int]]`: zusammenhängende Flächen über geteilte Kanten (`JOIN`, `STEP_WARN`).
  - `choose(track, faces) -> [int | None]`: Sektion je Fläche.
  - `verdict(track, faces, chosen) -> (killed, lonely)`: Mengen von Flächennummern; `killed` = Ausscheiden auf der Fläche oder an ihrer Abfahrt, `lonely` = Flächen in Gruppen ohne Auffahrt.

- [ ] **Step 1:** Tests an künstlichen Strecken:
  - `test_crossing_kills`: Start Knoten 7, Rampenzellen nennen 9 ohne Bit 5, Plattenzellen 9 mit Bit 5 → Platte in `killed`.
  - `test_same_without_bit5`: dieselbe Brücke ohne Bit 5 → `killed` leer.
  - `test_along_the_road`: Zellen 5, 6, 7 mit Bit 5 der Reihe nach unter einer Fläche → `killed` leer (je Fläche gerechnet wäre sie tödlich).
  - `test_exit_kills`: Platte ohne Bit 5 trägt Knoten 2 bis zur Abfahrt, Boden dort nennt 9 mit Bit 5 → `killed`.
  - `test_choice_avoids_death`, `test_choice_needs_search`: Die gierige Wahl scheitert, eine andere Kombination geht → gefunden.
  - `test_gap`: Abstand 8 verbunden, 9 nicht; ohne Auffahrt → `lonely`.
  - `test_start_node_of_nearest_stretch`: Boden am Rampenfuß nennt einen Knoten, der nicht zum nächsten Stück der Linie gehört → zählt nicht als Start.
  - `test_deadly_face`: Flächen mit `deadly` werden nicht betreten und nicht geprüft.
- [ ] **Step 2:** `verdict` umsetzen: Breitensuche über Zustände (Fläche, Punkt, gemerkter Knoten). Punkte je Fläche: `_points` plus Mitte; Schritte zu Nachbarpunkten im 50er-Raster, zwischen Flächen nur bei verbundenen Kanten. Zelle über `_cell`; Knoten ≥ Länge der Linie gilt als fremd.
- [ ] **Step 3:** `choose` umsetzen: Kandidaten aus `usable`; Breitensuche ab den Auffahrten, Gleichstand nach Index; Vorrang wie im Spec; Prüfung mit `verdict`; bei Scheitern weitere Kombinationen in lexikografischer Folge, höchstens `TRIES = 200` je Gruppe. Gruppen ohne `offen`-Fläche überspringen (Sektionen bleiben).
- [ ] **Step 4:** Auswertung über alle 41 Strecken (Wegwerf-Skript, Ergebnis im Bericht): je Kante eine Brücke 500 breit, 400 hoch, Rampe/Platte/Rampe entlang der Linie. Erwartet: höchstens etwa 2 % abgelehnt, jede Ablehnung mit Grund; FIGEIGHT-Kreuzung (x 9750–10250, von Straße 6-7 über 8-9) in `killed`.
- [ ] **Step 5:** Commit `mmtrack: follow the racing-line node over a bridge`.

### Task 6: Einbau in Build und Hinweise

**Files:** Modify `tools/mmtrack/drive.py`, `trackdir.py`; Test `test_drive.py`, `test_trackdir.py`, `test_cli.py`

**Interfaces:**
- Consumes: `bridge.choose`, `bridge.verdict`, `apply(..., chosen)`.
- Produces: `drive.check_bridges(before, chosen, patterns, nodes, errors)`; `before` = Chunk-0-Payload **vor** `drive.apply`, nach `line.retag`.

- [ ] **Step 1:** Tests: FIGEIGHT-artige Kreuzung (synth) → Fehler im Wortlaut des Spec, genau einmal je Eintrag; mit `section` von Hand ebenso; Brücke entlang der Linie baut; geänderte `racing_line` macht aus einer guten eine abgelehnte Brücke und umgekehrt; massiver Eintrag an derselben Stelle bleibt Hinweis; drei Hinweise des Spec erscheinen je einmal; Kanten-Hinweis „wirkt als Wand“ entfällt für Platten und bleibt für Blöcke.
- [ ] **Step 2:** `apply` nimmt für `offen`-Einträge die Sektionen aus `bridge.choose`; Bedingungen und Fehlertexte aus `_place` (Prüfbereich, Halt, tödlich) bleiben.
- [ ] **Step 3:** `trackdir.build`: `before` je Eintrag merken, nach `_apply_racing_line` mit derselben Umnummerierung `check_bridges` aufrufen, nur wenn ein Eintrag `offen` ist.
- [ ] **Step 4:** `step_hints`: Hinweise „kein Platz“, „keine Auffahrt“, „dicke unter 100“.
- [ ] **Step 5:** Belege: 41 Strecken und alle Testordner aus Teil 9 bis 13 bytegleich zu `master`; Bauzeit mit 400 Flächen vorher/nachher; zwei Hash-Seeds → gleiche Bytes. Alle Tests, `check`, Smoke. Commit `mmtrack: build bridges, refuse shortcuts`.

### Task 7: Spieltest gesamt

**Files:** `NOTES.md`; Wegwerfdateien im Arbeitsordner des Plans

- [ ] **Step 1:** Echter Weg Ordner → `build`/`pack` → Spiel, auf RATMAZE1: Rampe/Platte/Rampe als ein Objekt aus Blender; oben, unten, Sprung darunter, seitlich herunter, 30 s mit Rivalen.
- [ ] **Step 2:** Strecke mit Polygonboden unter der Brücke; Rücksetzen auf und unter der Brücke (durch echtes Ausscheiden auf einer tödlichen Fläche).
- [ ] **Step 3:** FIGEIGHT: Die Kreuzung wird abgelehnt. Eine angenommene Brücke dort fahren und die Runde beenden (Fortschritt zählt). Schneller Sprung über die Rampenkante an einer Stelle, an der eine Zelle übersprungen würde: Ergebnis festhalten.
- [ ] **Step 4:** Zwei der abgelehnten gewöhnlichen Brücken aus Task 5 mit umgangener Prüfung fahren: Scheidet die Figur wirklich aus?
- [ ] **Step 5:** Netplay, 2 Teilnehmer, mit der gebauten Brücke: `desync 0`. Aufräumen, NOTES „Teil 14: Belege“, Commit `notes: part 14 in-game evidence`.

### Task 8: Doku und NOTES

**Files:** `docs/strecken-editor.md`, `NOTES.md`, Spec (nur datierte Nachträge)

- [ ] **Step 1:** Abschnitt „Brücken (Teil 14)“: Schritt für Schritt in Blender, Beispiel aus `track.json` (gebaut), Platz und Dicke, schmale Brücken, die Fuge, Sprung an der Rampenkante, fremde Kreuzungen, alle Meldungen; Liste „Noch nicht möglich“ anpassen.
- [ ] **Step 2:** NOTES: Befunde zu z-max + 245, Kopfprüfung, `+0x40`, Originale mit zwei Ebenen, Vorlage TRAIN2 S27 für Teil 15; offene Fragen.
- [ ] **Step 3:** Alle Tests, `check`, Smoke; Commit `docs, notes: part 14`.
