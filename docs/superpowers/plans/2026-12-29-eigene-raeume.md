# Teil 31: Eigene Räume im Editor – Bauplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Neue Strecken bekommen im Editor einen Raum aus Boden und vier Wänden, mit einem Klick oder selbst zusammengestellt, sichtbar in 3D und von oben.

**Architecture:** `room.py` beschreibt die Flächen einmal; daraus entstehen Chunk 10 und die Stücke für die Vorschau. Der Zustand der Seite trägt den Raum in `einstellungen.raum`, der Server
liefert die Stücke mit `folgen`, gezeichnet wird mit `Kulissenbild` und `Draufsicht`, die es für die Originalstrecken schon gibt.

**Tech Stack:** Python 3 (Standardbibliothek), JavaScript ohne Rahmenwerk, WebGL 1.

**Spec:** docs/superpowers/specs/2026-12-29-eigene-raeume-design.md

## Global Constraints
- `track.json`: `strasse.raum = {"boden": stil, "wand": [[stil, …] je Reihe, oben zuerst], "rand": int, "tiefe": int, "flecken": [[x0, y0, x1, y1, stil], …]}`; Stil immer `bild:<name>`.
- 1 oder 2 Wandreihen, je 1 bis 12 Bilder. `rand` 800 bis 6000, `tiefe` 0 bis 3000. Jede Ecke im Bereich −32768 bis 32767.
- Ein Raum schreibt `hintergrund: false`. `flecken` bleibt beim Laden und Speichern erhalten und hat keine Bedienung.
- Strecken ohne `raum` werden Byte für Byte gebaut wie vorher. Die Blender-Teile und `curve.py` ändern ihr Verhalten nicht.
- Alle Texte in fünf Sprachen, deutscher Text ist der Schlüssel. Keine Änderung an `psxrecomp/` und `recomp-ui/`. Keine Bilder aus dem Spiel im Repo.
- Testspiel `build-teil26`, Port 4450: erst wieder frei, wenn der Strecken-Designer fertig ist; danach `mods/state.toml` immer zurücklegen.

## Review Focus
- Ein Bild des Raums fehlt auf der Platte oder in `images`: Die Strecke lädt trotzdem, der Fehler nennt das Bild. (Task 1, 2)
- Raum gewählt, Strecke weit nach außen gezogen: klare Meldung statt kaputter Zahlen, Zurückziehen macht alles wieder gut. (Task 1)
- Umgebung hin und her geschaltet: der eigene Raum ist noch da, Rückgängig ist ein Schritt je Klick. (Task 4)
- Deko steht hinter der Wand: Hinweis, kein Fehler. (Task 2)
- Platz für Bilder reicht für den fertigen Raum nicht: Meldung mit Zahl, nichts halb eingesetzt. (Task 5)

---

### Task 0: Versuch auf Fahrstrecken
**Files:** Modify `NOTES.md`; Hilfen unter `.superpowers/research/teil31/`
**Produces:** Vorgaben für `rand` und `tiefe` auf Fahr- und Flugstrecken.

- [ ] Kopie einer eigenen Strecke auf RATMAZE1 mit Garten-Raum bauen, `tiefe` 60 und 1500: Rennen mit fünf Figuren, eine Figur absichtlich hinabstürzen lassen, Bilder ansehen.
- [ ] Kameraflug vor dem Start ansehen: keine Wand von hinten, nichts schwarz.
- [ ] Je ein 20-Sekunden-Lauf auf SLICDICE, TOYSWEEP, DIY, SK8BOARD. Erwartet: keine schwarzen Stellen, 0 unerklärte Rücksetzer.
- [ ] Ergebnis und Vorgaben in `NOTES.md`. Zeichnet eine Vorlage den Raum nicht richtig, wird sie dort ausgeschlossen und der Entwurf angepasst. Commit.

### Task 1: `room.py` prüft und beschreibt
**Files:** Modify `tools/mmtrack/room.py`, `base.py`; Test `tests/test_room.py`, `test_base.py`
**Produces:**
- `room.check(raum, points, images) -> [str]` (`images`: {name: Eintrag mit `size`})
- `room.grids(points, raum) -> [Grid(origin, right, down, n, m, cell)]`, `cell(i, j) -> (stil, i, j, teile)`: Stück i, j von teile × teile des Bildes
- `room.build(points, raum, slots)` wie bisher, jetzt aus `grids`

- [ ] Tests zuerst: Bytes von `build` gleich wie vor dem Umbau (Prüfsumme aus dem Versuch festhalten). `check` meldet je einmal: kein Objekt, fehlendes Bild, Farbe statt Bild, leere Reihe,
  13 Bilder, 3 Reihen, `rand` 799 und 6001, `tiefe` −1 und 3001, `true` als Zahl, Bild mit Blockpaletten, Bildmaß nicht durch 4 teilbar, Ecke bei 32768. Gültiges ergibt `[]`.
- [ ] Umsetzen; `base.build` nimmt die Meldungen in `errors` auf, bevor gebaut wird. Test: unbekanntes Bild ergibt `RoadError` statt `KeyError`.
- [ ] Test: Strecke ohne `raum` auf allen sechs Vorlagen bytegleich mit dem Stand davor. `test_room`, `test_base`, `test_newtrack` grün. Commit.

### Task 2: Zustand, Speichern, Stücke für die Vorschau
**Files:** Modify `tools/mmtrack/project.py`, `kulisse.py`, `server.py`; Test `tests/test_project.py`, `test_kulisse.py`, `test_server.py`
**Consumes:** `room.check`, `room.grids`.
**Produces:**
- `zustand.einstellungen.raum`: `None` oder das Objekt aus `track.json`
- `kulisse.room_pieces(points, raum) -> [Stück]` und `kulisse.ground_pieces(stock, points) -> [Stück]`, Form wie bei `kulisse.pieces`; Stil `bild:…` oder `raum:…`
- Antwort von `folgen` trägt `raum: [Stück]`; `kulisse` bei neuen Strecken: `{"stuecke": [], "texturen": [Bilder des Vorlagenbodens], "blicke": []}`

- [ ] Tests zuerst: Laden und Speichern lässt `raum` samt `flecken` gleich; `raum` setzen schreibt `hintergrund: false`, entfernen löscht das Feld; Bilder, die nur der Raum zeigt, bleiben beim
  Speichern in `images`; kaputter `raum` in der Datei verhindert das Öffnen nicht, sondern steht als Fehler da.
- [ ] Test Vorschau gegen Spiel: Ecken und Bildausschnitte aus `room_pieces` gleich denen, die `kulisse._room` aus der gebauten Datei liest.
- [ ] Test: Deko außerhalb der Wände ergibt einen Hinweis „{n} Deko-Teile stehen hinter der Wand.“, keinen Fehler.
- [ ] Umsetzen, die drei Testdateien grün. Zeit von `folgen` mit und ohne Raum messen, erwartet höchstens 20 ms mehr. Commit.

### Task 3: Vorschau
**Files:** Modify `tools/mmtrack/editor/kulisse.js`, `ansicht3d.js`, `ansicht.js`, `app.js`; Test `tests/js/kulisse.test.mjs`, `tests/browser_smoke.mjs` (neuer Teil `raum`)
**Consumes:** `folge.raum`, `kulisse` für neue Strecken. **Produces:** `offen.raum`: `Kulisse` oder `null`, getrennt von `offen.kulisse` (daran hängen Kamera und Texturwahl der Umbauten).

- [ ] Test zuerst (JS): neue Stücke mit denselben Bildern behalten ihre Karten auf der Grafikkarte; fehlendes Bild zeichnet einfarbig.
- [ ] 3D: Raum statt der Matte zeichnen, wenn er da ist. Wände zwischen Kamera und Strecke fallen durch die Rückseiten weg, wie im Spiel. Beim Ziehen bleibt der alte Raum stehen, bis `folgen` antwortet.
- [ ] 2D: Boden über `Draufsicht` mit halber Deckung unter der Zeichnung, Wände als Linie um den Rand.
- [ ] Satz „Der Hintergrund der Vorlage ist hier nicht zu sehen.“ entfernen, auch aus den Sprachdateien.
- [ ] Browser: Bienenstrecke öffnen, Garten in 3D und 2D auf Bildern ansehen, neben ein Bild aus dem Spiel legen. Commit.

### Task 4: Bedienfeld
**Files:** Modify `tools/mmtrack/editor/panel.js`, `app.js`, `modell.js`, `sprachen/*.json`; Test `tests/js/modell.test.mjs`, `browser_smoke.mjs`
**Consumes:** `zustand.einstellungen.raum`, `aussehen(…, nurBilder = true)`.
**Produces:** in `modell.js`: `setzeUmgebung(zustand, art, zuletzt)` mit `art` `"keine" | "vorlage" | "raum"`, `setzeRaum(zustand, aenderung)`, `setzeWand(zustand, reihe, stelle, stil)`; `stil` `null` entfernt

- [ ] Tests zuerst (JS): die drei Arten ergeben `hintergrund`/`raum` = false/null, true/null, false/Objekt; letztes Bild der unteren Reihe lässt sich nicht entfernen; leere obere Reihe verschwindet;
  höchstens 12; `flecken` bleibt bei jeder Änderung.
- [ ] Auswahl „Umgebung“, darunter bei „Eigener Raum“: Boden, Wände, Wände oben, Regler Abstand und Tiefe. Der zuletzt benutzte Raum bleibt für die Sitzung gemerkt.
- [ ] Browser: umschalten, Wand tauschen, Strg+Z, speichern, neu öffnen, alles wieder da. Bedienung nur mit Tastatur prüfen. `test_sprache` grün. Commit.

### Task 5: Fertige Räume
**Files:** Create `tools/mmtrack/texturen/raeume.json`, Bilder in `texturen/`; Modify `texturen.json`, `server.py`, `editor/app.js`, `panel.js`; Test `tests/test_sammlung.py`, `test_server.py`
**Produces:** `raeume.json`: `[{"id", "name": {de, en, fr, es, it}, "boden": <id der Sammlung>, "wand": [[<id>, …]]}]`; Antwort von `sammlung` trägt dazu `raeume`

- [ ] Bilder: Garten aus `garten_b` und Wiese übernehmen. Küche und Kinderzimmer mit Nano Banana, je ein Boden und vier bis fünf Wände, waagerecht passend. Vor dem Herunterladen beim Nutzer melden.
- [ ] Test zuerst: jede Kennung in `raeume.json` gibt es in der Sammlung, Namen in fünf Sprachen, Bilder in den erlaubten Maßen; jeder Raum passt auf jede Vorlage in den freien Platz.
- [ ] Ein Klick setzt Boden, Wände und Vorgaben aus Task 0 in einem Schritt. Fehlt Platz oder ein Bild, bleibt der alte Zustand und es kommt eine Meldung.
- [ ] Browser: alle drei Räume auf einer neuen leeren Strecke, Bilder ansehen. Commit.

### Task 6: Prüfung im Spiel, Handbuch
**Files:** Modify `docs/strecken-editor.md`, `TESTS.md`, `NOTES.md`
- [ ] Im Editor gebaut: je Vorlage ein kurzes Rennen mit Raum (alle drei Räume kommen vor), eins davon mit HD und F4.
- [ ] Bienenstrecke mit Kulisse: ganzes Rennen über drei Runden, Zeitfahren mit Geist, Start über die zweite Seite, Netplay zu zweit `desync 0`.
- [ ] Alle Python-, JS- und Browser-Teile, eine Schlussprüfung der ganzen Änderung.
- [ ] Handbuch mit einem Abschnitt „Räume“, `TESTS.md`, offene Punkte in `NOTES.md`. Commit, Bericht mit Bildern.
