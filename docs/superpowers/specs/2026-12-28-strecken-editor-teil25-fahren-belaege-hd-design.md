# Strecken-Editor Teil 25: Sofort fahren, Figuren ganz zu sehen, Beläge je Abschnitt, HD-Bilder – Entwurf

Stand 2026-12-28, vom Nutzer freigegeben. Beim Planen ergänzt: „Wie ganze Strecke“ beim Belag, gemeinsamer HD-Ordner, siehe dort.

## Absicht

Wer eine Strecke baut, will sie sofort fahren und sie soll gut aussehen. Wünsche des Nutzers: „HD-Bilder und Beläge“, „beim Drücken von Fahren direkt auf die Strecke springen, im Moment kommt
immer noch Intro usw.“, und zur Figur auf der Burg: „da überlagert irgendwas“.

## Ziele

1. **Fahren** führt ohne Intro, Sprachwahl, Menü, Figuren- und Streckenwahl an die Startlinie.
2. **Figuren** sind auf neuen Strecken ganz zu sehen, die Straße malt nicht mehr über ihre Beine.
3. **Beläge je Abschnitt:** ab einem Straßenpunkt ein anderer Boden und eine andere Wand, bis zum nächsten Wechsel.
4. **HD-Bilder:** Ein eigenes Bild wird in voller Größe gezeigt, wenn HD-Texturen an sind; sonst wie bisher.

## Nicht-Ziele

- Eigenes Fahrverhalten je Belag, etwa Eis oder Schlamm. Der Belag ist hier nur Aussehen.
- Mehr Bilder, als in den Bildspeicher passen (Platzhalter-Trick), und bewegtes Wasser. Beides ist nicht untersucht.
- Beläge je Abschnitt auf Strecken des Spiels; dort lassen sich Texturen seit Teil 24 ersetzen.
- Neue Oberfläche des Editors und die unscharfe Schrift der Figurennamen: eigene Teile, siehe unten.

## Anti-Ziele

- Vorhandene neue Strecken sehen anders aus als vorher, abgesehen von den Beinen → Fehlschlag.
- Der Direktstart wirkt außerhalb von „Fahren“, etwa im normalen Spiel oder im Netplay → Fehlschlag.
- HD-Bilder ändern Spiellogik oder Netplay-Abgleich → Fehlschlag.
- Bilder von der Disc geraten in ein HD-Paket → Fehlschlag. Hinein kommen nur Bilder, die der Nutzer selbst eingefügt hat, und die Muster des Editors.

## Gemessen (2026-12-28, Burggraben, Wegwerf-Fassung)

| Frage | Ergebnis |
|---|---|
| Direkt ins Rennen? | **Geht.** Auf dem Sprachbildschirm 41 Bytes der Rennwahl gesetzt und Teil 3 (`PRERACE`) angefordert: Vorspann mit richtiger Strecke und fünf Figuren, danach lud das Spiel das Rennen selbst. |
| Warum nicht gleich Teil 2 (`GAME`)? | Lädt, bleibt aber ohne Bild stehen. Die Streckenwahl geht auch immer über Teil 3. |
| Warum fehlen Beine? | Das Spiel sortiert nach der mittleren Tiefe einer Fläche. Straßenflächen sind bis 512 groß, auf Mice N Easy im Mittel 319 (alle flachen Flächen). |
| Hilft 256? | Deutlich: Figur in 4 von 6 Bildern ganz, vorher fehlte mehr. In 2 Bildern fehlt noch etwas an den Füßen. Streckendaten +115 KB. |
| HD-Bilder auf eigenen Strecken? | **Geht** ohne Änderung an `psxrecomp`: 124 Kacheln durch 1024er-Bilder ersetzt, 140 392 Zeichenaufrufe trafen. Bei 960 × 720 ist der Unterschied klein. |

**Nicht ausprobiert:** Sprung schon während des Intros, „PRESS START“ von selbst überspringen, ob Zeit und Menü nach so einem Rennen stimmen, Kosten kleiner Flächen für das Tempo, HD-Bilder ohne vorheriges
Sammeln im Spiel, HD bei hoher Auflösung.

## Ansätze

**Direkt starten**

1. **Kleines Plugin im Spiel (gewählt).** Setzt die Rennwahl und fordert den Vorspann an. Schnell und genau. Nur der Testordner des Editors schaltet es ein. Das Spiel muss dafür einmal neu gebaut werden.
2. Der Editor drückt die Tasten über die Debug-Schnittstelle. Ohne Neubau, aber langsam und anfällig; man sieht alle Menüs vorbeirauschen.
3. Ein gespeicherter Spielstand kurz vor dem Rennen. Am schnellsten, geht aber bei jedem neuen Bau des Spiels kaputt.

**HD-Bilder**

1. **Beim Bauen ausrechnen (gewählt).** Die Kacheln heißen nach einer Prüfsumme ihres Inhalts, und den kennt der Bau. Niemand muss erst im Spiel sammeln.
2. Im Spiel sammeln und zuordnen, wie im Versuch. Umständlich und nur für gefahrene Stellen.

## So sieht es aus

**Fahren:** Klick, das Spiel öffnet sich, der Vorspann der Strecke mit Ladebalken erscheint, dann steht man am Start. Gefahren wird mit V4 gegen vier Computerfahrer, wie im Einzelspieler-Rennen. Nach dem Rennen kommt man
ins normale Menü. Hat das Spiel das Plugin noch nicht (ältere Fassung), startet es wie bisher, und der Editor sagt das.

**Belag:** Einen Straßenpunkt anklicken, dort steht:

```
 Straße ab diesem Punkt
   Boden   [▦ Pflaster]   [Wie davor] [Wie ganze Strecke]
   Wände   [▦ Brüstung]   [Wie davor] [Wie ganze Strecke]
```

- Beim ersten eigenen Belag endet er von selbst am nächsten Punkt. Sonst gälte er einmal rundherum, weil die Strecke ein Kreis ist.

- Der Belag gilt vom Punkt an in Fahrtrichtung bis zum nächsten Punkt mit eigenem Belag. Ohne eigenen Belag gilt der der ganzen Strecke, samt Wechsel von Boden 1 und 2.
- Ein eigener Belag hat keine zweite Farbe im Wechsel.
- Draufsicht und 3D zeigen ihn sofort; Punkte mit Wechsel sind markiert.
- „Richtung umkehren“, Punkt löschen und Punkt einfügen lassen jeden Abschnitt aussehen wie vorher.

**HD:** Der Ordner behält Bilder schon heute bis 2048 × 2048 im Original; daraus entsteht die große Fassung. An der Auswahl steht „HD“. Mehr ist nicht einzustellen. Die eingebauten Muster gibt es nur klein; sie vergrößert das Spiel wie bisher.

## Technik

- **Plugin** (`mods/plugins`, eigenes Paket, standardmäßig aus): wartet auf den ersten ruhigen Zustand, schreibt die 41 Bytes, fordert Teil 3 mit demselben Rückruf an wie die Streckenwahl (`0x8003B7E0`). Ziel ist, das Intro
  gar nicht zu zeigen; geht der Sprung dort nicht, überspringt es das Intro und springt danach. „PRESS START“ bestätigt es einmal selbst. Im Netplay tut es nichts. Adressen und Belege kommen nach `NOTES.md`.
- **Straßenflächen:** höchstens 256 statt 512. Der Bau misst den Platz und geht auf 512 zurück, wenn die Strecke sonst nicht passt, und sagt das. Für die restlichen Füße probiere ich zuerst kleinere Flächen quer zur Kamera.
  Pakete neuer Strecken ändern sich dadurch einmalig; umgebaute Originalstrecken bleiben bytegleich.
- **Belag:** wahlfreie Einträge am Straßenpunkt. Alte Ordner ohne sie bauen bis auf die kleineren Flächen gleich. Blender lässt sie stehen.
- **HD-Paket:** Der Bau rechnet je Kachel Prüfsumme und Ausschnitt und legt PNG-Dateien an. „Installieren“ legt sie in einen
  gemeinsamen Unterordner des Texturordners, mit einer Liste je Strecke. So stören sich zwei Strecken mit demselben Bild nicht, und gelöscht wird nur, was keine Strecke mehr braucht. Im Testordner ist der Texturordner heute ein Verweis auf den echten; er wird dort ein eigener. Beim Weitergeben liegt neben dem Paket ein zweiter Ordner mit den Bildern.
- Keine Änderung an `psxrecomp` oder `recomp-ui`.

## Reihenfolge

1. Direktstart, 2. Straßenflächen, 3. Beläge, 4. HD-Bilder. Jede Stufe ist für sich fahrbar. Vor Stufe 1 kommt der Versuch mit dem Sprung während des Intros, vor Stufe 2 die Messung des Tempos.

## Prüfen

- Direktstart: Zeit vom Klick bis zum Start vorher und nachher; 5 Starts hintereinander; Rennen beenden, Menü, zweites Rennen; normaler Start und Netplay zu zweit unverändert.
- Beine: Vergleichsbilder an denselben Stellen, eben, am Hang und an der Kreuzung; Tempo mit der längsten Strecke.
- Beläge: umkehren, einfügen, löschen, rückgängig; vier verschiedene Beläge auf der Burg; Bildvergleich Vorschau und Spiel.
- HD: berechnete Dateinamen gleich den im Spiel gesammelten; an, aus und ohne die Bilder fahren.
- Umgebaute Originalstrecken: 41 von 41 bytegleich. Alle Testsuiten, ein Rennen mit fünf Figuren.

## Danach, je mit eigenem Entwurf

- **Teil 26, neue Oberfläche:** schicker und leichter zu bedienen, dazu die Editorfunktionen, die noch fehlen. Ein Designvorschlag ist in Arbeit.
- **Schrift der Figurennamen:** Das Original ist etwa 13 Punkte hoch und verwaschen, die HD-Vergrößerung macht daraus Kleckse. Möglich sind selbst gezeichnete Namensschilder oder eine sanftere Vergrößerung kleiner Schrift;
  das Zweite wäre eine allgemeine Änderung an `psxrecomp` und braucht eine eigene Zustimmung.

## Ergebnis (2026-12-28)

- Gebaut: Direktstart beim Fahren, Beläge je Abschnitt, 38 Muster (auch Rennstrecke und Landstraße), eigene Bilder in HD, Schalter „Skip Intro“,
  Ladebalken beim Laden und Bauen, Kreis und Schatten der Figuren vor der Straße.
- HD im Spiel: 114 von 114 Bildern der Burg gefunden, keines doppelt. Netplay einer mit, einer ohne HD: `desync` 0, 142 von 142 Prüfsummen gleich.
- 41 von 41 Originalstrecken bleiben ohne Änderung bytegleich.
- Prüfer: vier wichtige und zwei kleine Funde behoben. Zurückgestellt: sehr große Strecken werden zweimal gebaut; unter Windows ohne Verknüpfungen wird ein
  gewählter HD-Ordner namens `replacements` samt Nachbarordnern kopiert.
- Nicht geprüft: 26 der neuen Muster im Spiel, Windows, „Fahren“ von Hand.
