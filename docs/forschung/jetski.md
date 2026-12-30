# Jetski: Untersuchung für eigene Strecken

Stand 2026-12-29. Nichts in `tools/mmtrack` geändert. Skripte, Logs, Bilder: `build/jetski/` (git-ignoriert). Kleineres z = höher.
**[G]** im Spiel gemessen, **[C]** im Code gelesen, **[D]** Daten der Disc, **[R]** gerechnet, **[V]** Vermutung.

## Kurz
Eine neue Strecke mit der Vorlage JETSKI fährt ohne Änderung am Bau: fünf Jetskis, Runden, Rennende, Berge, Kreuzung, Hindernisse, Netzspiel zu zweit.
Kielwasser und Platschen erscheinen, solange der Boden Material 0 der Vorlage hat. Es fehlen dort nur reine Farben.

## 1. Fahrzeugtyp und Bewegungsart
- Tabelle `0x8006581C`, Flags bei +8 [D]. Unteres Halbbyte 2 (RIDE.GC) haben genau vier Strecken:

  | Nr | Strecke | Flags | oberes Halbbyte |
  |---|---|---|---|
  | 1 | JETSKI | 0x42 | 4 = Jetski |
  | 5 | FLYONBEE | 0x12 | 1 = Fliegen |
  | 18 | RAMPSTEP | 0x32 | 3 |
  | 34 | TURBOTUR | 0x32 | 3 |

  Typ 2 heißt also „sitzt auf etwas“, nicht „Wasser“. **Jetski ist allein das obere Halbbyte 4**, und das hat nur JETSKI.
- Weg [C]: `0x8002F774` liest das Halbbyte, PRERACE `0x800C1F30` legt es ab, je Fahrer steht es bei `+0x17C`. Alle fünf Figuren hatten dort in jedem Lauf 4 [G].
- Die Bewegung verzweigt bei `0x80097A14` auf `+0x17C` = 4 [C]. Dort steht:
  - Lenken mit viel Nachrutschen: Geschwindigkeit nähert sich der Blickrichtung um 0xCC/0x1000 (rund 5 %) je Bild und wird mit 0xFAE/0x1000 gebremst.
  - Wellengang: am Boden gibt es mit rund 10 % Wahrscheinlichkeit je Bild einen Stoß nach oben, stärker bei mehr Tempo, unter 0x200 keinen (`0x80097D80…DD8`).
    Gemessen: nur 61 bis 79 % der Zeit Bodenkontakt auf ebener Strecke, Sprünge bis rund 260 hoch (Vorlage JETSKI).
- Keine Verzweigung auf die Streckennummer 1 gefunden (Liste in `teil17/code.md`, Abschnitt 3) [C]. Die Nummer wirkt nur über Tabelle, Musik und Stufe der Computerfahrer.
- Gegenprobe [G]: Oval auf Vorlage RATMAZE1, vor dem Laden im RAM Flags 0x00 → 0x42. Fünf Jetskis fahren und zählen Runden, aber ohne Kielwasser (siehe 2)
  und langsamer: höchstens 1952 statt 2944. Ursache des Tempos nicht untersucht.

## 2. Wasser: Bild, Spritzer, Klang
- **Es gibt keine bewegte Wasserfläche** [D, G]. JETSKI hat kein Objekt mit Texturanimation (Chunk 1: 13 × Typ 8, dazu 13, 51, 65). „Wasser“ ist die getönte
  Textur der Wanne. Getragen wird die Figur von Ebenen bei z −2703 (Objekte Typ 2 und 3 in Chunk 0), Schaumflecken und Kugeln sind gewöhnliche Flächen.
- **Kielwasser und Platschen** kommen aus festem Code, hängen aber am Bodenmaterial [C]:
  Art 4 und Bodenkontakt und Byte 15 des Materials (Chunk 14) ungleich 0xFF (`0x80097A34…A50`).
  - Tempo über 0 → Effekt 0x43 (Kielwasser, `0x80094670`)
  - Aufkommen mit vz ab 0x2E2 → Effekt 0x41 (Ring), dazu Klang 1 der Fahrzeugbank (`0x800398D4`)
- Auf JETSKI hat nur **Material 0** Byte 15 = 0, die übrigen neun 0xFF [D]. Es steht in der `.GT`.
- Gegenprobe [G]: gleiches Oval, `material` 0 → Kielwasser auf den Bildern; `material` 2 → keins (sechs Bilder). Auch auf dem Fangnetz erscheint es,
  wenn die Zellen Muster 1 von Chunk 21 nennen (= Material 0).
- **Klang** [C, D]: Motor (Dauerklang 0) und Platschen (Klang 1) liegen in `VEHICLES.MNG`, Eintrag 1. Im RAM stand Fahrzeugmaske 2, Bank mit 2 Klängen [G].
  Zusätzlich trägt Material 0 einen Bodenklang aus der Klangbank der `.GT` (Byte 4 = 0). Nicht hingehört.
- Untergrund 45 (Schanze, Schaumflecken: 52 Flächen A45/B0) [D]: im Oval auf zwei Bodenflächen gesetzt, vom Spiel gelesen (23 Proben), die Sprünge blieben aber
  bei höchstens 205, also nicht höher als der normale Wellengang [G]. Das Original kommt auf 397 über Wasser; woher, ist offen.

## 3. Neue Strecke, gefahren
Vorlage nur im Versuchsskript eingetragen: `Template("jetski4", 0, 1, 0)` (Material 0, Zellmuster 1, Hintergrundfläche 0), `bau.py`. Boden Muster „Wasser“, Wand „Ziegel“.
Alles Rennen mit fünf Figuren, Spieler per Tasten auf der Linie. Je ein Lauf.

| Lauf | Strecke | Dauer | Runden | Ausgeschieden | Bemerkung |
|---|---|---|---|---|---|
| o | Original JETSKI | 45 s | alle 1 | 0 | bis 914 neben der Linie |
| a | Oval 800 breit, Wände | 45 s | 2 bis 3, Rennen endet mit WINNER | 0 | bis 395 neben der Linie |
| b | wie a, Material 2 | 25 s | alle 1 | 0 | kein Kielwasser |
| c | Berg und Tal, 1500 hoch | 45 s | 2 bis 3 | 0 | |
| d | ohne Wände | 25 s | Computerfahrer alle 1 | Spieler 6 × | siehe unten |
| e | Acht mit Brücke, 1200 hoch | 45 s | alle 1 | 0 | niemand hing an der Brücke |
| f | 4 Hindernisse (80 bis 500 hoch) | 45 s | 1 bis 2 | 0 | Runde des ersten Computerfahrers 16,2 statt 10,7 s |
| g | 1900 breit | 30 s | 1 bis 2 | 0 | Muster wird quer gedehnt |
| r | Vorlage RATMAZE1, Flag im RAM | 25 s | 0 bis 1 | 0 | kein Kielwasser |

- **Ohne Wände, geradeaus mit Gas** [G]: Sturz über den Rand auf das Netz 1500 darunter, dort Ausscheiden (Untergrund 44), 6 von 6 auf die Straße zurückgesetzt.
  Die vier Computerfahrer fielen in 25 s nie heraus.
- Hindernisse [G]: Kein Computerfahrer blieb stehen (nie unter 600), aber sie werden deutlich langsamer. Der Bau warnte an einem Hindernis. Vermutlich trägt der eckige
  Umweg die rutschenden Jetskis weit hinaus, wie bei den Bienen; dort halfen weiche Bögen (`course._bows`) [V].
- Zu Fuß hat eine neue Strecke eine weiße Startlinie, hier fehlt sie: Sie ist eine Farbfläche.
- **Farben:** Der Bau lehnt `farbe:` ab, weil JETSKI kein Viereck der Art 20 hat. Auch `trackdir.new` scheitert daran, denn das Anfangsoval ist farbig [G].
  Es gibt aber 3738 Dreiecke der Art 16 (weiche Farben, deckend) [D]. Ob sie als Vorlage taugen, ist nicht versucht.
- Bildplätze [R]: 134 freie Kacheln, dazu 25 aus der Vorlage (RATMAZE1 172 + 4, SLICDICE 88 + 76, FLYONBEE 16 + 132).
- Geist [D]: Zielzeiten des Originals 23,56 s (Turnier) und 26,20 s, Linie 54 546 lang, also 2315 und 2082 je Sekunde. Für `ghost.SPEED` passt 2300.

## 4. Speicher
- Datenblock des Originals 347 600, erlaubtes Wachstum 235 684 (`limits.py`, schon gemessen am 2026-12-15) → **583 284 Bytes** ohne 8 MB. Mehr als jede andere der
  heutigen Vorlagen (RATMAZE1 465 336, FLYONBEE 576 288, SLICDICE 468 136).
- Belegt vom Oval (27 500 lang, mit Bildern): 86 232; mit Bergen 92 884; Acht mit Brücke 161 348; mit vier Hindernissen 99 780 [R aus den gebauten Dateien].
- Eine Strecke von 152 200 Länge käme grob auf 480 KB und passte noch [V, nur hochgerechnet].
- RIDE.GC und das Fahrzeugmodell stecken schon in der Messung, denn JETSKI ist das Original dazu. Bei Weg B (andere Vorlage, Flag umgestellt) gilt die Grenze nicht: neu messen.

## 5. Netzspiel
- Die Art 4 steuert Bewegung, Wellengang (Zufall in der Simulation), Material und Klang. Sie muss bei allen gleich sein [C].
- Mit Vorlage JETSKI ist sie es von selbst: Alle sehen die Nummer der Vorlage, die Strecke ist Teil des abgeglichenen Pakets.
- Zweikampf mit zwei Teilnehmern auf Lauf a, über „Meine Strecken“ gewählt, 31 s im Rennen [G]: `desync` 0, `core_desync` 0, 98 von 98 gemeinsamen Prüfsummen gleich, beide Seiten Art 4.

## Offen
- Zeitfahren mit Geist, Tempo der Computerfahrer bis ins Ziel über mehrere Rennen, mehr als zwei Teilnehmer, eigene Räume (Teil 31) auf dieser Vorlage.
- Weiche Umwege für Computerfahrer, Farben aus Art 16, Klang mit dem Ohr, Tempo-Unterschied bei anderer Vorlage, warum Schanzen im Original höher tragen.
- Aussehen von Wasser neben der Strecke (offener See statt Kanal): nur als Idee, nicht gebaut.
