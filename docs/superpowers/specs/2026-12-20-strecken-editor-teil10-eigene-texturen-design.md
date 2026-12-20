# Strecken-Editor Teil 10: eigene Texturen – Entwurf

Stand 2026-12-20. Vom Nutzer gebilligt: 16 Farben je Bild reichen erst einmal, 256 Farben wären
später schön. Vorversuch: NOTES.md, „Teil 10: Spike eigene Texturen“.

## Wozu

Bisher kann eine Strecke nur die Bilder zeigen, die sie mitbringt (Teil 2: umfärben mit der
vorhandenen Palette). Auf RATMAZE1 sind das nur durchsichtige Krümel. Deko (Teil 9) und
Hindernisse (Teil 5) sollen eigene Bilder tragen: Holz, Schilder, Muster, was man in Blender auf
ein Mesh legt. Erfolg: Man legt in Blender ein Bild auf, baut, und sieht es im Rennen, auch im
Zweikampf und im Netplay.

## Ziele

- In Blender ein Material `mm_bild_<name>` mit einem Bild (Image-Texture-Knoten). Es geht auf
  Deko-Flächen (Teil 9) und auf sichtbaren Hindernissen (Teil 5, als Wandstil).
- Der Export legt das Bild als PNG unter `textures/eigene/<name>.png` ab und trägt es in
  `track.json` ein.
- Der Build rechnet jedes Bild auf höchstens 256 × 256 Bildpunkte und 16 Farben mit eigener
  Palette herunter, legt es in freie VRAM-Kacheln und zeigt es über eine Polygonvorlage der
  Strecke mit umgestellter Texturseite und Palette.
- Ohne eigene Bilder bleibt die Strecke bytegleich.

## Nicht-Ziele

- 256 Farben (8 Bit). Später als eigener Schritt; das Format soll es nicht verbauen.
- Eigene Bilder auf Original-Streckenpolygonen (dort bleibt Teil 2: umfärben).
- Kacheln (UV über das Bild hinaus wiederholen): wie in Teil 9 unterteilen.
- Animierte oder durchscheinende Bilder (halbtransparent). Durchsichtig (Alpha < 128) geht.

## Anti-Ziele

- Bilder von Figuren, Anzeige oder Menüs im Rennen kaputt (falsche VRAM-Stelle).
- Ein Hänger beim Laden oder ein Netplay-Desync.
- Ein Build, der still ein anderes Bild zeigt als in Blender (falsche Farben, verrutschte UVs).

## Befunde, auf denen das baut (Spike)

- Streckentexturen liegen in 32 × 32-Halbwort-Kacheln ab x 512, y 128. Die Kachelliste im
  MUNG-Kopf sagt, wohin jede kommt. Mehr Kacheln laden geht (RATMAZE1 +3 je Eintrag), kostet
  keinen Heap, Bild und Palette liegen im Spiel genau dort.
- Was eine Strecke frei lässt, belegen im Rennen nur Menüreste. Andere Originalstrecken legen dort
  ihre Texturen ab; das Spiel braucht die Stellen im Rennen also für nichts anderes.
- Eine Art-12-Vorlage mit tpage auf die neue Seite (4 Bit), CLUT auf die neue Palette, UV im Bild
  und Farbe 128 zeigt das Bild scharf und farbrichtig, im Einzelrennen und mit 8 Peers.

## Ansätze

1. **Neue Kacheln an Stellen, die andere Originalstrecken nutzen (gewählt).** Frei für eine
   Strecke ist jede Kachelstelle, die mindestens eine der 41 Originalstrecken belegt und diese
   Strecke nicht. Belegt für RATMAZE1. Die Vereinigung hat 184 Kachelstellen (= DOMESTIC allein);
   RATMAZE1 nutzt 12, hat also 172 frei (etwa 11 Bilder 256 × 256), SCALECTR 8, DOMESTIC keine.
2. Freie Texel innerhalb der eigenen Kacheln der Strecke nutzen: kein neuer Platz, aber meist
   winzig und zerstückelt. Verworfen.
3. 15-Bit-Bilder ohne Palette: viermal so viel Platz wie 4 Bit. Verworfen; 8 Bit kommt später.

## Wie es gebaut wird

### track.json

```json
"images": {"schild": {"file": "textures/eigene/schild.png", "size": [256, 128]}}
```

- Name: `[a-z0-9_]`, 1–32 Zeichen. Fehlt `images` oder ist es leer: bytegleich.
- `size` = Größe nach dem Verkleinern, vom Export geschrieben (Regel unten, in Build und Blender
  gleich umgesetzt, Test vergleicht beide). Passt das PNG nicht mehr dazu (Bild ausgetauscht),
  bricht der Build ab: „Bild schild hat jetzt 300 × 200, exportiert war 256 × 128; neu exportieren“.
  *(Entscheidung beim Schreiben: verhindert still verrutschte UVs.)*
- Deko-Stil `bild:<name>`. `uv` dann in Bildpunkten des verkleinerten Bildes, 0..w-1, 0..h-1;
  ohne `uv` liegt das ganze Bild einmal auf der Fläche.
- Hindernis-Stil `bild:<name>`: Wände in Kacheln zu 1024 × 1024 Einheiten (wie die Farbstile,
  `COLOR_TILE`), der Deckel in 1024er-Stücken; jedes Stück zeigt das ganze Bild einmal.
  *(Entscheidung beim Schreiben: gleiche Größe wie Farbhindernisse, unabhängig von Bildpunkten.)*

### Bild aufbereiten (Build)

- PNG lesen mit `png.read` (8 Bit RGB/RGBA, wie heute). Andere Formate macht der Blender-Export
  zu PNG.
- Verkleinern, wenn eine Seite > 256: die längere Seite wird 256, die kürzere
  max(1, (kurz × 256 + lang // 2) // lang) (ganzzahlig gerundet). Mittelwert der Quellpunkte
  (Box-Filter, nur Punkte mit Alpha ≥ 128 zählen für die Farbe; durchsichtig, wenn weniger als
  die Hälfte deckt), ganzzahlig und deterministisch. Nie vergrößern.
- Alpha < 128 → Farbe 0 (durchsichtig, wie Teil 2). Sonst 15-Bit-Farbe (5 Bit je Kanal).
- Auf 15 Farben + durchsichtig: Median-Cut auf den 15-Bit-Farben, feste Reihenfolge bei
  Gleichstand, Zuordnung zur nächsten Palettenfarbe (kleinster Index bei Gleichstand). Kein
  Dithering. Eine Palettenfarbe 0x0000 (schwarz) wird zu 0x8000 (STP gesetzt), damit sie nicht
  durchsichtig wird.

### Platz im VRAM

- Feste Tabelle `ORIGINAL_TILES`: die Vereinigung der Kachelstellen aller 41 Originalstrecken
  (aus der Disc einmalig erhoben, 184 Stellen; beide MUNG-Einträge jeder Strecke tragen dieselben
  Stellen; `check` vergleicht die Tabelle mit der Disc).
- Frei = Tabelle minus eigene Kacheln der Strecke.
- Ein Bild braucht ⌈w / 128⌉ × ⌈h / 32⌉ Kacheln (4 Bit: 128 Bildpunkte je Kachelbreite) und
  muss innerhalb einer Texturseite liegen (64 Halbwörter breit, 256 Zeilen; u, v sind 8 Bit).
- Platzierung: Bilder nach Größe absteigend (dann Name), je Bild die erste passende Stelle in
  fester Reihenfolge (Seite, dann y, dann x), nur ganze freie Kacheln. Paletten: 16 Halbwörter
  je Bild, in einer eigenen freien Kachel (bis zu 64 Paletten), CLUT-x Vielfaches von 16.
- Passt nicht alles: Fehler mit Zahl der fehlenden Kacheln.
- Belegt ist bisher nur +3 Kacheln je Eintrag. Der Plan prüft im Spiel eine volle Ladung
  (alle 172 freien Stellen von RATMAZE1). Hakt es dort, kommt eine Obergrenze dazu.
  *(Entscheidung beim Schreiben.)*
- Beide MUNG-Einträge bekommen dieselben neuen Kacheln.

### Polygone

- Vorlage: ein **deckendes** texturiertes Originalpolygon der Strecke, Art 12 (Viereck) vor
  Art 8 (Dreieck), GPU-Code ohne Halbtransparenz-Bit. Art 28/24 und halbtransparente Polygone
  nicht. *(Entscheidung beim Schreiben: halbtransparente Vorlagen würden Schwarz durchscheinen
  lassen.)* tpage = Vorlage mit Seite (Bits 0–4) auf die Bildseite und Modus (Bits 7–8) auf
  4 Bit. CLUT auf die Palette. Farbe 128, 128, 128.
- Hat die Strecke keine solche Vorlage: Fehler „keine deckende texturierte Vorlage“.

### pack

- Die Prüfung „VRAM-Teil nicht größer als das Original“ wird zu: zusätzliche Kacheln nur an
  freien Stellen (s. o.), sonst Fehler.

### Blender

- Material `mm_bild_<name>` mit Bild. Export schreibt das Bild als PNG nach
  `textures/eigene/<name>.png` (auch wenn es aus JPG kommt) und den Eintrag in `images`.
  UV 0..1 = ganzes Bild (Randwerte wie Teil 9 geklemmt).
- Import legt die Materialien mit dem Bild wieder an.
- Hindernisse: das Wandstil-Menü bietet zusätzlich `bild:<name>` für jedes Bild der Strecke
  (aus `images` und den `mm_bild_`-Materialien der Szene). Ein `mm_bild_`-Material auf einem
  Hindernis-Mesh setzt den Stil nicht. *(Entscheidung beim Schreiben: Hindernisse bekommen
  ihren Stil schon heute über `mm_style` und das Menü.)*
- Die Verkleinerungsregel steht in Blender (`convert.py`) und im Build gleich; ein Test prüft
  beide auf denselben Größen.

## Fehler (der Build bricht ab)

Bild fehlt oder ist kein lesbares PNG; Name ungültig; Stil `bild:` ohne Eintrag; UV außerhalb
des Bildes; nicht genug freie Kacheln; keine texturierte Vorlage. Meldungen auf Deutsch.

## Offen für den Bauenden

Interne Aufteilung (eigenes Modul `images.py` naheliegend), genaue Median-Cut-Umsetzung,
Testbilder. Im Spiel prüfen: RATMAZE1 Einzelrennen, Zweikampf 2 und 8 Peers.
