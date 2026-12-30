# Teil 16, Task 1 (Tor): gebaute Obergrenze und Rundenfehler

25.12.2026, offscreen, RATMAZE1 (Boden z −4194). Kein getrackter Dateiinhalt geändert, nichts committet.
Skripte, Szenen, Protokolle, Bilder: `.superpowers/research/teil16/tor/`. Die Skripte des Vorversuchs sind unverändert.
**[M]** im Spiel gemessen, **[R]** gerechnet, **[C]** nur im Code gelesen. Höhen sind Höhen über dem Boden.

## Urteil

| Frage | Antwort |
|---|---|
| Trägt die gebaute Obergrenze bei **eigenen Hindernissen**? | **Ja**, solange das Hindernis ganz unter der Brücke liegt. Ragt es heraus und liegt die Grenze unter etwa 610, kann man es dort überspringen (5/5) |
| Trägt sie bei **Originalwänden**? | **Ja** (gemessen mit Grenze 900). Dieselbe Einschränkung gilt gerechnet für niedrige Grenzen |
| Ab wo hinter Punkt 0 bekommen Rivalen die Zusatzrunde? | **Schon ab 0, nicht erst über 110.** Bei 110: 3/4, zweimal. Sauber bis −10 (10 davor) |
| Hindernis, das ein benachbarter Abschnitt trägt | **Geht**, 20/20 je Fassung |

**Zwei Widersprüche zum Spec, vor Task 4 und 5 zu entscheiden:**

1. **„Start höchstens 110 hinter Punkt 0“ ist falsch.** Siehe Schritt 5, mit Vorschlag für die Regel.
2. **„100 unter der Fläche“ macht herausragende Teile überspringbar.** Siehe Schritt 2b.

## Schritt 1: Wer liest `zmin`? [C]

**Gesucht:** Disassembly von `game.bin` und `exe.bin`, linear über alle Wörter: jeder Zugriff mit Versatz 0xAC und 0x9E (Objekttabelle und
Objektzahl der Sektion), jeder Zugriff auf 0x80065050 (Sektionsliste) und auf den Objektzeiger 0x800C10A0, dazu alle Aufrufer der Baumsuche 0x80086990.
Gegenprobe im generierten Code: `+ -1960` steht dort genau zweimal (`overlays_static_0003.c`, 0x80088ED8 und 0x8008A270). Auch die übrigen
Overlay-Dateien auf der Disc nach 0xAC, 0x9E und 0x5050 durchsucht; außer GAME.BIN greift keine auf die Sektionsliste zu.

| Stelle | liest | `zmin` größer als `zmax` |
|---|---|---|
| 0x80088ED8 | **nicht den Quader**, sondern `zmin` der **Sektion** (`+0x60`) | keine Wirkung, der Wert bleibt unverändert |
| 0x8008A270 | `zmin` des Quaders (`+0x04`), Typ 1, 6 und 7 | harmlos: zwei getrennte Vergleiche, `Füße < zmin−1960` und `Füße > zmax+245`. Kein Mittelwert, keine Differenz, kein Tausch |

- Der Lader (0x800275C0) rechnet im Kopf nur `+0x3C` und `+0x40` in Zeiger um.
- Nach dem Vorfilter liest die Physik aus dem Kopf noch x und y, `+0x0E`, `+0x3C`, `+0x40`, aber kein z mehr.
- **Alle Benutzer laufen durch dieselbe Funktion** 0x8008746C: Figuren (Spieler und Rivalen) und die übrigen Bodenabfragen. Vier Stellen übergeben sie.
- **Nebenwirkung bei `+0x0E` Bit 0** (378 Quader der Disc, darunter 20 reine Wände; bei O34, O35 und `BOX_HEAD` nicht gesetzt): Wer den Vorfilter besteht,
  ändert einen Zähler am Fahrer (`+0x214`). Gefundene Leser verrechnen ihn mit einem Helligkeitswert des Untergrunds; vermutlich nur Schattierung.
  Nicht im Spiel geprüft.
- **Typ 7 hat denselben Kopf** [R]: In 242 von 245 Quadern mit Baum passt `zmin` bei `+0x04` zu den Baumpolygonen, in 220 passen auch x und y. Den Baum
  `+0x40` überspringt die Physik bei Typ 7 (0x8008A578).
- In den Originalen gibt es keinen Quader mit `zmin > zmax` (0 Fälle).

**Nicht ausgeschlossen:** Zugriffe über berechnete Adressen ohne diese Versätze, über einen woanders gespeicherten Objektzeiger oder durch blockweises
Kopieren. Lesezugriffe zur Laufzeit wurden nicht mitgeschnitten; der Debug-Server der Runtime bietet dafür keinen Befehl.

## Schritt 2: Eigenes Hindernis, Grenze gebaut [M]

`zmin` steht in der `.GT`; an den Quadern wurde nichts im RAM geändert. Werte im RAM gegengelesen (z. B. zmin −2734, zmax −4194).

| Szene | oben hin | oben zurück | unten | Sprung dagegen |
|---|---|---|---|---|
| `a1g`: Platte 600, Hindernis 300, Grenze 500 | frei 5/5 | frei 5/5 | hält 5/5 | davor 5/5 |
| `a1w`: dasselbe ohne Grenze | **Wand 5/5** | **Wand 5/5** | hält 5/5 | davor 5/5 |
| `n1g`: Platte 347 (kleinster Platz), Hindernis 100, Grenze 247 | frei 5/5 | frei 5/5 | hält 5/5 | davor 5/5 |
| `n1w`: dasselbe ohne Grenze | **Wand 5/5** | **Wand 5/5** | hält 5/5 | davor 5/5 |

### 2b. Hindernis ragt seitlich unter der Platte heraus [M] (zusätzlich)

Platte 600, Hindernis 300 hoch, 200 breit im Freien. Dort dagegen gefahren und gesprungen, Absprung an vier Stellen, je 5:

| | gefahren | Absprung früh (x ~10053) | drei spätere Absprünge |
|---|---|---|---|
| ohne Grenze (`u6w`) | hält 5/5 | davor 5/5 | davor 15/15 |
| **Grenze 500 (`u6g`)** | hält 5/5 | **darüber 5/5** | davor 15/15 |

- Die Figur springt 600 bis 608 hoch. Liegt die Grenze tiefer, ist der freie Teil überspringbar. Heute ist er es nicht.
- Unter der Platte passiert das nicht, dort stoppt der Kopf an der Platte.
- [R] Gilt genauso für Originalwände unter niedrigen Brücken. 24 der 399 reinen Wände sind niedriger als 608, verteilt auf 18 Strecken.
  Die Wände auf RATMAZE1 (754) sind nicht betroffen.
- **Vorschlag:** Grenze unter 610 nur setzen, wenn der Umriss ganz unter der Fläche liegt; sonst unverändert lassen und einen Hinweis geben. Oder das
  Überspringen bewusst hinnehmen. Das ist eine Entscheidung für den Nutzer. Größere Sprunghöhen (Gegenstände, Rampen) wurden nicht gemessen.

## Schritt 3: Originalwand, Grenze gebaut [M]

Brücke 1000 hoch quer über O34 und O35 (Sektion 1, Oberkante 754). `owg`: Grenze 900 auf beiden. `owo`: ohne.

| Prüfung | `owg` mit Grenze | `owo` ohne |
|---|---|---|
| oben hin / zurück | **frei 5/5, 5/5** | Wand 5/5, 5/5 |
| unten gegen die Wand | hält 5/5 | hält 5/5 |
| neben der Brücke gegen O35 / O34 | hält 5/5 / 5/5 | hält 5/5 / 5/5 |
| Sprung unter der Brücke / daneben (600 hoch) | davor 5/5 / 5/5 | davor 5/5 / 5/5 |
| Rennen, 4 Rivalen, 90 s ab Startaufstellung | 11 Durchfahrten, 0 in der Wand, 0 Ausscheiden | 11, 0, 0 |
| Rivalen im Rennen mit Tempo zur Wand gesetzt | 0 von 80 durch (29 berühren sie sicher) | 0 von 80 (33 berühren sie) |

- Im Rennen fahren die Rivalen auf y 10076 und mehr, also nie an der Wand. Deshalb der Zusatzversuch in der letzten Zeile.
- Drei der vier Rivalen waren vor Ablauf der 90 s im Ziel (3 Runden).
- **Von der Brücke seitlich auf die Wand gefallen** (nur `owg`, 15 Fahrten): keine Figur hängt fest. 8 landen auf der Bahn, 1 in der Wand und kommt heraus,
  6 scheiden im Wandgrundriss aus und werden zurückgesetzt. Alle 6 fuhren längs auf der Wandmitte oder der Innenseite.
- **Kamera:** 8 Bildpaare an gleichen Orten (unten, daneben, oben, Fahrt an der Wand), angesehen: kein Unterschied in Ausschnitt oder Verdeckung.
  `tor/shots/k1.png`, `k2.png` (links ohne, rechts mit Grenze).

## Schritt 4: Hindernis über der Abschnittsgrenze [M]

Platte 600, Hälften in Abschnitt 1 und 6, Wechsel bei x 9850; Hindernis x 9700 bis 10000.

| Prüfung | `fs`: Abschnitt 1 trägt es | `fe`: Abschnitt 6 trägt es |
|---|---|---|
| längs von Abschnitt 1 / von 6 | hält 5/5 / 5/5 | hält 5/5 / 5/5 |
| quer auf dem Teil in 1 / in 6 | hält 5/5 / 5/5 | hält 5/5 / 5/5 |
| daneben vorbei / darunter durch | 5/5 / 5/5 | 5/5 / 5/5 |

Die Figur stand dabei nachweislich auf dem Boden des jeweils anderen Abschnitts. Die Setzung „kleinste Nummer“ geht also; die andere Wahl auch.
Bild: `tor/shots/fs_blatt.png`. Geprüft ist nur ein geerbter neben einem eigenen Abschnitt.

## Schritt 5: Rundenfehler, echtes Werkzeug [M]

`export`, `start.x` ändern, `build`, `pack`. Abstand entlang Punkt 0 → 1 (genau +x). Rivalen mit sofortiger Runde, von 4:

| Start hinter Punkt 0 | Original (−185) | −40 | −20 | −10 | 0 | 22 | 50 | **110** | 150 | 200 | 250 | 300 | 350 | 422 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1. Rennen | 0 | 0 | 0 | 0 | **2** | **1** | **3** | **3** | 4 | 4 | 4 | 3 | 4 | 4 |
| 2. Rennen | | | 0 | 0 | **2** | | | **3** | | | | 3 | | 4 |

- Bei 200, 300 und 422 tritt der Fehler auf wie erwartet, **bei 110 aber auch**. Die Bedingung des Briefs („110 sauber“) ist nicht erfüllt.
- Der Spieler bekam die Runde nie (0 von 20 Rennen).
- **Regel dahinter** [C, an den Messungen geprüft]: Das Spiel rechnet den Weg als Streckenlänge bis zum nächsten Knoten minus **räumlichem** Abstand dorthin
  (0x8002958C). Ist ein Rivale beim Start schon bei Knoten 1 und sein Weg größer als 0, bekommt er die Runde. Das sagt 78 von 80 Rivalen richtig voraus.
  Die zwei Ausnahmen (beide bei 300: vorhergesagt, aber ausgeblieben) sind nicht erklärt; ebenso nicht, warum der Spieler verschont bleibt.
- Es zählt der **einzelne Platz**, nicht der Startpunkt, und auch die Höhe.
- **Warum der Vorversuch bei 22 sauber war:** Dort stand der Start 500 hoch auf einer Rampe. Das vergrößert den Abstand zu Punkt 1. Die Regel ergibt dafür 0.
- **Originale** [R]: Auf den 37 übrigen Strecken ist der Weg aller Plätze kleiner als 0, größer nur auf BONUS1 bis BONUS4. Die 110 im Spec stammt von BONUS4
  und taugt deshalb nicht als Beleg für „sauber“. Ob dort Rivalen fahren, wurde nicht geprüft.
- **Vorschlag für Task 5:** Hinweis, sobald für einen bekannten Platz gilt: Abstand(Platz, Punkt 1) < Abstand(Punkt 0, Punkt 1), räumlich gerechnet.
  Gemessen nur auf RATMAZE1.

## Verworfene Läufe

- `t2_a1g_lauf1`: erste Fahrt blieb bei x 10538 stehen. Ursache war der Countdown: Die Figur fährt in den ersten Sekunden nicht los; 8 Nachfahrten waren frei.
  Seitdem prüft jedes Skript vorher, ob die Figur sofort losfährt. Der ganze Lauf wurde wiederholt.
- `verworfen_t2_a1w_abbruch`: abgebrochen, vollständig wiederholt.
- `verworfen_t3r_*` (90-s-Rennen, 1. Fassung): Das Skript hatte die Rivalen vor dem Start umgesetzt, sie fuhren nicht von der Startaufstellung. Wiederholt als `t3r2_*`.
  Auch der angehängte Versuch „Rivale vor die Wand“ zählt nicht, die Rivalen waren schon im Ziel. Ersetzt durch `t3w_*` und `t3w2_*`.

## Nicht geprüft

Andere Strecken als RATMAZE1; Netplay und Zweikampf; Originalwände mit Grenze unter 900; Bit 0 von `+0x0E` mit Grenze; Typ-7-Quader mit Grenze;
Hindernis zwischen zwei geerbten Abschnitten; Lesezugriffe zur Laufzeit.
