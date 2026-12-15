# Strecken-Editor Teil 2 (Abwandeln + Blender) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eine bestehende Strecke in Blender abwandeln und als Mod spielen:
- Geometrie bei gleicher Struktur verschieben,
- Texturen in den vorhandenen Paletten neu malen,
- Ideallinie ändern.

Der Export prüft vorher und meldet Probleme verständlich.

**Architecture:**
- Zwischen Disc und Blender liegt ein **Streckenordner**: `track.json` (nur ganze Zahlen,
  sortierte Schlüssel) plus `textures/*.png`. Er ist die Quelle, aus der jeder Spieler
  denselben Mod baut (Netplay).
- `mmtrack build` setzt Original-`.GT` + Streckenordner zur neuen `.GT` zusammen. Dabei
  werden Normalen geänderter Polygone, Index und Ideallinien-Distanzen neu berechnet und
  Texturen in die vorhandenen Paletten (CLUTs) gerechnet.
- Das Blender-Add-on liest und schreibt nur diesen Ordner und ruft für Build und Pack die
  Kern-Bibliothek auf.

**Tech Stack:** Python 3 (Kern nur Standardbibliothek, unittest), Blender 5.2 LTS (`bpy`,
Fedora-Paket), psxrecomp-Debug-Server für den Spieltest.

**Spec:** `docs/superpowers/specs/2026-12-14-strecken-editor-design.md` (Schritte 2 und 3)

**Überarbeitet 2026-12-15:** Chunk-0-Polygone sind Bild. Boden und Kollision stecken in den
Sektionsobjekten (NOTES.md: Abschnitte „Forschung: Boden, Wände, Kollision“ und
„Wandkollision: Code“). Eine Wand besteht aus Quader-Objekt (Rechteck plus Kantenbaum) und
Grundriss-Polygon. Der Boden ist ein Ebenen-Objekt.

**Nicht in Teil 2** (fehlender Beleg oder Schritt 4): Oberflächentypen und Startplätze
(Bedeutung nicht belegt, CLAUDE.md „Nicht raten“), Polygone oder Objekte hinzufügen oder
entfernen (also auch neue Wände), neue Paletten oder Texturseiten, größere Strecken, das
zweite Raster (NN/KK). Der Export lehnt solche Änderungen mit klarer
Meldung ab.

## Global Constraints

- Nie Spieldaten, Disc-Images oder Auszüge committen. Tests sind synthetisch; echte `.GT`
  nur lokal von `~/dumps/.../Micro Maniacs (Europe) (En,Fr,De,Es,It).cue`. Streckenordner und
  Mod-Ausgaben außerhalb des Repos.
- Nur PAL SLES-01921.
- Kern-Bibliothek: nur Python-Standardbibliothek. Add-on: nur `bpy` + Kern-Bibliothek.
- Deterministisch: gleicher Streckenordner + gleiche Disc → bytegleiche `.GT` und
  bytegleiches Mod-Paket.
- Unveränderte Teile bleiben bytegleich: Ein exportierter und unverändert gebauter
  Streckenordner ergibt die Original-`.GT` (alle 41 Strecken, lokal).
- Keine Änderungen an psxrecomp/ oder recomp-ui/ ohne Zustimmung.
- Nicht raten: nur belegte Felder werden geschrieben, Unklares in NOTES.md „Offene Fragen“.
- Notizen und Berichte auf Deutsch. Commits enden mit
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; vor jedem Commit `git status`
  prüfen; Push erst nach OK. Nach dem Plan Statusbericht und auf OK warten.

## Review Focus

- Verschobene Ecke außerhalb s16 (±32767) → Build-Fehler mit Polygon und Wert, kein Überlauf
  (Test in Task 3).
- Zwei Listen landen nach dem Verschieben in derselben Zelle oder außerhalb des Rasters →
  verständliche Meldung statt kaputtem Mod (Test in Task 3).
- PNG mit falscher Größe oder Farben außerhalb der Palette → falsche Größe: Fehler; fremde
  Farben: deterministisch zur nächsten Palettenfarbe (Test in Task 2).
- In Blender Flächen gelöscht/hinzugefügt oder Objekt umbenannt → Export bricht mit Meldung
  ab, schreibt nichts (Test in Task 5).
- Grundriss so verschoben, dass das Viereck nicht mehr konvex ist oder seine Drehrichtung
  wechselt → Build-Fehler mit Quader und Polygon, kein Mod mit Löchern in der Wand (Test in
  Task 4).
- Zweimal `build` aus demselben Ordner → bytegleich; `track.json` ohne Gleitkommazahlen
  (Test in Task 3).

---

### Task 1: Abgeleitete Werte – Normalen und Ideallinien-Distanzen

**Files:**
- Create: `tools/mmtrack/derive.py`, `tools/mmtrack/tests/test_derive.py`
- Modify: `NOTES.md`

**Interfaces:**
- Produces: `derive.normal(vertices) -> (nx, ny, nz)` (s16, Länge ≈ 4096);
  `derive.racing_distances(nodes) -> list[int]` (Wert je Knoten, Knoten 0 = Rundenlänge).

- [ ] **Step 1: Regeln an der Disc ermitteln (lokal):**
  - Normale = −(v1−v0)×(v2−v0), auf 4096 normiert. Abrunden trifft bei RATMAZE1 2018 von
    3240 genau; die Rundung so weit klären, wie es geht (auch Vierecke: welche drei Ecken).
  - Distanzen der Ideallinie: 2D oder 3D, Rundung, Summe entlang `next`, Knoten 0 =
    Gesamtlänge. Abgleich über alle 41 Strecken.
  - Trefferquote in NOTES.md.
- [ ] **Step 2: Tests** `test_normal_axis_aligned` (Dreieck in der xy-Ebene → (0,0,±4096)
  nach belegter Orientierung), `test_normal_quad_uses_first_three`,
  `test_racing_distances_closed_loop` (Quadrat mit Kantenlänge 1000 → Knoten 1 = 1000,
  Knoten 0 = 4000 bzw. nach belegter Regel).
- [ ] **Step 3: Implementieren bis grün.**
- [ ] **Step 4: Commit** – „mmtrack: derived normals and racing distances“.

### Task 2: VRAM und Texturen

**Files:**
- Create: `tools/mmtrack/vram.py`, `tools/mmtrack/png.py`, `tools/mmtrack/tests/test_vram.py`

**Interfaces:**
- Consumes: Track-Container (`t.container["blocks"]`, `["tiles"]`), `Poly.tpage/clut/uv`.
- Produces:
  - `vram.Vram.from_track(t)` (1024×512 Halfwords aus den Tiles von Eintrag 0) und
    `Vram.to_track(t)` (schreibt in alle Einträge zurück).
  - `vram.texture_key(poly) -> (tpage, clut)`; `Vram.read_texture(key, rect) -> rgba rows`.
  - `Vram.write_texture(key, rect, rgba rows)`: Farben → nächster Palettenindex,
    Gleichstand → kleinster Index; Transparenz (Halfword 0) bleibt Index mit Wert 0.
  - `png.read(path) -> (w, h, rgba rows)` (8-Bit RGB/RGBA, nicht interlaced, alle
    Filtertypen); `png.write(path, w, h, rgba rows)` deterministisch.

- [ ] **Step 1: Test** `test_png_roundtrip` (alle 5 Filtertypen lesen), `test_png_rejects_16bit`.
- [ ] **Step 2: Test** `test_vram_roundtrip` (synthetischer Container mit 2 Tiles →
  `to_track` ändert nichts), `test_texture_4bit_and_8bit` (Texel über CLUT lesen),
  `test_write_texture_nearest_colour` (fremde Farbe → nächster Index, deterministisch),
  `test_write_texture_wrong_size_raises`.
- [ ] **Step 3: Implementieren bis grün.** Rechteck einer Textur = Bounding Box der UVs aller
  Polygone mit diesem Schlüssel (auf ganze Texel), damit nur genutzte Bereiche exportiert werden.
- [ ] **Step 4: Lokal:** alle 41 Strecken: jede Textur lesen und unverändert zurückschreiben →
  VRAM bytegleich.
- [ ] **Step 5: Commit** – „mmtrack: VRAM textures read/write in existing palettes“.

### Task 3: Streckenordner – export, build, Prüfung

**Files:**
- Create: `tools/mmtrack/trackdir.py`, `tools/mmtrack/validate.py`,
  `tools/mmtrack/tests/test_trackdir.py`
- Modify: `tools/mmtrack/cli.py` (Befehle `info`, `export`, `build`; `pack` nimmt wahlweise
  einen Streckenordner), `tools/mmtrack/tests/test_cli.py`

**Interfaces:**
- Consumes: Task 1 `derive.*`, Task 2 `vram.*`/`png.*`, Teil 1 `gt`, `spatial.build`, `pack.pack`.
- Produces:
  - `trackdir.export(track, name, disc_sha256, out_dir)`.
  - `trackdir.build(original_bytes, track_dir) -> bytes`; wirft `BuildError` mit einer
    Liste verständlicher Meldungen.
  - `validate.check(track, original_size) -> list[str]`.
  - `track.json`-Format (Version 1, nur ganze Zahlen, sortierte Schlüssel, 1 Eintrag pro Zeile):
    `{"format":1, "track":"RATMAZE1", "disc_sha256":…, "lists":[{"start":int,
    "polys":[{"kind":int, "v":[[x,y,z],…], "uv":[[u,v],…]|null, "rgb":[[r,g,b],…]|null}]}],
    "racing_line":[{"x","y","z","next"}…], "textures":{"<tpage>_<clut>":
    {"file":"textures/…png", "rect":[x,y,w,h]}}}`.
    Farben nur für Arten mit Farbblock und nur innerhalb des Datensatzes.

- [ ] **Step 1: Tests:**
  - `test_export_build_identity` (synthetisch: export → build → Original-Bytes).
  - `test_build_moved_vertex` (Ecke verschoben → neue Ecke, neue Normale, Index neu,
    andere Polygone bytegleich).
  - `test_build_deterministic` (zweimal bauen → gleich).
  - `test_build_s16_overflow` (Meldung nennt Liste, Polygon, Wert).
  - `test_build_cell_collision_message`.
  - `test_build_poly_count_changed`.
  - `test_build_wrong_track_or_disc`.
  - `test_build_racing_line_moved` (Distanzen neu, Knoten 0 = Länge).
  - `test_json_has_no_floats`.
- [ ] **Step 2: Implementieren bis grün.** `build` schreibt die Ideallinie in alle Einträge,
  Geometrie in alle Einträge (Eintrag 1 erhält dieselben Änderungen per Polygon-Position wie
  Eintrag 0; bei unterschiedlicher Geometrie der Einträge – z. B. BARBEQUE – Änderung nur
  übernehmen, wenn das Polygon in beiden gleich ist, sonst Meldung).
- [ ] **Step 3: Lokal:** alle 41 Strecken `export` + `build` → Original-Bytes;
  `python3 -m tools.mmtrack check <cue>` weiter `GT ok 41/41`.
- [ ] **Step 4: Commit** – „mmtrack: track folder export/build with validation“.

### Task 4: Wände und Boden im Kern

Wände folgen ihrem Grundriss-Polygon. Im Streckenordner kommt nur die Bodenhöhe dazu; Wände
werden über die Polygone bearbeitet, die schon im Ordner stehen.

**Files:**
- Create: `tools/mmtrack/objects.py`, `tools/mmtrack/tests/test_objects.py`
- Modify: `tools/mmtrack/trackdir.py` (Export: `floors`; Build: Objekte nachführen),
  `tools/mmtrack/tests/synth.py` (Sektion mit Ebene und Quader samt 4er-Baum)

**Interfaces:**
- Produces:
  - `objects.read(payload) -> [Obj]`. Obj hat: `section`, `index`, `offset` (Payload),
    `type`, `bbox` (min/max x, y, z), `trees` (je `+0x3C`/`+0x40` eine Liste von
    `(poly, flags, a, b)`) und `refs` (Payload-Offsets der Polygone, auf die der Baum zeigt).
    Grundlage: Polygonbereich der Sektion über die Kette ab `+0x18`, wie der Code bei
    `0x80088F10` sie geht; `poly × 4` ist der Offset darin.
  - `objects.update(payload, geo) -> bytes`. Setzt x/y jedes Quader-Rechtecks auf Min/Max der
    Ecken seiner Grundriss-Polygone. z bleibt. Bäume bleiben unverändert.
  - `objects.check(payload, geo) -> [str]`. Für jeden Baum nach der 4er-Vorlage muss das
    Viereck konvex bleiben, mit unveränderter Drehrichtung. Polygone größerer Bäume dürfen
    nur gemeinsam um denselben Vektor verschoben werden. Meldung jeweils mit Sektion, Quader
    und Polygon.
  - track.json `floors`: `[{section, index, z}]`. Ein Build schreibt z in Ursprung `+4` und
    Verschiebung `+0x2C` (`-z`), wie im belegten Bodentest.
  - `trackdir.build` ruft nach `_apply_polys` erst `objects.check` und dann `objects.update` auf.

- [ ] **Step 1: Tests** (synthetisch):
  - `test_read_box_tree_refs`
  - `test_update_bbox_follows_footprint`
  - `test_nonconvex_footprint_rejected`
  - `test_flipped_winding_rejected`
  - `test_big_tree_requires_rigid_move`
  - `test_floor_z_roundtrip`
  - `test_unchanged_folder_byte_identical`
- [ ] **Step 2:** Implementieren, bis alles grün ist.
- [ ] **Step 3 (lokal, echte Daten):** Für alle 41 Strecken trifft jeder Baumverweis einen
  Polygonanfang. `check` meldet beim Original nichts, und Export/Build bleibt bytegleich (41/41).
  Weicht eine Strecke ab, kommt eine Ruling ins Ledger und eine offene Frage in die NOTES.
- [ ] **Step 4: Commit** „mmtrack: walls follow footprint polygons, floor height“.

### Task 5: Spieltest (eine Sitzung)

- [ ] **Step 1:** RATMAZE1 per Skript abwandeln:
  - Boden +200;
  - Endwand (Grundriss Quader 4 und die sichtbaren Wandpolygone) um 500 nach innen;
  - eine Textur übermalen;
  - Ideallinie auf der unteren Geraden verschieben.
  Danach bauen, packen und installieren.
- [ ] **Step 2:** Einzelrennen:
  - Bild per `present_shot`;
  - Fahrt mit Gas: die Figur stoppt an der neuen Wand, z folgt dem Boden;
  - die KI folgt der neuen Linie (Positions-Trace).
- [ ] **Step 3:** Vs-Modus mit 2 lokalen Spielern, ein Durchgang. Danach Netplay mit 2 Peers
  und getrennt gebautem Mod: Pakete bytegleich, desync 0 über eine Runde.
- [ ] **Step 4:** Aufräumen (`mods/state.toml` nur `format_version = 2`), Belege in NOTES.md,
  Commit „mmtrack: in-game evidence for modified circuits“.

### Task 6: Blender-Add-on

**Files:**
- Create: `tools/blender/mmtrack_blender/__init__.py`, `blender_manifest.toml`,
  `convert.py` (ohne `bpy`), `ops.py` (Import/Export-Operatoren, Panel),
  `tools/blender/tests/test_convert.py`, `tools/blender/tests/blender_smoke.py`

**Interfaces:**
- Consumes: Streckenordner (Task 3/4), `trackdir.build`, `pack.pack`, `objects.read`.
- Produces:
  - `convert.to_meshes(track_json, walls) -> [MeshData]`:
    - ein Mesh je Polygonliste;
    - Flächen mit Attribut `mm_poly` = Index und `mm_wall` = 1 bei Grundriss-Polygonen;
    - UV und Farbe als Face-Corner-Attribut;
    - Material je Textur.
  - `convert.from_meshes(track_json, [MeshData]) -> track_json`. Fehler, wenn Flächenanzahl,
    `mm_poly` oder Objektnamen nicht passen.
  - Bodenhöhe als Eigenschaft `mm_floor_z` je Boden-Objekt (Empty).
  - Operatoren `mmtrack.import_folder`, `mmtrack.export_folder`, `mmtrack.build_mod`. Pfad zur
    Disc, Ausgabeordner und Mod-ID stehen in den Add-on-Einstellungen; Meldungen über
    `self.report`, auch die von `objects.check`.
  - Ideallinie als Poly-Kurve `mm_racing_line`. Texturen als Bilder aus `textures/`;
    gespeicherte Bildänderungen gehen beim Export zurück.
  - Koordinaten: Spiel-Einheiten / 1000 = Blender-Meter, y/z getauscht. Beim Export auf ganze
    Zahlen runden; unveränderte Ecken bleiben exakt.

- [ ] **Step 1: Tests** (ohne Blender):
  - `test_roundtrip_identity`
  - `test_face_deleted_raises`
  - `test_face_added_raises`
  - `test_renamed_object_raises`
  - `test_coordinate_roundtrip_exact` (s16-Grenzen)
  - `test_wall_flag_and_floor_z`
- [ ] **Step 2:** Implementieren, bis alles grün ist.
- [ ] **Step 3:** Rauchtest mit synthetischem Ordner:
  `blender -b --factory-startup --python tools/blender/tests/blender_smoke.py`. Ohne Änderung
  kommt ein identischer `track.json` heraus; eine verschobene Ecke landet im JSON.
- [ ] **Step 4:** Lokal RATMAZE1 in Blender laden, eine Wand verschieben und den Mod bauen.
  Der Mod lädt im Spiel und die Figur stoppt an der neuen Wand (kurzer Check, kein voller
  Spieltest).
- [ ] **Step 5: Commit** „blender: mmtrack import/export add-on“.

### Task 7: Abschluss

**Files:**
- Create: `docs/strecken-editor.md` (Anleitung auf Deutsch: Add-on installieren, Ablauf
  Export → Blender → Mod → Launcher, Wände = Grundriss-Flächen, Netplay-Hinweis, Grenzen)
- Modify: `tools/README.md`, `NOTES.md`

- [ ] **Step 1:** Anleitung und README schreiben.
- [ ] **Step 2:** Alle Tests grün, lokal `check` 41/41 und Export/Build-Identität 41/41.
- [ ] **Step 3:** In NOTES.md Stand, offene Fragen und Vorschlag Teil 3 eintragen: neue
  Wände (Objekte und Bäume erzeugen), neue Geometrie und Assets, Startplätze und Material.
- [ ] **Step 4: Commit** „mmtrack: part 2 complete (guide, notes)“. Danach Statusbericht und
  auf OK warten.
