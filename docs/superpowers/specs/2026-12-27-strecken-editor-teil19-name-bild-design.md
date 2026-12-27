# Strecken-Editor Teil 19: Name und Bild in der Streckenauswahl – Entwurf

Stand 2026-12-27. Vom Nutzer gewünscht („neues bild und name für die gemoddeten strecken müssen dann auch rein“) und im Weg bestätigt.

## Ziel

Eine eigene Strecke zeigt in der Streckenauswahl und auf dem Ladebildschirm ihren eigenen Namen, dazu ihr Bild und ihren Umriss. Bei neuen Strecken geschieht das von selbst.

## Was belegt ist

Probe im Spiel am 2026-12-27 mit einem Paket auf dem Platz von Mice N Easy: Name „BERGTAL TOUR 1“, Bild und Umriss erscheinen, das Laden geht. Skripte und Zahlen (git-ignoriert): `.superpowers/research/teil19/`.

| Teil | Ort | Aufbau |
|---|---|---|
| Name | `SLES_019.21`, Tabelle ab `0x8006581C` | 41 × {Zeiger Name, Zeiger Dateiname, u32}. Der Dateiname steht direkt hinter dem Namen. |
| Umriss | `MANIACS/DATA/TRACKSEL.MNG`, Datenblock ab `0x25F8` | Kopf {1, 41, `0x9674`}, dann 41 × {`SPL\0`, 0, Anzahl, 16, Anzahl × 4 s16}; Mitte 0, Radius bis etwa 8150, Ring offen |
| Bild | derselbe Block ab `0xBC6C` | Kopf {2, 1, `0x1315C`}, dann 41 × {u32 Länge, MDEC-Bild Version 3}; 128 × 64, 32 Makroblöcke spaltenweise |

## Nicht-Ziele

- Keine zusätzlichen Plätze in der Auswahl: Eine Strecke ersetzt weiter eine vorhandene.
- Keine anderen Texte (Turnier, Memoiren), keine übersetzten Namen, keine größeren Bilder.
- Kein Foto aus dem Spiel auf Knopfdruck. Ein eigenes Foto geht als PNG.

**Fehlschlag wäre:** ein Paket, mit dem das Spiel nicht mehr lädt; ein Originalprojekt, dessen Paket sich ohne Zutun ändert; ein Bild oder Name am falschen Platz.

## Wege

1. **Gezeichnetes Bild, eigenes PNG möglich (gewählt).** Immer ein passendes Bild ohne Arbeit. Kostet einen kleinen Zeichner in Python.
2. Foto aus dem Spiel. Am echtesten, verlangt aber vor jedem Bauen eine Fahrt.
3. Nur eigenes PNG. Am wenigsten Arbeit, ohne PNG bliebe das falsche Originalbild stehen.

Geschrieben wird mit den Mitteln, die Pakete schon haben: `[[patch]]` auf `main_exe` für den Namen, `[[overlay]]` auf `disc_user` für Umriss und Bild. Jeder Teil ersetzt genau den Platz der Vorlage, gleich lang wie das Original. Kein neues Plugin, kein Eingriff ins Framework.

## Verhalten

**Feld in `track.json`**, freiwillig: `"menue": {"name": "BERGTAL", "bild": "menue.png"}`. Beide Angaben sind einzeln weglassbar.

| | Neue Strecke | Umgebaute Originalstrecke |
|---|---|---|
| Name | `menue.name`, sonst der Name beim Bauen (`--name`), sonst der Ordnername | nur mit `menue.name` |
| Bild | `menue.bild`, sonst gezeichnet | nur mit `menue.bild` |
| Umriss | immer aus der Straße | bleibt |

Ohne `menue` bleibt das Paket einer Originalstrecke bytegleich.

**Name:** Großbuchstaben; Ä, Ö, Ü, ß werden AE, OE, UE, SS, andere Akzente fallen weg. Erlaubt ist, was die Schrift des Spiels zeichnen kann (im Spiel ausgezählt: A bis Z, Ziffern, Leerzeichen und `! " - . / : ?`). Name und Dateiname teilen sich den Platz, der Zeiger auf den Dateinamen wandert mit. Daraus folgen die Längen:
RATMAZE1 14, SLICDICE 18, SK8BOARD 18, TOYSWEEP und DIY 19 (mehr als 19 hat auch das Original nirgends).
Dazu gilt eine Breite von höchstens 183 Punkten, so breit wie der breiteste Originalname: Die Buchstaben sind verschieden breit, 14 × M liefe links aus dem Bild.
- Ein zu langes oder unzulässiges `menue.name` ist ein Baufehler mit Angabe der Grenze.
- Ein Name, der nur aus `--name` oder dem Ordner stammt, wird gekürzt, dazu kommt ein Hinweis.

**Gezeichnetes Bild:** schräge Ansicht der ganzen Strecke von oben (58°) auf dunklem Grund, mit Höhen, Straße und halb hohen Wänden in ihren Farben, Startlinie, weicher Rand ins Menüblau wie im Original. Flächen mit eigenem Bild nehmen dessen mittlere Farbe, Flächen mit Textur der Vorlage ein neutrales Grau.

**Eigenes PNG:** Jede Größe; es wird mittig auf 2 : 1 zugeschnitten und auf 128 × 64 verkleinert. Der weiche Rand kommt dazu. Ein fehlendes oder unlesbares PNG ist ein Baufehler.

**Packen:** Das Bild muss in den Platz der Vorlage passen. Die Stärke der Verkleinerung (`q`) steigt so lange, bis es passt; der Rest wird mit Nullen gefüllt.

**Im Editor:** Rechts ein Abschnitt „Streckenauswahl“ mit Name, Zeichenzähler und Bild, so wie es im Spiel ankommt, also gepackt und wieder entpackt. Knöpfe „Eigenes Bild …“ und „Gezeichnetes Bild“. Das gewählte PNG wird in den Streckenordner kopiert (`menue.png`). Der Name der Strecke bleibt frei; für das Menü zeigt der Editor die umgewandelte Fassung.

**Ohne Blender:** Der Editor soll ganz ohne Blender auskommen (Nutzer, 2026-12-27). Name und Bild gibt es darum nur hier. Das Blender-Add-on bekommt nichts Neues; ein Test sichert nur, dass sein Export das Feld `menue` nicht löscht.

## Grenzen und Netplay

- Zwei Pakete für dieselbe Vorlage schließen sich wie bisher aus. Pakete für verschiedene Vorlagen ändern verschiedene Bytes, teilen sich aber teils einen Sektor (SLICDICE und TOYSWEEP). Das wird im Spiel geprüft.
- Alle Mitspieler brauchen schon heute dasselbe Paket. Daran ändert sich nichts.
- Vorhandene Pakete ändern sich erst beim nächsten Bauen.
- Ins Repo kommen keine Bilder oder Bytes der Disc; Tests benutzen selbst erzeugte Daten.

## Aufteilung

| Datei | Aufgabe |
|---|---|
| `tools/mmtrack/mdec.py` (neu) | Bild 128 × 64 ↔ MDEC Version 3 |
| `tools/mmtrack/menu.py` (neu) | Plätze in EXE und `TRACKSEL.MNG`, Name, Umriss, Patches und Overlays |
| `tools/mmtrack/portrait.py` (neu) | Bild zeichnen, eigenes PNG zuschneiden, weicher Rand |
| `pack.py`, `cli.py`, `trackdir.py` | Feld prüfen, Teile ins Paket |
| `server.py`, `store.py`, `project.py`, `editor/` | Abschnitt „Streckenauswahl“ |

## Prüfung

- Alle 41 Originalbilder: entpackt, neu gepackt, wieder entpackt, dem Original ähnlich und nicht länger als ihr Platz. Umrisse und Namen lesen und unverändert zurückschreiben ergibt dieselben Bytes.
- Beide Testreihen, Blender-Kurztest, Browserprüfung, Disc-Check; 41 Exporte und Pakete ohne `menue` bytegleich.
- Im Spiel: alle fünf Vorlagen mit eigenem Namen und Bild in der Auswahl im Zeitfahren, SLICDICE und TOYSWEEP zugleich aktiv, ein Rennen je auf zwei Vorlagen; danach ein Start ohne Paket mit den Originalnamen.

## Offen

- Ob Umrisse mit Höhen im Menü gut aussehen: Das Original nutzt z teils (DIY 1131), bei Mice N Easy ist sie 0.
