# Strecken-Editor Teil 5: sichtbare Hindernisse (Variante A)

Stand: Entwurf 2026-12-16. Baut auf Teil 4 (unsichtbare Wände und Hindernisse aus `blocks`)
auf.

## Wozu

Der Nutzer will eigene Strecken bauen. Teil 4 liefert Hindernisse, die blocken, aber
unsichtbar sind: Man fährt gegen etwas, das man nicht sieht. Teil 5 macht genau diese
Hindernisse sichtbar. Frei modellierte Geometrie (Variante B) folgt als eigener Teil und nutzt
dieselbe Technik.

## Ziele

- Jedes Hindernis aus `blocks` bekommt automatisch sichtbare Flächen: je Grundrisskante eine
  senkrechte Wand vom Boden bis zur Oberkante, dazu ein Deckel.
- Textur: aus den vorhandenen Texturen der Strecke. In Blender wählbar je Hindernis
  (Liste der Streckentexturen); ohne Wahl nimmt der Build die Textur der nächsten
  Originalwand.
- Helligkeit: von den Originalwänden der Umgebung übernommen, sodass das Hindernis nicht als
  Fremdkörper auffällt.
- Bild und Kollision passen immer zusammen, weil beide aus demselben Grundriss kommen.
- Deterministisch: gleicher Ordner → bytegleiche `.GT`; Originale bleiben 41/41 bytegleich.
- Einzelspiel, Vs und Netplay; Bildzeit unverändert.

## Nicht-Ziele

- Frei modellierte sichtbare Geometrie (Variante B, eigener Teil).
- Neue Texturbilder, neue Paletten, freier VRAM-Platz.
- Rampen, schräge Deckel, Löcher; Hindernisse über Sektionsgrenzen (wie Teil 4).
- Unsichtbare Hindernisse abschaffen: Wer will, kann ein Hindernis weiter unsichtbar lassen.

## Anti-Ziele

- Sichtbare Wand und Kollision weichen voneinander ab.
- Flackern, Löcher oder Durchscheinen, die im Original nicht vorkommen (Zeichenreihenfolge).
- Abstürze oder fehlende Originalpolygone, weil ein Zeichenpuffer des Spiels überläuft.
- Originalstrecken ändern sich ohne `blocks`.

## Was wir wissen (NOTES.md)

- Alles Sichtbare der Strecke (außer dem Boden, der ist eine Ebene, Objekt Typ 3) sind
  Polygonlisten in Chunk 0. Das Spiel findet sie über ein Raster je Sektion (Zellen zu 2048
  Einheiten, eine Liste je Zelle, Zelle = Mittelpunkt aller Ecken der Liste).
- Eine Liste ist eine Kette von Gruppen `{u16 kind, u16 count, Records}`, Ende `FFFF FFFF`.
- Die Trägerliste aus Teil 4 hängt in keiner Zelle und ist im Spiel unsichtbar.
- Polygonindizes (Wandbäume) zählen ab der ersten belegten Zelle; Einfügen verschiebt sie.
  `insert.add_polys` zieht Sektionsgröße, Offsets, Zellen und Baumindizes schon nach.
- Texturen: `vram`-Modul kennt Texturseiten, Paletten und UV-Rechtecke der Strecke.
- Farbe je Ecke gibt es bei den Arten 16/20/24/28 (Gouraud); andere Arten eine Farbe.

## Ansatz (gewählt im Gespräch, 2026-12-16)

Variante A: Der Build erzeugt die sichtbaren Flächen automatisch aus dem Grundriss.

Verworfen für diesen Teil: B (freie Meshes, später als eigener Teil) und A+B zusammen (doppelte
Arbeit an Blender-Oberfläche und Prüfungen, bevor die Technik belegt ist).

## Unbekannt, per Spike zu klären (erster Plan-Schritt)

1. **Einhängen:** Werden Polygone gezeichnet, die (a) an die Liste einer belegten Zelle
   angehängt werden, (b) als neue Liste in einer leeren Zelle stehen? Was gilt, wenn der
   Mittelpunkt der Liste durch das Anhängen in eine andere Zelle wandert?
2. **Art und Vorlage:** Welche Polygonart haben die Originalwände (texturiert, Gouraud)?
   Record-Vorlage, Flags, Normale.
3. **Sichtbarkeit am Rand:** Zeichnet das Spiel eine Zelle nur, wenn sie im Blick ist? Ein
   Hindernis, das über mehrere Zellen reicht, darf nicht am Zellrand verschwinden.
4. **Zeichenreihenfolge und Tiefe:** Hohe Wände, Figuren davor und dahinter: kein Flackern.
5. **Grenzen:** Größe der Zeichenpuffer (Primitive je Bild), Polygone je Liste, Heap;
   Bildzeit mit vielen Hindernissen.
6. **Helligkeit:** Woher kommt die Farbe der Originalwände (fest in den Ecken, Licht zur
   Laufzeit)? Wie übernimmt man sie für neue Flächen?

Ergibt der Spike, dass ein Punkt nicht sauber geht, kommt die Frage mit Befund zum Nutzer.

## Entwurf

- **`track.json`:** `blocks[i]` bekommt optional `texture` (Name wie in `textures`, z. B.
  `0008_21a0`) und `visible` (Standard `true`; `false` = unsichtbar wie Teil 4).
- **Blender:** Am Hindernis-Objekt eine Auswahl der Streckentexturen (Eigenschaft
  `mm_texture`) und ein Schalter „sichtbar“. Import zeigt die Hindernisse als Klötze mit der
  gewählten Textur in der Höhe `height`, damit man sie in Blender so sieht wie im Spiel.
- **mmtrack:** neues Modul (z. B. `visual.py`): aus Grundriss, Höhe, Boden und Textur die
  Wand- und Deckelflächen (Art und Vorlage aus dem Spike), UVs über die Textur gekachelt nach
  Wandlänge und Höhe, Farben aus der Umgebung. Einhängen in die Zelle(n) nach dem Spike-Befund.
  `blocks.apply` ruft es für sichtbare Hindernisse.
- **Prüfungen:** Textur unbekannt; Textur nicht kachelbar (Rechteck); Zelle nicht
  einhängbar (Grund und Ort); Grenzen aus dem Spike (Primitive, Polygone je Liste).
- **Belege:** Hindernis von vorn, von der Seite und von oben im Spiel (Bilder), Figur davor und
  dahinter; Kollision und Bild decken sich; Bildzeit; 2 und 8 Peers Netplay ohne Desync;
  bytegleiche Builds; Originale 41/41.
- **Anleitung:** Abschnitt „Hindernisse sichtbar machen“.

## Für den Bauenden offen

- Aufteilung der Wandflächen (eine Fläche je Kante oder Kacheln je Texturbreite), Wahl Drei-
  oder Vierecke für den Deckel (Zerlegung aus Teil 4 wiederverwenden).
- Wie die nächste Originalwand für die Standardtextur gefunden wird.
- Ob die Blender-Vorschau echte Texturen zeigt oder nur eine Farbe (Textur ist besser).

## Festlegungen nach Bauenden-Prüfung (meine Entscheidungen, vom Nutzer prüfbar)

- **Standard sichtbar:** `visible` fehlt → sichtbar. Ordner aus Teil 4 bauen danach sichtbare
  Hindernisse (gewollt: man soll sehen, wogegen man fährt). Wer unsichtbar will, setzt
  `visible: false`. Hinweis in der Anleitung.
- **Texturen und Kacheln:** Angeboten werden nur Texturen, die Originalwände der Strecke
  benutzen (keine halbtransparenten). UVs laufen auf PS1 nicht über den Rand: Die Wand wird in
  ein Viereck je Kachel geteilt. Kachelgröße wie die Texeldichte der Originalwände (Spike misst
  sie). Die Polygonzahl geht in die Grenzprüfung ein.
- **Rückfall, wenn Texturen im Spike nicht sauber gehen:** Die Frage geht mit Befund und
  Bildern zum Nutzer (z. B. einfarbige Wände in der Farbe der Umgebung). Bis dahin ist
  `texture`/`mm_texture` Teil des Umfangs.
- **Höhe:** Der Spike testet auch Wände höher als die z-Spanne der Sektion (754). Bis das
  belegt ist, begrenzt der Build sichtbare Hindernisse auf die belegte Höhe, mit Meldung.
- **Einseitig:** Wände zeigen nach außen, der Deckel nach oben (ein Hindernis ist innen
  massiv). Der Spike prüft, ob das Spiel Rückseiten weglässt; die Drehrichtung folgt daraus.
- **Nicht einhängbar** (Sektion ohne Raster, Zelle nicht nutzbar): Der Build bricht mit
  Meldung ab, kein stilles Unsichtbar-Bauen (wie Anti-Ziel Teil 4).

## Änderungen nach dem Spike (Nutzer-OK 2026-12-16)

- **Wandstil statt Textur:** `blocks[i].style` (statt `texture`) nennt den Stil einer
  Originalwand der Strecke: den Texturnamen (wie in `textures`) für texturierte Wände
  (Art 12/28) oder `beleuchtet` für Wände ohne Textur (Art 4, zur Laufzeit beleuchtet, auf
  RATMAZE1 Glas). Der Build kopiert das Vorlagen-Polygon samt Farben; eine Kachel hat die
  Weltgröße der Vorlage. Ohne Angabe: Stil der nächsten Originalwand. Blender: `mm_style`.
- **Höhe:** sichtbar bis 3000 (belegt).
- **Einhängen:** Zelle belegt → an ihre Liste anhängen; leer → neue Liste; liegt die leere
  Zelle in der Tabelle vor der ersten belegten, kommt die neue Liste vor die alte Basisliste.
- **Formatgrenze:** Baumindizes (Blatt ≤ 0x7FFF) begrenzen die Polygondaten je Sektion; der
  Build meldet das mit Sektion statt abzustürzen.
