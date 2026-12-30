# Teil 17: Was hängt an der Originalstrecke? (Code und Daten)

Stand: fertig, 26.12.2026. Nur gelesen. **[C]** Code gelesen (Adresse), **[D]** Daten verglichen, **[A]** angenommen.
Skripte und Disassembly (mit aufgelösten Adressen): `code/` (`x.py ADR` = Verweise, `f.sh GAME adr n` = Listing, `dump.py`, `c10.py`, `c19.py`).

## 0. Das Wichtigste für den Testoval auf RATMAZE1
- **Leerer Chunk ist nicht gleich fehlender Chunk.** Der Lader `0x8003C570` prüft nach jedem Handler, ob dessen Rückgabe genau das Chunk-Ende ist,
  sonst `break` (`0x8003C748…75C`) **[C]**. Einen Chunk ganz weglassen ist immer erlaubt; der Handler läuft dann nicht, der Zeiger bleibt 0
  (Aufräumen `0x80028EF8`). Ob der **Leser** 0 verträgt, steht in der Tabelle.
- **Chunk 10 = große sichtbare Kachelflächen** (Zimmerboden, Tischplatte, Seitenschürzen). RATMAZE1 hat 6: Nr. 0 Zimmerboden (z 0), Nr. 1 die
  **Labyrinthplatte** (4719…15204, 5767…11010, z −4194), Nr. 2–5 ihre Schürzen. Das ist Originalgeometrie außerhalb von Chunk 0 und Typ-3-Ebene.
- **Chunk 1** = bewegliche Teile und Kameraflug. Nur dieser Chunk entscheidet, welche Module geladen werden. Typ 13 (Kameraflug) behalten, 3 × Typ 21 (Ratten) streichen.
- **Welcher Eintrag der `.GT`:** Modus (Bits 6–8 von `0x80065A10`) 0 und 1 → **Eintrag 1**, sonst Eintrag 0 (`0x80028DD0…DEC`, Maske in `0x8002B1BC`) **[C]**.

## 1. Chunk-Typen (Handlertabelle `0x800650AC`, gesetzt in `0x80028C70`) [C, soweit nicht anders vermerkt]
| Typ | Inhalt | an die alte Strecke gebunden? | neue Strecke |
|---|---|---|---|
| 13 | Baustempel, Handler `0x80029130` | nein | behalten, Anzahl muss 1 sein (`0x800291C8` break) |
| 0 | Abschnitte (Geometrie, Bäume, Zellen, Nachbarn) | ja, alles | neu bauen |
| 18 | genau 44 Fahr-Parameter, `0x80029910` | nein | behalten; Anzahl ≠ 44 → break; fehlt er, gilt die Standardtabelle `0x80065364` |
| 9 | Fahrlinie, Zellbyte 2 zeigt hinein | ja, Positionen | neu bauen |
| 4 | 64-Byte-Kacheln der feinen Fahrtrichtung, Leser `0x80029258` (Zellbyte 1 ≥ 0x10) | nur über Zellen | behalten (Kacheln enthalten keine Positionen) |
| 20 / 21 | Kacheln für Oberfläche / Material, Leser `0x80029330` / `0x800293AC` | nur über Zellen | behalten; Zeiger 0 beim Lesen → break, Index zu groß → 0 |
| 2 (zweimal) | Lichter, 24 Byte, `0x80029700` | keine Positionen gesehen | behalten |
| 6 | Sammelteile/Waffen, 16 Byte, Position + Typ | ja, Positionen | neu setzen oder weglassen (`0x80029AEC`, `0x80099D0C` prüfen auf 0) |
| 11 | Start- und Rücksetzpunkte | ja, Positionen, Knoten, Abschnitte | neu bauen; Eintrag 0 = Start, letzter = Zeitfahren (`0x800A324C`) |
| 5 | Rennkamera-Voreinstellungen, 8 Byte, Leser `0x80029428`, Index = Zellbyte 4 | nein | behalten, mindestens 1 Eintrag (Zeiger 0 → break; Start liest den letzten, `0x800A32FC`) |
| 22 | 8 Byte, kein Handler | wird nicht gelesen | egal |
| 10 | große Kachelflächen (Zimmerboden, Tischplatte, Schürzen) | ja, Positionen | siehe unten; nicht mit Anzahl 0 schreiben, sondern weglassen (FROZENPO hat keinen) |
| 12 | Modelle der beweglichen Teile, `0x80023870` | nur Objekte | weglassen, wenn kein Objekt sie braucht |
| 15 | Bahnen der beweglichen Teile, höchstens 7 (`0x800282C4`) | ja, Positionen | weglassen, wenn kein Objekt sie braucht |
| 19 | Bahnen des Kameraflugs, höchstens 3 (`0x80028324`) | ja, Positionen | neu bauen oder verschieben; Typ-13-Objekt braucht seine Bahn |
| 14 | Materialien, 16 Byte, `0x8002A678`, ohne Bereichsprüfung | nein | behalten |
| -3 | Klangtabelle {Versatz, Rate} | nein | behalten |
| 1 | Objektliste, Satz {u16 Typ, u16 Größe, Daten} | ja | auf Typ 13 kürzen |

## 4. Harte Grenzen
| Was | Grenze | Beleg |
|---|---|---|
| Fahrlinie (9) | 255 Knoten | Zellbyte 2 ist u8, 0xFF = keiner [C] |
| Modelle (12) | 13 Plätze: Feld ab `0x800702E4`, Schritt 0x268, nächste benutzte Adresse `0x80072330` | [C, Feldende A] |
| sichtbare Einträge je Bild | 1024 über alle Abschnitte, der Rest wird still nicht gezeichnet | `0x80028078`, Feld `0x800750D4…0x800760D4` [C] |
| Rücksetzpunkte (11) | 255 | Anzahl als u8 gespeichert, `0x8002A478` [C] |
| Abschnitte (0) | im Lader keine; größte Originalstrecke hat 55 (LASER) | [C] Lader, [D] 41 Strecken |
| Bahnen 15 / 19 | 7 / 3 | `0x800282C4`, `0x80028324` [C] |
| verschiedene Module | 5 | `0x8002A98C` [C] |
| Objekttyp | 1..0x43 | `0x8002A8E0`, `0x800B923C` [C] |
| Lichter | 3 gerichtete je Chunk | `0x800297D4`, `0x800297F4` [C] |
| Baumsuche | 1000 Knoten je Suche | `0x80086990` [C, aus NOTES] |
| Punkte/Positionen | s16 | [C, aus NOTES] |
| Zeitfahr-Geist | Position je 13 Bit in 8er-Schritten: x, y in 0…65528, z in −65528…0, sonst Umlauf (RAMPSTEP z > 0 und BATHROOM y < 0 laufen im Original um) | `0x800B7950…`, `0x800B7B70…` [C], 37 `.TT` [D] |
| Speicher | Datenblock + erlaubtes Wachstum, siehe Vorlagen | `tools/mmtrack/limits.py` |

Größte Werte der 41 Originale (Eintrag 0) [D]: Abschnitte 55, Knoten 50, Chunk 11 36, Chunk 20 283, Chunk 21 50, Chunk 4 111, Chunk 5 124, Chunk 6 30,
Chunk 10 16, Chunk 12 11, Chunk 14 25, Chunk 15 4, Chunk 19 3, Chunk −3 98, Chunk 1 167. Kleinste: Knoten 2 und Chunk 11 2 (BONUS1–4).

## 2. Bewegliches, Sammelteile, Auslöser, Texturen, Klang, Kamera
- **Objekte = Chunk 1**, erzeugt in `0x800B91F8` über die Tabelle `0x800BF9C8` (40 Byte je Typ). Anzahl 0 ist erlaubt [C]. Beide Einträge haben auf allen
  41 Strecken denselben Chunk 1 [D]. Liste je Strecke: `python3 code/obj.py`.
- Objektdaten halten **Weltpositionen**, Nummern von Modellen (12), Bahnen (15), Klängen (−3), dazu bei Texturanimationen **VRAM-Rechtecke** [D].
  Keine Abschnittsnummer erkannt; die Module habe ich nicht vollständig gelesen [A].
- **Texturanimation:** Typen 14, 17, 32, 36 in GAME.BIN (bauen Grafikbefehle) [C]; in ihren Daten stehen VRAM-Rechtecke [D]. Ob eine Kachel animiert ist,
  hängt also am Bildplatz, nicht an der Geometrie: Diese Objekte dürfen bleiben, wenn die Kacheln weiter benutzt werden.
- **Klangquellen:** Typ 50 {x, y, z, Klang, Lautstärke/Reichweite}, `0x800BB550` → `0x8004542C` [C, Feldnamen A]. 38 Stück auf 17 Strecken [D]. Entfernen oder verschieben.
- **Typ 65 = Hintergrundfarbe** {r, g, b}, `0x800BD460` → `0x80048864` (die Renninitialisierung setzt dort 0,0,0) [C, Bedeutung A]. **Behalten**; vorhanden auf FIGEIGHT,
  FLYONBEE, FROZENPO, JETSKI, NURSERY, ROLLERCO, RUNONCAR, SCAFFOLD, SCALECTR [D].
- **Typ 51** tut nichts (`0x800BB538` gibt nur das Satzende zurück) [C].
- **Sammelteile (6):** Ohne Waffenoption (Bit 0x400 in `0x80065DA8`) wird die Anzahl auf 0 gesetzt, außer in Modus 4 (`0x80029B04…B40`); in Modus 3 gibt es keine (`0x80099D28`) [C].
  Berührungsradius 0xA3 (`0x80029D48`). BONUS1–4 haben 30 Stück vom Typ 4 [D].
- **Kameraflug = Typ 13 + Chunk 19.** Er läuft beim Warten vor dem Rennen und nach dem Rennen, ausgelöst durch Ereignis 0x16 an Nummer 1000 (`0x8009BB08`, `0x800A3A4C`).
  Fehlt das Objekt, liefert `0x80025328` 0 Empfänger; keine der beiden Stellen wartet auf den Flug, also kein Hänger [C]. Fehlt nur die Bahn, liest `0x800B8744` über Zeiger 0.
  Entweder **beides** behalten (Schlüsselpunkte neu) oder **beides** weglassen. Der Schlusspunkt des Ziels ist auf RATMAZE1 genau der Startpunkt (9294, 10240, −4194) [D].
- **Rennkamera:** folgt dem Fahrer mit Voreinstellung aus Chunk 5 über Zellbyte 4; keine Kamerapositionen in der Datei [C].
- **Zeitfahr-Geist:** `.TT` enthält aufgezeichnete **Positionen** auf der alten Strecke (erste Probe liegt bei allen 37 Dateien nahe dem letzten Chunk-11-Punkt oder kurz dahinter) [D].
  Er fährt auf der neuen Strecke durch die Luft. Aus der Zahl der Proben (u16 bei +2 der Daten) entsteht zugleich die Zielzeit (`0x800B7ED0…F08`) [C]. Bei 0 Proben erscheint kein Geist
  (`0x800B76B0`), aber auch die Zielzeit wird 0 [C].

## 3. Code je Strecke
- **Module** (`DOB_BIN.MNG`) hängen allein an den Objekttypen in Chunk 1 (Tabelle s8 `0x800655A8`), nicht an der Streckennummer [C]. Chunk 1 leeren = kein Modul.
- Direkte Leser von Chunk 11 in Modulen: Typ 48 (CONSOLE, `DOB16 0x800CBAB8`), Typ 52 (TRAIN2, `DOB21 0x800CA190`); Rundenlänge: Typ 56 (FLYONBEE, `DOB24 0x800C98F0`) [C].
- Verzweigungen auf die **wirksame Streckennummer** (`0x8002FCA0`), die bleiben, auch wenn alle Chunks neu sind [C]:

| Nr. | Strecke | Stelle | Wirkung |
|---|---|---|---|
| 12 | CONSOLE | `0x80028E44`, `0x800A17C4`, `0x800A2E9C`, PRERACE `0x800C1D5C` | lädt `RETRO.MNG`, eigene Anzeige |
| 17 | FROZENPO | `0x80092144` | ein Effekt am Fahrer entfällt |
| 23 | FLUME | `0x800A1F08` | Fahrerzustand am Start wird anders gesetzt |
| 33–36 | JAP, TURBOTUR, TRAIN2, RATMAZE2 | `0x8002F340` | Modus 0: nur Menschen, keine Computerfahrer |
| alle | | `0x8002E9C8` | Stufe der Computerfahrer: Nr. 0–3 → 0, 4–11 → 1, 12–19 → 2, 20–27 → 3, 28–31 → 4, ab 32 → 0 |
| alle | | `0x800A480C`, Tabelle `0x800BE45C` | Musik |
| alle | | Tabelle `0x8006581C`, Byte +8 | unteres Halbbyte Fahrzeug (0 Fuß, 1 RUNSL, 2 RIDE, 3 SKATE), oberes Thema |
| alle | | RESULTS `0x800C3AA0…`, `0x8002EBD0` | Bestzeiten und Freischaltungen: neue Strecke schreibt in die Werte der Originalstrecke |

## 5. Modi (Bits 6–8 von `0x80065A10`, gesetzt in `0x8002F180`) [C; Namen A]
| Modus | Eintrag | Fahrer | Runden | Besonderes |
|---|---|---|---|---|
| 0 (Vs) | 1 | Menschen, sonst mit Computerfahrern aufgefüllt | 15 im Feld (kein Rundenrennen); mit genau 2 Fahrern die Option | Farbteile 0xC–0x15 bleiben |
| 1 (Team) | 1 | nur Menschen | 15 im Feld | Startplatz nach Team |
| 2 (Rennen) | 0 | 5; mit Bit 3 von `0x80065A18` 8; mehrere Menschen: nur diese | 3; mehrere Menschen: 15 im Feld | |
| 3 (Zeitfahren) | 0 | Menschen | 3 allein, sonst 1 | Start am **letzten** Chunk-11-Eintrag; `.TT` |
| 4 (Herausforderung) | 0 | 1 | 15 im Feld | Sammelteile immer an |

- Beide Einträge neu schreiben. Auf 21 Strecken unterscheidet sich Chunk 0, auf 4 Chunk 10, Chunk 13 fast immer; alles Übrige ist gleich [D]. Derselbe Inhalt in beiden Einträgen ist also möglich.
- **Startplätze:** aus **einem** Chunk-11-Eintrag, Byte +0xF wählt eine von 6 Anordnungen zu 8 Plätzen (`0x8006544C`, Versatz quer/längs; Längsmaß × 1,5 bei Fahrzeugart 1, 3, 4, `0x80065578`):
  0 = hintereinander bis −1124; 1 = zwei Reihen ±80 bis −481; 2 = nebeneinander bis ±562; 3 = vier nebeneinander ±80, ±240 in zwei Reihen (0, −160); 4 und 5 = Keil.
  Eintrag 0 ist fast überall Art 3 (JETSKI 4, TRAIN1 1) [D]. **Nötig bei Art 3: rund 480 breit und 160 lang (240 bei Art 1, 3, 4 der Fahrzeuge) plus Rand, befahrbar.**
  Fahrer ohne Abschnitt unter sich → `break` (`0x800A1E70`); kein freier Platz nach 9 Versuchen → `break` (`0x800A1DC8`) [C].
- **Rücksetzpunkte:** Einträge nach Strecke (unterste 24 Bit von +0xC) aufsteigend sortiert; der letzte Eintrag wird beim Rücksetzen nicht benutzt (`0x8002A508`) [C]. Also mindestens Start + ein Zeitfahr-Eintrag.

## 6. Vorlagen
Platz = Datenblock + erlaubtes Wachstum − behaltene Chunks (alles außer 0, 1, 6, 9, 10, 11, 12, 15), 2-MB-Grenze, mit `code/platz.py` gerechnet [D].

**Gut:** SLICDICE (459 692), TOYSWEEP (457 984), DIY (452 232): nur Typ 13, kein Modul, zu Fuß, viele Kacheln. RATMAZE1 (463 196): einfach, aber nur 3 Materialien, 14 + 2 Kacheln,
7 Klänge; 3 Ratten streichen. SK8BOARD (516 616): nur Typ 13, Skateboard, keine Sammelteile. Für Fahrzeuge: TURBOTUR (599 964; aber Nr. 34 ohne Computerfahrer in Modus 0), RAMPSTEP (592 688).

**Schlecht:** CONSOLE (Sonderweg Nr. 12, Module lesen Chunk 11, 400 448), FLUME (Sonderweg Nr. 23, 387 940), FROZENPO (163 Objekte Typ 53, Sonderweg Nr. 17), FLYONBEE (Flugstrecke),
TRAIN2 (Modul liest Chunk 11, Nr. 35 ohne Computerfahrer in Modus 0), BONUS1–4 (2 Knoten, eigener Modus).

## 7. Offene Fragen (nur im Spiel zu klären)
1. Läuft ein Rennen ohne die Chunks 12, 15 und mit Chunk 1 nur aus Typ 13? Ohne Chunk 12 oder 15 gibt es Originale, `malloc(0)` bei Anzahl 0 ist ungeprüft: weglassen statt 0.
2. Ohne Typ 13 und Chunk 19: Bleibt das Bild vor dem Rennen stehen oder ist nur kein Flug da?
3. Was zeigt der Hintergrund, wenn Chunk 10 ganz fehlt (FROZENPO hat zusätzlich Typ 65)?
4. `.TT`: Geist verschieben, ersetzen oder abschalten? Was macht die Zielzeit 0?
5. Reichen 1024 sichtbare Einträge bei wenigen großen Abschnitten mit weitem Blick?
6. Fahren die Computerfahrer eine Linie, die ganz neu gebaut ist?
7. Kleinste brauchbare Rundenlänge und Knotenzahl im Rennen (Originale mit Rennen: mindestens 14 Knoten, RATMAZE1).
