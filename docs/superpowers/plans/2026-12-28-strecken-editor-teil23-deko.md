# Strecken-Editor Teil 23: Deko, Bilder und Texturen – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Im eigenen Editor lassen sich fertige Deko-Teile setzen, und Wände, Boden, Hindernisse und Deko tragen Farben, Muster, eigene Bilder oder Texturen des Spiels, auch in der 3D-Vorschau.

**Architecture:** Python macht aus einem Teil mit Einstellungen seine Flächen (`schmuck.py`); in `track.json` stehen nur diese Flächen unter `decor`, wie bisher. Die Einstellungen liegen in `editor.json`, mit einer Prüfsumme der Flächen.
Bilder stehen als `bild:<name>` in den vorhandenen Stilfeldern. Die Seite bekommt Umrisse, Flächen und Bildpunkte vom Server und rechnet keine Regeln selbst.

**Tech Stack:** Python 3 Standardbibliothek; JavaScript-Module und WebGL 1 ohne Bibliotheken. Nur für Tests: `node --test` und Chromium über das DevTools-Protokoll.

**Spec:** `docs/superpowers/specs/2026-12-28-strecken-editor-teil23-deko-design.md`

## Global Constraints

- Deko wird nur gezeichnet. Böden, Wände, Wegpunkte und Fahrlinie sind mit und ohne Deko gleich.
- Flächen höchstens **1024** lang (`decor.MAX_EDGE`). Eigene Bilder höchstens **256 × 256**, voreingestellt **16 Farben**; `farben`, `raster` und `bloecke` vorhandener Einträge bleiben, wie sie sind.
- Strecken ohne Deko und ohne neue Bilder sowie umgebaute Originalstrecken bauen bytegleich zu `master`; `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`. Öffnen und Speichern ohne Änderung ändert keine Datei.
- Texturen des Spiels werden nie in eine Datei geschrieben, weder Streckenordner noch Einstellungen noch Sicherung. In `track.json` steht nur ihr Name (`tttt_cccc`).
- `track.json` behält sein Format. Deko aus Blender bleibt unverändert stehen und ist im Editor grau. Das Blender-Add-on bekommt nichts Neues.
- Beim Ziehen höchstens 50 ms bis zum Bild, auf den längsten Strecken 100 ms.
- Regeln nur in `tools/mmtrack`, nie ein zweites Mal in JavaScript. Oberfläche und Meldungen deutsch; Kommentare und Docstrings englisch.
- Im Spiel zeigt z nach unten: oben ist das kleinere z. Seiten-Koordinaten: 1 = 1000 Einheiten, Höhe nach oben (`curve.to_view`).
- Nichts in `psxrecomp/` oder `recomp-ui/` ändern, keine Spieldaten committen, `.claude/` nie committen. Zweig `teil23-deko`; kein Push, kein Merge ohne den Nutzer.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. `. .superpowers/research/teil17/t8/env.sh; export PYTHONPATH=$PWD:$PWD/psxrecomp/tools`. Eine Datei: `python3 -m unittest discover -s tools/mmtrack/tests -p test_X.py`.
  Alle: `bash .superpowers/research/teil22/alle.sh`. Bytevergleich: `bash .superpowers/research/teil22/bytes.sh` (gegen einen `git worktree` von `master`). Browser: `MMTRACK_TEIL=kreuzung|rest|deko node tools/mmtrack/tests/browser_smoke.mjs "$CUE" [Bilderordner]`, letzte Zeile `BROWSER OK`.
- Das Spiel nur unsichtbar aus dem Testordner starten, immer nur eines (Port 4430); nur selbst gestartete Prozesse beenden. Ein Messlauf dauert höchstens etwa eine Minute. Zufallsprüfungen mit festem Startwert, höchstens 20 Fälle.

## Review Focus

1. Ein Bild wird gewählt, dann Strg+Z, dann gespeichert: Es steht nicht in `track.json`, und nichts anderes geht verloren (Task 4).
2. Eine Bilddatei im Streckenordner fehlt oder ist kaputt: Die Strecke öffnet trotzdem, das Bild ist grau, die Meldung nennt den Namen (Task 4).
3. Zwei verschiedene Bilder mit gleichem Dateinamen, oder ein Name aus lauter Umlauten und Leerzeichen: beide bleiben, keins überschreibt das andere (Task 3).
4. Ein Bogen steht an einer Kreuzung oder scharfen Kurve, oder die Straße wird danach weggezogen: Er rückt an die nächste Stelle mit; bei zwei Ebenen steht er auf der oberen (Task 1).
5. Eine Sicherung aus Teil 22 ohne Deko und Bilder öffnet, und nichts aus der Datei geht verloren (Task 4).

## Dateien

| Datei | Aufgabe |
|---|---|
| `tools/mmtrack/schmuck.py` (neu) | Teile: Einstellungen prüfen, Flächen und Umriss rechnen, Zustand ↔ `decor` |
| `tools/mmtrack/muster.py` (neu) | mitgelieferte Muster zeichnen |
| `tools/mmtrack/sicht.py` (neu) | was Deko verdeckt, und ob man sie je sieht |
| `tools/mmtrack/decor.py`, `trackdir.py` | Deko außerhalb der Raster auf neuen Strecken; Texturen der Vorlage lesen |
| `tools/mmtrack/images.py` | Platz für Bilder ausrechnen, ohne sie umzurechnen |
| `tools/mmtrack/project.py`, `store.py`, `server.py` | Zustand, Dateien, Schnittstelle |
| `tools/mmtrack/editor/deko.js` (neu) | Teile bearbeiten und treffen; ohne DOM |
| `tools/mmtrack/editor/auswahl.js` (neu) | der Dialog „Aussehen“ |
| `editor/hindernisse.js`, `ansicht.js`, `raum.js`, `ansicht3d.js`, `panel.js`, `app.js`, `api.js`, `index.html`, `stil.css` | Bedienung und Bild |
| `tests/test_schmuck.py`, `test_muster.py`, `test_sicht.py`, `tests/js/deko.test.mjs` (neu) | Tests dazu |

Reihenfolge 1 bis 9. Task 2 klärt die frühen Fragen im Spiel, bevor Bedienung entsteht. Vorlage für 1 ist die Probe: `.superpowers/research/teil23/probe.py` und `mm.py`.

---

### Task 1: Teile werden Flächen, und der Bau nimmt sie überall

**Files:** Create `schmuck.py`, `tests/test_schmuck.py`. Modify `decor.py` (`section_of`, `apply`), `trackdir.py` (Aufruf). Test `test_decor.py`, `test_newtrack.py`.

**Interfaces – Produces:**
- `decor.apply(..., anywhere=False)`: mit `True` geht eine Fläche außerhalb aller Raster an die Sektion mit Raster, die ihr von oben gesehen am nächsten ist, bei gleichem Abstand an die in der Höhe nähere. `trackdir` setzt es genau dann, wenn `strasse` da ist. Ohne `strasse` bleibt die alte Meldung.
- `schmuck.PARTS: {art: Part}` mit `Part.sizes = {mass: (kleinste, größte, voreingestellt)}`, `Part.looks = {stelle: voreingestellter Stil}`, `Part.options = {wahl: (möglich…)}`. Der erste Wert von `options` ist voreingestellt.
- `schmuck.checked(entries) -> [Eintrag]`, `ValueError` mit dem Grund. Höchstens 500 Teile.
- `schmuck.build(e, road) -> Built(faces, outline, place, angle)`: `faces` wie in `decor`, `outline` Ring von oben in Spieleinheiten, `place` (x, y, z) der Mitte am Fuß, `angle` die wirkliche Drehung
- Eintrag im Zustand: `{"art", "mitte": [x, y], "drehung": Grad, "ueber": int, "masse": {…}, "stile": {…}, "wahl": {…}, "eintrag": {"name", "flaechen"} | None}`; `mitte` in Seiten-Koordinaten, `ueber` = Fuß über der nächsten Straße, −5000 bis 5000

| art | Name | sizes (kleinste, größte, voreingestellt) | looks | options |
|---|---|---|---|---|
| `laubbaum` | Laubbaum | groesse 200, 3000, 900 | bild `bild:muster_laub` | |
| `busch` | Busch | groesse 100, 1500, 350 | bild `bild:muster_busch` | |
| `nadelbaum` | Nadelbaum | breite 100, 2000, 600; hoehe 200, 4000, 900 | nadeln `farbe:2f8f3a`, stamm `farbe:6b4526` | |
| `haus` | Haus | breite, laenge 200, 6000, 1200; hoehe 200, 4000, 900 | wand `bild:muster_ziegel`, dach `farbe:a03020` | dach: spitz, flach |
| `kiste` | Kiste | breite, laenge, hoehe 50, 6000, 400 | seiten, oben `bild:muster_holz` | |
| `saeule` | Säule | breite 50, 2000, 300; hoehe 50, 4000, 900 | seiten, oben `farbe:c8c0b0` | |
| `schild` | Schild | breite 100, 3000, 800; hoehe 100, 2000, 400 | bild `bild:muster_karo`, pfosten `farbe:6b4526` | pfosten: mit, ohne |
| `bogen` | Bogen | hoehe 800, 3000, 1100; balken 50, 1000, 300 | balken `bild:muster_karo`, pfosten `farbe:3060c0` | |
| `zaun` | Zaun | laenge 100, 8000, 1000; hoehe 50, 1000, 250 | bild `farbe:967850` | |
| `boden` | Bodenfläche | breite, laenge 500, 30000, 4000 | bild `bild:muster_gras` | |

Regeln:
- Säule achteckig; Haus und Schild wie in der Probe, Satteldach mit First längs; Bäume aus Bildern sind zwei gekreuzte Rechtecke.
- Flächen werden gleichmäßig in Stücke bis höchstens 1000 geteilt. Ein Bild liegt je Stück einmal, bei `schild`, `bogen`, `laubbaum` und `busch` einmal über die ganze Seite. Dann trägt jede Fläche `uv` in Bildpunkten, wofür `build` die Bildgröße braucht: `build(e, road, sizes={stil: (u0, v0, w, h)})`.
- Ein Bogen sitzt immer auf der Straße an der Stelle, die `mitte` am nächsten ist, quer zur Fahrtrichtung; `drehung` und `ueber` gelten für ihn nicht. Die Pfosten stehen 60 außerhalb der Wände. Unter dem Balken bleiben mindestens 700 frei, sonst wird die Höhe angehoben.
- `boden` liegt mit `ueber` 0 so tief unter der tiefsten Straße, wie Task 2 ergibt; bis dahin 400.
- Alle Ecken sind ganze Zahlen. Liegt eine außerhalb −32768 bis 32767, ist das die Meldung `FAR = "%s: ragt über den Rand der Karte hinaus; näher zur Strecke schieben."`

- [ ] **Step 1: Tests.** `test_schmuck.py`:

```python
def test_every_part_builds_in_every_size(self):
    for art, part in schmuck.PARTS.items():
        for pick in (0, 1, 2):
            e = entry(art, {k: v[pick] for k, v in part.sizes.items()}, drehung=33.3)
            faces = schmuck.build(e, OVAL, SIZES).faces
            for f in faces:
                for a, b in zip(f["v"], f["v"][1:] + f["v"][:1]):
                    self.assertLessEqual(math.dist(a, b), 1024, (art, pick))
            errors = []
            decor.apply(PAYLOAD, [{"name": art, "faces": faces}], {}, errors, IMAGES, anywhere=True)
            self.assertEqual(errors, [])

def test_an_arch_follows_the_road(self):
    b = schmuck.build(entry("bogen", mitte=[12.0, -18.0]), OVAL, SIZES)      # beside it
    x, y, z = b.place
    self.assertLessEqual(math.dist((x, y), nearest_middle(OVAL, x, y)), 2)
    self.assertGreaterEqual(z - max(v[2] for f in beam(b) for v in f["v"]), 700)
```

  `entry`, `beam`, `nearest_middle` und die Konstanten sind Helfer der Testdatei. Dazu: Bogen an der Kreuzung der Acht steht auf der oberen Straße und ragt nicht in die untere Fahrbahn hinein, solange Platz ist; jede ungültige Einstellung → `ValueError`; `mitte` 5 neben der Karte → `FAR`.
  `test_decor.py`: eine Fläche 5000 neben dem Oval ohne `anywhere` → „liegt in keiner Sektion“, mit `anywhere` gebaut und in der nächsten Sektion. `test_newtrack.py`: Strecke mit und ohne 20 Teile: Objekte, Raster, Wegpunkte und Fahrlinie gleich, nur Polygone mehr.
- [ ] **Step 2:** Expected: FAIL, Modul fehlt.
- [ ] **Step 3:** Umsetzen. **Step 4:** Expected: OK; ein Teil höchstens 1 ms, eine Bodenfläche 30000 × 30000 höchstens 20 ms.
- [ ] **Step 5:** Bytevergleich und `check "$CUE"`. Expected: alles gleich, `GT ok 41/41`.
- [ ] **Step 6: Commit** `mmtrack: ready-made decor, anywhere beside a new road`

### Task 2: Die frühen Fragen im Spiel

**Files:** Skripte in `.superpowers/research/teil23/` (nicht im Git), Ergebnisse in `NOTES.md` und im Entwurf; Konstanten in `schmuck.py`, wo ein Ergebnis sie verlangt.

- [ ] **Step 1: Aufploppen.** Oval mit Säulen alle 500 entlang der Straße, 700 und 1500 neben ihr, dazu über jeder Sektionsgrenze eine. Eine Runde langsam fahren, je Zehntelsekunde ein Bild. Expected: Keine Säule, deren Ort nach der Kamera im Bild liegt, fehlt.
  Fehlt eine: Die Fläche an die Sektion hängen, von der aus man sie zuerst sieht, mit einem Test in `test_decor.py`, und wiederholen.
- [ ] **Step 2: Bodenfläche.** Wiese 12000 × 12000 unter dem Oval und unter einer Hügelstrecke, 100, 200, 400 und 800 unter der tiefsten Straße, jeweils eine halbe Runde. Expected: Bei mindestens einer Tiefe sind Straße, Wände und Figuren in allen Bildern vollständig; die kleinste davon mal 1,5 wird die Voreinstellung.
  Geht keine: `boden` entfällt aus `PARTS`, und das steht im Entwurf und im Bericht.
- [ ] **Step 3: Menge.** Oval mit 250, 500, 1000 und 2000 Flächen (vor dem Verdoppeln), alle im Bild der Startgeraden. Messen: Bilder je Sekunde, freier Heap, ob `pack` 8 MB verlangt. `schmuck.MOST_FACES` wird die größte Zahl, die noch die Bildrate ohne Deko hält, höchstens 2000. Gezählt werden die Flächen aller Teile zusammen.
- [ ] **Step 4: Vorlagen.** Je Vorlage das Oval mit einem Teil jeder Art, einem Muster an der Wand und einer Textur des Spiels auf einer Kiste: bauen, laden, ein Bild am Start. Expected: Alle fünf bauen und zeigen alles. Baut eine Vorlage etwas nicht, meldet der Editor es dort (Task 4), und es steht in `NOTES.md`.
- [ ] **Step 5: Commit** `Docs: decor on new tracks in the game` mit `NOTES.md`, dem Entwurf („Was früh geklärt werden muss“) und geänderten Konstanten.

### Task 3: Muster, Bilder im Ordner, Platz, Texturen der Vorlage

**Files:** Create `muster.py`, `tests/test_muster.py`. Modify `images.py`, `store.py`, `trackdir.py`. Test `test_images.py`, `test_store.py`, `test_trackdir.py`.

**Interfaces – Produces:**
- `muster.NAMES: {name: Beschriftung}` in dieser Reihenfolge: ziegel Ziegel, holz Holz, stein Stein, pflaster Pflaster, gras Gras, sand Sand, blech Blech, karo Karo, laub Laub, busch Busch
- `muster.draw(name) -> (128, 128, rows)`, rows wie `png.write` sie nimmt; `karo` ist 128 × 32. Nur ganze Zahlen, eigener kleiner Zufall mit festem Startwert. Alle außer `laub`, `busch` und `karo` schließen links an rechts und oben an unten an; `laub` und `busch` haben durchsichtige Ränder.
- `store.add_image(folder, name, data) -> (name, {"file": "textures/eigene/<name>.png", "size": [w, h]})`: `name` wird auf a-z, 0-9, _ gebracht (Umlaute ausgeschrieben, leer wird `bild`), höchstens 32 lang. Gleiche Bytes unter gleichem Namen → derselbe Eintrag; andere Bytes → `name_2`, `name_3` und so weiter. Nie überschreiben. Unlesbares oder zu großes → `ProjectError`, keine Datei bleibt liegen.
- `store.add_pattern(folder, name)`: dasselbe für `muster_<name>`
- `images.room(container, entries, used) -> (belegt, frei, [Meldung])`: Kacheln samt Paletten, mit den Regeln und Texten von `layout`, ohne die Bilder umzurechnen
- `trackdir.stock_textures(stock) -> [(stil, w, h, rows)]`: Texturen der Vorlage, durchsichtig, wo keine Fläche sie zeigt; größte zuerst nach der kleineren Seite, dann nach Fläche, dann Name

- [ ] **Step 1: Tests.** Jedes Muster: Größe, höchstens 15 Farben nach dem Umrechnen auf 15 Bit, zweimal gezeichnet gleich, Prüfsumme der Pixel fest im Test; Ränder schließen an. `add_image`: die Fälle oben, dazu „Müllers Ziegel!.png“ → `muellers_ziegel`, „ä ö“ → `ae_oe`, „!!!“ → `bild`, 300 × 10 Bildpunkte → `size` nach `images.target_size`.
  `room`: für 0, 1, 12, 42 und 43 Bilder 128 × 128 auf RATMAZE1 dieselbe Meldung wie `layout` und dieselbe Kachelzahl wie die Länge seines Ergebnisses. `stock_textures`: RATMAZE1 hat 4, die Bildpunkte gleichen den PNG aus `export`.
- [ ] **Step 2:** Expected: FAIL. **Step 3:** Umsetzen. **Step 4:** Expected: OK, `room` höchstens 5 ms.
- [ ] **Step 5:** Die zehn Muster als Blatt ansehen. **Step 6: Commit** `mmtrack edit: patterns, own pictures and the room for them`

### Task 4: Deko und Bilder in Zustand und Server

**Files:** Modify `schmuck.py`, `project.py`, `store.py` (`save`), `server.py`. Test `test_schmuck.py`, `test_project.py`, `test_store.py`, `test_server.py`.

**Interfaces – Produces:**
- `schmuck.from_file(decor, side) -> [Eintrag]`, `schmuck.merged(old, new) -> decor`, `schmuck.for_side(entries, faces)`: wie die gleichnamigen in `obstacles.py`. Ein Eintrag in `decor` gehört zum Editor, wenn `editor.json` unter `deko` seinen Namen mit der SHA-256 seiner `faces` führt. Alles andere bleibt an seinem Platz und ist grau.
  Neue Namen: `<art>_<n>`, kleinste freie Zahl ab 1. Was niemand geändert hat, behält seine Flächen, solange die Straße die der Datei ist.
- Zustand: dazu `"deko": [Eintrag]` und `"bilder": {name: Eintrag aus images}`. Fehlt eins davon, gilt das der Datei.
- `result()["images"]`: die Einträge der Datei unverändert, dazu die aus `bilder`, die Boden, Wand, ein Hindernis oder ein Teil benutzt. Leer und vorher nicht da → kein Feld.
- `shape()["deko"][i]`: `{"umriss": [[x, y]], "ort": [x, y, z], "drehung", "flaechen": [{"v": [[x, y, z]], "stil", "uv": [[0..1, 0..1]] | None}], "fehler": bool}`. Meldungen zu einem Teil tragen `"deko": [Nummern ab 0]` und nennen es „Nadelbaum 3“.
- `follow()["platz"] = {"belegt", "frei"}`; dessen Meldungen und die über `MOST_FACES` stehen unter `fehler` und machen `gueltig` falsch, auch in `do_bauen`
- `do_start`: dazu `"teile"` (aus `PARTS`, mit Namen und Grenzen) und `"muster"` (aus `NAMES`)
- `do_muster({ordner, name})` und `do_bild({ordner, name, png}) -> {"stil": "bild:<name>", "eintrag"}`
- `do_texturen({ordner}) -> {"texturen": [{"stil", "b", "h", "punkte"}]}` und `do_bilder({ordner, bilder}) -> {"bilder": {stil: {"b", "h", "punkte", "farbe"} | None}}`; `punkte` ist RGBA in base64. `None` für ein Bild, das sich nicht lesen lässt. `do_oeffnen` liefert `farben` weiter wie bisher.
- `store.save` mit `trotzdem`: Deko wie Hindernisse, `images` nach Namen zusammengeführt

- [ ] **Step 1: Tests.** Teil setzen, speichern, neu öffnen → gleicher Zustand, gleiche Bytes beim zweiten Speichern; Deko aus Blender (Name ohne Prüfsumme) bleibt bytegleich und erscheint in `foreign`; eine Ecke in `track.json` verschoben → das Teil ist grau, die übrigen nicht; Straße in Blender geändert → Öffnen allein ändert nichts (`changed` falsch);
  Straße im Editor gehoben → Teil steht so viel höher; die fünf Punkte aus „Review Focus“, soweit sie hierher gehören; Bild benutzt und danach mit altem Zustand gespeichert → nicht in `images`; 43 Bilder auf RATMAZE1 → `do_bauen` lehnt mit dem Text aus `layout` ab; nach `do_texturen` liegt im Ordner und in `config_dir()` keine neue Datei;
  `do_bild` mit kaputtem base64, mit einem JPEG und mit 5000 × 5000 → Meldung, keine Datei; Konflikt beim Speichern mit fremder Deko auf der anderen Seite → beides da.
- [ ] **Step 2:** Expected: FAIL. **Step 3:** Umsetzen. Flächen eines Teils werden gemerkt, bis sich das Teil oder die Straße in seiner Nähe ändert. **Step 4:** Expected: OK; `shape` mit 100 Teilen höchstens 10 ms langsamer als ohne.
- [ ] **Step 5: Commit** `mmtrack edit: the page learns about decor and pictures`

### Task 5: Was man sieht und was verdeckt wird

**Files:** Create `sicht.py`, `tests/test_sicht.py`. Modify `project.py` (`follow`).

**Interfaces – Produces:** `sicht.Look(road, camera)` mit `.hides(faces) -> [(von, bis)]` (Strecken der Straße, an denen das Teil die Figur verdeckt) und `.seen(faces) -> bool`.

Rechnung: Auf jedem Querschnitt und dazwischen höchstens alle 200 steht eine Figur an drei Stellen (Mitte und halb zu jeder Seite), 100 über der Straße. Das Auge steht nach `base.CAMERA` neben ihr. Verdeckt ist die Stelle, wenn die Gerade zum Auge bei mindestens zwei der drei eine Fläche schneidet. Flächen mit einem Bild, das durchsichtige Punkte hat, zählen mit.
Gesehen wird ein Teil, wenn eine Ecke von mindestens einer Stelle aus im 4:3-Bild liegt (senkrecht 28,07°). `boden` wird nie auf Verdecken geprüft.

Texte (in `hinweise`): `HIDES = "%s verdeckt die Figuren auf %d Länge der Straße. Niedriger machen oder auf die andere Seite stellen."` ab **700** am Stück; `UNSEEN = "%s ist im Spiel nie zu sehen. Näher an die Straße rücken."`; `THROUGH = "%s ragt in die Fahrbahn. Man fährt hindurch; fest sind nur Hindernisse."`, wenn eine Fläche über der Fahrbahn weniger als 700 hoch beginnt.

- [ ] **Step 1: Tests.** Das Haus aus der Probe (1400 × 1200 × 1500, Mitte 1300 neben dem Start, bei y + 1300) verdeckt; dasselbe auf der anderen Seite (y − 1300 von der Geraden) nicht; ein Bogen in Voreinstellung verdeckt weniger als 700 und gibt keinen Hinweis; Säule 6000 neben der Straße → `UNSEEN`; Kiste mitten auf der Straße → `THROUGH`.
  Verdeckte Tiefe einer 1500 hohen Wand quer zum Blick: 0,66 · 1500, auf 200 genau.
- [ ] **Step 2:** Expected: FAIL. **Step 3:** Umsetzen; Teile weiter als 4000 von einer Stelle gar nicht erst rechnen. **Step 4:** Expected: OK; 100 Teile auf der längsten Strecke höchstens 500 ms.
- [ ] **Step 5: Commit** `mmtrack edit: says when decor hides the figures`

### Task 6: Teile setzen und bearbeiten

**Files:** Create `editor/deko.js`, `tests/js/deko.test.mjs`. Modify `hindernisse.js` (gemeinsame Rechnungen ausführen), `app.js`, `ansicht.js`, `raum.js`, `ansicht3d.js`, `panel.js`, `index.html`, `stil.css`, `server.py` (`FILES`). Test `hindernisse.test.mjs`, `raum.test.mjs`, `browser_smoke.mjs` (Teil `deko`).

**Interfaces – Produces** (`deko.js`, Zustand nie verändern): `setze(zustand, teil, [x, y]) -> {zustand, nummer}`, `schiebe`, `drehe`, `ziehe`, `stelle`, `verdopple`, `loesche` mit denselben Parametern wie in `hindernisse.js`; `trifft(form, zustand, x, y, umkreis, gewaehlt)`; `zeige(form, zustand, alt)`: Umrisse und Flächen so verschoben und gedreht, wie der Zustand seit der letzten Antwort des Servers.

Verhalten:
- Neben „Hindernis setzen“ steht „Deko setzen“ mit einem Menü der Teile. Danach setzt jeder Klick ein Teil, bis Esc oder ein zweiter Druck auf den Knopf.
- **2D:** Bodenflächen unter der Straße, alles andere darüber, halb durchsichtig in der Farbe des ersten Stils mit dünnem Rand. Ein Klick trifft Punkte, Hindernisse, Deko, Kreuzung, Straße in dieser Reihenfolge; Bodenflächen zuletzt.
- Schieben, Drehen (Umschalt rastet auf 15°), Kanten ziehen (nur `breite` und `laenge`), Umschalt-Klick, Strg+D, Entf, Pfeile und Strg+Z wie bei Hindernissen. Hindernisse und Deko sind nie zugleich gewählt. Ein Bogen lässt sich nur entlang der Straße schieben.
- **Panel:** Name des Teils mit Nummer, seine Maße, Drehung, „Über der Straße“, seine Stile, seine Wahl; bei mehreren gleicher Art gemeinsam, bei verschiedenen nur Drehung und Höhe über der Straße.
- **3D:** Flächen in ihrer Farbe, beidseitig, wählbar.

- [ ] **Step 1: Tests.** `deko.test.mjs`: je Funktion einer; Reihenfolge der Treffer; `zeige` nach Schieben und Drehen gleicht der Antwort des Servers auf 0,002. `browser_smoke.mjs`: jedes Teil einmal setzen, Haus schieben, drehen, Kante ziehen, verdoppeln, löschen, alles zurück mit Strg+Z; speichern, neu öffnen, gleicher Zustand; „Einpassen“ und Fahrt zeigen das Haus.
- [ ] **Step 2:** Expected: FAIL. **Step 3:** Umsetzen. **Step 4:** Expected: OK, `BROWSER OK` in allen drei Teilen. Zeit von der Maus bis zum Bild mit 100 Teilen: höchstens 50 ms, auf der langen Strecke 100 ms.
- [ ] **Step 5: Commit** `mmtrack edit: decor can be placed`

### Task 7: Eine Auswahl für jedes Aussehen

**Files:** Create `editor/auswahl.js`. Modify `panel.js`, `app.js`, `api.js`, `index.html`, `stil.css`, `server.py` (`FILES`). Test `browser_smoke.mjs`.

**Interfaces – Consumes:** `do_muster`, `do_bild`, `do_texturen`, `do_bilder`, `platz`. **Produces:** `waehleAussehen({titel, stil, muster, bilder, texturen, platz}) -> Promise<{stil, eintrag?} | null>`.

Verhalten:
- Boden 1 und 2, Wände 1 und 2, Hindernis und jeder Stil eines Teils haben denselben Knopf: kleines Bild oder Farbe und ein Name. Er öffnet den Dialog mit den Reitern **Farbe**, **Muster**, **Eigenes Bild**, **Aus dem Spiel**; der Reiter des jetzigen Stils ist offen.
- Unter „Eigenes Bild“ stehen die Bilder der Strecke und „Bild laden“. Der Browser verkleinert auf höchstens 256 je Seite, Seitenverhältnis bleibt, Durchsichtigkeit auch. Kann er die Datei nicht lesen: „Diese Datei ist kein Bild, das der Browser öffnen kann.“
- „Aus dem Spiel“ zeigt die großen Texturen zuerst und lädt erst beim Öffnen des Reiters. Ohne Disc steht dort der Grund.
- Unten: „Bilder belegen 12 von 172“, rot, wenn es nicht reicht. Neben Wände 2 und Boden 2 der Knopf „Wie 1“.
- Farbe wechselt sofort sichtbar; alles andere gilt mit dem Klick. Esc lässt alles, wie es war. Eine Auswahl ist ein Schritt für Strg+Z. Alles geht mit der Tastatur.

- [ ] **Step 1: Test** im Teil `deko`: Wand auf Ziegel, Boden auf ein geladenes Bild (400 × 200 → 256 × 128), Hindernis auf eine Textur des Spiels, Dach auf eine Farbe; Esc ändert nichts; Strg+Z viermal → Anfangszustand; speichern → `track.json` nennt genau die benutzten Bilder; bauen → Paket entsteht.
- [ ] **Step 2:** Expected: FAIL. **Step 3:** Umsetzen. **Step 4:** Expected: `BROWSER OK`. **Step 5:** Dialog hell und dunkel ansehen, auch bei 900 Bildpunkten Fensterbreite. **Step 6: Commit** `mmtrack edit: one choice for every look`

### Task 8: Bilder in der 3D-Vorschau

**Files:** Modify `raum.js`, `ansicht3d.js`, `server.py` (`grenzen.kacheln` aus `base.TILE`, `WALL_TILE`, `BACK_TILE`, `BACK_FINE`), `docs/strecken-editor.md` (Liste „Das zeigt die Vorschau nicht“). Test `raum.test.mjs`, `browser_smoke.mjs`.

**Interfaces – Produces:** `raum.gruppen(…) -> Map<stil | "", Float32Array>` mit 11 Zahlen je Ecke (Ort, Normale, Farbe, u, v); `""` sind alle einfarbigen Flächen.

Regeln: Auf Straße und Wänden liegt ein eigenes Bild einmal je Straßenstück, eine Textur des Spiels einmal je Kachel, wie in `base._patch`. Durchsichtige Punkte werden weggelassen. Bilder werden wie im Spiel ohne Weichzeichnen und mit derselben Schattierung gezeigt. Bis ein Bild da ist, steht seine Durchschnittsfarbe.
In 2D bleibt es bei Durchschnittsfarben.

- [ ] **Step 1: Tests.** `raum.test.mjs`: einfarbige Strecke → nur die Gruppe `""`, dieselben Ecken wie vorher; Ziegelwand → eine zweite Gruppe, `u` läuft je Stück von 0 bis 1; Teil mit `uv` behält sie. Browser: Mitte der Wand zeigt nach der Wahl von Karo sowohl helle als auch dunkle Punkte.
- [ ] **Step 2:** Expected: FAIL. **Step 3:** Umsetzen. **Step 4:** Expected: OK, `BROWSER OK`; Zeiten wie in Task 6, mit Bildern auf Boden und Wänden.
- [ ] **Step 5: Commit** `mmtrack edit: pictures in the 3D preview`

### Task 9: Spielprobe, Doku, Schluss

**Files:** Modify `docs/strecken-editor.md`, `README.md`, `NOTES.md`, `TESTS.md`, Entwurf (Kopfzeile, Ergebnisse); neues Bild `docs/bilder/strecken-editor-deko.png` nur mit eigenen Mustern, ohne Texturen des Spiels.

- [ ] **Step 1: Im Spiel**, beide Strecken über die Funktionen des Editors entstanden: Mice N Easy mit Mustern, eigenem Bild und mindestens einem Teil jeder Art; Blade Runners mit Texturen des Spiels an Wand, Hindernis und Deko. Je ein Rennen mit fünf Figuren, 60 s. Expected: niemand ausgeschieden, jede Runde zählt, Bildrate wie ohne Deko.
- [ ] **Step 2: Vorschau gegen Spiel:** an drei Stellen dasselbe Bild aus „Fahrt“ und aus dem Spiel nebeneinander. Expected: Teile und Bilder an denselben Orten, gleich herum.
- [ ] **Step 3: Netplay** Zweikampf mit zwei Teilnehmern auf der ersten Strecke, 60 s, Vorlage `.superpowers/research/teil22/np.sh`. Expected: `desync` 0.
- [ ] **Step 4: Doku:** Teile, Auswahl, Platz je Vorlage, Hinweise, was nicht geht; neue Meldungen in die Tabelle.
- [ ] **Step 5:** Alles einmal, in unabhängigen Teilen nebeneinander: `alle.sh`, die drei Browser-Teile, `check "$CUE"`, Blender-Kurztest (`SMOKE OK`), Bytevergleich.
- [ ] **Step 6: Commit** `Docs: decor, pictures and textures in the own editor`
- [ ] **Step 7: Eine Schlussprüfung** des ganzen Zweigs; nur Critical und Important beheben, je mit einem Test, der vorher scheitert.
- [ ] **Step 8:** Allgemein Nützliches in den Skill `ps1-recomp`. Bilder und Bericht an den Nutzer, dann wegen Mergen, Pushen und `vr` fragen.
