# Strecken-Editor Teil 18: Eigener Editor ohne Blender – Entwurf

Stand 2026-12-27, Entwurf zur Freigabe. Baut auf Teil 17 (ganz neue Strecken) auf.

## Absicht

Eine neue Strecke soll man zeichnen können, ohne Blender zu installieren oder zu kennen: Editor starten, das Oval mit der Maus verformen, bauen, fahren. Zuerst in
2D von oben, danach mit einer 3D-Vorschau, die sich beim Ziehen mitbewegt.

## Ziele

**Stufe 1: 2D von oben**

- Neue Strecke anlegen (Vorlage wählen), vorhandene öffnen, speichern.
- Straße verformen: Punkte ziehen, einfügen, löschen; Breite und Höhe je Punkt.
- Höhenprofil der ganzen Runde, in dem man die Höhe auch ziehen kann.
- Wände, Farben, Zielzeit, Sammelteile und Hintergrund an oder aus.
- Straße, Wände, Start, Fahrtrichtung und Fehler folgen schon beim Ziehen.
- Rückgängig und Wiederholen.
- **Bauen** und **Fahren** auf Knopfdruck.

**Stufe 2: 3D-Vorschau**

- Straße und Wände in Farbe, live beim Ziehen. Kamera frei drehbar oder als Fahrt entlang der Fahrlinie.
- Umschalten zwischen 2D, 3D und beidem nebeneinander.

Stufe 1 ist für sich fertig und wird vor Stufe 2 geprüft und vom Nutzer ausprobiert.

## Nicht-Ziele

- Hindernisse, Deko, Brücken, eigene Bilder und Originalstrecken bearbeiten. Das bleibt in Blender. Was davon in einem Ordner steckt, bleibt beim Speichern erhalten.
- Fahrlinie, Start und einzelne Sammelteile von Hand ändern. Sie entstehen automatisch.
- Eine Vorschau, die im laufenden Spiel erscheint oder genau wie das Spiel aussieht.
- Direkt auf die Strecke springen. Nach „Fahren“ wählt man sie im Menü des Spiels.
- Installationspaket. Gestartet wird aus dem Projektordner.
- Handy und Tablet, mehrere Nutzer zugleich, Zugriff von einem anderen Rechner.

## Anti-Ziele

- Speichern verliert etwas, das in Blender gebaut wurde → Fehlschlag.
- Öffnen und Speichern ohne Änderung ergibt andere Bytes in `track.json` → Fehlschlag. (Ohne Änderung schreibt der Editor die Datei gar nicht.)
- Beim Wiederöffnen sitzen die eigenen Punkte und Griffe anders als zuvor → Fehlschlag.
- Der Editor baut etwas anderes als `mmtrack pack` aus demselben Ordner mit derselben Mod-ID, Version und demselben Namen → Fehlschlag.
- „Fahren“ verändert installierte Mods, Einstellungen oder Speicherkarten des Nutzers → Fehlschlag.
- Eine fremde Webseite im selben Browser kann den Editor bedienen → Fehlschlag.

## Vorgaben

- `tools/mmtrack` rechnet Form, Prüfungen und Bau. Die Oberfläche zeigt nur an. Es gibt keine zweite Fassung der Regeln in JavaScript.
- Nur Python-Standardbibliothek und ein Browser. Kein Paketmanager, kein Build-Schritt, nichts aus dem Internet. 3D mit WebGL ohne Zusatzbibliothek.
- Linux ist das Ziel. Der Code vermeidet, was unter Windows nicht geht; geprüft wird Windows in diesem Teil nicht.
- Projekte und Bauergebnisse aus Teil 1 bis 17 bleiben bytegleich. Das Blender-Add-on verhält sich wie bisher.
- Oberfläche und Meldungen deutsch.
- **Später als Webseite möglich** (Wunsch des Nutzers vom 2026-12-27, nicht Teil dieses Entwurfs): siehe „Der Weg zur Webseite“.

## Ansätze

1. **Oberfläche im Browser, gestartet von einem kleinen Server in Python (vom Nutzer gewählt).** Nutzt die vorhandene Rechnung direkt, braucht kein Zusatzpaket, und WebGL ist für
   Stufe 2 schon da. Nachteil: Es fühlt sich eher nach Webseite an als nach Programm.
2. **Programmfenster mit Qt.** Fühlt sich mehr nach Programm an, braucht aber ein großes Zusatzpaket, und 3D macht mehr Arbeit.
3. **Im Launcher des Spiels.** Alles an einem Ort, aber die Streckenlogik müsste in C++ ein zweites Mal entstehen.

## Entwurf: was man sieht und tut

```
┌ Neu  Öffnen  Speichern  ↶ ↷        [Bauen] [Fahren] ┐
│                                  │ Punkt 5            │
│      ╭───●────────●───╮          │ Breite  [ 800 ]    │
│      ●    START→      ●          │ Höhe    [ 240 ]    │
│      ╰───●────────●───╯          │ ─────────────      │
│                                  │ Strecke: Wand, Farben │
├ Höhe ▁▂▅▂▁▁▁ ────────────────────┴────────────────────┤
│ ⚠ Kurve zu eng … (Klick springt zur Stelle)           │
└───────────────────────────────────────────────────────┘
```

**Starten:** `python3 -m tools.mmtrack edit`, dazu eine Startdatei für den Dateimanager. Ist ein Browser aus der Chromium-Familie da (Brave, Chrome, Chromium, Edge), öffnet er ein eigenes
Fenster ohne Adresszeile, sonst einen Tab im Standardbrowser. Das Programm endet, wenn man es beendet oder das Fenster eine halbe Minute zu ist. Ein laufender Bau wird vorher fertig.

**Erster Start:** Der Editor fragt nach der `.cue` der Disc, dem Ordner des Spiels und dem Ordner für Strecken (Vorschlag `~/strecken`). Er prüft die Angaben und merkt sie sich in den
Einstellungen des Nutzers, nie im Repository. Pfade werden eingetippt oder in einer einfachen Ordnerliste gewählt, weil ein Browser sie nicht herausgibt.

**Strecken:** „Neu“ fragt nach Name und Vorlage; die Vorlagen stehen mit ihrem Namen im Spiel da (RATMAZE1 = Mice N Easy). „Öffnen“ zeigt die Ordner mit neuen Strecken im Streckenordner. Eine umgebaute
Originalstrecke (ohne `strasse`) steht grau dabei mit dem Hinweis „nur in Blender“.

**Straße bearbeiten**

| Aktion | Bedienung |
|---|---|
| Ansicht schieben, zoomen | leere Fläche ziehen, Mausrad; Taste zum Einpassen |
| Punkt wählen, verschieben | anklicken, ziehen; mehrere mit Umschalt |
| Punkt einfügen | Doppelklick auf die Straße |
| Punkt löschen | Entf; drei bleiben mindestens |
| Kurve formen | am gewählten Punkt zwei Griffe wie in Blender; ein Punkt ist „automatisch“, „rund“ oder „Ecke“ |
| Breite | Zahl im Panel, oder den Rand der Straße am Punkt ziehen |
| Höhe | Zahl im Panel, oder den Punkt im Höhenprofil ziehen |
| Richtung umkehren | Knopf |

Höhe wird wie in Blender nach oben positiv angezeigt, in Spieleinheiten. Ein Raster hilft beim Schätzen: Eine Figur braucht für 1700 Einheiten etwa eine Sekunde. Der Rand zeigt den erlaubten Bereich.

**Rückmeldung:** Während des Ziehens zeigt der Editor Straße, Wände und die Fehler der Form. Fehler mit einem Ort sind an der Stelle rot, ein Klick auf die Meldung springt hin. Fehler ohne Ort (etwa „Runde zu kurz“)
stehen nur in der Liste. Die vorhandenen Meldungen zählen Querschnitte, der Editor zeigt aber Stützpunkte. Darum nennt er statt der Querschnittnummer den nächsten Stützpunkt („bei Punkt 5“).
Ist die Form ungültig, bleibt die Kurve mit ihrer Breite sichtbar und bearbeitbar; nur Bauen und Fahren sind gesperrt. Speichern geht immer. Was erst der volle Bau erkennt, steht nach dem Bauen
an derselben Stelle.

**Hindernisse, Deko und Brücken aus Blender** erscheinen als graue Umrisse, damit man nicht versehentlich eine Straße darunter wegzieht. Hat der Ordner eine Fahrlinie oder einen Start von Hand, zeigt der Editor sie
und warnt mit den vorhandenen Meldungen, wenn sie nicht mehr passen. Der Knopf „Fahrlinie und Start automatisch“ verwirft sie nach einer Rückfrage.

**Sammelteile:** „an“ verteilt sie automatisch, „aus“ heißt keine. Sind sie von Hand gesetzt, bleiben sie stehen und werden angezeigt; der Editor bietet nur an, sie neu zu verteilen.

**Speichern:** auf Knopfdruck oder Strg+S. Ungespeicherte Änderungen liegen als Sicherung neben den Einstellungen; nach einem Absturz bietet der Editor sie an. Wurde die Datei inzwischen von Blender
geändert, fragt er, welche Fassung gilt, statt zu überschreiben.

**Bauen:** speichert und baut dasselbe Paket wie `mmtrack pack`, in den Unterordner `paket` des Streckenordners. Meist 2 bis 6 Sekunden, mit einer langen Fahrlinie von Hand bis etwa 40; mit Anzeige.
Danach stehen Hinweise und der Ort des Pakets da.

- **Jede Strecke hat ihre eigene Mod-ID**, `mmtrack.` und der vereinfachte Name (nur Kleinbuchstaben und Ziffern). So überschreiben sich zwei Strecken nicht. Sie ist beim Anlegen änderbar.
- **„Im Spiel installieren“** kopiert das Paket nach `mods/installed`. Liegt dort schon eines mit dieser ID, fragt der Editor vor dem Ersetzen. Ersetzt ein anderes eingeschaltetes Paket dieselbe Strecke
  des Spiels, sagt er, welches man im Launcher ausschalten soll. Ein- und ausschalten bleibt im Launcher, wie bisher.

**Fahren:** baut und startet das Spiel aus einem **eigenen Testordner**, der auf die großen Dateien des Spielordners verweist (so läuft heute schon der zweite Netplay-Teilnehmer in `peerB`).

- **Mods:** eine Kopie der Auswahl des Nutzers, damit Bild und Ton wie gewohnt sind. Alle anderen Strecken-Pakete sind darin aus, das eigene ist an. Braucht die Strecke 8 MB RAM, ist auch dieser Mod an.
- **Einstellungen und Tasten:** Kopien, keine Verweise. Sonst schriebe das Testspiel in die Dateien des Nutzers.
- **Speicherkarten:** eigene. Der Ordner wird beim Start ausdrücklich angegeben, weil in den Einstellungen die Pfade zu den echten Karten stehen.
- Der Editor zeigt an, welche Strecke man im Menü wählen muss. Läuft schon ein so gestartetes Spiel, sagt er das und startet kein zweites. Er beendet nie ein Spiel.
- **Offen:** RATMAZE1 steht mit leerer Karte im Menü. Ob die vier anderen Vorlagen dort sofort wählbar sind, ist nicht geprüft. Falls nicht, schaltet der Testordner den vorhandenen Mod
  „Unlock All Secret Options“ ein, und der Editor erklärt, wo man im Spiel einmal alle Strecken freigibt. Die eigene Karte merkt sich das.

**3D-Vorschau (Stufe 2):** gezeichnet wird, was die Rechnung liefert: Bodenflächen, Wände, Farben, Startlinie, Fahrlinie. Texturen der Vorlage und eigene Bilder erscheinen als Durchschnittsfarbe. Hindernisse stehen als
graue Körper da. Neben der freien Kamera gibt es „Fahrt“: die Kamera folgt der Fahrlinie in etwa so hoch und schräg wie im Spiel.

## Entwurf: Aufbau

| Teil | Aufgabe |
|---|---|
| `tools/mmtrack/curve.py` | Stützpunkte ↔ Querschnitte. Die Rechnung zieht aus dem Blender-Add-on hierher um (`fit_curve`, `sample_line`, automatische Griffe); das Add-on benutzt sie von hier. |
| `tools/mmtrack/project.py` | Streckenordner öffnen, ändern und speichern ohne Oberfläche: Stützpunkte, Einstellungen, was automatisch ist und was von Hand. Nutzt `road`, `course`, `trackdir`. |
| `tools/mmtrack/server.py` | nimmt Anfragen der Seite an, ruft `project` und `pack` auf, liefert die Dateien der Oberfläche. |
| `tools/mmtrack/play.py` | Testordner anlegen, Spiel starten. |
| `tools/mmtrack/editor/` | HTML, CSS, JavaScript: Ansicht 2D, Höhenprofil, Panel, Meldungen; in Stufe 2 die 3D-Ansicht. |

**Ablauf beim Ziehen:** Die Seite schickt die Stützpunkte, der Server antwortet mit abgetasteter Kurve, Rändern, Wänden, Start, Länge und Fehlern. Gemessen: Prüfen dauert 4 bis 14 ms, bei sehr langen Strecken
um 30 ms. Die Seite schickt immer nur den neuesten Stand; ältere Antworten verwirft sie. Den gezogenen Punkt und seine Griffe bewegt sie sofort selbst. Ziel: Die Straße folgt mit höchstens 50 ms, auf den
längsten Strecken mit höchstens 100 ms. Die Fahrlinie (etwa 90 ms) und die Hinweise kommen nach dem Loslassen.

**Eine ungültige Form** liefert `road.read` heute nicht zurück, sondern nur Meldungen. `road.py` bekommt darum einen Weg, der Form und Fehler zusammen liefert, soweit sie sich rechnen lässt; Meldungen tragen ihren Ort
zusätzlich als Zahl. Wortlaut und Verhalten für `build` und Blender bleiben.

**In `track.json`** kommt nichts Neues dazu. Daneben liegt **`editor.json`**: die Stützpunkte mit Griffen, die Mod-ID und der Name. Sie merkt sich auch, zu welchen `punkte` die Stützpunkte gehören.

- Passen beide zusammen, sitzt beim Öffnen alles genau wie zuletzt.
- Hat Blender die Straße geändert, fehlt die Datei oder ist sie kaputt, entstehen die Stützpunkte neu aus `punkte`, wie in Blender. Der Editor sagt das. `track.json` gilt immer.
- Umgekehrt öffnet Blender einen im Editor gezeichneten Ordner ganz normal und beachtet `editor.json` nicht.
- Der Export aus Blender in denselben Ordner lässt `editor.json` stehen.

**Beim Speichern einer geänderten Straße** kann der Editor Querschnitte auf geraden Stücken zusammenfassen, wie Blender es heute tut. Die Form bleibt dabei gleich, die Zahl der Querschnitte nicht unbedingt.

**Schutz:** Der Server hört nur auf `127.0.0.1`, auf einem freien Port. Jede Anfrage braucht ein zufälliges Kennwort, das nur die geöffnete Seite kennt; `Host` und `Origin` werden geprüft. Schreiben darf er
nur im Streckenordner, in seinen Einstellungen, im Testordner und beim Installieren in `mods/installed`. Namen von Strecken dürfen keine Pfade enthalten. Löschen kann er nichts, außer eigene Bauergebnisse zu ersetzen.

## Der Weg zur Webseite

Der Nutzer möchte den Editor später vielleicht als Webseite veröffentlichen. Dieser Teil baut sie nicht, hält aber den Weg frei:

- Die Seite spricht mit der Rechnung nur über eine schmale Schnittstelle (`project`). Heute steckt dahinter der Server auf dem eigenen Rechner, später könnte dieselbe Python-Rechnung mit WebAssembly
  im Browser laufen (etwa Pyodide). Das bietet sich an, weil sie nur die Standardbibliothek braucht. Ausprobiert ist es nicht.
- `project` rechnet auf Daten, nicht auf Dateien. Lesen und Schreiben von Ordnern liegt in einer eigenen Schicht.
- Bauen braucht die Disc. Auf einer Webseite wählt jeder seine eigene Kopie aus, und sie bleibt auf seinem Rechner: Nichts davon wird hochgeladen, und die Seite selbst enthält keine Spieldaten. Zeichnen und Prüfen der
  Form gehen ohne Disc.
- „Fahren“ und „Im Spiel installieren“ gibt es dort nicht. Statt dessen lädt man das Paket oder den Streckenordner herunter.

## Prüfung

- Beide Testsuiten, Blender-Kurztest, Disc-Check, 41 Exporte und vorhandene Projekte bytegleich.
- `project` und `server` mit Tests ohne Browser: öffnen und speichern ohne Änderung bytegleich, auch bei von Hand formatierter Datei; ziehen, speichern, öffnen: Punkte und Griffe gleich; Fremdfelder bleiben; Anfragen ohne Kennwort, mit falschem `Host` und mit Pfaden im Namen scheitern.
- Pakete aus dem Editor sind bytegleich zu denen von `mmtrack pack` mit derselben ID, Version und demselben Namen.
- Bedienung im echten Browser automatisch durchgespielt: anlegen, ziehen, Punkt einfügen und löschen, rückgängig, speichern, bauen. Dazu Bilder für den Nutzer.
- Reaktionszeit beim Ziehen gemessen, auch auf einer Strecke mit 160 000 Länge.
- Im Spiel: eine im Editor gezeichnete Strecke über „Fahren“, ein Rennen. Vorher und nachher Prüfsummen von Mods, Einstellungen und Speicherkarten des Nutzers.
- Eine Schlussprüfung des ganzen Codes je Stufe.

## Was früh geklärt werden muss

1. **Testordner:** Läuft das Spiel daraus mit eigenen Mods und Karten, ohne eine Datei des Nutzers zu ändern? Und welche der fünf Vorlagen sind mit leerer Karte wählbar?
2. **Umzug der Kurvenrechnung:** Sie benutzt nichts von Blender, und das Add-on lädt `tools/mmtrack` schon heute aus dem eingestellten Projektordner. Zu prüfen bleibt der Fall, dass dort kein Ordner eingestellt ist:
   Er muss wie bisher eine klare Meldung geben.
3. **Reaktionszeit** des ganzen Wegs von der Maus bis zum Bild.

## Name und Bild im Menü (Wunsch des Nutzers vom 2026-12-27)

Eine eigene Strecke soll in der Streckenwahl ihren eigenen Namen und ihr eigenes Bild zeigen, nicht die der Vorlage. Das kommt nach Stufe 1 mit eigenem Entwurf, vor der 3D-Vorschau. Den Namen kennt der Editor
schon, ein Bild von oben kann er aus der Strecke zeichnen. Bekannt ist bisher: Die Namen stehen in der EXE (`MICE N EASY` bei Datei-Offset 0x541f8). Zu klären sind Länge und Zeichenvorrat des Namens, wo Foto und Umriss
liegen (vermutlich `TRACKSEL.MNG`), wo der Name sonst noch erscheint, und ob ein Paket beides über das Mod-System ersetzen kann.

## Nachträge aus dem Bau

- Im Zeitfahren sind alle fünf Vorlagen mit leerer Karte wählbar. Der Testordner braucht darum keinen Freigabe-Mod. Im VS-Modus steht mit leerer Karte nur Mice N Easy.

- „Fahren“ und „Im Spiel installieren“ nehmen nur ein Paket, das in dieser Sitzung aus dem gespeicherten Stand gebaut wurde. Sonst baut der Editor vorher.
- „Meine behalten“ nach einer Änderung von außen nimmt den Verlauf der Straße aus dem Editor und jede Angabe, die dort geändert wurde. Alles andere kommt aus der Datei.
- Fahrlinie, Start und Sammelteile von Hand merkt sich der Editor, solange er läuft, und in der Sicherung. So geht Rückgängig auch nach dem Speichern.
- Eine Mod-ID aus einer fremden `editor.json` gilt nur, wenn sie als Ordnername taugt. Gebaut und ersetzt wird nur unterhalb des vorgesehenen Ordners.
- Das Blender-Add-on fragt, bevor es eine Straße, Fahrlinie oder einen Start überschreibt, die außerhalb von Blender geändert wurden (Entscheidung vom 2026-12-27).
- Das Testspiel ergänzt den gemeinsamen `cache` um übersetzten Spielcode. Alles andere im Spielordner bleibt unverändert.
- Ohne Verweise (Windows) wird der Testordner kopiert. Nicht ausprobiert.

## Danach

Als Webseite veröffentlichen, Freihand zeichnen, Hindernisse und Brücken im eigenen Editor, eigene Bilder, direkt auf die Strecke springen, ein fertiges Programm für Windows und Linux zum Herunterladen.

## Was dem Umsetzer bleibt

Aussehen, Tasten, Form der Anfragen zwischen Seite und Server, Wortlaut neuer Meldungen, Aufteilung der JavaScript-Dateien, Kamera der Vorschau.
