# Strecken-Editor Teil 15: Kreuzungen – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Brücken über fremde Teile der Strecke bauen: Der Build gibt ihnen bei Bedarf einen eigenen Abschnitt, erlaubt Umwege und Verbindungen mit verlegter Fahrlinie und lehnt Abkürzungen ab.

**Architecture:** Der Build läuft zuerst wie in Teil 14. Scheitert eine offene Brücke an den vorhandenen Abschnitten, wiederholt `trackdir.build` den ganzen Bau mit einem eigenen Abschnitt für sie. `ownsection.py` baut die Bytes des Abschnitts, `crossing.py` misst die Wege und bestimmt den Punkt jeder Zelle; `drive`, `decor` und `trackdir` werden nur um die Übergabe erweitert.

**Tech Stack:** Python 3 Standardbibliothek, unittest, Blender-Add-on (bpy), Spieltests über den Debug-Server.

**Spec:** `docs/superpowers/specs/2026-12-24-strecken-editor-teil15-kreuzungen-design.md`

## Global Constraints

- Alles, was auf `master` (5fb3a1f) baut, baut bytegleich, mit denselben Hinweisen. `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Deterministisch: gleiche Eingabe → gleiche Bytes (Netplay); nur ganze Zahlen/`Fraction`, keine Abhängigkeit von dict-/set-Reihenfolge.
- Nur Standardbibliothek in `tools/mmtrack`. Meldungen auf Deutsch, Präfix `Befahrbar <name>: `, Wortlaut aus dem Spec. Kommentare und Docstrings englisch wie im Bestand.
- Keine neuen Felder in `track.json` oder Blender.
- Höchstens 56 Sektionen je Strecke; Zellen 512 × 512, 300 Rand; Abkürzung = Ersparnis > ein Viertel **und** > 500 Einheiten.
- Zellbytes: 0 = 0, 1 = 0x10, 2 = Punkt, 3 = 0, 4 = Kamera der Straße, 5 = 0, 6 = 1, 7 = Material der Straße.
- Beide Einträge der `.GT` bekommen dieselben Abschnitte; Punkte, Kamera und Material je Eintrag.
- Nie generierten Code ändern; nichts in `psxrecomp/`/`recomp-ui/`; keine Spieldaten committen; vor jedem Commit `.gitignore` und `git status` prüfen (`.claude/` nie committen).
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. Testbefehle: `python3 -m unittest discover -s tools/mmtrack/tests`, `python3 -m unittest discover -s tools/blender/tests`, `timeout 300 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py` (→ `SMOKE OK`). `CUE="$HOME/dumps/Micro Maniacs(Europe)(En,Fr,De,Es,It)/Micro Maniacs (Europe) (En,Fr,De,Es,It).cue"`.

## Ablauf und Parallelität

- **Welle A (parallel, Task 2 und 3 in eigenen Worktrees):** Task 1 (Spiel, Vorprobe), Task 2 (`ownsection.py`), Task 3 (`crossing.py`).
- **Tor nach Task 1:** Trägt eine unsichtbare Kreuzung nicht oder stört das Kamerabyte, zuerst Ursache und Abhilfe klären; ändert die Abhilfe den Entwurf, den Nutzer fragen.
- **Welle B:** Task 4 (Einbau), danach Task 5 (Prüfung an der Disc).
- **Welle C:** Task 6 (Spieltest) und Task 7 (Doku), dann Gesamtprüfung.
- Nur ein Agent startet das Spiel.

## Review Focus

1. Rampen als eigenes Objekt ohne `offen`: Wird auf ihnen ausgeschieden, kommt der Rampen-Text, nie ein stiller Durchlass (Task 4).
2. Drei Auffahrten, Linie nur über zwei: Der dritte Ast ist eine Abkürzung und wird abgelehnt (Task 3).
3. Zwei getrennte Kreuzungen in einem Projekt, eine scheitert erst, wenn die andere gelöst ist: beide werden gebaut, der Bau endet sicher (Task 4).
4. Brücke über die Naht der Runde (letzter Punkt → Punkt 0) und Strecken mit Abzweigung (`b` ≠ −1): richtige Punkte, kein Absturz (Task 3).
5. Brücke ohne brauchbare Auffahrt, deren Fläche kein Abschnitt trägt: die alte Meldung, kein Abschnitt ohne Punkte (Task 4).

---

### Task 1: Vorprobe im Spiel

**Files:** Wegwerfdateien unter `.superpowers/research/teil15-versuche/`; Ergebnis in `.superpowers/research/teil15-versuche.md` (beide git-ignoriert)

Offen aus dem Vorversuch, beides trägt der Entwurf als Annahme. Szene `u` auf FIGEIGHT, gebaut mit `bau15.py`.

- [ ] **Step 1:** Szene `u` **unsichtbar**: Im Zeichenraster der neuen Sektion liegt nur ein unsichtbares Dreieck (Art 0, Ecken = die ersten drei der ersten Fläche), keine sichtbaren Flächen. 5 Fahrten hin, 5 zurück, 5 unten durch. Erwartet: alle leben, Kontakt bleibt.
- [ ] **Step 2:** Szene `u` sichtbar, Byte 4 und 7 aller Zellen von der Zelle der echten Straße an der ersten Auffahrt. 3 Fahrten mit Bildern. Erwartet: ruhige Kamera wie mit 0; sonst Bilder beider Fassungen ablegen.
- [ ] **Step 3:** Szene `v2` **ohne** eigenen Abschnitt (`section=0`): 5 hin, 5 zurück. Der Build nimmt für diese Brücke genau diesen Weg.
- [ ] **Step 4:** Aufräumen (`state.toml` zurück, eigene Prozesse beenden), Ergebnis mit Zahlen festhalten.

### Task 2: Der eigene Abschnitt (`ownsection.py`)

**Files:**
- Create: `tools/mmtrack/ownsection.py`
- Test: `tools/mmtrack/tests/test_ownsection.py`

**Interfaces:**
- Consumes: `insert.add_to_cell`, `spatial.sections`, `line.NO_NODE`.
- Produces:
  - `CELL = 512`, `MARGIN = 300`, `MOST = 56`
  - `append(payload: bytes, rings: list, first: gt.Poly) -> (bytes, int)`: Strecke mit einer neuen letzten Sektion um die Ringe und ihre Nummer. `first` ist das unsichtbare Dreieck, das als erste Polygonliste in der Rasterzelle seiner Mitte liegt. `gt.FormatError`, wenn es mehr als `MOST` Sektionen würden.
  - `lattice(rings) -> (x0, y0, nx, ny)`: Weltkoordinate der Ecke des zweiten Rasters und Zahl der Zellen; Zelle eines Punktes = `((x - x0) // CELL, (y - y0) // CELL)`.
  - `label(payload: bytes, section: int, nodes: list, camera: int, material: int) -> bytes`: `nodes` zeilenweise (`iy * nx + ix`), schreibt Bytes 2, 4 und 7.

Aufbau genau wie `sektion()` und `anhaengen()` in `.superpowers/research/teil15-versuche/bau15.py`: Kopf 0xCC, Zeichenraster 2048 um die Hülle, `+0x14` = nx·ny, Einheitsdrehung, Versatz `+0x50` = −Ecke, Ecken `+0x5C` = Hülle, `+0x9C` 2048, `+0xA4` 0x7FFFFFFC, `+0xA8` 0x1000, `+0xAA` 0, `+0xC0` 0 (Ebene auf der höchsten Fläche), `+0xC2` 1, `+0xC4` 0. Zellen anfangs `00 10 FF 00 00 00 01 00`. `count` des Chunks erhöht der Aufrufer.

- [ ] **Step 1: Tests schreiben** (Strecken aus `synth`/`test_drive._section`), je einer für:
  - `test_header`: `+0xC4 == 0`, `+0xC2 == 1`, `u32(+0x14) == nx * ny` bei einer Brücke von 1000 × 5000 (Zeichenraster 1 × 3), Ecken = Hülle, Drehung = Einheit.
  - `test_previous_last_section_gets_its_size`: Strecke, deren letzte Sektion bei `+0x00` 0 hat: danach steht dort ihre echte Länge, `spatial.sections` liefert eine Sektion mehr, alle früheren Bytes sind sonst gleich.
  - `test_lattice`: Hülle (1000, 1000)–(3000, 1500) → `(700, 700, 6, 3)`.
  - `test_cells_wait_for_label`: `line.retag` mit einer umnummerierten Linie lässt die neuen Zellen auf 0xFF; nach `label` stehen Punkt, Kamera, Material an ihrem Platz und die übrigen Bytes sind `0, 0x10, 0, 0, 1`.
  - `test_takes_a_floor`: `drive.apply` mit einem Eintrag `section` = neue Nummer baut ohne Fehler, obwohl nur `first` darin liegt; `gt.Geometry` liest die Strecke danach und gibt sie bytegleich zurück.
  - `test_cell_found_by_the_build`: `sections._cell` eines Punktes auf der Fläche nennt den Punkt aus `label`, auch in der Randzelle; 301 außerhalb der Hülle nicht mehr.
  - `test_most`: 55 Sektionen → geht, 56 → `gt.FormatError`.
- [ ] **Step 2:** `python3 -m unittest discover -s tools/mmtrack/tests -p test_ownsection.py` → scheitert (Modul fehlt).
- [ ] **Step 3:** Modul schreiben.
- [ ] **Step 4:** Alle mmtrack-Tests → OK.
- [ ] **Step 5:** Commit `mmtrack: a section of its own for a bridge`.

### Task 3: Wege messen und Zellen beschriften (`crossing.py`)

**Files:**
- Create: `tools/mmtrack/crossing.py`
- Modify: `tools/mmtrack/bridge.py` (`_Ride.blind` → gemeinsame Aufteilung in Auffahrten)
- Test: `tools/mmtrack/tests/test_crossing.py`, `tools/mmtrack/tests/test_bridge.py`

**Interfaces:**
- Consumes: `bridge._Ride(track, faces)` mit `points`, `near`, `ports`, `starts`, `exits`, `_height`; `sections._Track`, `sections._cell`; `line.walk`; Fahrlinie `nodes` mit `next` und `b`.
- Produces:
  - `bridge._Ride.places(group) -> [[(face, point)]]`: die Läufe zusammenhängender Außenpunkte am Boden, sortiert; `blind` benutzt sie und liefert dasselbe wie bisher.
  - `crossing.Way(NamedTuple)`: `face: int, point: (x, y), z: int, node: int`
  - `crossing.ways(ride, group) -> [Way]`: je Auffahrt mit Punkt der Startpunkt, der der Mitte aller ihrer Startpunkte am nächsten liegt (Gleichstand: kleinster). Auffahrten ohne Punkt fehlen.
  - `crossing.over(ride, group, a: Way, b: Way) -> int` und `crossing.along(nodes, a: Way, b: Way) -> int`: Längen in 3D, abgerundet; `over` ist `None`, wenn kein Weg besteht.
  - `crossing.is_shortcut(line: int, over: int) -> bool`: `4 * (line - over) > line and line - over > 500`.
  - `crossing.shortcut(ride, group) -> (int, int) | None` (später entfernt, nur Tests nutzten es; der Build nimmt `forbidden` und `numbers`): Nummern der beiden Punkte des ersten verbotenen Paars, wie in den Meldungen zur Ideallinie **ab 1 in der Reihenfolge von `racing_line`** (`line.walk`, bei Abzweigung Knotennummer + 1).
  - `crossing.labels(ride, group, lattice) -> [int]`: Punkt jeder Zelle, zeilenweise.
  - `crossing.look(track, way) -> (camera, material)`: Bytes 4 und 7 der Zelle des echten Bodens an der Auffahrt (dieselbe Zelle, deren Punkt `starts` nennt).

**Verfahren (festgelegt):**
- `over`: kürzester Weg (Dijkstra) über die Punkte `ports` der gemeinsamen Kanten; innerhalb einer Fläche die gerade Strecke in 3D, der Wechsel der Fläche kostet 0.
- `along`: Beide Auffahrten auf das nächste Linienstück projizieren, das an ihrem Punkt oder dessen Nachbarn liegt; dann kürzester Weg im Graphen der Linie (`next` und `b`, beide Richtungen).
- `labels`: Jeder Brückenpunkt der Gruppe fällt in eine Zelle des Rasters (auch außerhalb der Grenzen weitergezählt, für Rampen ohne `offen`). Zellen sind benachbart, wenn benachbarte Punkte in ihnen liegen. Punkte der Linie werden zu ganzen Zahlen: vom Punkt der ersten Auffahrt aus im Ring `next` auf dem kürzeren Weg gezählt, halber Ring → vorwärts. **Feste Zellen:** solche, in denen ein Linienstück höchstens 50 neben (x/y) und weniger als 246 über oder unter einem Brückenpunkt verläuft → Ende des nächsten Stücks; sonst Zellen mit Startpunkten → deren Punkt (kleinster Startpunkt der Zelle). Alle anderen: `f = (max(f_t - d_t) + min(f_t + d_t)) // 2`, über alle festen Zellen t mit Abstand `d_t` in Zellen; so liegen Nachbarn nie mehr als eins auseinander. Zellen ohne Brückenpunkt übernehmen die nächste Zelle mit einem (größerer der beiden Achsabstände, Gleichstand: kleinste (iy, ix)). Am Ende modulo Ring.

- [ ] **Step 1: Tests schreiben**
  - `test_is_shortcut`: (8000, 6000) nein, (8000, 5999) ja, (1000, 500) nein, (1000, 499) ja, (5000, 7000) nein.
  - `test_along`: Quadrat 0/10000 mit 4 Punkten; von (5000, 0) nach (5000, 10000) = 20000; von (1000, 0) nach (0, 1000) = 2000 über Punkt 0; zwei Stellen auf demselben Stück = ihr Abstand; mit einer Abzweigung `b` als kürzerem Weg zählt dieser.
  - `test_over`: ebene Platte 2000 lang = 2000; Rampe/Platte/Rampe aus `test_bridge` = Summe der schrägen Längen (± 2); getrennte Flächen `None`.
  - `test_ways`: `up_ramp`/`plate`/`down_ramp` → 2 Auffahrten mit den Punkten des Bodens dort.
  - `test_detour`, `test_connection_without_line`, `test_connection_with_line`: Linie hin auf y 1000 und zurück auf y 11000 (Punkte alle 1000). Brücke von der ersten Straße zurück auf dieselbe → `None`; Brücke quer von y 1000 nach y 11000 bei x in der Mitte → das Paar ihrer Punkte; mit der Linie darüber → `None`.
  - `test_third_way`: Linie über A–B, dritter Ast nach C auf der ausgelassenen Straße → Paar mit C.
  - `test_labels_detour`: gleiche Punkte an beiden Auffahrten → alle Zellen dieser Punkt; benachbarte 7 und 8 → nur 7 und 8.
  - `test_labels_count_through`: Auffahrten 7 und 11, zwanzig Zellen → entlang der Brücke 7, 8, 9, 10, 11 in dieser Folge, benachbarte Zellen höchstens eins auseinander.
  - `test_labels_follow_the_line` (Szene wie `v2`: Zellen 8, 9, 10 entlang der Linie) und `test_labels_over_the_start`: Auffahrten n−1 und 1 → …, n−1, 0, 1.
  - `test_labels_margin`, `test_labels_with_solid_ramps` (Rampen nicht im Raster) und `test_same_in_every_run` (Prozess mit anderem `PYTHONHASHSEED`, wie in `test_bridge`).
  - `test_verdict_agrees`: Sektion aus einem Testhelfer mit diesen Zellen, `bridge.verdict` → niemand scheidet aus (Umweg, Durchzählen, mit Linie).
  - In `test_bridge.py`: `test_places` (zwei Enden → 2 Läufe; Lauf über eine gemeinsame Kante → 1). Alle vorhandenen `blind`-Tests bleiben unverändert grün.
- [ ] **Step 2:** `python3 -m unittest discover -s tools/mmtrack/tests -p test_crossing.py` → scheitert (Modul fehlt).
- [ ] **Step 3:** `places` herausziehen, `crossing.py` schreiben.
- [ ] **Step 4:** Alle mmtrack-Tests → OK. Laufzeit für 20 Flächen à 600 × 500 messen: unter 5 s.
- [ ] **Step 5:** Commit `mmtrack: ways over a bridge and the nodes of its cells`.

### Task 4: Einbau in den Build

**Files:**
- Modify: `tools/mmtrack/drive.py`, `tools/mmtrack/decor.py`, `tools/mmtrack/sections.py` (Text „liegt außerhalb der Strecke.“ als Konstante `OUTSIDE`), `tools/mmtrack/trackdir.py`
- Test: `tools/mmtrack/tests/test_drive.py`, `test_decor.py`, `test_trackdir.py`

**Interfaces:**
- Consumes: Task 2 `append`, `lattice`, `label`; Task 3 `ways`, `shortcut`, `labels`, `look`.
- Produces (Nummer = Platz der Fläche in der Liste, die `chosen` heute füllt):
  - `drive.Own(NamedTuple)`: `payload: bytes` (mit den leeren Sektionen), `sections: {Nummer: Sektion}`
  - `drive.apply(payload, drive, materials, errors, patterns, nodes, chosen=None, own=None, lost=None)`. Alle Flächen ohne eigenen Abschnitt werden wie bisher auf `payload` gewählt, also ohne die neuen Sektionen zu sehen; gebaut wird in `own.payload`. `lost`: dict, bekommt statt eines Fehlers `{Nummer: Meldung}` für Flächen mit `offen`, ohne `section`, nicht tödlich, die `_place` ablehnt (außer `OUTSIDE`).
  - `drive.check_bridges(before, chosen, patterns, nodes, errors, own=(), lost=None)`: `own` = Nummern aller Flächen in Brücken mit eigenem Abschnitt. Dort ist jedes Ausscheiden ein Fehler. Sonst geht Ausscheiden auf offenen Flächen ohne `section` nach `lost`, wenn es übergeben ist.
  - `drive.bridges(entries, numbers) -> [(group, own numbers, Meldung oder None)]`: zu den Nummern die ganzen Brücken (`bridge.groups`); `own numbers` = nicht tödliche Flächen aus Einträgen mit `offen`; Meldung, wenn eine davon `section` hat.
  - `decor.apply(..., into=None)`: `{(k, i): Sektion}` für Fläche i (ab 0) des k-ten Eintrags von `drawn`; `drive.drawn_into(entries, own.sections) -> dict` liefert es für die Flächen, die Boden werden. Seiten und Unterseiten bleiben bei `section_of`.

**Ablauf in `trackdir.build`:** Der heutige Rumpf wird `_build(..., crossings)`; `build` wiederholt ihn, solange neue Brücken nach `lost` kommen, und nimmt sie jeweils dazu. Andere Fehler gehen vor: Gibt es welche, kommen nur sie. Je Eintrag mit Kreuzungen: `append` je Brücke in fester Reihenfolge und `count` erhöhen → `drive.apply` → `decor.apply` → Linie/`retag` → `shortcut` prüfen → `label` in der Strecke **und** in `before` → `check_bridges`, Hinweise. Hat eine Brücke keine Auffahrt mit Punkt, kommt ihre ursprüngliche Meldung aus `lost`. Fehlt das unsichtbare Dreieck, die vorhandene Meldung.

**Meldungen (nach „Befahrbar <name>: “, Name = erster offener Eintrag der Brücke):**
- „Diese Brücke ist eine Abkürzung: Sie verbindet Punkt %d und Punkt %d der Fahrlinie und lässt das Stück dazwischen aus. Fahrlinie über die Brücke legen oder die Brücke auf die eigene Straße zurückführen.“
- „Diese Brücke braucht einen eigenen Streckenabschnitt; dafür section weglassen.“ (auch, wenn die Figur auf einer offenen Fläche mit `section` ausscheidet)
- „Die Strecke hätte mehr als 56 Abschnitte; weniger Kreuzungen bauen.“
- „Auf %s scheidet die Figur aus; für eine Kreuzung müssen auch die Rampen unten offen sein.“ (`%s` wie in `MISSED`); auf offenen Flächen bleibt `OTHER_ROAD`.
- Hinweis, einmal je Eintrag mit Flächen im eigenen Abschnitt: „Die Brücke kreuzt einen anderen Teil der Strecke und bekommt einen eigenen Abschnitt. Wer von ihr auf die fremde Straße fällt, scheidet aus.“

- [ ] **Step 1: Tests schreiben**
  - `test_trackdir.BridgeBuildTest`: `test_crossing_refused` wird `test_dead_end_over_another_road` (`across()` hat nur eine Auffahrt: baut, eine Sektion mehr, `count` + 1 in beiden Einträgen, Hinweis genau einmal) und `test_crossing_with_section` (`section: 0` → Text „section weglassen“).
  - `test_detour`: U-förmig von der ersten Straße über die zweite und zurück → baut; `bridge.verdict` der fertigen Strecke: niemand scheidet aus.
  - `test_connection_refused`: `across()` mit Abfahrt auf die zweite Straße → Abkürzungs-Text mit den Punktnummern (ab 1); mit der Linie darüber und einer dritten Straße darunter, die auf der Linie bleibt → baut mit eigenem Abschnitt.
  - `test_solid_ramp`: Rampe ohne `offen`, auf der ausgeschieden wird → Rampen-Text. `test_two_crossings`: zwei getrennte, je eine Sektion. `test_one_after_the_other`: eine scheitert an `_place`, die andere am Ausscheiden → beide gebaut.
  - `test_not_held`: Fläche, die kein Abschnitt trägt, mit Auffahrt → baut; ohne Auffahrt → die alte Meldung; außerhalb der Strecke → die alte Meldung.
  - `test_too_many_sections`, `test_other_errors_first` (falsches Material an anderem Eintrag → nur diese Meldung), `test_only_one_entry_needs_it` (ersetzt `test_only_one_entry_of_the_file_refuses`: beide Einträge bekommen den Abschnitt).
  - `test_others_stay`: Projekt mit Kreuzung und einer gewöhnlichen Brücke: Sektionen der gewöhnlichen wie ohne die Kreuzung.
  - `test_visible_in_its_own_section`: Oberseiten liegen in Zeichenzellen der neuen Sektion, Seitenflächen nicht; `visible: false` baut ebenso, dort liegt nur das Dreieck.
  - Die übrigen Tests, die `KILLED` erwarten (`test_new_line_makes_it_bad`, `test_new_nodes_make_it_bad`, `test_every_bad_entry_is_named`, `test_failed_build_gives_no_hints`), auf das neue Verhalten umstellen und jeden im Bericht begründen. `test_drive.py`: `apply` und `check_bridges` ohne die neuen Parameter unverändert, kein Test dort wird angepasst.
- [ ] **Step 2:** Tests laufen lassen → die neuen scheitern.
- [ ] **Step 3:** Einbauen.
- [ ] **Step 4:** Alle mmtrack- und Blender-Tests, Smoke, `check` → grün.
- [ ] **Step 5:** Commit `mmtrack: bridges over other roads get a section of their own`.

### Task 5: Prüfung an der Disc

**Files:** Wegwerfskripte im Arbeitsordner des Plans; Fehler in Task 2–4 mit Test beheben

- [ ] **Step 1: Bytegleich.** Gegen `master` (eigener Worktree), alle 41 Strecken: ohne `befahrbar`; die Projekte aus Teil 13 und 14 (Arbeitsordner Teil 14, NOTES); ein Raster gewöhnlicher Brücken. Was dort baut: gleiche Bytes und Hinweise.
- [ ] **Step 2: Szenen des Vorversuchs** (`szenen.py`) als `track.json`: `u`, `la`, `np` bauen mit eigenem Abschnitt und Punkt wie im Versuch; `rs` baut (heute „keine Sektion trägt …“); `v1` → Abkürzungs-Text; `v2` baut ohne eigenen Abschnitt.
- [ ] **Step 3: Breite Probe.** Platten 2500 × 600, 600 hoch, mit Rampen quer über die Mitte jedes Linienstücks aller 41 Strecken: kein Traceback; Zahl gebaut, Abkürzung, andere Fehler; bei allen gebauten sagt `verdict`, dass niemand ausscheidet; zweiter Lauf bytegleich. 20 abgelehnte von Hand ansehen: Ist die Ablehnung berechtigt?
- [ ] **Step 4:** Bauzeit einer Kreuzung gegen dieselbe Brücke auf `master`: höchstens dreimal so lang, sonst Ursache suchen.
- [ ] **Step 5:** Eine Verbindung für Task 6 heraussuchen, die eine Straße kreuzt, die auf der Linie bleibt.

### Task 6: Spieltest

**Files:** `NOTES.md`; Wegwerfdateien im Arbeitsordner des Plans

Echter Weg: Blender-Objekt oder `track.json` → `build`/`pack` → Spiel, offscreen, nach dem Laden sofort Start.

- [ ] **Step 1:** FIGEIGHT, Umweg: je 5 hin, zurück, unten durch; Herunterfallen auf die fremde Straße (scheidet aus, startet neu); Bilder.
- [ ] **Step 2:** Verbindung aus Task 5 mit eigenem Abschnitt: je 5 hin und zurück, dann ein Rennen mit 4 Rivalen über mindestens 120 s: Überfahrten, Ausscheiden, Runden.
- [ ] **Step 3:** `v2` über den Build, ohne eigenen Abschnitt: 5 hin, 5 zurück.
- [ ] **Step 4:** Zwei weitere Strecken, davon eine mit Polygonboden (RAMPSTEP) und eine Brücke aus Blender; eine unsichtbare Kreuzung; Kamera auf der Brücke.
- [ ] **Step 5:** Netplay zu zweit auf der Verbindung aus Step 2, Rollback und Delay: alle Prüfsummen gleich, `desync 0`.
- [ ] **Step 6:** Aufräumen, NOTES „Teil 15: Belege“ samt Befunden des Vorversuchs (Lader, drei Fallen, Zellbytes), Commit `notes: part 15 in-game evidence`.

### Task 7: Doku

**Files:** `docs/strecken-editor.md`, `NOTES.md`, Spec (nur datierte Nachträge)

- [ ] **Step 1:** Abschnitt „Kreuzungen (Teil 15)“: Umweg und Verbindung Schritt für Schritt in Blender (samt Fahrlinie über die Brücke legen), Beispiel aus `track.json` (gebaut), was als Abkürzung gilt, Rampen auch offen, Herunterfallen, 56 Abschnitte, alle neuen Meldungen. Teil 14 und „Noch nicht möglich“ anpassen, wo sie Kreuzungen ausschließen.
- [ ] **Step 2:** NOTES: offene Fragen (Rücksetzpunkte unter Rampen, Byte 5, sehr lange Verbindungen).
- [ ] **Step 3:** Alle Tests, `check`, Smoke; Commit `docs, notes: part 15`.
