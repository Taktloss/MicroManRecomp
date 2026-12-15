# Strecken-Editor: eine Strecke in Blender abwandeln

Mit dem Strecken-Editor änderst du eine vorhandene Strecke von Micro Maniacs (PAL,
SLES-01921) und spielst sie als Mod. Stand Teil 2:

- Geometrie verschieben: Wände, Boden und Bild bei gleicher Struktur,
- Texturen in den vorhandenen Paletten neu malen,
- die Ideallinie der KI ändern.

Neue Polygone, Objekte oder Wände sind noch nicht möglich (siehe „Grenzen“).

## Was du brauchst

- deine eigene Disc als `.cue` + `.bin` (PAL, SLES-01921),
- dieses Repository (Python 3, nur Standardbibliothek),
- Blender 4.2 oder neuer (getestet: 5.2 LTS),
- das gebaute Spiel (`build-release/`).

Streckenordner und Mods enthalten Spieldaten. Lege sie **außerhalb** des Repositorys ab.

## 1. Streckenordner exportieren

```bash
python3 -m tools.mmtrack export <cue> RATMAZE1 ~/strecken/ratmaze1
```

Der Ordner enthält:

- `track.json`: Polygone, Bodenhöhen und Ideallinie, nur ganze Zahlen;
- `textures/*.png`: die bearbeitbaren Texturen.

Mice N Easy ist `RATMAZE1`. `python3 -m tools.mmtrack info <cue> <STRECKE>` zeigt eine Übersicht.

## 2. Add-on installieren

- **Bearbeiten → Einstellungen → Add-ons → Von Datei installieren**: den Ordner
  `tools/blender/mmtrack_blender` als Zip packen und auswählen.
- Alternativ `tools/blender/mmtrack_blender` in den Add-on-Ordner von Blender verlinken.

In den Add-on-Einstellungen eintragen:

| Feld | Inhalt |
|---|---|
| Repo-Ordner | dieses Repository (dort liegt `tools/mmtrack`) |
| Disc (.cue) | deine Disc |
| Mod-Ausgabe | z. B. `<Spielordner>/mods/installed` |
| Mod-ID | z. B. `mmtrack.meinestrecke` |

Die Buttons findest du in der 3D-Ansicht in der Seitenleiste (N) unter dem Reiter **mmtrack**.

## 3. In Blender bearbeiten

**Streckenordner importieren** lädt den Ordner in die Sammlung `mmtrack`:

| Objekt | Bedeutung |
|---|---|
| `mm_list_NNN` | eine Polygonliste. Gleiche Positionen teilen sich einen Eckpunkt; verschiebst du ihn, wandern alle Polygone daran mit. |
| Flächen mit Attribut `mm_wall = 1` | Grundriss einer Wand. Verschiebst du diese Fläche, verschiebt sich die Wandkollision (Quader und Kantenbaum folgen beim Bauen). Die sichtbaren Wandflächen verschiebst du mit. |
| `mm_floor_sS_oO` (Empty) | Bodenebene. Die Höhe steht in der Eigenschaft `mm_floor_z` (Spieleinheiten, kleiner = höher). |
| `mm_racing_line` | Ideallinie der KI. Punkte verschieben, keine Punkte hinzufügen oder löschen. |
| Materialien `mm_tex_…` | Texturen als Bilder. Malen, dann das Bild speichern (oder einfach exportieren: geänderte Bilder werden mitgespeichert). |

Maßstab: 1 Blender-Meter = 1000 Spieleinheiten, Blender-Z zeigt nach oben. Beim
Export wird auf ganze Zahlen gerundet; unveränderte Ecken bleiben exakt.

## 4. Exportieren und Mod bauen

- **In Streckenordner schreiben** schreibt `track.json` und geänderte Texturen zurück.
  Passt die Struktur nicht mehr (Fläche gelöscht oder hinzugefügt, Objekt umbenannt,
  Punkt der Ideallinie gelöscht), bricht der Export mit einer Meldung ab und schreibt nichts.
- **Mod bauen** schreibt den Ordner, prüft alles und baut das Mod-Paket
  `<Mod-Ausgabe>/<Mod-ID>/1.0.0/`. Fehler erscheinen oben in Blender.

Ohne Blender geht dasselbe auf der Kommandozeile:

```bash
python3 -m tools.mmtrack build <cue> ~/strecken/ratmaze1 --out neu.GT
python3 -m tools.mmtrack pack  <cue> RATMAZE1 ~/strecken/ratmaze1 --out <Spielordner>/mods/installed --id mmtrack.meinestrecke
```

## 5. Im Spiel

Im Launcher unter **Mods** das Feature „Circuits“ des Pakets einschalten. Die Strecke
ersetzt das Original, auch im Zweikampf und Teamzweikampf.

**Netplay:** Alle Spieler brauchen dasselbe Paket. Gib den Streckenordner weiter
(nicht das Paket, es enthält Spieldaten). Jeder baut damit aus seiner eigenen Disc. Der
Build ist bytegleich, Peers mit anderem Inhalt werden abgewiesen.

## Wände und Hindernisse hinzufügen (Teil 4)

Neue Wände sind unsichtbare Kollisionsblöcke: Die Figuren prallen ab oder gleiten entlang,
zu sehen ist nichts. (Sichtbare Geometrie kommt in einem späteren Teil; bis dahin kannst
du vorhandene Wandflächen dorthin schieben.)

1. Eine Fläche auf den Boden zeichnen, als eigenes Mesh-Objekt (z. B. Ebene oder Kreis,
   Ecken in der Draufsicht setzen). Jede Fläche des Objekts wird ein Hindernis; die Höhe der
   Ecken zählt nicht, nur x/y.
2. Objekt auswählen, **Als Hindernis markieren**. Das setzt die Eigenschaft `mm_block = 1`
   und hängt das Objekt in die Sammlung `mmtrack`.
3. Optional die Höhe über dem Boden: Eigenschaft `mm_height` (ganze Zahl, Spieleinheiten,
   Standard 754 wie die Originalwände).
4. **Mod bauen**. In `track.json` stehen die Hindernisse unter `blocks`
   (`{"polygon": [[x, y], …], "height": …}`); dort kann man sie auch von Hand eintragen.

Regeln:

- Die Form darf beliebig sein (auch L- oder U-förmig), sich aber nicht selbst schneiden.
  Der Build zerlegt sie in konvexe Stücke; jedes Stück ist ein Wand-Quader.
- Ein Hindernis liegt ganz auf **einer** Bodenebene (Sektion). Über eine Sektionsgrenze
  hinweg: in zwei Flächen teilen. Wo sich zwei Bodenebenen überdecken, `section` in
  `track.json` angeben.
- **Die KI fährt hindurch.** Die Computerfahrer prüfen keine Wände. Abhilfe: die Ideallinie
  (`mm_racing_line`) um das Hindernis herum legen.
- Immer vom Streckenordner aus weiterarbeiten, nicht von einer gebauten `.GT`: Der Build
  fügt die Hindernisse jedes Mal neu in die Originalstrecke ein.
- Jedes Hindernis kostet etwas Speicher (gut 150 Bytes je Stück); die Grenze aus Teil 3
  gilt, `pack` meldet, wenn es zu viel wird.

Meldungen und was hilft:

| Meldung (Anfang) | Abhilfe |
|---|---|
| „Weniger als 3 Ecken“ / „Die Fläche ist 0“ | Fläche mit mindestens 3 Ecken zeichnen. |
| „Der Umriss schneidet oder berührt sich selbst“ | Ecken so legen, dass sich keine Kanten kreuzen; sonst in zwei Flächen teilen. |
| „liegt über mehreren Sektionen“ | An der Sektionsgrenze in zwei Flächen teilen. |
| „liegt auf keiner waagrechten Bodenebene“ | Fläche ganz auf einen Boden legen (Rampen und schräge Böden gehen nicht). |
| „liegt auf mehreren Bodenebenen … section angeben“ | In `track.json` beim Hindernis `"section": N` eintragen. |
| „… Objekte (Grenze 1000)“ | Weniger oder größere Hindernisse in dieser Sektion. |
| „Wand-Vorfilter übereinander (Grenze 16)“ | Hindernisse weiter auseinander stellen oder zu größeren Flächen zusammenfassen. |
| „mm_height muss eine ganze Zahl sein“ / „height …“ | Ganze Zahl von 1 bis 32767 eintragen. |
| „Unbekannte Streckenobjekte“ | Für ein neues Hindernis „Als Hindernis markieren“; sonst das Objekt aus `mmtrack` entfernen. |

## Größere Strecken (Teil 3a)

`pack` nimmt auch eine `.GT` an, die größer als das Original ist, etwa aus einem anderen
Werkzeug. Der Editor selbst erzeugt solche Dateien erst in einem späteren Teil.

- **Grenze:** Nur der Datenblock darf wachsen; VRAM- und Klang-Teil nicht. Wie viel, steht je
  Strecke in `tools/mmtrack/limits.py`: gemessener freier Speicher im ungünstigsten Modus
  (Netplay mit 8 Spielern), abzüglich dessen, was die schwerste Figurenwahl zusätzlich braucht,
  und 16 KB Reserve. Bunk Bed Burnout (SCALECTR), Hoops-A-Daisy (CROQUET) und Straight N Marrow
  (GREENHOU) dürfen gar nicht wachsen, weil schon das Original die Reserve nicht übrig lässt;
  19 Strecken haben weniger als 32 KB. Viel Luft haben etwa Mice N Easy (RATMAZE1, 278 860)
  und die Bonusstrecken (über 270 000).
  Darüber bricht `pack` mit einer Meldung ab, die Überschuss, Original und Grenze nennt.
- **Spiel-Build:** Eine größere Strecke wird über das Plugin `mmr_tracks` geladen, das fest
  ins Spiel gebaut ist. Du brauchst also einen Spiel-Build ab diesem Stand. Im Netplay
  braucht ihn jeder Spieler, dazu dasselbe Paket; abweichende Peers werden abgewiesen.
- Bis zur Originalgröße bleibt das Paket ein Disc-Overlay wie in Teil 2.
- Sind für dieselbe Strecke ein Overlay-Paket (Originalgröße) und ein Plugin-Paket (größer)
  eingeschaltet, gewinnt das Plugin. Eine Warnung gibt es dafür nicht; schalte nur eines ein.

## Noch größere Strecken mit 8 MB RAM (Teil 3b)

Wächst der Datenblock über die Grenze oben hinaus, baut `pack` ein Paket, das 8 MB RAM
verlangt, und sagt das mit einem Hinweis.

- **Zweite Grenze:** 6 291 456 Bytes mehr als die 2-MB-Grenze (Heap und Stack rücken um genau
  so viel nach oben). Damit dürfen auch Bunk Bed Burnout, Hoops-A-Daisy und Straight N Marrow
  um gut 6 MB wachsen. Darüber bricht `pack` ab; die Meldung endet mit „mit 8 MB RAM“.
- **Was passiert:** Das Paket verlangt das mitgelieferte Paket `mmr.ram8` (versteckt), und das
  schaltet die 8-MB-Erweiterung des Frameworks ein. Du musst nichts von Hand einschalten.
  Ohne ein solches Paket bleibt das Spiel bei 2 MB.
- **Netplay:** Alle Spieler brauchen dasselbe Paket; wer ein anderes (etwa die 2-MB-Fassung
  derselben Strecke) oder keins hat, wird abgewiesen. Spielstände (Savestates) passen nur zur
  selben RAM-Einstellung.
- **Spiel-Build:** ab diesem Stand (Plugin `mmr_ram8`, fest ins Spiel gebaut).

## Grenzen (Teil 2)

Der Build prüft und meldet Folgendes verständlich:

- Koordinaten außerhalb -32768..32767.
- Polygone oder Listen hinzufügen oder entfernen.
- Eine Liste in eine Rasterzelle schieben, in der schon eine andere liegt. Beispiel: Die
  Endwand von Mice N Easy lässt sich um 350 nach innen schieben, um 400 nicht mehr.
- Ein Wand-Grundriss, der nicht mehr konvex ist oder seine Drehrichtung wechselt.
- Grundrisse großer Kantenbäume (BSP): Sie dürfen nur gemeinsam um denselben Vektor
  verschoben werden.
- Texturen:
  - falsche Bildgröße ist ein Fehler;
  - fremde Farben werden auf die nächste Palettenfarbe gesetzt;
  - Texel, die eine andere Textur mit anderer Palette mitbenutzt, dürfen sich nicht ändern;
  - Paletten bleiben unverändert.
- Ein Wand-Quader, der durch das Verschieben aus -32768..32767 herausragen würde.
- Ein Boden, der so weit verschoben wird, dass eine Wand seiner Sektion nicht mehr wirkt.
  Die Wand wirkt von 1960 über bis 245 unter ihrem Quader. Hebst du die Wand-Grundrisse mit
  an, wandert der Quader mit.
- Material oder Textur einer Fläche tauschen. UVs ändern geht; sie zeigen dann auf andere
  Texel derselben Textur, das Bild selbst bleibt unverändert.
- Ideallinien mit Abzweigung (NURSERY, RATMAZE2) sind nicht bearbeitbar.
- Größer als das Original wird eine Strecke im Editor nur durch Hindernisse (Teil 4);
  die Grenze prüft `pack`.

Noch nicht möglich, weil die Bedeutung nicht belegt ist:

- neue sichtbare Wände und Objekte (unsichtbare Hindernisse: Teil 4);
- Oberflächentypen (Grip, Geräusch);
- Startplätze;
- neue Texturseiten.

Belege und offene Fragen: `NOTES.md`, Abschnitt „Strecken-Editor – Belege“.
