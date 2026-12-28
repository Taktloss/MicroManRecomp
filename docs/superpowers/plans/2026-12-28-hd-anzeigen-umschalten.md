# Schärfere Anzeigen und HD/Original im Spiel umschalten (Teil 26) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** F4 wechselt beim Fahren zwischen HD und Original, und alle Anzeigen im Rennen erscheinen mit „HD Textures“ neu gezeichnet und scharf.

**Architecture:** `psxrecomp` bekommt drei allgemeine Dinge: eine Taste, einen mitgelieferten Bilderordner unter dem des Spielers und eine Vergrößerung ohne Farbsäume. Das
Werkzeug `tools/anzeigen` beschreibt jedes Zeichen als Umriss, füllt damit die Felder aus `OSD.MNG` und schreibt Dateien mit den Namen, die das Spiel sucht.

**Tech Stack:** C/C++ (Laufzeit), Python ohne Zusatzpakete, vorhandene Module `mung.py`, `mmtrack/disc.py`, `png.py`, `xxh3.py`.

**Spec:** [Entwurf](../specs/2026-12-28-hd-anzeigen-umschalten-design.md)

## Befund, der den Plan trägt
Alle Anzeigen liegen unverpackt in `MANIACS/DATA/OSD.MNG` (135 168 Byte, gewöhnlicher MUNG-Behälter mit Kacheln für den Bildspeicher): zwölf Namen (Project-X, Toxin, Roach,
Dynamo, MawMaw, Beatbox, Pyra, Waldo, Mesme, Twister, Vortex, V4), „POINT WIN!“, „HURRY UP!“, „PLAY OFF!“, „GO!“, „WINNER!“, große Ziffern, Zeitziffern,
kleine Schrift, Energiepunkte und Porträts. Die Namen aller Ersatzbilder lassen sich also ausrechnen; das Einsammeln im Spiel dient nur der Gegenprobe.

## Global Constraints
- Generierten Code nie von Hand ändern. `psxrecomp` nur allgemein ändern, nichts Spielspezifisches. `recomp-ui` bleibt unberührt.
- Keine Spieldaten, Disc-Images, Dumps und keine daraus vergrößerten Bilder committen. Mitgeliefert werden nur eigene Zeichnungen.
- Umrisse von Hand beschreiben, nicht automatisch aus Spielbildern nachziehen.
- Jedes Zeichen bleibt in seinem Feld; Farben, Größe und Lage der Anzeigen bleiben.
- Bilder: Faktor 8. Ohne „HD Textures“ ist das Bild unverändert. Netplay: nur das eigene Bild, `desync 0`.
- Texte im Spiel englisch wie das Übrige der Laufzeit, Doku und Notizen deutsch.
- Vor Upload zu Google fragen. Merge und Push erst nach Freigabe.

## Review Focus
- F4 gedrückt halten: schaltet einmal, nicht mehrfach.
- F4 während noch Bilder geladen werden, beim Streckenwechsel und nach Laden eines Spielstands: Der gewählte Zustand bleibt.
- Der Spieler hat ein eigenes Bild mit demselben Namen wie ein mitgeliefertes: Seines erscheint.
- Der mitgelieferte Ordner fehlt oder enthält ein kaputtes Bild: Spiel startet, dort gilt die Vergrößerung.
- Buchstaben an Kachelgrenzen: keine Fuge, auch mit Texturfilter.

---

### Task 1: Taste zum Umschalten (`psxrecomp`)

**Files:** Modify `runtime/include/host_keymap.h`, `runtime/src/host_keymap.c`, `runtime/include/gpu_hd_textures.h`, `runtime/src/gpu_hd_textures.cpp`, `runtime/src/main.cpp`, `runtime/src/debug_server.c`, `docs/HD_TEXTURE_PACKS.md`, `docs/TCP_COMMANDS.md`. Test `runtime/tests/test_host_keymap.c`, `test_gl_hd_texture_pack.c`, `gpu_hd_texture_stubs.inc`.

**Interfaces – Produces:**
- `HOST_KEYMAP_HD_TEXTURES`, in `config.ini [KeyMap]` als `HdTextures`, Vorgabe F4.
- `void gpu_hd_textures_set_shown(int shown)`, `int gpu_hd_textures_shown(void)`: beim Start 1. Der Zustand gehört dem Programm, nicht der Sitzung, und übersteht `configure`, `reload` und Spielstände.
- Bei 0 liefert `acquire_draw` nichts, verfolgt Bilder und Dumps aber weiter; Zwischenspeicher bleiben. Threadsicher, weil der GL-Thread liest.
- `hd_textures` im Debug-Server: Feld `shown` lesen und setzen.

- [ ] **Step 1: Tests.** Tastentest: F4 trifft, Umschalt+F4 nicht, `HdTextures=F3` ersetzt F4. HD-Test: Bild wird gezeichnet → `set_shown(0)` → Original → `set_shown(1)` → sofort wieder das Bild, `gl_uploads` unverändert; nach `reload` bei 0 weiterhin Original.
- [ ] **Step 2: Rot ansehen, umsetzen.** In `main.cpp` neben `HOST_KEYMAP_SCANLINES`, mit `!key_repeat`. Einblendung 1200 ms: `HD textures on` / `HD textures off`; ohne aktives HD `HD Textures is off - turn it on under Mods` (2500 ms).
- [ ] **Step 3: Grün**, `ctest` der Laufzeit mit dem Stand vorher vergleichen (dort schlagen schon Tests fehl, siehe `NOTES.md`): kein neuer Fehler.
- [ ] **Step 4: Im Spiel:** Burg, umschalten, zwei Bilder. Commit in `psxrecomp`: `HD textures: a key shows the originals and back`.

### Task 2: Vergrößerung ohne Farbsäume (`psxrecomp`)

**Files:** Modify `runtime/src/hd_texture_enlarge.cpp`. Test `runtime/tests/test_hd_texture_enlarge.cpp`.

Ursache: „Harte Kante“ und Steilheit werden je Farbkanal einzeln bestimmt. Rot kippt dann an anderer Stelle als Blau, dazwischen entsteht eine fremde Farbe.

- [ ] **Step 1: Test** `edge_between_two_colours_has_no_third`: Flächen (230, 220, 110) und (30, 90, 170), senkrechte, schräge und gestufte Kante, 2x und 4x. Jeder Punkt liegt höchstens 6 Stufen je Kanal neben der Strecke zwischen beiden Farben. Dazu drei Farben an einer Ecke: jeder Kanal im Bereich der Nachbarn.
- [ ] **Step 2: Rot ansehen, umsetzen:** `hard` und Lage auf der Kante einmal je Punkt, aus dem Kanal mit der größten Spanne, und für alle drei Kanäle gleich verwendet. Läuft ein Kanal gegenläufig (dort hell, wo der andere dunkel ist), gilt der Wert gespiegelt.
- [ ] **Step 3: Grün.** Alle übrigen Tests der Datei unverändert grün. Zeit je Bild vorher und nachher: höchstens 10 % mehr.
- [ ] **Step 4: Bilder** eines Porträts und einer Straße vorher/nachher ansehen. Commit `HD textures: no coloured rims at hard edges`.

### Task 3: Mitgelieferter Bilderordner (`psxrecomp`)

**Files:** Modify `runtime/include/duckstation_texture_pack.h`, `runtime/src/duckstation_texture_pack.cpp`, `gpu_hd_textures.cpp/.h`, `mod_runtime.cpp`, `runtime/runtime.cmake`, `docs/HD_TEXTURE_PACKS.md`; im Spiel `CMakeLists.txt`, `tools/mmtrack/play.py`. Test `test_duckstation_texture_pack.cpp`, `tools/mmtrack/tests/test_play.py`.

**Interfaces – Produces:**
- `int duck_texture_pack_add_base(DuckTexturePack*, const char* dir, char* error, size_t capacity)`: liest `dir` nach dem Ordner des Spielers. Ein Name, den es schon gibt, wird übergangen und zählt nicht als doppelt. Fehlt `dir`, Rückgabe 1 ohne Wirkung.
- Fester Ort: `mods/bundled-textures/<game-id>/` neben dem Programm. CMake-Variable `PSX_BUNDLED_TEXTURES` (Ordner) kopiert dorthin; ohne sie ändert sich nichts.
- Gilt nur mit „Load replacements“. Dumps und `Open folder` betreffen weiter nur den Ordner des Spielers.

- [ ] **Step 1: Tests:** nur Basis → Treffer; Spieler und Basis gleicher Name → Bild des Spielers, `ambiguous_count` 0; Name im Spielerordner doppelt → wie heute unklar, auch wenn die Basis ihn hat; Basis fehlt; Basis mit kaputtem PNG. `test_play`: Testordner enthält `mods/bundled-textures`.
- [ ] **Step 2: Rot ansehen, umsetzen, grün. Commit** `HD textures: pictures a game ships lie below the player's own`.

### Task 4: Werkzeug und Probe

**Files:** Create `tools/anzeigen/__init__.py`, `osd.py`, `umriss.py`, `zeichen.py`, `bauen.py`, `tests/test_osd.py`, `tests/test_umriss.py`.

**Interfaces – Produces:**
- `osd.felder(cue) -> {name: Feld(tiles, x, y, w, h, tiefe, paletten)}`: die Felder jedes Zeichens im Bildspeicher, von Hand als Tabelle mit Lage und Größe; Paletten aus `OSD.MNG`.
- `osd.dateien(feld, bild) -> [(Dateiname, Ausschnitt)]`: je Kachel und Palette, mit `texupload-P4-…` und `texupload-STP4-…`. Benutzt die Namensrechnung aus `mmtrack/hdpack.py` (`_name`, `xxh3`), dort nichts kopieren.
- `umriss.male(pfade, w, h) -> Deckung 0…255`: füllt Vielecke und quadratische Bögen, 4 × 4 Unterteilung, innen/außen nach Umlaufzahl.
- `zeichen.ZEICHEN = {name: [Schicht(farbe, pfade)]}`: Einheiten sind Originalpunkte. `farbe` ist die Nummer in der Farbtabelle, damit jede Palette von selbst stimmt.
- `python3 -m tools.anzeigen <cue> <ziel>` schreibt alles; `--bogen datei.png` zeichnet Original und neu nebeneinander (nur zum Ansehen, nie committen).

- [ ] **Step 1: Tests.** `umriss`: Quadrat, Loch, Bogen, Rand genau auf der Punktgrenze. `osd` mit künstlichem Behälter: Bild über einer Kachelgrenze ergibt zwei Dateien, zwei Paletten vier; mit der Disc (sonst übersprungen): Namen von „V4“, „GO!“ und „1“ gleich denen, die das Spiel gesammelt hat (`.superpowers/research/teil26hd`).
- [ ] **Step 2: Umsetzen, grün.**
- [ ] **Step 3: Probe zeichnen:** Namensschilder „V4“ und „Waldo“, Ziffern 1 bis 3 groß, „LAP“ mit Zeit, Energiepunkte. In den Ordner legen, im Rennen ansehen, mit F4 hin und her.
- [ ] **Step 4: Halt.** Bilder an den Nutzer, Stil freigeben lassen. Ablehnung: Umrisse ändern, neu zeigen. Commit `anzeigen: own drawings for the displays, a sample`.

### Task 5: Alle Zeichen und Namen

**Files:** Modify `tools/anzeigen/zeichen.py`, `osd.py`, `CMakeLists.txt`. Create `mods/bundled-textures/SLES-01921/*.png`. Test `tests/test_zeichen.py`.

- [ ] **Step 1: Tests:** Jedes Feld aus `osd` außer Porträts und Fähigkeitssymbolen hat eine Zeichnung. Keine ragt über ihr Feld. Verkleinert auf Originalgröße weicht die Deckung im Mittel höchstens 12 % von der des Originals ab (nur mit Disc): fängt Verrutschtes. Die Dateien im Projekt entsprechen einem frischen Lauf.
- [ ] **Step 2: Zeichnen:** übrige zehn Namen, große Ziffern, Platzschilder, Zeitziffern, kleine Schrift, die fünf großen Rufe, Rahmen. Mit `--bogen` jede Zeile ansehen.
- [ ] **Step 3: Größe:** alle Dateien zusammen höchstens 3 MB. Gegen `git status` prüfen: nur eigene Zeichnungen.
- [ ] **Step 4: Gegenprobe im Spiel:** Dump mit Schwelle 1 über Einzelrennen, Zeitfahren und Mehrspieler zu viert, mit wechselnden Figuren. Jede gesammelte Kachel aus `OSD.MNG` außer Porträts und Symbolen hat ein Ersatzbild; fehlende Paletten nachtragen. Ändern sich Farbtabellen laufend, im Notizbuch festhalten und dem Nutzer melden statt `psxrecomp` stillschweigend zu erweitern.
- [ ] **Step 5: Menüs:** Prüfen, ob `FE`, `CHARSEL`, `TRACKSEL`, `TOURNSEL`, `RESULTS` und `PRERACE` dieselben Schriftkacheln benutzen. Gleiche Umrisse in anderen Kacheln mitnehmen, andere Schriften nur auflisten.
- [ ] **Step 6: Commit** `HD displays: names, digits, letters and calls drawn anew`.

### Task 6: Porträts und Symbole auf dem eigenen Rechner

**Files:** Create `tools/anzeigen/eigene.py` (Zerlegen und Zusammensetzen), Test `tests/test_eigene.py`. Bilder nur in `replacements/anzeigen` des Nutzers.

**Interfaces – Produces:** `python3 -m tools.anzeigen.eigene heraus <cue> <ordner>` schreibt Porträts und Symbole als ganze Bilder; `… hinein <cue> <ordner> <spiel>` schneidet die großen Fassungen zurück in Kacheln. Bilder anderer Größe werden angepasst, die Durchsichtigkeit kommt aus dem Original.

- [ ] **Step 1: Tests:** heraus und unverändert hinein ergibt dieselben Punkte; vorhandene fremde Dateien bleiben unberührt; `heraus` weigert sich, in ein Git-Verzeichnis zu schreiben, das den Ordner nicht ignoriert.
- [ ] **Step 2: Hochrechnen** mit der installierten App „Upscaler“, wenn möglich über deren Befehl, sonst über das Fenster. Klappt beides nicht, melden, nichts nachinstallieren.
- [ ] **Step 3: Halt.** Vergleichsbild zeigen und fragen, ob für den zweiten Versuch Porträts zu Google hochgeladen werden dürfen. Erst dann Nano Banana über den Browser des Nutzers, alle Porträts auf einem Bogen.
- [ ] **Step 4:** Auswahl des Nutzers einsetzen. Commit nur des Werkzeugs: `anzeigen: portraits from the own disc, enlarged on the own computer`.

### Task 7: Schluss

- [ ] **Step 1: Prüfen, parallel in Teilen:** Tests von `tools/anzeigen`, `alle.sh`, vier Browser-Teile, `check` (41/41, 184), `ctest` gegen den Stand vorher.
- [ ] **Step 2: Im Spiel:** ein Rennen mit fünf Figuren und mehrmals F4; Zeit je Bild mit und ohne HD (Zuwachs durch die neuen Bilder höchstens 0,5 ms); Netplay zu zweit, einer schaltet um, `desync 0`, alle Prüfsummen gleich. `TESTS.md` durchgehen.
- [ ] **Step 3: Doku:** `docs/hd-texturen.md` (F4, Anzeigen, eigene Porträts), `NOTES.md` (Aufbau von `OSD.MNG`, Messungen, Offenes), `TESTS.md`, Ergebnis in den Entwurf.
- [ ] **Step 4: Eine Schlussprüfung** durch einen frischen Prüfer, eine Runde Korrekturen mit Tests.
- [ ] **Step 5:** `build-release` erneuern, wenn dort kein Spiel läuft; Einstellungen, Karten und Mods vorher und nachher vergleichen.
- [ ] **Step 6:** Bericht. Merge, Push (auch `psxrecomp`) und Nachziehen des VR-Zweigs erst nach Freigabe.
