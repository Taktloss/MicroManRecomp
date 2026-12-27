# Strecken-Editor Teil 19: Name und Bild in der Streckenauswahl – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eigene Strecken zeigen in der Streckenauswahl ihren Namen, ihr Bild und ihren Umriss.

**Architecture:** `mmtrack pack` legt dem Paket zwei `[[patch]]` für `main_exe` (Name, Zeiger) und bis zu zwei `[[overlay]]` für `disc_user` (Umriss, Bild) bei. Alles ist gleich lang wie der Platz der Vorlage. Der Editor zeigt dasselbe Ergebnis vorab über den Server.

**Tech Stack:** Python 3 Standardbibliothek; HTML/JavaScript wie in Teil 18.

**Spec:** `docs/superpowers/specs/2026-12-27-strecken-editor-teil19-name-bild-design.md`

## Global Constraints

- Pakete von Originalstrecken ohne `menue` bleiben bytegleich, ebenso alle 41 Exporte. `python3 -m tools.mmtrack check "$CUE"`: `GT ok 41/41`, `tiles ok 184`.
- Nur Standardbibliothek (kein numpy, kein PIL) in `tools/mmtrack`. Regeln nur in Python, nicht in JavaScript.
- Namen: höchstens 19 Zeichen und höchstens so viele, wie Name und Dateiname zusammen Platz haben (RATMAZE1 14, SLICDICE 18, SK8BOARD 18, TOYSWEEP 19, DIY 19).
- Bild 128 × 64, Umriss mit genau der Punktzahl der Vorlage.
- Keine Spieldaten ins Repo, auch nicht in Tests. Nichts in `psxrecomp/` oder `recomp-ui/` ändern.
- Meldungen und Notizen deutsch, Kommentare und Docstrings englisch. Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`. Kein Push, kein Merge ohne den Nutzer.
- Tests zuerst scheitern sehen. `export PYTHONPATH=/home/taktloss/Projects/MicroManRecomp/psxrecomp/tools`; eine Datei: `python3 -m unittest discover -s tools/mmtrack/tests -p test_X.py`.
- Schwere Befehle mit `nice`, höchstens zwei zugleich. Das Spiel läuft nur unsichtbar und in einem eigenen Testordner.

## Review Focus

1. Name mit Umlauten, Emoji, Leerzeichen am Rand oder ganz ohne erlaubte Zeichen: umgewandelt oder klare Meldung, nie ein kaputter Zeiger (Task 2).
2. Eigenes PNG mit Transparenz, Hochformat, 1 × 1 oder 8000 × 8000: brauchbares Bild oder klare Meldung (Task 3).
3. Buntes, detailreiches PNG passt bei keinem kleinen `q`: Es wird stärker verkleinert, der Platz nie überschritten (Task 1).
4. Zwei Pakete für benachbarte Plätze zugleich aktiv: Beide Bilder stimmen (Task 6).
5. Strecke in Blender exportieren, nachdem im Editor Name und Bild gesetzt wurden: Beides bleibt (Task 4).

---

### Task 1: Bilder packen und entpacken

**Files:** Create `tools/mmtrack/mdec.py`, `tools/mmtrack/tests/test_mdec.py`

**Interfaces – Produces:**
- `SIZE = (128, 64)`; ein Bild ist überall eine Liste von 64 Zeilen mit 128 Tupeln `(r, g, b)`.
- `decode(data: bytes) -> rows`, `MdecError` bei kaputten Daten
- `encode(rows, room: int) -> bytes`: genau `room` Bytes, kleinstes passendes `q` von 1 bis 63, Rest Nullen; `MdecError`, wenn auch 63 nicht passt

Vorlage: `.superpowers/research/teil19/bs.py` und `spike.py` (Tabellen, Bitfolge, Gleichanteil in Schritten von 4, Farbe Cr, Cb, dann 4 × Y).

- [ ] **Step 1: Tests**, die scheitern: `test_round_trip_flat` (einfarbig, Abweichung je Kanal ≤ 4), `test_round_trip_gradient` (Verlauf mit Kante, mittlere Abweichung ≤ 6 bei `room=1900`), `test_fills_room` (`len == 1900`, Kopf `0x3800` und Version 3),
  `test_noise_gets_coarser` (Rauschen: `q` größer als beim Verlauf, Länge genau `room`), `test_room_too_small` (`room=40` → `MdecError`), `test_broken_data` (abgeschnitten → `MdecError`)
- [ ] **Step 2:** Lauf: `ModuleNotFoundError`
- [ ] **Step 3:** Umsetzen. Kosinus-Umformung einmal je Bild, nur die Quantisierung je `q`; Ziel unter 1 s je Bild.
- [ ] **Step 4:** Lauf: OK. Dazu von Hand mit der Disc: alle 41 Bilder entpacken, packen, entpacken; mittlere Abweichung und größtes `q` notieren.
- [ ] **Step 5:** Commit `mmtrack: pictures of the track selection, unpacked and packed`

### Task 2: Name und Umriss

**Files:** Create `tools/mmtrack/menu.py`, `tools/mmtrack/tests/test_menu.py`

**Interfaces – Produces:**
- `MenuError(messages)`
- `class Places` mit `read(exe: bytes, mng: bytes, track: str) -> Places`; Felder `room` (erlaubte Zeichen), `name`, `points` (Zahl der Umrisspunkte), `outline_at`, `picture_at` (Versatz in der Datei), `picture_room`
- `clean(name: str) -> str` (Großbuchstaben, Umlaute, unerlaubte Zeichen weg), `fits(name: str, places) -> list[str]` (Meldungen)
- `patches(places, name) -> [(address, old, new)]`, `outline(road, count) -> bytes`

- [ ] **Step 1: Zeichensatz im Spiel** auszählen: mit `spike.py` Namen aus allen druckbaren ASCII-Zeichen in Gruppen zu 14 zeigen, Bilder ansehen. Ergebnis als Konstante `LETTERS` und in `befund.md`. Zeichen ohne Bild sind nicht erlaubt.
- [ ] **Step 2: Tests** mit selbst gebauter EXE und MNG (41 Einträge, erfundene Namen): `test_reads_places`; `test_name_and_file_share_room` (neuer Name + `\0` + Dateiname + `\0`, Zeiger = Adresse + Länge + 1, Gesamtlänge gleich); `test_longest_name`, `test_one_too_long`;
  `test_clean` (`"Müllers Weg"` → `"MUELLERS WEG"`, `"Straße"` → `"STRASSE"`, `" é😀 "` → `"E"`, `"😀"` → `""` und `fits` meldet es); `test_never_more_than_19`; `test_outline` (genau `count` Punkte, die letzten drei gleich den ersten drei, damit der Ring geschlossen gezeichnet wird, Radius in x und y ≤ 8150, z-Mitte 0, vierter Wert 0);
  `test_other_disc` (Kennungen `SPL` oder Köpfe passen nicht → `MenuError`)
- [ ] **Step 3:** Lauf scheitert, umsetzen, Lauf OK. Mit der Disc: Plätze aller 41 Strecken; Namen unverändert zurückgeschrieben ergeben dieselben Bytes.
- [ ] **Step 4:** Commit `mmtrack: name and outline of a track in the track selection`

### Task 3: Das Bild

**Files:** Create `tools/mmtrack/portrait.py`, `tools/mmtrack/tests/test_portrait.py`

**Interfaces – Consumes:** `road.Road`, `curve.road_props`, `png.py`, `images.shrink`. **Produces:** `draw(road, looks, mean) -> rows` (`mean`: `{Bildname: (r, g, b)}`), `own(path) -> rows` (`PortraitError`), `soften(rows) -> rows`

- [ ] **Step 1: Tests:** `test_draw_oval` (Straßenfarbe kommt vor, Rand ist Menüblau, zweimal gleich), `test_draw_long_and_high` (Länge 139 564 mit Höhen: alles im Bild), `test_far_side_behind_near` (vordere Wand verdeckt), `test_template_texture_is_grey`,
  `test_own_crops_to_two_to_one`, `test_own_with_transparency` (auf Menüblau gelegt), `test_own_tiny`, `test_own_huge_or_broken` (`PortraitError` mit Dateiname), `test_soften` (Mitte unverändert, Ecke blau)
- [ ] **Step 2:** Lauf scheitert. Umsetzen: Schrägblick von 58° über dem Boden, Wände halb so hoch, dunkler Grund, von hinten nach vorn, gerechnet in 512 × 256, danach verkleinert. Lauf OK, unter 2 s bei der langen Strecke.
- [ ] **Step 3:** Bilder von Oval, `bergtal` und `diyberg` ansehen und nachbessern.
- [ ] **Step 4:** Commit `mmtrack: a picture of a new track`

### Task 4: Ins Paket

**Files:** Modify `tools/mmtrack/pack.py`, `cli.py`, `trackdir.py`; Test `test_pack.py`, `test_cli.py`, `test_trackdir.py`, `tools/blender/tests/test_convert.py`

**Interfaces – Produces:** `pack.pack(..., menu=None)` mit `menu.Entry(patches, overlays)`; `menu.entry(folder, j, road, exe, mng, name) -> (Entry | None, hints)`

- [ ] **Step 1: Tests:** `test_new_track_gets_menu` (2 Patches, Overlays `assets/umriss.bin` und `assets/bild.bin`, Versatz und beide Prüfsummen stimmen), `test_original_without_field_same_bytes`, `test_original_with_name_only` (nur Patches), `test_original_with_picture_only`,
  `test_name_from_menue_then_option_then_folder`, `test_long_folder_name_is_cut_with_hint`, `test_long_menue_name_refused`, `test_missing_picture_refused`, `test_field_with_wrong_types` (`menue: 5`, `bild: "../x.png"` → Meldung), Blender: `test_menue_survives_export`
- [ ] **Step 2:** Lauf scheitert, umsetzen, Lauf OK. Vergleich mit `master`: 41 Exporte, Pakete von zwei Originalprojekten bytegleich.
- [ ] **Step 3:** Commit `mmtrack pack: name, outline and picture of the track selection`

### Task 5: Im Editor

**Files:** Modify `project.py`, `store.py`, `server.py`, `job.py`, `editor/panel.js`, `app.js`, `api.js`, `stil.css`; Test `test_project.py`, `test_store.py`, `test_server.py`, `tests/js/`, `browser_smoke.mjs`

**Interfaces – Produces:** Zustand `menue: {"name": str | null, "bild": bool}`; `/api/menue {ordner, zustand}` → `{name, laenge, hoechstens, meldungen, bild}` (`bild` als PNG in Base64, gepackt und wieder entpackt); `/api/menuebild {ordner, png}` schreibt `menue.png` (höchstens 20 MB)

- [ ] **Step 1: Tests:** Zustand hin und zurück ohne Änderung schreibt nichts; `menue` geht bei „Meine behalten“ nicht verloren; `/api/menue` liefert die umgewandelte Fassung und die Grenze der Vorlage; `/api/menuebild` nur mit Kennwort, nur in den offenen Ordner, kein PNG → Meldung; Rückgängig nimmt auch den Namen zurück.
- [ ] **Step 2:** Umsetzen. Das Bild wird 300 ms nach der letzten Änderung neu geholt, ohne das Ziehen zu bremsen.
- [ ] **Step 3:** `browser_smoke.mjs`: Name eingeben, Zähler und Bild prüfen, eigenes PNG wählen, zurück zum gezeichneten; Reaktion beim Ziehen bleibt unter 50 ms (95 %). Bildschirmfoto ansehen.
- [ ] **Step 4:** Commit `mmtrack edit: name and picture for the track selection`

### Task 6: Im Spiel, Anleitung, Schlussprüfung

- [ ] **Step 1: Im Spiel** (Testordner, unsichtbar): fünf Pakete, je Vorlage eins, alle aktiv; im Zeitfahren alle fünf Einträge ansehen. SLICDICE und TOYSWEEP zeigen beide ihr eigenes Bild. Je ein Rennen auf zwei Vorlagen. Danach ohne Pakete: Originalnamen und -bilder. Dateien des Nutzers vorher und nachher gleich.
- [ ] **Step 2: Doku:** `docs/strecken-editor.md` (Abschnitt „Name und Bild in der Streckenauswahl“ mit Feld, Grenzen, Meldungen), `TESTS.md`, `NOTES.md` (Fundstellen, offene Frage zu `TRACKSEL.MNG` erledigt), `README.md`.
- [ ] **Step 3: Alles:** beide Testreihen, Blender-Kurztest, JavaScript, Browser, Disc-Check, 41 Exporte.
- [ ] **Step 4:** Eine Schlussprüfung durch einen Agenten; nur Kritisches und Wichtiges beheben, mit Test. Commit, Bericht, auf das OK des Nutzers warten.
