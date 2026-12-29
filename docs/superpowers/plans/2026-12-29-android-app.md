# Android-App aus dem Menü – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Unter Linux baut ein Druck im Menü eine App mit dem Spiel aus der eigenen Disc, kopiert sie aufs Android-Tablet oder installiert sie.

**Architecture:** Erst läuft das Spiel als App ohne VR (kleine, allgemeine Android-Zweige in `psxrecomp`, eine Hülle in `android/`). Dann macht `tools/android_app.py` Prüfen, Laden, Bauen, Kopieren und Installieren und meldet JSON-Zeilen. Zuletzt zeigt eine Menüseite nur diese Meldungen.

**Tech Stack:** C/C++17, CMake/Ninja, NDK 28.2.13676358, SDL3, OpenGL ES 3.2, Java 17 ohne Gradle (javac, d8, aapt2, zipalign, apksigner), Python 3 (nur Standardbibliothek).

**Spec:** `docs/superpowers/specs/2026-12-29-startmenue-design.md`, Abschnitt „Seite ‚Android-App‘“

## Abweichung vom Entwurf (braucht das OK des Nutzers)
Der Entwurf schließt Änderungen an `psxrecomp` aus. Ohne sie läuft auf Android nichts: Dem Framework fehlen Kontextwechsel, OpenGL ES und der Bau als Bibliothek. Der VR-Versuch hat das gelöst, in einer Kopie.
- **Vorschlag:** in den eigenen Fork (`Taktloss/psxrecomp`, Zweig `micro-maniacs`) übernehmen, nur allgemein und nur in `#if defined(__ANDROID__)` bzw. `if(ANDROID)`. Der PC-Bau bleibt unverändert.
- **Verworfen:** Patch-Dateien im Spiel-Repo, beim Bauen auf eine Kopie angewandt. Sie passen nach jeder Framework-Änderung nicht mehr; schon jetzt scheitern 2 von 36 Stellen in `gpu_gl_renderer.c`.

## Global Constraints
- Nur Linux. App nur `arm64-v8a`; `x86_64` nur für den Emulator der Entwicklung. `minSdk 29`, `targetSdk 34`.
- `recomp-ui` bleibt unverändert, generierter Code wird nie von Hand geändert.
- App-Kennung `io.github.taktloss.micromaniacs`, Name „Micro Maniacs“, nicht `debuggable`.
- Die App, der Schlüssel, Disc-Daten und Bilder daraus kommen nie ins Repo und nie ins Netz. Alles Gebaute liegt unter `build/android/` oder beim Programm in `android/`, nie in `/tmp`.
- Eigener fester Schlüssel `~/.local/share/micromaniacs-recomp/app.keystore`, Ordner `0700`, Datei `0600`; nie der Testschlüssel, nie überschrieben.
- Googles Lizenz nimmt nur der Spieler an, nach Anzeige des ganzen Textes. Downloads nennen vorher Name, Quelle und Größe und werden mit SHA-256 geprüft.
- Ein Compiler je 1,5 GB freiem Arbeitsspeicher, höchstens einer je Kern, `nice -n 15`.
- Sperrt das Gerät die Installation, wird nichts umgangen: Kopieren nach `/sdcard/Download/MicroManiacs.apk`, danach Vergleich der Größe.
- Kein Netzwerkspiel in der App, keine Tasten auf dem Bildschirm, kein VR.
- Alle neuen Texte in fünf Sprachen (`menu/mm_text.inc`).

## Review Focus
- Zu wenig Platz auf dem Tablet beim ersten Start: Meldung mit der nötigen Größe, kein halbes Spiel, beim nächsten Start neuer Versuch. (Aufgabe 2)
- Neue App über die alte: Spielstände, eigene Rekorde und Einstellungen bleiben. (Aufgabe 2)
- Abbrechen oder Menü schließen mitten im Bau: kein Compiler läuft weiter, die alte App bleibt ganz. (Aufgabe 4)
- App in den Hintergrund und zurück, Gamepad erst nach dem Start verbunden: Ton aus und wieder an, Bild da, Gamepad geht. (Aufgabe 3)
- Kabel während des Kopierens gezogen, zwei Geräte, Gerät nicht freigegeben: klare Meldung, nie ein falsches Gerät. (Aufgabe 5)

---

### Aufgabe 1: `psxrecomp` läuft unter Android

**Files:**
- Modify: `psxrecomp/runtime/runtime.cmake`, `psxrecomp/runtime/src/psx_fiber.c`, `psxrecomp/runtime/src/gpu_gl_renderer.c`, `psxrecomp/runtime/src/main.cpp`
- Test: `psxrecomp/runtime/tests/test_psx_fiber.c` (neu, in die vorhandene Testliste)
- Vorlage: `~/Projects/MicroManAndroidSpike/fw`, Ausgangsstand `531e47b3`

**Interfaces:**
- Produces: Ziel `psx-runtime` als `libmain.so`; Startargumente aus `args.txt` im internen App-Ordner, der auch Arbeitsordner ist; Meldungen in `run.log` dort.

- [ ] **Schritt 1: Test für den Kontextwechsel.** `test_psx_fiber.c`: zwei Fasern wechseln 1000-mal hin und her; `CHECK(zaehler == 1000)`, ein `double` und acht lokale `uint64_t` behalten über jeden Wechsel ihren Wert, `psx_fiber_current()` stimmt auf beiden Seiten.
- [ ] **Schritt 2:** Test am PC laufen lassen (ucontext-Zweig). Erwartet: PASS; er hält das Verhalten fest, das der neue Zweig erfüllen muss. Mit dem NDK für `x86_64` übersetzt: FAIL beim Übersetzen (`getcontext` fehlt).
- [ ] **Schritt 3:** Aus dem Versuch nur diese Teile übernehmen: Assembler-Wechsel für `x86_64`/`aarch64` in `psx_fiber.c`; gemeinsame Bibliothek und dynamisches SDL3 in `runtime.cmake`; `PSX_GLES`-Schicht samt Shader-Umschreibung in `gpu_gl_renderer.c`; ES-Kontext, `virtual_input_device` überspringen, `psx_android_prepare` in `main.cpp`. **Nicht** übernehmen: OpenXR, `stereo_depth`, Pico-Menü, `gte.cpp`, `cdrom.c`, `frame_gen`.
- [ ] **Schritt 4:** `psx_android_prepare` liest nur `args.txt` und wechselt den Ordner. Feste Kerne, Priorität und die Grafik-Vorgaben des Versuchs entfallen; Vorgaben kommen aus der App (Aufgabe 2).
- [ ] **Schritt 5:** HD-Texturen (Teil 26, nach dem Versuch entstanden) auf GLES prüfen: jeder Aufruf aus `gpu_hd_textures.cpp` und dem Hochladen im Renderer hat ein Gegenstück in ES 3.2. Fehlt eines, kommt es in dieselbe Schicht.
- [ ] **Schritt 6:** Alle Framework-Tests am PC. Erwartet: gleich viele grün wie vorher. `build-teil27` neu bauen, ein Rennen; Erwartet: startet, Bild wie zuvor.
- [ ] **Schritt 7:** Commit im Submodul: `Android: build as a library, context switch, OpenGL ES 3.2`.

### Aufgabe 2: App-Hülle, die das Spiel mitbringt

**Files:**
- Create: `android/CMakeLists.txt`, `android/AndroidManifest.xml`, `android/java/io/github/taktloss/micromaniacs/{StartActivity,GameActivity,GameFiles}.java`, `android/res/` (Symbol selbst gezeichnet, Texte in fünf Sprachen), `android/tests/GameFilesTest.java`
- Modify: `CMakeLists.txt` (Liste der Mod-Plugins in `cmake/mmr_plugins.cmake`, von beiden benutzt), `.gitignore`

**Interfaces:**
- Consumes: `args.txt`, `libmain.so` (Aufgabe 1)
- Produces: APK-Inhalt `assets/game/` (`game.toml`, `game_options.toml`, `bios/`, `mods/`, `args.txt`) und `assets/disc/` (`game.cue`, `track1.bin`, `track2.bin`, unkomprimiert), dazu `assets/files.txt` mit `<Größe> <SHA-256> <Pfad>` je Zeile; `GameFiles.sync(AssetSource src, File dir, long freeBytes, Progress p)`.

- [ ] **Schritt 1: Tests** (reines Java ohne Android, `AssetSource` als Schnittstelle):
  - `firstStartCopiesAll`: alle Dateien da, Größe stimmt, `.ready` enthält die SHA-256 von `files.txt`.
  - `tooLittleSpace`: `sync` wirft `NoSpace` mit der fehlenden Größe, es gibt kein `.ready`.
  - `brokenCopyIsRepeated`: Abbruch in `track1.bin`, zweiter Lauf stellt sie ganz her; geschrieben wird nach `<Name>.new`, dann umbenannt.
  - `updateKeepsThePlayersFiles`: `saves/`, `settings.toml`, `menu.ini`, `mods/state.toml` bleiben bytegleich; Dateien aus dem Paket werden ersetzt; die Disc wird bei gleicher Prüfsumme nicht neu kopiert.
- [ ] **Schritt 2:** `javac` und `java` am PC. Erwartet: FAIL, `GameFiles` fehlt.
- [ ] **Schritt 3:** `GameFiles` schreiben, Tests grün.
- [ ] **Schritt 4:** `StartActivity`: Balken mit Prozent beim Auspacken, dann `GameActivity` (`SDLActivity`, lädt `SDL3` und `main`), Querformat, Bildschirm bleibt an. `android:allowBackup="false"`, keine Berechtigung außer `VIBRATE`.
- [ ] **Schritt 5:** `android/CMakeLists.txt`: wie `CMakeLists.txt`, mit `PSX_NETPLAY OFF`, `PSX_ENABLE_VULKAN OFF`, `PSX_SETUP_WIZARD OFF`, `PSX_RECOMP_UI ON`.
- [ ] **Schritt 6:** Mit dem NDK für `x86_64` übersetzen. Übersetzt `recomp-ui` nicht unverändert, dann `PSX_RECOMP_UI OFF`, das Menü im Spiel fehlt in dieser Fassung, und das kommt als Ruling ins Ledger und in den Bericht.
- [ ] **Schritt 7:** Commit: `Android: app shell that brings the game along`.

### Aufgabe 3: Spielbar im Emulator

**Files:**
- Modify: `menu/mm_game.cpp`, `menu/mm_pages.h`, `menu/mm_pages.cpp`, `menu/tests/test_pages.cpp`, `menu/tests/fake_host.h`
- Create: `.superpowers/research/android/emu.sh` (nicht im Repo)

**Interfaces:**
- Produces: `virtual bool Host::has_main_menu() const { return true; }`; `GameHost` gibt unter `__ANDROID__` `false`.

- [ ] **Schritt 1: Test** `no_main_menu`: ohne Hauptmenü hat die Startseite im Spiel genau `resume, settings, mods, quit`.
- [ ] **Schritt 2:** FAIL ansehen, umsetzen, `ctest` grün.
- [ ] **Schritt 3:** Die Zurück-Taste von Android (`SDL_SCANCODE_AC_BACK`) öffnet das Menü und geht darin eine Ebene zurück; Fall in `test_input.cpp`. Vollbild und VSync entfallen unter Android.
- [ ] **Schritt 4:** Vorgaben in `args.txt`/`settings.toml` der App: OpenGL, innere Auflösung 2x, `p1_device = "auto"`.
- [ ] **Schritt 5:** Emulator `Pixel_6` ohne Fenster mit 3 GB starten, nur wenn `free` mehr als 6 GB zeigt; danach beenden. App über `emu.sh` hinein, Tasten per `adb shell input keyevent --longpress`.
- [ ] **Schritt 6: Prüfen, je ein Bild ansehen:** Auspacken, Intro, Streckenwahl, Rennen, Menü im Rennen. In den Hintergrund und zurück: Ton aus und an, Bild da. Ein Lauf mit HD-Texturen. App über sich selbst neu installieren: Spielstand noch da.
- [ ] **Schritt 7:** Commit: `Android: menu without a main menu, back key`.

### Aufgabe 4: `tools/android_app.py` – prüfen, laden, bauen

**Files:**
- Create: `tools/android_app.py`, `tools/tests/test_android_app.py`
- Vorlage: `~/Projects/itf-collection/tools/itf_android.py` (eigenes Projekt; Pakete mit Prüfsummen, Lizenz, Entpacken und Speicherregel übernehmen, nur lesen)

**Interfaces:**
- Produces: `python3 tools/android_app.py check | license | accept-license --sha1 H | fetch | build --disc CUE --from PROGRAMMORDNER | devices | push --serial S | install --serial S`
- JSON-Zeilen mit `event`: `missing{id,name,size,hint}`, `license{text,sha1}`, `progress{id,done,total}`, `step{name,done,total}`, `log{text}`, `apk{path,size}`, `device{serial,name,state,hint}`, `error{code,message}`, zuletzt immer `result{code}`. `error.code` ist fest (`no_space`, `no_disc`, `no_jdk`, `license`, `hash`, `offline`, `compile`, `cancelled`, `no_device`, `blocked`, `other_key`, `short_copy`, `no_code`), damit das Menü übersetzt.
- `build` legt `PROGRAMMORDNER/android/MicroManiacs.apk` ab, erst nach Erfolg.

- [ ] **Schritt 1: Tests** mit falschem SDK, `adb` und Compiler als kleine Skripte:
  - `check` nennt JDK, Lizenz, Werkzeuge einzeln; ein vollständiges `~/Android/Sdk` wird benutzt und nie verändert.
  - `fetch` ohne angenommene Lizenz: `error license`, keine Verbindung; falsche Prüfsumme: `error hash`, nichts entpackt; ein Archiv mit `../` wird abgelehnt.
  - `accept-license` mit fremder Prüfsumme nimmt nichts an.
  - `jobs("MemAvailable: 6000000 kB", 32) == 4`, bei 100000 kB `== 1`.
  - Schlüssel: zweiter Bau benutzt denselben, Rechte `0600`.
  - Zu wenig Platz: `no_space` vor dem ersten Compiler.
  - Abbruch (stdin zu): innerhalb von 5 s kein Kindprozess mehr, alte App bytegleich.
  - Ohne `generated/`: `no_code`.
- [ ] **Schritt 2:** `python3 -m unittest tools.tests.test_android_app`. Erwartet: FAIL.
- [ ] **Schritt 3:** Umsetzen. Bau: CMake/Ninja nach `build/android/arm64-v8a` (`step` aus der Ninja-Zeile `[n/m]`), dann Java, Paket, `zipalign`, `apksigner`. `game.toml` kopieren und nur `p1_device` ersetzen, genau ein Treffer, sonst Fehler. `mods/` samt eingeschalteter Strecken, HD-Bilder und `state.toml` kommt aus `--from`.
- [ ] **Schritt 4:** Tests grün. Echter Bau für `arm64-v8a`; Erwartet: `result 0`, `apksigner verify` ok, `aapt2 dump badging` nennt Kennung und `arm64-v8a`. Dauer, Größe und Speicherspitze messen und in NOTES.md.
- [ ] **Schritt 5:** Commit: `Android: tool that builds the app from the player's own disc`.

### Aufgabe 5: Aufs Gerät

**Files:** Modify: `tools/android_app.py`, `tools/tests/test_android_app.py`

- [ ] **Schritt 1: Tests** mit falschem `adb`: kein Gerät; `unauthorized`, `offline`, `no permissions` je mit Hinweis; zwei Geräte, `--serial` geht an jeden Aufruf; `INSTALL_FAILED_USER_RESTRICTED` → `blocked`; `INSTALL_FAILED_UPDATE_INCOMPATIBLE` → `other_key`, ohne etwas zu löschen; Größe nach dem Kopieren anders → `short_copy`.
- [ ] **Schritt 2:** FAIL ansehen, umsetzen, grün.
- [ ] **Schritt 3:** Am Emulator: `devices`, `push`, `install`. Erwartet: je `result 0`, Größe auf dem Gerät gleich.
- [ ] **Schritt 4:** Commit: `Android: copy to and install on the device`.

### Aufgabe 6: Menüseite „Android-App“

**Files:**
- Create: `menu/mm_android.h`, `menu/mm_android.cpp`, `menu/tests/test_android.cpp`
- Modify: `menu/mm_pages.*`, `menu/mm_start.cpp`, `menu/mm_text.inc`, `menu/tests/bilder.cpp`, `CMakeLists.txt`

**Interfaces:**
- Consumes: JSON-Zeilen aus Aufgabe 4/5
- Produces: `struct AndroidView`; `void android_event(AndroidView&, const std::string &json)`; `Screen android_screen(const AndroidView&)`; `class AndroidJob` (Kindprozess über `SDL_CreateProcess`, eigener Lesethread, `start(args)`, `poll()`, `stop()`); `virtual AndroidView *Host::android() { return nullptr; }` – `nullptr`: kein Reiter.

- [ ] **Schritt 1: Tests:**
  - Reiter „Android-App“ in den Einstellungen nur mit `android() != nullptr`, nie im Spiel.
  - Ablauf: Werkzeuge fehlen → „Werkzeuge laden (800 MB von dl.google.com)“ → Lizenztext blättern, „Annehmen“ erst am Ende des Textes wählbar und nie vorgewählt → bauen → kopieren/installieren.
  - Beim Bauen bleiben Zahl und Lage der Zeilen gleich; „App bauen“ wird „Abbrechen“ mit Rückfrage.
  - Jeder feste Fehlercode hat in allen fünf Sprachen einen Text; ein unbekannter zeigt die Meldung des Werkzeugs.
  - Nach `blocked` steht der Zeiger auf „Nach Download kopieren“.
  - Kaputte oder abgeschnittene JSON-Zeile: wird übergangen.
- [ ] **Schritt 2:** FAIL ansehen, umsetzen, `ctest` grün.
- [ ] **Schritt 3:** Der Bau läuft weiter, wenn man die Seite verlässt, und steht dann in der Statuszeile. „Spielen“ und „Beenden“ fragen nach und brechen ihn ab. Hinweis dauerhaft auf der Seite: „Die App enthält dein Spiel. Gib sie nicht weiter.“
- [ ] **Schritt 4:** Bilder der Seite in allen Zuständen, fünf Sprachen, 854 × 480 und 3440 × 1440, ansehen.
- [ ] **Schritt 5:** Im echten Menü bauen, abbrechen, noch einmal bauen, auf den Emulator kopieren, nur mit Tasten.
- [ ] **Schritt 6:** Commit: `Start menu: page that builds the Android app`.

### Aufgabe 7: Abschluss
- [ ] TESTS.md Abschnitt „Android-App“, NOTES.md (Stand, Messwerte, Offene Fragen: Tablet, Tempo, echtes Gamepad), README.
- [ ] `ctest`, `alle.sh`, Framework-Tests, ein Netplay-Rennen am PC mit `desync 0`.
- [ ] `git status` und Inhalt der Commits: keine App, kein Schlüssel, keine Disc-Daten.
- [ ] Eine Schlussprüfung durch einen frischen Prüfer, Funde beheben, Bericht. Zusammenführen und Hochladen (auch `psxrecomp`) erst nach dem OK des Nutzers.

## Erst mit dem Tablet
Tempo, Wärme, Ton, echtes Gamepad und ob das Gerät die Installation sperrt. Der Emulator sagt darüber nichts.

## Grenzen
- Die App ist etwa 600 MB groß und braucht beim ersten Start noch einmal so viel, weil die Disc ausgepackt wird. Kleiner ginge es später mit einer gepackten Disc.
- Die Seite erscheint nur, wenn Quellordner, `generated/` und Disc da sind, also nach der Einrichtung am PC.
- Strecken und Mods wählt man am PC; nach einer Änderung baut man neu.
