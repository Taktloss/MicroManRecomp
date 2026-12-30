# Teil 13 – Forschung: Worauf fährt ein Fahrer? (befahrbare Böden und Rampen)

Stand 2026-12-22. Nur gelesen (Disassembly von `GAME.BIN`/EXE über `.superpowers/tools/gdis.py`/`mdis.py`,
generierter C-Code unter `generated/`, Datenauswertung aller 41 `.GT` mit `tools/mmtrack`). Kein Spiel
gestartet, nichts eingecheckt. Jede Aussage ist als **belegt** (mit Beleg) oder **Vermutung** markiert.

Skripte zur Datenauswertung (Wegwerf, Scratchpad): `survey.py` (Objekttypen), `s3c2.py` (Blattpolygone
der Bäume), `tpl.py` (Boden-Vorlage), `ramp.py` (Rampen-Beispiele) unter
`<Testordner>/t13/`.

Generierter C-Code: Zeilen beziehen sich auf die Variante `ov_00084000_BF3D30C8_04A8408B` in
`generated/overlays_static_0003.c`. Es gibt weitere Varianten derselben Funktion (`…31DB1AA8…` in
`overlays_static_0006.c`, `…A7856AA6…` in `overlays_static_0012.c`); welche im Rennen läuft, ist nicht
geprüft (Vermutung: alle gleich bis auf Relokation). Die Adressen stammen aus `game.bin` der Werkzeuge.

---

## Kurzfassung

1. Es gibt **zwei** statische Bodenarten, beide als Objekte in den Sektionen von Chunk 0:
   - **Typ-3-Ebene** (52 Bytes): ein Rechteck mit eigener Matrix. Das ist der Boden von RATMAZE1. Mit
     gedrehter Matrix ist sie eine schiefe Ebene (Original: DIY Sektion 19, ≈ 9°). **belegt** (Code + Daten).
   - **Quader-Objekt (Typ 1/6/7) mit Baum hinter `+0x3C`**: ein 2D-BSP über **nach oben zeigende,
     gezeichnete Polygone**; die Höhe wird aus den Ecken des getroffenen Polygons interpoliert. Das sind die
     Böden, Tischplatten und Rampen der meisten Strecken (1806 Bäume, z. B. DIY Sektion 1 Objekt 2:
     Rampe ≈ 29°). **belegt** (Code + Daten). Damit ist die offene Frage „Wofür stehen die `+0x3C`-Bäume?“
     beantwortet: **Oberseiten (Boden/Rampen)**; `+0x40` sind die nach unten zeigenden Grundrisse (Wände).
2. Die Chunk-0-Polygone in Rasterzellen sind nur Bild; befahrbar wird eine Fläche erst über ein Objekt.
   Das zweite Raster (`+0xB0…+0xB8`, „grid2“) steuert Sektionszugehörigkeit, KI-Linie und einen
   Chunk-5-Eintrag, **nicht** die Bodenhöhe. Ideallinie (Chunk 9) ist nicht am Boden beteiligt.
3. Machbarkeit: **gut**. Für Plateaus und Rampen gibt es eine Original-Vorlage (Typ-1-Quader, Kopf wie
   `objects.BOX_HEAD`, 4-Knoten-Kette hinter `+0x3C` über ein Viereck, 71 Stück auf der Disc). Die
   Bau-Mechanik aus Teil 4/5 (`insert.add_polys`/`add_to_cell`, `objects.add_box`) passt fast 1:1; nur
   Baumfeld (`+0x3C` statt `+0x40`), Knotenflags, Blattseite und Polygon-Ausrichtung ändern sich.

---

## 1. Welche Daten bestimmen Bodenhöhe, Kontakt und Kollision

### 1.1 Objekte je Sektion (alle 41 Strecken, Eintrag 0)

| Typ (`+6 & 0x7F`) | Anzahl | Größe | Rolle | Status |
|---|---|---|---|---|
| 1 | 2094 | 100 B + Baum | Quader mit Bäumen `+0x3C`/`+0x40` | Rolle belegt (s. u.) |
| 6 | 23 | variabel | wie 1 | belegt (gleicher Code-Zweig `0x8008A1FC`) |
| 7 | 247 | variabel | wie 1, Sonderfälle (s. u.) | belegt (Zweig), Sinn Vermutung |
| 3 | 163 | 52 B | Rechteck-Ebene mit Matrix | belegt |
| 2 | 166 | 16 B | unendliche Ebene (Normale, Abstand) | Code-Zweig belegt, Sinn offen |
| 4 | 93 | 16 B | ? (setzt Oberflächenbytes) | offen |
| 5 | 41 | 48 B | orientierter Quader mit Matrix | Vermutung |

Bäume (Objekte mit Baum): `(1, nur +0x3C)` 1166, `(1, nur +0x40)` 399, `(1, beide)` 373,
`(7, nur +0x3C)` 191, `(7, beide)` 54, `(6, +0x3C)` 12, `(6, beide)` 10 (**belegt**, `survey.py`/`s3c.py`).
RATMAZE1 hat **keinen** `+0x3C`-Baum (0/35); sein Boden ist nur die Typ-3-Ebene (**belegt**). Das erklärt,
warum dort alle bisherigen Tests nur Typ-3 sahen.

### 1.2 Blattpolygone der Bäume (Datenauswertung, belegt)

- `+0x3C`-Bäume: 67 177 Blatt-Polygonverweise, Normale zeigt **nach oben** (Winkel zur Senkrechten
  0–89°; 22 000 waagrecht, der Rest bis 89° gestreut); nur 5 Ausreißer nach unten. **Alle** liegen in
  gezeichneten Rasterzellen-Listen (also sichtbare Flächen).
- `+0x40`-Bäume: Blattpolygone zeigen **nach unten** (90–180°), z. B. die Wand-Grundrisse (Normale
  `(0, 0, 4096)`), wie in Teil 4 belegt.
- Folge (**Vermutung, gut gestützt**): Ein Objekt ist ein Körper aus Oberseite (`+0x3C`) und Unterseite
  (`+0x40`). Nur `+0x40` = Wand ohne Deckel (unendlich hoch innerhalb des Vorfilters); nur `+0x3C` =
  Klotz mit befahrbarer Oberseite; beide = Klotz mit Ober- und Unterseite (z. B. Brücke/Tisch).

### 1.3 Original-Vorlage „befahrbarer Deckel“ (belegt, `tpl.py`)

72 Objekte mit 4-Knoten-Kette hinter `+0x3C` über **ein** Viereck:
- Typ 1, Kopf `+0x00..+0x43` **identisch** mit `objects.BOX_HEAD` (bis auf Rechteck/Offsets); 16 Stück
  mit einem Bit in `+0x0E` (Wert 1, s. 2.4), einer mit `+0x30`-Byte 9 statt 4.
- `+0x3C` = `0x44` (Baum direkt hinter dem Kopf), `+0x40` = 0 (70 von 72).
- Knoten (`u16 poly, u16 flags, s16 a, s16 b`): flags `0x44`/`0x144`, `0x45`, `0x46`, `0x16F`;
  **a = −1 (freies Blatt), b = nächster Knoten**, letzter Knoten b = Polygonindex. Das ist die gespiegelte
  Wand-Kette (Wand: flags `0x48…0xDF`, a = nächster, b = −1). Grund: der Code negiert z vor dem
  `+0x3C`-Lauf (s. 2.3), dadurch dreht sich die Seitenregel um.
- Polygon: Art 12/28 (texturiert, 63), 4 oder 20; waagrecht, Normale `(0, 0, -4096)`, `surface_flags` 0.
- Rechteck: x/y genau die Polygonausdehnung, z-min = Deckelhöhe, z-max = Deckel + Dicke (meist 326–328,
  auch 1337 = bis zum Boden, z. B. CONSOLE Sektion 1 Objekt 9).

Rampen als BSP (belegt, `ramp.py`): DIY Sektion 1 Objekt 2 (Typ 7, 9 Knoten, 4 Dreiecke Art 8/24, Normale
`(0, 1986, -3582)` ≈ 29°), BARBEQUE Sektion 0 Objekt 6 (Typ 1, 5 Knoten, 2 Dreiecke ≈ 9°, mit `+0x40`).
Ein Viereck wird dort als zwei Dreiecke gebaut; der Wurzelknoten trennt an der Diagonale.

### 1.4 Typ-3-Ebene (52 Bytes; Felder belegt am Code, Sinn teils Vermutung)

| Offset | Inhalt |
|---|---|
| `+0x00` | s16 Ursprung x, y, z |
| `+0x06` | u16 `0x3483` (Boden, Bit 0x80 im Typbyte) bzw. `0x3403` (senkrecht) |
| `+0x08/+0x0A` | s16 Breite, Tiefe (lokal x, y) |
| `+0x0C` | s16 ≈ Verschiebung z (Kopie; Nutzung offen) |
| `+0x10` | Matrix 9×s16 Welt→lokal |
| `+0x22` | `0xCDCD` (Füllung) |
| `+0x24` | Verschiebung 3×s32 |
| `+0x30` | u8 Oberflächenbyte → Fahrer `+0x88` (Werte 0–4) |

Bit 0x80 im Typbyte: 103 Ebenen mit (alle waagrechten Böden), 60 ohne (senkrechte Randebenen). Die Matrix
erlaubt beliebige Lage: DIY Sektion 19 ist eine 524 × 1048 große, um ≈ 9° geneigte Ebene (Zeilen
`(0, 4045, 644)`, `(0, -644, 4045)`) – eine **Rampe aus einer Typ-3-Ebene** (belegt in den Daten).

### 1.5 Was ist **nicht** Boden

- Chunk-0-Polygone in Rasterzellen: nur Bild (belegt, Teil 2: 78 Krümel-Ecken um 400 angehoben, Fahrer
  unverändert; passt dazu, dass RATMAZE1 keine `+0x3C`-Bäume hat).
- grid2 (`+0xB0…+0xB8`): nur Sektionszuordnung, KI-Punkt, Chunk-5-Index (s. 2.5). Kein Höhenwert.
- `track.json` `floors` (`objects.floors`/`set_floors`): kennt nur Typ-3-Ebenen und ändert nur ihr z
  (Ursprung z und Verschiebung z). `blocks.floors_xy` nimmt sogar nur Typ-3 mit Einheitsmatrix. Das
  erklärt „11 Strecken ohne waagrechte Bodenebene“ (Teil 5/6/7) und „29/41 ohne Boden unter dem Start“
  (Teil 8): Dort liegt der Boden in `+0x3C`-Bäumen. **belegt** (Datenlage), Ursache der Meldungen
  **Vermutung** (sehr wahrscheinlich).

### 1.6 Was muss sich für einen neuen befahrbaren Boden/eine Rampe ändern

Weg B (empfohlen, Vorlage vorhanden): **neues Typ-1-Objekt mit `+0x3C`-Baum**
1. Polygon(e) einfügen: unsichtbar als Trägerliste (`insert.add_polys`) oder sichtbar (`add_to_cell`).
   Nach oben zeigend: Normale z < 0, Drehrichtung wie die Originalböden (Ring 0-1-3-2 gegen den
   Uhrzeigersinn in x/y, siehe Teil 6). Viereck muss eben sein: die Höhe kommt nur aus v0, v1, v2
   (s. 2.3). Rampen besser als Dreiecke.
2. Objekt anhängen wie `objects.add_box`, aber Baum an `+0x3C`, `+0x40` = 0, Kette mit
   flags `0x44|k` … letzter `0x10F|…` und a/b vertauscht (Vorlage 1.3). Für nicht-konvexe oder
   mehrteilige Flächen: ein Objekt je konvexem Stück (wie Teil 4) oder ein echter BSP (Teil-3-Thema).
3. Rechteck `+0/+8`: x/y = Polygonausdehnung, z-min = höchster Punkt, z-max = tiefster Punkt + Dicke.
4. Sektionskopf: Sektionsgröße, `+0xAC`, `+0xB8`, `+0x9E` wie Teil 4. Zusätzlich prüfen: Ecken `+0x5C…+0x9B`
   (Sektions-Vorfilter, s. 2.2) und grid2-Abdeckung (s. 2.5), wenn die Fläche über die Sektion hinausragt.

Weg A: **neue Typ-3-Ebene** (52 B, kein Polygon nötig, unsichtbar – Bild über Deko aus Teil 9). Nur
Rechtecke; Neigung über die Matrix. Nachteil: 1024er-Fangbereich unter der Ebene (s. 2.2) macht
überlappende Ebenen (Brücken) heikel.

Bestehende Teile, die mitwachsen müssen: `objects.read` liest Bäume schon für `+0x3C`; `objects.update`/
`insert._splice` verschieben Indizes in beiden Bäumen (belegt im Code von `tools/mmtrack`). `set_floors`,
`blocks.floors_xy`, `blocks._place`, `line._place` und die Startprüfung kennen nur Typ-3-Böden und
müssten `+0x3C`-Böden (Höhe per Interpolation) dazulernen.

---

## 2. Die Spielfunktionen

### 2.1 Aufrufweg (belegt)

- Physik je Fahrer: `0x8008746C` (GAME.BIN, ≈ 19 KB; C: `overlays_static_0003.c:21750`). Aufruf
  indirekt über den Läufer `0x80062C94(fn, *0x80063334, obj, modus)` aus `0x8008BFA4`, `0x8008C6C0`
  (Fahrer, Modus = s16), `0x8008DB54`, `0x8008DC14`.
- **Bodensonde** `0x8008DB6C(punkt, …, sektion)` (C: `overlays_static_0003.c:99174`): baut einen
  Schein-Fahrer auf dem Stack und ruft die Physik mit **Modus −1** (`0x198(sp)` = 1). Aufrufer:
  `0x80096CA4` (Fahrer ohne Sektion), `0x800A3290`/`0x800A32F0` (Punkt aus **Chunk 11**, `0x80065570`,
  20 B je Eintrag → danach Sektion `0x800278AC` und grid2-Byte 4 → Chunk 5), `0x800B0958` (offen).
  Vermutung: Rücksetzen/Start auf den Boden unter einem Chunk-11-Punkt.

### 2.2 Reihenfolge in `0x8008746C` (belegt am Code, Feinheiten Vermutung)

1. Position = Fahrer `+0/+4/+8` / 32; Fahrer `+0x88/+0x89/+0x70/+0x74/+0x8C` zurückgesetzt,
   `+0xA8` = 0x7FFFFFFF (nächster Boden), bester Abstand `0x194(sp)` = 4096 (Sonde: 0x7FFFFFFF).
2. **Bewegliche Objekte** aus der Liste `*0x80064F5C` (`0x80087930…0x80088DD4`): Kugeltest
   (`+0x24→+4`, Mittelpunkt `+0x60…`, Radius `+0x66`+512), dann Kollisionsnetz `+0x74` mit Baum `+0x3C`
   über denselben Baumlauf. Oberflächenbyte aus dem Polygon (`lbu 0xE`) → `+0x88`.
3. **Sektionen** aus `*0x80065050` (Kette). Vorfilter je Sektion mit den Ecken des Sektionskopfs
   (`0x80088E70…0x80088EF8`, C `:40334`): x in [`+0x5C`−490, `+0x94`+490], y in [`+0x5E`−490,
   `+0x96`+490], z in [`+0x60`−1960, `+0x98`+980]. **Folge: Ein Boden, der mehr als ≈ 1960 über der
   Oberkante (`+0x60`) einer Sektion liegt, wird nie geprüft**, solange die Ecken nicht mitwachsen.
4. Polygonbasis `*0x800C10E0` = erste belegte Zelle (`0x80088F10`, C `:40821`; wie in Teil 4).
5. Objekte **rückwärts** (Anzahl−1 … 0), Typ-Weiche ab `0x800891D8` (C `:42838`):
   - **Typ 3** (`0x800891F0…`): Punkt alt (`0x800C10D0`) und neu (`0x800C10E8`) mit Matrix `+0x10` +
     Verschiebung `+0x24` nach lokal; Treffer nur wenn 0 < lokal x < `+8`, 0 < lokal y < `+0xA` und
     lokal z (neu) < 1024 (`0x800892EC`, C `:43518`). Mit Bit 0x80 (`0x8008931C`): Normalmodus –
     lokal z < −7 → nur „Boden darunter“ merken (`+0xA8` Abstand, `+0x9C…` Punkt); sonst auf die Ebene
     schieben, Normale = Matrix·(0,0,…) (`0x80084BC4`) nach `+0x7C…+0x84`, Flags `+0x94 |= 0xA`,
     `+0x6C` = Sektion, `+0x88` = Byte `+0x30` (`0x80089958`, C `:48042`). Ohne Bit 0x80: Wand-artiges
     Herausschieben (`0x800895AC…`), `+0x8C` = Klasse 1/2/3 nach Normalen-Skalarprodukt (±0,9).
     **Folge (Vermutung, aus dem Code):** Wer bis 1024 Einheiten *unter* einer Bodenebene steht, wird
     hochgezogen – übereinanderliegende Typ-3-Böden brauchen > 1024 Abstand.
   - **Typ 2** (`0x8008996C…`): Ebene Normale `+0..+4`, Abstand `+8`.
   - **Typ 5** (`0x80089D3C…`) und **Typ 4** (`0x80089F98…`): setzen `+0x88` = `+0xE`, `+0x89` = `+0xF`.
     Bedeutung offen.
   - **Typ 1/6/7** (`0x8008A1FC`, C `:53981`): Rechteck-Vorfilter x/y ±245, z [min−1960, max+245]
     (wie Teil 4). Bit 0 in `+0xE` (`0x8008A298`): zählt Fahrer `+0x90` ±1 je nach Seite (Vermutung:
     Tor/Zähler, z. B. Runden-/Abkürzungserkennung).
     1. **`+0x3C`-Baum** (`0x8008A34C`, C `:54917`): Strecke alt→neu (Typ 7: nur neu) mit **negiertem
        z** in `0x800C04F8`, Baumlauf `0x80086990`, danach `0x8001AFA4` (Höhen).
     2. Trefferzähler `0x800C1098` wird **je Objekt** auf 0 gesetzt (Delay-Slot `0x8008A358`,
        C `:54933–54943`); Grenze 34 (`sltiu 0x22`) gilt also je Objekt, nicht für alle Quader zusammen.
        Das widerspricht der NOTES-Aussage „höchstens 34 Quader, weitere still übergangen“ (Teil 4,
        dort nur aus dem Code gelesen). Status: **Code belegt, Folgerung Vermutung** (Experiment E6).
     3. **`+0x40`-Baum** (`0x8008A568`, C `:56373`), außer bei Typ 7; Treffer hinter die `+0x3C`-Treffer
        angehängt, `0x8001AFA4` auf den neuen Teil.
     4. Auswertung (`0x8008A674…`): Sonde (Modus −1): Treffer mit kleinstem |Höhe| → z = z + Höhe,
        `+0x70/+0x74` = Polygon. Normal: erster Treffer mit Polygon; Höhe am Startpunkt (`hit+0x18`)
        < −80 (`0x8008A828`, C `:58365`) → Kante zu hoch → Wandbehandlung `0x8008AF3C` (C `:63786`,
        nur wenn kein `+0x40`-Baum oder Typ 7: Abstoßen an der Schnittkante `hit+0x28`).
        Sonst Landen: Höhe am Endpunkt (`hit+0x1C`) < −40 (`0x8008A858`) → `0x80087320(fahrer,
        basis, poly, 0)` (Kontaktpolygon nach `+0x70`, Normale aus den Polygonecken ×32),
        `+0x94 |= 2`, nächster Boden `+0xA8`/`+0x9C…`.
     **Folge (Vermutung):** Stufen bis ≈ 80 Einheiten werden erklommen, höhere Kanten wirken als Wand –
     auch bei Objekten ganz ohne `+0x40`-Baum. Eine Rampe muss am unteren Ende bündig (≤ 80) an den
     Boden anschließen; ihre Seiten sind automatisch Wände, sobald sie > 80 über dem Boden liegen.
6. Danach Rest der Physik (Bewegung, Schwerkraft); nicht ausgewertet.

### 2.3 Baumlauf und Höhenformel (belegt)

- `0x80086990(knoten, strecke)` (C `overlays_static_0003.c:14932`): Strecke p0→p1 (`+0`, `+0xC`,
  Parameter `+0x18/+0x1C`, 0…4096). Je Knoten: Kante holen (`0x8001ADE0`, Tabelle `0x8001ADA0`), beide
  Endpunkte per 2D-Kreuzprodukt klassifizieren (`0x800C04F4/5`); gleiche Seite → Kind a (flag 4 = Blatt)
  bzw. b (flag 8 = Blatt); geteilt → Schnittpunkt (`0x8001AE7C`) und beide Teile rekursiv. Abbruch nach
  1000 Knoten (`slti 0x3E9`).
- Treffer (0x38 B, Array `0x800C0928`): `+0x00` Start, `+0x0C` Ende (je 3×s32), `+0x20/+0x24`
  Parameter, `+0x28` Kantenvektor der letzten Teilung, `+0x34` Blattwert (0xFFFF = frei).
- `0x8001AFA4(treffer, n)` (EXE, C `SLES_019.21_full_00.c:16953`, Speicherung `:17871`/`:18064`):
  für Blätter ≠ 0xFFFF Polygon = `*0x800C10E0 + 4·idx`, Ecken **v0, v1, v2** (je s16 x,y,z, z negiert),
  Ebenen-Interpolation in x/y → `hit+0x18` = z(Start) − Ebene(Start), `hit+0x1C` = z(Ende) − Ebene(Ende).
  Bei freiem Blatt übernimmt der Treffer den Wert des Vorgängers. Die gespeicherte Normale des Polygons
  wird hier **nicht** benutzt; `0x80087320` rechnet die Kontaktnormale aus v0/v1/v2 (Vermutung für die
  Verwendung; Lesen der Ecken belegt). Folge: Neue Polygone brauchen keine exakte Normale für die Physik.

### 2.4 Oberflächen (nur am Rand, für die Schwester-Recherche)

- Fahrer `+0x88`/`+0x89`: Oberflächenbytes. Quellen (belegt): Typ-3 `+0x30` (0–4), Typ 4/5 `+0xE/+0xF`,
  bewegliche Objekte Polygonbyte `+0xE`.
- `0x80093DD0`/`0x80093DDC` lesen am Kontaktpolygon (`+0x70`) `u16 +0x1E`, Bits 0–5 bzw. 6–11
  (belegt). Bei Dreiecken ist `+0x1E` genau das „surface_flags“-Feld (`0xC000 | …`). Bei **Vierecken**
  ist `+0x1E` das Füllwort von **v3** (dort bisher „Bedeutung offen“, Teil 6: z. B. `80c0`); das Feld
  hinter der Normale (`+0x26`) ist bei Vierecken immer 0. **Vermutung:** Das Material eines Vierecks
  steht im v3-Füllwort. Aufruf z. B. `0x8008A8B8`: Wert 3 → Sonderfall.
- Rampen-Dreiecke DIY: `0xC1C0` (Bits 6–11 = 7), BATHROOM: `0xC3C0`, Deckel-Vorlagen: `0`.

### 2.5 grid2 und Sektionszugehörigkeit (belegt am Code)

- `0x800276AC` (EXE, C `SLES_019.21_full_04.c:36316`): grid2-Zelle zu Punkt (Teil 7).
- `0x800278AC` (C `:38273`): sucht über **alle** Sektionen mit `+0xC2` ≠ 0 diejenige, deren grid2-Rechteck
  den Punkt enthält (lokal x,y in Raster, lokal z ≤ 0, höchste gewinnt).
- `0x80094088`: Fahrer `+0x1F0` = Sektion, `+0x2E0` = grid2-Eintrag; liegt der Punkt in keiner Sektion,
  ruft das Spiel `0x800A1150(fahrer, 0, 0)` und setzt `+0x2E0` = 0. Was das bewirkt, ist offen
  (Vermutung: Absturz-/Rücksetzlogik).
- grid2 Byte 2 → KI (`0x8002963C` nur aus `0x8008FAA0`); Byte 4 → Chunk-5-Eintrag (`0x80029428`) →
  `0x80023668` (Bedeutung offen; Kandidaten Kamera oder Klangzone).
- Die Physik selbst liest grid2 nicht. **Folge (Vermutung):** Neue Böden außerhalb jedes
  grid2-Rechtecks sind physikalisch befahrbar, lösen aber die „keine Sektion“-Logik aus.

---

## 3. Randbedingungen

### 3.1 Speicher und Format (belegt bzw. aus Teil 4/5 übernommen)

- Alles liegt im Datenblock von Chunk 0 → zählt gegen `limits.max_data_growth` (2 MB: z. B. RATMAZE1
  278 860, SCALECTR/CROQUET/GREENHOU 0; 8 MB: > 6 MB). Zur Laufzeit kein weiterer Heap (Teil 4 belegt
  für Quader; für Böden **Vermutung**, gleicher Code).
- Kosten je ebenem Viereck als Deckel-Vorlage: Objekt 0x44 + 4×8 = 100 B, Tabelle 4 B, Polygon in
  Trägerliste ≈ 48 B (Teil 4) → ≈ 152 B; sichtbar zusätzlich die gezeichneten Flächen. Typ-3-Ebene:
  52 + 4 B. Rampe aus 2 Dreiecken mit BSP (≈ 5–9 Knoten): ≈ 100–180 B + Polygone.
- Formatgrenzen: Baumindizes < 0xFFFF (×4 ab Polygonbasis), Objekte je Sektion ≤ 1000 (getestet),
  Baumlauf ≤ 1000 Knoten, ≤ 34 Treffer je Objekt.
- Sektions-Ecken `+0x5C…+0x9B` und z-Vorfilter (−1960/+980) begrenzen die Höhe neuer Böden (2.2).

### 3.2 Netplay

- Böden sind reine `.GT`-Daten; Inhaltsabgleich (`content_negotiation`) erzwingt gleiche Pakete auf
  allen Peers (Teil 2/4/5 belegt). Keine Einstellung, nichts pro Spieler. Determinismus wie bei Wänden
  (Teil 4: desync 0). Für Böden **Vermutung** bis zum Test (E8).
- Rein visuelle Deko über dem Boden bleibt wie Teil 9 (für alle gleich, da im selben Paket).

### 3.3 KI

- KI-Fortschritt hängt an grid2 Byte 2 und Chunk 9 (Teil 7 belegt), nicht am Boden.
- Ob die KI dieselbe Physik nutzt: Teil 7 sah KI an einem neuen Klotz hängen → **Vermutung: ja** (Teil 2
  notierte „KI prüft keine Wände“ – Widerspruch in NOTES, bei Barrieren aus Chunk-0-Polygonen war das
  nur die fehlende Kollision). Ideallinien-Knoten tragen z; ob die KI es nutzt, ist offen.
- `line.py`/`blocks.py` arbeiten nur mit waagrechten Typ-3-Böden (`HEIGHT = 500` für Etagen). Für
  Rampen müssten Linienpunkte und Umwege die interpolierte Höhe kennen.

### 3.4 Kamera

- Kein Aufruf des Baumlaufs außerhalb der Physik (`0x80086990` nur aus `0x8008xxxx`, belegt per
  Aufrufsuche). Die Kamera prüft also keine Böden/Wände über diese Bäume (**Vermutung**: eigene Logik
  oder gar keine Kollision). Möglicher Kamerabezug über grid2 Byte 4 → Chunk 5 (offen).
- Sichtbarkeit: Böden höher als die Rasterhöhe hängen in der obersten Zelle (Teil 9 offen bis 700).

---

## 4. Offen und Experimente

Offen:
- Genaue Bedeutung der Typen 2, 4, 5 und von Bit 0 in `+0x0E` (Zähler `+0x90`).
- Schrittweite (−80/−40) und 1024-Fangbereich: aus dem Code gelesen, nicht gemessen.
- Trefferzähler je Objekt vs. NOTES „34 Quader gesamt“.
- Was `0x800A1150` bei „keine Sektion“ tut; Chunk 5 und `0x80023668`.
- Nutzt die KI die Bodenphysik voll? Folgt sie der Ideallinien-z auf Rampen?
- Typ 7: warum nur Endpunkt und kein `+0x40`-Test.
- Welche GAME.BIN-Variante im generierten C die Rennvariante ist.

Experimente (Mod-Weg wie die Spikes `t7run.sh`/`t9run.sh`, RATMAZE1 Sektion 1, offscreen; Positionen über
den Debug-Server, Fahrerslot mit `findplayer.py` suchen, weil eingefügte Daten den Heap verschieben):

| Nr | Aufbau | Erwartung (aus dem Code) | Klärt |
|---|---|---|---|
| E1 | Deckel-Vorlage (1.3) als 1000 × 1000-Plateau, unsichtbar, Höhe 60 bzw. 300 vor dem Start, Gas geradeaus | 60: Figur fährt hinauf, z = −4254; 300: hält an der Kante | Vorlage, Stufe 80, Wandwirkung ohne `+0x40` |
| E2 | Rampe: 2 Dreiecke (wie DIY S1 O2) von z −4194 auf −4794 über 2000, dahinter Plateau (E1) | z steigt linear; oben weiter | Interpolation v0–v2, Anschluss |
| E3 | Typ-3-Ebene mit gekippter Matrix (10°) als Rampe; dazu flache Typ-3-Ebene 500 bzw. 1200 über der Fahrbahn | Rampe befahrbar; 500 → Figur springt hoch, 1200 → fährt darunter | Weg A, 1024-Fang |
| E4 | Plateau 2500 hoch (Rampe dorthin), mit/ohne angepasste Sektions-Ecken `+0x5C…` | ohne: Boden fehlt oben, Absturz; mit: befahrbar | Sektions-Vorfilter |
| E5 | Plateau teils außerhalb des grid2-Rechtecks von Sektion 1 | befahrbar; `+0x1F0`/`+0x2E0` wechseln, Wirkung von `0x800A1150` sichtbar | grid2-Abdeckung |
| E6 | 40 sich überdeckende Deckel-Objekte an einer Stelle, Ziel-Deckel als letztes/erstes | alle wirken (Zähler je Objekt) | 34er-Grenze |
| E7 | Rampe auf der Ideallinie, mit/ohne angepasste Linien-z | KI fährt hinauf; Linien-z egal oder nötig | KI |
| E8 | Netplay 2 und 8 Peers mit E2-Paket | desync 0 | Netplay |
| E9 | Deckel mit Art-4-Viereck, v3-Füllwort / Dreieck-flags variiert; `+0x88/+0x89` und Rundenzeit messen | Material wechselt | Oberfläche (an Schwester-Recherche) |
| E10 | Chunk-11-Punkt (Rücksetzpunkt) über ein Plateau legen, Absturz provozieren | Figur landet auf dem Plateau (`0x8008DB6C`) | Sonde/Rücksetzen |

Reihenfolge-Vorschlag: E1 → E2 → E4/E3 → E6 → E7/E8, E5/E10 bei Bedarf.

## 5. Machbarkeit

Neue befahrbare Böden und Rampen sind mit vorhandenen Mitteln baubar: Weg B nutzt eine Original-Vorlage
(72 Deckel, Rampen als kleine BSP), den Einfügeweg aus Teil 4/5 und kostet ≈ 150–300 B je Fläche. Die
Hauptrisiken sind Höhenlagen außerhalb der Sektionsgrenzen (Ecken mitziehen), die Stufenregel am
Rampenfuß und die Werkzeugkette (Linie, Startprüfung, Hindernisse), die bisher nur Typ-3-Böden kennt.
