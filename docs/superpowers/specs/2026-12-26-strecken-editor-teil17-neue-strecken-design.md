# Strecken-Editor Teil 17: Ganz neue Strecken – Entwurf

Stand 2026-12-26, Entwurf zur Freigabe; Nachträge vom 2026-12-27 am Ende. Grundlage: der Vorversuch mit einem Oval auf RATMAZE1 und die Code-Lesung dazu
(`.superpowers/research/teil17/oval.md`, `code.md`, git-ignoriert; die Belege kommen mit diesem Teil in NOTES.md).

## Absicht

Bisher baut der Editor eine Originalstrecke um. Teil 17 lässt den Nutzer eine Strecke mit eigener Form bauen: In Blender eine Linie ziehen,
Breite und Farben wählen, bauen, fahren. Alles, was das Spiel sonst noch braucht, macht der Editor selbst.

## Ziele

- **Neue Strecke anlegen:** ein Knopf in Blender (und `mmtrack new`). Man wählt eine Vorlage und bekommt ein fertiges Oval zum Verformen.
- **Straße aus einer Linie:** geschlossen, Breite je Punkt, Höhen und Gefälle, Randwände, Farben oder ein Bild.
- **Automatisch dazu:** Fahrlinie, Zellnummern, Start, Rücksetzorte, fliegender Start, Kameraflug, Sammelteile, Fangnetz, Zielzeit.
- **Alles aus Teil 4 bis 16 geht darauf weiter:** Hindernisse, Deko, eigene Bilder, befahrbare Flächen, Brücken, Start verschieben, Umweg-Knopf.
- **Alle Modi:** Rennen, Zeitfahren, Zweikampf, Netplay.

## Nicht-Ziele

- Eigener Menüplatz, eigenes Vorschaubild, eigene Streckenkarte im Menü. Die neue Strecke ersetzt die Vorlage.
- Eigene Rekorde. Sie landen bei denen der Vorlage (siehe „Zielzeit und Geist“).
- Straßen, die sich selbst kreuzen oder über sich selbst führen, und Abzweigungen. Eine eigene Brücke quer darüber geht wie bisher.
- Quer geneigte Straße (Steilkurven).
- Bewegliche Teile (Ratten, Züge) und Klangquellen an einem Ort.
- Eine selbst gefahrene Runde als Geist speichern.

## Danach

Der Nutzer wünscht sich einen eigenständigen Editor ohne Blender, erst in 2D von oben, dann mit Live-Vorschau. Das wird ein eigener Teil. Damit er darauf aufbauen kann, liegen hier
alle Rechnungen (Form, Prüfungen, Fahrlinie, Bau) in `tools/mmtrack`; Blender zeigt nur an und schreibt `strasse`.

## Anti-Ziele

- Ein Projekt aus Teil 1 bis 16 ergibt andere Bytes → Fehlschlag.
- Verschiedene Bytes auf verschiedenen Rechnern (Netplay) → Fehlschlag.
- Eine Figur fällt irgendwo endlos → Fehlschlag.
- Der Build geht durch, und das Spiel stürzt ab → Fehlschlag.

## Belege aus dem Vorversuch

Im Spiel gefahren, auf RATMAZE1, wenn nichts anderes dabeisteht:

- Das Spiel lädt und fährt eine Strecke, von deren Original nur noch der Zimmerboden als Hintergrund und eine unsichtbare Ebene übrig sind. Zwei Rennen
  mit fünf Figuren: Runden zählen, 0 Ausscheiden. Zeitfahren: 3 Runden. Eine Runde ist 27 536 lang, der schnellste Rivale braucht etwa 19 s.
- Ohne Boden darunter fällt eine Figur endlos (4 von 4). Mit Fangnetz scheidet sie nach 1,3 s aus und steht nach etwa 2,5 s wieder auf der Straße (8 von 8).
- Nennt eine Zelle nur das nächste Linienstück, kreist ein Rivale um einen Punkt (36 s). Nennt sie ab 400 davor schon den nächsten Punkt, nicht mehr.
- Chunks 12 und 15 dürfen fehlen, Chunk 1 darf nur den Kameraflug (Typ 13) enthalten. Ein neuer Kameraflug läuft.
- Datenblock 49 652 Bytes, erlaubt sind 465 336.

Nur gelesen: Chunk 10 mit Anzahl 0 führt in einen `break`, weggelassen ist er erlaubt. Zweikampf nutzt Eintrag 1 der `.GT`, Rennen und Zeitfahren Eintrag 0.
Steht ein Startplatz auf keinem Abschnitt, folgt ein `break`. Höchstens 1024 sichtbare Einträge je Bild, der Rest fehlt still.

## Ansätze

**Wie die neue Strecke in den Editor kommt**

1. **Der Build erzeugt aus Vorlage und Straße eine leere Grundstrecke und behandelt sie wie ein Original (empfohlen).** Alles aus Teil 4 bis 16 arbeitet
   darauf, ohne davon zu wissen. In `track.json` steht nur die Straße, nicht das Ergebnis.
2. **Ein Werkzeug schreibt die fertige Straße einmal in den Streckenordner.** Einfacher, aber danach lässt sich die Form nicht mehr ändern, ohne alles zu verlieren.
3. **Der Nutzer modelliert Boden und Wände selbst.** Größte Freiheit, aber Fahrlinie, Zellen und Abschnitte müssten aus beliebigen Flächen erraten werden.
   Freie Flächen kann man mit Teil 13 und 14 ohnehin dazusetzen.

**Vom Nutzer gewählt:** Weg A aus dem Gespräch (leere Strecke auf Basis einer Vorlage) statt „neue Straße neben der alten“ oder „eigener Menüplatz“.

## Entwurf

### In Blender

- **„Neue Strecke …“** fragt nach Vorlage und Ordner und legt ein Oval an. Es entspricht dem gefahrenen Vorversuch und baut sofort.
- **Kurve „Straße“** (geschlossen). Die Punkte verschieben, hinzufügen und löschen wie gewohnt; z ist die Höhe. Der Radius eines Punktes ist die Breite dort
  (1,0 = eingestellte Breite), wie bei Blender-Kurven üblich.
- **Einstellungen im Panel** an der Kurve: Breite, Wandhöhe, Wände links und rechts an oder aus, Material, Farben für Straße und Wand (je zwei im Wechsel)
  oder ein eigenes Bild bzw. eine Textur der Vorlage, Sammelteile an oder aus, Hintergrund der Vorlage an oder aus,
  Zielzeit.
- **„Straße aktualisieren“** zeichnet Straße und Wände als Vorschau. Die Vorschau ist gesperrt und wird nicht exportiert. Export und „Mod bauen“ aktualisieren sie von selbst.
- **Fahrlinie und Start** erscheinen wie bisher als eigene Objekte. Solange man sie nicht anfasst, folgen sie der Straße.
- **Sammelteile** stehen als kleine Marken auf der Straße und lassen sich verschieben, kopieren und löschen.

### In `track.json`

Ein neues Feld `strasse`. Fehlt es, ist alles wie heute.

```json
"strasse": {
  "punkte": [{"x": 0, "y": 0, "z": 0, "breite": 800}],
  "wand": {"hoehe": 500, "links": true, "rechts": true},
  "material": 1,
  "aussehen": {"boden": ["farbe:78603f", "farbe:967850"], "wand": ["farbe:c83c32", "farbe:dcdcdc"]},
  "hintergrund": true,
  "zielzeit": 1620,
  "teile": [{"x": 0, "y": 0, "z": 0, "art": 0}]
}
```

- `punkte` sind die fertig abgetasteten Querschnitte in ganzen Zahlen, höchstens 1024 auseinander. Blender rechnet die Kurve aus, der Build nicht. So hängt das Ergebnis
  nicht von der Blender-Version oder vom Rechner ab.
- Der Build nutzt nur Grundrechenarten und Wurzeln, kein `sin`/`cos`.
- Bei einer neuen Strecke sind `lists`, `floors` und `textures` leer. `racing_line` und `start` fehlen, solange sie automatisch sind.

### Im Build

Neue Dateien, jede mit einer Aufgabe:

| Datei | Aufgabe |
|---|---|
| `road.py` | aus `punkte` Ränder, Bodenflächen, Wände und die Mittellinie rechnen; Prüfungen der Form |
| `base.py` | aus Vorlage und Straße die leere Grundstrecke (`.GT`, beide Einträge gleich) |
| `cells.py` | Zellnummern eines leeren Rasters aus der Fahrlinie |
| `course.py` | Fahrlinie, Rücksetzorte, Kameraflug und Sammelteile |
| `ghost.py` | Zielzeit und Geist (`.TT`) |

`trackdir.build` ruft bei `strasse` zuerst `base.build` auf und gibt das Ergebnis dem vorhandenen Ablauf als Original. `cells.py` und `laps.py` benutzen dieselbe Regel für
„ab hier zählt der nächste Punkt“.

**Die Grundstrecke:**

- **Chunk 0:** ein Fangnetz, danach die Straße in Abschnitten von höchstens etwa 16 000 Länge. Das Fangnetz ist eine unendliche tödliche Ebene, 1500 unter dem tiefsten Punkt.
  Es wird vom Editor selbst erzeugt, nicht aus der Vorlage kopiert. Fehlt der Vorlage das tödliche Zellmuster, kommt es in Chunk 20 dazu.
- **Chunk 9, 11:** Fahrlinie auf der Mittellinie mit 14 bis 120 Punkten, Rücksetzorte alle etwa 2500, der letzte Eintrag für den fliegenden Start.
- **Beide Einträge der `.GT`** bekommen denselben Inhalt.
- **Chunk 1, 19:** nur der Kameraflug, einmal um die Strecke. **Chunk 6:** Sammelteile; die Arten kommen aus der Vorlage.
- **Chunk 10:** nur die Hintergrundfläche der Vorlage, unter die Straße geschoben, oder keiner. **Chunk 12, 15:** weg. **Alles andere** bleibt von der Vorlage.

**Vorlagen in diesem Teil:** RATMAZE1 (voreingestellt), SLICDICE, TOYSWEEP, DIY und SK8BOARD (Skateboard). Andere lehnt der Editor mit Grund ab.

### Prüfungen

Fehler mit Ort, wenn

- die Straße schmaler als 400 ist, am Start schmaler als 700, oder breiter als 3000,
- eine Kurve so eng ist, dass sich der Innenrand überschlägt, oder steiler als 45°,
- zwei Teile der Straße sich im Grundriss näher kommen als beide halben Breiten plus Wände,
- ein Punkt außerhalb von 500 bis 32 000 in x und y oder von −20 000 bis 0 in z liegt,
- die Runde kürzer als 12 000 oder länger als 160 000 ist (die Zielzeit muss unter 96 s bleiben).

Hinweise, wenn

- eine Kurve oder ein Knick im Gefälle Figuren abheben oder hängen lässt (Schwelle wird im Spiel gemessen),
- irgendwo mehr als 1024 sichtbare Einträge ins Bild kommen können (gerechnet, vorsichtig geschätzt),
- eine geänderte Fahrlinie nach einer neuen Form nicht mehr auf der Straße liegt.

### Zielzeit und Geist

Das Zeitfahren hat zwei Arten. **Turnier** vergleicht mit einer Zielzeit, die in der `.TT` der Strecke steht: Zahl der Geist-Proben × 40 ms. **Rennen** vergleicht mit dem
Rekord auf der Speicherkarte. Im Spiel gefahren: Eine eigene `.TT` als zweites `[[overlay]]` im Paket wird geladen, eine Zielzeit von 16,00 s wird angezeigt, eine Runde in 15,36 s
schlägt sie („SEHR GUT!“), bei 14,00 s kommt „ZU LANGSAM!“.

- **Zielzeit:** Rundenlänge / 1700 zu Fuß, / 1780 mit Skateboard, auf 40 ms gerundet; für den Eintrag der Art Rennen mal 1,18. Die Werte sind Mittelwerte aus 37 Originalen und streuen
  stark (zu Fuß liegt die Hälfte in 8 %). Darum ist die Zielzeit im Panel einstellbar (`strasse.zielzeit` in Hundertstelsekunden, sonst automatisch).
- **Geist:** ein erzeugter Geist fährt in der ersten Runde gleichmäßig die Fahrlinie ab. Er beginnt am Punkt 0. Mehr als 96 s Zielzeit passen nicht; dann lehnt der Build ab.
- **Größe:** Die Datei bleibt so groß wie das Original, sonst würde die Aufnahme des eigenen Geists kürzer.
- **Rekorde gehören zum Platz im Menü.** Eine schnellere Runde auf der neuen Strecke überschreibt beim nächsten Speichern den Rekord der Originalstrecke, und ein geschafftes Turnier zählt
  für sie. Umgekehrt steht auf der neuen Strecke der alte Rekord. Das ändert dieser Teil nicht. Die Anleitung und ein Hinweis beim Bauen raten zu einer eigenen Speicherkarte für neue Strecken.

### Größe und Netplay

Eine Runde wie im Vorversuch braucht etwa ein Zehntel des Platzes. Die vorhandene Prüfung in `pack` gilt weiter. Alle brauchen im Netplay dasselbe Paket, wie bisher.

## Prüfung

Kurz gehalten, wie vom Nutzer gewünscht:

- Beide Testsuiten, Blender-Kurztest, Disc-Check, 41 Exporte und die vorhandenen Projekte bytegleich.
- Rechnung über etwa 2000 zufällige Straßen: kein Absturz des Builds, Fangnetz überall darunter, jede Zelle auf der Straße führt weiter, Runden zählen auf der Linie und bis zum Rand.
- Im Spiel, je 1 bis 2 Rennen: das Oval auf allen fünf Vorlagen; eine große Strecke mit Gefälle, engen Kurven und mehreren Abschnitten; dieselbe mit Brücke, Hindernis und Bild;
  Zeitfahren; Zweikampf; Netplay mit 2 Teilnehmern.
- Eine Schlussprüfung des ganzen Codes.

## Was früh geklärt werden muss

In dieser Reihenfolge, jeweils mit Ausweg:

1. **Naht zwischen zwei Abschnitten in der Straße:** Geht die Fahrt darüber glatt, auch für Rivalen? Sonst überlappen sich die Abschnitte um ein Stück.
2. **Gefälle:** Ab welchem Knick heben Figuren ab? Danach richten sich Hinweis und Abtastung.
3. **Zweikampf** auf einer neuen Strecke (Eintrag 1).
4. **Vorlagen außer RATMAZE1.** Eine, die nicht läuft, fällt aus der Liste.
5. **1024 sichtbare Einträge** bei einer großen Strecke.

## Was dem Umsetzer bleibt

Genaue Form des Ovals zum Start, Aufteilung in Abschnitte, Weg der Kamera, Verteilung der Sammelteile, Wortlaut der Meldungen, Aussehen der Vorschau.

## Nachträge (2026-12-27): was anders gebaut ist

Der Entwurf oben bleibt, wie er freigegeben wurde. Wo er vom Gebauten abweicht, gilt dieser Abschnitt.

**Fragen von „Was früh geklärt werden muss“:** Nähte tragen ohne Überlappung. Figuren fahren bis 30° Steigung. Zweikampf und alle fünf Vorlagen laufen. Von den 1024
sichtbaren Einträgen waren höchstens 19 belegt.

**Straße und Prüfungen**

- Der **Start** hängt nicht am ersten Punkt. `road.py` sucht das geradeste Stück von 900 Länge, das mindestens 700 breit ist; `s = 0` ist seine Mitte.
- Der Punktabstand 1024 gilt im Grundriss. Die 45° gelten für die Bodenflächen, in Kurven also für den Innenrand.
- Zusätzliche Fehler: weniger als 8 Punkte, Rand jenseits von 32 767, zwei Punkte am selben Ort, Wandhöhe außerhalb 1 bis 3000, kein Platz für die acht Startplätze, Kurve zu eng für die Fahrlinie, mehr als 30 Sammelteile.
- **Hinweis zu Knicken:** nur an Kuppen, ab mehr als 15°. Zu engen Kurven gibt es keinen Hinweis, sie sind Fehler.
- **Der Hinweis zu 1024 sichtbaren Einträgen entfällt** (gemessen unter 1 je 1000 Länge).

**`strasse` in `track.json`**

- `material` ist ohne Angabe 0; die 1 im Beispiel oben ist nur ein Beispiel. `art` ist das ganze 16-Bit-Wort der Vorlage (RATMAZE1: 4097 und 36865), die 0 im Beispiel lehnt der Build ab.
- `racing_line` und `start` fehlen, solange sie automatisch sind; auch `mmtrack line` schreibt nur bei einem nötigen Umweg.

**Grundstrecke**

- **Chunk 5** bleibt nicht unverändert: Er bekommt die gefahrene Kamera von RATMAZE1 als letzten Eintrag, wo sie fehlt.
- **Zellnummern:** Eine Zelle bekommt ihren Punkt nach ihrem Platz entlang der Straße, nicht nach dem nächsten Linienstück (`cells.py`, 400 davor der nächste). Zellen, die eine Figur nacheinander lesen kann,
  nennen denselben oder einen benachbarten Punkt. Reichen Zellen von 512 nicht, nimmt der Build 256 oder 128.
- Ein Abschnitt hat zusätzlich höchstens 400 Objekte.
- Beide Einträge der `.GT` sind gleich bis auf den Baustempel (Chunk 13).
- Je Textur und Wandstil der Vorlage bleibt eine nicht gezeichnete Fläche als Muster für Hindernisse, Deko und Bilder.

**Hindernisse:** Die Straße besteht aus Bodenkästen, nicht aus Ebenen. Hindernisse stehen darum auf den Straßenflächen wie auf einer befahrbaren Fläche, aber ohne `boden` und auch über Knicken und Nähten
(`stand.on_road`). Für Strecken des Spiels ändert sich nichts.

**Zielzeit und Geist**

- Eintrag 1 (Rennen) wird bei 96 s gekappt, statt lange Runden abzulehnen. Seine Zeit zeigt das Spiel nirgends.
- Die Zielzeit prüft `pack`, nicht `build`.

**Blender:** Die Kurve hat wenige Punkte mit Griffen (das Oval 7) statt eines Punkts je Querschnitt. Unberührte Stücke behalten beim Export die Zahlen der Datei. Runde Kuppen werden so geteilt, dass kein Knick über 10° liegt.

**Kameraflug:** t³ liegt bei +0x10 und t² bei +0x18. Der Vorversuch hatte beides vertauscht.

**Prüfung:** Die 2000 Zufallsstraßen fahren fünf feste Spuren und haben einen Fehler nicht gefunden: In einzelnen Spuren kann eine Runde nicht zählen (NOTES.md, „Teil 17: Fehler“). Auch eine Straße gegen eine von Hand
geänderte Fahrlinie baute ohne Meldung. Beides ist behoben (f4c01c8).
