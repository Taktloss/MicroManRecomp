# Strecken-Editor Teil 23: Deko, Bilder und Texturen – Entwurf

Stand 2026-12-28, vom Nutzer freigegeben und gebaut. Messwerte in NOTES.md, „Deko, Bilder und Texturen auf neuen Strecken“.

## Absicht

Eigene Strecken schweben bisher einfarbig im Dunkeln. Nach diesem Teil stehen Bäume, Häuser, Schilder und Bögen daneben, und Wände, Boden und Hindernisse tragen Bilder statt nur Farben. Alles geht im
eigenen Editor, ohne Blender. Wunsch des Nutzers: Deko im Editor, dazu „auch andere Wandtexturen und so“.

## Ziele

- Fertige Teile neben, über und unter die Straße setzen, verschieben, drehen, in der Größe ändern, verdoppeln, löschen.
- Für Wände, Boden, Hindernisse und Deko dieselbe Auswahl: Farbe, mitgeliefertes Muster, eigenes Bild oder Textur aus dem Spiel.
- Die 3D-Vorschau zeigt diese Bilder wirklich, nicht nur ihre Durchschnittsfarbe.
- Der Editor sagt, wenn Deko die Fahrer verdeckt, wenn man sie nie sieht und wenn der Platz für Bilder knapp wird.

## Nicht-Ziele

- Freies Modellieren und 3D-Dateien laden. Dafür bleibt Blender; solche Deko ist im Editor weiter grau zu sehen und bleibt stehen.
- Feste Deko, gegen die man fährt. Dafür gibt es die Hindernisse.
- Bewegte Deko, Licht, Geräusche.
- Verschiedene Wände oder Böden auf einer Strecke, etwa erst Ziegel, dann Holz. Wie bisher wechseln sich höchstens zwei Bilder oder Farben ab.
- Texturen anderer Strecken als der Vorlage.

## Anti-Ziele

- Deko ändert das Rennen: Weg der Computerfahrer, Runden, Zusammenstöße → Fehlschlag.
- Strecken ohne Deko und ohne neue Bilder bauen anders als vorher → Fehlschlag. Ihre Pakete bleiben bytegleich.
  **Beim Bauen geändert:** Das gilt nur noch für umgebaute Originalstrecken. Neue Strecken unterscheiden sich in Malreihenfolge und Licht der Flächen, weil sonst auf Toysweep die Wiese die Straße verdeckt.
- Texturen des Spiels landen im Streckenordner oder im Repository → Fehlschlag. Der Editor liest sie bei jedem Öffnen von der eigenen Disc.
- Ziehen wird spürbar langsamer → Fehlschlag. Grenze wie bisher 50 ms, bei den längsten Strecken 100 ms.

## Im Spiel ausprobiert (2026-12-28, Wegwerf-Fassung, RATMAZE1 als Vorlage)

Oval mit Mauerbild an den Wänden, Holzbild auf dem Boden und 28 Deko-Einträgen aus 204 Flächen: Nadelbäume, flache Bilderbäume, zwei Häuser, zwei Bögen über der Straße. Ein Rennen, 5 Figuren, 38 s.

| Frage | Ergebnis |
|---|---|
| Rennen | Niemand scheidet aus, alle zählen Runden. |
| Bilder auf Wand und Boden | sehen gut aus, Fugen und Dielen laufen sauber um die Kurven |
| Bäume, Haus, Bogen | werden gezeichnet, man fährt unter dem Bogen durch |
| Deko weiter weg | **Der Bau lehnt sie heute ab**, auch ein Haus gleich neben der Straße. Hängt man sie an das nächste Straßenstück, zeichnet das Spiel sie. |
| Haus auf der Kameraseite | **verdeckt die Fahrer**, hier sogar den halben Start |

Die Kamera blickt immer in dieselbe Richtung und steil nach unten. Gerechnet verdeckt ein Gegenstand der Höhe h alles bis 0,66 · h hinter sich. Vom Boden sieht man rund 1500 zu jeder Seite der Figur.

**Nicht ausprobiert:** ob weit entfernte Deko plötzlich erscheint oder verschwindet, große Bodenflächen unter der Straße, Zweikampf und Netplay, andere Vorlagen, viele hundert Flächen auf einer neuen Strecke.

## Ansätze

**Woher die Deko kommt**

1. **Fertige Teile mit Einstellungen (gewählt).** Ein Klick, und es steht da. Größe, Farbe und Bild lassen sich ändern. Alles hält von selbst die Regeln des Spiels ein, etwa kleine Flächen.
2. **Nur Grundkörper** (Kiste, Säule, Platte), aus denen man selbst baut. Freier, aber ein Baum wird zur Bastelei.
3. **3D-Dateien laden.** Am freiesten, braucht aber ein anderes Programm und viele Prüfungen. Kann später dazukommen.

Von 2 steckt das Nützlichste mit drin: Kiste, Säule und Schild gehören zu den fertigen Teilen.

**Was Wände und Boden zeigen können**

1. **Eine gemeinsame Auswahl für alles (gewählt).** Einmal lernen, überall gleich.
2. **Nur eigene Bilder.** Weniger Arbeit, aber wer keine Bilder hat, bekommt nichts Neues.
3. **Nur Texturen des Spiels.** Mice N Easy hat davon nur 4, das reicht nicht.

## Entwurf: was man sieht und tut

```
┌ 2D von oben ─────────────────────┐  ┌ Deko ──────────────────┐
│ [Hindernis setzen] [Deko setzen▾]│  │ Nadelbaum              │
│    ▲ ▲      ╭────────╮           │  │ Größe      600         │
│   ▲      ╭──╯  ▭▭    ╰──╮  ♣     │  │ Höhe       900         │
│          │     Haus     │        │  │ Drehung     15°        │
│          ╰──╮        ╭──╯  ♣     │  │ Über Straße  0         │
│             ╰═ Bogen ╯           │  │ Aussehen  [■ Grün   ▾] │
└──────────────────────────────────┘  └────────────────────────┘
```

**Teile**

| Teil | Einstellungen außer Ort und Drehung |
|---|---|
| Laubbaum, Busch | Größe, Bild (zwei gekreuzte Bilder mit durchsichtigem Rand) |
| Nadelbaum | Breite, Höhe, Farbe |
| Haus | Breite, Länge, Höhe, Wände, Dach (flach oder spitz) |
| Kiste, Säule | Breite, Länge, Höhe, Aussehen |
| Schild | Breite, Höhe, Bild, mit oder ohne Pfosten |
| Bogen | setzt sich quer über die Straße und passt sich ihrer Breite an; Höhe, Pfosten, Bild am Balken |
| Zaun | Länge, Höhe, Aussehen |
| Bodenfläche | Breite, Länge, Aussehen; liegt unter der Straße, zum Beispiel Wiese oder Sand |

- **Setzen, ziehen, drehen, Kanten ziehen, Strg+D, Entf, Strg+Z** wie bei Hindernissen. Neue Teile stehen so hoch wie die nächste Straße.
- Deko und Hindernisse sehen in 2D verschieden aus: Hindernisse gefüllt mit kräftigem Rand, Deko heller mit dünnem Rand.
- **Aussehen** öffnet überall dieselbe Auswahl mit vier Reitern: **Farbe**, **Muster** (Ziegel, Holz, Stein, Pflaster, Gras, Sand, Blech, Karo und Laub, von uns gezeichnet),
  **Eigenes Bild** und **Aus dem Spiel** (Texturen der gewählten Vorlage).
- Für Wände und Boden gibt es wie bisher zwei Felder, die sich abwechseln. Beide gleich ergibt eine durchgehende Mauer.
- Der Editor verkleinert eigene Bilder auf höchstens 256 × 256 und legt sie in den Streckenordner. Voreingestellt sind 16 Farben. Die übrigen Farbstufen bleiben in Blender, vorhandene werden nicht angetastet.
- Unter der Auswahl steht der Platz: „Bilder belegen 12 von 172“. Er hängt von der Vorlage ab:

| Ersetzte Strecke | Platz (Kacheln) | Bilder 128 × 128, höchstens etwa | Texturen im Spiel |
|---|---|---|---|
| Mice N Easy | 172 | 42 | 4 |
| Half Pipe Dream | 104 | 25 | 47 |
| Blade Runners | 88 | 21 | 159 |
| Blueprint Sprint | 64 | 15 | 58 |
| All Over The Shop | 52 | 12 | 158 |

Viele der Texturen im Spiel sind winzige Schnipsel. Die Auswahl zeigt die großen zuerst.

**Meldungen**

- Verdeckt die Straße: Hinweis mit Stelle, bauen geht. In „Fahrt“ sieht man es genauso wie im Spiel.
- Steht so weit weg, dass die Kamera es nie zeigt: Hinweis.
- Ragt in die Fahrbahn, niedriger als eine Figur springt: Hinweis, dass man hindurchfährt.
- Kein Platz mehr für Bilder oder zu viele Flächen: rot, bauen geht nicht.

## Entwurf: Aufbau

| Teil | Aufgabe |
|---|---|
| `schmuck.py` (neu) | macht aus einem Teil mit Einstellungen seine Flächen, höchstens 1024 lang, mit Bildlage; ganze Zahlen, auf jedem Rechner gleich |
| `muster.py` (neu) | zeichnet die mitgelieferten Muster als PNG; keine Bilddateien im Repository nötig |
| `decor.py` | hängt auf neuen Strecken Deko außerhalb der Raster an das nächste Straßenstück; umgebaute Originalstrecken behalten die alte Regel |
| `sicht.py` (neu) | rechnet mit der Kamera aus Teil 20, was verdeckt oder nie zu sehen ist |
| `project.py`, `server.py` | Teile im Zustand, Bilder annehmen, Texturen der Vorlage als Bild liefern, Platz melden |
| `deko.js`, `auswahl.js` (neu) | Bedienung der Teile, die gemeinsame Auswahl |
| `ansicht.js`, `raum.js`, `ansicht3d.js`, `panel.js`, `app.js` | zeichnen, Bilder in 3D, Panel |

**Dateien:** In `track.json` steht Deko wie bisher als Flächen unter `decor`; Bau und Blender bleiben dabei, wie sie sind. Die Einstellungen der Teile stehen in `editor.json`, mit einer Prüfsumme der
Flächen. Hat jemand die Flächen in Blender geändert, gilt `track.json`, und das Teil ist im Editor ein grauer Körper. So machen es die Hindernisse schon. Muster und eigene Bilder liegen
unter `textures/eigene/` und stehen unter `images`. Texturen des Spiels stehen nur mit ihrer Nummer in `track.json`.

**Netplay:** Deko und Bilder sind Teil des Streckenpakets, alle brauchen dasselbe. Sie berühren keine Spiellogik.

## Prüfung

- Alle Testsuiten; Pakete ohne Deko und ohne neue Bilder bytegleich, umgebaute Originalstrecken auch.
- Rechnerisch: jedes Teil in kleinster und größter Form, gedreht, an jeder Stelle der Karte. Der Bau nimmt es an oder der Editor hat es vorher gemeldet.
- Rechnerisch: Böden, Wände, Wegpunkte und Fahrlinie sind mit und ohne Deko gleich.
- Browser-Durchlauf: jedes Teil setzen, Muster und eigenes Bild wählen, rückgängig, speichern, wieder öffnen, Zeit von der Maus bis zum Bild.
- Im Spiel: eine geschmückte Strecke auf Mice N Easy und eine auf einer Vorlage mit vielen Texturen, je ein Rennen; Vergleich Vorschau gegen Spiel; ein Zweikampf mit zwei Netplay-Teilnehmern.
- Eine Schlussprüfung des ganzen Codes.

## Was früh geklärt werden muss

1. **Aufploppen:** Erscheint Deko plötzlich, wenn man sich ihrem Straßenstück nähert? Dann muss sie an das Stück, von dem aus man sie zuerst sieht.
   **Gemessen:** Es ploppt nichts auf.
2. **Bodenfläche:** Das Spiel sortiert nach mittlerer Tiefe. Wie tief muss sie unter der Straße liegen, damit sie Straße und Figuren nie verdeckt? Geht es nicht sauber, entfällt das Teil.
   **Gemessen:** ab 400 sauber, gebaut mit 600.
3. **Menge:** Wie viele Flächen verträgt eine neue Strecke, bevor es ruckelt oder das Paket 8 MB verlangt? Danach richtet sich die Grenze im Editor.
   **Gemessen:** 2000 Flächen kosten kein Tempo; das ist die Grenze.
4. **Vorlagen:** Half Pipe Dream hat kein „beleuchtet“, die anderen haben eigene Eigenheiten. Je Vorlage einmal bauen und ansehen.
   **Ergebnis:** Alle fünf gehen, seit jede Fläche dieselbe Malreihenfolge und neutrales Licht bekommt.

## Danach

Verschiedene Wände und Böden je Abschnitt, umgebaute Originalstrecken im eigenen Editor, dann die Webseite.

## Was dem Umsetzer bleibt

Genaue Maße und Formen der Teile, Aussehen der Muster, Anordnung der Auswahl, ab wie viel verdeckter Straße der Hinweis kommt.
