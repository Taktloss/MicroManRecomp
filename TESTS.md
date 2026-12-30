# TESTS.md – Testcheckliste Micro Maniacs Recomp

Nach jeder Änderung, die Verhalten oder Darstellung betreffen kann, die
passenden Abschnitte durchgehen. Ergebnis kurz in NOTES.md
(Sitzungsprotokoll) festhalten. Bei Abweichungen: mit DuckStation
vergleichen und Screenshots aus docs/reference/ heranziehen.

## A – Basis (immer)
- [ ] Projekt baut ohne Fehler und ohne neue Warnungen
- [ ] Generierter Code ist unverändert reproduzierbar (Regenerieren ergibt
      keinen Diff)
- [ ] Spiel bootet bis zum Titelbild
- [ ] Hauptmenü ist bedienbar (Tastatur und Gamepad)
- [ ] git status: keine Spieldaten, Disc-Images, BIOS oder
      overlay_captures.json zum Commit vorgemerkt

## B – Spielablauf
- [ ] Einzelspieler-Rennen startet, läuft durch, Ergebnisbildschirm erscheint
- [ ] Mindestens zwei verschiedene Strecken getestet
- [ ] Waffen/Items funktionieren
- [ ] Musik und Soundeffekte laufen, kein Knacksen
- [ ] Zwischensequenzen/FMVs (falls vorhanden) laufen
- [ ] Speichern und Laden auf Memory Card funktioniert
- [ ] Kein Absturz und kein Hänger nach 15 Minuten Spielzeit

## C – Lokaler Mehrspieler
- [ ] Vs-Modus mit 2 Gamepads
- [ ] Vs Teams
- [ ] (ab Phase 5) Vs mit 3–4 Spielern per Multitap
      (2026-11-06 nur über lokales Netplay geprüft: 3, 4 und 5 Spieler,
      weitere Spieler drücken in der Figurenauswahl Start)
- [ ] (ab Phase 5) Vs mit bis zu 8 Spielern
      (entfällt: auf 5 Spieler begrenzt, zwei Multitaps lassen das Intro
      hängen – Framework-CD-Datenpfad, siehe NOTES.md)

## D – Netplay (ab Phase 4)
- [ ] Lobby erstellen und beitreten funktioniert
- [ ] Komplettes 2-Spieler-Rennen online ohne Desync
      (2026-11-06 lokal über 127.0.0.1 ok: Zweikampf Mice N Easy bis
      Siegerbild/Ergebnis, desync 0; echtes Online noch offen)
- [ ] Mehrere Rennen hintereinander ohne Desync
      (2026-11-06 lokal: 2 Rennen nacheinander, ~4 min, desync 0)
- [x] Verhalten bei Verbindungsabbruch sauber (kein Absturz)
      (2026-11-06: Gast per kill -9 beendet, Host meldet "The match ended:
      the other player left or stopped responding." und beendet sich ohne
      Absturz/Coredump)
- [ ] Logikrelevante Einstellungen werden für alle erzwungen
      (2026-11-06: Mod-Plan und BIOS-Boot-Plan werden abgeglichen, bei
      Abweichung startet die Sitzung nicht (content_mismatch); Übernahme der
      Host-Werte über die Lobby noch manuell zu prüfen)
- [ ] Unterschiedliche visuelle Einstellungen bei den Spielern verursachen
      keinen Desync
      (2026-11-06 teilweise: Host OpenGL, Gast Software-Renderer, ganzes
      Rennen desync 0; Vulkan fällt im Netplay auf Software zurück)

- [ ] (ab Phase 5) Netplay mit 3–5 Spielern ohne Desync
      (2026-11-06 lokal über 127.0.0.1, Host als Hub: 3 Spieler Rennen
      komplett, 4 Spieler Rennen komplett mit Ergebnis, 5 Spieler ~5 min;
      jeweils desync 0, core_mismatch 0; echtes Online noch offen)
- [ ] Pad 1 am Multitap reagiert (multitap_analog = false; mit true tot)

## G – Cheats (Paket mmr.cheats)
- [ ] Infinite Lives an: Leben bleiben nach verlorener Runde auf dem
      eingestellten Wert (Option "Lives")
- [ ] Secret Options an: alle 12 Einträge unter Optionen > Geheimoptionen
- [ ] Unlock All Characters an: in der Figurenwahl keine Fragezeichen, Dynamo, Roach, Toxin und Project-X wählbar und fahrbar
      (2026-12-28: ok; Dynamo allein, Project-X gegen Toxin im Netplay gefahren, Roach gegen Project-X ebenso, desync 0)
- [ ] Unlock All Tracks an: alle Strecken wählbar
      (2026-12-28: Streckenliste im Zeitfahren voll; im Netplay auf einer sonst gesperrten Strecke gefahren, desync 0)
- [ ] Alle aus: Spiel verhält sich wie das Original (Leben sinken, vier Fragezeichen)
- [ ] (ab Phase 4) Netplay: Cheat-Auswahl des Hosts gilt für alle, kein Desync
      (2026-11-06 Direktverbindung ok: gleicher Plan → Leben 5 und Maske ffff
      auf beiden Peers, desync 0; Host-Plan über Lobby noch ungeprüft)

## E – Grafik (ab Phase 6)
- [ ] Supersampling 1x / 2x / 4x: Darstellung korrekt, keine Artefakte
- [ ] geometry_correction an/aus: kein Polygonwackeln mehr, nichts kaputt
- [ ] perspective_texturing an/aus: Bodentexturen nicht mehr verzerrt
      (2026-11-06: wirkt leicht auf großen Bodenflächen, keine Artefakte)
- [ ] Dithering aus (Mod Image Filtering): Rastermuster weg
      (2026-11-06: wirkt, Vergleich vom Savestate)
- [ ] 4:3-Ausgabe bei ausgeschalteten Verbesserungen identisch zum Original
- [ ] Widescreen: keine fehlenden Objekte am Bildrand (Culling)
      (2026-11-06 Mod mmr.widescreen: nach sxy_read_sites-Fix Rand voll,
      A/B schwarzer Anteil links 22,8 % → 2,2 %; nur Mice N Easy geprüft)
- [ ] FSR 1 (Image Filtering → Upscaling): bei Internal Resolution 1x/2x
      schärfer, keine Artefakte; bei 4x inaktiv; Dithering Aus empfohlen
      (2026-11-06: 1x geprüft, live umschaltbar)
- [ ] Widescreen: Anzeigen am Bildrand (Herausforderung, Zeitfahren, Vs, Teams; 16:9 und 21:9), Countdown, Pause und die Punkteleiste
      im Zweikampf in der Mitte, 4:3 unverändert; `python3 -m unittest tools.tests.test_hud`
      (2026-12-29: ok, auch mit „Flüssigere Bewegung“; Netzspiel mit zwei Spielern desync 0; Tablet offen)
- [ ] Widescreen im Vs-Modus: verhält sich wie in NOTES.md entschieden
      (2026-11-06: Ausscheiden an der 4:3-Grenze wie Original; Netplay:
      Host-Wahl gilt für alle, beide 16:9 ganzes Rennen desync 0,
      ungleiche Wahl → Sitzung startet nicht; mit sxy_read_sites-Cull
      erneut ~4 min Vs desync 0)
- [ ] Optionen über den Launcher änderbar und gespeichert

- [ ] Smooth motion (experimentell, Render thread + Smooth motion im
      Launcher): Zwischenbilder bis zur Bildschirmrate, Spieltempo unverändert
      (Rennen 25 Flips/s), keine Breaker-Auslösungen (`frame_gen` trips 0)
- [ ] Smooth motion + Widescreen 16:9: keine Artefakte am Rand
- [ ] Netplay: nur ein Spieler mit Smooth motion → kein Desync

## H – Strecken-Editor: Hindernisse, Start und Stockwerke auf Brücken (Teil 16)
Strecke aus Blender bauen (Export → „Mod bauen“), nicht von Hand. Einzelheiten: NOTES.md, „Teil 16: Belege im Spiel“.
- [ ] Hindernis auf Platte und Rampe: hält von beiden Seiten, daneben kommt man vorbei, darunter ist es frei
      (2026-12-25: RATMAZE1, FIGEIGHT, RAMPSTEP ok; ein ungeklärter Ausreißer auf RAMPSTEP)
- [ ] Hindernis unter der Brücke: oben frei, unten hält es, auch bei Sprüngen
      (2026-12-25: RATMAZE1, FIGEIGHT, RAMPSTEP ok)
- [ ] Originalwand unter einer hohen Brücke: oben frei, unten und neben der Brücke hält sie
      (2026-12-25: nur RATMAZE1)
- [ ] Hindernis ragt neben der Brücke hervor: Hinweis beim Bauen; an der Kante geteilt hält es Sprünge auf
      (2026-12-25: RATMAZE1, gerade und schräge Kante ok)
- [ ] Zwei Stockwerke: beide Ebenen und den Boden darunter fahren, Sprung darunter, Sturz von oben
      (2026-12-25: RATMAZE1, FIGEIGHT ok; Naht bekannt)
- [ ] Start auf Platte, Rampe und oberem Stockwerk: 5 Figuren stehen, Runden zählen für alle gleich
      (2026-12-25: RATMAZE1, FIGEIGHT ok; oberes Stockwerk nur RATMAZE1)
- [ ] Start hinter Punkt 0: Hinweis beim Bauen
- [ ] Runden des Spielers zählen nach geänderter Fahrlinie (Knopf und von Hand), auf der Linie und etwas daneben,
      im Rennen und im Zeitfahren
      (2026-12-26: RATMAZE1 ok, auch auf der anderen Seite des Hindernisses; RATMAZE2 und JAP nicht belegt)
- [ ] Rivalen fahren mit Umweg am Hindernis vorbei, auch auf der Brücke; keiner hängt
      (2026-12-26: RATMAZE1, FROZENPO, FLYONBEE ok); auf der Brücke fallen Rivalen,
      wenn neben ihr ein Spalt zur Straßenwand bleibt
- [ ] Rivalen treffen die Rampe; keiner hängt unter der Brücke
- [ ] Netplay, einer oben, einer unten: Prüfsummen gleich, Rollback und Delay
      (2026-12-25: FIGEIGHT, 2 Spieler ok; ohne echtes Zurückspulen)
- [ ] Alte Projekte ohne Hindernis unter einer Fläche und ohne geänderte Linie bauen bytegleich

## I – Strecken-Editor: ganz neue Strecken (Teil 17)
Strecke mit „Neue Strecke …“ in Blender oder mit `mmtrack new` anlegen, eigene Speicherkarte benutzen. Einzelheiten: NOTES.md, „Teil 17“.
- [ ] Oval unverändert bauen und ein Rennen fahren: Runden zählen, niemand scheidet aus
      (2026-12-27: alle fünf Vorlagen ok, mit `pack` gebaut)
- [ ] In Blender anlegen, verformen, „Mod bauen“, dann fahren
      (2026-12-27: ohne Maus gebaut ok; so gebautes Paket nicht gefahren)
- [ ] Verformte Straße innen, in der Mitte und außen abfahren, je zwei Runden: Jede Runde zählt
      (2026-12-27: Stand 2d37a79 fehlerhaft in Spur 0,55 von str70; mit f4c01c8 ok, 5 Fahrten zu je 3 Runden)
- [ ] Hügel und Kuppen: niemand hängt oder scheidet aus; Hinweis beim Bauen bei mehr als 15° Knick
      (2026-12-27: bis 30° ok)
- [ ] Hindernis am Hang und über einer Naht: hält von allen Seiten, Rivalen kommen mit Umweg vorbei
      (2026-12-27: ok; eine Seite eines Hindernisses nicht gefahren)
- [ ] Wand aus: Sturz auch von der höchsten Stelle endet im Netz, die Figur steht nach etwa 2 s wieder auf der Straße
      (2026-12-27: Hügel 1800 hoch ok)
- [ ] Zeitfahren Turnier: Zielzeit wird angezeigt, Geist fährt auf der Linie; Zeitfahren Rennen: Geist da, nur Rekord
      (2026-12-27: große Strecke und SK8BOARD ok)
- [ ] Kameraflug vor dem Rennen: Straße im Bild, kein Ruck
      (2026-12-27: nur als Bildfolge auf der großen Strecke)
- [ ] Zweikampf mit 5 Figuren bis zum Sieger, gemeinsames Rücksetzen landet auf der Straße
      (2026-12-27: große Strecke ok)
- [ ] Netplay, Rollback und Delay: Prüfsummen gleich
      (2026-12-27: 2 Teilnehmer auf einem Rechner ok; ohne echtes Zurückspulen)
- [ ] Fahrlinie von Hand ändern, dann die Straße verschieben oder umdrehen: Der Build meldet es
      (2026-12-27: ok seit f4c01c8, Umdrehen wird abgelehnt)
- [ ] Falsche Straße (zu eng, zu schmal, zu steil, zu nah): Meldung mit Ort, nichts wird geschrieben
      (2026-12-27: ok)
- [ ] Projekte ohne `strasse` bauen bytegleich
      (2026-12-27: 41 Exporte und 271 Ordner ok)

## J – Strecken-Editor: eigener Editor im Browser (Teil 18)
- [ ] `node tools/mmtrack/tests/browser_smoke.mjs <cue>`: letzte Zeile `BROWSER OK`
- [ ] Sprachen (Teil 27): im ersten Fenster und oben rechts umschalten, in jeder der fünf Sprachen Knöpfe, Werte rechts und eine
  Fehlermeldung ansehen; Ungespeichertes und „Rückgängig“ bleiben, nach Neustart gilt die Sprache noch
- [ ] Neue Texte: `python3 -m unittest discover -s tools/mmtrack/tests -p test_sprache.py` nennt, was in einer Sprache fehlt
      (2026-12-27: ok; Reaktion beim Ziehen 17 ms, bei Länge 139 564 19 ms)
- [ ] `node --test tools/mmtrack/tests/js/*.mjs`
      (2026-12-27: 13 von 13)
- [ ] `Strecken-Editor.desktop` im Dateimanager, auch aus einem Ordner mit Leerzeichen
      (2026-12-27: mit `gio launch` und `kioclient` ok; nicht per Doppelklick)
- [ ] Strecke mit Hügeln zeichnen, „Fahren“, drei Runden: Runden zählen, niemand scheidet aus
      (2026-12-27: Mice N Easy mit Rivalen und Blueprint Sprint im Zeitfahren ok, unsichtbar gefahren)
- [ ] Danach sind Mods, Einstellungen und Speicherkarten des Spiels unverändert
      (2026-12-27: ok; nur der `cache` wuchs um 8 Dateien)
- [ ] Spielfenster schließen: Das Testspiel endet, „Fahren“ geht wieder
      (2026-12-27: ok)
- [ ] In Blender öffnen und ohne Änderung exportieren: beide Dateien bytegleich; Straße in Blender ändern: Der Editor sagt es
      (2026-12-27: ok)
- [ ] Straße im Editor ändern, dann aus der noch offenen Blender-Datei schreiben: Blender fragt, Abbrechen lässt die Datei stehen
      (2026-12-27: im Blender-Kurztest ok; Fenster unsichtbar geöffnet und als Bild angesehen)
- [ ] Unter Windows starten, bauen, fahren
      (nicht geprüft)
- [ ] Streckenauswahl (Teil 19): Name eintippen, eigenes Bild wählen, zurück zum gezeichneten, Rückgängig; zu langer Name: Meldung
      (2026-12-27: im Browser-Test ok; Dateiauswahl des Browsers nicht von Hand bedient)
- [ ] Fünf Pakete zugleich, je Vorlage eins: Jede zeigt eigenen Namen, Bild und Umriss, die übrigen 36 Einträge sind original
      (2026-12-27: Herausforderung und Zeitfahren ok, unsichtbar angesehen)
- [ ] Ein Rennen auf so einer Strecke; danach Pakete aus: Originalnamen und -bilder
      (2026-12-27: Blade Runners und Blueprint Sprint, je 5 Figuren, 3 Runden, 0 ausgeschieden)
- [ ] Neue Strecke fahren und an die hintere Wand laufen (Gerade, Kurve, Hang): Die Figur bleibt ganz zu sehen
- [ ] 3D-Vorschau (Teil 20): umschalten, ziehen, drehen, Punkt in 3D wählen, Fahrt mit Start, Pause, Regler und 3×; Browser ohne 3D: Hinweis, 2D geht
      (2026-12-27: im Browser-Test ok; Reaktion mit Vorschau 18 / 27 ms, bei Länge 139 564 23 / 28 ms; ohne Grafikkarte gemessen)
- [ ] Strecke mit Hügel: Bild der Fahrt neben einem Bild derselben Stelle im Spiel
      (2026-12-27: drei Stellen deckungsgleich; alle 544 Wandecken stehen so in der gebauten `.GT`)
- [ ] Hindernisse (Teil 21): setzen (Knopf und Taste H), ziehen, drehen, an den Kanten ziehen, Zahlen und Farbe rechts, Strg+D, Entf, Rückgängig; in 3D anklicken
      (2026-12-27: im Browser-Test ok)
- [ ] Hindernis über den Rand und mitten auf eine schmale Straße: rot, Text unten, „Bauen“ gesperrt; danach verschieben: geht wieder
      (2026-12-27: im Browser-Test ok)
- [ ] Strecke mit Hügel und fünf Hindernissen fahren: Rivalen fahren vorbei, Figur an vorderer Wand und an Hindernissen zu sehen, auch im Zweikampf
      (2026-12-27: ein Rennen mit 5 Figuren und ein Match ok, unsichtbar gefahren)
- [ ] Brücken (Teil 22): Straße über sich selbst ziehen, „Brücke bauen“, Kreuzung anklicken, tauschen, Hindernis oben und unten, Strg+Z bis zum Anfang, speichern und neu öffnen
      (2026-12-28: im Browser-Test ok; Reaktion auf der Acht 38 / 41 ms, bei Länge 133 374 mit drei Kreuzungen 50 / 74 ms; ohne Grafikkarte gemessen)
- [ ] Acht mit je einem Hindernis oben und unten und Strecke mit zwei Kreuzungen fahren: niemand scheidet an der Brücke aus, jede Runde zählt
      (2026-12-28: je ein Rennen von 75 s mit 5 Figuren ok, unsichtbar gefahren)
- [ ] Netplay auf der Acht: beide fahren über und unter der Brücke, kein Desync
      (2026-12-28: zwei Teilnehmer auf einem Rechner, 60 s Zweikampf, je zweimal oben und unten, desync 0)
- [ ] Sammlung (Teil 28): in jeder Sprache öffnen, jede Art anklicken, je ein Bild für Boden, Wand, Hindernis, Haus und Baum nehmen; bauen und mit HD-Texturen fahren
- [ ] Deko (Teil 23): jedes Teil setzen, ziehen, drehen, verdoppeln, löschen; Muster, eigenes Bild und Textur des Spiels wählen, Strg+Z bis zum Anfang, speichern und neu öffnen
      (2026-12-28: im Browser-Test ok; Reaktion mit 100 Teilen 38 / 41 ms, bei Länge 139 564 44 / 60 ms; ohne Grafikkarte gemessen)
- [ ] Zwei geschmückte Strecken fahren (Mice N Easy mit Mustern und eigenem Bild, Blade Runners mit Texturen des Spiels): niemand scheidet aus, jede Runde zählt, Vorschau und Spiel gleich
      (2026-12-28: je ein Rennen von 60 s mit 5 Figuren ok, je drei Stellen verglichen, unsichtbar gefahren)
- [ ] Netplay auf der geschmückten Strecke: kein Desync
      (2026-12-28: zwei Teilnehmer auf einem Rechner, 60 s Zweikampf, desync 0)
- [ ] Strecke des Spiels umbauen (Teil 24): anlegen, Hindernis setzen, ziehen, drehen, Haus setzen, Boden gegen Gras tauschen, Strg+Z bis zum Anfang, speichern, neu öffnen, bauen; danach eine eigene Strecke öffnen, alle Werkzeuge sind wieder da
      (2026-12-28: im Browser-Test ok; Reaktion mit 20 Hindernissen und 50 Teilen 37 / 77 ms, auf ausgelastetem Rechner ohne Grafikkarte gemessen)
- [ ] Zwei Umbauten fahren (Blade Runners mit Gras, Problem Attic): Hindernisse ohne Hinweis zur Linie setzen, die Computerfahrer kommen herum, jede Runde zählt, Vorschau und Spiel gleich
      (2026-12-28: je ein Rennen von 60 s mit 5 Figuren; Blade Runners fast wie das Original, auf Problem Attic einzelne Stürze und Hänger; unsichtbar gefahren)
- [ ] Beispiele (Teil 27): „Öffnen“, je ein Beispiel anklicken; es öffnet sich als Kopie, lässt sich bauen und fahren; ein zweites Mal heißt sie „… 2“
- [ ] Eigener Name des Umbaus steht im Spiel, das Bild des Originals bleibt
      (2026-12-28: Name im Zweikampf gesehen)
- [ ] Netplay auf einem Umbau: kein Desync
      (2026-12-28: zwei Teilnehmer auf einem Rechner, Mice N Easy, 60 s Zweikampf, desync 0)
- [ ] Umbau, der den 8-MB-Modus braucht (Hoops-a-daisy): startet und lässt sich fahren
      (2026-12-28: startet und lädt bis zur Kamerafahrt, nicht gefahren)
- [ ] Vorschau mit echter Grafikkarte im eigenen Browser

- [ ] „Fahren“ (Teil 25): das Spiel startet ohne Tastendruck auf der Strecke, danach Quit Game → Hauptmenü und ein zweites Rennen von Hand
      (nicht geprüft)

- [ ] Eigene Bilder in HD (Teil 25): „Fahren“ und ein installiertes Paket zeigen sie scharf, ohne HD Textures in Originalgröße
      (2026-12-28: Burg mit „Fahren“-Testordner: 114 von 114 Bildern geladen und gezeichnet, keins doppelt)
- [ ] Belag wechselt am gewählten Punkt, Vorschau und Spiel gleich; Rennstrecke und Landstraße sitzen an den Rändern
      (2026-12-28: Burg mit Pflaster, Holz und Weg; Probestrecke mit Kreuzung)
- [ ] Rennen auf der Burg mit fünf Figuren
      (2026-12-28: 60 s, niemand ausgeschieden)
- [ ] Netplay auf einer Strecke mit eigenen Bildern: einer mit HD, einer ohne
      (2026-12-28: Zweikampf auf der Burg, zwei Teilnehmer auf einem Rechner, desync 0, 142 von 142 Prüfsummen gleich)

## M – Eigene Strecken neben den Originalen (Teil 28)
- [ ] Zeitfahren: L1/R1 wechselt die Seite, Hinweis oben rechts, nur belegte Punkte wählbar, zurück auf die alte Strecke
      (2026-12-29: ok, zwei Strecken)
- [ ] Rennen auf der eigenen Strecke bis ins Ziel: neuer Rekord dort, Rekord und Bestzeit des Originals unverändert, danach wieder auf der eigenen Strecke
      (2026-12-29: ok)
- [ ] Neu starten und beenden im Pausenmenü (2026-12-29: ok)
- [ ] Zweikampf auf der eigenen Strecke, Sieg oder Niederlage steht nicht beim Original
      (2026-12-29: Niederlage gegen den Computer ok; Sieg und Medaille eines Spielers mit Namen offen)
- [ ] Eigene Strecke, Pause, „Spiel beenden“, Hauptmenü: Zeitfahren zeigt wieder die Originale, Zeitfahren-Rekorde nur Originale
      (2026-12-29: ok; ein Rekord auf der Strecke der Vorlage selbst war dabei nicht vorhanden)
- [ ] Keine eigene Strecke unter Mods eingeschaltet: kein Hinweis, L1/R1 ohne Wirkung (2026-12-29: ok)
- [ ] Herausforderung: keine zweite Seite, kein Hinweis (2026-12-29: ok)
- [ ] Netplay: beide Spieler schalten um, Rennen (2026-12-29: Zweikampf, zwei Teilnehmer auf einem Rechner, desync 0)
- [ ] Zwei eigene Strecken mit derselben Vorlage (2026-12-29: ok, eigener Name, eigenes Bild, eigener Rekord)
- [ ] Überschrift in allen fünf Sprachen, 4:3 und Breitbild (2026-12-29: ok)
- [ ] „Fahren“ im Editor startet direkt auf der eigenen Strecke (2026-12-29: ok)
- [ ] Eigene Strecke, freies Zeitfahren, eine Runde, Spiel hart beenden, neu starten: Rekord in der Streckenauswahl, Geist fährt die gespeicherte Runde;
      langsamere Runden ersetzen weder Geist noch Datei (2026-12-29: ok, Tortenschlacht, Rekord 31,20 → 25,04)

## L – Intro überspringen
- [ ] „Skip Intro“ an, Sprache Deutsch: nach dem Copyright-Bild ohne Tastendruck ins deutsche Hauptmenü
- [ ] „Ask in the game“: die Flaggen kommen wie bisher
- [ ] Netplay mit eingeschaltetem „Skip Intro“: Filme laufen, kein Desync

## K – HD-Texturen
- [ ] Launcher: Karte „Quick Mods“ zeigt HD Textures (schmales Fenster: scrollen), unter Mods stehen Off/2x/4x; Wahl bleibt nach Neustart
      (2026-12-27: ok bei 1100, 1400 und 1700 Breite, unsichtbar bedient)
- [ ] Vorspann unverändert, Menüs und Rennen glatter, keine Säume
      (2026-12-27: Mice N Easy 45 s, eigene Strecke 24 s, auf Standbildern ok; Bewegung im Rennen vom Nutzer am 2026-12-27 für gut befunden; Figuren in der Auswahl wirken hell: gleich in PCSX-Redux, also Original)
- [ ] Ein und aus im gleichen Rennen: keine zusätzlichen Aussetzer
      (2026-12-27: 6 Läufe mit 4x: ein Aussetzer von 83 ms im ersten Lauf nach dem Einschalten; 6 Läufe ohne: keiner)
- [ ] Zehnmal umschalten im laufenden Spiel (`hd_textures`, `enlarge`): kein Hänger
      (2026-12-27: ok, längste Antwort 0,01 s)
- [ ] Spielstand laden und zurückspulen: Bild danach wieder vergrößert
      (2026-12-27: ok; direkt nach dem Zurückspulen kurz ein grobes Bild aus dem Schnappschuss)
- [ ] Eigenes Bild in `replacements` hat Vorrang, der Rest wird weiter vergrößert
      (2026-12-27: 64 eingefärbte Bilder ok)
- [ ] Zusammen mit Smooth motion
      (2026-12-27: ok, simulierte 175 Hz)
- [ ] Netplay: einer 4x, einer Off: Start klappt, Prüfsummen gleich
      (2026-12-27: Rollback, Vs auf Mice N Easy, 248 von 248 Prüfzeilen gleich, desync 0;
      mit 60 ms Verzögerung je Richtung 306 von 306; Rollback mitten im Rennen kam nicht vor)
- [ ] Mit Texturfilter (Image Filtering: Bilinear oder xBR): kein dunkler Rand an Ausschnitten
      (2026-12-27: Grafiktest ok, Bilinear im Netplay-Rennen auf Standbildern ok)
- [ ] F4 im Rennen: wechselt sofort zwischen HD und Original, Einblendung oben links, auch beim Gedrückthalten nur einmal
      (2026-12-28: fünfmal im echten Fenster ok, Gedrückthalten ok)
- [ ] F5 und Shift+F5 im Rennen, auch nach einem Neustart des Programms: Anzeigen und Porträts bleiben scharf (2026-12-28: ok)
- [ ] F4 aus, Strecke wechseln, F4 an: sofort alles scharf (2026-12-28: ok)
      (2026-12-28: ok in derselben Sitzung; nach einem Neustart erst wieder, wenn das Spiel die Bilder neu lädt)
- [ ] Anzeigen im Rennen scharf (Namen, Uhr, Plätze, Energie, GO!), Porträts nach `tools.anzeigen.eigene`
      (2026-12-28: Einzelrennen und Vs auf Standbildern ok)
- [ ] Netplay: einer schaltet im Rennen dauernd um
      (2026-12-28: 31-mal, desync 0, core_desync 0)
- [ ] Nach dem Spielen ohne „Dump textures“ liegt nichts Neues in `mods/texture-packs`
      (2026-12-27: ok, 0 Dateien)

- [ ] Eigene Flugstrecke (Vorlage Apiary Japery): Runden zählen, Abkürzen und Hinausfliegen scheidet aus, Computerfahrer umfliegen Hindernisse
      (2026-12-29: ok, Einzelrennen und Vs-Netplay, desync 0)

## R – Eigene Räume und Möbel (Teil 31)
- [ ] Umgebung „Eigener Raum“, je einmal Garten, Küche, Kinderzimmer: in 2D und 3D zu sehen, ein Schritt für „Rückgängig“
- [ ] Möbel setzen, stapeln, ziehen, drehen, an die Wand, Bild wechseln, verdoppeln, löschen, speichern und wieder öffnen
- [ ] Je fertigem Raum ein Rennen: kein schwarzes Loch, Möbel richtig herum und richtig verdeckt, niemand scheidet deswegen aus
      (2026-12-29: alle drei ok, je 17 s)
- [ ] Kameraflug vor dem Start, HD und F4, eine zweite Vorlage
- [ ] Netplay auf einer Strecke mit Möbeln: `desync 0`
      (2026-12-29: ok, Zweikampf in der Küche, einer mit HD, einer ohne)

## J – Jetski-Strecken (Teil 32)
- [ ] „Neue Strecke“, Vorlage Jet Set Go! (Jetski): Hinweistext erscheint, die Strecke beginnt als Wasserkanal, Farben gehen
- [ ] Beispiel „Palmenbucht“: Rennen mit fünf Figuren, Kielwasser da, Runden zählen, niemand scheidet aus (2026-12-29: ok)
- [ ] Hindernisse auf dem Oval: Computerfahrer fahren weiche Bögen (2026-12-29: 10 bis 15 s je Runde nach der Uhr des Spiels, vorher 15 bis 20 s)
- [ ] Netplay zu zweit: `desync 0` (2026-12-29: ok auf der Palmenbucht)
- [ ] Zeitfahren mit Geist (2026-12-30: ok auf der Palmenbucht, zwei Runden, eigene Bestzeit wird zum neuen Geist)
- [ ] Alte Vorlagen und Beispiele bauen dieselben Bytes wie vorher (2026-12-29: 13 von 13 gleich)

## N – Startmenü und Menü im Spiel (Teil 27)
- [ ] `cmake -S menu/tests -B build/menutest-ctest && cmake --build build/menutest-ctest && ctest --test-dir build/menutest-ctest`: alles grün
      (2026-12-29: 6 von 6)
- [ ] Jede Seite nur mit Tastatur und nur mit Gamepad; Maus im breiten Fenster (Tastatur 2026-12-29 ok; Gamepad nur im Test, nicht mit echtem Gerät)
- [ ] Spielen, F10, Hauptmenü, wieder Spielen, dreimal; Neu starten landet im Spiel; Beenden beendet (2026-12-29: ok)
- [ ] F10 im Rennen hält an; Taste beim Schließen gehalten: kommt erst nach dem Loslassen im Spiel an (2026-12-29: ok)
- [ ] Netzwerkrennen: F10, dann Esc zwei Sekunden halten: Rennen läuft weiter (2026-12-29: ok, `desync 0`)
- [ ] Im Spiel erst Schärfe, dann VSync ändern: Schärfe bleibt; Vollbild ändern, Hauptmenü: Wert steht noch da (2026-12-29: ok)
- [ ] Maus über die Einträge links: der grüne Knopf wandert mit, die Seite öffnet erst der Klick (2026-12-29: ok)
- [ ] Knöpfe unten rechts mit der Maus: „Zurück“ und der Hauptschritt (Ordnerseite 2026-12-31 ok; Abbrechen beim Laden offen)
- [ ] Mausrad in langer Liste: nach unten drehen geht nach unten und bleibt dort (2026-12-29: ok im Test)
- [ ] Schärfe und Lautstärke im Rennen: wirken sofort und stehen nach einem Neustart noch da (2026-12-29: Schärfe ok, Lautstärke wird gespeichert)
- [ ] Eigene Strecken: `.psxmod` nur mit Tasten hinzufügen, einschalten, zweite Seite der Streckenwahl (2026-12-29: ok bis zum Laden des Pakets)
- [ ] Ohne gewählte Disc beginnt die alte Ersteinrichtung; `MMR_ALTES_MENUE=1` zeigt überall das alte Menü (2026-12-29: Ersteinrichtung ok)
- [ ] Netzwerkspiel, alte Tastenbelegung und alte Einstellungen öffnen und mit „Zurück“ verlassen; Fenster dort schließen beendet
- [ ] Netplay-Rennen, einer öffnet das Menü und stellt um: Spiel läuft weiter, `desync 0` (2026-12-29: ok)
- [ ] „Flüssigere Bewegung“ vor dem Start an: `frame_gen` active 1; im Spiel aus und an wirkt sofort; ohne Render thread gestartet steht „Gilt ab dem nächsten Start“ da,
      im Netzwerkspiel ausgegraut (2026-12-29: ok, Netzwerkspiel nur im Menütest)
- [ ] Einstellungen, Bild: HD-Vorschau folgt dem Schalter und „Texturen vergrößern“, vor dem Start und im Spiel (2026-12-29: ok)

## A – Android-App (Teil 30)
- [ ] `python3 -m unittest tools.tests.test_android_app` (2026-12-29: 35 von 35) und `ctest` wie in N (7 von 7)
- [ ] Bauen, mittendrin abbrechen, neu bauen, nur mit Tasten (2026-12-29: ok); Menü hart beendet: kein Compiler läuft weiter, alte App ganz (ok)
- [ ] „Nach Download kopieren“: Größe auf dem Gerät gleich (2026-12-29: ok im Emulator)
- [ ] Erster Start packt aus, dann Intro, Menüs, Rennen; Farben wie am PC (2026-12-29: ok im Emulator)
- [ ] Zurück-Taste öffnet das Menü, Hintergrund und zurück: Ton aus und an, Bild da (2026-12-29: ok im Emulator)
- [ ] „Disc getrennt“: App fragt danach, lehnt eine falsche Datei ab, nimmt beide Spuren zusammen, Rennen läuft (2026-12-29: ok im Emulator)
- [ ] Fenster während des Bauens schließen: Frage, „Esc“ baut weiter, zweites Schließen bricht ab, alte App bleibt (2026-12-29: ok)
- [ ] Andere Disc wählen, ohne Spielen beenden: beim nächsten Start ist sie noch gewählt (2026-12-29: ok)
- [ ] Neue App über die alte: Spielstände und Einstellungen bleiben (2026-12-29: ok im Emulator)
- [ ] Startseite: mit Finger und Gamepad alles erreichbar, sieht aus wie das Menü am PC (2026-12-29: ok im Emulator)
- [ ] Sammelpaket und kaputte Datei zusammen hinzufügen: Strecken da, Meldung zur anderen; aus- und einschalten, löschen (2026-12-29: ok im Emulator)
- [ ] Hinzugefügte Strecke im Zeitfahren auf der zweiten Seite, in HD (2026-12-29: ok im Emulator, Tortenschlacht)
- [ ] Neue App über die alte: hinzugefügte Strecken bleiben (2026-12-29: ok im Emulator)
- [ ] Auf einem echten Gerät: Tempo, Ton, Gamepad vor und nach dem Start, sperrt es die Installation?
- [x] Ein Rennen auf einem echten Gerät ohne Tonaussetzer, Mice N Easy und eine eigene HD-Strecke (gemessen 2026-12-29, 0 Lücken; Höreindruck offen)
- [ ] Codemasters-Film und Intro laufen auf einem echten Gerät ohne Flackern und ohne doppelte Bilder (Korrektur 2026-12-29, Bestätigung offen)

## F – Performance
- [ ] Volle Bildrate im Rennen (50 Hz PAL bzw. 60 Hz NTSC)
- [ ] Keine Ruckler beim Laden neuer Bereiche (Overlays)
- [ ] Anteil Interpreter vs. nativ notiert (Ziel: Interpreter möglichst leer)

## Speicher für HD-Bilder und Rekord eigener Strecken
- [x] PC, Skatepark, drei Runden: `gl_bytes` aus `{"cmd":"hd_textures"}` bleibt stehen (2026-12-29: 162 MB)
- [x] Tablet, Skatepark, drei Runden: gleich flüssig in Runde 1 und 3 (2026-12-29)
- [ ] Tablet, Skatepark, drei Runden: „Gfx dev“ wächst nicht weiter
- [x] Schnelle Runde fahren, Rennen abbrechen: Die Auswahl zeigt den neuen Rekord (2026-12-29)

## Weiterspielen (automatisches Speichern)
- [x] PC: Im Rennen F10, Beenden, neu starten, „Weiterspielen“: dieselbe Stelle, angehalten im Menü (2026-12-29)
- [x] PC: Fenster mitten in der Fahrt schließen, neu starten: ebenso; eigene Plätze unverändert (2026-12-29)
- [x] PC: Beschädigter oder fremder Stand: Meldung, das Spiel startet normal; „Intro überspringen“ geht weiter (2026-12-29)
- [x] Tablet: Im Rennen auf eine andere App wechseln, das Spiel beenden, neu starten: „Weiterspielen“ steht oben und geht (Nutzer, 2026-12-29)
- [ ] Netzwerkspiel: Es wird nichts gespeichert, desync 0

## Textseiten mit HD-Texturen
- [x] PC, Memoiren: 6 Aufträge je Bild (`batch_sites`), Schrift in HD (2026-12-29)
- [x] PC, Akten der Figuren (ab Seite 4): höchstens 12 Aufträge je Bild, Bild unverändert (2026-12-29)
- [x] Tablet, Memoiren bis zu den Akten der Figuren: Ton ohne Haken (Nutzer, 2026-12-29; Bilder je Sekunde nicht gemessen)

## Warten auf das nächste Bild überspringen (`idle_skip_poll_sites`)
- [x] PC, Rennen: `{"cmd":"idle_skip"}` zählt Sprünge bei 0x80048180, Spiel-Thread braucht deutlich weniger (2026-12-29: 39 % → 18 %)
- [x] Entwicklerbau: gleicher Stand, gleiche Tasten, `frame_fingerprint` mit und ohne gleich bis auf `sp`/`sc` (2026-12-29)
- [x] Tablet, Skatepark, drei Runden: Spiel-Thread 45–55 % eines Kerns (2026-12-29)
- [ ] Tablet, Skatepark, drei Runden: Ton ohne Aussetzer
- [ ] Netzwerkspiel: „idle_skip forced off“ im Protokoll, desync 0

## Strecken-Editor: Modi

- [x] `MMTRACK_TEIL=modi node tools/mmtrack/tests/browser_smoke.mjs <cue>`: letzte Zeile `BROWSER OK` (2026-12-29)
- [ ] Umschalten zwischen Einfach, Normal und Experte: Titel zeigt kein „nicht gespeichert“, Rückgängig bleibt, wie es war
- [ ] Wandhöhe in Experte ändern, auf Einfach schalten: Unten im Panel steht, dass sie in Experte sichtbar ist
- [ ] In Einfach bei zwei Böden im Wechsel einen wählen: Beide werden ersetzt, Strg+Z holt beide zurück
- [ ] Editor neu starten: Der gewählte Modus ist noch da
- [ ] „Als Datei“ drücken, die `.psxmod` aufs Tablet kopieren, dort unter „Eigene Strecken“ hinzufügen, einschalten und fahren
- [ ] Datei mit mehreren Strecken: am Tablet und am PC hinzufügen, eine ausschalten, zwei fahren, am Tablet das ganze Paket löschen

## Strecken-Editor: Halfpipe

- [x] `python3 -m unittest tools.mmtrack.tests.test_halfpipe` und alle Editor-Tests (2026-12-30)
- [x] `MMTRACK_TEIL=rest node tools/mmtrack/tests/browser_smoke.mjs <cue>`: Form wählen, Zahlen ändern, zurück; `BROWSER OK` (2026-12-30)
- [x] Fünf Figuren auf Gerade, Kurve, Berg ohne Wände: niemand scheidet aus, Runden zählen (2026-12-30, versteckt gefahren)
- [x] Netzspiel zu zweit: `desync` 0; Zeitfahren mit Geist (2026-12-30)
- [ ] Von Hand fahren: Seiten hoch und herunter, Gefühl, Kamera
- [ ] Ohne Wände über den Rand springen
- [ ] Halfpipe auf Jetski-Vorlage

## Original und Enhanced
- [x] Menütests (`menu/tests`): Zeile „Modus“, graue Zeilen, „Beste Einstellungen nehmen“, erster Start (2026-12-30)
- [x] Im Rennen F3: Bild 4:3, 1x, ohne HD; noch einmal F3: alles wie vorher; 20-mal schnell hintereinander (2 Strecken, 2026-12-30)
- [x] Ganz neu, ohne eigene Einstellungen: startet in Enhanced mit den empfohlenen Werten (2026-12-30)
- [x] „Original“ im Startmenü wählen, spielen, F3 im offenen Menü, zurück ins Hauptmenü (2026-12-30)
- [x] Netzwerkspiel: einer schaltet im Rennen dauernd um, desync 0, Bildformat bleibt (2 Spieler auf einem PC, 2026-12-30)
- [ ] Echtes Gamepad: Select + rechter Stick
- [ ] Hören: „Besserer Klang“ geht beim Umschalten ohne Knacken aus und an

## Erster Start und Last der Einstellungen
- [x] Menütests (`menu/tests`): Schritte des ersten Starts, Fehler, falsche Disc, zweimal drücken zum Abbrechen; Last je Einstellung; Bilder in fünf Sprachen (2026-12-30)
- [x] Ohne Werkzeug gestartet: Seite erscheint, kaputte `.zip` gewählt: Fehler steht auf der Seite, erneut wählbar (2026-12-30)
- [x] Neu entpackte Download-Version (Linux): Disc wählen, bauen, Spiel startet von selbst neu (2026-12-30)
- [x] Bau mittendrin beenden, neu starten: Einrichtungsseite kommt wieder und baut fertig (2026-12-31)
- [x] AppImage (`scripts/build_appimage.sh`): erster Bau, zweiter Start ins Hauptmenü, Start mit altem `.appimage-kit`: baut neu, Spielstände und Einstellungen bleiben (2026-12-31)
- [x] AppImage: Ordner wählen, zweiter Start fragt nicht, Ordner fehlt: Hinweis und neue Wahl (2026-12-31)
- [ ] AppImage: anderes Laufwerk wählen und dort bauen, verschobener Ordner mit `--choose-folder`
- [ ] Werkzeug aus dem Netz holen (Windows)
- [ ] Mit echtem Gamepad durch den ersten Start
- [x] AppImage: Ordner auf der Seite des ersten Starts ändern; älteres AppImage startet das neuere Spiel (2026-12-31)

## Gamepad und Tastatur
- [x] Spieler 1 auf Tastatur, im Spiel abwechselnd Gamepad und Tastatur: beides wirkt sofort (virtuelles Gamepad, 2026-12-31)
- [x] Gamepad im Startmenü benutzt: gehört Spieler 1; Spieler 2 hat ein Gamepad: Spieler 1 bekommt es nicht (virtuell, 2026-12-31)
- [x] F10, „Hauptmenü“: Programm startet neu, „Weiterspielen“ ist da (2026-12-31)
- [ ] Dasselbe mit echten Gamepads, auch während des Rennens an- und abstecken

## Weiche Schatten und Rennergebnis (nach 0.2.7)
- [x] Framework: Tiefe mit mehreren HD-Texturen in einem Auftrag, beide Arten der Bündelung; ohne die Korrektur rot (2026-12-31)
- [x] Im Spiel mit HD-Texturen: Schatten an Figuren, Brunnen, Scherben; Anzeigen und Schrift unverändert; F3 aus und an (2026-12-31)
- [x] Menütests: Zeile da, „Beste Einstellungen“ schaltet sie ein (2026-12-31)
- [x] Rennergebnis in 16:9 ohne Schleier (2026-12-31)
- [x] Heller, flacher Boden (Mice N Easy) in 1080p und 4K, 4-fach und 8-fach: keine waagerechten oder senkrechten Streifen; in 0.2.8 waren sie da (2026-12-31)
- [ ] Stärke im Spielmenü umstellen; geteilter Bildschirm; Windows
- [x] Netzwerkspiel (Challenge, 2 Spiele auf einem PC, eines mit und eines ohne Schatten) bis ins Rennergebnis: `desync` 0 nach 18251 Takten (2026-12-31)
- [ ] Mit den Augen: Stärke „Normal“ angenehm?

## V – App für die VR-Brille (nur Zweig `vr`)
- [ ] `python3 -m unittest tools.tests.test_android_app` und die Menütests (Seite „Android-App“, Zeile „Gebaut für“) (2026-12-30: ok)
- [ ] `tools/android_app.py build … --vr yes` baut `MicroManiacsVR.apk`, die App fürs Tablet daneben bleibt, wie sie war
- [ ] Erster Start in der Brille: entpackt sich von selbst, dann das Spiel auf der Leinwand, das Menü öffnet sich einmal (2026-12-30: Auspacken und Start im Emulator ok, ohne Brille als flaches Bild)
- [ ] Menü: linke Menütaste halten; 3D-Tiefe, Größe und Abstand wirken sofort und bleiben nach einem Neustart
- [ ] Mitten im Rennen zur Startseite der Brille, App neu öffnen: geht dort weiter; „Neu starten“ fängt von vorn an (2026-12-30: im Emulator ok, im Intro statt im Rennen)
- [ ] 50 Bilder je Sekunde und sauberer Ton, eigene Strecke mit HD bei 3x (`run.log`, gebaut mit `MM_ANDROID_DEBUG=1`)
