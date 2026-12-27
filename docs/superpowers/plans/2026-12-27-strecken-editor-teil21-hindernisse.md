# Strecken-Editor Teil 21: Hindernisse im eigenen Editor, niedrige vordere Wand – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hindernisse lassen sich im eigenen Editor setzen und bearbeiten, die Fahrlinie weicht ihnen von selbst aus, und Figuren bleiben an Wänden und Hindernissen zu sehen.

**Architecture:** Zuerst der Bau: `road.py`/`base.py` zeichnen die vordere Wand niedriger, `blocks.py`/`stand.py` sperren 60 mehr als gezeichnet, `trackdir.complete` ergänzt eine Strecke um Sperren und Umweg, für Bau und Editor gleich.
Dann der Editor: `project.py` nimmt Hindernisse in den Zustand auf, `shape` liefert ihre Umrisse und Fehler beim Ziehen, der langsame Umweg kommt aus einem eigenen Prozess. `hindernisse.js` rechnet das Bearbeiten ohne Bildschirm.

**Tech Stack:** Python 3 Standardbibliothek; JavaScript-Module ohne Bibliotheken. Nur für Tests: `node --test` und Chromium über das DevTools-Protokoll.

**Spec:** `docs/superpowers/specs/2026-12-27-strecken-editor-teil21-hindernisse-design.md`

## Global Constraints

- Gesperrt wird ringsum **60** mehr als gezeichnet, nur auf neuen Strecken und nur ohne `boden`. Pakete umgebauter Originalstrecken bleiben bytegleich; `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Vordere Wand quer zum Blick höchstens **120** hoch gezeichnet (Task 1 darf nur nach unten abweichen), „Wandhöhe“ bleibt Obergrenze. `Road.walls()` und alle Stoßkörper der Wände bleiben gleich.
- Neues Hindernis: 200 × 200, 200 hoch, an der Straße ausgerichtet. Drehen mit Umschalt in 15°-Schritten. Sichtbare Höhe höchstens 3000 (`blocks.MAX_VISIBLE_HEIGHT`).
- `track.json` behält sein Format. Nicht angefasste Einträge von `blocks` bleiben Wort für Wort, Öffnen und Speichern ohne Änderung ändert keine Datei.
- Regeln nur in `tools/mmtrack`, nie ein zweites Mal in JavaScript. `project.py` rechnet auf Daten, ohne Dateien, Server oder Uhr.
- Beim Ziehen höchstens 50 ms bis zum Bild, auf den längsten Strecken 100 ms. Der Umweg darf das nicht bremsen.
- Gleiche Bytes auf jedem Rechner: ganze Zahlen, Brüche, Fließkomma nur mit + − × ÷ und Wurzel (gilt für alles, was gebaut wird).
- Oberfläche und Meldungen deutsch; Kommentare und Docstrings englisch. Seiten-Koordinaten: 1 = 1000 Einheiten, y und Höhe nach oben (`curve.to_view`).
- Nichts in `psxrecomp/` oder `recomp-ui/` ändern, keine Spieldaten committen, `.claude/` nie committen. Zweig `teil21-hindernisse`; kein Push, kein Merge ohne den Nutzer.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. `. .superpowers/research/teil17/t8/env.sh; export PYTHONPATH=$PWD:$PWD/psxrecomp/tools`. Eine Datei: `python3 -m unittest discover -s tools/mmtrack/tests -p test_X.py`.
  Alle: `ls tools/mmtrack/tests/test_*.py | xargs -n1 basename | xargs -P 3 -I{} python3 -m unittest discover -s tools/mmtrack/tests -p {}`. JavaScript: `node --test tools/mmtrack/tests/js/*.mjs`.
  Browser: `node tools/mmtrack/tests/browser_smoke.mjs "$CUE" [Ordner für Bilder]`, letzte Zeile `BROWSER OK`.
- Das Spiel nur unsichtbar aus dem Testordner starten, immer nur eines (Port 4430); nur selbst gestartete Prozesse beenden. Ein Messlauf dauert höchstens etwa eine Minute.

## Review Focus

1. Zustand aus einer Sicherungskopie von vor Teil 21 (ohne `hindernisse`): Die Hindernisse der Datei bleiben, keines verschwindet (Task 4).
2. Hindernis wird gelöscht oder rückgängig gemacht, während seine Umweg-Antwort noch läuft: keine alte Linie, keine Meldung zu einem Hindernis, das es nicht mehr gibt (Tasks 5 und 7).
3. Blender hat `track.json` inzwischen geändert und der Nutzer wählt „Meine behalten“: seine Hindernisse gelten, die auf Brücken kommen aus der Datei, nichts steht doppelt da (Task 4).
4. Hindernis weit neben der Straße oder außerhalb der Karte gezogen: roter Umriss und Text, kein Abbruch der Antwort (Task 4).
5. Zwei Hindernisse so nah, dass ihre Sperren sich überlappen: baut, die Linie führt um beide (Task 3).

## Dateien

| Datei | Aufgabe |
|---|---|
| `tools/mmtrack/road.py`, `base.py` | gezeichnete Oberkanten der Wände |
| `tools/mmtrack/blocks.py`, `stand.py`, `visual.py` | Sperre und Form getrennt, Seiten zur Kamera fein geteilt |
| `tools/mmtrack/trackdir.py`, `course.py`, `cli.py` | `complete`: Sperren, Umweg, Sammelteile; Rücksetzorte |
| `tools/mmtrack/project.py` | Hindernisse im Zustand, in `shape`, `follow`, `result` |
| `tools/mmtrack/server.py` | `do_linie` in eigenem Prozess, neue Datei ausliefern |
| `tools/mmtrack/editor/hindernisse.js` (neu) | setzen, schieben, drehen, Größe, Treffer; ohne DOM |
| `tools/mmtrack/editor/app.js`, `ansicht.js`, `panel.js`, `raum.js`, `ansicht3d.js`, `index.html`, `stil.css` | Bedienung und Bild |
| `tools/mmtrack/tests/js/hindernisse.test.mjs` (neu) | Tests für `hindernisse.js` |

Reihenfolge 1 bis 8. 1 und 2 beginnen mit der Messung aus „Was früh geklärt werden muss“.

---

### Task 1: Die vordere Wand zeichnet sich niedriger

**Files:** Modify `road.py`, `base.py` (`_drawn`, `_back`), `project.py` (`shape`), `editor/raum.js` (`strasse`, `koerperAuf`). Test `test_road.py`, `test_base.py`, `test_project.py`, `raum.test.mjs`.

**Interfaces – Produces:**
- `road.FRONT = 120`
- `Road.seen_heights() -> {"links": [int], "rechts": [int]}`: gezeichnete Höhe über der Straße je Querschnitt, nur für vorhandene Seiten.
- `shape()["wandhoehen"]`: je Eintrag von `waende` `[Höhe am ersten, am zweiten Querschnitt]` in Seiten-Einheiten. Ersetzt `wandhoehe`.

Regel: Die Kamera blickt nach (1, −1)/√2. Für ein Stück und eine Seite sei `n` die Außennormale der Wand (Länge 1). Ist `c = n · (−1, 1)/√2 > 0`, steht die Wand zwischen Kamera und Straße, und ihre Grenze ist `min(wall_height, FRONT / c)`,
sonst `wall_height`. Die Höhe an einem Querschnitt ist die kleinere der beiden Nachbarstücke, gerundet.

- [ ] **Step 1: Tests.** `test_road.py`:

```python
def test_walls_before_the_figures_are_drawn_low(self):
    # a circle, wall 500: every direction occurs
    r = road.read(circle(wall=500))
    seen = r.seen_heights()
    for side in road.SIDES:
        self.assertEqual(min(seen[side]), road.FRONT)
        self.assertEqual(max(seen[side]), 500)
        steps = [abs(a - b) for a, b in zip(seen[side], seen[side][1:] + seen[side][:1])]
        self.assertLess(max(steps), 200)                    # it rises little by little

def test_low_walls_stay_as_they_are(self):
    self.assertEqual(set(road.read(circle(wall=100)).seen_heights()["links"]), {100})

def test_bodies_of_the_walls_do_not_change(self):
    r = road.read(circle(wall=500))
    self.assertTrue(all(high == min(r.points[i][2], r.points[(i + 1) % len(r.points)][2]) - 500 for i, _, _, _, high in r.walls()))
```

  `circle(wall)` ist ein neuer Helfer der Testdatei: 48 Punkte, Radius 5000 um (16000, 16000), Breite 800, z 0. `test_base.py`: Jede gezeichnete Wandecke liegt höchstens `seen_heights` über der Straße, an gemeinsamen Querschnitten treffen sich die Oberkanten; `test_a_figure_at_a_wall_is_in_front_of_it` läuft unverändert weiter.
  `test_project.py`: `wandhoehen` gleich `seen_heights` / 1000. `raum.test.mjs`: Oberkante der Dreiecke gleich Unterkante plus `wandhoehen`.
- [ ] **Step 2:** Laufen lassen. Expected: FAIL, `seen_heights` fehlt.
- [ ] **Step 3:** Umsetzen. `_back` nimmt statt einer Höhe zwei (Anfang, Ende).
- [ ] **Step 4:** Dieselben Tests. Expected: OK.
- [ ] **Step 5: Im Spiel messen** mit `.superpowers/research/wand/hind.py`, Strecke Wand 500, vier Richtungen flach und zwei am Hügel. Figur so lange gegen die Wand drücken, bis ihr Abstand zur Wandlinie höchstens 30 ist; Stellen darüber zählen nicht.
  Expected: Kopf, Rumpf und Beine zu sehen. Sonst `FRONT` auf 100, dann 80 senken und den Wert in Spec und Plan nachtragen.
- [ ] **Step 6: Commit** `mmtrack: walls between camera and road are drawn low`

### Task 2: Hindernisse sperren 60 mehr, als man sieht

**Files:** Modify `blocks.py`, `stand.py` (`on_road`, `on_track`), `visual.py` (`faces`). Test `test_blocks.py`, `test_stand.py`, `test_visual.py`, `test_newtrack.py`.

**Interfaces – Produces:**
- `blocks.HOLD = 60`
- `blocks.grown(ring, by) -> [(x, y)]`: Kanten um `by` nach außen, ganze Zahlen, auch bei einspringenden Ecken; Ecken spitzer als 60° abgeschrägt (wie `line._offset`). Ergibt das keinen gültigen Umriss (`problems`), der alte Ring.
- `blocks.bodies(entries) -> list`: Kopie; jeder gültige Eintrag ohne `boden` hat danach `polygon` = Sperre und `gezeichnet` = Form. Schon behandelte Einträge bleiben, wie sie sind.
- `stand.on_road(payload, ground, ring, own=(), seen=None)`: `seen` muss auf der Straße liegen und bestimmt `low`/`high`, `ring` bestimmt `boxes`. Ohne `seen` wie bisher.
- `visual.faces(..., fine=None)`: `fine` = (Breite, Höhe) der größten Stücke auf den Seiten zur Kamera (Außennormale mit `(1, −1)` unter 0). Startwert (200, 90). Ohne `fine` wie bisher.

- [ ] **Step 1: Tests.**

```python
def test_grown_box(self):
    self.assertEqual(sorted(blocks.grown([(0, 0), (200, 0), (200, 200), (0, 200)], 60)),
                     [(-60, -60), (-60, 260), (260, -60), (260, 260)])

def test_grown_does_not_care_about_the_direction(self):
    ring = [(0, 0), (300, 0), (300, 100), (100, 100), (100, 300), (0, 300)]
    self.assertEqual(sorted(blocks.grown(ring, 60)), sorted(blocks.grown(ring[::-1], 60)))
    self.assertIn((160, 160), blocks.grown(ring, 60))       # the notch gets smaller

def test_bodies_once_and_not_on_bridges(self):
    one = [{"polygon": BOX}, {"polygon": BOX, "boden": "b"}]
    got = blocks.bodies(one)
    self.assertEqual(got[0]["gezeichnet"], BOX)
    self.assertEqual(got[1], one[1])
    self.assertEqual(blocks.bodies(got), got)
```

  `test_newtrack.py`, an einem gebauten Oval: Stoßkasten des Hindernisses ist 60 größer als die Form, gezeichnete Ecken liegen genau auf der Form; ein Kasten bündig am Straßenrand baut; einer 3 darüber hinaus gibt „liegt nicht ganz auf der Straße“. Eine umgebaute Originalstrecke mit Hindernis baut dieselben Bytes wie vorher
  (Prüfsumme vor der Änderung mit `synth.py` erzeugen und festhalten).
- [ ] **Step 2:** Expected: FAIL, `grown` fehlt.
- [ ] **Step 3:** Umsetzen. `apply` nimmt für `visual.faces` und die Stilwahl `gezeichnet`, sonst `polygon`. Aufgerufen wird `bodies` erst in Task 3; die Tests rufen es bis dahin selbst auf.
- [ ] **Step 4:** Expected: OK, alle vier Dateien.
- [ ] **Step 5: Im Spiel messen:** Kästen 300 × 300 (200 und 500 hoch) und 120 × 600 (300 hoch), alle vier Seiten, Abstand zur Sperre höchstens 50, dieselbe Zählregel wie in Task 1. Expected: An den zwei Seiten zur Kamera ganze Figur, dahinter mindestens der Kopf bei 200 Höhe.
  Sonst `fine` halbieren; hilft auch das nicht, die Seiten zur Kamera wie in `base._back` unter die Straße verlängern. Werte in `NOTES.md`.
- [ ] **Step 6: Commit** `mmtrack: obstacles on new tracks hold figures 60 before what is drawn`

### Task 3: Linie, Rücksetzorte und Sammelteile weichen aus

**Files:** Modify `trackdir.py` (`_build`, neu `complete`), `course.py` (`default_items`), `cli.py` (`cmd_line`, `_hints`). Test `test_newtrack.py`, `test_course.py`, `test_cli.py`.

**Interfaces – Produces:**
- `trackdir.complete(orig, j) -> dict`: `orig` = `trackdir.original(...)`. Für neue Strecken `whole` plus `blocks.bodies`; fehlt `racing_line` in `j` und gibt es Hindernisse, dazu die Linie aus `line.rerouted`. Sonst `j` selbst. `line.LineError`, wenn kein Weg da ist.
- `course.default_items(road, stock, rings=())`: Liegt ein Sammelteil in einem Ring oder näher als 100 daran, rückt es in Schritten von 100 vor und zurück an die nächste freie Stelle; ohne Ringe bytegleich.

- [ ] **Step 1: Tests** am Oval, Breite 1500, drei Kästen in der Mitte der Geraden:
  - `test_automatic_line_goes_round`: `line.crossings` der gebauten Linie leer; `track.json` auf der Platte unverändert.
  - `test_overlapping_bodies`: zwei Kästen 80 auseinander; baut, keine Kreuzung.
  - `test_no_room`: Breite 800, Kasten 200 in der Mitte → `BuildError`, Text beginnt mit „Hindernis 1“.
  - `test_line_by_hand_stays`: eigene `racing_line` durch ein Hindernis → baut, Hinweis wie bisher.
  - `test_nobody_comes_back_in_an_obstacle`: Kasten auf einem Rücksetzort, einmal mit und einmal ohne Umweg der Linie → kein Ort und keiner seiner Plätze in einer Sperre.
  - `test_items_beside_obstacles`: kein automatisches Sammelteil näher als 100 an einer Sperre; eigene `teile` unverändert.
- [ ] **Step 2:** Expected: FAIL (Linie läuft durch Hindernis 1).
- [ ] **Step 3:** Umsetzen. `_build`, `_hints` und `cmd_line` nehmen `complete` statt `whole`; `cmd_line` darf Sperren nie nach `track.json` schreiben. Aus `LineError` wird `BuildError`. Chunk 6 wird bei fehlendem `teile` nach `complete` mit den Sperren neu geschrieben.
  Rücksetzorte: Auf neuen Strecken mit Hindernissen immer `respawn.adapt`, auch bei gleicher Linie.
- [ ] **Step 4:** Expected: OK. Danach alle Python-Tests und `check "$CUE"`.
- [ ] **Step 5: Im Spiel:** ein Rennen, drei Runden, fünf Figuren, drei Hindernisse, davon zwei 1500 hintereinander. Expected: Alle Computerfahrer fahren drei Runden, keiner steht länger als 3 s, Runden des Spielers zählen.
- [ ] **Step 6: Commit** `mmtrack: the line of a new track goes round its obstacles by itself`

### Task 4: Hindernisse im Zustand des Editors

**Files:** Modify `project.py`, `editor/dialoge.js` und `app.js` (Text der Frage bei Konflikt). Test `test_project.py`, `test_store.py`.

**Interfaces – Produces:**
- `zustand["hindernisse"]`: Liste von
  `{"mitte": [x, y], "drehung": Grad, "breite": int, "laenge": int, "form": null | [[dx, dy]], "hoehe": int, "stil": str | null, "eintrag": {…} | null}`. `mitte` und `form` in Seiten-Einheiten, der Rest in Spieleinheiten. `breite` liegt quer, `laenge` in Richtung `drehung` (0 = nach +x, gegen den Uhrzeiger).
  `form` nur für Umrisse, die kein Kasten sind; dann zählen `breite` und `laenge` nicht. `eintrag` ist der Eintrag, aus dem es entstand.
- `shape()["hindernisse"]`: je Eintrag `{"ring", "sperre", "unten", "oben", "fehler": bool}`; ihre Texte stehen in `fehler` mit `"hindernisse": [Nummer ab 0]`, `gueltig` ist dann falsch.
- `follow()["koerper"]` und `foreign()` enthalten nur noch Hindernisse mit `boden`, Deko und Brücken.
- `editor.json` bekommt `"hindernisse"`: je Kasten Mitte, Größe, Drehung und das `polygon` dazu. Passt das Polygon nicht zu `track.json`, wird es verworfen.

- [ ] **Step 1: Tests.**
  - `test_obstacles_untouched`: Kasten, gedrehter Kasten, L-Form, einer mit `visible: false`, `material` und fremdem Feld, einer mit `boden`: `result(state())` gibt `blocks` Wort für Wort zurück.
  - `test_turning_many_times`: 360-mal um 1° drehen, jedes Mal über `result` und neu öffnen → Größe unverändert, Ecken höchstens 1 daneben.
  - `test_change_one`: nur `polygon`, `height` und `style` dieses Eintrags ändern sich, die anderen Felder und Einträge nicht.
  - `test_state_from_before_there_were_obstacles`: Zustand ohne den Schlüssel → die der Datei.
  - `test_mine_or_theirs`: `store.save(..., force=True)` über eine geänderte Datei → Hindernisse des Zustands plus die mit `boden` aus der Datei, keines doppelt.
  - `test_beside_the_road`, `test_on_the_grid`, `test_far_outside`: `gueltig` falsch, je ein Text („Hindernis 2: …“) mit Ort und Nummer. Auf dem Raster zählt die Sperre, mit `start.slots`.
  - `test_nonsense`: NaN, 1001 Einträge, `hoehe` 0 oder 3001, Größe 0 → `ProjectError`.
  - `test_shape_is_what_is_built`: `ring`, `sperre`, `unten`, `oben` gegen den gebauten Kasten, flach und am Hang, höchstens 1 Einheit daneben.
- [ ] **Step 2:** Expected: FAIL, Schlüssel fehlt.
- [ ] **Step 3:** Umsetzen. Prüfung auf der Straße mit `stand.under` und den Ringen aus `road.floors()`, Ergebnis je (Ring, Straße) behalten. Der Text bei Konflikt sagt jetzt, dass auch die Hindernisse von hier bleiben, außer denen auf Brücken.
- [ ] **Step 4:** Expected: OK. `shape` mit 30 Hindernissen messen: höchstens 30 ms bei 120 und 70 ms bei 400 Querschnitten, damit bis zum Bild die Grenzen aus den Vorgaben bleiben; beim Ziehen eines Punktes, wenn also alle neu geprüft werden.
- [ ] **Step 5: Commit** `mmtrack edit: obstacles are part of the state`

### Task 5: Der Umweg aus einem eigenen Prozess

**Files:** Modify `server.py`, `project.py` (`follow` gibt bei automatischer Linie mit Hindernissen `linie: []`), neu in `trackdir.py`. Test `test_server.py`, `test_trackdir.py`.

**Interfaces:**
- Consumes: `trackdir.complete`.
- Produces: `trackdir.detour(stock, j) -> {"linie": [[x, y, z]], "teile": [[x, y, z]], "fehler": [str]}` in Seiten-Einheiten, wirft nie wegen der Strecke. Anfrage `linie` mit `{ordner, zustand, nr}` → `{"nr", "linie", "teile", "fehler": [Meldung wie in shape]}`.

- [ ] **Step 1: Tests.** `detour` gleich der Linie im gebauten Paket; kein Platz → `fehler` mit einem Satz; ohne Disc → `linie` leer und kein Fehler. Server: Während `linie` rechnet (mit einer langsamen Attrappe von 2 s), antwortet `form` in unter 100 ms; nach `close` läuft kein Kindprozess mehr.
- [ ] **Step 2:** Expected: FAIL.
- [ ] **Step 3:** Umsetzen mit `concurrent.futures.ProcessPoolExecutor(1, multiprocessing.get_context("spawn"))`, erst bei der ersten Anfrage gestartet. Stirbt er, wird er einmal neu gestartet, danach ein Hinweis. Die `.GT` der Vorlage bleibt im Server gemerkt.
- [ ] **Step 4:** Expected: OK. **Step 5: Commit** `mmtrack edit: the way round obstacles, computed aside`

### Task 6: `hindernisse.js`

**Files:** Create `editor/hindernisse.js`, `tests/js/hindernisse.test.mjs`. Modify `server.py` (`FILES`).

**Interfaces – Produces** (Zustand wird nie verändert, wie in `modell.js`):
- `setze(zustand, form, [x, y]) -> {zustand, nummer}`: 200 × 200 × 200, `drehung` nach dem nächsten Stück von `form.mitte`, Farbe des zuletzt gesetzten oder `farbe:2f6fd0`.
- `schiebe(zustand, nummern, dx, dy)`, `drehe(zustand, nummer, grad, rasten)`, `ziehe(zustand, nummer, seite, [x, y])` (`seite`: `vorn|hinten|links|rechts`; die gegenüberliegende Kante bleibt, kleinstes Maß 20), `stelle(zustand, nummern, felder)`, `verdopple(zustand, nummern) -> {zustand, nummern}` (300 daneben), `loesche(zustand, nummern)`.
- `umriss(h) -> [[x, y]]`, `griffe(h) -> {dreh, vorn, hinten, links, rechts}`, `trifft(zustand, x, y, umkreis, gewaehlt) -> {art: "hindernis" | "dreh" | "kante", nummer, seite?} | null`; oben liegende zuerst.

- [ ] **Step 1: Tests**, je einer pro Funktion, dazu: Ziehen an einer Kante eines um 30° gedrehten Kastens lässt die gegenüberliegende Kante auf 1e-9 stehen; Rasten trifft Vielfache von 15; eine `form` hat keine Kantengriffe; `umriss` gleich `shape().hindernisse[i].ring` für fünf feste Beispiele aus `test_project.py` (gleiche Zahlen in beiden Tests, höchstens 0,001).
- [ ] **Step 2:** `node --test tools/mmtrack/tests/js/hindernisse.test.mjs`. Expected: FAIL, Modul fehlt.
- [ ] **Step 3:** Umsetzen. **Step 4:** Expected: OK. **Step 5: Commit** `mmtrack edit: obstacles as numbers`

### Task 7: Bedienung in 2D, Panel und 3D

**Files:** Modify `app.js`, `ansicht.js`, `panel.js`, `raum.js`, `ansicht3d.js`, `index.html`, `stil.css`, `browser_smoke.mjs`, `raum.test.mjs`.

**Interfaces:**
- Consumes: Tasks 1, 4, 5, 6.
- Produces: `offen.auswahl` (Set der gewählten Hindernisse, nie zugleich mit `offen.wahl` gefüllt), `offen.setzt` (bool), `offen.waehleHindernisse(nummern)`; `raum.hindernisse(form, zustand, farben) -> Float32Array`; `window.editor.hindernisse()` für den Browser-Test.

- [ ] **Step 1: Browser-Test erweitern:** Taste H und Klick setzt; ziehen; am Griff drehen; Kante ziehen; Höhe und Farbe im Panel; Strg+D; Entf; Strg+Z über alles zurück; Klick in 3D wählt; über den Rand ziehen gibt roten Text, „Bauen“ gesperrt, Klick auf den Text wählt das Hindernis; Straße zu schmal → Text des Umwegs, „Bauen“ gesperrt;
  Hindernis löschen, während der Umweg rechnet → keine Meldung dazu; Sicherungskopie nach Neustart bringt es wieder; danach bauen, Expected `BROWSER OK`. `raum.test.mjs`: Dreiecke gleich `ring`, `unten`, `oben`.
- [ ] **Step 2:** Expected: FAIL beim ersten Schritt.
- [ ] **Step 3:** Umsetzen.
  - 2D: Form gefüllt in ihrer Farbe, Sperre dünn gestrichelt, Fehler rot; Punkte und Griffe der Straße gewinnen beim Klicken, Hindernisse vor der Straße. Beim Setzen Fadenkreuz und Hinweiszeile; Esc bricht ab. Pfeiltasten wie bei Punkten.
  - Panel: Breite, Länge, Höhe, Drehung, Farbe, „Verdoppeln“, „Löschen“; ohne Auswahl der Knopf „Hindernis setzen“. Ein Stil, der keine Farbe ist, wird genannt wie bei der Straße.
  - Umweg: ein dritter `Neueste` in `app.js` nach `folgen`; seine Fehler zählen wie Formfehler, seine Antwort gilt nur für den Stand, der sie bestellt hat. Bis dahin steht unten „Die Fahrlinie wird berechnet“.
  - 3D: Körper in ihrer Farbe, gewählte mit gelber Kante, niedrige Wand aus Task 1.
- [ ] **Step 4:** JavaScript-Tests und Browser-Durchlauf. Expected: OK, `BROWSER OK`. Zeit von der Maus bis zum Bild mit 30 Hindernissen, normale und 152 200 lange Strecke: Grenzen aus den Vorgaben.
- [ ] **Step 5:** Bilder ansehen (2D, 3D, Fehlerfall, dunkles Farbschema). **Step 6: Commit** `mmtrack edit: obstacles can be placed and edited`

### Task 8: Spielprobe, Doku, Schluss

**Files:** Modify `docs/strecken-editor.md`, `TESTS.md`, `NOTES.md`, `README.md` (ein Satz).

- [ ] **Step 1: Im Spiel** eine Strecke, die im Editor entstand (Hügel, fünf Hindernisse): ein Rennen über drei Runden und ein Vs-Lauf mit Figur an vorderer Wand und Hindernis. Die Kamera im Vs-Modus messen; blickt sie anders, Befund in `NOTES.md` unter „Offene Fragen“ und im Bericht.
- [ ] **Step 2:** Speicherbedarf der 152 200 langen Strecke vorher, nachher und mit 30 Hindernissen; passt es nicht mehr ohne 8 MB, im Bericht sagen.
- [ ] **Step 3: Doku:** Bedienung, die 60 Sperre, niedrige Wand, 300 Platz für die Linie, neue Meldungen, „alte Strecken einmal neu bauen“; der Abschnitt zum Knopf „Fahrlinie um Hindernisse legen“ sagt, dass er auf neuen Strecken nicht mehr nötig ist. Erledigte offene Frage in `NOTES.md` streichen.
- [ ] **Step 4:** Alles einmal, in unabhängigen Teilen nebeneinander: Python, JavaScript, Browser, `check "$CUE"`, Blender-Tests und Kurztest (`SMOKE OK`); fünf Pakete umgebauter Originalstrecken bytegleich mit `master`.
- [ ] **Step 5: Commit** `Docs: obstacles in the own editor`
- [ ] **Step 6: Eine Schlussprüfung** des ganzen Zweigs; nur Critical und Important beheben, je mit einem Test, der vorher scheitert.
- [ ] **Step 7:** Bilder und Bericht an den Nutzer, dann wegen Mergen, Pushen und `vr` fragen.
