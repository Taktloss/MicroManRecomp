# Machbarkeitsbericht: Micro Maniacs Recompiled in VR auf der Pico 4

Stand: 2026-12-16. Reine Recherche, kein Code geändert. Belege sind Dateipfade
(relativ zum Projekt) oder Web-Quellen. Was ich nicht geprüft habe, steht als
**ungeprüft** da.

## 0. Kurzfazit

1. **Das Framework hat VR schon**, nur nicht für Android: `psxrecomp/` enthält
   ein OpenXR-Backend und eine Stereo-Render-API (siehe 3). Sie sind auf
   **Win32 + OpenGL** festgelegt (`psxrecomp/runtime/src/psx_openxr.c:137-141,
   301-302`; `psxrecomp/docs/OPENXR_RENDERING.md`: „does not provide an
   Android/standalone Quest build“).
2. **Ein nativer Android-Build (Sideload-APK) ist ein großes Vorhaben.** Es
   fehlen GLES-/Vulkan-Renderer, Android-Glue, Fibers und der Launcher. Das ist
   ein Framework-Port, kein Spiel-Mod.
3. **Der kleinste sinnvolle Weg ist PC-Streaming**: Linux-Build läuft wie
   bisher auf dem PC, die Pico 4 zeigt ihn per Streaming (Kino-Modus ohne Code,
   später echtes Stereo über das vorhandene Backend, wenn es auf Linux
   portiert ist). Sideloading wäre dann nur die Streaming-App
   (z. B. ALVR/WiVRn-Client, **ungeprüft**), nicht das Spiel.
4. **Echtes Stereo ist machbar, aber spielspezifisch.** Die GTE-Seite ist fertig
   (Kamera-Versatz in RTPS/RTPT). Was fehlt, ist ein Callback, der die
   Zeichenliste des Spiels pro Auge neu aufbaut. Dafür muss Micro Maniacs'
   Zeichenroutine per Reverse Engineering gefunden werden.

## 1. Bestehende Projekte (auf Nutzerhinweis gesucht)

| Projekt | Was | Bezug zu uns |
|---|---|---|
| **Medal of Honor PSX Recomp** (FractalEngineer) | Statische Rekompilierung mit VR (Quest 3 via Virtual Desktop/VDXR, echtes Stereo). Seine Framework-Arbeit steckt in unserem `psxrecomp/` (`docs/internal/upstream/*.md`: Autor Yves, Branch `vr-dev`). | **Direkte Vorlage.** Die Spielseite (Replay-Callback, Adressen, Maßstab) liegt im MoH-Repo, nicht bei uns. Dort ansehen, wie der Callback aussieht: `https://github.com/FractalEngineer/Medal-Of-Honor-PSX-Recomp` (Link aus `psxrecomp/docs/STEREO_RENDERING.md`; **nicht geöffnet**, nur Verweis aus unserer Doku). |
| **MGS VR Standalone** (Quest 3) | PS1-Emulator-APK mit VR-Ansicht, Metal Gear Solid per eigenem Disc-Image. [heldgames.com](https://heldgames.com/guides/mgs-vr-standalone-quest-3) | Beleg, dass PS1 auf Android-XR-Headsets läuft. Läuft nur mit MGS, Quest-spezifisch, **Pico 4 ungeprüft**. |
| **VRified Games, PS1-Emulator mit VR** | Angekündigter Emulator, Stereo 3D und 6DoF, Demo mit MGS. [recalbox.com](https://www.recalbox.com/blog/2026-04-06-emulateur-vr-metal-gear-solid-playstation-ps1-retrogaming/), [timeextension.com](https://www.timeextension.com/news/2026/04/this-ps1-emulator-will-let-you-see-metal-gear-solid-in-a-whole-new-light) | Zeigt, dass der Ansatz „PGXP-Geometrie je Auge“ genutzt wird. Unbekannt, ob allgemein nutzbar oder veröffentlicht. |
| **PPSSPP VR** | PSP-Emulator, OpenXR, läuft auf Pico 4 / Quest. [ppsspp.org](https://www.ppsspp.org/docs/reference/vr-apk), [mixed-news.com](https://mixed-news.com/en/psp-games-on-quest-2-and-pico-4/) | Nur PSP, aber gutes Muster für einen Android-OpenXR-Emulator und Sideload auf Pico 4. |
| Liste VR-Emulatoren | [emulation.gametechwiki.com](https://emulation.gametechwiki.com/index.php/Virtual_reality) | PS1-Android-Emulatoren dort ohne fertige VR-Unterstützung (laut Suchtreffer „TBD“). |

Ein generischer, für beliebige PS1-Spiele fertiger VR-Emulator, den man für
Micro Maniacs einfach nehmen könnte, ist **nicht gefunden**. Ein allgemeiner
Emulator kennt die Zeichenroutine des Spiels nicht; das ist der Grund, warum
MoH ein eigenes Spiel-Plugin braucht.

## 2. Android/arm64-Build des Runtime (Frage 1)

Befund aus `psxrecomp/CLAUDE.md`, `runtime/CMakeLists.txt`, `runtime/runtime.cmake`:

| Baustein | Stand | Hindernis für Android |
|---|---|---|
| Generierter Spielcode | C, ca. 141 MB Quelltext lokal (`du generated`) | Architekturneutral, kompiliert auf arm64 (**ungeprüft**, Compilezeit und Binärgröße unbekannt; auf Windows gibt es schon das Limit „32 768 Sektionen“, `docs/BUILDING.md`). |
| SDL | SDL3 ≥ 3.4 (Fetch) oder SDL2 (`runtime.cmake:127-362`) | SDL3 unterstützt Android, aber `runtime.cmake` hat **keinen Android-Zweig** (Suche nach `ANDROID`/`__ANDROID__` in `runtime/src` und `runtime/include`: keine Treffer). Es müsste ein Gradle-/NDK-Projekt drumherum. |
| Plattformen laut Doku | Windows, macOS, Linux (`docs/BUILDING.md:3`) | Android nicht vorgesehen. |
| OpenGL-Renderer | Desktop-GL 3.3 core, GLSL `#version 330`, Funktionen per `SDL_GL_GetProcAddress` (`gpu_gl_renderer.c:343-394, 1510`), 15 380 Zeilen | Android hat nur **GLES 3.x**. Shader und Funktionsumfang müssen portiert werden (PBO/Map-Buffer, Queries usw.). Das ist der größte Posten. |
| Vulkan-Renderer | „Experimental“, in `gpu_vk_renderer.c:14-18` steht: Geometrie, Texturen, Transparenz, SSAA „added in later phases“; fehlende Einträge brechen mit `psx_fatal_halt` ab | Für Android wäre Vulkan der natürliche Weg (Pico 4 hat Vulkan), ist aber unfertig. Auch das OpenXR-/Stereo-Backend verlangt „OpenGL GPU-authoritative“ (`STEREO_RENDERING.md`). |
| Software-Renderer | vorhanden (`gpu_sw_renderer.c`) | Als Notnagel möglich, aber Stereo/OpenXR sind dort nicht unterstützt, und die XR2-CPU ist wohl zu langsam (**ungeprüft**). |
| Fibers | `psx_fiber.c` nutzt `ucontext.h` auf POSIX | Android/bionic hat `getcontext/makecontext/swapcontext` nicht (**aus Wissen, nicht geprüft**). Das CMake meldet dasselbe Problem für musl und verlangt `libucontext` (`runtime.cmake`, Block „musl“). Für arm64-Android bräuchte es eine eigene Fiber-Variante (Assembler oder libucontext). |
| Threads/Pacing/Zeit | pthreads, `clock_gettime` | Unkritisch. |
| Netplay | libjuice, `recomp-net` (`runtime/netplay_dependency.cmake`) | Portables C, aber bräuchte Android-Netzwerkrechte. Für ein erstes VR-Spiel abschaltbar. |
| Launcher `recomp-ui/` | SDL + Desktop-GL + FreeType (`recomp_ui.cmake`, `recomp_gl.cmake`) | Läuft auf GL und Tastatur/Maus. Auf Android bräuchte er GLES und Touch-/Controller-Bedienung, oder man ersetzt ihn durch eine einfache Android-Oberfläche. |
| Dateizugriff | Pfade relativ zur EXE, Disc-Image, Saves, BIOS (OpenBIOS ist gebündelt) | Android-Scoped-Storage: Disc-Image und Saves müssten per SAF/Appordner zugänglich gemacht werden. |
| OpenXR | `PSX_OPENXR` nur Win32/GL (`openxr_dependency.cmake`: `FATAL_ERROR`, wenn nicht Windows) | Für Pico 4 braucht es `XR_KHR_opengl_es_enable` bzw. `XR_KHR_vulkan_enable2`, Android-Loader (`XR_USE_PLATFORM_ANDROID`), Pico-Runtime-Besonderheiten. Der Loader ist schon im SDK-Archiv, die Anbindung muss neu geschrieben werden (psx_openxr.c, 846 Zeilen). |

**Fazit Frage 1:** Technisch möglich (C, SDL, keine Assembler-Kernschleife),
aber kein Schalter, sondern ein eigener Port mit mindestens GLES-Portierung des
Renderers, Fiber-Ersatz, Android-App-Gerüst, OpenXR-Android-Anbindung und neuer
Bedienung. **Das ist ausdrücklich eine Framework-Änderung** (nur mit deiner
Zustimmung, generisch). Außerdem ist die Rechenlast unklar: Das Projekt
rekompiliert BIOS und Spiel in native Funktionen; XR2 Gen 2 (Pico 4) ist deutlich
schwächer als ein Desktop (**Leistung ungeprüft**).

## 3. Stufe 1 „Kino“ (Frage 2)

Zwei Varianten:

**A. Ohne Code (PC-Streaming).** Spiel läuft unverändert unter Linux, die
Pico 4 zeigt das Desktopfenster oder einen virtuellen Bildschirm. Möglich sind
Pico Connect, Virtual Desktop oder ALVR/WiVRn (letztere **ungeprüft**, vor
allem Pico-4-Unterstützung und Linux-Tauglichkeit müssen geprüft werden).
Aufwand: Stunden bis ein Tag, nur Einrichten. Das erfüllt „flaches Spiel auf
Leinwand“ sofort, nur ohne Kopf-Tracking-Spielerei und mit Streaming-Latenz.

**B. Eigene Quad-Layer über das vorhandene Backend.**
`psx_mod_openxr_native_surface(distance_m, width_m, units_per_meter)` und
`psx_mod_openxr_quad(...)` zeigen das normale Bild als Quad
(`runtime/include/mod_plugins.h:925-951`, `OPENXR_RENDERING.md`, Abschnitt
„Menus and native startup surfaces“). Das Backend kopiert den fertigen
GL_BACK-Rahmen und braucht keinen Spielcode. Auf Windows ist es also nur ein
Plugin-Aufruf (ca. ein Tag). **Auf Linux/Android geht es nicht**, weil das
Backend `wglGetCurrentContext` verwendet (`psx_openxr.c:301-302`).
- Linux-Port (GLX/EGL-Binding, `XR_USE_PLATFORM_XLIB`/`EGL`, Monado/WiVRn als
  Runtime): kleines bis mittleres Framework-Projekt, ca. 2–5 Tage
  (Schätzung, **ungeprüft**).
- Android-Port: siehe Abschnitt 2, Wochen.

## 4. Stufe 2 „echtes Stereo“ (Frage 3)

### 4.1 Was das Framework schon liefert

- **GTE**: `runtime/src/gte.cpp`. `gte_rtps_internal` (ab Zeile 1099) addiert
  den Host-Versatz `s_render_view` zur Translation vor der perspektivischen
  Division (Zeilen 779-797, 1107, 1125). Mit `psx_mod_render_view` kann ein
  voller Posen-Override samt eigener Projektion (`projection=1`: ersetzt die
  X/Y-Projektion des Spiels, behält SZ/Tiefe aus der Original-Division)
  gesetzt werden (`gte.cpp:1222-1226`, `mod_plugins.h:902-916`).
  Die Spiel-Register (TR usw.) bleiben unverändert.
- **Zeichenliste zweimal**: `psx_mod_render_stereo(cpu, frame, callback, user)`
  (`mod_plugins.h:846`, `STEREO_RENDERING.md`). Es friert den Gast-Zustand ein,
  ruft den Callback für LEFT dann RIGHT auf, stellt CPU/RAM/Geräte/VRAM nach
  jedem Auge zurück und veröffentlicht das Paar nur atomar, wenn beide
  gelingen. Das ist genau die Idee „Szene je Auge mit versetzter Kamera
  zweimal transformieren“, schon sauber gelöst und getestet (laut
  `atomic-stereo-render-views.md`: 197 GL-Prüfungen bei 1x und 4x).
- **OpenXR**: `psx_mod_openxr_begin/view/end` liefert pro Auge Pose und
  asymmetrische Projektion, `end` reicht nur komplette Paare ein.
- **Seitenweise Ausgabe ohne Headset** (`psx_mod_set_stereo_presentation(1)`):
  Side-by-Side auf dem Desktop. Das ist der billigste Test: Man sieht sofort,
  ob das Stereo stimmt, und kann das Bild notfalls an die Pico streamen.
- Ob unser `mods/plugins/mmr_widescreen.c` schon einen Replay-Hook nutzt, der
  als Vorlage taugt, habe ich **nicht geprüft**.

### 4.2 Was nicht fertig ist: der Spiel-Callback

Der Callback muss die **Zeichenroutine des Spiels** aufrufen, ohne die
Spiellogik fortzuschreiben („draw-only, no VBlank wait, no game logic“,
`STEREO_RENDERING.md`). Dafür muss für Micro Maniacs bekannt sein:
1. Wo die Szene pro Frame aufgebaut wird (Ordering Tables, GTE-Aufrufe, Ende:
   `DrawOTag`/Flip). Die Adresse und der Zustand (Register, Zeiger auf OT/Primitive-Puffer)
   müssen per Reverse Engineering (PCSX-Redux, Ghidra) gefunden werden.
2. Wo der Aufbau mehrfach auslösbar ist, ohne dass Zustand (Zähler, Pufferwechsel)
   doppelt vorrückt. Das Framework stellt RAM zwischen den Augen zurück, aber
   die Routine muss dafür sauber wiederholbar sein.
3. Wo sich Kamera und 2D-/HUD-Teil trennen lassen.

Zur Einordnung: Kamera- und Maßstabsfragen (Tischmodell-Gefühl, Ego- oder
Verfolgerkamera) sind eine Designentscheidung des Spiel-Plugins; ich habe die
Kameraart von Micro Maniacs im Code nicht untersucht (**offen**).

### 4.3 Was bricht

| Thema | Auswirkung | Maßnahme |
|---|---|---|
| **2D-HUD und Sprites** | Sprites/Tile-Rechtecke gehen nicht durch RTPS und erhalten keinen Versatz. Sie klebten pro Auge an derselben Bildposition, also in Bildschirmtiefe. | HUD als eigenes Quad (Layer) vor dem Spieler oder separat rendern; das Framework kennt `psx_mod_openxr_surface` mit `FACE_HEAD` (`mod_plugins.h:936-945`). |
| **Ordering Tables** | OT wird in Z sortiert; mit versetztem Auge ändert sich die Sortierung kaum, aber Z-Buckets sind pro Frame fest. Pro Auge neu aufgebaut, stimmt die Reihenfolge wieder. | Der Callback baut die OT neu auf (das ist der Sinn). |
| **Texturen/affine Verzerrung** | PS1 ohne Perspektivkorrektur und ohne Subpixelgenauigkeit. Mit PGXP-Werten sind Subpixel und `psx_mod_set_render_projective` (signierte homogene Projektion, Near-Clipping) vorhanden. | PGXP-Pfad nutzen; „requires intact PGXP provenance“. |
| **Culling/Clipping des Spiels** | Das Spiel verwirft Objekte außerhalb des 2D-Bildschirmrahmens und nach Sichtkegel (die Widescreen-Arbeit hat schon Cull-Ränder, `gpu.c`). Bei Stereo und Kopfbewegung müssen die Ränder größer sein. | wie bei Widescreen: Cull-Margin erweitern (spielspezifisch). |
| **Netplay-Determinismus** | Stereo-Replay läuft in einer Sandbox, die Gast-Zustand zurücksetzt. In Netplay-/Rollback-Sitzungen ist die Stereo-API ausdrücklich gesperrt (`PSX_MOD_RENDER_PASS_SESSION` für „Netplay, rollback, rewind…“, `mod_plugins.h:~783`). `psx_mod_render_local_view` ist dagegen für Netplay gedacht (eigene Ansicht, kanonischer Zustand unverändert). | Stufe 2 zunächst nur Einzelspieler/Offline. Für Netplay: Kopfpose ist rein visuell und gehört unter „pro Spieler frei“; dazu müsste das Stereo in den `local_view`-Pfad (Framework-Aufgabe). Spiellogik bleibt unberührt (passt zum Netplay-Grundsatz). |
| **Framezeit** | Zwei Replays pro Frame = mindestens doppelte Zeichenkosten, dazu 72–90 Hz Headset-Takt gegen 50/60 Hz Spieltakt. Das Framework sheddet komplette Paare, wenn es zu teuer wird (`STEREO_SHED_*`), und das Compositor-Reprojection füllt die Lücken. | Keine Zwischenbildberechnung nötig, die Frame-Interpolation wird mit aktiver XR-Sitzung ohnehin abgeschaltet (`OPENXR_RENDERING.md`, letzter Abschnitt). |
| **Rendering-Voraussetzungen** | Nur OpenGL, GPU-authoritative 15 Bit; ohne CPU-Dual-Raster, Tiles, depth24, Native-Wide (`STEREO_RENDERING.md`). Das kollidiert mit unserem Widescreen-Plugin, falls es Native-Wide nutzt. | Für VR Widescreen aus lassen oder prüfen. |
| **FMV/Menüs** | Kein 3D-Replay; das Framework zeigt Menüs/FMV als Quad (Kino-Pfad). | Eingebaut. |

### 4.4 Was nicht existiert und wir brauchen

- Eine Spielfunktion zum Neuaufbau der Szene (siehe 4.2).
- Kamera-Mapping: Kopfpose → GTE-Kameraeinheiten, Weltmaßstab
  (`units_per_meter`) und Augenabstand sind „game-specific and must be
  calibrated independently“ (`STEREO_RENDERING.md`).
- Eingabe: Pico-Controller auf das Gamepad abbilden; das Framework bietet
  dafür Touch-Aktionen und eine „trusted controller-source API“ (`OPENXR_RENDERING.md`),
  nur als Windows/OpenXR-Pfad. Für Streaming reicht ein normaler Gamepad-Pfad
  über die Streaming-App.

## 5. Aufwandsschätzung

Schätzungen sind grob und **nicht gemessen**. Einheit: Arbeitstage einer
Person mit Kenntnis des Projekts.

| Stufe | Weg | Aufwand | Risiko |
|---|---|---|---|
| 1a Kino per PC-Streaming | Linux-Build + Streaming-App auf Pico 4 | 0,5 Tag | gering (Streaming-Latenz, Einrichtung unter Linux/Nobara) |
| 1b Kino mit eigenem Quad-Layer (Linux-Port des OpenXR-Backends) | Framework-Änderung (generisch, braucht Zustimmung), WiVRn/Monado als Runtime | 2–5 Tage | mittel (Pico-4-Unterstützung der Runtime prüfen) |
| 1c Kino nativ auf Pico 4 | Android-Port (Abschnitt 2) | 3–8 Wochen | hoch (GLES-Renderer, Leistung, Fibers) |
| 2a Stereo als Side-by-Side auf dem Desktop (Plugin) | Spiel-Callback finden, `psx_mod_render_stereo`, `render_view_offset` | 1–2 Wochen, davon der Hauptteil Reverse Engineering | mittel (hängt davon ab, ob die Zeichenroutine wiederholbar ist) |
| 2b Stereo mit Kopfpose und HUD-Quad, gestreamt | 2a + OpenXR-Linux-Port (1b) + Eingabe | zusätzlich 1–2 Wochen | mittel |
| 2c Stereo nativ auf Pico 4 | 2b + Android-Port | zusätzlich 3–8 Wochen | hoch |

## 6. Kleinster sinnvoller Spike

**Spike A (halber Tag, kein Code):** Linux-Build starten, Pico 4 per
Streaming (Pico Connect/Virtual Desktop/ALVR/WiVRn, was unter Nobara
läuft) verbinden, Spiel auf virtueller Leinwand spielen. Misst Latenz und
Komfort. Prüft nebenbei, welche Streaming-Software mit AMD RX 9070 XT und
Pico 4 auf Linux tatsächlich funktioniert.

**Spike B (1–2 Tage, kein Framework-Eingriff):** Nur Lesen und Messen für Stereo:
Mit PCSX-Redux/dem Debug-Server die Zeichenroutine von Micro Maniacs finden
(Schleife über Fahrzeuge/Strecke, `DrawOTag`, GTE-Aufrufe RTPS/RTPT per
`gte_projection ring`, siehe `gte.cpp:733-760`) und prüfen, ob sie ohne
Nebenwirkung wiederholbar ist. Ergebnis: ja/nein und Adresse. Davon hängt
Stufe 2 komplett ab.

**Spike C (danach, Plugin im Spielrepo):** In einem Spiel-Plugin
`psx_mod_render_stereo` mit dem gefundenen Callback und
`psx_mod_render_view_offset(±x,0,0)` aufrufen, `psx_mod_set_stereo_presentation(1)`
einschalten: Side-by-Side auf dem Desktop. Das lässt sich auf der Pico 4 mit
einem Streaming-Programm im SBS-3D-Modus betrachten (Bigscreen o. ä.,
**ungeprüft**), ganz ohne OpenXR-Port.

## 7. Empfehlung und nächster Schritt

1. **Nicht** mit dem nativen Android-Port beginnen. Er ist der teuerste Teil und
   bringt für den Nutzen „Pico 4 ausprobieren“ am wenigsten pro Aufwand.
2. **Zuerst Spike A** (Kino per Streaming) und **Spike B** (Zeichenroutine
   suchen). Beide sind ohne Framework-Eingriff und ohne Commit machbar.
3. Danach entscheiden:
   - Spike B negativ → bei Kino bleiben (1a/1b).
   - Spike B positiv → Spike C (SBS-Stereo auf dem Desktop), dann bei Bedarf
     den Linux-OpenXR-Port (1b) als **generische** Framework-Änderung mit
     deiner Zustimmung vorschlagen. Mit MoH-Autor Yves/FractalEngineer
     abzustimmen, ob ein Linux/EGL-Binding schon geplant ist, spart Arbeit
     (seine Branches liegen unter `github.com/FractalEngineer/psxrecomp`).
4. Android-Port erst erwägen, wenn Stereo auf dem PC überzeugt und Streaming
   nicht reicht.

**Nächster konkreter Schritt:** Spike A (du: Streaming-App auswählen und auf
der Pico 4 sideloaden/installieren; ich: Linux-Build bereitstellen) und
parallel Spike B als eigene Sitzung.

## 8. Offene Fragen (für NOTES.md, falls übernommen)

- Läuft ALVR/WiVRn mit Pico 4 auf Nobara und der RX 9070 XT? Welche Latenz?
- Ist Micro Maniacs' Zeichenroutine wiederholbar (Adresse, Nebenwirkungen)?
- Schafft die XR2 die Rekompilierung nativ (Binärgröße, Takt)? Nur relevant bei Android.
- Gibt es im MoH-Repo ein fertiges Muster für den Replay-Callback, das sich übertragen lässt?
- Soll Stereo im Netplay erlaubt sein (über `local_view`)? Entscheidung des Nutzers.
- Hat Pico-OS die nötigen OpenXR-Erweiterungen (GLES/Vulkan Enable, Android-Plattform)? Nicht geprüft.

## Quellen

- Code: `psxrecomp/CLAUDE.md`, `psxrecomp/runtime/runtime.cmake`,
  `psxrecomp/runtime/CMakeLists.txt`, `psxrecomp/runtime/openxr_dependency.cmake`,
  `psxrecomp/runtime/src/{psx_openxr.c,gte.cpp,gpu_gl_renderer.c,gpu_vk_renderer.c,psx_fiber.c}`,
  `psxrecomp/runtime/include/mod_plugins.h`,
  `psxrecomp/docs/{OPENXR_RENDERING.md,STEREO_RENDERING.md,BUILDING.md}`,
  `psxrecomp/docs/internal/upstream/{experimental-openxr-win32-gl,atomic-stereo-render-views,vr-production-readiness,vr-origin-recovery}.md`.
- Web: [MGS VR Standalone](https://heldgames.com/guides/mgs-vr-standalone-quest-3),
  [Recalbox zu PS1-VR-Emulator](https://www.recalbox.com/blog/2026-04-06-emulateur-vr-metal-gear-solid-playstation-ps1-retrogaming/),
  [Time Extension](https://www.timeextension.com/news/2026/04/this-ps1-emulator-will-let-you-see-metal-gear-solid-in-a-whole-new-light),
  [PPSSPP VR](https://www.ppsspp.org/docs/reference/vr-apk),
  [PSP auf Quest 2/Pico 4](https://mixed-news.com/en/psp-games-on-quest-2-and-pico-4/),
  [Emulation General Wiki: VR](https://emulation.gametechwiki.com/index.php/Virtual_reality).

## 9. Nachtrag: Standalone auf der Brille (Wunsch des Nutzers) — Pico-SDK und Vorbilder

Ziel ist ein APK, das direkt auf der Pico 4 läuft. Die Suche nach vorhandenen
Android-VR-Bausteinen ergab:

**Pico-Seite (Belege: Pico-Doku, nicht ausprobiert):**
- Die Pico 4 ist OpenXR-konform. Es gibt ein **OpenXR Mobile SDK** mit eigenem
  Android-OpenXR-Loader (liegt im SDK unter `/OpenXR/Libs/Android/`), weil
  OpenXR 1.0 keinen Standard-Android-Loader hat.
  [Pico OpenXR Mobile SDK](https://sdk.picovr.com/docs/OpenXRMobileSDKv2/en/index.html),
  [Kapitel 4](https://sdk.picovr.com/docs/OpenXRMobileSDKv2/en/chapter_four.html).
- Das Khronos-Beispiel `hello_xr` läuft dort als Ausgangspunkt für ein natives
  C/C++-Projekt (NDK, arm64). Offizielle Demos (OpenXR-Demo, VideoPlayer)
  liegen bei [Pico-Developer auf GitHub](https://github.com/Pico-Developer) und
  [picoxr/support](https://github.com/picoxr/support). Welche Grafik-API sie
  nutzen (GLES oder Vulkan), habe ich nicht geklärt.
- Es braucht also **kein** proprietäres Pico-SDK: Ein normales OpenXR-Android-
  Projekt mit dem Pico-Loader reicht. Das SDK hilft bei Loader, Beispielen und
  Pico-Besonderheiten, nimmt uns aber keine Emulator-Portierung ab.
- SDL3 hat inzwischen eine eigene XR-Anbindung
  ([SDL3 README-xr](https://wiki.libsdl.org/SDL3/README-xr)). Unsere Runtime
  nutzt aber rohes OpenGL über SDL, nicht SDL_GPU, daher hilft das nur
  indirekt (Android-Fenster, Eingabe). Ob es für unseren Fall taugt, ist offen.

**Vorbilder, die standalone auf der Pico 4 laufen:**
- **PPSSPP VR**: offizieller Android-VR-Build mit OpenXR, unterstützt Pico Neo3
  und neuer inklusive Pico 4, Verteilung über SideQuest
  ([ppsspp.org](https://www.ppsspp.org/docs/reference/vr-apk),
  [mixed-news.com](https://mixed-news.com/en/psp-games-on-quest-2-and-pico-4/)).
  Die Art der Umsetzung (Kino-Leinwand statt echtes Stereo, wo der Code
  liegt, ob er in `hrydgard/ppsspp` steckt) habe ich **nicht geprüft**. Es
  ist trotzdem das nächstliegende Muster für „Emulator → Android → OpenXR →
  Pico 4 per Sideload“ und Open Source (Lizenz nicht geprüft).
- **MGS VR Standalone** (Quest 3) zeigt, dass ein PS1-Emulator-APK mit VR-Ansicht
  machbar ist. Pico 4 ungeprüft.
- **Medal of Honor Recomp** liefert die Stereo-Logik (Abschnitte 3/4), aber nur
  auf Windows.

**Was das für den Standalone-Plan ändert:**
- Der Aufwand von Abschnitt 2 bleibt. Pico-SDK und PPSSPP-VR-Vorbild
  erleichtern **nur die OpenXR-/APK-Hülle** (Loader, Manifest, Sitzung, Swapchain,
  Quad-Layer). Die größten Posten bleiben: GLES-Portierung des Renderers,
  Fiber-Ersatz, Datei- und Disc-Zugriff, Launcher.
- Für einen Standalone-Spike empfiehlt sich diese Reihenfolge:
  1. **Spike D (1–3 Tage):** Reiner Android-Build des Runtime ohne VR auf einem
     normalen Android-Gerät oder Emulator bis zum Titelbild (zeigt, wie hoch die
     Hürde GLES/Fibers wirklich ist). Falls kein Android-Gerät da ist, geht auch
     die Pico 4 selbst (Entwicklermodus, `adb`), dann aber ohne VR-Ansicht
     (**ungeprüft**, wie Pico 2D-Apps ohne XR-Sitzung darstellt).
  2. **Spike E:** Danach Kino-Quad per OpenXR (angelehnt an PPSSPP VR und
     `hello_xr`) und erst dann Stereo.
- Leistung ist die Hauptunbekannte: XR2 Gen 2 trägt die Rekompilierung nativ nur,
  wenn der generierte Code (ca. 141 MB C) auf arm64 schnell genug läuft;
  das lässt sich erst mit Spike D messen.

**Aktualisierte Empfehlung:** Weil du standalone willst, entfällt der
Streaming-Weg als Ziel, bleibt aber als billiger Vorab-Test für Kino und
Stereo (Spike A–C). Der Standalone-Weg beginnt mit Spike D (Android-Build ohne
VR). Der OpenXR-Teil danach ist durch Pico-Loader und PPSSPP-VR-Vorbild das
kleinere Risiko; die großen Risiken sind Renderer-Port und Leistung.
Alle Framework-Änderungen daran brauchen deine Zustimmung und sollten
generisch sein (am besten mit der Framework-Upstream-Gruppe abgesprochen, ob
ein Android-Port schon geplant ist; `OPENXR_RENDERING.md` schließt Android
bislang ausdrücklich aus).

## 10. Ergebnis Spike D (2026-12-16): Android-Build bis zum Menü

Eigenständiger Ordner: `~/Projects/MicroManAndroidSpike/` (README dort). Das Hauptprojekt
und die Submodule `psxrecomp/`, `recomp-ui/` sind unverändert; die Änderungen
stecken in einer Arbeitskopie `fw/` (Patch: `patches/fw-android-spike.patch`).

**Ergebnis: Das Spiel läuft als Android-App bis ins Hauptmenü.** Getestet im
Android-Emulator (x86_64, KVM, Android 36.1): BIOS-Boot, Intro-Video, Sprachmenü, Hauptmenü
(„CHALLENGE / TIME-TRIAL / VS …“), Tastatureingabe funktioniert. Beleg:
`~/Projects/MicroManAndroidSpike/logs/ERGEBNIS_hauptmenue_x86_64.png`.
Mit dem **echten Ziel `arm64-v8a`** (NDK r28c) lässt sich das Ganze ebenfalls vollständig
bauen und zum APK packen (`app/out-arm64-v8a/spike-arm64-v8a.apk`, ca. 48 MB,
`libmain.so` ca. 52 MB gestrippt). **Nicht getestet:** Ausführung auf arm64
(kein Gerät und kein arm64-Emulator vorhanden) und damit die Geschwindigkeit auf der Pico 4.

**Was dafür nötig war (nur 3 Dateien im Framework, ca. 160 Zeilen):**
1. `runtime/src/psx_fiber.c`: eigener Kontextwechsel in Assembler (x86_64 und arm64),
   weil bionic `ucontext` nicht hat. Eine in sich geschlossene Android-Variante.
2. `runtime/runtime.cmake`: auf Android `libmain.so` (Shared Library) statt Executable,
   SDL3 als Shared Library.
3. `runtime/src/main.cpp`: Argumente und Arbeitsverzeichnis aus dem App-Ordner;
   dazu ein echter Framework-Fehler: `g_offer_frame_generation` wird auch ohne Launcher
   benutzt, steht aber nur im `#if RECOMP_LAUNCHER`-Block (bricht jeden Build mit `PSX_RECOMP_UI=OFF`).
- Im Spielprojekt: ein Shim für zwei Desktop-GL-Funktionen (`glClearDepth`, `glGetTexImage`), die im Spike
  nie aufgerufen werden, und Link gegen `GLESv3`/`EGL`.
- Android-Hülle ohne Gradle (javac, d8, aapt2, apksigner), SDL3-Java-Klassen aus dem SDL-Tarball.

**Verwendet wurde der Software-Renderer (`--renderer software`)**, nicht der GL-Renderer.
Der GL-Renderer (Desktop-GL 3.3) ist also weiterhin **nicht** portiert. Er wird für VR
gebraucht, weil die Stereo-API „OpenGL GPU-authoritative“ verlangt (siehe 4.3).

**Korrektur an der früheren Einschätzung (Abschnitt 2):** Die Hürden Fibers, SDL und
CMake waren deutlich kleiner als befürchtet (ein Nachmittag, nicht Wochen). Es bleiben:
GLES-Port des Renderers (der große Posten), Leistung auf arm64/XR2, Disc-/Datei-Zugriff
(im Spike per `adb`/`run-as` in den internen App-Ordner kopiert), eine echte Bedienung
(Controller statt Tastatur) und der Launcher (im Spike abgeschaltet).

**Bekannte Mängel im Spike:** Bild rechts leicht abgeschnitten und nicht an das Fenster
angepasst (Software-Präsentation); keine Audio-Prüfung; Emulator-Bild läuft nur als
Funktionsnachweis (keine Zeitmessung, weil Emulator und SwiftShader nicht repräsentativ sind);
Eingabe im Emulator braucht gehaltene Tasten (`input keyevent --longpress`).

## 11. Diorama-Ansicht statt Spielerperspektive (Wunsch des Nutzers)

Der Nutzer will keine Ego-/Verfolgersicht, sondern eine 3D-Ansicht von außen (das Spiel
als kleines Modell vor sich). Das vereinfacht Stufe 2 deutlich:
- Kein Mapping Kopfpose → Spielkamera, keine Kamera-Umbauten. Die Spielkamera bleibt
  unverändert; die Augen werden nur seitlich versetzt (`psx_mod_render_view_offset`) oder
  die Pose als Betrachtung von außen gesetzt (`psx_mod_render_view`).
- Weltmaßstab und Position der Szene im Raum sind feste Werte (z. B. Tisch in 1 m Abstand),
  keine laufende Kalibrierung.
- HUD als Quad vor der Szene (`psx_mod_openxr_surface`).
- Es bleibt nötig, die Szene je Auge neu aufzubauen (Spike B: Zeichenroutine finden) und
  den GL-Renderer auf GLES zu bringen (oder Vulkan fertigzustellen).
- Kopfbewegung ist dann reine Betrachtung (Compositor), die Spiellogik bleibt unberührt:
  passt zum Netplay-Grundsatz (rein visuell, pro Spieler frei).

## 12. Aktualisierte Reihenfolge

1. ~~Spike D~~ erledigt (Menü auf Android, arm64 gebaut).
2. **Spike D2 (nächster Schritt, 1–2 Tage):** Das APK auf der Pico 4 per `adb install` ausprobieren
   (Entwicklermodus; Pico zeigt 2D-Apps als Fenster, Verhalten **ungeprüft**) und die Geschwindigkeit
   des Software-Renderers messen. Das beantwortet die Hauptunbekannte (Leistung).
3. **Spike E (GLES-Renderer):** Den GL-Renderer auf GLES 3.x bringen (Shader `#version 300 es`, fehlende
   Desktop-Funktionen). Danach erst sinnvoll: OpenXR.
4. **Spike B** (Zeichenroutine suchen) parallel, davon hängt Stereo ab.
5. **Spike F:** OpenXR-Anbindung (Pico-Loader, `XR_KHR_opengl_es_enable`), Kino-Quad; dann Diorama-Stereo.

## 13. Ergebnis Spike D2 (2026-12-16): Test auf der echten Pico 4

Gerät: Pico 4 (Modell A8110, Android 10, arm64-v8a), per USB/`adb`. Dasselbe APK (arm64, Software-Renderer,
ohne Änderung außer Messausgabe) installiert, Daten per `run-as` in den App-Ordner kopiert.

**Läuft:** Das Spiel startet auf der Pico 4, bootet das BIOS und zeigt Intro (Codemasters-Logo) und
Sprachmenü. Pico-OS stellt die 2D-App als Fenster in der VR-Oberfläche dar (Screenshots:
`~/Projects/MicroManAndroidSpike/logs/ERGEBNIS_pico4_intro.png`, `ERGEBNIS_pico4_sprachmenue.png`).
Das ist noch kein OpenXR-Rendering, nur ein 2D-Fenster.

**Geschwindigkeit (Software-Renderer, 8 Kerne XR2, Ausgabe alle 2 s):**
| Einstellung | Szene | fps (Ziel 50) | CPU-Last Emulationsthread |
|---|---|---|---|
| 4× Auflösung + Supersampling | Intro-Video | 38–47 | 100 % |
| 1× nativ | Boot/Logo | 50 | 37–80 % |
| 1× nativ | Intro-Video | 47–50 | 96–100 % |
| 1× nativ | Sprachmenü (statisch) | **ca. 41–42** | **100 %** |
**Korrektur (Hinweis des Nutzers):** Während des Messlaufs lief im Spiel die **Demo (Attract-Mode, echte 3D-Szene)**, nicht
nur ein statisches Menü. Im weiteren Verlauf desselben Laufs hielt der Software-Renderer bei 1× **50 fps bei ca. 88–94 % Auslastung**
des Emulationsthreads (Mittel nach 55 s: 52 fps). Der Software-Renderer reicht für 2D/3D bei 1× also knapp, hat aber **kaum Reserve**,
und für Stereo (zwei Durchgänge pro Bild) und höhere Auflösung ist der **GPU-Renderer (GLES)** nötig.
Die Einbrüche auf 36–46 fps traten im Intro-Video (MDEC-Dekodierung) auf.
**Nicht gemessen:** echtes Rennspiel (3D-Szene), da die Menü-Navigation per `adb`-Tastenbefehl auf dem
Gerät nicht zuverlässig ankam; Wärme/Akku; mit GPU-Renderer. Die Zahlen gelten für diesen Spike-Build
(Release, `-O2` durch NDK-Standard, ohne PGO).

**Praktischer Hinweis:** Die Pico 4 schaltet das Display ab (und pausiert die App), sobald niemand sie trägt.
Für Messläufe die Brille aufsetzen oder den Näherungssensor abdecken.


## 14. Ergebnis GLES-Port des Renderers (2026-12-16)

**Der OpenGL-Renderer läuft jetzt auf der Pico 4 als OpenGL ES 3.2** (Adreno 650, Treiber „OpenGL ES 3.2 V@0682.0“).
Alle Shader kompilieren, die GL-Pipeline startet (`--renderer opengl`), Intro-/Demobild erscheint
(Beleg: `~/Projects/MicroManAndroidSpike/logs/ERGEBNIS_pico4_gles.png`) bei **50 fps, ca. 90 % Last** des Emulationsthreads
(`dynres=1`). Der Patch gegen das Framework umfasst jetzt vier Dateien
(`patches/fw-android-spike.patch`), nur in der Arbeitskopie `fw/`; Submodul und Hauptprojekt sind unverändert.

**Was geändert wurde (alles in `gpu_gl_renderer.c` hinter `PSX_GLES`, plus Kontext in `main.cpp`):**
- GLES-3.2-Kontext statt Desktop-3.3-Core; Header `GLES3/gl32.h`.
- Shader: `#version 330` wird beim Kompilieren in ESSL 3.00 umgeschrieben (Version, Default-Präzision,
  explizite Ausgänge für Dual-Source-Blending).
- **Dual-Source-Blending** (`GL_EXT_blend_func_extended`) ist auf der Pico 4 vorhanden und wird für Transparenz gebraucht.
- **`noperspective`** gibt es in ESSL 3.00 nicht. Die Pico-Erweiterung `GL_NV_shader_noperspective_interpolation`
  wird gemeldet, der Treiber lehnt das Schlüsselwort aber trotzdem ab. Ersatz: Vertex-Shader exportiert Wert·w und w,
  Fragment-Shader teilt; das ergibt bildschirmlineare (affine) Interpolation, also das PS1-Verhalten.
- Entfernte/geänderte Funktionen: `glClearDepth`→`glClearDepthf`; `glGetTexImage` über temporären FBO;
  `glMapBuffer`→`glMapBufferRange`; `glReadPixels` mit BGRA/RGB und die R16UI-VRAM-Rückleseroutine werden auf der CPU
  umgewandelt (ES erlaubt nur RGBA/UNSIGNED_BYTE bzw. RGBA_INTEGER/UNSIGNED_INT); BGRA-Texturuploads werden umsortiert;
  Timer-Queries per `…EXT`-Namen.

**Noch offen/ungeprüft:**
- **Bildtreue:** Nur das Intro und die Demo wurden angesehen. Kein Pixelvergleich mit dem Desktop-Renderer,
  keine Prüfung von Transparenz-Modi, Maskenbit, Texturfenstern, HD-Texturen, Post-Effekten.
- **OpenGL-Fehler:** Es wurde nicht geprüft, ob `glGetError` im Betrieb Fehler meldet (zwei Desktop-Enums bleiben
  als harmlose Aufrufe, z. B. `GL_FRAMEBUFFER_SRGB`).
- **Leistung:** Mit GPU-Renderer sinkt die Last nur wenig (ca. 90 %), weil der Engpass die CPU-Seite (Spielcode,
  Rekompilat, MDEC) ist, nicht das Zeichnen. Das ist für Stereo (zwei Zeichendurchläufe) und OpenXR-Overhead
  eine **Warnung**: Der Emulationsthread hat auf der Pico 4 wenig Reserve. `render_thread` (zweiter Thread fürs Zeichnen) wurde nicht ausprobiert.
- **Stereo-Voraussetzung:** Die Stereo-API verlangt „GPU-authoritative 15-bit rendering“ unter OpenGL; ob die GLES-Variante
  diesen Modus erfüllt, wurde nicht getestet.
- Android-spezifisch weiter offen: Audio, Controller-Eingabe, Datei-/Disc-Zugriff (derzeit per `adb`), Launcher.

**Nächster Schritt:** (1) Auf der Pico 4 per Tastendruck/Controller in ein echtes Rennen gehen und Bildtreue sowie
Frame-Zeit bei GLES prüfen; (2) OpenXR-Anbindung (Pico-Loader, `XR_KHR_opengl_es_enable`, Kino-Quad),
dann Spike B (Zeichenroutine) für Diorama-Stereo.

**Nachtrag Tastentest GLES (Pico 4):** Per `adb input -d <Display-ID> keyevent --longpress` (die App läuft auf einem eigenen virtuellen
Display der Pico; ohne `-d` kommen Tasten nicht an) ließen sich Sprachmenü und Hauptmenü mit dem GLES-Renderer bedienen und sahen
korrekt aus (Screenshots `logs/pico_k4.png`, `pico_k6.png`). Beim weiteren Durchklicken zeigte ein Bild eine Figur mit
zerstückelten Texturen auf schwarzem Grund (`logs/pico_k7.png`). Ob das ein Übergangsbild des Spiels oder ein GLES-Renderfehler war, ist
**ungeklärt**; die weiteren Aufnahmen wurden vom Pico-Store-Fenster verdeckt, das auf der Brille dazwischengeraten war. Das Demo-Bild
(Läufer, Intro) war dagegen unauffällig.

## 15. Ergebnis OpenXR-Kino mit Controller-Steuerung (2026-12-16)

**Läuft auf der Pico 4:** Das Spiel erscheint in der Brille als Kino-Leinwand in einer echten OpenXR-Sitzung
(Laufzeit „Pico(XRT)", Sitzung im Fokus-Zustand, sRGB-Swapchain, GLES-Renderer, 50 fps). Kein Fenster, kein Store-Overlay,
die App pausiert nicht mehr, wenn man andere Dinge anfasst. Beleg: `~/Projects/MicroManAndroidSpike/logs/ERGEBNIS_pico4_openxr_kino.png`.
**Die Pico-Controller steuern das Spiel** (vom Nutzer bestätigt: „Buttons funktionieren").

**Technik:**
- Die Pico-OS bringt eine Khronos-kompatible OpenXR-Laufzeit (`com.pico.xr.openxr_runtime`, Broker-Provider) mit; der Standard-Loader
  aus dem OpenXR-SDK genügt, kein proprietäres Pico-SDK nötig. Manifest: OpenXR-Berechtigungen, `queries` für den Broker,
  Kategorie `IMMERSIVE_HMD`, Meta-Daten `pvr.app.type=vr`.
- `psx_openxr.c` (Win32/GL-Backend des Frameworks) wurde auf Android/OpenGL ES erweitert: `xrInitializeLoaderKHR`,
  `XR_KHR_android_create_instance`, `XR_KHR_opengl_es_enable`, EGL-Binding, ES-Swapchain-Bilder; Controllerprofile
  Touch und `bytedance/pico4_controller` (Erweiterung `XR_BD_controller_interaction`).
- Kino: das vorhandene „native surface"-Quad (Spielbild als Quad im Raum), automatisch aktiviert.
- Eingabe: OpenXR-Actions → virtuelles SDL-Gamepad („Pico controllers"). Belegung: linker Stick = Steuerkreuz + linke Achsen,
  rechter Stick = rechte Achsen, A/B = Kreuz/Kreis, X/Y = Quadrat/Dreieck, linke Menütaste = Start, linker Stick-Klick = Select,
  Griffe = L1/R1, Trigger = L2/R2 (rechter Trigger zusätzlich Kreuz).
- Stolpersteine, die wir gelöst haben: Die Runtime nahm für Spieler 1 zuerst Android-Systemgeräte (`virtual_input_device`,
  `pvr-virtual-input-0`); sie werden auf Android übersprungen. Spieler 1 muss auf `auto` stehen (`p1_device` in der
  Android-eigenen `game.toml`); die Release-Voreinstellung der Runtime ist „keyboard".

**Offen:** Stereo/Diorama (Spike B: Zeichenroutine finden), Bildtreue des GLES-Renderers über mehr Szenen, Leistungsreserve beim
Rennspiel, Audio, ein Start ohne `adb` (Disc-Auswahl in der App), Leinwandgröße/-abstand einstellbar, Spiellogik-unabhängige Anzeige
der Schwarzränder (4:3-Bild in 4:3-Quad). Alle Änderungen liegen nur in der Arbeitskopie `fw/` (Patch
`patches/fw-android-spike.patch`, sechs Dateien); eine Übernahme ins Framework braucht deine Zustimmung und eine generische Form.

## 16. Diorama-Stereo in der Brille (2026-12-16)

**Stand:** Das Spiel hängt als Leinwand im Raum, und die Rennszene hat Tiefe (Boden, Wände, Objekte), das HUD bleibt flach.
Der Nutzer hat es auf der Pico 4 ausprobiert: Tiefe ist da, vor dem Start (stehende Szene) gut, im laufenden Rennen zuerst zu schwach
und flackernd. Fixes seither: Leerframes werden nicht mehr veröffentlicht (Flackern), Tiefenkarte des vorherigen Frames (Zeitversatz).
Der Test mit dem letzten Stand steht aus (Akku der Brille war leer).

**Verfahren (ohne Spiel-Reverse-Engineering):** Die Suche nach der Zeichenroutine des Spiels (Spike B) hat gezeigt, dass das Rennen über
Overlays und eine große Zustandsmaschine läuft (u. a. Hauptschleife `0x80047490`, Aufgabenverteiler `0x8004A71C`, Renderer-Funktionen
`0x8001B620..0x8001EF00`); ein sauberer Replay-Abschnitt für die Stereo-API ließ sich nicht schnell finden. Stattdessen:
1. **Tiefenkarte aus dem Renderer** (`runtime/src/stereo_depth.c`): Jedes vom GL-Renderer gezeichnete 3D-Dreieck (PGXP liefert Tiefe) wird
   in der Zeichenreihenfolge in eine 256×128-Karte (1/z) gerastert, nächstes gewinnt. 2D-Elemente nach dem letzten 3D-Dreieck des Frames
   zählen als HUD (Tiefe 0 = Leinwandebene). Lücken werden aufgefüllt.
2. **Pro Auge** (`gpu_gl_renderer.c`, `openxr_warp_draw`): Das fertige Bild wird je Auge horizontal um `(1/z − 1/z_Konvergenz) · Stärke` verschoben
   (Rückwärtswarp). Zwei weltfeste Quad-Layer (links/rechts) in `psx_openxr.c`; die Leinwand wird beim ersten Frame auf den Kopf zentriert,
   beide Griffe 1,5 s halten zentriert neu.
3. Voraussetzung: PGXP (`PSX_GEOMETRY_CORRECTION`, `PSX_PGXP_CPU_MODE`, `PSX_PGXP_DEPTH`), unter Android per Voreinstellung an.
   Leistung auf der Pico 4: 50 fps bei ca. 76 % Last (vor dem Stereo-Feinschliff gemessen).

**Einstellbar** (Datei `env.txt` im App-Ordner, `KEY=VALUE`): `PSX_XR_SEP` (Stärke, Standard 0,032), `PSX_XR_CONV` (Ebene ohne Versatz, 0,45),
`PSX_XR_DEPTH_AGE` (0/1, Standard 1), `PSX_XR_STEREO=0` (aus).

**Grenzen (ehrlich):** Es ist ein Bild-Versatz aus einer Tiefenkarte, kein zweimaliges Rendern. Bei Tiefenkanten entstehen Verzerrungen
(verdeckte Bereiche werden gedehnt), die Karte ist grob (2×2 Pixel pro Zelle), 2D-Sprites in der Szene (Fahrer) bekommen die Tiefe des
Bodens unter sich. Hinweis am Rande: Der Desktop-Build im Spike-Ordner (`build_linux.sh`, mit Debug-Server) erlaubt Tests ohne Brille
(`analysis/sim_warp.py` simuliert die Augenbilder als Anaglyphe).

## 17. Feinschliff: Leistung, Menüs, Ton (2026-12-16)

**Nutzer-Rückmeldungen und Gegenmaßnahmen:**
- *Tiefe im laufenden Rennen zu schwach, Flackern:* Leere Zwischenbilder (50-Hz-Spiel auf 60-Hz-Takt) wurden als leere Tiefenkarte
  veröffentlicht; Fix: leere/unvollständige Frames auslassen. Tiefenkarte des vorherigen Frames (Bildpuffer-Versatz). Stärke 0,032.
- *Leinwand nicht zentriert:* Zentrierung auf den Kopf beim ersten Frame, Neu-Zentrieren mit beiden Griffen 1,5 s.
- *Menüs verschoben/überlagert:* Einzel-Ebenen für kleine Elemente erzeugten Doppelkanten (Glyphenboxen enthalten Hintergrund).
  Heute: nur eine sanft gewölbte Grundfläche, dazu ein Such-Shader (Quellpixel finden, das im Auge dort landet, nächstes gewinnt).
  Flache 2D-Menüs lassen sich nicht überzeugend in 3D heben; das echte Rennen ist der Fall, in dem das Stereo trägt.
- *Ton stockt, Bild nicht flüssig:* Messungen auf der Pico 4: `xrWaitFrame` kostet nur 8 µs; die Emulation läuft auf **einem** Kern
  (SDLThread, ca. 89 % eines Kerns), alle anderen Threads schlafen. Entscheidend ist die Auflösung: 3× → 25 fps, 2× → 42–45 fps im Rennen
  (Einbrüche = Tonaussetzer), **1× → stabile 50 fps**. Ursache ist GPU/Treiber, nicht der Spielcode.

**Maßnahmen, die Leistung gebracht haben:** XR-Performance-Level BOOST (CPU und GPU, `XR_EXT_performance_settings`),
Emulations-Thread mit höherer Priorität auf den vier schnellsten Kernen, PGXP ohne den teuren CPU-Modus (liefert genauso viele 3D-Dreiecke),
kleineres Augenbild (1280×960 statt 1832×1920), kürzere Tiefen-Suche (14 Schritte), größerer Audio-Puffer (260 ms, Geräte-Puffer 2048).
**Ohne Wirkung:** Render-Thread (`render_busy` blieb 0 %). **Standard jetzt:** nativ (1×) mit Supersampling 1,5 → stabil 50 fps im Rennen
(kurzer Einbruch nur am Rennstart); zum Schärfen testweise `PSX_INTERNAL_RESOLUTION=480` in `env.txt` (2×, aber Einbrüche).
Die Stufe „360 Zeilen" wird intern auf 2× aufgerundet, Zwischenwerte gehen nur über `PSX_SUPERSAMPLE`.

**Offen:** Schärfe (Quelle ist 512×255; besseres Filtern des Quellbilds im Shader würde ohne GPU-Kosten helfen), Einbruch am Rennstart,
echte 3D-Menüs, Netplay/Android-Start ohne `adb`, Übernahme ins Framework (generisch, mit deiner Zustimmung).

## 18. Bildschärfe: Messung und Entscheidung (2026-12-16)

Debug-Build auf der Pico 4 (`frame_perf` über `adb forward`): Im Rennen kostet die Spielszene bei 2× Auflösung **ca. 31 ms GPU-Zeit pro Frame**
bei nur ca. 300 Zeichenbefehlen (95 µs pro Befehl). Ursache ist der Fragment-Shader der Texturierung (Palette und Textur aus dem rohen
PS1-Speicher, viele abhängige Lesezugriffe, großer Überlapp), nicht die Menge der Geometrie. FSR1 (`PSX_UPSCALER=fsr1`) kostet zusätzlich GPU-Zeit
(Rennen 42–48 fps) und bringt bei 512×255 Quellpixeln wenig. **Entscheidung:** Standard bleibt nativ mit Supersampling 1,5, stabil 50 fps.
**Echter Hebel für mehr Schärfe (offen):** den Texturier-Shader für Mobile-GPUs beschleunigen (mediump, weniger Zugriffe, früheres Verwerfen),
danach 2× oder mehr.

Stand der Sitzung: Das Spiel läuft auf der Pico 4 standalone, als Kino-Leinwand mit Diorama-Stereo (Tiefenkarte aus den gezeichneten 3D-Dreiecken),
Pico-Controller als Gamepad, Ton, stabil 50 fps im Rennen. Alles liegt in `~/Projects/MicroManAndroidSpike/` (README dort), Framework-Änderungen nur
in der Arbeitskopie `fw/` (Patch `patches/fw-android-spike.patch`); `psxrecomp/` und `recomp-ui/` sind unverändert, nichts ist committed.

## 19. Texturier-Shader für die Pico beschleunigen (2026-12-18, Stand ohne Pico-Messung)

**Auftrag:** 2× Auflösung im Rennen stabil bei 50 fps (Ausgangslage Abschnitt 18: ca. 31 ms GPU pro Frame bei 2×, Debug-Messung `frame_perf`).
Die Brille war nicht angeschlossen, deshalb gibt es **noch keine Pico-Zahlen**; alles Folgende ist am Desktop und im Android-Emulator geprüft.

**Geändert (Spike-Repo `~/Projects/MicroManAndroidSpike`, Commits `b146a55`, `e34a6f0`; Framework-Arbeitskopie `fw/`, Patch `patches/fw-android-spike.patch`):**
1. `TEX_FS` (Texturier-Fragment-Shader, `gpu_gl_renderer.c`): VRAM- und Paletten-Zugriffe ohne `textureSize`-Bereichsprüfung (der rohe Spiegel ist immer 1024×512,
   die Koordinate ist schon maskiert); Ableitungen `dFdx/dFdy` nur noch, wenn ein Filter, HD-Textur oder LOD sie liest (die Bedingung ist pro Primitiv konstant,
   daher bleiben die Ableitungen im Quad definiert); Dither-Matrix ohne dynamisch indiziertes Konstanten-Array.
2. **PGXP-Tiefentest aus** (`PSX_PGXP_DEPTH=0`), stattdessen `PSX_PGXP_COLOR=1`: Das Renderer-Transport der 3D-Dreiecke (Tiefenwerte für die Stereo-Tiefenkarte) läuft auch dann,
   wenn nur Farbperspektive aktiv ist. Am Desktop gleiche Dreieckszahl (ca. 540 3D-Dreiecke pro Frame) und gleiches Bild; spart auf der Pico Tiefenpuffer-Schreibzugriffe und Tests
   (der Tiefentest ändert zudem die Zeichenreihenfolge gegenüber dem Original).
3. Messschalter: `PSX_GL_LITE=1` (Texturier-Shader auf Minimum: nächster Texel, Modulation, Maskenbit), `PSX_GLES_MINOR`, `PSX_ES_NO_DUAL=1` (Compile-Test im Emulator ohne
   Dual-Source-Blending).

**Geprüft:** Desktop-Build zeigt das Rennbild unverändert (Savestate, Sichtvergleich). Der geänderte Shader kompiliert als ESSL 3.00 im Android-Emulator (Host-GPU, ES 3.0), auch die LITE-Variante.
Pixelgleichheit gegen den alten Shader ist nicht automatisch geprüft (das Rennbild bewegt sich, kein fester Frame).

**Offen / nächster Schritt:** Pico anschließen und `analysis/pico_ab.sh` laufen lassen (Debug-APK `app/out-dbg`, ein Savestate im Rennen). Es misst `scene_gpu_ms_avg` und fps für: 2× neu,
2× alt (Tiefentest an), 2× mit LITE-Shader, 2× ohne Dithering, 1×, 1× + Supersample 1,5. Ergebnis zeigt, ob der Shader (LITE schnell) oder etwas anderes
(Überlappung, Blend, FBO-Wechsel auf der Kachel-GPU) die Zeit kostet. Weitere Kandidaten je nach Messung: `mediump` für Farbrechnung, Texturseiten-Cache, Pass-Anzahl reduzieren.

## 20. Ergebnis: Auflösung auf der Pico 4 (2026-12-19)

**Ursache der Leistungsgrenze gefunden und behoben.** Der Texturier-Shader war es nicht (Abschnitt 19): Mit auf das Minimum gekürztem Shader (`PSX_GL_LITE`) liefen 2× nur 9 % schneller
(Debug-Build, Rennen: 39,0 → 35,5 ms pro Frame). Der Engpass war die **Anzahl der Render-Pass-Wechsel** auf der kachelbasierten Adreno-GPU: `hr_end()` band nach **jedem** Zeichenstapel die
Fensterfläche (Framebuffer 0) und `hr_begin()` danach die hochaufgelöste Spielfläche wieder an, bei ca. 47 Stapeln pro Frame rund 90 Wechsel. Jeder Wechsel beendet den Pass und schreibt/lädt die ganze
Fläche (bei 2× ca. 8 MB Farbe plus Tiefe/Stencil). Das erklärt auch, warum die Kosten mit der Auflösung stiegen, obwohl der Shader kaum betroffen war.
Die Framework-Autoren kennen das Muster (Kommentar im Code zu Apples GL: „every switch ends a render pass“) und lösen es für die Spiegelflächen mit einer Warteschlange;
für den Normalbetrieb fehlte es.

**Änderung:** `PSX_GL_KEEP_FBO=1` (`hr_end()` lässt die Spielfläche gebunden; Präsentation und Swap binden das Fenster explizit). Android-Standard gesetzt. Desktop-Bild unverändert
(Hires-Screenshot geprüft).

**Messungen (Pico 4, Rennen, Release-Build, fps / Last des Emulations-Threads):**

| Einstellung | fps | Last |
|---|---|---|
| 2× ohne Änderung (Ausgangslage) | 42–48, Einbrüche | 100 % |
| 2× mit `KEEP_FBO` | 50,0 | ca. 82 % |
| 3× mit `KEEP_FBO` | 50,0 | ca. 80 % |
| 4× mit `KEEP_FBO` | 50,0 (ein Ausreißer 48,6) | ca. 82 %, kurz 96 % |

Debug-Build (GPU-Zeitabfragen, nur relativ vergleichbar): 2× Standard 39,0 ms / 25 fps; 2× Lite-Shader 35,5 ms / 28 fps; 2× `KEEP_FBO` 30,3 ms / 33 fps.

**Standard jetzt:** 3× (720p), `KEEP_FBO` an, PGXP-Tiefentest aus (Tiefe der Stereo-Karte über PGXP-Farbe), FSR1 aus.
**Offen:** Ton und Stereo im längeren Rennen mit dem neuen Standard vom Nutzer prüfen lassen; Einbruch am Rennstart; das Muster (viele kleine Stapel, ca. 50 pro Frame, je ca. 7 Dreiecke) könnte durch
stärkeres Zusammenfassen noch Last sparen. Messskripte: `analysis/pico_one.sh` (halbautomatisch, App muss vom Nutzer in der Brille geöffnet werden, weil die Pico `adb`-Starts bei offener Ansicht ablehnt).
Spike-Repo-Commits: `ee20481`, `a010afe`.
