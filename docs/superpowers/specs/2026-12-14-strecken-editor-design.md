# Strecken-Editor für Micro Maniacs Recompiled – Design

Stand 2026-12-14. Freigegeben: Ziel, schrittweises Vorgehen (erst belegen, dann
schreiben), Weg C (Blender-Add-on zuerst, später ein Browser-Viewer), die drei
Entscheidungen unter „Entschieden“.

## Ziel und Warum

Der Nutzer will **eigene Strecken für Micro Maniacs bauen**: zuerst bestehende
Strecken abwandeln, am Ende ganz neue Strecken. Er will dafür vorhandene Assets
aus dem Spiel nutzen und vielleicht auch neue (eigene Modelle und Texturen).
Gespielt werden die Strecken im Recomp: allein, lokal mit mehreren Spielern und
im Netplay.

## Ziele

1. Eine Strecke (`MANIACS/TRACK/*.GT`) von der eigenen Disc öffnen, bearbeiten
   und als Mod speichern. Der Launcher schaltet den Mod wie Widescreen und Cheats ein.
2. Bearbeiten in Blender:
   - Geometrie, Texturen und UVs,
   - Oberflächentypen als Materialien,
   - die Ideallinie als Kurve,
   - Startplätze als Marker.
3. Eigene Texturen und Modelle einbinden, in den Grenzen der PS1: Grafikspeicher,
   Farbpaletten, Polygonbudget, Koordinatenbereich.
4. Vor jedem Export prüfen. Ein Problem erscheint als verständliche Meldung
   („Strecke 12 % zu groß“, „Textur passt nicht in den Grafikspeicher“), nie als
   kaputter Mod.
5. Später: ein kleiner Browser-Viewer zum schnellen Ansehen und Prüfen einer
   Strecke bzw. eines Mod-Ordners, ohne Blender.

## Entschieden (Nutzer, 2026-12-14)

1. **Weitergabe:**
   - Zuerst nur zum Eigengebrauch. Der Mod enthält die ganze geänderte Strecke
     als file-backed `[[overlay]]`, rein in Python.
   - Für Netplay baut jeder Spieler denselben Mod aus demselben Quellordner
     (Blender-Datei bzw. Zwischenordner) selbst. Der Build muss deshalb
     **deterministisch** sein: gleiche Quelle und gleiche Disc ergeben ein
     bytegleiches Mod-Paket. Dann stimmt der Inhalts-Fingerabdruck im Netplay
     (`[netplay] content_negotiation`).
   - Später, falls Strecken öffentlich geteilt werden sollen: ein Mod, der nur
     die Änderungen enthält und beim Spieler aus dessen Disc zusammengesetzt
     wird (Media Preparer, nativer Teil). Das ist ein eigenes Folgeprojekt.
2. **Was außer der `.GT` geändert werden darf:** auch reine Datenwerte im
   Programm oder in Overlays, z. B. Startplätze, Rundenzahl, Kamera, KI-Werte,
   Streckenname und Vorschaubild im Menü. Sie werden als vom Mod-System
   geprüfte `[[patch]]` mit den erwarteten Originalbytes geschrieben. Logik im
   Code wird nicht geändert.
3. **Nutzer und System:** zuerst nur der Repo-Besitzer unter Linux (Nobara).
   Ergebnis ist ein Mod-Ordner. Pfade, Disc-Suche und Add-on bleiben
   plattformneutral, damit Windows später nicht verbaut ist.
4. **Disc:** nur PAL SLES-01921, wie das ganze Projekt (Entscheidung des
   Umsetzers, folgt aus `game.toml`).

## Nicht-Ziele

- Keine Änderung der Spiellogik oder Physik im Code. Es ändern sich nur Daten:
  die Strecke und, wo nötig, geprüfte Datenwerte (siehe Entschieden 2).
- Kein eigenes 3D-Modellierprogramm. Modelliert wird in Blender.
- In dieser Ausbaustufe keine zusätzlichen Streckenplätze im Menü. Eine eigene
  Strecke ersetzt eine bestehende. Ein neuer Menüplatz wäre ein eigenes Folgeprojekt.

## Anti-Ziele (wäre ein Fehlschlag, auch wenn es technisch läuft)

- Spieldaten im Repo, oder Mod-Pakete mit Original-Streckendaten, die als
  Weitergabe gedacht sind. Solche Mods sind in der ersten Stufe nur für den
  Eigengebrauch; jeder baut sie selbst (siehe Entschieden 1).
- Ein Mod, der das Spiel abstürzen lässt oder im Netplay desynchronisiert, ohne
  dass der Export vorher warnt.
- Felder schreiben, deren Bedeutung nur geraten ist. CLAUDE.md: „Nicht raten“.

## Rahmenbedingungen

- **Spieldaten:** Nie Spieldaten, Disc-Images oder Auszüge daraus committen.
  Werkzeuge lesen von der eigenen Disc (wie `tools/mung.py`, `tools/mm_model.py`).
- **Netplay:** Strecken berühren die Spiellogik. Ein Strecken-Mod muss beim
  Netplay für alle identisch sein (Netplay-Grundsatz in CLAUDE.md). Wie das
  Framework das für Disc-Mods erzwingt, wird geprüft (Schritt 0).
- **Ins Spiel kommt die Strecke als Mod-Paket** mit einem `[[overlay]]`, das
  Disc-Bytes beim Lesen ersetzt (psxrecomp `docs/MOD_PACKAGES.md`, braucht
  `disc_sha256` der Originaldisc). Die Dateigröße im Disc-Verzeichnis ändert sich
  dadurch nicht. Darum darf eine geänderte Strecke **nicht größer werden als die
  Originaldatei** und wird bis zu deren Länge aufgefüllt. Ob das Spiel die
  Dateigröße aus dem Verzeichnis liest oder aus einer eigenen Tabelle, wird in
  Schritt 0 geklärt. Größere Strecken: siehe offene Fragen.
- **Framework:** Änderungen an psxrecomp/recomp-ui nur mit Zustimmung des
  Nutzers und nur allgemein. Der Editor selbst lebt im Spiel-Repo.
- **Werkzeuge:** Python 3 (Kern-Bibliothek nur mit der Standardbibliothek, wie
  die vorhandenen Tools). Das Blender-Add-on nutzt Blenders eigenes Python und `bpy`.
- **Grundlage:** `tools/mung.py` und `tools/mm_model.py` (von BenGlut) lesen das
  Format bereits weitgehend. Darauf bauen wir auf, statt es neu zu erfinden.

## Wege (abgewogen, gewählt: C)

| Weg | Vorteil | Nachteil |
|---|---|---|
| A) Eigener Browser-Editor | alles Spielspezifische an einem Ort | Modellieren, UVs und Texturzuschnitt müssten selbst gebaut werden: viel Arbeit, bleibt schwächer als ein 3D-Programm |
| B) Blender-Add-on | Modellieren, UVs, Texturen und fremde Modelle bringt Blender mit; wir bauen nur das Spielspezifische | Blender nötig, Einarbeitung |
| **C) B zuerst, später ein Browser-Viewer** | wie B, dazu schnelles Ansehen und Prüfen ohne Blender | der Viewer ist zusätzliche Arbeit, kommt aber zuletzt |

Gewählt hat der Nutzer C. Alle Wege teilen dieselbe Kern-Bibliothek, sie ist der
größte Teil der Arbeit.

## Aufbau

1. **Kern-Bibliothek** (`tools/mmtrack/`, Python, nur Standardbibliothek)
   - Liest eine `.GT`-Strecke (MUNG-Container, Datenblock, VRAM, Chunks) in ein
     Datenmodell: Polygone mit Oberflächentyp, Kollisionsflächen, Ideallinie,
     Startplätze, Texturseiten und Paletten, übrige Chunks.
   - Schreibt das Datenmodell zurück, inklusive räumlichem Index und aller
     abgeleiteten Felder.
   - **Prüfung:** Größe gegen die Originaldatei, Koordinatenbereich (s16),
     Polygon- und Speicherbudget, VRAM-Belegung und Paletten, Pflichtdaten
     (geschlossene Ideallinie, Startplätze, Kollision unter der Fahrbahn).
   - **Mod-Paket:** erzeugt einen Mod-Ordner (Manifest mit `[[overlay]]`,
     `disc_sha256`, Prüfsummen), den der Launcher anbietet.
   - Kommandozeile: `info`, `export` (Datenmodell als Ordner), `build` (Ordner →
     Strecke + Prüfung), `pack` (→ Mod), `check` (Roundtrip).
2. **Blender-Add-on** (`tools/blender/mmtrack_blender/`)
   - Import: Strecke → Objekte, Materialien je Oberflächentyp (eigene
     Eigenschaft am Material), Ideallinie als Kurve, Startplätze als Empties,
     Texturen als Bilder mit PS1-Paletten.
   - Export: über die Kern-Bibliothek (prüfen, schreiben, als Mod packen). Fehler
     erscheinen im Blender-Fenster.
   - Neue Assets: beliebige Blender-Objekte. Beim Export werden Texturen auf
     PS1-Paletten (4/8 Bit) reduziert und in freie VRAM-Bereiche gelegt, Polygone
     in Dreiecke und Vierecke der unterstützten Arten zerlegt.
3. **Browser-Viewer** (zuletzt): zeigt Strecke bzw. Mod-Ordner in 3D und als
   Draufsicht mit Ideallinie, Oberflächentypen, Startplätzen und dem Ergebnis
   der Prüfung. Er wird von der Kern-Bibliothek lokal ausgeliefert und schreibt nichts.

## Vorgehen in Schritten (jeder Schritt endet mit Statusbericht und OK)

0. **Belegen:**
   - Wie lädt das Spiel eine Strecke: welche Dateien, wohin, mit welcher Größe?
   - Was bedeuten die offenen Felder: Oberflächen-Bits, räumlicher Index,
     kleinere Chunks, `.TT`, Startplätze?
   - Gehen Disc-Overlays im Netplay und werden sie dort erzwungen?
   - Methode: am laufenden Spiel über den Debug-Server (`read_ram`, Savestates,
     Watchpoints) und im Spielcode. Jede Feldbedeutung wird durch einen
     Änderungstest im Spiel bestätigt, z. B. eine Ideallinie verschieben und
     beobachten, dass die KI anders fährt.
   - Ergebnisse landen in NOTES.md, Unklares unter „Offene Fragen“.
1. **Roundtrip:** Die Kern-Bibliothek liest jede Strecke der Disc und schreibt sie
   bytegleich zurück (`check` über alle `.GT`).
2. **Abwandeln:** Texturen tauschen, Geometrie verschieben bei gleicher Struktur,
   Oberflächen umfärben, Ideallinie ändern. Index und abgeleitete Felder werden
   neu berechnet. Als Mod im Spiel getestet: Rennen, Vs-Modus, Netplay mit zwei Peers.
3. **Blender-Add-on** für Import und Export der abgewandelten Strecken.
4. **Neue Geometrie und Assets:** Polygone hinzufügen und entfernen, neue
   Texturen und Modelle, schließlich eine komplett neue Strecke anstelle einer
   bestehenden.
5. **Browser-Viewer.**

## Was dem Umsetzer überlassen ist

- Interne Struktur der Kern-Bibliothek und des Add-ons, Dateiformat des
  Zwischenordners (Vorschlag: JSON + PNG + OBJ, lesbar und diffbar).
- Wie Texturen auf PS1-Paletten reduziert werden, solange das Ergebnis die
  Grenzen einhält und das Spiel es korrekt zeigt.
- Tests: Unit-Tests der Kern-Bibliothek mit synthetischen Daten. Echte
  Streckendaten nur lokal von der Disc, nie im Repo.

## Offene Fragen (vor bzw. in Schritt 0 zu klären)

- Wo liegen Startplätze, Rundenzahl, Kamera und KI-Werte je Strecke: in der
  `.GT`, in `.TT`, in einem Overlay (GAME.BIN/PRERACE.BIN) oder in der EXE?
- Größere Strecken als das Original: Ist auf der Disc Platz, und lässt sich die
  Dateigröße per Overlay ändern? Oder hat das Spiel eine Ladegrenze (Heap)?
- Welche Blender-Version wird unterstützt? Vorschlag (Umsetzer): die, die Fedora
  aktuell liefert.
- Nutzung und Weiterentwicklung von BenGlut's Tools: Absprache mit BenGlut.
