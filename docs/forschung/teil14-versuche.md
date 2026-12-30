# Teil 14 – Versuche im Spiel: Brücken (2026-12-23)

Grundlage: `teil14-bruecken.md` (Code). RATMAZE1 (Boden z −4194) und FIGEIGHT (Boden z 0, über `allto.py`), offscreen.
"belegt" = RAM-Messung oder selbst angesehenes Bild. "Vermutung" = nicht gemessen. Kleineres z = höher.
Lichte Höhe = Boden minus zmax des Kastens. Dicke = zmax minus Oberseite.
Variante **A** = nur `+0x3C`, zmax = Fläche (+ Dicke). Variante **B** = zusätzlich Unterseite an `+0x40` (Wandkette, Polygon
nach unten), zmax = Unterseite. Kein Eingriff in getrackte Dateien: `bau.py` ändert `drive.apply` nur im Speicher.

## Ergebnis
**A funktioniert oben und unten.** Frei ab 246. Sprungfest erst ab rund 850: darunter hebt ein Sprung die Figur auf die Platte.
Über einer fremden Straße mit Bit 5 scheidet die Figur oben aus, unten nicht.

## Messungen
| Versuch | Ergebnis | Stand |
|---|---|---|
| Unten durch, A und B, Dicke 100 und 20, licht 600/400/300/260 | frei, z bleibt −4194, immer Kontakt | belegt (`logs/t2.txt`) |
| Grenze, A, Dicke 0 und 20 | 246, 247, 248, 252 frei; 245, 244, 242 Wand | belegt (`t3.txt`) |
| licht 240–100 (A, B), bei Dicke 100 bis 40 | Wand an der Vorderkante | belegt (`t2.txt`) |
| Oberseite ≤ 80 über Grund (licht 60/40, Dicke 20) | wird als Stufe überfahren | belegt |
| Sprung (R1; Dreieck löste auch einen aus) frei | 603 hoch bei langem Halten, 294/483 bei 0,12/0,25 s; in Fahrt gleich hoch, bis 1388 weit | belegt (`t4.txt`) |
| A, Sprung aus dem Stand darunter, licht 260 bis 840 | jedes Mal auf die Platte gehoben, steigt dann bis 924 über Grund | belegt |
| A, licht 860 | bleibt unten | belegt |
| A, Sprung in Fahrt darunter, licht 300/400/600 | 9 von 9 auf die Platte gehoben | belegt (`t5_la.txt`) |
| B, Sprung darunter, licht 260 bis 860 | Kopfstoß, Füße höchstens Unterseite + 254 (Kopfhöhe 255) | belegt |
| B, Sprung **genau** auf einer Fuge zwischen zwei Körpern (Koordinate = Kante) | geht durch, landet oben; 1 Einheit daneben (Stand) Kopfstoß | belegt (`t11.txt`, 4 von 4 im Stand, 2 von 3 in Fahrt) |
| Oben fahren, A und B, ebene Fugen | Kontakt, z stimmt, Tempo steigt | belegt |
| Rampe 20,5° → Platte → Rampe (600 hoch), A und B, Start 1800 und 500 | in einem Zug; am Knick oben bis 44 abgehoben (rund 350–400 lang ohne Kontakt), ebenso beim Übergang hinunter | belegt (`t7_br1.txt`, `t7_brb.txt`) |
| Danach quer unter der Platte (licht 600) | frei, Knoten 2 → 3, Sektion 1 oben wie unten | belegt |
| Seitlich herunter | fällt, landet auf −4194 mit Kontakt, kein Ausscheiden | belegt |
| Sprung von außen gegen die Vorderkante, licht 300/400 | A: 10 von 10 landen oben. B: 9 von 10 oben, einer mit Kopfstoß darunter durch | belegt |
| Rivalen, Brücke auf der Ideallinie, 30 s | alle vier fahren hinüber, keiner scheidet aus | belegt |
| Rivalen unter Platten | Figuren unter und hinter den Platten nach dem Start (Bild, Positionen); nicht über Zeit gemessen | belegt (nur Stichprobe) |

### Fall von oben (Dicke)
- Fallschritt wächst mit der Höhe: 500 → 87, 2500 → 209, 3500 → 250, 5000 → 305–321 je Physikschritt. **belegt**
- Bis 3500 hält jede Dicke, auch 0. Aus 5000: Dicke 20 einmal **durchgefallen**; 0, 100 und 300 gehalten. **belegt** (`t5_la.txt`)
- Gezielt, 8 Phasen je Fall (`t6.txt`): bis Schritt 300 nie durch; Schritt 350: Dicke 0 2/8, 50 1/8; Schritt 400: 0 1/8, 50 1/8;
  Dicke 100 und 150 nie. **belegt**
- Erklärung (**Vermutung**, passt): In einem Schritt springt die Figur hinter zmax + 245. Nötig ist Dicke > Schritt − 245.
  Aus 8000 nicht ausgewertet (Aufzeichnung endete vor der Landung). Dicke kostet gleich viel lichte Höhe.
- Hohes waagrechtes Tempo beim Fall: nur die Landungen aus Sprüngen und Teleport bei etwa 1500–1880, nie durchgefallen.

### Kreuzung über fremder Straße (FIGEIGHT)
Rampe von Straße 6-7 (Knoten 7), Platte 600 über Straße 8-9, Sektion 0. Der Bau meldet nichts.
- Oben: Kontakt auf der Platte bei y 16307, ausgeschieden bei y 16375 (Bit 15, Knoten bleibt 7). 3 von 3 Fahrten. **belegt**
- Gegenprobe: gleiche Fahrt, im RAM nur Bit 5 der 15 Zellen gelöscht → lebt (2 von 2), mit Bit 5 → tot. **belegt** (`t9.txt`)
  Die Regel ist damit die Ursache, und eigene Zellen ohne Bit 5 würden helfen. Der Knoten bleibt dabei 7; wie es auf der Zielstraße
  weitergeht, ist nicht gemessen.
- Unten auf Straße 8-9 mit Knoten 9 → 10: frei, lebt. **belegt**
- Rücksetzen: am Fuß der Rampe auf der Straße 6-7, (10015, 14407) und (10660, 14407), z 0. **belegt**

### Bild
- Figur und Schatten auf Rampe und Platte richtig; unter der Platte verdeckt; Schatten liegt auf dem jeweils nächsten Boden. **belegt**
- Unter einer großen Platte sieht der Spieler seine Figur nicht. Die Kamera bleibt sonst ruhig (RATMAZE1). **belegt**
- `+0x0E` Bit 0 **an ist schlechter**: Beine fehlen an etwa 7 von 24 Stellen, ohne das Bit an keiner (`b_bit_reihe.png`). Aus lassen. **belegt**
  (eine Kamerarichtung, einfarbige Platte). Einzelne Fußspitzen und Schatten fehlen in beiden Fällen.

### Netplay
Zweikampf, 2 Teilnehmer, Variante A: Spieler 1 auf der Platte (11679, z −4822), Spieler 2 gleichzeitig darunter (11802, z −4194).
`desync 0`, `core_desync 0`, `core_mismatch_ticks 0` bei Tick 5183. 308 von 308 Prüfsummen (core, ram) in
`np0.log`/`np1.log` gleich. **belegt** (`np_lauf.txt`)

## Folgerungen (Vorschlag)
1. A bauen, zmax = tiefster Punkt der Fläche. Unter 246 ist es Wand, bis etwa 850 warnen: "Sprung hebt auf die Brücke".
2. B hilft gegen das Hochheben. Dann ein Körper je Brücke, sonst sind die Fugen undicht.
3. Dicke 100 nur bei Fallhöhen über etwa 3500 nötig.
4. Bezug der Sektionswahl ist die Auffahrt; Bit 5 mit fremdem Knoten ablehnen oder eigene Sektion bauen.

## Nicht gelaufen
- Rücksetzen auf/unter einer Brücke: Bit 15 von Hand gesetzt löste kein Rücksetzen aus, der Versuch sagt nichts.
- Schräge Flächen als Platte (Durchfahrt unter einer Rampe), Würfe/Extras, andere Figuren, Strecken mit Polygonboden unter der Platte.
- RAMPSTEP; eigene Sektion (Weg C); Rivalen auf der Kreuzung; mehr als 2 Teilnehmer; B im Netplay.
- Verworfene Läufe: erster `t4`/`t6` (Rennen war vorbei), `t8` B/C und die ersten zwei `t9` (nach dem Versetzen galt noch die alte Zelle).

## Werkzeuge (`teil14-versuche/`)
`bau.py` (Szenen), `start.sh`/`stop.sh`, `f14.py` (Bibliothek; stellt Platten im RAM um), `t1`–`t11.py`, `np.sh`/`npfahr.py`, `blatt.py`.
Lichte Höhen und Dicken wurden an der gebauten Platte im RAM verstellt; gebaut und gefahren sind licht 380, 400, 500, 580 und 600.
Aufgeräumt: `state.toml` zurück (`cmp` gleich), `t14.*` entfernt, nur eigene Spiele beendet, keine getrackte Datei geändert.
