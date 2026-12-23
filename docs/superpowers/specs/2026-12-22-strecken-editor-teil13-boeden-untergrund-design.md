# Strecken-Editor Teil 13: befahrbare Böden und Untergrund – Entwurf

Stand 2026-12-22. Grundlage: `.superpowers/research/teil13-boeden.md`, `teil13-oberflaechen.md`,
`teil13-versuche.md` (git-ignoriert; die Belege daraus kommen mit diesem Teil in NOTES.md).

## Absicht

Bisher kann man eigene Strecken nur flach umbauen: Hindernisse sind Wände, Deko ist nur sichtbar.
Teil 13 macht eigene **Plateaus und Rampen befahrbar** (13a) und lässt für diese Flächen einen
**Untergrund** wählen: Schanze, tödlich und ein Material der Strecke (13b). Damit werden
Höhenunterschiede, Sprünge und Fallen möglich.

## Ziele

- Ein Mesh in Blender als „befahrbar“ markieren. Jede nach oben zeigende Fläche wird ein Boden, auf
  dem die Figuren fahren; sichtbar wie Deko oder unsichtbar.
- Rampen ergeben sich aus schrägen Flächen; ein Plateau ist eine waagrechte Fläche.
- Je befahrbarem Objekt: Spezial (normal, Schanze, tödlich) und Material (Eintrag der
  Materialtabelle der Strecke).
- Der Build hebt die Sektionsgrenze selbst an, wenn ein Boden sehr hoch liegt.
- Netplay: alles steht in der `.GT`; der vorhandene Paketabgleich erzwingt gleiche Daten.

## Nicht-Ziele (später)

- Fahrlinie, Startprüfung und Hindernis-Prüfung kennen die neuen Böden nicht: Computerfahrer
  fahren sie nicht gezielt an, Hindernisse können nicht auf ihnen stehen, der Start kann nicht auf
  ihnen liegen.
- Sprungfedern (A 33–35: wirken beim Fahren nicht, Auslöser offen), andere tödliche Codes, neue
  Materialien, Untergrund für die flachen Typ-3-Ebenen (Raster) und für Originalflächen.

## Anti-Ziele

- Strecken ohne `befahrbar` bauen nicht bytegleich → Fehlschlag.
- Ein Boden, durch den die Figur fällt oder auf dem sie endlos hüpft (Sektionsgrenze, belegt in
  E4n) → muss der Build verhindern oder melden.
- Verschiedene Bytes auf verschiedenen Rechnern (Netplay) → Fehlschlag.

## Belege, auf denen der Entwurf steht

- Original-Deckel (Typ 1, nur `+0x3C`-Baum, `+0x40` = 0, Kopf wie `objects.BOX_HEAD`) als neues
  Objekt: befahrbar, auch mit unsichtbarer Trägerliste (E1a). Rechteck z-min = höchste Stelle,
  z-max = Boden.
- Stufen bis 75 werden erklommen, ab 90 wirkt die Kante als Wand, ohne `+0x40`-Baum (E1b/E1c).
- Rampe aus 2 Dreiecken (BARBEQUE-Vorlage, 16,7°) wird linear befahren (E2).
- Höhe über Ecke-z (`+0x60` …) − 1960 der Sektion: Figur fällt durch und hüpft endlos; obere Ecken
  anheben behebt es (E4n/E4y).
- Keine globale 34er-Grenze (E6) – NOTES Teil 4 korrigieren.
- Oberflächenfeld u16 `+0x1E` bei Dreiecken **und** Vierecken: `0xC000 | B<<6 | A`. A = 45 Schanze
  (`+0x35C` = −v/2, belegt), A = 1 tödlich (Ausscheiden + Neustart, belegt), B = Index in Chunk 14
  (16 Bytes je Eintrag; Byte 7 = Höchsttempo-Faktor belegt). Das Spiel prüft B nicht.
- Netplay 2 Peers mit Rampe, Plateau, Schanze, tödlich, Schlamm: desync 0.

## Ansätze

1. **Je Fläche ein Objekt (gewählt).** Jede befahrbare Fläche (Dreieck oder konvexes Viereck) wird ein
   eigenes Typ-1-Objekt mit Kantenkette über ihre Ecken am `+0x3C`, verallgemeinert aus der
   Original-Deckelkette. Einfach, je Fläche unabhängig prüfbar, ~150–300 Bytes je Fläche.
2. Ein Objekt je Mesh mit echtem 2D-BSP über alle Flächen (wie die BARBEQUE-Rampe). Weniger Objekte,
   aber ein BSP-Bauer mit Teilungsebenen ist deutlich aufwendiger und fehleranfälliger.
3. Typ-3-Ebenen (gekippte Rechtecke). Nur Rechtecke, und `floors`/Linie hängen schon daran; Rampen
   mit Matrix sind nicht im Spiel getestet (E3 offen). Verworfen.

## Entwurf

### track.json

```json
"befahrbar": [
  {"name": "rampe1", "visible": true, "spezial": "schanze", "material": 2,
   "faces": [{"v": [[x, y, z], ...], "style": "...", "uv": [...]}]}
]
```

- `faces` wie bei `decor` (3 oder 4 Ecken, `style`/`uv` wie Deko, inklusive `bild:` und
  Block-Paletten). `visible` (Standard true): zusätzlich als Deko zeichnen.
- `spezial`: `"normal"` (Standard) → A 0, `"schanze"` → A 45, `"toedlich"` → A 1. Weitere Stufen
  (46/47) nur, wenn ein Spieltest sie belegt (Plan).
- `material`: ganze Zahl 0 … Anzahl Einträge in Chunk 14 − 1; Standard 0. Bits 14–15 bleiben 0xC000.
- Fehlt `befahrbar`, bleibt jede Strecke bytegleich.

### Bau (tools/mmtrack, neues Modul)

Je Fläche:
1. Prüfen: 3 oder 4 Ecken, ganze Zahlen im s16-Bereich, eben und konvex (Vierecke sonst wie Deko in
   2 Dreiecke teilen), Fläche > 0, zeigt nach oben (in Spielrichtung: kleineres z = höher), Neigung
   höchstens 60° (Grenze als Konstante; steilere Flächen sind Wände). Kanten ≤ 1024 wie Deko, wenn
   sichtbar.
2. Sektion: Der Nutzer gibt normalerweise keine an; der Build wählt sie je Fläche (`drive._place`).
   - Infrage kommen Sektionen mit Polygonlisten, in deren Prüfbereich die ganze Fläche liegt, in denen die
     Figur überall auf der Fläche Bodenkontakt behält (zweites Raster `+0xB0`: das eigene deckt die Mitte,
     jede andere Stelle das eigene oder ein höchstens 57 tieferes einer anderen Sektion) und deren Raster
     unter der Fläche nicht tödlich ist. Bei `toedlich` zählen Raster und Knoten nicht.
   - Vorrang, das Wichtigste zuerst: keine Wertung als Abkürzung; dieselben Knoten der Ideallinie wie der
     echte Boden darunter, sonst benachbarte; keine andere Wirkung des Rasters (Wasser, Feder …); das nächste
     Raster unter der Flächenmitte.
   - Keine Sektion → Fehler. Bleibt nur eine, die als Abkürzung zählen kann → Hinweis. `section` von Hand wird
     genauso geprüft und nie ersetzt. Die Ecken-Anhebung (5.) gilt für die gewählte Sektion.

   *(Geändert am 2026-12-23 nach den Spieltests. Zuerst stand hier „wie bei Deko, `decor.section_of`“,
   danach zeitweise „Sektion der nächsten Typ-3-Ebene“. Beides wählte Sektionen, in denen die Figur keinen
   Bodenkontakt hatte (SCAFFOLD, GREENHOU), auf unsichtbar tödlichem Raster ausschied (WEBWARS, JAP) oder über
   falsche Knoten als Abkürzung gewertet wurde (WEBWARS, FROZENPO). Belege: NOTES.md, „Strecken-Editor
   Teil 13: Belege“.)*
3. Trägerpolygon (unsichtbar, `insert.add_polys`) mit Ecken in Original-Reihenfolge der Vorlage und
   Oberflächenfeld `0xC000 | B<<6 | A` an `+0x1E`.
4. Objekt Typ 1, Kopf `BOX_HEAD`, Rechteck (min x/y/z … max x/y/z) über die Fläche, z-max mindestens
   bis zum Boden darunter (Typ-3-Ebene, wenn vorhanden, sonst die tiefste der unteren Sektionsecken), mindestens
   1 unter der höchsten Stelle *(geändert am 2026-12-23, vorher „sonst unterste Ecke + 1“)*, Baum am `+0x3C`
   (`+0x40` = 0): Kantenkette wie die Original-Deckel (Knoten a = −1, b = nächster; Flags wie die
   Vorlage). Dreieckskette: im Spiel zu belegen (Plan), sonst Dreiecke über die BARBEQUE-Vorlage.
5. Sektionsecken: liegt die höchste Stelle über Ecke-z − 1960 + 200 Reserve, die oberen Ecken der
   Sektion so weit anheben (belegt E4y).
6. Sichtbar: dieselbe Fläche über den Deko-Weg zeichnen (`decor`-Code wiederverwenden, beide Seiten).

Meldungen (Deutsch, Stil wie Hindernisse), u. a.: „zeigt nicht nach oben“, „zu steil (über 60°)“,
„liegt außerhalb der Strecke“, „keine Sektion trägt die ganze Fläche“, „ragt über Sektion N hinaus“, „Der
Untergrund der Strecke ist hier tödlich“ *(geändert am 2026-12-23 mit der Sektionswahl, vorher „liegt in keiner
Sektion“ / „über mehreren Sektionen“; alle Meldungen: `docs/strecken-editor.md`)*, „material N gibt es nicht
(Strecke hat M)“, „spezial muss normal, schanze oder toedlich sein“. Hinweis (kein Fehler) auf stdout, wenn eine
Außenkante einer befahrbaren Fläche mehr als 75 über der Typ-3-Ebene darunter liegt und keine
andere befahrbare Fläche anschließt: „Kante … hoch: wirkt als Wand“.

### Weitere Entscheidungen des Entwurfs

- **Hindernis-Prüfung „Wand-Vorfilter übereinander (Grenze 16)“ bleibt unverändert**; neue Boden-Objekte
  zählen nicht mit. Lockern wäre eine Verhaltensänderung für bestehende Strecken und gehört in einen
  eigenen Schritt; nur NOTES wird korrigiert.
- **Tödliche Flächen auf Start- oder Rücksetzpunkten** werden nicht geprüft (Chunk 11 über den Anker
  hinaus ist nicht gedeutet); die Doku warnt davor.

### Entscheidungen des Nutzers (2026-12-22)

- **Keine Brücken/Überhänge in Teil 13.** Jeder Boden reicht als Klotz bis zum Grund (z-max = Boden
  darunter). Der Build lehnt eine befahrbare Fläche ab, die sich in der Draufsicht mit einer anderen
  befahrbaren Fläche überdeckt (Berühren an Kanten erlaubt): „überdeckt Fläche … (Brücken gehen noch
  nicht)“. Auf Strecken ohne Typ-3-Boden ist der Grund die tiefste Stelle der Sektion (Unterkante
  `+0x98` …) – im Spieltest zu belegen.
- **Nähte früh testen.** Erster Plan-Schritt im Spiel: Rampe und Plateau aus mehreren aneinander-
  grenzenden Flächen-Objekten (flach und schräg). Sind die Übergänge sauber, bleibt Ansatz 1. Sonst
  baut Teil 13 einen Baum je Mesh (Ansatz 2) – dann wird der Plan an dieser Stelle neu geschrieben.

### Korrektur gt.py

`Poly.surface_flags` liest/schreibt bei Vierecken `+0x1E` (Pad von v3) statt `+0x26`. Alles, was
`surface_flags`/`surface_group` nutzt, prüfen; Export/Build vorhandener Strecken bleiben bytegleich
(41/41-Check).

### Blender

- Panel-Knopf „Als befahrbar markieren“ (wie Deko; Name `mm_drive_<name>`), Felder **Spezial**
  (Normal / Schanze / Tödlich) und **Material** (Zahl, Liste der Materialien der Strecke mit Nummer,
  soweit lesbar) und **Sichtbar**. Spezial und Material gelten je Objekt; für unterschiedliche
  Flächen getrennte Objekte. Import liest `befahrbar` zurück.

### Speicher und Grenzen

- Kosten je Fläche (Objekt + Träger + sichtbar) gegen `limits.max_data_growth`; `pack` meldet wie
  bisher, 8-MB-Hinweis inklusive. Objektgrenze 1000 je Sektion gilt.

### Doku und NOTES

- Neuer Abschnitt „Befahrbare Böden und Untergrund (Teil 13)“ in `docs/strecken-editor.md` mit
  Regeln: Stufen ≤ 75, Rampen unten bündig, Computerfahrer ignorieren die Böden.
- NOTES: Belege aus den Versuchen, Korrektur 34er-Grenze und „Vierecke immer 0“.

## Was dem Bauer bleibt

Modulname und Aufteilung, genaue Flags der Kantenkette (aus der Vorlage abgeleitet und getestet),
Reihenfolge der Ecken im Träger, Wiederverwendung des Deko-Codes, Blender-UI-Details.

## Spieltest (Plan, letzter Schritt)

RATMAZE1: Plateau 60 + Rampe aus Blender-Mesh (Dreiecke), Schanze, tödliche Fläche, Material;
sichtbar und unsichtbar; Plateau 3000 hoch (Ecken-Anhebung); Zweikampf 2 Peers desync 0; eine Strecke
ohne Typ-3-Boden (z. B. BARBEQUE) mit einer Rampe.
