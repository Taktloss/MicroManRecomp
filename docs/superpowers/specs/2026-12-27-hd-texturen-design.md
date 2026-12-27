# HD-Texturen beim Spielen erzeugen: Entwurf

Stand 2026-12-27, wartet auf Freigabe. Gebaut wird erst danach.

## Wofür

Das Spiel vergrößert seine Texturen selbst, während es läuft, wie in MadWorldRecomp. Jeder bekommt HD aus der eigenen Disc. Es entsteht kein
Texturpaket, also gibt es nichts Geschütztes weiterzugeben.

## So bedient man es

Im Launcher unter Mods, auf Wunsch auch auf der Startseite unter „Quick Mods“ (gibt es beides schon; die Karte auf der Startseite muss `game.toml` mit `quick_controls = true` einschalten):

```
HD Textures                                        [x]
  Enlarge while playing   ( ) Off   ( ) 2x   (o) 4x
```

Einschalten, Play drücken, fertig. Beim ersten Auftauchen ist eine Textur kurz original, dann scharf. Nötig ist OpenGL (bei dir schon eingestellt).
Wer eigene Bilder malt, legt sie wie bisher in den Ordner `replacements`: Sie haben Vorrang. Sammeln für Künstler bleibt als eigener Schalter, aus.

Die Texte sind englisch wie der übrige Launcher.

## Was schon da ist (nachgesehen)

- Der Mod `psx.enhancement.hd-textures` ersetzt beim Zeichnen Texturen durch größere Bilder aus Dateien. Geladen werden sie von einem eigenen
  Thread, das Spiel zeichnet solange das Original. Speichergrenze, Spielstände und Smooth motion sind dort schon berücksichtigt.
- Dieselbe Stelle bildet auch das Original jeder Textur samt Farbpalette (bisher nur zum Sammeln).
- Probe mit dem Verfahren aus MadWorld, vierfach: 374 Texturen in 2,0 s auf einem Kern (Python), also etwa 5 ms je Textur. Glatte Ränder, aber
  dunkle Säume an durchsichtigen Stellen. Real-ESRGAN färbte kleine Teile um und fällt weg.

**Es fehlt nur:** Findet sich keine Datei, das Original vergrößern und als Ersatzbild anbieten.

## Wie es gebaut wird

**Wege:**

- **A, gewählt: im vorhandenen Lade-Thread auf dem Prozessor.** Nutzt alles, was für Dateien schon da ist, und lässt sich ohne Grafikkarte testen.
- B: auf der Grafikkarte wie in MadWorld. Schneller, greift aber tief in die Bildausgabe ein. Erst sinnvoll, wenn A zu langsam ist.
- C: sammeln, danach per Knopf vergrößern (erster Entwurf). Braucht einen Neustart, viele Dateien und Änderungen an `recomp-ui`.

**`psxrecomp`** (allgemein, gilt für jedes Spiel, ohne Einstellung aus):

- Neue Datei für das Vergrößern in C++: weich vergrößern, harte Kanten nachziehen.
- Durchsichtigkeit wird nicht gemischt. Die PS1 kennt hier nur undurchsichtig, durchscheinend und leer; Zwischenwerte änderten das Bild.
- Leere Punkte bekommen vorher die Farbe ihrer Nachbarn. Das soll die dunklen Säume beseitigen.
- Das Spiel lädt Texturen in Streifen von 32 Zeilen. Da das Original im Bildspeicher liegt, kann der Rand des Nachbarstreifens mitgerechnet werden,
  damit keine Linien entstehen.
- Vergrößert wird erst, was einige Bilder lang gleich bleibt. Animierte Farben und Videos bleiben original.
- Feste Speichergrenze; was am längsten nicht gebraucht wurde, fliegt zuerst raus. Auf die Festplatte wird nichts geschrieben.
- Der Mod bekommt die Wahl Off, 2x, 4x.

**`recomp-ui`:** keine Änderung.

**Dieses Repo:** neuer Stand von `psxrecomp`, `quick_controls` in `game.toml`, Anleitung, TESTS.md.

## Grenzen

- 4x macht Kanten glatt und scharf, erfindet aber keine neuen Einzelheiten.
- Nur mit OpenGL. Vulkan zeigt weiter das Original.
- Nach jedem Start wird neu gerechnet. Ob das im Rennen auffällt, zeigt die Probe.
- Rein optisch: Im Netplay darf jeder selbst wählen. Zu prüfen ist, ob der Mod dort aktiv bleibt.

## Reihenfolge

1. **Probe im Rennen:** Säume, Stöße, Bildzeit, Speicher und wie lange Texturen original bleiben. Du bekommst Vergleichsbilder. Fällt etwas durch,
   bespreche ich es mit dir, bevor ich weiterbaue.
2. Sauber einbauen, mit Tests.
3. Schalter im Launcher, Anleitung.
4. Prüfung im Spiel und im Netplay.

## Geprüft wird

- Kleine feste Bilder: Größe genau 2x oder 4x, Durchsichtigkeit unverändert, einfarbig bleibt einfarbig, kein dunkler Saum, kein Stoß zwischen Streifen.
- Eigene Datei gewinnt. Off ergibt genau das heutige Bild.
- Rennen auf mehreren Strecken, auch eigenen, dazu Menüs und Videos: volle Bildrate, keine Bildfehler, Speicher bleibt unter der Grenze.
- Spielstand laden und zurückspulen.
- Netplay mit zwei Teilnehmern, einer mit HD, einer ohne: Prüfsummen gleich.
- Bestehende Tests von `psxrecomp`.

## Was ich dafür von dir brauche

Zustimmung, `psxrecomp` im Umfang oben zu ändern (dein eigener Zweig `micro-maniacs`, dort liegen schon andere Änderungen von uns).

## Nicht dabei

KI-Vergrößerung, ein Eintrag im Menü des Spiels selbst, HD mit Vulkan.
