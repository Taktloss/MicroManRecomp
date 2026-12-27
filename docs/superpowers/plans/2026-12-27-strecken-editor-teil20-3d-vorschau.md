# Strecken-Editor Teil 20: 3D-Vorschau – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Der eigene Editor zeigt die Strecke räumlich, live beim Ziehen, mit freier Kamera und einer Fahrt um die Runde.

**Architecture:** `Project.shape` ergänzt die Antwort, die beim Ziehen ohnehin kommt, um Wandhöhen und die Teilung der Straßenstücke. `raum.js` macht daraus Dreiecke und rechnet die Kameras, ohne Bildschirm und mit Node prüfbar.
`ansicht3d.js` zeichnet sie mit WebGL und nimmt die Maus an. `app.js` verbindet beides mit der 2D-Ansicht.

**Tech Stack:** Python 3 Standardbibliothek; JavaScript-Module mit WebGL 1, ohne Bibliotheken. Nur für Tests: `node --test` und Chromium über das DevTools-Protokoll.

**Spec:** `docs/superpowers/specs/2026-12-27-strecken-editor-teil20-3d-vorschau-design.md`

## Global Constraints

- Regeln und Form der Straße nur in `tools/mmtrack`, nie ein zweites Mal in JavaScript.
- Die Vorschau ändert nichts an `track.json`, `editor.json` oder Paketen. Vorhandene Projekte und Exporte bleiben bytegleich; `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Nur Standardbibliothek und Browser, nichts aus dem Internet, kein Build-Schritt. Die Regel `default-src 'self'` des Servers bleibt.
- `project.py` rechnet auf Daten, ohne Dateien, Server oder Uhr.
- Straße folgt beim Ziehen in höchstens 50 ms, auf den längsten Strecken in 100 ms, auch mit offener Vorschau.
- Ohne WebGL arbeitet der Editor in 2D weiter.
- Oberfläche und Meldungen deutsch; Kommentare und Docstrings englisch.
- Koordinaten der Seite wie bisher: 1 = 1000 Spieleinheiten, y nach oben, Höhe nach oben positiv (`curve.to_view`).
- Nichts in `psxrecomp/` oder `recomp-ui/` ändern, keine Spieldaten committen, `.claude/` nie committen. Kein Push, kein Merge ohne den Nutzer.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. `export PYTHONPATH=$PWD/psxrecomp/tools`. Eine Datei: `python3 -m unittest discover -s tools/mmtrack/tests -p test_X.py`. Alle:
  `ls tools/mmtrack/tests/test_*.py | xargs -n1 basename | xargs -P 4 -I{} python3 -m unittest discover -s tools/mmtrack/tests -p {}`. JavaScript: `node --test tools/mmtrack/tests/js/*.mjs`.
  Browser: `node tools/mmtrack/tests/browser_smoke.mjs "$CUE" [Ordner für Bilder]`, letzte Zeile `BROWSER OK`.
- Das Spiel nur unsichtbar und aus einem eigenen Testordner starten; nur selbst gestartete Prozesse beenden.

## Review Focus

1. Die Form wird beim Ziehen ungültig und wieder gültig, während die Fahrt läuft: kein Absturz, kein `NaN`, die Kamera bleibt auf der Strecke (Task 5).
2. Der Browser nimmt der Seite die Grafik weg und gibt sie zurück: Hinweis, danach wieder ein Bild, 2D läuft durch (Task 4).
3. Strecke geöffnet, dann eine andere geöffnet: keine Körper, Farben oder Kamera der alten (Task 4).
4. „Ordner“ neu gewählt: Die gemerkte Ansicht bleibt (Task 2).
5. Hindernis neben der Straße oder mit `boden`, das es nicht mehr gibt: Es erscheint trotzdem, kein Fehler (Task 1).

## Dateien

| Datei | Aufgabe |
|---|---|
| `tools/mmtrack/project.py` | `shape`: `hoehen`, `teilung`; `follow`: `koerper` |
| `tools/mmtrack/server.py` | neue Dateien ausliefern, `farben` beim Öffnen, Ansicht merken |
| `tools/mmtrack/editor/raum.js` (neu) | Dreiecke, Kamera, Fahrt, Treffer; ohne DOM |
| `tools/mmtrack/editor/ansicht3d.js` (neu) | WebGL, Maus, Hinweise |
| `tools/mmtrack/editor/app.js`, `index.html`, `stil.css` | Umschalter, Aufteilung, Bedienung der Fahrt |
| `tools/mmtrack/tests/js/raum.test.mjs` (neu) | Tests für `raum.js` |

Reihenfolge 1 bis 6. Task 0 ist erledigt (Werte in der Spec).

---

### Task 0: Die Kamera des Spiels vermessen

**Files:** nur git-ignoriert: `.superpowers/research/teil20/`, Ergebnis `.superpowers/research/teil20/kamera.md`. Skripte und `env.sh` aus `.superpowers/research/teil17/t8/` als Vorbild.

**Produces:** vier Zahlen für `BLICK` in Task 5: Abstand hinter der Figur, Höhe über ihr, wie weit davor das Ziel liegt (Spieleinheiten), senkrechter Blickwinkel (Grad).

- [ ] **Step 1:** Testordner mit `mmtrack.play.prepare`, Rennen auf RATMAZE1 unsichtbar starten, auf gerader Strecke anhalten.
- [ ] **Step 2:** Mit `gte_state` und `gte_ring_dump` Drehmatrix, Verschiebung und `H` beim Zeichnen der Strecke lesen, dazu die Fahrerposition (NOTES.md, Fahrer-Array). Auge = −Rᵀ·T; Blickwinkel = 2·atan(halbe Bildhöhe / H).
  Skalierung der Matrix und Sektionsversatz an einer bekannten Ecke der Strecke prüfen: Zurückgerechnet muss sie auf 2 Bildpunkte dort liegen, wo sie im Bild ist.
- [ ] **Step 3:** An drei Stellen wiederholen (Gerade, Kurve, Hügel), Mittelwerte und Streuung nach `kamera.md`.
- [ ] **Step 4:** Führt das in einer Stunde zu nichts, ein Bild aus dem Rennen nehmen und `BLICK` in Task 5 danach einstellen. Das in `kamera.md` und im Abschlussbericht sagen.

### Task 1: Höhen, Teilung und Körper aus `project`

**Files:** Modify `tools/mmtrack/project.py`; Test `tools/mmtrack/tests/test_project.py`

**Produces:**
- `shape(state)["hoehen"]`: je Eintrag von `waende` `[unten, oben]` in Einheiten der Seite, `[]` ohne Straße.
- `shape(state)["teilung"]`: je Straßenstück 0 (ganz, Diagonale egal), 1 (Schnitt links[i]–rechts[k]) oder 2 (Schnitt links[k]–rechts[i]), k = nächster Querschnitt; `[]` ohne Straße.
- `follow(...)["koerper"]`: `[{"ring": [[x, y]], "unten": z, "oben": z}]` für Hindernisse und `[{"flaeche": [[x, y, z]]}]` für Deko und Befahrbares, in einer Liste. Auch bei ungültiger Form gefüllt.

- [ ] **Step 1: Tests schreiben**

```python
def test_heights_and_cuts_are_those_of_the_road(self):
    hills = road.oval()
    for i, p in enumerate(hills["punkte"]):
        p["z"] -= 60 * (i % 3)
    for wall in ({"links": True, "rechts": True}, {"links": False, "rechts": True}):
        hills["wand"].update(wall)
        p = self.opened(hills)
        s, r = p.shape(through_json(p.state())), road.read(hills)
        self.assertEqual(s["hoehen"], [[-low / 1000, -high / 1000] for _, _, _, low, high in r.walls()])
        n, rings = len(s["mitte"]), []
        self.assertEqual(len(s["teilung"]), n)
        for i, cut in enumerate(s["teilung"]):
            k = (i + 1) % n
            a, b, c, d = s["links"][i], s["links"][k], s["rechts"][k], s["rechts"][i]
            rings += {0: [[a, b, c, d]], 1: [[a, b, c], [a, c, d]], 2: [[a, b, d], [b, c, d]]}[cut]
        self.assertEqual(rings, [[list(curve.to_view(q)) for q in ring] for _, ring in r.floors()])
        self.assertTrue(any(s["teilung"]))

def test_bodies_from_blender(self):
    face = {"v": [[1000, 2000, -500], [3000, 2000, -500], [3000, 4000, -500]]}
    x, y, z = road.read(road.oval()).at(0)
    on = [[x - 50, y - 50], [x + 50, y - 50], [x + 50, y + 50], [x - 50, y + 50]]
    p = self.opened(blocks=[{"polygon": on, "height": 200}, {"polygon": [[1000, 2000], [3000, 2000], [3000, 4000]]},
                            {"polygon": on, "boden": "weg"}, 5], decor=[{"name": "a", "faces": [face, {}]}])
    got = p.follow(through_json(p.state()), STOCK)["koerper"]
    self.assertEqual((got[0]["unten"], got[0]["oben"]), (-z / 1000, (200 - z) / 1000))
    self.assertEqual(len(got), 4)
    self.assertEqual(got[3], {"flaeche": [[1.0, -2.0, 0.5], [3.0, -2.0, 0.5], [3.0, -4.0, 0.5]]})
```

  Dazu `test_no_road_no_heights`: den Zustand von `test_anchor_on_anchor` übernehmen und `self.assertEqual((s["hoehen"], s["teilung"]), ([], []))` prüfen.
- [ ] **Step 2: Scheitern sehen** (`KeyError: 'hoehen'`): `-p test_project.py`
- [ ] **Step 3: Bauen.** `teilung` aus den Ringen von `road.floors()` ablesen, nicht neu entscheiden. Unterkante eines Hindernisses, in dieser Reihenfolge: Höhe der Flächen des Eintrags in `befahrbar`, den `boden` nennt, sonst die tiefste
  `Road.height` an seinen Ecken, sonst die tiefste Stelle der Straße. Höhe `height`, sonst `blocks.DEFAULT_HEIGHT`. Kaputte Einträge überspringen wie `foreign`.
- [ ] **Step 4: Alle Python-Tests grün.** Dazu messen: `shape` darf auf der langen Strecke höchstens 5 ms länger dauern als vorher.
- [ ] **Step 5: Commit** `mmtrack project: heights of the walls and bodies from Blender`

### Task 2: Server

**Files:** Modify `tools/mmtrack/server.py`; Test `tools/mmtrack/tests/test_server.py`

**Produces:** `/raum.js` und `/ansicht3d.js`; `oeffnen` und `neu` liefern `farben: {stil: "#rrggbb"}` für jeden Stil mit `images.STYLE` in `boden` und `wand`; `start` liefert `ansicht`; `POST /api/ansicht {"ansicht": "2d"|"beides"|"3d"}` → `{}`.

- [ ] **Step 1: Tests schreiben:** `test_view_is_remembered`: `start` liefert ohne Angabe `"beides"`; nach `ansicht="3d"` liefert `start` `"3d"`, auch nach `einrichten` mit denselben Pfaden; `ansicht="x"`, `None`, `5` werden mit 400 abgelehnt; steht Unsinn in den
  Einstellungen, kommt `"beides"`. `test_colours_of_own_pictures`: ein einfarbiges PNG (200, 40, 20) als Boden ergibt `farben == {stil: "#c82814"}`, ein fehlendes `#808080`, eine reine Farbstrecke `{}`.
- [ ] **Step 2: Scheitern sehen.**
- [ ] **Step 3: Bauen.** Farben über `portrait.mean`. `do_einrichten` behält `ansicht`; `do_start` prüft weiter nur die drei Pfade.
- [ ] **Step 4: Grün.** **Step 5: Commit** `mmtrack edit: the server remembers the view and knows the colours of pictures`

### Task 3: `raum.js`

**Files:** Create `tools/mmtrack/editor/raum.js`; Test `tools/mmtrack/tests/js/raum.test.mjs`

**Produces:** reine Funktionen, Eingaben unverändert:
- `strasse(form, einstellungen, farben) → Float32Array`, je Ecke 9 Zahlen: Ort, Normale, Farbe 0 bis 1. Boden nach `teilung`, je Wand ein Körper aus Oberseite und vier Seiten zwischen `hoehen`. Farben reihum wie in 2D (`#8a8a8a`/`#9b9b9b`, `#b0b0b0`/`#d0d0d0`
  ohne eigene Farbe). Ohne `links`: flaches Band um `mitte` mit `breiten`.
- `koerper(liste) → Float32Array`, grau.
- `matte(form, grenzen) → {z}`: 0,2 unter der tiefsten Stelle.
- `class Kamera { ziel, drehung, neigung, abstand }` mit `drehe(dx, dy)`, `schiebe(dx, dy, hoehe)`, `zoome(faktor, ort)`, `einpassen(orte, seiten)`, `auge()`, `matrix(seiten)` (16 Zahlen, spaltenweise). Neigung 5° bis 89°, Abstand 0,5 bis 120, senkrechter Blickwinkel 45°.
- `aufBild(matrix, ort, b, h) → [x, y] | null` (null hinter der Kamera) und `treffer(matrix, orte, x, y, b, h, fang) → Nummer | null`, der nächste zur Kamera gewinnt.

- [ ] **Step 1: Tests schreiben.** Mindestens: ein ebenes Quadrat aus vier Querschnitten mit einer Wand ergibt 8 Dreiecke Boden und 4 × 10 Dreiecke Wand; `teilung` 1 und 2 legen die Diagonale wie in Task 1; alle Bodennormalen zeigen nach oben; Farbe
  `farbe:ff0000` ergibt 1, 0, 0, ein Stil aus `farben` dessen Farbe; ohne `links` kein `NaN` und Breite wie `breiten`; `einpassen` bringt bei Seitenverhältnis 0,5 und 2 alle Orte ins Bild; `zoome` auf einen Ort lässt ihn auf 1 Bildpunkt stehen; `drehe` hält die Grenzen der Neigung
  ein; `aufBild` hinter der Kamera ist `null`; `treffer` nimmt bei zwei Punkten hintereinander den vorderen.
- [ ] **Step 2: Scheitern sehen. Step 3: Bauen. Step 4: Grün.**
- [ ] **Step 5: Commit** `mmtrack edit: triangles and camera of the preview`

### Task 4: Ansicht und Umschalter

**Files:** Create `tools/mmtrack/editor/ansicht3d.js`; Modify `app.js`, `index.html`, `stil.css`; Test `tools/mmtrack/tests/browser_smoke.mjs`

**Consumes:** Task 1 bis 3. **Produces:** `class Raumansicht(canvas, halter, grenzen)` mit `bitte()`, `einpassen()`, `zeigeOrt(ort)`, `neueStrecke()`; `window.editor.raum()` → `{gemalt, dreiecke, kamera, ansicht, fehlt}` und `window.editor.aufBild3d(ort)` für den Test.

- [ ] **Step 1: Browser-Durchlauf erweitern:** Nach dem Anlegen ist „Beides“ an und `dreiecke > 0`. Punkt 2 in 2D ziehen: `gemalt` steigt schon während des Ziehens. Klick auf Punkt 3 in 3D: `editor.wahl()` ist `[3]`, der Zustand ist unverändert. Leere Fläche ziehen, Umschalt-Ziehen
  und Mausrad ändern die Kamera, nicht den Zustand. Knopf „3D“: Die 2D-Ansicht ist weg, nach dem Neuladen immer noch. Taste `3` schaltet durch, in einem Zahlenfeld nicht. Grafik wegnehmen (`WEBGL_lose_context`): Hinweis steht da, 2D lässt sich ziehen; zurückgeben: `dreiecke > 0`.
  `getContext` liefert für WebGL `null`: Hinweis, kein Fehler in der Konsole. Andere Strecke öffnen: Die Kamera passt neu ein.
- [ ] **Step 2: Scheitern sehen.**
- [ ] **Step 3: Bauen.** Umschalter als drei Knöpfe mit `aria-pressed` im Kopf. „Beides“ nebeneinander, unter 1100 px Breite übereinander. Zeichnen höchstens einmal je Bild und nur auf `bitte()`, mit Tiefenpuffer und Kantenglättung. Reihenfolge: Matte mit Raster, Körper, Straße, Startlinie mit Pfeil,
  Fahrlinie und Sammelteile (während eines Zugs in 2D oder im Profil weg), zuletzt ohne Tiefentest gewählte Punkte gelb und Fehlerstellen rot. Farben der Seite über dieselben CSS-Angaben wie 2D. Rechte Taste: Kontextmenü auf der Fläche unterdrücken. Taste F und „Einpassen“ gelten
  der zuletzt benutzten Ansicht. Ein Klick auf eine Meldung ruft `zeigeOrt` in beiden. Hinweistexte: „Dieser Browser zeigt hier kein 3D. Zeichnen geht in der 2D-Ansicht weiter.“; mit Hintergrund: „Der Hintergrund der Vorlage ist hier nicht zu sehen.“
- [ ] **Step 4: `BROWSER OK`**, JavaScript- und Python-Tests grün. Bilder ansehen: hell, dunkel, „Beides“, „3D“, lange Strecke.
- [ ] **Step 5: Zeit messen:** `reaktion` in „2D“ und in „Beides“, kurz und lang. Grenzen aus den Global Constraints. Der Testbrowser zeichnet ohne Grafikkarte; reißt er die Grenze, zusätzlich in einem Browser mit Grafikkarte messen und beide Zahlen nennen.
- [ ] **Step 6: Commit** `mmtrack edit: preview in 3D beside the view from above`

### Task 5: Fahrt

**Files:** Modify `raum.js`, `ansicht3d.js`, `app.js`, `index.html`, `stil.css`; Tests `raum.test.mjs`, `browser_smoke.mjs`

**Consumes:** `base.CAMERA` (Task 0): Der Server liefert sie in `start.grenzen.kamera` als `[abstand, hoehe, grad]` = `[2.457, 3.686, 45]`.

**Produces:** in `raum.js` `TEMPO = 1.7` (Einheiten der Seite je Sekunde), `WINKEL = 28.07`, `runde(mitte) → Länge`, `fahrt(form, anteil, kamera) → {auge, ziel}` mit Anteil 0 bis 1 ab der Startlinie in Fahrtrichtung. `ziel` liegt auf der Mitte der Straße, `auge` = `ziel` + fester Versatz: `hoehe` darüber, `abstand` entgegen der
Blickrichtung (Seite: x+, y+ bei 45°).

- [ ] **Step 1: Tests schreiben.** `fahrt(form, 0).ziel` ist `start.ort`, kurz danach liegt es in `start.richtung`; `auge − ziel` ist überall gleich, `(−1,737, −1,737, 3,686)`; Anteil 1 ist gleich Anteil 0; in kleinen Schritten springt es über Startlinie und letzten Querschnitt nicht; auf einem Hügel folgt es der
  Höhe; ohne `start` beginnt es bei Querschnitt 0; gleiche Orte in `mitte` geben kein `NaN`. Im Browser: „Fahrt“ steht still, bis man startet; nach 1 s Lauf liegt der Anteil bei 1,7 / Länge (Spielraum 25 %), mit 3× beim Dreifachen; Pause hält; der Regler setzt die Stelle; einen Punkt in 2D
  ziehen, während sie läuft, auch zur Acht und zurück: Sie läuft weiter, kein Fehler; „Frei“ bringt die alte Kamera zurück; andere Strecke öffnen hält die Fahrt an und setzt sie auf den Start.
- [ ] **Step 2: Scheitern sehen.**
- [ ] **Step 3: Bauen.** Ein gelber Punkt zeigt die Stelle der Figur. Im Hintergrund-Fenster keine Zeit nachholen (höchstens 0,1 s je Bild). Angehalten wird nichts gezeichnet.
- [ ] **Step 4: Grün**, `BROWSER OK`.
- [ ] **Step 5: Vergleich mit dem Spiel:** dieselbe Strecke im Testordner bauen und fahren, ein Bild an der Startlinie neben eines der Vorschau legen. Horizont und Breite der Straße unten im Bild sollen auf etwa ein Zehntel der Bildhöhe passen; sonst die Ursache suchen. Die Strecke dafür hat einen Hügel.
- [ ] **Step 6: Commit** `mmtrack edit: a drive around the lap in the preview`

### Task 6: Doku und Schluss

**Files:** Modify `docs/strecken-editor.md` (Abschnitt „Der eigene Editor“, neues Bild `docs/bilder/strecken-editor-3d.png` ohne Spielgrafik), `TESTS.md` (Abschnitt J), `NOTES.md` (Stand, Kamera-Werte mit Adressen, offene Fragen), `README.md` (ein Satz)

- [ ] **Step 1:** Bedienung, Grenzen der Vorschau und Prüfliste schreiben, mit den gemessenen Zahlen.
- [ ] **Step 2:** Alles einmal: Python-Tests, Blender-Tests und Kurztest (`SMOKE`), JavaScript, Browser, Disc-Check. Einen vorhandenen Streckenordner öffnen, 3D benutzen, schließen: Prüfsummen gleich. Paket aus dem Editor gleich dem von `mmtrack pack` und gleich dem von vor diesem Zweig.
- [ ] **Step 3: Commit** `Docs: preview in 3D`
- [ ] **Step 4: Eine Schlussprüfung** des ganzen Zweigs; nur Critical und Important beheben, je mit einem Test, der vorher scheitert.
- [ ] **Step 5:** Bilder und Bericht an den Nutzer, dann wegen Mergen und Pushen fragen.
