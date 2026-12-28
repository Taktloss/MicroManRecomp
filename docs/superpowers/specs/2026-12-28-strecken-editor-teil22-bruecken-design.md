# Strecken-Editor Teil 22: Die Straße führt über sich selbst – Entwurf

Stand 2026-12-28, vom Nutzer freigegeben und gebaut (Zweig `teil22-bruecken`).

## Absicht

Brücken sollen im eigenen Editor gehen, ohne Blender. Am meisten bringt dabei die Brücke, die zur Runde gehört: eine Acht, eine Schleife, eine Überführung. Bisher lehnt der Editor jede Straße ab,
die sich selbst kreuzt, auch wenn die beiden Stellen verschieden hoch liegen. Nach diesem Teil zieht man die Straße einfach über sich selbst, und alle fahren sie, auch die Computerfahrer.

## Ziele

- Die Straße darf sich im Grundriss kreuzen, wenn eine Stelle hoch genug über der anderen liegt. Beliebig viele Kreuzungen, je Stelle zwei Ebenen.
- Ein Knopf macht aus einer Kreuzung eine Brücke: Er hebt eine der beiden Straßen mit passenden Rampen an.
- Hindernisse lassen sich an einer Kreuzung oben oder unten hinstellen.
- 2D, 3D und das Menübild zeigen, was oben liegt.
- Start, Sammelteile und Rücksetzorte landen von selbst nicht unter einer Brücke, wo man sie nicht sieht.

## Nicht-Ziele

- Zusätzliche Brücken, die nicht zur Runde gehören: Überwege, Abzweigungen, Abkürzungen (Teil 14/15). Sie bleiben in Blender und sind im Editor weiter grau zu sehen.
- Drei Ebenen übereinander.
- Pfeiler, Geländer und andere Verzierung.
- Umgebaute Originalstrecken: Dort ändert sich nichts.

## Anti-Ziele

- Eine Runde zählt nicht, oder jemand scheidet an einer Kreuzung aus, obwohl er auf der Straße bleibt → Fehlschlag.
- Man kommt von unten durch die Brücke nach oben oder fällt von oben durch → Fehlschlag.
- Strecken ohne Kreuzung bauen anders als vorher → Fehlschlag. Ihre Pakete bleiben bytegleich.
- Ziehen wird spürbar langsamer → Fehlschlag. Grenze wie bisher 50 ms, bei den längsten Strecken 100 ms.
- Der Editor verschiebt Höhen, ohne dass man es will → Fehlschlag. Angehoben wird nur auf Knopfdruck.

## Im Spiel ausprobiert (2026-12-28, Wegwerf-Fassung, RATMAZE1 als Vorlage)

Eine Acht, Runde 40 806 lang, Straße 1000 breit, obere Straße 800 über der unteren, Kreuzung im Winkel von rund 66°.

| Frage | Ergebnis |
|---|---|
| Zwei Rennen, je 5 Figuren, 95 und 75 s | Niemand stürzt, jede gefahrene Runde zählt (je Rennen 3, 3, 2, 2 und 1). Auch die Computerfahrer fahren oben und unten sauber durch. |
| Wände oben und unten, je beide Seiten | halten, mit Gas und im Sprung |
| Sprung unter der Brücke | Der Kopf stößt an, Füße höchstens 446 hoch (gerechnet 445). In 16 gültigen Sprüngen unter und dicht neben der Brücke kam niemand nach oben durch; bei 8 davon stieß der Kopf an. |
| Bild | Die obere Straße liegt sauber über der unteren. **Unter der Brücke sieht man die Figur nicht.** |

Drei weitere Sprünge und ein Folgeversuch zählen nicht: Das Testskript hatte die Figur schon neben der Straße abgesetzt.
Je ein Computerfahrer blieb in beiden Rennen aus voller Fahrt rund 1 Sekunde stehen, im ersten zweimal, und stand danach weiter hinten. Das gab es schon ohne Kreuzung (`NOTES.md`, Teil 17, vermutlich ein
Extra). Einmal geschah es weit weg von der Kreuzung, darum spricht nichts für die Brücke als Ursache; belegt ist die Ursache nicht.

**Nicht ausprobiert:** Zweikampf und Netplay, Straßen ohne Wand (Sturz von oben auf die untere Straße), andere Höhen, Winkel und Breiten, Hindernisse an der Kreuzung.

Warum es geht: Das Spiel merkt sich je Abschnitt, wo man auf der Runde ist. Liegen beide Ebenen in verschiedenen Abschnitten, kommen sie sich nicht in die Quere. So machen es auch die
Originalstrecken, etwa FIGEIGHT. Eine neue Strecke besteht ohnehin aus mehreren Abschnitten; der Bau muss sie nur an der richtigen Stelle trennen.

## Ansätze

**Was im Editor eine Brücke ist**

1. **Die Straße selbst führt über sich hinweg (gewählt).** Ein Werkzeug für alles, was man schon kennt: Punkte ziehen und Höhe ändern. Die Computerfahrer fahren hinüber, weil es ihre Runde ist.
2. **Eigene Brückenteile wie in Blender.** Kann mehr Formen, aber die Computerfahrer fahren daneben vorbei, man muss Rampen und Fahrlinie von Hand anpassen, und viele Stellen werden als Abkürzung abgelehnt.
3. **Beides auf einmal.** Doppelt so groß; die Extrateile können später kommen, wenn sie jemand vermisst.

**Wie die Höhe an die Kreuzung kommt**

1. **Meldung mit Knopf (gewählt).** Kreuzt sich die Straße, sagt der Editor das wie bisher, und daneben steht „Brücke bauen“. Wer lieber selbst im Höhenprofil zieht, kann das.
2. **Sofort von selbst anheben.** Ein Schritt weniger, aber beim Ziehen quer über die Karte würden ständig Hügel entstehen und wieder verschwinden.
3. **Nur von Hand im Höhenprofil.** Kein neuer Code, aber man muss die nötige Höhe und die Rampenlänge selbst herausfinden.

**Mindesthöhe:** 710 von Straße zu Straße. Eine Figur springt gut 600 hoch; darunter käme sie neben der Brücke über die untere Wand. Dieselbe Zahl gilt schon für Brücken aus Blender. Die Brücke ist 100 dick,
darunter bleibt mehr als doppelt so viel Platz, wie eine Figur groß ist.

## Entwurf: was man sieht und tut

```
┌ 2D von oben ───────────────┐
│      ╭───╮      ╭───╮      │   ⚠ Die Straße kreuzt sich zwischen Punkt 3–4
│     ╱     ╲    ╱     ╲     │     und Punkt 9–10. Damit eine über die andere
│    │    3 ══╲╱══ 10   │    │     führt, fehlen 710 Höhe.
│    │    9 ──╱╲── 4    │    │     [Brücke bauen]   [Zur Stelle]
│     ╲     ╱    ╲     ╱     │
│      ╰───╯      ╰───╯      │   ══ liegt oben
└────────────────────────────┘
```

- **Brücke bauen** hebt eine der beiden Straßen an und legt Rampen davor und dahinter. Oben liegt die, die schon höher ist, bei gleicher Höhe die geradere. Die neue Höhe ist 800, etwas mehr als
  nötig, damit kleine Änderungen danach nicht gleich eine Meldung auslösen. Rampen werden höchstens 15° steil. Fehlen dafür Straßenpunkte, setzt der Editor welche.
- **Oben und unten tauschen:** Ist die Kreuzung gewählt (anklicken in 2D, wo keine Punkte liegen), steht rechts „Kreuzung 1“ mit der Höhe dazwischen und dem Knopf „Tauschen“.
- Reicht der Platz für die Rampen nicht, ändert der Knopf nichts und sagt, wie viel fehlt: Straße davor oder dahinter verlängern.
- Alles ist mit einem Strg+Z zurück.
- In 2D liegt die obere Straße über der unteren, mit einem Schatten am Rand. Straßenpunkte und Fahrlinie der unteren bleiben zu sehen und zu greifen.
- Im Höhenprofil markiert ein senkrechter Strich jede Kreuzung und zeigt, wie hoch die andere Straße dort liegt.

**Hindernisse an einer Kreuzung:** Ein neues steht oben. Rechts erscheint dann „Steht: oben | unten“. Unten braucht es 246 Luft bis zur Brücke, sonst nennt der Editor die erlaubte Höhe. Im 2D-Bild ist
ein Hindernis unter der Brücke gestrichelt.

**Meldungen**

- Weniger als 710 Abstand: rot, mit der fehlenden Höhe. Bauen geht nicht.
- Drei Ebenen an einer Stelle: rot.
- Unter der Brücke ist man länger als etwa 1 Sekunde nicht zu sehen (breite Brücke, spitzer Winkel, lange übereinander): Hinweis, bauen geht. Bei 1000 Breite sind es gerechnet 0,8 Sekunden.
- Ohne Wand an der oberen Straße: Hinweis, dass man hinunterfallen kann und dann zurückgesetzt wird.

## Entwurf: Aufbau

| Teil | Aufgabe |
|---|---|
| `road.py` | findet Kreuzungen: welche Straßenstücke übereinanderliegen, welches oben ist, wie viel Luft dazwischen ist. Zu wenig Luft bleibt ein Fehler, genug ist keiner mehr. Höhe an einem Ort je Ebene. |
| `base.py` | trennt die Abschnitte so, dass kein Abschnitt über oder unter sich selbst liegt; baut obere Stücke unten offen mit Unterseite und sichtbarer Kante; Wände darunter enden 100 unter der Brücke. |
| `cells.py` | rechnet mit Ort **und** Abschnitt statt nur mit dem Ort, damit beide Ebenen ihre eigenen Streckenpunkte behalten. |
| `course.py`, `trackdir.py`, `start.py` | Start, Sammelteile und Rücksetzorte meiden die Stellen unter einer Brücke; Fahrlinie, Umweg und Prüfungen rechnen auf der richtigen Ebene. |
| `obstacles.py`, `stand.py`, `blocks.py` | Hindernis kennt seine Ebene. |
| `project.py`, `server.py` | melden Kreuzungen an die Seite; „Brücke bauen“ und „Tauschen“ rechnet Python, damit Editor und Bau dieselben Regeln haben. |
| `ansicht.js`, `raum.js`, `profil.js`, `panel.js`, `app.js` | Zeichnen nach Höhe, Treffen von oben nach unten, Kreuzung im Panel, Strich im Profil. |

**`track.json`:** Die Straße behält ihr Format; eine Brücke steckt allein in den Höhen. Neu ist nur ein Feld am Hindernis, das unter einer Brücke steht (`"ebene": "unten"`). Ohne das Feld steht es oben.
Alte Strecken bleiben gültig. Das Blender-Add-on nutzt denselben Bau und kann solche Straßen damit ebenfalls bauen; neue Bedienung bekommt es nicht.

**Netplay:** Die Strecke ist wie immer Teil des Pakets, alle brauchen dasselbe.

## Prüfung

- Alle Testsuiten; Pakete von Strecken ohne Kreuzung und von umgebauten Originalstrecken bytegleich.
- Rechnerisch: zufällige Straßen mit einer bis drei Kreuzungen. Kein Abschnitt liegt über sich selbst, jede Spur zählt die Runde, die Unterseite deckt sich mit der Fahrbahn, Editor und Bau melden dasselbe.
- Rechnerisch: „Brücke bauen“ ergibt immer eine Straße ohne Fehler an dieser Stelle oder ändert nichts.
- Browser-Durchlauf: Straße über sich ziehen, Brücke bauen, tauschen, Hindernis oben und unten, rückgängig, Zeit von der Maus bis zum Bild.
- Im Spiel: eine Acht und eine Strecke mit zwei Kreuzungen, je ein Rennen; Springen, Wände und Sturz an der Kreuzung; ein Zweikampf; Netplay mit zwei Teilnehmern.
- Eine Schlussprüfung des ganzen Codes.

## Was früh geklärt werden muss

1. **Sturz von oben auf die untere Straße** (ohne Wand oder durch einen Treffer). Erwartet wird Zurücksetzen wie bei den Originalen. Fährt die Figur stattdessen unten weiter, zählt ihre Runde womöglich nicht;
   dann bekommt die untere Straße dort dieselbe Markierung, mit der die Originale das lösen.
2. **Spitze Winkel und lange Überdeckung:** Zählen die Runden auch dann in jeder Spur, und bleibt die Zahl der Abschnitte unter der Grenze von 55?
3. **Knapp 710 Abstand:** Halten die unteren Wände neben der Brücke auch im Sprung?
4. **Stehenbleibende Computerfahrer:** Woran liegt es? Vergleich mit einer gleich langen Strecke ohne Kreuzung.
5. **Zweikampf:** Was passiert, wenn der Führende oben ist und die anderen gerade darunter?

**Ergebnisse (2026-12-28, Einzelheiten in `NOTES.md`):** 1. Das Spiel setzt jeden, der von oben fällt, wieder nach oben, auch wer unten stehen bleibt; die Runde danach zählt. 2. Ja, 5 Figuren 75 s bei 30°. 3. Ja, 48 gültige Sprünge,
auch bei geneigten Straßen. 4. Kommt auch ohne Kreuzung vor; die Ursache bleibt offen. 5. Kein Punkt, der untere ist nur nicht zu sehen.

## Danach

Deko und umgebaute Originalstrecken im eigenen Editor, dann die Webseite.

## Was dem Umsetzer bleibt

Genaue Texte, Aussehen von Schatten und Kante, wie die Rampen auf vorhandene Punkte verteilt werden, wie die Abschnitte geteilt werden, Grenze für den Hinweis zur Sicht.
