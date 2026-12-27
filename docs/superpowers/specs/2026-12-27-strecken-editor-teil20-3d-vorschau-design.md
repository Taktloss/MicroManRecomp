# Strecken-Editor Teil 20: 3D-Vorschau – Entwurf

Stand 2026-12-27, vom Nutzer freigegeben. Das ist Stufe 2 aus dem Entwurf zu Teil 18 (eigener Editor), hier genauer gefasst.

## Absicht

Von oben sieht man nicht, wie steil ein Hügel ist, ob eine Wand die Sicht nimmt oder wie sich eine Kurve anfühlt. Heute muss man dafür bauen und das Spiel starten. Die Vorschau zeigt es
sofort und bewegt sich mit, während man zieht.

## Ziele

- Straße, Wände und Startlinie räumlich und in Farbe, live beim Ziehen in der 2D-Ansicht und im Höhenprofil.
- Umschalten zwischen **2D**, **Beides** und **3D**. Der Editor merkt sich die Wahl.
- **Freie Kamera:** drehen, schieben, zoomen.
- **Fahrt:** Die Kamera fährt die Runde ab, etwa so hoch und schräg wie im Spiel.
- Fahrlinie, Sammelteile, gewählter Punkt und Fehlerstellen sind auch in 3D zu sehen.

## Nicht-Ziele

- In 3D ziehen. Bearbeitet wird in 2D, im Höhenprofil und im Panel. Ein Klick in 3D wählt nur den Punkt aus.
- Aussehen wie im Spiel: keine Texturen, keine Figuren, kein Himmel und kein Tisch der Vorlage.
- Hindernisse im eigenen Editor setzen. Das ist ein späterer Teil.

## Anti-Ziele

- Die 3D-Ansicht zeigt eine andere Form, als gebaut wird → Fehlschlag.
- Mit offener Vorschau folgt die Straße beim Ziehen spürbar langsamer als ohne → Fehlschlag.
- Ohne 3D im Browser geht der Editor nicht mehr → Fehlschlag. Dann bleibt 2D, mit einem Hinweis.
- Die Vorschau ändert etwas an `track.json`, `editor.json` oder am gebauten Paket → Fehlschlag.

## Vorgaben

Wie in Teil 18: nur Python-Standardbibliothek und Browser, WebGL ohne Zusatzbibliothek, nichts aus dem Internet, Oberfläche deutsch. Die Form rechnet allein `tools/mmtrack`. Der spätere Weg zur
Webseite bleibt frei.

## Ansätze

1. **Der Server ergänzt die Antwort, die beim Ziehen ohnehin kommt, um die fehlenden Höhen (gewählt).** 2D und 3D zeigen immer denselben Stand, und es kommt wenig dazu.
2. **Eine eigene Anfrage, die fertige 3D-Flächen liefert.** Sauber getrennt, aber die Form würde doppelt gerechnet, und die Daten wären groß: gemessen 136 KB bei 120 Querschnitten, 437 KB bei 400.
   2D und 3D könnten kurz verschiedene Stände zeigen.
3. **Die Seite rechnet Wände und Höhen selbst.** Am schnellsten, aber eine zweite Fassung der Regeln. Teil 18 schließt das aus.

## Entwurf: was man sieht und tut

```
┌ Neu  Öffnen  Speichern  ↶ ↷  [2D|Beides|3D]  [Bauen] [Fahren] ┐
│   2D von oben       │   3D                      │ Punkt 5      │
│   ╭──●─────●──╮     │      ▁▂▃▅▃▂▁              │ Breite 800   │
│   ●   START→  ●     │   ╱▔▔▔▔▔▔▔▔▔╲             │ Höhe   240   │
│   ╰──●─────●──╯     │  [Frei|Fahrt] ▶ ──●── 1×  │              │
├ Höhe ▁▂▅▂▁▁▁ ───────┴───────────────────────────┴──────────────┤
```

**Ansicht wählen:** drei Knöpfe oben, dazu die Taste `3` zum Durchschalten. Beim ersten Mal steht „Beides“. Ist das Fenster dafür zu schmal, liegen die Ansichten übereinander.

**Freie Kamera**

| Aktion | Bedienung |
|---|---|
| Drehen und neigen | leere Fläche ziehen |
| Schieben | mit der rechten Taste oder mit Umschalt ziehen |
| Zoomen | Mausrad, auf die Stelle unter dem Zeiger zu |
| Punkt wählen | anklicken; er ist dann auch in 2D und im Panel gewählt |
| Ganze Strecke zeigen | Knopf „Einpassen“ oder Taste F, für die Ansicht, in der man zuletzt war |

Die Kamera bleibt über dem Boden und beim Bearbeiten stehen, wo sie ist. Eine Fehlermeldung unten anzuklicken bringt auch die 3D-Ansicht zur Stelle.

**Fahrt:** Die Kamera folgt der Mitte der Straße ab der Startlinie, mit 1700 Einheiten je Sekunde wie eine Figur. Es gibt Start und Pause, einen Regler für die Stelle in der Runde und 1× oder 3×
Tempo. Man kann dabei weiter bearbeiten; die Kamera behält ihren Anteil an der Runde. Sie nimmt die Mitte und nicht die Fahrlinie, weil die Fahrlinie erst nach dem Loslassen kommt und die Kamera sonst springen würde.
Von allein fährt nichts los.

Wie im Spiel schaut sie dabei immer in dieselbe Himmelsrichtung und dreht sich nicht mit (gemessen, siehe unten). Ein Punkt auf der Straße zeigt, wo die Figur wäre.

**Was gezeichnet wird**

- **Straße und Wände** in den gewählten Farben. Eigene Bilder erscheinen in ihrer Durchschnittsfarbe, Texturen des Spiels im selben Grau wie in 2D. (Der Entwurf zu Teil 18 sah auch dafür Durchschnittsfarben vor.
  Das bräuchte die Disc und brächte wenig.) Wände sind je nach Richtung etwas heller oder dunkler, damit man Kanten erkennt.
- **Startlinie** als weißer Streifen mit einem Pfeil in Fahrtrichtung.
- **Fahrlinie und Sammelteile** wie in 2D: während des Ziehens ausgeblendet, danach neu.
- **Gewählte Punkte** als gelbe Markierung, **Fehlerstellen** rot. Beide scheinen durch Wände durch.
- **Hindernisse, Deko und Brücken aus Blender** als graue Körper in ihrer echten Höhe.
- **Boden:** die grüne Matte aus der 2D-Ansicht mit ihrem Raster, unter der tiefsten Stelle der Straße. Ist der Hintergrund der Vorlage eingeschaltet, fehlt er in der Vorschau; ein kurzer Satz unter dem Bild sagt es.

**Ungültige Form:** Gibt es noch eine Straße, wird sie gezeichnet, mit roten Stellen. Lässt sich keine rechnen, erscheint wie in 2D nur ein flaches Band in der Breite der Punkte.

## Entwurf: Aufbau

| Teil | Aufgabe |
|---|---|
| `project.py` | `shape` liefert zusätzlich je Wand Unter- und Oberkante und je Straßenstück, wie es in Dreiecke geteilt ist, beides aus `road.Road`. `follow` liefert nach dem Loslassen die Körper aus Blender mit Höhe, weil Hindernisse auf der Straße stehen und mit ihr steigen. |
| `server.py` | reicht das durch, liefert Durchschnittsfarben eigener Bilder (`portrait.mean`) und die neuen Dateien aus, merkt sich die gewählte Ansicht in den Einstellungen des Editors. |
| `editor/raum.js` | rechnet ohne Bildschirm: Dreiecke aus der Antwort, Kamera, Fahrt, was unter dem Zeiger liegt. |
| `editor/ansicht3d.js` | WebGL und Maus. |
| `editor/app.js`, `index.html`, `stil.css` | Umschalter, Aufteilung, Knöpfe der Fahrt. |

**Tempo:** Gemessen auf diesem Rechner: Die Form zu prüfen dauert 13 ms bei 120 und 57 ms bei 400 Querschnitten. Alle 3D-Flächen daraus zu bilden kostet 2 und 7 ms. Die Ergänzung liegt darunter, weil nur Höhen dazukommen.
Ziel bleibt das aus Teil 18: höchstens 50 ms, bei den längsten Strecken 100 ms. Gezeichnet wird nur, wenn sich etwas ändert oder die Fahrt läuft.

**Fällt die Grafik aus** (WebGL fehlt oder der Browser nimmt sie der Seite weg), steht in der 3D-Fläche ein Satz dazu. Kommt sie wieder, baut sich das Bild neu auf.

## Prüfung

- Beide Testsuiten und der Blender-Kurztest. Vorhandene Projekte, Exporte und Pakete bleiben bytegleich.
- Dreiecke und Höhen aus `shape` gegen `Road.floors()` und `Road.walls()` verglichen, auch bei Hügeln, engen Kurven und nur einer Wand.
- `raum.js` mit Tests ohne Browser: Kamera, Fahrt über die Startlinie hinweg, Treffer beim Klicken.
- Browser-Durchlauf erweitert: umschalten, ziehen und dabei 3D beobachten, Punkt in 3D wählen, Fahrt starten und anhalten, Grafik weggenommen, Browser ohne WebGL. Dazu Bilder für den Nutzer.
- Zeit von der Maus bis zum Bild, mit und ohne Vorschau, auch bei 160 000 Länge.
- Ein Bild der Fahrt neben einem Bild derselben Stelle im Spiel.
- Eine Schlussprüfung des ganzen Codes.

## Was früh geklärt werden muss

**Die Kamera des Spiels, gemessen am 2026-12-27:** Sie steht 3686 Einheiten über der Figur und 2457 daneben, blickt 56° nach unten und hat senkrecht 28° Blickwinkel. Ihre Himmelsrichtung ist fest (45° zwischen den Achsen), sie dreht sich in Kurven nicht mit.
Neue Strecken bekommen auf allen fünf Vorlagen diese Werte (`base.CAMERA`). Auf Hügeln wurde nicht gemessen; der Bildvergleich am Ende nimmt darum eine Strecke mit Hügel.

## Danach

In 3D ziehen, Hindernisse und Brücken im eigenen Editor, Texturen in der Vorschau, die Webseite.

## Was dem Umsetzer bleibt

Aussehen der Knöpfe, genaue Farben und Schattierung, Form der zusätzlichen Daten, Aufteilung von `raum.js`, Grenzen der Kamera.
