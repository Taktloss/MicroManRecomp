# Teil 17, Tor: offene Punkte im Spiel (Task 1)

**[G]** im Spiel gemessen, **[R]** gerechnet, **[C]** im Code gelesen, **[A]** angenommen. Skripte: `.superpowers/research/teil17/tor/` (`bau.py` baut, `naht.py` fährt).


## 1. Naht zwischen Abschnitten: geht, Überlappung 0
Oval aus drei Abschnitten auf RATMAZE1 (Paket `n1`), Böden stoßen Kante an Kante, gleiche gerundete Ecken.

| Probe | Ergebnis [G] |
|---|---|
| Ein Rennen, 5 Figuren bis zum Ziel | 0 Ausscheiden, 0 von 26 000 Proben ohne Bodenkontakt, z immer genau −4194 |
| 10 langsame (320 bis 750) und 10 schnelle (um 1700) Fahrten über die drei Nähte, je 5 bei ±330 | 20 von 20 durch, immer Kontakt, kein Höhensprung, kein Tempoverlust |
| Sprünge mit Anlauf über die Naht | 4 von 4 gelandet (Nähte 0 und 2; an Naht 1 in der Kurve löste der Sprung nicht aus) |
| Sprünge aus dem Stand genau auf der Naht | alle gelandet, keiner fiel durch |

**Folge: keine Überlappung bauen.** Die Szene mit 100 Überlappung wurde deshalb nicht gefahren.

Umfang: insgesamt 20 Fahrten (etwa 7 je Naht), nicht 20 je Naht; dazu das ganze Rennen. An der Naht am Start (Ende auf Anfang der Runde) ebenso.

**Falle beim Bauen [G]:** Sichtbare Flächen zeichnet das Spiel nur von einer Seite. Mit falscher Eckenfolge fährt man auf unsichtbarem Boden. Regel für die Ecken e0..e3 (gespeichert als Z): Kreuzprodukt (e1−e0)×(e2−e0) mal Normale muss **negativ** sein, sonst e1 und e2 tauschen.

## 2. Gefälle: bis 30° fährt alles, Hinweis ab 20°
Eine Bahn (Paket `k1`, 5 Abschnitte), ein Rennen, je Knick 13 bis 14 Durchfahrten [G]; Tempo am Knick meist 1600 bis 1900, langsamste Figur 700 bis 950. Niemand hängt, scheidet aus oder verlässt die Bahn. Tabelle: `tor/logs/steig_k1.txt`.

| Knick | Übergang nach oben hohl (Fuß der Rampe) | Kuppe (oben): Abheben Median / größtes | ohne Bodenkontakt Median / größtes |
|---|---|---|---|
| 5° | 1 | 8 / 9 | 0,03 / 0,08 s |
| 10° | 2 | 14 / 20 | 0,12 / 0,14 s |
| 15° | 2 | 23 / 33 | 0,16 / 0,19 s |
| 20° | 3 | 40 / 56 | 0,22 / 0,25 s |
| 30° | 5 | 78 / 120 | 0,33 / 0,37 s |

- Fuß der Rampe: kein Abheben, kein Hängen, kein Stoß. Tempo danach höchstens 3 % niedriger (30° hinauf: 1692 → 1637).
- Kuppe: kurzer Hüpfer. Verlust 0 bis 2 %, nur 30° hinab 8 % (1623 → 1499).
- Kuppe aus Stücken zu je 5° (je 300 lang, hinauf bis 20° und hinab): Abheben höchstens 10, höchstens 0,10 s.
- **Zahlen für den Bau:** Steigung so teilen, dass kein Knick über **5°** liegt; bis **10°** ist ohne Hinweis gut (Hüpfer höchstens 20). Hinweis ab **mehr als 15°** an einer Kuppe [Wahl nach den Zahlen: darüber ist die Figur über 0,2 s ohne Lenkung]. Fuß der Rampe braucht bis 30° keinen. Über 30° nicht gefahren.

## 3. Zweikampf: ein ganzes Match mit 5 Figuren läuft durch
Paket `n1`, 1 Mensch und 4 Rivalen, ein Match [G]. Alle fünf stehen beim Start auf der Straße, 0 Ausscheiden, 0 von 58 530 Proben ohne Bodenkontakt (die Zahl enthält auch die Zeit in der Ergebnistafel).

- Gemeinsames Rücksetzen: zweimal gemessen (14,3 s bei etwa (11 600, 19 450); 27,2 s bei etwa (5 850, 23 900)), jedes Mal auf der Straße, z −4194. Das Skript zählt nur Sprünge über 400, kurze Rücksetzungen fehlen also. Die Punkte wechseln danach wie gewohnt.
- Ende: „WINNER!“ und Ergebnistafel mit allen fünf Plätzen (`shots/vs_08.png`, `vs_09.png`).
- Nicht geprüft: Netplay, Team-Modus, mehr als 5 Figuren, ein zweites Match.

## 4. Vorlagen: alle vier gehen, Netz ohne Kopie aus RATMAZE1
Oval in 3 Abschnitten, je ein Rennen über 60 s mit 5 Figuren: 0 Ausscheiden, 0 Proben ohne Bodenkontakt, alle Runden gezählt [G]. Bilder: `tor/shots/r_vslic.png`, `r_vtoy.png`, `r_vdiy.png`, `r_vsk8.png`.

| | RATMAZE1 | SLICDICE | TOYSWEEP | DIY | SK8BOARD |
|---|---|---|---|---|---|
| Fahrzeug | 0 zu Fuß | 0 zu Fuß | 0 zu Fuß | 0 zu Fuß | 3 Skateboard |
| Tempo des Spielers höchstens [G] | 1920 | 2506 | 1920 | 1900 | 2224 |
| Zellbyte 7 (Kachel in Chunk 21) für Boden | 1 | 0 | 2 | 0 | 0 |
| Wert darin | 1 | 0 | 0 | 0 | 0 |
| Todesmuster (Kachel nur 44) in Chunk 20 | 7 | fehlt, anhängen → 76 | 2 | fehlt, anhängen → 66 | 2 |
| Hintergrund: Fläche 0 in Chunk 10 | dunkles Gitter | Fliesen | Teppich mit Sonnen | dunkler Stoff | dunkle Erde |
| Größe der Fläche, Bytes | 20972×18874, 1448 | 14680×25166, 4628 | 15729×15729, 11660 | 20972×20972, 5420 | 21496×17301, 17264 |
| Kamera (Chunk 5) | Eintrag 0 der Vorlage | eigener | eigener | eigener | eigener |

- **Material:** die Kacheln unter der originalen Fahrlinie (TOYSWEEP 224 von 297 Proben Kachel 2; DIY je zur Hälfte Kachel 16 und 0, beide mit Wert 0) [R]; gefahren mit den Zahlen der Tabelle [G]. Oberflächenwort der Bodenflächen überall 0 (`drive.surface_word(0,0)`): normaler Boden auf allen fünf [G]. Auf den Originalen wechseln dessen Bits 6 und höher je nach Ort [R].
- **Kamera:** An den Originalen hängt der Eintrag am Ort (TOYSWEEP 81, SK8BOARD 30 Einträge). Deshalb einen Eintrag anhängen: `struct.pack('<2H2h', 0x999, 0xE66, 0x200, 0)`, die Werte von RATMAZE1, und seine Nummer in Zellbyte 4 schreiben. Damit sieht das Oval auf allen vieren gleich aus [G].
- **Hintergrund:** Fläche 0 genügt überall. Sie ist kleiner als eine große Strecke: Wo sie endet, ist der Bildrand schwarz (zu sehen in Kurven von `r_vtoy.png`, `r_vslic.png`, `r_k1.png`). Kein Fehler, aber für große Strecken Fläche mehrfach legen oder hinnehmen. Beim Versetzen die Summe aus Ort und Ecke in −32768…32767 halten (SLICDICE lief sonst über).
- **Netz:** aus eigenem Code, 692 Bytes beim Oval, 1076 bei `k1`; nichts aus Abschnitt 0 von RATMAZE1. Kopf von `ownsection._empty`, Zelltabelle 0×0×0, 1 Objekt Typ 2 (52 Bytes, Normale 0,0,−4096, `0x82`, `0x10`, Abstand −z), Raster mit Zellen 2048×2048, jede Zelle mit dem Todesmuster. Siehe `bau.netz`. Die Ecken des Kopfs auf ±32700 begrenzen, sonst laufen große Strecken über.
- **Sturz auf das eigene Netz [G]** (1500 unter der Straße), RATMAZE1, SLICDICE und DIY, damit auch das angehängte Todesmuster: 9 von 9 im laufenden Rennen nach 0,9 s ausgeschieden, nach 2,0 s wieder auf der Straße beim nächsten Rücksetzort. Je ein weiterer Versuch noch vor dem Startsignal: Die Figur bleibt auf dem Netz liegen und scheidet erst danach aus. Nicht gestürzt: TOYSWEEP, SK8BOARD (Muster der Vorlage), größere Fallhöhe als 1500.

## 5. Sichtbare Einträge: keine Grenze in Sicht
Zähler `0x80075070`, Grenze 1024 (`0x80028078`). Ein Eintrag ist eine nicht leere Zelle eines sichtbaren Abschnitts, keine Fläche [C]. Das Messen bestätigt es [G]:

| Szene | Flächen (3 Abschnitte) je 1000 Länge | Einträge höchstens | im Mittel der Orte |
|---|---|---|---|
| Oval, Stück 818 (`n1`) | 12 | 17 | 8 bis 17 |
| Stück 409 (`d1`) | 25 | 19 | 10 bis 19 |
| Stück 100 (`x1`) | 100 | 18 | 10 bis 18 |

- Doppelt so viele Flächen heben den Zähler nicht. Die ganze Runde hat 19 bis 21 Zellen auf 27 536 Länge, also **unter 1 Eintrag je 1000 Länge**; selbst 160 000 Länge, ganz im Bild, bliebe bei etwa 120 von 1024 [R].
- Fehlende Teile: keine, auch nicht bei 100 Flächen je 1000 Länge (Bilder `shots/z_x1_*.png`). Ab wann etwas fehlt, ist damit **nicht gefunden**, nur eine untere Schranke.

## Offen
- Steigung über 30°, Skateboard auf Gefälle, Sprung mit Anlauf über eine Kuppe, Gefälle genau auf einer Naht.
- Fahrt über eine Naht nur in RATMAZE1 einzeln vermessen, in den vier Vorlagen nur durch das Rennen.
- In Kurven zeigt die Probe schmale dunkle Spalten zwischen Boden und Wand (`shots/vs_05.png`). Ursache [C, `bau.py`]: Die sichtbaren Böden sind der Länge nach halbiert und ihre Mitte liegt auf dem Bogen, die Wand auf der Sehne. Im Bau die Mitte zwischen den Eckpunkten des Stücks nehmen. Nur ein Bildfehler.

Aufgeräumt: eigene Testpakete entfernt; `state.toml`, beide Speicherkarten und `mmtrack.meinestrecke` wie vorher (`sha256sum -c`).
