# Strecken-Editor Teil 8: Startplatz – Implementierungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Startaufstellung (Chunk 11 Knoten 0) lässt sich über `track.json` und in Blender verschieben und drehen, mit Prüfung beim Bauen.

**Architecture:** Neues Modul `tools/mmtrack/start.py` liest und schreibt den Anker, berechnet die vier vermessenen Plätze und prüft sie. `trackdir` exportiert und baut damit. `cli` gibt die Hinweise aus. Das Blender-Add-on stellt den Anker als Pfeil-Empty dar.

**Tech Stack:** Python 3 (Standardbibliothek), Blender-Add-on (bpy), unittest.

**Spec:** `docs/superpowers/specs/2026-12-20-strecken-editor-teil8-startplatz-design.md`

## Global Constraints

- `track.json` erhält `"start": {"x", "y", "z", "angle"}`.
  - `angle` ist in Grad, 0 = +x, gegen den Uhrzeigersinn in Spielkoordinaten.
  - Der Export rundet `angle` auf 0,1.
- Bleibt `start` aus oder unverändert (x, y, z gleich, Winkel bis ±0,05° gleich, modulo 360), muss Chunk 11 bytegleich bleiben.
- Schreiben: Knoten 0 in **beide** MUNG-Einträge.
  - x, y, z wie angegeben.
  - dx = round(h·cos a), dy = round(h·sin a), h = √(4096² − dz²); dz ist das Original.
  - Alle anderen Bytes bleiben.
- Versätze bei Richtung +x, Spieler zuerst: `(14, -249), (-145, -70), (-16, -67), (9, 68)`.
- **Fehler** (Build bricht ab):
  - Ein Platz liegt in einem `blocks`-Hindernis auf derselben Ebene (|z − Hindernisboden| ≤ 500).
  - Ein Platz liegt in einer Wand-Box, deren z-Bereich ±500 die Start-z enthält. Boxen, in denen schon ein Original-Platz steht, zählen nicht.
- **Hinweise** (Build läuft):
  - Ein Platz liegt über keiner waagrechten Bodenfläche mit |z − Boden| ≤ 500.
  - Der Start liegt mehr als 2048 von Punkt 0 der Fahrlinie entfernt.
  - Die Startrichtung weicht mehr als 90° von der Richtung Punkt 0 → Punkt 1 ab.
- Meldungen auf Deutsch.
- Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.
- Tests:
  - `python3 -m unittest discover -s tools/mmtrack/tests`
  - `python3 -m unittest discover -s tools/blender/tests`
  - `timeout 180 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py`
- Branch `strecken-editor-teil8`. Merge und Push nur nach OK des Nutzers; danach `vr` rebasen.

## Review Focus

1. Winkel über die 0°/360°-Grenze (Original 0°, JSON 359.97 oder −0.02) gilt als unverändert und bleibt bytegleich → Test in Task 1.
2. Alte Ordner ohne `start` und alte .blend ohne `mm_start` ändern nichts → Tests in Task 2 und Task 3.
3. Ein Hindernis auf einer anderen Ebene unter oder über dem Start ist kein Fehler → Test in Task 1.
4. Ungültiges `start` (kein Objekt, Schlüssel fehlt, bool, außerhalb s16, NaN) gibt eine BuildError-Meldung ohne Traceback → Test in Task 2.
5. WEBWARS-artiges dz ≠ 0 bleibt erhalten; der neue Vektor hat eine Länge von 4096 ± 2 → Test in Task 1.

---

### Task 1: Modul `start.py`

**Files:**
- Create: `tools/mmtrack/start.py`
- Test: `tools/mmtrack/tests/test_start.py`. Synthetische .GT mit `synth.make_gt(extra_chunks=[synth.chunk(11, n, payload)])`; bei Bedarf eine Hilfsfunktion in `synth.py`.

**Interfaces:**
- Produces:
  - `OFFSETS: tuple[tuple[int,int], ...]`, die vier Versätze oben.
  - `class StartError(Exception)` mit `.messages: list[str]`.
  - `read(t: gt.Track) -> dict` gibt `{"x","y","z","angle"}` aus Eintrag 0 zurück, `angle = round(deg(atan2(dy,dx)) % 360, 1)`.
  - `parse(s) -> dict`: prüft und normiert. x, y, z sind int (kein bool) im s16-Bereich, `angle` ist eine endliche Zahl. Sonst `StartError`; jede Meldung beginnt mit „Startplatz: “.
  - `slots(s: dict) -> list[tuple[int,int]]`: Anker + Versatz, gedreht um `angle`, gerundet.
  - `apply(t: gt.Track, s: dict | None) -> bool`: schreibt nach den Regeln oben und gibt zurück, ob sich etwas geändert hat. `None` oder unverändert → False, keine Bytes angefasst.
  - `check(s, orig, orig_payload, floors, blocks, entries) -> tuple[list[str], list[str]]` gibt `(errors, hints)` zurück.
    - `orig`: `read` des Originals; seine Plätze schließen Wand-Boxen aus.
    - `orig_payload`: Chunk 0 des Originals; daraus die Wand-Boxen per `objects.read`, `BOX_TYPES`, `bbox`.
    - `floors`: `blocks.floors_xy`-Form.
    - `blocks`: die `blocks`-Liste aus `track.json`; Ring über `line._ring`, Ebene über `line._place`.
    - `entries`: `line.normalize`-Ausgabe.
  - `problems(orig_bytes: bytes, j: dict) -> tuple[list[str], list[str]]`: Bequemlichkeit für Build, CLI und Blender.
    - Ohne `start` → `([], [])`.
    - Sonst `parse`, `line.context(orig_bytes, j)` für die Böden, `line.normalize` für die Linie, dann `check`.
    - `StartError` wird zu `(messages, [])`.

- [ ] **Step 1: Tests schreiben**
  - `test_read_ratmaze_like`: Knoten (9293, 10240, -4194, 4096, 0, 0, …) → `{"x":9293,"y":10240,"z":-4194,"angle":0.0}`.
  - `test_slots_rotated`: `slots({"x":9293,"y":10240,"z":0,"angle":-90})` gibt je Platz die Spike-Werte ±2 zurück: `[(9044,10226),(9223,10384),(9226,10255),(9360,10231)]`.
  - `test_apply_unchanged_bytes`: `read` → `apply` → `gt.write` gibt bytegleiche Daten.
  - Dasselbe mit `angle` 359.97 und −0.02 bei Original 0°.
  - `test_apply_moves_both_entries`: x + 1000 → Knoten 0 in beiden Einträgen; Knoten 1..n und die Bytes 12..19 von Knoten 0 bleiben unverändert.
  - `test_apply_keeps_dz`: Original (dx, dy, dz) = (-3974, 0, -990), angle 90 → dz = −990, dx ≈ 0, dy ≈ 3974, √(dx²+dy²+dz²) = 4096 ± 2.
  - `test_parse_rejects`: `"x"`, fehlendes `angle`, `True`, 40000 und `float("nan")` → je StartError mit „Startplatz:“.
  - `test_check_block_error` / `test_check_block_other_level`:
    - Ein Klotz, der Platz 1 überdeckt, liegt auf einem Boden mit derselben z → Fehler, der „Platz 1“ nennt.
    - Derselbe Klotz auf einem Boden 2000 tiefer → kein Fehler.
  - `test_check_wall_error`: eine Box im Original über der neuen Lage → Fehler. Eine Box, in der schon ein Original-Platz steht → kein Fehler.
  - `test_check_hints`: kein Boden → Hinweis mit „Boden“; 3000 von Punkt 0 entfernt → Hinweis mit „Punkt 0“; Richtung 180° gegen Punkt 0 → 1 → Hinweis mit „Richtung“.
- [ ] **Step 2:** `python3 -m unittest tools.mmtrack.tests.test_start -v` → FAIL (Modul fehlt).
- [ ] **Step 3:** `start.py` nach den Interfaces implementieren. Platz-Nummern in Meldungen 1-basiert („Platz 1“ = Spieler).
- [ ] **Step 4:** Gleicher Befehl → PASS; dann die ganze mmtrack-Suite → OK.
- [ ] **Step 5:** Commit `mmtrack: start position anchor (chunk 11 node 0)`.

### Task 2: Export, Build und CLI

**Files:**
- Modify:
  - `tools/mmtrack/trackdir.py`: `export` schreibt `"start": start.read(track)`. `build` ruft nach `_apply_racing_line` `start.problems(original_bytes, j)` auf; Fehler kommen in `errors`, bei Erfolg folgt `start.apply(t, parse(j["start"]))`.
  - `tools/mmtrack/cli.py`: `_hints(folder, orig)` gibt zusätzlich die `start.problems`-Hinweise aus; beide Aufrufer reichen `orig` aus `_build` durch.
- Test: `tools/mmtrack/tests/test_trackdir.py`, `tools/mmtrack/tests/test_cli.py`

**Interfaces:**
- Consumes: Task 1, `read`, `parse`, `apply`, `problems`.

- [ ] **Step 1: Tests schreiben**
  - `test_export_writes_start`
  - `test_build_without_start_unchanged`: altes JSON ohne Schlüssel → Chunk 11 bytegleich.
  - `test_build_start_moved`
  - `test_build_start_in_block_fails`: BuildError mit „Startplatz“.
  - `test_build_start_invalid`: `"start": 5` → BuildError, kein Traceback.
  - CLI `test_build_prints_start_hint`: Start 3000 neben Punkt 0 → stdout enthält „Punkt 0“, rc 0.
- [ ] **Step 2:** Tests laufen lassen → FAIL.
- [ ] **Step 3:** Implementieren.
- [ ] **Step 4:** mmtrack-Suite → OK.
- [ ] **Step 5:** Commit `mmtrack: start position in track.json, build checks`.

### Task 3: Blender

**Files:**
- Modify:
  - `tools/blender/mmtrack_blender/convert.py`:
    - `START = "mm_start"`.
    - `start_pose(j) -> (location, rot_z) | None`: location = `to_blender`, rot_z = −radians(angle).
    - `start_from_pose(loc, rot_z, errors) -> dict`: x, y, z über `from_blender`; angle = round((−degrees(rot_z)) % 360, 1).
    - `slot_locals() -> list[tuple]`: OFFSETS / SCALE mit gespiegeltem y, z 0.
    - `from_meshes(..., start=None)`: `start` gesetzt → `out["start"] = start_from_pose(*start, errors)`.
  - `tools/blender/mmtrack_blender/ops.py`:
    - Import: hat `j` ein `start`, entsteht das Empty `mm_start` (`SINGLE_ARROW`, um −90° um y gedreht, sodass der Pfeil in lokal +x zeigt, dazu `rotation_euler.z`). Vier Kind-Empties `mm_start_platz_1..4` (`SPHERE`, klein) sitzen an `slot_locals()`.
    - `collect`: `ob.name == "mm_start"` → `start = (tuple(ob.matrix_world.translation), ob.rotation_euler.z)`; das wird an `from_meshes` übergeben.
    - Export und Fahrlinien-Knopf: nach dem Schreiben `_report_start(op, context, new)`. Es liest das Original wie `MMTRACK_OT_route_line`, ruft `start.problems` auf und meldet Fehler und Hinweise als WARNING.
    - **Ruling:** Der Blender-Export baut nicht, deshalb erscheinen Fehler dort als Warnung; der Build weist sie ab.
  - Kurzer Abschnitt in `docs/strecken-editor.md`: „Startplatz (Teil 8)“.
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`
- Hinweis: Die Pfeilrichtung nutzt die Euler-Achse `rotation_euler.z` des Empties. Die Kipp-Drehung des Pfeils liegt deshalb nicht auf z; ist das unpraktisch, den Pfeil über `empty_display_type = "SINGLE_ARROW"` mit einem Kind-Objekt darstellen. Entscheidung beim Umsetzen, mit Ruling.

- [ ] **Step 1: Tests schreiben**
  - `test_start_roundtrip`: `start_pose` → `start_from_pose` gibt dieselben Werte; angle 174.4 bleibt 174.4.
  - `test_from_meshes_start_none_keeps`: ohne `start`-Argument bleibt `j["start"]` unverändert.
  - Smoke: Import → `mm_start` existiert mit 4 Kindern → um 1000/SCALE in x verschieben und 90° drehen → Export → `track.json` `start.x` + 1000, `angle` = Original − 90 (mod 360).
- [ ] **Step 2:** Tests laufen lassen → FAIL.
- [ ] **Step 3:** Implementieren.
- [ ] **Step 4:** Alle drei Testbefehle → OK.
- [ ] **Step 5:** Commit `blender: start position arrow`.

### Task 4: Abschlussprüfung im Spiel und Notizen

- [ ] **Step 1:** RATMAZE1 über den echten Weg bauen:
  - `python3 -m tools.mmtrack export "$CUE" RATMAZE1 <scratch>/t8e`
  - In `start` x + 1000 und angle 270 setzen.
  - `python3 -m tools.mmtrack pack "$CUE" RATMAZE1 <scratch>/t8e --out <scratch>/m-t8e --id t8.e2e` (wie im Spike).
- [ ] **Step 2:** `.superpowers/tools/t8start.sh e2e <scratch>/m-t8e t8.e2e`.
  - Erwartet: Die vier Plätze entsprechen `start.slots` ±2; GAS-Delta in −y; eine Runde wird gezählt (Screenshot bzw. Poll nach 1 Runde).
  - Wenn das Rundenzählen mit den Werkzeugen nicht messbar ist: Ruling und Hinweis im Bericht.
- [ ] **Step 3:** Aufräumen:
  - `cp <scratch>/t8/state.user.toml build-release/mods/state.toml`
  - `rm -rf build-release/mods/installed/t8.*`
  - Spiel beenden.
- [ ] **Step 4:** NOTES.md: Status Teil 8, Beleg aus Step 2, offene Fragen (5. Fahrer, Vs 8, Rücksetzen).
- [ ] **Step 5:** Commit `docs, notes: part 8`.
