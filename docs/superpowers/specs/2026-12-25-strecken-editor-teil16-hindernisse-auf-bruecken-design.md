# Strecken-Editor Teil 16: Hindernisse, Start und Stockwerke auf Brücken – Entwurf

Stand 2026-12-25, vom Nutzer freigegeben. Abweichungen aus der Umsetzung stehen am Ende unter „Nachträge“ (N1 bis N24). Grundlage: `.superpowers/research/teil16-versuche.md` (git-ignoriert; die Belege kommen mit
diesem Teil in NOTES.md). Baut auf Teil 14 und 15 auf.

## Absicht

Auf eigenen Böden und Brücken kann man heute nur fahren. Teil 16 erlaubt dort Hindernisse und den Startplatz und lässt eine Brücke über
eine andere führen. Dazu behebt er unsichtbare Wände, die auf Brücken stehen, weil darunter ein Hindernis oder eine Originalwand steht.

## Ziele

- **Hindernis auf einem eigenen Boden**, auf Platte und Rampe. In Blender: draufstellen, fertig.
- **Startplatz auf einem eigenen Boden**, auf Platte und Rampe.
- **Zwei eigene Böden übereinander**, wenn dazwischen genug Platz ist.
- **Keine unsichtbare Wand** auf einer Brücke durch etwas, das darunter steht.
- Die Fahrlinie weicht Hindernissen auch auf Brücken aus und dort, wo die Straße hoch über dem waagrechten Boden liegt (FROZENPO).
- Warnung, wenn der Start hinter Punkt 0 der Fahrlinie liegt.
- Offene Fahrten aus Teil 15 nachholen.

## Nicht-Ziele

- Hindernisse, auf die man springen kann. Sie bleiben wie heute nicht überspringbar.
- Eine Rampe, die **auf** einem anderen eigenen Boden steht. Sie muss an dessen Kante beginnen oder daneben.
- Die Lücke an der Naht zweier Plattenstücke (siehe „Bekannte Grenzen“).
- Hindernisse über mehrere Böden oder über einen Knick hinweg.
- `blocks.MAX_OVERLAP` lockern. Die Begründung der Grenze ist nach der Messung zweifelhaft, sie stört aber niemanden.
- Erlaubte Abkürzungen, Flughöhen, ganz neue Strecken.

## Anti-Ziele

- Ein Projekt, das heute baut, scheitert → Fehlschlag.
- Es ergibt andere Bytes, ohne unter „Gewollte Änderungen“ zu fallen → Fehlschlag.
- Ein Hindernis hält unten nicht mehr, weil es oben frei gemacht wurde → Fehlschlag.
- Verschiedene Bytes auf verschiedenen Rechnern (Netplay) → Fehlschlag.

## Belege

Im Spiel gemessen auf RATMAZE1, außer wo etwas anderes steht. Die Flächen stammen aus einem Wegwerf-Bauer, nicht aus dem Editor.

- **Hindernis auf der Brücke:** Die heutige Bauform hält auf Platte und Rampe je 10 von 10, im geerbten und im eigenen Abschnitt.
  Daneben kommt man vorbei, darunter bleibt es frei, 16 von 16 Sprüngen bleiben unten.
- **Hindernis unter der Brücke:** oben eine unsichtbare Wand, 10 von 10. Mit Obergrenze: oben 15 von 15 frei, unten hält es
  10 von 10. Die Grenze war nur im Arbeitsspeicher gesetzt, noch nicht gebaut.
- **Originalwand unter einer 1000 hohen Brücke:** ebenso, 5 von 5. Mit Obergrenze 3 von 3 frei; zwei weitere Fahrten trafen die nicht umgestellte Nachbarwand.
  Gerechnet über 1120 Linienkanten: 0 Fälle bei Höhe 400 und 600, 22 bei 1000, 42 bei 1500.
- **Start:** Auf Platte und Rampe (18° und 33°) stehen alle 5 Figuren richtig. Rücksetzen auf der Brücke: 120 von 120.
- **Start hinter Punkt 0:** Bei 422 und 822 dahinter bekamen 15 von 16 Rivalen sofort eine Runde, der Spieler nicht; auch ohne Brücke. Bei 22 dahinter nicht.
  Gerechnet: Auf allen 38 normalen Strecken liegt der Start 21 bis 509 **vor** oder neben Punkt 0, dahinter nur auf BONUS2 bis BONUS4, höchstens 110.
- **Zwei Böden übereinander:** 74 von 75 Fahrten sauber, die eine ist ungeklärt, endete aber richtig. Bei 246 Platz frei, bei 245 eine Wand.
- **Rivalen:** Mit Umweg-Linie 14 von 14 vorbei. Ohne kam einer von vier in 60 s nie vorbei.
- **Höhenregel:** Die heutige Grenze von 500 urteilt bei 76 von 523 Paaren aus Linienpunkt und Boden falsch, verteilt auf 10 Strecken,
  auf FROZENPO bei 28 von 28 (gerechnet). In der Gegenrichtung gibt es keinen Fall.

## Ansätze

**Unsichtbare Wand über einem Hindernis**

1. **Obergrenze am Hindernis (empfohlen).** Ein Wert im Kopf des Quaders. Das Hindernis verhält sich unten wie bisher.
2. **Deckel dazu.** Wirkt wie ein echter Körper, aber dann kann man auf Hindernisse springen. Das ändert das Spielgefühl.
   Bleibt Ausweichweg, falls 1 gebaut nicht trägt.
3. **Nur warnen.** Billig, aber „Hindernis unter der Brücke“ ginge weiter nicht.

**Wie ein Hindernis zu seinem Boden kommt**

1. **Name des Bodens in `track.json`, Blender trägt ihn ein (empfohlen).** Eindeutig, und vorhandene Projekte bleiben unberührt.
2. **Build rät aus der Lage.** Heute steht keine Höhe in `track.json`; unter einer Brücke wäre es mehrdeutig.

## Entwurf

### 1. Hindernis auf einem eigenen Boden

- Neues Feld im Hindernis: `"boden": "<Name>"`, der `name` eines Eintrags aus `befahrbar`. Ohne das Feld gilt alles wie heute.
  Tragen zwei Einträge diesen Namen, ist das ein Fehler.
- Der Umriss muss ganz auf diesem Eintrag liegen, und alle berührten Flächen müssen in **einer Ebene** liegen. Sonst Fehler mit Rat zum Teilen.
- Unterkante: folgt dem Boden, auf der Rampe also schräg. Oberkante: waagrecht, `height` über dem **höchsten** Punkt des Bodens unter dem Umriss.
- Es kommt in den Abschnitt, der den Boden trägt. Liegen mehrere Abschnitte unter dem Umriss, zählt der mit der kleinsten Nummer
  (Setzung; im Spiel zu prüfen).
- Diese Hindernisse werden **nach** den Böden gebaut, alle anderen bleiben an ihrer Stelle.
- `boden` und `section` zusammen sind ein Fehler.
- Die Grenzen für Höhe, Wandstile und Bilder gelten unverändert.

### 2. Obergrenze

Eine Wand sperrt heute bis 1960 über ihrer Oberkante. Gibt es über ihr eine befahrbare Fläche, endet sie künftig **100 unter dieser Fläche**.

- Das gilt für eigene Hindernisse und Originalwände, wenn eine eigene Fläche darüber liegt.
- Für eigene Hindernisse gilt es auch, wenn eine **Originalstraße** darüber liegt (Beispiel BATH, rund 1570 über dem Boden).
- Als „darüber“ zählt eine Fläche, die den Umriss mit Inhalt überdeckt und überall höher liegt als die Oberkante. Bei mehreren zählt die niedrigste.
- Ragt das Hindernis durch die Fläche, bleibt es, wie es ist, und es gibt einen Hinweis.
- Originalwände ändert der Build nur, wenn ihre Wirkung die eigene Fläche heute erreicht.

**Vor dem Bau zu klären (erste Aufgabe):** die Obergrenze einmal echt bauen und fahren, alle Stellen im Spiel suchen, die diesen Wert lesen, und
Kamera und Rivalen an einer geänderten Originalwand prüfen. Trägt sie bei Hindernissen nicht, melde ich mich mit Ansatz 2. Trägt sie nur
bei Originalwänden nicht, bleibt es dort bei einem Hinweis.

Unsere eigenen Leser dieses Wertes (`headroom`, `respawn`, `start`, `line`) müssen die Obergrenze kennen.

### 3. Startplatz

- Im Bau ändert sich nichts; der Start trägt seine Höhe schon.
- Die Prüfung nimmt für Hindernisse und Wände die Regel des Spiels samt Obergrenze statt der groben 500.
  Fälle, die erst dadurch auffallen, sind ein **Hinweis**, kein Fehler, denn solche Projekte bauen heute.
- Steht ein Startplatz auf einem eigenen Boden, müssen alle vier bekannten Plätze auf eigenem oder echtem Boden stehen, sonst Hinweis.
- Liegt der Start mehr als **110** hinter Punkt 0, gemessen entlang der Linie, kommt ein Hinweis auf den Rundenfehler. 110 ist der größte Wert
  der Originale; die genaue Schwelle liegt zwischen 22 und 422. Vorher wird der Fehler mit dem echten Werkzeug bestätigt.

### 4. Zwei eigene Böden übereinander

- Erlaubt, wenn die obere Fläche eine Platte ist (`offen`) und unter ihrer Unterseite überall mindestens **246** Platz bis zur unteren Fläche sind.
- Sonst bleibt es ein Fehler, jetzt mit dem fehlenden Maß. Eine massive Fläche über einer anderen ist immer ein Fehler.
- `drive.clearance` rechnet die eigenen Böden mit. Kopfraum und Rücksetzorte ebenso.
- Eine Brücke über einer anderen kann einen eigenen Abschnitt bekommen wie in Teil 15; `bridge.verdict` prüft beide mit allen Böden.
- Belegt sind zwei Ebenen übereinander über dem Boden, mehr lehnt der Build ab.

### 5. Fahrlinie

- Der Umweg läuft auch um Hindernisse auf eigenen Böden. Neue Punkte liegen auf dem Boden des Hindernisses.
- Der Umweg darf den Boden nicht verlassen. Auf einer schmalen Brücke geht er deshalb oft nicht (Abstand 300 je Seite); dann eine Meldung mit Rat.
- Ob ein Hindernis die Linie betrifft, entscheidet die Regel des Spiels: Füße von 1960 über der Oberkante, oder der Obergrenze, bis 245 unter dem Boden.
- Dieselbe Regel gilt für den Hinweis „Die Fahrlinie läuft durch Hindernis N“, der heute die Höhe nicht beachtet.
- Der Build verlegt weiterhin keine Linie von selbst; das tun nur der Knopf in Blender und der Befehl `line`.

### 6. Blender

- Beim Export sucht das Add-on den Boden unter jedem Hindernis: Liegt der Umriss auf einem eigenen Boden und die Unterkante höchstens 100 über oder
  unter ihm, trägt es `boden` ein und meldet es. Liegen zwei in Reichweite, zählt der nähere.
- Beim Import steht das Hindernis auf seinem Boden, auf der Rampe mit schräger Unterkante, und bleibt beim erneuten Export gleich.
- Keine neuen Schaltflächen.

### Meldungen

| Art | Text |
|---|---|
| Fehler | „Hindernis <n>: Den Boden <name> gibt es nicht.“ |
| Fehler | „Hindernis <n>: Der Name <name> kommt mehrmals vor; Boden umbenennen.“ |
| Fehler | „Hindernis <n>: liegt nicht ganz auf <name>; verschieben oder kleiner machen.“ |
| Fehler | „Hindernis <n>: liegt über einem Knick von <name>; dort teilen.“ |
| Fehler | „Hindernis <n>: boden und section gehen nicht zusammen; section weglassen.“ |
| Fehler | „Befahrbar <a>: Über <b> sind nur <m> Einheiten Platz, nötig sind 246; höher legen oder dicke verringern.“ |
| Fehler | „Befahrbar <a>: steht massiv auf <b>; Rampe neben der Fläche beginnen lassen oder unten offen setzen.“ |
| Fehler | „Befahrbar <a>: mehr als zwei eigene Böden übereinander gehen nicht.“ |
| Hinweis | „Hindernis <n> ragt durch <name> und sperrt auch oben.“ |
| Hinweis | „Der Start liegt <m> Einheiten hinter Punkt 0 der Fahrlinie; die Rivalen bekommen dann sofort eine Runde gutgeschrieben. Start davor setzen.“ |
| Hinweis | „Neben Hindernis <n> ist auf <name> kein Platz für die Fahrlinie; Hindernis schmaler oder Brücke breiter bauen.“ |

## Gewollte Änderungen an vorhandenen Projekten

Andere Bytes als heute ergeben nur:

1. eigene Hindernisse, über denen eine eigene Fläche oder eine Originalstraße liegt,
2. eigene Flächen über Originalwänden, deren Wirkung sie erreicht.

In beiden Fällen steht oben heute eine unsichtbare Wand. Solche Projekte einmal neu bauen. Alles andere bleibt bytegleich.

## Netplay

Alles steht in der `.GT`; der vorhandene Paketabgleich erzwingt gleiche Daten.

## Prüfung

- **Einheitentests:** jede Meldung; Hindernis auf Platte und Rampe, geerbter und eigener Abschnitt; Grenze 245/246; Obergrenze mit einer, zwei und
  keiner Fläche darüber; Höhenregel an beiden Enden; Start bei 110 und 111 hinter Punkt 0; Blender hin und zurück.
- **Bytegleich:** alle vorhandenen Ordner und 41 frische Exporte, außer den zwei gewollten Fällen; diese werden einzeln aufgelistet.
- **Alle 41 Strecken:** Musterbrücken mit Hindernis oben und unten; Umweg an den 76 Stellen nachrechnen.
- **Im Spiel, über den echten Weg aus Blender:** Hindernis oben und unten, Originalwand unter hoher Brücke, Start auf Platte und Rampe, zwei
  Böden übereinander, FROZENPO mit Umweg, Rennen mit Rivalen über mehrere Runden; mindestens drei Strecken.
- **Nachgeholt aus Teil 15:** zwei Kreuzungen auf einer Strecke, Zeitfahren mit fliegendem Start, Zweikampf mit mehr als zwei Figuren,
  Netplay mit Delay und Rollback auf einer Kreuzung (FIGEIGHT), Vergleich der Prüfsummen.

## Bekannte Grenzen für die Anleitung

- Ein Hindernis kann man nicht überspringen, auch wenn es niedrig ist.
- Neben einem Hindernis Platz lassen: 150 reichen der Figur, die automatische Linie braucht 300.
- **Naht:** Genau auf der Kante zwischen zwei Plattenstücken (1 Einheit breit) springt die Figur von unten durch die Platte, 5 von 5; daneben 0 von 30.
  Eine Behebung würde die Bytes jeder Brücke ändern; dafür ist der Fall zu selten.

## Dem Bauenden überlassen

Schnitt der Module, Reihenfolge der Aufgaben nach der ersten, Verfahren für die Ebenenprüfung.

## Nachträge (2026-12-25)

Entscheidungen aus der Umsetzung, die vom Text oben abweichen oder ihn ergänzen. Es gilt der Nachtrag.

**Hindernis auf einem eigenen Boden**

- **N1 Rand (zu 1):** Der Umriss darf bis 2 Einheiten über den Rand ragen. Grund: Durch das Runden an schrägen Kanten wurden bündige Geländer in 328 von 500
  Fällen abgelehnt.
- **N2 Knick (zu 1):** Eine Fläche zählt erst, wenn der Umriss mehr als 2 in sie hineinreicht. Grund: Bündig am schrägen Knick wurden 317 von 500 abgelehnt. Das
  Hindernis kann dafür bis 2 über dem Knick hängen.
- **N3 Doppelter Name (zu 1):** `blocks.apply` bekommt dafür zusätzlich die Einträge aus `befahrbar`. Grund: Aus den fertigen Böden ist ein doppelter Name nicht zu erkennen.
- **N4 Sektion (zu 1):** „Kleinste Nummer“ ist im Spiel bestätigt; die andere Wahl geht auch.

**Obergrenze**

- **N5 Tor:** Die gebaute Grenze trägt bei Hindernissen und Originalwänden. Ansatz 2 (Deckel) war nicht nötig.
- **N6 Durchragen (zu 2):** Ragt ein Hindernis durch eine Fläche, gilt die Grenze unter der nächsthöheren trotzdem. Grund: Auf FROZENPO blieb sonst an 28 von 28 Stellen eine
  unsichtbare Wand ohne Hinweis.
- **N7 Rand (zu 2):** Eine Fläche gibt nur eine Grenze oder gilt als durchragt, wenn der Umriss mehr als 2 in sie hineinreicht. Grund: Sonst hilft das empfohlene Teilen an
  schrägen Kanten nicht (588 von 800), und Rundungssplitter gäben falsche Hinweise. Ein höchstens 2 breiter Streifen am Rand kann weiter sperren.
- **N8 Standboden (zu 2):** Flächen bis 75 über dem Boden der Wand geben keine Grenze. Grund: Sie gehören zu ihrem Boden, das Hindernis soll dort sperren.
- **N9 Überspringbar (zu „Nicht-Ziele“):** Ragt eine Wand unter einer niedrigen Fläche hervor, kann man sie daneben überspringen (5 von 5). Die Grenze wird trotzdem gesetzt,
  dazu kommt ein Hinweis mit dem Rat zu teilen. Grund: Eine unsichtbare Wand auf der Brücke wäre schlimmer, und Teilen behebt es (20 von 20). Das weicht von „nicht überspringbar“ ab.
- **N10 Wann der Hinweis kommt:** Wenn die Grenze weniger als 610 über dem höchsten Platz liegt, auf dem eine Figur an der Wand stehen kann. Flächen derselben Brücke zählen
  nicht als Absprung, sonst käme er bei fast jeder Brücke über einer Wand.
- **N11 Originalwände:** Nur Typ 1, und es zählt der wirkliche Umriss statt des Quaders, weil dieser bei 54 von 399 größer ist.

**Zwei Böden, Start**

- **N12 `drive.clearance` (zu 4):** Rechnet die eigenen Böden nicht mit. Grund: Die Prüfung der Paare deckt dieselben Fälle ab und kann das fehlende Maß nennen.
- **N13 Runde beim Start (zu 3, Meldungen, „110“):** Die Grenze 110 ist falsch; bei 110 bekamen 3 von 4 Rivalen eine Runde, auch direkt auf Punkt 0 noch 2 von 4. Der Hinweis kommt jetzt,
  sobald ein bekannter Platz räumlich näher an Punkt 1 liegt als Punkt 0. Das ist die Regel des Spiels. Knapp davor (bis etwa 20) kann er zu viel warnen. Der Text ist entsprechend anders.
- **N14 Fehler oder Hinweis am Start (zu 3):** Was vorher Fehler war, bleibt Fehler, außer eine Obergrenze gibt den Platz frei. Hindernisse mit `boden` sind immer Fehler, denn alte Projekte haben keine.
  Der Text „steht neben der Brücke“ fehlte in der Tabelle.

**Fahrlinie**

- **N15 Befahrbar (zu 5):** Jedes Stück eines Umwegs muss auf seiner Höhe befahrbar sein (Stufe höchstens 75), auch neben Rampen und ohne eigene Böden; sonst eine Meldung. Grund: Die Prüfung auf allen Strecken
  fand Umwege durch Wände und über Straßenkanten. Manche Umwege muss man deshalb von Hand legen.
- **N16 Höhe (zu 5):** Verläuft die Linie mehr als 500 über dem Boden des Hindernisses, behält der Umweg die Höhe der Linie (FROZENPO).
- **N17 „kein Platz“ (Meldungen):** Beim Knopf ist das ein Fehler, kein Hinweis, denn es gibt dann keine neue Linie. Der Build ist nicht betroffen. Weitere Texte: Linie läuft durch eine Brücke,
  Auffahrt blockiert, Hindernis ragt durch die Brücke.
- **N15, Ergänzung:** Ein Umweg darf nur dort von der Straße fallen, wo es die Linie in der Nähe (600) auch tut, höchstens 75 tiefer und auf Boden gleicher Höhe. Der Knopf nennt
  dann die Stelle. Grund: Vorher entschuldigte irgendein Sturz der Linie jeden Sturz des Umwegs, ohne Meldung (BATHROOM, STUDENT).

**Blender**

- **N18 Ragt durch (zu 6):** Ragt ein Hindernis durch einen eigenen Boden, ohne darauf zu stehen, warnt der Export. Grund: Ein mittig auf die Brücke gesetzter Würfel landete sonst still darunter.
- **N19 Ältere Szenen (zu 6):** In Szenen aus einem älteren Import bekommt ein Hindernis kein `boden`, wenn es schon ohne in `track.json` steht oder genau auf einer Bodenhöhe liegt. Grund: Vorhandene Projekte
  dürfen sich nicht ändern. Dafür einmal neu importieren; der Export warnt.

**Zusätzlich behoben**

- **N20 Runden des Spielers („Gewollte Änderungen“):** Nach einem automatischen Umweg zählten die Runden des Spielers manchmal nie (im Spiel 2 von 3 Szenen). Der Build verteilt dort jetzt die Zellen neu. **Dritte gewollte Änderung an Bytes:**
  Projekte mit geänderter Linie, denen auf der Linie oder bis 100 daneben ein Knoten fehlt. Hat die Originallinie daneben dieselbe Lücke, zählt sie nicht. Geht es nicht, kommt ein Hinweis; bis 200
  daneben nur bestmöglich und ohne Hinweis.
- **N21 Abzweigungen:** RATMAZE2 ließ sich über Blender gar nicht bauen, NURSERY nicht mit verschobenen Punkten. Punkte verschieben geht jetzt; der Knopf bleibt dort gesperrt.

**Nicht gebaut, Prüfung**

- **N22 Rivalen unter der Brücke:** Sie verfehlen Rampen kurz nach einer Kurve. Nur ein Rat in der Anleitung, keine Prüfung. Grund: Ihre Lenkung verlässlich vorherzusagen ist ein eigener Teil.
- **N23 TOYSWEEP:** Der fehlende Hinweis auf eine Originalwand im Rampenfuß bleibt, wie er vor Teil 16 war. Eine Änderung hätte die Bedeutung des Hinweises verändert.
- **N24 Prüfung:** Originalwände unter einer Brücke sind nur auf RATMAZE1 gefahren. Im Netplay hat das Spiel nie wirklich zurückgespult. Die letzten Prüfungen wurden auf Wunsch des Nutzers verkürzt.
- **N25 Umweg im Spiel:** RATMAZE1, FROZENPO und FLYONBEE gefahren, Runden zählen, auf RATMAZE1 auch auf der anderen Seite des Hindernisses. RATMAZE2 und JAP nicht belegt. Auf der Brücke fallen Rivalen in einen Spalt neben ihr; das war vor der letzten Korrektur ebenso (4 Stürze in 4 Rennen, danach 4 in 5) und steht als Rat in der Anleitung.
