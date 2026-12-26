# Strecken-Editor Teil 17: Ganz neue Strecken – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In Blender eine Linie ziehen, Breite und Farben wählen, bauen: Der Editor macht daraus eine ganz neue, in allen Modi fahrbare Strecke auf dem Platz einer Vorlage.

**Architecture:** Aus Vorlage und `strasse` erzeugt `base.build` eine leere Grundstrecke als `.GT`. `trackdir.original` liefert sie überall dort, wo der Editor heute die Originalbytes liest; alles aus Teil 4 bis 16 arbeitet unverändert darauf. Nur `pack` vergleicht weiter mit der echten Originaldatei.

**Tech Stack:** Python 3 Standardbibliothek, unittest, Blender-Add-on (bpy), Spieltests über den Debug-Server.

**Spec:** `docs/superpowers/specs/2026-12-26-strecken-editor-teil17-neue-strecken-design.md`

**Vorlage zum Abschauen (git-ignoriert, nur lesen):** `.superpowers/research/teil17/` mit `oval.py` (gefahrener Bauer), `oval.md`, `code.md`, `tt.py` (Zielzeit und Geist).

## Global Constraints

- Projekte ohne `strasse` bauen bytegleich zu `master` (a64eb59). `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Deterministisch: gleiche Eingabe → gleiche Bytes auf jedem Rechner. Im Bau nur Grundrechenarten, `Fraction`, `math.isqrt`, `math.sqrt`; kein `sin`, `cos`, `atan2`, `hypot`; keine Abhängigkeit von dict-/set-Reihenfolge.
- Kleineres z ist höher. Böden drehen gegen, Wände im Uhrzeigersinn, sonst halten sie nicht.
- Grenzen der Straße: Breite 400 bis 3000, am Start mindestens 700; Punkte in x und y 500 bis 32 000, in z −20 000 bis 0; Punktabstand höchstens 1024; Steigung höchstens 45°; Runde 12 000 bis 160 000; höchstens 56 Abschnitte, Fahrlinie höchstens 120 Punkte, Rücksetzorte höchstens 255.
- Vorlagen: RATMAZE1 (voreingestellt), SLICDICE, TOYSWEEP, DIY, SK8BOARD, soweit Task 1 sie bestätigt.
- Ein Chunk ohne Inhalt wird weggelassen, nie mit Anzahl 0 geschrieben (Chunk 10, 12, 15). Beide Einträge der `.GT` bekommen denselben neuen Inhalt.
- Formen, Prüfungen und Vorgaben der Straße rechnet nur `tools/mmtrack`, nie das Blender-Add-on: Ein späterer eigenständiger Editor soll dieselben Funktionen nutzen.
- Nur Standardbibliothek in `tools/mmtrack`. Meldungen deutsch, Kommentare und Docstrings englisch wie im Bestand.
- Nie generierten Code ändern; nichts in `psxrecomp/`/`recomp-ui/`; keine Spieldaten committen; vor jedem Commit `.gitignore` und `git status` prüfen (`.claude/` nie committen). Kein Push, kein Merge ohne den Nutzer.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. `export PYTHONPATH=/home/taktloss/Projects/MicroManRecomp/psxrecomp/tools`. Testbefehle: `python3 -m unittest discover -s tools/mmtrack/tests` (nach Dateien geteilt, 6 parallel), `python3 -m unittest discover -s tools/blender/tests`, `timeout 300 blender -b --factory-startup --python-use-system-env --python tools/blender/tests/blender_smoke.py` (→ `SMOKE OK`).
- Prüfungen kurz halten (Wunsch des Nutzers): 1 bis 2 Rennen je Szene, höchstens 2000 Zufallsfälle, eine Schlussprüfung. Befehle etwa eine Minute, höchstens 4 Prozesse, nichts Großes in `/tmp`.

## Ablauf und Parallelität

- Zweig `strecken-editor-teil17-neue-strecken`; parallele Tasks in eigenen Worktrees.
- **Welle A:** Task 1 (Spiel), Task 2 (Form der Straße), Task 3 (Zielzeit und Geist).
- **Tor nach Task 1:** Fahren Figuren nicht glatt über die Naht zweier Abschnitte und hilft auch Überlappen nicht, anhalten und den Nutzer fragen (Ausweg: nur Strecken mit einem Abschnitt). Alles andere passt nur Zahlen und die Vorlagenliste an.
- **Welle B:** Task 4 (Grundstrecke), Task 5 (Weg: Fahrlinie, Rücksetzorte, Kameraflug, Sammelteile), Task 6 (Blender).
- **Welle C:** Task 7 (Zusammenbau), dann Task 8 (Prüfung an Disc und im Spiel) und Task 9 (Doku), Schlussprüfung.
- Nur ein Agent startet das Spiel (offscreen). `state.toml` und beide Speicherkarten vorher sichern und danach vergleichen; `mmtrack.meinestrecke` bleibt unberührt; nur eigene Prozesse beenden.

## Review Focus

1. Der Nutzer löscht den Punkt am Start oder dreht die Kurve um: Die Straße baut weiter, der Start liegt auf einem geraden Stück (Task 2, 5).
2. Der Nutzer verschiebt die Straße, nachdem er Fahrlinie oder Start von Hand geändert hat: Es kommt ein Hinweis, keine Strecke, auf der niemand herumkommt (Task 6, 7).
3. Ein altes Projekt wird mit dem neuen Add-on geöffnet und exportiert: `track.json` bleibt gleich, ohne `strasse` (Task 6).
4. Wände aus: Wer hinausfährt, landet im Fangnetz und kommt zurück, auch von der höchsten Stelle (Task 4, 8).
5. Eine Brücke oder ein Hindernis auf der neuen Straße: bestehende Prüfungen sehen Boden und Wände der Grundstrecke wie die eines Originals (Task 7).

---

### Task 1: Offene Punkte im Spiel

**Files:** nur git-ignoriert: Kopie von `oval.py` und Fahrskripten in `.superpowers/research/teil17/tor/`, Ergebnis `.superpowers/research/teil17-tor.md`

- [ ] **Step 1: Naht.** Das Oval in 3 Abschnitten. Ein Rennen über 90 s, dazu 10 langsame und 10 schnelle Fahrten über jede Naht, je zur Hälfte am Rand; 5 Sprünge auf der Naht. Erwartet: niemand hängt, fällt oder verliert den Boden. Sonst dieselbe Szene mit Böden, die 100 in den nächsten Abschnitt reichen.
- [ ] **Step 2: Gefälle.** Knicke von 5°, 10°, 15°, 20° und 30° hinauf und hinab, dazu eine Kuppe aus Stücken zu je 5°. Je Knick 5 Fahrten mit vollem Tempo: Abheben, Hängen, Tempo danach. Festhalten: ab welchem Knick ein Hinweis nötig ist und wie fein eine Steigung zu teilen ist.
- [ ] **Step 3: Zweikampf** auf dem Oval, ein Match mit 5 Figuren: Start, gemeinsames Rücksetzen, Ende.
- [ ] **Step 4: Vorlagen.** Das Oval auf SLICDICE, TOYSWEEP, DIY, SK8BOARD, je ein Rennen über 60 s mit Bild. Notieren: Fangnetz ohne Kopie aus RATMAZE1 möglich? Welche Fläche aus Chunk 10 taugt als Hintergrund? Welche Materialnummer ist normaler Boden?
- [ ] **Step 5: Sichtbare Einträge.** Zähler zu `0x80028078` lesen: Oval, und ein Oval mit doppelt so vielen Flächen je Länge. Festhalten: Einträge je 1000 Länge im Bild und ab wann Teile fehlen.
- [ ] **Step 6:** Zahlen und Urteil je Punkt in `teil17-tor.md`; aufräumen und vergleichen.

### Task 2: Form der Straße

**Files:**
- Create: `tools/mmtrack/road.py`, `tools/mmtrack/tests/test_road.py`

**Interfaces:**
- Produces:
  - `road.RoadError(Exception)` mit `messages: list[str]`.
  - `road.Road`: `points: list[(x, y, z, breite)]`, `left`, `right: list[(x, y, z)]` (Ränder je Punkt), `length: Fraction`, `at(s) -> (x, y, z)`, `way(s) -> (dx, dy)` (Richtung auf 4096 genormt, ganze Zahlen), `width(s) -> int`.
  - `road.read(strasse: dict) -> Road`: prüft alles aus „Prüfungen“ im Spec, sonst `RoadError` mit allen Meldungen, jede mit Punktnummer und Ort.
  - `Road.floors() -> list[(i, ring)]`: Bodenflächen je Stück `i`, eben oder in zwei Dreiecke geteilt, gegen den Uhrzeigersinn.
  - `Road.walls() -> list[(i, side, ring, low, high)]`: Wandstücke, 100 dick, konvex, im Uhrzeigersinn, nur für eingeschaltete Seiten; `low`/`high` decken beide Enden des Stücks ab.
  - `road.oval() -> dict`: das `strasse`-Feld einer neuen Strecke, als feste Zahlen im Quelltext (Maße des Vorversuchs, Runde etwa 27 500).

Rand eines Punktes: halbe Breite entlang der Winkelhalbierenden der Nachbarstücke, so dass die Straße in der Kurve nicht schmaler wird. Der Start liegt auf dem geradesten Stück, das mindestens 700 breit und 900 lang ist; Punkt 0 der Straße bestimmt nur die Richtung und die Suche ab dort.

- [ ] **Step 1: Tests.** `test_oval_is_valid`; `test_edges_meet` (jeder Rand eines Stücks ist der Rand des nächsten, auch beim Schließen); `test_width_in_a_bend` (90°-Kurve, Abstand quer zu beiden Stücken gleich der Breite, Abweichung ≤ 2); `test_turning` (Böden gegen, Wände im Uhrzeigersinn, auch bei umgedrehter Punktfolge); `test_slope_is_split` (verwundenes Viereck → 2 ebene Dreiecke); `test_start_on_straight` (Punkt 0 in einer Kurve; Punkt 0 gelöscht).
- [ ] **Step 2: Tests der Fehler,** je einer, mit Ort in der Meldung: zu schmal, zu breit, am Start zu schmal, Innenrand überschlägt sich, zu steil, zwei Teile zu nah (auch bei verschiedener Höhe), Punkt außerhalb, Runde zu kurz und zu lang, Punktabstand über 1024, weniger als 8 Punkte, kaputtes JSON (Text statt Zahl, `true`, fehlendes Feld). Zwei Fehler zugleich: beide Meldungen.
- [ ] **Step 3:** Laufen lassen, FAIL; `road.py` schreiben; PASS.
- [ ] **Step 4:** Commit `mmtrack: a road from a closed line`.

### Task 3: Zielzeit und Geist

**Files:**
- Create: `tools/mmtrack/ghost.py`, `tools/mmtrack/tests/test_ghost.py`
- Modify: `tools/mmtrack/pack.py`, `tools/mmtrack/tests/test_pack.py`

**Interfaces:**
- Consumes: `gt.RacingNode` (`x, y, z, next, distance`).
- Produces:
  - `ghost.target(length, track) -> int`: Hundertstelsekunden, Länge / 1700, SK8BOARD / 1780, auf 4 gerundet.
  - `ghost.build(stock_tt: bytes, nodes, target: int) -> bytes`: neue `.TT`, gleich groß; Eintrag 0 mit `target`, Eintrag 1 mit `target × 1,18`, auf 4 gerundet; `GhostError`, wenn einer über 9600 liegt.
  - `pack.pack(..., ghost=None)`: `ghost = (DiscFile, stock_bytes, new_bytes)` fügt ein zweites `[[overlay]]` für die `.TT` hinzu, bei beiden Paketarten (Overlay und Plugin).

- [ ] **Step 1: Tests `ghost`** an einer künstlichen `.TT`: Zahl der Proben × 40 ms = Zielzeit; Probe 0 am Punkt 0; gleicher Abstand der Proben auf der Linie (±8, das Raster des Formats); Größe und Kopf unverändert; 9600 geht, 9604 nicht; `target(27536, "RATMAZE1") == 1620`.
- [ ] **Step 2: Tests `pack`:** ohne `ghost` bytegleich zu heute; mit `ghost` zwei Overlays mit Prüfsummen; Plugin-Paket mit `ghost`; falsche Größe → `PackError`.
- [ ] **Step 3:** FAIL sehen, umsetzen, PASS. Prüfen, dass der Mod-Lader Plugin und Overlay in einem Paket annimmt (docs `psxrecomp/docs/MOD_PACKAGES.md`); wenn nicht, melden.
- [ ] **Step 4:** Commit `mmtrack: target time and ghost for a new track`.

### Task 4: Grundstrecke

**Files:**
- Create: `tools/mmtrack/base.py`, `tools/mmtrack/cells.py`, `tools/mmtrack/tests/test_base.py`, `tools/mmtrack/tests/test_cells.py`

**Interfaces:**
- Consumes: `road.Road`; `ownsection`, `insert`, `objects`, `drive._carrier`, `drive.surface_word`, `drive.cap_chain`, `visual`; Ergebnisse aus Task 1 (Naht, Vorlagen).
- Produces:
  - `base.TEMPLATES: dict[str, Template]`: Materialnummer des Bodens, Hintergrundfläche aus Chunk 10, Kameravoreinstellung.
  - `base.build(stock: bytes, strasse: dict) -> bytes`: fertige `.GT` der leeren Grundstrecke; `road.RoadError` bei Fehlern und unbekannter Vorlage.
  - `cells.label(payload, nodes) -> bytes`: setzt Byte 2 jeder Zelle der Straßenabschnitte. Regel: das nächste Linienstück; ab 400 vor seinem Endpunkt der übernächste Punkt.
  - Ruft aus Task 5 auf: `course.line(road)`, `course.respawns(road, stock_payload)`, `course.flight(road)`, `course.items(road, strasse, stock_payload)`. Bis Task 5 fertig ist, mit Attrappen gleicher Form.

Aufbau von Chunk 0: Abschnitt 0 ist das Fangnetz (unendliche Ebene Typ 2, tödliches Zellmuster, 1500 unter dem tiefsten Punkt, Raster über die ganze Strecke plus 4000), danach Straßenabschnitte von höchstens 16 000 Länge. Fehlt das tödliche Muster in Chunk 20, wird es angehängt.

- [ ] **Step 1: Tests `cells`:** Oval mit 26 Punkten: Die Zelle jedes Punktes nennt den nächsten; Nachbarzellen nennen denselben oder benachbarte Punkte; gegen den Uhrzeigersinn genauso.
- [ ] **Step 2: Tests `base`** an der künstlichen Strecke der vorhandenen Tests: Fangnetz unter jedem Straßenpunkt; jede Bodenfläche liegt im Raster ihres Abschnitts; beide Einträge gleich; Chunks 12, 15 fehlen, 10 fehlt oder hat Anzahl 1; Chunk 18, 14, 4, 5, 21, 13 unverändert; Kacheln im VRAM unverändert; `gt.read(base.build(...))` und `spatial.build` ergeben dieselben Bytes; zweimal bauen → gleich.
- [ ] **Step 3: Test Fahrt:** `ground.Ground(payload).column` findet auf 50 Orten je Straßenstück genau den Straßenboden; `laps` findet für die Linie und ±(halbe Breite − 100) keine fehlende Nummer.
- [ ] **Step 4:** FAIL sehen, umsetzen, PASS.
- [ ] **Step 5:** Commit `mmtrack: an empty base track from a template and a road`.

### Task 5: Weg: Fahrlinie, Rücksetzorte, Kameraflug, Sammelteile

**Files:**
- Create: `tools/mmtrack/course.py`, `tools/mmtrack/tests/test_course.py`

**Interfaces:**
- Consumes: `road.Road` (`at`, `way`, `width`, `length`), `respawn.ENTRY`, `gt.RacingNode`.
- Produces:
  - `course.line(road) -> list[gt.RacingNode]`: Punkt 0 185 hinter dem Start; Abstand etwa 1000, in Kurven enger (mindestens 500), 14 bis 120 Punkte; Entfernungen wie im Bestand (Knoten 0 trägt die Rundenlänge).
  - `course.respawns(road, stock) -> (bytes, count)`: Eintrag 0 = Start (Aufstellung 3), dann etwa alle 2500 sortiert, letzter = fliegender Start 1560 vor der Startlinie.
  - `course.flight(road) -> bytes`: Chunk 19, eine Bahn, 6 bis 12 Schlüsselpunkte, endet am Start.
  - `course.items(road, strasse, stock) -> (bytes, count) | None`: `teile` aus `strasse`; fehlt das Feld, 10 Stück gleichmäßig verteilt; leere Liste → `None` (Chunk weglassen). `course.default_items(road, stock) -> list[dict]` für Blender.

- [ ] **Step 1: Tests:** Punkte liegen auf der Straße (Abstand zur Mitte ≤ 2); Abstände und Anzahl in den Grenzen, auch bei 12 000 und 160 000 Länge; alle 8 Startplätze liegen auf der Straße, 40 vom Rand; Rücksetzorte aufsteigend, höchstens 255; Flug: erster gleich letzter Punkt, alle Werte passen in s16; Sammelteile auf der Straße, unbekannte Art → Meldung.
- [ ] **Step 2:** FAIL sehen, umsetzen, PASS.
- [ ] **Step 3:** Commit `mmtrack: line, respawn places, flight and items from a road`.

### Task 6: Blender

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py`, `ops.py`, `tools/blender/tests/test_convert.py`, `blender_smoke.py`

**Interfaces:**
- Consumes: `road.read`, `Road.floors`, `Road.walls`, `road.oval`, `course.default_items`, `trackdir.new` (Task 7; bis dahin Attrappe).
- Produces:
  - `convert.road_to_curve(strasse) -> list[(co, radius)]`, `convert.road_from_curve(samples, props, errors) -> dict`: Umrechnung der abgetasteten Kurve in `punkte`; Punkte, die auf einer Geraden liegen, werden bis 1024 zusammengefasst; ganze Zahlen.
  - `convert.keep_road(j, new_punkte) -> bool`: unveränderte Kurve → alte Punkte Zahl für Zahl behalten.
  - Operatoren `mmtrack.new_track` („Neue Strecke …“) und `mmtrack.update_road` („Straße aktualisieren“); Einstellungen als Eigenschaften der Kurve; Vorschau-Netz gesperrt und ohne Export; Sammelteile als Empties.

- [ ] **Step 1: Tests `convert`:** hin und zurück unverändert; Kurve verschoben; Punkt gelöscht; offene Kurve → Meldung; Radius 0 → Meldung; Projekt ohne `strasse` ergibt dasselbe `track.json` wie vorher; Szene mit zwei Straßen → Meldung.
- [ ] **Step 2:** FAIL sehen, `convert.py` umsetzen, PASS.
- [ ] **Step 3: `ops.py`:** Operatoren, Panel, Vorschau; Export und Bau aktualisieren die Vorschau. Fahrlinie und Start nur in `track.json` schreiben, wenn sie gegenüber der Automatik geändert sind. Liegen sie nach einer neuen Form neben der Straße: Warnung mit Rat, sie zurückzusetzen, dazu ein Knopf „Fahrlinie und Start automatisch“.
- [ ] **Step 4: Kurztest in Blender:** neue Strecke anlegen, Punkt verschieben, Breite ändern, exportieren, wieder importieren, Hindernis daraufstellen, exportieren. `SMOKE OK`.
- [ ] **Step 5:** Commit `blender: new tracks from a curve`.

### Task 7: Zusammenbau

**Files:**
- Modify: `tools/mmtrack/trackdir.py`, `cli.py`, `tools/blender/mmtrack_blender/ops.py` (nur `original`, `_original_bytes`, `build`), Tests `test_trackdir.py`, `test_cli.py`

**Interfaces:**
- Consumes: alles Vorige.
- Produces:
  - `trackdir.original(stock: bytes, j: dict) -> bytes`: ohne `strasse` die Eingabe selbst, sonst `base.build`; je Eingabe einmal gerechnet und gemerkt. `RoadError` wird `BuildError`.
  - `trackdir.new(template, stock, disc_sha256, out_dir)`: legt einen Streckenordner mit `road.oval()` an.
  - `mmtrack new CUE VORLAGE ORDNER`.
  - Alle Stellen in `cli.py` und `ops.py`, die heute Originalbytes an `build`, `line`, `stand`, `start`, `crossings` geben, rufen `trackdir.original`; `pack` bekommt weiter die echte Datei und dazu `ghost`.

- [ ] **Step 1: Tests:** `test_new_builds` (`new`, dann `build`, dann `pack`); ohne `strasse` dieselben Bytes und dasselbe Objekt; `strasse` mit nicht leeren `lists` → Meldung; Hindernis auf der Straße, Brücke quer über die Straße, Bild auf der Wand, verschobener Start, Fahrlinie mit Umweg: je ein Bau; Meldungen aus `road` kommen als `BuildError`; Hinweise zu Rekorden, zu starkem Knick und zu vielen sichtbaren Einträgen (Zahlen aus Task 1).
- [ ] **Step 2:** FAIL sehen, umsetzen, PASS.
- [ ] **Step 3:** Alle vier Prüfungen; Exporte und vorhandene Projekte bytegleich.
- [ ] **Step 4:** Commit `mmtrack: build entirely new tracks`.

### Task 8: Prüfung an der Disc und im Spiel

**Files:** nur git-ignoriert: `.superpowers/research/teil17/`; Bericht im Arbeitsordner des Plans

- [ ] **Step 1: Rechnung.** 2000 zufällige Straßen (Seed 17) auf den fünf Vorlagen: Bau oder Meldung, nie Absturz; Fangnetz unter jedem Punkt; keine fehlende Nummer auf der Linie und bis 100 vor dem Rand; alles in den Grenzen des Spiels.
- [ ] **Step 2: Bytes.** 41 Exporte und die Projekte aus Teil 16 gleich wie auf `master`.
- [ ] **Step 3: Spiel, aus Blender gebaut.** (a) Oval auf jeder Vorlage, je ein Rennen über 60 s. (b) Große Strecke, Runde etwa 60 000, mit Gefälle, engen Kurven, wechselnder Breite, einem Stück ohne Wand: zwei Rennen über 120 s. (c) Dieselbe mit Brücke, Hindernis mit Umweg, Bild auf der Straße: ein Rennen. (d) Zeitfahren Turnier und Rennen. (e) Zweikampf mit 5 Figuren. (f) Netplay mit 2 Teilnehmern, Rollback und Delay. Erwartet: Runden zählen für alle, niemand hängt länger als 5 s, niemand fällt endlos, Prüfsummen gleich.
- [ ] **Step 4:** Bilder: Strecke von oben, Rennen, Brücke. Aufräumen und vergleichen (auch die Speicherkarten).

### Task 9: Dokumentation

**Files:** `docs/strecken-editor.md`, `NOTES.md`, `TESTS.md`, Spec (Nachträge)

- [ ] **Step 1: Anleitung:** Abschnitt „Ganz neue Strecke (Teil 17)“: in fünf Schritten zum ersten Rennen, Einstellungen, Meldungen mit Abhilfe, Rekorde und eigene Speicherkarte, Grenzen, was belegt ist. „Ganz neue Strecken sind noch nicht möglich“ an beiden Stellen ersetzen.
- [ ] **Step 2: NOTES.md:** Belege aus Vorversuch, Tor und Spieltest mit Zahlen; Chunk-Tabelle „behalten / neu / weglassen“; Format der `.TT`; Offenes unter „Offene Fragen“. TESTS.md: Punkte für neue Strecken.
- [ ] **Step 3:** Commit `docs, notes: part 17`.
