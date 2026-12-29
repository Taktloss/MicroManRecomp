# Teil 31: Eigene Räume im Editor – Entwurf

Stand 2026-12-29, Entwurf zur Freigabe. Baut auf dem Versuch `room.py` (Teil 30, Bienenstrecke) auf.

## Absicht
Wunsch des Nutzers: Neue Strecken sollen einen Raum um sich haben wie die Küche bei den Originalstrecken, selbst ausgesucht und schon in der Vorschau zu sehen. Heute zeigt der Editor bei
neuen Strecken nur Leere und den Satz „Der Hintergrund der Vorlage ist hier nicht zu sehen.“

## So sieht es aus
Im Bedienfeld der ganzen Strecke wird aus dem Haken „Umgebung der Vorlage zeigen“ eine Auswahl:

```
Umgebung    [ Keine | Wie die Vorlage | Eigener Raum ]
Raum        [Garten] [Küche] [Kinderzimmer]      <- ein Klick füllt alles darunter aus
  Boden        [Bild]
  Wände        [Bild] [Bild] [Bild] [+]          reihum, 1 bis 12 Bilder
  Wände oben   [keine] [+]                       zweite Reihe darüber, 0 bis 12
  Abstand      [----o-----]                      Strecke bis Wand
  Tiefe        [--o-------]                      Boden unter dem tiefsten Punkt der Strecke
```

- Bilder kommen aus demselben Auswahlfenster wie beim Straßenbelag: Muster, Sammlung, eigenes Bild. Keine reinen Farben.
- Der Raum wächst mit: Wird die Strecke größer, rücken die Wände nach. Rückgängig und Speichern gehen wie überall.
- **3D-Vorschau:** Boden und Wände mit ihren Bildern. Wände, die zwischen Betrachter und Strecke stehen, werden weggelassen.
- **2D von oben:** der Boden blass und die Wände als Rahmen.
- Bei „Wie die Vorlage“ zeigt die Vorschau künftig den Boden der Vorlage; der Satz oben entfällt.

## Was schon geht (geprüft am 2026-12-29)
- Boden und vier Wände mit eigenen Bildern laufen im Spiel, auch in HD: eine Runde Bienenstrecke mit fünf Figuren, keine schwarzen Stellen auf zwölf Bildern.
- Für 15 vorhandene Strecken durchgerechnet: Der Raum passt überall in das Zahlenformat des Spiels und braucht 32 bis 54 KB.
- Gebaut wurde er im Spiel bisher nur auf der Vorlage FLYONBEE.

## Wege

| Weg | Vorteil | Nachteil |
|---|---|---|
| **A (Vorschlag): fertige Räume, danach alles änderbar** | ein Klick reicht, trotzdem frei | drei Räume müssen gemalt werden |
| B: nur Boden und Wände einzeln wählen | am wenigsten Arbeit | für Kinder und Einsteiger mühsam |
| C: die Räume der Originale übernehmen, etwa die echte Küche | sieht aus wie im Spiel | feste Größe, Bilder der Vorlage belegen den knappen Platz; ungeprüft |

C ist nicht Teil dieses Entwurfs, bleibt aber als späterer Versuch notiert.

## Unter der Haube
- `track.json` behält das Feld aus dem Versuch: `strasse.raum` mit `boden`, `wand` (Reihen von oben nach unten), `rand`, `tiefe`, `flecken`. Der Editor erhält es beim Laden und Speichern.
  `flecken` (andere Böden an einzelnen Stellen, wie Beete und Waben der Bienenstrecke) bleiben erhalten, bekommen aber noch keine Bedienung.
- „Eigener Raum“ schreibt `hintergrund: false`. Damit wird der Platz der Vorlagenbilder für eigene Bilder frei.
- Die Maße rechnet nur `room.py`. Der Server schickt der Seite bei jeder Änderung die fertigen Flächen, gezeichnet wird mit dem, was heute die Kulisse der Originalstrecken zeichnet.
  So können Vorschau und Spiel nicht auseinanderlaufen.
- Fehler werden in Klartext gemeldet, in allen fünf Sprachen: unbekanntes Bild, falsche Zahl, Raum größer als das Zahlenformat, zu wenig Platz für Bilder. Ein Fehler bricht nie das Laden ab.
- Die Bilder der drei Räume entstehen neu mit Nano Banana (der Garten ist da) und kommen in die Sammlung. Nichts davon stammt aus dem Spiel.
- Der Raum ist Teil der Streckendatei und damit im Netzspiel für alle gleich.

## Nicht dabei
Möbel und runde oder schräge Wände, Decken, Bedienung für `flecken`, Räume an Originalstrecken, bewegte Hintergründe.

## Fehlschlag wäre
- Eine vorhandene Strecke ohne eigenen Raum wird anders gebaut als vorher (Vergleich Byte für Byte).
- Die Vorschau zeigt den Raum anders als das Spiel.
- Der Raum macht das Ziehen an der Strecke spürbar zäh.
- Figuren, die herunterfallen, verhalten sich anders als ohne Raum.

## Zuerst zu klären (kurzer Versuch)
- Fahrstrecken: Der Boden trägt nicht, Figuren fallen hindurch bis zum Netz 1500 darunter. Wie das aussieht und welche Tiefe gut wirkt, zeigt ein Lauf auf RATMAZE1 oder SLICDICE.
- Kameraflug vor dem Start: ob die Kamera dabei hinter eine Wand gerät.
- Ob die übrigen fünf Vorlagen den Raum genauso zeichnen wie FLYONBEE.

## Prüfen
Tests für Feld, Fehlertexte, Laden und Speichern, Vorschau gegen gebaute Datei. Im Browser: Raum wählen, ändern, rückgängig, speichern, neu öffnen. Im Spiel: je Vorlage ein kurzes Rennen
mit Raum, eins davon mit HD, einmal Zeitfahren mit Geist, Netplay `desync 0`.
