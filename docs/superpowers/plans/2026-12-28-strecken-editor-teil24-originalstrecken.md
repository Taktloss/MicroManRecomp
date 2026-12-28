# Strecken-Editor Teil 24: Originalstrecken im eigenen Editor – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Der eigene Editor öffnet alle 41 Strecken des Spiels: ansehen, Hindernisse und Deko daraufstellen, Texturen ersetzen, bauen, fahren.

**Architecture:** Die Originalstrecke ist eine feste Kulisse. Der Server liest sie von der Disc und schickt sie einmal als Dreiecke an die Seite. `Umbau` (neu) bietet dieselben Methoden wie `Project`, nur ohne gezeichnete Straße; Server und Seite
benutzen beide gleich. Der Bau lernt drei Dinge: Hindernisse auf jedem Boden, den Umweg der Fahrlinie von selbst, ersetzte Texturen.

**Tech Stack:** Python 3 Standardbibliothek; JavaScript-Module und WebGL 1 ohne Bibliotheken. Nur für Tests: `node --test` und Chromium über das DevTools-Protokoll.

**Spec:** `docs/superpowers/specs/2026-12-28-strecken-editor-teil24-originalstrecken-design.md`

## Global Constraints

- Ein unveränderter Ordner baut bytegleich das Original, für alle 41 Strecken. `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Neue Strecken und Ordner ohne die neuen Felder `bodenhoehe`, `linie`, `tausch` bauen bytegleich zu `master`. Öffnen und Speichern ohne Änderung ändert keine Datei.
- `track.json` behält sein Format; die drei Felder kommen nur dazu. Blender liest und schreibt solche Ordner weiter und verliert sie nicht. Sonst bekommt das Add-on nichts Neues.
- Brücken, eigene Böden und von Hand gesetzte Fahrlinien aus Blender bleiben stehen und sind im Editor grau.
- Beim Ziehen höchstens 50 ms bis zum Bild. Die Kulisse geht nie beim Ziehen über die Leitung.
- Regeln nur in `tools/mmtrack`, nie ein zweites Mal in JavaScript. Oberfläche und Meldungen deutsch; Kommentare und Docstrings englisch.
- Im Spiel zeigt z nach unten: oben ist das kleinere z. Seiten-Koordinaten: 1 = 1000 Einheiten, Höhe nach oben (`curve.to_view`).
- Texturen des Spiels schreibt der Editor nirgends hin außer beim Anlegen des Ordners, wie `export` es heute tut. Keine Spieldaten committen; Tests benutzen `tests/synth.py` oder lesen die Disc über `$CUE`.
- Nichts in `psxrecomp/` oder `recomp-ui/` ändern, `.claude/` nie committen. Zweig `teil24-originalstrecken`. Mergen, Pushen und `vr` rebasen hat der Nutzer für das Ende freigegeben, sobald alles geprüft ist.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. `. .superpowers/research/teil17/t8/env.sh; export PYTHONPATH=$PWD:$PWD/psxrecomp/tools`. Eine Datei: `python3 -m unittest discover -s tools/mmtrack/tests -p test_X.py`.
  Alle: `bash .superpowers/research/teil22/alle.sh`. Browser: `MMTRACK_TEIL=kreuzung|rest|deko|umbau node tools/mmtrack/tests/browser_smoke.mjs "$CUE" [Bilderordner]`, letzte Zeile `BROWSER OK`.
- Das Spiel nur unsichtbar aus dem Testordner starten, immer nur eines (Port 4430); nur selbst gestartete Prozesse beenden. Ein Messlauf dauert höchstens etwa eine Minute; Läufe über alle 41 Strecken mit vier Prozessen und in Teilen.

## Review Focus

1. Ein alter Blender-Ordner mit Hindernissen, Brücke und eigener Fahrlinie: öffnen, ein Hindernis verschieben, speichern. Alles andere bleibt bytegleich (Task 4).
2. Ein Hindernis steht dort, wo zwei Straßen übereinanderliegen: Es steht auf der gewählten, auch nach Speichern und Öffnen (Task 1, 4).
3. Ein Hindernis lässt keinen Platz zum Ausweichen: Der Bau gelingt mit Hinweis, die Linie bleibt die alte (Task 2).
4. Die Disc fehlt oder wurde verschoben, während ein Ordner offen ist: eine klare Meldung statt einer leeren Seite, Speichern geht weiter (Task 5).
5. Eine ersetzte Textur wird auch von Deko oder Hindernissen benutzt: Diese behalten das Original (Task 3).

## Dateien

| Datei | Aufgabe |
|---|---|
| `tools/mmtrack/blocks.py`, `stand.py` | Hindernisse auf allen drei Bodenarten |
| `tools/mmtrack/trackdir.py`, `images.py` | Umweg im Bau, ersetzte Texturen |
| `tools/mmtrack/bahn.py` (neu) | die Straße einer Originalstrecke, soweit Deko und Hinweise sie brauchen |
| `tools/mmtrack/umbau.py` (neu) | `Umbau`: Zustand, Form, Ergebnis einer Originalstrecke |
| `tools/mmtrack/kulisse.py` (neu) | Dreiecke der Strecke für die Seite |
| `tools/mmtrack/project.py`, `store.py`, `server.py`, `play.py` | Öffnen, Speichern, Schnittstelle, Weg im Menü |
| `tools/mmtrack/editor/kulisse.js` (neu) | die Kulisse zeichnen, von oben und in 3D; treffen |
| `editor/app.js`, `panel.js`, `ansicht.js`, `ansicht3d.js`, `dialoge.js`, `index.html`, `stil.css` | Bedienung und Bild |
| `tools/blender/mmtrack_blender/convert.py`, `ops.py` | neue Felder durchreichen |
| `tests/test_bahn.py`, `test_umbau.py`, `test_kulisse.py`, `tests/js/kulisse.test.mjs` (neu) | Tests dazu |

Reihenfolge 1 bis 9. Task 1 bis 3 klären im Spiel, was der Entwurf offen lässt, bevor Bedienung entsteht. Vorlage für Task 1 ist die Wegwerfkopie `scratchpad/orig/kopie` samt `stell.py`, `umweg.py`, `start3.sh`; sie vor Beginn nach
`.superpowers/research/teil24/` kopieren, weil der Scratchpad verschwinden kann.

---

### Task 1: Hindernisse stehen auf jedem Boden

**Files:** Modify `blocks.py` (`_read`, `apply`), `stand.py` (`on_road`, `on_track`). Test `test_blocks.py`, `test_stand.py`, `test_line.py`.

**Interfaces – Produces:**
- Feld `"bodenhoehe": int` eines Eintrags in `blocks`: z des Bodens unter der Mitte beim Setzen. Mit dem Feld gilt die neue Regel, ohne das Feld genau die alte. `_read` lehnt ab, was keine ganze Zahl von −32768 bis 32767 ist, und `bodenhoehe` zusammen mit `boden`, `section` oder `ebene`.
- `stand.on_road(payload, ground, ring, own=(), seen=None, below=False, near=None)`; `near`: z, dem der gewählte Boden am nächsten liegen soll. Mit `near` zählen auch die Ebenen aus `ground.planes`, die den ganzen Umriss tragen, jede als eigenes Stockwerk.
- `stand.ground_at(ground, x, y, near) -> z | None`: der Boden unter einem Punkt, dessen Höhe `near` am nächsten liegt.
- `blocks.apply` und `stand.on_track` fragen beide `on_road(..., near=b["bodenhoehe"])`. Das ist die gemeinsame Stelle; `limit`, `line` und `start` bekommen ihr Ergebnis weiter von `on_track`.

- [ ] **Step 1: Tests.** Mit `synth` je ein Boden als Fläche, waagrechte Ebene, endlose Ebene und eine Schräge:

```python
def test_every_kind_of_ground_carries_an_obstacle(self):
    for kind, z in GROUNDS.items():                       # {"flaeche": -300, "ebene": -300, "endlos": -300, "schraeg": -350}
        errors = []
        out = blocks.apply(payload(kind), [block(bodenhoehe=z)], errors)
        self.assertEqual(errors, [], kind)
        self.assertEqual(stand.on_track(payload(kind), [block(bodenhoehe=z)], None)[0][0].low, new_box(out).bbox[5], kind)

def test_the_nearer_of_two_roads(self):
    for z in (-300, -2000):
        self.assertEqual(new_box(blocks.apply(TWO_ROADS, [block(bodenhoehe=z)], [])).bbox[5], z)

def test_without_the_field_nothing_changes(self):
    for p in PAYLOADS:
        self.assertEqual(outcome(p, block()), OLD[p])      # what master gives, bytes or message
```
  Dazu: `limit.apply` läuft mit so einem Hindernis durch (der Abbruch aus der Probe), `_read` lehnt jede verbotene Mischung mit Text ab, das Hindernis am Rand zweier Flächen ohne gemeinsame Ecken steht oder nennt den Grund.
- [ ] **Step 2: Scheitern sehen.** Expected: FAIL, `bodenhoehe` unbekannt bzw. „liegt auf keiner waagrechten Bodenebene“.
- [ ] **Step 3: Bauen.**
- [ ] **Step 4: Tests grün**, dazu `test_limit.py`, `test_storey.py`, `test_newtrack.py`.
- [ ] **Step 5: Alle Strecken.** `stell.py` auf den echten Code umstellen (8 Stellen je Strecke, `bodenhoehe` = Boden nahe der Fahrlinie). Expected: mindestens 280 von 304 nehmen es an; jedes steht höchstens 500 neben der Höhe der Linie, wo dort Boden ist. Ausreißer
  einzeln ansehen. JETSKI: prüfen, ob `visible: false` oder ein eigenes Bild als Stil geht; das Ergebnis wird die Meldung in Task 4.
- [ ] **Step 6: Im Spiel, vor allem Weiteren.** Zwei Strecken, je ein Lauf von etwa 25 s: ein Hindernis an einer Schräge, eines auf einer endlosen Ebene (CONSOLE oder CROQUET). Beide mit auffallender Farbe, die Kamera daneben. Expected: Rivalen halten an der Kante, und
  das Hindernis ist **im Bild zu sehen**, richtig herum und auf dem Boden. Ist es das nicht, erst die Ursache beheben.
- [ ] **Step 7: Commit** `mmtrack: obstacles on every kind of ground of a circuit`

### Task 2: Der Bau legt die Fahrlinie um die Hindernisse

**Files:** Modify `trackdir.py` (`complete`, `detour`, `_build`), `cli.py` (`cmd_line`). Test `test_trackdir.py`, `test_line.py`.

**Interfaces:**
- Consumes: Task 1.
- Produces: Feld `"linie": "auto"` in `track.json` einer Originalstrecke. `trackdir.complete(orig, j, hints=None, detour=True)` rechnet dann `line.rerouted` wie bei neuen Strecken. Geht es nicht, bleibt die Linie der Datei, und die Meldungen kommen als Hinweis in `hints`; der Bau bricht nicht ab. Ohne
  das Feld ändert sich nichts. `trackdir.detour(stock, j)` gibt auch für Originalstrecken `{"linie", "teile", "fehler"}`, `teile` leer.
- Bei gegabelter Linie (`line.FORK`) ist der Hinweis: `"Diese Strecke hat eine gegabelte Fahrlinie. Die Computerfahrer weichen Hindernissen dort nicht von selbst aus."`

- [ ] **Step 1: Tests:** mit `auto` und Hindernis auf der Linie weicht die gebaute Linie aus; mit `auto` ohne Hindernis bytegleich zum Original; ohne Platz gelingt der Bau, `hints` nennt das Hindernis, die Linie ist die alte; Gabel ebenso; unbekannter Wert von `linie` → `BuildError`.
- [ ] **Step 2: Scheitern sehen. Step 3: Bauen. Step 4: Grün.**
- [ ] **Step 5: Messen.** `umweg.py` über 19 Strecken. Expected: höchstens 5 s je Strecke, mindestens 20 von 38 mit Umweg, kein Absturz.
- [ ] **Step 6: Im Spiel:** eine Strecke mit einem Hindernis halb auf der Linie, Rennen 60 s. Expected: alle vier Rivalen fahren vorbei, niemand scheidet aus, die Runde zählt.
- [ ] **Step 7: Commit** `mmtrack: the racing line of a circuit goes round obstacles by itself`

### Task 3: Texturen der Strecke ersetzen

**Files:** Modify `trackdir.py`, `images.py`. Test `test_trackdir.py`, `test_images.py`.

Eigene Farben brauchen eine eigene Palette. Deshalb wird nicht das Bild im Speicher des Spiels übermalt (dann würde Gras in den Farben des Holzbodens erscheinen), sondern die Flächen zeigen auf ein eigenes Bild wie bei Teil 10.

**Interfaces – Produces:**
- Feld `"tausch": {"tttt_cccc": "bild:<name>"}` in `track.json`. `_image_names(j)` zählt diese Bilder mit.
- `trackdir.exchange(payload, original, tausch, slots, errors) -> payload`: jede **Fläche der Originalstrecke** mit dieser Textur zeigt auf das Bild. Ihr `uv` wird aus dem Rechteck der Textur auf das des Bildes umgerechnet; Ecken, Licht und Reihenfolge bleiben. Läuft in `_build` als Letztes, damit Hindernisse und Deko mit
  derselben Textur das Original behalten.
- `trackdir.exchangeable(track) -> {stil: (b, h, anzahl Flächen)}`: ohne die durchscheinenden (`visual._semi`), größte Gesamtfläche zuerst.
- Unbekannter Stil → `"Textur %s gibt es auf dieser Strecke nicht."`

- [ ] **Step 1: Tests:** nach dem Bau zeigen genau die Originalflächen der Textur auf den Slot, die Ecken des Rechtecks auf die Ecken des Bildes; Deko mit derselben Textur unverändert; jeder Eintrag der Datei bekommt dasselbe; leeres `tausch` bytegleich; unbekannter Name → Meldung.
- [ ] **Step 2: Scheitern sehen. Step 3: Bauen. Step 4: Grün.**
- [ ] **Step 5: Platz messen:** über alle 41 Strecken, wie viele der fünf größten Texturen sich gleichzeitig mit 128 × 128 ersetzen lassen (`images.room`). Ergebnis in NOTES.md.
- [ ] **Step 6: Im Spiel:** SLICDICE mit Gras statt der größten Bodentextur, ein Bild. Expected: grün, richtig ausgerichtet, keine Löcher.
- [ ] **Step 7: Commit** `mmtrack: textures of a circuit can be exchanged for own pictures`

### Task 4: `Umbau`, eine Originalstrecke als Zustand

**Files:** Create `bahn.py`, `umbau.py`, `tests/test_bahn.py`, `tests/test_umbau.py`. Modify `project.py` (`opened`, gemeinsame Teile herausziehen), `store.py` (`load`, `save`, `tracks`), `obstacles.py` (`bodenhoehe`), `schmuck.py` (`foot`), `convert.py`, `ops.py`. Test auch `test_store.py`, `test_convert.py`.

**Interfaces:**
- Consumes: Task 1–3.
- Produces:
  - `bahn.Bahn(payload, nodes)` mit dem, was `schmuck` und `sicht` von `road.Road` benutzen: `points`, `length`, `at(s)`, `way(s)`, `width(s)`, `height(x, y, z=None)`, `floors()`, `left`, `right`, `sides`, `crossings` (leer). Der Rand ist an jedem Punkt dort, wo quer zur Linie der Boden endet oder um mehr als 200 springt, höchstens 1500 entfernt.
  - `project.opened(j, side, stock=None) -> Project | Umbau`. `Umbau` hat dieselben Methoden wie `Project`: `state`, `changed`, `shape`, `follow`, `result`, `message`, `pictures`, `side_parts`, `room`, `foreign`, `road`, `remember`, dazu `name`, `mod_id`, `notes`, `by_hand`, `rects`, `j`. `store.load(folder, stock=None)` reicht die `.GT` durch: `stock(track) -> bytes | None`.
  - Zustand: `{"art": "umbau", "stuetzen": [], "hindernisse", "deko", "bilder", "tausch": {stil: "bild:…"}, "einstellungen": {"linie": "auto" | "aus" | "eigen", "menuname", "menubild"}}`. Leere `stuetzen` lassen die vorhandenen Funktionen der Seite unverändert laufen.
  - `linie`: `eigen`, wenn `racing_line` der Datei nicht die des Originals ist und kein `"linie": "auto"` dabeisteht. Neue Ordner beginnen mit `auto`; geschrieben wird das Feld erst mit dem ersten Hindernis.
  - Ein Hindernis bekommt `bodenhoehe` beim Setzen und Bewegen (`stand.ground_at`, `near` = Höhe der nächsten Stelle der Fahrlinie). Unbewegte alte Einträge bleiben, wie sie sind; steht so eines mehr als 500 unter der Linie, sagt ein Hinweis: `"Hindernis %d steht tief unter der Straße. Einmal verschieben, dann steht es darauf."`
  - `shape` liefert zusätzlich `"art": "umbau"`, `"linie"` und `"start"`; `mitte`, `links`, `rechts`, `waende` leer. `store.tracks` gibt `"art": "neu" | "umbau"` statt `"neu"`.
  - Der Teil `boden` der Deko wird für Originalstrecken nicht angeboten: Er läge unter dem vorhandenen Boden. Dafür gibt es den Tausch der Textur.

- [ ] **Step 1: Tests.** Die wichtigsten:

```python
def test_nothing_changed_nothing_written(self):
    p = opened(EXPORTED)
    self.assertEqual(p.result(p.state())[0], EXPORTED)

def test_what_blender_built_stays(self):                 # obstacles, bridge, line and start by hand, moved walls
    p = opened(FROM_BLENDER); s = p.state()
    s["hindernisse"][0]["mitte"][0] += .5
    j = p.result(s)[0]
    self.assertEqual({k: v for k, v in j.items() if k != "blocks"}, {k: v for k, v in FROM_BLENDER.items() if k != "blocks"})
    self.assertEqual(j["blocks"][1:], FROM_BLENDER["blocks"][1:])
    self.assertIn("bodenhoehe", j["blocks"][0])

def test_the_page_shows_where_it_will_stand(self):
    for state in SPOTS:
        body = p.shape(state)["hindernisse"][0]
        self.assertAlmostEqual(-1000 * body["unten"], built_box(p.result(state)[0]).bbox[5], delta=1)
```
  Dazu: Wahl oben/unten bei zwei Straßen überlebt Speichern und Öffnen; Bogen steht auf der Bahn mit Pfosten außerhalb; `sicht.Look` mit `Bahn`; Sicherung und „Meine behalten“ mit `tausch` und Hindernissen; ein Ordner ohne lesbare Disc öffnet mit Meldung; Rundreise durch `convert` behält `bodenhoehe`, `linie`, `tausch`.
- [ ] **Step 2: Scheitern sehen. Step 3: Bauen. Step 4: Grün**, dazu die alten `test_project.py`, `test_store.py`, `test_server.py`.
- [ ] **Step 5: Alle 41 Strecken** (vier Prozesse, in Teilen): exportieren, öffnen, speichern, bauen. Expected: `track.json` und `.GT` bytegleich. `shape` nach dem ersten Aufruf höchstens 20 ms mit 20 Hindernissen und 50 Teilen Deko, auf RUNONCAR und FROZENPO.
- [ ] **Step 6: Commit** `mmtrack edit: a circuit of the game as a project`

### Task 5: Kulisse und Schnittstelle

**Files:** Create `kulisse.py`, `tests/test_kulisse.py`. Modify `server.py`, `play.py`. Test `test_server.py`, `test_play.py`.

**Interfaces:**
- Consumes: Task 4.
- Produces:
  - `kulisse.pieces(track, j) -> [{"stil": "" | "tttt_cccc", "halb": bool, "hoch": bool, "anzahl": n, "zahlen": base64}]`: je Ecke acht `float32` (Ort in Seiten-Koordinaten, Farbe 0–1 mit 128 = 1 bei Texturen, u, v von 0 bis 1). `j` mit verschobenen Flächen aus Blender zählt. `hoch`: die ganze Fläche hängt mehr als 700 über der nächsten Stelle der Fahrlinie und höchstens 1500 daneben.
  - `kulisse.textures(track) -> [{"stil", "b", "h", "punkte", "farbe", "tauschbar": bool, "flaechen": n}]`, auch durchscheinende
  - `do_originale -> {"strecken": [{"id", "name"}]}`: alle 41, Namen von der Disc (`menu.read`), einmal gelesen
  - `do_umbauen {"track", "name"} -> ` Antwort wie `do_oeffnen`: legt den Ordner an (`trackdir.export`), Rechte und Prüfungen wie `do_neu`
  - `do_kulisse {"ordner"} -> {"stuecke", "texturen"}`, als `Later`; `do_oeffnen` gibt zusätzlich `"art"`
  - `play.way(track, name) -> str`: der Weg im Menü für alle 41; unbekannte Lage nennt nur den Namen
  - `do_linie`, `do_folgen`, `do_menue`, `do_bauen`, `do_fahren` gehen für beide Arten. `do_bruecke` lehnt beim Umbau ab. `do_folgen` gibt `"speicher": null | "8mb" | "voll"` nach `limits`, geschätzt aus dem letzten Bau, sonst `null`.
- [ ] **Step 1: Tests:** Zahl der Dreiecke = Flächen (Vierecke doppelt); eine bekannte Fläche mit Ort, Farbe, u/v; Balken über der Linie ist `hoch`, Boden nicht; `do_umbauen` legt an und öffnet; zweiter Name derselben Art → Meldung; fehlende Disc bei offenem Ordner → `Refused` mit Text, `do_speichern` geht weiter.
- [ ] **Step 2–4: Scheitern sehen, bauen, grün.**
- [ ] **Step 5: Messen** über alle 41: Antwort von `do_kulisse` höchstens 3 s und 8 MB. Sonst Texturen einzeln nachladen.
- [ ] **Step 6: Commit** `mmtrack edit: the server shows circuits of the game`

### Task 6: Die Seite zeigt die Strecke

**Files:** Create `editor/kulisse.js`, `tests/js/kulisse.test.mjs`. Modify `ansicht3d.js`, `ansicht.js`, `raum.js`, `app.js`, `dialoge.js`, `index.html`, `stil.css`.

**Interfaces:**
- Consumes: Task 5.
- Produces: `kulisse.js`: `lies(antwort) -> Kulisse` (ohne DOM), `Kulisse.trifft(auge, richtung) -> {ort, stil} | null`, `Kulisse.grenzen`, `class Kulissenbild { male(gl, matrix, {hoch, betont}) }`; `vonOben(mitte, massstab, b, h) -> matrix`.
- Draufsicht: die Kulisse in eine eigene WebGL-Fläche mit `vonOben`, dann auf die 2D-Fläche, 45 % abgedunkelt zur Hintergrundfarbe; `hoch` mit 25 % Deckung. Neu gemalt nur, wenn sich Ausschnitt oder Tausch ändert, nicht beim Ziehen eines Hindernisses.
- 3D: Kulisse mit Farbe je Ecke und Textur, Durchscheinendes zuletzt; darauf Hindernisse, Deko, Fahrlinie, Start wie bisher. Fahrt entlang der Linie wie bei neuen Strecken.
- Dialoge: „Neue Strecke“ fragt zuerst „Eigene Straße zeichnen“ oder „Strecke des Spiels umbauen“, dann Name und eine der 41 Strecken. „Strecke öffnen“ zeigt Umbauten mit „umgebaut: <Name>“ und ohne „nur in Blender“.
- [ ] **Step 1: JS-Tests:** Treffer auf die vordere von zwei Flächen; `vonOben` bildet einen Ort dorthin ab, wo `Ansicht.aufBild` ihn hat (Abweichung unter 0,5 Pixel); `grenzen`.
- [ ] **Step 2–4: Scheitern sehen, bauen, grün.** Ohne WebGL bleibt die Draufsicht mit Linie und Hindernissen benutzbar, mit der vorhandenen Meldung.
- [ ] **Step 5: Bilder ansehen:** RATMAZE1, SLICDICE, FIGEIGHT, NURSERY, SCAFFOLD, je von oben und in 3D. Danach ein Bild aus dem Spiel gegen die Spielkamera der Vorschau.
- [ ] **Step 6: Commit** `mmtrack edit: circuits of the game are shown from above and in space`

### Task 7: Die Seite bearbeitet die Strecke

**Files:** Modify `app.js`, `panel.js`, `ansicht.js`, `ansicht3d.js`, `auswahl.js`, `hindernisse.js`, `deko.js`, `index.html`, `stil.css`. Test JS-Tests, `browser_smoke.mjs` (Teil `umbau`).

**Interfaces:** Consumes Task 4–6.

- Hindernisse und Deko wie bei neuen Strecken; ein neues Hindernis dreht sich nach der Fahrlinie statt nach der Straße. `schluessel` nimmt `tausch` und Aussehen nicht in den Umweg auf.
- Panel ohne Auswahl: „Computerfahrer weichen Hindernissen aus“ (Haken, bei `eigen` gesperrt mit Grund), „Texturen der Strecke“ (Kacheln, größte zuerst, ersetzte mit Haken), Streckenauswahl. Bei `eigen` steht dort: „Die Fahrlinie wurde von Hand gesetzt und bleibt so.“
- Klick auf eine Fläche in 3D oder eine Kachel: diese Textur ist in beiden Ansichten hervorgehoben, das Panel bietet „Ersetzen“ und „Original“. Durchscheinende: „Diese Textur lässt sich nicht ersetzen, sie scheint durch.“
- Punkte, Breite, Wände, Höhenprofil und Brücke sind ausgeblendet; ihre Tasten tun nichts.
- Meldungszeile: „Bereit zum Bauen.“ statt der Rundenlänge; mit Umwegfehler als Hinweis, nicht als Fehler, denn der Bau gelingt.
- [ ] **Step 1: Browser-Test schreiben:** Umbau von SLICDICE anlegen; Hindernis setzen, ziehen, drehen; Umweg erscheint; Haus setzen; Bodentextur gegen Gras tauschen, im 3D-Bild grüne Pixel; sechsmal zurück, sechsmal vor, gleicher Zustand; speichern, neu laden, gleicher Zustand; bauen. Reaktion
  beim Ziehen mit 20 Hindernissen und 50 Teilen höchstens 50 ms. Danach dieselbe Seite mit einer neuen Strecke: alle Werkzeuge wieder da.
- [ ] **Step 2–4: Scheitern sehen, bauen, grün**; die anderen drei Teile des Browser-Tests auch.
- [ ] **Step 5: Commit** `mmtrack edit: obstacles, decor and textures on circuits of the game`

### Task 8: Im Spiel

- [ ] **Step 1:** Zwei Umbauten **im Editor** herstellen: SLICDICE und eine Strecke mit Schrägen (nach Task 1). Je 6 Hindernisse, 15 Teile Deko, eine ersetzte Textur, eigener Name.
- [ ] **Step 2:** Je ein Rennen, 60 s, fünf Figuren. Expected: niemand bleibt hängen, Runden zählen, höchstens so viele Ausscheiden wie im Original auf derselben Strecke (einmal zum Vergleich fahren).
- [ ] **Step 3:** Je drei Stellen: Bild aus dem Spiel neben der Vorschau. Expected: gleiche Orte, gleiche Ausrichtung, gleiche Bilder.
- [ ] **Step 4:** Netplay zu zweit, 60 s. Expected: `desync 0`, `core_mismatch 0`.
- [ ] **Step 5:** Ein Umbau auf einer Strecke ohne Platz (CROQUET): Der Editor nennt den 8-MB-Modus, das Paket startet.
- [ ] **Step 6:** Ergebnisse in NOTES.md, Commit.

### Task 9: Anleitung und Abschluss

**Files:** `docs/strecken-editor.md` (neuer Abschnitt „Strecken des Spiels umbauen (Teil 24)“; „Editor und Blender“ berichtigen), `README.md`, `TESTS.md`, `NOTES.md`, Entwurf (Ergebnisse). Bild für die Anleitung nur ohne Texturen des Spiels; sonst keins.

- [ ] **Step 1:** Blender-Smoke: ein Ordner aus dem Editor geht auf, wird geschrieben, baut gleich.
- [ ] **Step 2:** Bytevergleich gegen `master`: fünf neue Strecken, fünf umgebaute aus früheren Teilen, 41 unveränderte Exporte.
- [ ] **Step 3:** `alle.sh`, vier Browser-Teile, `check`.
- [ ] **Step 4:** Neue Erkenntnisse in den PS1-Skill (`~/Projects/claude-skills`), lokal committen.
- [ ] **Step 5: Commit** `Docs: circuits of the game in the own editor`
- [ ] **Step 6:** Eine Schlussprüfung des ganzen Zweigs; nur Critical und Important beheben, je mit einem Test, der vorher scheitert.
- [ ] **Step 7:** Mergen nach `master`, pushen, `vr` rebasen und mit `--force-with-lease` pushen (vom Nutzer freigegeben). Bericht mit Bildern; den Push des Skills erfragen.
