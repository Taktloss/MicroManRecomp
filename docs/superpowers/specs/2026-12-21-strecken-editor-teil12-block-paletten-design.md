# Strecken-Editor Teil 12: Block-Paletten für eigene Bilder – Entwurf

Stand 2026-12-21. Vom Nutzer gewählt: Block-Paletten mit Blöcken von 64 × 64 Bildpunkten, als
weitere Farbstufe neben denen aus Teil 11. Der Versuch im Spiel ist gelaufen (NOTES.md,
„Teil 12: Spike Block-Paletten“).

## Wozu

Ein Bild mit 16 Farben (Teil 10/11) teilt sich eine Palette mit 15 Farben. Bei Fotos und bunten
Verläufen gibt das breite Farbflächen. 256 Farben helfen, kosten aber doppelt so viel
Grafikspeicher und einen 8-Kachel-Streifen, den SCALECTR nicht hat (DOMESTIC hat gar keine
freien Kacheln, dort gehen eigene Bilder weiterhin nicht).

Block-Paletten teilen ein Bild in Blöcke von 64 × 64 Bildpunkten; jeder Block bekommt seine
eigene 15-Farben-Palette. Ein Block braucht nur die Farben seiner Gegend, das Bild sieht damit
fast wie 256 Farben aus, belegt aber den Platz eines 16-Farben-Bildes plus ein paar Paletten.

Die Grenze der PS1: Eine Fläche (Polygon) hat genau eine Palette. Darum schneidet der Build jede
Fläche, die ein Blockbild zeigt, an den Blockgrenzen in Stücke. Das kostet Flächen und damit
Speicher der Strecke.

Erfolg heißt: In Blender stellt man am Bild-Material „16 Farben Blöcke“ ein, baut, und sieht das
Bild im Rennen deutlich glatter als mit 16 Farben, ohne Risse, Nähte oder verrutschte Stücke,
auf Deko, Wänden und Deckeln, auch im Zweikampf und im Netplay.

## Ziele

- `track.json` `images.<name>` bekommt das optionale Feld `"bloecke": true | false` (fehlt es,
  gilt false). Es lässt sich mit `"raster": true` kombinieren.
- Ohne `bloecke` baut jede Strecke aus Teil 10/11 bytegleich.
- In Blender bekommt das Feld „Farben“ zwei weitere Einträge: „16 Blöcke“ und „16 Blöcke
  gerastert“.
- Platz: Die Bildpunkte belegen dieselben Kacheln wie ein 16-Farben-Bild; dazu eine Palette je
  Block (ein 256 × 256-Bild: 16 Paletten).

## Nicht-Ziele

- Blöcke für 256 Farben (`farben: 256` mit `bloecke`): Fehler.
- Andere Blockgrößen als 64 × 64 oder eine Größe je Bild.
- Gemeinsame Paletten mehrerer Bilder oder Blöcke, die sich eine Palette teilen.
- Flächen sparen durch Zusammenfassen gleicher Blöcke.

## Anti-Ziele

- Risse oder Lücken zwischen den Stücken einer geschnittenen Fläche.
- Ein Stück zeigt Bildpunkte eines Nachbarblocks mit der falschen Palette.
- Ein Bild sieht verrutscht oder verzerrt aus gegenüber derselben Fläche ohne Blöcke (mehr als
  ein Bildpunkt Versatz an den Schnittkanten).
- Ein Build, der auf zwei Rechnern verschiedene Bytes ergibt (Netplay).
- Bilder und Strecken ohne `bloecke` ändern sich.

## Ansätze

1. **Der Build schneidet jede fertige Fläche mit einem Blockbild an den Blockgrenzen
   (gewählt).** Ein gemeinsamer Schritt für Deko, Wände und Deckel. In Blender muss niemand
   unterteilen.
2. Der Nutzer unterteilt in Blender selbst; der Build prüft nur. Verworfen: mühsam, und Wände und
   Deckel entstehen erst im Build.
3. Eine Palette je Fläche statt je Bildblock. Verworfen: Wände zeigen je Stück das ganze Bild,
   da gewinnt man nichts.

Blockgröße: 32 × 32 sieht besser aus, macht aber bis zu 64 Stücke je Wandstück; 128 × 128 spart
Flächen, bringt aber wenig. Der Nutzer hat 64 × 64 gewählt.

## Wie es gebaut wird

### Paletten und Indizes (`images.quantize` / `prepare`)

- **Blöcke:** Raster 64 × 64 ab der linken oberen Ecke des (verkleinerten) Bildes; Blöcke am
  rechten und unteren Rand sind kleiner, wenn w oder h kein Vielfaches von 64 ist. Anzahl
  ⌈w/64⌉ · ⌈h/64⌉, höchstens 16. Reihenfolge zeilenweise (oben links zuerst).
- **Palette je Block:** Median-Cut wie in Teil 10 mit 15 Farben, gerechnet auf den Bildpunkten
  des Blocks *plus einem Rand von 8 Bildpunkten in die Nachbarblöcke* (soweit das Bild reicht).
  Der Rand lässt benachbarte Blöcke ähnliche Farben wählen und mildert die Farbstufen an den
  Grenzen, die der Versuch zeigte. *Entscheidung des Entwurfs:* 8 Bildpunkte; der Bauende darf
  den Wert ändern, wenn ein Test im Spiel klar besser aussieht, und notiert das.
- **Zuordnung ohne Raster:** Jeder Bildpunkt nimmt die nächste Farbe der Palette *seines* Blocks
  (Regeln wie Teil 10: Quadratabstand in 5 Bit, kleinster Index bei Gleichstand; Alpha < 128 →
  Index 0).
- **Raster:** Floyd-Steinberg wie in Teil 11, *einmal über das ganze Bild*, wobei jeder
  Bildpunkt gegen die Palette seines Blocks gerundet wird. Der Fehler läuft über Blockgrenzen
  hinweg weiter; das verwischt die Grenzen zusätzlich.
- Ergebnis: eine Indexmatrix für das ganze Bild (wie bei 4 Bit) und eine Liste von Paletten
  (je 16 Halbwörter) in Blockreihenfolge. `Prepared` bekommt dafür z. B. `palettes` und die
  Blockgröße; die genaue Form wählt der Bauende.

### Platz im VRAM (`images.layout`)

- Die Bildpunkte liegen genau wie bei einem 4-Bit-Bild (dieselbe Platzsuche, dieselben
  Kacheln).
- Die Paletten kommen in die normalen Paletten-Kacheln für 16 Farben (64 Paletten je Kachel);
  ein Blockbild zählt dort so viele Paletten wie es Blöcke hat. Die Paletten eines Bildes müssen
  nicht in einer Kachel liegen.
- Reihenfolge und Meldungen wie in Teil 11 („Bilder: n Kacheln fehlen …“ rechnet die zusätzlichen
  Paletten mit).
- **Slot:** bekommt die CLUT je Block (z. B. Liste in Blockreihenfolge) und die Blockgröße.
  Ein Slot ohne Blöcke verhält sich wie bisher.

### Flächen schneiden (gemeinsamer Schritt)

Für jede fertige Fläche (Deko-Fläche, Wandstück, Deckelstück), die ein Blockbild zeigt:

- **Schneiden:** Die Fläche wird so geschnitten, wie die GPU sie zeichnet (Dreieck, oder Viereck
  als seine zwei Dreiecke), an den Linien u = u0 + 64·k und v = v0 + 64·k in ihrem
  UV-Raum. Die Lage der Schnittpunkte im Raum ergibt sich linear aus der UV-Zuordnung des
  Dreiecks. Jedes Stück liegt danach in genau einem Block.
- **Ohne Risse:** Ein Schnittpunkt auf einer Kante wird aus den beiden Endpunkten der Kante
  berechnet, in fester Reihenfolge der Endpunkte und mit derselben Rundung (wie `visual._cut`),
  damit beide Nachbarstücke exakt denselben ganzzahligen Punkt bekommen.
- **UV am Schnitt:** Ein Stück bekommt nur UVs innerhalb seines Blocks (64·k … 64·k + 63,
  relativ zu u0/v0). An einer Schnittlinie bei 64·k bekommt das Stück davor 64·k − 1, das
  Stück dahinter 64·k. (Der Renderer klemmt die Abtastung auf die UV-Grenzen der Fläche, siehe
  NOTES; so liest kein Stück in den Nachbarblock.) Das staucht jeden Block um höchstens einen
  Bildpunkt; im Versuch war das nicht zu sehen.
- *Entscheidung des Entwurfs (Rundung):* Schnittpunkte im Raum sind ganzzahlig. Ist eine Fläche so
  klein, dass das Runden um bis zu 0,5 Einheiten mehr als einen Bildpunkt ausmacht (Deko unter
  etwa 128 Einheiten für 256 Bildpunkte), wird das hingenommen: kein Fehler, keine Warnung. Die UV
  am Schnitt bleibt 64·k − 1 / 64·k.
- **Palette:** Jedes Stück bekommt die CLUT seines Blocks, sonst dieselben Bytes wie die
  ungeschnittene Fläche (tpage, Farbe 128, Art).
- **Form:** Stücke mit 3 Ecken werden Dreiecke, mit 4 Ecken Vierecke, größere Fächer aus
  Dreiecken/Vierecken. Ein Viereck, dessen UVs ein Parallelogramm bilden, darf der Bauende als
  Ganzes schneiden statt je Dreieck (spart Flächen; Ergebnis bildgleich). Die Windung bleibt die
  der ursprünglichen Fläche (Deko: beide Seiten wie bisher).
- **Reihenfolge der Stücke:** fest und nur von der Fläche abhängig (Netplay).
- Eine Fläche, die ganz in einem Block liegt, bleibt ein Stück.
- *Entscheidung des Entwurfs (Nachbarflächen):* Rissfrei müssen nur die Stücke einer Fläche
  untereinander sein. Neue Ecken auf Kanten zu anderen Flächen (Deckel gegen Wandoberkante, Deko
  mit UV-Naht) bekommen keine passenden Ecken im Nachbarn; Deckel und Wände treffen sich heute
  schon an solchen Stellen. Nachbarn mit stetiger UV-Zuordnung treffen dieselben Punkte, weil
  überall die Rundung von `visual._cut` gilt.

### Speicher der Strecke

- Mehr Flächen machen den Datenblock größer. Geprüft wird wie bisher nur beim Packen
  (`pack._check_blocks` mit `limits`): über der 2-MB-Reserve verlangt das Paket 8 MB RAM, über der
  8-MB-Reserve bricht `pack` ab. *Entscheidung des Entwurfs:* `build` prüft weiterhin nicht selbst
  (keine neue Grenze für bisher gültige Builds). Bekommt `pack` einen Streckenordner, dessen
  `track.json` Blockbilder hat, hängt es an beide Fälle (8 MB nötig, Abbruch) den Hinweis „Bilder
  mit Blöcken brauchen viele Flächen; weniger Blockbilder, kleinere Bilder oder 16 Farben ohne
  Blöcke verwenden“. Mit einer bloßen .GT-Datei bleibt die Meldung wie bisher.
- Reserve laut Versuch mit 2 MB: RATMAZE1 ≈ 279 KB, SCALECTR 0 (Bilder dort ohnehin nur mit
  8 MB, > 6 MB Reserve).

### Blender

- `Material.mm_farben` bekommt die Einträge `16B` („16 Blöcke“) und `16BR` („16 Blöcke
  gerastert“).
- **Export:** `16B` → `"bloecke": true`; `16BR` → `"bloecke": true, "raster": true`. Die anderen
  Stufen wie bisher.
- **Import:** setzt die Stufe aus den Feldern zurück. `bloecke` zusammen mit `farben: 256` gibt
  es nur von Hand; Import zeigt das als `256`.
- `convert.image_level` / `IMAGE_LEVELS` kennen die neuen Stufen.

### Fehler (der Build bricht ab)

- „Bild x: bloecke muss true oder false sein.“
- „Bild x: bloecke geht nur mit 16 Farben.“ (`farben: 256` mit `bloecke: true`)
- Die Platzfehler oben; der Speicher-Hinweis kommt beim Packen.

## Offen für den Bauenden

Die Form der Tests und Testbilder, die Aufteilung der Funktionen (`images.py`, ein eigenes
Modul für das Schneiden ist erlaubt), wo der Schnitt-Schritt in Deko und Blöcken aufgerufen
wird. Im Spiel zu prüfen: RATMAZE1 mit einem Blockbild auf Deko, Wand und Deckel (Einzelrennen,
Nearest und Bilinear), SCALECTR mit einem Blockbild 128 breit auf Deko (8 MB), dazu Zweikampf
mit 8 Peers.
