# Teil 13 – Oberflächentypen (Forschung, 2026-12-22)

Nur Analyse (Disc-Daten + Disassembly von `.superpowers/tools/exe.bin` / `game.bin`, GAME.BIN ab
`0x80084B40`). Kein Spiel gestartet, nichts Getracktes geändert. Skripte: `teil13-skripte/`
(`mdx.py` Disassembler/Aufrufer-Suche, `scan.py` Lade/Speicher-Offsets, `survey.py`/`cells.py`
Disc-Auswertung). Kennzeichnung: **belegt** = Code und/oder Daten zeigen es; **Vermutung** = Deutung.

## 0. Kurzfassung

Das Spiel kennt **zwei** Oberflächen-Kennungen je Bodenstelle, beide 6 Bit:

| Name hier | Herkunft | Ablage im Fahrer | Wirkung (Kurz) |
|---|---|---|---|
| **A „Spezialtyp“** | Polygon `+0x1E` Bits 0–5 · sonst Ebenen-/Objektbyte · sonst Raster-Muster (Chunk 20) | `+0x374` | Sprungtabelle mit 64 Einträgen: tödliche Zonen (mit Unfallart), Sprungfedern, Schanzen, Sonderfälle (3/6/31/49), Zeichen-Reihenfolge |
| **B „Material“** | Polygon `+0x1E` Bits 6–11 · sonst Raster-Muster (Chunk 21) | `+0x375` (+ `+0x376`, `+0x377`) | Index in **Chunk 14** (Materialtabelle je Strecke, 16 B/Eintrag): Faktoren für Fahrwerte, Rollgeräusch + Lautstärke, Abprall, Spurfarbe, „nachwirkendes“ Material (3 s) |

Wichtigster Befund: Das Feld liegt bei **allen** Polygonarten an Satz-Offset **`+0x1E`**
(belegt). Bei Dreiecken ist das das u16 hinter der Normalen (= heutiges `Poly.surface_flags`), bei
Vierecken aber das **Pad der 4. Ecke** – das heutige `surface_flags` liest bei Vierecken `+0x26`
(immer 0, vom Spiel für die Oberfläche nicht gelesen). Die NOTES-Aussage „Vierecke immer 0“ ist
damit ein Artefakt des falschen Offsets: alle 237 771 Polygone haben in `+0x1E` das Muster `0xC000 | B<<6 | A`.

Machbarkeit für den Editor: **gut** für Polygonböden (2 Bitfelder in vorhandenen Sätzen, keine
Größenänderung); **mittel** für Ebenen-Böden (Raster `+0xB8` + Muster-Chunks 20/21); neue
Materialien = Chunk 14 verlängern (Geräusch-IDs müssen in der Sound-Bank der Strecke liegen).

## 1. Wo die Oberfläche in den Streckendaten liegt

### 1.1 Polygon-Feld `+0x1E` (belegt)

- Zugriff im Code nur über zwei Mini-Funktionen in GAME.BIN:
  - `0x80093DD0`: `lhu v0,0x1E(a0); andi v0,0x3F` → **A**
  - `0x80093DDC`: `lhu v0,0x1E(a0); srl 6; andi 0x3F` → **B**
  - Sonst greift kein Code mit `0x1E` und Maske auf Polygone zu (Scan aller `lh/lhu/lb/lbu 0x1E`, nur
    diese zwei plus Stack-/Fremdzugriffe).
- `a0` ist der Polygonzeiger aus dem Kantenbaum: `0x8008A540–0x8008A558` setzt
  `phys+0x70` und `phys+0x74` = Polygonbasis (`0x800C10E0`) + Treffer`+0x34`·4 (Blattwert des
  Baums, siehe NOTES „Wandkollision: Code“). `phys` = Fahrer`+0x184`, also Fahrer`+0x1F4/+0x1F8`.
- Satz-Layout: Ecken je 8 B (`x,y,z,pad`), Dreieck → Ecke 3 fehlt, `+0x18` Normale, `+0x1E` u16;
  Viereck → `+0x1E` ist das Pad der 4. Ecke, Normale ab `+0x20`, `+0x26` u16 (immer 0).
- Daten (alle 41 Strecken, Eintrag 0, `gt.Geometry`): u16 `+0x1E` hat bei **jedem** Polygon
  Bits 14–15 gesetzt, Bits 12–13 nie; `+0x26` bei allen 30 430 Vierecken 0. (belegt)
- Bits 14–15 (`0xC000`): kein Leser gefunden. Bedeutung offen.
- Konsistenz B ↔ Chunk 14: Auf jeder der 41 Strecken ist max(B) < Anzahl Chunk-14-Einträge (belegt).
- A-Werte auf Polygonen (gesamt): 0 (228 228), 1 (3247), 3 (228), 4 (12), 6 (155), 15 (299), 20 (80),
  24 (84), 25 (123), 33 (25), 35 (6), 36–43 (10–36 je), 45 (2258), 48 (113), 49 (539), 51 (302),
  53 (69), 59 (5), 60 (681), 61 (25), 62 (1122).
- B-Werte auf Polygonen: 0–23, je Strecke 0 … (Chunk-14-Anzahl − 1).

### 1.2 Zweites Raster je Sektion (Flächenraster, `+0xB0…+0xC2`) (belegt)

Funktion `0x800276AC(section, point, out)` (NOTES) liefert den 8-Byte-Zelleintrag und in `*out`
die 8×8-Unterposition. Aufrufer `0x80094010` schreibt Zelle → Fahrer`+0x2E0`, Unterposition →
`+0x36A`, Sektion steht in `+0x1F0`. Bedeutung der 8 Bytes:

| Byte | Leser | Bedeutung |
|---|---|---|
| 0 | `0x800296DC`, `0x8008FBC8`, `0x80029258` | Bit 0 → Rückgabe 2, Bit 1 → 1 (Rundenlogik? `0x8008E35C`, `0x8008FAB8`), **Bit 5 (0x20) → `0x800A1150(fahrer,0,0)` = Ausscheiden/Rücksetzen** (Code 0), Bits 2–4 Index in Tabelle `0x800652B8` |
| 1 | `0x80029258` | ≥ 0x10: Index (−0x10) in **Chunk 4** (64-B-Muster, 8×8) → Richtungswinkel (0…0xF00), genutzt in `0x8008E4C8` mit Sinus-Tabelle `0x80017CC0`. Bedeutung (Gefälle? Strömung?) offen |
| 2 | `0x8002963C`, `0x80029504` | Ideallinienknoten (×20 B in Chunk 9) – bestätigt die NOTES-Vermutung |
| 3 | `0x80093538`, `0x80093D50` | Index in **Chunk 20** (64-B-Muster) → **A** an der Unterposition |
| 4, 5 | – | kein Leser gefunden (offen) |
| 6 | `0x8008C8AC` | → Modell`+0x6F`, wenn kein Polygon unter dem Fahrer (sonst Polygon-Byte `+0x17`); Vermutung: Helligkeit/Schatten der Figur (nur Bild) |
| 7 | `0x800935FC`, `0x80093E64` | Index in **Chunk 21** (64-B-Muster) → **B** an der Unterposition |

- Chunk-Handler (Tabelle `0x800650AC`): Typ 4 `0x80029224` (64 B, Zeiger `0x800652B0`),
  Typ 20 `0x80029300` (64 B, `0x80065338`, Leser `0x80029330`), Typ 21 `0x8002937C` (64 B,
  `0x80065340`, Leser `0x800293AC`), Typ 14 `0x8002A648` (16 B, `0x800655A0`, Leser `0x8002A678`
  **ohne Bereichsprüfung**). Alle belegt per Disassembly.
- Alle Raster-Indizes (Byte 3, Byte 7) liegen auf allen Strecken im Bereich der Chunks 20/21 (belegt).

### 1.3 Objekte (belegt im Code, Bedeutung teils Vermutung)

Physik `0x8008746C` schreibt beim Kontakt mit Objekten nach `phys+0x88/+0x89` (= Fahrer
`+0x20C`/`+0x20D`) und den Kontakttyp nach `phys+0x8C` (= `+0x210`):
- Typ 3 (Bodenebene): Byte `+0x30` → `+0x20C` (`0x80089950`). Werte auf der Disc 0–4 (u32 `+0x30`).
- Typ 2 (unendliche Ebene): Byte `+0x0C` → `+0x20C` (`0x80089CA0`).
- Typ 5: `+0x0E` → `+0x20C`, `+0x0F` → `+0x20D` (`0x80089F60–0x80089F94`).
- Typ 4: dasselbe (`0x8008A0EC–0x8008A11C`). Werte: `+0x0E` 0–15/255, `+0x0F` 0/1/45/60/255.
- Typ 3 trägt bei 36 Ebenen `+0x0E/+0x0F` = `FF FF` (Leser für Typ 3 nicht gefunden, offen).
- `+0x20D` ist ein A-Ersatz (Priorität 3, s. u.), `+0x20C` ein B-Ersatz nur für `+0x376`.

### 1.4 Chunk 14 = Materialtabelle (belegt Aufbau/Leser, Deutung teils Vermutung)

16 B je Eintrag, Index = B. Leser (alle über `0x8002A678`):

| Byte | Werte auf Disc | Leser | Wirkung |
|---|---|---|---|
| 0–3 | fortlaufende IDs, oft `n+1…n+4` | nicht gefunden | Vermutung: weitere Geräusch-IDs (Bank wie Byte 4) |
| 4 | ID oder FF | `0x8008FEA4`, `0x800901C0`, `0x800A68B8`, `0x800A6CC4`, `0x800AB504` | Geräusch-ID für `0x8004542C` (Bank-Zeiger `0x80065288`); FF = kein Geräusch (belegt: Aufruf mit Bank, Fahrer, ID) |
| 5 | immer FF | – | offen |
| 6 | 5a 64 6e 78 7f **80** 8a 8c c8 e1 fa ff | `0x800933xx`, `0x8008C784`, `0x800974B8` | Faktor b/128 auf Fahrer`+0x12C→+0x128` und `+0x148→+0x144` (FF = unverändert). Welche Fahrgröße (Tempo, Beschleunigung, Grip) ist offen |
| 7 | **80** 96 a0 c8 fa | `0x80093398` | Faktor (256−b)/128 auf `+0x11C→+0x114` (FF = unverändert) |
| 8 | **80**, 19 (4×) | `0x80088A3C` u. a. (6 Stellen im Kontaktcode, B des Polygons `+0x78`) | Faktor in Reflexionsrechnung (`0x1000 + b·16`) – Vermutung: Abprall/Härte |
| 9 | FF, 64, 96, c8 | nicht gefunden | offen |
| 10 (0xA) | FF, c8 | dieselben Stellen wie Byte 4 | Lautstärke (`<<6`) des Geräuschs (belegt als Argument) |
| 11 | FF | – | offen |
| 12–14 | RGB, z. B. `50 38 28`, `c4 c4 c6`, `9f 00 00` | `0x800A5B1C` (über Effektobjekt `+0x104`) → `0x8003AA38` | Farbe eines Effekts (Vermutung: Reifenspur/Fußabdruck; Werte wie Schlamm, Weiß, Rot) |
| 15 | FF, 00, 02 | `0x800933D8`, `0x80097A48` | ≠FF: Material bleibt 3000 Zeiteinheiten „an der Figur“ (`+0x377`, Bit 9 in `+0x320`, Ende über `+0x400`) und erzeugt Spurobjekte (`0x80090C38`, Lebensdauer 1000). Vermutung: Schlamm-/Farbspuren |

41 Strecken, 556 Einträge, 347 verschiedene. Eintrag-„Leer“ `ff ff ff ff ff ff 80 80 80 ff ff ff 00 00 00 ff`
kommt auf allen Strecken vor (meist Index 0). Abweichende Einträge siehe Anhang B.

## 2. Code, der die Werte liest

### 2.1 Bestimmung von A und B je Bild (belegt)

`0x80093470` (Aufruf aus `0x800984F4`, dann `0x80093FD4`, `0x80092EBC`, `0x800932D4`, `0x80093688`);
Zwillingsfunktionen um `0x80093C90` (nur A, Anfang nicht exakt bestimmt) und `0x80093DF0` (nur B).

A (`+0x374`), erste Quelle ≠ 0 gewinnt:
1. wenn `+0x210` ≠ 0: Polygon `+0x1FC` → A
2. Polygon `+0x1F4` (Boden unter dem Fahrer) → A
3. Byte `+0x20D` (Objekt-Ersatz)
4. Raster: Chunk 20[Zelle.Byte3][Unterposition], nur wenn Sektion, Zelle da und Bit 4 von `+0x31C` frei
5. wenn `+0x210`: A von Polygon `+0x1FC`, aber nur die Werte 0x30 oder 0x1E

B (`+0x375`), nur wenn Bit 3 von `+0x31C` gesetzt (Vermutung: „Bodenkontakt“):
Polygon `+0x1F4` → B, sonst Raster Chunk 21[Zelle.Byte7][Unterposition].
`+0x376` = (wenn `+0x210`) B von Polygon `+0x1FC`, sonst `+0x20C`, sonst B.

### 2.2 A-Sprungtabelle `0x80085268` in `0x80092EBC` (belegt, Wirkung teils Vermutung)

Vorher: bei Zustand 0x15/0x16 der Zustandsmaschine (`0x80053360/88`) keine Auswertung. A ≥ 0x40 → nichts.

| A | Bedingung | Aktion |
|---|---|---|
| 1, 15, 51, 53 | `+0x17C` ∈ {1, 8} oder Bodenkontakt | `0x800A1150(f, Code)`; Code: 1→0, 15→12, 51→5, 53→6; setzt `+0x31C` Bit 15 |
| 11 | immer | Code 1 |
| 20 | `0x800A2D88(f)` und Bodenkontakt | Code 3 |
| 44, 52, 54, 63 | wie 1 … | Code 44→0, 52→5, 54→6, 63→1; sonst (Luft) und `+0x320` Bit 7 frei → Code 3 |
| 30 | `+0x210` ≠ 0 | Code 13 |
| 48 | `+0x210` und Polygon `+0x1FC`.A = 48 | Code 7 |
| 33 / 34 / 8, 35 | `(+0x31C & 0x88) == 0x88` | `0x80039204(f,6)`, `+0x35C` = −0x3C0 / −0x640 / −0xA00 (Vermutung: Sprungfeder, 3 Stärken) |
| 45 / 46 / 47 | Tempo `+0x120` ≥ 0x334 | `0x80039204(f,6)`, `+0x35C` = −Tempo·0,5 / ·0,75 / ·1,0 (Vermutung: Schanze) |
| 32 | – | `+0x36F` = `0x8004A09C()` (Zeitwert?) |
| übrige | – | nichts in dieser Funktion |

`0x800A1150`: speichert Code in `+0x3B4`, schaltet Zustandsmaschine (`0x800532A0`, Zustand 10 bei
Code 3, sonst 9). `0x80093AF8` wählt danach per Tabelle `0x800853C0` einen Effekt für
`0x800AB908`: Code 0/1→1, 3→9, 4→10, 5→8, 6→11, 7→13, 8→15, 10→12, 13→14, 12→Sonderweg
(`0x800965E0` am Ort, Dauer 900). (belegt) Deutung „Ausscheiden mit Unfallart (Platschen,
Feuer, …) und Neustart“: Vermutung, passt zur Verteilung (A 53 auf BARBEQUE = Grill, A 1 auf
fast allen Strecken, A 20 nur BATHROOM, A 15 nur STUDENT).

Weitere A-Leser (belegt Vergleich, Wirkung offen):
- A = 3: `0x8008C050`, `0x8008C0B8`, `0x8008C14C`, `0x800903EC`, `0x80090A54`, `0x800984AC`,
  `0x800B0E54`; A = 6: `0x80086888`, `0x80097E80`, `0x800984AC`. Mehrere Physikblöcke werden
  übersprungen; Vermutung: Wasser/Tiefe (A 3 auf BARBEQUE, DOMESTIC, FLUME, RESTAURA, WARGAME;
  A 6 auf GREENHOU, TURBOTUR, WEBWARS).
- A = 31 (`0x8008E4A4`): zusammen mit `+0x36F` und Chunk-4-Richtung. A = 49 (`0x80097360`,
  `0x800A1F14/48`, nur FLUME 539×): Vermutung Strömung der Wasserrinne.
- A 0x18/0x19/0x3B–0x3E (`0x8008C8E8`): Wert ±4/±8/±16 an `0x80027138` (Modell `+0x30C`).
  Vermutung: Zeichen-Reihenfolge der Figur (nur Bild), passt zu den häufigen A 60/62 auf Deko.
- `0x80094594`: dieselbe A→Code-Abbildung (für `0x800B0D40`).

### 2.3 Material-Leser (belegt)

`0x800932D4`: liest Chunk 14 für B (`+0x375`) → Byte 6/7/15 (s. Tabelle 1.4).
`0x8008FE50`: B aus `+0x376` → Byte 4/10 → Rollgeräusch (`0x8004542C`). Physik-Kontakt
(`0x80088A1C`, `0x8008AE2C`, `0x8008B0DC`, `0x8008B500`, `0x8008B700`, `0x8008B9BC`): B des
Polygons `+0x78` → Byte 8.

## 3. Fahrzeug-/Figurabhängigkeit, Netplay

- Material wirkt als **Faktor auf fahrerspezifische Werte** (`+0x12C`, `+0x148`, `+0x11C` → abgeleitete
  Felder). Das Material ist für alle gleich, die Wirkung skaliert mit den Werten der Figur/des
  Fahrzeugs (belegt: Multiplikation; welche Figur welche Grundwerte hat: offen).
- Tödliche A-Werte prüfen `+0x17C` ∈ {1, 8} oder Bodenkontakt; Sprungfedern prüfen Bits in
  `+0x31C`. Damit hängt die Wirkung vom Bewegungszustand ab (belegt), ob `+0x17C` ein Fahrzeugtyp
  (RUN/RUNSL/RIDE/SKATE) oder ein Zustand ist: offen.
- Netplay: A und B ändern Spiellogik (Ausscheiden, Sprünge, Fahrwerte) → strikt Teil des
  Streckeninhalts. Da alles aus der `.GT` kommt, ist es über den vorhandenen Paketabgleich
  („LAN content differs between peers“) schon für alle gleich erzwungen. Nur-Bild-Anteile
  (Byte 6 der Zelle / Polygon `+0x17`, A 0x18–0x3E-Ordnung, Spurfarbe) laufen trotzdem in der
  Simulation und dürfen nicht pro Spieler abweichen (sie stecken in derselben Datei).
- `0x8002A678` prüft den Index nicht: Ein B ≥ Chunk-14-Anzahl liest fremden Speicher →
  nichtdeterministisch über Builds/Heap-Lagen. Der Editor muss B < Anzahl erzwingen.

## 4. Offen und Experimente

Offen: Bits 14–15 von `+0x1E`; Byte 4/5/9/11 der Zelle bzw. Byte 0–3/5/9/11 von Chunk 14;
Bedeutung der Faktorziele `+0x128/+0x144/+0x114`; A 3/6/31/49 genau; welche Unfallart welcher
Code ist; wer `+0x1FC` schreibt (Kontakt „zweites Polygon“, nur `sw 0` gefunden); Lage von
`+0x17C`/`+0x31C`-Bits; Typ-3-Ebenen mit `+0xE/+0xF = FF`.

Experimente (Debug-Server, `read_ram`/Schreiben, Mods; nicht ausgeführt):
1. **Beobachten:** Fahrer-Slot finden, je Bild `+0x374/+0x375/+0x376/+0x377`, `+0x2E0`,
   `+0x36A`, `+0x1F4`, `+0x17C`, `+0x31C`, `+0x120` mitschreiben; RATMAZE1 geradeaus über die
   Kante (A 1/44 im Raster erwartet) und BARBEQUE über den Grill (A 53) fahren. Erwartung:
   A springt vor dem Ausscheiden, `+0x3B4` = Code.
2. **Material-Faktor (RAM-Patch, wirkt live, weil `0x8002A678` den Zeiger `0x800655A0` jedes Mal
   liest):** auf RATMAZE1 Chunk-14-Eintrag 0/1 Byte 6 auf 0x40 bzw. 0xC0 setzen, Gas geradeaus,
   Zeit bis zur Endwand und `+0x128/+0x144` vergleichen. Danach Byte 7.
3. **Mod-Test A (Polygon):** in einer `.GT` die Bodenpolygone eines Streckenstücks mit A = 45
   (Schanze), A = 35 (Feder), A = 1 (tödlich) versehen (nur `+0x1E` Bits 0–5), je Lauf
   Verhalten + `+0x35C`/`+0x3B4` messen. Für Ebenen-Böden (RATMAZE1) stattdessen Chunk-20-Muster
   des Zellindex überschreiben.
4. **Mod-Test B:** B eines Bodenstücks auf einen vorhandenen Eintrag mit Byte 15 ≠ FF und Farbe
   (z. B. GREENHOU #9 Schlamm `50 38 28`) umbiegen → Spuren/Farbe prüfen (Bildvergleich).
5. **Geräusch:** Chunk-14 Byte 4 auf FF bzw. andere ID → Rollgeräusch hörbar/stumm (Audio-Dump).
6. **Zellbyte 0 Bit 5:** in RATMAZE1 eine Zelle mitten auf der Strecke mit 0x20 markieren →
   Ausscheiden mit Code 0 erwartet.
7. **Netplay-Gegenprobe:** Mod aus 3. mit 2 Peers, desync 0 prüfen.

## 5. Vorschlag Editor

- Polygonböden: `track.json` je Fläche `surface: {special: A, material: B}`; in Blender als
  Material-Eigenschaft oder Flächen-Attribut. Schreiben = `+0x1E` Bits 0–5 / 6–11, Bits 14–15
  erhalten. **`gt.Poly.surface_flags` muss dafür bei Vierecken `+0x1E` lesen** (heute `+0x26`).
- Nur belegte A-Werte anbieten (0, tödlich-Varianten, Federn 33/34/35, Schanzen 45/46/47) und
  erst nach Experiment 3 freischalten.
- B: Auswahl aus den Chunk-14-Einträgen der Grundstrecke (mit Faktor/Geräusch angezeigt);
  neue Einträge erst nach Experiment 2/5.
- Ebenen-Böden: Raster `+0xB8` + Chunks 20/21 (8×8-Muster je Zelle) – späterer Teil.

## Anhang A – je Strecke (Eintrag 0)

A/B auf Polygonen aus `+0x1E`; Raster-A/B = Werte der Muster aus Chunk 20/21, gezählt je
Teilzelle (8×8 je Zelle) über alle Zellen.

| Strecke | Polygone | A≠0 auf Polygonen (Wert:Anzahl) | B-Werte Polygone | Raster-A (Teilzellen, ≠0) | Raster-B (Teilzellen) | Chunk 14 Einträge |
|---|---|---|---|---|---|---|
| BARBEQUE | 6086 | 1:160 3:17 45:166 53:47 60:62 62:96 | 0–15 | 1:45632 24:306 34:203 35:107 44:19840 59:211 60:787 61:300 | 0:44421 1:97322 2:100915 3:208 4:3854 | 16 |
| BATH | 6190 | 45:188 | 0–17 | 52:3200 59:55 60:99 61:17 62:38 | 0:88390 1:1850 | 19 |
| BATHROOM | 5868 | 1:210 20:80 | 0–17 | 1:1719 24:48 33:66 34:74 44:512 59:191 60:1 61:343 62:238 | 0:43392 1:18944 | 18 |
| BONUS1 | 3323 | – | 0–3 | 1:1920 36:64 37:64 38:64 39:64 44:19456 59:856 60:56 | 0:27008 1:6144 | 4 |
| BONUS2 | 3484 | – | 0–3 | 1:2048 36:64 37:64 38:64 39:64 44:19456 59:746 60:62 | 0:27008 1:6144 | 4 |
| BONUS3 | 3082 | – | 0–3 | 1:2304 36:64 37:64 38:64 39:64 44:19456 59:710 60:28 | 0:27008 1:6144 | 4 |
| BONUS4 | 3283 | – | 0–3 | 1:1664 36:64 37:64 38:64 39:64 44:19456 59:804 60:44 | 0:27008 1:6144 | 4 |
| CONSOLE | 6298 | 1:59 36:10 37:10 38:10 39:10 45:22 | 0–18 | 1:3452 8:213 11:389 24:298 25:704 34:316 35:64 59:109 60:1809 61:156 62:1408 | 0:73920 1:54572 3:419 4:49 | 23 |
| CROQUET | 7468 | 62:154 | 0–15 | 1:4021 62:87 | 0:11136 1:3712 2:48895 3:1280 4:23681 5:5504 6:9792 | 16 |
| DARKROOM | 4907 | 45:24 | 0–12 | 24:188 25:114 34:64 36:134 44:96000 59:199 61:86 62:130 | 0:46208 1:190464 | 13 |
| DIY | 5948 | 1:232 45:493 51:11 60:17 | 0–17 | 1:24320 24:277 33:8 34:8 35:69 61:65 | 0:145728 1:72 2:56 | 18 |
| DOMESTIC | 6906 | 1:173 3:33 4:12 51:86 61:2 62:84 | 0–20 | 1:400 11:832 24:21 33:72 34:72 35:243 44:31210 59:219 60:824 61:291 62:451 63:31 | 0:124736 1:14848 | 22 |
| FIGEIGHT | 6135 | 45:4 53:22 61:22 62:23 | 0–20 | 1:21204 24:960 25:147 34:130 35:78 59:34 60:5 61:679 62:700 | 0:96128 1:12288 2:54976 | 21 |
| FLUME | 5713 | 1:59 3:48 45:14 49:539 62:153 | 0–16 | 1:19939 24:568 25:400 44:1600 61:1698 62:2637 | 0:170496 1:4992 2:14208 | 17 |
| FLYONBEE | 6858 | 1:150 24:68 62:18 | 0–7 | 1:8192 | 0:200512 | 8 |
| FROZENPO | 6381 | 45:56 51:38 | 0–7 | 1:13440 33:69 34:7 35:14 60:89 61:8 | 0:160384 | 8 |
| GREENHOU | 7566 | 1:445 6:25 60:52 62:18 | 0–12 | 1:39518 2:282 34:76 35:60 44:4 59:54 60:50 61:335 62:195 | 0:93184 | 13 |
| HANDHURD | 5932 | 1:60 24:2 25:2 45:41 48:47 59:5 60:92 62:19 | 0–17 | 1:14848 25:229 34:179 35:1060 59:211 60:414 61:442 62:488 | 0:61248 1:1024 | 18 |
| JAP | 5453 | 62:40 | 0–8 | 1:25088 11:6720 24:235 25:89 34:219 35:128 36:814 44:15616 51:1344 62:2251 | 0:52224 1:13312 2:129984 3:1344 | 10 |
| JETSKI | 4698 | 1:14 45:52 | 0–2 | 1:4176 24:57 61:133 | 0:73984 1:130816 | 10 |
| KIDPARTY | 5758 | 45:104 62:56 | 0–19 | 1:17764 25:91 35:17 44:156 59:613 60:1189 61:348 62:162 | 0:70016 1:1920 2:10752 | 20 |
| LASER | 6394 | 1:12 25:121 33:25 45:151 62:85 | 0–9 | 1:25600 34:133 35:40 36:704 37:480 59:1151 60:80 61:85 62:119 | 0:87680 1:10240 | 10 |
| NURSERY | 5044 | 1:60 45:298 | 0–10 | 1:2340 24:188 25:1253 33:36 34:18 44:21924 45:48 46:48 61:172 62:525 | 0:53824 1:54208 2:14400 | 11 |
| OPERATIN | 7264 | 1:211 24:14 45:3 48:4 62:159 | 0–14 | 1:11301 24:238 34:44 35:67 36:1728 44:219 61:538 62:323 | 0:91776 | 15 |
| RAMPSTEP | 6573 | 48:7 51:8 | 0–16 | 1:26816 44:4288 59:219 60:134 61:1844 62:3084 | 0:51840 1:46080 2:50560 | 17 |
| RATMAZE1 | 3240 | – | 0–2 | 1:3328 44:1280 60:457 61:48 | 0:21120 1:12800 | 3 |
| RATMAZE2 | 4740 | – | 0–2 | 1:2816 36:128 37:128 38:128 39:192 40:128 41:128 42:128 43:128 44:14400 55:64 56:64 60:3068 | 0:41280 1:23296 | 3 |
| RESTAURA | 6400 | 1:147 3:64 48:5 51:16 62:95 | 0–14 | 1:18352 24:149 25:33 33:147 34:21 35:264 61:494 62:263 | 0:108288 | 15 |
| ROLLERCO | 6780 | 1:67 35:6 45:140 48:18 60:12 62:3 | 0–14 | 1:16933 24:226 25:34 35:50 59:11 60:576 61:501 62:856 | 0:16384 1:82816 | 15 |
| RUNONCAR | 7285 | 1:908 51:10 62:49 | 0–12 | 1:32576 24:30 35:45 59:28 61:9 62:85 | 0:182208 | 13 |
| SCAFFOLD | 4445 | – | 0–10 | 1:59072 36:207 37:2432 62:428 | 0:138432 | 12 |
| SCALECTR | 6110 | 38:17 39:26 40:15 41:18 42:36 43:18 45:23 | 0–13 | 1:10498 24:820 25:448 33:688 36:144 40:1440 44:101763 60:91965 61:837 62:1597 | 0:141056 1:192704 | 14 |
| SK8BOARD | 6540 | 45:92 62:16 | 0–12 | 1:24206 11:51456 24:700 25:274 34:287 35:370 44:11090 45:85 46:27 60:1152 61:14753 62:29457 63:28 | 0:275712 1:384 | 13 |
| SLICDICE | 6425 | 45:87 48:23 51:6 62:27 | 0–14 | 24:300 34:108 35:116 59:580 | 0:123904 | 15 |
| STUDENT | 6100 | 1:27 15:299 45:2 51:43 | 0–23 | 1:11865 15:39 24:56 34:33 36:3109 59:266 60:165 61:270 62:73 | 0:30720 1:39552 2:4608 3:6080 | 25 |
| TOYSWEEP | 6736 | 45:39 | 0–16 | 1:2708 11:19456 24:562 25:3141 34:32 44:5656 59:164 60:523 61:444 62:1611 | 0:57600 1:7360 2:57472 | 17 |
| TRAIN1 | 6793 | 1:233 45:23 60:2 | 0–12 | 1:60401 11:34 24:128 25:159 35:95 36:852 37:847 44:231 59:129 60:934 61:386 62:1868 63:11 | 0:81664 1:108352 | 13 |
| TRAIN2 | 6296 | 1:20 45:2 60:444 61:1 | 0–13 | 1:32064 24:512 36:2379 44:14368 51:3200 61:479 62:21 | 0:94208 1:86720 | 15 |
| TURBOTUR | 6495 | 6:5 45:87 48:9 62:27 | 0–15 | 44:3968 59:1358 60:6146 61:1151 62:2207 | 0:183552 | 16 |
| WARGAME | 5711 | 3:66 45:147 51:7 | 0–19 | 1:3999 35:64 44:2224 45:24 59:800 60:963 61:256 | 0:39936 1:64768 | 20 |
| WEBWARS | 5063 | 6:125 51:77 | 0–7 | 1:23808 35:26 44:6656 51:3840 59:53 60:1279 61:14 62:1390 | 0:250880 | 8 |

## Anhang B – Chunk-14-Einträge abweichend vom Standard

Die Liste je Strecke steht hier nicht, sie ist ein Auszug von der Disc. Zusammengefasst (g = Byte 6, d = Byte 7, e = Byte 8): Am häufigsten weicht nur g ab, meist auf
0x8a, seltener auf 0x5a, 0x64, 0x6e, 0x78 oder 0x7f. d weicht nur in wenigen Einträgen ab, meist zusammen mit einem hohen g. e = 0x19 kommt auf vier Strecken je einmal vor.
RATMAZE1 und RATMAZE2 haben keine Abweichung.
