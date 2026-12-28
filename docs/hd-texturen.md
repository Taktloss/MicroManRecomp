# HD-Texturen

Das Spiel kann seine eigenen Texturen beim Spielen vergrößern. Alles entsteht auf deinem Rechner aus deiner eigenen Disc.
Bilder aus dem Spiel werden nicht mitgeliefert und nicht gespeichert. Mitgeliefert sind nur selbst gezeichnete Schriften und Zeichen
für die Anzeigen im Rennen.

## Einschalten

1. Launcher öffnen. Auf der Startseite steht die Karte „Quick Mods“, dort **HD Textures** einschalten.
   Bei schmalem Fenster steht die Karte unter den Speicherkarten: mit dem Mausrad nach unten scrollen.
2. Unter **Mods → HD Textures** steht **Enlarge while playing**:
   - **4x**: am schärfsten (Vorgabe)
   - **2x**: weniger Grafikspeicher
   - **Off**: nichts vergrößern, nur die mitgelieferten und deine eigenen Bilder zeigen (**Load replacements** aus: auch die nicht)
3. Der Renderer muss **OpenGL** sein (Vorgabe). Dann **Play**.

Die Wahl gilt ab dem nächsten Start des Spiels.

## Im Spiel umschalten

**F4** wechselt jederzeit zwischen HD und Original, oben links steht kurz „HD textures on“ oder „off“. Das wirkt sofort auf alles und
gilt bis zum Beenden. Im Netplay ändert es nur dein eigenes Bild.

- Die Taste lässt sich ändern: in `config.ini` neben dem Spiel, Abschnitt `[KeyMap]`, Zeile `HdTextures = F4`.
- Ist HD Textures im Launcher aus, sagt die Einblendung, wo du es einschaltest.

## Anzeigen im Rennen

Namen, Ziffern, Uhr, Energie, Plätze und Ausrufe wie „GO!“ sind für alle Figuren neu gezeichnet und mit HD Textures von selbst scharf.
Die Schriften der Menüs werden weiter nur vergrößert.

**Scharfe Porträts** zeigen Figuren des Spiels und werden deshalb nicht mitgeliefert. Du machst sie einmal aus deiner eigenen Disc, im Ordner des Projekts
von GitHub (braucht nur Python 3; im fertigen Release-Paket fehlt das Werkzeug noch):

```bash
python3 -m tools.anzeigen.eigene "Pfad/zur/Disc.cue" "Ordner/des/Spiels"
```

Die Bilder landen in `mods/texture-packs/SLES-01921/replacements/anzeigen`: **nicht weitergeben**. Zum Entfernen diesen Ordner löschen.

## Was zu erwarten ist

- Schrift, Kanten und Muster werden glatter. Neue Einzelheiten entstehen nicht: Was im Original nicht gezeichnet ist, fehlt weiter.
- Beim ersten Anblick einer Szene siehst du kurz das Original, danach die vergrößerten Texturen.
- Videos und Texturen, die sich dauernd ändern, bleiben im Original.
- Es kostet Rechenzeit. Gemessen auf dem Entwicklungsrechner: 0,6 bis 2,6 ms mehr je Bild bei 20 ms Spielraum, dazu bis zu 28 MB
  Grafikspeicher. Ruckelt es, HD Textures ausschalten: 2x spart kaum Rechenzeit.
- Im Netplay wählt jeder für sich. Spielablauf, Spielstände und Speicherkarten bleiben unberührt.

## Eigene Bilder

Unter **Mods → HD Textures** öffnet **Open folder** den Ordner `mods/texture-packs/SLES-01921`.

- Mit **Dump textures** sammelt das Spiel die Originale in `dumps`. Diese Bilder stammen aus dem Spiel: **nicht weitergeben**.
- Ein bearbeitetes Bild mit gleichem Dateinamen gehört nach `replacements`. Es hat immer Vorrang vor der Vergrößerung.

## Eigene Strecken

Große Bilder von Strecken aus dem [Strecken-Editor](strecken-editor.md) kommen beim Installieren von selbst nach `replacements/mmtrack`. Der Editor
führt dort eine Liste (`mmtrack.json`) und löscht nur, was keine seiner Strecken mehr braucht. Dafür muss **HD Textures** an sein, **Enlarge while playing**
darf auf **Off** stehen. Ohne HD Textures siehst du dieselben Bilder in der Größe des Originals.

Einzelheiten zum Dateiformat (englisch): `psxrecomp/docs/HD_TEXTURE_PACKS.md`.
