# Strecken-Editor Teil 24: Originalstrecken im eigenen Editor – Entwurf

Stand 2026-12-28, vom Nutzer freigegeben. Beim Planen geändert: Texturen, Fahrlinie und Bodenfläche, siehe dort.

## Absicht

Der eigene Editor öffnet bisher nur neue Strecken. Wer eine Strecke des Spiels umbauen will, braucht Blender. Nach diesem Teil öffnet er auch die 41 Strecken des Spiels: ansehen, Hindernisse
und Deko daraufstellen, Texturen ersetzen, bauen, fahren. Wunsch des Nutzers: ein echter eigenständiger Editor, Blender so weit es geht heraushalten.

## Ziele

- Unter „Neue Strecke“ gibt es zusätzlich „Strecke des Spiels umbauen“ mit allen 41 Strecken.
- Die Strecke ist zu sehen: von oben und in 3D, mit ihren Texturen, dazu Fahrlinie und Start.
- Hindernisse und Deko setzen, verschieben, drehen, verdoppeln, löschen, mit derselben Bedienung und derselben Auswahl für das Aussehen wie bei neuen Strecken.
- **Hindernisse gehen überall auf der Straße**, nicht nur auf den wenigen waagrechten Ebenen wie heute. Das hilft auch Blender.
- Die Computerfahrer fahren von selbst um Hindernisse herum.
- Eine Textur der Strecke durch ein Muster oder eigenes Bild ersetzen, etwa den Küchenboden durch Gras.
- Name und Bild in der Streckenauswahl, Bauen, Fahren und Installieren wie bisher.
- Ordner aus Blender lassen sich öffnen und umgekehrt.

## Nicht-Ziele

Das kommt in Teil 25, bis dahin bleibt dafür Blender. Der Editor zeigt es an und lässt es stehen:

- Brücken, Rampen und eigene Böden,
- Fahrlinie und Start von Hand verschieben,
- Wände, Böden und andere Teile der Originalstrecke verschieben.

Gar nicht geplant: Teile der Originalstrecke löschen, bewegliche Teile ändern, die Straße der Originalstrecke neu zeichnen. Eine eigene Straße zeichnet man als neue Strecke.

## Anti-Ziele

- Ein unverändert geöffneter und gespeicherter Ordner baut etwas anderes als das Original → Fehlschlag.
- Umgebaute Strecken aus früheren Teilen bauen anders als vorher → Fehlschlag. Ausnahme: siehe „Offene Entscheidung“.
- Neue Strecken ändern sich → Fehlschlag. Ihre Pakete bleiben bytegleich.
- Der Editor zeigt ein Hindernis an einer anderen Stelle oder Höhe, als es im Spiel steht → Fehlschlag.
- Ziehen wird zäh. Grenze wie bisher 50 ms.
- Daten des Spiels landen im Repository → Fehlschlag. Im Streckenordner auf dem eigenen Rechner stehen sie wie heute schon beim Export für Blender; weitergegeben wird nur das fertige Paket.

## Gemessen (2026-12-28, alle 41 Strecken, Wegwerf-Fassung)

| Frage | Ergebnis |
|---|---|
| Größe | 3082 bis 7566 Flächen, höchstens 352 Texturen, höchstens 1,1 MB. Export 0,1 bis 2,2 s. Klein genug für die vorhandene 3D-Ansicht. |
| Boden | Drei Arten: einzelne Flächen, waagrechte Ebenen, endlose Ebenen. Unter der Fahrlinie ist auf 40 Strecken überall Boden bekannt, auf BATHROOM auf 79 %. |
| Hindernisse heute | Nur auf waagrechten Ebenen. **Auf 23 der 41 Strecken liegt die Fahrlinie nirgends oder fast nirgends auf so einer Ebene.** Dort geht auch mit Blender kein Hindernis auf die Straße. |
| Hindernisse mit allen drei Bodenarten | 287 von 304 geprüften Stellen auf der Fahrlinie nehmen ein Hindernis an, heute 131. |
| Deko neben der Straße | Auf 30 von 33 geprüften Strecken überall, wenn sie wie bei neuen Strecken an das nächste Stück gehängt wird. BONUS2, JAP und JETSKI haben keine Vorlage für Farben. |

**Im Spiel ausprobiert:** SLICDICE, rote Mauer quer über die Straße, wo heute kein Hindernis möglich ist. Die vier Rivalen blieben genau an ihrer Kante stehen, niemand schied aus. Mit der Zeit kamen
sie darüber oder daran vorbei; die Fahrlinie war in diesem Versuch absichtlich nicht umgeleitet.

**Nicht ausprobiert:** Hindernisse an Schrägen einer Originalstrecke, eine zweite Strecke, ob die Mauer sichtbar richtig aussieht (im Bild war sie nicht), Deko auf Originalstrecken im Spiel, Netplay.

**Schwierige Strecken:** JETSKI nimmt heute kein sichtbares Hindernis an (keine Wand und keine Farbe als Vorlage), BATHROOM nur an 2 von 8 Stellen, JAP an 5 von 8. RATMAZE2 und NURSERY haben eine gegabelte
Fahrlinie, die das Werkzeug nicht umleiten kann. Diese Strecken gehen auf, und der Editor sagt, was dort nicht geht.

## Ansätze

1. **Originalstrecke als feste Kulisse, darauf bauen (gewählt).** Der Editor zeichnet die Strecke, wie sie ist. Verändert wird, was daraufsteht, und das Aussehen ihrer Texturen. Hindernisse, Deko, Auswahl,
   3D-Ansicht, Bauen und Fahren sind schon da. Nachteil: Wände verschieben und Brücken fehlen noch.
2. **Alles auf einmal**, auch Brücken, Fahrlinie von Hand und Verschieben der Strecke. Danach wäre Blender ganz überflüssig, der Teil würde aber etwa doppelt so groß und lange nicht fahrbar.
3. **Die Originalstrecke in eine neue Strecke umwandeln** und mit dem vorhandenen Straßenwerkzeug bearbeiten. Einfach zu bedienen, aber Kulisse, Wände, Sprünge und bewegliche Teile gingen verloren. Übrig bliebe nur der Verlauf.

## So sieht es aus

```
 ┌ Öffnen ┬ Speichern ┬ Bauen ┬ Fahren ───────────── Blade Runners (umgebaut) ┐
 │                                                   │ Strecke des Spiels    │
 │   ┌───────────────┐                               │  Fahrlinie: weicht    │
 │   │ ░░ Tisch ░░░░ │      Draufsicht oder 3D,      │  Hindernissen aus     │
 │   │ ─ ─●─ ─ ─ ─ ─ │      gelb = Fahrlinie         │                       │
 │   │ ░░ ▆ Kiste ░░ │      ● Start                  │ Texturen              │
 │   └───┐ ░░ 🌲     │                               │ [▦][▦][▦][▦][▦][▦]    │
 │       └───────────┘                               │ Streckenauswahl       │
 ├───────────────────────────────────────────────────┴───────────────────────┤
 │ Hindernis 2 liegt nicht ganz auf der Straße; verschieben.                 │
 └───────────────────────────────────────────────────────────────────────────┘
```

- **Draufsicht:** die Strecke von oben, gedämpft, damit Hindernisse, Fahrlinie und Meldungen auffallen. Was hoch über der Straße hängt, etwa die Balken auf Mice N Easy, wird durchscheinend.
- **Hindernis setzen:** Es steht auf dem Boden, der der Höhe der nächsten Fahrlinie am nächsten liegt. Wo zwei Böden übereinanderliegen, gibt es dieselbe Wahl oben/unten wie bei neuen Strecken.
- **Texturen:** Ein Klick auf eine Fläche in 3D oder auf die Kachel in der Liste öffnet die bekannte Auswahl. „Original“ stellt sie wieder her. Eine Textur ändert sich überall, wo sie vorkommt; der Editor hebt diese
  Stellen hervor. Das neue Bild behält seine eigenen Farben: Die Flächen zeigen auf ein eigenes Bild,
  statt dass das alte übermalt wird. Geplant war Übermalen, aber dann hätte Gras nur die Farben des alten Bodens. Dafür zählt es zum Platz für Bilder. Durchscheinende Texturen gehen nicht.
- **Deko:** alle Teile außer „Bodenfläche“; sie läge unter dem vorhandenen Boden. Dafür gibt es das Ersetzen der Textur.
- **Straßenwerkzeuge** (Punkte, Breite, Wände, Höhenprofil, Brücke) sind ausgeblendet.

## Fahrlinie

„Weicht Hindernissen aus“ ist an, sobald ein Hindernis dasteht, und lässt sich abschalten. Der Editor rechnet den Umweg nach dem Loslassen im Hintergrund, wie bei neuen Strecken, und zeigt ihn an. In
`track.json` steht nur, dass er gewünscht ist; den Umweg selbst legt der Bau, wie bei neuen Strecken. Ohne Hindernis bleibt genau die Originallinie. Eine Linie, die in Blender von Hand gesetzt wurde, bleibt unangetastet. Findet er keinen Weg, steht das da, und gebaut werden kann trotzdem.

Gemessen in der Wegwerf-Fassung: 19 Strecken, je zwei Hindernisse mitten auf der Linie, 25 von 38 werden umfahren, der Rest wird als zu eng gemeldet; 0,9 bis 3,4 s je Rechnung.

## Technik

- **Kulisse:** Der Server liest Flächen und Texturen bei jedem Öffnen von der eigenen Disc, mit den Änderungen des Ordners. Sie geht einmal an die Seite und nicht bei jedem Ziehen.
- **Boden:** Eine gemeinsame Stelle beantwortet „welcher Boden liegt hier“ für alle drei Arten. Bau, Umweg, Höhengrenze unter Brücken und Vorschau fragen dieselbe Stelle. Der Versuch hat gezeigt, dass sie sonst
  auseinanderlaufen: Der Bau brach ab, solange nur eine davon umgestellt war.
- **Zustand:** Hindernisse, Deko, Bilder, Name und Bild wie bei neuen Strecken, dazu ersetzte Texturen. Der Teil mit den Straßenpunkten entfällt. `track.json` behält sein Format, Blender liest es weiter.
- **Hinweise zur Deko** (verdeckt die Figuren, nie zu sehen) rechnen mit der Fahrlinie statt mit der gezeichneten Straße.
- **Speicher:** Auf CROQUET, GREENHOU und SCALECTR ist im normalen Speicher kein Platz für Zuwachs. Der Editor zeigt vor dem Bauen, ob das Paket den 8-MB-Modus braucht.
- Keine Änderung an `psxrecomp` oder `recomp-ui`.

## Offene Entscheidung

Heute stellt der Bau ein Hindernis auf die einzige waagrechte Ebene an seiner Stelle, auch wenn die Straße dort höher liegt, zum Beispiel auf FLYONBEE an allen 16 geprüften Stellen. Das ist fast immer ein
Fehler. **Mein Vorschlag:** Hindernisse bekommen den richtigen Boden, sobald sie im Editor gesetzt oder bewegt werden. Vorhandene Einträge in alten Ordnern bleiben, wie sie sind.

## Prüfen

- Alle 41 Strecken: öffnen, unverändert speichern, bauen → bytegleich mit dem Original.
- Alle 41 Strecken: Hindernisse entlang der Fahrlinie setzen; Höhe in der Vorschau gleich der Höhe im gebauten Paket.
- Neue Strecken und umgebaute Strecken aus früheren Teilen bytegleich mit vorher.
- **Zuerst im Spiel, vor dem Rest:** ein sichtbares Hindernis an einer Schräge und eines auf einer endlosen Ebene, auf zwei weiteren Strecken.
- Im Spiel: zwei umgebaute Strecken mit Hindernissen, Deko und ersetzter Textur, je ein Rennen mit fünf Figuren; Bildvergleich mit der Vorschau; Netplay zu zweit.
- Browser-Test des neuen Ablaufs, Blender öffnet und speichert einen Ordner aus dem Editor, alle Testsuiten.

## Ergebnisse (2026-12-28)

- 41 von 41 Strecken unverändert bytegleich. Höhe der Hindernisse in der Vorschau überall gleich der gebauten.
- Mehr als geplant: Boden und Wände des Raums (Chunk 10) sind zu sehen, lassen sich aber nicht ersetzen. Die Fahrt nimmt die Kamera jeder Stelle.
- Der Umweg braucht Abstand zu Kanten und Auslauf in Kurven, sonst stürzen die Computerfahrer. Beides stand nicht im Entwurf. Die Regel dafür ist eine Faustregel; auf schmalen Balken kommen Stürze weiter vor.
- Der Name aus dem Editor steht auch bei umgebauten Strecken im Spiel, ihr Bild bleibt.
- Zahlen: `NOTES.md`, „Strecken des Spiels im eigenen Editor (Teil 24)“.
