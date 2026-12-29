# Strecken-Editor Teil 33: Halfpipe

Vom Nutzer am 2026-12-30 freigegeben: für ein Stück Straße die Form „Halfpipe“ wählen, Höhe und Steilheit einstellen, an den Enden sanft auslaufend.
Röhren sind oben offen, also sehr hohe Halfpipes.

## Aufbau
- **Daten:** ein dritter Teil `form` in `strasse.belag`, `halfpipe:<Winkel>:<Höhe>` oder `strecke`. Rückgängig, Umdrehen und Löschen gelten damit von selbst.
- **Querschnitt:** flache Mitte (mindestens 500 breit), je Seite drei Flächen mit einem Drittel, zwei Dritteln und dem ganzen Winkel. Höchstens 58°, das Spiel trägt bis 60°.
- **Grenzen:** flach am Start (900 davor, 700 dahinter) und an Kreuzungen. Zu schmale Straße: niedrigere Seiten und ein Hinweis mit der nötigen Breite.
- **Computerfahrer:** bleiben in der flachen Mitte, auch beim Umfahren von Hindernissen.
- **Netzspiel:** Die Form ist Spiellogik und steckt im gemeinsamen Paket, es gibt keinen Schalter je Spieler.
- Strecken ohne Halfpipe bauen Byte für Byte wie vorher.

## Verworfen
- Schrägen als Auflage auf der flachen Straße: Die flache Straße kam zackig durch.
- Geschlossene Röhre: Die Kamera sähe die Figur nicht.
