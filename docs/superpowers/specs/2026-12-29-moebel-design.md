# Möbel im Strecken-Editor (Teil 31, zweiter Schritt)

Zustimmung des Nutzers am 2026-12-29: Möbel aufstellen, verschieben und bekleben, danach Kinderzimmer und Garten damit einrichten. Grundlage ist der Versuch
„3D-Küche“ (NOTES.md, „Möbel im Raum“).

**Ziel:** In einem eigenen Raum stehen echte Körper: Schränke, Kühlschrank, Tisch, Packungen. Bedienung wie bei der Deko. Ein Möbelstück ist ein Ding, auch wenn es aus
mehreren Kästen besteht. **Nicht dabei:** freie Drehwinkel (das Spiel kennt hier nur Gitter entlang der Achsen), Möbel als Hindernis, Möbel auf Originalstrecken.

## Daten
`strasse.raum.moebel`, höchstens 100 Stück, in Einheiten des Spiels; ersetzt `koerper` aus dem Versuch:

    {"art": "kuehlschrank", "form": "kasten", "ort": [x, y], "hoehe": 0, "masse": [breite, tiefe, hoch], "drehung": 0, "wand": true, "stile": {"vorn", "seite", "oben"}}

- `form`: `kasten`, oder `tisch` (Platte und vier Beine, nur `seite` und `oben`). `art` ist nur für den Namen im Editor.
- `drehung`: Vierteldrehungen; 0 zeigt nach +y, 1 nach −x, 2 nach −y, 3 nach +x. `wand`: steht mit dem Rücken an der Wand hinter sich, auch wenn der Raum wächst.
- `unter`: der Tisch unter der ganzen Strecke, folgt ihrer Größe; `ort` und `masse` zählen dann nicht. Er endet 40 unter dem tiefsten Punkt der Straße.
- Was außerhalb stünde, rückt in den Raum. `licht`: Schatten in den Ecken und um die Möbel.

## Bedienung
Knopf „Möbel setzen“ (Taste M, nur mit eigenem Raum) mit Vorrat aus `texturen/moebel.json`. Klick setzt; auf ein Möbelstück geklickt steht das Neue obenauf. Ziehen, Pfeiltasten,
Verdoppeln, Löschen wie Deko; Wandmöbel springen an die nächste Wand. Im Feld: Maße, Höhe über dem Boden, Drehen, An der Wand, Bilder. Auswahl auch in 3D. Der Raum hat den Haken
„Licht und Schatten“. Hinweis, wenn ein Möbelstück in die Straße ragt.

## Fertige Räume
`raeume.json` bekommt `moebel` (Reihen je Wand, dazu einzelne Stücke) und `licht`. Küche mit Zeilen und großem Tisch, Kinderzimmer, Garten. Alles zusammen muss in den Bilderplatz passen
(176 Einheiten) und noch Platz für Boden und Wand der Straße lassen.

## Prüfen
Python-, JS- und Browser-Tests; im Spiel je Raum ein Rennen, dazu Kameraflug, HD, Bildrate gegen leer, andere Vorlagen; Netplay `desync 0`; eine Schlussprüfung.
