# Strecken-Editor Teil 18, Stufe 1: Eigener Editor in 2D – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ohne Blender eine neue Strecke von oben zeichnen, live geprüft, und per Knopf bauen, installieren und fahren.

**Architecture:** `python3 -m tools.mmtrack edit` startet einen kleinen HTTP-Server auf `127.0.0.1` und öffnet die Oberfläche im Browser. Die Seite verwaltet nur Stützpunkte und Einstellungen; Form, Prüfungen und Vorgaben rechnet
`tools/mmtrack`. Gebaut wird mit `mmtrack pack` in einem eigenen Prozess, also mit denselben Bytes und ohne das Ziehen zu bremsen. Gefahren wird aus einem Testordner mit Verweisen auf den Spielordner.

**Tech Stack:** Python 3 Standardbibliothek (`http.server`, `subprocess`, `tomllib`), HTML/CSS/JavaScript-Module mit Canvas 2D, ohne Bibliotheken. Nur für Tests: Node (`node --test`) und ein Chromium über das DevTools-Protokoll.

**Spec:** `docs/superpowers/specs/2026-12-27-strecken-editor-teil18-eigener-editor-design.md` (hier Stufe 1; die 3D-Vorschau bekommt einen eigenen Plan)

## Global Constraints

- Projekte und Bauergebnisse aus Teil 1 bis 17 bleiben bytegleich. `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`. Das Blender-Add-on verhält sich wie bisher.
- Regeln der Straße gibt es nur in `tools/mmtrack`, nie ein zweites Mal in JavaScript. JavaScript darf Stützpunkte bearbeiten (verschieben, einfügen, löschen, Griffe ausrichten), aber nichts prüfen.
- Öffnen und Speichern ohne Änderung schreibt keine Datei. Unbekannte Felder in `track.json` bleiben erhalten.
- Nur Standardbibliothek und Browser; nichts aus dem Internet, kein Paketmanager, kein Build-Schritt.
- Server nur auf `127.0.0.1`, freier Port. Jede Anfrage an `/api/` braucht das Kennwort; `Host` und `Origin` werden geprüft. Schreiben nur in Streckenordner, Einstellungen, Testordner und, nach Knopfdruck, `mods/installed`.
- „Fahren“ ändert keine Datei des Nutzers. Der Editor beendet nie ein Spiel.
- `project.py` und `curve.py` rechnen auf Daten, ohne Dateien, Server oder Uhr (Weg zur Webseite).
- Oberfläche und Meldungen deutsch; Kommentare und Docstrings englisch wie im Bestand.
- Nie generierten Code ändern; nichts in `psxrecomp/` oder `recomp-ui/`; keine Spieldaten committen; vor jedem Commit `.gitignore` und `git status` prüfen (`.claude/` nie committen). Kein Push, kein Merge ohne den Nutzer.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. `export PYTHONPATH=/home/taktloss/Projects/MicroManRecomp/psxrecomp/tools`. Eine Datei: `python3 -m unittest discover -s tools/mmtrack/tests -p test_X.py`. Alle:
  `ls tools/mmtrack/tests/test_*.py | xargs -n1 basename | xargs -P 5 -I{} python3 -m unittest discover -s tools/mmtrack/tests -p {}`. Blender: `python3 -m unittest discover -s tools/blender/tests` und
  `timeout 300 blender -b --factory-startup --python-use-system-env --python tools/blender/tests/blender_smoke.py` (Zeile `SMOKE`). JavaScript: `node --test tools/mmtrack/tests/js/`.
- Prüfungen kurz halten: 1 bis 2 Rennen je Szene, eine Schlussprüfung, Befehle etwa eine Minute, höchstens 4 Prozesse, nichts Großes in `/tmp`.

## Ablauf und Parallelität

- Zweig `strecken-editor-teil18-eigener-editor`; parallele Tasks in eigenen Worktrees.
- **Welle A:** Task 1 (Spiel), Task 2 (Kurve), Task 3 (Straße mit Fehlern).
- **Tor nach Task 1:** Läuft das Spiel nicht aus dem Testordner oder ändert es dabei Dateien des Nutzers, anhalten und den Nutzer fragen. Alles andere passt nur Task 6 an.
- **Welle B:** Task 4 (Projekt), dann parallel Task 5 (Server), Task 6 (Fahren), Task 7 (Bearbeiten in JavaScript).
- **Welle C:** Task 8 (Oberfläche), Task 9 (Prüfung im Browser und im Spiel), Task 10 (Doku), Schlussprüfung.
- Nur ein Agent startet das Spiel (offscreen). Prüfsummen von `mods/`, `saves/`, `settings.toml`, `input.ini`, `keybinds.ini` vorher und nachher; `mmtrack.meinestrecke` bleibt unberührt; nur eigene Prozesse beenden.

## Review Focus

1. Der Nutzer wechselt zwischen Blender und Editor am selben Ordner: Nichts geht verloren, die neuere Fassung wird nie still überschrieben (Task 4, 5).
2. Das Editorfenster liegt lange verdeckt, während das Spiel läuft: Der Server beendet sich nicht, denn Browser drosseln Zeitgeber in verdeckten Fenstern (Task 5).
3. Der Nutzer zieht einen Punkt genau auf einen anderen oder zieht die Straße zu einer Acht: Die Kurve bleibt sichtbar und bearbeitbar, kein Absturz (Task 3, 4).
4. Streckenordner mit Leerzeichen, Umlauten und Anführungszeichen im Pfad: Bauen, Installieren und Fahren gehen (Task 5, 6).
5. Eine ältere Antwort trifft nach einer neueren ein: Die Straße springt nicht zurück (Task 7).

## Dateien

| Datei | Aufgabe |
|---|---|
| `tools/mmtrack/curve.py` (neu) | Stützpunkte ↔ `strasse`; umgezogen aus `convert.py` |
| `tools/mmtrack/road.py` | zusätzlich `survey`: Form und Fehler zusammen, mit Orten |
| `tools/mmtrack/project.py` (neu) | eine geöffnete neue Strecke als Daten |
| `tools/mmtrack/store.py` (neu) | Ordner, Einstellungen, Sicherungen lesen und schreiben |
| `tools/mmtrack/job.py` (neu) | `mmtrack pack` als Prozess, Ausgabe als Meldungen; Installieren |
| `tools/mmtrack/play.py` (neu) | Testordner und Spielstart |
| `tools/mmtrack/server.py` (neu) | HTTP, Kennwort, Lebensdauer |
| `tools/mmtrack/editor/` (neu) | `index.html`, `stil.css`, `api.js`, `modell.js`, `ansicht.js`, `profil.js`, `panel.js`, `app.js` |
| `Strecken-Editor.desktop`, `scripts/strecken-editor.sh` (neu) | Start aus dem Dateimanager |

**Koordinaten der Seite** sind die von Blender: 1 = 1000 Spieleinheiten, y nach oben, Höhe nach oben positiv. Umgerechnet wird nur in `curve.to_view` und `curve.from_view`. Angezeigt werden Spieleinheiten.

---

### Task 1: Testordner und Streckenwahl im Spiel

**Files:** nur git-ignoriert: `.superpowers/research/teil18/`, Ergebnis `.superpowers/research/teil18/tor.md`

Vorbild: `build-release/peerB` und die Startskripte in `.superpowers/research/teil17/t8/`. Aufruf dort: `./Micro_Maniacs__Recompiled --no-launcher --game game.toml --disc "$CUE"`.

- [ ] **Step 1: Prüfsummen** aller Dateien in `build-release/` (ohne `cache`, `generated`, `CMakeFiles`, `_deps`) und `saves/` festhalten.
- [ ] **Step 2: Testordner von Hand.** Verweise auf alles in `build-release`, außer: eigene Kopien von `settings.toml`, `input.ini`, `keybinds.ini`, `launcher-window.ini`; eigenes `mods/` mit Verweisen auf `bundled`, `texture-packs` und jedes Paket in `installed`,
  dazu ein Paket einer neuen Strecke und eine angepasste `state.toml`; leerer Kartenordner über `--memcard-dir`. Starten mit und ohne `--no-launcher`. Festhalten: Wird das Paket geladen? Gelten Einstellungen und Tasten? Wo landen die Karten?
- [ ] **Step 3: Was schreibt das Spiel?** Nach einem Rennen und normalem Ende Prüfsummen vergleichen. Jede geänderte Datei des Spielordners (Verdacht: `psx_last_run_report.json`, `overlay_captures.json`, `overlay_captures.json.d`, `cache`) kommt auf die Liste „kopieren
  oder leer lassen“ statt „verweisen“. Wiederholen, bis nichts mehr abweicht.
- [ ] **Step 4: Streckenwahl mit leerer Karte.** Für RATMAZE1, SLICDICE, TOYSWEEP, DIY, SK8BOARD festhalten, ob und in welchem Modus man sie im Menü wählen kann und auf welchem Weg. Wo nicht: mit `mmr.cheats`/`secret-options` die Geheimoption „alle Strecken“ einschalten,
  speichern, neu starten; bleibt die Freigabe? Knopffolge und deutschen Wortlaut der Menüpunkte notieren.
- [ ] **Step 5: `tor.md`** mit: Liste „verweisen / kopieren / leer“, Startbefehl, Weg zu jeder Vorlage als ein deutscher Satz für die Oberfläche. Aufräumen, Prüfsummen gleich.

### Task 2: Die Kurvenrechnung zieht um

**Files:**
- Create: `tools/mmtrack/curve.py`, `tools/mmtrack/tests/test_curve.py`
- Modify: `tools/blender/mmtrack_blender/convert.py:1018-1472`, `tools/blender/mmtrack_blender/ops.py`, `tools/blender/tests/test_convert.py`

**Interfaces — Produces** (`curve.py`; Verhalten der umgezogenen Funktionen unverändert):
- `CurveError(Exception)` mit `messages: list[str]`
- `to_view(p) -> (x, y, z)`, `from_view(p) -> [x, y, z]` (wie `convert.to_blender`/`from_blender`; `from_view` verlangt endliche Zahlen, sonst `CurveError`)
- umgezogen: `road_props`, `road_to_curve`, `sample_line`, `curve_marks`, `auto_handles`, `fit_curve`, `road_from_curve`, `keep_road`, `error_place` mit ihren Hilfen und Konstanten
- neu: `settle(anchors) -> anchors`, wobei ein Anker `(co, left, right, radius, (kind_left, kind_right))` ist und die Arten `AUTO`, `ALIGNED`, `FREE`, `VECTOR` heißen: rechnet die Griffe von `AUTO` und `VECTOR` aus den Nachbarn neu, die anderen bleiben

`convert.py` wird ohne `mmtrack` geladen und behält darum `to_blender`/`from_blender`. `ops.py` ruft nach `core(context)` `mmtrack.curve` direkt; in `convert.py` bleiben keine toten Kopien.

- [ ] **Step 1:** Vor dem Umzug mit dem alten Code eine Vergleichsdatei im Scratchpad erzeugen: `fit_curve` und die daraus wieder abgetasteten `punkte` für die Strecken in `.superpowers/research/teil17/abschluss2/strecken/*` und `road.oval()`.
- [ ] **Step 2:** Die Tests der umgezogenen Funktionen aus `test_convert.py` (`RoadTest` und was sie sonst berührt) nach `test_curve.py` verschieben und auf `curve` umstellen; dazu neu:

```python
def test_same_places_as_blender(self):          # in test_convert.py
    for p in [(0, 0, 0), (12345, 678, -4194)]:
        self.assertEqual(curve.to_view(p), convert.to_blender(p))
        self.assertEqual(curve.from_view(curve.to_view(p)), convert.from_blender(convert.to_blender(p), "", []))

def test_settle_moves_automatic_handles_only(self):
    anchors = [(co, left, right, r, kinds) for _, (co, left, right, r), kinds in curve.fit_curve(road.oval())]
    moved = [((co[0] + 1, *co[1:]), *rest) if i == 0 else (co, *rest) for i, (co, *rest) in enumerate(anchors)]
    got = curve.settle(moved)
    for i in (-1, 0, 1):
        if moved[i][4] == ("AUTO", "AUTO"):
            self.assertEqual(got[i][1:3], curve.auto_handles(moved[i - 1][0], moved[i][0], moved[(i + 1) % len(moved)][0]))
    self.assertEqual([a[0] for a in got], [a[0] for a in moved])

def test_settle_keeps_free_handles(self):
    a = [((0., 0., 0.), (-1., 0., 0.), (0., 2., 0.), 1., ("FREE", "FREE"))] * 3
    self.assertEqual(curve.settle(a), a)
```

- [ ] **Step 3:** Laufen lassen. Erwartet: FAIL (`curve` fehlt).
- [ ] **Step 4:** Umziehen, `settle` schreiben, `ops.py` anpassen. Stellen mit `except convert.ConvertError`, durch die jetzt ein `CurveError` kommen kann, fangen beide (`ops.py:335, 605, 675, 714`).
- [ ] **Step 5:** `test_curve.py`, Blender-Suite und Blender-Kurztest grün; Vergleichsdatei aus Step 1 gleich. Ohne eingestellten Repo-Ordner kommt weiter die Meldung „Repo-Ordner in den Add-on-Einstellungen …“, auch beim Import einer neuen Strecke.
- [ ] **Step 6: Commit** `mmtrack: the curve of a road moves from the add-on into the core`

### Task 3: Straße und Fehler zusammen

**Files:** Modify `tools/mmtrack/road.py:158-300`; Test `tools/mmtrack/tests/test_road.py`

**Interfaces — Produces:**
- `class Problem(NamedTuple): text: str; places: list[int]` (Nummern der Querschnitte ab 0, leer ohne Ort)
- `survey(strasse) -> tuple[Road | None, list[Problem]]`: wirft nie `RoadError`. `None` nur, wenn sich keine Form rechnen lässt (kaputte Felder, weniger als `FEWEST` Punkte, zwei Nachbarn am selben Ort)
- `read(strasse) -> Road` bleibt nach außen gleich: `RoadError([p.text for p in problems])`, sobald es Probleme gibt

- [ ] **Step 1: Tests**

```python
def test_survey_gives_shape_and_faults(self):
    s = road.oval(); s["punkte"][5]["breite"] = 300
    got, problems = road.survey(s)
    self.assertEqual(len(got.points), 34)
    self.assertEqual([p.places for p in problems], [[5]])
    with self.assertRaises(road.RoadError) as e:
        road.read(s)
    self.assertEqual(e.exception.messages, [p.text for p in problems])

def test_survey_without_a_shape(self):
    s = road.oval(); s["punkte"][1] = dict(s["punkte"][0])
    got, problems = road.survey(s)
    self.assertIsNone(got)
    self.assertEqual(problems[0].places, [0, 1])

def test_survey_of_nonsense(self):
    for s in (None, {}, {"punkte": 3, "wand": []}, {"punkte": [], "wand": {"hoehe": 1, "links": True, "rechts": True}}):
        self.assertIsNone(road.survey(s)[0])
        self.assertTrue(road.survey(s)[1])

def test_lap_has_no_place(self):                 # the oval shrunk to a third
```

Dazu je ein Fall für zu eng, zu steil, zu nah (zwei Orte) und eine Acht; alle vorhandenen Tests von `read` bleiben unverändert.

- [ ] **Step 2:** FAIL. **Step 3:** umsetzen; `_check` liefert `Problem`. **Step 4:** ganze mmtrack-Suite grün, Wortlaut aller Meldungen gleich.
- [ ] **Step 5: Commit** `mmtrack: a road can be looked at while it has faults`

### Task 4: Eine Strecke als Daten

**Files:** Create `tools/mmtrack/project.py`, `tools/mmtrack/store.py`, `tools/mmtrack/tests/test_project.py`, `tools/mmtrack/tests/test_store.py`

**Interfaces**
- Consumes: Task 2, Task 3, `course.line(road)`, `course.default_items(road, stock)`, `trackdir.off_road(road, j, manual)`, `trackdir.write_json`, `trackdir.new`
- Produces `project.py`:
  - `ProjectError(Exception)` mit `messages`
  - `Project(j: dict, side: dict | None)`; Attribute `notes: list[str]`, `mod_id: str | None`, `name: str | None`
  - `state() -> dict`: `{"stuetzen": [{"ort", "links", "rechts": [x, y, z], "radius": float, "art": [str, str]}], "einstellungen": {"breite", "hoehe": int, "links", "rechts", "hintergrund": bool, "boden", "wand": [stil], "zielzeit": int | None, "teile": "auto" | "aus" | "eigen", "linie": "auto" | "eigen"}}`
  - `shape(state) -> dict`: `{"stuetzen", "gueltig": bool, "laenge": int | None, "mitte", "links", "rechts": [[x, y, z]], "stuetze": [int], "waende": [[[x, y]]], "start": {"ort", "richtung"} | None, "fehler": [Meldung]}`; `mitte` ist immer da, `stuetze[i]` nennt den Stützpunkt vor Querschnitt i
  - `Meldung = {"text": str, "orte": [[x, y]], "stuetzen": [int]}`
  - `follow(state, items: bytes | None) -> dict`: `{"linie": [[x, y, z]], "teile": [[x, y, z]], "start": …, "hinweise": [Meldung]}`; `items` ist Chunk 6 der Vorlage, `None` ohne Disc
  - `foreign() -> list[list[[x, y]]]`: Umrisse von `blocks`, `decor`, `befahrbar`
  - `result(state) -> tuple[dict, dict]`: `track.json` und `editor.json`
  - `message(text, state) -> Meldung`: für Ausgaben des Baus; Orte aus „(x, y)“ im Text
- Produces `store.py`:
  - `settings() -> dict`, `save_settings(dict)`; Ort `$XDG_CONFIG_HOME/mmtrack/editor.json` (sonst `~/.config`, unter Windows `%APPDATA%`); `MMTRACK_CONFIG` überschreibt den Ordner für Tests
  - `check_settings(cue, spiel, strecken) -> list[str]`
  - `tracks(root) -> [{"ordner", "name", "vorlage", "neu": bool}]`
  - `folder_name(name) -> str`, `mod_id(name) -> str`
  - `load(folder) -> tuple[Project, str]` und `save(folder, project, state, stamp, force=False) -> str`; der Stempel ist sha256 der `track.json`; `Conflict(Exception)`, wenn er nicht mehr passt
  - `backup(folder, state, stamp)`, `backup_of(folder) -> dict | None`, `drop_backup(folder)`

**Regeln**
- `editor.json`: `{"format": 1, "name", "mod_id", "breite", "stuetzen", "herkunft", "punkte_sha256"}`. `herkunft` ist `curve_marks` der ersten Öffnung und bleibt für immer dieselbe; so ergeben gleiche Stützpunkte nach jedem Öffnen gleiche `punkte`.
  `punkte_sha256` ist der Hash der `punkte` in `track.json`. Passt er nicht oder ist die Datei kaputt: neu aus `fit_curve`, dazu eine Notiz; Name und Mod-ID bleiben, wenn lesbar.
- Ist der Zustand gleich dem geöffneten, liefert `result` die alten `punkte` Zahl für Zahl, auch wenn nur Farben geändert sind (wie `keep_road`). `save` schreibt nur Dateien, deren Inhalt sich ändert, und immer über eine Datei daneben und `os.replace`.
- „teile“: `auto` lässt das Feld weg, `aus` schreibt `[]`, `eigen` lässt die Liste stehen. „linie“: `auto` entfernt `racing_line` und `start`, `eigen` lässt sie stehen.
- Orte in Meldungen: „Punkt 17 bei (x, y)“ wird „Punkt N“ mit dem nächsten Stützpunkt entlang der Straße, ab 1 gezählt; „Zwischen Punkt N und Punkt N“ wird „Bei Punkt N“.
- Mod-ID: `mmtrack.` und der Name klein, ä→ae, ö→oe, ü→ue, ß→ss, alles andere außer a–z und 0–9 weg; leer → Fehler. Ordnername: Name ohne `/ \ : * ? " < > |` und Steuerzeichen, nicht `.` oder `..`, höchstens 60 Zeichen.
- Eine Strecke ohne `strasse` weist `Project` ab: „Das ist eine umgebaute Strecke des Spiels, sie geht nur in Blender.“

- [ ] **Step 1: Tests `test_project.py`**

```python
def test_untouched_state_changes_nothing(self):      # also for the 68-point oval, whose straights get joined
    for s in (road.oval(), doubled(road.oval())):
        j = track(s); p = project.Project(copy.deepcopy(j), None)
        self.assertEqual(p.result(p.state())[0], j)

def test_points_stay_where_the_user_put_them(self):
    p = project.Project(track(road.oval()), None)
    state = p.state(); state["stuetzen"][2]["ort"][0] += 1.5
    state["stuetzen"] = p.shape(state)["stuetzen"]
    j, side = p.result(state)
    again = project.Project(json.loads(json.dumps(j)), json.loads(json.dumps(side)))
    self.assertEqual(again.state(), state)
    self.assertEqual(again.result(again.state())[0], j)
    self.assertEqual(again.notes, [])

def test_blender_changed_the_road(self):             # another point in "punkte": fitted anew, name kept, one note
def test_broken_side_file(self):                     # {}, [], {"format": 9}, wrong types: opened, one note
def test_only_colours(self):                         # "punkte" as before, "aussehen" new
def test_unknown_fields_stay(self):                  # top level and in "strasse"
def test_line_by_hand(self):                         # "eigen" keeps racing_line and start; "auto" drops both
def test_items(self):                                # auto / aus / eigen
def test_figure_of_eight(self):                      # gueltig False, a message with two anchors, mitte is there
def test_anchor_on_anchor(self):                     # two anchors at one place: no exception, mitte is there
def test_messages_name_anchors(self):                # "Punkt 3", not the number of the cross-section
def test_nan_and_nonsense_state(self):               # ProjectError, not a traceback
def test_foreign_outlines(self):
```

- [ ] **Step 2: Tests `test_store.py`**: `save` ohne Änderung lässt Bytes und Änderungszeit einer von Hand formatierten `track.json` stehen; geänderte Datei auf der Platte → `Conflict`, mit `force=True` geschrieben; `mod_id("Über Stock & Stein")` = `mmtrack.ueberstockstein`; `folder_name("../x")`
  enthält keinen Pfad; Sicherung hin und zurück; `check_settings` nennt fehlende `.cue`, falsche Disc, Spielordner ohne Programm oder `mods/`.
- [ ] **Step 3:** FAIL. **Step 4:** umsetzen. **Step 5:** beide Dateien grün, dazu öffnen/speichern ohne Änderung bytegleich für `.superpowers/research/teil17/abschluss2/strecken/*` (an Kopien).
- [ ] **Step 6: Zeit messen:** `shape` für das Oval, `gross` und eine Straße mit etwa 160 000 Länge, Median aus 50. Ziel: höchstens 30 ms, längste Strecke höchstens 80 ms. Reißt es das, zuerst messen, was bremst (Verdacht: `_untouched` über alle Paare).
- [ ] **Step 7: Commit** `mmtrack: a new track as data for an editor of its own`

### Task 5: Server, Bauen, Installieren

**Files:** Create `tools/mmtrack/server.py`, `tools/mmtrack/job.py`, `tools/mmtrack/tests/test_server.py`, `tools/mmtrack/tests/test_job.py`; Modify `tools/mmtrack/cli.py` (Befehl `edit [--port N] [--kein-browser]`, Hilfetext)

**Interfaces**
- Consumes: `store`, `project`, ab Task 6 `play.start`
- Produces `job.py`: `Job(cue, folder, vorlage, mod_id, version, name)` startet `[sys.executable, "-m", "tools.mmtrack", "pack", …, "--out", <folder>/paket, …]` als Liste, ohne Shell, im Projektordner; `status() -> {"fertig": bool, "ok": bool, "zeilen": [str], "paket": str | None}`;
  `install(package, game_dir, replace=False) -> {"ordner", "ersetzt_strecke": [mod_id]}`, `Exists(Exception)`; Version immer `1.0.0`
- Produces `server.py`: `serve(port=0, open_browser=True) -> int`, `make(token) -> ThreadingHTTPServer`
- Anfragen: `POST /api/<name>`, JSON rein und raus, Kopf `X-MMTrack: <Kennwort>`. Erfolg 200; Fehler 400 mit `{"fehler": [str]}`; Kennwort, `Host` oder `Origin` falsch 403.

| Name | Eingabe | Antwort |
|---|---|---|
| `start` | – | `{"einstellungen" \| null, "vorlagen": [{"id", "name"}], "grenzen": {"xy": [500, 32000], "z": [-20000, 0], "breite": [400, 3000]}}` |
| `einrichten` | `cue, spiel, strecken` | `{}` |
| `ordner` | `pfad` | `{"pfad", "eltern", "ordner": [str], "cue": [str]}` |
| `liste` | – | `{"strecken": store.tracks}` |
| `neu` | `name, vorlage, mod_id?` | wie `oeffnen` |
| `oeffnen` | `ordner` | `{"ordner", "name", "vorlage", "mod_id", "stand", "zustand", "notizen", "fremd", "form", "sicherung" \| null}` |
| `form` | `ordner, zustand, nr` | `shape` und `nr` |
| `folgen` | `ordner, zustand, nr` | `follow` und `nr` |
| `speichern` | `ordner, zustand, stand, trotzdem?` | `{"stand"}` oder `{"konflikt": true}` |
| `sichern`, `sicherung_weg` | `ordner, zustand?` | `{}` |
| `bauen` | `ordner` | `{"auftrag": str}` |
| `auftrag` | `auftrag` | `status` mit Meldungen aus `project.message` |
| `installieren` | `ordner, ersetzen?` | `{"ordner", "ersetzt_strecke"}` oder `{"vorhanden": true}` |
| `fahren` | `ordner` | `{"laeuft": bool, "strecke": str}` |

- `ordner` im Aufruf muss ein Ordner aus `store.tracks` sein, sonst 400. `GET /` und Dateien aus `editor/` (feste Liste, kein Pfad aus der Anfrage) gehen ohne Kennwort, mit `Content-Security-Policy: default-src 'self'` und `Cache-Control: no-store`.
- Die Seite wird mit `http://127.0.0.1:PORT/#<Kennwort>` geöffnet; das Kennwort kommt aus `secrets.token_urlsafe(32)`.
- **Lebensdauer:** `GET /api/lebt` bleibt offen, der Server schickt alle 5 s eine Leerzeile. Ist 30 s lang keine solche Verbindung da und kein Auftrag offen, endet er. In den ersten 120 s nach dem Start gilt die Frist nicht. Kein Zeitgeber der Seite entscheidet darüber.
- **Browser:** erster vorhandener von `brave-browser`, `google-chrome`, `chromium`, `chromium-browser`, `microsoft-edge` mit `--app=URL`, sonst `webbrowser.open`. Die Adresse steht immer auch im Terminal.
- `bauen` verlangt eine gültige Form und nimmt den gespeicherten Stand; je Ordner höchstens ein Auftrag. `ersetzt_strecke`: andere eingeschaltete Pakete in `mods/state.toml` mit derselben `circuit-…`-Funktion.

- [ ] **Step 1: Tests** gegen einen echten Server im Thread: jede Zeile der Tabelle einmal; ohne Kennwort, mit falschem `Host` (`evil.example`), mit fremdem `Origin` je 403, und es wird nichts geschrieben; `GET /../road.py` und `GET /editor/../road.py` 404; `ordner` außerhalb des Streckenordners 400;
  Körper über 4 MB 413; kaputtes JSON 400; Konflikt beim Speichern; Lebensdauer mit verkürzten Zeiten: offen gehaltene Verbindung hält ihn, Abbruch beendet ihn, ein offener Auftrag verzögert das.
- [ ] **Step 2: Tests `test_job.py`** mit gefälschtem Kommando: Erfolg, Fehlerzeilen, Pfad mit Leerzeichen, Umlaut und Anführungszeichen; `install` neu, vorhanden, ersetzen, `ersetzt_strecke`.
- [ ] **Step 3:** FAIL. **Step 4:** umsetzen. **Step 5:** grün; dazu einmal mit der Disc: Paket aus `bauen` gleich dem von `python3 -m tools.mmtrack pack` mit derselben ID, Version und demselben Namen (`diff -r`).
- [ ] **Step 6: Commit** `mmtrack edit: the server of the editor, build and install`

### Task 6: Fahren

**Files:** Create `tools/mmtrack/play.py`, `tools/mmtrack/tests/test_play.py`

**Interfaces**
- Consumes: Listen, Startbefehl und Menüwege aus `.superpowers/research/teil18/tor.md`; die Listen stehen danach als Konstanten im Code
- Produces: `prepare(game_dir, package_dir, run_dir) -> None`, `state_for(text: str, mod_id: str, feature: str, ram8: bool, unlock: bool) -> str`, `start(game_dir, cue, package_dir, run_dir) -> subprocess.Popen`, `running() -> bool`, `WAYS: dict[Vorlage, str]`
- Testordner: neben den Einstellungen, `testspiel/`; Karten in `testspiel/karten`, sie bleiben von Mal zu Mal

**Regeln:** `prepare` baut den Ordner jedes Mal neu auf, außer `karten`, und löscht dabei nur, was darin liegt; Verweise löst es, folgt ihnen aber nie. Alle Funktionen `circuit-…` stehen auf `enabled = false`, das eigene Paket auf `true`; alles andere in `state.toml` bleibt. Wo keine Verweise gehen (Windows), wird kopiert.
`unlock` nur, wenn Task 1 es für die Vorlage verlangt. Das Spiel läuft weiter, wenn der Editor endet (`start_new_session=True`), seine Ausgabe geht nach `testspiel/spiel.log`.

- [ ] **Step 1: Tests** mit einem künstlichen Spielordner: `state_for` an einer Kopie der Form aus `build-release/mods/state.toml` (mit `tomllib` gelesen: genau eine `circuit-…`-Funktion an, `mmr.cheats` unverändert, `mmr.ram8` an bei `ram8`); leere und fehlende `state.toml`; zweimal `prepare` lässt den Spielordner
  Byte für Byte gleich und die Karten stehen; ein Verweis im alten Testordner auf eine fremde Datei: die Datei bleibt; `start` ruft das Programm im Testordner mit `--memcard-dir` auf (Attrappe schreibt ihre Argumente); `running` vor, während, nach dem Lauf.
- [ ] **Step 2:** FAIL. **Step 3:** umsetzen. **Step 4:** grün. **Step 5: Commit** `mmtrack edit: drive a track in a game folder of its own`

### Task 7: Stützpunkte bearbeiten (JavaScript ohne Oberfläche)

**Files:** Create `tools/mmtrack/editor/modell.js`, `tools/mmtrack/editor/api.js`, `tools/mmtrack/tests/js/modell.test.mjs`, `tools/mmtrack/tests/js/api.test.mjs`

**Interfaces — Produces** (reine Funktionen; ein Zustand wird nie verändert, immer neu geliefert):
- `verschiebe(zustand, nummern, dx, dy)`, `setzeHoehe(zustand, nummern, z)`, `setzeBreite(zustand, nummern, einheiten)`, `setzeArt(zustand, nummer, "automatisch" | "rund" | "ecke")`
- `zieheGriff(zustand, nummer, "links" | "rechts", ort)`: `AUTO` wird `ALIGNED`; bei `ALIGNED` dreht der andere Griff mit und behält seine Länge
- `fuegeEin(zustand, stueck, t)`: teilt die Kurve nach de Casteljau, ihre Form bleibt; Breite dazwischen gemittelt
- `loesche(zustand, nummern)`: mindestens 3 bleiben, sonst unverändert
- `umdrehen(zustand)`: Reihenfolge umgekehrt, Griffe und Arten links/rechts getauscht
- `trifft(form, x, y, umkreis) -> {"art": "punkt" | "griff" | "rand" | "strasse", …} | null`
- `class Verlauf`: `merke(zustand)`, `zurueck()`, `vor()`, `geaendert()`; ein Ziehen ist ein Schritt; höchstens 200
- `api.js`: `ruf(name, daten)`; `class Neueste(ruf)`: höchstens eine Anfrage unterwegs, danach nur die letzte wartende; Antworten mit kleinerer `nr` fallen weg

- [ ] **Step 1: Tests** mit `node:test`: jede Funktion einmal mit festen Zahlen; `fuegeEin` bei t = 0,5: 20 Stellen der alten und neuen Kurve weichen höchstens 1e-9 ab; `umdrehen` zweimal ist der Anfang; `loesche` bei 3 Punkten; `Neueste`: aus 10 schnellen Aufrufen werden 2 Anfragen, die letzte gewinnt, auch wenn eine Anfrage scheitert.
- [ ] **Step 2:** FAIL. **Step 3:** umsetzen. **Step 4:** `node --test tools/mmtrack/tests/js/` grün. **Step 5: Commit** `mmtrack edit: move, insert and delete points of the road`

### Task 8: Oberfläche

**Files:** Create `tools/mmtrack/editor/index.html`, `stil.css`, `ansicht.js`, `profil.js`, `panel.js`, `app.js`; `scripts/strecken-editor.sh`, `Strecken-Editor.desktop`

**Interfaces — Consumes:** Task 5 (Tabelle), Task 7. **Produces:** `window.editor = {zustand(), form(), aufBild(ort)}` nur zum Lesen, für Task 9.

Aufbau nach der Skizze im Entwurf, Bedienung nach der Tabelle dort. Für das Aussehen den Skill `frontend-design` nutzen; helle und dunkle Darstellung nach Systemeinstellung.

- [ ] **Step 1: Rahmen:** Einrichten beim ersten Start mit Ordnerliste, Neu (Name, Vorlage mit Namen im Spiel, Mod-ID änderbar), Öffnen (umgebaute Strecken grau, „nur in Blender“), Speichern mit Strg+S, Konfliktfrage („Fassung von der Platte laden“ / „meine behalten“), Sicherung nach einem Absturz anbieten,
  Warnung beim Schließen mit ungespeicherten Änderungen. Gesichert wird 2 s nach der letzten Änderung. Vorlagennamen: RATMAZE1 Mice N Easy, SLICDICE Blade Runners, TOYSWEEP All Over The Shop, DIY Blueprint Sprint, SK8BOARD Half Pipe Dream.
- [ ] **Step 2: Ansicht:** Boden in seinen zwei Farben, Wände, Rand des erlaubten Bereichs, Raster mit Maßstab, Startlinie, Fahrtrichtung, fremde Umrisse grau, Fahrlinie und Sammelteile nach dem Loslassen, Fehlerstellen rot. Ohne gültige Form (`links`/`rechts` leer) die Mittellinie in ihrer Breite. Schieben, Zoomen zum Mauszeiger,
  Einpassen (Taste F), Auswahl mit Umschalt, Doppelklick, Entf, Strg+Z, Strg+Umschalt+Z. Scharf auch bei 175 Hz und Bildschirmskalierung (`devicePixelRatio`, Zeichnen in `requestAnimationFrame`).
- [ ] **Step 3: Höhenprofil:** Höhe über der Länge der Runde, Punkte senkrecht ziehbar, gewählter Punkt in beiden Ansichten markiert.
- [ ] **Step 4: Panel:** Punkt (Breite, Höhe, Art; bei mehreren gemeinsam) und Strecke (Wandhöhe, Wände links/rechts, je zwei Farben für Boden und Wand, Sammelteile, Hintergrund, Zielzeit mit „automatisch“, Richtung umkehren, „Fahrlinie und Start automatisch“ mit Rückfrage). Ein Bild oder eine Textur aus Blender steht als Name da und
  bleibt, bis man eine Farbe wählt. Zahlenfelder übernehmen bei Eingabe oder Verlassen.
- [ ] **Step 5: Meldungen, Bauen, Installieren, Fahren:** Liste mit Klick zur Stelle; Knöpfe gesperrt bei ungültiger Form, mit Grund; Fortschritt; nach dem Bauen Hinweise und Ort des Pakets; vor dem Ersetzen fragen; nach „Fahren“ der Satz, wie man die Strecke im Menü findet. Bricht die Verbindung zum Server ab, sagt die Seite das und lässt nichts verloren gehen.
- [ ] **Step 6: Startdateien:** Das Skript wechselt in den Projektordner und ruft `python3 -m tools.mmtrack edit`. Die `.desktop`-Datei findet ihn über `%k`; unter KDE aus Dolphin gestartet geprüft, auch wenn der Pfad Leerzeichen hat.
- [ ] **Step 7:** Von Hand im Browser durchgehen, Konsole ohne Fehler. **Commit** `mmtrack edit: the editor in the browser`

### Task 9: Prüfung im Browser und im Spiel

**Files:** Create `tools/mmtrack/tests/browser_smoke.mjs` (Node, eingebauter `WebSocket`, Chromium aus `~/.cache/ms-playwright` oder `$MMTRACK_CHROMIUM`; ohne Browser endet er mit „übersprungen“)

- [ ] **Step 1: Kurztest** gegen einen Server mit eigenem `MMTRACK_CONFIG` und leerem Streckenordner, mit echten Maus- und Tastenereignissen: einrichten, neue Strecke, Punkt ziehen, einfügen, löschen, rückgängig, Breite und Höhe ändern, Farbe wählen, speichern, neu laden (Punkte gleich), eine Acht ziehen (Bauen gesperrt, Meldung), zurück, bauen.
  Letzte Zeile `BROWSER OK`. Bilder ins Scratchpad.
- [ ] **Step 2: Reaktion messen:** von `mousemove` bis zur gezeichneten Antwort, Median und 95 %, Oval und etwa 160 000 Länge. Ziel 50 ms und 100 ms. Reißt es das Ziel, die Ursache beheben.
- [ ] **Step 3: Blender und zurück:** im Editor gezeichneten Ordner in Blender öffnen, ohne Änderung exportieren (gleiche `track.json`, `editor.json` steht), eine Änderung in Blender, wieder im Editor öffnen (Notiz, neue Form).
- [ ] **Step 4: Im Spiel:** eine im Editor gezeichnete Strecke mit Höhen über „Fahren“, ein Rennen über 3 Runden, auf RATMAZE1 und auf einer Vorlage mit Freigabe. Erwartet: Runden zählen, Prüfsummen aller Dateien des Nutzers gleich. Bild für den Nutzer.
- [ ] **Step 5: Gesamt:** alle Suiten, Blender-Kurztest, Disc-Check, 41 Exporte und die Bauergebnisse der vorhandenen Projekte gleich wie auf `master`.
- [ ] **Step 6: Commit** `mmtrack edit: a run through the editor in a real browser`

### Task 10: Doku

**Files:** Modify `docs/strecken-editor.md` (neuer Abschnitt „Der eigene Editor (Teil 18)“ vor den Blender-Teilen, mit Bild ohne Spielgrafik), `TESTS.md` (neuer Punkt), `NOTES.md` (Belege aus Task 1, Zeiten, Offenes), `README.md` (ein Satz), Spec (Nachträge, was anders gebaut ist)

- [ ] **Step 1:** Schreiben: starten, zeichnen, bauen, fahren, was in Blender bleibt, wo Einstellungen, Testordner und Sicherungen liegen. **Step 2:** Jeden Befehl der Anleitung einmal ausführen. **Step 3: Commit** `docs, notes: the editor without Blender`

## Abschluss

Eine Schlussprüfung des ganzen Zweigs (nur Kritisches und Wichtiges beheben). Danach probiert der Nutzer Stufe 1 aus; Merge, Push und Rebase von `vr` erst nach seinem OK. Dann der Plan für Stufe 2.
