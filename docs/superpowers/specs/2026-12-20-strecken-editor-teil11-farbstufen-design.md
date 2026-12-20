# Strecken-Editor Teil 11: drei Farbstufen für eigene Bilder – Entwurf

Stand 2026-12-20. Vom Nutzer gewählt: je Bild drei Stufen, nämlich 16 Farben, 16 Farben gerastert
und 256 Farben. Den Trick mit Block-Paletten (mehrere 16-Farben-Paletten je Bild) merken wir für
später vor.

## Wozu

In Teil 10 bekommt jedes Bild 15 Farben plus durchsichtig. Flächige Schilder sehen damit gut aus,
Fotos und Verläufe dagegen fleckig und gestuft. Der Nutzer wollte ausdrücklich 256 Farben. Die
GPU der PS1 liest Texturen nur mit 4, 8 oder 15 Bit je Bildpunkt; mehr Farben kosten deshalb
immer mehr Grafikspeicher. Damit man je Bild zwischen Platz und Aussehen wählen kann, gibt es drei
Stufen:

| Stufe | Bildpunkt | Platz (256 × 256) | gut für |
|---|---|---|---|
| 16 Farben (wie Teil 10) | 4 Bit | 16 Kacheln | Schilder, Muster, Flächiges |
| 16 Farben gerastert | 4 Bit | 16 Kacheln | Verläufe, weiche Übergänge |
| 256 Farben | 8 Bit | 32 Kacheln | Fotos |

Erfolg heißt: In Blender stellt man am Bild-Material die Stufe ein, baut, und sieht das Bild im
Rennen so, wie die Stufe es verspricht, auch im Zweikampf und im Netplay.

## Ziele

- `track.json` `images.<name>` bekommt die optionalen Felder `"farben": 16 | 256` (fehlt das
  Feld, gilt 16) und `"raster": true | false` (fehlt das Feld, gilt false).
- Ohne die neuen Felder baut jede Strecke aus Teil 10 bytegleich.
- In Blender hat jedes `mm_bild_`-Material ein Auswahlfeld „Farben“ mit den Einträgen
  „16“, „16 gerastert“ und „256“; vorgegeben ist 16. Der Export schreibt das Feld nur, wenn es
  vom Standard abweicht. Der Import stellt das Feld wieder ein.

## Nicht-Ziele

- Block-Paletten: ein späterer eigener Teil.
- Eine gemeinsame 256-Farben-Palette für mehrere Bilder.
- 15-Bit-Bilder ohne Palette.
- Rastern im Spiel: Das Dither-Bit der GPU wirkt nur auf Gouraud-Farben, nicht auf Texturen.
  Gerastert wird deshalb beim Build.

## Anti-Ziele

- Ein Bild sieht im Spiel anders aus als die Stufe verspricht (verrutscht, falsche Seite,
  falsche Palette).
- Ein Build, der auf zwei Rechnern verschiedene Bytes ergibt (Netplay).
- Bilder aus Teil 10 ändern sich.

## Ansätze

1. **Stufe je Bild, vom Nutzer gewählt (gewählt).** Damit lässt sich vorhersagen, wie viel Platz
   ein Bild kostet. Ein neues Bild verändert die anderen nicht.
2. Automatisch 256 Farben, solange Platz ist. Verworfen: Ein neues Bild würde ein altes
   stillschweigend herunterstufen.
3. Immer 256 Farben. Verworfen: Dann passt nur ein Viertel so viele Bilder, und SCALECTR fällt
   ganz weg.

## Wie es gebaut wird

### Farben und Rastern (`images.quantize`)

- **Palette:** Median-Cut wie in Teil 10 (einschließlich `_split`) auf den ungerasterten Farben,
  mit höchstens 15 Farben (Stufe 16) oder 255 Farben (Stufe 256). Index 0 bleibt durchsichtig.
  Gibt es höchstens so viele verschiedene Farben wie Plätze, bekommt jede ihre eigene
  Palettenfarbe. Aus 0x0000 wird 0x8000.
- **Rastern:** Floyd-Steinberg, Zeile für Zeile von links nach rechts (nicht im Zickzack),
  ganzzahlig.
  - Gerechnet wird mit Kanälen in 8 Bit (0..255). Der Fehler eines Bildpunkts ist Wunschfarbe
    minus Palettenfarbe, beide in 8 Bit (5 Bit × 255 // 31).
  - Verteilt wird mit den Faktoren 7, 3, 5 und 1 und `// 16`, wie Python ganzzahlig teilt; so
    ist das Ergebnis überall gleich.
  - Durchsichtige Punkte bekommen keinen Fehler und geben keinen weiter.
  - Die Zuordnung zur nächsten Palettenfarbe ist dieselbe wie ohne Rastern (Quadratabstand in
    5 Bit, bei Gleichstand der kleinste Index). Sie wird auf die Wunschfarbe plus aufgelaufenen
    Fehler angewandt, begrenzt auf 0..255 und dann auf 5 Bit gerundet (`(v * 31 + 127) // 255`).
  - *Entscheidung des Entwurfs (Tempo):* Weil die Suche in 5 Bit läuft, lässt sie sich je
    15-Bit-Farbe zwischenspeichern; damit bleibt ein 256 × 256-Bild auch mit 255 Farben bei
    wenigen Sekunden. Reines Python, kein numpy: Blender und alle Netplay-Spieler bauen ohne
    Zusatzpakete und bitgleich.
- Ohne Rastern bleibt die Zuordnung genau wie in Teil 10.

### Platz im VRAM (`images.layout`)

- **Bilder mit 8 Bit:**
  - Je 64 Bildpunkte Breite und 32 Zeilen eine Kachel, also ⌈w/64⌉ × ⌈h/32⌉ Kacheln.
  - Die Texturseite bei 8 Bit ist 128 Halbwörter breit (u 0..255), ihr Anfang ein Vielfaches
    von 64.
  - Die Seite ist `bx = (x // 64) * 64`. Das Bild muss in `bx .. bx+127` liegen und darf
    nicht über x 1023 hinaus. In der Höhe gilt dieselbe Regel wie in Teil 10:
    `(y % 256) + h ≤ 256`, das Bild kreuzt also nie die Seitengrenze bei y 256.
  - `u0 = (x - bx) * 2`, `v0 = y % 256`.
- **Palette mit 256 Farben:** eine Zeile mit 256 Halbwörtern. Sie liegt in einem Streifen aus
  8 freien Kacheln nebeneinander in derselben Kachelzeile; ein Streifen nimmt 32 Paletten auf
  (eine je Zeile). CLUT-x ist der Anfang des Streifens, ein Vielfaches von 32 und damit von 16.
- **Reihenfolge:**
  1. Bilder mit 8 Bit, nach Größe absteigend, dann nach Name.
  2. Der Streifen bzw. die Streifen für ihre Paletten.
  3. Bilder mit 4 Bit.
  4. Die Paletten-Kachel(n) für 16 Farben.

  Innerhalb jeder Gruppe gilt dieselbe Anker-Reihenfolge wie in Teil 10 (`free`-Reihenfolge).
  Ein Streifen fängt an der ersten freien Kachel in `free`-Reihenfolge an, hinter der in
  derselben Zeile 7 weitere freie Kacheln folgen.
- **Fehler:**
  - Ein Bild mit 256 Farben ohne Platz: „Bild x (256 Farben, w × h) findet keinen Platz; auf
    16 Farben stellen oder kleiner machen“.
  - Kein Streifen frei: „keine 8 freien Kacheln nebeneinander für die 256-Farben-Palette“.
    Das betrifft zum Beispiel SCALECTR.
  - Für 4-Bit-Bilder bleiben die Meldungen aus Teil 10.
- **Slot:** bekommt `mode` (0 = 4 Bit, 1 = 8 Bit). Daraus setzt `retarget` die tpage-Bits 7–8;
  die Seiten-Bits 0–4 kommen aus `bx`/`by`.

### Vorbedingung im Spiel (Spike)

Bevor der Plan umgesetzt wird, prüft ein Wegwerf-Versuch im Spiel zwei Dinge:
- Ein 8-Bit-Bild in voller Breite 256, das über zwei 64er-Seitenspalten reicht, mit einer
  256er-CLUT in einem 8-Kachel-Streifen, erscheint scharf und farbrichtig.
- Dasselbe mit einem Bild, das nicht am Seitenanfang beginnt (u0 > 0).

Scheitert der Versuch grundsätzlich, wird angehalten und dem Nutzer berichtet.

*Entscheidung des Entwurfs (Teilerfolg):* Klappt nur ein Teil, geht es mit der Einschränkung
weiter, die der Versuch zeigt, und der Statusbericht nennt sie:
- klappt u0 > 0 nicht: 8-Bit-Bilder beginnen nur am Seitenanfang (`x % 64 == 0`);
- klappt das Überspannen zweier 64er-Spalten nicht: 8-Bit-Bilder höchstens 128 breit (dann
  Verkleinern auf 128 statt 256 an der längeren Seite und eine passende Meldung).
Tests und Meldungen passen sich daran an.

### Blender

- Auf `bpy.types.Material` kommt die Eigenschaft `mm_farben` als EnumProperty mit den
  Einträgen `16`, `16R` und `256`, Standard `16`. Sie erscheint im Panel des Add-ons, wenn das
  aktive Objekt ein `mm_bild_`-Material hat.
- **Export:** `16` → keine Felder; `16R` → `"raster": true`; `256` → `"farben": 256`.
- **Import:** Die Felder setzen `mm_farben` zurück.
  - `raster` mit `farben: 256` gibt es nur in von Hand geschriebenen Dateien. Der Build kann
    das (gerastert auf 255 Farben); Blender zeigt es als `256`, und ein erneuter Export lässt
    das Raster weg.
- **convert:** `from_meshes(..., images=...)` nimmt je Bild `(w, h, stufe)` statt `(w, h)`.

### Fehler (der Build bricht ab)

`farben` ist nicht 16 oder 256; `raster` ist kein Wahrheitswert; die Platzfehler oben. Alle
Meldungen beginnen mit „Bild <name>: “ (der Streifen-Fehler ohne Namen).

## Offen für den Bauenden

Die genaue Form der Tests, die Testbilder und die Aufteilung der Funktionen in `images.py`. Im
Spiel zu prüfen: RATMAZE1 mit je einem Bild jeder Stufe (Einzelrennen), dazu Zweikampf mit
8 Peers.
