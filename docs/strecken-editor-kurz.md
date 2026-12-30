# Strecken-Editor: in fünf Minuten zur eigenen Strecke

[English](track-editor-quick-start.md) · Alles im Einzelnen: [ausführliche Anleitung](strecken-editor.md)

![Der Editor mit dem Beispiel Tortenschlacht: links von oben, daneben in 3D, rechts die Werte](bilder/strecken-editor.png)

Du brauchst das fertig eingerichtete Spiel und deine eigene Disc von Micro Maniacs (PAL, SLES-01921).

## 1. Starten

Im Hauptmenü des Spiels auf „Strecken-Editor“ gehen. Der Editor öffnet sich in deinem Browser.

Unter Linux geht auch ein Doppelklick auf `Strecken-Editor.desktop`, oder im Ordner des Spiels der Befehl
`python3 -m tools.mmtrack edit`. Beim ersten Mal fragt der Editor nach der `.cue` deiner Disc, dem
Ordner des Spiels und einem Ordner für deine Strecken; aus dem Hauptmenü heraus trägt er die ersten beiden schon ein. Die Sprache wählst du oben rechts. Daneben steht,
wie viele Einstellungen zu sehen sind: „Einfach“, „Normal“ oder „Experte“. An der Strecke ändert das nichts.

## 2. Mit einem Beispiel anfangen

„Öffnen“ zeigt fertige Beispiele. Ein Klick legt eine Kopie an, die du fahren und umbauen kannst. Die Tortenschlacht ist die leichteste.
Mit „Neu“ beginnst du dagegen mit einem leeren Oval.

## 3. Umbauen

| Das willst du | So geht es |
|---|---|
| Straße verschieben | einen Punkt ziehen |
| Neue Kurve | Doppelklick auf die Straße setzt einen Punkt, dann ziehen |
| Berg und Tal | den Punkt anklicken und rechts die Höhe eingeben; ab „Normal“ auch im Höhenprofil unten ziehen |
| Brücke | die Straße über sich selbst ziehen, dann unten „Brücke bauen“ |
| Eine Halfpipe | den Punkt anklicken, an dem sie beginnt, und rechts die Form „Halfpipe“ wählen (ab „Normal“); für hohe Seiten die Straße etwa 1600 breit machen |
| Mit Jetskis fahren | „Neu“, dann die Jetski-Vorlage |
| Hindernisse, Bäume, Häuser | „Hindernis setzen“ oder „Deko setzen“, dann auf die Karte klicken |
| Anderer Belag, eigene Bilder | rechts auf das Bild bei Boden oder Wand klicken |
| Etwas zurücknehmen | Strg+Z |

Oben schaltest du auf „3D“ oder „Beides“. „Fahrt“ zeigt die Runde mit der Kamera des Spiels. Rote Meldungen unten sind Fehler: Ein
Klick darauf springt zur Stelle.

## 4. Fahren

„Fahren“ baut die Strecke und startet das Spiel gleich im Rennen darauf.

## 5. Ins Spiel übernehmen

1. „Im Spiel installieren“ drücken.
2. Im Hauptmenü des Spiels die Strecke einschalten.
3. Im Zeitfahren oder Zweikampf mit **L1 oder R1** auf die Seite mit deinen Strecken wechseln.

Damit eigene Bilder scharf erscheinen, schalte die [HD-Texturen](hd-texturen.md) ein.

## Was in den Ordnern liegt

```
Meine Strecke/               dein Streckenordner, ihn bearbeitet der Editor
├── track.json               Verlauf der Straße, Deko, Beläge
├── editor.json              Arbeitsstand des Editors
├── menue.png                eigenes Bild für die Streckenwahl (freiwillig)
├── textures/
│   └── eigene/              deine Bilder
└── paket/                   entsteht beim Bauen
    ├── <Kennung>/1.0.0/     die fertige Strecke für das Spiel
    └── <Kennung>-hd/        deine Bilder in voller Größe
```

Ein Streckenpaket für die [Android-App](../README.md#android-app) ist ein ZIP mit der Endung `.psxmod`:

```
Meine Strecke.psxmod
├── manifest.toml            Name, Platz in der Streckenwahl, passende Disc
├── assets/                  die fertige Strecke mit Name, Umriss und Menübild
└── hd/                      Bilder in voller Größe (nur die Android-App nutzt sie)
```

„Als Datei“ legt sie in den Ordner `paket` der Strecke. Hast du mehrere Strecken, wählst du aus, welche hinein sollen; das Paket mit
mehreren liegt dann in deinem Streckenordner, und jede Strecke lässt sich einzeln einschalten. Kopiere sie auf das andere Gerät und füge sie dort im Startmenü unter
„Eigene Strecken“ hinzu. Am PC übernimmt das Startmenü die Bilder in `hd/` nicht; dort ist „Im Spiel installieren“ der bessere Weg.

## Strecken weitergeben

**Fertige Pakete nicht weitergeben:** Sie enthalten auch Daten von deiner Disc. Den Streckenordner ohne `paket` kannst du weitergeben, wenn
du die Bilder darin weitergeben darfst und er keine umgebaute Strecke des Spiels ist. Andere bauen ihn mit ihrer eigenen Disc.
