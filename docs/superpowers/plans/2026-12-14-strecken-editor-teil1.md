# Strecken-Editor Teil 1 (Belegen + Roundtrip + Mod-Weg) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eine Kern-Bibliothek `tools/mmtrack/` liest jede Strecke der Disc und schreibt
sie bytegleich zurück. Sie packt eine (geänderte) Strecke deterministisch als Mod, und das
Spiel lädt diesen Mod nachweislich, auch im Netplay. Dazu sind die offenen Felder
(Ideallinie, Startplätze, Oberflächen-Bits, räumlicher Index, `.TT`) am laufenden Spiel
belegt.

**Architecture:** Python 3 nur mit Standardbibliothek. Aufbau auf `tools/mung.py`
(Container) und `tools/mm_model.py` (Polygon-Layouts). Unbekannte Bytes werden roh
mitgeführt, damit der Roundtrip bytegleich bleibt. Belegen am laufenden Spiel über den
Debug-Server (Port 4430, Helfer wie im Scratchpad `np.py`) und durch Änderungstests per Mod.

**Tech Stack:** Python 3 (unittest), psxrecomp-Debug-Server, Mod-Pakete (`[[overlay]]`).

**Spec:** `docs/superpowers/specs/2026-12-14-strecken-editor-design.md`

Dieser Plan deckt die Design-Schritte 0 und 1 ab sowie das Packen als Mod (wird für die
Änderungstests gebraucht). Die Schritte 2–5 (Abwandeln, Blender, neue Assets, Viewer)
bekommen einen eigenen Plan, sobald die Belege da sind, denn sie hängen davon ab.

## Global Constraints

- Nie Spieldaten, Disc-Images oder Auszüge committen. Testdaten sind synthetisch; echte `.GT` nur lokal von `~/dumps/.../Micro Maniacs (Europe) (En,Fr,De,Es,It).cue`.
- Nur PAL SLES-01921.
- Kern-Bibliothek: nur Python-Standardbibliothek.
- Deterministischer Build: gleiche Quelle + gleiche Disc → bytegleiches Mod-Paket.
- Keine Änderungen an psxrecomp/ oder recomp-ui/ ohne Zustimmung des Nutzers.
- Nicht raten: Unklares in NOTES.md unter „Offene Fragen“; jede Feldbedeutung erst nach Änderungstest im Spiel als belegt eintragen.
- Notizen und Berichte auf Deutsch. Nach dem Plan: Statusbericht und auf OK warten.
- Commits enden mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; vor jedem Commit `git status` und `.gitignore` prüfen; committen/pushen nur auf Nutzerwunsch (lokale Commits je Task sind ok, Push erst nach OK).

## Review Focus

- Eine `.GT`, deren Chunk-Kette ein unbekanntes Chunk-Format enthält → muss roh mitgeführt und bytegleich geschrieben werden, nie verworfen (Test in Task 2).
- Eine geänderte Strecke, die größer als die Originaldatei ist → `pack` bricht mit klarer Meldung ab statt fremde Disc-Sektoren zu überschreiben (Test in Task 3).
- Zweimal `pack` aus derselben Quelle → bytegleiche Pakete; keine Zeitstempel, keine Reihenfolge aus `os.listdir` (Test in Task 3).
- Falsche Disc (anderer SHA-256) → `pack` bricht ab (Test in Task 3).
- Polygonliste, deren Endmarke fehlt oder die über das Chunk-Ende läuft → Lesefehler mit Offset, kein stilles Abschneiden (Test in Task 2).

---

### Task 1: Disc-Inventar und Lade-Weg einer Strecke belegen

**Files:**
- Create: `tools/mmtrack/__init__.py` (leer), `tools/mmtrack/disc.py`
- Test: `tools/mmtrack/tests/test_disc.py`
- Modify: `NOTES.md` (Erkenntnisse)

**Interfaces:**
- Produces: `disc.list_files(cue_path: str) -> list[DiscFile]` mit `DiscFile(name: str, lba: int, size: int)` (Pfad wie `MANIACS/TRACK/BATH.GT`); `disc.read_file(cue_path: str, f: DiscFile) -> bytes`; `disc.image_sha256(cue_path: str) -> str` (Digest wie ihn `disc_sha256` in MOD_PACKAGES.md verlangt – welche Datei/Abdeckung genau, in Step 3 am Framework-Code nachsehen und im Docstring zitieren).

- [ ] **Step 1: Test für `list_files`/`read_file` mit einem synthetischen Mini-Image** – ein im Test erzeugtes ISO9660-Abbild (MODE2/2352, ein Verzeichnis `MANIACS/TRACK` mit einer Datei `A.GT` = 3000 Bytes Muster) und passende `.cue`; `assert [f.name for f in list_files(cue)] == ['MANIACS/TRACK/A.GT']`, `read_file` liefert das Muster.
- [ ] **Step 2: Test ausführen, schlägt fehl** – `python3 -m unittest discover -s tools/mmtrack/tests -v` → ImportError.
- [ ] **Step 3: `disc.py` implementieren.** Vorhandenen Leser wiederverwenden statt neu schreiben: psxrecomp `tools/aot_overlay_spike/extract_generic.py` (`parse_cue_datatrack`, `eo.DiscReader`, `eo.enumerate_files`) importieren (nur lesen, nicht ändern). `image_sha256`: Abdeckung aus dem Framework-Code ablesen, der `disc_sha256` prüft.
- [ ] **Step 4: Tests grün.**
- [ ] **Step 5: Inventar der echten Disc** (lokal, nicht committen): alle `MANIACS/TRACK/*` mit Größe und LBA ausgeben; prüfen, welche Streckennamen es gibt und ob nach jeder `.GT` freier Platz bis zur nächsten Datei liegt (Sektor-Lücke).
- [ ] **Step 6: Lade-Weg belegen:** Im Rennen (Mice N Easy, Savestate) per `read_ram` den Datenblock der Strecke im RAM suchen (erste 64 Bytes des Chunk-0-Payloads aus der Datei als Muster). Im Spielcode die Ladefunktion finden (Dateinamen-Strings in `SLES_019.21`/GAME.BIN, Aufrufer). Klären: Liest das Spiel die Dateigröße aus dem ISO-Verzeichnis oder aus einer eigenen Tabelle? Wohin wird geladen, gibt es eine Größen-/Heap-Grenze? Ergebnis mit Adressen in NOTES.md.
- [ ] **Step 7: Commit** `tools/mmtrack/__init__.py tools/mmtrack/disc.py tools/mmtrack/tests/test_disc.py NOTES.md` – „mmtrack: disc inventory; track load path evidence“.

### Task 2: `.GT` lesen und bytegleich schreiben

**Files:**
- Create: `tools/mmtrack/gt.py`, `tools/mmtrack/cli.py`, `tools/mmtrack/__main__.py`
- Test: `tools/mmtrack/tests/test_gt.py`

**Interfaces:**
- Consumes: `tools/mung.py` `parse`, `build`, `data_chunks`; `tools/mm_model.py` `TRACK_KINDS`; Task 1 `disc.*`.
- Produces:
  - `gt.Track` (dataclass): `container` (Ergebnis von `mung.parse`), `entry: int` (Index des Eintrags mit Chunk 0), `chunks: list[Chunk]`.
  - `gt.Chunk`: `type: int, count: int, payload: bytes` – roh, außer Chunk 0.
  - `gt.Geometry` (Chunk 0 zerlegt): `header: bytes` (zwei MATRIX + Bounding Box, roh), `segments: list[RawBytes | PolyList]` in Dateireihenfolge, `PolyList(start: int, records: list[Poly])`, `Poly(kind: int, raw: bytearray)` mit Properties `vertices`, `normal`, `surface_flags`, `uv`, `clut`, `tpage` (Layouts aus `mm_model.TRACK_KINDS`).
  - `gt.read(data: bytes) -> Track`, `gt.write(t: Track) -> bytes`.
  - CLI: `python3 -m tools.mmtrack check <cue>` → `GT ok N/N` und Exit 0 bei vollständiger Bytegleichheit; Exit 1 mit Liste der abweichenden Dateien.

- [ ] **Step 1: Tests schreiben** (synthetische Daten, im Test gebaut):
  - `test_roundtrip_synthetic`: MUNG mit einem Eintrag, Datenblock = Chunk 0 (Header 72 Bytes, 40 Bytes „Index“-Muster, eine Liste kind 8 mit 2 Records à 44 Bytes, Endmarke `FFFF FFFF`), Chunk 9 (1 Knoten à 20 Bytes), Endmarke `-1`; `assert gt.write(gt.read(data)) == data`.
  - `test_unknown_chunk_kept`: zusätzlicher Chunk Typ 77 mit 30 Zufallsbytes → bytegleich.
  - `test_poly_fields`: `poly.vertices == [(1,2,3),(4,5,6),(7,8,9)]`, `poly.surface_flags == 0xC0C0`, Setzen von `surface_flags` ändert genau 2 Bytes.
  - `test_truncated_list_raises`: Liste mit count 3, aber Platz für 2 → `gt.FormatError`, Meldung enthält den Offset.
- [ ] **Step 2: Tests ausführen, schlagen fehl.**
- [ ] **Step 3: `gt.py` implementieren.** Segmentierung von Chunk 0 wie `mm_model.track_records` (Listen-Ketten finden), aber alles dazwischen als `RawBytes` behalten; `write` setzt die Segmente unverändert zusammen und baut über `mung.build` mit `slack` wieder auf.
- [ ] **Step 4: Tests grün.**
- [ ] **Step 5: `cli.py check` gegen die echte Disc:** alle `MANIACS/TRACK/*.GT` lesen → schreiben → vergleichen. Erwartet: `GT ok N/N`. Abweichungen beheben, bis alle gleich sind.
- [ ] **Step 6: Commit** – „mmtrack: byte-identical .GT read/write“.

### Task 3: Mod-Paket packen (deterministisch) und im Spiel nachweisen

**Files:**
- Create: `tools/mmtrack/pack.py`
- Modify: `tools/mmtrack/cli.py` (Befehl `pack`)
- Test: `tools/mmtrack/tests/test_pack.py`
- Modify: `NOTES.md`

**Interfaces:**
- Consumes: Task 1 `disc.list_files`, `disc.image_sha256`; Task 2 `gt.read/write`.
- Produces: `pack.pack(gt_bytes: bytes, original: DiscFile, disc_sha256: str, out_root: str, mod_id: str, version: str, name: str) -> str` (Pfad des Paketordners `out_root/<mod_id>/<version>/` mit `manifest.toml` + `assets/<datei>`); `pack.PackError`. CLI: `python3 -m tools.mmtrack pack <cue> <TRACKNAME> <gt-datei> --out <dir> --id <id>`.

- [ ] **Step 1: Tests:**
  - `test_pack_deterministic`: zweimal packen in zwei Ordner → alle Dateien bytegleich (Manifest ohne Zeitstempel).
  - `test_pack_too_large`: `len(gt_bytes) > original.size` → `PackError` mit „größer als das Original (X > Y Bytes)“.
  - `test_pack_pads_to_original`: kleinere Datei wird mit Nullen auf `original.size` aufgefüllt; Manifest-`[[overlay]]` hat `offset == original.lba * 2048`, `sha256` der Asset-Datei, `expected_sha256` des Originalbereichs.
  - `test_pack_wrong_disc`: Aufruf über CLI mit falschem Disc-SHA → Exit 2.
- [ ] **Step 2: Tests ausführen, schlagen fehl.**
- [ ] **Step 3: `pack.py` implementieren.** Manifest-Format strikt nach psxrecomp `docs/MOD_PACKAGES.md` (Feature-Manifest, `[[target]] game_id = "SLES-01921"`, `disc_sha256`, ein `[[feature]]` `default_enabled = false`, `[[overlay]]`). Vorher im Doc klären, ob ein file-backed Overlay `target = "disc_user"` erlaubt (Offset `lba*2048`); falls nur `disc_raw`: Sektor-Header/EDC je Sektor korrekt erzeugen oder das Framework-Verhalten dokumentieren und den Nutzer fragen. TOML deterministisch selbst schreiben (keine Abhängigkeit).
- [ ] **Step 4: Tests grün.**
- [ ] **Step 5: Nachweis im Spiel:** Mice-N-Easy-Strecke mit einer sichtbaren Änderung (Vertex-Farbe aller nicht texturierten Polygone auf Rot) packen, nach `build-release/mods/installed/` legen, Feature in `mods/state.toml` einschalten (Original vorher sichern), Rennen starten, `present_shot` zeigt die Änderung. Danach `state.toml` zurücksetzen.
- [ ] **Step 6: Netplay-Nachweis:** zwei lokale Peers (`--net-slot 0/1`), beide mit demselben Paket → Sitzung startet, Rennen ohne Desync (netplay_status). Ein Peer ohne Mod → Verhalten festhalten (erwartet: Inhalt verhandelt/abgewiesen). Ergebnis in NOTES.md.
- [ ] **Step 7: Commit** – „mmtrack: deterministic mod packing (disc overlay)“.

### Task 4: Ideallinie und Startplätze belegen

**Files:**
- Modify: `tools/mmtrack/gt.py` (benannte Felder für Chunk 9, sobald belegt), `tools/mmtrack/tests/test_gt.py`, `NOTES.md`

**Interfaces:**
- Produces: `gt.RacingNode` (x, y, z, index, distance + belegte Felder für die heute unbenannten `a`, `b`, `w1`, `w2`), `gt.Track.racing_line() -> list[RacingNode]`, `gt.Track.set_racing_line(nodes)`; Startplätze: Ort und Struktur (Chunk, Overlay oder EXE) als Ergebnis dokumentiert.

- [ ] **Step 1: Änderungstest Ideallinie:** Knoten eines Kurvenabschnitts per Mod um 200 Einheiten seitlich verschieben; KI-Fahrer im Rennen beobachten (Positionen der Fahrer per `read_ram` aus der Fahrerstruktur, Screenshots). Erwartet: KI folgt der verschobenen Linie. Ebenso: was passiert mit Rundenzählung und Positionsanzeige (`distance`)?
- [ ] **Step 2: Unbenannte Felder (`a`, `b`, `w1`, `w2`) einzeln ändern und Wirkung beobachten;** Lesezugriffe im Spielcode suchen (Funktionen, die Chunk-9-Daten lesen). Nur Belegtes benennen.
- [ ] **Step 3: Startplätze finden:** Fahrerpositionen beim Countdown per `read_ram` lesen, in `.GT`/`.TT`/GAME.BIN/PRERACE.BIN/EXE nach diesen Koordinaten suchen; mit Änderungstest bestätigen.
- [ ] **Step 4: Test** `test_racing_line_roundtrip`: `set_racing_line(racing_line())` lässt die Datei bytegleich; geänderte Koordinate landet am erwarteten Offset.
- [ ] **Step 5: Commit** – „mmtrack: racing line fields (evidence in NOTES)“.

### Task 5: Oberflächen-Bits belegen

**Files:**
- Modify: `tools/mmtrack/gt.py` (Konstanten für belegte Oberflächentypen), `tools/mmtrack/tests/test_gt.py`, `NOTES.md`

**Interfaces:**
- Produces: `gt.SURFACE` (dict Wert → Bedeutung, nur belegte Einträge), `Poly.surface_group` (bits 14–15 × 64 + bits 6–11, wie `mm_model.track_collision`).

- [ ] **Step 1: Inventar:** je Strecke, welche Gruppen vorkommen und auf welchen Flächen (Overhead-Bild je Gruppe mit `mm_model.py track`, lokal).
- [ ] **Step 2: Lesezugriffe im Spielcode** auf das Flag-Halbwort finden (Kollisions-/Physikfunktionen); Bitmasken notieren.
- [ ] **Step 3: Änderungstests per Mod:** Fahrbahn-Gruppe auf Wand-Gruppe setzen, Rand auf Boden usw.; Wirkung (Grip, Abprallen, Geräusch, Ausscheiden) beobachten. Nur Bestätigtes in `SURFACE`.
- [ ] **Step 4: Test** `test_surface_group`: Gruppe aus bekannten Flag-Werten korrekt berechnet, Setzen ändert nur die betreffenden Bits.
- [ ] **Step 5: Commit** – „mmtrack: surface flag meanings (evidence in NOTES)“.

### Task 6: Räumlichen Index entschlüsseln und neu bauen

**Files:**
- Create: `tools/mmtrack/spatial.py`
- Test: `tools/mmtrack/tests/test_spatial.py`
- Modify: `tools/mmtrack/gt.py` (Index-Segmente als `SpatialIndex` statt `RawBytes`), `NOTES.md`

**Interfaces:**
- Consumes: Task 2 `Geometry`.
- Produces: `spatial.decode(geo: Geometry) -> SpatialIndex`, `spatial.build(geo: Geometry) -> bytes` (Index aus den Polygonlisten neu berechnet), `SpatialIndex.encode() -> bytes`.

- [ ] **Step 1: Struktur aus dem Spielcode ablesen:** die Funktion, die zu einer Position die Polygonliste sucht (Aufrufer der Kollision), im generierten C oder per Disassembly; Zellgröße, Ursprung, Zeiger-/Offset-Format.
- [ ] **Step 2: Test** `test_decode_encode_identity` (synthetisch nach belegter Struktur) und auf echter Disc: `encode(decode(geo)) == original` für alle `.GT` (lokal).
- [ ] **Step 3: Test** `test_build_matches_original`: `spatial.build(geo) == original_index` für alle `.GT` (lokal). Wo der Original-Build abweicht (Sortierung, Rundung), Regel ermitteln, bis gleich – oder Abweichung belegen und als funktional gleichwertig per Spieltest nachweisen (Rennen auf allen Strecken mit neu gebautem Index ohne Durchfallen).
- [ ] **Step 4: Implementieren bis grün.**
- [ ] **Step 5: Commit** – „mmtrack: spatial index decode/build“.

### Task 7: `.TT`, restliche Chunks, Abschluss

**Files:**
- Modify: `NOTES.md`, `tools/README.md` (Abschnitt `mmtrack`), ggf. `tools/mmtrack/gt.py`

- [ ] **Step 1: `.TT`-Dateien und unbekannte Chunks inventarisieren** (Typen, Größen, welche Strecke) und Lesezugriffe im Spielcode suchen; Bedeutung, soweit belegbar, mit Änderungstest.
- [ ] **Step 2: `tools/README.md`** um `mmtrack` ergänzen (`check`, `pack`, Mod-Ordner nach `mods/installed/`, Hinweis Eigengebrauch/Netplay: jeder baut selbst).
- [ ] **Step 3: Alle Tests** `python3 -m unittest discover -s tools/mmtrack/tests -v` grün; `python3 -m tools.mmtrack check <cue>` → `GT ok N/N`.
- [ ] **Step 4: NOTES.md:** Status, belegte Felder, offene Fragen; Vorschlag für Plan Teil 2 (Abwandeln + Blender).
- [ ] **Step 5: Commit** – „mmtrack: part 1 complete (evidence, README)“. Statusbericht an den Nutzer, auf OK warten.
