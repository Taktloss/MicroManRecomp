# Teil 32: Eigene Jetski-Strecken im Editor – Entwurf

Stand 2026-12-29, Weg A vom Nutzer freigegeben (Kanal; offener See wäre ein eigener Schritt). (Teil 30 und 31 sind schon vergeben.)

## Ziel
Eine neue Strecke soll sich als Jetski-Strecke anlegen lassen: Alle Figuren sitzen auf Jetskis, der Boden ist Wasser mit Kielwasser und Platschen, Computerfahrer und Netzspiel gehen wie sonst.

## Was der Nutzer sieht
- „Neue Strecke“ bietet eine weitere Vorlage: den Namen der Originalstrecke mit dem Zusatz „Jetski“. Danach zeichnet man wie immer: Punkte, Breite, Höhen, Brücken, Hindernisse, Deko, Möbel.
- Der Anfang ist ein Wasserkanal: Boden „Wasser“, Wände „Fliesen“. Beides sind Muster, die der Editor schon mitbringt, und lassen sich austauschen.
- Ein kurzer Hinweis in der Vorlagenauswahl: „Jetskis rutschen in Kurven und hüpfen auf den Wellen. Breite Straßen und weite Kurven fahren sich besser.“
- Reine Farben sind bei dieser Vorlage ausgegraut, mit dem Grund daneben. Muster und eigene Bilder gehen.

## Was schon geprüft ist (im Spiel, 2026-12-29)

| Frage | Ergebnis |
|---|---|
| Baut und lädt eine neue Strecke auf der Vorlage JETSKI? | ja, der Bau brauchte nur den Eintrag in der Vorlagenliste und Bilder statt Farben |
| Rennen mit vier Computerfahrern | Runden zählen, Rennen endet richtig |
| Berge (1500 hoch), Brücke, 1900 breite Straße | je ein Rennen, niemand schied aus |
| Rand ohne Wände | wer hinausfährt, fällt und wird zurückgesetzt (6 von 6) |
| Kielwasser und Platschen | da, solange der Boden das Wassermaterial der Vorlage hat (Gegenprobe mit anderem Material: weg) |
| Hindernisse | werden umfahren, die Computerfahrer verlieren aber deutlich Zeit (Runde 16 statt 11 s) |
| Netzspiel zu zweit | keine Abweichung, alle Prüfsummen gleich |
| Speicher | 583 KB erlaubt, das Oval braucht 86 KB; mehr Platz als bei den anderen Vorlagen |

Das Wasser selbst bewegt sich auch im Original nicht: Es ist ein Bild auf dem Boden, nur die Spritzer sind bewegt.

## Wege

| Weg | Vorteil | Nachteil |
|---|---|---|
| **A (Empfehlung): JETSKI wird Vorlage**, wie die Biene | im Versuch gelaufen; Tempo, Klang, Spritzer und Netzspiel stimmen von selbst; keine Änderung am Spielprogramm | keine reinen Farben, keine Waffen (die Vorlage hat keine Sammelteile) |
| B: Schalter „Jetski“ für jede Vorlage | Farben und Waffen der anderen Vorlagen | Plugin muss eine weitere Spielfunktion umlenken und neu gebaut werden; Speichergrenzen neu messen; im Versuch langsamer und ohne Kielwasser |
| C: nur die Originalstrecke umbauen | geht im Grunde heute schon | keine eigene Streckenführung, also nicht der Wunsch |

## Umfang bei Weg A
1. Vorlage eintragen: Boden, Zellmuster und Fangnetz mit Wassermaterial, Geist mit 2300 je Sekunde, Name in der Auswahl.
2. Das Anfangsoval nimmt bei dieser Vorlage Muster statt Farben.
3. Startlinie: Sie ist sonst eine weiße Farbfläche und fehlt hier. Ersatz ist ein kleines Karo-Bild.
4. Computerfahrer an Hindernissen: die weichen Bögen der Bienenstrecke ausprobieren und nur übernehmen, wenn die Runden messbar schneller werden.
5. Handbuch, Texte in fünf Sprachen, eine Beispielstrecke ohne Spieldaten.

Bestehende Strecken bauen danach Byte für Byte wie vorher.

## Grenzen
- Jetski gehört zur Vorlage. Eine Strecke kann nicht mittendrin zwischen Laufen und Jetski wechseln.
- Netzspiel: Die Fahrzeugart ist Spiellogik und für alle gleich. Das ist erfüllt, weil sie an der Vorlage im gemeinsamen Paket hängt; es darf keinen Schalter je Spieler geben.
- Kein bewegtes Wasser, keine Strömung.
- Sprungschanzen wie die Schaumflecken des Originals sind nicht dabei. Im Versuch hoben sie die Jetskis nicht höher als die Wellen. Rampen baut man über die Höhe der Punkte.

## Offene Fragen an den Nutzer
1. Weg A so freigeben?
2. Reicht ein Kanal mit oder ohne Wände, oder soll es auch ein offener See sein (Wasser bis zum Rand des Raums, Strecke nur mit Bojen markiert)? Das wäre ein eigener Schritt mit eigenem Versuch.
3. Sind Farben bei dieser Vorlage wichtig? Es gibt vielleicht einen Weg über andere Flächen der Strecke, er ist nicht ausprobiert.

## Noch nicht geprüft
Zeitfahren mit Geist, eigene Räume und Möbel auf dieser Vorlage, mehr als zwei Teilnehmer im Netz, sehr lange Strecken, Klang mit dem Ohr.
Die Läufe oben sind Einzelläufe von 25 bis 45 Sekunden.

## Prüfen nach dem Bau
Ein Rennen und ein Zeitfahren bis ins Ziel, je einmal mit Raum, mit Hindernissen und ohne Wände; Netzspiel zu zweit; Vorschau gegen Spielbild; alle vorhandenen Vorlagen bytegleich;
Rekorde des Originals danach unverändert.

## Nachtrag: so gebaut
- Reine Farben gehen doch. Der Bau bringt eine eigene Farbfläche mit, deshalb ist nichts ausgegraut, und die Startlinie ist wie überall weiß statt eines Karo-Bilds.
- Die weichen Bögen sind übernommen: Die Computerfahrer brauchen an Hindernissen rund ein Viertel weniger Zeit je Runde.
- Beispielstrecke „Palmenbucht“.
