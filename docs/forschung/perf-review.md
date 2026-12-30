# Perf-Review Strecken-Editor und Spiel-Laufzeit (2026-12-22)

Hinweis Worktree: Das Submodul `psxrecomp` ist dort nicht ausgecheckt. Für Tests und CLI
`PYTHONPATH=<Projekt>/psxrecomp/tools` setzen, für den Blender-Smoke-Test
zusätzlich `blender … --python-use-system-env`.

---

## Teil A – Strecken-Editor

### A.1 Gefundene und behobene Fehler (alle zuerst mit fehlschlagendem Test)

Der Review lief über tools/mmtrack und tools/blender. Den Determinismus habe ich so geprüft:
- gleicher sha256 mit `PYTHONHASHSEED` 0, 1, 2 und 99;
- Export → Build aller 41 Strecken bytegleich (41/41), vorher und nachher;
- 300 000 Zufallspolygone durch `blocks.decompose` ohne Befund.

| # | Fehler (vorher) | Test | Fix |
|---|---|---|---|
| 1 | `floors`: `z: -450.9` wurde still zu -450, `"-450"` und `true` wurden angenommen (Doku: „nur ganze Zahlen“). `floors: null`/`5` und `Infinity` → Traceback (auch bei `mmtrack line`). | `test_build_floor_z_must_be_whole_number`, `test_build_floors_not_a_list_or_infinite` | `objects.set_floors`: verlangt eine Liste; section/index/z müssen echte `int` sein (kein bool). |
| 2 | Ecke mit `Infinity` → `OverflowError` statt Build-Fehler | `test_build_infinite_vertex_is_build_error` | `trackdir._ints` fängt `OverflowError`. |
| 3 | `track.json` = `[]` → AttributeError | `test_track_json_not_an_object` | `read_json` verlangt ein Objekt. |
| 4 | `lists`/`polys`/Polygon/`v`/`uv`/`rgb` mit falschem JSON-Typ → TypeError/AttributeError | `test_build_malformed_list_structure` (7 Fälle) | Typprüfungen in `_apply_polys` |
| 5 | `textures`: kaputtes `rect` (2 Werte, Zahl, Strings), `file` als Zahl, Eintrag als Liste oder Name `0000_0000_0000` → Traceback. Der Name `8_2020` wurde als zweiter Name derselben Textur angenommen. | `test_build_malformed_texture_entries` (8 Fälle), `test_build_textures_not_a_mapping` | `trackdir._check_textures` läuft vor dem Build: Name `tttt_cccc`, file ist ein String, rect hat 4 ganze Zahlen, Breite und Höhe ≥ 1. Schützt auch `decor`. |
| 6 | `pack`: Ein Mod-Name mit Steuerzeichen (`\n`, `\t`, `\x7f`) ergab ein ungültiges `manifest.toml`. | `test_manifest_name_with_control_characters_is_valid_toml` | `pack._q` escapt sie als `\uXXXX` (toml11 im Framework kann das lesen). |
| 7 | Eine PNG mit Höhe 0 und Breite 2^32-1 bestand die Größenprüfung und legte eine Zeile von 17 GB an (MemoryError). | `test_png_rejects_zero_size` | `png._decode` lehnt 0 und Werte über 2^31-1 ab. |

Nicht behoben, weil nur Vermutung (nicht reproduziert): `start.apply` rundet `h*cos(r)`. Die libm
verschiedener Plattformen könnte in der letzten Stelle abweichen und genau an einer ,5-Grenze einen
anderen Wert liefern. Das ist sehr unwahrscheinlich und betrifft nur verschobene Startplätze.

### A.2 Geschwindigkeit

Engstellen laut cProfile (schwerer Ordner):
- `vram.coverage`: Texel-Abdeckung je Textur, 5 Punkt-in-Dreieck-Tests je Texel, auch für die riesigen UV-Dreiecke der Bilder;
- `images._median_cut` und `_nearest`.

Änderungen (reines Python, nur Standardbibliothek):
- **`_median_cut`:** Spannweite und Gewicht je Box werden zwischengespeichert statt in jeder Runde neu berechnet. Die Auswahlregel bleibt gleich: Bei Gleichstand gewinnt die erste Box.
- **Nächste Farbe:**
  - je Palette drei Tabellen „quadrierter Abstand je Kanalwert“;
  - der Abstand aller Einträge kommt per `map(add, …)`;
  - die Auswahl `d.index(min(d))` nimmt den kleinsten Abstand und darunter den kleinsten Index, wie vorher der Schlüssel `(Abstand, i)`.
- **`vram.coverage`:** exakte Ganzzahl-Form desselben Tests.
  - Die Kantenfunktionen sind linear. Darum bilden die Ecken bzw. (verdoppelt) die Mittelpunkte, die einen Test bestehen, je Texelzeile Bereiche; die Zeile ist deren Vereinigung.
  - Gleiche Dreiecke zählen einmal.
- **Neue Tests** vergleichen beides mit den einfachen Referenzformen: zufällige, flache, dünne und entartete Dreiecke sowie alle 15-Bit-Farben mit Duplikaten.

Zeiten (Ryzen 7 7800X3D, Python 3.14, `python3 -m tools.mmtrack build`, Wanduhr):

| Fall | vorher | nachher |
|---|---|---|
| RATMAZE1-Export unverändert | 0,94 s | 0,55 s |
| Teil-11-Ordner (gen.py t11) | 3,42 s | 1,05 s |
| Teil-12-Ordner (gen.py blocks) | 3,21 s | 1,09 s |
| schwer: 6 Bilder (2× verrauschtes Foto 256 Farben, Blöcke, Blöcke gerastert, 512×384 verkleinert, klein), 60 Deko-Flächen, 18 Hindernisse in 6 Stilen | 19,93 s | 1,99 s |
| `pack` desselben schweren Ordners | 20,18 s | ca. 2 s |
| nur `quantize`, verrauschtes 256×256 mit 256 Farben | 7,11 s | 0,50 s |
| dasselbe gerastert | 7,21 s | 0,58 s |
| `quantize_blocks` gerastert | 1,31 s | 0,37 s |
| Testsuite mmtrack | 11,0 s | 3,2 s |

Die restlichen 2 s im schweren Build verteilen sich: Farbzuordnung beim Rastern 0,5 s,
Abdeckung 0,5 s, sha256 der Disc 0,2 s, PNG-Dekodierung 0,15 s. Einen einzelnen großen Posten gibt es
nicht mehr.

### A.3 Bytegleichheit (Beleg)

Die Referenzen habe ich vor jeder Änderung gebaut. Skripte und Ordner liegen unter
`<Testordner>/`: `plain`, `t11`, `blk` und `heavy` (aus `tools/heavy.py`),
die Referenzen in `ref/`, die sha256 in `ref.sha`. Nach jedem Schritt habe ich mit `cmp` verglichen:

| Ausgabe | sha256 (Anfang) | nach Commit 1 | nach Commit 2/3 |
|---|---|---|---|
| plain.GT | faf84374… | gleich | gleich |
| t11.GT | 6b5d2002… | gleich | gleich |
| blk.GT | ca4b0707… | gleich | gleich |
| heavy.GT | 62efee29… | gleich | gleich |
| pack heavy: manifest.toml / RATMAZE1.GT | ac3e9018… / 62efee29… | – | gleich |
| `mmtrack line` auf heavy → track.json | 4b96523b… | – | gleich |

Zusätzlich habe ich gegen die alte `images.py`/`vram.py` (Kopien aus `HEAD`) gefuzzt, alles identisch:
- **Bilder:** 4 × 60 Zufallsbilder (Rauschen, wenige Farben, Verlauf, Grau), 1–140 px groß, mit 1/3/15/255 Farben, mit und ohne Raster, Blöcke 7/16/64, Rand 0/3/8; dazu `shrink` bis 600×300.
- **Abdeckung:** 2 × 4000 Zufalls-UV-Mengen für `coverage`.

Export → Build aller 41 Strecken: 41/41 bytegleich.

Alle Suiten sind grün: mmtrack 403 Tests OK, Blender-Unit 73 OK, `blender_smoke.py` → `SMOKE OK`.

---

## Teil B – Spiel-Laufzeit (build-release, Binary vom 15.12.)

Messaufbau:
- `SDL_VIDEODRIVER=offscreen` mit Debug-Server, Mods aus.
- `state.toml` und `peerB/state.toml` vorher gesichert und danach wiederhergestellt (sha256 geprüft); keine Mods installiert.
- Strecke: die erste über die bekannte Menüfolge (RATMAZE1), Gas gehalten.
- Profil: `perf` ist nicht installiert, darum `eu-stack`-Stichproben (500 bzw. 400 Stück) des Emulations-Threads.
- Einschränkung: Offscreen ist die GPU-Seite nicht realistisch. Die GL-Timer liefern offscreen nichts, `frame_perf` bleibt leer.

### B.1 Messwerte

**Einzelspiel, Rennen:**
- **Bildrate:** 50,00 Gastframes/s (je Frame p50 20,00 ms, p95 20,77, p99 21,11, max 21,55 ms). Bildwechsel 25/s, weil das Spiel im Rennen mit 25 Hz zeichnet (`perf`: 40 ms, keine Hänger).
- **CPU des Emulations-Threads: 4,18 ms je Gastframe** (21 % eines Kerns). GL-, Audio- und Treiber-Threads zusammen < 0,4 ms. Der Puffer ist riesig; die Bildrate hängt nicht an der CPU.
- **Wohin die Zeit geht:**
  - 87 % der Stichproben schlafen im Frame-Pacer.
  - Rund die Hälfte der CPU-Zeit liegt in `func_8005125C`, einer Gast-Warteschleife (Vermutung: PsyQ `VSync`). Die Schleife liest MMIO: 26 von 137 CPU-Proben stehen direkt in `mmio_read32` daraus.
  - Daneben Geräte-Takt (`psx_check_interrupts`, `spu_catch_up`, `cdrom/dma/timers_*`) und `dirty_ram_text_native_ok_ranges_from` → `memcmp` (ca. 7 %).
- **Interpreter:** Der Zähler bleibt im Rennen konstant, es läuft kein interpretierter Code.

**Start und Ladezeiten:**
- **Start:** vom Prozessstart bis zum bereiten Debug-Server 0,28 s. Größter Posten ist `disc_hash` mit 234 ms (sha256 der ganzen Disc bei jedem Start).
- **Boot:** läuft schon beschleunigt (167 Gastframes in 0,12 s).
- **Menü-Ladefenster:** an die Gastzeit gebunden, die Wanduhr entspricht der Gastzeit:

  | Datensektoren | Dauer |
  |---|---|
  | 1879 | 13,6 s (≈ 138 Sektoren/s ≈ 2× CD) |
  | 910 | 6,7 s |
  | 639 | 4,3 s |

- **Mit `turbo_loads`** (die Mechanik des eingebauten Mods „Fast Loading“): 3683 Sektoren bzw. 1503 Gastframes in 7,3 s Wanduhr, also **etwa 4,1×** (Kappe `fast_forward_target` 4,0). Der Lauf endete normal im Rennen.

**Netplay, 2 Peers lokal, Rollback (Standard), Rennen:**
- 50 Ticks/s, desync 0, Verzögerung automatisch von 5 auf 3.
- **CPU des Emulations-Threads: 7,9 ms je Tick** auf beiden Peers, also 3,7 ms mehr als offline.
- Schnappschuss je Tick: 3,7 MB, inkrementell, im Schnitt 0,14 ms.
- **Stichproben:**
  - 19 % der CPU in `rnet_proto_checksum` (aus `psx_netplay_rb_poll`);
  - 10 % in `crc32_update` (`netplay_core_digest_parts` → `np_emit_frame_commit`);
  - ca. 6 % Software-Rasterer (`sw_draw_shaded_textured_triangle`);
  - 53 % unter `func_8005125C`.
- **Rollback-Kosten selbst: nicht messbar.**
  - Lokal gab es 0 Episoden (`ep=+0`, `pred_depth=0`).
  - Auch mit künstlichen Aussetzern (Peer B 10× für 80 ms angehalten) kam keine Episode zustande; die Peers warteten stattdessen (`miss_need=9`, `lead_min=-1`), desync 0.
  - Im Rennen meldet das Log laufend `rb FMV media … xa=1 fmv_pend=1` (die Musik läuft als XA-Strom).
  - **Vermutung:** Solange XA läuft, behandelt das Framework das Rennen als „FMV-Medien aktiv“ und sagt keine Eingaben voraus; es wartet, statt zurückzurollen. Über ein echtes Netz mit Laufzeit über D hieße das Ruckler statt Rollback. Prüfbar mit echter Latenz (zweiter Rechner) oder `tc netem` (braucht root).
- **Grobe Abschätzung (Vermutung, nicht gemessen):** Eine Resimulation kostet je Frame etwa so viel wie die Emulation eines Frames (4–8 ms). 5 Frames zurück wären dann 20–40 ms in einem Host-Frame, bei 20 ms Budget ein sichtbarer Hänger.

Rohdaten:
- `<Testordner>/rt/`: Logs, Stichproben in `smp/` und `nsmp/`, Ladekurven `load_base.json` und `load_turbo.json`;
- Netplay-Logs: `<Testordner>/np0.log` und `<Testordner>/np1.log`.

### B.2 Vorschläge nach Nutzen (nichts davon umgesetzt)

Vorschläge für das Framework (psxrecomp/recomp-ui) brauchen eine Absprache. Alle sind generisch.

1. **Netplay: FNV-Prüfsumme des ganzen Schnappschusses je Tick vermeiden** (psxrecomp, `runtime/src/psx_netplay_rb.c` um Z. 7325, `rb_media_crc_note(… rnet_checksum(p, sz))`).
   - Befund: Solange `rb_fmv_media_active()` gilt (bei XA-Musik dauerhaft), läuft byteweises FNV-1a über 3,7 MB je gespeichertem Schnappschuss.
   - Vorschlag: die Prüfsumme erst bei Bedarf berechnen (MEDIA-KF-Probe), oder auf die vorhandene Dirty-Row-Struktur bzw. CRC32 Slicing-8 umstellen.
   - Erwarteter Gewinn: etwa 1,5 ms/Tick (19 % der Emulations-CPU im Netplay).
   - Risiko: mittel. Ein anderer Algorithmus ändert den Wire-Wert und geht nur mit neuer Protokollversion; „bei Bedarf“ ändert am Wire nichts.
2. **Netplay: Rollback bei XA-Musik prüfen** (psxrecomp, `rb_fmv_media_active` / „rewind-defer“).
   - Befund: Stimmt die Vermutung oben, ist Rollback in den Rennen dieses Spiels praktisch Lockstep.
   - Vorschlag: zuerst mit echter Latenz messen, dann generisch XA-Audio ohne MDEC/24-Bit nicht mehr als FMV werten.
   - Nutzen: Spielgefühl online, keine CPU-Ersparnis.
   - Risiko: hoch, weil der FMV-Schutz bekannte Desyncs verhindert. Nur mit Desync-Soak.
3. **Netplay: Kern-Digest je Frame billiger** (psxrecomp, `runtime/src/netplay_state_digest.c` Z. 80–107; CRC über GPU-Zustand und 1 MB VRAM bei jedem Frame-Commit).
   - Vorschlag: CRC je VRAM-Zeile zwischenspeichern und nur geänderte Zeilen neu rechnen (Dirty-Rows gibt es schon), oder Hardware-CRC32C.
   - Gewinn: etwa 0,8 ms/Tick (10 %).
   - Risiko: mittel. Das Digest-Format ändert sich, beide Peers brauchen dieselbe Version (wird ohnehin verlangt).
4. **`idle_skip` + `idle_skip_store_counters` für Micro Maniacs** (game.toml, `[runtime]`).
   - Befund: Die VSync-Warteschleife `func_8005125C` macht offline rund die Hälfte der Emulations-CPU aus. Laut `docs/config_schema.md` bleiben Gastzyklen und Geräteschreibzugriffe gleich; im Netplay ist es aus.
   - Nutzen: weniger CPU und Strom offline, schnelleres „Fast Loading“ (mehr Durchsatz unter Turbo). **Keine** höhere Bildrate, die ist schon fest.
   - Vorgehen: Vermutung ist, dass `func_8005125C` PsyQ `VSync`/`v_wait` ist. Erst prüfen (Anker-PC, Zählerspeicher), dann `idle_skip_store_counter_sites` eintragen und per `frame_fingerprint` mit und ohne vergleichen.
   - Spielseitig erlaubt, aber unsicher, darum nur Vorschlag. Risiko klein bis mittel.
5. **Netplay: `idle_skip` netplay-fähig machen** (psxrecomp, generisch).
   - Begründung: Die Entscheidung hängt nur an Gastzustand und Gerätefristen, wäre also auf allen Peers gleich. Die ausgelassenen Zählerschreibzugriffe wären überall dieselben.
   - Gewinn: bis etwa 50 % der Emulations-CPU im Netplay (Anteil `func_8005125C`), mehr Puffer für Resimulation.
   - Risiko: hoch. Der Determinismus muss per Core-Digest-Soak belegt werden.
6. **Ladezeiten: den Mod „Fast Loading“ empfehlen** (keine Code-Änderung).
   - Gemessen: 4,1× beim Laden von Menüs und Strecken. Es spart nur Wanduhr-Zeit, die Gastzeit bleibt gleich.
   - Ob er im Netplay aktiv bleibt, ist nicht geprüft (Vermutung: aus).
   - Risiko klein; eventuell in Doku oder Handbuch erwähnen.
7. **Disc-sha256 beim Start zwischenspeichern** (psxrecomp; `disc_hash` kostet beim Start 234 ms).
   - Vorschlag: Hash aus einem Cache mit dem Schlüssel (Pfad, Größe, mtime, inode).
   - Gewinn: 0,23 s je Start.
   - Risiko: klein. Bei manipuliertem mtime wäre der Cache veraltet; die Netplay-Inhaltsprüfung sollte trotzdem frisch hashen.
8. **`dirty_ram_text_native_ok_ranges_from` → memcmp** (psxrecomp).
   - Befund: ca. 7 % der Emulations-CPU offline, Vergleich von Code-Bereichen bei jedem Dispatch.
   - Vorschlag: das Ergebnis an einen Schreib-Generationszähler der Seite binden.
   - Gewinn: etwa 0,3 ms/Frame.
   - Risiko: mittel (Overlay-Korrektheit).

Nicht empfohlen: spielseitige Eingriffe in Timing oder Code. Sie wären nicht originalgetreu bzw. netplay-relevant.

### Offene Fragen
- Wie verhält sich Rollback über echte Latenz (Punkt 2), und was kostet er dann wirklich?
- Die GPU-Seite (Renderer, FSR, Smooth motion) ist offscreen nicht messbar. Im Fenster mit `frame_perf` nachmessen.
- Ist `func_8005125C` wirklich `VSync` (Punkt 4)?
