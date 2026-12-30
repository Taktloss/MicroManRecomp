# Teil 17: Testoval auf RATMAZE1 (Wegwerf-Vorversuch, 26.12.2026)

**[G]** im Spiel gemessen, **[R]** gerechnet, **[C]** im Code gelesen (meist `code.md`), **[A]** angenommen. Skripte liegen hier, Start: `oval.py`.

## Ergebnis
**Ja: Das Spiel lädt und fährt eine ganz neue Strecke.** Endstand `s7`: 2 statt 6 Abschnitte, nichts mehr von der alten Strecke außer dem verschobenen
Zimmerboden und seiner unsichtbaren tödlichen Ebene als Fangnetz.

| Schritt | Urteil | Paket |
|---|---|---|
| 1 Oval neben dem Original | geht | `s1` |
| 2 Abschnitte leer, Anzahl bleibt | geht; die alte Tischplatte bleibt sichtbar (Chunk 10) | `s2` |
| 3 Abschnitte entfernt (6 → 0, nur der neue) | geht; lädt, 60 s Rennen ohne Störung. Wer herunterfällt, fällt endlos | `s3` |
| 4 Sammelteile, Ratten, Kameraflug, Hintergrund | geht mit Fangnetz; Geist und Zielzeit siehe letzter Abschnitt | `s4`–`s7` |

## Die Strecke
Mitte (10486, 22000), z −4194, außerhalb des alten Zimmers. Straße 800 breit, Geraden 5600, Radius 2600, Runde 27 536, 34 Bodenstücke, 68 Wandstücke
(500 hoch, 100 dick), 26 Linienpunkte, 11 Einträge in Chunk 11. Nur Farbe, keine Textur.

## Endrennen (`s7`, je 95 s Messung, 5 Figuren) [G]
Der Spieler fuhr per Skript gebremst, damit das Rennen etwa 90 s dauert. Das Rennen endete beide Male, als der Dritte im Ziel war.

| | Rennen 1 (`e1`) Rundenzeitpunkte in s | Rennen 2 (`e2`) |
|---|---|---|
| Spieler | 30,9 / 60,5 (2 Runden) | 26,4 / 52,1 / 77,8 |
| Rivale 1 | 19,5 / 38,7 / 58,4 | 20,1 / 38,7 / 57,5 |
| Rivale 2 | 23,4 / 46,2 / 68,5 | 23,9 / 46,2 / 68,5 |
| Rivale 3 | 28,7 / 58,6 / 89,4 | 27,1 / 52,2 |
| Rivale 4 | 33,0 / 64,2 | 32,0 / 60,6 |
| Ausgeschieden | 0 | 0 |
| weitester Abstand zur Linie | 260 | 275 |

**Zeitfahren** (`z1`, 60 s): Start am letzten Eintrag (gemessen 9126, 24600, wie gebaut), 3 Runden gezählt, beste 15,08 s, kein Ausscheiden.

**Rücksetzen:** In den Endrennen schied niemand aus. Darum Figuren per RAM neben die Straße gesetzt: 8 von 8 (4-mal Spieler, 4-mal Rivalen; `s7` mit alten Nummern, `s10`) scheiden nach
1,3 s am Fangnetz aus und stehen nach 2,4–2,5 s auf der neuen Straße, 91–92 neben der Linie. Mit 4 fehlenden Außenwandstücken (`s9`, 45 s) fiel niemand von selbst.

## Fragen aus der Code-Lesung
- **a. Ohne Chunk 12 und 15, Chunk 1 nur Typ 13:** lädt und läuft [G]. Typ 65 hat RATMAZE1 nicht.
- **b. Ohne Typ 13 und Chunk 19:** Vor dem Rennen steht die normale Rennkamera am Start, das Rennen beginnt normal, kein Hänger [G] (`shots/o.png`). Ein neuer Flug über
  das Oval geht auch [G] (`shots/fs7.png`).
- **c. Ohne Chunk 10:** schwarzer Hintergrund [G]. Mit Fläche 0 (Zimmerboden, unter das Oval geschoben) dunkelblaue Kacheln; das gibt Halt für das Auge und kostet 1460 Bytes.
  Aus großer Höhe wird sie nicht gezeichnet (`oval_ganz_1.png`).
- **d. Geist:** Der alte Geist war in keinem der 11 Bilder zu sehen; seinen Ort habe ich nicht gemessen. Laut Code fährt er auf der alten Strecke. Ab Runde 2 fährt der eigene
  Geist richtig auf dem Oval mit [G]. Die Runde war langsamer als der angezeigte REKORD, das Spiel meldet „Zu langsam!“ [G].
  **Berichtigt:** Der REKORD ist keine Zielzeit aus der `.TT`, sondern der gespeicherte Rekord der Speicherkarte, siehe „Zielzeit und Geist“.
- **e. Rivalen:** sauber, sobald die Zellnummern stimmen (Hindernis 2) [G].

## Hindernisse
1. **Drehrichtung der Wände.** Böden drehen gegen, Wände im Uhrzeigersinn (`blocks.decompose` kehrt um). Falsch herum hält die Wand niemanden; so war mein erster Lauf.
2. **Zellnummern.** Mit „nächstes Linienstück“ kreiste ein Rivale 36 s um Punkt 24. Seit eine Zelle ab 400 vor einem Punkt schon den nächsten nennt, nicht mehr
   (2 Endrennen). Dieselbe Regel wie `laps._Mend.pass_on`. Die Läufe zu Schritt 1 bis 3 hatten noch die alten Nummern.
3. **Kein Boden = kein Ausscheiden.** Ohne Abschnitt darunter fällt die Figur endlos (z über 150 000 nach 14 s, 4 von 4 ohne Rücksetzen). Nötig ist ein Fangnetz:
   Abschnitt mit unendlicher Ebene (Typ 2) und Zellen mit Untergrundmuster 7 (Chunk 20, Wert 44, tödlich auch in der Luft). Übernommen aus Abschnitt 0 des Originals, 2300 Bytes.
4. **Chunk 10** trägt den alten sichtbaren Boden, nicht Chunk 0. Weglassen, nicht auf Anzahl 0 setzen [C].

## Größe
| | Datenblock |
|---|---|
| Original | 186 476 |
| Grenze (`limits.py`, 2 MB) | 465 336 |
| `s1` neben dem Original | 229 496 |
| `s3` nur Oval, übrige Chunks alt | 82 888 |
| **`s7` Endstand** | **49 652** (Oval-Abschnitt 42 780) |

`s7` ist als Datei 174 080 statt 448 512 Bytes groß und passt als normales Disc-Overlay.

## So wird gebaut (`oval.py`)
`python3 oval.py s7 netz zimmer ratten k12 k15 teile flug`, beide Einträge gleich:
1. Chunk 0: Fangnetz, dann der Oval-Abschnitt (`ownsection._empty`, Böden wie `drive.apply`, Wände wie `blocks.apply`, Sichtflächen `insert.add_to_cell`), Anzahl setzen.
   Rasterhöhe `+0xC0` = −Wandhöhe, wenn der Abschnittskasten an der Wandoberkante beginnt.
2. Chunk 9 und 11 neu, Anzahl in 11 unverändert (11), letzter Eintrag 1560 vor der Startlinie.
3. Chunk 6: 10 Sammelteile auf die Straße. Chunk 1: nur Typ 13. Chunk 12, 15 weg. Chunk 10: nur Fläche 0, verschoben.
4. Chunk 19: 6 Schlüsselpunkte. Aufbau [R, an den Originaldaten geprüft; Flug im Spiel gesehen]: je Punkt Auge und Ziel als P + c1·t + c2·t² + c3·t³, letzter Punkt = erster.

## Für eine Editorfunktion nötig
- „Leere Strecke“ als Ausgangspunkt: Chunks wie oben, Fangnetz automatisch unter die ganze Strecke.
- Zellnummern für ein leeres Raster aus der Linie: heute kann der Editor nur vorhandene umnummerieren. Dabei die Regel aus Hindernis 2.
- Rücksetzorte und fliegender Start neu verteilen statt anpassen; Kameraflug aus der Linie erzeugen; Sammelteile setzen.
- Aufteilung in mehrere Abschnitte für größere Strecken (hier einer).
- Prüfungen: Straße geschlossen, Fangnetz überall darunter, jede Punktzelle nennt den nächsten Punkt.
- `.TT` erzeugen (Abschnitt „Zielzeit und Geist“).

## Offen
- Nicht gefahren: Zweikampf, Netplay, Steigungen, Kreuzungen, Texturen auf der Straße, andere Strecken als Vorlage, andere Fahrzeuge.
- Grenze von 1024 sichtbaren Einträgen je Bild [C]: hier nicht erreicht oder nicht aufgefallen, nicht gezählt.
- Streckenkarte und Vorschaubild im Menü zeigen weiter das Original [G]; Ablageort nicht gesucht. Bestzeiten landen laut Code bei der Originalstrecke.
- Klang nicht geprüft (nicht hingehört).
- Im ersten Lauf auf `s7` mit alten Nummern warfen Extras 3 Figuren zurück (vermutlich die Laserfalle [A]); sie standen danach 37–122 neben der Linie.

## Bilder (angesehen, in `shots/`)
`oval_ganz_1.png` ganzes Oval (Paket `s10`, nur Kamera anders), `e1_01.png` Start, `e1_02.png` Rennen, `e1.png` Bilderbogen, `z1.png` Zeitfahren, `fs7.png` Kameraflug.

## Aufgeräumt
`state.toml` per Prüfsumme wie vorher, `mmtrack.meinestrecke` unverändert, Testpakete entfernt, kein Spiel läuft. Keine verfolgte Datei geändert.

## Zielzeit und Geist (Nachtrag, 26.12.2026)
**Ja: Das Spiel nimmt eine neue `.TT` aus dem Paket, zeigt unsere Zielzeit, und der erzeugte Geist fährt auf dem Oval.** Skripte: `tt.py` (bauen), `zf.sh`/`zf.py` (fahren), `tt_alle.py` (37 Originale).
Bild: `shots/zielzeit.png`.

| Lauf (3 Runden) | Eintrag, Zielzeit | Ergebnis [G] |
|---|---|---|
| `zt1` ZF-Rennen, Paket `t1` | 1; 18,00 s | Geist fährt in Runde 1 die Linie ab (höchstens 5 daneben). Keine Zeile ZIEL, nur REKORD |
| `zt2` ZF-Turnier, `t1` | 0; 16,00 s | ZIEL 16,00; Runden 15,36 / 15,64 / 15,32 → „SEHR GUT!“ |
| `zt3` ZF-Turnier, `t2` (Geist unsichtbar, Datei 10 240 statt 51 200 Bytes) | 0; 16,00 s | wie `zt2`, in Runde 1 kein Geist; ab Runde 2 der eigene, sichtbar |
| `zt4` ZF-Turnier, `t3` | 0; 14,00 s | gleiche Runden → „ZU LANGSAM!“; der vorgegebene Geist bleibt in allen Runden |

**Zwei Untermodi, zwei Einträge:** ZF-Turnier (Bit 21 von `0x80065A14`) lädt Eintrag 0 und misst an der Zielzeit. ZF-Rennen lädt Eintrag 1, bewertet aber nur den
**gespeicherten Rekord** (`0x80065BB4` + 8·Strecke) [C, G]. Eine neue `.TT` ändert „Zu langsam!“ in ZF-Rennen also **nicht**. Der angezeigte Rekord
kommt von der Speicherkarte [G]. Ohne Rekord steht dort 0x7FFFFFFF, jede Runde wäre schneller [C].
Der eigene Geist ersetzt den vorgegebenen bei eigener Bestzeit; im ZF-Turnier nur, wenn sie auch unter der Zielzeit liegt (`0x800B7804`) [C, G].

### Aufbau
MUNG-Behälter mit 2 Blöcken, je ein Chunk (Typ 0, Anzahl 1). Nutzdaten 24 008 Bytes:

| Stelle | Inhalt |
|---|---|
| +0 u16 | Abspielzähler, beim Laden auf 0 gesetzt |
| +2 u16 | Zahl der Proben. **Zielzeit = Proben × 40 ms** (`0x800B7ED0`; Bildtakt 2 gemessen) |
| +4 u16 | 20000 in allen 37 Dateien |
| +6, Bits 0 / 1–3 / 4–7 | läuft gerade / Figurart (0 bei den meisten) / Figur (immer 0) |
| +7, Bits 0–3 | Kennung: 2 = immer sichtbar (alle Originale), 3 = Bit 79 je Probe entscheidet; andere → kein Geist |
| ab +8 | 10 Bytes je Probe, niederwertigstes Bit zuerst |
| Probe | x, y, −z je 13 Bit (÷ 8); Bodennormale 3 × 5 Bit (flach 16, 16, 0); Richtung 8 Bit (64 = +x); Bewegung 7 (Laufen 3); Bild 6 (0…7 im Kreis); 4 Bit (0); Bit 79 = unsichtbar |

- **Probe 0 liegt am Linienpunkt 0**, nicht am letzten Chunk-11-Eintrag: Der Geist startet erst beim Überfahren der Startlinie. An 7 Originalen verglichen [R].
- **Größe:** Kleinere Datei mit Nullen auf 51 200 auffüllen, geht [G]. Größer wird sie nie: 2400 Proben = 96 s passen in das Original.
- **Nutzdaten aber bei 24 008 Bytes lassen.** Ihre Größe begrenzt auch die Aufnahme des Spielers (2400 Proben, bei `t2` nur 401 [G]); längere eigene Runden würden abgeschnitten [C].
- **Unsichtbar mit Zielzeit ist einfach:** Kennung 3 und Bit 79 in jeder Probe. Wegschieben ist unnötig.

### Formel (37 Originale, nur gerechnet)
Länge = `distance` von Linienpunkt 0 in Chunk 9, Einheiten je Sekunde:

| Fahrzeugart | Dateien | Turnier: Median (Quartile; min–max) | Rennen: Median (Quartile; min–max) |
|---|---|---|---|
| zu Fuß | 31 | **1713** (1574–1918; 1309–3232) | 1464 (1311–1553; 1136–2459) |
| 1 RUNSL | 1 | 1898 | 1719 |
| 2 RIDE | 4 | 2598 (2315–3078) | 2175 (2082–2316) |
| 3 SKATE | 1 | 1777 | 1732 |

**Empfehlung: Zielzeit Turnier = Länge / 1700 (zu Fuß), auf 40 ms gerundet; Zeit für Rennen = Turnier × 1,18** (Median der 37; Quartile 1,14–1,28).
RIDE 2600; RUNSL 1900 und SKATE 1780 beruhen auf je einer Datei. Mit dem Median 1713 liegt die Hälfte der 31 Fußstrecken höchstens 8 % daneben, ein Viertel über 16 %
(SCALECTR 89 %). Für das Oval: 27 536 / 1700 = 16,20 s; meine Tastensteuerung fuhr 15,32 s. Da die Streuung groß ist, sollte der Wert im Editor änderbar sein.

### Wirkung außerhalb
- `.TT` wird nur im Zeitfahren geladen (`0x80028E78`) [C].
- **Bestzeiten und Fortschritt gehören zum Streckenplatz** [C]: Eine schnellere Runde auf der neuen Strecke überschreibt den Rekord der Originalstrecke im Speicher und mit dem
  nächsten Sichern auf der Karte. Ein geschaffter Turnierlauf zählt für die Originalstrecke. Das liegt am Platz, nicht an der `.TT`.
- Alle Läufe endeten vor dem Verlassen der Ergebnistafel. Die Speicherkarten sind per Prüfsumme gleich einer Kopie vom 25.12. (`saves/netplay`).

### Offen
- Alter Rekord in ZF-Rennen: hinnehmen, im Handbuch nennen oder eigene Speicherkarte für neue Strecken? Entscheidung nötig.
- Nicht gefahren: anderes Fahrzeug, andere Figur, Steigung (Bodennormale), Zeitfahren zu mehreren, Sichern nach dem Lauf, Strecken über 65 528 (Umlauf der 13 Bit).
- Die Bits „Figurart“ sind bei FLYONBEE 1, SK8BOARD 2, RAMPSTEP und TURBOTUR 3, JETSKI 4, sonst 0 [R]; ein falscher Wert ist nicht erprobt.
- Bedeutung der 20000 bei +4 nicht geklärt; übernommen.
