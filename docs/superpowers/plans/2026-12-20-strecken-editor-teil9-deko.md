# Strecken-Editor Teil 9: frei modellierte Deko – Implementierungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Beliebige Meshes aus Blender erscheinen als sichtbare Deko auf der Strecke (nur Bild, keine Kollision).

**Architecture:**
- Neues Modul `tools/mmtrack/decor.py` macht aus `track.json` `decor` Polygone nach Vorlagen der Strecke und hängt sie über `insert.add_to_cell` ein.
- `trackdir.build` ruft es nach `blocks` in beiden MUNG-Einträgen auf.
- Das Blender-Add-on markiert, exportiert und importiert Deko-Meshes mit Materialien und UVs.
- Ein Spike legt vorher die offenen Grenzen fest.

**Tech Stack:** Python 3 (Standardbibliothek), Blender-Add-on (bpy), unittest; Spiel offscreen über `.superpowers/tools`.

**Spec:** `docs/superpowers/specs/2026-12-20-strecken-editor-teil9-deko-design.md`

## Global Constraints

- **`track.json` `decor`:** eine Liste von `{"name", "faces": [{"v": [[x,y,z]×3|4], "style"?: str, "uv"?: [[u,v]×n]}]}`.
  - Fehlt `decor` oder ist die Liste leer, bleibt die Strecke bytegleich.
  - `export` schreibt `"decor": []`.
- **`uv`** ist absolut in Texeln der Texturseite, wie `lists[].polys[].uv`. In Blender ist UV 0..1 das Rechteck `textures[name].rect` (`convert._uv_from`/`_uv_to`). Ohne `uv` liegt das ganze Rechteck einmal auf der Fläche.
- **`style`:**
  - Ein Texturname `tttt_cccc`: jede Textur der Strecke. Vorlage ist ein Originalpolygon mit dieser Textur, Viereck (Art 12/28) vor Dreieck (Art 8/24).
  - `farbe:RRGGBB` (Art 20).
  - `beleuchtet` (Art 4).
  - Fehlt der Stil, gilt die Automatik wie `blocks`: `nearest_wall_style`, sonst `DEFAULT_COLOR`, sonst Fehler.
- **Fehler** (Build bricht ab): Kante länger als `MAX_EDGE`; UV außerhalb des Texturrechtecks; Fläche in keiner Sektion mit Raster; unbekannter Stil; Fläche entartet (Fläche 0); Formatgrenze der Baumindizes wie Teil 5 (`insert`/`objects` melden FormatError).
  - Meldungen auf Deutsch, Muster „Deko <name>, Fläche <i>: …“.
- **Schattierung von Farbflächen:**
  - Waagrecht nach oben (Normale z = −4096, Spiel-z wächst nach unten) ergibt 256.
  - Senkrecht wie `visual.shade`, also 140..230 nach Richtung.
  - Dazwischen ganzzahlig nach Neigung gemischt; Unterseiten (nz > 0) wie senkrecht.
  - `visual.shade` bleibt unverändert, Hindernisse ändern sich nicht.
- Nicht ebene Vierecke und Vielecke teilt der Blender-Export in Dreiecke. Der Build nimmt nur 3 oder 4 Ecken.
- Deterministisch. Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.
- **Tests:**
  - `python3 -m unittest discover -s tools/mmtrack/tests`
  - `python3 -m unittest discover -s tools/blender/tests`
  - `timeout 180 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py`
- Branch `strecken-editor-teil9`. Merge und Push nur nach OK des Nutzers; danach `vr` rebasen.

## Review Focus

1. Eine Fläche genau auf einer Zell- oder Sektionsgrenze (Mittelpunkt auf der Kante) landet in genau einer Zelle, ohne Absturz → Test in Task 2.
2. Ein Dreieck mit Viereck-Vorlage bzw. ein Viereck mit nur Dreieck-Vorlage ergibt korrekte Polygone (wiederholte Ecke bzw. zwei Dreiecke) → Test in Task 2.
3. Ungültiges `decor` (kein Objekt, 2 oder 5 Ecken, bool-Koordinaten, Stil keine Zeichenkette, uv-Anzahl passt nicht) gibt eine BuildError-Meldung ohne Traceback → Test in Task 3.
4. Alte Ordner ohne `decor` und alte .blend ohne Deko-Objekte bleiben bytegleich → Tests in Task 3 und Task 4.
5. Re-Import einer Szene mit Deko erzeugt Deko-Meshes mit denselben Namen; ein Export ohne Änderung schreibt dasselbe `decor` → Smoke in Task 4.

---

### Task 1: Spike (Wegwerf-Code, Ergebnis in NOTES.md)

**Files:**
- Scratch unter `/tmp/claude-1000/s/747474167907/scratchpad/t9/`.
- Werkzeuge in `.superpowers/tools/`, wiederverwendet: `t8start.sh` (Start, Screenshot, Positionen) und `stopgame.sh`; bei Bedarf eine Kopie `t9start.sh` mit eigener Kameraposition bzw. eigenem Screenshot-Zeitpunkt.
- Modify: `NOTES.md` (Abschnitt „Teil 9: Spike“).

**Interfaces:**
- Produces:
  - `MAX_EDGE` (Zahl, Welteinheiten).
  - `DOUBLE_SIDED` (bool: Rückseiten fehlen → jede Fläche zweimal schreiben).
  - Befund zum Zellrand: in der Zelle des Flächenmittelpunkts einhängen reicht, oder nicht.

- [ ] **Step 1: Mods von Hand bauen.**
  - Grundlage ist RATMAZE1 aus `gt.read`; die Polygone hängt `insert.add_to_cell` mit Vorlagen aus `visual` ein, in beiden Einträgen.
  - Danach `pack` mit eigener Id `t9.*`, wie im Teil-8-Spike.
  - Alles in Sicht der Startposition: eine schräge Platte (45°), eine schwebende waagrechte Platte, beide je in beiden Windungen.
  - Flächen mit Kantenlänge 1024, 2048 und 4096.
  - Eine Form, deren Flächen in drei verschiedenen Zellen hängen.
  - Ein Viereck mit der halben Krümelboden-Textur.
- [ ] **Step 2: Screenshots** am Start und nach Gas in mehreren Stellungen; dabei auf Flackern, Verdeckung der Figur, Zellrand und Texturausschnitt achten.
  - Erwartet: Die Werte für die Produces-Liste stehen fest.
  - Scheitert Zellrand oder Schräge grundsätzlich, stopp und Bericht an den Nutzer.
- [ ] **Step 3: Last messen** mit rund 2000 Flächen, p50 wie Teil 5 (Werkzeug aus dem Teil-5-Spike, siehe NOTES „Teil 5: Spike“, Last).
  - Erwartet: kein Absturz, p50 etwa 20 ms.
- [ ] **Step 4: Aufräumen.**
  - `state.toml` des Nutzers wiederherstellen; Sicherung vorher nach `t9/state.user.toml`.
  - `rm -rf build-release/mods/installed/t9.*`.
- [ ] **Step 5:** NOTES.md „Teil 9: Spike“ mit Belegen; Commit `notes: part 9 spike`.

### Task 2: Modul `decor.py`

**Files:**
- Create: `tools/mmtrack/decor.py`
- Test: `tools/mmtrack/tests/test_decor.py`, mit Hilfen aus `synth.py`: `section`, `poly8`, `geometry_payload` und ein texturiertes Viereck. Eine Hilfe `poly12` ergänzen, falls es sie noch nicht gibt.

**Interfaces:**
- Consumes: Spike-Werte `MAX_EDGE`, `DOUBLE_SIDED`.
- Produces:
  - `MAX_EDGE: int`, `DOUBLE_SIDED: bool` (Modulkonstanten, Werte aus Task 1).
  - `shade(normal: tuple[int,int,int]) -> int` (Regel oben).
  - `normal(verts) -> tuple[int,int,int]`: Länge 4096, ganzzahlig; Richtung nach Eckenfolge 0-1-2 (rechte Hand in Spielkoordinaten).
  - `texture_templates(geo: gt.Geometry) -> dict[str, gt.Poly]`: Name (`vram`-Schlüssel als `tttt_cccc`, wie `trackdir._key_name`) → Vorlagenpolygon. Viereck vor Dreieck, das erste in Listenreihenfolge.
  - `section_of(payload, point) -> int | None`: die erste Sektion mit Raster, deren Gitter den Punkt enthält (lokale Koordinaten in `0..dims·CELL`).
  - `faces(face: dict, tmpl, rgb, rect) -> list[gt.Poly]`: eine Fläche als Polygon(e).
    - Viereck-Vorlage bei einem Dreieck → Ecken 0,1,2,2.
    - Dreieck-Vorlage bei einem Viereck → zwei Dreiecke 0-1-2 und 0-2-3.
    - Eckenfolge im Record 0-1-3-2 wie die Deckel aus Teil 5.
    - UV aus `face["uv"]` oder den Ecken von `rect`.
    - Farbe mit `shade`.
    - Bei `DOUBLE_SIDED` zusätzlich die umgekehrte Windung mit negierter Normale.
  - `apply(payload: bytes, decor, textures: dict, errors: list) -> bytes`: `textures` ist `track.json` `textures` (Name → `{"rect"}`); fehlt ein Name, ist das Rechteck die ganze Seite 0..255.
    - Flächen werden je (Sektion, Zelle des Mittelpunkts) gesammelt und je Gruppe mit einem `insert.add_to_cell` eingehängt.
    - Vorlagen kommen aus der Geometrie **vor** der Deko.
    - Gruppen werden sortiert, damit der Build deterministisch bleibt.

- [ ] **Step 1: Tests schreiben**
  - `test_shade`:
    - (0,0,−4096) → 256.
    - Senkrecht gleich `visual.shade`.
    - 45° nach oben liegt dazwischen.
    - Unterseite (0,0,4096) gleich `visual.shade((0,0,0))` mit der waagrechten Richtung 0 → 185.
  - `test_normal_unit`: ein Dreieck in der x/y-Ebene gegen den Uhrzeigersinn → (0, 0, ±4096) nach Regel; ein schräges Dreieck hat eine Länge von 4096 ± 2.
  - `test_triangle_with_quad_template`: 4 Ecken, die vierte gleich der dritten.
  - `test_quad_with_triangle_template`: zwei Polygone.
  - `test_uv_default_rect`: Rechteck (8, 16, 32, 32) → UVs an den Ecken (8,16),(39,16),(39,47),(8,47) in der Eckenfolge.
  - `test_uv_outside_rect_error`: Meldung mit „Deko a, Fläche 1“ und „UV“.
  - `test_edge_too_long_error`: Kante `MAX_EDGE + 1` → Fehler mit „unterteilen“.
  - `test_face_outside_sections_error`.
  - `test_face_on_cell_border`: Mittelpunkt genau auf x = 2048 → Build ok, genau eine Zelle bekommt die Fläche (`spatial.build` gleich dem Ergebnis).
  - `test_apply_empty_unchanged`: `apply(p, [], {}, e)` ist `p`.
  - `test_apply_groups_by_cell`: zwei Flächen in zwei Zellen → beide Listen um je ein Polygon (bzw. zwei bei `DOUBLE_SIDED`) länger.
  - `test_unknown_style_error`: nennt die vorhandenen Stile.
  - `test_auto_style`: ohne `style` → dasselbe Ergebnis wie mit `nearest_wall_style`.
- [ ] **Step 2:** `python3 -m unittest tools.mmtrack.tests.test_decor -v` → FAIL (Modul fehlt).
- [ ] **Step 3:** `decor.py` implementieren.
- [ ] **Step 4:** Gleicher Befehl → PASS; mmtrack-Suite → OK.
- [ ] **Step 5:** Commit `mmtrack: decor faces from free meshes`.

### Task 3: Export, Build, CLI

**Files:**
- Modify:
  - `tools/mmtrack/trackdir.py`: `export` schreibt `"decor": []`.
  - In `build` hinter `blocks.apply`: `new = decor.apply(new, j.get("decor", []), j.get("textures", {}), errors)`, je Eintrag. Meldungen nur aus Eintrag 0 übernehmen, damit nichts doppelt erscheint.
  - Eingabeprüfung in `decor.apply` (Typen) mit den Meldungen der Global Constraints.
- Test: `tools/mmtrack/tests/test_trackdir.py`

**Interfaces:**
- Consumes: `decor.apply` (Task 2).

- [ ] **Step 1: Tests schreiben**
  - `test_export_writes_empty_decor`
  - `test_build_without_decor_identical`: Schlüssel fehlt, und `[]` → bytegleich.
  - `test_build_decor_in_both_entries`: beide Einträge haben die neuen Polygone.
  - `test_build_decor_twice_identical`
  - `test_build_decor_invalid`: `5`, `[5]`, `[{"faces": 5}]`, 2 Ecken, 5 Ecken, `True` als Koordinate, `"style": 3`, uv-Anzahl ≠ Eckenzahl → je BuildError mit „Deko“, kein Traceback.
- [ ] **Step 2:** Tests laufen lassen → FAIL.
- [ ] **Step 3:** Implementieren.
- [ ] **Step 4:** mmtrack-Suite → OK.
- [ ] **Step 5:** Commit `mmtrack: decor in track.json`.

### Task 4: Blender

**Files:**
- Modify:
  - `tools/blender/mmtrack_blender/convert.py`:
    - `DECOR_PREFIX = "mm_decor_"`, `LIT_MATERIAL = "mm_beleuchtet"`.
    - `decor_to_meshes(j) -> list[MeshData]`: je `decor`-Eintrag ein Mesh mit Material je Fläche und UVs über `_uv_to`.
    - `decor_from_meshes(j, meshes) -> list[dict]`:
      - Material `mm_tex_<n>` wird Stil `n`, mit `uv` über `_uv_from` und `_rect(j, n)`.
      - `mm_farbe_<h>` wird `farbe:<h>`; `mm_beleuchtet` wird `beleuchtet`.
      - Ohne Material gibt es keinen `style`; ein anderes Material ist ein Fehler.
      - Flächen mit mehr als 4 Ecken und nicht ebene Vierecke (Abstand der 4. Ecke zur Ebene > 1 Einheit) werden zu Dreiecken (Fächer).
      - `name` = Objektname ohne Präfix.
    - `from_meshes(..., decor=None)`: `None` behält `j["decor"]`.
  - `tools/blender/mmtrack_blender/ops.py`:
    - Operator `mmtrack.mark_decor` „Als Deko markieren“ setzt `mm_decor = 1`, benennt das Objekt `mm_decor_<name>` und schaltet die Vorschau-Materialien ein.
    - `collect` sammelt `ob.get("mm_decor")`-Meshes in Weltkoordinaten (Modifikatoren angewendet über `evaluated_get`).
    - Der Import legt die Deko-Meshes an. Vorher entfernt er alte Objekte mit gleichem Namen; siehe die Teil-8-Korrektur am Pfeil.
    - Panel-Knopf, Material `mm_beleuchtet` (Vorschau: hellblau, halbtransparent).
  - `docs/strecken-editor.md`: Abschnitt „Deko (Teil 9)“.
- Test: `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

- [ ] **Step 1: Tests schreiben**
  - `test_decor_roundtrip`: to_meshes → from_meshes gibt dasselbe `decor` (float32 wie `blenderize`).
  - `test_decor_material_styles`: alle drei Materialarten und „ohne Material“.
  - `test_decor_unknown_material_error`.
  - `test_decor_ngon_and_nonplanar_split`: ein Fünfeck ergibt 3 Dreiecke; ein verbogenes Viereck ergibt 2.
  - `test_from_meshes_decor_none_keeps`.
  - Smoke: Würfel anlegen → „Als Deko markieren“ → Export → `decor` mit 6 Flächen → `cli build` rc 0 → Re-Import → Objekt `mm_decor_<name>` da → Export unverändert gleich.
- [ ] **Step 2:** Tests laufen lassen → FAIL.
- [ ] **Step 3:** Implementieren.
- [ ] **Step 4:** Alle drei Testbefehle → OK.
- [ ] **Step 5:** Commit `blender: decor meshes`.

### Task 5: Abschlussprüfung im Spiel und Notizen

- [ ] **Step 1:** RATMAZE1 über den echten Weg bauen:
  - `export`, dann `decor` mit einem schrägen texturierten Brett, einem farbigen Bogen aus mehreren Flächen über eine Zellgrenze und einer Glasplatte, alles in Sicht der Startposition.
  - Danach `pack` mit `--id t9.e2e`.
- [ ] **Step 2:** Rennen starten, Screenshot am Start und nach Gas.
  - Erwartet: alle drei Teile sichtbar, kein Flackern, man fährt hindurch.
  - Netplay 2 Peers desync 0, mit dem Werkzeug aus Teil 5/7 (NOTES).
- [ ] **Step 3:** Aufräumen wie in Task 1, Step 4.
- [ ] **Step 4:** NOTES.md: Status Teil 9, Belege, Offenes. Commit `docs, notes: part 9`.
