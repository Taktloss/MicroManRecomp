# NOTES.md – Projekt-Logbuch Micro Maniacs Recomp

## Status
| Phase | Thema                       | Status       | Datum |
|-------|-----------------------------|--------------|-------|
| 0     | Vorbereitung / Docs lesen   | erledigt     | 2026-11-05 |
| 1     | Framework bauen             | erledigt     | 2026-11-05 |
| 2     | Spielprojekt anlegen        | erledigt     | 2026-11-05 |
| 3     | Lauffähigkeit               | erledigt     | 2026-11-05 |
| 4     | Netplay 2 Spieler           | in Arbeit    | 2026-11-06 |
| 5     | Multitap / mehr Spieler     | in Arbeit    | 2026-11-06 |
| 6     | Grafikverbesserungen        | in Arbeit    | 2026-11-06 |
| 7     | Später / optional           | in Arbeit    | 2026-12-13 |

Status-Werte: offen · in Arbeit · blockiert · erledigt

**VR (Pico 4) ist eine eigene Version:** Zweig `vr` = `master` plus die VR-Commits
(Bericht `docs/research/vr-pico4.md`; der Android/VR-Code liegt im lokalen Spike-Repo
`~/Projects/MicroManAndroidSpike`, wird nie gepusht). Nach jedem Merge nach `master`:
`git rebase master vr` und `vr` mit `--force-with-lease` pushen. VR-Arbeit nur auf `vr`.

## Wiedereinstieg (das Projekt ruht seit 2026-12-30)
- **Veröffentlicht:** 0.2.9 für Linux (Zip und AppImage) und Windows, ohne macOS (ginge nur über GitHub Actions): AppImage mit Ordnerwahl; seit 0.2.3 neuer erster Start, Lastanzeige; seit 0.2.2 Umschalten Original/Enhanced (F3)
  und die Strecken „Dschungeltempel“ und „Mondbasis“.
- **VR (Pico 4):** Zweig `vr-app`, dazu das Framework aus dem Fork `Taktloss/psxrecomp`, Zweig `micromaniacs-vr` (statt des Submodul-Standes). Bauen:
  `python3 tools/android_app.py build --disc … --from … --vr yes`. Im Emulator geprüft (Auspacken, Start, Menü, Weiterspielen), **auf der Brille noch nicht**.
  Als Nächstes dort: Bild im Raum, Controller, 50 Bilder je Sekunde, Ton, Weiterspielen mitten im Rennen (Abschnitt V in `TESTS.md` auf dem Zweig).
- **Urteil am Gerät fehlt noch:** Jetski, Palmenbucht und Halfpipe von Hand fahren (Gefühl, Klang), echtes Gamepad im Startmenü, Kit auf echtem Windows.
- **Ideen für später:** Schärfe in VR von selbst anpassen, offener See statt Fahrrinne, Brücken und Wände auf umgebauten Originalstrecken, Editor als Webseite,
  App ohne Videos und Musik (kleiner).
- **Nicht im Repo und nicht aus ihm herstellbar:** eigene Disc, Spielstände, der Schlüssel der App (ohne ihn lässt sich keine neue App über die alte installieren),
  eigene Strecken im Streckenordner und fertige Pakete. Pakete und Apps enthalten Daten der Disc und werden nie weitergegeben.
- **Reihenfolge zum Einlesen:** dieser Abschnitt, PLAN.md, „Offene Fragen“ unten, dann je nach Thema `docs/strecken-editor.md` oder `docs/forschung/README.md`.

## Aktueller Stand
<!-- 2–5 Sätze: Wo stehen wir gerade, was ist der nächste Schritt? -->
Phase 4 lokal fertig (2 Spieler), offen: Lobby/echtes Online (Nutzer).
Phase 5 lokal fertig: Netplay mit 3–8 Spielern ohne Desync; seit 2026-12-13
8 Spieler (zwei Multitaps) dank CD-Fix aus Fork-PR #2 (BenGlut), Tap-Pads
digital. Phase 6 lokal fertig: Grafikoptionen über eingebaute Mods,
Widescreen-Mod mmr.widescreen (Host-Wahl gilt im Netplay für alle), FSR 1.
Phase 7 (Stand v0.1.3, 2026-12-13): Smooth motion fertig (Spitzen- und
Ergebnisbildschirm-Fix), Kits für Linux/Windows/macOS per CI und Release.
Offen: erster Build auf echtem Windows (Nutzer), macOS nur von BenGlut
geprüft; Overlay-Abdeckung: Rest im Interpreter ist OpenBIOS-Kernel im RAM
und MNG-Code im Heap (~3–9k Befehle/s, Nutzen gering, Framework-Arbeit) –
Entscheidung beim Nutzer.
Strecken-Editor Teil 2 fertig (Branch strecken-editor-teil2, 2026-12-15):
Streckenordner (export/build/pack), Wände/Boden/Texturen/Ideallinie,
Blender-Add-on (tools/blender, Anleitung docs/strecken-editor.md), im Spiel
und im Netplay belegt. Vorschlag Teil 3 unter „Offene Fragen“.
Strecken-Editor Teil 3a fertig (Branch strecken-editor-teil3, 2026-12-15): größere
`.GT` per Plugin `mmr_tracks` + Paket-Ressource (Framework: Default mit size/sha256),
Grenze je Strecke gemessen (8er-Netplay, 5 Figuren) minus Figuren-Aufschlag (Datenblock, SA_BIN, Fahrerblöcke; Bienen + Lage) minus 16 KB, 3 Strecken 0,
im Spiel, Vs 8 und Netplay belegt.
Strecken-Editor Teil 3b (8 MB RAM, gleicher Branch, 2026-12-15): Plugin `mmr_ram8` + Paket
`mmr.ram8` verlegen Heap/Stack in 8 MB; `pack` setzt über der 2-MB-Grenze die Anforderung,
zweite Grenze +6 291 456. Einzelspiel, Rollback 2 Peers, Vs 8 belegt. Nicht gepusht/gemergt
(Nutzer sagte „weiter“, ohne Push/Merge zu nennen).
Strecken-Editor Teil 4 (Branch strecken-editor-teil4, 2026-12-15): unsichtbare Wände und
Hindernisse. `track.json` `blocks` (Polygon, Höhe, optional Sektion), Build zerlegt in konvexe
Stücke, je Stück ein Quader mit Kettenbaum über unsichtbare Trägerpolygone in Chunk 0;
Prüfungen (Form, eine Bodenebene, 1000 Objekte, 16 Vorfilter je Punkt). Blender: Objekte mit
`mm_block = 1`, Knopf „Als Hindernis markieren“. Belege: Einzelrennen (Halt, Gleiten, L),
Netplay 2 und 8 Peers desync 0, Heap genau um den Datenblock-Zuwachs. Anleitung
docs/strecken-editor.md „Wände und Hindernisse hinzufügen“. Gemergt und gepusht.
Strecken-Editor Teil 5 (Branch strecken-editor-teil5, 2026-12-16): sichtbare Hindernisse.
Standard sichtbar: Wände (gekachelt) und Deckel als Kopie einer Originalwand der Strecke
(`style`: Texturname oder `beleuchtet`, sonst nächste Originalwand), eingehängt in die
Rasterzelle ihres Mittelpunkts (`insert.add_to_cell`); `visible: false` = Teil 4; Höhe ≤ 3000.
Baumblätter sind vorzeichenlos (Teil-4-Grenze 0x7FFF auf 0xFFFF korrigiert). Blender: Klotz-
Vorschau, Wandstil-Menü, Sichtbar-Schalter. Belege: Einzelrennen (sichtbar, Halt wie unsichtbar),
Netplay 2 und 8 Peers desync 0, Heap genau um den Datenzuwachs. Gemergt und gepusht (2026-12-16).
Strecken-Editor Teil 6 (Branch strecken-editor-teil6, 2026-12-19): farbige, deckende Hindernisse.
Wandstil `farbe:RRGGBB`: Kopie eines deckenden Art-20-Polygons der Strecke (Gouraud-Viereck,
GPU-Code 0x38), alle Ecken einfarbig, Wände ganzzahlig nach Richtung schattiert, Kacheln
1024 × 1024. Ohne Originalwand-Stil, aber mit Farbvorlage: Standard grau. Blender: „Farbe
wählen …“ (Farbdialog), Vorschau in der Farbe. Belege unter „Teil 6: Belege“. Gemergt und
gepusht (2026-12-19).
Strecken-Editor Teil 7 (Branch strecken-editor-teil7, 2026-12-20): Fahrlinie der Computerfahrer.
`track.json` `racing_line` in Fahrtrichtung mit `id` (neue Punkte ohne), beliebig viele Punkte
(3–255; Rasterzellen speichern die Nummer in einem Byte), Altformat mit `next` bei gleicher Punktzahl weiter gültig; unveränderte Nummern →
bytegleich (41/41). Neu nummerierte Linie → Build beschriftet die Zellraster aller Sektionen
um (`line.retag`, Befund „Teil 7: Spike Fahrlinie“). `line CUE DIR` / Blender-Knopf „Fahrlinie
um Hindernisse legen“: Umweg 300 um jedes Hindernis (konvexe Hülle, kürzere gültige Seite);
`build`/`pack`/Blender-Export melden Linie durch Hindernis. Belege unter „Teil 7: Belege“.
Gemergt und gepusht (2026-12-20).
Strecken-Editor Teil 8 (Branch strecken-editor-teil8, 2026-12-20): Startplatz. `track.json`
`start` {x, y, z, angle} = Chunk 11 Knoten 0 (Anker der ganzen Aufstellung, beide Einträge;
dz bleibt). Unverändert → bytegleich. Build-Fehler: Platz in eigenem Hindernis (gleiche Ebene)
oder Wand-Box; Hinweise: >2048 von Linienpunkt 0, Richtung >90° gegen die Linie. Kein
Bodenhinweis (unzuverlässig, s. Belege). Blender: Pfeil `mm_start` mit Richtungskegel und vier
Platzkugeln, Warnung beim Export. Belege unter „Teil 8: Belege“. Gemergt und gepusht (2026-12-20).
Strecken-Editor Teil 9 (Branch strecken-editor-teil9, 2026-12-20): Deko (Variante B). Beliebige
Meshes in Blender „Als Deko markieren“ → `track.json` `decor` → nur gezeichnet, keine Kollision.
Aussehen je Fläche über das Material (`mm_tex_<textur>`, `mm_farbe_rrggbb`, `mm_beleuchtet`,
ohne = automatisch). `decor.py`: jede Fläche zweimal (beide Seiten), Kante höchstens 1024,
Einhängen in die Zelle des Flächenmittelpunkts (Sektion nach x/y, über dem Raster oberste Zelle).
Ohne `decor` bytegleich. Belege unter „Teil 9: Spike Deko“ und „Teil 9: Belege“. Gemergt und gepusht (2026-12-20).
Strecken-Editor Teil 10 (Branch strecken-editor-teil10, 2026-12-20): eigene Bilder. Blender-
Material `mm_bild_<name>` → PNG `textures/eigene/<name>.png` + `track.json` `images` (Größe nach
dem Verkleinern) → Stil `bild:<name>` für Deko und Hindernisse. `images.py`: höchstens
256 × 256, 15 Farben + durchsichtig (Median-Cut), 4 Bit, eigene Palette; Kacheln an Stellen, die
andere Originalstrecken nutzen (`ORIGINAL_TILES`, 184; `check` vergleicht mit der Disc), in beiden
Einträgen; `pack` erlaubt zusätzliche Kacheln nur dort. Ohne `images` bytegleich. Belege unter
„Teil 10: Spike eigene Texturen“ und „Teil 10: Belege“. Gemergt und gepusht (2026-12-20).
Strecken-Editor Teil 11 (Branch strecken-editor-teil11, 2026-12-20): Farbstufen je Bild (16, 16
gerastert, 256). Belege unter „Teil 11: Spike 8-Bit-Bilder“ und „Teil 11: Belege“. Gemergt und
gepusht (2026-12-21).
Strecken-Editor Teil 12 (Branch strecken-editor-teil12, 2026-12-21): Block-Paletten (je Block
64 × 64 eine 16-Farben-Palette, Flächen werden an Blockgrenzen geschnitten). Belege unter „Teil 12:
Spike Block-Paletten“ und „Teil 12: Belege“. Gemergt und gepusht (2026-12-22, 9bcf892).
Strecken-Editor Teil 13 (Branch strecken-editor-teil13, 2026-12-23): befahrbare Böden und Untergrund.
Gemergt und gepusht (2026-12-23, 5691818). Blender „Als befahrbar markieren“ → `track.json` `befahrbar` →
`drive.py`: je nach oben zeigender Fläche (≤ 60°) ein unsichtbares Trägerpolygon und ein Typ-1-Objekt; `spezial`
(normal, 3 Schanzen, tödlich) und `material` stehen im Oberflächenwort; die Sektion wählt der Build. Ohne
`befahrbar` bytegleich. Befunde und Belege unter „Teil 13: Befunde im Code“, „Teil 13: Belege“ und „Teil 13:
Spike Nähte“, Reste unter „Offene Fragen“. Anleitung docs/strecken-editor.md.
Strecken-Editor Teil 14 (Branch strecken-editor-teil14-bruecken, 2026-12-24): Brücken. Blender-Schalter „Unten offen
(Brücke)“ und „Dicke“ → `track.json` `offen`/`dicke` → `drive.py` baut jede Fläche mit mindestens 246 Platz als Platte mit
Unterseite (`+0x40`), sonst massiv. `bridge.py` rechnet die Fahrt über die ganze Brücke nach und lehnt Abkürzungen ab,
`headroom.py` lehnt zu wenig Kopfhöhe unter Originalteilen ab, `sections.py` enthält die Sektionswahl aus Teil 13. Ohne
`offen` bytegleich. Im Spiel und im Netplay (2 Teilnehmer) belegt. Abschnitte unter „Teil 14: …“, Reste unter „Offene
Fragen“, Anleitung docs/strecken-editor.md „Brücken (Teil 14)“.
Strecken-Editor Teil 15 (Branch strecken-editor-teil15-kreuzungen, 2026-12-24): Kreuzungen. Eine Brücke über einen fremden
Streckenteil bekommt von selbst eine eigene, angehängte Sektion (`ownsection.py`); der Build läuft dafür noch einmal.
`crossing.py` lehnt Abkürzungen ab und beschriftet die Zellen. Kein neues Feld. `respawn.py` passt die Rücksetzorte (Chunk 11) an eine
geänderte Fahrlinie an, `line.retag` nummeriert auch Zellen mit Bit 0 um (8df337c, ff60a8a, 2b146a8 und die Korrekturrunde nach be28b0d). Projekte mit originaler Linie
bleiben bytegleich, solche mit geänderter Linie sollten einmal neu gebaut werden. Bau, Spieltest und Doku fertig (2026-12-25), im Netplay
mit 2 Teilnehmern belegt. Abschnitte unter „Teil 15: …“, Reste unter „Offene Fragen“, Anleitung „Kreuzungen (Teil 15)“.
Strecken-Editor Teil 16 (Zweige teil16-*, 2026-12-25): Hindernisse, Start und zwei Stockwerke auf eigenen Böden. Neues Feld `boden` am Hindernis
(Blender trägt es ein); `stand.py` weiß, worauf ein Hindernis steht und in welchen Höhen es sperrt; `limit.py` setzt die Obergrenze (`zmin` im
Quader) unter Flächen darüber; `laps.py` gibt dem Spieler nach geänderter Linie jeden Knoten. Bau, Prüfung an der Disc und Spieltest
fertig. Abschnitte unter „Teil 16: …“, Reste unter „Offene Fragen“, Anleitung „Hindernisse und Start auf Brücken (Teil 16)“.
Strecken-Editor Teil 17 (Zweig strecken-editor-teil17-neue-strecken, 2026-12-26/27): ganz neue Strecken. Neues Feld `strasse` in `track.json`; `base.build`
macht aus Vorlage und Straße eine leere Grundstrecke, auf der Teil 4 bis 16 wie auf einem Original arbeiten (`trackdir.original`). Neue Dateien `road.py`,
`base.py`, `cells.py`, `course.py`, `ghost.py`, CLI `new`, in Blender „Neue Strecke …“. Im Spiel und im Netplay (2 Teilnehmer) belegt. Ein Fehler (Runde zählt
in einer Spur nicht) ist gemessen, siehe „Teil 17: Fehler“. Reste unter „Offene Fragen“, Anleitung „Ganz neue Strecken (Teil 17)“.
HD-Texturen (Branch hd-texturen, psxrecomp-Branch hd-enlarge, 2026-12-27): Das Spiel vergrößert seine
eigenen Texturen beim Spielen (2x/4x, nur im Arbeitsspeicher), Schalter im Launcher, je Spieler frei.
Anleitung `docs/hd-texturen.md`, Prüfliste TESTS.md Abschnitt K. Gemergt und gepusht (2026-12-27).

Strecken-Editor Teil 20 (Zweig strecken-editor-teil20-3d-vorschau, 2026-12-27): gemergt und gepusht. 3D-Vorschau im eigenen Editor, frei oder als Fahrt mit der Kamera
des Spiels. `project.shape` liefert Wandhöhen und Teilung des Bodens, `follow` die Körper aus Blender; `editor/raum.js` rechnet, `editor/ansicht3d.js` zeichnet.

Strecken-Editor Teil 21 (Zweig teil21-hindernisse, 2026-12-27): Hindernisse im eigenen Editor (`editor/hindernisse.js`, `obstacles.py`), Fahrlinie weicht auf neuen
Strecken von selbst aus (`trackdir.complete`), im Editor in einem Nebenprozess (`aside.py`). Vordere Wand niedrig gezeichnet, Hindernisse mit Sperre 60 (`blocks.HOLD`).

Strecken-Editor Teil 22 (Zweig teil22-bruecken, 2026-12-28): Die Straße darf über sich selbst führen (`road.Crossing`, mindestens 710 von Straße zu Straße). Obere und untere Stücke sind
getrennte Abschnitte (`base.py`, `cells.py`), Hindernisse stehen oben oder unten (`stand.py`, Feld `ebene`). `bruecke.py` hebt eine Straße an oder tauscht beide, im Editor `editor/kreuzungen.js`.

Strecken-Editor Teil 24 (Zweig teil24-originalstrecken, 2026-12-28): Der eigene Editor öffnet alle 41 Strecken des Spiels (`umbau.py`, `kulisse.py`, `bahn.py`, `editor/kulisse.js`): Hindernisse, Deko, ersetzte Texturen
(`tausch` in `track.json`), Fahrlinie von selbst (`linie: "auto"`).

## Entscheidungen
- 2026-12-27 – HD-Texturen: Grenze für zusätzliche Rechenzeit von 1 auf 3 ms je Bild angehoben (Nutzer: „ja“).
<!-- Format: Datum – Entscheidung – Begründung -->
- 2026-11-05 – Framework-Referenz-Checkout unter ~/Projects/psxrecomp (getrennt
  vom gepinnten Submodul im Spiel-Repo) – zum Testen/Bauen ohne Projekt-Pin.
- 2026-11-05 – Scaffold mit --players 8 – Multitap aktiv erst ab 5 (einfach)
  bzw. 8 (doppelt); vermeidet Neu-Konfiguration in Phase 5.
- 2026-11-05 – Scaffold im Zwischenordner, ohne Generate/Build, dann nach
  ~/Projects/MicroManRecomp verschoben; Generate + rebuild erst am Zielort –
  CMake-Builds enthalten absolute Pfade.
- 2026-11-05 – Kein Retail-BIOS (OpenBIOS), Netplay an, Lobby-Standard
  ws://netplay.retcomm.net:8765, recomp-ui + Setup-Wizard an, keine CI, kein
  GitHub-Repo, keine Boxart (nachholbar).
- 2026-11-08 (Nutzer) – Öffentliches Repo github.com/Taktloss/MicroManRecomp;
  Framework über Fork Taktloss/psxrecomp (Branch micro-maniacs), Submodul-URL
  zeigt dorthin. Release = Setup-Host-Kit ohne Spielcode (erzeugt beim ersten
  Start aus der eigenen Disc), keine fertige EXE.
- 2026-11-05 – Referenzmaterial nach docs/reference/; Video und psx-spx-Kopie
  per .gitignore ausgeschlossen (Fremdmaterial, groß).

- 2026-11-05 (Nutzer): Nichts Urheberrechtliches ins Repo. Ganz generated/
  (Spiel-C + AOT-Overlay-C, aus der Disc abgeleitet) und docs/reference/
  (Cheats u. ä.) sind gitignored – Abweichung vom Scaffold, das generated/
  committen will. Jeder Spieler stellt seine eigene Disc bereit; beim ersten
  Start fragt der Setup-Assistent danach, erzeugt generated/ lokal und baut
  neu. Folge: kein Prebuilt-/CI-Release ohne Disc. Committet werden nur
  Konfiguration/Fakten (game.toml, Seeds, Symbole, aot/overlays.json mit
  Hashes/Offsets/Dateinamen, Mods) und das Framework.
- game.toml `disc = "disc/game.cue"` (Platzhalter, disc/ gitignored); die
  Disc-Wahl des Assistenten landet in den Benutzereinstellungen. Lokal immer
  `--disc <cue>` an generate/rebuild/Spiel übergeben.
- Getestet: frischer Klon ohne generated/ baut den Setup-Host; Launcher zeigt
  "First-run setup", Disc "Needed", Generate & rebuild erst nach Disc-Wahl.

## Erkenntnisse
<!-- Technische Fakten zum Spiel/Framework, die sich bestätigt haben.
     Z.B. RAM-Adressen, Overlay-Dateien, Besonderheiten des Vs-Modus. -->

### Framework (psxrecomp @ d9605697, gelesen 2026-11-05)
- Spiel-Repo-Layout: psxrecomp/ + recomp-ui/ als Root-Submodule (gepinnt per
  Gitlink). Spielcode (game.toml, seeds/, codegen_setup.c, mods/preloaded/) im Root.
- generated/ (Spiel-C) WIRD laut Framework committet (Release-CI baut daraus).
  Disc, BIOS-Dumps, Logs, overlay_captures.json, Memory Cards bleiben gitignored.
- Ablauf: setup_project.sh (--disc) → probe_disc.py füllt game.toml, Seeds,
  catalog_identity.json → psxrecomp_cli.py generate → psxrecomp_cli.py rebuild
  (nicht nur cmake --build, sonst fehlt overlay_toolchain/).
- 3 Ausführungs-Tiers: statisch (EXE+BIOS) → native Overlays (Capture → Compile
  → Cache) → Dirty-RAM-Interpreter als Sicherheitsnetz.
- AOT-Sharding: deklaratives Profil aot/overlays.json ("psxrecomp AOT methods
  v1"), tools/aot_overlay_pipeline.py; mit "static_output" wird ein
  overlays_static.c beim Generate mitgebaut. Erst Lade-Mechanismus der Overlays
  belegen (Datei, Ladeadresse, Transform), keine Captures als Input.
- Oracle: psx-beetle (Beetle PSX, eigener Prozess, TCP 4380) vs psx-runtime
  (TCP 4370), gleiches JSON-Protokoll. Debug-Server nur in RelWithDebInfo/Debug.
- Keine printf/Logfile-Diagnose im Framework-Code (TCP-Debugserver nutzen).
- Release-Build: Standard OpenBIOS; Retail-BIOS optional.
- Netplay: -DPSX_NETPLAY=ON, Rollback Standard (Delay-Sync abschaltbar),
  Lobby-Standard ws://netplay.retcomm.net:8765. Netplay nur bei players >= 2.
  Bei Multi-Track-Disc: [netplay] require_cue, required_tracks, required_disc_fp.
  Jeder Peer braucht eigenes identisches Disc-Image (gleiche Track-Geometrie,
  TOC-Fingerprint) und denselben Release-Stand. BIOS wird beim Start abgestimmt
  (Retail nur wenn alle denselben Dump haben, sonst OpenBIOS).
- Netplay-Grafik: Dual-Raster – SW-Renderer 1x ist die Autorität (Digests,
  Rollback), OpenGL-Auflösung pro Spieler frei. Grafik-Optionen sind seit
  2026-10-24 eingebaute "host_only"-Mods (CRT-Filter, Image Filtering,
  Internal Resolution, Enhanced Audio, Rewind) → automatisch pro Spieler.
- Widescreen in Netplay: "local_view"-Mods; Cull-Margin in der gemeinsamen
  Simulation bleibt 0 (stock), nur die eigene Ansicht ist breit.
- Multitap: SIO0 unterstützt SCPH-1070 bereits – einzeln ab PSX_MAX_PLAYERS >= 5,
  doppelt (8 Pads) ab PSX_MAX_PLAYERS >= 8 (runtime/src/sio.c). Netplay mit
  >2 Sitzen erzwingt Multitap. game.toml: multitap_port.
- Grafik: perspective_texturing ist freigegeben (über PGXP-Precision-Mod);
  geometry_correction ist bekannt kaputt (Risse) und darf NICHT angeboten oder
  als Standard gesetzt werden. supersampling/internal_resolution = Spiel-Baseline,
  Spieler wählt per Internal-Resolution-Mod.

### Spielprojekt (Scaffold 2026-11-05)
- Pins: psxrecomp d9605697, recomp-ui 839a6f9, recomp-net 7a4d330,
  retcomm-rbengine 28a2a47.
- probe_disc: SLES-01921, Boot-EXE SLES_019.21 (763904 Bytes), load 0x80010000,
  entry 0x80050ED0, text 0xBA000, 648 JAL-Seeds, 2 Tracks,
  disc_fp 58b1ce19…; game.toml [netplay] automatisch gefüllt.
- Track 1: MD5 4c99e78b0218cbf75967a9a33daae8e5, CRC32 b63b5ce0.
- Generate: 1523 Funktionen (1208 via jr $ra, 71 per JAL, 5 Pointer-Tabelle,
  235 Alias-Einträge), 36 Shards, 1,92 Mio. Zeilen, Dispatch 1678 Einträge,
  generated/ = 56 MB. Warnungen nur in vendored fmt/toml11 (clang).
- Es gibt kein build.sh mehr (PLAN.md veraltet): Build =
  `python3 psxrecomp/psxrecomp_cli.py rebuild --config game.toml
  --project-root . --build-dir build-release --no-pgo`.
- Emitter-Build im Spiel-Repo: build-recompiler/ (clang, statisch).

### Erster Boot (2026-11-05, Release-Build, OpenGL, OpenBIOS)
- Start: `build-release/Micro_Maniacs__Recompiled --no-launcher --game game.toml
  --disc <cue>`. Release-Build hat keinen TCP-Debugserver (dafür RelWithDebInfo).
- Ablauf ohne Eingabe: Intro-FMV (MDEC) läuft ~3 min, dann Hauptmenü auf
  Deutsch (Herausforderung, Zeitfahren, Zweikampf, Teamzweikampf [ausgegraut],
  Optionen, Berichte, Spiel laden; "1 Spieler"). Kein Absturz in 190 s.
- Log: PAL erkannt (50 Hz), BIOS-Boot HLE (Shell übersprungen), BIOS-Kernel LLE,
  Thread-Scheduler HLE, Internal Resolution 4x, Overlay-Autocompile aktiv (gcc),
  overlay_captures.json in build-release/ (ignoriert).
- GPU laut Log: AMD Radeon RX 9070 XT (radeonsi), Panel 175 Hz – CLAUDE.md
  nennt RX 6800 XT.
- Screenshots: spectacle -b -n -a (KDE Wayland) funktioniert.

### Phase 3 – Tests (2026-11-05)
- Debugserver auch im Release-Build: `PSX_DEBUG_SERVER=1`, Port 4370 (nur
  127.0.0.1). Hilfsskript im Scratchpad (dbg.py): press/seq/shot/ram.
  `press` nimmt das PS1-Tastenwort aktiv-low (Start 0xFFF7, X 0xBFFF).
- `rebuild --cmake-extra=-DCMAKE_BUILD_TYPE=RelWithDebInfo` → build-dev/, aber
  PSX_DEBUG_TOOLS bleibt OFF (CLI setzt es). build-dev am 2026-11-08 gelöscht;
  build-release hat den Debug-Server (PSX_DEBUG_SERVER=1 --debug-port N).
- Hilfsskripte lagen im Scratchpad (/tmp) und sind nach dem Neustart weg;
  Debug-Server: pro Befehl eine TCP-Verbindung, eine JSON-Zeile.
- Start drückt das Intro weg → Sprachauswahl (X = vorgewählt Englisch) →
  Hauptmenü englisch. Ohne Eingabe landete das Spiel auf Deutsch.
- Challenge: Charakterwahl, Streckenwahl (Mice N Easy, Training), Gegner-
  Vorstellung (3D-Modelle), PRESS START, Rennen mit HUD/Zeit/Positionen,
  Race Results, "Training Round Failed", nächstes Laden – alles ohne Absturz.
- Vor AOT: dispatch_native 1,99 Mio. / interp_fallback 0,90 Mio. (~31 %).
- Erster AOT-Versuch: INTRO.BIN (3093) und SCRIPT.BIN (2) UNSUPPORTED im
  Generated-C-Audit – Heuristik lief in Daten. Behoben im Profil mit
  supplemental_entries=false für diese zwei Dateien → 12/12 auditiert.

- AOT eingebunden: CMake `GAME_OVERLAY_STATIC_C` mit absolutem Pfad
  (`${CMAKE_CURRENT_SOURCE_DIR}/generated/...`) und VOR `CODEGEN_SETUP_SOURCES`
  – dahinter wird es als Quelldatei geschluckt (Linkfehler codegen_host_*),
  relativ wird es gegen build-release/ aufgelöst.
- Nach AOT im Vs-Rennen: dispatch_native 205 427 / interp_fallback 700
  (~0,3 %); Dirty-RAM-Interpreter 24 Instruktionen. Log ohne Fehler.
- Vs-Modus: Spieler 2 per Start auf Port 2 ("1-B"), Charakterwahl geteilt,
  Streckenwahl, Gegnervorstellung (beide PRESS START), Fly-by, gemeinsamer
  Bildschirm, "POINT WIN!" – läuft. VS TEAMS ausgegraut (braucht vermutlich
  Multitap/mehr Spieler → Phase 5).
- Memory Card: LOAD GAME zeigt Slot 1-A und Slot 2 "No Micro Maniacs game data
  found". Karten liegen beim normalen Start in <Projekt>/saves/card1.mcd,
  card2.mcd (gitignored), nicht neben der EXE; Save-Eintrag
  "BESLES-01921-MANAICS" (Schreibweise vom Spiel).
  Optionen-OK speichert nicht. Speichern/Laden vom Nutzer manuell bestätigt
  (2026-11-05).
- Ton: vom Nutzer bestätigt (Intro hörbar).

### Cheats (2026-11-06)
- Nutzbar aus docs/reference/Cheats.txt nur die zwei PS1-Codes; Rest ist
  Mega-Drive ("Micro Machines"). Die Tastenkombinationen (Secret Options)
  kennt das Spiel selbst, kein Einbau nötig.
- 30065A22 nn = u8 Leben Spieler 1 (Challenge). Geprüft: Spiel setzt beim
  Challenge-Start 3; 9 geschrieben → nach verlorener Trainingsrunde "LEBEN 8".
- 80065DA0 FFFF = u16 Freischaltmaske Geheimoptionen. Geprüft: vorher leere
  Liste, danach 12 Einträge (Unlock all characters/tracks, Infinite power-ups,
  Motion blur, Slow CPUs, Tanks, Tough guys, Ultimate AI, Aussie mode, Turbo
  vs freeplay, Nanomaniacs, Super slippy), jeweils "Aus".
- Umsetzung: Paket mods/preloaded/packages/mmr.cheats (2 Features, Standard
  aus, Option Lives 1–99, Standard 9) + trusted static plugin
  mods/plugins/mmr_cheats.c (VBlank-Schreibzugriff, erst nach Spielstart;
  per target_sources in CMakeLists.txt). Nicht host_only → im Netplay gilt
  der Plan des Hosts für alle (Netplay-Grundsatz).
- Test mit Plugin: Lives=5 → RAM 5, nach verlorener Runde "LEBEN 5";
  Maske FFFF. Lokal per build-release/mods/state.toml aktiviert und wieder
  zurückgesetzt.
- Secret Options schalten echte Spielmodi frei (z. B. Turbo, Slow CPUs);
  Speichern auf Memory Card behält die Freischaltung nicht (siehe Teil 26).

### Phase 4 – Netplay (2026-11-06)
- Lokaler 2-Peer-Test: zwei Instanzen, `--net-slot 0/1 --net-bind
  127.0.0.1:7777/7778 --net-peer … --net-session-id 4242 --debug-port
  4370/4371`. Verbindung steht, 2 Spieler, Ticks gleich, desync 0. CLI
  startet Delay-Sync; Rollback per `PSX_NET_MODE=rollback`.
- Im Netplay: "mods cleared for netplay (vanilla session)" – Cheats sind im
  LAN/CLI-Netplay also aus (Host-Plan nur online mit content_negotiation).
- **BLOCKER: Intro hängt im Netplay** (Delay und Rollback, beide Peers
  identisch → kein Desync, sondern deterministischer Hänger). Erstes Video
  (24-Bit) läuft, ab dem zweiten schwarz (Nutzer bestätigt). Messung:
  - offline: MDEC dekodiert laufend (1069 Decodes), gp0_copy steigt stetig,
    zweites Video ab LBA ~975, Modus 0xC0.
  - netplay: ab Frame ~639 keine GPU-Befehle mehr; mdec_decode_count 1;
    DMA ch1 (MDEC→RAM) 20× gestartet, 19× fertig – letzter Start von
    INTRO.BIN 0x80086034 wird nie fertig (MDEC output_size 0); ch0 (RAM→MDEC)
    nur 3×. CD liest weiter dieselben Sektoren im selben Tempo wie offline.
  - Pad-Abfrage normal (beide Ports digitales Pad). Kein CD-Speed-Mod
    offline aktiv. Start im ersten Video überspringt nicht.
  - Ursache (2026-11-06, gemessen, OFFLINE REPRODUZIERBAR):
    1. Auslöser ist die Pad-Bestückung, nicht Netplay. Offline-Standard:
       Multitap an Port 1 + P1 digital, Port 2 leer. Netplay (2 Spieler):
       kein Multitap, 2 direkte Pads, als konfigurierbare DualShock im
       Digitalmodus (psx_netplay.c setzt config_capable=1). Das Spiel probt
       ab SIO-Byte ~10360 per 0x43/0x47/0x4C auf DualShock → andere
       SIO-Laufzeit → ab Frame 383 +11 376 Takte, Logo-Ende 6 Frames früher.
       (Frühere Aussage "Pads identisch" war falsch – Vergleich endete bei
       Byte 9108, knapp vor der Abweichung.)
    2. Offline-Nachstellung mit lokalem Messpatch (PSX_NPX=64: digitale Pads
       konfigurierbar; settings.toml p2_device=keyboard, multitap=false):
       Takte EXAKT wie Netplay (CD-Befehl 256 @259357412, Setloc INTRO
       @429384378) und Intro hängt genauso. Ohne Patch (2 SCPH-1080-Pads):
       Setloc @429384787, Intro läuft. Analog-Modus: Intro läuft.
    3. Netplay-Sonderpfade (Present-Verschiebung gpu.c, Interrupt-Halte-
       regeln interrupts.c) per Messschalter einzeln abgeschaltet: kein
       Einfluss auf die Takte. Mods, Renderer, STR-Modus: kein Einfluss.
    4. Mechanismus: zwischen Setmode(0xC0) und ReadS trifft noch ein
       Logo-Sektor ein; sein INT1 wird nach dem INT3-Ack zugestellt, ReadS
       "queued". Das Spiel verarbeitet den veralteten INT1 und lässt BFRD
       (Request 0x80) gesetzt. Beim ersten INTRO-Sektor zieht ein laufender
       CD-DMA sofort 1312 Bytes, dann setzt der Handler BFRD 0→0x80
       (Position 0) und der DMA liest den Sektoranfang erneut → Bild kaputt
       → MDEC 319/320 Blöcke → Spiel wartet ewig.
    5. DuckStation (src/core/cdrom.cpp) verhält sich in genau dieser Lage
       gleich (INT1 nach Ack zugestellt, Befehl wartet; BFRD löschen setzt
       Position 0). Das CD-Modell ist also nicht offensichtlich falsch.
       Offene Frage: Läuft das Intro auf echter Hardware/DuckStation mit 2
       DualShock (Analog aus)? Wenn ja, stimmt irgendwo das Timing (SIO oder
       CD) nicht mit echter Hardware überein → Oracle-Vergleich nötig
       (PCSX-Redux nicht installiert; DuckStation als Flatpak vorhanden).
  - Oracle-Abgleich PCSX-Redux (2026-11-06; ~/.local/opt/pcsx-redux, dev
    build de62106d, OpenBIOS, Interpreter, 2× DualShock digital, Lua-Logger
    für CD-Register): Intro läuft. Gleicher Befehlsablauf wie bei uns, aber:
    1. Seek-Zeit: ReadS von LBA ~185655 (Logo-Ende) nach 527 (INTRO)
       dauert in Redux ~19,4 Mio Takte (~0,57 s), bei uns ~0,45 Mio
       (13 ms). Das Framework hat für ReadN/ReadS keinen distanzabhängigen
       Seek (initial_read_delay_cycles = feste 1 Sektorperiode bei 1x).
       DuckStation (GetTicksForSeek) rechnet für diesen Sled-Seek ~0,67 s.
    2. Befehlsantwort: Redux/DuckStation erzeugen INT3 erst nach Laufwerks-
       Latenz (DuckStation 25 000 Takte mit Disc; psx-spx: GetStat Ø 0xC4E1
       = 50 401, min 0x4A73 = 19 059). Ein in der Zeit eintreffender Sektor
       (INT1) kommt zuerst, der Befehl wartet. Framework: Befehl wird sofort
       ausgeführt, irq_flag sofort gesetzt, nur INTC-Zustellung +5000
       (CDROM_IRQ_PRESENT_DELAY). Dadurch kippt die Reihenfolge.
  - Versuchspatches (nicht committet, Framework zurückgesetzt):
    Scratchpad cd_timing_experiment.patch
    * PSX_NPX_ACK (nur INTC-Verzögerung länger): hängt weiter.
    * PSX_NPX_CMDLAT=20000 (Befehl verzögert ausgeführt): offline ok,
      Netplay hängt weiter (Rennen nur verschoben).
    * PSX_NPX_SEEK=1 (DuckStation-Seek-Modell für ReadN/ReadS nach
      Setloc): Netplay UND offline Intro läuft, kein Desync, Rennen tritt
      nicht mehr auf (0 overwrites).
  - Fix (2026-11-06, vom Nutzer freigegeben, psxrecomp noch nicht
    committet): cdrom.c read_seek_cycles() nach Beetle CalcSeekTime
    (Distanz * clk/324000, min 20000; >= 2250 Sektoren +0,3 s; Motor aus
    +1 s ab LBA 0), auf ReadN/ReadS nach Setloc addiert, über
    apply_read_speed (CD-Speed-Mods wirken weiter). Standardverhalten, kein
    game.toml-Schalter (psxrecomp/CLAUDE.md Rule -1). Zähler
    read_seek_count/read_seek_cycles in cdrom_timing.
    Geprüft: Netplay und offline Intro läuft, Netplay durch Sprachwahl,
    Memory Card, Hauptmenü, Figur, Strecke bis Rennvorspann, desync 0.
  - Offene Fragen: Beetle-Zufallsanteil (0–25000) bewusst weggelassen
    (Determinismus). Beetle-Strafzeit beim Fortsetzen aus Pause und
    SeekL/SeekP (weiter seek_complete_delay_cycles) noch nicht nach Beetle.
    Befehlsantwort-Latenz (2) bleibt offen, falls weitere Probleme auftreten.
  - Netplay-Tests nach dem Fix (2026-11-06, lokal 127.0.0.1, delay-Modus):
    Zweikampf-Rennen komplett, 2 Rennen nacheinander, gemischte Renderer
    (OpenGL/Software), Verbindungsabbruch: alles ohne Desync bzw. sauber.
    Offen: Lobby über den Launcher (manuell), echtes Online, Erzwingen
    logikrelevanter Einstellungen, Cheats im Netplay (TESTS G).
  - game.toml [netplay] content_negotiation = true (2026-11-06): nötig, damit
    Cheats im Netplay gelten (sonst Vanilla-Sitzung). Direktverbindung:
    gleicher Plan → Cheats auf beiden Peers aktiv, desync 0; ungleicher Plan
    → "LAN content differs between peers", Start verweigert, nach 20 s
    zurück zur Lobby. Lobby veröffentlicht den Host-Plan (ungeprüft).
  - Boot-Plan-Lücke behoben (2026-11-06, freigegeben; psxrecomp 5fbfb0ac
    auf lokalem Branch cdrom-read-seek-timing): Lobby-Host veröffentlicht
    bios_hle/fast_boot, Gast übernimmt sie nur für die Sitzung; jeder Peer
    faltet seinen tatsächlichen Boot-Plan (call_hle, boot_skip) ins
    Content-Gate; Delay-Sync vergleicht Core-Digests pro Tick, 3 abweichende
    Ticks beenden die Sitzung ("netplay_state_desync"). netplay_status:
    core_desync, core_mismatch_ticks, core_desync_tick.
    Geprüft: Gast PSX_BIOS_HLE=0 → content_mismatch, kein Frame läuft;
    normale Sitzung Intro+Menüs+Rennen ~10 000 Ticks, 0 Abweichungen;
    write_ram nur beim Gast im Rennen → beide Seiten melden Desync bei sim
    5623 und gehen zur Lobby. Unit-Tests exit_reason/content_gate/
    bios_hle_plan ok. Lobby-Übernahme selbst ungeprüft (braucht Lobby).
  - Bekannt (Framework-Design): Während 24-Bit-Video mit aktivem MDEC
    werden keine Core-Digests erzeugt; auch das Sprachmenü (Video-
    Hintergrund) ist damit ohne Desync-Erkennung.
  - Hinweis Debug-Befehl press/set_input: Tasten active-low (0xFFFF = nichts
    gedrückt, z. B. Kreuz = 0xBFFF).
  - Weitere Videos auf der Disc: SHOWREEL.STR, 13× Figuren-STR – können
    dasselbe Rennen treffen, ungeprüft.

### Phase 5 – Multitap / mehr Spieler (2026-11-06)
- Spielerzahl geklärt: Hauptmenü zeigt "Zweikampf 1 – 8 Spieler",
  "Teamzweikampf 3 – 8 Spieler" → PAL-Version kann 8 Spieler (zwei Multitaps).
- Beitreten: In der Figurenauswahl muss jeder weitere Spieler Start drücken
  (Hinweis "START – VERBINDEN SIE SPIEL"), sonst teilen sich die Pads eine
  Figur ("Gemeinsame Controller") und die übrigen Plätze fährt der Computer.
  Start zu früh (während des Ladens der Auswahl) bricht zurück ins Hauptmenü.
  Vor dem Rennen ("START DRÜCKEN") muss jeder Spieler Start drücken.
- Framework: LAN-Sitzung mit 3+ Plätzen = Host als Hub (Slot 0 ohne
  --net-peer, Gäste wählen 127.0.0.1:7777, PSX_NET_SLOTS=N auf allen),
  architecture=host_relay. Multitap wird erzwungen (Spiel sieht ID 0x80 an
  Port 1, Pads A–D, Anzeige "1-A".."1-D").
- 3 Spieler lokal: Rennen Mice N Easy komplett, ~31 900 Ticks, desync 0,
  core_mismatch 0 auf allen drei Peers.
- BUG gefunden: Mit multitap_analog = true (Launcher-Standard, steht in
  settings.toml und wird in die Build-game.toml geschrieben) meldet Pad 1-A
  am Multitap dauerhaft 0xF3 (Konfigurationsmodus). Das Spiel schickt jedes
  Frame 43 01 / 45 / 4C an Slot A, verlässt den Modus nie → Tasten von
  Spieler 1 kommen nicht an (Menü reagiert nur auf 1-B/1-C). Mit
  multitap_analog = false läuft alles. Ursache (Spiel vs. Framework-
  Emulation von DualShock am Multitap) noch offen → gegen Beetle prüfen.
  Für den Test settings.toml + build-release/game.toml vorübergehend auf
  false (Sicherung im Scratchpad).
- 4 Spieler lokal: Rennen Mice N Easy komplett (Punkte, Sieg, Ergebnis),
  ~42 000 Ticks, desync 0, core_mismatch 0 auf allen vier Peers.
- 8 Spieler lokal (zwei Multitaps): Intro hängt wieder (schwarzes Bild, CD
  steht nach 3840 Sektoren, MDEC 1 Decode/319 Blöcke, bei Frame 748 ReadS
  nach Setmode(0xC0) "queued") – gleiches Muster wie der alte Intro-Hänger.
  Der Seek-Fix hat das Zeitfenster nur verschoben; die längere Pad-Abfrage
  mit zwei Taps trifft es erneut. Echte Ursache vermutlich die fehlende
  Befehlsantwort-Latenz: Beetle (cdc.cpp) führt Befehle erst nach
  10500+rand(0..3000)+1815 Takten aus, verschiebt sie weiter, solange ein
  Sektor-IRQ noch nicht quittiert ist (CDCReadyReceiveCounter), und stellt
  asynchrone IRQs (AsyncIRQPending) erst nach der Quittierung zu. Das
  Framework führt Befehle sofort aus. Nutzer: 8 Spieler nicht nötig.
  Offen: Framework-Fix nach Beetle (braucht Zustimmung); dieselbe Lücke
  kann auch mit weniger Spielern unter anderen Pad-/Zeitbedingungen
  auftreten.
- Nachstellung (2026-11-06): Hänger auch mit 5 Spielern (beide Taps aktiv).
  Vergleich Frame 740–748: 4 Spieler → Setloc, Setmode(C0), ReadS sofort
  ausgeführt, Intro läuft (167 Decodes). 5 Spieler → zwischen Setmode und
  ReadS kommt noch ein Logo-Sektor (INT1), ReadS "queued", Intro hängt.
- 8 Spieler zusätzlich: einmal Stillstand aller Peers bei Tick 877
  (stall=wait_confirm), dann "other player left" (Logs scratchpad/logs8).
  Nicht weiter verfolgt (8 Spieler nicht nötig).
- Analyse gegen Beetle cdc.cpp: Befehlsverzögerung allein erklärt es nicht
  (mit Beetle-Latenz wäre das Fenster eher größer). Unterschied im
  Datenpfad: Beetle kopiert den Sektor NUR beim Schreiben von BFRD (0x80)
  in den DMA-Puffer (und nur, wenn der leer ist); neue Sektoren landen im
  Sektorpuffer und sind erst nach dem nächsten 0x80 lesbar. Das Framework
  lädt bei gesetztem BFRD neue Sektoren automatisch nach (load_data_fifo(0)
  bei Zustellung und DMA-Fortsetzung) → laufender DMA zieht 1312 Bytes vom
  ersten INTRO-Sektor. Versuch "kein Auto-Nachladen" (nur Testschalter):
  Spiel hängt schon vor dem Intro (Framework-DMA-Modell setzt das
  Nachladen voraus). Echte Lösung = CD-Datenpfad (BFRD/DMA) nach Beetle
  umbauen – größerer Framework-Eingriff, betrifft alle Spiele.
- Entscheidung Nutzer (2026-11-06): auf 5 Spieler begrenzen (players = 5 in
  game.toml, MAX_PLAYERS 5 in CMakeLists.txt). Unter 5 gibt es im Framework
  keinen Multitap (sio.c: PSX_MAX_PLAYERS >= 5), mit 8 werden zwei Taps
  benutzt (Hänger). Mit 5: ein Tap an Port 1 (1-A..1-D) + Pad an Port 2.
  Geprüft: Intro läuft mit 5 Spielern (451 Decodes, ReadS sofort), Rennen
  mit 5 Spielern ~5 min, desync 0, core_mismatch 0. CD-Datenpfad-Umbau
  bleibt offen (Framework).
- Aufgehoben 2026-12-13: Fork-PR #2 (BenGlut, "cdrom: start a queued
  command after the ack, not inside it") behebt die Ursache – ein während
  eines unquittierten INT geschriebener Befehl startete synchron in der
  Quittierung; jetzt 2000 Takte danach (wie Beetle CDCReadyReceiveCounter /
  DuckStation UpdateCommandEvent). players = 8, MAX_PLAYERS 8.
- multitap_analog-Ursache (2026-11-06): Mitschnitt mit DualShock an Tap:
  Spiel schickt direkt an Slot A 43 01, 45, 4C, 47 und nie 43 00; im
  Sammelmodus nur 42 pro Slot (kein versteckter Exit). An direkten Ports
  läuft die volle Folge (43 01, 45, 4C 01, 47, 4C 00, 46 00, 46 01, …) und
  endet. Abweichungen der Framework-Antworten (sio.c, modern SM) von Beetle
  (frontio.c DualShock):
  * 45: Framework 03,<analog>,01,02,01,00 – Beetle 01,02,<analog>,02,01,00
  * 46 Index 1: Framework wie Index 0 (00,01,02,00,0A) – Beetle 00,01,01,01,14
  * 47 Index ≠ 0: Framework 00,02,00,01,00 – Beetle nur Nullen
  * 4C Index 1: Framework 04 – Beetle 07
  Ob diese Abweichungen den Abbruch am Tap auslösen, ist noch nicht
  bewiesen (Fix + Test nötig, Framework → Zustimmung).
- Fix (2026-11-06, Nutzer freigegeben, psxrecomp sio.c, nicht committet):
  Antworten 45/46/47/4C nach Beetle (45-Layout, Index-abhängige Tails für
  46/47/4C im modernen Zustandsautomaten; Legacy-Pfad unverändert). Neuer
  Unit-Test sio_dualshock_config_replies_test ok; rumble/jogcon/negcon-
  Tests ok. 2 Spieler direkt: Intro 457 Decodes, Menü, desync 0.
  Ergebnis am Tap: Antworten jetzt Beetle-gleich, Schleife bleibt. Voller
  Mitschnitt: Erste Einrichtung (Slot A über Tap-Methode 1) läuft komplett
  inkl. 43 00. Sobald der Tap im Sammelmodus ist, startet das Spiel eine
  zweite Einrichtung: 43 01, 45, 4C 00, 47 01 je einmal pro Frame, nie
  43 00. Ursache offen (Spielcode/libpad oder Tap-Verhalten) → bräuchte
  Disassembly oder Oracle mit Multitap+DualShock (DuckStation/Redux).
- Entscheidung: game.toml [controller] multitap_analog = false (Tap-Pads
  digital). Achtung: settings.toml des Launchers überschreibt game.toml;
  steht dort true, ist Pad 1 am Tap wieder tot. Netplay übernimmt den
  Host-Wert (match_caps.multitap_analog).

### Phase 6 – Grafik (2026-11-06)
- Vorhandene Optionen (Framework, eingebaute Mods, alle "host_only" = pro
  Spieler, nicht im Netplay-Abgleich): Internal Resolution (Native…8K,
  Mod-Standard 4x), Image Filtering (Glättung, Texturfilter Nearest/Bilinear/
  xBR, FMV-Filter, Dithering Aus/Native/Fein), CRT-Filter, Post Processing
  (FXAA, Bloom, .pfx-Shader), PGXP (perspektivische Texturen).
- Vergleich vom selben Rennen-Savestate (Mice N Easy, OpenGL): Dithering aus
  wirkt (238k Pixel leicht verändert, Muster weg), perspective_texturing
  ändert nur große Bodenflächen leicht, Bilinear/xBR wirken. Keine Artefakte.
- Standardwerte: game.toml bleibt originalgetreu (4:3, keine Filter, kein
  PGXP); Verbesserungen wählt der Spieler über die Mods. geometry_correction
  bleibt aus/verborgen (Framework: bekannt kaputt, Risse).
- FSR 1 (mit Zustimmung generisch ins Framework, psxrecomp uncommittet):
  EASU als Present-Modus (nur wenn das Bild kleiner als die Ausgabe ist),
  RCAS als erste Post-Stufe. Mod Image Filtering: Option "upscaling"
  (default/off/fsr1) und "fsr_sharpness" (0–100, Std. 90); game.toml
  `[video] upscaler`/`fsr_sharpness`; Debug-Befehl `upscaler`. Pro Spieler
  (host_only, rein visuell). Wirkt nur bei niedriger Internal Resolution
  (1x/2x); bei 4x greift es nicht (nichts hochzuskalieren). Verstärkt das
  PS1-Dithermuster → mit Dithering Aus empfohlen. GL-Test gl_fsr 21/21.
- Widescreen: game.toml `[video] aspect_ratio` allein wirkt nicht mehr
  (Widescreen gehört seit S1 dem Mod-Katalog). Neues Paket mmr.widescreen
  (mods/preloaded/packages, Plugin mods/plugins/mmr_widescreen.c): setzt bei
  Aktivierung 16:9 oder "An Fenster anpassen"; Framework rendert native-wide.
  game.toml `[widescreen] gte_game_mode = true` nötig, sonst wird das Rennen
  als 2D-Szene erkannt und 4:3 mit Rändern gezeigt (game_mode 0).
- Fehlende Polygone am Rand (gelöst): Die Boden-/Strecken-Renderer im EXE
  (0x8001b6xx–0x8001eexx, 8 Funktionen) lesen die SXY-Wörter per mfc2,
  verknüpfen sie mit AND und verwerfen das Polygon bei `and mask 0xF3008600;
  bnez` (alle X < 0, alle X ≥ 512 oder alle Y außerhalb). Neue generische
  Cull-Art im Framework `[widescreen.cull] sxy_read_sites`: ein gelesenes X
  im aufgedeckten Band [-m,0) gilt als 0, in [W,W+m) als W-1; sonst
  unverändert, bei 4:3 (m=0) Identität. game.toml: 60 mfc2-Stellen,
  clip_edge_width = 512. Geprüft: Akkumulator nach dem Branch tot, keine
  weiteren Fold-Stellen im EXE, keine in den Overlays (Maske fehlt dort).
  A/B im selben Bild (Debug ws_margin 0 vs. 85): schwarzer Anteil im linken
  Rand 22,8 % → 2,2 %. Bei 4:3 ohne Mod x_margin 0.
  Nur Zeichnen betroffen (Polygonliste), Spiellogik unverändert; im Netplay
  gilt die Seitenverhältnis-Wahl des Hosts für alle → deterministisch.
  Alte Savestates passen nach dem Rebuild nicht mehr (Ausführungsprofil).
- Vs-Ausscheiden: Zurückfallender Spieler schied auf Mice N Easy am unteren
  Rand innerhalb des 4:3-Bereichs aus – Ausscheidegrenze bleibt die des
  Originals (Logik unverändert). Im breiten Bild sieht man seitlich mehr
  Strecke → betrifft den Bildausschnitt im Vs → Netplay-Grundsatz: Plugin
  ohne netplay-Klasse, Host-Plan gilt für alle.
- Netplay-Tests (2 Peers lokal, zweiter Peer aus build-release/peerB mit
  eigener mods/state.toml):
  - "local_view": mit content_negotiation = true trotzdem im Plan-Abgleich →
    content_mismatch (Framework zählt local_view-Features im Direkt-Modus mit).
  - "host_only" (Test): Host 16:9, Gast 4:3, ganzes Vs-Rennen desync 0 –
    technisch möglich, verletzt aber den Grundsatz → verworfen.
  - Endgültig (ohne Klasse): beide 16:9, ganzes Vs-Rennen bis Ergebnis,
    desync 0; Host 16:9 + Gast 4:3 → Sitzung startet nicht (content_mismatch).
- **Anzeigen am Rand (2026-12-29):** Runde, Zeiten, Fähigkeit, Namen und Gesichter sitzen im breiten Bild am Bildrand statt im 4:3-Bereich.
  - `0x80099A00` (GAME.BIN) malt die Anzeigen des Rennens, je Spielart (Bits 6–8 von `0x80065A10`) mit einer Funktion: 0 Vs `0x800B8060`,
    1 Vs Teams `0x800B82C8`, 2 Herausforderung `0x80086570`, 3 Zeitfahren `0x800B72B8`, 4 (Zeit läuft ab, Zähler) `0x80085EC8`. Danach folgt immer `0x80023690`.
  - Paketspeicher: `0x80068AFC` zeigt auf das nächste freie Paket. Alles zwischen den beiden Einsprüngen ist Anzeige (`mods/plugins/mmr_hud.h`).
    `mmr_widescreen.c` nennt dem Renderer für jedes Teil den Rand (`psx_mod_anchor_hud_primitive`). Die Pakete im RAM bleiben, wie sie sind.
  - Gemeldet wird erst beim Einsprung von DrawOTag (`0x8004E104`): Der Renderer vergisst eine Meldung nach zwei VBlanks, ein langsames Bild braucht länger.
  - Das mittlere Viertel bleibt stehen: Bei genau zwei Spielern malt `0x80098A90` eine mittige Punkteleiste, die sonst zerreißt.
  - Mittige Meldungen, Countdown, Pause und Menüs malt das Spiel außerhalb davon, sie bleiben in der Mitte.
  - Neue Einsprungpunkte in game.toml ändern den erzeugten Code: Savestates aus älteren Bauten laden nicht mehr, Speicherkarten und Rekorde schon.

### Disc
- Redump-Dump, 2 Tracks: Track 1 MODE2/2352 (Daten), Track 2 AUDIO.
  → für Netplay: require_cue = true, required_tracks = 2.
- PAL → 50 Hz.

### Phase-1-Build (Framework ~/Projects/psxrecomp @ d9605697)
- Fedora-Pakete (dnf) zusätzlich zur README nötig/empfohlen:
  - vorhanden: gcc-c++, cmake, ninja-build, python3, pkgconf, git,
    SDL3-devel 3.4.18 (System-SDL3 wird genutzt), zlib-ng-compat-devel,
    libglvnd-devel (reicht für OpenGL), vulkan-headers, vulkan-loader-devel,
    openssl-devel, libcurl-devel
  - nachinstalliert (2026-11-05): glibc-static (Pflicht für Test-Fixtures: fixture_link.py liest
    libc.a, sonst werden libc-Funktionen zu abort()-Stubs → rc=-6),
    glslc (Vulkan-Shader; ohne → Vulkan nur Software-Stub), ccache (optional)
- Recompiler: 0 Warnungen. Runtime-Binary heißt runtime/build/PSXRecomp
  (Target psx-runtime). 1 Warnung, nur in third_party/stb_image.h (GCC-Fehlalarm).
- regen_bios OpenBIOS: EMIT OK, 651 Funktionen, 4 übersprungen (Datenwörter
  bei 0xBFC095F8/0xBFC22674/0xBFC227D4/0xBFC227E4); Ausgabe byte-identisch
  zum committeten generated/ → reproduzierbar.
- Build schreibt in getrackte Dateien unter overlay_toolchain/ (Staging,
  compiler.txt → /usr/bin/gcc). Nie im Framework committen.
- `PSXRecomp --help` gibt keine Hilfe aus, sondern startet die Runtime.
- ctest (161 registriert): Upstream-CI führt ctest NICHT aus (nur BIOS-Stamps,
  CLI-Release). Fehlschläge:
  - durch glibc-static behoben: dma_gpu_list_cpu_hold,
    syscall_change_thread_self, syscall_closed_thread_context
  - weiter rc=-6, aber Upstream-Drift (Fixture stellt neue Mod-Seams nicht
    bereit): interp_cop0_read_sample (psx_mod_immediate_patch),
    interp_refused_game_text (psx_mod_try_function_replacement)
  - Upstream-Drift (Tests passen nicht zum Quelltext / Harness-Linkfehler):
    bios_module_build (undefined g_psx_func_override_hook), overlay_segment_keys
    + overlay_segment_gate (undefined psx_mod_memory_address),
    bundled_release_layout (package_title_release.sh statt package_game_release.sh),
    mod_owned_display_controls, frame_interpolation_flip_source,
    gl_internal_scale_guards, native_wide_line_batching,
    overlay_candidate_capacity, aot_overlay_discovery
  - compile_overlays_static_tail: Fehler verschwand nach Runtime-Build
    (Codegen-Hash-Header fehlte vorher).
- Upstream-Commit 2026-11-05 "Expose dithering in the Image Filtering mod" –
  Dithering ist abschaltbar (relevant für Phase 6).

### Host
- Nobara, vorhanden: dnf, gcc/g++, clang, cmake 4.3.0, ninja, python 3.14.8,
  pkg-config, git.

### Speicherkarte / RAM-Adressen
| Adresse | Bedeutung | Quelle (Cheat-Code, Debugger, ...) | bestätigt? |
|---------|-----------|------------------------------------|------------|

### Overlays
| Datei auf Disc | Ladeadresse | Wann geladen | nativ kompiliert? |
|----------------|-------------|--------------|-------------------|
| (kein Code in der EXE) | – | – | EXE enthält bei 0x80084B40 nur das Header-Wort 5; echte EXE-Bytes enden bei 0x8006FF9C, darüber BSS (korrigiert 2026-11-08) |
| MANIACS/BIN/INTRO.BIN (84352) | 0x80084B40 (Slot 0) | Intro/FMV | AOT (35 Fkt., supplemental_entries=false) |
| MANIACS/BIN/FRONTEND.BIN (44288) | 0x80084B40 (Slot 0) | Hauptmenü | AOT |
| MANIACS/BIN/GAME.BIN (247840) | 0x80084B40 (Slot 0) | Rennen | AOT (im Rennen im RAM bestätigt) |
| MANIACS/BIN/CHARSEL.BIN (32024) | 0x80084B40 (Slot 0) | Charakterwahl | AOT |
| MANIACS/BIN/TRACKSEL.BIN (124328) | 0x80084B40 (Slot 0) | Streckenwahl | AOT |
| MANIACS/BIN/TOURNSEL.BIN (88800) | 0x80084B40 (Slot 0) | Turnierwahl | AOT |
| MANIACS/BIN/SCRIPT.BIN (87528) | 0x80084B40 (Slot 0) | Story/Texte | AOT (33 Fkt., supplemental_entries=false) |
| MANIACS/BIN/MEMOIRS.BIN (50456) | 0x80084B40 (Slot 0) | Memoirs | AOT |
| MANIACS/BIN/PRERACE.BIN (29976) | 0x800C1B60 (Slot 1) | vor dem Rennen (mit GAME) | AOT + Komposition GAME+PRERACE |
| MANIACS/BIN/RESULTS.BIN (14488) | 0x800C1B60 (Slot 1) | Ergebnis (mit GAME) | AOT + Komposition GAME+RESULTS |
| MANIACS/BIN/DOB_BIN.MNG (32 Module), SA_BIN.MNG (12 Module) | Heap, wechselnd (z. B. SA 0x8019B21C…, DOB 0x801AB668) | Rennen | nein – MUNG-Container, je Eintrag ein Datenblock = Code-Modul; gelinkt für 0x800C9880, beim Laden nur J26 (j/jal ins Modul) relokiert; interpretiert (~4k Befehle/s) |

Overlay-Belege (SLES_019.21): Tabelle 0x800689B8, 16-Byte-Records {slot, BIN*,
MNG*, id}; Slot-Basistabelle 0x8006331C = [0x80084B40, 0x800C1B60]; Loader-Code
0x80047444..0x80047A68. Dateien werden komplett inkl. 8-Byte-Header (u32 id, 0)
geladen. Daten-Track-SHA256 ddfdbf86…a62166.

### Strecken-Editor – Belege (ab 2026-12-14, Branch strecken-editor-teil1)

Werkzeug: `tools/mmtrack/` (Plan `docs/superpowers/plans/2026-12-14-strecken-editor-teil1.md`).

**Disc-Inventar (PAL SLES-01921):**
- `MANIACS/TRACK/` enthält 41 `.GT` (Strecken, 370–1894 KB, Größen sind Vielfache von 2048)
  und 37 `.TT` (je 51200 Bytes), alle lückenlos hintereinander (LBA 190167–217778).
- Nach keiner Datei ist freier Platz. Eine geänderte Strecke kann per Disc-Overlay also
  höchstens so groß werden wie das Original (Rest wird aufgefüllt).
- `disc_sha256` für Mod-Ziele = SHA-256 der Daten-Track-Datei
  (psxrecomp `runtime/include/disc_content_hash.h`). Wert dieser Disc: `ddfdbf86…a0d62166`.

**Lade-Weg (statisch gelesen im EXE, belegt am Code, noch nicht am laufenden Spiel):**
- `0x80028D90` lädt die Strecke:
  - Name über `0x8002FDD0(track & 0x3F, …)`, dann `sprintf` mit `"\MANIACS\TRACK\%s.GT;1"`
    (String `0x800634C0`),
  - danach Laden über `0x8002BF70(pfad, 0, 0x8006512C, modus)`.
- Die `.TT` wird dort ebenfalls geladen (`0x800634F4`), aber nur wenn Bits 6–8 von
  `*(0x80065A10)` == 3 sind. Ziel ist `0x800761A4`.
- `0x8002BF70` sucht die Datei mit `0x80046DCC(&CdlFILE, pfad)`. Signatur und Nutzung
  ({pos, size} auf dem Stack, Größe auf Sektoren gerundet) entsprechen Psy-Q `CdSearchFile`.
  Das Spiel nimmt **Ort und Größe aus dem ISO-Verzeichnis**, keine eigene Tabelle.
  Ein Overlay mit Originalgröße passt dazu.
- Offen: ob die Ladegröße eine Heap-Grenze hat (Modus 3 = gestreamt über den
  Handler bei `0x8006512C`). Erst relevant, wenn Strecken größer werden sollen.

**Mod-Weg im Spiel belegt (2026-12-14, `python3 -m tools.mmtrack pack`):**
- Mice N Easy (erste Challenge-Strecke) = `RATMAZE1.GT`. Belegt über den RAM: Chunk 9
  liegt im Rennen bei `0x80190BD4`, identisch in beiden MUNG-Einträgen. Chunk 0 und 13
  fanden sich nicht wörtlich im RAM, sie werden beim Laden vermutlich umgebaut.
- Test-Mod: alle Polygonfarben in Chunk 0 rot, als `disc_user`-Overlay (`offset = lba*2048`,
  aufgefüllt auf die Originalgröße), Ordner nach `build-release/mods/installed/`, Feature
  in `mods/state.toml` eingeschaltet. Im Rennen sind die Krümel-Decals und die Wandkanten rot,
  ohne Mod braun bzw. grau. Boden und Wandflächen bleiben unverändert, kommen also aus
  anderen Daten (Kandidat: Chunk 13, Plan Aufgabe 7). Der Mod-Weg funktioniert.
- Netplay (LAN, Delay, `content_negotiation = true`):
  - Beide Peers mit demselben Paket: Sitzung startet, beide zeigen die rote Strecke,
    Rennen ~25 s mit Gas, Tick 5554, desync 0, core_desync 0.
  - Gast ohne Mod: „LAN content differs between peers“, `stall=content_mismatch`, kein
    Frame läuft. Der Mod wird also für alle erzwungen.
- Hinweis zu Farben: Bei Polygonen mit einer Farbe pro Ecke (kind 16/20/24/28) liegt die
  letzte Farbe nicht im Farbblock, sondern in einem Füllfeld der Ecken (mm_model.py).
  `gt.py` lässt Datensätze nicht mehr wachsen, sondern meldet einen Fehler.

**Chunk 9 = KI-Ideallinie (belegt 2026-12-14):**
- 20 Bytes je Knoten `{s16 x,y,z, u16 a, u16 next, s16 b, u32 distance, u16 w1, u16 w2}`,
  in beiden MUNG-Einträgen aller 41 Strecken gleich.
- `next` ist der Folgeknoten. Bei jeder Strecke bilden die Knoten einen Kreis.
- `distance` ist die Strecke ab Start, Knoten 0 trägt die Rundenlänge. Bei RATMAZE1 ist
  Knoten 1 bei 1378, das entspricht dem Abstand von Knoten 0 zu 1.
- Änderungstest per RAM, Savestate im laufenden Rennen, Chunk 9 liegt bei `0x80190D1C`
  und wird direkt benutzt. Fahrerpositionen: s16 x,y,z bei `0x801694FC + i*0xC38`
  (nur in diesem Lauf, der Heap ändert sich mit den Gegnern).
  - Knoten 6–8 (untere Gerade, y 6537) um +500 in y verschoben: KI-Fahrer dort im Mittel
    bei y 6903 statt 6550, höchstens 7079.
  - Gleiche Änderung an Chunk 11: keine Wirkung (6549 gegenüber 6550).
- `a` (0/1) und `w2` auf den Knoten 5–8 geändert (a=0 bzw. w2=24576): keine messbare
  Wirkung in 20 s (bei w2 streut die KI etwas enger, nicht eindeutig).
  - `b`: fast immer -1, nur bei NURSERY Knoten 28 (→30) und RATMAZE2 Knoten 1 (→2) eine
    Knotennummer. Vermutlich eine Abzweigung, nicht belegt.
  - `w1` ist immer 4096.
  - Die Felder bleiben unbenannt (`gt.RacingNode`).

**Strecken-Editor Teil 7: Spike Fahrlinie (2026-12-20, RATMAZE1, Mod-Weg, offscreen):**
- **Zellraster je Sektion (belegt im Code und im Spiel):** Der Sektionskopf trägt ein zweites
  Raster: Zellbreite/-höhe u16 `+0xB0/+0xB2`, Spalten/Zeilen u16 `+0xB4/+0xB6`, Offset u32
  `+0xB8` (ab Sektionsanfang) auf `Spalten × Zeilen` Datensätze zu 8 Bytes (zeilenweise).
  Lage: lokal = M·pos/4096 + T (`+0x3C` Matrix, `+0x50` s32 ×3) + `+0xBC` (s16 ×3); Zelle =
  lokal / Zellgröße (`0x800276AC`). RATMAZE1 Sektion 1: Ursprung (4718, 5767), Zelle 525,
  20 × 10.
- Datensatz: Byte 0 Flags (Bit 0 = keine Fahrbahn, `0x8002963C` liefert dann 0, schreibt den Punkt aber trotzdem nach `*a1`), Byte 2 =
  **Nummer des Linienpunkts, auf den man in dieser Zelle zufährt** (0xFF = keiner), Rest offen.
  Der Fahrer speichert den Datensatz unter seinen Füßen (`racer+0x2E0`, `0x800940DC`).
- KI-Fortschritt (`0x8008FA38`): Punkt aus der Zelle unter dem Fahrer; nur wenn er `next` oder
  `b` des aktuellen Punkts ist, rückt die KI weiter. Fahrerstruktur: aktuelle Punkte u32 bei
  `racer+0xCC/+0xD0/+0xD4/+0xD8` (im 0xC38-Slot ab Position: `+0x8E8…`).
- Folge: **Punkte einfügen ohne Zellen umzubeschriften bricht die KI** (Fahrer pendeln am Start
  oder hängen an Punkt 0 fest; belegt mit Einfügen hinter Punkt 0, 1, 2; „ans Ende hängen und
  über next einhängen“ hängt an Punkt 0). Einfügen hinter Punkt 6 lief nur zufällig.
  Löschen (Punkt 1, Punkte 7+12) lief auch ohne Umbeschriftung.
- **Mit Umbeschriftung klappt es:** Zellen eines Abschnitts A→B werden dem nächstgelegenen
  neuen Teilstück zugeordnet (Nummer = dessen Endpunkt), danach neue Nummern. Variante mit
  17 Punkten (2 Zusatzpunkte am Start, Umweg mit 2 Punkten 300 neben einem 400er-Klotz,
  Punkt 7 im Klotz gelöscht): KI fährt ganze Runden über alle Punkte, am Klotz nur auf der
  Umweg-Seite (y 7050–7250, Linie 7037, Klotz bis 6737), 0 Messpunkte im Klotz.
  Netplay 2 Peers mit diesem Mod: desync 0, core_desync 0 (1500 Ticks).
- Abstand 300 reicht: die KI weicht am Umweg bis etwa +200 von der Linie ab.
- **Zellen mit Bit 0 zählen beim Umnummerieren mit (belegt, 2026-12-25):** Das Spiel liest ihre Punktnummer auch: `0x8002963C` schreibt sie
  vor der Prüfung von Bit 0, `0x8008FA38` (Fortschritt, Ausscheiden) und `0x80036580` (Rücksetzen) nehmen sie. Bis 8df337c ließ `line.retag`
  sie aus, nach neuer Nummerierung nannten sie falsche Punkte.
  - Daten: Zellen mit Bit 0 und Bit 5 (die ausscheiden lassen) und Nummer über 0 nennen auf den 41 Strecken zu 97–100 % den nächsten Punkt oder
    dessen Nachbarn. Reine Füllzellen (Byte 0 = 1) nennen meist nur eine feste Zahl.
  - Im Spiel (ROLLERCO mit Testbrücke, zwei Stellen, 50 und 450 neben der Linie): Original 10 Fahrten, keine scheidet aus, der Punkt
    der Figur rückt auf so einer Zelle weiter. 8df337c: alle 8 Fahrten auf die Zellen scheiden aus. Korrigiert: 9 Fahrten, keine.
  - Eine eigene Brücke übernimmt die Nummern am Fuß ihrer Rampen; auf ROLLERCO waren deshalb auch 11 Zellen ihres Abschnitts falsch.
- **KI und Hindernisse:** Mit der Originallinie blieben die KI-Fahrer an einem sichtbaren
  400er-Klotz (Höhe 600) an der Kante hängen (x ≈ 10200), statt hindurchzufahren.
- Chunk 20 (64 B je Eintrag, Getter `0x80029330` = `Tabelle[i*64 + j]`) gehört **nicht** zur
  Linie: nur auf RATMAZE1 und einer weiteren Strecke gleich viele Einträge wie Punkte.
- Alle 41 Strecken: Rasterwerte außer 0xFF liegen unter der Punktzahl (Prüfung per Skript).
- Testwerkzeuge: `.superpowers/tools/t7run.sh`, `t7slotrun.sh`, `t7drive.py`, `t7slot.py`,
  `t7retag.py`; ohne Monitor mit `SDL_VIDEODRIVER=offscreen`.

**Chunk 11: Rücksetzorte (belegt im Spielcode, in den Daten aller 41 Strecken und im Spiel, 2026-12-24):**
- 20 Bytes je Eintrag: s16 x, y, z; s16 dx, dy, dz (4096 = 1,0); u32: untere 24 Bit Streckendistanz, oberes Byte **Aufstellung**
  (Tabelle `0x8006544C`, 8 Plätze {s16 daneben, s16 voraus, u16}); s16 `+0x10` **größter Weg geradeaus**; 2 Bytes Füllung (0xCDCD).
- **Regel (Einzelrennen, `0x800B0628`):** Fahrer `+0x230` ist die Distanz jetzt (Distanz des Punkts voraus minus Abstand dorthin,
  `0x8002958C`), `+0x234` die größte der Runde (`0x8008FC0C`). `0x8002A4B0` nimmt den letzten Eintrag mit Distanz ≤ `+0x234`. Die Figur
  kommt an dessen Ort, um min(Rest, `+0x10`) geradeaus verschoben, dazu der Platz der Aufstellung (`0x800A1C64`, `0x8002A2C8`).
  Danach zählt `+0x230`/`+0x234` ab dort weiter. Höhe = z des Eintrags. Der letzte Eintrag wird über die Distanz nie gefunden.
- **Duell (`0x800B0510`):** Alle starten am selben Eintrag neu, ohne den Weg geradeaus.
- **Eintrag 0** ist der Start, der **letzte** der fliegende Start im Zeitfahren (`0x800A3540`).
- Module einzelner Strecken (DOB_BIN.MNG) sprechen Einträge über ihre Nummer an (`0xAE9C`, `0x1224C`, `0x1D8F8`): Anzahl und
  Reihenfolge nie ändern.
- Nachgerechnet: 14 Rücksetzorte aus Aufgabe 6 auf 12–14 Einheiten genau.
- Daten: beide MUNG-Einträge gleich; Distanzen steigen; Einträge liegen im Mittel 55 neben der Linie. LASER und FROZENPO schalten mit einer
  Distanz über der Runde den vorletzten Eintrag ab.
- Steuert nicht die KI-Linie, nicht Zeit oder Rundenzählung.
- **Build (`respawn.py`, seit Teil 15):** Bei geänderter Fahrlinie bekommen Einträge an der neuen Linie nur ihre neue Distanz, die übrigen
  rücken auf die Linie. Ohne geänderte Linie bleibt der Chunk bytegleich; liegt etwas Eigenes auf einem Eintrag, gibt es einen Hinweis.
- 29 der 753 Originaleinträge erfüllen die Regeln für einen sicheren Platz selbst nicht (BATHROOM 15, RUNONCAR 7 …). Als verdorben gilt ein Eintrag
  deshalb nur bei einem Mangel, den er im Original nicht hatte.
- 52 Einträge auf 12 Strecken hängen mehr als 500 über dem Boden (FROZENPO 13 von 15, je 507). Das Spiel lässt die Figur dort fallen, der Build
  prüft deshalb den Boden darunter. Ein Hindernis zählt dabei wie im Vorfilter `0x8008A1FC`: für Füße von 1960 über seiner Oberkante bis 245
  unter seinem Boden. Liegt es noch tiefer (RUNONCAR 4, FLYONBEE 8: Straße über 3600 über der Oberkante), gibt es richtig keinen Hinweis.
  Im Spiel belegt (offscreen, RUNONCAR Eintrag 4, Straße z -4350): Oberkante 1861 unter der Straße, 5 von 5 Fahrten enden am Hindernis;
  Oberkante 3607 darunter, 5 von 5 fahren durch.
  Seit Teil 16 rechnen auch der automatische Umweg (`line.py`) und die Startprüfung (`start.py`) nach dieser Regel samt Obergrenze.
- `respawn.py` rechnet wie `start.py` mit Kommazahlen (`atan2`, `dist`, `hypot`), die Ergebnisse sind gerundet. Weichen zwei Rechner doch einmal
  ab, fällt das im Netplay beim Vergleich der Pakete auf.
- **Im Spiel (offscreen, Einzelrennen):** Testbrücke auf CROQUET: 13 Stürze, Orte 3–162 neben der neuen Linie (vorher bis 4400), Rechnung auf
  22 genau. 15 von 15 auf tödlichen Boden gesetzte Rivalen fanden zurück (vorher 5 von 8). Zweikampf mit Rollback, 2 Teilnehmer: drei Teilrunden bis
  zum Ende, Neustarts auf der neuen Linie, 135 von 135 Prüfsummen gleich.
- **Massive Körper (belegt, FIGEIGHT):** Wer in einen Körper mit Deckel (`+0x3C`) ohne Unterseite (`+0x40`) gesetzt wird, landet auf dem Deckel. War der
  tödlich, schied die Figur immer wieder aus. Der Build meidet solche Stellen; kein Originaleintrag (753) liegt in einem.

**Chunk 13:** Baustempel, z. B. `.\ratmaze1..wed v8937 22/02/00 14:32:59`. Die beiden
MUNG-Einträge sind zwei Builds im Abstand von Sekunden. Bei BARBEQUE unterscheidet sich
auch Chunk 0.

**Startplätze (Spike Teil 8, 2026-12-20, RATMAZE1, Mod-Weg, offscreen):**
- Fahrerpositionen: Slots mit Abstand 0xC38 ab `0x80169F4C` (s16 x, y, z), Adresse bei
  jedem Start gleich. Werkzeuge `.superpowers/tools/t8start.sh` (Positionen ab Laden
  mitschreiben, `t8poll.py`), `t8gas.py` (Fahrtrichtung beim Losfahren).
- Original-Aufstellung RATMAZE1 (4 Slots, Spieler zuerst): (9307, 9991), (9148, 10170),
  (9277, 10173), (9302, 10308), z -4194. Der HUD zeigt 5 Fahrer; Slot 4 hält keine
  Position (5. Fahrer anderswo, offen).
- **Chunk 11 Knoten 0 bestimmt die Startaufstellung:** x +1000 → alle Plätze genau +1000.
  Richtung (dx, dy) von (4096, 0) auf (0, -4096) → alle Plätze um denselben Winkel um
  Knoten 0 gedreht (Versatz (14,-249), (-145,-70), (-16,-67), (9,68) bei Richtung +x), und
  der Spieler fährt in die neue Richtung los (-y statt +x).
- Chunk 9 Knoten 0 (Fahrlinie) um +1000: keine Wirkung auf die Aufstellung.
- Die Versätze der einzelnen Plätze stehen nicht in Chunk 11 (vermutlich im Code, je
  Spielerzahl); einzelne Plätze sind damit nicht frei setzbar. Vs-Modus mit 8 Fahrern
  ungeprüft.
- Schreibspur (`wtrace`) zeichnet Schreibzugriffe aus Overlay-Code nicht auf (Overlays mit
  `PSX_NO_DEBUG_TOOLS` gebaut); deshalb Änderungstests statt Spur.

**Strecken-Editor Teil 8: Belege (2026-12-20):**
- Echter Weg: `export` RATMAZE1 → `start` x +1000, angle 270 → `pack` → Mod `t8.e2e`, offscreen.
  Gemessene Plätze (10044, 10226), (10223, 10384), (10226, 10255), (10360, 10231) =
  `start.slots` ±1. Gas: (10044, 10226) → (10044, 9611), also Losfahren in -y wie gedreht.
  Rennen läuft (LAP 1, Zeit zählt). Eine ganze Runde ist mit den Werkzeugen nicht gefahren
  (offen).
- Bodenerkennung unter den Original-Aufstellungen (Start +1 Einheit, volle Prüfung):
  `blocks.floors_xy` findet unter 29/41 keinen waagrechten Boden; Streckenpolygone (ohne
  Sektions-Verschiebung) unter 14/41 nicht innerhalb 500. Deshalb kein Bodenhinweis.
- Originale: BONUS1 Startrichtung weicht 101° von Linie 0→1 ab (Original, kein Fehler; geprüft
  wird ohnehin nur ein veränderter Start).

**Strecken-Editor Teil 9: Spike Deko (2026-12-20, RATMAZE1, Mod-Weg, offscreen):**
- Werkzeuge: Generator `/tmp/.../t9/gen.py` (Wegwerf), `.superpowers/tools/t9run.sh <name> <variante>`
  (Rennen, Screenshot am Start und je Gas-Schritt). Deko verschiebt den Heap, die Fahrerslots
  liegen dann nicht mehr bei `0x80169F4C`.
- **Rückseiten fehlen:** Freie Flächen zeichnet das Spiel nur von einer Seite. Platten in
  umgekehrter Windung (gleiche Stelle) sind unsichtbar, senkrechte Bretter in einer Windung
  ebenso (von hinten gesehen). Mit beiden Windungen (zweite Fläche a,d,c,b, Normale negiert)
  ist alles sichtbar. → Deko jede Fläche zweimal.
- Sichtbare Seite einer waagrechten Platte: Ring gegen den Uhrzeigersinn in x/y (wie die Originalböden),
  Normale dazu (0, 0, -4096) = −(v1−v0)×(v2−v0).
- **Schräg (45°) und schwebend:** gezeichnet, Farbe wie gesetzt.
- **Kantenlänge:** Flächen mit 1024, 2048 und 4096 Kante werden gezeichnet, auch teils außerhalb
  des Bilds. Aber eine 4096 lange Platte 15 über dem Boden verdeckt den Fahrer, sobald er über ihre
  hintere Hälfte fährt (Sortierung nach mittlerer Tiefe). In 1024er-Kacheln (auch 512, 256) bleibt
  der Fahrer in allen Bildern sichtbar. → Grenze 1024.
- **Zellen:** drei Bretter in drei Zellen (eines über einer Zellgrenze) alle sichtbar; Einhängen in
  der Zelle des Flächenmittelpunkts reicht. Sektion 0 statt 1 für dieselbe Stelle: ebenfalls sichtbar.
- **Textur:** Krümel-Textur (8, 8608) einer Bodenfläche als Vorlage auf schwebender Platte sichtbar;
  halbe UV ergibt sichtbar gestreckte Krümel. Glasplatte (`beleuchtet`, Art 4) senkrecht sichtbar.
- **Last:** 2000 Deko-Flächen: p50 20 007 µs wie ohne Mod (fps 29,7), Heap-Tail 325 832 → 213 832
  (genau der Datenzuwachs). 4000 Flächen in Sektion 1: Formatgrenze der Baumindizes (`insert`
  meldet „Polygon 65557 … Grenze 65534“).

**„Oberflächen-Flags“ in Chunk 0 (Strukturbefund 2026-12-14; berichtigt 2026-12-22, Teil 13):**
- **Berichtigung:** „Bei Vierecken immer 0“ war ein Lesefehler: gelesen wurde `+0x26`. Das Oberflächenwort liegt
  bei Dreiecken **und** Vierecken an `+0x1E` (bei Vierecken das Pad der 4. Ecke) und ist nie 0. Aufbau und
  Bedeutung: „Teil 13: Befunde im Code“. `gt.py` ist berichtigt (62921e9), `tools/mm_model.py` liest noch `+0x26`.
  Die folgenden Punkte sind der alte Stand.
- Das u16 hinter der Normalen ist bei allen Vierecken (Arten 4/12/20/28) auf allen 41
  Strecken 0.
- Bei allen Dreiecken (Arten 0/8/16/24) ist es `0xC000`, bei einem Teil zusätzlich mit
  Bits 6–11 und 0–5.
- Die Gruppen in `mm_model.py track` unterscheiden also vor allem Dreiecke von Vierecken.
  Material (Grip, Wand, Geräusch) liegt vermutlich nicht oder nicht nur hier.
- Kandidaten für die Lesestelle: 2 Zugriffe `lh/lhu 0x1E(...)` in der EXE, 26 in
  GAME.BIN (0x1E/0x26). Nicht ausgewertet.
- Kandidaten für Materialdaten: Chunk 10, 12 und 15.
- `gt.Poly.surface_group` bildet die Gruppe wie mm_model, ohne Bedeutung.

**Chunk-Handler (belegt im Code, 2026-12-14):**
- Tabelle `0x800650AC`, 23 Einträge (`0x80065108`), Index = Chunk-Typ:

  | Typ | Handler | Typ | Handler | Typ | Handler |
  |---|---|---|---|---|---|
  | 0 | `0x8002740C` | 9 | `0x80029474` | 15 | `0x800282C0` |
  | 1 | `0x80023FA0` | 10 | `0x800245F4` | 18 | `0x80029910` |
  | 2 | `0x80029700` | 11 | `0x8002A474` | 19 | `0x80028320` |
  | 4 | `0x80029224` | 12 | `0x80023870` | 20 | `0x80029300` |
  | 5 | `0x800293F8` | 13 | `0x80029130` | 21 | `0x8002937C` |
  | 6 | `0x8002A050` | 14 | `0x8002A648` | | |

  Typ 3, 7, 8, 16, 17 und 22 haben keinen Handler.
- **Chunk 0** (`0x8002740C`): Liste von Sektionen, Anzahl = Chunk-`count`, verkettet über
  `+0x00` (Offset zur nächsten Sektion). Je Sektion:
  - Rastermaße bei `+0x08/+0x0C/+0x10/+0x14`,
  - Zelltabelle über Offset `+0x18` (`+0x14*+0x10` Einträge, Einträge ≠ 0 werden zu Zeigern),
  - Offset `+0xB8`,
  - Objekte: Anzahl `+0x9E` (u16), Offsettabelle `+0xAC`. Je Objekt Typbyte `+6`; bei Typ 1
    oder 6–7 werden die Offsets `+0x3C/+0x40` umgerechnet.
  - Das Spiel wandelt alle Offsets in Zeiger um. Darum steht Chunk 0 nicht wörtlich im RAM.
  - Danach folgt `0x80027FB4`. Grundlage für Plan-Aufgabe 6 (räumlicher Index).

**Räumlicher Index in Chunk 0 (entschlüsselt 2026-12-14, `tools/mmtrack/spatial.py`):**
- Chunk 0 ist eine Kette von Sektionen. Ihre Anzahl ist das Chunk-`count`; das gilt für alle
  41 Strecken.
- Sektionskopf, 0xCC Bytes:

  | Offset | Inhalt |
  |---|---|
  | `+0x00` | u32 Sektionsgröße (die letzte Sektion darf 0 haben) |
  | `+0x08` | u32 nx, ny, nz (Rastergröße) |
  | `+0x14` | u32 nx·ny |
  | `+0x18` | u32 Offset der Zelltabelle |
  | `+0x1C` / `+0x30` | Matrix 9×s16 + Verschiebung 3×s32: lokal → Welt (vermutet, Gegenstück) |
  | `+0x3C` / `+0x50` | Matrix 9×s16 + Verschiebung 3×s32: Welt → lokal (4096 = 1,0) |
  | `+0x9E` / `+0xAC` | Objekte: Anzahl (u16) und Offsettabelle |
  | `+0xB8` | weiterer Offset |

- Zelltabelle: nx·ny·nz Einträge (u32) mit Index `ix + iy·nx + iz·nx·ny`. Jeder Eintrag ist
  der Offset einer Polygonliste ab Tabellenanfang, 0 = leer. Keine Liste wird von zwei Zellen
  geteilt.
- Zuordnungsregel:
  1. Mittel aller Ecken der Liste bilden.
  2. Mit der Welt→lokal-Transformation umrechnen.
  3. Durch 2048 teilen, abrunden, an das Raster klemmen.
- Ergebnis: Alle 5784 Zellen aller Strecken werden exakt nachgebaut. `spatial.build` ergibt
  für alle 82 MUNG-Einträge die Original-Bytes.
- Folge für die Listensuche: Die Listenanfänge aus der Zelltabelle sind maßgeblich.
  - Die bisherige Heuristik (wie `mm_model.py`) verlor bei STUDENT eine ganze Liste (0x1E200,
    171 Polygone der Art 0, mit GPU-Code außerhalb 0x20–0x3F).
  - Bei RESTAURA fand sie einen falschen Treffer 0x24 vor der echten Liste.
  - Jetzt werden in Eintrag 0 aller Strecken 237 771 Polygone gefunden.
- Sektionen ohne Raster (nx=0, bewegliche Teile?) haben ihre Polygone nur über die
  Objekttabelle. Die wird noch heuristisch gelesen.
- Belegt durch Datenabgleich und den Handler `0x8002740C`, nicht durch einen Spieltest.
  Weil `build` bytegleich ist, braucht es keinen funktionalen Ersatznachweis.

**Weitere Chunks und `.TT` (Bestandsaufnahme 2026-12-14):**
- Chunks in Eintrag 0 aller 41 `.GT` (Typ: Datensatzgröße, Anzahl):

  | Typ | Größe, Anzahl | Typ | Größe, Anzahl |
  |---|---|---|---|
  | -3 | 8 B, 7–98 | 12 | variabel, 34 Strecken |
  | 1 | variabel, 1–167 | 13 | Baustempel |
  | 2 | 24 B, 3–4; zweimal je Eintrag, unterscheidet sich zwischen den Einträgen | 14 | 16 B |
  | 4 | 64 B | 15 | variabel, 37 Strecken |
  | 5 | 8 B | 18 | 4 B, immer 44 |
  | 6 | 16 B, 36 Strecken | 19 | variabel, 1–3 |
  | 9 | Ideallinie | 20 | 64 B, 2–283 |
  | 10 | variabel, 40 Strecken | 21 | 64 B |
  | 11 | 20 B | 22 | 8 B, 1–3, ohne Handler in der Tabelle `0x800650AC` |

- Bis auf 0, 2, 10 und 13 sind alle Chunks in beiden MUNG-Einträgen gleich.
- Handler-Adressen: siehe Tabelle oben. Die Bedeutung ist nicht belegt.
- `.TT`: 37 Dateien zu je 51 200 Bytes. Für BONUS1–4 gibt es keine `.TT`.
  - Aufbau: MUNG, 2 Einträge mit je einem Chunk Typ 0 (Anzahl 1, 24 008 Bytes Nutzdaten).
  - Kopf u16 `0, 342, 20000, 512`, dann etwa 1200 Datensätze zu 20 Bytes mit langsam
    steigenden Werten.
  - Die beiden Einträge unterscheiden sich.
  - Geladen wird die Datei nur, wenn Bits 6–8 von `*(0x80065A10)` = 3 sind (Ziel
    `0x800761A4`).
  - Hypothese: Geist- oder Replay-Aufzeichnung für Time Trial. Nicht belegt.

**Stand Strecken-Editor Teil 1 (2026-12-14):**
- Fertig und belegt:
  - Lesen und bytegleiches Schreiben aller 41 `.GT`.
  - Packen als Disc-Overlay-Mod; das Spiel lädt ihn, auch im Netplay.
  - Ideallinie (Chunk 9, KI folgt).
  - Räumlicher Index: Zuordnung und Neubau bytegleich.
- Offen: Startplätze, Oberflächen- und Materialdaten, kleinere
  Chunks, `.TT`, Polygone hinzufügen (die Sektionsstruktur muss dann neu gelegt werden).
- Vorschlag für Plan Teil 2 (Abwandeln + Blender):
  1. Blender-Add-on: Import und Export einer Strecke über `mmtrack`. Ecken verschieben,
     Texturen/UV/Farben ändern, Ideallinie als Kurve. Export ruft `spatial.build` und
     `pack` auf.
  2. Größenregel: Die Strecke darf nicht größer als das Original werden. Zuerst nur
     Änderungen ohne neue Polygone.
  3. Danach Polygone hinzufügen und entfernen. Dafür Sektionen neu aufbauen (Kopf-Offsets
     `+0xAC/+0xB8`, Objekte) und Platz auf der Disc schaffen (Mod-Mechanismus für größere
     Dateien klären).
  4. Parallel: Startplätze und Material per Änderungstest belegen (Fahrerstruktur über
     Zeiger finden).

**Abgeleitete Werte (Strecken-Editor Teil 2, 2026-12-14, `tools/mmtrack/derive.py`):**
- **Polygon-Normale:**
  - Vermutlich −(v1−v0)×(v2−v0), auf 4096 normiert (auch bei Vierecken die ersten drei Ecken).
  - Genau trifft die Regel nur bei 29 % der Dreiecke (Runden) und 78 % der Vierecke.
  - Winkel zur gespeicherten Normale über alle 41 Strecken (rund 237 700 Polygone):
    - 111 381 unter 0,05°,
    - 89 338 unter 0,5°,
    - 30 489 unter 2°,
    - 4265 unter 10°,
    - 2227 darüber,
    - 3 umgedreht.
  - 64 Polygone sind entartet.
  - Die Normalen wurden also vor der Quantisierung der Ecken berechnet. Einzelne weichen
    stärker ab, vielleicht absichtlich.
  - 4143 gespeicherte Normalen haben die Länge 4088 statt 4096.
- **Distanz der Ideallinie:**
  - 3D-Summe entlang `next`, Knoten 0 = Rundenlänge.
  - Nachgerechnet mit Abrundung auf höchstens 4 Einheiten genau (0,9 %), aber nicht bytegleich.
  - Abzweigungen (2026-12-25): Es zählt der kürzere Weg; Knoten auf dem längeren werden vom Zusammenlauf zurückgemessen. Trifft
    NURSERY (28 → 29, `b` 30) bis auf 2 und RATMAZE2 (1 → 2, `b` 2) bis auf 3. Nur NURSERY hat zwei verschiedene Wege, die Regel
    stützt sich also auf eine Stelle.
- **Folge für den Bau:**
  - Gespeicherte Werte bleiben, solange sich nichts ändert.
  - Wird ein Polygon nur verschoben (gleiche Ausrichtung ±0,05°), bleibt seine Normale.
  - Sonst wird sie neu berechnet.
  - Distanzen werden nur bei geänderter Linie neu berechnet.
  - Auf Linien mit Abzweigung lassen sich Punkte nur verschieben. Blender schreibt sie in Fahrtrichtung, `line.nodes` nimmt diese
    Reihenfolge und die der Nummern an.

**Texturen der Strecken (2026-12-14, `tools/mmtrack/vram.py`):**
- Beide MUNG-Einträge tragen dieselben VRAM-Tiles, bei allen 41 Strecken gleich verteilt.
- Texturen nach (tpage, clut) über alle Strecken:
  - 4688 Kombinationen: 4687 mit 4 Bit, 1 mit 8 Bit, keine mit 15 Bit.
  - Lesen und unverändert Zurückschreiben aller Texturen ergibt ein bytegleiches VRAM (41/41).
  - Eine Textur (FLYONBY, Seite y 0) liegt außerhalb der eigenen Tiles. Sie kommt aus
    gemeinsamem VRAM und ist nicht bearbeitbar.
- Schreibregel:
  - Jede Farbe wird auf die nächste Farbe der vorhandenen Palette gesetzt; bei Gleichstand
    zählt der kleinste Index.
  - Alpha < 128 ergibt Farbe 0 (transparent).
  - Unveränderte Texel behalten ihren Index.
  - Mehrere Texturen können sich Texel teilen (gleiche Seite, andere CLUT). Übermalen wirkt
    dann auf alle.

**Spieltest Teil 2, Aufgabe 4 (2026-12-14, unvollständig):**
- Der Mod wird geladen; das ist belegt:
  - Die geänderten Polygonsätze aus Chunk 0 liegen im Spiel-RAM (20 von 20 Stichproben gefunden, Original 0).
  - Das GPU-VRAM im Texturbereich (x 512–575, y 128–255) gleicht dem gebauten Mod in 8192 von 8192 Halbwörtern.
- Chunk 0 ist **nicht** die befahrene Strecke:
  - Test: Boden am Start (x 8500–10500, y 9600–10900, 78 Ecken) um 400 angehoben, also gut die halbe Wandhöhe. Im Fly-by und im Rennen bleiben Boden und Wände unverändert.
  - Die Fahrer fahren durch diesen Bereich mit unverändertem z = -4194.
  - Die angehobenen Polygone (kind 12, Textur `0008_2160`) sind die Krümel-Decals. Dazu passt der Befund aus Teil 1: Rot färben in Chunk 0 färbt nur Krümel und Wandkanten.
  - Folge: Boden, Wände und Kollision liegen in anderen Daten. Kandidaten nach Größe: Chunk 12 (24 904 B), 10 (9 336 B), 15 (2 708 B). Nicht belegt.
- Texturen:
  - Bounding-Box-Rechtecke überlappen über Texturgrenzen. `0008_21a0` (5 Polygone) hat das Rechteck (0,128,128,128) und deckt dabei Texel von `0008_2160` ab.
  - Gelöst: Nur Texel, die die UV-Dreiecke wirklich abdecken, werden exportiert und geschrieben (`vram.coverage`).
  - Ein geändertes Texel, das eine andere Textur mit anderer Palette ebenfalls nutzt, ist ein Fehler beim Bauen.
  - Paletten werden nie überschrieben (`Vram.protect`).
  - Gegenprobe Disc: export+build für 41 von 41 Strecken bytegleich.
- Fahrer-Array im Rennen: 5 Slots zu je `0xC38` Bytes. Die Basis wechselt je nach Gegnern (gesehen: `0x80169FC8`, `0x8016AD68`, `0x80169F4C`). Das s16-Tripel dort folgt der Ideallinie mit festem z; ob es die Körperposition ist, ist nicht belegt.

**Forschung: Boden, Wände, Kollision in RATMAZE1 (2026-12-14, Mod-Tests im Fly-by und mit Gas):**
- Live-Änderungen im RAM nach dem Laden wirken nicht (Boden, Quader). Das Spiel baut beim Laden eigene Daten auf. Gültige Tests gehen nur über eine geänderte `.GT` als Mod.
- **Boden** = ein Ebenen-Objekt in Sektion 1 von Chunk 0 (Objekt 0, Typ `0x3483`, 52 Bytes):
  - Aufbau: Ursprung (4719, 5767, -4194), Breite 10485, Tiefe 5242, Matrix, Verschiebung (-4719, -5767, 4194).
  - Test: z und Verschiebung um 400 angehoben. Die Wände wirken niedriger, die Fahrer stehen auf z = -4594.
  - Belegt: Die Ebene ist Bild und Bodenhöhe zugleich.
  - Hinter der Kante (x > 15204) fällt man hinunter bis z = 0.
- **Sichtbare Wände** = Polygone in Chunk 0:
  - Test: alle Ecken auf z = -4948 um 300 angehoben. Die Wände werden höher.
  - Wandstück 34 als Barriere quer über die Strecke gedreht: Die Barriere ist sichtbar, Spielfigur und KI fahren aber hindurch.
  - Belegt: Chunk-0-Polygone sind keine Kollision.
- **Wandkollision** hängt an den Quader-Objekten (Typ 1, 100 Bytes; Sektion 1 hat 36 davon):
  - Mit Gas geradeaus stoppt die Spielfigur bei x ≈ 15095. Das ist vor Quader 4 (x 15122–15286).
  - Quader 4 um 1000 nach innen verschoben: Die Figur fährt durch die neue und die alte Stelle und fällt bei 15204 von der Bodenkante.
  - Belegt: Quader 4 ist die Endwand.
  - An der neuen Stelle kollidierte er nicht, weil die Wandlinie aus dem Grundriss-Polygon kommt. Das Polygon war nicht mitverschoben. Aufgeklärt im Abschnitt "Wandkollision: Code" unten.
- Die Randebenen in Sektion 2–5 (gedreht, Typ `0x3483`, z. B. x = 15204) sind nicht die Endwand: Um 1000 verschoben, ändert sich nichts.
- Die KI-Fahrer prüfen keine Wände; sie fahren durch Quader und Barrieren.
- Chunk 15 im RAM auf Null gesetzt: keine sichtbare Wirkung (wegen des ersten Punkts nicht aussagekräftig).
- Chunk 12 = 2 größenpräfixierte Blöcke. Der Handler `0x80023870` legt sie in ein Array bei `0x800702E4` (Schritt `0x268`); vermutlich Modelle. Nicht belegt.

**Zweites Raster je Sektion (Code belegt 2026-12-14, Bedeutung teils offen):**
- Funktion `0x800276ac(section, point, out)`:
  - Rechnet den Punkt mit der Welt→lokal-Matrix (`+0x3C`, `+0x50`) in Sektionskoordinaten um und addiert den Versatz `+0xBC/+0xBE/+0xC0`.
  - Teilt durch die Zellgröße `+0xB0/+0xB2`. Die Anzahl Zellen steht bei `+0xB4/+0xB6`.
  - Gibt den Zeiger `+0xB8 + 8*(y*nx+x)` zurück. In `*out` schreibt sie die 8×8-Unterposition in der Zelle (Byte = sy*8+sx).
- RATMAZE1, Sektion 1:
  - 20×10 Zellen zu 525 Einheiten, Versatz (-101, -82, -754). Das deckt die Bodenfläche (10485 × 5242) ab.
  - Tabelle bei Payload `0x22a98`, direkt hinter den 36 Quadern, bis zum Sektionsende.
- Zelleintrag, 8 Bytes `00 10 NN KK 00 00 00|01 00|01`:
  - NN (0–13) folgt dem Streckenverlauf. Vermutung: nächster Ideallinienknoten (14 Knoten), also Fortschritt bzw. Platzierung. Nicht belegt.
  - KK hat die Werte 0, 1, 2, 3, 6, 8, 0x0b, 0x0c, 0x0d. Bedeutung offen.
  - Die letzten beiden Bytes sind Flags. Bedeutung offen.
- Die anderen Sektionen: Sektion 0 hat 10×9 Zellen zu 2098; die Randsektionen 2–5 haben 40×2 bzw. 20×2 Zellen zu 263.
- In der EXE liest nur der Lader `0x8002740C` die Felder `+0x9E/+0xAC`. Die Physik in `GAME.BIN` liest sie aber jedes Bild (siehe unten).

**Wandkollision: Code (belegt 2026-12-15, Disassembly plus Mod-Test):**
- Der Renncode liegt im Overlay `MANIACS/BIN/GAME.BIN`. Es hat keinen Kopf und wird nach `0x80084B40` geladen.
- Die Physikfunktion je Fahrer ist `0x8008746C` (rund 19 KB).
  - Die Position steht als 32-Bit-Wert bei `+0/+4/+8`; durch 32 geteilt ergibt sie Weltkoordinaten.
  - Die Funktion läuft über alle Sektionen (`0x80065050`) und deren Objekte (`+0x9E` Anzahl, `+0xAC` Tabelle).
  - Sie verzweigt nach dem Typ-Byte `+6 & 0x7F`:
    - 3 = Bodenebene;
    - 2 = unendliche Ebene (Normale `+0..+4`, Abstand `+8`);
    - 5 und 4 = noch nicht ausgewertet;
    - 1, 6 und 7 = Quader, Code ab `0x8008A1FC`.
- Quader-Prüfung:
  1. Vorfilter mit dem Quader-Rechteck. In x und y gilt ein Rand von 245, in z die Spanne von min-1960 bis max+245.
  2. Danach folgt der Kantenbaum hinter `+0x40` (Funktion `0x80086990`). Typ 7 hat zusätzlich einen Baum hinter `+0x3C`.
     - In der Datei ist der Zeiger relativ zum Quader. Bei Quader 4 ist er `0x44`, der Baum folgt also direkt auf den Kopf.
- Baumknoten, 8 Bytes `u16 poly, u16 flags, s16 a, s16 b`:
  - `poly × 4` ist ein Offset ab dem Polygonbereich der Sektion. Bei RATMAZE1, Sektion 1, liegt der Bereich bei Sektion+0x114. Der Zeiger wird über eine Kette ab `+0x18` gefunden.
  - `flags & 3` und `flags & 0x40` wählen eine Kante des Polygons. Die Kantentabelle steht bei `0x8001ADA0`; Dreiecke haben die Kanten 0–2, Vierecke 4–7 mit der Eckenfolge 0-1-3-2.
  - `flags & 4` und `flags & 8` markieren Blätter.
  - a und b sind Kindindizes.
  - Die Prüfung ist zweidimensional (Kreuzprodukt in x/y). Die z-Werte zählen nur im Vorfilter.
- Quader 4 verweist mit 4 Knoten auf ein Viereck (kind 4) bei Payload `0x1CFB0`. Seine Ecken sind genau das Quader-Rechteck (15122/15286 × 8348/10527, z = -4194). Die Wand ist also der Rand dieses Grundriss-Polygons.
- Mod-Tests (Gas geradeaus):
  - Quader-Rechteck und Grundriss-Polygon beide um 1000 nach innen verschoben: Die Figur stoppt bei x ≈ 14113 statt ≈ 15100. **Die Wand ist verschoben.**
  - Nur das Polygon verschoben: Die Figur fährt durch beide Linien und fällt hinter der Bodenkante hinunter. Der Vorfilter mit dem Rechteck ist also nötig.
- Folge für den Editor: Eine Wand besteht aus dem Quader-Objekt (Rechteck plus Kantenbaum) und dem Grundriss-Polygon in Chunk 0. Beim Verschieben müssen beide mitwandern. Für neue Wände muss der Kantenbaum erzeugt werden.
- Blätter (Code `0x800870E8`/`0x800871AC`):
  - Endet die Suche an einem Blatt, legt das Spiel einen Treffer an (Array `0x800C0928`, je 0x38 Bytes). Bei `+0x34` steht der Kindwert.
  - -1 heißt frei. Ein anderer Wert ist ein Polygonindex und heißt massiv; die Physik merkt sich dieses Polygon (Fahrer `+0x70/+0x74`).
- Alle 36 Objekte von RATMAZE1, Sektion 1, ausgewertet:
  - 35 Quader (Typ 1) und 1 Bodenebene.
  - 32 Bäume sind die Vorlage für ein konvexes Viereck: Kette aus 4 Knoten, Flags `0x48, 0x49, 0x4A, 0xDF`, a = nächster Knoten, b = -1. Im letzten Knoten ist a der Polygonindex.
  - 3 Bäume haben 14–16 Knoten.
  - Die Bits 0x10, 0x80 und 0x100 kommen nur an Blattknoten vor. Der Baum-Code liest sie nicht. Beim Erzeugen werden sie wie im Original gesetzt.
- Test schräge Wand: Ecke 1 des Grundrisses von Quader 4 auf x = 14122 gesetzt, das Rechteck mitgezogen.
  - Die Figur trifft die Schräge bei x ≈ 14335 (y 9947), gleitet daran entlang und bleibt in der Ecke (15114, 8301) stehen.
  - Belegt: Schräge Kanten wirken, Gleiten entlang der Kante funktioniert.
- Offen:
  - die Typen 4 und 5;
  - ob der Polygonbereich in allen Sektionen bei +0x114 liegt (Code: Kette ab `+0x18`, siehe `0x80088F10`).

**Wände und Boden im Editor-Kern (Aufgabe 4, 2026-12-15, `tools/mmtrack/objects.py`):**
- Basis der Polygonindizes ist die erste belegte Zelle der Zelltabelle, in Tabellenreihenfolge. So läuft der Code bei `0x80088F10`.
  - Verschiebt man Polygone in andere Zellen, kann sich die Basis ändern. Der Build rechnet die Baumindizes und Blattwerte dann neu.
  - Läge die Basis hinter einem Grundriss, wäre er nicht erreichbar, weil die Indizes vorzeichenlos sind. Der Build meldet das.
- Prüfung über alle 41 Strecken:
  - 4410 Objekte mit Kantenbaum. Jeder Baumverweis trifft einen Polygonanfang.
  - Export/Build bytegleich 41/41.
- Nur 368 Bäume sind die 4er-Vorlage. 4042 sind echte BSP-Bäume:
  - a = nächster Knoten, b = späterer Knoten;
  - bis über 4000 Knoten (RUNONCAR);
  - vor allem hinter `+0x3C` (1806 Bäume, `+0x40`: 836).
- Wofür die `+0x3C`-Bäume genau stehen (Boden, Rampen?), ist offen. Der Code ruft für sie denselben Kantentest auf.
- Folge für Teil 2: Vorlagen-Wände lassen sich frei umformen, wenn sie konvex und gleich gedreht bleiben. Polygone großer Bäume nur gemeinsam verschieben. BSP-Bäume neu erzeugen gehört zu Teil 3.
- Boden: `floors` in `track.json` (alle Typ-3-Ebenen); z und Verschiebung ändern sich um denselben Betrag.

**Spieltest abgewandelte Strecke (Teil 2, Aufgabe 5, 2026-12-15):**
- RATMAZE1 nur über den Streckenordner abgewandelt (`export`, Skript ändert `track.json` und eine PNG, `build`/`pack`):
  - Boden Sektion 1: z -4194 → -4394 (200 höher);
  - Endwand: Grundriss Quader 4 und alle 71 Polygone in seinem Rechteck um 350 nach innen (-x);
  - Textur `0008_21a0`: Schachbrett (1076 Texel) in der hellsten vorhandenen Palettenfarbe;
  - Ideallinie Knoten 6–8 (untere Gerade): y 6537 → 7037.
- Endwand um 500 (wie im Plan) lehnt der Build ab: Liste 41 (Mittelpunkt wandert) landet in derselben Rasterzelle wie eine andere Liste. 450 und 400: dieselbe Meldung für eine andere Liste. 350 baut sauber. Grenze von Teil 2 (keine neuen Rasterzellen), die Meldung ist verständlich.
- Zwei Builds und zwei Pakete aus demselben Ordner: bytegleich (`.GT` sha256 `ae72f6cb…`).
- Einzelrennen (Mice N Easy):
  - Die Spielfigur steht auf z = -4394 (vorher -4194). Der Boden folgt.
  - Mit Gas geradeaus stoppt sie bei x ≈ 14765 (vorher ≈ 15095, Wand 350 weiter innen). Im Bild steht die Wand sichtbar weiter innen.
  - GPU-VRAM (x 512–575, y 128–255) gleicht dem Mod in 8192 von 8192 Halbwörtern; 439 geänderte Halbwörter, alle wie im Mod.
  - KI auf der unteren Geraden (x 9000–11500, 40 s, 4 KI-Slots): mit Mod Mittel y 7022 (6961–7129), ohne Mod 6537 (6507–6597). Die KI folgt der neuen Linie.
- Netplay (LAN, 2 Peers, Delay): Peer B lief aus einer zweiten Programmkopie (Symlinks, eigenes `mods/`), mit getrennt gebautem Paket (bytegleich zu A).
  - Zweikampf mit 2 Spielern auf Mice N Easy; beide Peers haben den Boden bei z = -4394 im RAM.
  - Beide Figuren mit Gas: Sie stoppen an der neuen Wand (x ≈ 14760).
  - Spieler 1 fährt die Strecke ab, Spieler 2 bleibt zurück: Durchgang entschieden (Siege 1:0).
  - Tick 12 361, desync 0, core_desync 0, core_mismatch_ticks 0 auf beiden Peers.
- Nicht getestet: Zweikampf mit 2 lokalen Pads ohne Netplay (der Netplay-Zweikampf ist dasselbe Spiel mit 2 Pads; Multitap-Eingabe lokal nicht skriptbar).

**Strecken-Editor Teil 3a: Speichergrenze (Aufgaben 1–2, 2026-12-15):**
- Lade-Weg:
  - `0x80028D90` holt den Dateinamen über `0x8002FDD0` aus der Streckentabelle `0x8006581C` (41 Einträge zu 12 Bytes: Anzeigename, Dateiname, Flags).
  - Dann `0x8002BF70(pfad, 0, 0x8006512C, modus)`: CdSearchFile `0x80046DCC`, Auftrag (malloc 0x18) in die Warteschlange `0x800656C0`. Modus ≠ 0 → Art 3 (gestreamt, Sprungtabelle `0x80063614` → `0x8002ADB0`).
  - Das untere Halbbyte der Flags (`+8`) wählt über `0x8002FE54` die Fahrzeug-Figurendatei (`SKATE/RIDE/RUNSL/RUN.GC` unter `\MANIACS\DATA\`).
- Heap (first fit, `0x8004AB74`): Kopf `*(0x8006959C)`, Start `0x800C9878`, Ende `*(0x80050ECC)` = `0x801FFF00` (≈ 1,27 MB). Block `{size, prev, next}`, Daten ab +0xC. Kein Platz → `break` (Absturz), kein sauberer Fehler.
- `.GT`: Das Spiel streamt die Datei. VRAM- und Klangteil gehen in VRAM/SPU. Im Heap bleibt genau **ein** Datenblock eines Eintrags in seiner exakten Größe (FLYONBEE 468 112 = größter, BONUS3 141 376 = kleinster).
- Freier Platz am Heap-Ende im Rennen (Tail; Lücken dazwischen ≤ 5 KB):

  | Modus | Strecke (Datenblock) | Tail frei |
  |---|---|---|
  | Zeitfahren, 1 Fahrer | RATMAZE2 (262 708) | ≈ 533 KB |
  | Herausforderung, 5 Fahrer | RATMAZE1 (186 476) | ≈ 335 KB |
  | Herausforderung, 5 Fahrer | FLYONBEE (468 112)¹ | 161 080 |
  | Zweikampf 1P (2 Fahrer) | FLYONBEE | 299 600 |
  | Netplay 8 Peers, 5 Figuren | RATMAZE1 | 325 552 |
  | Netplay 8 Peers, 5 Figuren | FLYONBEE | 150 636 |
  | Netplay 8 Peers, 5 Figuren | GREENHOU (461 204) | **43 340** |

  ¹ Streckentabelle im RAM per Debug-Server auf FLYONBEE umgelenkt (nur Messung).
- Netplay-Läufe: 8 Peers, desync 0 / core_desync 0. Tail auf GREENHOU 40 s im Rennen stabil (43 340), neue Kleinblöcke kommen aus Lücken.
- Die Figurenauswahl begrenzt verschiedene Figuren (nach 5 verschiedenen werden die übrigen durchgestrichen). Das Spiel rechnet sein Budget also vor der Streckenwahl.
- Modell: Tail ≈ K(Fahrzeugtyp, Fahrer, Figuren) − Datenblock − kleiner Streckenrest (≈ 7,5 KB Unterschied RATMAZE1/GREENHOU).
  - Typ 0 (Läufer, Figurenblöcke ≈ 60 KB): K ≈ 505–512 KB bei 8 Spielern.
  - Typ 2 (Bienen u. a., Figurenblöcke ≈ 31 KB): K ≈ 619 KB.
  - Der ungünstigste Modus ist 8 Spieler mit 5 verschiedenen Figuren.
- Ergebnis (Nutzer, 2026-12-15: Variante A, Grenze je Strecke, 16 KB Reserve):
  - Jede Strecke im ungünstigsten Fall gemessen: Zweikampf über Netplay, 8 Peers, 5 verschiedene Figuren (8P). Bonusstrecken (nur Herausforderung): 5 Fahrer, Streckentabelle im RAM umgelenkt (H5).
  - „frei“ = Tail im Rennen in Bytes. „Typ“ = Flags & 0xF (Fahrzeugtyp: 0 RUN.GC, 1 RUNSL.GC, 2 RIDE.GC, 3 SKATE.GC).
  - Figuren (Code 0x80034440..0x800347BC, Allocator-Mitschnitt `fntrace` + Heap-Läufe, 2026-12-15). Je verschiedener Figur (höchstens 5):
    - Datenblock der Fahrzeug-`.GC` (12 Einträge, Index = Figur; Raster der Figurenwahl spaltenweise: Zeile c%4, Spalte c//4);
    - Eintrag aus `MANIACS/BIN/SA_BIN.MNG` (gleicher Index, für alle Fahrzeuge: 18 816, 13 640, 13 248, 17 456, 16 648, 4 224, 10 624, 11 728, 9 440, 13 392, 10 544, 17 376);
    - 16·(1 + drei Skelett-Zähler) in einem gemeinsamen Block (Zähler im Datenblock bei Struktur+0x18, Struktur bei 0 oder hinter dem 0xFFFFFFFE-Kopf; in allen vier `.GC` gleich: 12/12/0, Figur 7 und 11 13/13/0, Figur 9 16/16/0).
    - Je Fahrer: 1156 + 140·n, n = Zähler + 2 (+1 bei Figur 8), Funktion 0x800346C8, Tabelle 0x80076664 + 0x268·Figur (+0x21C). SKATE und RIDE haben je Fahrer einen festen Zuschlag (408 bzw. 1248), der sich herauskürzt.
  - Die 8er-Läufe fuhren die Fahrer 4 4 1 5 2 2 6 6. „Figuren-Aufschlag“ = schwerste Wahl (5 Figuren, die 3 übrigen Fahrer auf der mit dem größten Fahrerblock) minus Messwahl; Bonus: schwerste 5 − leichteste 5.
  - Bienen (RIDE.GC): Die Blöcke landen in anderen Lücken; frei lag bis 1 776 unter dem Modell. „Lage“ zieht das ab (`LAYOUT`).
  - „Grenze“ = max(0, frei − Figuren-Aufschlag − Lage − 16 384) = erlaubtes Wachstum des Datenblocks (`tools/mmtrack/limits.py`).
  - Gegenproben: GREENHOU in zwei Sitzungen und RATMAZE1 frisch/nach mehreren Rennen byte-gleich. Mehrere Rennen hintereinander verfälschen nichts.
  - Knappste Strecken: SCALECTR, CROQUET, GREENHOU dürfen gar nicht wachsen: schon mit dem Original bleiben im ungünstigsten Fall nur 7 476 / 10 032 / 13 160 frei (gemessen, Figuren 0 2 3 4 9 9 9 9), weniger als die 16-KB-Reserve. 19 Strecken liegen unter 32 KB.
  - Prüfläufe ungünstigste Wahl (8 Peers, desync 0), frei gemessen / Modell: SCALECTR 7 476 / 7 348, CROQUET 10 032 / 9 904, GREENHOU 13 160 / 13 032, FLUME 45 096 / 44 936, SK8BOARD 94 796 / 94 668, RAMPSTEP 172 104 / 171 976, JETSKI 253 784 / 253 844, FLYONBEE 124 688 / 126 336. Das Modell liegt sonst 128–160 vorsichtig (der Skelett-Block sitzt in einer vorderen Lücke). Mit Figuren 0 0 8 8 9 9 10 11: RATMAZE1 321 680 (Modell +160), FLUME und SK8BOARD genau, FLYONBEE 1 776 darunter.

  | Nr | Datei | Typ | Modus | frei | Figuren-Aufschlag + Lage | Grenze |
  |---|---|---|---|---|---|---|
  | 0 | BATH | 0 | 8P | 119716 | 30308 | 73024 |
  | 1 | JETSKI | 2 | 8P | 278144 | 26076 | 235684 |
  | 2 | DARKROOM | 0 | 8P | 151596 | 30308 | 104904 |
  | 3 | GREENHOU | 0 | 8P | 43340 | 30308 | 0 |
  | 4 | FIGEIGHT | 0 | 8P | 63420 | 30308 | 16728 |
  | 5 | FLYONBEE | 2 | 8P | 150636 | 26076 | 108176 |
  | 6 | HANDHURD | 0 | 8P | 130076 | 30308 | 83384 |
  | 7 | CROQUET | 0 | 8P | 40212 | 30308 | 0 |
  | 8 | SLICDICE | 0 | 8P | 80872 | 30308 | 34180 |
  | 9 | TOYSWEEP | 0 | 8P | 76120 | 30308 | 29428 |
  | 10 | KIDPARTY | 0 | 8P | 54540 | 30308 | 7848 |
  | 11 | DIY | 0 | 8P | 132640 | 30308 | 85948 |
  | 12 | CONSOLE | 0 | 8P | 48452 | 30308 | 1760 |
  | 13 | SK8BOARD | 3 | 8P | 124160 | 29492 | 78284 |
  | 14 | RUNONCAR | 0 | 8P | 59572 | 30308 | 12880 |
  | 15 | DOMESTIC | 0 | 8P | 62172 | 30308 | 15480 |
  | 16 | OPERATIN | 0 | 8P | 51012 | 30308 | 4320 |
  | 17 | FROZENPO | 0 | 8P | 49984 | 30308 | 3292 |
  | 18 | RAMPSTEP | 2 | 8P | 196276 | 26076 | 153816 |
  | 19 | BATHROOM | 0 | 8P | 73580 | 30308 | 26888 |
  | 20 | STUDENT | 0 | 8P | 82724 | 30308 | 36032 |
  | 21 | LASER | 0 | 8P | 101512 | 30308 | 54820 |
  | 22 | TRAIN1 | 0 | 8P | 53236 | 30308 | 6544 |
  | 23 | FLUME | 1 | 8P | 78348 | 33412 | 28552 |
  | 24 | ROLLERCO | 0 | 8P | 120920 | 30308 | 74228 |
  | 25 | WEBWARS | 0 | 8P | 79236 | 30308 | 32544 |
  | 26 | WARGAME | 0 | 8P | 146488 | 30308 | 99796 |
  | 27 | RESTAURA | 0 | 8P | 47892 | 30308 | 1200 |
  | 28 | NURSERY | 0 | 8P | 62760 | 30308 | 16068 |
  | 29 | SCALECTR | 0 | 8P | 37656 | 30308 | 0 |
  | 30 | SCAFFOLD | 0 | 8P | 203984 | 30308 | 157292 |
  | 31 | BARBEQUE | 0 | 8P | 52860 | 30308 | 6168 |
  | 32 | RATMAZE1 | 0 | 8P | 325552 | 30308 | 278860 |
  | 33 | JAP | 0 | 8P | 60472 | 30308 | 13780 |
  | 34 | TURBOTUR | 2 | 8P | 210132 | 26076 | 167672 |
  | 35 | TRAIN2 | 0 | 8P | 87912 | 30308 | 41220 |
  | 36 | RATMAZE2 | 0 | 8P | 232712 | 30308 | 186020 |
  | 37 | BONUS1 | 0 | H5 | 363216 | 50028 | 296804 |
  | 38 | BONUS2 | 0 | H5 | 341188 | 50028 | 274776 |
  | 39 | BONUS3 | 0 | H5 | 375636 | 50028 | 309224 |
  | 40 | BONUS4 | 0 | H5 | 363692 | 50028 | 297280 |

- `pack` prüft deshalb nicht die Dateigröße, sondern den größten Datenblock der Einträge gegen Original + Grenze (VRAM- und Klangteil liegen nicht im Heap). Welchen der zwei Einträge das Spiel nimmt, ist offen; der größere zählt.
- Beleg Plugin-Weg (Aufgabe 5, 2026-12-15, Herausforderung Mice N Easy, 5 Fahrer):
  - RATMAZE1 mit +300 000 Bytes Datenblock (Datei 1 046 528 statt 448 512), Marker in den letzten 64 Bytes; Paket per `pack` (Plugin `mmr.track.ratmaze1`, Ressource `gt`).
  - Heap: Datenblock 486 476 (Original 186 476); Marker steht am Blockende im RAM (`0x801E57F8`). 42 s gefahren, stabil; `mmr_tracks.replace_failed` nie gezählt.
  - Frei im Rennen 18 156 / 25 820 / 32 900 in drei Läufen; ohne Mod 329 400. Die Streuung kommt allein von den wechselnden Gegnern (Figurenblöcke verschieden groß), nach Abzug wächst der Heap exakt um die 300 000. Daher der Figuren-Aufschlag.
  - Gegenprobe Overlay-Weg (unverändertes RATMAZE1, Originalgröße): Datenblock 186 476, Vorbeiflug und Rennen wie ohne Mod.
  - Mit der Figuren-Korrektur liegt die Grenze für RATMAZE1 bei 298 680; ein Paket mit +300 000 lehnt `pack` jetzt ab. Nach dem vollständigen Figuren-Modell (Review, 2026-12-15) liegt sie bei 278 860; die Belege mit +298 000 / +300 000 liefen mit leichteren Figuren und liegen über der heutigen Grenze.
- Beleg Vs/Netplay (Aufgabe 6, 2026-12-15, Testpaket RATMAZE1 +298 000 Bytes Datenblock, knapp unter der Grenze 298 680, Marker am Blockende):
  - Zwei getrennt gebaute Pakete (`pack` zweimal) bytegleich (`diff -r` leer).
  - 8 Peers (Netplay, 5 Figuren): Datenblock 484 476, frei im Rennen 27 552 (= 325 552 − 298 000, genau wie gemessen vorhergesagt). Marker auf Peer 0/3/7 im RAM. 60 s Vollgas aller 8: desync 0, core_desync 0.
  - 2 Peers, Gast aus eigener Programmkopie (`build-release/peerB`, Symlinks, eigenes `mods/` mit getrenntem Paket): Herausforderung, Marker auf beiden Peers, eine Runde des Führenden in 48,90 s, Tick 10 528, desync 0, core_mismatch_ticks 0. Frei im Rennen 16 616 (Gegner mit schweren Figuren). Das liegt 448 Bytes unter dem Modell (325 552 − 298 000 − 10 488 = 17 064): Die Figuren-Nebenblöcke (≈ 1,3 KB) fehlen im Aufschlag. An der Grenze (+298 680) blieben ≈ 15 936 frei, also weniger als die 16-KB-Reserve; für den Stack bleiben effektiv ≈ 14,7–15 KB. Nutzer wählte den vollständigen Aufschlag (2026-12-15): siehe Figuren-Modell oben; damit liegt die Grenze für RATMAZE1 bei 278 860.
  - Gast ohne Paket und Gast mit anderem Paket (Overlay in Originalgröße): Start verweigert, „LAN content differs between peers; choose matching mods, options and media before restarting.“, dann `stall=content_mismatch` und Rückkehr in die Lobby.
  - Overlay-Paket und Plugin-Paket für RATMAZE1 gleichzeitig an: das Plugin gewinnt (Datenblock 484 476, Marker im RAM). Es gibt keine Warnung über die doppelte Belegung.
  - Datei 1 Byte über der Grenze: `pack` bricht ab (Exit 2) und schreibt nichts: „die Strecke ist zu groß: Datenblock 485157 Bytes, 1 Bytes über der Grenze (Original 186476 + erlaubt 298680 = 485156 Bytes, gemessen im ungünstigsten Modus)“.
- Netplay-Desync (Befund, 2026-12-15): In der ersten 8er-Messsitzung riss nach 10 sauberen Rennen bei LASER die Partie ab. Peer 3 wich ab sim 138 658 ab; CPU, RAM und Dirty gleich, nur `clk` und `tim` verschieden (Takt/Timer). Danach „returning to lobby“ bei Peer 3, die anderen meldeten den Abgang. LASER lief in der zweiten Sitzung sauber. 8 Instanzen auf einem Rechner, Debug-Server-Eingaben nur am Host. Logs lagen im Scratchpad (`desync_2026-12-15/`), Ursache offen (siehe Offene Fragen).
- Variante C, 8 MB (untersucht; gebaut in Teil 3b, siehe unten):
  - Framework hat schon das eingebaute Paket `psx.8mb-ram` (`psx_mod_set_main_ram_8mb`, auch per `[[requirement]]` erzwingbar). Die Netplay-Prüfsumme nimmt die echte RAM-Größe; der Host-Plan gilt für alle.
  - Spiel: Heap-Start fest `0x800C9878` (lui/addiu in `0x8004AB74`), Ende = Datenwort `0x80050ECC` (`0x801FFF00`), nur gelesen (Allocator `0x8004ABEC`, Freigabeprüfung `0x8002B498`). Stack: Start-Code `0x80050EDC` setzt `$sp = 0x801FFFF0`, wächst also in den Heap-Rest hinein.
  - Ein Plugin müsste am Start (Instruktions-Hook nach `lui/ori $sp`, Stelle in `game.toml` `mod_instruction_sites`) `$sp` auf `0x807FFFF0` und das Heap-Ende auf `0x807FFF00` setzen: rund 6 MB mehr Heap.
  - Offen: ob das Spiel auf die 2-MB-Spiegelung baut; wie stark die 4× größeren Netplay-Schnappschüsse Rollback belasten. `0x80050F48` rechnet mit 2 MB die Größe des libc-Heaps (`0x80050EC4`), ob der benutzt wird, ist offen.
- Teil 3b, 8 MB (gebaut ab 2026-12-15, Plan `docs/superpowers/plans/2026-12-15-strecken-editor-teil3b-8mb.md`):
  - Spike (2026-12-15): RATMAZE1 +1 500 000 Bytes Datenblock (Datei 3,4 MB) mit Heap in 8 MB. Einzelspiel: Block 1 686 476 bei `0x8016CFFC`, Marker am Ende im RAM, Runde gefahren, 5,1 MB frei. 8 Peers (Delay-Sync), Figuren 0 2 3 4 9 9 9 9: 50 Ticks/s, desync 0, frei 5 086 828 (Modell 5 086 700). 2 Peers Rollback, getrennt gebaute bytegleiche Pakete: 50 Ticks/s, desync 0, core_mismatch_ticks 0, Marker auf beiden.
  - Plugin `mmr.ram8.heap` (`mods/plugins/mmr_ram8.c`, Stelle `0x80050EEC` in `game.toml`), Paket `mods/preloaded/packages/mmr.ram8` (Feature `heap8`, versteckt, verlangt `psx.enhancement.8mb-ram`). Geprüft 2026-12-15 (Frame 300 nach Start): ohne Mods Heap-Ende `0x801FFF00`, kein Zähler; nur `heap8` an: Log „8mb-ram activated implicitly (required by mmr.ram8/heap8)“, Heap-Ende `0x807FFF00`, `mmr_ram8.applied` 1; nur `8mb-ram` an: RAM getrennt (0x1FFF00 ≠ 0x7FFF00), Heap-Ende bleibt `0x801FFF00`, Herausforderung RATMAZE1 lädt (4,4 s) und fährt normal.
  - Belege mit echten Paketen (2026-12-15, `python3 -m tools.mmtrack pack`):
    - RATMAZE1 +1 500 000: `pack` meldet „verlangt 8 MB RAM (mmr.ram8)“, Manifest mit `[[requirement]]` auf `mmr.ram8/heap8`. Log: heap8 implizit aktiviert (von `test.r8/circuit-ratmaze1`), dann 8mb-ram (von `mmr.ram8/heap8`). 2 Peers Rollback, Gast aus `peerB` mit getrennt gebautem bytegleichem Paket: lädt in 3,7 s, Heap-Ende `0x807FFF00` auf beiden, Marker bei `0x80309838` (über 2 MB) auf beiden, 50 Ticks/s, desync 0, core_mismatch_ticks 0, Führender beendet Runde 1 in 47,88 s.
    - SCALECTR +100 000 (2-MB-Grenze 0): 8 Peers, Figuren 0 2 3 4 9 9 9 9, Delay-Sync: Datenblock 564 088, Marker im RAM, desync 0 bei allen 8, 50 Ticks/s, tail_gap 6 198 932 = Modell (7 476 − 100 000 + 6 291 456) genau.
    - Gast mit 2-MB-Paket derselben Strecke (RATMAZE1 +200 000) und Gast ohne Paket: „LAN content differs between peers; …“, `stall=content_mismatch`, zurück in die Lobby.
    - RATMAZE1 1 Byte über der 8-MB-Grenze: Exit 2, nichts geschrieben, „… 1 Bytes über der Grenze (Original 186476 + erlaubt 6570316 = 6756792 Bytes mit 8 MB RAM, gemessen im ungünstigsten Modus)“.

**Strecken-Editor Teil 4: Spike (2026-12-15, RATMAZE1 Sektion 1, Mod-Tests mit Gas geradeaus):**
- **Wand-Vorlage** (Baum hinter `+0x40`, 4 Knoten, alle 41 Strecken):
  - 113 Quader, alle mit demselben Kopf `+0x00..+0x43` außer Rechteck (`+0/+8`) und Baum-Offset (`+0x40`).
  - Kopf als Hex, Rechteck und `+0x40` genullt:
    `000000000000010000000000000000000010000000000000001000000000000000f0cdcd000000000000000000000000040000000000000000f000000000000000000000`.
  - Grundriss Art 4, Normale (0, 0, 4096), `surface_flags` 0.
  - Ecken auf Bodenhöhe der Sektion. Drehrichtung: `objects._cross_signs` alle −1 (Spielkoordinaten, Ring 0-1-3-2).
  - Höhe: Rechteck-z von Boden − 754 bis Boden. 754 ist auch die z-Spanne im Sektionskopf.
  - Die 71 Vorlagen hinter `+0x3C` (Flags `0x44 …`, Arten 12/28, Drehrichtung +1) sind keine Wände (sichtbare Flächen, Bedeutung offen).
- **Kantentabelle** `0x8001ADA0`, Funktion `0x8001ADE0`:
  - Kante = `(flags & 3) | ((flags & 0x40) >> 4)`.
  - Dreieck: 0 = v0→v1, 1 = v1→v2, 2 = v2→v0.
  - Viereck (gespeichert 0-1-3-2, Ring r0..r3): 4 = r0→r1, 5 = r1→r2, 6 = r2→r3, 7 = r3→r0.
  - Blattbits: 8 = b ist Blatt, 4 = a ist Blatt. 0x10/0x80 zieren nur die Blätter.
  - Der Baumlauf `0x80086990` bricht nach 1000 Knoten ab.
- **Einfügen (Weg A) belegt:**
  - Neue Polygonliste ohne Rasterzelle direkt vor der Objekttabelle. Nachziehen: Sektionsgröße `+0x00`, `+0xAC`, `+0xB8`. Objekttabelle +4 Bytes, Einträge +4, Objekt vor dem zweiten Raster (`+0xB8`), `+0x9E` +1.
  - Andere Sektionskopf-Felder sind keine Offsets. Im Kopf stehen 8 Eckpunkte (Rechteck der Sektion) ab `+0x5C`.
  - Andere Chunks zeigen nicht in Chunk 0: Abgleich aller u32 gegen Listen- und Objektanfänge, nur Zufallstreffer.
  - Folge für den Editor: `spatial.build` würde die neue Liste einer Zelle zuordnen. Zelltabelle bleibt gleich, `build` darf den Index danach nicht neu rechnen.
- **Mod-Tests:**
  - Querbalken (Art 4, 13000–13200 × 8348–10527): Figur stoppt bei x ≈ 12990, gleitet zum Balkenende und fährt vorbei; danach Endwand wie gewohnt (≈ 15110).
  - Unsichtbar: Spielbild vor dem Balken zeigt normalen Boden (`screenshot_file` des Debug-Servers).
  - Dreieck (Art 0, Flags `0x08, 0x09, 0x1E`, wie das einzige Original SK8BOARD Sektion 30 Objekt 0): Figur trifft die 45°-Kante bei x ≈ 13109, gleitet nach −y, fährt um die Spitze.
  - **Konvexes Achteck als ein Quader:** Kette über 8 Randkanten, verteilt auf 3 Vierecke (Fächer). Figur trifft die schräge Seite bei x ≈ 12548 (berechnet ≈ 12546), gleitet nach −y. Ketten über mehrere Polygone gehen also, im Original kommen sie nicht vor.
- **Treffer-Grenze:**
  - Jeder Quader, in dessen Vorfilter die Figur steht, belegt einen Treffer (Array `0x800C0928`, je 0x38 Bytes, Zähler `0x800C1098`), auch ohne Kontakt.
  - Das Spiel nimmt höchstens 34 (`sltiu 0x22`). **Berichtigt 2026-12-22 (Teil 13):** Die Grenze gilt je Objekt, nicht
    für alle Quader zusammen; der Zähler wird vor jedem Objekt auf 0 gesetzt (`0x8008A358`). Belegt: 41 Objekte an einem
    Punkt, das zuletzt geprüfte wirkt noch (Versuch E6, `.superpowers/research/teil13-versuche.md`). Die Build-Grenze von
    16 überlappenden Vorfiltern für Hindernisse ist damit vorsichtiger als nötig; sie bleibt vorerst.
  - Originale: höchstens 14 überlappende Vorfilter-Rechtecke an einem Punkt (STUDENT), Median 7 (z nicht berücksichtigt).
- **Objektzahl und Speicher** (Einzelrennen, 10 s Gas, `perf` und Heap-Tail):
  - ohne Mod: p50 20,0 ms, 29,7 fps, Tail 325 832;
  - +50 Säulen: Tail −7 600;
  - +200: −30 400;
  - +964 (1000 Objekte in der Sektion): −146 528, Bildzeit unverändert.
  - Je Quader mit 4er-Kette: 152 Bytes (Liste 48 + Tabelle 4 + Objekt 100). Es wächst nur der Datenblock, genau um seinen Zuwachs.
  - Ob der Recompiler Gast-Takte für die Physik anrechnet, ist nicht geprüft. Die Bildzeit zeigt nur den Host.

**Strecken-Editor Teil 4: Belege (2026-12-15, RATMAZE1, Figur fährt bei y ≈ 9990 in +x):**
- Blender (MCP, Add-on verlinkt): Ordner importiert (48 Listen), L-Hindernis gezeichnet, „Als Hindernis markieren“, „Mod bauen“ → `blocks` in track.json, Paket gebaut.
- Ordner mit drei Hindernissen (Querwand 13000–13200 × 9500–10700; Schräge 45° von (12000, 10700) nach (13000, 9700), 141 breit; L 12000–12800 × 9600–10600, Schenkel 150/200), zweimal `pack`: bytegleich (sha256 über alle Dateien `5b4f72ce…9f27`). Datenblock 186 476 → 187 084 (+608, 4 Quader: L = 2 konvexe Stücke).
- Einzelrennen, Gas geradeaus (je ein Hindernis):
  - Querwand: Halt bei x ≈ 12 980 (Wand ab 13 000), wippt dort 12 815–12 984.
  - Schräge: bei x 12 562 an die Kante, gleitet nach −y entlang (13 056, 9 587), dann um das Ende herum weiter (15 049, 9 567).
  - L: Halt am senkrechten Schenkel bei x ≈ 12 590 (Schenkel ab 12 600), zwischen den Schenkeln (y 9 762–9 891).
  - Bilder: Grundrisse unsichtbar, Boden sieht aus wie im Original.
- Netplay 2 Peers (Gast aus `peerB`), Zweikampf, Querwand: beide Figuren halten bei x ≈ 12 990, gleiche Positionen auf beiden Peers, Tick 7 321, `desync 0`, `core_desync 0`, `core_mismatch_ticks 0`.
- Netplay 8 Peers, Zweikampf, 5 Figuren, Paket mit drei Hindernissen: Heap-Tail im Rennen 324 944 gegen 325 552 ohne Mod = −608, genau der Zuwachs des Datenblocks; die Quader belegen zur Laufzeit keinen weiteren Heap. `desync 0`, `core_desync 0` (Host und Peer 7).
- Hinweis Testskripte: Bei 8 Peers erscheint die Sprachwahl, bei 1–2 Peers nicht (gespeicherte Einstellung); `np8vs.sh` wählt Deutsch.

**Strecken-Editor Teil 5: Spike (2026-12-16, RATMAZE1, Einzelrennen, `screenshot_file`):**
- **Arten 0/4 sind sichtbar.** Die Annahme „0, 4: unsichtbar, nur Kollision“ (`tools/mm_model.py`) ist falsch. Die senkrechten Glaswände von RATMAZE1 sind Art 4/0 ohne Farbe und ohne Textur. Das Spiel beleuchtet sie zur Laufzeit über die Normale und zeichnet sie durchscheinend. Die Wandkappen oben sind Art 20/16 (Gouraud). Unsichtbar ist nur, was in keiner Rasterzelle hängt (Trägerliste Teil 4).
- **Andere Strecken:** 2034 senkrechte texturierte Wandvierecke auf der Disc (Art 12: 1194, Art 28: 840; GPU-Code 0x2C/0x3C, halbtransparent 0x2E/0x3E nur 14, JAP und WARGAME). Die Texeldichte schwankt je Strecke (STUDENT ≈ 12 × 21 Einheiten je Texel, GREENHOU ≈ 4 × 7). Folge: Eine Kachel nimmt die Weltgröße ihrer Vorlage an, statt einer festen Dichte.
- **Einhängen belegt:**
  - (a) Als neue Gruppe an die Liste der Zelle angehängt (vor `FFFF FFFF`): sichtbar. Der Mittelpunkt bleibt in der Zelle, `spatial.build` ist gleich.
  - (b) Als neue Liste in einer leeren Zelle (RATMAZE1 Sektion 0, Zelle 60, Liste an der Einfügestelle von Teil 4): sichtbar.
  - Nachzuziehen ist dasselbe wie in Teil 4: Sektionsgröße, `+0xAC`, `+0xB8`, Zellen, Baumindizes. Bei (b) zusätzlich der Zelleintrag.
  - Vorsicht Basis: Liegt die neue Zelle in der Tabellenreihenfolge vor der ersten belegten, wird sie zur Polygonbasis. Dann muss die neue Liste vor die alte Basisliste. Damit bleiben alle alten Indizes gleichmäßig verschoben. Nicht im Spiel getestet.
  - Auf RATMAZE1 Sektion 1 sind alle 18 Zellen belegt; auf der Disc sind 16 059 von 21 845 Zellen leer.
- **Stil:**
  - Glas: Art 4 + Deckel Art 20, Kopie der Endwand bzw. Wandkappe; sieht aus wie die Originalwände.
  - Textur: Art 12, Kopie eines Rohrvierecks; undurchsichtig, verdeckt die Figur korrekt.
  - Klotz über einer Zellgrenze (in der Zelle des Mittelpunkts eingehängt): vollständig sichtbar.
- **Rückseiten:** Ein Klotz mit umgekehrter Eckenfolge und Normale ist ebenfalls sichtbar. Das Spiel lässt keine Rückseiten weg; die Normale bestimmt nur das Licht.
- **Höhe:** 754, 1500 und 3000 werden gezeichnet, nicht abgeschnitten. Belegte Grenze: 3000.
- **Last** (Klötze zu 5 Flächen, je 220 Bytes): ohne Mod p50 20,04 ms, Tail 325 832.
  - 100 Klötze: p50 20,04 ms, Tail −22 000;
  - 400: 20,04 ms, −88 000;
  - 800 (4000 Flächen): 20,26 ms, −176 000.
  - Originalwände bleiben vollständig, kein Absturz. Der Speicher sinkt genau um den Datenzuwachs.
- **Formatgrenze:** Bei 1600 Klötzen (352 KB) laufen die Baumindizes über 0xFFFF (Index × 4 ab Polygonbasis); neue Flächen schieben die Polygone dahinter nach hinten. Blätter liest das Spiel vorzeichenlos: Die Originale haben 10 116 Blattwerte über 0x7FFF (z. B. BATH 42 214). Grenze also < 0xFFFF, d. h. knapp 256 KB Polygondaten zwischen Basis und letzter Wand; der Build meldet das (Korrektur 2026-12-16: die Teil-4-Grenze 0x7FFF war zu streng).

**Strecken-Editor Teil 5: Belege (2026-12-16, RATMAZE1):**
- Ordner mit drei sichtbaren Hindernissen wie in Teil 4 (Querwand 13000–13200 × 9500–10700; Schräge von (12000, 10700) nach (13000, 9700); L 12000–12800 × 9600–10600, 1500 hoch), Stil automatisch = `beleuchtet` (RATMAZE1 hat nur Glaswände).
  - Build zweimal bytegleich; `pack` zweimal bytegleich (GT sha256 `2a4c21f6bb18…`).
  - Über das Blender-Add-on (headless, echte Disc) gebaut: dieselbe GT.
  - Datenblock +3340 Bytes (unsichtbar: +608).
- Einzelrennen: Die Hindernisse sind als hohe Glaswände sichtbar, die Figur hält vor dem L an (x 11786–11990 bei Wand x = 12000). Gegenprobe mit `visible: false`: x 11777–11942. Die sichtbaren Flächen ändern die Kollision also nicht.
- Bildzeit p50: ohne Mod 20 040 µs, sichtbar 20 036 µs, unsichtbar 20 043 µs (fps 29,68).
- Heap-Tail im Einzelrennen schwankt je Lauf um bis zu ±12 KB (Zuteilungen während des Rennens):
  - sichtbar 322 492 / 314 336 / 314 336;
  - unsichtbar 317 028 / 337 704 / 325 224;
  - ohne Mod 325 832.
  - Je ein Lauf trifft den Datenzuwachs genau (−3340 bzw. −608).
- Netplay:
  - 2 Peers, Zweikampf: beide Figuren halten vor den sichtbaren Wänden, desync 0, core_desync 0.
  - 8 Peers (`np8vs.sh`): Tail 325 552 → 322 212 (−3340, genau der Datenzuwachs), desync 0, core_desync 0.
- Disc-Durchlauf texturierte Stile (je Strecke mit Art-12/28-Wänden ein sichtbarer 400er-Klotz mitten auf die erste Bodenebene, erster texturierter Stil):
  - 19 bauen und lesen sich wieder ein;
  - 4 Meldungen aus Teil 4 (CONSOLE, GREENHOU, TRAIN2: Sektion ohne Polygonlisten; SCALECTR: Klotz ragt über den Boden);
  - 11 ohne waagrechte Bodenebene;
  - kein Absturz.

**Strecken-Editor Teil 7: Belege (2026-12-20):**
- Export → Build ohne Änderung: 41/41 bytegleich (39 neues Format, NURSERY/RATMAZE2 mit
  Abzweigung bleiben im Altformat).
- Umbeschriftung gegen Spike-Variante `mehrr2` (RATMAZE1, im Spiel belegt): Chunk 9 gleich,
  Zellraster bis auf eine Grenzzelle gleich (Spalte 9 Zeile 0: 10 statt 11; der Spike rechnete
  mit genäherten Rastermaßen).
- `line` auf dem Nutzerordner RATMAZE1 (Klotz 8888–10888 × 6010–6989): „kein Platz zum
  Ausweichen“ – richtig, bis zu den Wänden bei y 5849/7258 bleiben 161/269. Kopie mit Klotz
  400 × 400 (9800–10200 × 6337–6737, Höhe 600): 2 Punkte bei y 7037 eingefügt, Punkt 7
  entfernt; zweiter Lauf 0. `pack` zweimal bytegleich.
- Je Strecke ein 400er-Klotz auf der Linie: 11 Umweg, 5 Meldung (3 kein Platz, 2 Punkt 0 zu
  nah), 25 ohne passende waagrechte Bodenebene/Gabel übersprungen, 0 Abstürze; alle Umwege
  schnittfrei und beim zweiten Lauf unverändert.
- Original-Quader, durch die die Originallinie fährt, sind keine Wände (BATHROOM: 188 hohe
  Stufen); sie zählen für den Umweg nicht.
- Einzelrennen (offscreen, Spieler fährt per Autolenkung): drei Computerfahrer je drei
  Durchfahrten am Klotz, 0 Proben im Klotz, Rennen endet (Ergebnisliste 47,39 / 56,06 /
  1:10,85).
- Netplay 2 Peers Zweikampf mit dem Paket: Rennen läuft, desync 0, core_desync 0.

**Strecken-Editor Teil 6: Spike und Belege (2026-12-19, RATMAZE1):**
- Anlass: Ein sichtbarer Klotz des Nutzers war auf Mice N Easy kaum zu sehen. Ursache: Die Strecke
  hat als Wandstil nur `beleuchtet` (Glas, Art 4), und das Spiel zeichnet ihn durchsichtig wie die
  Glasscheiben. Es fehlen keine Flächen (Screenshot im Spiel).
- Texturen auf RATMAZE1: nur Krümelboden (`0008_2160`, `0008_21a0`) und zwei 16 × 1-Verläufe; als
  Wand unbrauchbar.
- Art 20 (Gouraud-Viereck, 52 Bytes): 4 × (x, y, z, u16) + Normale + 3 Farbwörter (Code im
  ersten: 0x38 deckend, 0x3A halbtransparent). Die vierte Eckfarbe liegt in den u16 von v0
  (r, g) und v1 (b, 0); an vier Originalflächen geprüft (z. B. d5e7ff/d9ecff/d3e7ff, v0/v1 =
  d9ec/ff00). Die u16 von v2/v3 (z. B. 9403/80c0) bleiben aus der Vorlage (Bedeutung offen).
- Vorlagen: 38 von 41 Strecken haben ein deckendes Art-20-Polygon, 29 davon senkrecht. Ohne:
  BONUS2, JAP, JETSKI.
- Disc-Durchlauf (farbiger 400er-Klotz mitten auf der ersten Bodenebene): 22 bauen und lesen sich
  wieder ein, 3 ohne Farbvorlage, 5 Meldungen aus Teil 4 (BONUS3, CONSOLE, GREENHOU, TRAIN2:
  Sektion ohne Polygonlisten; SCALECTR: ragt über den Boden), 11 ohne waagrechte Bodenebene,
  kein Absturz.
- Ordner des Nutzers plus ein Klotz vor dem Start (`farbe:c05030`, `farbe:30a050`, Höhe 1000):
  `pack` zweimal bytegleich (GT sha256 `8df1cc8664dd…`, unsichtbar `045ffc2299d2…`; nach dem
  Deckel-Fix `fce1e42cb8a5…`, wieder zweimal gleich). Datenblock +936 Bytes sichtbar (nach dem
  Fix +988, Deckel gekachelt), +304 unsichtbar.
- Einzelrennen: Klötze deckend und schattiert sichtbar. Halt vor der Kante x = 11400: sichtbar
  x 11365–11398, unsichtbar 11330–11397 (gleiche Startspur).
- Netplay: 2 Peers Zweikampf, beide sehen den Klotz und halten davor, desync 0, core_desync 0;
  8 Peers (`np8vs.sh`) im Rennen, alle 8 desync 0 / core_desync 0, Klotz im Bild.
  Die Menü-Skripte liefen im ersten Versuch nicht bis ins Rennen (Figuren-/Streckenwahl hing),
  im zweiten schon; Ursache Timing, nicht die Strecke. Beide Netplay-Läufe waren vor dem
  Deckel-Fix (nur gezeichnete Flächen geändert, keine Kollision).
- **Deckel waren seit Teil 5 unsichtbar** (Review-Befund nachgeprüft): Alle 590 Originalböden mit
  Normale nach oben laufen in x/y gegen den Uhrzeigersinn (Ring 0-1-3-2), unsere Deckel liefen
  im Uhrzeigersinn; das Spiel verwirft sie. Im Spiel waren nur die Wände zu sehen, bei jeder
  Größe und auch innerhalb einer Zelle. Fix: Deckel gegen den Uhrzeigersinn und auf einem
  1024er-Raster zerschnitten. Danach im Spiel deckend sichtbar (Klotz über einer Zellgrenze und
  2500 × 2500). Teil-5-Builds mit sichtbaren Klötzen ändern dadurch ihre Bytes.

**Strecken-Editor Teil 10: Spike eigene Texturen (2026-12-20, RATMAZE1, offscreen):**
- Werkzeuge: `.superpowers/tools/t10run.sh` (wie t9run, Spiel läuft danach weiter),
  `vramdump.py <prefix>` (ganzes VRAM als PNG/.bin; `vram_peek` liefert höchstens 128 breit).
- VRAM im Rennen: x 0–511 zwei Bildpuffer; Streckentexturen ab x 512, y 128. Jede Strecke legt
  ihre Kacheln (32 × 32 Halbwörter) dorthin; beide MUNG-Einträge tragen bei allen 41 Strecken
  dieselben Stellen. RATMAZE1 12 Kacheln (x 512–607, y 128–255), DOMESTIC 184 = die Vereinigung aller. Die Vereinigung aller 41 Strecken deckt x 512–1023, y 128–511 fast ganz.
  Was eine kleine Strecke frei lässt, sind Menüreste (Figurenbilder der Auswahl); große Strecken
  überschreiben es mit eigenen Texturen.
- Freie, im Rennen unberührte Bereiche auf RATMAZE1 (Einzelrennen und Zweikampf gleich), u. a.
  x 800–895 × y 256–511 (eine ganze 4-Bit-Seite x 832, y 256).
- **Mehr Kacheln gehen:** `pack` verbot bisher einen größeren VRAM-Teil (ungeprüfte Vorsicht).
  Mit Umgehung (Wegwerf-Skript): 3 verdoppelte Kacheln je Eintrag → Rennen normal; 3 neue
  Kacheln bei (832, 256), (832, 288) (Bild 64 × 64, 4 Bit) und (864, 256) (Palette, 16 Farben)
  → liegen im Spiel-VRAM genau so. Der VRAM-Teil kostet keinen Heap (Tail 8 Peers 325 336,
  vorher 325 552; Differenz = Deko-Polygone).
- **Bild im Spiel:** Deko-Platte (schwebend) und senkrechtes Schild mit Art-12-Vorlage, tpage
  auf Seite 13 | 0x10 (4 Bit), CLUT (864, 256), UV 0..63, Farbe 128: Testbild scharf und
  farbrichtig, beide Seiten. 8 Läufe Einzelrennen: 7 bis ins Rennen; der erste hing auf dem
  Figurenbild nach dem Laden (Animation lief, Tasten ohne Wirkung). Sein erstes Bild zeigte
  noch das Menü, also verrutschte Menü-Eingaben; nicht wieder aufgetreten (offen).
- Zweikampf 8 Peers (`np8vs.sh`, 5 Figuren): Rennen, Bild sichtbar, Kacheln und Palette im
  VRAM unversehrt, desync 0, core_desync 0.

**Fliegen auf FLYONBEE (2026-12-24, offscreen gemessen und Code gelesen; ausführlich, git-ignoriert: `.superpowers/research/flug.md`):**
- Das Spiel hält die Höhe über dem Boden selbst (`0x80097748…0x80097894`), keine Taste ändert sie im Stand; Hoch/Runter mit Gas ist nicht
  gemessen. Gleichgewicht 1059 bis 1741 über Boden (gerechnet, Welle über x/y), gemessen im Mittel 1448. Die Fahrlinie spielt keine Rolle.
- Kennung: oberes Halbbyte der Flags in der Streckentabelle `0x8006581C` (+8), je Fahrer `+0x17C`, Verzweigung `0x80097740`; nur FLYONBEE
  hat 1. Gegenprobe im RAM: JETSKI mit 0x12 fliegt, FLYONBEE mit 0x42 fährt. Es steht nicht in der `.GT`.
- Die Flughöhe gibt ein im Bild nicht sichtbares Relief vor (vier Objekte Typ 7). Böden mit Material 0 überschreibt der nächste geprüfte
  Boden (`0x8008A77C…0x8008A7D8`): Eigene Böden tragen die Biene nur mit `material` ungleich 0 (Plateau 600 hoch, Material 3, belegt).
- Offen: KI über eigenen Böden, Rampen im Flug, unsichtbare Flugböden, Netplay.
- **Eigene Flugstrecke, Versuch (2026-12-29, offscreen):** Oval mit Vorlage FLYONBEE (`Template("bee2", 3, 0, 0)`, nur im Versuchsskript, `.superpowers/research/teil30-biene/`)
  baut ohne weitere Änderung. Als eigene Strecke auf Seite 2 (Teil 28) kommt das Fliegen von selbst mit, weil das Spiel dort die Nummer der Vorlage sieht. Zeitfahren mit Autopilot:
  3 Runden (10,76 / 10,68 / 10,68 s), alle gezählt, Rekord und Geist da, Höhe im Median 1365. Der Hintergrund endet auf dem Bild teils schwarz.
  Rennen gegen vier Computerfahrer (Direktstart, 48 s beobachtet): Alle vier fliegen die Strecke und zählen Runden (nach 40 s in Runde 2 bis 3), Höhe einzeln bis 3159.
  Rand **mit** Wänden (500 hoch): Sie halten die Biene, obwohl sie darüber fliegt; geradeaus mit Gas blieb sie 15 s an der Kurve hängen (x um 16 270).
  Rand **ohne** Wände (`wand` links/rechts false): Sie fliegt hinaus und wird bei x 18 900 bis 19 300, rund 3000 neben der Straße, zurückgesetzt (4 von 4), etwa 1 s später
  geht es weiter. Wunsch des Nutzers: so wie im Original, nur Linien am Boden, wer zu weit weg fliegt oder abkürzt, scheidet aus. 3000 ist dafür eher weit,
  ob es sich enger stellen lässt und ob Abkürzen innen (Oval) auffällt, ist offen.
- **Jetski als Vorlage im Editor (Teil 32, 2026-12-29, alles offscreen):**
  - Jetski ist allein das obere Halbbyte 4 der Streckenflags (`0x8006581C`, +8); nur JETSKI hat es. Kielwasser und Platschen hängen am Bodenmaterial 0 der Vorlage. Das Wasser ist ein stehendes Bild.
  - JETSKI hat keine Farbfläche der Art 20. Das Spiel zeichnet sie dort trotzdem: `base.PLAIN` ist eine selbst gebaute, damit gehen Farben, Startlinie und farbige Deko (im Rennen angesehen).
  - Computerfahrer an vier Hindernissen auf dem Oval, zweite Runde nach der Uhr des Spiels (je ein Rennen): scharfer Umweg 14,5 / 15,9 / 17,5 / 19,9 s, weiche Bögen (`course.ON_WATER`) 10,2 / 11,5 / 11,5 / 14,6 s.
    Kein Platz für den Bogen oder Straße über sich selbst: es bleibt der scharfe Umweg (`trackdir._past`).
  - Zeitfahren auf der Palmenbucht (2026-12-30): `ghost.SPEED` 2600 statt 2300 gibt Rekord 38,68 s und ersten Geist 45,64 s; ferngesteuert 37,16 s, Computerfahrer im Rennen 38,6 bis 55 s.
  - Große Bodenflächen aus „Deko, Boden“ haben Kacheln von 1000: Am Bildrand fehlen welche, dort ist es schwarz. Der eigene Raum (Kacheln 512) hat das nicht, auch nicht auf JETSKI (zwölf Bilder einer Runde).
    Die Palmenbucht nutzt ihn jetzt, das spart auch 950 Deko-Flächen.
  - **Messfalle:** Bei ausgelastetem PC läuft das Testspiel in Zeitlupe. Wer nach der echten Uhr misst, hält das für nicht gezählte Runden. Rundenzeiten im Spiel lesen (`+0x240` der Figur).
- **Biene als Vorlage im Editor (Teil 30, 2026-12-29, alles offscreen):**
  - Ohne Wände zeichnet der Bau Linien am Boden (`road.LINE` 70 breit, Aussehen der Wände). Mehr als `base.LEASH` = 700 neben der Straße nennt das Zellraster die
    tödliche Oberfläche 44: Sie wirkt auch auf fliegende Figuren. Geradeaus hinaus und quer durch die Mitte des Ovals: beide Male zurückgesetzt (je 2 von 2).
  - Neben der Straße liegt unsichtbarer Boden auf ihrer Höhe (`Road.aprons`), sonst sackt eine Biene am Berg auf das Netz ab.
  - Hindernisse: Der eckige Umweg für Läufer trägt Bienen aus der nächsten Kurve. Beim Fliegen führt die Linie in weichen Bögen vorbei (`course._bows`, `SWING` 2400) und
    entsteht schon beim Bau: Nachträglich verlegt nannten die Zellen falsche Punkte, und alle verfehlten die nächste Kurve. Danach 0 Rücksetzer bei fünf Figuren.
    Hindernisse bis 700 Höhe (`trackdir.LOW`) werden überflogen. Berg und Tal bis über 30° ohne Rücksetzer.
  - Kreuzungen lehnt der Bau ab: Die Bienen fliegen so hoch, dass sie an die Brücke stoßen.
  - Netzspiel zu zweit: desync 0, 132 Prüfsummen auf beiden Seiten gleich.
  - Geist: 2550 je Sekunde, 1400 über der Linie. Sein Bild im Zeitfahren ist noch nicht angesehen.
- **Mehr Platz für eigene Bilder (Teil 30):** Kacheln, die nur Flächen der Vorlage zeigen, sind auf einer neuen Strecke ohne deren Hintergrund frei
  (`images.spare_tiles`): RATMAZE1 +4, SLICDICE +76, TOYSWEEP +114, DIY +110, SK8BOARD +58, FLYONBEE +132. Kacheln mit Paletten und benutzte Texturen bleiben.
  Gegenprobe im Spiel auf Vorlage FLYONBEE, DIY, SLICDICE, TOYSWEEP, SK8BOARD: diese Kacheln mit Rauschen gefüllt, je ein kurzes Rennen mit fünf Figuren, auf den Standbildern
  kein Bildfehler. RATMAZE1 (nur 4 Kacheln) und selten gezeigte Effekte sind nicht geprüft.
- **Eigene Räume (Versuch 2026-12-29, offscreen):** `room.py` schreibt Chunk 10 selbst: Boden und vier Wände mit eigenen Bildern, auch in HD. In `track.json` unter `strasse.raum`
  (`boden`, `wand` als Reihen von oben nach unten, `flecken`, `rand`, `tiefe`). Kopf einer Fläche: Länge, 0, Schritt (3 × u32), vier Ecken (4 × s16 ab 12), Ursprung ab 44, 17 bei 56 (Bedeutung
  offen, bei anderen Flächen 0 bis 31), Drehung 3 × 3 (s16, 4096 = 1) ab 60, Verschiebung ab 80. Acht Flächen des Spiels nachgebaut: gleich bis auf Rundung der Ecken und einmal die 17.
  Kacheln von 3000 zeichnet das Spiel nicht, bei 1024 fehlen am Bildrand welche (schwarz), bei 512 auf den Standbildern keine. Bienenstrecke: Deko 725 statt 1819 Flächen, eine
  beobachtete Runde (40 s) mit fünf Figuren ohne Rücksetzer und ohne schwarze Stellen auf zwölf Bildern.
- **Möbel im Raum (Teil 31, 2026-12-29):** `strasse.raum.moebel` = Liste aus `art`, `form` (kasten, tisch), `ort`, `hoehe`, `masse`, `drehung`, `wand`, `unter`, `stile`; `licht: true` rechnet Helligkeit in die
  Ecken der Gitter. `room.places` (Python) und `platz` in `moebel.js` müssen dasselbe rechnen, `moebel.test.mjs` und `test_room.py` halten dieselben Zahlen fest.
  Vorrat: `texturen/moebel.json`, eingerichtete Räume: `texturen/raeume.json`; Bilder für Kleines tragen in `texturen.json` `seite: 64`, das kostet 4 statt 16 Plätze.
- Gemessen (offscreen, Oval): Küche 21 Stück, 126 Gitter, 3295 Kacheln, 120 von 176 Bildplätzen; Kinderzimmer 124, Garten 128. Je ein Rennen von 17 s mit fünf Figuren, niemand schied aus.
  Bildrate Küche mit und ohne Raum gleich (23,83 im Mittel samt Laden). Kinderzimmer auch auf SLICDICE, TOYSWEEP, DIY, SK8BOARD (je 12 s). Küche in HD und Kameraflug auf Standbildern richtig.
  Netplay, Zweikampf in der Küche, einer mit HD, einer ohne: `desync 0`, `core_desync 0`.
- **Chunk 10 malt das Spiel in der Reihenfolge der Datei**, Späteres über Früheres, ohne Tiefe und ohne Rückseiten wegzulassen (belegt: Schrift auf einer Packung war spiegelverkehrt, bis die Folge stimmte).
  Darum sortiert `room._far_first` für die Blickrichtung des Rennens (+x, −y, nach unten). Der Anfang des Kameraflugs sah richtig aus (5 s, Küche), der Rest ist nicht angesehen.
- Offen bei Räumen: ganzer Kameraflug, F4 im möblierten Raum, übrige Vorlagen. Die vordere Bande mit Bild zeigt stellenweise die Straße durch (Sortierung).
- **Wunsch des Nutzers (2026-12-29), für später:** alles Wissen zum Editor in einer MD-Datei beim Editor, damit auch eine andere KI ihn bedienen kann;
  ob der Editor ein eigenes Repo bekommt, ist offen. Außerdem eigene Räume/Kulissen (wie die Küche der Originale) für neue Strecken.
  Wunsch des Nutzers: Skateboard- und Bienenstrecke sollen im Aussehen zu ihrem Thema passen.

**Strecken-Editor: Figur steckt in der Wand neuer Strecken (2026-12-27, offscreen gemessen, behoben):**
- Die Mitte einer Figur kommt bis auf 0 bis 28 an die Wandlinie heran (45 Proben). RATMAZE1 zeichnet seine Wände 60 dahinter (210 Flächen),
  DIY und TOYSWEEP genau darauf. Neue Strecken zeichneten sie genau darauf: Der halbe Körper steckte darin.
- Dazu malt das Spiel nach der mittleren Tiefe einer Fläche. Eine 800 × 500 große Wandfläche kam so vor die ganze Figur.
- Jetzt (`base._drawn`): gezeichnete Wand 60 hinter der Linie (`road.BEHIND`), die Straße reicht bis darunter. Die Wand hinter den
  Figuren (Kamera blickt immer nach +x, −y) ist in kurze Stücke geteilt und reicht in Farbe unter die Straße, damit ihre Mitte
  tiefer liegt. Mit Textur geht das nicht, dort feiner geteilt. Vor ihr liegt ein schmaler Bodenstreifen für die Füße.
- Kollision und Fahrlinie sind unverändert (136 Objekte verglichen). Streckendaten: +35 % mit Farben (152 200 lang: 197 → 266 KB),
  mit Texturwänden bis +88 %.
- Bleibt: Die Wand vor der Figur verdeckt sie weiterhin, wenn sie hoch ist (500 verdeckt gut 200 der Straße).

**Strecken-Editor Teil 21: Hindernisse und vordere Wand (2026-12-27, offscreen gemessen):**
- Vordere Wand höchstens 120 hoch gezeichnet (`road.FRONT`): Figur 19 bis 47 davor ganz zu sehen, fünf Stellen, flach und am Hang. Stoßkörper unverändert.
- Hindernis: Körper 60 größer als gezeichnet. An 12 Stellen (Abstand 10 bis 48): davor ganze Figur; dahinter bei Höhe 200 Kopf und mehr, bei 500 fast verdeckt.
- Große Straßenstücke malte das Spiel über die Kastenseiten (sortiert wird nach der mittleren Tiefe). Darum unter dem Kasten ein Loch, die Straße daneben fein
  geteilt (`base.NEAR` 120), die Seiten 8 tiefer (`blocks.SUNK`).
- Hügelstrecke aus dem Editor mit fünf Hindernissen, ein Rennen, 5 Figuren, 95 s: niemand scheidet aus, 3 Runden beim Spieler und einem Rivalen gezählt, die anderen auf Runde 2,
  keiner hängt fest. Der Hinweis „finden die Computerfahrer vielleicht nicht den richtigen Weg“ kam dort an drei Stellen und traf nicht zu.
- **Zweikampf, gleiche Strecke** (1 Mensch, 4 Rivalen): Beim Fahren ist die Kamera dieselbe wie im Rennen, Richtung −45,0°, Neigung 56,3° (über 900 Messungen, fast eine ganze Runde).
  Sie dreht sich nur bei „POINT WIN“ und in der Ergebnistafel. Vordere Wand und Hindernis verdecken die Figur dort auch nicht. Ein Match lief bis zum Sieger.
- Speicher, Strecke mit Länge 152 200: `.GT` 903 168 Bytes, vor und nach Teil 21 gleich; mit 30 Hindernissen 1 071 104, rund 5600 je Hindernis. Dann verlangt das Paket 8 MB.
- Editor: 139 564 lang mit 30 Hindernissen 24 / 39 ms von der Maus bis zum Bild (Median / 95 %); die Fahrlinie braucht dort rund 3 s, nebenher.
- Fünf umgebaute Originalstrecken: `.GT` bytegleich mit dem Stand vor Teil 21.

**Strecken-Editor Teil 20: Kamera des Rennens (2026-12-27, offscreen gemessen):**
- Weltmatrix aus der GTE (`gte_state`), Auge = −R⁻¹·T. H = 512, Bildmitte (256, 128), x mit 1,5 gestreckt: Bild 4:3, senkrecht 28,07°.
- RATMAZE1, drei Runden: Auge 2381 bis 2516 neben und 3686 über der Figur, Neigung 56,4°, Blickrichtung fest −45° (x+, y−). Sie dreht sich in Kurven nicht mit.
- Chunk 5: {u16 Abstand waagrecht, u16 Höhe, s16 Richtung (4096 = Kreis), 0}, je Voreinstellung 8 Bytes. Neue Strecken: `base.CAMERA` = 2457, 3686, 512.
- Neue Strecke mit Hügel (900 hoch): 2456 daneben; Höhe folgt verzögert, 3546 bis 3841 über der Figur, im Flachen 3686.
- Wände: Das Spiel zeichnet sie der Straße entlang. `Road.walls()` gibt die Stoßkörper mit Stufen (`low`, `high`), nicht das Sichtbare.
- Messfalle: Alle 41 Einträge der Streckentabelle auf RATMAZE1 (Nr. 32) gesetzt, dann Zeitfahren über einen anderen Platz: Der Lader `0x8003C570` läuft endlos.
  Über den eigenen Platz (Übungsstrecke unten im Menü) lädt dieselbe Strecke. Ursache nicht untersucht.

**Strecken-Editor Teil 19: Name, Bild und Umriss der Streckenauswahl (2026-12-27, im Spiel belegt, offscreen):**
- Tabelle in `SLES_019.21` ab `0x8006581C`: 41 × {Zeiger Name, Zeiger Dateiname, u32}. Der Dateiname steht direkt hinter dem Namen; der Bau packt beide
  neu und verschiebt den zweiten Zeiger. Platz: RATMAZE1 14, SLICDICE 18, TOYSWEEP 19 (22 wären da), DIY 19, SK8BOARD 18 Zeichen.
- Menüschrift: A–Z, 0–9, Leerzeichen, `! " - . / : ?`, jedes Zeichen mit eigener Breite (`menu.WIDTHS`). Breitester Originalname 182 Punkte
  (YELLOW BONUS TRACK); ab etwa 194 läuft der Name links aus dem Bild. Grenze im Bau: 183.
- `MANIACS/DATA/TRACKSEL.MNG`: Umrisse ab `0x25F8` (je `SPL`, Anzahl, Punkte 4 × s16), Bilder ab `0xBC6C` (je Länge und MDEC v3, 128 × 64). Die
  Längenfelder der beiden Blöcke zählen ihren 12-Byte-Kopf mit. Der Umriss ist ein offener Zug, das Spiel zeichnet die beiden Enden nicht: Mit den
  ersten drei Punkten noch einmal am Schluss ist der Ring geschlossen.
- Code: `mdec.py` (Bild lesen und schreiben), `menu.py` (Tabelle, Name, Umriss), `portrait.py` (gezeichnetes Bild). Das Paket ändert die EXE per
  Patch und die `.MNG` per Overlay, je Strecke nur die eigenen Stellen.
- Im Spiel: fünf Pakete zugleich, alle 41 Einträge angesehen; das Ladebild zeigt den Namen auch. Rennen auf SLICDICE (Bestzeit 37,32 s) und DIY, je 3 Runden,
  0 ausgeschieden. Ohne Pakete alles original. 41 Exporte und die Pakete umgebauter Originalstrecken ohne `menue` bytegleich mit vorher.
- Editor: Reaktion beim Ziehen 17 / 18 ms, bei Länge 139 564 19 / 20 ms (Median / 95 %).

**Android: Ruckeln, das jede Runde schlimmer wird (2026-12-29):**
- Gemessen auf dem Tablet (Skatepark, Zeitfahren, HD): Grafikspeicher („Gfx dev“) von 471 auf 1010 MB, dabei von 25 auf 11 Bilder je Sekunde, Ton stockt. Der Zeichen-Thread
  lag bei 96 %, davon 60 % im Betriebssystem (48 000 Seitenfehler in 5 s), der Speicher war fast ganz ausgelagert. HD-Bilder ausblenden half kaum (11–17 Bilder), weil sie geladen bleiben.
- Ursache: Mehr zusammengesetzte HD-Bilder je Runde (rund 400), als der Zwischenspeicher fasst (256). Jedes neu gebaute bekam einen neuen Namen, also eine neue Kopie auf der
  Grafikkarte; die alte blieb bis zur Grenze von 2 GB liegen.
- Behoben in `psxrecomp`: Der Name kommt aus dem Inhalt, eine vorhandene Kopie wird genommen, ohne neu zu bauen. Die Grenze zählt die kleineren Stufen mit, die Suche geht nicht mehr
  alle 4096 Plätze durch. App: Grenze 256 MiB (`GameActivity`). PC, drei Runden: 70 → 136 → 156 → 162 MB, dann flach. **Auf dem Tablet noch nicht nachgemessen.**
- Eigene Strecken: Der Rekord in der Auswahl blieb alt, wenn ein Rennen abgebrochen wurde (das Spiel trägt ihn erst beim Verlassen des Ergebnisses ein). Jetzt aus der Datei; im Spiel geprüft (40,88).

**Strecken-Editor Teil 18, Stufe 1: Belege (2026-12-27, offscreen):**
- Eigener Editor: `python3 -m tools.mmtrack edit`. Server auf 127.0.0.1 mit Kennwort (`server.py`), Strecke als Daten
  (`project.py`), Kurve im Kern (`curve.py`), Seite in `tools/mmtrack/editor/`.
- „Fahren“ startet aus einem Testordner mit Verweisen auf `build-release` (Listen in `play.py`). Zwei Strecken mit Hügeln
  (Rundenlänge 40 011): Mice N Easy, 5 Figuren, 80 s, Spieler 3 Runden (24,0 / 46,1 / 68,3 s), 0 ausgeschieden;
  Blueprint Sprint im Zeitfahren, 3 Runden, Geist da, Rekord 22,84 s.
- Prüfsummen von 11 985 Dateien (`build-release`, `saves`) vorher und nachher gleich, dazu 8 neue im `cache` (zwei übersetzte
  Overlay-Teile, wie beim normalen Spielen). Nicht lesbar und damit ungeprüft: `ttk/combobox.tcl` und `ttk/entry.tcl` (siehe Offene Fragen).
- Mit leerer Speicherkarte sind im Zeitfahren alle fünf Vorlagen wählbar, im VS nur Mice N Easy.
- Reaktion von der Mausbewegung bis zum Bild (Median / 95 %): Oval 17 / 18 ms, Länge 139 564 19 / 19 ms.
- Namen der Strecken stehen in der EXE (MICE N EASY Datei 0x541f8, BLUEPRINT SPRINT 0x53fbc).

**Strecken-Editor Teil 17: Aufbau einer ganz neuen Strecke (2026-12-26/27; Code gelesen, Daten verglichen, im Spiel gefahren):**
- Protokolle und Skripte (git-ignoriert): `.superpowers/research/teil17-tor.md`, `teil17/` (`oval.md`, `code.md`, `tor/`, `t8/`, `pruefung/`,
  `spielbericht.md`).
- **Laden:** `0x8003C570` prüft nach jedem Handler, ob er genau am Chunk-Ende aufhört, sonst `break` (`0x8003C748…75C`). Einen Chunk weglassen ist erlaubt,
  Anzahl 0 nicht überall (Chunk 10: `break`). Darum schreibt der Bau nie einen leeren Chunk.
- **Welcher Eintrag der `.GT`:** Modus 0 und 1 (Zweikampf, Team) Eintrag 1, sonst Eintrag 0 (`0x80028DD0…DEC`). Beide bekommen dieselben neuen Chunks. Nur
  der Baustempel (Chunk 13) bleibt je Eintrag verschieden, wie im Original.

  | Chunk | Inhalt | Neue Strecke |
  |---|---|---|
  | 0 | Abschnitte | **neu:** Abschnitt 0 = Fangnetz, danach die Straße |
  | 9 | Fahrlinie | **neu** |
  | 11 | Start, Rücksetzorte, fliegender Start | **neu** |
  | 19 | Kameraflug | **neu** |
  | 6 | Sammelteile | **neu**, Arten aus der Vorlage; ohne Teile (und auf SK8BOARD) **weggelassen** |
  | 1 | bewegliche Teile, Objekt des Kameraflugs | **gekürzt** auf Typ 13 (Kameraflug) |
  | 10 | große Hintergrundflächen | **gekürzt** auf Fläche 0, 2100 unter die tiefste Stelle geschoben; bei `hintergrund: false` **weggelassen** |
  | 5 | Voreinstellungen der Rennkamera | **ergänzt** um die von RATMAZE1 (`0x999, 0xE66, 0x200, 0`), wo sie nicht schon zuletzt steht. Das Rennen beginnt mit der letzten (`0x800A32FC`) |
  | 20 | Untergrundmuster | **behalten**; auf SLICDICE (Nr. 76) und DIY (Nr. 66) um ein Muster nur aus 44 (tödlich auch in der Luft) **ergänzt** |
  | 12, 15 | Modelle und Bahnen beweglicher Teile | **weggelassen** |
  | 13, 18, 4, 21, 2, 22, 14, −3 | Stempel, Fahrwerte, Richtungskacheln, Materialkacheln, Licht, ungelesen, Materialien, Klänge | **behalten** |

- **Größe des Oval-Projekts aus `new`** (Datenblock, Original → neu): RATMAZE1 186 476 → 42 260, SLICDICE 433 956 → 60 088, TOYSWEEP 438 708 → 69 296,
  DIY 375 984 → 56 900, SK8BOARD 447 640 → 67 288.
- **Fangnetz:** Ohne Abschnitt darunter fällt eine Figur endlos (4 von 4). Abschnitt 0 ist eine unendliche Ebene (Objekt Typ 2) 1500 unter der tiefsten
  Stelle, dazu ein Raster aus Zellen 2048 × 2048 mit dem Todesmuster, 4000 über den Rand der Straße hinaus.
- **Straße:** Böden sind Quader-Objekte (Typ 1) mit Deckel, höchstens 16 000 Länge und 400 Objekte je Abschnitt, höchstens 55 Abschnitte plus Netz. Die Abschnitte stoßen Kante an Kante.
  Böden drehen gegen, Wände im Uhrzeigersinn, sonst halten sie nicht. Sichtbare Flächen zeigt das Spiel nur von einer Seite: Kreuzprodukt (e1−e0)×(e2−e0) mal Normale muss negativ sein.
- **Zellnummern** (`cells.py`): Eine Zelle nennt den Endpunkt des nächsten Linienstücks, ab 400 davor schon den folgenden. Nannte sie nur das nächste Stück, kreiste ein Rivale 36 s um Punkt 24.
  Fehlt neben der Linie ein Punkt (rund 30 % der Zufallsstraßen, gerechnet), vergibt `laps.fill` neu; reicht das nicht, gibt es Zellen von 256 statt 512. Zellen von 256 sind auf neuen Strecken nicht gefahren.
- **Fahrlinie** 14 bis 120 Punkte, Punkt 0 liegt 185 hinter der Startlinie. **Rücksetzorte** etwa alle 2500, der letzte Eintrag 1560 vor dem Start (fliegender Start).
- **Kameraflug, Chunk 19:** Kopf 8 Bytes {u32 Größe, s16 Zahl der Schlüsselpunkte, s16 Tempo, meist 30}, dann je Punkt 68 Bytes: Auge ab +0x00, Ziel ab +0x20, zuletzt zwei s16 mit 0.
  In beiden Hälften: Ort +0x00, Beiwert von t +0x08, **von t³ +0x10, von t² +0x18** (je drei s16 und eine 0). Beleg: Code `0x8001AC6C`; an allen 41 Strecken ist
  die Fahrt nur so ohne Knick (2148 von 2148 Werten, andersherum 47). Der Vorversuch (`oval.py`, `oval.md`) hatte t² und t³ vertauscht. Der letzte Punkt ist gleich dem ersten.
- **Sammelteile, Chunk 6:** 16 Bytes, Ort und bei +6 ein u16: unteres Byte = Art, Bit 15 = am Rennbeginn nicht da (`0x80029AC8`, `0x80099CDC`). Bits 8 bis 14 sind nicht geklärt; darum übernimmt
  der Bau das ganze Wort (RATMAZE1: 4097 und 36865).
- **Hindernisse** auf der Straße stehen auf den Straßenflächen (`stand.on_road`), Unterkante waagrecht an der tiefsten, Höhe ab der höchsten Stelle. Ragt eines mehr als 256
  aus seinem Abschnitt, wird es an der Naht geteilt.

**Strecken-Editor Teil 17: Zielzeit und Geist, Format der `.TT` (Code ab `0x800B78DC`, 37 Dateien der Disc verglichen):**
- MUNG-Behälter mit zwei Einträgen (0: Zeitfahren Turnier, 1: Zeitfahren Rennen), je ein Chunk {Typ 0, Anzahl 1}, Nutzdaten 24 008 Bytes. Nur im Zeitfahren geladen (`0x80028E78`).

  | Stelle | Inhalt |
  |---|---|
  | +0 u16 | Abspielzähler, beim Laden auf 0 gesetzt |
  | +2 u16 | Zahl der Proben. **Zielzeit = Proben × 40 ms** (`0x800B7ED0`) |
  | +4 u16 | nicht geklärt; meist 20000, auch 24680. Übernommen |
  | +6 u8 | Bit 0 läuft gerade, Bits 1 bis 3 Figurart, Bits 4 bis 7 Figur |
  | +7 u8 | unteres Halbbyte: 2 = immer sichtbar, 3 = Bit 79 jeder Probe entscheidet, sonst kein Geist. Auf der Disc 2, nur BATHROOM 3 |
  | ab +8 | je Probe 10 Bytes, niederwertigstes Bit zuerst |
  | Probe | x, y, −z je 13 Bit (durch 8); Normale 3 × 5 Bit (flach 16, 16, 0); Richtung 8 Bit (0 = +y, 64 = +x); Bewegung 7; Bild 6; 4 Bit ungeklärt; Bit 79 unsichtbar |

- Probe 0 liegt am Punkt 0 der Fahrlinie. Die Nutzdaten bleiben 24 008 Bytes lang, denn ihre Größe begrenzt auch die Aufnahme des Spielers (2400 Proben = 96 s; mit kleinerer Datei nur 401, gemessen).
- Alle 37 Dateien, 70 729 Proben: gelesen und neu geschrieben ergeben dieselben Bytes.
- **Zielzeit:** Länge / 1700 zu Fuß (Median von 31 Originalen 1713, Spanne 1309 bis 3232), Skateboard 1780 (nur eine Datei). Eintrag 1 mal 1,18, höchstens 96 s.
- **Turnier misst an der Zielzeit, Rennen am gespeicherten Rekord** (`0x80065BB4` + 8 · Strecke). Gefahren: Zielzeit 16,00 s, Runde 15,32 s → „SEHR GUT!“; 14,00 s → „ZU LANGSAM!“.
  Bestzeit und Fortschritt gehören laut Code zum Streckenplatz. Das Sichern auf der Karte ist nicht gefahren.
- Im Paket ist die `.TT` ein weiteres `[[overlay]]`, auch neben dem Plugin-Weg. Der Mod-Lader nimmt Plugin, Ressource und Overlay zusammen an (Lader-Code außerhalb des Spiels geprüft).

**Strecken-Editor Teil 17: Belege im Spiel (offscreen):**
- **Vorversuch** (Oval, Runde 27 536, RATMAZE1): zwei Rennen je 95 s, 5 Figuren, 0 Ausscheiden, höchstens 275 neben der Linie. Neben die Straße gesetzt: 8 von 8 nach 1,3 s ausgeschieden und nach 2,4 bis 2,5 s zurück.
- **Naht zwischen Abschnitten:** 20 von 20 Fahrten ohne Höhensprung und Tempoverlust, Sprünge gelandet; ein Rennen mit 0 von 26 000 Proben ohne Boden. Keine Überlappung nötig.
- **Knick im Gefälle** (eine Bahn, 13 bis 14 Durchfahrten je Knick):

  | Knick | Kuppe: Abheben Median / größtes | ohne Boden Median / größtes |
  |---|---|---|
  | 5° | 8 / 9 | 0,03 / 0,08 s |
  | 10° | 14 / 20 | 0,12 / 0,14 s |
  | 15° | 23 / 33 | 0,16 / 0,19 s |
  | 20° | 40 / 56 | 0,22 / 0,25 s |
  | 30° | 78 / 120 | 0,33 / 0,37 s |

  Am Fuß der Rampe hebt niemand ab. Tempoverlust 0 bis 3 %, nur 30° hinab 8 %. Daraus: Hinweis ab mehr als 15°; Blender teilt runde Kuppen auf höchstens 10° je Knick.
- **Sichtbare Einträge** (Zähler `0x80075070`, Grenze 1024, `0x80028078`): höchstens 19, unabhängig von der Zahl der Flächen, denn ein Eintrag ist eine nicht leere Zelle. Hochgerechnet etwa 120 bei Runde 160 000. Darum kein Hinweis.
- **Schlussprüfung** (Stand 2d37a79, mit `pack` gebaute Pakete):

  | Szene | Ergebnis |
  |---|---|
  | Oval auf RATMAZE1, SLICDICE, TOYSWEEP, DIY, SK8BOARD, je ein Rennen | Runden 3/2/2/2/1 auf RATMAZE1, sonst 3/3/3/2/2; 0 ausgeschieden. Stürze ins Netz auf TOYSWEEP und SK8BOARD (je 2): nach 2,0 s zurück |
  | `gross` (Runde rund 41 400, Hügel, 2 Hindernisse, Brücke, Bilder), 2 Rennen je 85 s | 3/3/2/2/1 und 3/3/3/2/2, 0 ausgeschieden |
  | Hindernisse am Hang | eines genau über einer Naht hält von vier Seiten, das andere von drei (vierte nicht gefahren) |
  | Brücke auf `gross`, nur Spieler | hinauf, hinunter, rückwärts, seitlich herunter, unten hindurch |
  | `rand` (rechts keine Wand, Hügel 1800 hoch), 95 s | 3/2/2/2/1, 0 ausgeschieden; Netz greift 3223 unter der Straße |
  | Zurückkommen am Hang | `rand` 4 von 4, `gross` 3 von 3 gewerteten, nach 2,0 bis 2,4 s |
  | Zeitfahren | Ziel 24,44 s (`gross`) und 15,40 s (SK8BOARD) angezeigt; Geist höchstens 5 neben der Linie |
  | Zweikampf `gross`, 5 Figuren, 150 s | 2 gemeinsame Rücksetzungen, Sieger und Tafel erscheinen |
  | Netplay `gross`, 2 Teilnehmer | Rollback und Delay je 318 von 318 Prüfsummen gleich; Gegenprobe mit geändertem Speicher schlägt an |

- **Gerechnet:** 2000 Zufallsstraßen (Seed 17, je 400 je Vorlage): 1526 gebaut, 474 mit Meldung abgelehnt, 0 Abstürze, überall Netz darunter. Diese Prüfung fährt fünf feste Spuren und findet den Fehler unten nicht.
  Projekte ohne `strasse`: 41 Exporte und 271 Ordner bytegleich zu `master` a64eb59.

**Strecken-Editor Teil 17: Fehler – Runde zählt in einer Spur nicht (gemessen, Stand 2d37a79):**
- Straße `pruefung/str70.json` auf RATMAZE1, eine Fahrt über 75 s in Spur 0,55 (Anteil der Breite) mit Tempo etwa 1100: **2 Zieldurchfahrten, 1 gezählte Runde.**
- In der ersten Runde wird Punkt 9 gerade noch erfasst. In der zweiten nennt die Zelle bei (6016, 20673) schon Punkt 10, die Figur hat noch 8 (gerechnet war (6020, 20670)). Danach bleibt sie die ganze Runde
  auf 8, bis sie wieder an 7 bis 9 vorbeikommt. Ursache ist die Regel aus Teil 16: Das Spiel nimmt nur den benachbarten Knoten an (`0x8008FA38`).
- Vergleich: Spur 0,3 zählt 3 Runden. Spur 0,2 sollte laut Rechnung bei (6539, 22701) auch Runden verlieren, zählte im Spiel aber alle 3. Wenige Einheiten Lage und das Tempo entscheiden also; ein guter Lauf beweist nichts.
- Gerechnet (Schlussprüfung des Codes): Betroffen sind einzelne Spuren auf etwa einem Drittel der umgeformten Straßen. Auf den sechs gefahrenen Paketen trat es nicht auf.
- Ebenfalls gefunden, nachgestellt am Build: Dreht man die Punktfolge der Straße um und behält eine von Hand geänderte Fahrlinie, baut dieser Stand **ohne jede Meldung**; die Linie läuft dann gegen die Straße.
- **Behoben in f4c01c8.** Ursache war, dass Zellen den Punkt des nächsten Linienstücks nannten. Jetzt zählt der Platz entlang der Straße, und Zellen, die nacheinander gelesen werden können, nennen
  denselben oder einen benachbarten Punkt (`cells.py`). Damit geht in keiner Spur und bei keinem Tempo ein Punkt verloren. Eine Fahrlinie gegen die Straße lehnt der Build ab.
- Gerechnet, Straßen mit mindestens einer verlorenen Spur (21 Spuren, 4 Tempi, 4 Phasen, 4 Runden), vorher → nachher: 61 gezogene Ovale 27 → 0, umgedreht 26 → 0; 22 wildere 9 → 0, umgedreht 9 → 0;
  300 neue Zufallsstraßen 136 → 0. Dazu 80 gebaute Fälle mit Hindernis, Umweg oder Handänderung: 0.
- **Im Spiel nachgefahren (gemessen, f4c01c8, str70):** Spur 0,55 schnell und langsam (Mittel 556), 0,2, 0,05 und 0,95: je 3 von 3 Runden, alle Punktschritte +1. Rennen mit 5 Figuren auf str70, der großen
  Strecke, SK8BOARD und SLICDICE: keine Rückwärtsfahrt, niemand ausgeschieden. Der eine langsame Rivale fährt wie vor der Behebung.
- **Namen im Spiel** (Bild und Namenstabelle): SLICDICE = BLADE RUNNERS, TOYSWEEP = ALL OVER THE SHOP, DIY = BLUEPRINT SPRINT, SK8BOARD = HALF PIPE DREAM, RATMAZE1 = MICE N EASY.
- **Startlinie:** Sie lag 6 über dem Boden und verschwand auf str70 (Start in Richtung −x) unter den Bodenkacheln, weil das Spiel nach Tiefe malt; zu sehen war nur die Fuge zwischen den Kacheln, längs zur
  Straße. Jetzt ist sie in den Boden eingeschnitten (`base._lengthwise`), von Wand zu Wand. Im Spiel angesehen auf str70 und der großen Strecke: vollständiges Band quer zur Straße.

**Strecken-Editor Teil 16: Regeln des Spiels (2026-12-25; Code gelesen, dazu offscreen gemessen auf RATMAZE1, wenn nichts anderes dabeisteht):**
- Protokolle und Skripte (git-ignoriert): `.superpowers/research/teil16-versuche.md`, `teil16-tor.md`, `teil16/`
  (ohne die gelöschten Laufdaten aus `spiel/`).
- **`zmin` eines Quaders** (`+0x04`) liest nur `0x8008A270`: zwei getrennte Vergleiche, `Füße < zmin − 1960` und `Füße > zmax + 245`. `zmin > zmax` schadet nicht;
  im Original gibt es das nicht. `0x80088ED8` liest `zmin` der **Sektion** (`+0x60`). Figuren und übrige Bodenabfragen laufen durch dieselbe Funktion
  `0x8008746C`. Gesucht wurde statisch über alle Wörter von `game.bin` und `exe.bin`; berechnete Adressen und Lesezugriffe zur Laufzeit sind nicht ausgeschlossen.
- **Folge:** Eine Wand sperrt auch auf einer Brücke über ihr (oben 10 von 10 Wand). Mit `zmin` = Fläche + 100 + 1960 ist es oben frei, unten hält sie.
- **Bit 0 von `+0x0E`** (378 Quader der Disc, darunter 20 reine Wände): Wer den Vorfilter besteht, ändert `+0x214` am Fahrer. Vermutlich nur Schattierung.
- **Wahl des Bodens:** kleinster Abstand unter den Füßen, bis 80 darüber (Code). Reihenfolge der Objekte von oben egal, 24 von 24.
- **Zwei Böden:** 246 Platz frei, 245 eine Wand (je 5 von 5), wie über dem Originalboden.
- **Sprunghöhe** 600 bis 608. 24 der 399 reinen Originalwände sind niedriger als 608, auf 18 Strecken.
- **Runde beim Start** (`0x8002958C`): Weg = Streckenlänge bis zum nächsten Knoten minus **räumlicher** Abstand dorthin. Ist ein Rivale beim Start schon bei Knoten 1
  und sein Weg größer als 0, bekommt er sofort eine Runde. Trifft 78 von 80 Rivalen; die zwei Ausnahmen (Start 300 dahinter) sind nicht erklärt. Der
  Spieler bekam sie nie (0 von 20 Rennen, später 0 von 8); warum, ist offen. Rivalen mit Sofortrunde, von 4:

  | Start hinter Punkt 0 | −185 (Original) | −40 bis −10 | 0 | 22 | 50 | 110 | 150 bis 250 | 300 | 350, 422 |
  |---|---|---|---|---|---|---|---|---|---|
  | 1. Rennen | 0 | 0 | 2 | 1 | 3 | 3 | 4 | 3 | 4 |

  Originale (gerechnet): Der Weg aller Plätze ist kleiner als 0, außer auf BONUS1 bis BONUS4.
- **Hindernis über zwei Abschnitte:** hält, egal welcher von beiden es trägt (je 20 von 20; ein geerbter neben einem eigenen).

**Strecken-Editor Teil 16: Bau und Regeln des Builds (Stand b14d120):**
- **`boden`:** Der Umriss darf 2 (`EDGE`) über den Rand ragen; eine Fläche zählt erst, wenn er mehr als 2 in sie hineinreicht. Alle gezählten Flächen in einer Ebene
  (Grenze 1). Unterkante = tiefster, Höhe ab höchstem Punkt. Sektion = kleinste Nummer. Gebaut nach den Böden.
- **Obergrenze** (`limit.over`): 100 (`GAP`) unter der niedrigsten Fläche darüber, nie unter der echten Oberkante. Flächen bis 75 über dem Standboden zählen nicht. Ragt die Wand durch eine
  Fläche, gilt die Grenze der nächsthöheren trotzdem. Bei Originalwänden nur Typ 1 und nur unter eigenen Flächen; Umriss = Polygone an den
  Blättern, denn bei 54 der 399 ist der Quader größer als die Wand. Typ 6 und 7 haben mit `+0x40` immer auch `+0x3C`.
- **Hinweis „ragt unter … hervor“** (`limit.beside`): Grenze weniger als 610 (`JUMP`) über dem höchsten Platz an der Wand. Flächen derselben Brücke (`bridge.groups`) zählen
  nicht als Absprung.
- **Zwei Stockwerke** (`drive._check_overlaps`): obere Fläche offen, mindestens 246, höchstens zwei. `drive.clearance` kennt die eigenen Böden nicht.
- **Start:** Hinweis, sobald ein bekannter Platz räumlich näher an Punkt 1 liegt als Punkt 0; nur bis 2048 von Punkt 0. Die Plätze sind auf etwa 20 bekannt.
- **Blender:** Fangweite 100. Bei Gleichstand gewinnt der Originalboden.
- **Fahrlinie:** `route` fährt jedes Umwegstück ab (Stufe höchstens 75, 246 Platz, keine Lücke). Runden nach geänderter Linie: siehe „Welchen Knoten das Spiel annimmt“.

**Strecken-Editor Teil 16: Belege im Spiel (2026-12-25, offscreen):**
- **Vorversuch mit gebauter Grenze** (RATMAZE1): Platte 600 mit Hindernis 300 und Platte 347 mit Hindernis 100: oben je 10 von 10 frei, ohne Grenze 0 von 10; unten hält es 5 von 5.
  Originalwände S1 O34/O35 (754 hoch) unter Brücke 1000: oben 10 von 10 frei, unten, daneben und bei Sprüngen hält sie. Rennen 90 s: 11 Durchfahrten der Rivalen
  mit und ohne Grenze; 80 gezielt vor die Wand gesetzte Rivalen, keiner durch. Kamera: 8 Bildpaare ohne Unterschied.
- **Aus Blender gebaut, je Zeile 5 Fahrten je Richtung:**

  | | RATMAZE1 | FIGEIGHT (eigene Sektion) | RAMPSTEP (zwei Stellen) |
  |---|---|---|---|
  | Hindernis auf Platte hält | 10 von 10 | 10 von 10 | 39 von 40 |
  | auf Rampe hält | 10 von 10 | 10 von 10 | 40 von 40 |
  | vorbei / darunter frei | 10/10, 10/10 | 15/15, 5/5 | 40/40, 20/20 |
  | Hindernis unter der Brücke: oben frei / unten hält | 10/10, 10/10 | 10/10, 10/10 (unteres Stockwerk) | 20/20, 20/20 |
  | ohne Grenze oben frei | 0 von 10 | 0 von 10 | 0 von 10 |

- **Originalwand** unter Brücke 1000 (Grenze 900) und 870 (Grenze 770): oben frei, unten und daneben hält sie, auch bei Sprüngen. **Nur RATMAZE1.**
- **Teilen an der Brückenkante:** Hindernis 300 unter Brücke 600, das hervorragt: Sprünge daneben hält es 14 von 20 (gerade) und 13 von 20 (schräg), geteilt je 20 von 20;
  oben je 10 von 10 frei.
- **Zwei Stockwerke:** RATMAZE1 (500/1000) und FIGEIGHT (600/1000, zwei eigene Sektionen): beide Ebenen und der Boden darunter befahren, Hindernisse halten oben und unten je 10 von 10,
  über das untere hinweg 10 von 10. Sturz auf das untere: RATMAZE1 12 von 15 bleiben dort, 3 rollen weiter; FIGEIGHT 10 von 10 treffen es. Im Vorversuch 74 von 75 Fahrten sauber.
  Sprung unter einer Platte: 245 hoch bei 600 Abstand, 145 bei 500, 45 bei 400.
- **Naht:** Standsprung genau auf der Kante zweier Stücke geht durch die Platte: 5 von 5 und 6 von 6, daneben 0 von 30 und 0 von 54. Die Lücke ist 1 Einheit breit.
- **Start** auf Platte, Rampe (hinauf, hinab) und oberem Stockwerk, RATMAZE1 und FIGEIGHT (oberes Stockwerk nur RATMAZE1): 21 Rennen, 105 von 105 Figuren stehen; Zähler gleich gefahrene Runden bei
  65 von 65. Vorsprung bis 39: 0 von 8 Rivalen mit Sofortrunde; 75 bis 121: 5 von 6; ab 125: 16 von 16. Der Hinweis fehlte nie.
  Vorversuch: Rampen 18° und 33°, Rücksetzen auf der Brücke 120 von 120.
- **Rivalen auf der Brücke:** mit Umweglinie 14 von 14 vorbei (Linie von Hand), ohne kam einer von vier in 60 s nie vorbei. FROZENPO (13350, 7095), Hindernis ohne Umweg: 0 von 8 Durchgängen
  durch die Stelle, ohne Hindernis 9 von 10.
- **Rivalen verfehlen Rampen:** FIGEIGHT, Auffahrt etwa 300 hinter einer Kurve: 22 von 41 Durchgängen fahren unter die Platte und hängen meist 4 bis 6 s. RATMAZE1, zwei Stockwerke: einer hing von
  38 s bis zum Ende, zweimal etwa 4 s; mit fast ganz überdecktem Eingang nach unten 0 von 2 Rennen.
- **Nachgeholt aus Teil 15:** zwei Kreuzungen auf FIGEIGHT je 10 von 10 in beide Richtungen und darunter, Rennen 170 s mit 5 Figuren, zwei Stürze. Fliegender Start im Zeitfahren
  5 von 5 auf dem Eintrag (CROQUET `vb`, RATMAZE1). Zweikampf mit 5 Figuren auf CROQUET: ein Match, 4 gemeinsame Rücksetzungen, alle auf der Fläche.
- **Netplay, 2 Teilnehmer, FIGEIGHT**, einer oben, einer unten: 5 Läufe Rollback, 2 Delay, alle Prüfsummen gleich (125 bis 149 je Lauf). Gegenprobe 7 von 7 erkannt. `mispredict` = 0 in
  jedem Lauf: Das Spiel hat nie wirklich zurückgespult.
- **Fehler A, gefunden und behoben (im Spiel bestätigt):** Nach dem Knopf „Fahrlinie um Hindernisse legen“ zählten die Runden des Spielers nie: RATMAZE1 `zt` (Knoten 14 fehlt) und `zw`
  (Knoten 8), Rennen und Zeitfahren je 0 Runden; Gegenprobe `zu` 3 Runden. Rivalen betrifft es nicht. Steckte schon in Teil 7. Behoben mit 9f9be75, 2574812.
- **Fehler B, behoben (65f96a3, b14d120):** RATMAZE2 ließ sich über Blender nicht bauen, NURSERY nicht mit verschobenem Punkt (Reihenfolge der Nummern an der Abzweigung).
- **Nach den Korrekturen (Stand b9b19ef), Runden des Spielers:** `zt` und `zw` auf der Linie und etwa 70 daneben je 3 (vorher 0), `zw` auf der anderen Seite des Hindernisses 3 und 3 (vorher 0 und 0).
  Rivalen dort 2 bis 3 Runden, am Hindernis höchstens 2,1 s.
- **FROZENPO `fr`**, zwei Rennen: Ausscheiden hinter dem Hindernis 0 und 0 (vorher 3 und 1), längster Durchgang 3,6 s (vorher 11,4; Original bis 2,8). Ein Rivale schied weit weg vom Umweg aus,
  an unveränderten Zellen.
- **FLYONBEE**, Umweg an Knoten 6: bestanden. **RATMAZE2 `r0`** baut, alle kommen am Hindernis vorbei; eine ganze Runde gelang nur mit Hilfe, auf der Originalstrecke auch nicht. **JAP** baut an der geprüften
  Stelle nicht (keine Polygonlisten).
- **Brücke mit Hindernis am Rand, RATMAZE1 `bq`**, Umweg per Knopf, 9 Rennen: Spieler immer 3 Runden, am Hindernis hängt niemand. Rivalen drehen dahinter manchmal um und fallen seitlich hinunter:
  4 Stürze in 4 Rennen vor der letzten Korrektur an `laps.py`, 4 in 5 danach; die Korrektur ist also nicht die Ursache. Alle acht an dem 8 bis 11 breiten Spalt zwischen Brücke und Straßenwand,
  den die Szene mitbrachte.

**Strecken-Editor Teil 16: Zahlen (gerechnet, 41 Strecken):**
- **Bytegleich** gegen master 2d4efc8 (Stand 85dc9e3, 233 Projekte): 41 Exporte und 167 Ordner gleich, 13 auf beiden abgelehnt, 4 nur neu baubar, 8 anders. Außer bei `ra` (nutzt `boden`) nur `zmin`:
  RATMAZE1 `ro`, `rn` (Originalwände), `rs`, `rt`, `ru`, `rv`, RUNONCAR `hs`.
- **`laps.py`** gegen 9f9be75 und 4e70359: 41 Exporte gleich; andere Bytes haben von 255 Ordnern nur `zt`, `zw`, `fk` und `verbindung_rollerco_kamera`, alle mit geänderter Linie.
  RATMAZE2 `r0`, `r2`, `r2w` bauen erst jetzt.
- **Muster** (Brücken 400/600/1000, Hindernis oben, unten, halb darunter …): 3321 + 290 Fälle, 0 Abstürze im Bau, 0 unsichtbare Wände. Gegenprobe mit falscher Grenze schlägt an.
  Auf 17 Strecken ließ sich kein Hindernis unter einer Brücke bauen (meist kein waagrechter Boden an der Stelle).
- **Alte 500er-Regel** für die Linie: 76 von 523 Paaren aus Linienpunkt und Boden falsch, auf 10 Strecken, FROZENPO 28 von 28.
- **Originalwände unter Brücken**, 1120 Linienkanten: 0 Fälle bei Höhe 400 und 600, 22 bei 1000, 42 bei 1500.
- **Umwege** (Stand 85dc9e3): an den 76 Stellen 56 Umwege, 14 unverändert, 6 mit Meldung. 4068 Fälle an Brücken: 5 Abstürze und 30 unbefahrbare Umwege in `line.py`; Korrektur auf teil16-5.
- **Umweg, der von der Straße fällt (70e85ab, gerechnet):** Erlaubt nur, wo die Linie höchstens 600 daneben selbst fällt, höchstens 75 tiefer als dort und auf
  Boden gleicher Höhe; eine Lücke höchstens doppelt so breit wie die der Linie. Dann Hinweis mit Ort beim Knopf und bei `line`, nicht beim Build (im Ordner fehlt die
  ersetzte Linie). 575 Hindernisse auf 23 Strecken: kein stiller Sturz, kein befahrbarer Umweg abgelehnt; auf 18 Strecken fand sich keine Stelle. Die
  Schlussprüfung fand mit eigener Rechnung in 324 Umwegen zwei ohne Hinweis (TRAIN1, Hindernis (11041, 14972) und (10724, 13972)), weil dort die falsche von zwei Bodenhöhen zählt; offen.
- **Bauzeit** mit neu verteilten Zellen: `zt` 0,6 → 1,2 s, `fk` 5,6 → 7,4 s, ROLLERCO 8,7 → 12,4 s, schlimmster Fall 33 s je Eintrag (FLUME, unter Last). FROZENPO `fr` etwa 20 s.

**Strecken-Editor Teil 16: Bekannte Lücken:**
- Originalwände mit Quaderunterkante unter ihrer Straße: FLYONBEE S2 O10, S3 O6 können auf der Straße die Wirkung verlieren, wenn ein eigener Boden weniger als 100 darüber liegt (über 1300 von der Linie).
  RAMPSTEP S0 O43 hat dieselbe Lage.
- TOYSWEEP: Originalwand S1 O5 ragt durch den Rampenfuß, der Hinweis „steht ein Hindernis im Weg“ fehlt (`headroom.py`, schon vor Teil 16).
- Führt eine Rampe vom unteren zum oberen Stockwerk, gelten beide als eine Brücke; der Hinweis „ragt hervor“ fehlt dann.
- Flächen bis etwa 5 breit (Dreiecke bis 8) geben keine Grenze. Platte bis 75 über dem Boden über einem niedrigeren Hindernis: sperrt weiter, ohne Hinweis.
- „Abschnitt N der Strecke kann hier kein Hindernis aufnehmen“ (früher „section N has no polygon lists“): JAP, TRAIN2, CONSOLE nehmen an manchen Stellen kein Hindernis an.
- Runden ±200 neben der Linie: nur bestmöglich, ohne Hinweis.
- `crossing.numbers` zählt auf Linien mit Abzweigung nach Nummer: Auf RATMAZE2 kann eine Meldung über Kreuzungen ab Punkt 31 einen anderen Punkt nennen.

**Strecken-Editor Teil 15: Belege (2026-12-24/25, offscreen, über `build` und `pack`):**
- **Stand der Läufe:** Alles bis „Netplay“ mit ae1768e, also mit den alten Rücksetzorten. Danach änderten sich an der gebauten Datei nur
  Rücksetzorte und Zellen mit Bit 0, beides nur bei geänderter Linie. Einzelfahrten: Figur per RAM an den Start gesetzt, dann nur Tasten, Rivalen geparkt.
- **Umweg FIGEIGHT** (`u`, wie das Beispiel der Anleitung, Platte in 8 statt 3 Stücken): hin 5 von 5, zurück 5 von 5, unten durch langsam 10 von 10,
  schnell 14 von 20. Die 6 hingen an der Ecke des Originalkörpers O16 bei (11133, 16517); Gegenprobe mit gleichen Starts: Original 5 von 64, mit Brücke
  5 von 64. Sturz auf die fremde Straße: 5 von 5 scheiden aus und starten neu.
- **Verbindung ohne eigene Sektion** (`v2`, FIGEIGHT): 5 von 5 hin, 5 von 5 zurück.
- **Verbindungen mit eigener Sektion:** CROQUET hin 10 von 10, zurück 5 von 5 bei Tempo 600; mit Kamerawechsel 0 → 26 hin 6 von 6, zurück 3 von 3, Bild
  gleichmäßig. FIGEIGHT (`verbindung_figeight_gerade`, kreuzt 4-5) hin 5 von 5, zurück 5 von 5 ab der Originalbrücke. Bei Tempo 1200 zurück auf CROQUET 0 von 8:
  Die Teststeuerung verfehlt die Rampe am Knick (91° und 115°).
- **Aus Blender:** dieselbe CROQUET-Verbindung als ein Objekt, Linie als Kurve, „Mod bauen“: gleiche Körper, hin 10 von 10, zurück 5 von 5 (600).
- **Rennen mit 4 Rivalen:** 11 (FIGEIGHT), 12 (CROQUET) und 12 (Blender) Überfahrten der Rivalen, 0 Ausscheiden, Runden zählen.
- **RAMPSTEP** (Polygonboden): hin 5 von 5, zurück 5 von 5 ab dem oberen Ende. **Unsichtbar** (FIGEIGHT): 5 von 5 und 5 von 5, unten durch 4 von 5
  (einmal die Ecke von O16).
- **Unterseite massiver Flächen** (SCAFFOLD, FIGEIGHT), Sprünge darunter: 0 von 93 landen oben, ohne Unterseite (1629082) 79 von 82. Vom Tisch auf
  den Fuß und zurück: 162 von 162 gültigen Fahrten ohne Hängen (SCAFFOLD, STUDENT).
- **Netplay, 2 Teilnehmer und 3 Rivalen, Zweikampf:** CROQUET Rollback 11 Überfahrten (2 Menschen, 9 Rivalen), Delay 3 und 4 (zwei Läufe): je 135 von 135 Prüfsummen
  gleich. FIGEIGHT 136 von 136 und 135 von 135 gleich, aber **niemand erreichte die Brücke**, das belegt dort keine Überfahrt. Gegenprobe: Im Rollback weichen auf CROQUET
  die Prüfsummen ab, `desync` bleibt 0; Delay bricht mit „core desync“ ab. Auf FIGEIGHT schlug die Gegenprobe im Rollback nicht an.
- **Fehler F1, gefunden und behoben:** Nach einer Verbindung passten die Rücksetzorte nicht zur Linie (CROQUET 1773–5784 daneben, Original 1–134); im
  Zweikampf schieden alle immer wieder aus. Behoben mit 8df337c und 2b146a8, Messungen unter „Chunk 11“. Dabei fiel auf, dass Zellen mit Bit 0
  alte Punktnummern behielten (seit Teil 7), behoben mit ff60a8a, Messung bei den Zellen mit Bit 0 (Teil 7).
- **Nach der Korrektur gefahren:** CROQUET Einzelrennen und Zweikampf mit Rollback bis zum Ende. Im Rennen fiel ein Rivale von selbst von der Brücke und fuhr weiter.
  FIGEIGHT, eigene Linie ohne Brücke: Einträge 7 bis 13 gezielt ausgelöst, alle leben (2b146a8).
- **Bild:** Auf CROQUET verdeckt die nächste Fläche die Figur kurz vor der Naht, an 2 von 9 Orten bleibt nur der Helm, mit und ohne eigene Sektion. Mit 300 statt
  600 langen Flächen fehlen nur die Beine. Vermutung: hängt an der Kamera. Beim Kopfstoß unter dünner Platte ist die Figur kurz durch sie hindurch zu sehen.
- **Aus dem Vorversuch** (Abschnitte von Hand gebaut): Der Lader `0x8002740C` nimmt die Anzahl aus dem Kopf von Chunk 0, danach läuft alles über die Zeigerkette ab
  `0x80065050`. 56 Sektionen luden auf LASER. Zellbytes: 0 Bit 5 = fremder Punkt scheidet aus, 1 Richtung, 2 Punkt, 3 Untergrund, 4 Kamera, 7 Material.
- **Nicht geprüft** (Stand Teil 15; fliegender Start in Teil 16 nachgeholt): Zeitfahren (fliegender Start), Delay und mehr als 2 Teilnehmer mit den neuen Rücksetzorten, Überfahrt im Netplay auf FIGEIGHT,
  Rennen auf den Verbindungen `croquet_kamera` und `rollerco_kamera`. Der natürliche Sturz eines Rivalen kam nur einmal vor.

**Strecken-Editor Teil 15: Bau und Regeln des Builds (Stand a3c6842, Rücksetzorte siehe „Chunk 11“):**
- **Auslöser** (`trackdir.build`, `_more`): Scheitert der erste Lauf an Flächen mit `offen` und ohne `section`, weil die Figur ausscheidet oder keine
  vorhandene Sektion trägt oder der Untergrund tödlich ist, bekommt die ganze zusammenhängende Brücke eine eigene Sektion. Der Bau wird
  wiederholt, bis keine mehr dazukommt; die Sektionen der übrigen Flächen bleiben festgehalten. „liegt außerhalb der Strecke“ löst nichts aus.
  Ohne Auffahrt mit Punkt bleibt die alte Meldung.
- **Hinein kommen** alle nicht tödlichen Flächen aus Einträgen mit `offen`, auch die massiven Füße, samt sichtbaren Oberseiten und
  Seitenflächen ohne Sektion. Einträge ohne `offen` bleiben draußen; scheidet die Figur dort aus, ist das ein Fehler.
- **Sektion** (`ownsection.append`): am Ende von Chunk 0, in beiden Einträgen der `.GT`, höchstens 56 (`MOST`). Zellen 512, Rand 300, Bytes
  0, 0x10, Punkt, 0, Kamera, 0, 1, Material; Kamera und Material von der Straße an der ersten Auffahrt. `+0xC4` = 0, `+0x14` = nx · ny, die bisher
  letzte Sektion bekommt ihre echte Größe. Erstes Polygon ist ein Dreieck mit drei gleichen Ecken, weil ein echtes grau zu sehen war.
- **Punkte je Zelle** (`crossing.labels`): eine Formel für alle Zellen, auch die an den Auffahrten: Mitte dessen, was die Abstände erlauben.
  Nachbarzellen liegen nie mehr als einen Punkt auseinander. Danach prüft `bridge.verdict` noch einmal.
- **Abkürzung** (`crossing`): Ersparnis über ein Viertel **und** über 500 (`SPARED`), an derselben Auffahrt über 1500 (`SPARED_AT_PLACE`). Verglichen
  werden alle Paare; ein Weg je Auffahrt **und** Startpunkt-Nummer. Es gilt die endgültige Linie. Ein Fehler je Brücke; danach wird in
  diesem Lauf nicht mehr gefahren, andere Fehler kommen erst beim nächsten Bau.
- **Massive Flächen in der eigenen Sektion** (`_block_bottom`): Sie reichen bis zum obersten echten Boden an Punkten mindestens 2 innen, Boden
  zählt nur weniger als dicke + 246 unter ihnen. Fehlt er irgendwo, bekommt die Fläche eine Unterseite (Kopfstoß).
- LASER und RATMAZE1 aus dem Vorversuch (`la`, `np`) und die FIGEIGHT-Verbindung mit verlegter Linie (`v2`) bauen **ohne** eigene Sektion.

**Strecken-Editor Teil 15: Zahlen (alles gerechnet, 41 Strecken):**
- **Bytegleich** gegen master: 466 Fälle, nämlich 41 frische Exporte, 123 von 140 Ordnern und 302 von 501 Rasterbrücken (die übrigen bauen auf
  master nicht). Das war Stand a3c6842. Seit 8df337c und ff60a8a gilt es nur noch bei originaler Linie; mit geänderter Linie weichen Rücksetzorte und
  Zellen mit Bit 0 ab (175 Bauten verglichen).
- **1210 Querbrücken** (2500 × 600, 600 hoch, mit Rampen): 487 gebaut (310 mit eigener, 177 mit vorhandener Sektion), 200 Abkürzung,
  2 Ausscheiden trotz eigener Sektion (ROLLERCO 22, SK8BOARD 0), 179 tödlicher Untergrund ohne Auffahrt, 162 zu wenig Platz darüber,
  175 außerhalb, ragt hinaus oder keine Sektion trägt, 5 Koordinate über 32767.

| Als Abkürzung abgelehnt | brauchen eine eigene Sektion | abgelehnt |
|---|---|---|
| Umwege auf die eigene Straße | 3741 | 336 (9,0 %), 34 Strecken |
| gewöhnliche Brücken längs und über Knicke | 696 | 34 (4,9 %), 16 Strecken |
| Querbrücken | 1000 | 262 |

- **Ursachen:** Bei 232 von 336 Umwegen streift die Brücke eine erhöhte Fläche (FIGEIGHT ab Stück 12). Sonst: Ein Fuß zerfällt in mehrere
  Auffahrten (KIDPARTY ab 23), Innenseite einer Kurve (STUDENT 11, OPERATIN 4), lange Linienstücke (BONUS2, BONUS4).
- **20 abgelehnte Querbrücken von Hand angesehen:** 15 zu Recht, 4 Fehlalarme (TURBOTUR 9 und 20, TRAIN2 4, CONSOLE 1), 1 zweifelhaft (FROZENPO 5).
- **Ausscheiden trotz eigener Sektion:** 126 von 4067 (3,1 %): 96 mehr Punkte als Zellen (21 Strecken), 21 Boden einer Abfahrt nennt einen fernen
  Punkt mit Bit 5, 9 nicht zugeordnet.
- **Massive Flächen:** 2612 von 4805 Brücken (54 %) haben mindestens eine mit der neuen Unterseite. 575 Brücken sperren eine tiefere Straße
  (35 Strecken), keine davon neu gegenüber master; 828 sind gegenüber master frei geworden.
- **Bauzeit:** FIGEIGHT 9,0 statt 4,4 s, RAMPSTEP 5,8 s statt 3,3 s ohne Brücke. Ohne eigene Sektion unverändert.

**Strecken-Editor Teil 15: Nicht eingebaute Vorschläge:**
- **1500 für alle Paare** statt nur an derselben Auffahrt: 132 von 632 Ablehnungen fallen weg, 115 davon fahren durch. Preis: Echte Abkürzungen
  bis 1500 gehen still durch (10 von 262 Querbrücken). Bleibt bei 500, weil der Entwurf „Der Build erlaubt still eine Abkürzung“
  einen Fehlschlag nennt (vom Nutzer am 2026-12-25 so entschieden).
- **Dazu Paare nicht zählen, wenn der Originalboden zwischen beiden Punkten trägt:** zusammen mit dem ersten fahren 141 durch. Mehr Code,
  Wände sind dabei nicht geprüft.
- **Erhöhte Flächen ganz ignorieren:** nicht empfohlen. Es verschweigt ein mögliches Ausscheiden.

**Strecken-Editor Teil 15: Bekannte Lücken:**
- Lücke über 8 oder Stufe über 75 zwischen Brückenteilen: Sprünge rechnet der Build nicht, die Figur kann ohne Warnung ausscheiden.
- Mehr Punkte als Zellen zwischen zwei Auffahrten und mehr als die halbe Runde auf der Brücke: wird abgelehnt.
- Eine niedrige Platte darf an derselben Auffahrt still bis 1500 sparen. Umgekehrt kann eine an der Innenseite einer Kurve zu Unrecht scheitern.
- Ob die Linie wirklich auf der Brücke liegt, prüft der Build nicht (CROQUET, Linie 700 daneben: baut ohne Warnung).
- Massive Flächen bis 4 breit haben keinen Punkt innen und bekommen keine Unterseite.
- Scheidet die Figur mit `section` von Hand aus, heißt es immer „section weglassen“, auch wenn eine andere Nummer ginge.
- Punkte enger als die Zellen: CROQUET mit 600 Abstand baut, mit 400 nicht. Die Meldung nennt diese Ursache nicht direkt.

**Strecken-Editor Teil 14: Befunde in Code und Daten (2026-12-23, nur gelesen; ausführlich, git-ignoriert:
`.superpowers/research/teil14-bruecken.md`):**
- **Zwei Prüfpunkte** (`0x8008746C`): Der Baum `+0x3C` läuft mit den Füßen, der Baum `+0x40` mit dem Kopf (`0x8008A598…`). Kopfhöhe
  255 auf allen 41 Strecken (Chunk 18, Parameter 20; im Spiel bestätigt).
- **Vorfilter** `0x8008A1FC`: Ein Objekt zählt nur, solange die Füße zwischen z-min − 1960 und **z-max + 245** liegen. Darunter ist
  die Durchfahrt frei (im Spiel: 246 frei, 245 Wand). Teil 13 setzt z-max auf den Boden, darum ist die Fläche dort ein Block.
- **Nur `+0x3C`:** Bis 80 unter der Oberseite wird die Figur auf die Fläche gestellt, tiefer im Grundriss ebenfalls hinaufgehoben, von
  außen ist es eine Wand. **Beide Bäume** (`0x8008B30C`): Geht der Kopf von unten durch die Unterseite, gibt es einen Kopfstoß.
  Beide Bäume müssen denselben Grundriss decken.
- **Raster:** `0x80094010` nimmt das zweite Raster der Kontaktsektion und prüft dort nur x/y. Liegen Brücke und Straße in **einer**
  Sektion, teilen sie sich Knoten, Bit 5 und Untergrund. Das ist der Grund für das Ausscheiden auf Kreuzungen.
- **Originale mit zwei Ebenen:** An 6 Stellen kreuzt die Fahrlinie sich selbst (FIGEIGHT 23-24 über 4-5, ROLLERCO 12-13 über 25-26, JAP 17-18
  über 6-7, WEBWARS 4-5 über 10-11, FLUME 14-18 über 24-25 und 15-16 über 19-20). Immer hat jede Ebene eine **eigene Sektion mit
  eigenem Raster und eigenen Knoten**. 437 Objekte der Disc haben beide Bäume.
- **Bedarf für Teil 15 (gerechnet):** Auf 748 von 1210 Kanten der Fahrlinien hat jede vorhandene Sektion Bit 5 oder tödlichen
  Untergrund. Eine fremde Brücke quer darüber braucht dort ein eigenes Raster.
- **Vorlage für Teil 15: TRAIN2, Sektion 27** (440 Bytes; gleich gebaut S28, S29). Eine Sektion, eine Platte, eine Zelle: Typ-1-Objekt
  nur mit `+0x3C`, z-min = z-max = −819, 1984 × 1984, Kette aus 5 Knoten über 2 Dreiecke; `+0x9E` = 1 Objekt, `+0xAA` = 0, `+0xAC` =
  0x140; zweites Raster ab `+0xB0` mit 1 × 1 Zelle zu 1987, `+0xC2` = 1; Zelle bei 0x1B0 mit Bit 5, Knoten 24, Muster 0, Kamera 2. Die Linie
  läuft 819 tiefer darunter durch. Offen vor dem Bau: Spricht das Spiel Sektionen irgendwo über ihre Nummer an?

**Strecken-Editor Teil 14: Bau und Regeln des Builds (Stand b24c71e):**
- **Platte oder Block, je Fläche** (`drive.clearance`, `CLEAR = 246`): Unterkante = tiefster Punkt der Fläche + `dicke` (20 … 1000, Standard
  100). Platz = höchste Stelle des echten Bodens darunter − Unterkante, exakt geschnitten. Ab 246 oder ohne Boden → Platte, sonst Block
  wie in Teil 13. Boden, der an derselben Stelle 246 oder mehr **über** der Fläche liegt, ist eine andere Etage und zählt nicht. Boden,
  der höchstens 2 (`EDGE`) in den Umriss ragt, zählt auch nicht (gerundete schräge Kanten).
- **Aufbau der Platte:** z-max = Unterkante, `+0x3C` wie in Teil 13, `+0x40` = Kantenkette (`objects._chain_tree`) über ein unsichtbares,
  waagrechtes Polygon auf Höhe der Unterkante: gleicher Grundriss, umgekehrte Drehrichtung, Oberflächenwort 0xC000. `+0x0E` Bit 0 aus.
  Ober- und Unterseiten einer Sektion kommen in einem Aufruf von `insert.add_polys` dazu.
- **Fahrt** (`bridge.py`): Flächen mit gemeinsamer Kante (`JOIN` 8 in x/y, 75 in der Höhe) bilden eine Brücke. Auffahrten sind Stellen am
  äußeren Rand, höchstens 75 über oder unter dem echten Boden. Der Boden dort gibt den Startknoten, wenn er ein Ende des
  nächsten Linienstücks oder dessen Nachbar ist. Boden, über dem weniger als 246 bis zum nächsten Boden frei sind, ist verdeckt; dann
  zählt der obere. Von dort geht (Fläche, Punkt, gemerkter Knoten) von Punkt zu Punkt (50er-Raster, Ecken, Mitte, Kantenpunkte);
  jede Auffahrt wird auch als Abfahrt geprüft. Entsteht an einer Auffahrt kein Startknoten, an einer anderen aber schon, wird von dort
  nicht gefahren, und der Eintrag bekommt den Hinweis „Von einer Seite konnte der Build die Auffahrt nicht prüfen …“
  (`_Ride.blind`; Auffahrt = zusammenhängende Randpunkte am Boden, auch über gemeinsame Kanten). Tödliche Flächen verbinden nichts und behalten die Sektion aus Teil 13.
- **Sektionswahl** (nur Einträge mit `offen`, ohne `section` von Hand): kein Ausscheiden, dann Knoten weiterführen, dann keine wirkenden
  Zellen, dann wie Teil 13. Scheidet die Figur aus, werden zuerst die Flächen bis zu dieser Stelle durchprobiert, die dahinter
  je Versuch neu gewählt, dann eine Fläche mehr und so weiter, zusammen höchstens 200 Versuche (`TRIES`).
- **Fehler oder Hinweis:** Ausscheiden auf einem Eintrag mit `offen` ist ein Fehler, auf einem ohne `offen` der Hinweis aus Teil 13. Liegt
  eine Platte hinter so einer massiven Rampe, kommt „Vor dieser Brücke kann …“ dazu. „dicke unter 100“ kommt nur, wenn es eine Platte gibt.
- **Kantenhinweis „wirkt als Wand“:** Ist eine Fläche mit `offen` beteiligt, gelten Kanten bis `JOIN` 8 Abstand als verbunden wie bei der
  Fahrt, ohne `offen` weiter nur bei Abstand 0.
- **Verlegte Fahrlinie:** Die Sektionen werden mit der alten Linie gewählt, Prüfung und alle Hinweise laufen nach `line.retag` mit
  der neuen (`trackdir._check_floors`). Darum ändern sich Hinweise auch bei Projekten ohne `offen`: BARBEQUE 12 und LASER 12 bekommen den
  Abkürzungs-Hinweis neu, WARGAME 6 und SCAFFOLD 4 verlieren ihn (gerechnet). Die `.GT` bleibt gleich.
- **Kopfhöhe** (`headroom.py`, nur Einträge mit `offen`): Ein Originalkörper (Unterseite am `+0x40`) reicht bis 255 (`HEAD`) an die Fläche.
  Hängt er irgendwo 246 oder mehr über dem Boden → Fehler, sonst steht er → Hinweis. Oberkante des Körpers ist sein eigener Deckel
  (`+0x3C`), ohne Deckel dort der Kasten. Endet er höchstens 75 über der Fläche, zählt er nicht (Straßenplatte am Rampenfuß). Ein eigener
  Deckel bis 13 (`SKIN`) unter der Unterseite gilt als Oberkante, nicht als Boden (Bleche ohne Dicke, gerundete Ränder).
- **Bytegleich ohne `offen`:** 78 Ordner und 41 frische Exporte gegen 870a35c, `.GT`, Fehler und Hinweise gleich (Stand 857c407; danach
  änderten sich nur `headroom.py`, das ohne `offen` nicht läuft, und Meldungstexte für offene Einträge). Der Fall „verlegte Fahrlinie“
  von oben kam in diesen Ordnern nicht vor.
- **Bauzeit** (400 Flächen, streut stark): RATMAZE1 2,6 s massiv, 5,8 s offen; SK8BOARD 11,8 s massiv, 25,2 s offen und abgelehnt, weil dort
  alle 200 Versuche laufen.

**Strecken-Editor Teil 14: Trefferquoten (gerechnet über 41 Strecken, gerade Brücken mittig auf jeder passenden Kante, 400 hoch):**

| Rampe/Platte, Breite | Brücken | wegen Abkürzung abgelehnt |
|---|---|---|
| 700/400, 500 | 311 | 3 (RESTAURA 23-24, CONSOLE 27-32, ROLLERCO 20-21) |
| 500/300, 500 | 520 | 3 |
| 700/400, 900 | 280 | 11 |

- Ohne Auffahrt bleiben bei 700/400 fünf Brücken (JAP 5-6, 6-7, 8-9, TRAIN2 25-26, 26-27): Der Boden dort ist tödlich.
- **Ungeprüfte Seite** (neuer Hinweis): 0 von 311 (700/400, 500 breit), 0 von 520 (500/300), 2 von 280 bei 900 Breite (GREENHOU 18-19,
  NURSERY 8-9), dazu dort 2 Brücken, die ohnehin abgelehnt werden. Schräg gesetzte Brücke auf FIGEIGHT (Fuß nennt Knoten 6, dort fährt
  man mit 9 oder 10): Hinweis, `.GT` unverändert.
- **Kopfhöhe**, 320 Musterbrücken 700/400/700, 500 breit: 12 Fehler, 18 Hinweise. Fehler: CROQUET 48-0, FIGEIGHT 4-5, FLUME 7-8 und 9-10,
  GREENHOU 3-4 und 12-13, HANDHURD 8-9, NURSERY 7-8 und 12-13, STUDENT 3-4, TRAIN1 39-4, TRAIN2 32-33.
- **Gegen das Spiel:** RESTAURA 23-24, CONSOLE 27-32, die FIGEIGHT-Kreuzung und FIGEIGHT 4-5 (Kopfhöhe) scheiden wie gerechnet aus. Zu streng
  war SK8BOARD 7-8 (behoben), eher zu streng ist FLUME 9-10 (bleibt).

**Strecken-Editor Teil 14: Bekannte Lücken:**
- Hat nur ein Teil einer Auffahrt einen Startknoten, fehlt der Hinweis zur ungeprüften Seite (gerechnet: bei 41 von 1745 zufällig gelegten
  Brücken scheidet die Figur dort aus, z. B. CROQUET 22-23; längs der Linie bei keiner).
- Der Kantenhinweis kann bei offenen Flächen fehlen, wenn sich zwei Flächen nur an einer Ecke berühren (`JOIN` = 8).
- **Kreuzung ganz ohne `offen`:** baut ohne Warnung (FIGEIGHT nachgebaut), der Vergleich mit dem Boden darunter erkennt sie nicht. Bewusst
  so gelassen („ohne `offen` unverändert“), steht in der Anleitung.
- **Unnötige Ablehnung:** Nach 200 Versuchen ist Schluss, bei vielen Flächen womöglich vor der Lösung. Ganze Rampen können scheitern,
  geteilte gehen (CONSOLE 27-32). SK8BOARD 7-8 mit 900 Breite bleibt abgelehnt, wohl zu streng.
- **Übersehen möglich:** Zellzipfel schmaler als das 50er-Raster (DOMESTIC 6-7); Sprünge über Streckenteile und Herunterfallen auf eine
  andere Straße rechnet der Build nicht nach.
- **Kopfhöhe, nicht erkannt:** Objekte ohne Unterseite (Gelände, z. B. SK8BOARD S32), ROLLERCO S15 O5 (massiv, ohne Polygon am Blatt), eigene
  Hindernisse ab 5 Ecken nur zum Teil (nur das letzte Trägerpolygon steht am Blatt).
- **Kopfhöhe, zu streng:** FLUME 9-10 bleibt ein Fehler, weil die Baumdaten massiv sagen; eine Ausnahme wäre auf eine Stelle
  zugeschnitten. Winzige Überhänge schräger, am Boden stehender Teile genügen für den Fehler (NURSERY 12-13).
- **`sections._real`** nutzt weiter verdeckten Boden. Das betrifft bei massiven Flächen die Sektionswahl und den Abkürzungs-Hinweis, bei
  allen den Hinweis auf tödlichen Untergrund daneben.
- Zwei offene Einträge mit gleichem Namen ergeben nur eine Fehlerzeile.

**Strecken-Editor Teil 14: Versuche Brücken (2026-12-23, RATMAZE1 und FIGEIGHT, offscreen, vor dem Einbau):**
- Werkzeuge und Messwerte (git-ignoriert): `.superpowers/research/teil14-versuche.md`, `teil14-versuche/` (`bau.py` ändert
  `drive.apply` nur im Speicher, `npsprung.py`, `t12.py`–`t16.py`, `logs/`), Code-Befunde `teil14-bruecken.md`. „Licht“ = Boden
  minus z-max des Körpers. A = nur Oberseite (`+0x3C`), z-max = Unterkante. B = zusätzlich waagrechte Unterseite (`+0x40`).
- **Ergebnis:** Variante B ist im Netplay ohne Desync und blockiert die Durchfahrt nicht. Danach so gebaut.
- **Durchfahrt (belegt):** frei ab licht 246, Wand bei 245 und weniger, mit und ohne Unterseite.
- **Sprung unter A (belegt):** Bis licht 840 hebt jeder Sprung aus dem Stand die Figur auf die Platte, bei 860 nicht mehr.
- **Sprung unter B (belegt):** Kopfstoß (Kopf 255 über den Füßen), die Figur bleibt unten. 220 von 220 Sprüngen aus dem Stand
  an Zufallsorten (Dicke 20 und 100) und 16 von 16 in Fahrt (Dicke 100). Je nach Höhe taucht der Kopf für wenige Bilder ein (bis 86 bei licht
  440, 27 bei 800, 0 bei 500), auch bei ebenen Platten; er kam nie durch.
- **Fuge genau getroffen (belegt):** Ein Sprung mit den Koordinaten **genau** auf der Fuge zweier Körper geht durch und landet oben.
  Das gilt auch für die Diagonale zwischen den zwei Dreiecken eines Rampenstücks (2 von 2). 1 Einheit daneben hält es.
- **Absprung vor der Platte (belegt):** Wer an der Kante schon hoch genug ist, landet oben, sonst stößt er an die Seite oder kommt
  darunter. Danach fährt er weiter (36 von 36 an der Rampe, keiner hängt).
- **Schräge Platte (belegt):** Rampe 0 → 900 (20,6°), zwei Stücke massiv, drei mit waagrechter Unterseite (licht 260, 440, 620), dazu
  Vierecke mit Gefälle quer (licht 400). Quer in beide Richtungen, auch genau auf den Fugen: 22 von 22 frei, z bleibt −4194, immer
  Kontakt. Grenze wie bei ebenen Platten (246 frei, 245 Wand). Längs frei bis zum massiven Stück, das als Wand wirkt.
- **Innere Fugen ohne Sprung (belegt):** 132 Fahrten längs, quer, zurück und schräg, auch genau auf den Fugen, bei licht 400, 260 und
  246: kein Anstoßen, immer Kontakt, keine Seitenabweichung. Tempoverluste gab es nur in den ersten 4 Bildern nach dem Versetzen
  der Figur und an der Streckenwand dahinter, ohne Platte genauso (30 Vergleichsfahrten im Wechsel).
- **Oben fahren (belegt):** Rampe → Platte → Rampe (600 hoch) in einem Zug, am Knick bis 44 abgehoben. Seitlich herunter: Landung
  mit Kontakt. Rivalen fahren hinüber. Fall von oben: bis Fallschritt 300 hält jede Dicke, bei 350–400 fielen Dicke 0 und 50
  vereinzelt durch, aus 5000 Höhe auch Dicke 20 einmal, 100 nie.
- **Über fremder Straße (FIGEIGHT, belegt):** Mit Bit 5 in den Zellen scheidet die Figur oben aus (3 von 3), Bit 5 im RAM gelöscht:
  lebt (2 von 2). Unten passiert nichts.
- **Bild (belegt):** Figur und Schatten oben richtig, unter der Platte verdeckt. `+0x0E` Bit 0 aus lassen, sonst fehlen Beine.
- **Netplay (belegt, Zweikampf, 2 Teilnehmer, licht 500, Dicke 100):** Unterseiten auf beiden Seiten im RAM geprüft (18 von 18).
  Einer oben auf der Platte, der andere gleichzeitig darunter, Tasten nur über das eigene Pad:

  | Modus | Sprünge gegen die Unterseite | Prüfsummen gleich | davon während der Sprünge | `desync` / `core_desync` |
  |---|---|---|---|---|
  | Delay-Sync | 29 (Füße 245, Kopf 500) | 188 von 188 | 36 von 36 | 0 / 0 |
  | Rollback | 28 (Füße 245, Kopf 500) | 173 von 173 | 34 von 34 | 0 / 0 |

  Gegenprobe (Höhe einer Figur nur bei einem Teilnehmer geändert): Die Prüfsummen weichen sofort ab. Delay-Sync meldet den Desync und
  bricht ab. Im Rollback blieben `desync` und `core_desync` trotzdem 0, dort zählen nur die Prüfsummen im Log. Variante A lief
  vorher ebenfalls sauber (308 von 308).

**Strecken-Editor Teil 14: Belege im Spiel (2026-12-24, gebautes Produkt: Ordner → `build`/`pack` → Mod, offscreen):**
- Protokoll und Skripte (git-ignoriert): `.superpowers/sdd/2026-12-23-strecken-editor-teil14-bruecken/task-7-report.md`, `game/`.
- **Brücke aus Blender (belegt, RATMAZE1):** Rampe, Platte, Rampe als ein Objekt (32 Flächen, 600 hoch, `offen`), Paket gleich dem
  der Kommandozeile. Gebaut: 4 Teile offen, die beiden untersten Teile je Rampe massiv. Rivalen fahren 30 s hinüber, keiner
  scheidet aus. Quer darunter 16 von 16 frei, Sprünge 10 von 10 bleiben unten, seitlich herunter 2 von 2 mit Kontakt.
  Ganzes Rennen nur mit Tasten: 3 Runden, Platz 2.
- **Bündig an einem eigenen massiven Plateau (belegt):** 12 Überfahrten ohne Hängenbleiben, darunter quer 12 von 12 frei. An einem
  Plateau der Originalstrecke nicht gefahren.
- **Andere Strecken (belegt):** TURBOTUR 4-5 (Polygonboden), FIGEIGHT 13-14, LASER 8-9: vorwärts und rückwärts ganz hinüber, danach
  zwei Rundenwechsel gezählt, auf der Brücke nie ausgeschieden. (LASER: Ausscheiden nur an Knoten 17 und 19, fern der Brücke.)
- **Rücksetzen (belegt, echtes Ausscheiden auf tödlicher Fläche):** Das Spiel setzt immer auf die Höhe des Rücksetzorts (Chunk 11), auch nach
  Ausscheiden oben. Ebener Boden (13) und Polygonboden (9): 20-mal am Boden unter der Platte mit Kontakt; ohne Tasten bleibt sie stehen
  (12 von 12), an fast derselben Stelle wie ohne Brücke. 2-mal im massiven Rampenfuß: Die Figur stand danach oben auf der Rampe und fuhr weiter. Nie in einer Platte fest.
- **Tasche unter Längsbrücken (belegt):** Wer unter einer Brücke entlang der Ideallinie zurückgesetzt wird und geradeaus fährt,
  steht vor dem massiven Rampenfuß (4 von 4) und muss seitlich heraus. Von 3 dort hingesetzten Rivalen kamen 2 in 22 s nicht frei.
- **Abkürzungsregel gegen die Rechnung (Prüfung nur im Speicher umgangen):**

  | Ort | Rechnung | Spiel |
  |---|---|---|
  | FIGEIGHT, Rampe an 6-7, Platte über 8-9 (Build lehnt ab) | tödlich | 3 von 3 aus, bei y 16 250 |
  | RESTAURA 23-24 | 24 → 0 in S3 | 5 von 5 aus, daneben lebt die Figur |
  | CONSOLE 27-32 (ganze Rampen), von hinten mit Knoten 33 | 33 → 28 → 32 | 8 Fahrten durch Zelle 28 aus, 5 an ihr vorbei leben |
  | SK8BOARD 7-8 | 6 → 8 bzw. 8 → 6 | **lebt**, 2 vorwärts, 5 rückwärts |

  SK8BOARD: Die Rechnung nutzt Boden von S0 (z −49), der dort unter dem Gelände von S32 (z −202) liegt. Der Rampenfuß (−120)
  steckt ebenfalls darunter. Im Spiel blieb die Figur auf allen Fahrten auf S32, kam also nie auf diesen
  Boden. Die Prüfung war hier zu streng, behoben mit 857c407 (siehe Nachtest).
- **Sprung über eine Zelle (belegt, FIGEIGHT 11-13):** 7 Sprünge bis 1700 weit über die Zellen von Knoten 12: keiner scheidet aus, der
  gemerkte Knoten läuft auch in der Luft weiter (11, 12, 13).
- **Decke über der Brücke (belegt, damals Fehler, behoben mit 16987a3):** FIGEIGHT 4-5, Rampe 1200, Platte 800, Höhe 500, ab 1200
  baute ohne Meldung, die Platte (−500) steckt aber im Originalobjekt S12 O0 (Unterseite −430). Rückwärts stößt der Kopf dort an, die
  Kontaktsektion wird S12, deren Zelle nennt Knoten 24 mit Bit 5: 7 von 7 scheiden aus. Vorwärts hängt die Figur an der Rampe.
- **Netplay (belegt, Zweikampf, 2 Teilnehmer, Blender-Brücke):** 4 von 4 Unterseiten auf beiden Seiten im RAM, einer oben, einer darunter.

  | Modus | Sprünge gegen die Unterseite | Prüfsummen gleich | davon während der Sprünge | `desync` / `core_desync` |
  |---|---|---|---|---|
  | Delay-Sync | 23 (Füße 245, Kopf 500) | 168 von 168 | 30 von 30 | 0 / 0 |
  | Rollback | 23 (Füße 245, Kopf 500) | 169 von 169 | 30 von 30 | 0 / 0 |

  Gegenprobe wie zuvor: Delay-Sync bricht ab, im Rollback weichen nur die Prüfsummen ab, die Zähler bleiben 0.
- **Nachtest (2026-12-24, Stand b33f7e0; die spätere Änderung b24c71e an `headroom.py` ist
    nur gerechnet; Prüfung eingeschaltet außer bei FLUME; Musterbrücken 700/400/700, 400 hoch):**
  - FIGEIGHT 4-5 von oben: Der Build lehnt jetzt mit der Meldung zur Kopfhöhe ab.
  - SK8BOARD 7-8 baut (alles massiv): 5 Fahrten vorwärts, 5 rückwärts, keine scheidet aus, Knoten laufen weiter (8 bis 15, 9 bis 1).
  - CONSOLE 27-32 mit Rampenstücken bis 520 baut und ist zu Recht frei: 7 Fahrten vom hinteren Fuß mit Knoten 33 (w −40 bis 150, davon
    4 bei w 0 bis 40), 14 vorwärts, keine scheidet auf der Brücke aus. Das hintere Rampenstück liegt in S8 und nennt 33, die Zelle 28 von S1
    kommt nicht mehr vor. Weiterfahrt 33, 28 … 31, 0, 1 belegt (2 Fahrten). Fuhr der Autopilot die Kurve dahinter zu weit, schied die Figur
    rund 1700 hinter der Brücke in Zelle 22 aus, ohne Brücke an derselben Stelle auch (1 Kontrolle).
  - RUNONCAR 0-1 (Originalteil 36 über dem Rampenfuß): 5 vorwärts, 5 rückwärts, kein Hängenbleiben (eine Messung endete auf der Brücke in voller Fahrt).
  - RATMAZE1 3-4 und 10-11 (Hinweis „Hindernis im Weg“): Der Hinweis stimmt, betrifft aber nur eine Seite. 3-4: bei w −240 hängt die
    Figur, bei −215 bis 215 kommt sie durch. 10-11: bei w −150 lenkt das Hindernis sie ab, ab der Mitte bis w 240 frei.
  - FLUME 9-10 (Build lehnt ab, Prüfung nur im Speicher umgangen): bei w −60, 0 und 120 in beide Richtungen frei. Bei −120 lenkt das
    Originalteil die Figur seitlich ab, bei −200 fällt sie vorwärts von der Brücke. Kein Ausscheiden auf der Brücke. Verhält sich wie ein
    Hindernis am Rand, der Fehler ist hier eher zu streng. Er bleibt trotzdem (siehe „Bekannte Lücken“).

**Strecken-Editor Teil 13: Befunde im Code (2026-12-22/23; ausführlich, git-ignoriert: `.superpowers/research/teil13-*.md`,
`.superpowers/sdd/2026-12-22-strecken-editor-teil13-boeden-untergrund/task-3-report.md`):**
- **Oberflächenwort** u16 `+0x1E` jedes Polygons: `0xC000 | B << 6 | A`. A = Wirkung (Sprungtabelle `0x80085268`), B =
  Material. Bedeutung der Bits 14–15 offen.
- **Fahrer-Felder:** Position s32 `+0x184/+0x188/+0x18C` (Welt × 32), Kontaktsektion `+0x1F0`, Bodenpolygon `+0x1F4` (0 auf
  Ebenen), Rasterzelle `+0x2E0`, `+0x31C` (Bit 3 Bodenkontakt, Bit 15 ausgeschieden), Sprung `+0x35C`, A `+0x374`,
  B `+0x375`, gemerkter Knoten `+0xCC`.
- **Material:** Chunk 14, 16 Bytes je Eintrag, Index B, vom Spiel nicht geprüft. Byte 7 = Höchsttempo-Faktor
  (256 − b)/128, 0xFF = unverändert (im Spiel belegt: 0xC0 halbiert). Byte 6 ist ein Faktor auf `+0x128/+0x144`, geradeaus
  ohne Wirkung. Mit Bodenpolygon gilt immer dessen B, auch 0 (`0x800935B4`): „Material 0“ ist Eintrag 0.
- **Zweites Raster je Sektion** (`+0xB0…+0xC2`, Zellen zu 8 Bytes): Byte 0 Bit 5 = Abkürzung zählt, Byte 2 = Knoten der
  Ideallinie, Byte 3 → Chunk 20 = A, Byte 7 → Chunk 21 = B, je 8 × 8 Teile.
- **Kontakt:** `0x80094010` sucht die Zelle in der Kontaktsektion, sonst in allen (`0x800278AC`, höchstes Raster unter dem
  Punkt z − 40). Mehr als 57 darüber verliert die Figur den Kontakt, ohne Raster scheidet sie aus (`0x800940D4`).
- **Tödliche Werte:** `0x80093470` nimmt A aus der Fläche, bei 0 aus der Zelle. Nur mit Kontakt: 1, 15, 20, 51, 53; auch in
  der Luft: 11, 44, 52, 54, 63; 30 nur bei `+0x210` ≠ 0; 48 wirkt nur vom Polygon.
- **Knoten der Ideallinie:** `0x8008FA38` folgt nur zu benachbarten Knoten. Nennt die Zelle einen anderen und hat Bit 5,
  scheidet eine Figur mit Kontakt aus; ohne Bit 5 bleibt der gemerkte stehen und kann beim Landen zu alt sein.
- **Welchen Knoten das Spiel annimmt (Code von `0x8008FA38` gelesen, mit Messfahrten aus Teil 16 verglichen, 2026-12-25):** Jedes Bild liest es
  den Knoten T der Zelle unter der Figur (`+0x2E0`), im Raster der Kontaktsektion (`+0x1F0`), sonst in allen. N = gemerkter Knoten
  (`+0xCC`), O = `+0xD0`. Angenommen wird T, wenn T = N, T = O oder T und N (oder O → T) über `next`/`b` Nachbarn sind, auch rückwärts. Sonst
  bleibt N stehen. Die Richtung in der Zelle spielt keine Rolle. Wer einen Knoten auslässt, hängt also fest, bis er wieder eine Zelle
  mit einem Nachbarn von N trifft: Die Runden zählen nicht.
  - Nennt eine Zelle mit Bit 5 einen anderen Knoten und hat die Figur Kontakt, scheidet sie dort aus. Auch ein kurzes Stück kann schaden: Nennt
    es den Knoten davor, geht N zurück, und der übernächste wird danach abgelehnt.
  - Findet `0x80094010` die Zelle nicht in der Kontaktsektion, sucht es in allen und **merkt sich die gefundene Sektion** (`0x800940C8`,
    `sw v1, 0x1f0(s0)`). In der Luft geht es also mit der gefundenen weiter, nicht mit der letzten berührten.
  - `line.retag` gibt jeder Zelle das nächste Linienstück ihrer Mitte. Bei Stücken um eine Zellbreite kann ein Knoten leer ausgehen.
    `laps.mend` verteilt deshalb die Zellen um einen fehlenden Knoten neu, nur an geänderten Stücken: auf der
    Linie oder bis 100 daneben (in Schritten zu 10). Lücken, die die Originallinie dort genauso hat, zählen daneben nicht mit.
    Gerechnet mit einer zweiten, unabhängigen Rechnung (30 bis 80 Einheiten je Bild, alle Phasen, 0 bis ±100 daneben): 676 Umwege und
    358 von Hand geänderte Linien. Ein Knoten fehlt nur mit `retag` bei 357 und 86, mit `mend` bei 8 und 6. Davon ohne Hinweis 3 und 1:
    SK8BOARD (Anfang des Prüfstücks, über die ganze Runde fehlt dort nichts) und WEBWARS (hat die Originallinie auch).
  - Die Computerfahrer steuern gerade auf den Knoten der Zelle zu (`0x8008E340`): Eine zu frühe Nummer schneidet Ecken ab. `laps`
    wählt unter den gleich guten Verteilungen die mit der kleinsten Abweichung. Genauer (Code gelesen, 2026-12-26): Ziel ist `+0xD0`; `0x800396D8`
    setzt es beim Annehmen auf T, bei Zellbit 1 (0x02) auf den nächsten von T. Bit 1 kommt auf der Disc in keiner Zelle mit Knoten vor. Dazu kommt je Aufruf
    ein Zufallsversatz bis ±100 (Tabellen `0x800BDAA0`, `0x800BDAB4`), außer im Modus 3 (Bits 6 bis 8 von `0x80065A10`).
  - **Die Zelle, in der ein Knoten liegt, nennt auf der Disc schon den nächsten:** 1045 von 1101 Knoten mit benannter Zelle auf 41 Strecken. Nennt sie den
    eigenen, kreist ein Computerfahrer um ihn. So war es nach dem Umweg auf FROZENPO (Knoten 24 bis 27, Befund E). `laps._Mend.pass_on` stellt es her.
  - **Ganze Breite (`laps._Field`):** Zellen, zwischen denen man fahren kann, sollen denselben oder benachbarte Knoten nennen, soweit sie es auf der Disc taten.
    Dann verliert kein Weg einen Knoten (Befund D, `zw`), und keine Zelle mit Bit 5 scheidet jemanden aus (Befund E). Abseits der Linie
    behalten Zellen möglichst die Nummer der Disc. Gerechnet an 78 Umwegen (1411 Fahrten quer über die Breite, die auf der Disc zählen): 585 verloren vorher
    einen Knoten, jetzt 163, verteilt auf 17 Umwege, davon 7 ohne Hinweis. Auf `fr`, `zw`, `zt`, `zu` keine mehr. Im Spiel nicht nachgefahren.
- **Sektionsflag (nur Code gelesen, nicht gemessen):** Hat die Kontaktsektion in `+0xAA` den Wert 2 gesetzt, ersetzt
  `0x8008BDB8…0x8008BDDC` sie durch die Sektion des nächsten Bodens. Auf der Disc tragen es 82 von 796 Sektionen auf 18
  Strecken. `drive.py` berücksichtigt das nicht.
- **Ausscheiden bei großen Flächen (gerechnet, gerade Bahnen, nicht gefahren; Reste nach 8f043c7):** 400 × 400: 1 auf der
  Fläche und 3 danach von 1070 Bahnen; 1400 × 1400: 5 und 22 von 813. Oft ohne Hinweis; steht so in der Anleitung.

**Strecken-Editor Teil 13: Belege (2026-12-23, offscreen, echter Weg Ordner → `build`/`pack` → Spiel):**
- Werkzeuge (git-ignoriert): `.superpowers/sdd/2026-12-22-strecken-editor-teil13-boeden-untergrund/game/`
  (`gen.py`, `game.sh`, `fahr.py`, `raster.py`, `np.sh`, `bl.py`, `grid2.py`), Bericht `task-6-report.md`.
  Alle Strecken außer RATMAZE1 (und GREENHOU im Zweikampf) nur über `allto.py` erreicht (Streckentabelle im RAM, nur Messung).
- **RATMAZE1 ohne `section` (belegt):** sichtbare Rampe 0→300 aus 4 Dreiecken mit eigenem Bild, Plateau 300,
  Material 2 (`+0x375` = 2), unsichtbares Plateau 60, tödliche Fläche (Ausscheiden, Neustart). Plateau 3000
  (Ecken angehoben, Teleport): steht und fährt auf z −7194 ohne Hüpfen. Unter dem Plateau kommt niemand
  durch, auch die KI nicht: Der Boden ist ein Klotz bis zum Grund (der Kanten-Hinweis sagt es).
- **Schanzen (belegt):** `schanze`/`schanze2`/`schanze3` mit `+0x35C` = 0,5/0,75/1,0 × Tempo, Scheitel
  103/209/353 über Grund.
- **Fläche genau auf der Typ-3-Ebene (belegt):** Die Fläche gewinnt, Mindesthöhe 0. Material, Schanze und
  tödlich wirken bei Höhe 0, Material und tödlich auch beim Landen. Bei Höhe 0 bis 6 bleibt z auf der
  Ebene, ab 8 (gemessen) liegt es auf der Fläche.
- **BARBEQUE (belegt):** sichtbare Rampe 0→200 befahrbar, Tempo steigt. Nahe der unteren Ecken scheint der
  Fleck des Originalbodens etwas durch (Bildsortierung).
- **Blender-Weg (belegt):** Quader und Rampenkeil (Skalierung y = −1) headless markiert, „Mod bauen“, gefahren:
  Oberseiten sind Boden, Seiten gezeichnet.
- **Geteilte Fläche (belegt):** Kerbe gezeichnet = befahren (in der Kerbe z −4194, dahinter −4254); geknicktes
  Viereck 1000 × 1000 mit Schnittlinie 1414: gefahrene Höhe folgt der gezeichneten Diagonale, Figur nicht
  schlechter sichtbar als auf ganzen Flächen. Aber: Eine **ganze** Fläche 1000 × 1000 verdeckt in der
  kamerafernen Ecke die Beine, 850 auch noch, 512 und 700 nicht. Die Schnittlinie konkaver Vierecke ist nie
  länger als die Kanten.
- **Boden ohne Bodenkontakt (belegt, behoben in 1d5c830):** Lag der Boden in einer Sektion, deren grid2
  (`+0xB0…+0xC2`) den Punkt nicht deckt, trug er, aber Bit 3 von `+0x31C` fehlte: Gas wirkte nicht. Code:
  `0x80094010` sucht die Zelle in der Sektion des Kontakts (`0x800276AC`), sonst über alle Sektionen
  (`0x800278AC`); liegt der Fahrerpunkt (z − 40) mehr als 57 darüber, löscht es das Bit (`0x800940E8…0x80094108`).
  Jetzt ohne `section`: SCAFFOLD S4 (vorher S0: 950 → 30; jetzt 1224 → 1810, mit Material 2 1012 → 1791),
  GREENHOU S2 (vorher S0: 1642 → 1002; jetzt 1643 → 2078). Beide `.GT` sind bytegleich mit den vorher mit
  `section` gefahrenen; GREENHOU ist zusätzlich neu im Zweikampf gefahren.
- **Nachtest 1d5c830 (belegt):** RUNONCAR S3 (1561 → 1813) und OPERATIN S5 (1584 → 1816) mit Kontakt. Dieselben
  Flächen in S0, der alten Wahl: Kontakt ja, aber die Figur scheidet sofort aus (Ursache im nächsten Punkt).
  Rampen, deren Kontakt am Raster einer anderen Sektion hängt (GREENHOU, STUDENT, JAP; Reserve bis herab zu
  3–9 Einheiten), mit Tempo 1900–2450: kein Kontaktverlust auf der Rampe, die Figur lag höchstens 3 über
  der Fläche. Das Schweben um 20 trat nicht auf, der Fall „Schweben größer als die Reserve“ ist also nicht geprüft.
- **Fehler: „normale“ Fläche kann tödlich sein (belegt, tödlicher Untergrund behoben in 4844e2a, Knotenwahl in 8f043c7):**
  Bei A = 0 nimmt das Spiel A aus dem Raster der Kontaktsektion (`0x80093470`: Zelle Byte 3 → Chunk 20). In Hüllsektionen steht dort oft „tödlich“. Automatische
  Wahl, ohne Meldung: WEBWARS Start (S0) und eine Rampe auf JAP (S2, abseits der Ideallinie) → Ausscheiden bei
  der ersten Berührung. Von Hand `"section": 0` auf RUNONCAR/OPERATIN ebenso. Auch andere Werte werden geerbt
  (STUDENT: A 34). Gerechnet (Boden 400 × 400, 60 über jedem Punkt der Ideallinie, **nicht gefahren**): 87 von 1210
  Punkten auf 17 Strecken (WEBWARS 19, SCALECTR 12, DOMESTIC 9, SK8BOARD 9 …), vor 1d5c830 314; bei 68 der 87
  gibt es eine andere, nicht tödliche Sektion. Versuch mit A = 36 statt 0 (im Spiel ohne eigene Aktion): Beide
  Flächen sind dann befahrbar, auf WEBWARS scheidet die Figur aber kurz nach dem Landen hinter dem Boden aus
  (ohne Boden nicht). Ursache ist nicht die tödliche Zelle von S0 (frühere Vermutung, widerlegt), sondern der
  Knotensprung im übernächsten Punkt.
- **Nachtest 4844e2a (belegt; Figur per RAM versetzt, Knoten/Zelle/Blickrichtung passend gesetzt, wo nötig; ohne `section`, Kontakt, lebt auf der Fläche und danach weiter):** WEBWARS Start (S4)
  1973 → 2259, landet x 15491, lebt weiter bis x 5200 (dort neben der Strecke). JAP-Rampe (S0) 2454 → 2478, landet y 19620, lebt
  bis y 32500; die Zellen nennen Knoten 4/30, ohne Bit 5, das stört nicht. STUDENT-Rampe (S0) 1894 → 2035, lebt 8000
  weiter. Neu gewählt: SK8BOARD S16 1757 → 1917; SCALECTR S16 (Start im Stand auf der Fläche) 0 → 1994, landet in S26.
  Nicht gelungen: SK8BOARD S14 (Figur kam nicht auf die Fläche).
- **Ausscheiden durch Knotensprung (Code gelesen, im Spiel belegt; Wahl geändert in 8f043c7, Reste siehe Nachtest):** `0x8008FA38`: Nennt die Zelle (Byte 2) einen
  Knoten, der dem gemerkten (`+0xCC`) nicht benachbart ist, bleibt der gemerkte stehen; mit Bodenkontakt und Byte 0
  Bit 5 der Zelle scheidet die Figur aus (Bit 15 von `+0x31C`). Eine Fläche erbt Knoten und Bit 5 ihrer Sektion.
  - **Schon auf der Fläche**, von der Länge unabhängig: WEBWARS x 7839–8439, y 2703–3703, 60 hoch, Wahl vor 8f043c7 S6
    (nennt 5, Bit 5; der Boden S4 nennt 11): gemerkt 11, Bit 15 spätestens 120 hinter der Kante. Gegenprobe
    `"section": 4`: fährt durch, lebt bis y 10200 (dort tödlicher Originalboden). Der Build meldete das nicht (nur den Hinweis zum
    Untergrund daneben, auch bei der Gegenprobe).
  - **Beim Landen:** FROZENPO ab x 12302, y 7094, Rampe 400 + n × 500, Wahl vor 8f043c7 S0 (nennt immer 24, kein Bit 5). Gesamtlänge
    900, 1400, 1900: lebt. 2400: landet x 15034 auf Knoten 26, gemerkt 24, Bit 15. Gegenprobe letzte zwei Flächen
    `"section": 1`: lebt. Maßgeblich ist, ob dabei ein ganzer Knotenbereich übersprungen wird, nicht eine feste Länge.
  - Gerechnet (gerade Bahnen, 60 hoch, 600 breit, Stücke von 500, **nicht gefahren** außer den beiden): Tod auf der Fläche bei
    9 von 953 Bahnen mit Länge 500 (FLUME, WEBWARS), 7–11 bei 1000–3000; beim Landen erst ab 1500 (2 von 766), 2500: 5 von 585.
- **Nachtest 8f043c7 (Endstand der Sektionswahl, Knoten der Ideallinie zählen mit; belegt, wo nicht anders vermerkt):**
  - WEBWARS x 7839–8439 (jetzt S4) und FROZENPO 2400 (letzte zwei Flächen jetzt S1) bauen bytegleich zu den oben gefahrenen
    Gegenproben, die leben; nicht neu gefahren. RATMAZE1-Hauptszene ebenfalls bytegleich zur gefahrenen.
  - Neu gewählt und gefahren: FROZENPO x 6782–5882, y 13897 (S0 → S1), zweimal: Kontakt, landet bei x 5586/5633, Knoten 8 → 9, lebt bis
    x ≈ 2700 (tödlicher Originalboden). SLICDICE x 8671–7571, y 4420 (S0 → S2): Kontakt, 2043 → 2160, lebt auf der Fläche; dahinter fällt
    die Figur über die Streckenkante (die Straße biegt ab), Landen dort also nicht gezeigt.
  - Lange Böden durch Kurven, je 2800, entlang der Ideallinie: FROZENPO (115°, S1, Knoten 14–17) 0 → 2192 und TURBOTUR (81°, S10/S3/S9)
    0 → 2391 und 0 → 2420: Kontakt, landen, leben danach weiter.
  - Neuer Hinweis „als Abkürzung werten“: SK8BOARD x 14199–14799, y 10719–9319 (S0 nennt 6 mit Bit 5, Boden S32 nennt 8/9): Die Figur
    scheidet dort wirklich aus (zweimal, Bit 15 bei y 10577/10574, rund 140 hinter dem Rampenanfang). Ohne Boden auf derselben Spur lebt sie.
  - Zweikampf 2 Peers auf GREENHOU: beide Figuren mit Kontakt über den Boden, `desync 0`, `core_desync 0`, 314 von 314 Prüfsummen
    (core und RAM) gleich, davon 19 im Rennen.
  - Gerechnet, nicht gefahren: Bei Länge 3000 bleiben 14 Bahnen mit Tod auf der Fläche und 4 beim Landen von 987 (vorher 20 und 34).
- **Hinweis „Neben der Fläche ist der Untergrund tödlich“ (belegt; seit 8f043c7 auch für die JAP-Rampe, TRAIN2 weiterhin; der Rest des Punkts
  beschreibt den Stand davor):** Er las das Raster der Flächen-Sektion, nicht den
  echten Boden daneben. Fehlalarm: SCALECTR seitlich herunter über die gemeldeten Zellen (S16 A 44, echter Boden S26
  A 60): nichts passiert. Zu Recht: TRAIN2 Ende bei x 14000 (Boden S14 A 1): scheidet beim Landen aus
  (gemeldet wird aber A 44 aus S0). **Fehlte:**
  JAP-Rampe: Hinter ihr ist der Originalboden (S2) bis y 19460 tödlich; mit 1793 landet die Figur bei y 19360 und scheidet
  aus, mit 2478 springt sie darüber; der Build meldete nichts. Gerechnet je Punkt der Ideallinie (400 × 400, 60 hoch):
  173 Hinweise ohne tödlichen echten Boden, 36 mit, 10 Stellen ohne Hinweis trotz tödlichem Boden (JAP, NURSERY, TRAIN2;
  5 der 10 sind die Abgrundebene von JAP).
- **Letzte Stufe der Sektionswahl:** An 31 Punkten von TRAIN1 (und STUDENT 11) liegt die Fläche unter dem echten
  Boden: TRAIN1 z −60 bei Ebene −131. Sie wirkt nicht, stört nicht und der Build sagt nichts (belegt, je ein Punkt).
  60 über dem echten Boden (TRAIN1 z −191, S0): Kontakt, 2164 → 2208 (belegt). JAP S20 (nicht abgesucht): Kontakt,
  1296 → 1529 (belegt).
- **Zweikampf 2 Peers auf GREENHOU (belegt, über das normale Menü):** beide Figuren mit Kontakt über den Boden,
  1463 → 2061; `desync 0`, `core_desync 0`, 168 von 168 Prüfsummen gleich.
- **Zweikampf 2 Peers (belegt):** beide über Material, Rampe, Plateau und tödliche Fläche; `desync 0`,
  `core_desync 0`, 209 von 209 Prüfsummen (core und RAM, alle 32 Bilder) in beiden Logs gleich.

**Strecken-Editor Teil 13: Spike Nähte (2026-12-22, RATMAZE1 Sektion 1 und BARBEQUE Sektion 0, offscreen):**
- Werkzeuge (git-ignoriert, `.superpowers/research/teil13-versuche/`): `cap_chain`/`add_face` in
  `common.py`, `gen13.py` (n1, n1y, n2, n3), `genb.py` (n4), `runb.sh` (BARBEQUE über Herausforderung
  plus `allto.py 31`, nur Messung), `m13b.py`, `ana13.py`, `scan3c.py`/`scanwind.py` (Originale).
  Bericht: `.superpowers/sdd/2026-12-22-strecken-editor-teil13-boeden-untergrund/task-1-report.md`.
- **Kettenregel (belegt aus allen 41 Strecken):** 1806 `+0x3C`-Bäume, davon 74 Viereck- und 14
  Dreieck-Deckel mit genau einem Polygon. Knoten k prüft Kante e (Dreieck e = k, Viereck e = 4 + k),
  Flags `(e & 3) | ((e & 4) << 4) | 0x04`, a = −1, b = k + 1; letzter Knoten `| 0x08`, b = Polygonindex.
  Zierbits wie Original: erster Knoten `0x100` (Original teils ohne), letzter `0x20`, beim Viereck
  zusätzlich `0x100`. Alle Originale gegen den Uhrzeigersinn in x/y, Normale z < 0.

  | Knoten | Viereck (Polygon, Flag, a, b) | Dreieck (Polygon, Flag, a, b) |
  |---|---|---|
  | 0 | (i, `0x144`, −1, 1) | (i, `0x104`, −1, 1) |
  | 1 | (i, `0x45`, −1, 2) | (i, `0x05`, −1, 2) |
  | 2 | (i, `0x46`, −1, 3) | (i, `0x2E`, −1, i) |
  | 3 | (i, `0x16F`, −1, i) | – |
- **n1** Rampe 0→300 über 2000 (8,5°) aus 4 Dreiecks-Objekten (Streifen y 9000–10500/10500–11500),
  Plateau 300 aus 2 Viereck-Objekten (Naht x 14000): z monoton; Wechsel über die Diagonale zwischen
  zwei Objekten bei x ≈ 11700 (`+0x1F4` wechselt), danach bis 19,6 über der Ebene, sonst ≤ 10,8
  darunter; Tempo 1810 → 1816 an der Naht. Naht x 14000: z −4494 gleich, nur `+0x1F4` wechselt, Tempo
  steigt (1676 → 1692). Oberkante x 13000 (Dreieck → Viereck = Knick): Hüpfer 13 über das Plateau,
  2 Proben ohne Boden. **belegt** (`logs/n1.json`). Vergleich E2 (Original-Vorlage, ein Objekt mit
  BSP): bis 12,2 über und 14,2 unter der Ebene, gleicher Sprung an der Diagonale → Nähte zwischen
  Objekten verhalten sich wie die Original-Diagonale. **belegt**.
- **n1y** wie n1, Streifengrenze y 10000, Figur fährt 9 daneben (y 9991): kein Wechsel, kein Ruck,
  z ≤ 13,2 über der Ebene. **belegt**. Einzelbild-Flackern zwischen den Proben (≈ 2,5 Bilder) nicht
  ausgeschlossen.
- Tempoabfall −11 % bei x ≈ 13500 mit y-Versatz 9991 → 9846 in n1 und E2: tritt auch ohne Boden auf
  dem Grund auf (E1a, x 13600) → Strecke/Eingabe, nicht die Naht. **belegt**.
- **n2** ein Dreieck-Objekt 60 hoch: z −4254 von x 11548 bis zur Kante (Soll 12844, Probe 12883).
  **belegt**: Dreieckskette befahrbar.
- **n3** Plateau 60 mit A = 46: `+0x35C` = −1299 bei Tempo 1732 (= −0,75 v), Scheitel 230 über
  Grund, Landung ≈ 900 weiter. A = 47: −1858 bei 1858 (= −v), Scheitel 388, Landung ≈ 1300 weiter.
  Mit A = 45 (−v/2) gilt: 45/46/47 = 0,5/0,75/1,0 × Tempo. **belegt**.
- **n4** BARBEQUE Sektion 0 (keine Typ-3-Ebene, Grund z 0 aus Typ-2-Ebene): Rampe 0→200 über 1200
  aus 2 Dreiecks-Objekten, Rechteck z-max = 35 = größtes z der unteren Sektionsecken (`+0x80…+0x98`).
  Figur fährt hoch, z monoton, bis 14,7 unter der Ebene, Diagonalwechsel ohne Ruck, Tempo steigt.
  **belegt**. Dass ein anderes z-max scheitern würde: nicht geprüft.
- Vermutung: Die Abweichung unter der Ebene (10–15) ist Nachlauf um etwa ein Bild, kein Nahtfehler.
- Tor: Nähte ok, Dreieckskette ok, A 46 ok, A 47 ok.

**Strecken-Editor Teil 12: Belege (2026-12-22, offscreen):**
- Testordner per Skript (`.superpowers/sdd/2026-12-21-strecken-editor-teil12-block-paletten/gen.py`,
  git-ignoriert): RATMAZE1 mit Schildern `blk` (16B, Testbild 256 × 256), `blkr` (16BR), `flach` (16)
  und einem Hindernis 1024 × 300 × 1024 mit `bild:blk`. Build 3,1 s; 41 neue Kacheln (2 × 16 Bild,
  8 flach, 1 Palettenkachel mit 33 Paletten). Blender-Weg (16B → `bloecke`, Build, Import) im
  Smoke-Test.
- Rennen 4x, Nearest und Bilinear: Schilder, Hinderniswände und Deckel glatt, keine Risse zwischen
  den Stücken, keine farbigen Säume an Blockgrenzen, Bild auf Wand und Deckel richtig ausgerichtet;
  16BR mit feinem Raster. VRAM: 41 neue Kacheln im Spiel bytegleich zum Build.
- Teil-11-Ordner (foto 256, verlauf 16R, flach 16) baut vor und nach Teil 12 bytegleich (`cmp`).
- SCALECTR: Blockbild 128 × 128 auf Deko gebaut und gepackt; `pack` verlangt 8 MB und zeigt den
  Block-Hinweis. Nicht gefahren (Menüweg zu SCALECTR fehlt im Test-Werkzeug, wie Teil 10).
- Zweikampf 8 Peers (`np8vs.sh`, EXTRA_STATE `t12.st`): Hindernis sichtbar, desync 0,
  core_desync 0, 41 neue Kacheln auf Peer 0 und 7 bytegleich; Heap-Ende im Rennen 318 612 frei.

**Strecken-Editor Teil 12: Spike Block-Paletten (2026-12-21, RATMAZE1, offscreen):**
- Wegwerf-Skript (Scratchpad `t12/spike.py`): Testbild 256 × 256 (Farbkreis über x, Helligkeit
  über y, zwei weiße Flecken) einmal als 16 eigene Bilder 64 × 64 (je 15 Farben, eigene Palette)
  lückenlos bei VRAM (512..575, 256..511) und 16 Teilflächen à 250 × 250 (UV je 0..63), daneben
  dasselbe Bild als ein Bild mit einer Palette (576, 256). 17 Paletten in einer Kachel (640, 256).
- Rennen Nearest und Bilinear (`PSX_TEXTURE_FILTER=1`), je 4x: Blockversion deutlich glatter,
  Einzelpalette breite Farbflächen. Keine Filternähte an den Blockgrenzen; Grund im Renderer:
  `fetch_texel`/`stable_texel` (`gpu_gl_renderer.c`) klemmen jeden Abruf auf die UV-Grenzen der
  Fläche (`v_limits`, `gpu_uv.h`). Nur GL im Code geprüft; Vulkan/Software teilen `gpu_uv.h`.
- Sichtbar: leichte Farbstufen an manchen Blockgrenzen (Paletten der Nachbarblöcke unabhängig).
- Kosten: Viereck 52 Byte, Deko doppelseitig; 16 Teilflächen ≈ 1,6 KB statt 0,1 KB. Reserve
  (`limits.max_data_growth`, 2 MB): RATMAZE1 278 860, DOMESTIC 15 480, SCALECTR 0 (8 MB: > 6 MB).
- Ergebnis: Block-Paletten 64 × 64 tragen; Nachbarblöcke beim Bau angleichen.

**Strecken-Editor Teil 11: Spike 8-Bit-Bilder (2026-12-20, RATMAZE1, offscreen):**
- Wegwerf-Skript (Scratchpad `t11/spike.py`): `images.layout` von Hand ersetzt. Bild a 256 × 64
  (8 Bit, Verlauf rot nach rechts, 4 Bänder, 129 Farben, schwarze Striche bei u 0/64/128/255)
  bei VRAM (640, 128), also über zwei 64er-Spalten (u0 0); Bild b 64 × 64 (Schachbrett) bei
  (608, 128), u0 64; beide 256er-Paletten im Streifen (608..863, 192..193). tpage Bit 7 gesetzt.
- Rennen: a glatt, alle 4 Striche an ihrem Platz, Bänder richtig; b unverzerrt, scharf.
  VRAM-Abzug: a, b und Streifen bytegleich zum Build (0 Abweichungen).
- Ergebnis: keine Einschränkung nötig – 8-Bit-Bilder dürfen zwei 64er-Spalten überspannen und
  innerhalb der Seite beginnen.

**Strecken-Editor Teil 11: Belege (2026-12-20, offscreen):**
- Echter Weg in Blender (headless, echte Disc, Scratchpad `t11/st.py`): `export` RATMAZE1 →
  Import → drei Schilder bei x 11300: „foto“ (JPG 512 × 256, Farbkreis-Verlauf mit zwei
  Lichtkreisen) auf 256, „verlauf“ (dasselbe Bild) auf 16 gerastert, „flach“ (PNG, Streifen mit
  schwarzem Rand) auf 16 → Export schreibt `farben: 256` bzw. `raster: true` → `build` 3,1 s →
  `pack` `t11.st`. 53 Kacheln je Eintrag (12 eigene + 16 Foto + 8 Streifen + 8 Verlauf + 8 flach +
  1 Paletten-Kachel).
- Einzelrennen (`t11run.sh`): 256 glatt mit weichen Kreisen, gerastert als Punktmuster ohne
  Stufen (bei vollem Regenbogen auf 16 Farben körnig), 16 wie Teil 10. VRAM-Abzug: alle 53
  Kacheln bytegleich zum Build.
- Zweikampf 8 Peers (`np8vs.sh`, EXTRA_STATE mit `t11.st`): Foto-Schild sichtbar, die 41 neuen
  Kacheln bei Peer 0 und 7 bytegleich zum Build, desync 0, core_desync 0 (auch nach Gas);
  Heap-Tail im Rennen 325 224.

**Strecken-Editor Teil 10: Belege (2026-12-20, offscreen):**
- Volle Ladung RATMAZE1 (`export` → 14 Bilder: 8 × 256², 5 × 256 × 128, 1 × 128 × 96 als
  senkrechte Deko-Schilder bei x 12500, dazu ein Hindernis 1024 × 300 mit `bild:b00` → `build`,
  `pack` `t10.voll`): 184 Kacheln je Eintrag (12 eigene + 172 neue), beide gleich; Kopf 768 Bytes.
- Einzelrennen 4 Läufe (`t10run.sh`): jedes Mal Rennstart, kein Hänger. Bilder scharf und
  farbrichtig (Karo, Diagonale, schwarzer Rand), Hindernis als rot karierter Kasten. VRAM-Abzug:
  alle 184 Kacheln bytegleich zum Build. Bereich außerhalb der Streckenkacheln (x ≥ 512): gleich
  wie ohne Mod (2 Läufe ohne Mod, 2 mit; ein Abzug später im Rennen weicht bei x 576–831,
  y 0–127 ab, auch ohne Mod zeitabhängig).
- Zweikampf 8 Peers (`np8vs.sh`, EXTRA_STATE mit `t10.voll`): Rennen, nach Gas Hindernis-Bild
  sichtbar, Kacheln bei Peer 0 und 7 bytegleich zum Build, desync 0, core_desync 0 (auch nach
  dem Fahren); Heap-Tail im Rennen 323 664.
- SCALECTR: Bild 128 × 224 belegt genau die 8 freien Kacheln (eine Spalte x 0x1e, y-Kachel
  8–15, 7 Bild + 1 Palette); `pack` nimmt es an. Nicht gefahren (Menüweg zu SCALECTR fehlt im
  Skript). DOMESTIC: „Bilder: 8 Kacheln fehlen (frei 0, gebraucht 8)“.
- Blender (Smoke): JPG 300 × 200 auf `mm_bild_holz` → PNG 300 × 200, `size` [256, 171], Build,
  Re-Import mit Material, Stilmenü `bild:holz`, zweiter Export bytegleich.

**Strecken-Editor Teil 9: Belege (2026-12-20):**
- Echter Weg: `export` RATMAZE1 → `decor` mit schrägem Krümel-Brett (Textur `0008_21a0`, UV
  ein Viertel → vergrößert), orangem Bogen (`farbe:ff8000`, 3 Flächen, über die Zellgrenze
  x 10761) und Glasplatte (`beleuchtet`) vor dem Start → `pack` `t9.e2e`; `build` zweimal
  bytegleich (GT sha256 `b88b047f9575…` vor der UV-Änderung).
- Einzelrennen offscreen: alle drei Teile sichtbar, Bogen und Glas richtig schattiert, der
  Fahrer fährt durch den Bogen, kein Flackern in 5 Bildern.
- Alle Texturen von RATMAZE1 sind durchsichtige Aufkleber (Deckung 12–14 %): ein flach
  liegendes Texturbrett ist auf dem Boden kaum zu sehen. Das ist die Textur, nicht der Weg.
- Netplay 2 Peers Zweikampf auf der Deko-Strecke (`np2race.sh`, `EXTRA_STATE` mit `t9.e2e`):
  Rennen läuft, Tick 6 482, desync 0, core_desync 0 auf beiden. Das Schlussbild zeigt eine
  andere Stelle der Strecke (Deko nicht im Bild).
- Last (Spike): 2000 Flächen ohne Bildzeitverlust; 4000 Flächen in einer Sektion sprengen die
  Formatgrenze, der Build meldet das.
### Straße über sich selbst (Teil 22, 2026-12-28)
Einzelrennen auf Achten aus `tests/synth.py`, Figur per Debug-Server gesetzt.
- **Sturz von oben auf die untere Straße** (keine Wand, Luft 800): 2 von 2 landen unten mit Kontakt, rutschen mit Tempo weiter und scheiden neben der Straße aus; 2 von 2 neben der unteren Straße scheiden gleich aus. Alle stehen etwa
  1,1 s später wieder auf der oberen Straße, Knoten und Runde wie vorher. Wer unten zum Stehen kommt (1 Versuch), wird nach 4 s von selbst nach oben gesetzt; die Runde danach zählte (alle Knoten der Reihe nach, 0 → 1).
  Eine Markierung der unteren Straße wie bei den Originalen ist nicht nötig.
- **Luft genau 710:** 25 gültige Sprünge gegen beide unteren Wände unter und neben der Brücke, dazu 23 auf einer Acht mit gegenläufig geneigten Straßen (Luft 712): niemand über der Wand, niemand auf der Brücke, keiner ausgeschieden.
  Gerade unter der Brücke stößt der Kopf an (355 statt 600 hoch), auf der geneigten sprangen sie bis 604; die Füße bleiben unter der Fahrbahn.
- **Spitzer Winkel (30°, die untere Straße 5100 lang verdeckt oder daneben), 75 s, 5 Figuren:** niemand ausgeschieden, 2/2/2/2/1 Runden, alle zählen.
- **Zweikampf:** einer auf der Brücke, der andere genau darunter, 3 mal 3 s gehalten: kein Punkt, kein Zurücksetzen. Der untere ist nicht zu sehen.
- **Angehaltene Rivalen** kommen auch auf einem Ring ohne Kreuzung vor (0,5 s, `fl` 0x18808E9; auf der Acht 2,2 s, 0x18008C9). Mit der Kreuzung hat es nichts zu tun.
- **Strecken aus dem Editor:** Acht (Länge 57 376) mit je einem Hindernis oben und unten und eine Strecke mit zwei Kreuzungen (75 078), je 75 s mit 5 Figuren: niemand ausgeschieden, Runden 2/2/2/1/1 und 1/1/1/1/0
  (der letzte fuhr höchstens 958 und braucht so 78 s je Runde, siehe „Langsamer Rivale“). Niemand steckte an den Hindernissen fest.
- **Netplay:** zwei Teilnehmer auf einem Rechner, Zweikampf auf der Acht, 60 s, beide je zweimal über und unter der Brücke: `desync` 0, keine abweichenden Prüfsummen.
- **Editor:** Ziehen auf der Acht 38 / 41 ms bis zum Bild (Median / 95 %), bei Länge 133 374 mit drei Kreuzungen 50 / 74 ms.
### Deko, Bilder und Texturen auf neuen Strecken (Teil 23, 2026-12-28)
Gemessen auf Ovalen und zwei Strecken aus den Funktionen des Editors, Figur per Debug-Server gesetzt.
- **Aufploppen:** keins. 125 von 125 Tafeln, 750 bis 2600 neben der Straße, waren gezeichnet, sobald die Kamera sie sehen konnte.
- **Bodenfläche:** Das Spiel sortiert nach mittlerer Tiefe. 100 bis 200 unter der Straße scheint sie durch, ab 400 nie. `schmuck.SUNK` = 600.
- **Menge:** 2000 Flächen: 50 Bilder/s, 24,3 Spielschritte/s (ohne 24,5), freier Heap 257 432 statt 443 008.
- **Malreihenfolge (Code 0x8008C8B8, 0x800A74AC):** Byte +0x16 jeder Fläche, Bits 0–4, verschiebt sie in der Reihenfolge: 16 neutral, mehr = später gemalt, also näher. Beim Kopieren kam der Wert der Vorlage mit
  (RATMAZE1 20/19, SLICDICE 8, TOYSWEEP 6 und 0/24, DIY 16/15, SK8BOARD 16/0): Auf Toysweep verdeckte die Wiese die Straße. `base.LAYER` setzte überall 20.
- **Kreis um die Figur im Boden (2026-12-28, vom Nutzer gemeldet, behoben):** Mit 20 malte das Spiel die Straße über den Kreis bei aktiver Fähigkeit, die Scheibe
  der Sammelteile und die Schatten. Der Originalboden von RATMAZE1 ist dort eine Ebene (`0x8001D784`), Flächen liest `0x8001B820` ff.: Schritt 8 in der Malreihenfolge
  je Wert. Im laufenden Spiel verglichen (20, 17, 16, 15, 14, 9; neun Stellen der Burg): ab 15 ist alles ganz zu sehen. Jetzt 15 für alles außer Hindernissen (20, sonst
  steht die Figur dahinter scheinbar darauf; „unten“ an Kreuzungen 17). Angesehen auf der Burg und einer Kreuzung mit Hindernissen: nichts scheint durch.
  Bereits gebaute Strecken bekommen es erst beim nächsten Bauen. Offen: ob seitdem größere Bodenflächen als 256 (`base.TILE`) reichen.
- **Licht:** Auch die Farbe einer Texturfläche kam mit, je Vorlage im Mittel 56 bis 100 statt 128. `base.NEUTRAL` setzt 128. Das Spiel beleuchtet Bilder nicht selbst.
- **Durchscheinende Texturen** (GPU-Modus 2, abziehend) sind auf SLICDICE 115 von 159, TOYSWEEP 61 von 158, DIY 2 von 58. Der Editor bietet sie nicht an.
- **Hohe Flächen dicht hinter einer Wand** (Pfosten des Bogens, 800 hoch) malte das Spiel vor die Wand; in Stücken bis 160 nicht mehr.
- **Rennen, 60 s, 5 Figuren:** Mice N Easy (Länge 63 526, 52 Teile) Runden 1/1/1/1/0, der letzte fuhr höchstens 958; Blade Runners (50 706, 21 Teile) 2/2/2/2/2. Niemand ausgeschieden.
- **Netplay:** Zweikampf auf der ersten Strecke, 60 s: `desync` 0, keine abweichenden Prüfsummen.
- **Bytes gegen Teil 22:** umgebaute Originalstrecken gleich. Neue Strecken unterscheiden sich nur in Malreihenfolge und Licht von Flächen, nicht in Körpern, Straße oder Fahrlinie.
### Strecken des Spiels im eigenen Editor (Teil 24, 2026-12-28)
Alles an der eigenen Disc gemessen, 41 Strecken.
- **Unverändert** geöffnet, gespeichert, gebaut: 41 von 41 bytegleich mit dem Original.
- **Boden:** Drei Arten, alle in `ground.Ground`: einzelne Flächen, waagrechte Ebenen (Art 3), endlose Ebenen (Art 2). Auf 23 Strecken liegt die Fahrlinie kaum auf Art 3; dort ging bisher kein Hindernis.
  Je 20 Hindernisse auf der Linie: angenommen meist 18 bis 20, SCAFFOLD 17, BONUS3 14, BATHROOM und JAP 13. Höhe der Vorschau überall gleich der gebauten.
- **JETSKI** hat keine Vorlage für Farben: Hindernisse brauchen dort ein Muster oder eigenes Bild.
- **Kamera:** Byte 4 einer Zelle des zweiten Rasters = Nummer der Voreinstellung in Chunk 5 (8 Bytes: Abstand u16, Höhe u16, Winkel s16, 0). Blickrichtung = Winkel − 90°. `bahn.cameras`, `bahn.view`.
- **Weiche Farben:** Bei Flächen der Art 16 und 20 steht die Farbe der letzten Ecke in den Füllbytes: r, g = Byte 6, 7, b = Byte 14.
- **Chunk 10 (Boden und Wände des Raums):** Je Fläche Länge (u32), bei 44 der Ursprung (3 × i32), bei 92 Schritt und Zahl der Knoten in beide Richtungen (3 × i32 + u32, zweimal, dann 4 Bytes 0), ab 128 je
  Knoten 12 Bytes: Farbe r, g, b, Code (0x3C, 0 = keine Kachel), u, v, CLUT (u16), Breite − 1, Höhe − 1, Texturseite (u16). Der Knoten hat die Farbe seiner Ecke und das Bild der Kachel, die dort beginnt.
  Geht auf allen Strecken auf das Byte auf (FROZENPO hat den Chunk nicht). Zeichnen: `kulisse._room`.
- **Platz für ersetzte Texturen** (128 × 128, 16 Farben): DOMESTIC 0, SCALECTR 1, FLYONBEE 3, RAMPSTEP, STUDENT, WARGAME 5, OPERATIN, ROLLERCO 7, sonst mindestens 9. Manche Texturen des Originals sind bis 14-fach gestreckt.
- **Zuwachs:** rund 1000 Bytes je Hindernis (höchstens 3000), 105 je Dekofläche. Ohne 8 MB frei: CROQUET, GREENHOU, SCALECTR 0, RESTAURA 1200, CONSOLE 1760, FROZENPO 3292.
- **FLYONBEE** hat 564 Flächen, deren Texturen nicht in der Datei der Strecke liegen. Die Vorschau zeigt sie einfarbig.
- **Kulisse:** höchstens 2,3 s zu lesen und 7,3 MB, höchstens 14 673 Dreiecke.
- **Umweg und Kanten:** 150 bis 275 neben einer Tischkante stürzten die Computerfahrer (SLICDICE 9, WEBWARS 0 Stürze, dort aber 5 Rücksetzungen in 60 s, Original 0). `line.EDGE` 400: Der Umweg nimmt die Seite weiter weg
  von der Kante, sonst kommt ein Hinweis. An einer Kurve von 74° mit Boden für nur 700 Radius dahinter stürzten alle vier dauernd (42-mal). Von den Kurven der Originallinien zwischen 40 und 70° haben rund 90 % mindestens 900.
  `line._sharp` meldet neue Kurven ab 40° mit weniger als 800. Eine Faustregel, keine Zusage.
- **Rennen, 60 s, 5 Figuren**, je 6 Hindernisse und 15 Teile Deko ohne Hinweis zur Linie: SLICDICE drei von vier Rivalen ohne Sturz, einer einmal aus, Runden 30 bis 39 s (Original 29 bis 38). WEBWARS (schmale Balken): alle fuhren
  eine Runde, zwei schieden je einmal aus, sechs Rücksetzungen (Original keine).
- **Vorschau gegen Spiel:** fünf von sechs Stellen verglichen, Kamera, Farben, Deko und Bilder gleich. Die sechste ließ sich mit dem Debug-Server nicht anfahren.
- **Netplay:** Zweikampf auf umgebautem RATMAZE1, 60 s: `desync` 0, keine abweichenden Prüfsummen. **8 MB:** CROQUET mit 4 Hindernissen startet und lädt, gefahren ist es nicht.
### HD-Texturen beim Spielen (2026-12-27)
- Kosten auf diesem Rechner (Hauptthread, ms je Bild, aus → 4x): Mice N Easy 4,3–4,7 → 6,0–6,3; eigene Strecke
  5,9–6,5 → 7,1–7,2; All Over The Shop 5,7–5,8 → 7,7–8,4. Bis +28 MB Grafikspeicher.
- 2x spart kaum: Teuer ist der HD-Modus selbst (die CPU zeichnet jede Fläche zusätzlich in das Original-VRAM),
  so im Code gelesen, nicht mit einem Profiler bestätigt.
- Netplay-Start verlangte für jeden Mod-Ordner eine Prüfsumme und brach mit HD ab. Für `host_only` entfällt sie jetzt.
- Schlussprüfung fand drei Fehler, alle mit Test behoben: Texturpakete im Beetle-Format luden bei „Off“ nach 8 MiB teils
  nicht mehr; mit Texturfilter dunkler Rand an Ausschnitten; Rollback und Spielstand luden alle Texturen neu hoch.
- Bei offenem Rückspulfenster bearbeitet der Debug-Server keine Spielbefehle (die Spiel-Uhr steht). Tests dafür: Xvfb
  und `xdotool`.

### Direktstart und Intro überspringen (Teil 25, 2026-12-28)
- Hauptschleife `0x80047490`, Anforderung eines Moduls `0x800478A4(id, mng, rückruf, arg)`. Variablen: `0x80068A58` u8 Daten
  übernehmen, `A59` u8 lädt gerade, `A5A` u8 angefordert, `A5C` u32 Modul, `A68` u32 Argument, `A6C` u32 Rückruf.
  Tabelle `0x800689B8`: 0 INTRO, 1 FRONTEND, 2 GAME, 3 PRERACE, 4 RESULTS, 5 CHARSEL, 6 TRACKSEL, 7 TOURNSEL, 8 SCRIPT, 9 MEMOIRS.
- Strecke = untere 6 Bit von `0x80065A10` (gelesen in `0x8002F774`), Zahl = Platz in der Streckentabelle `0x8006581C`.
  Die Rennauswahl ab `0x80065A0C` richtet nur FRONTEND ein; `0x80065A4C == 0x7FFFFFFF` heißt: fertig.
- INTRO spielt die Filme in einer eigenen Schleife. Eine Anforderung wirkt dort nicht, Start schon.
- PRERACE fordert GAME schon an, während es noch auf „PRESS START“ wartet. Vorbei ist es erst, wenn GAME geladen ist.
- Sprache: `0x800698D4` (u8) gilt sofort und folgt der hellen Flagge, `0x80065DB0` (u32) wird beim Bestätigen geschrieben.
  0 Englisch, 1 Französisch, 2 Deutsch, 3 Spanisch, 4 Italienisch. Flaggenbild offen: `0x80065A18 == 4`.
- Zeiten vom Programmstart bis zum geladenen Rennen: 28,2 s, mit CD-Tempo 8 noch 19,3 s, mit 32 noch 18,0 s.
- Netplay: `psx_mod_netplay_is_active()` ist nur bei Spielen mit eigenem Netplay-Profil gesetzt, bei uns also nie. Plugins
  müssen `psx_netplay_active()` fragen. Mit dem falschen sprang der Direktstart auch im Netplay (beide gleich, desync 0).
- Geprüft: Strecken 32, 12 und 5, danach Quit Game → Hauptmenü; Deutsch und Italienisch; alles aus: Filme laufen wie bisher;
  zwei Netplay-Spieler mit beiden Schaltern: Plugin tut nichts, desync 0.

### HD-Bilder, Beläge und Muster für eigene Strecken (Teil 25, 2026-12-28)
- Das Spiel sucht HD-Bilder nach der Prüfsumme (XXH3-64) der Kachel im Bildspeicher und der Palette. Der Bau kennt beide und schreibt die Dateinamen
  selbst (`hdpack.py`). Gleiche Kacheln teilen sich eine Datei; zwei Dateien mit gleichem Namen irgendwo im Ordner gelten dem Spiel als mehrdeutig, dann nimmt es keine.
- Verweise auf Ordner folgt die Suche nicht: „Fahren“ kopiert oder verlinkt darum die einzelnen Dateien.
- Der Editor verkleinerte Bilder beim Laden auf 256, HD wäre nie angekommen; der Browsertest fand es. Jetzt 1024, Laden etwa 1 s.
- `Road.height` suchte jedes Mal alle Straßenstücke ab. Mit einem Raster (1024) braucht die Burg (124 Teile Deko) statt 190 s noch 22 s für alles.

### Schärfere Anzeigen, F4 und Freischalt-Cheats (Teil 26, 2026-12-28)
- `OSD.MNG` hält alle Anzeigen des Rennens. Das Spiel legt dazu im Rennen eine Tabelle an: 0x801D53C0, 199 Einträge zu 28 Bytes
  (x, y, Breite als u16, Höhe, Palette x/y …). Einträge 81–188 sind die 108 Porträts (12 Figuren × 9 Farben).
- Alle Paletten der Schriften sind Graustufen. Helle, durchscheinende Felder haben Deckkraft 143, Namen sind deckend.
- `tools/anzeigen` zeichnet 103 eigene Bilder (Buchstabenformen aus Noto Sans, OFL) nach `mods/preloaded/textures/SLES-01921`. Der Bau kopiert sie nach
  `mods/bundled-textures`; gab es den Ordner beim ersten `cmake` noch nicht, einmal `cmake <Bauordner>` wiederholen.
- `CHARSEL.MNG` enthält dieselben Porträts viermal so groß (160 × 104, 256 Farben, 108 Paletten in Zeile 0–107 ab Halbwort 512, gleiche Reihenfolge).
  Vortex und Twister sind im Rennen gespiegelt, bei Waldo fehlt unten eine Zeile. `tools.anzeigen.eigene` macht daraus 198 Bilder beim Spieler.
- Die Schriften der Menüs liegen in anderen Dateien (FE, CHARSEL, TRACKSEL, TOURNSEL, RESULTS, PRERACE), keine Kachel ist gleich. Sie werden nur vergrößert.
- F4 (`HdTextures` in `config.ini`) im echten Fenster geprüft. Achtung bei Xvfb: `xdotool key F4` schickt Alt+F4, `xdotool key 70` schickt F4.
- Rechenzeit auf der Burg: HD kostet 0,3 bis 0,6 ms je Bild, davon die neuen Bilder etwa 0,1 ms.
- Geheimoptionen: 0x80065DA0 = gefunden, **0x80065DA4 = eingeschaltet**, je ein Bit in der Reihenfolge der Liste (0 = alle Figuren, 1 = alle Strecken,
  2 = Infinite power-ups …). Das Spiel verlangt beide Bits, eines allein bewirkt nichts. `mmr.cheats` hat dafür die Schalter Unlock All Characters und
  Unlock All Tracks. Versteckt sind Dynamo, Roach, Toxin und Project-X.
- Speicherkarte: Gesichert wird der Spielerblock (`0x80065DBC`, 8 Spieler im Abstand 0x438; auf der Karte ab 0x200 des Blocks). Beim Laden holt FRONTEND
  (`0x8008C7F0`) daraus nur `0x80065DA8`–`0x80065DBB` (Optionen) zurück. Die beiden Freischaltwerte liegen davor und stehen **nicht** auf der Karte: Cheat aus
  und neu gestartet heißt wieder gesperrt. Im Code gelesen; ein Speichern mit Cheat haben wir nicht gespielt. Beim Start lädt das Spiel eine vorhandene Karte selbst.
- HD aus- und wieder einblenden: Auch bei ausgeblendetem HD wandern die Bilder jetzt zur Grafikkarte. Vorher mischten sich nach einem Streckenwechsel für kurze Zeit scharf und unscharf.
- Spielstand laden: Neben dem Spielstand liegt `….hdres` (Kennung „PHDS“, je Eintrag x, y, Breite, Höhe und Prüfsumme der gesehenen Kacheln). Jeder Eintrag wird beim
  Laden gegen den Bildspeicher geprüft. Ohne die Datei blieb nach einem Neustart des Programms alles unscharf. Ältere Spielstände haben sie nicht.
- Netplay mit Roach gegen Project-X auf einer sonst gesperrten Strecke: desync 0 bis Bild 7837; „GO!“, „POINT WIN!“ und „WINNER!“ scharf gesehen. Kein Rückspulen vorgekommen.

### Editor in fünf Sprachen (Teil 27, 2026-12-28)
- Der deutsche Text ist der Schlüssel, die Wörterbücher liegen in `tools/mmtrack/editor/sprachen/`. Seite (`sprache.js`) und Server (`sprache.py`)
  nehmen dieselben; die Seite nennt ihre Sprache bei jeder Anfrage. Ein neuer Text braucht `t("…")` oder `T("…")` und einen Eintrag je
  Sprache, `test_sprache.py` nennt, was fehlt.
- Pakete sind in allen fünf Sprachen bytegleich, auch zum Stand vor dem Umbau (eine Strecke mit der echten Disc gebaut).

### Beispielstrecken im Editor (Teil 27, 2026-12-28)
- `tools/mmtrack/beispiele/<Kennung>/`: ein normaler Streckenordner ohne Paket, dazu `beispiel.json` (Name, Platz in der Liste, ein Satz je Sprache). Vorschau ist
  `menue.png`, also das eigene Bild für die Streckenauswahl, nie ein Bild aus dem Spiel (darauf wären Originalfiguren).
- Öffnen legt eine Kopie im Streckenordner an, ein zweites Mal „… 2“ mit eigener Mod-ID. `test_beispiele.py` prüft jedes mitgelieferte Beispiel: alle Sprachen, nur eigene Bilder, keine fremden Dateien oder Pfade.

- 2026-12-30, zwei weitere (jetzt 14): „Dschungeltempel“ (mittel) und „Mondbasis“ (schwer), Vorlage SK8BOARD. Bilder aus vier 3×3-Tafeln einer Bild-KI (Nano Banana), nichts aus dem Spiel.
  Je Strecke drei Testrennen von rund 100 s, HD-Texturen an: fünf Figuren, zwei Runden (die langsamsten eine), niemand scheidet aus oder wird zurückgesetzt. Nur gemessen, das Urteil des Nutzers steht aus.
- Lücken im Boden: Wo das Spiel eine Zelle nicht zeichnet, helfen Bodenstücke, die viel tiefer liegen (bis z +1500 statt −1800), oder ein großes Bild davor (Tempel). Im „Dschungeltempel“ bleibt
  bei etwa 6,5 s am linken Bildrand kurz ein schmaler dunkler Strich.

### Eigene Strecken neben den Originalen (Teil 28, 2026-12-29)
- `mods/plugins/mmr_extra.c`, Kernpaket `mmr.extra` (versteckt), je Strecke ein Paket mit Merkmal `extra-circuit` und Plugin `mmr.extra.01` bis `.32` (Platz = Punkt im Raster).
  Es wird nichts ausgetauscht, nur umgelenkt: Nach X steht im Spiel die Nummer der Vorlage, alles Weitere hält sie für eine der 41.
- Umgelenkte Funktionen: `0x8002FD28` Name, `0x80046DCC` Dateisuche, `0x80052974` Text (Überschrift = Text `0x1B`), `0x80042520` Medaille; TRACKSEL `0x8008BCE8` Beginn,
  `0x8008BD10` Bild und Umriss, `0x8008C538` Ausgang, `0x8008E248` je Bild, `0x8008F6A8`.
- `0x80065A10`: Bits 0–5 Nummer, 6–8 Modus: **0 Zweikampf, 1 Teamzweikampf, 2 Herausforderung, 3 Zeitfahren** (FRONTEND `0x80084DC0`). `0x80065A18` Bits 9–14 eben gewonnene, 15–20 eben verlorene Strecke, 63 keine.
- `0x80065BB4` + 8 · Nummer: Rekord in 1/1000 s. `0x800660A0` + 1080 · Spieler + 8 · Nummer: Bestzeit eines Spielers mit Namen; EXE `0x80043858` trägt sie in den Rekord ein.
  `0x80065CFC` + 2 · Nummer: Bit 0 offen, 2 gewonnen, 3 verloren, oberes Byte Sieger. **RESULTS.BIN** (Modul 4, liegt ab `0x800C1B60`) schreibt alle drei nach dem Rennen; ohne
  Umlenkung stand die Zeit der eigenen Strecke beim Original.
- Weitere Zugriffe: Tabelle `0x8006581C` (41 × 12 Bytes: Name, Datei, Flags); `0x8002FCA0` Nummer, `0x8002FDD0` Datei, `0x8002FE54` Eigenschaften, `0x8002FC28` Spiegelung;
  Welten TRACKSEL `0x80090810` (14 Bytes je Welt); `0x8008C780` rückt Nummern ab 37 auf 32; 41 heißt „nichts gewählt“. Eine echte Nummer 42 scheitert an vielen festen 41.
- Im Hauptmenü und in der Figurenwahl (Module 1 und 5) antwortet `own()` nie: Die Wahl überlebt „Spiel beenden“, die Nummer meint dort aber das Original.
- BONUS1–4 gehen nur als Ersatz: keine `.TT` auf der Disc, ohne die das Zeitfahren in ein `break` läuft (`0x8002C090`, nur im Code gesehen), und die Fahrlinie hat 2 Punkte.
- Die Streckenliste eines Turniers (`0x80087AEC`) fragt Namen mit a1 = 0, das Raster mit 1. Auf Seite 2 bekommt nur a1 ≠ 0 eigene Namen. Im Spiel war das Turnier von Seite 2 aus im Zeitfahren nicht zu erreichen.
- Module (`0x80068A5C`): 1 Hauptmenü, 2 Rennen, 4 Ergebnis, 5 Figurenwahl, 6 Streckenwahl.

### Startmenü und Menü im Spiel (Teil 27, 2026-12-29)
- Code in `menu/`: `mm_core` Bedienung, `mm_text` fünf Sprachen, `mm_pages` Seiten (für beide Menüs dieselben), `mm_draw` Aussehen, `mm_common` Eingabe und Bild,
  `mm_figure` Figuren, `mm_start` vor dem Start, `mm_game` im Spiel. `recomp-ui` und `psxrecomp` sind unverändert: `CMakeLists.txt` benennt nur zwei Aufrufe
  in `recomp-ui` um (`launcher_backend_run`, `launcher_platform_present`). `MMR_ALTES_MENUE=1` schaltet auf das alte Menü zurück.
- Das alte Menü bleibt für Netzwerkspiel, Tastenbelegung, übrige Einstellungen und die Ersteinrichtung. Eine alte Seite gilt als verlassen, sobald sie zu ihrer Startseite geht.
- `menu.ini` neben dem Programm merkt sich Sprache und Lautstärke. Die Lautstärke speichert das Framework selbst nirgends.
- Wo was gespeichert wird: Vollbild, VSync, Tongerät, Spieler, Speicherkarten in `settings.toml`; Schärfe, HD, Röhrenbild, Bildformat, Klang, Intro, Zurückspulen, Cheats und
  Strecken in `mods/state.toml` (gleiche Schnittstelle wie das alte Menü). Ohne Änderung bleibt `settings.toml` bytegleich.
- Im Spiel wirken sofort: Vollbild, VSync, Lautstärke und Optionen, die das Framework live übernimmt. Alles andere trägt den Hinweis „Gilt ab dem nächsten Start“.
- Gehaltene Tasten: Nach dem Schließen meldet das Menü dem Framework noch „offen“ (ohne Pause und Bild), bis alles losgelassen ist, was beim Schließen gedrückt war.
- „Neu starten“ setzt `PSX_NO_LAUNCHER=1` für den neuen Prozess, sonst käme das Startmenü.
- Figuren: `MANIACS/DATA/CHARSEL.MNG` von der Disc des Spielers, alle zwölf bildpunktgleich zu `tools/anzeigen/eigene.py`. Die vier geheimen erscheinen nur mit dem
  Cheat „alle Figuren“ (die Speicherkarte kennt die Freischaltung nicht). Nichts davon liegt im Repo.
- Die Menüdateien übersetzen auch mit MinGW; einen ganzen Windows-Bau gab es dazu noch nicht (`build-ci-win` ist unbrauchbar, seine SDL-Quelle lag in `/tmp`).

### Android-App (Teil 30, 2026-12-29)
- Dasselbe Projekt baut PC und Android (`if(ANDROID)` in `CMakeLists.txt` und `psxrecomp`). Hülle in `android/`, Bau, Kopieren und Installieren in `tools/android_app.py`,
  Seite „Android-App“ unter Einstellungen in `menu/mm_android*`. Ohne Netzwerkspiel, Tasten auf dem Bildschirm und VR.
- Fenster schließen während der Arbeit an der App fragt nach wie „Beenden“ (`Menu::may_close`). Welche Disc-Spur eine Datei ist, erkennt die App am Inhalt, auch ohne Größenangabe (Cloud).
- Eine im Startmenü gewählte Disc wird auch beim Beenden ohne Spielen gemerkt: `psx_launcher_disc_chosen()` in `psxrecomp`, `recomp-ui` unverändert.
- Zwei Arten, Zeile „Disc“ auf der Seite (`menu.ini`: `android_disc`): „in der App“ (387 MB) oder „getrennt“ (60 MB). Getrennt fragt die App beim ersten Start nach den `.bin`-Dateien
  (`disc.txt` in der App nennt Größe, SHA-256 und Namen, geprüfte stehen in `.disc`). Wechsel und neue Fassungen fragen nicht noch einmal, solange es dieselbe Disc ist.
- Die App enthält Spielcode, Strecken und Mods, je nach Art auch die Disc. Beide Arten nie weitergeben. Sie bleibt beim Programm in `android/`, der Schlüssel in `~/.local/share/micromaniacs-recomp/`. Mit einem
  anderen Schlüssel nimmt das Gerät keine neue Fassung an, und ein Löschen dort nimmt die Spielstände mit.
- Platz auf der Disc: Musik etwa 268 MB, Videos 165 MB, zweite Spur 34 MB fast nur Stille. Die App hat die Spuren als `.gz` (546 auf 304 MB); ausgepackt sind sie wieder bytegleich.
- Gemessen (Ryzen, 5 bis 6 Compiler): erster Bau für `arm64-v8a` 1:18 min, höchstens 1,8 GB je Prozess, 0,7 GB Zwischenstand; danach 15 bis 25 s.
- Ohne `GL_EXT_blend_func_extended` (Emulator, manche Grafikchips) zeichnet das Framework halbdurchsichtige Texturen einzeln in zwei Zügen. `gl_batch_policy_lle` passt
  dafür nicht: Es benutzt den Weg mit zwei Quellen selbst.
- Unterbricht Android das Auspacken, geht es beim nächsten Start weiter (`.part`, `.ready`). Alle 32 MB wird geschrieben, sonst beendet Android die App wegen Speichermangels.

### HD-Vorschau im Menü (2026-12-29)
- Seite Bild: dieselbe Stelle links im Original, rechts in HD, die gewählte Seite ist umrandet (`menu/mm_preview.cpp`, gezeichnet in `mm_draw.cpp`). Die Figur kommt von der Disc des Spielers und wird mit
  `hd_texture_enlarge()` des Spiels vergrößert, die Mauer ist unser eigenes Bild (`tools/menue_belag.py` schreibt `mm_preview_floor.inc`).
- Im Spiel bleibt die Figur aus dem Startmenü. Ohne Startmenü (Android-App, „Neu starten“) zeigt die Vorschau nur die Mauer: Dort kennt das Menü die Disc nicht.

### Startseite der App und Streckenpakete am Gerät (2026-12-29)
- Seite in Java (`StartActivity`, Aussehen in `MenuLook`, Maße wie `menu/mm_draw.cpp`: wer dort etwas ändert, ändert es auch hier). Schrift, Figur und Strecken
  kommen über `Tracks` aus `libmain.so` (`menu/mm_app_jni.cpp`, `mm_app_tracks.cpp`); geprüft und geschaltet wird mit dem `ModPackageManager` des Spiels.
- Angenommen werden `.psxmod` und eine `.zip` mit mehreren davon. Ein belegter Platz auf der zweiten Seite wird durch einen freien ersetzt, wie in `job.py`.
- **Ordner `hd/` im Paket** (neu, nur die App kennt ihn): die HD-Bilder der Strecke. Bei eingeschalteter Strecke liegen sie in `mods/texture-packs/SLES-01921/replacements/strecken`,
  jeder Name nur einmal, sonst zeigt das Spiel keines von beiden. Das Hauptmenü am PC übergeht `hd/`.
- Am Gerät hinzugefügte Pakete stehen in `mods/own.txt`. Eine neue App lässt sie in Ruhe; ihre Schalter kommen über `mods/state.old` in die neue Auswahl.
- Die Gruppe „Circuits“ enthält auch 8 MB RAM, Skip Intro und die zweite Seite selbst: Eine Strecke erkennt man am Merkmal `extra-circuit` oder `circuit-…`.
- Elf eigene Strecken gepackt: 36 MB, 756 HD-Bilder, im Spiel 297 MB entpackt, App 493 MB (Emulator). Pakete enthalten Daten der Disc, nie weitergeben.
- Vor dem Übernehmen fragt die App `resolve()`, ob das Spiel damit noch startet. Ersetzt wird über `mods/.replaced`; `merge()` räumt bei jedem Start auf, was eine
  mittendrin beendete App hinterlässt. Fehlt eine gewählte Version, startet das Spiel gar nicht: Dann gilt die neueste vorhandene.
- Im Emulator kommen Tasten von `input gamepad` auf der Startseite an, aber nicht im Spiel; dort `input keyevent` nehmen.

### Original und Enhanced (2026-12-30)
- Ein Schalter statt vieler: `menu/mm_look.cpp` nimmt in „Original“ alles Verschönernde im laufenden Spiel weg und legt es beim
  Zurückschalten wieder hin. Die eigenen Einstellungen in `mods/state.toml` ändern sich dabei nie, deshalb gibt es kein „Eigene“ als dritten
  Wert. Gemerkt in `menu.ini` (`look = original|enhanced`). Taste F3, Gamepad Select + rechter Stick, Zeile „Modus“ unter Bild.
- Kein Eingriff ins Framework: Schärfe, Filter, Punktmuster, Kantenglättung über `psx_mod_set_option_live`, HD-Texturen, ruhige Kanten und
  Klang über ihre Schalter, die Bildbreite über `psx_debug_display_aspect` (auch in Bauten ohne Debug-Werkzeuge vorhanden). Online bleibt die
  Bildbreite die des Hosts.
- Allererster Start (kein `look` in `menu.ini`, nichts am Bild eingestellt): die Werte aus `kBest` in `menu/mm_pages.cpp`. Wer schon etwas
  eingestellt hat, behält es und findet „Beste Einstellungen nehmen“. Auf Android gilt beides nicht.
- **PGXP `perspective` reißt Löcher in den Boden** (große schwarze Dreiecke am Bildrand, Kitchen/Domestic, Greenhouse, Skateboard; auch ohne
  `geometry`). `geometry` allein war auf vier Strecken in Fahrt ohne Löcher. Darum nur `geometry` ab Werk. Ursache der Löcher nicht untersucht.
- Punktmuster ganz aus zeigt Farbstufen am Boden, `fine` (kleinere Punkte) nicht.

## Offene Fragen / unsichere Annahmen
- **Was kostet welche Einstellung (2026-12-30):** Mondbasis, Rennen angehalten (immer dieselbe Szene), Fenster 1024×768, RX 9070 XT bei rund 1450 MHz, Zeit der Grafikkarte je Bild (Budget 20 ms):

  | Schärfe | 1x | 2x | 3x | 4x | 6x | 8x | 12x | 16x |
  |---|---|---|---|---|---|---|---|---|
  | ms je Bild | 0,07 | 0,08 | 0,10 | 0,12 | 0,23 | 0,37 | 0,67 | 1,24 |
  | Grafikspeicher MB | 55 | 74 | 101 | 135 | 225 | 352 | 715 | 1222 |

  Dazu bei 4x: Breitbild +0,11, HD-Texturen +0,02 (und rund 50 MB), Kein Zappeln 0, Texturen bilinear +0,06, xBR +0,16, FXAA +0,01, FXAA HQ +0,02, Leuchten +0,10, Röhrenbild unter +0,01.
  „Enhanced“ zusammen 0,27, alles mit 8x und Leuchten 1,12. Flüssigere Bewegung: 0,4 ms je errechnetem Bild, bei 144 Hz rund 48 ms je Sekunde, mehr als 8x (18 ms je Sekunde).
  - Stufen im Menü (`kLoad` in `menu/mm_pages.cpp`): bis 0,12 ms mehr „wenig“, bis 0,3 „mittel“, darüber „hoch“. **Annahme, nicht gemessen:** Auf schwachen Grafikkarten bleibt die Reihenfolge gleich.
  - FSR 1 hat hier nichts gerechnet (das Bild ist bei 4x schon größer als das Fenster). Effekte auf dem fertigen Bild (FXAA, Leuchten, Röhrenbild) wachsen mit der Größe des Fensters, in 4K rund das Zehnfache.
  - Ruhigere Texturen (Mipmaps, `texture_lod`) ändern mit HD-Texturen keinen Bildpunkt, deshalb kein Schalter. Leuchten: helle Strecken deutlich (Stärke 50: ein Viertel der Bildpunkte), dunkle kaum. Vorgabe bleibt aus.
- **Weiche Schatten (Ambient Occlusion, 2026-12-31):** Paket `mmr.occlusion` (Effektdateien neben dem Manifest), Plugin `mods/plugins/mmr_occlusion.c`. Nur Bild, `host_only`, schreibt nie in den Spielspeicher.
  - Streifen auf flachem Boden (bis 0.2.8): Die Tiefe kommt auf Fenstergröße gestreckt an, bei feinerem Fenster als Bild entstehen Stufen. Der Effekt braucht deshalb die echte Punktzahl des Bildes (`u_grid`, vom Plugin): 512 × 255 Punkte mal Auflösung, nicht 240 Zeilen; Breitbild gerundet wie `psx_gl_native_wide_width`.
  - Messwerte der Readme: Grafikzeit aus `/proc/<pid>/fdinfo`, Spiel versteckt in `gamescope --backend headless` mit echter Fenstergröße (SDL „offscreen“ ist auf 1024×768 begrenzt).
  - Rechnet aus der Tiefe, die der PGXP-Tiefenpuffer liefert (Plugin schaltet ihn mit ein, Nahgrenze 0). Ohne „Ruhige Kanten“ gibt es keine Tiefe und keine Schatten. Nur OpenGL.
  - Teil von „Enhanced“, F3 schaltet sie mit aus. Einen eigenen Effekt des Spielers (`shader` in Post Processing) lässt das Plugin in Ruhe.
  - Kosten: 0,84 statt 0,35 ms je 1/50 s (kleines Fenster, 1477 MHz), wächst mit dem Fenster; im Menü „hoch“.
  - Mit HD-Texturen fehlten Stücke der Tiefe: Der Tiefendurchgang nahm für den ganzen Auftrag die zuletzt gebundene Textur. Behoben im Framework (`depth_restore_ex`), Test in `test_gl_hd_texture_pack.c`.
  - Die Stärke ist die größte Dunkelheit (0,25 / 0,45 / 0,65), nicht ein Faktor: Mit Faktor wurden die Wandfüße auf hellen Strecken (Mice N Easy) schwarz.
  - Grenze: Halbdurchsichtige Kästen zählen in der Maske als 3D, Schatten der Figuren schimmern dort durch. Sehr helle Stellen bleiben hell, damit weiße Schrift nicht grau wird.
- **Schleier im Rennergebnis (2026-12-31):** `0x80099614` legt das vorige Bild als 8 halbdurchsichtige Kacheln (nur 4:3, 15 Bit) darüber; am Rand sah man es. Das Breitbild-Plugin nimmt sie heraus,
  außer mit der Geheimoption „Motion blur“ (dann bis zum Rand fortgesetzt, eine leichte Kante bleibt). Hängt nur am Plan, nicht am Fenster, damit der Speicher im Netz gleich ist. Im Netz bis ins Ergebnis geprüft: `desync` 0.
- **Erster Start (2026-12-30):** Die Seite baut `Pages::setup`, die Arbeit macht weiter das Modell von `recomp-ui` (`StartHost::setup`, `work_on_setup`). Mehrere Discs und ein eigenes BIOS, das erst eingebaut
  werden muss, zeigt weiter die alte Seite („Alle Möglichkeiten“). Nicht geprüft: Laden des Werkzeugs aus dem Netz, echtes Windows.
- **Halfpipe (Teil 33, 2026-12-30), gebaut:** `belag` in track.json kennt neben `boden` und `wand` auch `form` (`halfpipe:Winkel:Höhe` oder `strecke`), Rechnung in `tools/mmtrack/halfpipe.py`.
  - Der flache Boden bleibt als Körper darunter (Rundenzählung, Fahrlinie), je Seite liegen drei Flächen als feste Körper darauf. Gezeichnet wird nur der Querschnitt; eine flache Straße
    darunter kam im Vorversuch zackig durch. Nachbarstücke müssen gleich viele Kacheln haben, sonst klaffen dünne Risse. Der Rand hinter der Schräge braucht eine frühere Zeichenstufe (`LIP_LAYER`) als die Mauer.
  - Gefahren, je ein Rennen mit fünf Figuren auf der Skateboard-Vorlage: Gerade; fast die ganze Runde samt Kurven; ganze Runde über einen Berg ohne Wände; Skatepark mit Bildern und Deko; dazu eine Laufstrecke.
    Niemand ausgeschieden. Netzspiel zu zweit 3708 Takte: `desync` 0. Zeitfahren mit Geist läuft.
  - Hindernisse stehen auch auf den Schrägen: Seiten und Boden zählen als ein Stockwerk (`stand._linked`), sonst hielt der Bau die Schräge für eine Brücke.
  - Nicht geprüft: Jetski-Vorlage, mehr als zwei im Netz, Gefühl beim Fahren von Hand, Sprung über den Rand ohne Wand.
  - Geschlossene Röhre: nicht gebaut. Die Kamera schaut schräg von oben, man sähe die Figur nicht.
- **Jetski (Teil 32), nicht geprüft:** Möbel in eigenen Räumen auf dieser Vorlage, mehr als zwei Teilnehmer im Netz, Klang mit dem Ohr, offener See statt Kanal (eigener Schritt).
- **Mehr Bilder je Sekunde (Smooth motion, 2026-12-29):** Am PC im jetzigen Stand nachgemessen, versteckt, Schirm mit 144 Hz simuliert, Tortenschlacht, 6 s: 25 echte und 119 errechnete Bilder/s,
  Spieltempo unverändert, kein Aussetzen (`trips` 0), rund 0,4 ms je errechnetem Bild. Schalter „Flüssigere Bewegung“ (Einstellungen, Bild) vor dem Start und im Spiel, Vorgabe aus;
  er setzt `render_thread` und `frame_generation`. Lief das Spiel ohne `render_thread` an, gilt er ab dem nächsten Start. Auf Android nie ausprobiert; der Zeichenfaden, den es braucht, läuft dort. Das Tablet bietet 30 bis 144 Hz. Kosten dort unbekannt.
- **Android, Videos am Anfang (Flackern):** Ursache gefunden und behoben (psxrecomp `a4fb5236`), auf dem Tablet vom Nutzer für gut befunden (2026-12-29, kurz angesehen). Aufnahme vom Xiaomi Pad 6 (30 s): im Film war etwa jedes
  zweite Bild das von drei Bildern vorher. `hr_end()` lässt unter OpenGL ES die interne Fläche gebunden (`d6d466ad`), `gl_renderer_present()` (24-Bit-Film), `…_present_blank()` und
  `…_present_hold_last()` banden den Bildschirm nicht neu: Das Bild landete in der internen Fläche, gezeigt wurde ein alter Puffer. Im Emulator fiel es nicht auf, vermutlich weil der alte
  Puffer dort das vorige Bild ist. Test: `test_gl_fmv_chroma.c` (vorher 3 Fehler, jetzt 0 von 22).
- **Android, Tonaussetzer:** Gemessen auf dem Xiaomi Pad 6 (2026-12-29, vor der Änderung): Der Hauptfaden lastet einen Kern zu 93–99 % aus. Bildabstand im Mittel 41,8 ms auf Mice N Easy,
  eigene HD-Strecke meist 20–25 Bilder/s, 40 ms wären richtig. Drossel wegen Hitze keine. Der Ton bekommt zu wenig Nachschub. Post-Processing aus half nicht. Jetzt zeichnet in der App ein
  zweiter Faden (`PSX_RENDER_THREAD=1` in `GameActivity`); im Emulator 38 % und 32 % statt eines Fadens, Menü, Rennen und Menü im Spiel ok. **Auf dem Tablet nachgemessen**
  (2026-12-29, 16:45 bis 16:48, je 30 s mit gedrücktem Gas): Mice N Easy 40,00 ms je Bild, Fäden 72 % und 45 %; Tortenschlacht (HD) 40,04 ms, 75 % und 67 %; beide 0 neue Tonlücken laut
  `dumpsys media.audio_flinger`, 5 s Ton dauern 5,0 s. Nur in den ersten rund 20 s nach dem Laden von Tortenschlacht liefen 5 s Ton noch 5,1 bis 5,3 s lang, ohne gemeldete Lücke.
  Auflösung bleibt (Wunsch des Nutzers). Weitere Ideen, derzeit nicht nötig: Leistungshinweise an Android (ADPF), Hochrechnen auf dem Grafikchip. Der Grafikchip selbst ist noch nicht gemessen.
- **Warten auf das nächste Bild überspringen (2026-12-29):** Im Rennen verbringt das Spiel gut 60 % seiner Takte in der Schleife bei 0x80048180
  (`VSync(-1)` abfragen, bis 0x80068AA4 erreicht ist; nicht in `v_wait`, wie zuerst vermutet). Auf dem Tablet war der Spiel-Thread damit zu rund 80 % ausgelastet.
  `idle_skip` nahm die Schleife nicht an, weil jeder Durchlauf Geräte liest und auf den Stapel schreibt. Neu im Framework: `idle_skip_poll_sites` und
  `idle_skip_audited_only` (docs/config_schema.md), nur für geprüfte Stellen; die Prüfung steht in game.toml. Übersprungen werden nur exakt gleiche
  Durchläufe, nie über ein Geräteereignis oder einen Schritt des Zeilenzählers. Im Netplay aus.
  PC, Rennen: Spiel-Thread 39 % → 18 % eines Kerns. Vergleich mit `frame_fingerprint` (braucht `PSX_DEBUG_TOOLS=ON`, eigener Bau `build/fingerabdruck`):
  500 Bilder und viermal 220 Bilder Mice N Easy, alles gleich bis auf `sp`/`sc` (der Stapel liegt im Zwischenspeicher, die ausgelassenen Durchläufe schreiben dort nicht).
  Offene Frage: Nach dem Laden desselben Stands weichen einzelne Läufe ab Bild 1 um immer denselben Betrag ab (`wc` −672, `mc` +122), auch ohne `idle_skip`
  (1 von 5 Läufen ohne). Ursache nicht gesucht.
- **Mehrere Strecken in einer `.psxmod` (2026-12-29):** `job.collect`: ein Paket, je Strecke ein Feature `extra-circuit-<Kennung>` mit eigenem Platz und `assets/<Kennung>/`. Die App
  (`mm_app_tracks.cpp`) zeigt und schaltet jede einzeln und löscht nur das ganze Paket. **Apps von vor diesem Stand lehnen solche Pakete ab**, das Spiel am PC nicht. Geprüft mit allen elf Strecken
  (36 MB): Entpacker der App nimmt es, im Spiel starten Geisterbahn und Skatepark daraus. Offen: am Tablet und über das Hauptmenü am PC hinzufügen.
- **Strecken-Editor: „Als Datei“ (2026-12-29):** In jedem Modus legt der Editor die gebaute Strecke als `paket/<Name>.psxmod` ab (`job.bundle`), mit `hd/` für die App. Gleicher Aufbau wie die
  Pakete, die am Tablet laufen (77 Dateien verglichen, nur die Platznummer ist neu vergeben). Die Datei enthält Daten der Disc, nur für eigene Geräte; das sagt auch die Meldung.
  Am PC vergibt das Hauptmenü keinen Platz: Zwei Dateien, die auf demselben Platz stehen, vertragen sich dort nicht. Offen: Datei aus dem Editor wirklich am Tablet hinzufügen.
  Das Paket mit mehreren Strecken ohne Spieldaten (Teil 29) bleibt davon unberührt.
- **Strecken-Editor: Modi Einfach, Normal, Experte (2026-12-29):** Der Modus blendet nur Felder aus, er ändert nie die Strecke. Gespeichert als `modus` in den Editor-Einstellungen
  (`server.py`: `do_modus`, `_mode`). Erstes Einrichten: Einfach; schon eingerichtet ohne gültigen Wert: Experte. `editor/modus.js`: `sieht(modus, ab)`, `verborgen()` für den
  Hinweis unten im Panel, `mitModus()` für Meldungen. Neue Meldungen, die eine verborgene Einstellung nennen, dort in `MELDUNGEN` eintragen, neue Felder in `verborgen()`.
  Einfach hat einen Boden und eine Wand; wechseln sich zwei ab, steht das dabei, und die Wahl ersetzt beide (ein Schritt). Griffe für Kurve, Drehung und Größe erst ab Normal.
  Offen: Urteil des Nutzers zur Aufteilung; Windows und ein echter Spielstart aus Einfach.
- **Akten in der Story: Schrift, die Farbe abzieht (2026-12-29):** Am Tablet hakte der Ton nach der ersten Korrektur weiter, aber erst ab der Akte von V4. Grund: Diese
  Schrift benutzt Mischart 2, und die malte der Renderer immer einzeln (583 Aufträge je Bild, die Seiten davor 3). Jetzt dürfen sich solche Dreiecke einen Auftrag
  teilen, solange sie sich nicht überdecken (`tb_overlaps`, exakt auf ganzen Bildpunkten; `apart` in `gl_batch_policy.h`). 6 bis 12 Aufträge je Bild.
  Der HD-Test läuft jetzt auch mit der HLE-Stufe (`--batch-hle`), vorher deckte er die halbdurchsichtigen Stapel gar nicht ab.
  Tablet (App von 19:05): Ton in den Akten sauber, Urteil des Nutzers; dort nicht gemessen. Der Vergleich auf dem PC taugte nicht (fremde Last daneben).
  Skatepark, 3 Runden, HD-Texturen an, Schärfe 3x: durchgehend 25 Bilder je Sekunde bis ins Rennergebnis (so schnell läuft das Rennen im Original), Spiel-Thread 45–55 %,
  zweiter Thread meist 35–60 % eines Kerns, eine Pause von 0,2 s vor der ersten Runde, sonst drei Bilder unter 0,08 s zu spät. 50 Bilder je Sekunde zeigen dort nur Menüs.
  Lehre: beim ersten Mal nur bis zur ersten Textseite gemessen; `build/skate/seiten.py` misst jede Seite.
- **Automatisches Speichern, „Weiterspielen“ (2026-12-29):** Eigener Platz `SAVESTATE_AUTO_SLOT` (Datei `…_auto.pst`), geschrieben beim Öffnen des Menüs, beim Schließen
  des Fensters und in der App in `onPause()`. Nur ein laufendes Spiel erreicht eine Stelle, an der gespeichert werden kann, deshalb wartet die Pause darauf (höchstens 400 ms).
  `autosave.txt` neben dem Programm nennt Datei und Baukennung; daran sieht das Startmenü, ob der Stand noch passt. Laden über `PSX_LOAD_SLOT=auto`. Im Rennen geht es angehalten im Menü weiter.
  Fallen: `MODULE` ist im Intro zeitweise 0 und 0xA, taugt dort also nicht als Zeichen; „Intro überspringen“ drückte nach dem Laden weiter Start und hört jetzt auf, sobald ein Stand
  geladen ist. `SDL_getenv` (SDL3) sieht nicht, was später mit `setenv` gesetzt wird. Alte Testspiele am selben Port verfälschen jede Messung: `build/skate/auto.sh` beendet sie.
- **Memoiren (Story) auf dem Tablet zu langsam, Ton hakt (2026-12-29):** Gemessen 14 statt 25 Bilder je Sekunde, Zeichenfaden 90 %. Mit HD-Texturen hat jeder Buchstabe ein eigenes
  Bild, und jeder Bildwechsel beendete den Zeichenauftrag: am PC 654 Aufträge je Bild, ohne HD 6. Jetzt wechselt das Bild innerhalb des Auftrags (`HdRun` in `gpu_gl_renderer.c`): 6 mit HD.
  Verworfen: acht Bilder auf einmal binden und im Shader wählen; der Software-Zeichner fiel damit auf 4,6 Bilder je Sekunde. Auf dem Tablet noch nicht nachgemessen.
- **Tablet nach der Korrektur des Bilderspeichers (2026-12-29, 18:1x):** Während der Nutzer fuhr, 25 Bilder je Sekunde über 17 s, keines zu spät, Zeichenfaden 15 bis 36 % (vorher 96 %).
  Urteil des Nutzers: flüssig; der Rekord in der Auswahl stimmt auch dort. Offen: ein kleiner Ruckler „ganz am Ende“ (Schärfe hatte der Nutzer gerade verstellt), Ursache unbekannt.
- **Android-App (Teil 30):** Nur im Emulator (`x86_64`, Android 16) gespielt, die Fassung für echte Geräte nur gebaut und kopiert. Offen auf dem Tablet: Tempo, Wärme, Ton,
  echtes Gamepad (auch erst nach dem Start verbunden), ob es die Installation über Kabel sperrt.
- **Startmenü Teil 27:** Mit einem echten Gamepad, unter Windows und auf macOS nicht ausprobiert.
- **Strecken-Editor Teil 27:** Die Übersetzungen hat kein Muttersprachler gelesen.
- **Sammlung im Editor (Teil 28, 2026-12-29):** `tools/mmtrack/texturen`, 217 Bilder als WebP (512 Punkte, zusammen 6,7 MB) mit `texturen.json` (Art, Namen in fünf Sprachen).
  125 davon mit einem Bildgenerator erzeugt, 92 aus den eigenen Strecken; nichts vom Spiel. Fotoflächen sind entlang der besten Überlappung nahtlos gemacht.
  Die Seite wandelt ein gewähltes Bild in PNG um und legt es wie ein eigenes ab, mit `seite` 128 (Dinge und Pflanzen 64). Mit HD-Texturen im Spiel noch nicht gefahren.
- **Eigene Strecken auf der zweiten Seite (Teil 28):**
  - Rekord und schnellste Runde (Geist) jeder eigenen Strecke liegen seit 2026-12-29 in `mmr_<Prüfwert>.best` neben den Speicherkarten (`mods/plugins/mmr_best.h`, `mmr_extra.c`).
    Der Name hängt am Inhalt der Strecke: Eine geänderte Strecke fängt neu an. Der Geist kommt nur im freien Zeitfahren zurück, die TT Challenge behält ihren eigenen.
    Eine langsamere Runde ersetzt ihn nicht (im Original ersetzt ihn die erste Runde jedes Rennens immer). Im Netplay aus, dort nicht eigens nachgespielt.
  - Der Zeilenumbruch des Spiels bleibt hängen, wenn in einem Text ein Leerzeichen vor dem `\n` in derselben Zeile steht; Ursache nicht gefunden (Verdacht: BIOS `A0:22h` in OpenBIOS).
    Umgangen: Das Plugin schreibt dort `_`, die Schrift zeichnet es als Lücke.
  - `wtrace_arm`/`wtrace_dump` zeichnen in diesem Bau nichts auf; statt dessen gepollt und disassembliert.
  - Ungeprüft: Teamzweikampf (Modus 1 aus dem Code gelesen), Medaille eines Spielers mit Namen, Speicherkarte mit echtem Sichern.
- Teil 26: „HURRY UP!“, „PLAY OFF!“ und die Mannschaftsfarben sind gezeichnet, im Spiel aber noch nicht gesehen. Energieanzeige, graue Scheibe
  und Fähigkeitssymbole werden weiter nur vergrößert.
- Freischalt-Cheats über die Lobby (Schalter des Hosts gelten für alle): ungeprüft, die Direktverbindung nimmt den Plan jedes Rechners.
- **Strecken-Editor Teil 25:** Die 28 neuen Muster sind bis auf Rennstrecke und Landstraße nur auf Musterblättern angesehen. Dünne Linien (Neon, Platine, Tastatur) könnten im Spiel flimmern.
- Byte +0x17 einer Bodenfläche kopiert das Spiel in das Feld +0x6F der Figur. Wozu, ist offen; wir übernehmen den Wert der Vorlage.
<!-- Alles, was noch nicht geklärt ist. Erledigtes nach "Erkenntnisse"
     oder "Entscheidungen" verschieben. -->
- **Strecken-Editor Teil 18:** Unter Windows nicht ausprobiert (Browser, Testordner ohne Verweise: Dort wird alles kopiert,
  auch der große `cache`).
- **Strecken-Editor Teil 24, klein:** Ohne Disc geöffnet und die Disc kommt währenddessen zurück: Ein Hindernis auf „oben“ wechselt nach zweimal Speichern still nach unten. „Weichen aus“ ohne Hindernis ausgeschaltet wird nicht gemerkt.
- **Strecken-Editor Teil 24:** Auf schmalen Balken stürzen oder hängen Computerfahrer an Hindernissen vereinzelt, obwohl kein Hinweis kommt. JETSKI-Raum (Chunk 10, 2 × 2 Knoten) wiederholt das Spiel vermutlich endlos, die Vorschau nicht. Umbau mit 8 MB nicht gefahren.
- **Strecken-Editor Teil 22:** Netplay mit mehr als zwei Teilnehmern und über echtes Netz nicht gefahren; ebenso keine Brücke auf der längsten Strecke (152 200). Eine 25° spitze Kreuzung nur gerechnet, gefahren mit 30°.
- **Strecken-Editor Teil 21:** Hindernisse mit Texturen aus dem Spiel und auf Texturböden sind nicht auf Kerben am Fuß geprüft. Netplay mit so einer Strecke nicht gefahren.
  Das 8-MB-Paket der langen Strecke mit 30 Hindernissen ist gebaut, nicht gefahren.
- **Strecken-Editor Teil 20:** Vorschau nur in Chromium ohne Grafikkarte geprüft, nicht in Firefox, nicht unter Windows.
- **Strecken-Editor Teil 19:** Netplay mit einem Paket, das Namen und Bild trägt, nicht gefahren (geändert sind nur Menütext, Bild und Umriss,
  das Paket ist wie bisher bei allen gleich). Umgebaute Originalstrecke mit `menue` nur gebaut, nicht im Spiel angesehen.
- **Vor dem nächsten Release-Kit:** `build-release/overlay_toolchain/python/lib/tk8.6/ttk/combobox.tcl` und `entry.tcl` sind seit dem
  Dateisystemschaden nicht lesbar (Eingabe-/Ausgabefehler) und müssen ersetzt werden.
- Strecken-Editor Teil 17 (ganz neue Strecken):
  - **Langsamer Rivale:** In drei Rennen (`gross` zweimal, RATMAZE1) fuhr je einer deutlich langsamer, auf `gross` im ersten mit 958 statt 1365 bis 1850, im zweiten mit 446 bis 958. Er hing nirgends fest und lief im ersten ab 49 s zeitweise 1600. Ursache unbekannt, nicht untersucht.
  - **Angehaltene Rivalen** (auch Teil 22, unabhängig von Kreuzungen; die Stelle im Code, die `fl` setzt, ist nicht gesucht): Dreimal (RATMAZE1, `rand`) blieb einer aus voller Fahrt 1,1 s stehen und stand danach 1 bis 2 Punkte weiter hinten. Vermutlich ein Extra (Laserfalle), nicht belegt.
  - **Nicht geprüft im Spiel:** eine aus der Blender-Oberfläche exportierte Strecke; mehr als 5 Figuren, Teams, mehr als 2 Netplay-Teilnehmer, echtes Netz; echtes Zurückspulen im Rollback (keine Fehlvorhersage im Lauf);
    eine Strecke, die 8 MB braucht; Rivalen, deren Fahrlinie über eine Brücke führt; eine Brücke quer über die Straße; Zellen von 256; Steigungen über 30°; das Sichern eines Rekords auf der Karte; Klang.
  - **Kameraflug:** nur auf `gross` und nur als Bildfolge im Abstand von etwa 1 s angesehen. Kleine Ruckler wären nicht aufgefallen.
  - **Kleine Bildfehler, bleiben vorerst:** blaues Straßendreieck über dem Brückenfuß, Haarlinien am Wandfuß, Bodenkacheln am Hang um eine Farbstufe daneben (vermutlich Rundung auf 15 Bit), Straße
    verdeckt aus der Ferne den unteren Rand eines Hindernisses.
  - **Hintergrund:** Die Fläche ist kleiner als eine große Strecke, dahinter ist das Bild schwarz. Mehrfach legen?
  - `.TT`: Bedeutung von +4 und der vier Bits vor Bit 79 unbekannt. Chunk 6: Bits 8 bis 14 der Art unbekannt.
- Strecken-Editor Teil 16 (Hindernisse, Start, Stockwerke):
  - **Naht:** Die Lücke zwischen zwei Plattenstücken bleibt; eine Behebung änderte die Bytes jeder Brücke. Wie oft trifft ein Sprung sie im echten Spiel?
  - **Ausreißer RAMPSTEP:** Eine Fahrt kam 15 neben der Seitenkante am Hindernis vorbei (S7 O9). 40 von 40 Nachfahrten und 24 von 24 mit schiebendem Rivalen halten. Vermutung (geschoben) nicht belegt.
  - **Ausreißer im Vorversuch:** eine von 75 Fahrten über zwei Böden brauchte 124 statt etwa 25 Proben, endete aber richtig. Ungeklärt.
  - **40 Böden im Abstand 2**, aufsteigend gebaut, tragen nicht richtig (3 von 5 hängen in der Luft, 2 von 5 sinken), absteigend 5 von 5. Nicht erklärt, praktisch belanglos.
  - **`blocks.MAX_OVERLAP`** (16): Begründung „34 Treffer“ gilt je Objekt, nicht für alle zusammen; mit 40 Körpern an einem Punkt trägt auch der vierzigste, 5 von 5. Lockern?
  - **Rollback:** kein Lauf hat wirklich zurückgespult (`mispredict` = 0, auch mit 35 und 60 ms künstlicher Verzögerung). Hindernisse auf Brücken mit Resimulation sind nicht belegt.
  - **Rivalen unter Brücken nach einer Kurve:** Wann verfehlen sie die Rampe? Gemessen nur FIGEIGHT und RATMAZE1; der Build prüft es nicht.
  - **Figur auf dem unteren Stockwerk** wird über die obere Platte gezeichnet (FIGEIGHT). Zeigen das auch Originalbrücken? Nicht verglichen.
  - **Sofortrunde:** Schwelle liegt zwischen 39 und 75 Vorsprung (FIGEIGHT, 600 hoch), auf RATMAZE1 tritt sie schon ab 0 auf. Warum bekommt der Spieler sie nie? Fahren auf BONUS1 bis BONUS4 Rivalen?
  - **Originalwände mit Grenze:** nur auf RATMAZE1 gefahren, Grenze 770 und 900. Quader mit Bit 0 von `+0x0E` und Grenze: nicht gefahren.
  - Sprünge höher als 608 (Gegenstände, Schanzen) sind nicht gemessen; die Hinweisgrenze 610 deckt sie nicht ab.
  - Von oben mitten in ein Hindernis gefallen: 1 von 5 hing fest (ohne Grenze gemessen).
  - Zweikampf mit 5 Figuren auf einer Brücke: nur ein Match.
  - Umwegpunkt bis 3 neben der Außenkante einer Brücke: im Spiel nicht geprüft.
  - **RATMAZE2:** Runden nach einem Umweg sind im Spiel nicht belegt, weil die Testfahrt auch auf der Originalstrecke keine Runde schafft. **JAP:** kein Umweg gefahren.
  - **`zt`:** Der Spieler hing einmal 4 s an der Außenwand bei (9100, 9525), rund 1000 hinter dem Hindernis; Knoten richtig. Ursache nicht untersucht.
  - **Von Hand geänderte Linie ohne Hindernis:** Liegen neue Punkte sehr dicht, können Wege ab etwa 250 neben der Linie einen Punkt verlieren, ohne Hinweis (5 von 14 solchen Linien). Ein Hinweis dort
    schlug in fünf Tests falsch an und blieb darum weg.
- Strecken-Editor Teil 15 (Kreuzungen):
  - Welche Strecken nutzen die Module, die Chunk-11-Einträge über ihre Nummer ansprechen? Verlegte Einträge können dort neben ihrem Objekt liegen.
  - Rücksetzpunkte unter Rampen: Die Figur landet dort auf der Rampe und fährt weiter. Wie oft das im Rennen vorkommt, ist nicht gezählt.
  - Zellbyte 5: `0x80093FD4` schreibt es nach Fahrer `+0x382`, dort wählt es einen Effekt (`0x80093720`). Welchen? Wir setzen 0 (so in 64 523
    von 65 462 Originalzellen). Ebenso offen: Zweck von Byte 0 Bit 1 und der Sektionsfelder `+0x2E` und `+0x4E`.
  - Sehr lange Verbindungen: gefahren sind höchstens 4900 Einheiten mit wenigen Linienpunkten.
  - Sektionsnummern: Andere Chunks als Chunk 0 sind nicht vollständig darauf gelesen. Auf vier Strecken fiel nichts auf.
  - Mehr als 56 Sektionen: nie im Spiel versucht. 56 lud auf LASER.
  - ~~Netplay auf einer Verbindung mit wechselnden Punkten~~ → belegt mit 2 Teilnehmern, Rollback und Delay gleich, Überfahrten aber nur auf CROQUET.
    Offen: mehr als 2 Teilnehmer, Delay mit den neuen Rücksetzorten. Auf FIGEIGHT fuhr in Teil 16 einer auf der Brücke, Prüfsummen gleich.
  - ~~Fliegender Start im Zeitfahren mit geänderter Linie: gerechnet, nicht gefahren.~~ → gefahren in Teil 16 (CROQUET, RATMAZE1).
  - Rücksetzorte: Dünne Originalwände an verlegten Orten und Eintrag 0 (Start) prüft der Build nicht.
  - Figur an den Nähten verdeckt (CROQUET): Hängt es wirklich an der Kamera?
  - Die Ursachen „gestreifte Fläche“ und „Originalboden trägt auch ohne Brücke“ sind gerechnet, nicht im Spiel geprüft.
- Strecken-Editor Teil 14 (Brücken):
  - Netplay mit Unterseite: nur 2 Teilnehmer auf einem Rechner, nur RATMAZE1, Sprünge nur unter ebenen Platten. Mehr Teilnehmer nicht gefahren.
  - Warum bleiben im Rollback-Modus `desync`/`core_desync` auch bei echter Abweichung 0, obwohl die Prüfsummen abweichen? Nicht
    untersucht (Framework). Bis dahin im Rollback immer die Prüfsummen vergleichen.
  - Wie oft trifft ein Sprung im echten Spiel genau eine Fuge oder Dreiecks-Diagonale? Nur gezielt ausgelöst.
  - SK8BOARD 7-8 mit 900 Breite: vermutlich zu Unrecht abgelehnt, nicht gefahren.
  - Scheidet die Figur auf einer massiven Kreuzung über fremder Straße wirklich aus? Nur gerechnet; gefahren ist die offene.
  - ~~Brücken mit verlegter Fahrlinie: nicht gefahren~~ → gefahren in Teil 15 (CROQUET, FIGEIGHT).
  - ~~Brücken in eigener Sektion: Spricht das Spiel Sektionen über ihre Nummer an? Bedeutung der Zellbytes 1 und 4?~~ → Teil 15: Es geht
    über eine Zeigerkette, kein Zugriff über die Nummer gefunden. Byte 1 = Fahrtrichtung, Byte 4 = Kamera. Rest siehe Teil 15.
  - Originalobjekte ohne Unterseite über einer Brücke prüft der Build nicht; im Spiel nicht geprüft.
  - Rivalen in der Tasche unter einer Längsbrücke: Wie oft passiert das im echten Rennen? Nur hingesetzt, nicht im Rennen entstanden.
  - Würfe und Extras an einer Brücke, andere Figuren, Brücke bündig an einem Original-Plateau: nicht gefahren.
  - Durchfallen dünner Platten bei Fallschritt über 300: Erklärung (Schritt überspringt z-max + 245) ist nur Vermutung.
- Strecken-Editor Teil 13 (befahrbare Böden):
  - ~~Blender verliert `section` eines `befahrbar`-Eintrags beim Schreiben des Ordners~~ → behoben (2026-12-23):
    Objekteigenschaft `mm_section`, im Panel sichtbar, wenn gesetzt. Gleichnamige Einträge (Deko und befahrbar), von denen
    der Import nur einen behielt, werden jetzt nummeriert (`convert.unique_names`). Test: `blender_smoke.py`.
  - Die Sektionswahl nutzt die Fahrlinie vor dem Umlegen (`drive.apply` läuft vor dem Einbau der neuen Linie, passend zu den
    Rastern zu diesem Zeitpunkt). Prüfung und Hinweise rechnen seit Teil 14 mit der
    neuen Linie. Eigene Böden mit verlegter Fahrlinie: nicht gefahren.
  - Wirkt das Sektionsflag `+0xAA` (Wert 2) auf eigene Böden? Nur Code gelesen; es könnte die gewählte Sektion ersetzen.
  - Wie oft scheidet die Figur bei großen oder langen Böden wirklich aus? Nur gerechnet, Kurven fehlen in der Rechnung.
  - Schmale tödliche Streifen neben einer Fläche kann der Hinweis übersehen (Proben alle 50 Einheiten).
  - Schwebt die Figur auf einer Rampe weiter über der Fläche, als das Ersatzraster reicht (57)? Trat nie auf, nicht geprüft.
  - Fläche genau auf Bodenhöhe: nur auf Typ-3-Ebenen gefahren, nicht auf Polygonböden. Stufen zwischen 75 und 90 ungeprüft.
  - Verdeckung großer Flächen (Empfehlung 700): nur RATMAZE1, eine Kamerarichtung.
  - Was setzt Bit 0x80 von `+0x31C` (Sprungfedern A 33–35)?
  - Netplay mit mehr als 2 Peers auf eigenen Böden nicht gefahren.
- Strecken-Editor Teil 10 (eigene Texturen):
  - Bleiben Kacheln an Stellen, die andere Strecken nutzen, auf allen Strecken im Rennen unberührt?
    Belegt für RATMAZE1 mit voller Ladung (Einzelrennen, Zweikampf 8 Peers); SCALECTR nur gebaut.
  - Einmaliger Hänger nach dem Laden im ersten Spike-Lauf (vermutlich Menü-Timing des Skripts);
    in Teil 10 nicht wieder aufgetreten (4 Einzelrennen, 1 Zweikampf mit voller Ladung).
  - Lesen oder schreiben Textur-Animationen (Datenchunk −2) einer Strecke außerhalb ihrer eigenen
    Kacheln? Dann könnten sie eigene Bilder überschreiben. Nicht untersucht.
  - Noch offen (Review): Import/Export in Blender bei von Hand kaputtem `images`/`decor` wirft statt
    zu melden; große Fotos sind langsam (Python-Schleifen); `pack` lehnt doppelte Zusatzkacheln
    einer von Hand gebauten .GT nicht ab.
- Strecken-Editor Teil 9 (Deko):
  - Deko über der Rasterhöhe (Wandhöhe) hängt in der obersten Zelle ihrer Spalte; ob das Spiel
    sie dort beim Kameraschwenk zu früh ausblendet, ist nur für Höhen bis 700 im Bild geprüft.
  - Mehr Flächen als ~2000 je Sektion: genaue Grenze hängt vom Platz in der Liste ab (Formatgrenze
    der Baumindizes); nur gemeldet, nicht verteilt.
- Strecken-Editor Teil 8 (Startplatz):
  - Wo steht der 5. Fahrer (Slot 4 ohne Position)? Aufstellung im Vs-Modus mit bis zu 8 Fahrern?
    Die Prüfung kennt nur die vier vermessenen Plätze (RATMAZE1-Versätze, für alle Strecken angenommen).
  - Sind die Versätze auf allen Strecken gleich? Nur RATMAZE1 vermessen.
  - Zählt eine Runde bei weit verschobenem Start richtig? Teilweise beantwortet (Teil 16): vor Punkt 0 ja (RATMAZE1, FIGEIGHT), dahinter bekommen Rivalen eine geschenkt.
- Strecken-Editor Teil 4 (Spike):
  - Kosten vieler Quader auf echter Hardware (Gast-Takte) nicht gemessen; 1000 Objekte laufen im Recompiler ohne Bildzeitverlust.
  - Bedeutung der 8 Eckpunkte im Sektionskopf (`+0x5C`); Hindernisse höher als die z-Spanne der Sektion sind nicht getestet.
  - ~~Welche anderen Objekte Treffer belegen, deshalb Reserve unter 34~~ → Die Grenze gilt je Objekt (Teil 13). Offen: die
    Build-Grenze von 16 Vorfiltern lockern?
- Strecken-Editor Teil 5 (Spike):
  - Neue Liste in einer Zelle, die vor der bisherigen Polygonbasis liegt: Regel hergeleitet, nicht im Spiel getestet.
  - Flackern/Tiefe nur auf Standbildern geprüft, nicht im Video.
  - Texturierte Wandstile (Art 12/28) über den fertigen Build nicht im Spiel gesehen; die Testskripte fahren nur RATMAZE1 (nur Glaswände). Im Spike war eine kopierte Art-12-Wand auf RATMAZE1 sichtbar.
  - Deckel-Dreiecke als Vierecke mit doppelter Ecke: im Spiel nicht einzeln geprüft (alle Testklötze hatten Vierecksdeckel; das L besteht aus zwei Vierecken).
  - Hindernisse auf Strecken mit sich überdeckenden Bodenebenen (Brücken, mehrere Etagen): nur synthetisch getestet, nicht im Spiel.
  - KI fährt durch neue Hindernisse (laut Entwurf belegt); eine automatische Ideallinie drumherum gibt es nicht.
- Strecken-Editor Teil 3a:
  - Welchen der zwei `.GT`-Einträge hält das Spiel im Heap? (`pack` nimmt vorsichtig den größeren.)
  - Wie tief reicht der Stack in den Heap-Rest? Die 16 KB Reserve decken ihn mit ab, gemessen ist er nicht.
  - Bienen-Strecken: Die Lage-Abweichung (bis 1 776) ist an zwei Wahlen gemessen, nicht hergeleitet. Andere Wahlen könnten etwas mehr verschieben; die Reserve deckt es mit ab.
  - Overlay- und Plugin-Paket für dieselbe Strecke: Das Plugin gewinnt, aber ohne Hinweis. Soll das Framework hier warnen (allgemein: zwei Features ersetzen dieselbe Disc-Datei)?
  - Nächster Teil (neue Geometrie): Wie viel Heap brauchen umgebaute Chunks zusätzlich zum Datenblock (Arbeitspuffer, BSP)? Die Grenze in `limits.py` deckt nur den Datenblock.
  - 8 MB (Teil 3b, gebaut): offen sind (1) Rollback-Kosten über ein echtes Netz – lokal kaum Resimulationen, die 4× größeren Zustände sind nicht unter Last gemessen; (2) ob irgendein Lesezugriff auf die 2-MB-Spiegelung baut – Menüs, Herausforderung, Vs 8 und Rollback liefen ohne Auffälligkeit, ausgeschlossen ist es nicht; (3) `0x80050F48` rechnet die Größe des libc-Heaps (`0x80050EC4`) mit 2 MB, ob der benutzt wird, ist offen.
  - Ist die Grenze von 5 verschiedenen Figuren eine feste Zahl oder ein Speicherbudget? Bei schweren Figuren könnten es weniger sein (dann wäre die Rechnung vorsichtiger als nötig).
  - Netplay-Desync bei 8 Peers (nur `clk`/`tim` verschieden, sim 138 658): Ursache? Einmalig, nicht wiederholt.
- Strecken-Editor:
  - Wo stehen die Startplätze?
  - ~~Wo liegt das Material (Grip, Wand, Geräusch)?~~ → Oberflächenwort und Chunk 14 (Teil 13); Grip-Byte offen.
  - Was bedeuten die Chunks 1, 2, 4, 5, 6, 10, 12, 14, 15, 18–22 und -3?
  - Sind die `.TT` Time-Trial-Geister?
  - Was bedeuten die Felder a, b, w2 der Ideallinie?
  - Verträgt das Spiel eine kleinere `.GT`, die `pack` mit Nullen auf die Originalgröße
    auffüllt? Getestet wurde nur eine gleich große Datei.
  - ~~Wofür stehen die `+0x3C`-Bäume?~~ → Böden und Rampen (Teil 13). Offen: Objekttypen 4 und 5.
  - Rasterzellen: Eine verschobene Liste darf nicht in eine belegte Zelle (2048er-Raster) fallen.
    Darf der Build neue Zellen belegen oder Listen teilen, ohne dass das Spiel etwas verliert?
    Nicht getestet.
  - ~~Ideallinien mit Abzweigung (`b` ≠ -1, NURSERY/RATMAZE2): Distanzregel unbekannt, nicht editierbar.~~ → kürzerer Weg (Teil 16);
    Punkte verschieben geht. Im Spiel nicht gefahren.
  - Knoten beim Fahren (`laps.py`): Liegt der Boden mehr als 300 (`HIGH`, angenommen) unter der Linie, prüft der Build beides, rollend und fliegend. Was die
    Figur dort wirklich tut, ist nicht gemessen (JAP, Stücke zu Punkt 5 und 11).
  - Knoten beim Fahren (`laps.py`): Ein Stück unter 80 Einheiten in einer Zelle gilt als „kann verpasst werden“. Der Wert stammt aus
    Messfahrten (25 Bilder/s, 99 % der Schritte ≤ 77); schnellere Fahrten (Turbo, Schanze) sind nicht ausgewertet.
  - Weite Wege neben der Linie (`laps._Field`): Auf 7 von 78 gerechneten Umwegen (DARKROOM, JETSKI, RATMAZE1, TRAIN1) verliert mancher schräge Weg noch einen
    Knoten ohne Hinweis. Wände kennt die Rechnung nicht; ob diese Wege fahrbar sind, ist offen.
  - Zweikampf mit Mod an 2 lokalen Pads (Multitap) nicht getestet, nur im Netplay.
  - Belege und Hypothesen: Abschnitt „Strecken-Editor – Belege“.
  - **Vorschlag Teil 3:**
    1. Neue Wände: Quader-Objekte und Kantenbäume erzeugen (4er-Vorlage belegt), danach
       BSP-Bäume neu bauen, damit auch große Wände frei umformbar werden.
    2. Neue Geometrie und Assets: Polygone und Listen hinzufügen (Raster neu belegen,
       Größe bis zur Originaldatei), Texturen in freie VRAM-Bereiche, eigene Paletten.
    3. Startplätze und Material (Grip, Geräusch) belegen, dann im Editor anbieten.
    4. Danach der Browser-Viewer aus der Spec.
- DOB_BIN.MNG/SA_BIN.MNG: Format geklärt (siehe Erkenntnisse 2026-12-13).
  Offen: Wo sitzt die Relokationsroutine im Spielcode, und ist die
  Heap-Platzierung je Strecke/Modus deterministisch (endliche Liste)? Erst
  dann lohnt eine generische AOT-Methode (Linkbasis + J26) im Framework.
- OpenBIOS-Kernelcode im RAM (0x281C, 0x357C, 0xDFAC–0xDFD4) läuft im
  Interpreter. Gibt es für OpenBIOS eine Resident-Recipe wie für SCPH-1001
  (tools/aot_overlay_spike/bios_resident_code.json)? Framework-Thema.
- Vor dem Text-Size-Fix zeigte eine Messung segment_alias_interp 0 im Rennen,
  jetzt ~22k/20 s (Kernel 0x281C). Abhängig vom Rennzustand? Nicht geklärt.
- ~~Unterstützt die Runtime (SIO0) bereits einen Multitap?~~ → Ja (siehe
  Erkenntnisse). Offen: Wie viele Spieler/Multitaps unterstützt Micro Maniacs
  PAL genau (4 an einem Tap? 8 an zwei?) – am Original in DuckStation prüfen.
- ~~Braucht jeder Netplay-Mitspieler ein eigenes identisches Disc-Image?~~ → Ja.
- setup_project.sh bricht ab, wenn der Zielordner existiert – unser Ordner
  MicroManRecomp/ existiert schon (PLAN/NOTES/…). Scaffold-Ort klären.
- --players beim Setup: Multitap greift erst ab 5 (einzeln) bzw. 8 (doppelt).
  Vorschlag: gleich --players 8, sonst später Neu-Konfiguration nötig.
- Framework-CLAUDE.md enthält Owner-interne Workflows (F:/-Pfade, Ghidra-MCP,
  ChatGPT-Chat, Beads-DB, "BIOS first / kein Spiel bis Phase 5" der v4-Entwicklung).
  Annahme: gilt für Framework-Entwicklung, nicht für unser Spiel-Repo.
- Referenz-Emulator: Framework verlangt Beetle (psx-beetle), CLAUDE.md nennt
  DuckStation. Annahme: Beetle für Oracle-Abgleich, DuckStation/PCSX-Redux für
  visuellen Vergleich und Debugging.
- Cheats.txt: Die "FFxxxx:yyyy"-Codes sind Mega-Drive-Format ("Micro Machines"),
  nicht PS1 – unbrauchbar. Nur 80065DA0 / 30065A22 sind PS1-Format, unbestätigt.
- ~~game.toml enthält den absoluten Disc-Pfad~~ → erledigt 2026-11-05:
  Platzhalter disc/game.cue.
- ~~Git-Historie enthält entfernte Dateien~~ → erledigt 2026-11-06: per
  filter-branch generated/ und docs/reference/ aus allen Commits entfernt,
  reflog/gc bereinigt (Pack 633 KB). Alle Commit-Hashes haben sich geändert.
- Ist Track 1 Redump-verifiziert? (MD5 oben gegen redump.org abgleichen)
- FMV-Bild endet rechts ~25 px (bei 1127 px Fensterbreite) vor dem Rand,
  links nicht → mit DuckStation vergleichen (Display-Bereich/Offset?).
- Sprache: Spiel startete direkt auf Deutsch ohne Sprachauswahl – woher kommt
  die Sprachwahl (BIOS-Spracheinstellung von OpenBIOS? Memory Card?) →
  gegen DuckStation prüfen.
- ~~Ton im Intro nicht von mir prüfbar~~ → erledigt: Nutzer hat Ton bestätigt (2026-11-05).
- PLAN.md nennt einmal "SSLES-01921" – vermutlich Tippfehler für SLES-01921.
- ~~Scheiden Spieler im Vs-Modus am Bildrand aus?~~ Ja, an der
  Original-4:3-Grenze (auch mit Widescreen, Logik unverändert). Nur auf
  Mice N Easy geprüft (Ausscheiden unten); seitliches Ausscheiden auf
  anderen Strecken ungeprüft.
- ~~Widescreen: fehlende Polygone am linken Rand~~ → gelöst über
  sxy_read_sites (Phase 6). Netplay mit dem neuen Cull geprüft
  (2026-11-06: Vs, beide 16:9, x_margin 85 auf beiden, ~4 min desync 0,
  core_mismatch 0, Bilder beider Peers gleich); andere Strecken ungeprüft.
- Framework-Werkzeug: wtrace sieht keine Schreibzugriffe aus nativem Code
  (hängt nur am langsamen Speicherpfad). Nicht behoben, Framework-Änderung.
- Framework-Tests: 13 Recompiler-Tests schlagen schon ohne meine Änderungen
  fehl (Upstream-Drift), eigenständiger Runtime-Build bricht an dma.c
  (timespec_get) ab – nicht von mir, nicht angefasst.
- Menüs/Figurenauswahl mit Widescreen nicht systematisch angesehen
  (Ladebild 3D breit, sah ok aus).
- HD-Texturen: schwächere Rechner nicht gemessen; Bewegtbild nicht von einem Menschen beurteilt; Windows ungeprüft.
- HD-Texturen: Rollback mitten im Netplay-Rennen nicht beobachtet (Runtime wartet bei hoher Verzögerung); nur Grafiktest.
- HD-Texturen: Einzelne lose Bildpunkte (Krümel auf Mice N Easy) verschwinden mit 4x. Ob das irgendwo stört, ist offen.

## Bekannte Bugs
| Nr. | Beschreibung | Wo/wann | Status |
|-----|--------------|---------|--------|

## Sitzungsprotokoll
- 2026-12-31 – 0.2.8: weiche Schatten (`mmr.occlusion`), kein Schleier mehr im Rennergebnis, Framework: Tiefe mit mehreren HD-Texturen in einem Auftrag.
- 2026-12-31 – 0.2.9: keine Streifen mehr durch die weichen Schatten; Messwerte in der Readme.
- 2026-12-31 – Alle 14 Beispielstrecken gebaut in einem Paket (50 MB, je Strecke rund 10 bis 20 s): Hinzufügen über das Hauptmenü am PC klappt. Enthält Daten der Disc, bleibt lokal. Die Vorlagen ohne Spieldaten liegen im Kit und damit im AppImage.
- 2026-12-31 – Menü mit der Maus: unten stehen jetzt Knöpfe („Zurück“ und der Hauptschritt der Seite, `Screen::main`) statt Tastenhinweisen. „Auswählen“ für die markierte Zeile gibt es dort absichtlich nicht: Auf dem Weg zum Knopf überstreicht die Maus andere Zeilen. „nehmen“ heißt „auswählen“. Version 0.2.6.
- 2026-12-31 – 0.2.7: Spieler 1 spielt mit Tastatur und allen Gamepads zugleich, ohne Umstellen (`all_devices()` in `menu/mm_common.cpp` setzt vor dem Start `PSX_DEV_INPUT=1`, den Schalter hat psxrecomp schon). Nur solange kein anderer Spieler ein Gamepad hat, sonst würde dessen Gamepad Spieler 1 mitsteuern. Der Wert wird je Programmlauf einmal gelesen, darum startet „Hauptmenü“ das Programm dann neu. Netzwerkspiele benutzen ihn nicht (`capture_pad_slot_exclusive`). Ein Gamepad, das im Startmenü benutzt wird, wird das von Spieler 1 (`StartHost::claim`), außer die Tastatur wurde ausdrücklich gewählt. AppImage: Ein älteres überschreibt kein neueres Spiel mehr (gilt ab 0.2.7), die Seite des ersten Starts zeigt den Ordner und lässt ihn ändern. Geprüft mit einem virtuellen Gamepad im Programm (SDL, `build/kit/pad`), nicht mit einem echten.
- 2026-12-31 – 0.2.5 veröffentlicht: AppImage fragt beim ersten Start nach dem Ordner (`menu/mm_folder*.cpp`, `packaging/appimage/AppRun`), gemerkt in `~/.config/MicroManiacsRecomp/folder`. Version 0.2.5. Fester Wunsch für alle Ports.
- 2026-12-31 – 0.2.4 veröffentlicht: AppImage für Linux (`scripts/build_appimage.sh`, `packaging/appimage`): enthält das Baupaket, legt es in `~/.local/share/MicroManiacsRecomp` ab. Dabei gefunden und in `codegen_setup.c` behoben: nach einem abgebrochenen Bau kam das Hauptmenü statt der Einrichtung. `packaging/linux/AppRun` gehört zum fertig gebauten Spiel und wird nicht weitergegeben.
- 2026-12-30 – 0.2.3 veröffentlicht: erster Start im Aussehen unseres Menüs, Last jeder Bildeinstellung gemessen und im Menü gezeigt, „Weitere Effekte“ (Leuchten, glatte Kanten) auf der Seite „Bild“.
- 2026-12-30 – 0.2.2 veröffentlicht: Modus Original/Enhanced (F3), Strecken „Dschungeltempel“ und „Mondbasis“.
- 2026-12-29 – **Brille: eigene Strecken ruckelten, Ton stockte (behoben).** Gemessen auf der Pico 4 im Stadtring, Zeitfahren, HD an, je 30 bis 60 s:
  - Vorher 35–38 Bilder je Sekunde bei 4x, 37–46 bei 3x, 44–49 bei 2x (nötig 50). Ein Faden trug Spiel und Zeichnen zu 99 %.
  - `xrWaitFrame` läuft jetzt auf einem Hilfsfaden (Warten im Spiel 3,8 auf 0,9 ms). Allein brachte das keine 50.
  - Der Zeichenfaden (`PSX_RENDER_THREAD=1`) war bei laufender OpenXR-Sitzung gesperrt (`gl_rth_eligible`). Auf Android freigegeben; die Controller fragt der Zeichenfaden ab,
    das Menü wartet vor dem Umschalten der Tiefenkarte auf ihn. Danach glatte 50 bei 2x (Fäden 46 % und 47 %, Grafikchip 14 ms) und bei 3x (Grafikchip 18–21 ms, am Anschlag).
  - Nutzer: Ton sauber. Offen: 4x, sehr große Strecken, langes Spielen (Wärme). Menü mitten im Rennen geht auf und zu (Nutzer).
- 2026-12-29 – **Brille: ausgefranste Zahlen über naher Landschaft.** Der 3D-Effekt ließ die Landschaft vor der Anzeige gewinnen. Die Tiefenkarte hat jetzt einen zweiten Kanal für 2D
  über der Szene; diese Stellen bleiben stehen und werden nicht überdeckt. Am PC nachgerechnet (veränderte Ziffernpunkte 0,6 % und 2,9 % auf 0). Auf der Brille glatt (Nutzer).
- 2026-12-29 – Menü in der Brille: nur linke Menütaste halten (oder mit beiden Griffen). L-Stick + Start wieder entfernt, der Nutzer will es nicht.
- 2026-12-30 – **Die Brillen-App kommt aus dem App-Bauer** (`tools/android_app.py … --vr yes`, im Startmenü „Gebaut für: VR-Brille“), auf dem Stand von 0.2.0.
  - Eigene App (`io.github.taktloss.micromaniacs.vr`), neben der fürs Tablet und neben dem alten Versuch `com.mmr.spike`. Die Disc steckt immer darin.
  - Sie startet ohne flache Seite direkt in der Brille und entpackt sich auf dem Faden des Spiels (`GameActivity.main`). „Weiterspielen“ geschieht beim Start von selbst,
    „Neu starten“ im Menü verwirft es.
  - Das Framework dafür ist die Kopie `build/vr/fw` (Zweig `vr-neu`, auf GitHub im Fork `Taktloss/psxrecomp` als `micromaniacs-vr`). Der Zeiger des Submoduls in diesem Zweig zeigt noch auf den Stand ohne Brille:
    Aus einem frischen Klon baut nur die App fürs Tablet, die Auswahl im Menü fehlt dort von selbst.
  - **Offene Frage:** Zeigt die Pico in einer VR-App auch eine flache Android-Seite? Dafür fand sich kein Beleg. Dann ginge auch eine App ohne Disc.
<!-- Kurz pro Sitzung, neueste oben. Ältere Einträge gelegentlich
     zusammenfassen, damit die Datei übersichtlich bleibt. -->
- 2026-12-30 – Projekt ruht: vier weitere Beispielstrecken, Forschungsnotizen in `docs/forschung/` (ohne Auszüge von der Disc), Abschnitt „Wiedereinstieg“. Alle vier
  Strecken mit der echten Disc gebaut, nicht noch einmal gefahren.
- 2026-12-29 – Teil 32: Jetski-Strecken im Editor (Vorlage JETSKI, Beispiel „Palmenbucht“), Zweig `editor-jetski`.
- 2026-12-29 – Teil 28: Bildersammlung im Editor, eigene Strecken auf einer zweiten Seite der Streckenwahl (Zweig `teil28-zusatzstrecken`).
- 2026-12-27 – HD-Texturen beim Spielen gebaut und geprüft (Launcher, Rennen, Netplay). Gemergt, gepusht, `vr` rebased.
- 2026-12-20 – Strecken-Editor Teil 9 (Deko): Spike (Rückseiten fehlen → doppelt; große
  Flächen verdecken Fahrer → Kante ≤ 1024), `decor.py`, `track.json` `decor`, Blender „Als Deko
  markieren“, Beleg im Spiel und Netplay 2 Peers. Wartet auf OK.
- 2026-12-20 – Strecken-Editor Teil 8 (Startplatz): Spike (Chunk 11 Knoten 0 = Anker),
  `start.py`, `track.json` `start`, Build-Prüfung, Blender-Pfeil, Beleg im Spiel. Wartet auf OK.
- 2026-12-20 – Strecken-Editor Teil 7 (Fahrlinie): Spike (Zellraster tragen Linienpunkt-Nummern),
  `line.py` (Format mit id, Umbeschriftung, Umweg), CLI `line`, Blender-Knopf, Belege
  Einzelrennen und Netplay. VR auf eigenem Zweig `vr`. Wartet auf OK.
- 2026-12-15 – Strecken-Editor Teil 3b (8 MB): Spike (Hook `0x80050EEC`), Spec/Plan, `limits.max_data_growth_8mb`,
  `pack` mit Anforderung auf `mmr.ram8`, Plugin + Paket `mmr.ram8`, Belege (Rollback 2 Peers, Vs 8 SCALECTR, Abweisung).
  Spieltests schneller: `quick8.sh` (Frame 300 statt Menü), sofort Start nach Laden.
- 2026-12-15 – Strecken-Editor Teil 3a: Speichergrenze aller 41 Strecken gemessen,
  Variante C untersucht, Framework-Ressource mit size/sha256, `pack` Plugin-Weg mit Grenze,
  Plugin `mmr_tracks`, Belege Einzelspiel/Vs 8/Netplay, Figuren-Aufschlag. Wartet auf OK.
- 2026-12-15 – Strecken-Editor Teil 2 abgeschlossen: Spieltest der abgewandelten
  RATMAZE1 (Boden, Endwand, Textur, Ideallinie; Einzelrennen und Netplay-Zweikampf,
  desync 0), Blender-Add-on (Import/Export/Mod bauen, Rauchtest, echte Wand in Blender
  verschoben → Figur stoppt dort), Anleitung docs/strecken-editor.md. Prüfung:
  check 41/41, Export/Build 41/41, Mesh-Roundtrip 41/41.
- 2026-12-14 – Kits lokal statt CI (Nutzerwunsch: Actions-Kontingent):
  Workflow nur noch manuell (f809f72). Neues scripts/build_kit_local.sh:
  sauberer Worktree von HEAD (Submodule aus lokalen Kopien). windows-x64:
  Cross-Build mit toolchain-mingw-w64.cmake (Fedora mingw64-gcc-c++,
  winpthreads-static), statisch, gestrippt → 48 MB, nur System-DLLs; gleiche
  Dateiliste wie der erste lokale Versuch; Prüfung wie CI ok; unter Wine
  startet der Launcher (wie CI-Kit). linux-x64: im Ubuntu-24.04-Container
  (podman), weil lokal glibc 2.43 (Kit sonst nicht auf älteren Distros) –
  noch nicht ausgeführt (braucht Image-Download, Nutzer-OK). macOS: nur auf
  einem Mac.
- 2026-12-14 – Phase 7 Punkt 4, OpenBIOS-Resident-Code (Framework lokal,
  noch nicht committet): Der Kernelcode im Interpreter ist nicht von OpenBIOS,
  sondern vom Spiel installiert: SLES-01921 kopiert ein 28-Wort-Hilfsprogramm
  aus seiner EXE (0x8006068C) nach 0x8000DF80 und patcht die Kernel-Slots
  0x281C (jalr 0x3554) und 0x357C (jr 0xA000DFAC). Code bei DF80 ist
  Wort für Wort die SCPH-1001-Recipe (CRC 0x4EE6AC69, 5 Zustände, 2 Sitzungen).
  Einstieg über KSEG1 (ungecacht) → braucht KSEG1-Variante. Änderungen:
  bios_resident_code.json OpenBIOS-Eintrag mit dispatch_entry_segments
  (kseg1 DFAC/DFC0/DFD4); extract_generic: optionales dispatch_entry_segments
  (geprüft) + Standard-ROM PSXRECOMP_BIOS_ROM → SCPH1001.BIN → openbios.bin
  (auch in aot_overlay_pipeline); Test erweitert. Spiel: aot/overlays.json
  bios_resident=true, expected_records 13. Gemessen mit leerem Laufzeit-Cache:
  A000DFAC 9400 native Aufrufe, Hilfsprogramm nicht mehr interpretiert (vorher
  ~188k Befehle beim Booten). 0x281C/0x357C bleiben interpretiert (deklarierte
  install_slots, ~70k Befehle, nur in den ersten ~15 s). Hinweis: Der
  Laufzeit-Compiler hatte Kernelseite und Hilfsprogramm schon früher
  (Cache 11-08) selbst übersetzt; die Recipe macht es ab dem ersten Start
  nativ. Rennen läuft, Pad-Eingaben ok. Rest im Rennen: MNG-Code im Heap.
- 2026-12-13 – Smooth-motion-Spitze gefunden und behoben (Framework, lokal,
  Nutzer-OK für Zähler; Fix noch nicht committet): Diagnose-Zähler stretch_*
  im frame_gen-Befehl + PSX_FG_STRETCH_SHOT=PX (Zwischenbild mit verzogenem
  Dreieck als PNG). Treffer beim Rennstart/Kamerafahrt, wenn die Fahrer dicht
  stehen: fit_view paart Eckpunkte einzeln nach nächster gleicher Kennung;
  Figuren teilen Kennungen → eine Ecke paart mit der Nachbarfigur (als OBJECT
  vom Nachbarn her geschoben, oder als "Welt" stehen gelassen, wenn der falsche
  Partner zufällig ruhte) → lange Linie zwischen zwei Figuren. Fix in
  fg_cam_fit: in bewegten Dreiecken mit drei gepaarten Ecken überstimmen zwei
  übereinstimmende Ecken eine dritte, deren Bewegung um mehr als 1,5 × längste
  Kante abweicht → diese Position in allen Dreiecken NEIGHBOUR (mispaired).
  Test test_mispaired_instance (ohne Fix rot, mit grün), frame_gen_test
  2070/0. gl_frame_gen_test: p05-Prüfsummen identisch zum Stand ohne Fix; 33
  Fehlschläge der Present-Thread-Varianten auch ohne Fix (Umgebung). Im Spiel
  150 s mit 16:9: stretch_max 123 → 66 px, Zwischenbilder > 60 px 64+ → 2
  (eines außerhalb des Bildes, eines in der Startkamerafahrt mit senkrechten
  weißen Streifen – vermutlich Licht-Effekt, ungeprüft).
  Ergebnisbildschirm (Nutzer: "sieht komisch aus"): Spiel hat dort selbst
  einen Nachzieh-Effekt (auch ohne Smooth motion). Mit Smooth motion pulsiert
  er (Zwischenbilder 1–3 fast scharf, 4–5 doppelt): das Spiel blendet das
  vorige Bild über das neue, Zwischenbilder lesen es nicht passend (bekannte
  Grenze in FRAME_GENERATION.md). Offen; Idee: solche Bilder nicht
  interpolieren.
- 2026-12-13 – Ergebnisbildschirm gelöst (Framework, lokal, noch nicht
  committet): Bilder mit texturiertem Zeichenbefehl, dessen Texel in einem
  Anzeigepuffer liegen (Framebuffer-Feedback), werden nicht interpoliert
  (rejected_feedback, "samples a display buffer"). Gemessen: Rennen 80 s voll
  interpoliert, rejected_feedback +0; ab Ergebnisbildschirm jedes Bild
  abgelehnt (echte Bilder, kein Pulsieren). Auch einige Intro-/Übergangsbilder
  betroffen (98 beim Start). gl_frame_gen_test: Prüfsummen identisch.
- 2026-12-13 – Phase 7 Punkt 1, offene Smooth-motion-Tests: (1) Netplay
  mit ungleicher Einstellung (Peer 0 PSX_RENDER_THREAD=1 PSX_FRAME_GEN=1,
  Peer 1 aus): Framework startet den Render-Thread im Netplay nie
  (gl_rth_eligible: !psx_netplay_active()), Log "render thread requested but
  not started" → Smooth motion im Netplay immer aus, kein Desync-Risiko.
  README behauptete "each netplay player may choose it freely" → korrigiert.
  (2) Offline 16:9 (mmr.widescreen) + Smooth motion, Herausforderung Mice N
  Easy mit Gas, 40 s: 25 Flips/s, 147 generierte + 24,5 echte Bilder/s
  (175 Hz), trips 0, gen ~0,6–1 ms, present_shot zeigt 16:9 korrekt.
  mods/state.toml danach zurückgesetzt. (3) Nutzer sieht dabei selten eine
  lange Spitze, die von einem Modell ausgeht → vermutlich Zwischenbild
  (Objekt-Vertex falsch gepaart/geschätzt; Frame-Gen ist auf R4 abgestimmt).
  Noch nicht eingefangen; Werkzeug: PSX_PRESENT_SHOT_BURST=N. Offen.
- 2026-12-13 – Fork-PR #2 (CD-Befehl nach Quittierung) gemergt, Spielerzahl
  5 → 8 (game.toml players, CMakeLists MAX_PLAYERS, README). Geprüft: CD-
  Unit-Tests (sector_fifo, irq_mask, getlocl, resident_sector, lid_state)
  grün; offline 8er-Build mit multitap=true: Intro dekodiert durch (320/200
  Makroblöcke, früher 319/320 + Hänger), Hauptmenü. Netplay lokal 8 Peers
  (host_relay): Intro läuft, Sprache, Zweikampf, alle 8 beigetreten (1-A..
  1-D, 2-A..2-D), Mice N Easy mit 8 Fahrern, ~2 min Vollgas; bis Tick 15292
  desync 0, core_mismatch 0, stall ok auf allen Peers. Früherer Stillstand
  bei Tick 877 nicht wieder aufgetreten. Hinweis: CDF5-Savestate-Erweiterung
  des PR kollidiert mit upstream-Master (dort CDF5 = CD-Audio-Lautstärke);
  beim Wechsel auf upstream den PR-Commit verwerfen, upstream bb487397 nehmen.
  Alter Slot-9-Savestate lädt mit dem neuen Build nicht (LOAD FAILED, wie
  schon nach früheren Code-Änderungen) → für Spieler: Savestates aus v0.1.1
  sind nach dem Update ungültig; Memory-Card-Dateien liegen getrennt
  (nicht eigens geprüft).
- 2026-12-13 – Phase 7 Punkt 4, MNG-Code: Mit tools/mung.py (BenGlut)
  DOB_BIN.MNG (32 Einträge) und SA_BIN.MNG (12) entpackt: nur Datenblöcke,
  je ein Code-Modul. Aufbau: 0x14-Byte-Kopf {0, 1, Länge, Modul-ID (DOB
  0x23…, SA 0x17…), 0}, dann MIPS-Code, Ende 0xFFFFFFFF. Im Rennen (Slot 9,
  Mice N Easy) per read_ram 6 Module im Heap gefunden (SA 00/01/02/04/05,
  DOB 06). Abgleich Wort für Wort: alle Abweichungen sind j/jal mit Ziel im
  Modul, gelinkt für Basis 0x800C9880 und auf die Ladeadresse verschoben
  (DOB 1, SA 59/39/29/52/11 Stellen, 0 Fehler); alle anderen Wörter
  dateigleich, keine HI16/LO16-Relokation. Damit wäre eine AOT-Methode
  möglich, aber nur für bekannte Heap-Platzierungen (wie
  counted_relocated_members); neue Platzierungen blieben interpretiert.
  Nutzen gering (~4k Befehle/s im Interpreter), Framework-Arbeit nötig →
  nicht umgesetzt, Entscheidung beim Nutzer.
- 2026-11-08 – Phase 7 Punkt 4 (Overlay-Abdeckung): (1) game.toml
  [game] text_size 0xBA000 → 0x60000: die EXE-Bytes enden bei 0x8006FF9C,
  darüber BSS, in das GAME.BIN/PRERACE geladen werden. Mit dem alten Wert
  hielt die statische Analyse die BSS für EXE-Code; der Stale-Text-Guard
  schickte dadurch Aufrufe in GAME.BIN an den Interpreter. (2) Dadurch
  setzte die generische Rohcode-Heuristik SCALECTR.TT/WARGAME.TT (Streckendaten,
  "MUNG") auf 0x800C452C → in aot/overlays.json generic_exclude_files.
  (3) Framework (Nutzer-OK): resolve_self_limited_jump_table akzeptiert jetzt
  auch `add` statt `addu` bei der Tabellenadresse → 6 Sprungtabellen in
  0x8001D7E0..0x8001E954 (Boden-Renderer, je 8 Fälle) nativ; Test
  computed_stride_jump_codegen erweitert (ohne Fix rot, mit Fix grün);
  ctest: 12 Fehler mit Fix gegenüber 14 im Ausgangsstand, kein neuer Fehler.
  (4) seeds/ghidra_funcs.txt: call_root 0x8001ADE0 (jal-Ziel aus Overlays,
  davor Halbwort-Datentabelle). Messung 20 s Rennen (Mice N Easy):
  vorher fallback 52997, danach 26579 Blöcke; 0x8001D800/0x8001DDD4/
  0x8001ADE0 nicht mehr interpretiert. Rest: OpenBIOS-Kernel im RAM
  (0x281C/0x357C/0xDFxx, ~3k Befehle/s) und MNG-Code im Heap (~4k Befehle/s).
  Slot-9-Savestate neu angelegt (Countdown). Warnungen im Release-Build: 35.
  Gegenprüfung: Regenerieren reproduzierbar (42 Dateien gleich); Boot,
  Sprache, Titel, Hauptmenü, Modus, Charakter- und Streckenwahl: im
  Interpreter nur OpenBIOS-Kernel 0x281C (~4k Befehle/s); Rennen mit Gas bis
  Ergebnisbildschirm (RESULTS) durchgelaufen, dort ~9k Befehle/s (Kernel +
  MNG-Code, diesmal bei 0x801AF9EC). MNG-Lader und OpenBIOS-Kernel als
  Framework-Themen geparkt (Nutzen gering).
- 2026-11-08 – Phase 7 Punkt 1 (60 fps, experimentell): Framework-
  Frame-Generation (redraw, docs/FRAME_GENERATION.md) läuft ohne Anpassung.
  Rennen flippt alle 2 VBlanks (25 Hz); auf 175 Hz 6 Zwischenbilder/Flip,
  gen ~0,26 ms, Kamera-Fit 170–290 Inlier von 230–420 Paaren, 48 s Fahrt mit
  Lenken: 0 Breaker, Spieltempo 25 Flips/s unverändert; Szenenwechsel →
  "few inliers"/"no projections" → echtes Bild (korrektes Fallback).
  Launcher-Zeile "Smooth motion" war für PSX immer versteckt → neuer
  generischer Schlüssel [video] offer_frame_generation (Nutzer-OK,
  psxrecomp lokal); game.toml setzt ihn. Spielerweg über settings.toml
  (render_thread + frame_generation) geprüft. Slot-9-Savestate nach Rebuild
  ungültig → neu angelegt (Herausforderung, Mice N Easy, Countdown).
  Offen: Netplay-Test mit ungleicher Einstellung, Widescreen-Kombination,
  Sicht-Test durch Nutzer.
- 2026-11-08 – Phase 7 Punkt 3 (Nutzer-OK für Framework-Änderung): Linux-Kit
  braucht nur noch Python 3. Ohne System-Werkzeuge bietet die Setup-Seite den
  Download von cmake-clang-v1 an (nur nach Bestätigung bzw. `ensure-toolchain`
  oder RETCOMM_TOOLCHAIN_DOWNLOAD=1; Rebuild lädt nie ungefragt). System-
  Werkzeuge haben weiter Vorrang. Framework psxrecomp 46ae0977, nebenbei
  behoben: Host ignorierte RETCOMM_TOOLCHAIN_CACHE als Ziel; Selfcheck
  toolchain_ready war unter Linux immer false; Sysroot-Build griff auf
  System-OpenSSL (openssl/evp.h fehlte) → jetzt portabler SHA-256.
  Geprüft ohne cmake/ninja/gcc im PATH: CLI ensure-toolchain + generate +
  rebuild → Spiel bootet (50 fps, kein libcrypto), Weiterleitung OK;
  Assistent-Download (C-Pfad per gdb aufgerufen) installiert in isolierten
  Cache, toolchain_ready true; vier Selfcheck-Fälle korrekt. Test
  test_setup_bios_assets an neue Regel angepasst (24+2 Tests OK).
  Offen: Klick-Test des Assistenten durch Nutzer; Kits noch nicht neu
  veröffentlicht (v0.1.0 hat den alten Stand).
- 2026-11-08 – Workflow .github/workflows/setup-kit.yml baut Linux- und
  Windows-Kit (Tag vX.Y.Z → Release, sonst Artefakt). Beide an v0.1.0;
  CI-Linux-Kit mit eigener Disc geprüft (bootet, Weiterleitung), Windows-Kit
  unter Wine bis Launcher (Toolchain-Download braucht curl.exe = Win10 1803+,
  Wine hat keins). Nutzer: "läuft gut".
- 2026-11-08 – Aufgeräumt: Testordner ~/Projects/mmr-release (Disc-Kopie,
  erzeugter Code), build-dev, Netplay-Testpeer build-release/peerB,
  __pycache__ gelöscht; Framework-Branch lokal in micro-maniacs umbenannt.
- 2026-11-08 – Veröffentlicht: Repo Taktloss/MicroManRecomp (public), Fork
  Taktloss/psxrecomp (Branch micro-maniacs). Kit-Packer im Framework
  repariert (Projektdateien, rabbitizer-Header, generated/-Prüfung);
  Kit scripts/package_setup_kit.sh: frisch entpackt → generate + rebuild
  mit eigener Disc → bootet ins Intro, Setup-EXE leitet weiter.
- 2026-11-06 – Phase 6 Nachtrag: FSR 1 ins Framework (generisch), neue
  Cull-Art sxy_read_sites + 60 Stellen in game.toml → Rand-Polygone da.
  OpenBIOS-Stempel und docs/TCP_COMMANDS.md neu erzeugt. Wartet auf OK.
- 2026-11-06 – Phase 6: Grafikoptionen geprüft, Widescreen-Mod mmr.widescreen
  gebaut, Vs-Netplay mit Widescreen desync 0. Wartet auf OK.
- 2026-11-05 – Phase 2 erledigt: Scaffold (--players 8, Netplay, OpenBIOS),
  in Projektordner verschoben, Generate (1523 Funktionen) + rebuild ok,
  Boot bis Hauptmenü per Screenshots belegt. Noch kein Commit.
- 2026-11-05 – Phase 1 erledigt: Pakete nachinstalliert, Runtime mit Vulkan
  neu gebaut, ctest 149/161 (Rest = Upstream-Drift, dokumentiert).
- 2026-11-05 – Phase 1 begonnen: Framework geklont + gebaut (Recompiler,
  OpenBIOS, Runtime), ctest 146/161. Wartet auf dnf install glibc-static glslc ccache.
- 2026-11-05 – Phase 0: psxrecomp-Doku gelesen (CLAUDE, AGENTS, CONTRIBUTING,
  GETTING_STARTED, GAME_PROJECT_SETUP, EXECUTION_MODEL, AOT_SHARDING, BUILDING,
  NETPLAY, WIDESCREEN, ENHANCEMENTS), Games-Tabelle + Websuche: kein
  Micro-Maniacs-Projekt. Nichts am Projekt geändert außer NOTES.md.
