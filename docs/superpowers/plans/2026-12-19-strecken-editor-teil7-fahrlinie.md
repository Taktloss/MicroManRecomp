# Strecken-Editor Teil 7: Fahrlinie – Implementierungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Ideallinie der Computerfahrer bekommt beliebig viele Punkte und lässt sich per Befehl/Knopf automatisch um die Hindernisse legen.

**Architecture:** Neues Modul `tools/mmtrack/line.py` hält Format (Fahrtrichtung + `id`), Umnummerierung in `gt.RacingNode`, Schnitt-Hinweise und den Umweg-Algorithmus. `trackdir` exportiert das neue Format und baut über `line.nodes`. `cli` bekommt `line`, `build`/`pack` geben Hinweise aus. Blender importiert in Fahrtrichtung, ordnet beim Export `id`s über die Lage zu und bekommt den Knopf.

**Tech Stack:** Python 3 (Standardbibliothek), Blender-Add-on (bpy), unittest.

**Spec:** `docs/superpowers/specs/2026-12-19-strecken-editor-teil7-fahrlinie-design.md`

## Global Constraints

- Neues Format `racing_line`: Liste in Fahrtrichtung ab Punkt 0, Einträge `{"id": n, "x", "y", "z"}`, neue Punkte ohne `id`; kein `next`.
- Altes Format (Einträge mit `next`, ohne `id`) wird weiter gelesen: nur bei gleicher Punktzahl; sonst Meldung „… neu exportieren oder in Blender neu importieren“.
- 3 ≤ Punktzahl ≤ 1000. `id` 0 muss vorn stehen; `id`s eindeutig und im Bereich der Originalpunkte.
- Unveränderte Folge der `id`s (keine neuen, keine fehlenden, Original-Reihenfolge entlang `next`) → Punkte zurück an ihre Original-Nummern, `next` wie Original (bytegleich). Sonst neu nummeriert: Listenindex, `next = i+1`, letzter → 0.
- Neue Punkte: `a`, `b`, `w1`, `w2` vom Vorgänger in Fahrtrichtung. `distance` immer über `derive.racing_distances`.
- Linien mit Abzweigung (`b` ≠ -1 irgendwo): Punktzahl ändern → Meldung; Automatik → Meldung.
- Neu nummerierte Linie → Zellraster aller Sektionen beider Einträge umbeschriften (`line.retag`); sonst bricht die KI (Spike).
- Umweg: konvexe Hülle des Hindernisses + Abstand (Startwert 300, aus Spike bestätigen), Ecken als ganze Zahlen nach außen gerundet; kürzere gültige Seite; gültig = Punkte und Stücke ganz auf Bodenrechtecken der Hindernis-Sektion, kein Schnitt mit anderen vergrößerten Hindernissen oder Original-Quadern (`objects.BOX_TYPES`, bbox x/y, nicht vergrößert); z = Bodenhöhe des Hindernisses. Alles-oder-nichts, idempotent, deterministisch.
- Meldungen deutsch. Keine Änderungen an `psxrecomp/`, `recomp-ui/`. Keine Spieldaten committen.
- Tests: `python3 -m unittest discover -s tools/mmtrack/tests`, `python3 -m unittest discover -s tools/blender/tests`, `timeout 180 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py`.
- Werkzeuge für Spieltests: `.superpowers/tools` (`run5.sh`, `t5v.sh`, `findplayer.py`, `stopgame.sh`, `np2race.sh`). Vor Spieltests `build-release/mods/state.toml` sichern, danach wiederherstellen und Testpakete aus `build-release/mods/installed` entfernen. Nicht testen, während der Nutzer spielt (`pgrep -f Micro_Maniacs__Recompiled`).

## Review Focus

1. Strecke mit `next` ≠ `i+1` (CONSOLE, DOMESTIC): Export → Build ohne Änderung bytegleich; Punkt einfügen → Linie bleibt in Fahrtrichtung, kein Zickzack.
2. Ordner im alten Format mit geänderter Punktzahl → verständliche Meldung, kein Absturz.
3. Hindernis direkt auf der Linie bei Punkt 0 (Startpunkt im vergrößerten Umriss) → Meldung, Linie unverändert.
4. Zwei Hindernisse dicht nebeneinander (Umwege überlappen) → gültiger Umweg um beide oder Meldung; zweiter Lauf ändert nichts.
5. Blender: ersten Kurvenpunkt verschieben, Punkt einfügen, Punkt löschen → Export mit `id` 0 vorn, gelöschte `id` fehlt, neuer ohne `id`.

---

### Task 1: Spike im Spiel (kein Produktcode)

**Files:** nur Scratch (`$SCRATCH/t7spike/`), Befund in NOTES.md.

- [ ] Step 1: Skript im Scratch: RATMAZE1 von Disc lesen, Linie per `gt.Track.set_racing_line` ändern, Distanzen über `derive.racing_distances`, mit `gt.write` schreiben, mit `python3 -m tools.mmtrack pack CUE RATMAZE1 <datei.GT> --out … --id t7.mehr` packen. Variante **mehr**: in jedes Stück der unteren Geraden (Knoten 6–8) einen Mittelpunkt einfügen, plus Umweg von Hand (4 Punkte, 300 Abstand) um den Klotz des Nutzers aus `~/strecken/ratmaze1/track.json` (Klotz in den GT einbauen: Ordner bauen, dann Linie im gebauten GT ersetzen). Neue Knoten: Felder vom Vorgänger, Nummerierung `next = i+1`.
  Expected: `pack` ohne Fehler.
- [ ] Step 2: Variante **weniger**: zwei Knoten auf einer Geraden entfernen, gleiche Umnummerierung. Packen.
- [ ] Step 3: Beide im Einzelrennen (`t5v.sh`, ≥ 3 Runden bzw. bis Rennende, Start sofort drücken): Positionen der Computerfahrer am Klotz (`findplayer.py`/RAM wie in NOTES „Chunk 9“), Rundenzähler, Rennende, Platzierungsanzeige.
  Expected: kein Absturz; Fahrer folgen dem Umweg (keine Position im Klotz); Runden werden gezählt; Rennen endet. Gemessene größte Abweichung der Fahrer von der Linie notieren → Abstand bestätigen oder anpassen (Ruling).
- [ ] Step 4: Netplay 2 Peers mit Variante **mehr** (`np2race.sh`, `EXTRA_STATE`).
  Expected: desync 0, core_desync 0.
- [ ] Step 5: Scheitert Step 3 oder 4 → STOP, Bericht an den Nutzer. Sonst Befund in NOTES.md („Strecken-Editor Teil 7: Spike“), Commit `notes: part 7 spike`.

### Task 2: Linienformat und Build (`line.py`, `trackdir`)

**Files:**
- Create: `tools/mmtrack/line.py`, `tools/mmtrack/tests/test_line.py`
- Modify: `tools/mmtrack/trackdir.py` (`export`, `_apply_racing_line`), `tools/mmtrack/tests/test_trackdir.py`

**Interfaces:**
- Produces:
  - `class LineError(Exception)` mit `.messages: list[str]`.
  - `line.walk(nodes: list[gt.RacingNode]) -> list[int]` – Knotennummern ab 0 entlang `next` (ValueError bei Gabel/kein Kreis).
  - `line.to_json(nodes) -> list[dict]` – neues Format in Fahrtrichtung mit `id`.
  - `line.normalize(entries: list[dict], orig: list[gt.RacingNode]) -> list[dict]` – altes Format → neues (gleiche Punktzahl verlangt), neues Format → geprüft durchgereicht. LineError mit allen Meldungen.
  - `line.nodes(entries, orig) -> tuple[list[gt.RacingNode], list[int | None]] | None` – None = unverändert; sonst fertige Knoten mit Distanzen und je Knoten die Original-Nummer (`None` = neu). (Ruling nach Spike: `ids` werden für das Umbeschriften gebraucht.)
  - `line.retag(payload: bytes, old: list[gt.RacingNode], nodes: list[gt.RacingNode], ids: list[int | None]) -> bytes` – Chunk-0-Nutzdaten mit umbeschrifteten Zellrastern (Spec „Zellraster umbeschriften“; Sektionskopf `+0xB0/+0xB2` Zellgröße, `+0xB4/+0xB6` Spalten/Zeilen, `+0xB8` Offset, Lage über `+0x3C` Matrix, `+0x50` T, `+0xBC` Zusatz; Datensatz 8 Bytes, Byte 2 Nummer, nur wenn `byte0 & 1 == 0` und `byte2 != 0xFF`).
- Consumes: `derive.racing_distances`, `gt.RacingNode`.

- [ ] Step 1: Tests in `test_line.py` (synthetische Linie, 6 Knoten, `next` mit nachträglich angehängten Knoten wie CONSOLE: 0→1→2→5→3→4→0):
  - `test_to_json_follows_next`: `[e["id"] for e in to_json(n)] == [0,1,2,5,3,4]`.
  - `test_unchanged_is_none`: `nodes(to_json(n), n) is None`.
  - `test_moved_keeps_numbers`: x von id 5 ändern → Knoten 5 hat neues x, alle `next` wie Original.
  - `test_insert_renumbers`: Eintrag ohne `id` nach id 2 → 7 Knoten, `next == [1,2,3,4,5,6,0]`, neuer Knoten an Index 3 hat `a,b,w1,w2` von Original 2, Distanzen = `racing_distances`.
  - `test_delete`: id 3 weg → 5 Knoten, Kreis.
  - `test_id0_first`: id 0 an Stelle 2 → LineError, Meldung enthält „Punkt 0“.
  - `test_duplicate_id`, `test_unknown_id`, `test_too_few` (2 Punkte), `test_too_many` (1001) → LineError.
  - `test_old_format_same_count`: Einträge mit `next`, Index = Nummer → wie heute (verschobener Punkt übernommen).
  - `test_old_format_other_count` → LineError mit „neu exportieren“.
  - `test_fork_change_count`: ein Knoten mit `b` = 3 und Einfügen → LineError.
  - `test_retag_insert` (synthetische Sektion mit Raster 4 × 1, Zelle 1000, Identität, Linie 0→1 entlang x, Zellen tragen 1): Punkt bei x 2000 eingefügt → Zellen 0–1 tragen den neuen Punkt (1), Zellen 2–3 den alten Punkt 1 (jetzt 2).
  - `test_retag_delete`: Punkt gelöscht → seine Zellen tragen den Folgepunkt (neue Nummer).
  - `test_retag_skips_ff_and_offroad`: Zellen mit 0xFF oder Bit 0 bleiben unverändert.
  - `test_retag_rotated_section`: Sektion mit gedrehter Matrix (wie RATMAZE1 Sektion 3) → Zuordnung in der Rasterebene richtig.
- [ ] Step 2: Laufen lassen. Expected: FAIL (Modul fehlt).
- [ ] Step 3: `line.py` implementieren; `trackdir.export` schreibt `line.to_json`; `_apply_racing_line` nutzt `line.nodes` (LineError → errors, Präfix „Ideallinie: “) und bei geänderter Nummerierung `line.retag` auf Chunk 0 jedes MUNG-Eintrags.
- [ ] Step 4: `test_trackdir.py`: `test_export_line_new_format` (Einträge haben `id`, kein `next`), vorhandene Tests mit `next` an neues Format anpassen bzw. als Altformat-Test behalten. Ganze Suite.
  Expected: OK.
- [ ] Step 5: Disc-Check im Scratch: alle Strecken ohne Gabel exportieren → bauen → `.GT` bytegleich zum Original. Expected: alle gleich (Zahl notieren). Zusätzlich RATMAZE1 mit der Spike-Linie `mehrr2` als `track.json` (neues Format) bauen → Zellraster identisch zu `.superpowers/tools/t7retag.py` (Spike) bis auf die Rundungsregel (Abweichungen begründen).
- [ ] Step 6: Commit `mmtrack: racing line in driving order with ids, points may be added and removed`.

### Task 3: Automatik und Hinweise (`line.route`, `line.crossings`, CLI)

**Files:**
- Modify: `tools/mmtrack/line.py`, `tools/mmtrack/cli.py`, `tools/mmtrack/tests/test_line.py`, `tools/mmtrack/tests/test_cli.py`

**Interfaces:**
- Produces:
  - `line.context(orig_gt: bytes, j: dict) -> tuple[list, list]` – `(floors, walls)`: `floors` = `blocks.floors_xy` auf Chunk 0 nach `objects.set_floors(…, j["floors"])`, `walls` = `[(x0, y0, x1, y1)]` der Original-Quader (`objects.BOX_TYPES`).
  - `line.crossings(entries, blocks) -> list[str]` – „Hinweis: Die Fahrlinie läuft durch Hindernis N (zwischen Punkt i und i+1).“ (Punktnummern 1-basiert in Listenreihenfolge, Hindernis 1-basiert wie `blocks.apply`).
  - `line.route(entries, blocks, floors, walls, margin=MARGIN) -> list[dict]` – neue Liste (neues Format), LineError bei kein Platz / Punkt 0 im Umriss / Gabel. `MARGIN` = 300 (Task 1 bestätigt).
  - CLI: `python3 -m tools.mmtrack line CUE DIR` – schreibt `track.json` (über `trackdir.write_json`), gibt „N Umweg-Punkte eingefügt, M entfernt“ aus; Fehler → `Fehler: …`, Exit 2, Datei unverändert. `build` und `pack` (Ordner) drucken `line.crossings` auf stdout.
- Consumes: Task 2 (`line.normalize`), `blocks.clean`, `blocks.floors_xy`, `objects`.

Algorithmus (nicht durch Tests bestimmt):
```
für jedes Hindernis (Reihenfolge in blocks):
  H = Hülle(clean(polygon)) vergrößert um margin (Ecken je um margin entlang der Winkelhalbierenden, ganzzahlig nach außen)
  Punkte in H entfernen (id 0 in H → LineError)
  für jedes Linienstück p→q, das H schneidet:
    Eintritt e, Austritt x am Rand von H
    Weg links / rechts = Ecken von H zwischen e und x
    gültig(Weg) = alle Punkte und Stücke p→…→q auf Bodenrechtecken der Sektion, kein Schnitt mit anderem H' oder wall
    kürzerer gültiger Weg einfügen (z = Boden-z), sonst LineError „Hindernis N blockiert die Fahrlinie, kein Platz zum Ausweichen.“
Wiederholen, bis kein Stück ein H schneidet; höchstens len(blocks)+1 Durchläufe, sonst LineError.
```

- [ ] Step 1: Tests (synthetisch, ein Bodenrechteck 0..10000 × 0..4000, Linie als Rechteck-Rundkurs):
  - `test_crossings_reports_block`, `test_crossings_clear` (Linie neben Klotz → []).
  - `test_route_straight`: Klotz 400×400 mitten auf der Geraden → danach `crossings == []`, alle neuen Punkte ≥ margin vom Klotz, neue Punkte ohne `id`, alte `id`s in Reihenfolge erhalten.
  - `test_route_takes_short_side`: Klotz näher an einer Seite der Linie → Umweg auf der näheren Seite.
  - `test_route_wall_forces_other_side`: Original-Quader direkt neben der kurzen Seite → andere Seite.
  - `test_route_no_room`: Klotz über die ganze Bodenbreite → LineError mit „kein Platz“, Eingabe unverändert.
  - `test_route_start_inside` → LineError mit „Punkt 0“.
  - `test_route_idempotent`: `route(route(x)) == route(x)`.
  - `test_route_l_shape`: L-förmiger Klotz → `crossings == []`.
  - `test_route_two_blocks_close` (Review Focus 4): zwei Klötze 200 auseinander → gültig oder LineError, nie Schnitt.
  - `test_cli_line` in `test_cli.py` mit Fake-Disc wie die vorhandenen CLI-Tests (falls dort keine Fake-Disc existiert: `line.route` direkt + `cmd_line` mit gepatchtem `_build`/`context`; Ruling ins Ledger).
- [ ] Step 2: Laufen lassen. Expected: FAIL.
- [ ] Step 3: Implementieren.
- [ ] Step 4: Suite. Expected: OK.
- [ ] Step 5: RATMAZE1-Ordner des Nutzers (Kopie im Scratch): `line` → Umweg sichtbar in `track.json`; zweiter Lauf: 0 eingefügt. Disc-Durchlauf: je Strecke ohne Gabel ein 400er-Klotz auf die Linie (erster Linienpunkt-Abschnitt auf einer Bodenebene) → `line`: Zählung ok/Meldung, kein Absturz.
- [ ] Step 6: Commit `mmtrack: route the racing line around obstacles`.

### Task 4: Blender

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py` (`racing_points`, `from_meshes`), `tools/blender/mmtrack_blender/ops.py` (Import, Export, neuer Operator, Panel), `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

**Interfaces:**
- Produces:
  - `convert.racing_points(j) -> list[tuple]` in Fahrtrichtung (über `line.normalize`-Logik ohne Disc: neues Format = Listenreihenfolge; altes Format = entlang `next` ab 0).
  - `convert.racing_ids(j) -> list[list]` – `[[id, x, y, z], …]` der Punkte mit `id` (für Objekt-Property `mm_line_ids`; altes Format: id = Index).
  - `convert.racing_entries(points, known) -> list[dict]` – Kurvenpunkte (Blender-Koordinaten) + `known` (`mm_line_ids`) → neues Format: erster Punkt `id` 0; sonst `id`, wenn die gerundete Lage genau einer gemerkten (außer id 0) entspricht und die `id` noch frei ist; sonst ohne `id`.
  - Operator `MMTRACK_OT_route_line` („Fahrlinie um Hindernisse legen“): exportiert die Szene in den Ordner (wie Export), ruft `line.context` + `line.route`, schreibt `track.json` und baut die Kurve neu (Punkte + `mm_line_ids`). Fehler → `report({"ERROR"}, …)`.
  - Export meldet `line.crossings` als `report({"WARNING"}, …)`.
- `from_meshes`: Punktzahl-Prüfung entfällt; `racing` + `known` → `racing_entries`.

- [ ] Step 1: Tests in `test_convert.py`: `test_racing_points_driving_order` (altes Format mit `next` 0→1→2→5→3→4), `test_racing_entries_insert` (Punkt eingefügt → ohne `id`), `test_racing_entries_delete`, `test_racing_entries_first_is_id0` (erster Punkt verschoben → `id` 0), `test_racing_entries_moved_loses_id`, `test_from_meshes_other_count` (keine Meldung mehr).
- [ ] Step 2: Laufen lassen. Expected: FAIL.
- [ ] Step 3: Implementieren (Import setzt `mm_line_ids` am Kurvenobjekt; Panel-Knopf „Fahrlinie um Hindernisse legen“).
- [ ] Step 4: `blender_smoke.py`: Kurvenpunkt einfügen und einen löschen → Export → `track.json` hat Punktzahl ±0 passend, `id` 0 vorn; Knopf auf einer Szene mit Klotz auf der Linie → Kurve hat mehr Punkte, `crossings` leer. Alle drei Testbefehle.
  Expected: OK, `SMOKE OK`.
- [ ] Step 5: Commit `blender: edit racing line points, route button`.

### Task 5: Belege, Doku, Notizen

- [ ] Step 1: RATMAZE1 mit dem Klotz des Nutzers (Kopie von `~/strecken/ratmaze1`): `line`, `pack`, zweimal bytegleich. Einzelrennen: Computerfahrer-Positionen am Klotz außerhalb des Umrisses, Rennen endet. Netplay 2 Peers: desync 0, core_desync 0.
- [ ] Step 2: `docs/strecken-editor.md`: „Die KI fährt hindurch“ ersetzen; neuer Abschnitt „Fahrlinie (Teil 7)“ (Punkte hinzufügen/löschen, Knopf/Befehl, Hinweis beim Bauen, Altformat, Meldungstabelle, Einschränkungen: Gabel-Strecken, verschobener Punkt erbt Felder). Einleitung „Stand Teil 7“. NOTES.md: Status Teil 7, Belege, Teil 6 als gemergt.
- [ ] Step 3: Commit `docs, notes: part 7`.
