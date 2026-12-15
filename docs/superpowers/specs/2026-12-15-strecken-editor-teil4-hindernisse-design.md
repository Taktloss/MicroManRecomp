# Strecken-Editor Teil 4: neue Wände und Hindernisse

Stand: Entwurf 2026-12-15. Baut auf Teil 2 (Streckenordner, Blender-Add-on) und Teil 3a/3b
(größere `.GT`, 2 MB / 8 MB) auf.

## Wozu

Der Nutzer will eigene Strecken bauen. Dafür braucht er zuerst Dinge, die blocken: Wände und
feste Hindernisse (Kisten, Blöcke, Säulen). Heute lassen sich nur vorhandene Wände verschieben.
Dies ist Teil 1 von drei (danach: sichtbare Geometrie/Texturen; dann eigener Streckenverlauf
mit Boden, Ideallinie, Startplätzen, Fortschrittsraster).

## Ziele

- In Blender eine Fläche als Grundriss zeichnen und als Wand/Hindernis markieren; `build` macht
  daraus Kollision, die die Spielfiguren aufhält (Einzelspiel, Vs, Netplay).
- Beliebige Grundrisse in der Bodenebene: konkav, viele Ecken, mehrere Teile.
- Höhe: Unterkante = Boden der Sektion, Oberkante frei wählbar (für den Vorfilter in z).
- Verständliche Fehler, wenn etwas nicht geht (außerhalb des Rasters, keine Sektion, Datei zu groß).
- Deterministisch: gleicher Ordner → bytegleiche `.GT`.

## Nicht-Ziele

- Bewegliche oder auslösende Hindernisse (Objekttypen 4/5 sind unverstanden).
- Große Originalwände (BSP-Bäume) frei umformen; kein BSP-Neubau.
- Sichtbare Wandflächen erzeugen, neue Texturen oder Paletten (Teil „sichtbare Geometrie“).
  Für die Sicht modelliert der Nutzer vorhandene Polygone um, so weit Teil 2 das erlaubt.
- KI um neue Wände lenken: Die KI prüft keine Wände (belegt) und fährt hindurch. Hinweis in
  der Anleitung; Abhilfe ist die Ideallinie (Teil 2) bzw. Teil „Streckenverlauf“.

## Anti-Ziele

- Eine neue Wand, die nur in Blender erscheint, im Spiel aber nicht blockt, ohne dass der Build
  das meldet.
- Originalstrecken, die sich durch Export/Build ohne neue Wände ändern (bleiben bytegleich 41/41).

## Was wir wissen (NOTES.md, „Wandkollision: Code“, „Wände und Boden im Editor-Kern“)

- Eine Wand = Quader-Objekt (Typ 1, 100 Bytes: Rechteck min/max x,y,z, Kantenbaum hinter
  `+0x40`) + Grundriss-Polygon im Polygonbereich der Sektion. Die Prüfung ist 2D auf den Kanten
  des Polygons; das Rechteck (Rand 245 in x/y, z von min−1960 bis max+245) schaltet sie nur frei.
- Für konvexe Vierecke gibt es eine belegte Vorlage: 4 Knoten, Flags `0x48, 0x49, 0x4A, 0xDF`,
  a = nächster Knoten, b = −1, im letzten Knoten a = Polygonindex. Schräge Kanten und Gleiten
  sind im Spiel belegt.
- Polygonindex × 4 = Offset ab der ersten belegten Rasterzelle der Sektion.
- Jede Rasterzelle hält höchstens eine Polygonliste; die Zelle folgt aus dem Mittelpunkt.
- Teil 2 verbietet bisher, Polygone/Listen hinzuzufügen; Teil 3a/3b erlauben größere Dateien.

## Ansatz (gewählt im Gespräch)

Jeder Grundriss wird in konvexe Drei- und Vierecke zerlegt. Jedes Stück wird ein eigenes
Quader-Objekt mit Vorlagenbaum und eigenem Grundriss-Polygon. Kein BSP nötig.

Verworfen: einen BSP-Baum je Grundriss erzeugen (nötig nur für große Originalwände, mehr
Risiko, kein Nutzen für neue Wände); unendliche Ebenen (Typ 2) als Wände (nicht begrenzbar).

Unbekannt und vorab per Spike zu klären (Ergebnis bestimmt die Umsetzung):
1. **Grundriss-Polygon einfügen:** an eine vorhandene Liste anhängen oder neue Liste in leerer
   Zelle; Listenformat (Kopf, Ende), welche Offsets sich verschieben (Sektionsgröße, `+0xAC`
   Objekttabelle, `+0xB8` zweites Raster, Zeiger anderer Chunks in Chunk 0?).
2. **Sichtbarkeit:** Wird das Grundriss-Polygon gezeichnet? Wenn ja, muss es unsichtbar
   werden (Entscheidung des Nutzers, 2026-12-15): Weg finden (Flag, Textur, Lage) und im Spiel
   belegen. Gibt es keinen sauberen Weg, kommt die Frage mit Befund zurück zum Nutzer.
3. **Dreiecks-Vorlage:** 3-Knoten-Kette analog (Kanten 0–2) – im Spiel belegen; sonst nur
   Vierecke (Dreieck als entartetes Viereck).
4. **Objektzahl:** Grenze für `+0x9E` je Sektion und Laufzeitkosten vieler Quader.
5. **Speicher:** zusätzlicher Heap durch mehr Objekte/Polygone; über `pack`-Grenze (2 MB/8 MB)
   abgedeckt, wenn nur der Datenblock wächst – zu bestätigen.

## Entwurf

- **Blender:** neues Objekt-Attribut, z. B. `mm_block = 1` auf einem Mesh mit Flächen in der
  Bodenebene; Custom Property `mm_height` (Oberkante über Boden, Standard wie Originalwände).
  Das Add-on exportiert es in `track.json` unter `blocks: [{section?, polygon: [[x,y]…], z, height}]`.
  Sektion wird aus der Lage bestimmt, wenn nicht angegeben.
- **mmtrack:** neues Modul für die Zerlegung (konvex, Drehrichtung wie Originale) und das
  Erzeugen der Objekte/Bäume/Polygone; `trackdir.build` ruft es nach den bisherigen Prüfungen.
- **Prüfungen:** Grundriss außerhalb jeder Sektion bzw. des Rasters; Koordinaten außerhalb
  −32768..32767; Selbstschnitt; zu viele Objekte; Datei über der 8-MB-Grenze (`pack`).
- **Belege:** Spielfigur stoppt an neuer Wand (gerade und schräg, konkaves Hindernis); 2 Peers
  Netplay ohne Desync; bytegleiche Builds; Originale weiterhin 41/41 bytegleich.
- **Anleitung:** Abschnitt „Wände und Hindernisse hinzufügen“, Hinweis KI.

## Festlegungen nach Bauenden-Prüfung (meine Entscheidungen, vom Nutzer prüfbar)

- **Quelle ist der Streckenordner:** `blocks` in `track.json` ist die einzige Quelle. `export`
  einer schon umgebauten `.GT` zeigt die erzeugten Quader wie Originalwände (`mm_wall`), nicht
  als `blocks`; ein zweiter Build aus demselben Ordner erzeugt keine Doppelungen. Hinweis in
  der Anleitung: vom Ordner aus weiterarbeiten, nicht von der gebauten Datei.
- **Eine Sektion je Hindernis:** Ein Grundriss muss ganz in einer Sektion mit genau einer
  Bodenebene liegen; sonst Fehler mit Sektionsnummer. Zerteilen an Sektionsgrenzen kommt mit
  Teil „Streckenverlauf“.
- **Polygone einfügen allgemein bauen:** Die Einfüge-Logik (Liste erweitern bzw. neue Liste,
  Offsets nachziehen) wird als allgemeine Funktion gebaut, in Teil 4 aber nur für
  Hindernis-Grundrisse freigegeben. Teil „sichtbare Geometrie“ baut darauf auf.
- **Raster:** Der Build hält die Mittelpunkt-Regel ein (Zelltabelle bleibt aus `spatial`
  ableitbar). Geht das Einfügen dort nicht (Zelle belegt durch eine andere Liste), meldet der
  Build Ort und Grund. Ergibt der Spike, dass das zu oft passiert, kommt die Frage mit
  Messwerten zurück zum Nutzer.

## Werkzeug

Blender wird über den MCP-Server „MCP for Blender“ angesteuert (GitHub ahujasid/blender-mcp,
Entscheidung des Nutzers 2026-12-15). Bis er eingerichtet ist, per `blender -b --python`.

## Dem Bauenden überlassen

Zerlegungsalgorithmus, Modul- und Testaufbau, genaue Meldungstexte, Reihenfolge der Belege.
