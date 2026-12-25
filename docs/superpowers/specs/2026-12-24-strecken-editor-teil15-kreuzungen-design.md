# Strecken-Editor Teil 15: Kreuzungen – Entwurf

Stand 2026-12-24, Nachträge vom 24. und 25.12. am Ende (N1 bis N10; im Text verwiesen). Grundlage: `.superpowers/research/teil15-versuche.md` (im Spiel gemessen) und `teil14-bruecken.md` (Code gelesen),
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
  Rivalen fahren über die Brücke. (Mit eigenem Abschnitt gemessen; der Build käme bei dieser Brücke ohne aus.)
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
2. Einen eigenen Abschnitt bekommt **eine zusammenhängende Brücke**, wenn der erste Lauf an ihren Flächen mit `offen` und ohne
   `section` scheitert, weil
   - die Figur dort ausscheidet, oder
   - kein vorhandener Abschnitt die Fläche trägt oder ihr Untergrund dort tödlich ist (Fehler aus `sections._place`; gerechnet
     bei 479 von 1210 Musterplatten quer über die Linie).
3. Der Bau wird mit diesen Abschnitten wiederholt. Die Abschnitte aller übrigen Flächen werden aus dem ersten Lauf **festgehalten**,
   nicht neu gewählt.
4. Dieselbe Fahrt (`bridge.verdict`) prüft noch einmal, jetzt mit der neuen Sektion. In einer Brücke mit eigenem Abschnitt ist
   **jedes** Ausscheiden ein Fehler, auch auf Rampen ohne `offen`; die Abhilfe ist dann, die Rampen ebenfalls offen zu setzen.

Alle Auslöser sind heute Fehler, darum ändert sich kein Projekt, das heute baut. Braucht nur einer der beiden Einträge der `.GT`
den Abschnitt, bekommen ihn beide (auf 21 von 41 Strecken unterscheiden sie sich); Punkte und Zellen werden je Eintrag gerechnet.

**In den Abschnitt kommen** alle nicht tödlichen Flächen der Brücke aus Einträgen mit `offen`, auch ihre massiven Rampenfüße. Einträge
ohne `offen` und tödliche Flächen bleiben, wo sie sind. Hat eine Fläche `section` von Hand, gibt es keinen eigenen Abschnitt, sondern
einen Fehler, der sagt, dass `section` weg muss.

### Umweg, Verbindung oder Abkürzung

Für **jedes Paar von Auffahrten** einer Brücke mit eigenem Abschnitt vergleicht der Build zwei Wege, immer mit der endgültigen Linie:

- **Über die Brücke:** kürzester Weg entlang ihrer Flächen, in 3D.
- **Entlang der Fahrlinie:** Beide Auffahrten werden auf das Linienstück ihrer Straße projiziert; es zählt der kürzere der beiden Wege im Ring.

Spart die Brücke mehr als **ein Viertel** und mehr als **500 Einheiten**, ist sie eine **Abkürzung → Fehler**, sonst ist sie erlaubt.
(Setzung von mir. Die Brücke aus dem Vorversuch, die auf eine andere Straße führt, spart rund 38 % und bleibt damit ein Fehler. Die 500 fangen Messfehler
bei kurzen Brücken ab.) Ein Umweg spart nichts. Führt die Linie über die Brücke, ist die Ersparnis von selbst etwa null; ein
weiterer Ast, der die Linie verlässt, wird trotzdem geprüft. (Nachtrag: an derselben Auffahrt 1500, siehe N1; was als Auffahrt zählt, siehe N3.)

Eine Auffahrt ohne brauchbaren Punkt bleibt beim Hinweis „Von einer Seite …“ aus Teil 14.

**Verbindungen ohne eigenen Abschnitt:** Überspringt die verlegte Linie gerade die gekreuzte Straße, baut die Brücke schon heute in
einem vorhandenen Abschnitt, weil `line.retag` die Straße darunter umschreibt. Das bleibt so.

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

**Punkt je Zelle:** Wo die Linie über die Brücke läuft, das Ende des nächsten Linienstücks, Höhe eingerechnet. Auf allen übrigen Teilen
nach der Lage zwischen den Auffahrten bzw. zwischen Auffahrt und Linie, gemessen entlang der Brücke. Die Punkte dazwischen werden der Reihe
nach durchgezählt, höchstens einer je Zelle. Gleichstände werden nach fester Reihenfolge entschieden. (Nachtrag: siehe N4.)

Die Zellen entstehen mit `NO_NODE`, damit `line.retag` sie überspringt, und werden **danach** beschriftet, in der gebauten Strecke und im Stand
für die Prüfung gleich.

### Aufbau der Sektion

Am Ende von Chunk 0, damit alle vorhandenen Nummern gelten; `count` + 1. Einheitsdrehung, Versatz = −Ecke, Ecken = Hülle der Flächen, danach
wie in `drive.apply` gehoben. `+0xC2` = 1, `+0xAA` = 0. Drei Fallen aus dem Vorversuch, jede mit eigenem Test:

- `+0xC4` = **0**. Die Vorlage TRAIN2 S27 trägt dort 2, damit wäre die Sektion unsichtbar und ohne Boden.
- `+0x14` = nx · ny des Zeichenrasters, sonst fehlen Teile im Bild.
- Die bisher letzte Sektion braucht ihre echte Größe, falls dort 0 steht.

Die leere Sektion entsteht **vor** `drive.apply` und bringt schon eine Polygonliste in einer Rasterzelle mit, denn ohne sie nimmt `drive.apply`
nichts an; das gilt auch für unsichtbare Brücken (`visible: false`). (Nachtrag: siehe N2, N5 und N6.) Danach laufen die vorhandenen Wege (`drive.apply`, `decor.apply`).
Die sichtbaren Oberseiten dieser Flächen werden in der neuen Sektion gezeichnet, nicht in der, die `decor.section_of` wählen würde. Der Bau der
Sektion bekommt ein eigenes Modul in `tools/mmtrack`.

### Grenzen

- Höchstens **56 Sektionen** je Strecke, mehr ist nicht belegt. Darüber → Fehler.
- Speicher: Jeder Abschnitt kostet einige hundert Bytes plus 8 Bytes je Zelle. Die Grenze je Strecke prüft wie bisher `pack`.

### Meldungen

(Nachtrag: Zwei Texte sind geändert, siehe N7.)

| Art | Text (nach „Befahrbar <name>: “) |
|---|---|
| Fehler, neu | „Diese Brücke ist eine Abkürzung: Sie verbindet Punkt <a> und Punkt <b> der Fahrlinie und lässt das Stück dazwischen aus. Fahrlinie über die Brücke legen oder die Brücke auf die eigene Straße zurückführen.“ |
| Fehler, neu | „Diese Brücke braucht einen eigenen Streckenabschnitt; dafür section weglassen.“ |
| Fehler, neu | „Die Strecke hätte mehr als 56 Abschnitte; weniger Kreuzungen bauen.“ |
| Fehler, neu | „Auf <Eintrag> scheidet die Figur aus; für eine Kreuzung müssen auch die Rampen unten offen sein.“ |
| Fehler, wie bisher | Ausscheiden auf offenen Flächen trotz eigenem Abschnitt: Text aus Teil 14 |
| Hinweis, neu | „Die Brücke kreuzt einen anderen Teil der Strecke und bekommt einen eigenen Abschnitt. Wer von ihr auf die fremde Straße fällt, scheidet aus.“ |

### Blender

Keine neuen Felder. Die neuen Meldungen erscheinen beim Bauen wie bisher. Für eine Verbindung legt der Nutzer die Punkte der Fahrlinie
von Hand über die Brücke (vorhanden seit Teil 7).

## Netplay

Alles steht in der `.GT`; der vorhandene Paketabgleich erzwingt gleiche Daten. Im Spieltest kommt eine Verbindung mit wechselnden Punkten dazu.

## Prüfung

- **Einheitentests:** Aufbau der Sektion samt der drei Fallen; Umweg, Verbindung, Abkürzung und beide Grenzen; drei Auffahrten mit Linie
  über nur zwei davon; Rampen ohne `offen`; alle Auslöser; unsichtbare Brücke; `section` von Hand; 56 und 57 Sektionen; Strecke, deren letzte Sektion Größe 0 hat; beide Einträge; verlegte Linie.
- **Bytegleich:** alle vorhandenen Ordner und 41 frische Exporte, dazu Brücken aus Teil 14, die heute bauen.
- **Alle 41 Strecken:** Musterkreuzungen quer über fremde Kanten bauen und nachrechnen, wie viele abgelehnt werden und warum.
- **Im Spiel:** Umweg und Verbindung über den echten Weg aus Blender, hin und zurück, unten durch, Rennen mit Rivalen über mehrere Runden,
  mindestens drei Strecken, Kamera auf der Brücke, eine unsichtbare Kreuzung. Eine Verbindung, die eine Straße kreuzt, die auf der Linie bleibt
  (nur sie braucht den eigenen Abschnitt), und die Verbindung aus dem Vorversuch ohne eigenen Abschnitt. Netplay zu zweit auf der ersten
  der beiden, mit Vergleich der Prüfsummen. (Nachtrag: `la` und `np` siehe N8.)

## Bekannte Grenzen für die Anleitung

- Herunterfallen auf die fremde Straße heißt ausscheiden.
- Rampen sind am Fuß massiv und sperren die Straße, auf der sie stehen.
- Liegt ein Rücksetzpunkt unter einer Rampe, landet die Figur auf der Rampe und fährt von dort weiter. (Nachtrag: Rücksetzorte siehe N9.)

## Dem Bauenden überlassen

Name und Schnitt des neuen Moduls, Verfahren für die Wege entlang der Brücke, wie der zweite Baulauf angestoßen wird.

## Nachträge (2026-12-24)

Abweichungen des Baus vom Entwurf, Stand a3c6842. Der Text oben ist sonst unverändert.

- **N1, Grenze an derselben Auffahrt:** Zwischen zwei Punkten an **einer** Auffahrt gilt erst eine Ersparnis über 1500 als Abkürzung, sonst weiter über 500.
  Das Viertel gilt immer. Grund: Rampenfüße in Kurven sparen rechnerisch 700 bis 850, stille Abkürzungen über eine niedrige Platte 4000 bis 5600.
  Preis: Eine niedrige Platte darf an derselben Auffahrt bis 1500 sparen, ohne Meldung.
- **N2, erstes Dreieck:** Das unsichtbare Dreieck, mit dem die leere Sektion beginnt, hat drei gleiche Ecken. Ein echtes war im Spiel als grauer Fleck zu sehen.
- **N3, Wege:** Es gibt einen Weg je Auffahrt **und** Startpunkt-Nummer, nicht nur einen je Auffahrt. Die Seite einer niedrigen Platte kann an zwei Straßen
  zugleich liegen; sonst bliebe die Abkürzung dazwischen unbemerkt.
- **N4, Zellen nach einer Formel:** Jede Zelle bekommt die Mitte dessen, was die Abstände erlauben, auch die Zellen an den Auffahrten und unter der Linie.
  Nachbarn liegen nie mehr als einen Punkt auseinander. Mit festen Werten an den Auffahrten schied die Figur am Fuß aus. Grenzen: mehr
  Punkte als Zellen zwischen zwei Auffahrten und mehr als die halbe Runde auf der Brücke; `bridge.verdict` lehnt beides ab.
- **N5, Unterkante und Unterseite massiver Flächen:** In der eigenen Sektion reicht eine massive Fläche bis zum obersten echten Boden unter ihr. Es zählt nur Boden
  weniger als dicke + 246 unter ihrem tiefsten Punkt, gemessen mindestens 2 innerhalb des Umrisses. Liegt irgendwo kein solcher Boden,
  bekommt sie eine Unterseite wie eine Platte (Kopfstoß). Folge: Ein überstehender Fuß kann eine dicht darunter liegende Straße sperren.
- **N6, Seitenflächen:** Auch sichtbare Seitenflächen, für die sonst keine Sektion passt, werden in der eigenen Sektion gezeichnet, nicht nur die Oberseiten.
- **N7, Meldungen:** Die Abkürzung nennt jetzt beide Auffahrten mit (x, y), hat einen eigenen Text für zwei Auffahrten am selben Punkt und rät am Ende, höher oder
  daneben zu bauen, falls die Brücke nur eine erhöhte Fläche streift. Ausscheiden trotz eigenem Abschnitt hat einen eigenen Text statt dem aus Teil 14.
  Wortlaut: `docs/strecken-editor.md`, „Meldungen zu Kreuzungen“.
- **N8, `la` und `np`:** Die Brücken aus dem Vorversuch auf LASER und RATMAZE1 bauen ohne eigene Sektion, wie schon auf master. Ihre Messwerte stammen aus
  von Hand angehängten Sektionen und belegen den Weg, nicht das Ergebnis des Builds.

## Nachträge (2026-12-25)

- **N9, Rücksetzorte (8df337c, 2b146a8, Korrekturrunde nach be28b0d):** Der Entwurf ließ Chunk 11 unverändert. Der Spieltest zeigte, dass die Orte, an denen Figuren zurückkommen, nach
  einer Verbindung neben der Linie liegen; im Zweikampf schieden alle immer wieder aus. Neu ist `respawn.py`: Bei **geänderter Linie** behalten Einträge an
  der neuen Linie ihren Ort und bekommen eine neue Distanz, die übrigen rücken auf die Linie. Verlegte Orte meiden tödlichen Boden, Lücken, massive Körper,
  eigene Hindernisse und fremde Straßen; findet sich keiner, gilt der Ort davor, mit Hinweis. Anzahl und Reihenfolge bleiben gleich. Bei **unveränderter
  Linie** bleibt der Chunk bytegleich; liegt etwas Eigenes auf einem Rücksetzort, gibt es einen Hinweis.
  Eigene Hindernisse zählen in der Höhe, in der das Spiel sie als Wand prüft (bis 1960 über der Oberkante, 245 unter dem Boden).
- **N10, Zellen mit Bit 0 (ff60a8a):** `line.retag` nummeriert jetzt auch sie um. Der Fehler stammt aus Teil 7: Das Spiel liest ihre Punktnummer, mit einer alten schied
  die Figur zu Unrecht aus (auf ROLLERCO gemessen).
- **Folge für das Anti-Ziel „andere Bytes“:** Projekte mit geänderter Linie bauen durch N9 und N10 absichtlich anders als vorher und sollten einmal neu gebaut
  werden. Mit originaler Linie bleibt alles bytegleich.
