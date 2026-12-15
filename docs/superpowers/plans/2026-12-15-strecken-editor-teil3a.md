# Strecken-Editor Teil 3a (größere Streckendateien) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eine `.GT` darf größer als das Original werden, bis zu einer im Spiel belegten
Grenze. Sie wird als Mod gespielt, offline, im Vs bis 8 Spieler und im Netplay.

**Architecture:**
- Ein Speichertest belegt zuerst, wie groß eine `.GT` werden darf.
- Das Mod-Paket bringt die vergrößerte Strecke als geprüfte, versteckte Ressource mit
  (`[[resource]]` mit `default`, `size`, `sha256`, `hidden`).
- Das fest ins Spiel gelinkte Plugin `mods/plugins/mmr_tracks.c` liest die Ressource beim
  Aktivieren und ruft `psx_mod_replace_disc_file` auf. Das Framework hängt die Sektoren
  hinter das Disc-Ende und passt den Verzeichniseintrag an.
- `mmtrack pack` wählt den Weg:
  - bis Originalgröße: wie bisher `[[overlay]]`;
  - bis zur Grenze: Plugin-Paket;
  - darüber: Fehler.

**Tech Stack:**
- Python 3 (`tools/mmtrack`, nur Standardbibliothek, unittest).
- C für das Plugin, C++ für Framework-Tests (`psxrecomp/runtime`).
- Debug-Server und Hilfsskripte aus `.superpowers/sdd/2026-12-14-strecken-editor-teil2/tools/`:
  `dbg.py` (Umgebungsvariable `DBGPORT`), `nav.py`, `run5.sh`, `stopgame.sh`,
  `findplayer.py`, `drive.py`, `gdis.py`/`mdis.py`, dazu `exe.bin`/`game.bin`.

**Spec:** `docs/superpowers/specs/2026-12-15-strecken-editor-teil3-groessere-dateien-design.md`

## Global Constraints

- Nie Spieldaten, Disc-Images, vergrößerte `.GT` oder Auszüge committen. Testdateien und
  Pakete liegen in Scratch bzw. `build-release/mods/installed/`. Tests sind synthetisch.
- Nur PAL SLES-01921.
- **Halt-Regel:** Erlaubt die Grenze im gemessenen Modus weniger als **32 KB über der
  Originalgröße**, gilt:
  - sofort Statusbericht an den Nutzer und anhalten;
  - keine weiteren Tasks;
  - der Nutzer entscheidet über Plan B, 8 MB oder trotzdem weiter.
- **Framework** (`psxrecomp/`, Submodul-Branch `micro-maniacs`):
  - Erlaubt sind die Ressourcen-Erweiterung sowie allgemeine Korrekturen, die sich beim
    Bauen als nötig zeigen (Nutzer, 2026-12-15). Beispiel: Plugin-Aktivierung im Netplay.
  - Nie spielspezifisch.
  - Regeln aus `psxrecomp/CLAUDE.md`: keine Stubs, kein `fprintf`/Logging, Tests.
  - Jede Framework-Korrektur kommt in NOTES.md und in den Statusbericht.
- `psx_mod_set_main_ram_8mb` wird nicht eingebaut, nur notiert.
- Editor (`trackdir`, `build`, Blender-Add-on) bleibt unverändert. Nur `pack` lernt größere
  Dateien.
- Strecken bis Originalgröße: Weg und Paketinhalt bleiben exakt wie bisher. Die
  bestehenden Tests in `test_pack.py` bleiben grün.
- Plugin-IDs: `mmr.track.<name in Kleinbuchstaben>`, eine je `.GT`. Ressourcen-ID `gt`.
- Netplay-Grundsatz: Die Strecke ist Spiellogik.
  - Das Plugin hat keine `netplay`-Klasse; der Host-Plan gilt für alle
    (`content_negotiation = true`).
  - Pakete werden deterministisch gebaut: gleiche Eingabe → bytegleiche Dateien.
- Ungünstigster Fall für die Grenze: Vs mit 8 Spielern (zwei Multitaps).
- Nicht raten: Unbelegtes kommt nach NOTES.md „Offene Fragen“. Notizen und Berichte auf
  Deutsch.
- Commits:
  - enden mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`;
  - vorher `git status` und `.gitignore` prüfen;
  - Push erst nach OK;
  - nach dem Plan Statusbericht und auf OK warten.
- Spiel-Build: `psxrecomp_cli.py rebuild` wie in NOTES.md, nicht nur `cmake --build`.

## Review Focus

- **Strecke genau Originalgröße bzw. 1 Byte darüber.** Erwartung: bisheriger Overlay-Weg,
  bytegleich zu vorher, bzw. Plugin-Paket. Test in Task 4.
- **Strecke genau an der Grenze bzw. 1 Byte darüber.** Erwartung: angenommen, bzw.
  deutsche Meldung mit Überschuss, Grenze und Original, kein Paket auf der Platte.
  Test in Task 4.
- **Asset im Paket nachträglich verändert** (Größe oder SHA passt nicht). Erwartung: Der
  Start wird mit Meldung abgelehnt; die Originalstrecke wird nicht still geladen.
  Test in Task 3.
- **Overlay-Mod und Plugin-Mod für dieselbe Strecke gleichzeitig an.** Erwartung: Das
  Plugin gewinnt, gleich auf allen Peers. Prüfung in Task 6.
- **Netplay-Peer ohne das Plugin-Paket bzw. mit anderem Paket.** Erwartung: Start
  verweigert („content differs“), kein Desync. Prüfung in Task 6.

---

### Task 1: Speichertest Einzelspieler

Forschung, kein TDD. Ergebnis ist ein Abschnitt in NOTES.md.

**Files:**
- Modify: `NOTES.md` (neuer Abschnitt „Strecken-Editor Teil 3a: Speichergrenze“)

**Interfaces:**
- Produces: Grenzwert bzw. Regel für den Einzelspieler; daraus ergibt sich Task 2.

- [ ] **Step 1: Lade-Weg statisch lesen**
  - Quelle: `game.bin`/`exe.bin` mit `gdis.py`/`mdis.py`.
  - Ausgangspunkte: `0x80028D90` → `0x8002BF70(pfad, 0, 0x8006512C, modus)`, Modus 3
    gestreamt, Handler `0x8006512C`.
  - Zu klären und mit Adressen festzuhalten:
    - Zieladresse bzw. Puffer, und woher dessen Größe kommt (fest, aus Heap-Allokation,
      aus der Dateigröße);
    - ob die ganze Datei gelesen wird;
    - was nach dem Laden mit Chunk 0/13 passiert (laut NOTES umgebaut) und ob der
      Ladepuffer danach frei wird;
    - was im RAM hinter dem Puffer liegt.
- [ ] **Step 2: Im Spiel messen**
  - Einzelrennen auf RATMAZE1 und auf der größten `.GT` (laut Disc-Inventar bis 1894 KB).
  - Per `read_ram` messen: Puffer bzw. Heap-Zeiger, freier Bereich bis zur nächsten
    belegten Struktur bzw. bis Heap-Ende.
  - Erwartet: zwei Messreihen mit Adressen, die die statische Lesart aus Step 1 bestätigen
    oder widerlegen.
- [ ] **Step 3: Grenze formulieren und eintragen**
  - In NOTES.md:
    - Grenze in Bytes je Strecke oder allgemeine Regel, mit Beleg;
    - was über der Grenze passieren würde;
    - ob 8 MB etwas brächten (nur Notiz).
  - Halt-Regel (Global Constraints) anwenden.
  - Commit: „notes: track size limit, single player“.

### Task 2: Speichertest Vs bis 8 Spieler und Netplay

**Files:**
- Modify: `NOTES.md` (derselbe Abschnitt)

**Interfaces:**
- Consumes: Lesart und Messpunkte aus Task 1.
- Produces: die endgültige Grenze, die Task 4 in `limits.py` überträgt.

- [ ] **Step 1: Vs mit 8 Spielern** (zwei Multitaps, Aufbau laut NOTES.md Phase 5) auf
  denselben Strecken messen, mit denselben Messpunkten wie Task 1.
  - Zeigt Task 1, dass der Puffer nicht von der Spielerzahl abhängt, reicht ein
    Kontrolllauf je Strecke.
- [ ] **Step 2: Netplay mit 2 Peers**
  - Aufbau: `--net-slot 0/1 --net-bind 127.0.0.1:7777/7778 --net-session-id 4242`, zweiter
    Peer aus symlinkter Kopie des Spielordners.
  - Ein Kontrolllauf mit denselben Messpunkten.
- [ ] **Step 3: Endgültige Grenze eintragen**
  - Das Minimum über alle Modi, als Regel oder Tabelle.
  - Halt-Regel anwenden.
  - Commit: „notes: track size limit, all modes“.

### Task 3: Framework – mitgelieferte geprüfte Ressource

Laut Code wird ein `default` mit `size`/`sha256` bei `format = "file"` womöglich schon
geladen: Der Parser in `mod_packages.cpp` um Zeile 2050–2085 verbietet es nicht, und
`effective_resource_path`/`load_resource` lesen den Default. Die Doku
(`docs/MOD_PACKAGES.md`, „Owner-selected resources“) verbietet es dagegen.

**Files (Submodul `psxrecomp`, Branch `micro-maniacs`):**
- Test: `psxrecomp/runtime/tests/test_mod_packages.cpp`
- Modify bei Bedarf: `psxrecomp/runtime/src/mod_packages.cpp`
- Modify: `psxrecomp/docs/MOD_PACKAGES.md`

**Interfaces:**
- Produces, Manifest-Form für Task 4:

```toml
format_version = 11
[[resource]]
feature = "circuit-<track>"
id = "gt"
label = "Strecke"
format = "file"
size = <bytes>
sha256 = "<hex>"
default = "assets/<TRACK>.GT"
hidden = true
required = true
```

  - Im aufgelösten Plan hat die Ressource `bytes` gesetzt: `psx_mod_current_resource_bytes`
    liefert sie, und `netplay_resources_verified` akzeptiert sie.

- [ ] **Step 1: Failing test** in `test_mod_packages.cpp`, nach dem Block „A
  package-relative default supplies a required folder“. Paket `shipped-media.mod` mit
  obigem Manifest und einer 5000-Byte-Datei `assets/A.GT`. Prüfungen:
  - `scan` ok, `resolve("SLUS-TEST").ok`;
  - im Plan genau eine Ressource `shipped-media.mod`/`gt` mit `bytes->size() == 5000` und
    `sha256` wie im Manifest;
  - Datei auf der Platte danach um 1 Byte geändert, gleiche Größe: `resolve(...).ok == false`,
    der Fehlertext nennt `gt`;
  - Datei entfernt: `resolve(...).ok == false` („required resource not selected“).
- [ ] **Step 2: Test bauen und laufen lassen**
  - Bauen: `cmake -S psxrecomp/runtime -B <scratch>/fwtest -G Ninja -DBUILD_TESTING=ON`
    (bei Konfigurationsfehler die Top-Level-`psxrecomp`-Quelle nehmen und als Ruling
    vermerken), dann `ninja -C <scratch>/fwtest mod_packages_test && <scratch>/fwtest/mod_packages_test`.
  - Erwartet: FAIL, oder PASS ohne Codeänderung.
  - **Ist er sofort grün:** Ruling „Framework kann es schon, nur Doku + Test“ und weiter
    mit Step 4. Der Test ist dann trotzdem der Beleg; zur Kontrolle den Default-Zweig in
    `effective_resource_path` kurz entfernen und das Rot sehen.
- [ ] **Step 3: Minimal ändern**, bis der Test grün ist. Allgemein bleiben, keine
  Sonderfälle für ein Spiel.
- [ ] **Step 4: Doku anpassen und alles prüfen**
  - Doku in `MOD_PACKAGES.md` ändern:
    - `default` darf bei `format = "file"` mit `size`/`sha256` stehen, für ein Paket, das
      seine geprüfte Datei mitbringt;
    - zusammen mit `hidden` erscheint keine Auswahl im Launcher.
  - Prüfen: `mod_packages_test` grün, `mod_runtime_test` unverändert grün (vorher und
    nachher laufen lassen).
- [ ] **Step 5: Commit**
  - Im Submodul: „mods: package-shipped verified resources (default with size/sha256)“.
  - Im Hauptrepo den Submodul-Zeiger mitcommitten.

### Task 4: `pack` für größere Strecken

**Files:**
- Create: `tools/mmtrack/limits.py`
- Modify: `tools/mmtrack/pack.py`, `tools/mmtrack/cli.py` (nur Meldungstext, falls nötig)
- Test: `tools/mmtrack/tests/test_pack.py`

**Interfaces:**
- Consumes: Grenze aus Task 2, Manifest-Form aus Task 3.
- Produces:
  - `limits.max_size(original: DiscFile) -> int`: höchste erlaubte Größe in Bytes, immer
    `>= original.size`.
  - `pack.pack(gt_bytes, original, original_bytes, disc_sha256, out_root, mod_id, version,
    name, limit=None)`: `limit=None` nimmt `limits.max_size(original)`.
  - Plugin-ID-Funktion `pack.plugin_id(track: str) -> str` → `"mmr.track." + track.lower()`.

- [ ] **Step 1: Failing tests** in `test_pack.py`; Testgrenze `LIMIT = FILE.size + 8192`.
  - `test_pack_exact_original_keeps_overlay`: `len == FILE.size`. Das Manifest hat
    `overlay`, kein `plugin`/`resource`, Dateien bytegleich zum bisherigen Weg.
  - `test_pack_larger_uses_plugin`: `FILE.size + 1` Bytes (gültige `.GT`, mit Füllbytes
    am Ende). Prüfungen:
    - `format_version == 11`;
    - `plugin[0] == {"feature": "circuit-a", "id": "mmr.track.a"}`;
    - `resource[0]`: `id "gt"`, `format "file"`, `size` und `sha256` der Asset-Datei,
      `default == "assets/A.GT"`, `hidden` und `required` true;
    - kein `overlay`;
    - Asset ungepolstert, bytegleich zur Eingabe.
  - `test_pack_at_limit_ok` / `test_pack_over_limit`:
    - `LIMIT` Bytes → ok;
    - `LIMIT + 1` → `PackError` mit „zu groß“, dem Überschuss `1 Bytes`, Grenze und
      Original im Text;
    - `out_root` bleibt leer.
  - `test_pack_larger_deterministic`: zweimal packen → bytegleiche Dateien.
  - `test_pack_too_large` aus Teil 1 auf die neue Meldung umstellen (über `LIMIT`).
- [ ] **Step 2: Tests laufen lassen**
  - `python3 -m unittest discover -s tools/mmtrack/tests -t tools`
  - Erwartet: die neuen Tests FAIL.
- [ ] **Step 3: Implementieren**
  - `limits.py` mit der Regel bzw. Tabelle aus Task 2, als Kommentar mit Verweis auf den
    NOTES-Abschnitt.
  - `pack.py`:
    - zweiter Manifest-Zweig;
    - Prüfung der Grenze vor jedem Schreiben;
    - Docstring oben anpassen (größere Strecken über das Plugin).
- [ ] **Step 4: Tests grün**
  - Gleicher Befehl. Erwartet: alle mmtrack-Tests OK (vorher 97 plus die neuen).
- [ ] **Step 5: Commit**: „mmtrack: pack larger circuits as plugin packages“.

### Task 5: Plugin und Beleg im Einzelspieler

**Files:**
- Create: `mods/plugins/mmr_tracks.c`
- Modify: `CMakeLists.txt` (bei `target_sources(psx-runtime PRIVATE …)`, Kommentar ergänzen)

**Interfaces:**
- Consumes:
  - `pack.plugin_id`, Ressourcen-ID `gt`;
  - `psx_mod_current_resource_bytes`, `psx_mod_replace_disc_file`, `psx_mod_counter_add`
    (`runtime/include/mod_plugins.h`).
- Produces: registrierte Aktivierungs-Plugins `mmr.track.<name>` für alle 41 `.GT` der Disc.

- [ ] **Step 1: Plugin schreiben**
  - Namensliste: die 41 `.GT`-Namen, einmal per `disc.list_files` von der Disc gelesen,
    als Tabelle in C. Es sind nur Dateinamen.
  - Je Name eine Aktivierungsfunktion, per Makro erzeugt, denn der Callback hat keinen
    Parameter. Sie:
    - holt `gt` mit `psx_mod_current_resource_bytes`;
    - ruft `psx_mod_replace_disc_file("MANIACS/TRACK/<NAME>.GT", bytes, size, &lba)` auf;
    - zählt einen Fehlschlag mit `psx_mod_counter_add("mmr_tracks.replace_failed", 1)`.
  - Kopfkommentar wie `mmr_cheats.c`: Zweck, Determinismus, warum keine Netplay-Klasse.
  - Ob der Pfad mit `;1` geschrieben werden muss: in `find_effective_file`
    (`mod_runtime.cpp` ~3182) nachsehen und so schreiben, wie es dort passt.
- [ ] **Step 2: Bauen**
  - `psxrecomp_cli.py rebuild` laut NOTES.
  - Erwartet: Build ok, Spiel startet ohne Mods wie vorher bis zum Hauptmenü.
- [ ] **Step 3: Testpaket**
  - RATMAZE1 knapp unter der Grenze: Original plus Füllbytes mit eindeutigem Marker in den
    letzten 64 Bytes.
  - Packen mit `python3 -m tools.mmtrack pack <cue> RATMAZE1 <datei> --out
    build-release/mods/installed --id test.big-ratmaze1`, im Launcher bzw. `mods/state.toml`
    einschalten.
- [ ] **Step 4: Einzelrennen Mice N Easy**
  - Strecke lädt und fährt sich normal (`present_shot`, Fahrt mit `drive.py`).
  - Marker per `read_ram` dort im RAM, wo Task 1 die Datei erwartet (falls die Datei
    ganz gelesen wird).
  - Zähler `mmr_tracks.replace_failed` ist 0.
  - Gegenprobe: dasselbe Paket mit einem Original-großen Asset über den alten Weg fährt
    unverändert.
- [ ] **Step 5: Commit**
  - „mods: mmr_tracks plugin for larger circuits“, mit Belegen in NOTES.md.
  - `mods/state.toml` vorher auf `format_version = 2` zurücksetzen.

### Task 6: Beleg Vs mit 8 Spielern und Netplay

**Files:**
- Modify: `NOTES.md`

- [ ] **Step 1: Vs mit 8 Spielern** auf derselben Strecke mit dem Paket aus Task 5.
  - Rennen startet und läuft eine Runde.
  - Marker im RAM, kein Absturz.
- [ ] **Step 2: Netplay mit 2 Peers**, jeder mit eigenem, getrennt gebautem Paket.
  - Pakete bytegleich.
  - Desync 0 über eine Runde.
  - Gibt es keine Plugin-Aktivierung im Netplay: allgemeine Framework-Korrektur nach
    Global Constraints, mit Test RED→GREEN im Submodul, Ruling und NOTES-Eintrag.
- [ ] **Step 3: Review-Focus-Fälle**
  - Peer ohne Paket bzw. mit anderem Paket → Start verweigert, Meldung notieren.
  - Overlay-Mod (Originalgröße) und Plugin-Mod für RATMAZE1 gleichzeitig an → das Plugin
    gewinnt (Marker im RAM).
  - Datei über der Grenze → `pack` lehnt ab (Meldung notieren).
- [ ] **Step 4: Aufräumen und Commit**
  - `mods/state.toml` zurücksetzen, Testpakete entfernen.
  - Belege in NOTES.md.
  - Commit: „mmtrack: in-game evidence for larger circuits“.

### Task 7: Abschluss

**Files:**
- Modify: `docs/strecken-editor.md` („Grenzen“ und Abschnitt zu größeren Strecken),
  `tools/README.md`, `NOTES.md` (Stand, Offene Fragen, Sitzungslog)

- [ ] **Step 1: Anleitung**
  - Grenze nennen.
  - Ein Spiel-Build mit dem Plugin ist nötig; im Netplay braucht ihn jeder.
  - Overlay- und Plugin-Mod für dieselbe Strecke: das Plugin gewinnt.
- [ ] **Step 2: NOTES.md**
  - Stand eintragen.
  - 8-MB-Notiz.
  - Offene Fragen für den nächsten Teil, etwa Heap-Bedarf umgebauter Chunks bei neuer
    Geometrie.
- [ ] **Step 3: Prüfen**
  - Alle mmtrack-Tests und Blender-`test_convert` grün.
  - `git status` sauber bis auf gewollte Änderungen.
  - Commit: „mmtrack: part 3a complete (guide, notes)“.
