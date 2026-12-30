# Teil 15, Vorversuch: Kreuzungen in einer eigenen, angehängten Sektion (24.12.2026)

Nur Wegwerfcode (`teil15-versuche/`), nichts committet. "Belegt" = im Spiel gemessen oder im Code/den Daten gezeigt.
Einzelspieler: Spieler per Tasten, Rivalen im RAM geparkt (außer beim Rennen). Anfangslage jeder Fahrt per RAM gesetzt (`tod.setze`).

**Ergebnis: Der Weg trägt.** Die angehängte Sektion lädt auf vier Strecken (FIGEIGHT 18→19, RAMPSTEP 10→11, LASER 55→56,
RATMAZE1 6→7), hält Kontakt und bestimmt mit ihrem Raster Knoten und Ausscheiden.

## A. Code und Daten

1. **Sektionsnummern (belegt, Code):** Der Lader `0x8002740C(Daten, Anzahl)` hängt in der Chunk-Tabelle `0x800650AC`; die Anzahl
   ist das Feld `count` im Kopf von Chunk 0. Danach läuft alles über die Zeigerkette ab `0x80065050` (Zeichnen, Physik,
   Rastersuche); keinen Zugriff über eine Nummer und keine feste Obergrenze gefunden. Grenze beim Zeichnen: 0x400
   sichtbare Zellen insgesamt (`0x80028044`). Andere Chunks wurden nicht auf Sektionsnummern durchsucht (offen); auf den vier Strecken fiel nichts auf.
   - **Falle 1:** `+0xC4` ist eine Gruppennummer. Werte > 1 nimmt `0x80027FB4` beim Laden aus der Kette (LASER 20 Sektionen, TRAIN2 S27–S29).
     Die Vorlage TRAIN2 S27 trägt dort 2; eine Kopie wäre unsichtbar und ohne Boden. Eigene Sektion: **0**.
   - **Falle 2:** Die bisher letzte Sektion braucht eine echte Größe in `+0x00`, wenn dort 0 steht.
   - **Falle 3:** `+0x14` = nx·ny des Zeichenrasters (so auf allen 796 Originalsektionen). Mit 1 fehlten im Bild (1×3 Zellen) Platte und Abfahrt; der Boden trug trotzdem.
   - Chunk 0 von Eintrag 0 und 1 ist auf 21 von 41 Strecken verschieden: in beide Einträge einbauen.
2. **Zellbytes des zweiten Rasters:**

| Byte | Bedeutung | eigene Zelle |
|---|---|---|
| 0 | Bit 5: fremder Knoten scheidet aus. Bit 0: Rückgabe 2, Knoten der Zelle zählt nicht und die Steuerhilfe `0x8008E488` nimmt die Richtung aus Byte 1. Bit 1: Rückgabe 1 (Richtungsmerker `+0x12`, Zweck offen). Bits 2–4: Drehung des Musters von Byte 1 | 0 |
| 1 | Fahrtrichtung (Muster aus Chunk 4 ab 0x10); nur gelesen bei Byte 0 Bit 0 oder A = 31 | 0x10 |
| 2 | Knoten | siehe C |
| 3 | Muster A (Chunk 20). Muster 0 ist auf allen 41 Strecken ganz 0 | 0 |
| 4 | Kamera, Index in Chunk 5 | 0 im Versuch; Vorschlag: von der Herkunftsstraße |
| 5 | **doch gelesen:** `0x80093FD4` → Fahrer `+0x382`, wählt einen Effekt (`0x80093720`); Art nicht untersucht | 0 (so in 64 523 von 65 462 Zellen) |
| 6 | Bildwert, wenn kein Polygon unter der Figur | 1 (Platten im Original auch 0xFF) |
| 7 | Muster B (Chunk 21). Muster 0 ist nur auf 24 von 41 Strecken 0 | von der Herkunftsstraße |

   Rivalen: brauchen Byte 0/1 nicht (`0x8008E340` nimmt die Linie, wenn Bit 0 aus ist).
3. **Kontaktsektion (belegt, gemessen):** Beim ersten Kontakt mit der Rampe springt `+0x1F0` auf die neue Sektion (rund 20 Einheiten hinter der
   Kante, Tiefe 8–12), beim Verlassen auf den Boden zurück. Im Flug bleibt sie, solange ihr Raster den Punkt in x/y deckt; außerhalb
   sucht `0x800278AC` neu. An Nähten Rampe/Platte derselben Sektion ändert sich nichts. Kein Fall von „Boden ohne Kontakt“.

## B. Im Spiel

Szenen: `szenen.py`. U = Auffahrt, Platte 600 hoch über Straße 8-9, Abfahrt zurück auf 6-7. V = Auffahrt von 6-7, Platte 1000 hoch
über Straße 8-9 und die Insel (−860), Abfahrt auf 10-11.

| Fall | Szene | Ergebnis |
|---|---|---|
| Umweg, eigene Sektion, Zellen Knoten 7, Bit 5 aus | `u` | hin 7/7, zurück 7/7 leben; in mehreren Fahrten rutschte der Tastenpilot in der Kurve über die Kante und fuhr daneben weiter. Durchgehende Fahrten: siehe „Vorprobe Task 1“ |
| dasselbe, Bit 5 an | `u20` | 5/5 und 5/5 leben (Knoten passt überall) |
| Gegenprobe ohne eigene Sektion (S0) | `u0` | 10/10 scheiden aus |
| Verbindung, alle Zellen Knoten 7 | `v1` | hin 5/5 scheiden aus: Platte überlebt, Aus beim ersten Schritt auf den Originalboden (Knoten 7, Zelle 11 mit Bit 5). Zurück 5/5 leben, Knoten bleibt aber falsch auf 11 |
| Verbindung, Zellen zählen 7, 8, 9, 10, 11 durch, Linie unverändert | `v3` | hin 6/6, zurück 6/6 leben, Knoten läuft 7→11 bzw. 11→7 mit |
| Verbindung, Linie über die Brücke, retag | `v2` | hin 5/5, zurück 5/5 leben |

- **Herunterfallen (U, je 5):** nach Westen auf die fremde Straße: 5/5 scheiden aus (Zelle Knoten 10, Bit 5, Figur hat 7), danach
  4× auf (8747,17535) mit Knoten 10 zurückgesetzt. Einmal stand die Figur nach dem Rücksetzen auf der Abfahrtsrampe (z −451), weil ein Rücksetzpunkt darunter liegt.
  In die Lücke der U-Form 5/5 und nach Osten 5/5 leben.
- **Unten durch (U):** 10/10 leben, Knoten 9, 10. **V:** v3 7/7 und v2 4/4 unter der Platte durch, Knoten zählen normal.
  Dort sperrt aber die Rampe selbst einen Teil der Straße: Alle Fahrten endeten an der Seitenwand der Abfahrt (x 9400). Das ist Geometrie, keine Regel.
- **Rennen v2, 5 Figuren frei, 170 s:** 15 Fahrten über die Platte (jede Figur 3), 0 Ausscheiden, Runden zählen: Spieler 2, Rivalen 3, 2, 2, 2.
  Rivalen folgen der Linie über die Brücke. Ein erstes Rennen (110 s): 7 Überfahrten der Rivalen ohne Ausscheiden darauf; zwei Rivalen schieden an anderer Stelle aus
  (Knoten 24, Originalkreuzung). Gegenprobe ohne Änderung (110 s): dort scheiden 3-mal Figuren aus (Knoten 11, 24, 25), das gehört also zur Strecke bzw. zum Tastenpiloten.
- **Bild und Kamera:** Platte und Rampen vollständig, sobald `+0x14` stimmt. Kamera folgt ruhig, keine sichtbare Naht.
- **RAMPSTEP (Polygonboden):** 3/3 hin, Übergänge S0 → S10 → S5 → S4, Kontakt bleibt. Zurück nicht prüfbar (Originalstufe sperrt vor der Brücke).
- **LASER (55 Sektionen):** lädt; Kette 38 Sektionen inklusive S55, Rest ausgeblendet. Boden und Bild tragen. Die Figur wird auf diesem Straßenstück regelmäßig betäubt und zurückgesetzt; das passiert auf der unveränderten Strecke genauso (Zahlen in `logs/la*_*.json`). In der Gegenrichtung 6 volle Überfahrten (3 Läufe je 2, die zweite ab dem Rücksetzpunkt auf der Rampe), hin keine volle (Rücksetzen bei x um 13 100, ohne Brücke bei x um 13 200).
- **Netplay (RATMAZE1, eigene Sektion S6, einer oben, einer unten, 23 Sprünge gegen die Unterseite):** Rollback 168/168, Delay 161/161
  Prüfsummen gleich (alle Felder), `desync` 0. Gegenprobe mit RAM-Eingriff bei einem Teilnehmer: Rollback ungleich ab sim 5632, Delay bricht ab.
  Nicht im Netz geprüft: Verbindung mit wechselnden Knoten.

## C. Empfohlener Aufbau

- Sektion: Einheitsdrehung, Versatz = −Ecke; `+0x14` nx·ny; `+0xC2` 1; `+0xC4` 0; `+0xAA` 0; `+0xA4` 0x7FFFFFFC; `+0xA8` 0x1000; `+0x9C` 2048;
  Ecken `+0x5C` = Hülle; zweites Raster Zelle 512, 300 Rand rundum, Ebene (`+0xC0`) auf der höchsten Fläche; `count` + 1. Muster: `bau15.py`, `sektion()`.
- `insert.add_to_cell` und `drive.apply` (mit `section` = neue Nummer) arbeiten unverändert auf ihr.
- **Umweg:** alle Zellen Knoten der Herkunft, Byte 0 = 0.
- **Verbindung:** Zellen entlang der Brücke die ausgelassenen Knoten der Reihe nach durchzählen (v3), oder die Linie darüberlegen und retag (v2). Bei v3 fahren die
  Rivalen weiter die alte Straße, für den Spieler ist es eine erlaubte Abkürzung.
- **Einfachere Alternative** (nicht nötig): Bit 5 in vorhandenen Zellen löschen (Teil 14: 2/2 leben). Kostet dort die Abkürzungsprüfung auch auf der Straße darunter, und der Knoten bleibt stehen.

## Offen

- Rücksetzpunkte (Chunk 11) unter Rampen: Die Figur landet auf der Rampe.
- Lange Verbindungen: Wie viele Knoten sich je Zelle zählen lassen, ist nur mit 5 Knoten auf 4900 Einheiten geprüft.
- Kamerawert (Byte 4) nur mit 0 geprüft; Byte 5 und Byte 0 Bit 1 ohne geklärten Zweck.
- Andere Chunks auf Sektionsnummern nicht vollständig gelesen.

# Vorprobe Task 1 (24.12.2026)

FIGEIGHT, Szenen `uu`, `uua`, `uub`, `uuc`, `uz`, `k17`, `k0`, `v2s0` in `szenen.py`. Logs `task1.txt`, `task1b.txt`, `task1c.txt`. Rivalen geparkt.

## Step 1: unsichtbare Kreuzung – Boden trägt, aber das Dreieck ist sichtbar

- Belegt: Das vorgesehene Dreieck (Art 0, erste drei Ecken der ersten Fläche, in einer Zelle des Zeichenrasters) erscheint als **graues Dreieck** auf der Auffahrt.
  Ursache steht schon in NOTES (Teil 5, Spike): Arten 0/4 sind sichtbar, das Spiel beleuchtet sie zur Laufzeit; unsichtbar ist nur, was in keiner Zelle hängt.
  Die Originale haben 38 360 Polygone der Art 0 in Zellen. **Die Annahme im Entwurf ist damit falsch.**
- Fahren mit Tempo bis 1200 (`uu`): hin 5/5, zurück 4/5, unten durch 5/5 leben. Das eine Aus ist kein Fehler der Sektion: Der Pilot
  rutschte in der Kurve über die Westkante auf die fremde Straße (9050, 15770), Knoten 7 auf Zelle 9/10 mit Bit 5. Drei weitere Rückfahrten verließen die Brücke ebenfalls seitlich und lebten.
- Wiederholung mit Tempo bis 750, jede Fahrt durchgehend auf der Brücke (`uu`, sichtbar `u`): je 5/5 hin und 5/5 zurück leben. Kontakt in rund 95 % der Proben auf der
  neuen Sektion (190–211 von 199–221); die 8–11 übrigen sind der Hüpfer an der Kuppe, bei `u` (sichtbar) gleich.
- Abhilfen, je 5 hin, 5 zurück (durchgehend) und 5 unten durch, alle lebend, im Bild nichts zu sehen:

| Szene | Inhalt der Zelle | hin / zurück | unten |
|---|---|---|---|
| `uuc` | Dreieck Art 0 mit drei gleichen Ecken | 5/5, 5/5 | 5/5 leben, 4 davon durch; 1 hing an der Originalwand S0 O16 (11141, 16530) fest |
| `uub` | leere Liste, nur `FFFF FFFF` | 5/5, 5/5 | 5/5 |
| `uua` | volles Dreieck, aber `+0x9C` = 0 (Sektion wird nicht gezeichnet) | 5/5, 5/5 | 5/5 leben, 4 davon durch; 1 hing an derselben Wand fest |

- Das Festhängen (`uuc` 1x, `uua` 1x) liegt am Boden (z 0) neben der Ideallinie, Objekt O16 der Originalsektion 0. Vermutet: Fahrfehler des Piloten, kein Einfluss der Brücke; ohne Brücke nicht gegengeprüft.
- Vorschlag: **`uuc`**. Kleinste Änderung am Entwurf, `insert.add_to_cell` nimmt es ohne Umbau. Leere Listen gibt es in keinem Original, und `spatial.build` würde ihre Zelle löschen.
  Mit `+0x9C` = 0 verschwände auch Deko, die später in diese Sektion käme.

## Step 2: Kamera- und Materialbyte der Straße – besser als 0

- `uz` (Zelle der Auffahrt 201a070000000102: Kamera **0**, Material 2): 3 hin, 3 zurück leben, Bild wie `u`. Das prüft nur Byte 7, denn die Straße hat hier selbst Kamera 0.
- Darum zusätzlich eine Brücke auf Straße 26-27, deren Zellen Kamera **17** haben, je 3 Fahrten, Bilder an 7 festen Orten:
  - `k17` (Kamera der Straße): Blickwinkel wie auf der unveränderten Strecke, keine Drehung.
  - `k0` (Kamera 0): Die Kamera **dreht auf der Brücke**, und ein Holzklotz verdeckt am Ende einen Teil der Abfahrt.
- Folge: Byte 4 von der Straße zu nehmen ist nötig, nicht nur Vorsicht. Nicht geprüft: eine Brücke zwischen Straßen mit verschiedenen Kameras (dann wechselt sie erst am Ende).

## Step 3: Verbindung `v2` ohne eigenen Abschnitt (`v2s0`, Sektion 0)

- hin 5/5, zurück 5/5 leben. Hin läuft der Knoten 7, 8, 9, 10, 11 mit, zurück 10, 9, 8, 7. Kein Rennen mit Rivalen gefahren.

## Step 4

`state.toml` per `cmp` gleich, Test-Mods entfernt, kein eigenes Spiel läuft, nichts committet.
