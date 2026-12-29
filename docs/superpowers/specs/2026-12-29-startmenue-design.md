# Teil 27: Eigenes Startmenü mit Seite „Android-App“ – Entwurf

Stand 2026-12-29, freigegeben; danach um das Menü im Spiel ergänzt (Wunsch des Nutzers: wie bei seinen anderen Projekten). Bild dazu (nur lokal, enthält Figuren aus dem Spiel): `.superpowers/research/teil27/entwurf2.png`.

## Absicht
Das Startmenü soll aussehen wie Micro Maniacs statt wie ein Werkzeug, so leicht sein, dass Kinder es bedienen, und in fünf Sprachen gehen (de, en, fr, es, it).
Vorbilder sind MadWorld und BazookaSue im Aufbau, nicht im Aussehen. Eigene Strecken und die Android-App bekommen je eine Seite.

## So sieht es aus
- **Startseite:** Logo, sechs Einträge, rechts eine Kapsel mit einer Figur, bei jedem Start eine andere. Blaues Mikroskopbild, giftgrüner Zeiger.
- **Einträge:** Spielen, Eigene Strecken, Netzwerkspiel, Mods und Cheats, Einstellungen, Beenden.
- **Unterseiten:** links die Reiter, rechts eine Spalte Zeilen, darunter die Erklärung der markierten Zeile. Unten der Zustand und die Tasten des zuletzt benutzten Geräts.

| Seite | Inhalt |
|---|---|
| Eigene Strecken | Schalter je Strecke; „Hinzufügen“ lädt eine Datei; „Editor“ öffnet den Strecken-Editor |
| Mods und Cheats | Figuren, Strecken, geheime Optionen, Leben, Intro überspringen, übrige Mods |
| Einstellungen | Bild, Ton, Steuerung, Spiel (Disc, Speicherkarten), Android-App |

Regeln der Bedienung: nur ein markierter Eintrag für Maus, Tastatur und Gamepad zusammen; alles geht mit jedem davon allein; beim Blättern ändert sich nichts;
nach dem Ändern bleibt der Zeiger stehen. Größen richten sich nach der Bildhöhe, lesbar ab 1280 × 800.

## Wie es eingebaut wird
`recomp-ui` trennt sauber zwischen Daten (`launcher_model`) und Oberfläche. Es ruft die Oberfläche an genau einer Stelle auf: `launcher_backend_run` in `launcher_ng_capi.c`.

| Weg | Vorteil | Nachteil |
|---|---|---|
| **A (Vorschlag): eigene Oberfläche in unserem Projekt** auf denselben Daten; unsere `CMakeLists.txt` lenkt den einen Aufruf beim Übersetzen um | `recomp-ui` und `psxrecomp` bleiben unverändert; Speichern, Mods und Disc-Prüfung sind schon da | ändert das Framework seine Datenstruktur, müssen wir nachziehen |
| B: `recomp-ui` umbauen | alles an einem Ort | fremdes Framework geändert, jedes Update wird mühsam |
| C: eigenes Programm vor dem Spiel | ganz getrennt | Einstellungen, Mods und Netplay müssten wir doppelt bauen |

Nachgesehen: Der Aufruf ist im gebauten Spiel ein offener Verweis und kommt nur dort vor. Ob das Umlenken in der Praxis klappt, prüft der erste Bauschritt.

- **Das alte Menü bleibt als Rückhalt.** Ersteinrichtung ohne Disc, Netzwerkspiel mit Lobby und die Tastenbelegung öffnen zuerst noch die alten Seiten; „Zurück“ führt wieder ins neue Menü.
  Startet das neue nicht, kommt das alte. Mit `MMR_ALTES_MENUE=1` bekommt man es immer.
- **Figuren und Logo:** Das Logo zeichnen wir selbst. Die Figuren liest das Menü beim Start von der Disc des Spielers. Ohne Disc bleibt die Kapsel leer. Nichts davon kommt ins Repo.
- **Schrift:** eine mit freier Lizenz (OFL), samt Lizenztext.
- **Sprache:** wie im Spiel gewählt, sonst die des Systems, sonst Englisch. Unsere eigenen Mods bekommen übersetzte Namen, fremde behalten ihren.

## Menü im Spiel
Heute hat Micro Maniacs keins: Das kleine Menü des Frameworks erscheint nur bei Spielen mit mehreren Discs. Neu kommt dasselbe Menü wie vor dem Start, im gleichen Aussehen.
- **Öffnen und schließen:** F10 oder Select + linker Stick, wie bei der ITF Collection. Strg+L geht auch.
- **Einträge:** Weiterspielen, Einstellungen, Mods und Cheats, Neu starten, Hauptmenü, Beenden. Die letzten drei fragen einmal nach.
- Das Spiel hält an, Ton aus. Beim Netzwerkspiel läuft es weiter, und nur Bildeinstellungen lassen sich ändern.
- Was erst nach einem Neustart wirkt, sagt das an der Zeile. Was im Spiel gar nicht wirkt, erscheint dort nicht.
- **Einbau:** `psxrecomp` hat dafür eine offizielle Anmeldestelle (`psx_menu_host.h`), es bleibt also unverändert. Sie arbeitet nur mit der Grafikausgabe OpenGL, unserer Voreinstellung.

## Seite „Android-App“ (nur Linux)
- Werkzeuge prüfen und bei Bedarf laden, die App mit einem Druck bauen (Fortschritt, Abbrechen), aufs Gerät kopieren, direkt installieren, Ordner öffnen. Der Bau läuft weiter, wenn man die Seite verlässt.
- Vorbild ist die ITF Collection. Die Arbeit macht ein eigenes Werkzeug in `tools/`, das Menü zeigt nur dessen Meldungen.
- **Lizenz von Google:** Das Menü zeigt den Text, annehmen kann nur der Spieler.
- **Kopieren:** nach `Download` auf dem Gerät, danach Vergleich der Größe. Sperrt das Gerät die direkte Installation (Xiaomi), sagt das Menü es und bietet das Kopieren an; umgangen wird nichts.
- **Signatur:** eigener fester Schlüssel außerhalb des Repos, nie der Testschlüssel. Geht er verloren, muss man die App vor einem Update erst löschen.
- **Speicher:** Zahl der Kerne nach freiem Arbeitsspeicher; gebaut wird nie in `/tmp`.
- **Die App enthält das Spiel** aus der eigenen Disc: nie hochladen, nie weitergeben. Der Hinweis steht auf der Seite.
- Stand heute: Der VR-Versuch baut schon Apps, aber nur für die Brille. Eine Fassung fürs Tablet fehlt. Zuerst wird sie mit Gamepad gespielt, Tasten auf dem Bildschirm gibt es noch nicht.

## Reihenfolge
1. Umlenken, Startseite, Einstellungen, fünf Sprachen, altes Menü als Rückhalt, Menü im Spiel.
2. Eigene Strecken, Mods und Cheats.
3. Android-App. Bauen und starten lässt sich im Emulator prüfen; ob es auf dem Tablet gut läuft, erst mit dem Gerät.
4. Später, je eigener Entwurf: Netzwerkspiel und Tastenbelegung im neuen Aussehen, Streckenpaket mit mehreren Strecken (Teil 29).

Nach jedem Schritt ist das Spiel benutzbar.

## „Hinzufügen“ bei eigenen Strecken
In Schritt 2 lädt es die Dateien, die das alte Menü schon kennt (`.psxmod`). Die Weitergabe ohne Spieldaten kommt mit Teil 29.

## Nicht dabei
- Touch-Bedienung, Android-Bau unter Windows, Änderungen an `recomp-ui` oder `psxrecomp`, mehrere Menü-Designs.

## Fehlschlag wäre
- Eine Einstellung von heute ist nicht mehr erreichbar oder geht beim Umstieg verloren.
- Netplay verhält sich anders. Das Menü ändert keine Spiellogik; Cheats bleiben im Netplay so geregelt wie heute.
- Man steckt mit Gamepad irgendwo fest.
- Das Menü startet spürbar langsamer als heute.

## Prüfen
- Test ohne Spiel: jede Seite mit Tastatur, Gamepad und Maus, bei 854 × 480, 1280 × 800 und 3440 × 1440, in fünf Sprachen; Bilder ansehen, kein Text läuft über.
- `settings.toml` und `state.toml`: gleiche Änderung im alten und im neuen Menü ergibt den gleichen Inhalt.
- Im echten Programm: starten, spielen, beenden, Netzwerkspiel öffnen und zurück, Disc fehlt; danach ein Netplay-Rennen mit `desync 0`.
- Android: bauen, abbrechen, zu wenig Platz, kein Gerät; App im Emulator starten.
