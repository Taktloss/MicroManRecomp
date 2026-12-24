# Strecken-Editor Teil 15: Kreuzungen – Entwurf

Stand 2026-12-24. Grundlage: `.superpowers/research/teil15-versuche.md` (im Spiel gemessen) und `teil14-bruecken.md` (Code gelesen),
beide git-ignoriert; die Belege kommen mit diesem Teil in NOTES.md. Baut auf Teil 14 auf
(`2026-12-23-strecken-editor-teil14-bruecken-design.md`).

## Absicht

Brücken über einen **fremden** Teil der Strecke lehnt der Build heute ab: Die Brücke erbt den Abschnitt der Straße
darunter, das Spiel hält die Figur für einen Abkürzer und sie scheidet aus. Teil 15 gibt solchen Brücken einen
**eigenen Abschnitt**, wie ihn die Originale an allen 6 Kreuzungen haben. Damit gehen echte Kreuzungen.

## Ziele

- **Umweg:** Die Brücke führt über eine fremde Straße und zurück auf die eigene. Geht ohne weitere Einstellung.
- **Verbindung:** Die Brücke führt auf eine andere Straße, und die Fahrlinie ist darübergelegt. Runden zählen, Rivalen folgen.
- Kein neuer Schalter: gebaut wird wie eine Brücke aus Teil 14. Der Build merkt selbst, wann ein eigener Abschnitt nötig ist.
- Klare Ablehnung mit Abhilfe, wenn die Brücke eine Abkürzung ist.

## Nicht-Ziele

- **Erlaubte Abkürzungen:** Eine Verbindung ohne verlegte Fahrlinie bleibt ein Fehler. (Technisch ginge es: Die Zellen zählen die
  ausgelassenen Punkte durch, 12 von 12 Fahrten lebten. Das ändert aber das Rennen und wäre eine eigene Entscheidung.)
- Zwei eigene Böden übereinander, Hindernisse und Start auf der Brücke: wie in Teil 14.
- Eigene Abschnitte für massive Böden, Bearbeiten vorhandener Abschnitte, ganz neue Strecken.
- Schutz beim Herunterfallen auf eine fremde Straße.

## Anti-Ziele

- Ein Projekt, das heute baut, ergibt andere Bytes → Fehlschlag. Das gilt auch für Brücken aus Teil 14.
- Eine Brücke mit eigenem Abschnitt, auf der die Figur beim normalen Überfahren ausscheidet → Fehlschlag.
- Der Build erlaubt still eine Abkürzung → Fehlschlag.
- Verschiedene Bytes auf verschiedenen Rechnern (Netplay) → Fehlschlag.

## Belege

Im Spiel gemessen, außer wo „Code“ steht. FIGEIGHT, wenn nichts anderes dasteht.

- Eine am Ende angehängte Sektion lädt auf FIGEIGHT, RAMPSTEP, LASER (55 → 56 Sektionen) und RATMAZE1 und trägt die Figur.
- **Umweg:** hin 7 von 7, zurück 7 von 7 leben; dieselbe Brücke ohne eigene Sektion: 10 von 10 scheiden aus.
- **Verbindung mit Linie darüber:** 10 von 10 leben. Rennen über 170 s: 15 Überfahrten, 0 Ausscheiden, Runden zählen, alle vier
  Rivalen fahren über die Brücke.
- **Verbindung ohne verlegte Linie:** 5 von 5 scheiden aus, beim ersten Schritt auf den Originalboden der anderen Straße.
- **Unter der Brücke:** 10 von 10 fahren frei durch. Herunterfallen auf die fremde Straße: 5 von 5 scheiden aus; auf die eigene: 10 von 10 leben.
- Netplay auf RATMAZE1, einer oben, einer unten: Prüfsummen gleich (Delay 161 von 161, Rollback 168 von 168). Eine Verbindung mit
  wechselnden Punkten ist im Netz **nicht** geprüft.
- Code: Das Spiel geht über eine Zeigerkette, die Anzahl steht im Kopf von Chunk 0. Einen Zugriff über die Nummer oder eine feste
  Obergrenze haben wir nicht gefunden. Andere Chunks sind nicht vollständig darauf gelesen.
- Gerechnet: Auf 748 von 1210 Kanten der Fahrlinien geht eine Kreuzung nur mit eigenem Abschnitt.

## Ansätze

1. **Eigener Abschnitt je Brücke (gewählt vom Nutzer).** Wie die Originale; die Straße darunter bleibt unverändert.
2. **Abkürzungsregel in den vorhandenen Zellen löschen.** Einfacher, aber die Straße darunter verliert ihren Schutz und der Fortschritt bleibt stehen.
3. **Regel im Spiel abschalten.** Gilt für die ganze Strecke und müsste im Netplay erzwungen werden.

## Entwurf

### Wann ein eigener Abschnitt entsteht

1. Der Build läuft zuerst genau wie in Teil 14, samt Prüfung mit der endgültigen Fahrlinie (`trackdir._check_floors`).
2. Scheidet dabei die Figur auf einer Brücke mit `offen` aus (heute Fehler), bekommt **diese zusammenhängende Brücke** einen eigenen
   Abschnitt, und der Bau wird mit ihm wiederholt. Alle anderen Brücken bleiben, wie sie sind.
3. Danach prüft dieselbe Fahrt (`bridge.verdict`) noch einmal. Scheidet immer noch jemand aus → Fehler.

So ändert sich kein Projekt, das heute baut. Braucht nur einer der beiden Strecken-Einträge der `.GT` den Abschnitt, bekommen
ihn beide (auf 21 von 41 Strecken unterscheiden sie sich).

**In den Abschnitt kommen** alle nicht tödlichen Flächen der Brücke aus Einträgen mit `offen`, auch ihre massiven Rampenfüße. Einträge
ohne `offen` und tödliche Flächen bleiben, wo sie sind. Hat eine Fläche `section` von Hand, gibt es keinen eigenen Abschnitt, sondern
einen Fehler, der sagt, dass `section` weg muss.

### Umweg, Verbindung oder Abkürzung

Die Auffahrten liefern wie in Teil 14 die Punkte der Fahrlinie, die eine Figur mitbringt. Maßgeblich ist die endgültige Linie.

- **Gleicher oder benachbarter Punkt an allen Auffahrten → Umweg.** Erlaubt.
- **Weiter auseinander:** Der Build vergleicht den Weg über die Brücke mit dem Weg entlang der Fahrlinie zwischen den Auffahrten.
  Spart die Brücke höchstens **ein Viertel**, ist sie erlaubt; die Zellen zählen die Punkte dazwischen der Reihe nach mit. Sonst ist
  sie eine **Abkürzung → Fehler**. (Setzung von mir: Eine Brücke neben der eigenen Straße soll nicht an der Zahl der Linienpunkte scheitern.)
- **Verbindung:** Führt die Linie über die Brücke, sind die Punkte dort von selbst benachbart; der Vergleich fällt weg.
- Eine Auffahrt ohne brauchbaren Punkt bleibt beim Hinweis „Von einer Seite …“ aus Teil 14.

### Zellen des eigenen Rasters

Raster mit 512er-Zellen, 300 Rand rundum. Je Zelle 8 Bytes:

| Byte | Wert |
|---|---|
| 0, Schalter | 0: die Zelle selbst lässt niemanden ausscheiden |
| 1, Richtung | 0x10 |
| 2, Punkt der Fahrlinie | siehe unten |
| 3, Untergrund | 0, damit nichts Tödliches geerbt wird |
| 4, Kamera; 7, Material | von der Straße an der ersten Auffahrt |
| 5 / 6 | 0 / 1 |

**Punkt je Zelle:** Liegt die Linie auf der Brücke, das Ende des nächsten Linienstücks, Höhe eingerechnet. Sonst nach der Lage zwischen den
Auffahrten, gemessen entlang der Brücke, sodass benachbarte Zellen höchstens einen Punkt auseinanderliegen. Gleichstände werden nach fester
Reihenfolge entschieden. Die Zellen werden **nach** dem Umlegen der Fahrlinie (`line.retag`) beschriftet, sonst deutet `retag` sie falsch.

### Aufbau der Sektion

Am Ende von Chunk 0, damit alle vorhandenen Nummern gelten; `count` + 1. Einheitsdrehung, Versatz = −Ecke, Ecken = Hülle der Flächen, danach
wie in `drive.apply` gehoben. `+0xC2` = 1, `+0xAA` = 0. Drei Fallen aus dem Vorversuch, jede mit eigenem Test:

- `+0xC4` = **0**. Die Vorlage TRAIN2 S27 trägt dort 2, damit wäre die Sektion unsichtbar und ohne Boden.
- `+0x14` = nx · ny des Zeichenrasters, sonst fehlen Teile im Bild.
- Die bisher letzte Sektion braucht ihre echte Größe, falls dort 0 steht.

Flächen, Unterseiten und Zeichenflächen kommen mit den vorhandenen Wegen hinein (`drive.apply`, `insert.add_to_cell`). Der Bau der Sektion
bekommt ein eigenes Modul in `tools/mmtrack`.

### Grenzen

- Höchstens **56 Sektionen** je Strecke, mehr ist nicht belegt. Darüber → Fehler.
- Speicher: Jeder Abschnitt kostet einige hundert Bytes plus 8 Bytes je Zelle. Die Grenze je Strecke prüft wie bisher `pack`.

### Meldungen

| Art | Text (nach „Befahrbar <name>: “) |
|---|---|
| Fehler, neu | „Diese Brücke ist eine Abkürzung: Sie verbindet Punkt <a> und Punkt <b> der Fahrlinie und lässt das Stück dazwischen aus. Fahrlinie über die Brücke legen oder die Brücke auf die eigene Straße zurückführen.“ |
| Fehler, neu | „Diese Brücke braucht einen eigenen Streckenabschnitt; dafür section weglassen.“ |
| Fehler, neu | „Die Strecke hätte mehr als 56 Abschnitte; weniger Kreuzungen bauen.“ |
| Fehler, wie bisher | Ausscheiden trotz eigenem Abschnitt: Text aus Teil 14 |
| Hinweis, neu | „Die Brücke kreuzt einen anderen Teil der Strecke und bekommt einen eigenen Abschnitt. Wer von ihr auf die fremde Straße fällt, scheidet aus.“ |

### Blender

Keine neuen Felder. Die neuen Meldungen erscheinen beim Bauen wie bisher. Für eine Verbindung legt der Nutzer die Punkte der Fahrlinie
von Hand über die Brücke (vorhanden seit Teil 7).

## Netplay

Alles steht in der `.GT`; der vorhandene Paketabgleich erzwingt gleiche Daten. Im Spieltest kommt eine Verbindung mit wechselnden Punkten dazu.

## Prüfung

- **Einheitentests:** Aufbau der Sektion samt der drei Fallen; Umweg, Verbindung, Abkürzung und die Grenze bei einem Viertel; `section` von
  Hand; 56 und 57 Sektionen; Strecke, deren letzte Sektion Größe 0 hat; beide Einträge; verlegte Linie.
- **Bytegleich:** alle vorhandenen Ordner und 41 frische Exporte, dazu Brücken aus Teil 14, die heute bauen.
- **Alle 41 Strecken:** Musterkreuzungen quer über fremde Kanten bauen und nachrechnen, wie viele abgelehnt werden und warum.
- **Im Spiel:** Umweg und Verbindung über den echten Weg aus Blender, hin und zurück, unten durch, Rennen mit Rivalen über mehrere Runden,
  mindestens drei Strecken, Kamera auf der Brücke; Netplay zu zweit mit Vergleich der Prüfsummen.

## Bekannte Grenzen für die Anleitung

- Herunterfallen auf die fremde Straße heißt ausscheiden.
- Rampen sind am Fuß massiv und sperren die Straße, auf der sie stehen.
- Liegt ein Rücksetzpunkt unter einer Rampe, landet die Figur auf der Rampe und fährt von dort weiter.

## Dem Bauenden überlassen

Name und Schnitt des neuen Moduls, Verfahren für die Lage zwischen den Auffahrten, wie der zweite Baulauf angestoßen wird.
