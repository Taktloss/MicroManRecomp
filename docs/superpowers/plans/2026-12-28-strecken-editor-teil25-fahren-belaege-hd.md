# Strecken-Editor Teil 25: Sofort fahren, Figuren ganz zu sehen, Beläge, HD-Bilder – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** „Fahren“ führt direkt an die Startlinie, die Straße verdeckt keine Beine mehr, Boden und Wände wechseln je Abschnitt, eigene Bilder erscheinen mit HD-Texturen in voller Größe.

**Architecture:** Ein Plugin im Spiel setzt die Rennwahl und fordert den Vorspann (`PRERACE`) an; nur der Testordner schaltet es ein. Der Bau teilt die Straße feiner und liest wahlfreie Einträge `belag`. Aus Bild, Kachelplatz und Palette
rechnet er die Dateinamen des HD-Pakets selbst aus.

**Tech Stack:** C-Plugin (`mods/plugins`), Python 3 Standardbibliothek, JavaScript-Module und WebGL 1 ohne Bibliotheken.

**Spec:** `docs/superpowers/specs/2026-12-28-strecken-editor-teil25-fahren-belaege-hd-design.md`

## Global Constraints

- Umgebaute Originalstrecken bauen bytegleich zu `master`; `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Neue Strecken ohne `belag` ändern sich nur durch die kleineren Straßenflächen: mit `tile=512` bauen sie bytegleich zu `master`. Öffnen und Speichern ohne Änderung ändert keine Datei.
- Der Direktstart wirkt nur, wenn die Funktion `direct` in `mods/state.toml` an ist, und nie im Netplay. Außer dem Testordner des Editors schaltet sie niemand ein.
- Ins HD-Paket kommen nur Bilder aus `images` des Ordners, nie Texturen der Disc. HD ändert kein Byte der Strecke.
- Nichts in `psxrecomp/` oder `recomp-ui/` ändern. Generierten Code nie von Hand ändern. `.claude/` nie committen, keine Spieldaten.
- Regeln nur in `tools/mmtrack`, nicht noch einmal in JavaScript. Oberfläche und Meldungen deutsch, Kommentare und Docstrings englisch. Ziehen höchstens 50 ms.
- Nur Standardbibliothek im Editor (kein numpy, kein xxhash); in Tests darf `xxhash` zum Vergleich dienen, wenn es da ist.
- Tests zuerst, scheitern sehen. `. .superpowers/research/teil17/t8/env.sh; export PYTHONPATH=$PWD:$PWD/psxrecomp/tools`. Eine Datei: `python3 -m unittest discover -s tools/mmtrack/tests -p test_X.py`.
  Alle: `bash .superpowers/research/teil22/alle.sh`. Browser: `MMTRACK_TEIL=kreuzung|rest|deko|umbau node tools/mmtrack/tests/browser_smoke.mjs "$CUE"`, letzte Zeile `BROWSER OK`.
- Das Spiel nur aus dem Testordner, immer nur eines (Port 4430); nur selbst gestartete Prozesse beenden. Messläufe etwa eine Minute.
- Das Spiel erst in ein eigenes Verzeichnis bauen. `build-release` des Nutzers erst in Task 8 erneuern, wenn dort kein Spiel läuft.
- Zweig `teil25-belaege-hd-direktstart`. Mergen, Pushen und `vr` rebasen erst nach dem Okay des Nutzers. Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Review Focus

1. Das Spiel des Nutzers ist älter und kennt das Plugin nicht: „Fahren“ startet wie bisher und nennt den Weg im Menü (Task 2).
2. Zwei installierte Strecken benutzen dasselbe Bild: Beide zeigen es in HD, auch wenn eine davon neu installiert wird (Task 7).
3. Der einzige Punkt mit eigenem Belag wird gelöscht, oder die Strecke umgedreht: Kein Abschnitt sieht danach anders aus als erwartet (Task 5).
4. Der Nutzer hat eigene HD-Bilder oder einen anderen Texturordner gewählt: Nichts davon wird gelöscht oder verdrängt (Task 7).
5. Eine lange Strecke passt mit feinen Flächen nicht: Sie baut mit groben und sagt es, statt abzubrechen (Task 3).

## Dateien

| Datei | Aufgabe |
|---|---|
| `mods/plugins/mmr_direct.c`, `mods/preloaded/packages/mmr.direct/1.0.0/manifest.toml` (neu), `CMakeLists.txt` | Direktstart im Spiel |
| `tools/mmtrack/play.py`, `server.py` | Direktstart einschalten, HD in den Testordner |
| `tools/mmtrack/base.py`, `trackdir.py`, `pack.py` | Flächengröße, Belag bauen |
| `tools/mmtrack/road.py`, `curve.py`, `project.py`, `portrait.py`, `menu.py` | Belag lesen, speichern, zeigen |
| `tools/mmtrack/xxh3.py`, `hdpack.py` (neu), `job.py`, `cli.py` | HD-Paket |
| `editor/modell.js`, `raum.js`, `ansicht.js`, `panel.js`, `deko.js`, `stil.css` | Bedienung und Vorschau |
| `tests/test_xxh3.py`, `test_hdpack.py`, `test_belag.py` (neu) | Tests dazu |

Reihenfolge 1 bis 8. Task 1 und 3 klären im Spiel, was der Entwurf offen lässt.

---

### Task 1: Direktstart im Spiel

**Files:** Create `mods/plugins/mmr_direct.c`, `mods/preloaded/packages/mmr.direct/1.0.0/manifest.toml`. Modify `CMakeLists.txt`, `NOTES.md`.

**Interfaces – Produces:** Paket `mmr.direct`, Funktion `direct` (`default_enabled = false`, `hidden = true`), Option `track` (ganze Zahl 0 bis 40, Stelle in der Tabelle `0x8006581C`), Plugin `mmr.direct.start`.

Bekannt: Variablen ab `0x80068A58`: +0 „Daten nötig“, +2 „Wechsel verlangt“, +4 Teil, +0x10 Datenziel, +0x14 Rückruf. Die Streckenwahl ruft `0x800478A4(3, 1, 0x8003B7E0, 1)`. Die Rennwahl liegt in `0x80065A0C..0x80067F70`; 41 Bytes unterschieden sich.
Versuch: `.superpowers/research/strecken-bau/sprung.py`, Abbilder nach `.superpowers/research/teil25/` sichern, bevor der Scratchpad verschwindet.

- [ ] **Step 1: Feld der Strecke finden.** Im Versuch zeigten alle 41 Tabelleneinträge auf dieselbe Strecke; das Feld ist also unbekannt. Ohne `allto.py` zweimal regulär ins Rennen gehen, RATMAZE1 und SLICDICE, und die Rennwahl vergleichen. Kandidaten `0x80065A18`, `0x80065A30`.
  Expected: ein Feld, dessen Wert zur Tabelle passt. Adresse und Beleg nach `NOTES.md`.
- [ ] **Step 2: Frühester Zeitpunkt.** `sprung.py` so ändern, dass es während des Intros springt (Teil 0 geladen, +0 bis +2 null). Drei Starts. Expected: Vorspann erscheint. Wenn nicht: Das Plugin drückt Start, bis Teil 1 geladen ist, und springt dann. Entscheidung mit Zahl ins Ledger.
- [ ] **Step 3: Plugin.** Zustände `WARTEN → GESPRUNGEN → FERTIG`, geprüft im VBlank-Rückruf:
  - `WARTEN`: `psx_mod_game_started()`, Zeitpunkt aus Step 2, +0/+1/+2 null. Dann die nötigen Felder der Rennwahl als benannte Konstanten schreiben (nur Bytes, die nötig sind; jedes mit Bedeutung oder „unbekannt, so vom Menü gesetzt“), Strecke aus `track`, dann Rückruf, Datenziel, Teil 3, +0 = 1, zuletzt +2 = 1.
  - `GESPRUNGEN`: ist Teil 3 fertig geladen, einmal Start drücken (`psx_mod_set_pad_transform`, danach wieder abmelden). Sobald Teil 2 verlangt ist: `FERTIG`, danach nie wieder etwas.
  - `psx_mod_netplay_is_active()`: sofort `FERTIG`. Zurücksetzen der Sitzung (`psx_mod_register_session_reset_plugin`) beginnt nicht von vorn.
- [ ] **Step 4: Bauen** in ein eigenes Verzeichnis nach `docs/` und `README.md`, höchstens vier Prozesse. Expected: baut ohne Warnung aus `mmr_direct.c`.
- [ ] **Step 5: Im Spiel prüfen.** RATMAZE1 und SLICDICE je einmal, dann fünf Starts hintereinander. Expected: jedes Mal die gewählte Strecke, ohne einen Tastendruck bis zum Rennen; Zeit vom Programmstart gemessen und mit dem alten Weg verglichen. Rennen beenden → Menü bedienbar → zweites Rennen von Hand.
  Mit ausgeschalteter Funktion: Intro wie bisher. Netplay zu zweit mit eingeschalteter Funktion beim Host: beide kommen ins Menü, `desync 0`.
- [ ] **Step 6: Commit** `mods: start directly in a race, for the track editor`.

### Task 2: „Fahren“ benutzt den Direktstart

**Files:** Modify `play.py`, `server.py`. Test `test_play.py`, `test_server.py`.

**Interfaces – Consumes:** Task 1. **Produces:**
- `play.direct(game_dir) -> bool`: `mods/bundled/mmr.direct` ist da. Der Bau legt Paket und Plugin zusammen ab, also kennt das Spiel dann auch das Plugin.
- `play.TRACKS: tuple[str]`: die 41 Dateinamen in der Reihenfolge der Tabelle; ein Test mit `$CUE` vergleicht mit `menu._names`.
- `play.state_for(text, mod_id, feature, ram8, track=None)`: mit `track` zusätzlich Paket und Funktion `mmr.direct` samt Option.
- Antwort von `do_fahren`: `{"laeuft": True, "strecke": …, "direkt": bool}`.

- [ ] **Step 1: Form der Option** in `mods/state.toml` aus `psxrecomp/runtime/src/mod_*` ablesen (dort, wo das Startmenü sie schreibt), Fundstelle in den Docstring.
- [ ] **Step 2: Tests**

```python
def test_direct_start_only_in_the_test_folder(self):
    out = tomllib.loads(play.state_for("", "a.b", "circuit-slicdice", False, track="SLICDICE"))
    self.assertIn(("mmr.direct", "direct", True), [(f["package_id"], f["id"], f["enabled"]) for f in out["feature"]])
    self.assertNotIn("mmr.direct", play.state_for("", "a.b", "circuit-slicdice", False))

def test_a_game_without_the_plugin_starts_as_before(self):
    self.assertFalse(play.direct(self.old_game))
```

  Dazu: `state.toml` des Spielordners ist nach `prepare` Byte für Byte unverändert; ein zweites „Fahren“ mit anderer Strecke trägt deren Nummer.
- [ ] **Step 3: Scheitern sehen, umsetzen, grün.** Die Seite zeigt bei `direkt` „Das Spiel startet gleich auf deiner Strecke.“, sonst den Weg wie bisher und „Mit einer neueren Fassung des Spiels geht es ohne Umweg.“
- [ ] **Step 4: Commit** `mmtrack edit: "Fahren" goes straight to the start line`.

### Task 3: Straßenflächen verdecken keine Beine

**Files:** Modify `base.py`, `trackdir.py`, `pack.py`, `server.py`. Test `test_base.py`, `test_pack.py`.

**Interfaces – Produces:** `base.TILE = 256`, `base.COARSE = 512`; `base.build(stock, strasse, images=None, rings=(), tile=TILE)`. Hinweis `COARSE_NOTE = "Die Strecke ist sehr groß; die Straße besteht darum aus größeren Flächen. Beine der Figuren können stellenweise verdeckt sein."`

- [ ] **Step 1: Messen, vor dem Festlegen.** `beine.sh` auf 512, 256 und 192, dazu 256 mit 128 quer zur Kamera. Die Figur dafür an zwölf feste Stellen setzen (eben, Hang, Kreuzung, vier Fahrtrichtungen) und dort je ein Bild machen, damit alle Fassungen dieselben Stellen zeigen.
  Maß: Bildpunkte der Figur gegen eine Fassung ohne Straßenflächen. Dazu Tempo (p50, p95 je Bild) auf der längsten Strecke. Wahl: die gröbste Fassung, die an allen Stellen mindestens 95 % zeigt; erreicht keine das, die beste ohne Tempoverlust. Ins Ledger.
- [ ] **Step 2: Tests**

```python
def test_coarse_tiles_build_what_master_built(self):
    self.assertEqual(sha(build(OVAL, tile=512)), OVAL_BEFORE)       # taken from master before the change
def test_no_face_of_the_road_is_larger_than_the_tile(self):
    self.assertLessEqual(longest_floor_edge(build(OVAL)), 256 * 1.5)
def test_a_track_that_would_need_8mb_only_for_fine_tiles_gets_coarse_ones(self): ...
```

  Der dritte Test baut mit einer Grenze zwischen beiden Größen: Ergebnis gleich dem mit `tile=512`, der Hinweis steht in der Ausgabe. Braucht die Strecke auch grob 8 MB, bleibt sie fein.
- [ ] **Step 3: Umsetzen.** Größe in `_drawn` durchreichen; `server` meldet der Vorschau weiter `base.TILE`. `NEAR`, `FEET`, `STRIP` bleiben.
- [ ] **Step 4: Prüfen.** Zwölf Stellen noch einmal, `check`, ein Rennen auf der Burg (60 s, fünf Figuren, keiner scheidet aus). Zeit für `pack` der längsten Strecke vorher und nachher.
- [ ] **Step 5: Commit** `mmtrack: finer faces of the road, so that it does not hide legs`.

### Task 4: Belag in der Datei und im Bau

**Files:** Modify `road.py`, `base.py`, `trackdir.py`, `portrait.py`, `menu.py`, `server.py` (`_colours`). Create `tests/test_belag.py`.

**Interfaces – Produces:**
- `strasse["belag"]`: Liste von `{"ab": [x, y, z], "boden": Stil, "wand": Stil}`, `boden` und `wand` je wahlfrei. `ab` meint den nächsten Querschnitt (Abstand über x, y, z), damit Einträge gültig bleiben, wenn Blender die Punkte neu setzt.
  Stil `"strecke"`: ab hier wieder der Belag der ganzen Strecke. Fehlt der Teil, gilt der davor weiter.
- `road.styles(strasse) -> {"boden": [Stil] * n, "wand": [Stil] * n}`: der Stil jedes Stücks. Ohne `belag` genau `liste[i % len(liste)]`. Der letzte Eintrag gilt über Punkt 0 hinweg weiter.
- `base._looks` liefert Listen der Länge n; alle Stellen mit `i % len(...)` lesen weiter richtig.

- [ ] **Step 1: Tests**

```python
def test_a_surface_goes_on_to_the_next_change(self):
    s = oval(); s["belag"] = [at(s, 5, boden="bild:holz"), at(s, 9, boden="strecke")]
    got = road.styles(s)["boden"]
    self.assertEqual(got[5:9], ["bild:holz"] * 4)
    self.assertEqual(got[:5] + got[9:], [plain(s, i) for i in (*range(5), *range(9, len(got)))])
def test_it_goes_on_past_the_first_point(self): ...      # one change at n - 2: pieces n - 2, n - 1, 0, 1 ... all have it
def test_walls_keep_their_own(self): ...                  # only "boden" given: wand unchanged
def test_without_belag_nothing_changes(self): ...         # GT bytes equal
def test_broken_entries_are_named(self): ...              # no list, no place, unknown style, picture that is not there
```

- [ ] **Step 2: Umsetzen.** `_road_images` zählt die Bilder der Beläge mit, das Menübild und die mittlere Farbe auch. Startlinie, Brückenkanten (`_rims`) und Löcher um Hindernisse nehmen den Stil ihres Stücks.
- [ ] **Step 3: Grün, `check`, Commit** `mmtrack: surfaces that change along the road`.

### Task 5: Belag im Editor

**Files:** Modify `project.py`, `curve.py`, `editor/modell.js`, `raum.js`, `ansicht.js`, `panel.js`, `deko.js`, `stil.css`. Test `test_project.py`, `tests/js/modell.test.mjs`, `raum.test.mjs`, `browser_smoke.mjs`.

**Interfaces – Consumes:** Task 4. **Produces:**
- Zustand: `stuetzen[i].belag = {"boden": Stil, "wand": Stil}`, beides wahlfrei; ohne Belag fehlt der Schlüssel. `project._strasse` schreibt daraus `belag` mit dem Ort des Querschnitts `d.begins[i]`. Beim Öffnen kommt ein Eintrag an den nächsten Punkt; liegt er weiter als 300 entfernt, bekommt die Kurve dort einen Punkt.
- `shape()["stile"] = road.styles(...)`; Draufsicht und 3D lesen den Stil eines Stücks nur noch dort.
- `modell.setzeBelag(zustand, nummern, teil, stil)`; `stil` `null` = wie davor. Hat noch kein Punkt einen Belag für diesen Teil, bekommt der Punkt nach dem letzten gewählten `"strecke"`: Beim ersten Mal ändert sich genau das gewählte Stück und nicht die ganze Runde.
- `modell.umdrehen` rechnet zuerst aus, was auf jedem Stück liegt, und verteilt es auf die neuen Anfänge; überflüssige Einträge entfallen. `loesche` gibt den Belag eines gelöschten Punkts an den nächsten bleibenden weiter, wenn der keinen eigenen hat.

- [ ] **Step 1: Tests** in `modell.test.mjs`: erstes Setzen, Wechsel in der Mitte, Umdrehen zweimal ergibt das Alte, Umdrehen einmal lässt jedes Stück gleich aussehen, Löschen des ersten, mittleren und einzigen Punkts mit Belag, Einfügen in ein belegtes Stück.
  In `test_project.py`: öffnen–speichern unverändert, Belag setzen und wieder wegnehmen ergibt die alte Datei, Blender-Weg (`curve.road_from_curve` mit `old`) behält `belag`.
- [ ] **Step 2: Oberfläche.** Beim gewählten Straßenpunkt der Abschnitt „Straße ab diesem Punkt“ mit „Boden“ und „Wände“: Knopf mit Probe öffnet die bekannte Auswahl, daneben „Wie davor“ und „Wie ganze Strecke“. Mehrere Punkte gewählt: gilt für alle. Punkte mit eigenem Belag haben in der Draufsicht einen Ring in der Farbe des Belags.
  Rückgängig geht wie überall über `setze`.
- [ ] **Step 3: Browser-Test** im Teil `rest`: Punkt wählen, Boden auf Holz, 3D zeigt es, Strg+Z, Strg+Y, speichern, öffnen, noch da. Ziehen unter 50 ms.
- [ ] **Step 4: Bild** der Burg mit vier Belägen in der Vorschau und im Spiel an derselben Stelle nebeneinander. **Commit** `mmtrack edit: another surface from a point on`.

### Task 6: HD-Paket ausrechnen

**Files:** Create `tools/mmtrack/xxh3.py`, `hdpack.py`, `tests/test_xxh3.py`, `tests/test_hdpack.py`.

**Interfaces – Produces:**
- `xxh3.hash64(data: bytes) -> int`: XXH3-64 ohne Startwert, alle Längen (gebraucht: 32, 512 und 2048 Byte).
- `hdpack.names(tiles, slot) -> [(Dateiname, (x, y, w, h))]`: je Kachel und Palette eines Bilds der Name `texupload-P4|P8-<Kachel>-<Palette>-32x32-<x>-<y>-<b>x<h>-P0-15|P0-255` und der Ausschnitt im kleinen Bild. Ausschnitt auf das Bild begrenzt und wortweise ausgerichtet.
- `hdpack.write(folder, j, tiles, slots, out) -> int`: schreibt die PNG-Dateien nach `out`, gibt ihre Zahl zurück. Faktor je Bild: der größte aus 8, 4, 2, mit dem das Original mindestens so groß ist; kein Faktor → kein HD. Deckkraft: durchsichtig, wo das Original unter 128 hat.

- [ ] **Step 1: Tests.** `hash64(b"") == 0x2D06800538D394C2`; ist `xxhash` da, 200 Zufallslängen von 0 bis 4096 vergleichen, sonst feste Werte aus einer mit ihm erzeugten Tabelle. `names`: 16 Farben, 256 Farben, Blockpaletten (zwei Paletten in einer Kachel → zwei Namen), Bild schmaler als die Kachel.
- [ ] **Step 2: Umsetzen** in reinem Python. Das Verkleinern eines 2048er-Bilds darf höchstens 15 s dauern; das Ergebnis liegt nach Inhalt benannt in `store.config_dir()/hd` und wird wiederverwendet.
- [ ] **Step 3: Gegen das Spiel.** Einmal mit `dump` fahren (`hd1.sh`), die Namen der gesammelten eigenen Kacheln vergleichen. Expected: Kachel- und Palettensumme jeder gesammelten eigenen Kachel kommt in `names` vor. Wegen gekürzter Palettenbereiche nur diese beiden Felder vergleichen, danach mit dem errechneten Paket fahren: `matched_draws` über 0, und jedes eigene Bild trifft.
- [ ] **Step 4: Commit** `mmtrack: own pictures in full size for the HD textures`.

### Task 7: HD beim Bauen, Fahren und Installieren

**Files:** Modify `cli.py`, `pack.py`, `play.py`, `job.py`, `server.py`, `editor/auswahl.js`. Test `test_pack.py`, `test_play.py`, `test_job.py`.

**Interfaces – Consumes:** `hdpack.write`. **Produces:**
- `pack` legt neben `<out>/<id>` den Ordner `<out>/<id>-hd` mit den Bildern und einer `LIESMICH.txt` (wohin damit). Ohne große Bilder entsteht keiner.
- `job.install_hd(hd_dir, game_dir, mod_id) -> int`: Ziel ist der im Startmenü gewählte Texturordner, sonst `mods/texture-packs/SLES-01921`, darin `replacements/mmtrack/`. Gleiche Bilder haben gleiche Namen und liegen nur einmal da. `mmtrack.json` neben `replacements` führt je Strecke ihre Dateien; gelöscht wird nur, was dort steht und keine andere Strecke braucht.
- `play.prepare(..., hd=None)`: der Texturordner im Testordner ist ein eigener. Die Ersatzbilder des Nutzers sind verlinkt, `mmtrack/` enthält nur die Bilder dieser Strecke.

- [ ] **Step 1: Tests:** zwei Strecken mit gemeinsamem Bild installieren, die erste ohne das Bild neu installieren → Bild noch da; dann die zweite → weg. Fremde Dateien in `replacements` und sogar in `replacements/mmtrack` bleiben. Testordner anlegen und löschen lässt den echten Texturordner unverändert (Liste und Zeitstempel).
- [ ] **Step 2: Umsetzen.** In der Bildauswahl steht „HD“ an Bildern, deren Original mindestens doppelt so groß ist. Sind HD-Texturen im Spiel aus, sagt der Editor nach dem Bauen einmal: „Deine Bilder gibt es auch in HD. Dafür im Startmenü unter Mods „HD Textures“ einschalten.“
- [ ] **Step 3: Im Spiel:** Burg mit 1024er-Bildern über „Fahren“, HD an und aus, je ein Bild bei 2560 × 1440 an derselben Stelle. **Commit** `mmtrack edit: HD pictures come along with driving and installing`.

### Task 8: Schluss

- [ ] **Step 1: Alles prüfen, parallel in Teilen:** `alle.sh`, vier Browser-Teile, `check`, 41 Umbauten bytegleich, `SMOKE OK`.
- [ ] **Step 2: Im Spiel:** Burg mit vier Belägen und HD, ein Rennen mit fünf Figuren; dieselbe Strecke im Netplay zu zweit, einer mit und einer ohne HD, `desync 0`. `TESTS.md` durchgehen.
- [ ] **Step 3: Doku:** `docs/strecken-editor.md`, `docs/hd-texturen.md`, `NOTES.md` (Adressen, Messungen, Offenes), `TESTS.md`, Ergebnisse in den Entwurf.
- [ ] **Step 4: Eine Schlussprüfung** des ganzen Zweigs durch einen frischen Prüfer, eine Runde Korrekturen mit Tests.
- [ ] **Step 5:** `build-release` erneuern, sofern dort kein Spiel läuft (Einstellungen, Karten, `mods/installed` und `state.toml` vorher und nachher vergleichen). Die Burg in `~/strecken/Burggraben` mit Belägen nur auf Wunsch ändern; sie gehört jetzt dem Nutzer.
