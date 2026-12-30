# Teil 14: Brücken – Code und Daten gelesen (23.12.2026)

Nur gelesen, Spiel nicht gestartet. "Belegt" = Code oder Daten gezeigt, **nicht** im Spiel gemessen.
"Vermutung" = nicht gezeigt. z wächst nach unten. Skripte: `teil14-skripte/lesen/`.

## 1. Physik `0x8008746C`

Belegt, alles aus der Disassembly:
- **Zwei Prüfpunkte:** Der Baum `+0x3C` läuft mit den **Füßen**, der Baum `+0x40` mit dem **Kopf** (`0x8008A598…`).
  Kopf = Fuß-z − `phys+0x68` (`0x80087548…`). Die Höhe kommt aus Chunk 18, Parameter 20 (204 × 1,25) = **255**
  auf allen 41 Strecken. Ein Cheat (0xA) verkleinert auf 127 (Name "Nanomaniacs": Vermutung).
- **Vorfilter** `0x8008A1FC`: Füße in x/y ±245, in z von **zmin − 1960 bis zmax + 245**. Außerhalb wird das Objekt
  übersprungen. Sektion vorher (`0x80088E70`): x/y ±490, z von `+0x60` − 1960 bis `+0x98` + 980.
- **Nur `+0x3C`** (d = Starttiefe der Füße unter der Oberseite):

| Lage | Folge | Adresse |
|---|---|---|
| d ≤ 80 oder darüber | Boden/Stufe; Landung, wenn die Endhöhe < 8 ist | `0x8008A828`, `0x8008A9F8` |
| d > 80, schon im Grundriss | wird **auf die Oberseite gehoben** | `0x8008B1EC` |
| d > 80, kommt von außen | **Wand** an der Kante | `0x8008AF3C` |
| Füße tiefer als zmax + 245 | übersprungen, **freie Durchfahrt** | `0x8008A1FC` |

- **Beide Bäume** (`0x8008B30C`): Kopf bleibt unter der Unterseite → frei. Kopf geht von unten durch → **Kopfstoß**
  (Normale der Unterseite, Geschwindigkeit gespiegelt, `0x8008B64C`). Kopf schon höher und von außen → Seitenwand
  (`0x8008B838`). Schon drinnen → nach oben oder unten geschoben (`0x8008BB18`, `0x8008BBBC`). Trifft der Kopf kein
  Unterseiten-Polygon, wirkt die Oberkante als Wand: Beide Bäume müssen denselben Grundriss decken.
- **Nur `+0x40`:** Wand; mit dem Kopf darunter fährt man durch.
- **Typ 7** ignoriert `+0x40`. Typ 6 bremst beim Landen nicht.
- **Nächster Boden** (`0x8008A6FC…`): kleinste Höhe ≥ −80. Eine Brücke über dem Kopf zählt also nicht, auf der
  Brücke gewinnt die Brücke. Die Reihenfolge der Objekte ist egal.
- **Fangbereich:** Typ 3 zieht alles bis 1024 unter sich hoch (`0x800892EC`), Typ 2 aus jeder Tiefe (`0x80089A74`).
  Eine Brücke **über** diesen Ebenen ist unkritisch. Eine eigene Unterführung **unter** ihnen geht nicht.

**Folge:** Teil 13 setzt zmax auf den Boden, darum ist die Fläche ein Block. Mit zmax = tiefster Punkt der Fläche ist
sie eine Platte. Durchfahrt frei ab 246 unter zmax. Ein Sprung braucht mehr: Sobald die Füße im Sprung näher als 245
an zmax kommen, wird die Figur bei Variante A nach oben auf die Platte gehoben.

## 2. Originale mit zwei Ebenen

Belegt (`kreuz.py`): An **6 Stellen** kreuzt die Fahrlinie sich selbst auf zwei befahrbaren Ebenen.

| Strecke | Kanten oben / unten | oben | z-min…z-max | unten | lichte Höhe |
|---|---|---|---|---|---|
| FIGEIGHT | 23-24 / 4-5 | S12 O0, 90/2 Polygone | −1128…−430 | S0, z 0 | 430 |
| ROLLERCO | 12-13 / 25-26 | S12 O0, 34/2 | −5953…−5837 (116 dick) | S13 O0, −4721 | 1116 |
| JAP | 17-18 / 6-7 | S23 O0, 156/45 | −2962…−45 | S22, 688 | ≈1290 |
| WEBWARS | 4-5 / 10-11 | S6 O0 (Typ 6), 72/73 | −1336…−241 | S4, −69 | ≈1250 |
| FLUME | 14-18 / 24-25 | S15 O0, 208/40 | oben −7826 | S0, 0 | groß |
| FLUME | 15-16 / 19-20 | S15 O0 | Unterseite −7609 | S6 O0, −2075 | groß |

- Belegt: In allen 6 Fällen liegt jede Ebene in **eigener Sektion mit eigenem zweiten Raster und eigenen Knoten**.
  Oben ist es je Sektion ein Körper, `+0xC2` = 1, `+0xAA` Wert 2 nicht gesetzt.
- Belegt (`durch.txt`): Viel häufiger läuft die Linie unter einem Körper durch, ohne sich zu kreuzen.
- Belegt (`zwei.py`): 437 Objekte mit zwei Bäumen; zmax ist bei echten Brücken nicht der Boden. 1369 Objekte nur mit
  `+0x3C`, davon 647 mit zmax = Oberfläche (dünne Platten).

### Vorlage: TRAIN2, Sektion 27 (440 Bytes, eine Sektion, eine Platte, eine Zelle)

Belegt (`bytes.py TRAIN2 27 0`). Typ 1, nur `+0x3C`, zmin = zmax = −819, 1984 × 1984. Die Linie (Knoten 23–24, z 0)
läuft darunter durch, 819 tiefer. Gleich gebaut sind S28 und S29 (z −4230, −4198), ähnlich NURSERY S29.

(Der Auszug der Bytes steht hier nicht, er stammt von der Disc.) Der Aufbau:

| Stelle | Inhalt |
|---|---|
| `+0x000` | Größe der Sektion, dann Zeichenraster nx, ny, nz und Zeiger auf die Zelltabelle |
| `+0x03C` | Drehung (Einheit), Versatz, ab `+0x5C` acht Ecken des Quaders |
| `+0x09C` | Zahl der Objekte (1), `+0xAC` Zeiger auf die Objekttabelle |
| `+0x0B0` | Raster der Fahrlinie (1 × 1 Zelle) mit Zeiger auf die Zelle am Ende |
| `+0x0CC` | Zelltabelle, dann die Zeichenliste (zwei Polygone, Art 24), Ende `ffffffff` |
| `+0x140` | Objekttabelle, dann das Objekt: min, max, Typ 1 |
| `+0x174` | Kollisionsbaum an `+0x3C` mit 5 Knoten: eine Oberseite und vier Seiten |
| `+0x1B0` | eine Zelle: Schalter, Linienknoten, Muster, Kamera |

Weitere Vorlagen (belegt):
- **Ein Polygon in fremder Sektion:** HANDHURD S0 O79, Viereck z −341, z-max −279, Boden 0, vier Knoten
  (0x144, 0x045, 0x046, 0x16F). Die Linie führt durch. Das entspricht der Kette aus `cap_chain`.
- **Zwei Bäume, kleinste:** TRAIN2 S0 O19, Oberseite 2 Dreiecke (z −1802), Unterseite 1 Viereck (z −1475, Normale
  +4096), `+0x40` = 0x6C, Kette 0x0C8, 0x049, 0x04A, 0x0DF.
- **Echte befahrene Brücke, zwei Bäume:** ROLLERCO S12 O0, Oberseite flach, Unterseite zwei große Dreiecke.

## 3. Sektion und zweites Raster

- Belegt: `0x80094010` nimmt zuerst das Raster der **Kontaktsektion** und prüft dort nur x/y (`0x800276AC`), nicht die
  Höhe. Auf der Brücke gilt also die Zelle der Brückensektion, darunter die der Straße. Liegen beide in **einer**
  Sektion, teilen sie sich Knoten, Bit 5, Untergrund und Kamera.
- Belegt: Die Suche `0x800278AC` (außerhalb des eigenen Rasters) nimmt unter den Sektionen mit `+0xC2` ≠ 0 das
  nächste Raster **unter** dem Punkt. Ein Brückenraster stört die Straße darunter daher nicht.
- Belegt: `0x8008FA38` nimmt einen Knoten nur an, wenn er gleich oder benachbart ist. Sonst scheidet die Figur aus,
  falls die Zelle Bit 5 hat und Kontakt besteht.
- Belegt: `+0xAA` Wert 2 ersetzt die Kontaktsektion durch die des nächsten Polygonbodens (`0x8008BDC8`). Für eigene
  Brücken nicht setzen. 82 von 796 Sektionen haben ihn.
- Belegt gerechnet (`wahl.py`, Platte 400 über jeder Kantenmitte, Obergrenze, `_holds` nicht geprüft): Auf **748 von
  1210** Kanten hat jede vorhandene Sektion dort Bit 5 oder tödlichen Untergrund. Eine Brücke quer über eine fremde
  Kante geht dort nicht ohne eigenes Raster. RATMAZE1 hat an allen 14 Kanten eine Sektion ohne Bit 5 und taugt
  darum **nicht** als Test für die Abkürzungsregel; FIGEIGHT (9 von 37) oder RAMPSTEP (0 von 32) schon.
- Belegt: Ohne Bit 5, aber mit fremdem Knoten scheidet niemand aus, der Fortschritt bleibt aber stehen. Für Rivalen
  heißt das vermutlich falsche Richtung (Vermutung).

**Folge für `drive.py`:** `_strays` vergleicht mit dem echten Boden **unter** der Fläche (`_real`, bis 1000 tief).
Bei einer Brücke ist das der falsche Bezug: Sie bevorzugt genau die Knoten der gekreuzten Straße. Richtig ist die
Ebene, von der man auf die Brücke fährt (Rampe, Nachbarflächen am Rand).

**Eigene Sektion:** Belegt ist, dass der Lader `0x8002740C` über die Kette mit der Anzahl aus Chunk 0 läuft; Anzahl =
Sektionszahl auf allen 41 Strecken; 3 bis 55 Sektionen. Alle Verweise im Kopf sind relativ. Ob andere Stellen
Sektionen über ihre **Nummer** ansprechen, ist offen; darum am Ende anhängen (dabei die Größe 0 der bisher letzten
Sektion ersetzen, falls dort 0 steht).

## 4. Was sonst an der Höhe hängt

| Teil | Befund | Stand |
|---|---|---|
| Schatten | liegt auf dem nächsten Boden, verblasst mit dem Abstand (`0x8008C75C`, `0x80086828`) | belegt |
| Figur vor/hinter Brücke | Objekt `+0x0E` Bit 0 schaltet eine Sortierhilfe ein (`0x8008A298`), dazu Pad-Byte `+0x16` des Bodens und A-Werte 59–62 (`0x8008C87C…`). 69 von 437 Objekten mit zwei Bäumen haben das Bit | belegt; Wirkung auf eigene Flächen Vermutung |
| Kamera | Zellbyte 4 der Kontaktsektion → Chunk 5 (`0x80096C70…`). Auf der Brücke gilt das Byte der Brückensektion | belegt |
| Rivalen | lenken nach der Zelle der Kontaktsektion (`0x8008E4C8`), gleiche Physik | belegt; "z der Linie egal" Vermutung |
| Rücksetzen/Start | Probe `0x8008DB6C` nimmt den Boden mit dem kleinsten Abstand, auch darüber. Punkt näher an die gewünschte Ebene legen | belegt |
| Würfe, Extras | Bodenabstand `+0x22C` wird an mehreren Stellen gelesen | offen |

## 5. Werkzeuge

Belegt durch Lesen von `tools/mmtrack`:

| Stelle | Annahme heute | nötig |
|---|---|---|
| `drive._check_overlaps` | jede Überdeckung in x/y ist ein Fehler | nur ablehnen, wenn die Höhen im Schnitt zu nah sind |
| `drive.apply` | zmax = Boden (Block) | je Fläche Block oder Platte |
| `drive._strays/_risk/_real` | Bezug ist der Boden darunter | Bezug ist die Auffahrt |
| `drive._deadly_beside`, `step_hints` | Kante über Boden "wirkt als Wand" | bei Platten anderer Text: man fällt herunter oder fährt durch |
| `ground.py` | kennt Oberseiten in mehreren Höhen (`column`, `under`) | reicht; Unterseiten und zmax fehlen |
| `blocks.apply` | genau eine waagrechte Ebene (Typ 3); Hindernis reicht vom Boden bis `height` | Hindernisse auf der Brücke gehen nicht; hohe Hindernisse unter ihr prüfen |
| `line.py` | `route/_place` in x/y, Ebenen nur über `HEIGHT` 500; `retag` ordnet Zellen Kanten zu | Brücke mit < 500 Abstand gilt als dieselbe Ebene; neue Raster nach `retag` bauen |
| `start.py` | Ebene über `HEIGHT` 500, keine Bodenprüfung | Hinweis, wenn der Start unter oder auf einer Platte liegt |
| `decor.section_of` | wählt das Zeichenraster nach Höhe | geht; Unterseite und Seiten zeichnet der Nutzer oder das Werkzeug |

## 6. Wege

**A – Platte in vorhandener Sektion.** Wie Teil 13, aber zmax = tiefster Punkt der Fläche, nur `+0x3C`.
Bedingung: Boden − zmax ≥ 246; Vorschlag ≥ 400, damit normale Sprünge passen (Sprunghöhe nicht gemessen, Vermutung).
Dazwischen bleibt es ein Block. Aufwand klein, Risiko klein. Grenzen: kein Kopfstoß (Springer wird hochgehoben),
steile Flächen teilen, Kreuzung über fremde Knoten nur, wo eine Sektion ohne Bit 5 liegt.

**B – A plus Unterseite `+0x40`.** Kopfstoß und Seitenwände wie im Original. Aufwand mittel, Risiko mittel: Jede
Fläche ist ein eigener Körper, innere Fugen können als Seitenwand wirken (Vermutung). Besser ein Körper je Brücke.

**C – A in eigener Sektion mit eigenem Raster** (Vorlage TRAIN2 S27). Zellen selbst schreiben: Knoten der Auffahrt bis
Abfahrt, Bit 5 aus, Muster ohne tödliche Werte, Kamerabyte und Byte 1 (Rivalen) von der Auffahrt. So lösen es die
Originale. Aufwand hoch (neue Sektion, Zeichenraster, Raster), Risiko mittel. Speicher: ab 440 Bytes je Sektion.

**Empfehlung:** A zuerst bauen und messen, mit richtigem Bezug bei der Sektionswahl. Findet sich keine passende
Sektion, klar ablehnen. Danach C als zweite Stufe, denn 62 % der Kanten brauchen es. B nur, wenn das Hochheben beim
Springen im Spiel stört.

## Tests im Spiel

1. RATMAZE1, Platte 240, 250, 300, 400, 600, 1000 über dem Boden: darunter durchfahren. Erwartet: 240 Wand, ab 250 frei.
   Widerlegt, wenn 300 blockiert.
2. Unter der Platte springen (Schanze) bei 300, 400, 600: Hochheben erwartet, sobald die Füße näher als 245 kommen.
3. Dieselbe Platte über eine Rampe befahren, dann darunter durch. Kontaktsektion und Knoten mitschreiben.
4. Fuge Rampe/Platte und den Übergang von Block zu Platte langsam und schnell überfahren.
5. FIGEIGHT oder RAMPSTEP, Platte quer über eine fremde Gerade: mit A Ausscheiden erwartet, mit C nicht.
6. Seitlich herunterfallen: Landung auf der Straße, kein Ausscheiden, Knoten richtig.
7. Bild: Figur auf und unter der Platte, mit und ohne `+0x0E` Bit 0; Schatten auf beiden Ebenen.
8. Rücksetzpunkt unter der Platte. Rivalen oben und unten. Kamera beim Wechsel. Würfe unter der Platte.
9. Netplay mit zwei Teilnehmern: kein Desync.

## Offen

- Sprunghöhen je Fahrzeug; damit die sinnvolle lichte Höhe.
- Zugriff auf Sektionen über ihre Nummer (nur für C).
- Sortierung beim Zeichnen von Brücke und Figur auf eigenen Flächen.
- Verhalten von Würfen und Extras unter und auf der Platte.
- Genaue Bedeutung von Zellbyte 1 und 4 beim Selberschreiben (Lesestellen belegt, Werte nicht).
