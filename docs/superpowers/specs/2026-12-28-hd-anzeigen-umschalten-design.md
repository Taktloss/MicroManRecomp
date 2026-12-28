# Schärfere Anzeigen und HD/Original im Spiel umschalten (Teil 26)

## Ziel

Namen, Energie, Platz, Runde, Zeit und Porträts sollen im Rennen neben den HD-Texturen nicht mehr unscharf wirken, für alle Figuren.
Beim Fahren wechselt eine Taste sofort zwischen HD und Original.

- Alles hängt am vorhandenen Schalter „HD Textures“. Ohne ihn bleibt das Spiel, wie es ist.
- Aufteilung, Größe und Farben der Anzeigen bleiben, nur die Bilder werden feiner.
- Nicht dabei: neue Anordnung der Anzeigen, Logo im Titelbild, Videos, Hauptmenü des Launchers.

## Befund (gemessen auf der Burg, 1024 × 768)

- „4x“ wirkt auf die Anzeigen schon. Ein Name ist im Original aber nur 10 bis 13 Punkte hoch, mehr Einzelheiten kann keine Vergrößerung holen.
- Um die Porträts macht die Vergrößerung sogar **bunte Säume**.
- Schrift (A–Z, 0–9), Namensschilder, große Ziffern, „GO“, Energiepunkte, Symbole und Porträts sind feste kleine Bilder. Das vorhandene Verfahren kann
  sie ersetzen: Dateiname = Prüfsumme von Bild und Farbtabelle.
- Dasselbe Bild kommt mit mehreren Farbtabellen vor (bisher 1 bis 5 gesehen). Jede braucht eine eigene Datei.
- Alle liegen unverpackt in einer Datei der Disc (`OSD.MNG`), auch die zwölf Namen. Die Dateinamen lassen sich also ausrechnen.
- Die Bilder sind in Kacheln geschnitten, 32 Zeilen hoch. Buchstabenreihen und Porträts laufen über Kachelgrenzen.
- HD lässt sich im laufenden Spiel schon umstellen, bisher nur über einen Befehl zum Testen.

## Wege

| Weg | Gut | Schlecht |
|---|---|---|
| A: nur die Vergrößerung verbessern | wirkt überall von selbst, keine Dateien | Schrift bleibt weich |
| B: alles neu zeichnen | am schärfsten | Porträts zeigen Figuren des Spiels, die dürfen wir nicht mitliefern |
| **C: beides (Vorschlag)** | scharfe Schrift für alle, saubere Porträts für alle | zwei Baustellen |

## Was gebaut wird

### 1. Eigene Bilder für Schrift und Zeichen
- Neu gezeichnet: beide Schriften, alle Namensschilder, große und kleine Ziffern, „LAP“, „GO“, Energiepunkte, Rahmen, Platzschilder.
- Achtfache Größe, als Umrisse von Hand beschrieben, nicht aus dem Spiel abgepaust. Jedes Zeichen bleibt in seinem Feld, damit nichts verrutscht.
- Ein Werkzeug zeichnet daraus die Kacheln mit den richtigen Namen und Farben. Es liest dafür die Disc auf dem Entwicklungsrechner.
- Die fertigen Bilder kommen als Paket mit dem Spiel. Enthalten sind nur eigene Zeichnungen und Prüfsummen, keine Spieldaten.
- Fehlt eine Farbtabelle, greift dort die Vergrößerung wie bisher.

### 2. Porträts und Symbole
- **Für alle:** Die Vergrößerung bekommt keine bunten Säume mehr (allgemein in `psxrecomp`, nützt jeder Textur).
- **Nur auf deinem Rechner**, zwei Versuche nebeneinander, du wählst je Bild:
  1. **Selbst hochrechnen:** ein KI-Vergrößerer für Pixelbilder auf der eigenen Grafikkarte. Nichts verlässt den Rechner, und jeder Spieler könnte es
     später mit seiner eigenen Disc machen. Die App „Upscaler“ dafür ist schon installiert, ausprobiert ist sie an diesen Bildern noch nicht.
  2. **Nano Banana** über deinen Browser, mehrere Bilder auf einmal. Zeichnet mehr Einzelheiten, trifft die Figur aber nicht immer genau. Dafür müssen
     Porträts aus dem Spiel zu Google hochgeladen werden, vorher frage ich noch einmal.
- Diese Bilder liegen nur in deinem Ordner `replacements`. Sie kommen nicht ins Projekt, nicht auf GitHub und nicht in Release-Pakete, denn sie zeigen
  Figuren des Spiels.

### 3. Umschalten im Spiel
- Taste **F4**, frei änderbar in der Datei für die Tastenbelegung. Kurze Einblendung „HD textures on“ oder „off“.
- Wirkt sofort auf alles: Vergrößerung, eigene Bilder, Strecken, Anzeigen. Die HD-Bilder bleiben geladen, zurück geht es also ohne Wartezeit.
- Ist „HD Textures“ im Launcher aus, sagt die Einblendung, wo man es einschaltet.
- Gilt bis zum Beenden, der Launcher-Schalter bleibt unberührt. Im Netplay ändert es nur das eigene Bild.
- Eine Zeile auf der Tastenseite des Launchers bräuchte eine Änderung an `recomp-ui`. Sie ist hier nicht enthalten.

### 4. Änderungen an `psxrecomp` (allgemein, freigegeben)
1. Aktion `HdTextures` in der Tastenbelegung und ein Zustand „zeigen/nicht zeigen“, bei dem im Hintergrund alles weiterläuft.
2. Ein zweiter, mitgelieferter Bilderordner mit niedrigerem Vorrang: Bilder des Spielers gewinnen immer. Heute gilt ein doppelter Name als unklar, und
   keines der beiden Bilder erscheint.
3. Vergrößerung ohne Farbsäume.

## Reihenfolge
1. Umschalttaste. Damit lässt sich alles Weitere direkt vergleichen.
2. Farbsäume beheben.
3. **Probe:** ein Namensschild, Ziffern und Energie neu gezeichnet. Du siehst Bilder davon und entscheidest über den Stil.
4. Zweiter Ordner, dann alle übrigen Zeichen und Namen.
5. Porträts und Symbole: selbst hochgerechnet und mit Nano Banana, im Vergleich.

## Prüfung
- Automatische Tests für Taste, Vorrang der Ordner und Farbsäume (einfarbige Fläche neben Kante: keine neue Farbe).
- Liste aller Anzeigebilder über alle Figuren, Einzelrennen und Mehrspieler: Jedes neue Bild wird gefunden, keines doppelt.
- Vorher/Nachher-Bilder je Anzeige, auch beim Ein- und Ausblenden und an Kachelgrenzen.
- Netplay: einer mit, einer ohne HD, dabei umschalten. Prüfsummen müssen gleich bleiben.
- Rechenzeit je Bild vorher und nachher.

## Offene Fragen
- Wie viele Farbtabellen es über alle Figuren und Spielarten gibt. Sind es zu viele, bekommt `psxrecomp` Bilder, die ihre Farben erst beim Zeichnen annehmen.
- Ob die Schrift der Menüs dieselben Bilder nutzt wie die im Rennen (geprüft ist nur das Rennen).
- Ob F4 frei bleibt, falls der Launcher später weitere Tasten bekommt. Heute ist sie nicht belegt.

## Ergebnis (2026-12-28)

- **Schrift und Zeichen:** 103 Bilder, 303 KB. Die Buchstabenformen kommen aus der freien Schrift Noto Sans (OFL) statt aus eigenen Umrissen.
- **Porträts:** weder hochgerechnet noch mit Nano Banana. Die Figurenauswahl der Disc enthält dieselben Zeichnungen viermal so groß, daraus macht jeder Spieler
  sie sich selbst. Hochgerechnete Bilder verloren die Gesichter.
- **Farbtabellen:** überschaubar, `psxrecomp` braucht keine Bilder mit nachträglicher Farbe.
- **Menüs:** nutzen andere Bilder, ihre Schriften werden weiter nur vergrößert.
- **F4:** im echten Fenster und im Netplay geprüft. Die neuen Bilder kosten etwa 0,1 ms je Bild.
- **Offen:** Energieanzeige und Fähigkeitssymbole sind nur vergrößert, einige Ausrufe im Spiel noch nicht gesehen.
