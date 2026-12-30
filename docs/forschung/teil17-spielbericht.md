# Aufgabe 8: Prüfung im Spiel

Zeichen: [G] im Spiel gemessen, [B] Bild angesehen, [R] gerechnet, [V] vermutet.
Skripte, Logs und Bilder: `.superpowers/research/teil17/t8/`. Schritt 2 (Bytes) übersprungen, vom Umsetzer erledigt.

## Ergebnis

**Ein schwerer Fehler, im Spiel bestätigt:** Auf manchen Straßen überspringt eine Figur in einer bestimmten Spur einen Punkt der Fahrlinie; ab da zählt die laufende Runde nicht mehr (M1). Auf den sechs Paketen trat das nicht auf. Sonst nur kleine Bildfehler.

## Szenen

| Szene | Ergebnis |
|---|---|
| (b) gross, Rennen 1 (85 s, 5 Figuren) [G][B] | Runden 3/3/2/2/1, 0 ausgeschieden, 0 zurückgesetzt, niemand steht. Alle Rivalen kommen in jeder Runde an beiden Hindernissen vorbei. |
| (b) gross, Rennen 2 (85 s) [G][B] | Runden 3/3/3/2/2, 0 ausgeschieden. Zwei Figuren stehen 9,4 s, aber erst ab 75,5 s, nach dem Rennende (74,1 s). |
| Brücke, Spieler mit Tasten [G] | Schnell, langsam und rückwärts hinauf und wieder herunter. Seitlich herunter: landet auf der Straße. Unter der Plattform hindurch: frei. Rivalen benutzen sie nicht, die Linie führt daneben vorbei. |
| Hindernisse am Hang [G] | Hindernis 1 (über der Naht) hält von allen vier Seiten und an der Naht. Hindernis 2 hält von beiden Fahrtrichtungen und einer Seite; die vierte Seite nicht gefahren. Wände am Hang halten beidseitig. |
| (c) Wand fehlt (eigene Strecke `rand`: rechts offen, 540 schmaler Hügel 1800 hoch) [G][B] | Rennen 95 s: Runden 3/2/2/2/1, 0 ausgeschieden. Stürze vom höchsten Stück: Netz greift 3223 unter der Straße, kein endloser Fall. |
| Zurückkommen am Hang [G] | `rand` 4 von 4, `gross` 3 von 3 gewerteten: nach 2,0 bis 2,4 s auf dem Hang, Höhe passt zur Straße, danach 2,5 s ohne Kontaktverlust und ohne neuen Sturz. Ein vierter Sturz auf `gross` landete auf einem Nachbarstück der Straße. |
| (a) Oval SLICDICE, 55 s [G] | Runden 3/3/3/2/2, 0 ausgeschieden |
| (a) Oval TOYSWEEP, 62 s [G] | Runden 3/3/3/2/2, 0 ausgeschieden; 2 Stürze ins Netz, zurück nach 2,0 s |
| (a) Oval DIY, 60 s [G][B] | Runden 3/3/3/2/2, 0 ausgeschieden |
| (a) Oval SK8BOARD [G][B] | Runden 3/3/3/2/2, 0 ausgeschieden; 2 Stürze ins Netz, zurück nach 2,0 s |
| (a) Oval RATMAZE1, 60 s [G][B] | Runden 3/2/2/2/1, 0 ausgeschieden. Zwei Rivalen wurden je einmal 1,1 s angehalten und 2 Punkte zurückgesetzt (siehe unten). |
| (d) Zeitfahren Turnier, gross [G][B] | ZIEL 24,44 wird angezeigt. Vorgegebener Geist höchstens 5 neben der Linie, folgt dem Hang (Höhe -8 bis +29 zur Linie). Eigene Bestzeit (24,16 s) ersetzt ihn. |
| (d) Turnier, SK8BOARD [G][B] | ZIEL 15,40, Geist auf dem Brett, höchstens 5 neben der Linie |
| (d) Zeitfahren Rennen, gross und SK8BOARD [G][B] | Geist da (28,84 s / 18,16 s), höchstens 5 neben der Linie. Angezeigt wird nur REKORD; so war es schon im Vorversuch (`oval.md`). |
| (e) Versus, 5 Figuren, gross, 150 s [G][B] | 2 gemeinsame Rücksetzungen, eine davon am Hang, alle stehen richtig. Sieger und Ergebnistafel erscheinen. |
| (f) Netplay 2 Teilnehmer, gross, Rollback [G][B] | 318 von 318 Prüfsummen gleich (125 im Rennen), kein Desync, je 3 Runden. Gegenprobe (Speicher auf einer Seite geändert): 5 ungleich, die Messung greift. |
| (f) Netplay, Delay [G] | 318 von 318 gleich (126 im Rennen). Gegenprobe: Das Spiel meldet den Desync und beendet die Partie. |
| Kameraflug gross [B] | Bildfolge ruhig, über den Wänden, Straße, Brücke und Hindernisse im Bild. Das leere blaue Feld unten zeigt auch die unveränderte Strecke. |
| Schritt 1: zufällige Straßen [R] | 2000 Straßen (Seed 17), je 400 auf jeder Vorlage: 1526 gebaut, 474 mit verständlicher Meldung abgelehnt, 0 Abstürze. Bei allen gebauten: Netz unter jedem Prüfpunkt (alle 300, Mitte und 100 vor beiden Rändern), Zellnummern gültig, Grenzen des Spiels eingehalten. Runden 16 102 bis 84 079, keine braucht 8 MB. **Den Fehler M1 findet diese Prüfung nicht:** Sie fährt nur fünf feste Spuren. |

### Langsamer Rivale in Rennen 1 (46 s für Runde 1) [G]
Er hing nirgends fest. Nach dem Anfahren lief er fast die ganze Runde gleichmäßig mit 958, die anderen mit 1365 bis 1850; kein Abschnitt fällt heraus. Ab 49 s lief er zeitweise 1600. Auch auf RATMAZE1 (30,9 s) und in Rennen 2 (Tempo 446 bis 958) war je ein Rivale so langsam. Den Grund für das niedrige Tempo habe ich nicht untersucht.

### Sprünge von Rivalen auf RATMAZE1 und `rand` [G]
Drei Mal hielt ein Rivale aus voller Fahrt 1,1 s an und stand danach 1 bis 2 Punkte weiter hinten, ohne auszuscheiden. Vermutlich ein Extra: `oval.md` beschreibt dasselbe Muster als Laserfalle [V]. Er fuhr danach weiter.

## Mängel nach Schwere

**M1, schwer: übersprungener Punkt der Fahrlinie.** Straße `pruefung/str70.json` auf RATMAZE1, Spur 0,55, Tempo etwa 1100, eine Fahrt über 75 s [G]:
- Erste Runde: Punkt 9 wird gerade noch erfasst, die Runde zählt.
- Zweite Runde: bei (6016, 20673) nennt die Zelle Punkt 10, die Figur hat noch 8. Gerechnet war (6020, 20670).
- Danach bleibt die Figur die ganze Runde auf 8, während die Zellen bis 29 und wieder ab 0 zählen. Das Ziel wird überfahren, die Runde zählt nicht: 2 Zieldurchfahrten, 1 gezählte Runde. Erst beim nächsten Vorbeikommen an 7 bis 9 geht es weiter.
- Vergleich: Spur 0,3 zählt 3 Runden, kein Punkt fehlt.
- Spur 0,2 sollte laut Rechnung bei (6539, 22701) ebenfalls Runden verlieren; im Spiel zählten alle 3. Ob ein Punkt verpasst wird, hängt also von wenigen Einheiten Lage und vom Tempo ab. Ein guter Lauf beweist deshalb nicht, dass eine Stelle in Ordnung ist.

**M2, klein: Brückenfuß.** An beiden Rampenenden liegt auf der Wandseite ein blaues Straßendreieck über dem Bild der Rampe (Zeichenreihenfolge) [B]. Fahren stört es nicht.

**M3, klein: Hindernis auf `rand`.** Aus der Ferne verdeckt die Straße den unteren Rand des Hindernisses [B].

**M4, klein: Farbstufe im Boden.** Auf `str70` sind einzelne Bodenkacheln in sanfter Steigung leicht grünlicher als ihre Nachbarn [B]. In den Daten unterscheiden sich die Farben um höchstens 1 je Kanal; vermutlich macht die Rundung auf 15 Bit daraus eine sichtbare Stufe [V].

**M5, klein: Haarlinien.** Eine dünne Linie quer in der Startlinie und stellenweise eine schwarze am Wandfuß, etwa 1 Bildpunkt [B]. Die befürchteten dunklen Schlitze in Kurven habe ich nicht gesehen.

## Nicht geprüft
- Export aus der Blender-Oberfläche
- mehr als 5 Figuren, Teams, mehr als 2 Netplay-Teilnehmer
- echtes Netz: beide Teilnehmer liefen auf diesem Rechner; im Rollback-Lauf gab es keine Fehlvorhersage, das Zurückrollen selbst wurde also nicht ausgelöst
- Strecke, die 8 MB braucht (unter den Zufallsstraßen kam keine vor)
- Kameraflug nur auf `gross` und nur als Bildfolge im Abstand von etwa 1 s; kleine Ruckler dazwischen wären nicht aufgefallen
- Rivalen, die auf einer Fahrlinie über die Brücke müssten
- die neuen Pakete in `teil17/abschluss2`

## Bilder (`.superpowers/research/teil17/t8/bild/`)
1. `1-flug-von-oben.png`: gross im Kameraflug
2. `2-rennen-gross.png`: Rennen
3. `3-bruecke.png`: Spieler auf der Brücke, Mangel M2 am Rampenende
4. `4-hindernis-hang.png`: Hindernis am Hang
5. `5-geist.png`: Geist auf gross und SK8BOARD
6. `6-sk8board-und-fehlstelle.png`: SK8BOARD; rechts `str70` kurz nach der Fehlstelle, mit M4

## Aufgeräumt
`state.toml`, `mmtrack.meinestrecke`, beide Speicherkarten, die Netplay-Karten und die Einstellungen sind gleich wie vorher (eine zweite Sicherungskopie von `card1.mcd` weicht in 5 Bytes des Schreibtest-Feldes ab, die Spielstände darin sind gleich); die Testpakete sind entfernt, kein Spiel läuft mehr. Keine versionierte Datei geändert.

## Nachfahrt nach der Behebung

**M1 ist behoben:** Auf `teil17.spur` (= str70) zählt in allen fünf Fahrten jede Runde, kein Punkt fehlt.

### 1. Spuren auf teil17.spur [G]
Anteil 0 ist der linke, 1 der rechte Rand; die Spuren halten 80 Abstand vom Rand. Die Figur startet kurz vor dem Ziel; das erste Überfahren direkt nach dem Start zählt nicht als Runde, die drei weiteren zählen.

| Spur | Tempo höchstens | Runden gezählt | Punktschritte | Zelle weiter als 1 Punkt voraus |
|---|---|---|---|---|
| 0,55 (verlor vorher die Runde) | 1168 | 3 von 3 | 90, alle +1 | nie |
| 0,55 langsam | 855, Mittel 556 | 3 von 3 | 90, alle +1 | nie |
| 0,2 | 1166 | 3 von 3 | 90, alle +1 | nie |
| 0,05 (linke Wand) | 1193 | 3 von 3 | 91, alle +1 | nie |
| 0,95 (rechte Wand) | 1168 | 3 von 3 | 90, alle +1 | nie |

### 2. und 3. Rivalen [G][B]
„Rückwärts“ ist zurückgelegter Weg gegen die Fahrtrichtung, „verkehrt“ die Zeit mit mehr als 90 Grad Abweichung zur Linie; beides bis zum Zieleinlauf des Spielers. Abstände sind die der vier Rivalen zur Fahrlinie.

| Rennen | Runden | Rückwärts | Verkehrt | Schritte ungleich +1 | Mittlerer Abstand | Erste Runde der Rivalen |
|---|---|---|---|---|---|---|
| spur, 62 s | 3/3/3/2/2 | 0 | 0 s | 0 | 24 bis 45 | 16,6 / 17,6 / 20,6 / 27,9 s |
| gross neu, 62 s | 2/2/2/1/1 | 0 | 0 s | 0 | 34 bis 42 | 26,6 / 27,9 / 33,9 / 47,7 s |
| gross alt (Rennen 1) | 3/3/2/2/1 | 0 | 0 s | 0 | 33 bis 46 | 26,6 / 27,9 / 33,4 / 46,2 s |
| SK8BOARD neu, 60 s | 3/3/3/2/2 | 0 | 0 s | 0 | 31 bis 40 | 15,8 / 16,9 / 17,7 / 18,9 s |
| SK8BOARD alt | 3/3/3/2/2 | 0 | 0 s | 0 | 25 bis 28 | nicht vergleichbar, vorher Sturzprobe |
| SLICDICE neu, 60 s | 3/3/3/2/2 | 0 | 0 s | 0 | 29 bis 51 | 15,7 / 16,5 / 16,9 / 18,9 s |
| SLICDICE alt, 55 s | 3/3/3/2/2 | 0 | 0 s | 1 | 32 bis 67 | 17,2 / 17,4 / 17,7 / 18,1 s |

Niemand kreist, wendet oder bleibt stehen, niemand scheidet aus. Die Rivalen fahren so wie vorher.

### 4. Namen im Spiel
Abgelesen in der Streckenwahl (Zweikampf) und auf dem Ladebild [B], gleich mit der Namenstabelle im Speicher des Spiels [G]:

| Datei | Name im Spiel |
|---|---|
| SLICDICE | BLADE RUNNERS |
| TOYSWEEP | ALL OVER THE SHOP |
| DIY | BLUEPRINT SPRINT |
| SK8BOARD | HALF PIPE DREAM |
| RATMAZE1 | MICE N EASY |

Für die Bilder habe ich die Streckentabelle im Speicher umgestellt, damit das vorgewählte Feld die gesuchte Strecke lädt. Das Vorschaubild zeigt deshalb überall RATMAZE1. Wo die Felder der vier Strecken im Menü liegen, habe ich nicht geprüft.

### Neu aufgefallen
**M6, klein: Startlinie verdeckt.** Auf `spur` sieht man von der weißen Startlinie im Rennen nur einen dünnen Splitter; der Boden wird darüber gezeichnet [B]. Die Behebung ist nicht der Grund, Linie und Boden liegen im alten Paket gleich [R]. Auf `gross`, `rand` und den Ovalen ist die Linie zu sehen. Diese Strecken starten alle in Richtung +x, `spur` in Richtung -x; ob das die Ursache ist, ist offen [V].

Bilder: `bild/7-namen.png` (Namen), `bild/8-startlinie-spur.png` (M6).

Aufgeräumt wie oben: alle Prüfsummen gleich, Testpakete entfernt, kein Spiel läuft mehr.

### Startlinie nach der Behebung von M6 (Pakete aus `teil17/startlinie`)
**M6 ist behoben** [B]: Auf spur, gross und diy ist die Startlinie ein durchgehend weißes Band quer über die Straße, von Wand zu Wand. Geprüft beim Countdown, beim Überqueren und mit der Kamera nach dem Sieg, auf spur und diy auch im Kameraflug; nirgends liegt Boden darüber, keine dunklen Lücken davor oder dahinter. Auch die Haarlinie in der Startlinie (M5) ist weg.
Beim Überqueren bleiben alle Figuren am Boden (898 Proben, 0 ohne Kontakt, Höhe immer -4194), alle Runden zählen (Spieler je 3 von 3) [G].
Zwei Kleinigkeiten, beide kaum sichtbar: Auf spur und gross liegt die Linie 1,7 bis 2 Grad schräg, weil sie den Kanten des Straßenstücks folgt [R]. Auf gross endet das Karomuster an der Linie in einem schmalen Reststreifen [B].
Bild: `bild/9-startlinie-neu.png` (Startaufstellungen spur, gross, diy).
