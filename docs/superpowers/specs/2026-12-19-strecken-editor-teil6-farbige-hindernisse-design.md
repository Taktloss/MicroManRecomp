# Strecken-Editor Teil 6: farbige, undurchsichtige Hindernisse – Entwurf

Stand 2026-12-19, vom Nutzer freigegeben („ja passt“) nach Spike.

## Absicht

Sichtbare Hindernisse (Teil 5) übernehmen das Aussehen einer Originalwand der Strecke. Auf
Mice N Easy (RATMAZE1) gibt es nur Glasscheiben, ein Klotz ist dort durchsichtig und kaum zu
sehen. Der Nutzer will massive Klötze in einer frei gewählten Farbe, auf jeder Strecke.

## Ziele

- Neuer Wandstil `farbe:RRGGBB` (Hex, Groß-/Kleinschreibung egal) in `track.json` `blocks[].style`.
- Deckend, einfarbig: Deckel in voller Farbe, Seiten je nach Richtung dunkler (feste
  Lichtrichtung), damit der Klotz räumlich wirkt.
- Strecken ohne Originalwand-Stil: sichtbare Klötze ohne `style` werden grau
  (`farbe:a0a0a0`) statt einer Fehlermeldung.
- Blender: „Farbe“ im Stil-Menü mit Farbwähler, Vorschau in der Farbe.
- Build bleibt deterministisch (ganzzahlige Schattierung), Netplay wie bisher.

## Nicht-Ziele

- Texturen von Boden oder Objekten als Wandstil (geprüft: auf RATMAZE1 nur Krümelboden und
  1-Pixel-Farbverläufe, wenig nützlich).
- Farbverläufe oder eigene Lichtberechnung über die feste Schattierung hinaus.
- Änderungen an `psxrecomp/` oder `recomp-ui/`.

## Befund aus dem Spike (2026-12-19)

- Vorlage: ein Original-Polygon der Art 20 (Gouraud-Viereck, 52 Bytes) mit GPU-Code `0x38`
  (deckend; `0x3A` = halbtransparent). Datensatz: 4 × (x, y, z, u16) + Normale (8) +
  3 Farbwörter (r, g, b, Code beim ersten). **Die vierte Eckfarbe** steht in den u16-Feldern
  der ersten beiden Ecken: v0 = (r, g), v1 = (b, 0). Belegt an vier Originalflächen auf RATMAZE1
  (z. B. Farben d5e7ff/d9ecff/d3e7ff, v0/v1 = d9ec/ff00). Die u16 von v2/v3 (z. B. 9403/80c0)
  bleiben aus der Vorlage.
- Ein farbiger Klotz (Art 20, Kacheln 1024 × 1024) ist im Einzelrennen auf RATMAZE1 deckend
  und schattiert sichtbar, ohne Darstellungsfehler (Screenshot im Spike).
- Vorlagen auf der Disc: 38 von 41 Strecken haben ein deckendes Art-20-Polygon, 29 davon als
  senkrechte Wand.

## Ansätze

1. **Art-20-Kopie mit eigener Farbe (gewählt).** Jede Strecke mit deckendem Art-20-Polygon,
   freie Farbe, bewährter Einhängeweg aus Teil 5. Kostet: 3 Strecken ohne Vorlage.
2. Boden-/Objekttexturen als Wandstil: abhängig von der Strecke, auf RATMAZE1 unbrauchbar.
3. Eigener Datensatz ohne Vorlage: unbekannte u16-Felder (v2/v3) müssten geraten werden.

## Entscheidungen

- **Vorlage je Strecke:** das erste deckende, senkrechte Art-20-Polygon in Tabellenreihenfolge,
  sonst das erste deckende Art-20-Polygon überhaupt. Keines: Fehlermeldung beim Build
  („Die Strecke hat keine Vorlage für farbige Wände; anderen Stil wählen oder visible: false“).
- **Kacheln:** 1024 lang × 1024 hoch (keine Textur, weniger Flächen; Höhe ≤ 3000 bleibt).
- **Schattierung (ganzzahlig):** Deckel f = 256. Wand mit Normale (nx, ny, 0):
  `light = (3*nx + 4*ny) // 5` (−4096..4096), `f = 140 + (90 * (light + 4096)) // 8192`
  (140..230). Kanal = `c * f // 256` (0..255). Entspricht dem Spike (0,55..0,9).
- **Standard ohne `style`:** wie Teil 5 (nächste Originalwand). Nur wenn die Strecke gar keinen
  Originalwand-Stil hat, `farbe:a0a0a0`.
- **Blender:** Objekt-Eigenschaft `mm_style = "farbe:rrggbb"`; Knopf/Stil „Farbe“ mit
  Farbwähler (Objekt-Eigenschaft `mm_color`), Material `mm_farbe_rrggbb` in der Vorschau.
- **Meldungen** deutsch, im Stil von Teil 5.

## Prüfungen

- Unit-Tests: Farbe parsen (gültig/ungültig), vierte Farbe in v0/v1, Schattierung
  deterministisch, Vorlagenwahl, Standard grau, Fehlermeldung ohne Vorlage, Build zweimal
  bytegleich, Zellen-Regel wie Teil 5.
- Blender: Konvertierung und Smoke-Test.
- Disc-Durchlauf: je Strecke ein farbiger Klotz auf der ersten Bodenebene; bauen, wieder
  einlesen, kein Absturz.
- Im Spiel: RATMAZE1 Einzelrennen (sichtbar, deckend, Halt wie unsichtbar), Netplay 2 und
  8 Peers desync 0.
