# Strecken-Editor Teil 21: Hindernisse im eigenen Editor, niedrige vordere Wand – Entwurf

Stand 2026-12-27, wartet auf Freigabe durch den Nutzer.

## Absicht

Hindernisse gehen bisher nur über Blender. Der eigene Editor soll ohne Blender auskommen. Dazu sieht man auf neuen Strecken die Figuren an zwei Stellen nicht: hinter der vorderen Wand und direkt
an Hindernissen. Beides gehört zusammen, denn sonst baut man sich mit dem neuen Werkzeug neue unsichtbare Stellen.

## Ziele

- Hindernisse setzen, verschieben, drehen, in Größe, Höhe und Farbe ändern, verdoppeln, löschen. Alles sofort in 2D und 3D zu sehen.
- Die automatische Fahrlinie führt von selbst um Hindernisse herum. Automatische Sammelteile und Rücksetzorte weichen ihnen aus.
- Die vordere Wand zeichnet sich von selbst niedriger. Figuren bleiben an jeder Wand zu sehen.
- Figuren stecken nicht mehr sichtbar in Hindernissen.

## Nicht-Ziele

- Neue Formen außer dem Kasten. Andere Formen aus Blender lassen sich verschieben, drehen, umfärben und löschen.
- Hindernisse auf Brücken (`boden`). Sie bleiben grau und kommen mit den Brücken im eigenen Editor.
- Deko, Bilder und Texturen auf Hindernissen wählen. Ein vorhandener Stil bleibt stehen, bis man eine Farbe nimmt.
- In 3D ziehen.
- Umgebaute Originalstrecken: Dort ändert sich nichts, ihre Pakete bleiben bytegleich.

## Anti-Ziele

- Der Editor zeigt etwas anderes, als gebaut wird → Fehlschlag.
- Die niedrige Wand lässt jemanden hinausfallen → Fehlschlag. Nur das Gezeichnete wird niedriger, die Sperre bleibt.
- Ziehen wird spürbar langsamer → Fehlschlag. Grenze wie bisher 50 ms, bei den längsten Strecken 100 ms.
- Öffnen und Speichern verändert Hindernisse, die niemand angefasst hat → Fehlschlag.

## Gemessen im Spiel (2026-12-27, Straße 1500 breit, Figur mit Gas gegen jede Seite)

| Fall | Ergebnis |
|---|---|
| Hindernis wie heute | Die Mitte der Figur kommt bis auf 1 bis 46 an die Kante. Der Körper steckt im Kasten oder verschwindet ganz, auch auf der Seite zur Kamera. |
| Hindernis 60 kleiner gezeichnet, als es sperrt | Deutlich besser, Kopf und Teile des Körpers sind immer da. An den Seiten zur Kamera wird sie noch angeschnitten, am stärksten an der langen. |
| Vordere Wand 500 hoch | Figur unsichtbar. |
| Vordere Wand 200 hoch | Kopf und Oberkörper zu sehen, Beine verdeckt. |
| Vordere Wand 120 hoch | Figur fast ganz zu sehen. |

Beim zweiten Fall zählen nur fünf von zwölf Stellen; an den anderen stand die Figur über 100 entfernt oder woanders, am 500 hohen Kasten überall. An den niedrigen Wänden stand sie 27 bis 78 vor der Wandlinie,
an der hohen 2 bis 18. Beides wird beim Bauen direkt an der Kante nachgemessen.

Der Bau legt die automatische Linie heute mitten durch Hindernisse und gibt nur Hinweise. Der vorhandene Umweg-Rechner fand bei 3 und bei 12 Hindernissen einen Weg. Er braucht 1,0 bis 1,7 s, dazu nach jeder
Änderung der Straße 0,7 bis 2,6 s für die Strecke.

## Ansätze

**Wie eine Figur am Hindernis sichtbar bleibt**

1. **Gezeichnet wird, was man im Editor sieht; gesperrt wird ringsum 60 mehr (gewählt).** Größe im Editor = Größe im Spiel. Kosten: Die Gasse daneben ist 60 schmaler, als sie aussieht. Der Editor
   zeigt die Sperre darum als dünne Linie.
2. **Gesperrt wird die Form, gezeichnet 60 weniger.** Am Spielverhalten ändert sich nichts, aber ein 120 breites Hindernis wäre unsichtbar, und der Editor müsste eine andere Größe zeigen als eingegeben.

Das gilt für alle Hindernisse auf der Straße neuer Strecken, auch für die aus Blender. Solche Strecken muss man einmal neu bauen; ihre Hindernisse sperren dann 60 mehr.

**Wie niedrig die vordere Wand wird**

1. **Nach Richtung abgestuft (gewählt).** Quer zum Blick der Kamera höchstens 120, bei 45° etwa 170, in Blickrichtung die eingestellte Höhe. In Kurven steigt die Oberkante so allmählich an.
2. **Überall dieselbe niedrige Höhe vorn.** Einfacher, gibt aber in jeder Kurve eine Stufe.
3. **Vordere Wand weglassen.** Beste Sicht, aber man sieht nicht, wo die Straße endet.

Kein Schalter: „Wandhöhe“ bleibt die Obergrenze, und wer überall niedrige Wände will, stellt sie dort ein.

**Woher der Umweg kommt**

1. **Der vorhandene Rechner, nach dem Loslassen im Hintergrund (gewählt).** Dieselben Regeln wie beim Bauen. Bis er fertig ist, fehlt die Linie kurz, der Rest des Editors läuft weiter.
2. **Ein schneller eigener Rechner für den Editor.** Sofort da, aber eine zweite Fassung der Regeln, die abweichen kann.

## Entwurf: was man sieht und tut

```
┌ Neu Öffnen Speichern ↶ ↷  [2D|Beides|3D]            [Fahren] ┐
│   2D von oben            │  3D            │ Hindernis 2      │
│   ╭─────────────╮        │                │ Breite    200    │
│   │   ┌╌╌╌╌┐ ○  │        │    ▟█▙         │ Länge     300    │
│   │   ╎▓▓▓▓╎─┘  │        │  ▁▁███▁▁       │ Höhe      200    │
│   │   └╌╌╌╌┘    │        │                │ Drehung    15°   │
│   ╰─────────────╯        │                │ Farbe     [■]    │
│ [Hindernis setzen]       │                │ [Verdoppeln][✕]  │
```

| Aktion | Bedienung |
|---|---|
| Setzen | Knopf „Hindernis setzen“ oder Taste H, dann auf die Straße klicken; Esc bricht ab |
| Wählen | anklicken, in 2D oder 3D; mit Umschalt mehrere |
| Verschieben | ziehen oder Pfeiltasten |
| Drehen | am runden Griff ziehen (mit Umschalt in 15°-Schritten) oder Zahl im Panel |
| Größe | an den Kanten ziehen oder Zahlen im Panel |
| Verdoppeln, löschen | Knöpfe, Strg+D und Entf |

- Ein neues Hindernis ist 200 × 200 groß, 200 hoch und nach der Straße ausgerichtet. 200, weil höhere mehr von der Straße dahinter verdecken.
- Liegen Straßenpunkt und Hindernis übereinander, gewinnt der Punkt. Punkte und Hindernisse sind nie zugleich gewählt.
- Die dünne gestrichelte Linie zeigt die Sperre.
- Verschiebt man die Straße, bleiben Hindernisse an ihrem Ort. Ihre Höhe folgt der Straße.
- Rückgängig, Sicherungskopie und die Frage beim Schließen gelten auch für Hindernisse.

**Meldungen**

- Ragt ein Hindernis über den Straßenrand, wird es sofort rot, mit Text und Sprung zur Stelle wie bei der Straße. Die Sperre darf über den Rand reichen, damit man es direkt an die Wand stellen kann.
- Steht es auf den Startplätzen, sagt der Editor das ebenfalls sofort.
- Findet die Linie keinen Weg, steht dort, an welchem Hindernis und was hilft: zur Seite rücken, schmaler machen oder Straße verbreitern. Die Linie braucht auf einer Seite 300 Platz neben der Sperre.
  Auf einer 800 breiten Straße muss ein 200 breites Hindernis darum aus der Mitte rücken.
- Bauen geht dann nicht. Heute baut es und die Computerfahrer hängen fest.

**Von Hand gesetzte Fahrlinie:** Sie bleibt unangetastet, wie bisher mit Hinweis. „Fahrlinie und Start automatisch“ macht daraus eine, die ausweicht.

## Entwurf: Aufbau

| Teil | Aufgabe |
|---|---|
| `project.py` | Hindernisse als Teil des Zustands lesen, prüfen und zurückschreiben. Nicht angefasste Einträge bleiben Wort für Wort. |
| `editor.json` | merkt sich zu jedem Kasten Mitte, Größe und Drehung, damit wiederholtes Drehen ihn nicht verzieht. Passt das nicht zu `track.json`, zählt `track.json`. |
| `blocks.py`, `stand.py` | auf neuen Strecken: Sperre 60 größer als die Form; Seiten zur Kamera in Stücke geteilt wie bei der hinteren Wand. |
| `road.py`, `base.py` | gezeichnete Höhe der vorderen Wand je Querschnitt; die Stoßkörper bleiben, wie sie sind. |
| `trackdir.py`, `course.py` | automatische Linie mit Umweg, Rücksetzorte und Sammelteile neben Hindernissen, für Bau und Editor dieselbe Rechnung. |
| `server.py` | Umweg als eigene Anfrage im Hintergrund; eine neue Änderung verwirft die alte Antwort. |
| `editor/hindernisse.js` (neu) | Bearbeiten und Treffen ohne Bildschirm, mit eigenen Tests. |
| `ansicht.js`, `panel.js`, `raum.js`, `app.js` | Griffe, Felder, Körper und niedrige Wand zeichnen, Tasten. |

`track.json` behält sein Format; Blender liest die Hindernisse weiter.

## Prüfung

- Alle Testsuiten. Pakete umgebauter Originalstrecken bytegleich; Stoßkörper der Wände auf neuen Strecken gleich wie vorher.
- Rechnerisch: Höhe der vorderen Wand über alle Richtungen, Hügel und Kurven; Form im Editor gleich den gebauten Flächen; Sperre genau 60 weiter.
- Öffnen und Speichern ohne Änderung lässt `track.json` gleich, auch mit Hindernissen aus Blender.
- Browser-Durchlauf: setzen, ziehen, drehen, verdoppeln, löschen, rückgängig, Meldungen, Zeit von der Maus bis zum Bild.
- Im Spiel: Figur an allen Seiten von drei Hindernissen und an der vorderen Wand in vier Richtungen, flach und am Hang; ein Rennen mit Computerfahrern über drei Runden mit Hindernissen; ein Vs-Lauf,
  weil seine Kamera hier noch nicht gemessen ist.
- Speicherbedarf einer langen Strecke mit und ohne Hindernisse.
- Eine Schlussprüfung des ganzen Codes.

## Was früh geklärt werden muss

1. Ob geteilte Seitenflächen die Figur direkt an der Kante ganz zeigen, auch an langen und hohen Kästen. Wenn nicht: Reihenfolge der Flächen wie bei der hinteren Wand anpassen.
2. Ob 120 für die vordere Wand reicht, wenn die Figur ganz an ihr steht; sonst niedriger.
3. Ob die Computerfahrer den Umweg im Rennen sauber fahren, auch bei zwei Hindernissen kurz hintereinander.

## Danach

Brücken im eigenen Editor, mit Hindernissen darauf, dann die Webseite.

## Was dem Umsetzer bleibt

Aussehen der Griffe, genaue Texte, Form der zusätzlichen Daten, Feinteilung der Flächen, Verlauf der Wandhöhe zwischen zwei Querschnitten.
