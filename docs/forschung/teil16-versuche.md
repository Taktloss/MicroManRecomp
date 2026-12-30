# Teil 16, Vorversuch: Hindernisse, Startplatz und zweiter eigener Boden auf Brücken

Wegwerf-Versuch vom 25.12.2026, offscreen gemessen auf RATMAZE1 (Boden z −4194), wenn nichts anderes dabeisteht.
Kein Code im Repo geändert. Skripte, Szenen und Protokolle: `.superpowers/research/teil16/` (`szenen16.py`, `bau16.py`, `logs/`, `shots/`).
Kennzeichnung: **[M]** im Spiel gemessen, **[R]** gerechnet, **[C]** nur im Code gelesen.

Alle Höhen sind Höhen über dem Boden. Die Prüfflächen sind mit einem Wegwerf-Bauer entstanden (Kopie, ohne die Überlappungsprüfung von `drive.py`),
nicht mit dem Editor. Die Bauformen eines Hindernisses wurden im laufenden Spiel im RAM umgeschaltet:

- **Wand**: nur Baum +0x40, wie `blocks.py` heute baut.
- **Klotz**: nur Baum +0x3C (Deckel, wie ein eigener Boden).
- **Beide**: Deckel +0x3C und Wandkette +0x40. Wirkt wie ein fester Körper.
- **Grenze**: wie „Wand“, aber `zmin` im Kopf des Quaders ist tiefer gelegt als die echte Oberkante (Grenzhöhe + 1960).

## Kurz

1. Ein Hindernis auf der Brücke hält, auf Platte und Rampe, im geerbten und im eigenen Abschnitt; darunter bleibt es frei.
2. **Ein Hindernis unter der Brücke ist heute oben eine unsichtbare Wand (10/10).** Originalwände auch (5/5). Beides lässt sich am Objekt beheben.
3. Start und Rücksetzen auf der Brücke gehen, auch auf 33° Rampe. Wo der Start entlang der Strecke liegt, ist die eigentliche Falle.
4. Zwei eigene Böden übereinander gehen. Mindestplatz zwischen den Ebenen: 246 (245 ist eine Wand).
5. Die 500er-Regel übersieht 76 von 523 Punkt/Boden-Paaren auf 10 Strecken; auf FROZENPO alle 28.
6. Rivalen folgen der Umweg-Linie auf der Brücke.

## 1. Hindernis auf der Brücke [M]

Brücke 600 hoch (`a1` geerbter Abschnitt 1, `ae` eigener Abschnitt) und 347 hoch (`n1`, kleinster Platz: 247 frei). Hindernis 300 hoch auf der Platte
(H0) und auf der Rampe (H1). Je 5 Fahrten je Zeile und Richtung.

| Prüfung | a1 Wand | a1 Beide | ae Wand | ae Beide | n1 Wand | n1 Beide |
|---|---|---|---|---|---|---|
| Platte, beide Richtungen: hält | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| Rampe, von unten und von oben: hält | 10/10 | 10/10 | 10/10 | 10/10 | – | – |
| vorbei auf der Platte / Rampe | 10/10, 5/5 | 10/10, 5/5 | 10/10, 5/5 | – | – | – |
| darunter längs und quer frei | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| unter dem Rampen-Hindernis frei | 5/5 | 5/5 | 5/5 | 5/5 | – | – |
| Sprung darunter: bleibt unten | 16/16 | 16/16 | 16/16 | 16/16 | 16/16 | 16/16 |

- Die Figur zählt als Punkt: Sie kommt bis an die Kante, eine Gasse von 150 Einheiten reicht.
- **Sprung auf das Hindernis (a1):** „Wand“ 8/8 davor abgeprallt, denn die Wand reicht unsichtbar 1960 hoch. „Beide“: 5/8 darüber, 3/8 darauf gelandet.
- **„Klotz“ taugt nicht:** bei kleinstem Platz (`n1`) zieht er 7 von 10 Standsprünge von unten durch die Platte auf das Hindernis. Bei 600 Höhe 16/16 sauber.
- **Tragende Sektion:** Abschnitt 1 und eigener Abschnitt verhalten sich gleich. [C] Der Vorfilter 0x80088E70 durchläuft alle Sektionen.
  Dass eine *fremde* Sektion den Quader trägt, wurde nicht gefahren.
- **Bild:** Wände stehen auf Platte und Rampe richtig, auf der Rampe mit schräger Unterkante; die Figur wird davor und dahinter richtig verdeckt.
  Unter der Brücke ist die Figur von der Platte verdeckt, nichts scheint durch. Eine Ansicht von unten gibt es bei der Spielkamera nicht.
  `shots/a1_vorH0.png`, `a1_vorH1.png`, `a1_ueberH1.png`, `a1_unterH0.png`.

- **Von oben hineinfallen (a1, je 5):** „Wand“: 4 fallen durch das Hindernis auf die Platte und kommen wieder heraus, **1 hängt fest** (genau über der Mitte, +1300,
  auch nach 60 Bildern Gas). Mit einer Grenze 400 über der Platte 5/5 bis auf die Platte und wieder heraus. „Beide“ und „Klotz“: je 5/5 auf dem Deckel.

## 2. Hindernis unter der Brücke

[M] Hindernis 300 hoch unter der 600 hohen Platte, Fahrt oben darüber, je 5:

| Bauform | oben | unten | Sprung dagegen |
|---|---|---|---|
| ohne Hindernis | frei 5/5 | – | – |
| **Wand (heute)** | **unsichtbare Wand 5/5** (eigener Abschnitt: auch 5/5) | hält 5/5 | davor 5/5 |
| Wand mit Grenze 100 oder 20 unter der Platte | frei 5/5 und 5/5 (eigener: 5/5 mit 100) | hält 5/5 | davor 5/5 |
| Beide | frei 5/5 (eigener: 5/5) | hält 5/5 | 4 davor, 1 landet darauf (eigener: ebenso) |
| Beide mit Grenze 100 | frei 5/5 | hält 5/5 | davor 5/5 |
| Klotz | frei 5/5 | hält 5/5 | 4 davor, 1 landet darauf |

**Originalwände** (`ow`: Brücke 1000 hoch quer über Wand S1/O35, Oberkante 754):

- wie im Original: oben unsichtbare Wand 5/5, unten hält sie 5/5.
- Grenze auf O35 gesetzt: oben frei 3/3, unten hält sie 5/5. Die zwei übrigen Fahrten (x 10960, 11050) stießen weiter an: Dort liegt die
  Nachbarwand O34 (x bis 11051 [R]), die nicht umgestellt war.
- [R] Brücke 900 × 500 über jeder Linienkante aller 41 Strecken (1120 Kanten): Originalkörper nur mit +0x40, die unter der Brücke enden und oben trotzdem
  wirken: 0 bei Höhe 400 und 600, 22 bei 1000, 42 bei 1500 (BARBEQUE, BONUS1–3, CROQUET, DOMESTIC, GREENHOU, KIDPARTY, NURSERY, OPERATIN, RATMAZE1/2,
  RESTAURA, TRAIN1). **Das trifft schon heute baubare Brücken aus Teil 14 und 15**, nicht erst Teil 16.

**Antwort:** Hindernis unten und Brücke darüber geht. Die Obergrenze lässt sich am Objekt setzen, ein anderer Objekttyp ist nicht nötig. Zwei Wege:
`zmin` tiefer legen (bleibt unüberspringbar bis zur Grenze) oder beide Bäume (dann kann man darauf landen). Alle Umstellungen geschahen im RAM; mit
gebautem `zmin` ist es nicht gefahren. [C] 0xF858 (−1960) kommt in game.bin nur an 0x80088ED8 und 0x8008A270 vor; andere Leser von `zmin` wurden nicht
vollständig gesucht.

## 3. Start und Rücksetzen auf der Brücke [M]

Einzelrennen mit 5 Figuren, je eine Aufstellung und ein Rennen (45 oder 75 s).

| Szene | Start | stehen oben | Ausscheiden | Runden |
|---|---|---|---|---|
| t0 | Original, ohne Brücke | 5/5 | 0 | zählen, 5/5 |
| tq / tv | Originalstelle x 9293, Platte 600, geerbt / eigen | 5/5, 5/5 | 0 | zählen, 5/5 und 5/5 |
| tr | Rampe 18°, x 9500 | 5/5 | 0 | zählen, 5/5 |
| ts / tu | Rampe 33°, x 9300, geerbt / eigen | 5/5, 5/5 | 0 | zählen, 5/5 und 5/5 |
| tp / te | Platte, x 10300, geerbt / eigen | 5/5, 5/5 | 0 | **Rivalen eine Runde zu viel: 3/4 und 4/4** |
| tk / tl | x 10300 / 9900 **ohne Brücke** | 5/5, 5/5 | 0 | **ebenso: 4/4 und 4/4** |

- Alle Plätze stehen auf der Fläche (Abweichung höchstens 3), auch die Plätze, die durch die Rampe tiefer oder höher liegen als der Anker.
- **Falle, unabhängig von der Brücke:** Liegt der Start hinter Punkt 0 der Linie, bekommen Rivalen beim Losfahren (nach 3,2 s) sofort Runde 1, der Spieler
  nicht; er liegt damit eine Runde zurück. Aufgetreten bei Start 422 und 822 hinter Punkt 0 (x 9478), nicht bei 22 dahinter und nicht davor. Die genaue
  Schwelle ist nicht vermessen. `start.py` warnt erst ab 2048, also gilt das vermutlich auch für Teil 8 ohne Brücke. Der Wegwerf-Bauer setzt nur Chunk 11;
  mit dem echten Werkzeug gegenprüfen.
- **Knoten im eigenen Abschnitt:** Meine erste Beschriftung ließ Knoten 0 aus. Folge (`tu`): Der Spieler pendelte zwischen Knoten 12 und 13 und bekam
  keine Runde. Mit denselben Knoten wie im geerbten Abschnitt lief es 5/5.
- **Rücksetzen** (Ausscheiden erzwungen, Ort 0x234 gesetzt) in tp, tq, tr, ts, te, tu; Eintrag 0 und 1, je zwei Reststrecken, je 5: **120/120 auf der
  gebauten Fläche**, 2 s später noch dort, auf Platte und Rampen (geerbt und eigen); wo keine Brücke mehr ist, auf dem Boden.
- `shots/start3_tp.png` (Platte), `shots/start3_ts.png` (33°).
- **Zweikampf:** 1 Mensch gegen 1 Rivalen (Szene tq): 2/2 stehen oben (+600) und fahren los, keiner scheidet aus. Runden dort nicht gemessen (45 s,
  keine volle Runde). `shots/vs_start.png`. Mehr als 2 Figuren im Zweikampf: nicht geprüft.

## 4. Zwei eigene Böden übereinander [M]

Stapel A: offene Platte (1000) über massivem Plateau (300). Stapel B: offene Platte (1000) über offener Platte (500) über dem Boden.
Drei Fassungen: alles in Abschnitt 1 (`s1`), obere Platte im eigenen Abschnitt (`se`), alles im eigenen (`sf`).

- **Fahren** auf jeder Ebene: s1 25/25, se 25/25, sf 24/25. Die eine Abweichung (sf, A oben, y 9900) ist die erste Fahrt nach dem Start: 124 statt etwa 25
  Proben, Ende trotzdem oben auf +1000. Ursache nicht geklärt.
- **Sprung unter der nächsten Ebene:** 87 von 90 bleiben darunter. Die drei anderen sind derselbe Standsprung genau unter der Naht zweier Plattenstücke
  (x 11600). Nachgemessen (`naht.py`, je 5): **x 11600 geht 5/5 durch die Platte nach oben**; 11590, 11598, 11599, 11601, 11602, 11610 bleiben 30/30 darunter.
  Die Lücke ist genau 1 Einheit breit. Die Stücke sind gebaut wie in Teil 14; offene Platten dort haben sie also vermutlich auch.
- **Herunterfallen:** Von der oberen Platte auf das Plateau 4/5 je Fassung (s1, sf); die fünfte war zu langsam und kam nicht über die Kante. Auf die mittlere
  Platte 2/5, die anderen 3 flogen mit mehr Tempo über sie hinaus auf den Boden. Keine Figur fiel durch eine Ebene.
- **Fallen aus 2000:** landet immer auf der obersten Ebene, 30/30.
- **Kleinster Platz** zwischen den Ebenen (obere Platte im RAM verschoben, s1 und sf, A und B): 300, 250, 247, **246 frei** (je 5/5);
  **245, 240, 200 sind eine Wand** (je 5/5). Dieselbe Grenze wie über dem Originalboden (`sections.CLEAR`).
- **Wahl des Bodens:** [C] Es gewinnt die Fläche mit dem kleinsten Abstand unter den Füßen, bis 80 darüber. [M] Die Reihenfolge der Objekte ist von oben
  egal (24/24). Seitlich hinauf zählt sie in einem Fall: Böden 20 und 98 übereinander, der niedrige zuerst gebaut: 0/3 hinauf, umgekehrt 3/3.
- **Grenze 34:** [C] Der Zähler 0x800C1098 wird je Objekt genullt (0x8008A358), er zählt also nicht über mehrere Körper. [M] Mit 40 Körpern an einem Punkt
  trägt auch der vierzigste, 5/5. Die Begründung von `blocks.MAX_OVERLAP` stimmt so wohl nicht.
  **Offen:** 40 Böden im Abstand von 2, aufsteigend gebaut, tragen nicht richtig (3/5 hängen in der Luft, 2/5 sinken auf den untersten); absteigend
  gebaut 5/5 richtig. Praktisch belanglos, aber nicht erklärt.

## 5. FROZENPO und die 500er-Regel

[R] 41 Strecken, davon 11 ohne waagrechten Originalboden; 1210 Linienpunkte, 510 mit Boden, 523 Paare; Hindernis 300 × 300 × 754.

- FROZENPO: Linie −610, Fahrbahn −512, waagrechter Boden 0, Oberkante des Hindernisses −754. Es ragt also 242 über die Fahrbahn.
  Die Linie müsste ausweichen; `line._place` sieht 610 > 500 und tut es nicht.
- Die Regel des Spiels (−1960/+245) gäbe in **76 Paaren auf 10 Strecken** ein anderes Ergebnis: FROZENPO 28 von 28, JAP 17, FLYONBEE 14, FLUME 7, TRAIN1 3,
  SK8BOARD 2, WARGAME 2, BATH, KIDPARTY und TRAIN2 je 1. In der Gegenrichtung (heute ausgewichen, laut Spiel unnötig): **0**.
- Nicht jeder Treffer verlangt einen Umweg: Bei BATH liegt die Straße rund 1570 über dem Boden. Dort ist es derselbe Effekt wie in Frage 2, und die
  bessere Antwort ist die Obergrenze am Hindernis.
- [M] Mit dem echten Werkzeug gebaut (13350, 7095): Es legt keinen Umweg und meldet nur „Die Fahrlinie läuft durch Hindernis 1“. Im Spiel
  (4 Rivalen, 80 s): **ohne** Hindernis fahren 9 von 10 Durchgängen durch die Stelle; **mit** Hindernis 0 von 8, die Rivalen drücken sich seitlich vorbei, einer steht kurz davor.
  Das Hindernis wirkt und steht also auf der Fahrbahn. `shots/fz.png`.

## 6. Rivalen [M]

Brücke auf der Geraden y 6537, Hindernis mitten auf der Platte, 4 Rivalen, 90 s:

| Szene | Durchgänge | Verlauf |
|---|---|---|
| ohne Hindernis | 9 | auf y ~6530 |
| Linie um das Hindernis, z auf der Platte | 7 | 7/7 auf y 6073–6120, keiner hängt |
| dieselbe Linie, z am Boden | 7 | 7/7 auf y 6067–6128 |
| Linie unverändert, „Beide“ | 7 | 7/7 springen oder laufen darüber, 2 stehen kurz davor |
| **Linie unverändert, „Wand“ (60 s)** | 5 | drängen sich am Rand vorbei; 3 von 4 stehen zeitweise davor, **einer kommt in 60 s nie vorbei** |

Kein Ausscheiden, kein Sturz. Die Höhe der Linienpunkte war hier ohne Wirkung. Ein Hindernis auf der Brücke braucht also die
ausweichende Linie, wenn es bei der heutigen Bauform bleibt.

## Verworfen oder misslungen

- `a1_q2b_rivalen_im_weg`: Geparkte Rivalen schoben die Figur durch Wände (unten 3/5, 3/5, 1/5 durch). Mit weit weg geparkten Rivalen sauber wiederholt.
- `q3_tu_knoten0_fehlt`: Fehler in meiner Knotenbeschriftung (siehe Frage 3), neu gebaut und wiederholt.
- `q3r_tq_skriptfehler`: Das Skript verpasste das Ausscheiden; ersetzt durch `rueck.py`.
- `logs/fz.txt`: Einzelfahrten auf FROZENPO, die Figur war von Anfang an ausgeschieden (auch ohne Hindernis im Weg). Keine Aussage; ersetzt durch Rivalen.
- `q4.py`, Teil „fällt auf Mitte“: Messzeit zu kurz (10/10 „keine Landung“ bzw. 1 Treffer); ersetzt durch `fall4.py` (nur s1 und sf, nicht se).
- Ein abgebrochener Lauf `a1_q1b_wand` und die erste Probefahrt (vermutlich noch im Countdown).

## Was das für den Umbau bedeutet

- **`blocks.py`:** braucht den Boden als Ebene statt als eine Höhe (Rampe), die Sektion des tragenden Bodens und eine Obergrenze, sobald eine befahrbare Ebene
  darüber liegt. `MAX_OVERLAP` und sein Meldungstext beruhen auf einer Annahme, die die Messung nicht stützt.
- **`line.py` und `start.py`:** `HEIGHT` 500 passt nicht zum Spiel. Mit der Spielregel allein wichen Linien aber auch Hindernissen weit unter der Straße aus;
  Regel und Obergrenze gehören zusammen.
- **`drive.py`:** `_check_overlaps` könnte zwei Böden mit mindestens `dicke` + 246 Abstand zulassen. Für massive Böden oben gilt das nicht.
- **`trackdir.py`:** Heute werden Hindernisse vor den Böden gebaut; ein Hindernis auf einem eigenen Boden braucht die Böden zuerst.
- **`visual.py`:** sichtbare Wände brauchen eine schräge Unterkante auf Rampen.
- **`headroom.py` / Brücken aus Teil 14 und 15:** Originalwände unter hohen Brücken (gerechnet ab 1000) sind heute eine unsichtbare Sperre ohne Meldung.
- **`drive.py`, Nähte:** an der Kante zweier Plattenstücke hält der Kopfstoß auf 1 Einheit nicht.
- **`start.py`:** Start hinter Punkt 0 der Linie prüfen (Rundenfehler).

**Riskant:** Originalwände zu ändern (nur im RAM erprobt, Wirkung auf Kamera und Rivalen nicht geprüft); „Beide“ als neue Bauform, weil Hindernisse dann
überspringbar werden; die Knoten im eigenen Abschnitt, weil ein ausgelassener Knoten die Rundenzählung stoppt.

**In die Anleitung:** Mindestplatz 246 zwischen Ebenen plus Dicke; ein Hindernis ist ohne Deckel nicht überspringbar; Gasse neben dem Hindernis lassen;
Startplatz nicht hinter Punkt 0 der Linie.

## Nicht geprüft

Netplay; Zweikampf nur soweit oben genannt; Quader in fremder Sektion; gebaute (statt im RAM gesetzte) Obergrenze; Hindernis auf der mittleren von drei Ebenen;
andere Strecken als RATMAZE1 (außer FROZENPO).
