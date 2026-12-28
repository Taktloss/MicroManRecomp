# Strecken-Editor Teil 22: Die Straße führt über sich selbst – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Im eigenen Editor darf sich die Straße kreuzen, ein Knopf macht daraus eine Brücke, und das Spiel fährt sie auf beiden Ebenen richtig.

**Architecture:** `road.py` findet die Kreuzungen und misst die Luft; alles Weitere fragt dort nach. `base.py` und `cells.py` trennen beide Ebenen in verschiedene Abschnitte und bauen die obere unten offen, wie im Versuch.
Hindernisse bekommen ihre Ebene über die Straßenstücke, auf denen sie stehen. „Brücke bauen“ und „Tauschen“ rechnet ein neues Modul `bruecke.py` auf dem Zustand, die Seite zeigt nur an.

**Tech Stack:** Python 3 Standardbibliothek; JavaScript-Module ohne Bibliotheken. Nur für Tests: `node --test` und Chromium über das DevTools-Protokoll.

**Spec:** `docs/superpowers/specs/2026-12-28-strecken-editor-teil22-bruecken-design.md`

## Global Constraints

- Abstand von Straße zu Straße mindestens **710** (`limit.JUMP + limit.GAP`), der Knopf nimmt **800**. Brücke **100** dick. Rampen höchstens **15°**. Höchstens zwei Ebenen je Stelle. Hindernis unten: **246** Luft (`CLEAR`) bis zur Unterseite.
- Strecken ohne Kreuzung und umgebaute Originalstrecken bauen bytegleich zu `master`; `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- `track.json` behält sein Format. Neu nur `"ebene": "unten"` an Einträgen von `blocks`; ohne das Feld steht ein Hindernis oben. Öffnen und Speichern ohne Änderung ändert keine Datei.
- Höhen ändern sich nur durch den Nutzer: beim Ziehen, im Höhenprofil oder auf Knopfdruck. Regeln nur in `tools/mmtrack`, nie ein zweites Mal in JavaScript.
- Beim Ziehen höchstens 50 ms bis zum Bild, auf den längsten Strecken 100 ms.
- Gleiche Bytes auf jedem Rechner: ganze Zahlen, Brüche, Fließkomma nur mit + − × ÷ und Wurzel (gilt für alles, was gebaut wird).
- Oberfläche und Meldungen deutsch; Kommentare und Docstrings englisch. Im Spiel zeigt z nach unten: oben ist das kleinere z. Seiten-Koordinaten: 1 = 1000 Einheiten, Höhe nach oben (`curve.to_view`).
- Nichts in `psxrecomp/` oder `recomp-ui/` ändern, keine Spieldaten committen, `.claude/` nie committen. Zweig `teil22-bruecken`; kein Push, kein Merge ohne den Nutzer.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. `. .superpowers/research/teil17/t8/env.sh; export PYTHONPATH=$PWD:$PWD/psxrecomp/tools`. Eine Datei: `python3 -m unittest discover -s tools/mmtrack/tests -p test_X.py`.
  Alle: `ls tools/mmtrack/tests/test_*.py | xargs -n1 basename | xargs -P 4 -I{} python3 -m unittest discover -s tools/mmtrack/tests -p {}`. JavaScript: `node --test tools/mmtrack/tests/js/*.mjs`.
  Browser (rund 60 s): `node tools/mmtrack/tests/browser_smoke.mjs "$CUE" [Ordner für Bilder]`, letzte Zeile `BROWSER OK`.
- Das Spiel nur unsichtbar aus dem Testordner starten, immer nur eines (Port 4430); nur selbst gestartete Prozesse beenden. Ein Messlauf dauert höchstens etwa eine Minute. Zufallsprüfungen mit festem Startwert, höchstens 40 Fälle.

## Review Focus

1. Zwei Kreuzungen dicht hintereinander: „Brücke bauen“ an der einen darf die andere nicht unter 710 drücken (Task 6).
2. Hindernis unter einer Brücke, danach wird die Brücke weggezogen: Es bleibt auf der Straße stehen, das Feld `ebene` verschwindet, keine Meldung (Task 5).
3. Hindernis, das nur teilweise unter der Brücke steht: Es steht auf der unteren Straße, auch ohne `ebene`, und die obere bekommt kein Loch (Task 5).
4. Der Nutzer drückt „Brücke bauen“ und ändert die Straße, bevor die Antwort da ist: Die Antwort wird verworfen (Task 8).
5. Eine selbst gemachte Fahrlinie (`racing_line`) über beide Ebenen: keine falsche Warnung „neben der Straße“ oder „gegen die Fahrtrichtung“ (Task 4).

## Dateien

| Datei | Aufgabe |
|---|---|
| `tools/mmtrack/road.py` | Kreuzungen, Luft, Höhe je Ebene, verdeckte Stellen, Hinweise |
| `tools/mmtrack/base.py`, `cells.py` | Abschnitte trennen, obere Stücke offen, Wände darunter begrenzt, Zellen je Abschnitt |
| `tools/mmtrack/course.py`, `trackdir.py`, `portrait.py` | Start, Sammelteile, Rücksetzorte; Prüfungen; Menübild |
| `tools/mmtrack/stand.py`, `blocks.py`, `obstacles.py`, `line.py`, `tools/blender/mmtrack_blender/convert.py` | Ebene der Hindernisse |
| `tools/mmtrack/bruecke.py` (neu) | „Brücke bauen“, „Tauschen“; rechnet nur auf Daten |
| `tools/mmtrack/project.py`, `server.py` | Kreuzungen in `shape`, `do_bruecke` |
| `tools/mmtrack/editor/kreuzungen.js` (neu) | Reihenfolge, Treffer, Striche fürs Profil; ohne DOM |
| `tools/mmtrack/editor/app.js`, `ansicht.js`, `profil.js`, `panel.js`, `raum.js`, `hindernisse.js`, `index.html`, `stil.css` | Bedienung und Bild |
| `tools/mmtrack/tests/test_bruecke.py`, `tests/js/kreuzungen.test.mjs` (neu) | Tests dazu |

Reihenfolge 1 bis 9. Task 3 klärt die frühen Fragen im Spiel, bevor Bedienung entsteht. Vorlage für 1 und 2 ist der Versuch: `.superpowers/research/teil22/patch.py`.

Gemeinsamer Helfer der Tests, in `tests/synth.py`: `eight(lift=800, width=1000, wall=300, angle=66, sides=("links", "rechts")) -> strasse`, eine Acht wie im Versuch (`.superpowers/research/teil22/acht.py`), eine Straße um `lift` höher als die andere.

---

### Task 1: `road.py` findet Kreuzungen

**Files:** Modify `road.py`. Test `synth.py`, `test_road.py`.

**Interfaces – Produces:**
- `road.ROOM = 710`, `road.THICK = 100`, `road.HIDDEN = 1700`
- `class Crossing(NamedTuple)`: `upper: list[int]`, `lower: list[int]` (Straßenstücke), `pairs: list[(int, int)]` (oben, unten), `room: int` (kleinste Luft, abgerundet), `place: (x, y)` (Mitte der gemeinsamen Fläche)
- `Road.crossings: list[Crossing]`, geordnet nach dem kleinsten Stück; `[]` ohne Kreuzung. `survey` setzt sie vor `_check` und sucht danach den Start neu.
- `Road.height(x, y, z=None)`: ohne `z` die oberste Ebene, mit `z` die nächstgelegene
- `Road.hidden(s) -> bool`: Die Stelle `s` liegt unter einer Brücke oder näher als 300 davor oder dahinter
- `Road.remarks() -> [Problem]`: Hinweise, mit denen man trotzdem bauen kann

Regeln: `_near` liefert wie bisher Paare, deren Umrisse samt Wänden sich überdecken; sie werden zu Stellen zusammengefasst wie heute. Die Luft eines Paars ist der kleinste Höhenunterschied an den Ecken der gemeinsamen Fläche, gerechnet mit den Ebenen aus `floors()` (bei zwei Dreiecken das ungünstigere), in ganzen Zahlen und Brüchen.
Liegt in einer Stelle nicht überall dieselbe Straße oben, ist die Luft 0. Eine Stelle mit weniger als `ROOM` ist ein Fehler, steht aber trotzdem in `crossings`: Der Knopf braucht sie. Bei Luft 0 oder gleicher Höhe ist die geradere Straße die obere.

Texte: `NEAR = "%s und %s: Die Straße kreuzt sich hier. Damit eine über die andere führt, fehlen %d Höhe."`; `THREE = "%s, %s und %s: Hier liegen drei Straßen übereinander, erlaubt sind höchstens zwei. Eine davon wegziehen."`;
`UNSEEN = "%s: Unter der Brücke sieht man die Figuren hier etwa %s Sekunden lang nicht. Schmaler machen oder steiler kreuzen."` (eine Nachkommastelle mit Komma, Länge der verdeckten Strecke auf der Mitte geteilt durch `HIDDEN`, ab `HIDDEN`);
`OPEN = "%s: Die Brücke hat keine Wand. Wer hinunterfällt, wird zurückgesetzt."`

Zwei Teile, die nebeneinander zu nah sind, ohne sich zu kreuzen, behalten eine eigene Meldung ohne Höhe: `BESIDE = "%s und %s: Zwei Teile der Straße kommen sich hier zu nah. Sie weiter auseinanderziehen."` Eine Kreuzung ist es, wenn sich die Mittellinien der Stelle schneiden oder die Luft mindestens `ROOM` ist.

- [ ] **Step 1: Tests** in `test_road.py`:

```python
def test_a_road_may_lead_over_itself(self):
    r, problems = road.survey(eight(lift=800))
    self.assertEqual(problems, [])
    c, = r.crossings
    self.assertEqual(c.room, 800)
    self.assertLess(max(r.points[i][2] for i in c.upper), min(r.points[i][2] for i in c.lower))

def test_710_is_enough_and_709_is_not(self):
    self.assertEqual(road.survey(eight(lift=710))[1], [])
    r, (p,) = road.survey(eight(lift=709))
    self.assertIn("fehlen 1 Höhe", p.text)
    self.assertEqual(len(r.crossings), 1)

def test_height_by_storey(self):
    r = road.read(eight(lift=800)); x, y = r.crossings[0].place
    top, low = r.height(x, y), r.height(x, y, r.points[r.crossings[0].lower[0]][2])
    self.assertEqual(low - top, 800)

def test_the_start_is_never_under_a_bridge(self):
    for angle in (40, 66, 90):
        self.assertFalse(road.read(eight(angle=angle)).hidden(0))
```

  Dazu: flache Acht (`lift=0`) → `fehlen 710 Höhe`; schiefe Ebenen (eine Straße steigt mit 15°) → Luft gleich dem kleinsten Wert eines 20er-Rasters auf höchstens 6 genau und nie größer; drei Straßen an einer Stelle → `THREE`; Hinweise `UNSEEN` (Winkel 25°, Breite 1500) und `OPEN` (ohne Wand oben), bei der normalen Acht keiner;
  zwei parallele Straßen zu nah → `BESIDE`; Kreis und Oval → `crossings == []`.
- [ ] **Step 2:** Expected: FAIL, `crossings` fehlt.
- [ ] **Step 3:** Umsetzen. `_find_start` stellt verdeckte Strecken hinter alle anderen, sonst unverändert.
- [ ] **Step 4:** Expected: OK. `survey` mit 400 Querschnitten und drei Kreuzungen höchstens 5 ms langsamer als ohne Suche nach Luft.
- [ ] **Step 5: Commit** `mmtrack: a road may lead over itself, 710 above`

### Task 2: Beide Ebenen im Bau

**Files:** Modify `base.py` (`_parts`, `_section`, `_drawn`), `cells.py`. Test `test_base.py`, `test_cells.py`.

**Interfaces – Consumes:** `Road.crossings`, `road.THICK`. **Produces:** `cells.along(road, x, y, z=None)`, `cells.laps_of(road, points)` mit Punkten `(x, y)` oder `(x, y, z)`; Schlüssel von `Cells.spots` ist `(x, y, Abschnitt)`.

Regeln:
- **Abschnitte:** erst gleichmäßig wie bisher. Danach wird nur ein Abschnitt geteilt, der beide Stücke eines Paars enthält, in der Mitte zwischen den beiden, so oft wie nötig. Mehr als 54 → `TOO_MANY` wie bisher.
- **Obere Stücke** (`Crossing.upper`): Kasten mit beiden Bäumen, Unterseite `THICK` tiefer, über `drive._underside` und `objects._chain_tree` wie im Patch.
- **Wände der unteren Straße:** Wo eine Wand unter der Brücke steht, wird ihr Kasten längs geteilt: der Teil darunter und die Reste daneben, die unbegrenzt bleiben. Der Teil darunter wird so kurz gestückelt, dass beide Straßen zusammen darin höchstens 80 steigen.
  Jeder Teil hält Füße bis `GAP` unter die obere Straße; wären das weniger als `JUMP` über der höchsten Stelle der unteren, dann genau `JUMP`, aber nie näher als 20 an die obere.
- **Bild:** An Kanten oberer Stücke, die zur Kamera zeigen, eine 100 hohe Fläche nach unten im Aussehen der Wand (ohne Wand: des Bodens).
- **Zellen:** wie im Patch. `_even` vergleicht nur Stellen, die auf der Höhe des Knotens liegen, statt aller Abschnitte.

- [ ] **Step 1: Tests.** `test_base.py`:

```python
def test_no_section_lies_over_itself(self):
    for s in (eight(), eight(angle=25), tight_loop()):
        r = road.read(s); parts = base._parts(r)
        for c in r.crossings:
            for up, low in c.pairs:
                self.assertFalse(any(up in p and low in p for p in parts))

def test_lower_walls_end_below_the_bridge_and_above_a_jump(self):
    for s in (eight(lift=710), eight(lift=800), sloped_eight()):
        for limit, highest_road, lowest_upper in limits_under(s):
            self.assertGreaterEqual(highest_road - limit, 610)
            self.assertGreaterEqual(limit - lowest_upper, 20)
```

  `tight_loop()` (Schleife, bei der zwischen oben und unten nur 2500 Weg liegen), `sloped_eight()` (beide Straßen 15° geneigt, Luft genau 710) und `limits_under` (liest die Kästen der Wände aus dem gebauten Paket, `limit.highest`) sind Helfer der Testdatei. Dazu: jedes obere Stück hat beide Bäume und seine Unterseite denselben Grundriss wie die Fahrbahn; kein unteres hat eine;
  `test_cells.py`: Acht, 25°-Acht, Schleife und 20 zufällige Straßen mit einer bis drei Kreuzungen → `Cells.faults` leer, `laps_of` der Fahrlinie 1; `along` an der Kreuzung liefert mit `z` für beide Ebenen verschiedene Wege.
- [ ] **Step 2:** Expected: FAIL.
- [ ] **Step 3:** Umsetzen. **Step 4:** Expected: OK.
- [ ] **Step 5: Bytegleich:** Pakete von Oval, Hügelstrecke, der 152 200 langen und den fünf umgebauten Originalstrecken gegen `git worktree` von `master` bauen und mit `cmp` vergleichen. Expected: keine Ausgabe. Danach `check "$CUE"`.
- [ ] **Step 6: Commit** `mmtrack: both storeys of a road that crosses itself get sections of their own`

### Task 3: Die frühen Fragen im Spiel

**Files:** Skripte in `.superpowers/research/teil22/` (nicht im Git), Ergebnisse in `NOTES.md`; Änderungen nur, wo ein Ergebnis sie verlangt.

- [ ] **Step 1: Sturz von oben:** Acht ohne Wand oben, Figur an vier Stellen über den Rand schieben, zweimal davon so, dass sie auf die untere Straße fällt. Aufzeichnen: Abschnitt, Knoten, Runde, `tot`. Expected: Zurücksetzen auf die obere Straße, danach zählt die Runde.
  Fährt sie unten weiter und die nächste Runde zählt falsch: die untere Straße dort wie die Originale kennzeichnen (Muster in `laps.py` und FIGEIGHT), mit einem Test in `test_cells.py`, und Step 1 wiederholen.
- [ ] **Step 2: Genau 710:** Sprünge an beiden unteren Wänden neben und unter der Brücke, je acht, dazu der 15°-Fall. Vor jedem Sprung prüfen, dass die Figur auf der Straße steht. Expected: niemand kommt über die Wand oder durch die Brücke.
- [ ] **Step 3: Spitz und lang:** 25°-Acht, ein Rennen, 75 s, `rennen.py`. Expected: niemand ausgeschieden, jede Runde zählt.
- [ ] **Step 4: Zweikampf:** ein Lauf, der Führende oben, der andere darunter. Expected: kein Punkt, solange der andere im Bild ist; das Verhalten in `NOTES.md` festhalten.
- [ ] **Step 5: Stehenbleibende Computerfahrer:** ein Rennen auf einer gleich langen Straße ohne Kreuzung, dabei beim Wechsel von `fl` auf 25168073 festhalten, welche Funktion schreibt (Schreib-Haltepunkt). Höchstens zwei Läufe; bleibt es offen, steht es unter „Offene Fragen“.
- [ ] **Step 6: Commit** `Docs: what happens at a crossing in the game` mit `NOTES.md` und einer Fassung im Entwurf („Was früh geklärt werden muss“).

### Task 4: Start, Sammelteile, Rücksetzorte, Prüfungen, Menübild

**Files:** Modify `course.py` (`respawns`, `default_items`), `trackdir.py` (`off_road`, `_against`, `_road_hints`), `portrait.py` (`draw`). Test `test_course.py`, `test_trackdir.py`, `test_portrait.py`.

**Interfaces – Consumes:** `Road.hidden`, `Road.height(x, y, z)`, `Road.remarks`, `cells.laps_of`.

- [ ] **Step 1: Tests.** An der Acht und an der 25°-Acht: kein Rücksetzort und kein automatisches Sammelteil mit `road.hidden(s)`; jeder Rücksetzort und jedes Sammelteil liegt auf der Höhe seiner eigenen Ebene (`abs(road.height(x, y, z) - z) <= 1`); `off_road` meldet nichts für eine von Hand gemachte Fahrlinie gleich der automatischen,
  aber „neben der Straße“ für einen Punkt mitten zwischen den Ebenen; `_road_hints` enthält die Texte aus `remarks()`; im Menübild hat die Mitte der Kreuzung die Farbe der oberen Straße. Ohne Kreuzung ändert sich kein Ergebnis.
- [ ] **Step 2:** Expected: FAIL.
- [ ] **Step 3:** Umsetzen: Verdeckte Stellen fallen aus der Reihe der Versuche; findet sich sonst keine, gilt die nächste verdeckte. **Step 4:** Expected: OK.
- [ ] **Step 5: Commit** `mmtrack: start, items and respawns keep out from under a bridge`

### Task 5: Hindernisse kennen ihre Ebene

**Files:** Modify `stand.py` (`on_road`, `on_track`, `lie`), `blocks.py` (`rings`, `_read`, `apply`), `obstacles.py`, `line.py` (`_obstacles`), `cells.py`, `course.py`, `base.py` (Löcher um Hindernisse), `trackdir.py` (`whole`, `complete`, `_items`), `convert.py`. Test `test_stand.py`, `test_blocks.py`, `test_line.py`, `test_trackdir.py`, `test_project.py`, `tools/blender/tests/test_convert.py`.

**Interfaces – Produces:**
- `stand.storeys(seen, rings) -> [[int]]`: Nummern der Ringe je Ebene, die den Umriss ganz trägt, oben zuerst. Ringe gehören zusammen, wenn sie zwei Ecken teilen (x, y, z gleich).
- `stand.storey(seen, rings, below) -> [int] | None`: die gewählte Ebene. Trägt nur eine, dann diese, gleich was `below` sagt.
- `blocks.rings(entries, road) -> [(ring, frozenset[int])]`: Umriss und die Straßenstücke der Ebene, auf der er steht. Alle Nutzer (`base`, `cells`, `course`, `trackdir`) sperren nur dort.
- Eintrag im Zustand: `"unten": bool`; in `track.json` `"ebene": "unten"` nur, wenn an dieser Stelle beide Ebenen tragen.
- `stand.ROOF = "Hindernis %d: Unter der Brücke ist es zu hoch, erlaubt sind hier höchstens %d."`; erlaubt ist Luft − 100 − 246.

- [ ] **Step 1: Tests.** An der Acht, Kasten 200 × 200 × 200 in der Mitte der Kreuzung:
  - ohne Feld: `Stand.low` auf der oberen Straße, `section` die obere; mit `"ebene": "unten"` auf der unteren
  - Höhe unten 454 baut, 455 gibt `ROOF` mit 454 (Luft 800)
  - unten gestelltes Hindernis: Fahrlinie weicht unten aus, oben bleibt sie Punkt für Punkt gleich; umgekehrt genauso; je eines oben und unten an derselben Stelle: beide Umwege, sie verschmelzen nicht
  - Loch in der gezeichneten Fahrbahn nur auf der eigenen Ebene
  - Kasten halb unter dem Rand der Brücke, ohne Feld: steht unten, `ROOF` gilt
  - Brücke weggezogen: `result` schreibt kein `ebene`, keine Meldung
  - Öffnen und Speichern mit `"ebene": "unten"` ändert keine Datei; ein ungültiger Wert (`"ebene": 3`) ist eine Meldung, kein Absturz
  - Blender: Ein- und wieder Ausführen behält `"ebene": "unten"`, die Vorschau steht auf der unteren Straße
- [ ] **Step 2:** Expected: FAIL.
- [ ] **Step 3:** Umsetzen. In `line._obstacles` gehört die Ebene zum Schlüssel; ein Stück der Linie zählt nur, wenn es auf den Straßenstücken dieser Ebene liegt. **Step 4:** Expected: OK, danach alle Python-Tests, Blender-Tests und noch einmal der Bytevergleich aus Task 2 mit Hindernissen auf Oval und Hügelstrecke.
- [ ] **Step 5: Commit** `mmtrack: obstacles at a crossing stand above or below`

### Task 6: „Brücke bauen“ und „Tauschen“ rechnen

**Files:** Create `bruecke.py`, `tests/test_bruecke.py`.

**Interfaces – Produces:** `bruecke.build(project, state, number, swap=False) -> state` (neuer Zustand, der alte bleibt unverändert) und `bruecke.BridgeError(messages)`. `number` zählt `Road.crossings` ab 0.

Rechnung: Entlang der Straße bekommt jede Stelle `s` eine Anhebung `d · w(s)`. `w` ist 1 über der Kreuzung (Bereich der oberen Stücke und 100 davor und dahinter) und fällt beiderseits mit `3t² − 2t³` auf 0.
- **Bauen:** `d` ist so groß, dass die Luft 800 wird. **Tauschen:** Die obere sinkt um die jetzige Luft, die untere steigt um 800, beide mit derselben Form.
- Rampenlänge zuerst `1,5 · |d| / tan 15°`; ist das Ergebnis samt vorhandener Steigung irgendwo steiler als 15° und steiler als vorher, in 10-%-Schritten länger.
- Gesetzt werden Punkte am Fuß und oben an jeder Rampe (Teilen der Kurve ohne Formänderung, wie `fuegeEin` in `modell.js`), außer ein vorhandener liegt näher als 300; dann gilt dieser. Alle Punkte dazwischen und alle Anfasser bekommen die Höhe und Steigung der Rechnung, der Grundriss bleibt Punkt für Punkt gleich.
- Am Ende wird die neue Straße mit `road.survey` geprüft: An dieser Kreuzung mindestens 710, keine Meldung, die vorher nicht da war, keine andere Kreuzung unter 710, die es vorher nicht war. Sonst `BridgeError`.

Texte: `SHORT = "Für die Rampen fehlen %d Länge. Die Straße vor oder hinter der Kreuzung verlängern."` (die Rampe liefe in die andere Straße derselben Kreuzung hinein); `OTHER = "Die Rampe käme einer anderen Kreuzung in die Quere. Zuerst dort Platz schaffen."`; `HIGH = "Hier geht es nicht höher hinauf. Zuerst die ganze Straße tiefer legen."`

- [ ] **Step 1: Tests.** Flache Acht → ein Kreuzungspunkt mit Luft zwischen 795 und 805, keine Meldung, steilste Stelle höchstens 15° (Rundung der Höhen eingerechnet: 15,5°), jede Stelle der Mittellinie im Grundriss höchstens 2 verschoben; gleiche Höhe → die geradere liegt oben; eine schon 300 höhere bleibt oben;
  tauschen → oben und unten vertauscht, Luft 795 bis 805; zweimal tauschen → höchste Stelle der Strecke höchstens 20 über der ersten; enge Schleife → `SHORT`, Zustand unverändert; zwei Kreuzungen im Abstand 2000 → entweder beide mindestens 710 oder `OTHER`;
  40 zufällige sich kreuzende Straßen: fehlerfrei an dieser Stelle oder `BridgeError`, nie etwas anderes; `number` außerhalb → `BridgeError`.
- [ ] **Step 2:** Expected: FAIL, Modul fehlt. **Step 3:** Umsetzen. **Step 4:** Expected: OK, ein Aufruf bei 400 Querschnitten höchstens 300 ms.
- [ ] **Step 5: Commit** `mmtrack edit: a crossing becomes a bridge`

### Task 7: Kreuzungen in Zustand und Server

**Files:** Modify `project.py` (`shape`, `_standing`, `follow`, `_ground`, `_checked_place` über `obstacles.py`), `server.py`. Test `test_project.py`, `test_server.py`.

**Interfaces – Produces:**
- `shape()["kreuzungen"]`: `[{"nummer": ab 1, "ort": [x, y], "oben": [Stücke], "unten": [Stücke], "luft": int, "fehlt": int}]`; die Fehlermeldung zu einer Kreuzung trägt `"kreuzung": Nummer`
- `shape()["hindernisse"][i]`: dazu `"unten": bool`, `"ebenen": 1 | 2`, `"hoechstens": int | None`
- `follow()["hinweise"]` enthält `Road.remarks()`
- `do_bruecke({ordner, stand, zustand, nummer, tauschen, nr}) -> {"nr", "zustand"}` oder `{"nr", "fehler": [Text]}`

- [ ] **Step 1: Tests.** Flache Acht: eine Kreuzung, `fehlt` 710, `gueltig` falsch, Meldung mit `kreuzung: 1`; nach `do_bruecke` `fehlt` 0 und `gueltig` wahr; `do_bauen` baut sie; enge Schleife → `fehler`, kein `zustand`; Zustand aus einer Sicherungskopie von Teil 21 (Hindernisse ohne `unten`) öffnet, alle stehen oben;
  dieselbe Straße gibt in `shape` und beim Bau dieselben Meldungen.
- [ ] **Step 2:** Expected: FAIL. **Step 3:** Umsetzen. **Step 4:** Expected: OK. `shape` mit drei Kreuzungen und 30 Hindernissen: höchstens 30 ms bei 120 und 70 ms bei 400 Querschnitten.
- [ ] **Step 5: Commit** `mmtrack edit: the page learns about crossings`

### Task 8: Bedienung und Bild

**Files:** Create `editor/kreuzungen.js`, `tests/js/kreuzungen.test.mjs`. Modify `app.js`, `ansicht.js`, `profil.js`, `panel.js`, `raum.js`, `hindernisse.js`, `index.html`, `stil.css`, `server.py` (Datei ausliefern). Test `raum.test.mjs`, `browser_smoke.mjs`.

**Interfaces – Produces** (`kreuzungen.js`):
- `trifftKreuzung(form, x, y) -> Nummer | null`
- `striche(form) -> [{weg, hoehe, andere, nummer}]`: für jede Kreuzung zwei Striche im Höhenprofil, `andere` ist die Höhe der anderen Straße
- `reihenfolge(form) -> {unten: [Hindernis], oben: [Hindernis]}` fürs Zeichnen

Verhalten:
- **2D:** ganze Straße, untere Hindernisse gestrichelt, dann die oberen Stücke noch einmal mit Schatten am Rand, dann obere Hindernisse. Punkte, Anfasser und Fahrlinie liegen immer obenauf. Ein Klick trifft zuerst Punkte, dann obere Hindernisse, untere Hindernisse, die Kreuzung, zuletzt die Straße.
- **Panel:** „Kreuzung 1“ mit „Höhe dazwischen: 800“ und dem Knopf „Oben und unten tauschen“, bei zu wenig Luft „Brücke bauen“. Hindernis mit `ebenen` 2: Auswahl „Steht: oben | unten“; unten mit der erlaubten Höhe als Grenze des Felds.
- **Meldung:** Bei `kreuzung` die Knöpfe „Brücke bauen“ und „Zur Stelle“.
- **Profil:** senkrechter Strich je Kreuzung, kurzer Querstrich auf der Höhe der anderen Straße.
- **3D:** obere Stücke mit Unterseite und 100 hoher Kante.
- **Ablauf:** Die Antwort auf „Brücke bauen“ gilt nur, wenn der Zustand noch derselbe ist, und ist ein einziger Schritt für Strg+Z. `fehler` steht als Meldung an der Kreuzung, bis sich der Zustand ändert.

- [ ] **Step 1: Tests.** `kreuzungen.test.mjs`: je Funktion einer, dazu Straße ohne Kreuzung → leer; `raum.test.mjs`: Unterseite 100 unter der Fahrbahn, nur an oberen Stücken. `browser_smoke.mjs`: Punkt über die andere Straße ziehen → Meldung; „Brücke bauen“ → keine Meldung, Bild; Kreuzung anklicken, tauschen; Hindernis setzen, auf „unten“ stellen, Höhe begrenzt;
  Strg+Z zurück bis zum Anfang; bauen drücken und sofort einen Punkt ziehen → die Antwort ändert nichts mehr; speichern, neu öffnen, gleicher Zustand.
- [ ] **Step 2:** Expected: FAIL. **Step 3:** Umsetzen. **Step 4:** Expected: OK, `BROWSER OK`. Zeit von der Maus bis zum Bild an der Acht höchstens 50 ms, auf der 152 200 langen mit drei Kreuzungen höchstens 100 ms.
- [ ] **Step 5:** Bilder ansehen: 2D mit Schatten, 3D, Profil, Panel, dunkles Farbschema. **Step 6: Commit** `mmtrack edit: bridges can be built and swapped`

### Task 9: Spielprobe, Doku, Schluss

**Files:** Modify `docs/strecken-editor.md` (auch „Was eine neue Strecke nicht kann“), `README.md`, `NOTES.md`, `TESTS.md`, Entwurf (Kopfzeile); neues Bild `docs/bilder/strecken-editor-bruecke.png`.

- [ ] **Step 1: Im Spiel**, beide Strecken im Editor entstanden: die Acht mit je einem Hindernis oben und unten und eine Strecke mit zwei Kreuzungen, je ein Rennen von 75 s mit fünf Figuren. Expected: niemand ausgeschieden, jede Runde zählt, Computerfahrer weichen auf beiden Ebenen aus.
- [ ] **Step 2: Netplay** mit zwei Teilnehmern auf der Acht, Vorlage `.superpowers/tools/np2race.sh`. Expected: `desync` 0, beide fahren über und unter der Brücke.
- [ ] **Step 3: Doku:** Bedienung, 710 und 800, Sicht unter der Brücke, Hindernis unten, was nicht geht (drei Ebenen, Extrabrücken nur in Blender), neue Meldungen.
- [ ] **Step 4:** Alles einmal, in unabhängigen Teilen nebeneinander: Python, JavaScript, Browser, `check "$CUE"`, Blender-Tests und Kurztest (`SMOKE OK`); dazu der Bytevergleich aus Task 2.
- [ ] **Step 5: Commit** `Docs: bridges in the own editor`
- [ ] **Step 6: Eine Schlussprüfung** des ganzen Zweigs; nur Critical und Important beheben, je mit einem Test, der vorher scheitert.
- [ ] **Step 7:** Bilder und Bericht an den Nutzer, dann wegen Mergen, Pushen und `vr` fragen.
