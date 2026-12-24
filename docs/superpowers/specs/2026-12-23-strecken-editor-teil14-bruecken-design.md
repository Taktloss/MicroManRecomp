# Strecken-Editor Teil 14: Brücken – Entwurf

Stand 2026-12-23, Nachträge vom 2026-12-24 am Ende (N1 bis N14; im Text verwiesen).
Grundlage: `.superpowers/research/teil14-bruecken.md` (Code gelesen) und `teil14-versuche.md` (im Spiel gemessen), beide git-ignoriert; die Belege daraus kommen mit diesem Teil in NOTES.md.
Baut auf Teil 13 auf (`2026-12-22-strecken-editor-teil13-boeden-untergrund-design.md`).

## Absicht

Böden aus Teil 13 sind massiv bis zum Grund. Teil 14 macht sie auf Wunsch **unten offen**: Man fährt oben
darüber und unten hindurch. Damit werden Brücken und Unterführungen möglich.

## Ziele

- Ein befahrbares Objekt bekommt in Blender den Schalter **„Unten offen“** und eine **Dicke**.
- Wer darunter springt, stößt sich den Kopf und landet nicht auf der Brücke.
- Der Build erkennt Brücken, auf denen die Figur wegen der Abkürzungsregel ausscheidet, und lehnt sie mit einer
  Erklärung ab.
- Netplay: Alles steht in der `.GT`; der vorhandene Paketabgleich erzwingt gleiche Daten.

## Nicht-Ziele

- **Kreuzungen über fremder Straße, wenn das Spiel sie als Abkürzung wertet.** Das braucht einen eigenen
  Streckenabschnitt mit eigenem Raster (Vorlage TRAIN2, Sektion 27) und ist als Teil 15 vorgesehen.
- Zwei eigene Böden übereinander (Brücke über Brücke, Brücke über eigenem Plateau): bleibt ein Fehler.
- Hindernisse, Start oder Fahrlinie auf der Brücke. Computerfahrer lenken weiter nach der Fahrlinie; liegt die
  Brücke darauf, fahren sie hinüber (belegt).
- Eigene Unterführungen unter den Originalboden graben.

## Anti-Ziele

- Strecken ohne `offen` bauen nicht bytegleich zu Teil 13 → Fehlschlag.
- Eine Brücke, auf der die Figur beim normalen Überfahren ohne Fehler des Builds ausscheidet, oder durch die sie fällt → Fehlschlag.
- Verschiedene Bytes auf verschiedenen Rechnern (Netplay) → Fehlschlag.

## Belege

Alle im Spiel gemessen (RATMAZE1, Kreuzung auf FIGEIGHT), außer wo „Code“ steht.

- Ein Boden zählt nur, solange die Füße höher liegen als seine Unterkante z-max + 245. Durchfahrt darunter:
  246 frei, 245 Wand.
- Nur Oberseite (`+0x3C`): Jeder Sprung darunter hebt die Figur bei 260 bis 840 Platz auf die Platte. Mit
  Unterseite (`+0x40`) stößt sie sich den Kopf (Kopfhöhe 255), geprüft bei 260 bis 860.
- Mit Unterseite rutscht ein Sprung **genau** auf der Fuge zweier Körper noch durch und landet oben; eine Einheit
  daneben nicht. Unten durchfahren und oben über Fugen fahren geht.
- Rampe, Platte (600 hoch), Rampe: in einem Zug, am oberen Knick hebt die Figur bis 44 ab. Seitlich
  herunterfallen: landet, lebt.
- Fall von oben: bis 3500 Höhe hält jede Dicke; aus 5000 fiel sie bei Dicke 20 einmal durch. Dicke 100 hielt immer.
- Kreuzung auf FIGEIGHT: Figur oben scheidet aus (3 von 3), weil die Zelle Bit 5 trägt und einen fremden Knoten
  nennt. Dieselbe Fahrt ohne Bit 5: lebt (2 von 2).
- Gerechnet: Auf 748 von 1210 Kanten der Fahrlinien hat jede vorhandene Sektion Bit 5 oder tödlichen Untergrund.
- `+0x0E` Bit 0 bleibt aus: Mit dem Bit fehlen der Figur an etwa 7 von 24 Stellen die Beine.
- Netplay, 2 Teilnehmer, einer oben, einer unten: desync 0. **Nur ohne Unterseite gemessen**; mit Unterseite ist
  das der erste Schritt des Plans. (Nachtrag 2026-12-24: gemessen, ohne Desync, siehe N14.)

## Ansätze

1. **A, Platte nur mit Oberseite.** Kleinster Aufwand, aber Sprünge darunter heben die Figur auf die Brücke, außer
   sie ist etwa 850 hoch.
2. **B, Platte mit Unterseite (gewählt vom Nutzer).** Wie A, dazu Kopfstoß wie bei den Originalen. Rest: die Fugen.
3. **C, B in eigener Sektion.** Löst auch fremde Kreuzungen, ist aber viel aufwendiger und ungetestet → Teil 15.

## Entwurf

### track.json

```json
"befahrbar": [
  {"name": "bruecke", "offen": true, "dicke": 100, "faces": [{"v": [[x, y, z], ...]}]}
]
```

- `offen`: true/false, Standard false = massiv wie in Teil 13.
- `dicke`: ganze Zahl 20 … 1000, Standard 100. Zählt nur mit `offen`; ohne `offen` angegeben → wird geprüft, hat
  aber keine Wirkung. Die Unterseite liegt `dicke` unter dem **tiefsten** Punkt der Fläche.
- Alle übrigen Felder (`spezial`, `material`, `section`, `visible`, `style`, `uv`) wie bisher.

### Bau (`tools/mmtrack/drive.py`)

Die Entscheidung fällt **je Fläche** (nach dem Teilen in Stücke wie in Teil 13), damit man eine ganze Brücke samt
Rampen als ein Objekt markieren kann:

1. Unterkante = tiefster Punkt der Fläche + `dicke`. Platz = echter Boden darunter (`ground.py`, höchste Stelle
   unter der Fläche) − Unterkante. Kein Boden darunter → offen. (Nachtrag: N1, N2.)
2. **Platz ≥ 246 → Platte:** z-max = Unterkante, `+0x3C` wie bisher, dazu `+0x40` mit einer Kantenkette
   (Bauart wie die Wandkette in `objects.py`) über ein waagrechtes, nach unten zeigendes, unsichtbares Polygon auf
   Höhe der Unterkante mit **demselben Grundriss** wie die Fläche, aber umgekehrter Drehrichtung. Kopf sonst wie
   `BOX_HEAD`, `+0x0E` Bit 0 aus.
3. **Platz < 246 → massiv** wie in Teil 13. So werden die flachen Enden der Rampen von selbst zu Blöcken und
   niemand gerät in einen Spalt.
4. `spezial` und `material` gelten nur für die Oberseite.
5. Sektionsecken heben, Prüfbereich und Überdeckung in der Draufsicht: unverändert.

### Sektionswahl und Abkürzungsregel

In Teil 13 ist der Vergleichsmaßstab der echte Boden unter der Fläche. Auf einer Brücke ist das der falsche: Dort
zählt der Knoten der Fahrlinie, den die Figur **von der Auffahrt mitbringt**.

- **Zusammenhang:** Befahrbare Flächen aller Einträge, die ein Stück Kante teilen (Abstand in x/y höchstens 8,
  Höhenunterschied höchstens 75), gehören zu einer Brücke. Die Toleranz fängt gerundete schräge Kanten ab.
- **Auffahrt:** Stellen am Rand dieses Zusammenhangs, die höchstens 75 über dem echten Boden liegen. Der Boden dort
  liefert die mitgebrachten Knoten, aber nur solche, die zum nächstgelegenen Stück der Fahrlinie gehören
  (Nachtrag: N3, N4). Auch die Abfahrt ist eine Auffahrt, denn man kann rückwärts fahren.
- **Ausbreitung je Punkt, nicht je Fläche:** Zustand ist (Punkt im 50er-Raster, gemerkter Knoten). Von den Auffahrten
  aus wird Punkt für Punkt weitergegangen, von Fläche zu Fläche nur über geteilte Kanten. Eine Zelle mit
  benachbartem Knoten ändert den gemerkten, eine fremde ohne Bit 5 lässt ihn stehen, eine fremde mit Bit 5 heißt
  Ausscheiden (Regel `0x8008FA38`). Je Fläche gerechnet, würden 33 von 259 gewöhnlichen Probebrücken entlang der Fahrlinie
  abgelehnt, je Punkt 5.
- **Abfahrt:** An jeder Auffahrt wird auch geprüft, ob die Figur mit dem gemerkten Knoten auf dem echten Boden dort
  ausscheiden würde.
- **Kein Vergleich mit dem Boden darunter.** Er würde die FIGEIGHT-Kreuzung entschuldigen, denn Platte und Straße
  darunter teilen sich dort die Zellen. Preis: Einige gewöhnliche Brücken (gerechnet etwa 4 von 259, ~~z. B. CROQUET 32,
  wo sich die Zellen 33 und 35 seitlich berühren~~) werden abgelehnt. **Berichtigt 2026-12-24:** CROQUET 32 wird in keiner
  gerechneten Fassung abgelehnt. Richtige Beispiele: ROLLERCO 20-21, wo sich die Zellen 19 und 21 seitlich berühren, und
  RESTAURA 23-24.
- **Wahl:** Bedingungen wie bisher (Polygonlisten, Prüfbereich, Halt, nicht tödlich). Vorrang: kein Ausscheiden auf
  der Brücke und an den Abfahrten; dann Zellen, die den gemerkten Knoten weiterführen; dann wie bisher.
  Reihenfolge fest: Breitensuche von den Auffahrten, bei Gleichstand nach Eintrag und Fläche; danach eine Prüfung über
  die ganze Brücke. Scheitert sie, werden die übrigen Kandidaten in fester Reihenfolge und mit fester Obergrenze
  durchprobiert, erst dann kommt der Fehler. (Nachtrag: N5.)
- **Welche Flächen:** alle eines Eintrags mit `offen`, auch die wegen Platzmangel massiven (Nachtrag: N6). Einträge
  ohne `offen` behalten Wahl und Bytes aus Teil 13, nehmen aber an der Ausbreitung teil; Ausscheiden auf ihnen bleibt ein Hinweis.
- **Bleibt Ausscheiden → Fehler**, auch bei `section` von Hand.
- **Ohne Auffahrt** (nur im Sprung erreichbar oder Lücke in der Brücke): Wahl wie in Teil 13 und ein Hinweis, dass die
  Abkürzungsregel nicht geprüft werden konnte.
- **Geänderte Fahrlinie:** Die Sektionen werden wie bisher mit der alten Linie gewählt; die Prüfung auf Ausscheiden
  läuft nach dem Umlegen (`line.retag`) mit den neuen Knoten und den gewählten Sektionen. Kein zweites Wählen.
- **Nicht nachgerechnet:** Sprünge über eine Zelle hinweg und Herunterfallen auf eine fremde Straße. Beides steht in der
  Doku; der Sprung an der Rampenkante gehört in den Spieltest.

### Meldungen

(Nachtrag 2026-12-24: weitere Meldungen in N7 bis N11 und N15, neuer Text zur Abkürzung in N16.)

| Art | Text |
|---|---|
| Fehler | „Befahrbar <name>: offen muss true oder false sein.“ |
| Fehler | „Befahrbar <name>: dicke muss eine ganze Zahl von 20 bis 1000 sein.“ |
| Fehler | „Befahrbar <name>: Die Brücke führt über einen anderen Teil der Strecke; das Spiel wertet das als Abkürzung und die Figur scheidet aus. Brücke verschieben oder massiv über den eigenen Streckenteil führen.“ |
| Hinweis | „Befahrbar <name>: Unter keiner Fläche sind 246 Einheiten Platz; alles bleibt massiv. Brücke höher legen oder dicke verringern.“ |
| Hinweis | „Befahrbar <name>: Die Brücke hat keine Auffahrt; ob das Spiel sie als Abkürzung wertet, ist nicht geprüft. Lücke zwischen Rampe und Platte schließen oder die Stelle zur Probe fahren.“ |
| Hinweis | „Befahrbar <name>: dicke unter 100; nach einem Sturz aus großer Höhe kann die Figur durchfallen.“ |

- Der Hinweis „Kante … wirkt als Wand“ entfällt für Platten.
- „überdeckt …“ nennt weiter Brücken über eigenen Böden als nicht möglich, der Text wird angepasst.

### Blender

- Panel bei befahrbaren Objekten: Schalter „Unten offen (Brücke)“ (`mm_offen`, 0/1) und, nur wenn er an ist,
  „Dicke“ (`mm_dicke`, Standard 100). Beide werden nur geschrieben, wenn `offen` an ist.
- Import und Export verlustfrei, auch bei Hin und Zurück; falsche Werte geben eine deutsche Meldung wie bei `mm_section`.
- Alte Szenen ohne die Felder bleiben massiv.

### Doku

`docs/strecken-editor.md`: Brücke bauen Schritt für Schritt; Platz (246 zum Durchfahren, 600 hoch hat sich
bewährt); schmale Brücken bevorzugen, weil eine große Platte die eigene Figur verdeckt; die Fuge; fremde Kreuzungen
und Teil 15; Meldungen. NOTES.md: Befunde und Belege.

## Prüfung

- Tests zuerst: Platte und Block je Fläche, Grenze 245/246, Bytes der Unterseite gegen eine der 118 Originalketten mit
  den Flags 48/49/4A/DF (TRAIN2 S0 O19 trägt C8 und passt dafür nicht), Auffahrt und Ausbreitung an künstlichen
  Strecken, FIGEIGHT-Kreuzung als Fehler, gewöhnliche Brücken entlang der Fahrlinie aller Strecken fast immer angenommen
  (Ablehnungen einzeln begründet), Rundreise in Blender.
- Alle 41 Strecken: ohne `offen` bytegleich zu `master`; `check` bleibt `GT ok 41/41`, `tiles ok 184`.
- Im Spiel, echter Weg Ordner → Build → Paket: oben, unten, Sprung darunter, Rampen, seitlich herunter, Rivalen,
  schneller Sprung über die Rampenkante auf eine Kreuzung, eine Strecke mit Polygonboden, Durchfahrt unter einer schrägen
  Platte, Rücksetzen auf und unter der Brücke, eine aus Blender gebaute Brücke, Netplay mit 2 Teilnehmern (oben/unten,
  dazu ein Sprung gegen die Unterseite).

## Meine Festlegungen

- Dicke als Zahl statt aus dem Mesh abgelesen: eindeutig, auch bei Brücken mit Pfeilern.
- Standard 100, weil diese Dicke bei keinem Sturz durchließ. Mindestens 20, weil dünner mit Unterseite nicht geprüft ist.
- Flächen mit zu wenig Platz werden massiv statt abgelehnt.
- Mögliches Ausscheiden ist bei Einträgen mit `offen` ein Fehler; ohne `offen` bleibt es der Hinweis
  aus Teil 13.
- Punktweise Ausbreitung, Kantentoleranz 8 und die Prüfung der Abfahrt kamen nach
  dem Gegenlesen am 2026-12-23 dazu.

## Nachträge (2026-12-24)

Entscheidungen aus der Umsetzung, die vom Text oben abweichen oder ihn ergänzen. Es gilt der Nachtrag.

- **N1, andere Etage (Bau, Platz):** Boden, der an derselben Stelle mindestens 246 über der Fläche liegt, zählt nicht für den
  Platz. Sonst ginge keine Brücke unter einer Originalbrücke, und der Hinweis „kein Platz“ wäre irreführend. Preis: Eine
  tief im Gelände steckende Fläche wird Platte statt Block.
- **N2, Platz exakt (Bau, Platz):** Der Boden wird exakt mit der Fläche geschnitten statt im 50er-Raster gesucht. Boden, der
  höchstens 2 Einheiten in den Umriss ragt, zählt nicht, weil gerundete schräge Kanten Brücken sonst massiv machten.
- **N3, Startknoten (Auffahrt):** Es zählen die Enden des nächsten Linienstücks **und deren Nachbarn**. Sonst fiel bei 47 von 311
  Probebrücken eine Seite still aus, und CONSOLE 27-32 wurde falsch freigegeben.
- **N4, verdeckter Boden (Auffahrt):** Liegt weniger als 246 über dem Boden ein weiterer, zählt der obere. Belegt im Spiel an
  SK8BOARD 7-8, das vorher zu Unrecht abgelehnt wurde.
- **N5, Suche (Wahl):** Die Nachsuche ändert zuerst nur Flächen bis zur Stelle des Ausscheidens, wählt die dahinter je Versuch
  neu und nimmt dann je eine Fläche weiter hinten dazu, zusammen höchstens 200 Versuche. In einfacher fester Reihenfolge
  reichten 200 schon bei 7 Flächen nicht.
- **N6, tödliche Flächen (Welche Flächen):** Sie behalten die Sektion aus Teil 13, verbinden keine Flächen und werden nicht
  geprüft. Die Figur fährt dort nicht weiter.
- **N7, neuer Hinweis:** Liegt eine Platte hinter einer massiven Rampe ohne `offen`, auf der die Figur ausscheidet: „Vor dieser
  Brücke kann die Figur auf <Eintrag> ausscheiden; die Flächen dahinter sind nicht geprüft.“ Sonst gälte sie still als
  geprüft.
- **N8, Hinweise:** Der Abkürzungs-Hinweis aus Teil 13 kommt für massive Einträge auch aus der Fahrt, sobald irgendein Eintrag
  `offen` hat. „dicke unter 100“ kommt nur, wenn der Eintrag mindestens eine Platte hat.
- **N9, neuer Fehler:** „Die Unterseite läge mit z <n> außerhalb -32768..32767; Fläche höher legen oder dicke verringern.“
- **N10, Kopfhöhe (neu):** Der Spieltest fand auf FIGEIGHT 4-5 ein Ausscheiden an einem Originalteil über der Brücke, ohne Fehler des
  Builds (Verstoß gegen das Anti-Ziel). Seitdem gilt für Einträge mit `offen`: Hängt ein Originalteil 255 oder weniger über der
  Fläche → Fehler „Über der Brücke ist zu wenig Platz; ein Teil der Strecke hängt 255 Einheiten oder weniger über der Fläche,
  die Figur bleibt hängen oder scheidet aus. Brücke verschieben oder niedriger bauen.“ Steht es am Boden → Hinweis „Auf der
  Brücke steht ein Hindernis im Weg.“ Teile, die höchstens 75 über der Fläche enden, zählen nicht. Preis: einzelne unnötige
  Ablehnungen. FLUME 9-10 ist so ein Fall und bleibt ein Fehler, denn die Baumdaten sagen massiv, und eine Ausnahme wäre auf
  eine Stelle zugeschnitten. Objekte ohne Unterseite werden nicht geprüft.
- **N11, massive Kreuzung:** Ganz ohne `offen` bleibt eine Kreuzung ohne Hinweis wie in Teil 13. Wer nach dem Fehler nur den
  Schalter ausschaltet, wird nicht gewarnt; das steht in der Anleitung.
- **N12, geänderte Fahrlinie:** Nicht nur die Prüfung, auch die Hinweise laufen mit der neuen Linie und dem gebauten Stand, auch
  ohne `offen`. Bei bestehenden Projekten mit verlegter Linie können Hinweise dazukommen oder wegfallen. Bytegleich gilt nur
  für die gebaute Strecke.
- **N13, Zahlen:** Mit dem gebauten Stand werden 3 von 311 Probebrücken (Rampe 700, Platte 400, 500 breit) wegen Abkürzung abgelehnt,
  bei 900 Breite 11 von 280. Die Zahlen „5 von 259“ und „4 von 259“ oben stammen aus der Vorstudie. CONSOLE 27-32 wird mit
  Rampenstücken bis 520 angenommen und ist im Spiel zu Recht frei.
- **N14, Netplay:** Mit Unterseite gemessen, 2 Teilnehmer, Delay-Sync und Rollback: Prüfsummen gleich, kein Desync. Im Rollback
  bleiben die Zähler auch bei echter Abweichung 0, dort zählen nur die Prüfsummen.
- **N15, ungeprüfte Seite (Auffahrt, neuer Hinweis):** Nennt der Boden an einer Auffahrt einen Knoten, der nicht zum nächsten
  Linienstück oder dessen Nachbarn gehört, startet dort keine Fahrt (N3). Bisher blieb das still, sobald eine andere Seite einen
  Start hatte. Jetzt kommt je Eintrag mit `offen` höchstens einmal: „Befahrbar <name>: Von einer Seite konnte der Build die
  Auffahrt nicht prüfen; dort kann die Figur ausscheiden. Die Stelle von dieser Seite zur Probe fahren.“ Betrachtet wird jede
  Auffahrt für sich, auch wenn zwei an derselben Fläche liegen. Kein Fehler, gleiche Bytes. Hat die ganze Brücke keinen Start,
  bleibt es beim Hinweis „keine Auffahrt“.
- **N16, Text zur Abkürzung:** Der alte Text stimmte bei Brücken längs der eigenen Strecke nicht (RESTAURA 23-24, CONSOLE
  27-32). Neu: „Das Spiel wertet die Fahrt über diese Brücke als
  Abkürzung und die Figur scheidet aus; meist führt sie über einen anderen Teil der
  Strecke. Brücke verschieben oder Rampen feiner teilen.“
- **N17, Kantenhinweis:** Ist eine Fläche mit `offen` beteiligt, gelten Kanten wie bei der Fahrt bis 8 Einheiten Abstand als
  verbunden, „wirkt als Wand“ kommt dann nicht. Ohne `offen` unverändert (Abstand 0).
