# Strecken-Editor: eine Strecke in Blender abwandeln

Mit dem Strecken-Editor änderst du eine vorhandene Strecke von Micro Maniacs (PAL,
SLES-01921) und spielst sie als Mod. Stand Teil 12:

- Geometrie verschieben: Wände, Boden und Bild bei gleicher Struktur,
- Texturen in den vorhandenen Paletten neu malen,
- die Fahrlinie der Computerfahrer ändern, mit beliebig vielen Punkten, und per Knopf
  um Hindernisse legen (Teil 7),
- Strecken größer machen als das Original (Teil 3),
- neue Wände und Hindernisse einbauen (Teil 4), sichtbar im Stil einer Originalwand
  (Teil 5) oder deckend in einer frei gewählten Farbe (Teil 6),
- den Startplatz verschieben (Teil 8),
- frei modellierte Deko einbauen, nur sichtbar (Teil 9),
- eigene Bilder auf Deko und Hindernisse legen (Teil 10), mit 16 oder 256 Farben (Teil 11) oder
  einer Palette je Bildblock (Teil 12).

Befahrbare neue Böden und ganz neue Strecken sind noch nicht möglich (siehe „Grenzen“).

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
| `mm_racing_line` | Fahrlinie der Computerfahrer, in Fahrtrichtung. Punkte verschieben, hinzufügen und löschen (siehe „Fahrlinie“). |
| Materialien `mm_tex_…` | Texturen als Bilder. Malen, dann das Bild speichern (oder einfach exportieren: geänderte Bilder werden mitgespeichert). |

Maßstab: 1 Blender-Meter = 1000 Spieleinheiten, Blender-Z zeigt nach oben. Beim
Export wird auf ganze Zahlen gerundet; unveränderte Ecken bleiben exakt.

## 4. Exportieren und Mod bauen

- **In Streckenordner schreiben** schreibt `track.json` und geänderte Texturen zurück.
  Passt die Struktur nicht mehr (Fläche gelöscht oder hinzugefügt, Objekt umbenannt,
  Kurve der Fahrlinie umbenannt), bricht der Export mit einer Meldung ab und schreibt nichts.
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

## Wände und Hindernisse hinzufügen (Teil 4 und 5)

Neue Wände sind Kollisionsblöcke: Die Figuren prallen ab oder gleiten entlang. Seit Teil 5
sind sie im Spiel auch zu sehen (Wände und Deckel im Stil einer Originalwand der Strecke,
siehe „Hindernisse sichtbar machen“). Mit `visible: false` bleiben sie unsichtbar wie in Teil 4.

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
- **Die Computerfahrer bleiben daran hängen**, wenn ihre Fahrlinie hindurchführt: Sie fahren
  die Linie ab und stoßen gegen den Klotz. Abhilfe: die Fahrlinie mit **Fahrlinie um
  Hindernisse legen** herumführen (siehe „Fahrlinie“). `build` und `pack` melden jede
  Stelle, an der die Linie durch ein Hindernis läuft.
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

## Hindernisse sichtbar machen (Teil 5)

Jedes Hindernis ist standardmäßig sichtbar. Der Build setzt Wände rundum vom Boden bis zur
Höhe und einen Deckel darauf, genau auf den Grundriss der Kollision.

- **Wandstil:** Die Wände kopieren eine Originalwand der Strecke, mit Farbe, Licht und
  Textur. Zur Wahl stehen die Texturen texturierter Originalwände (Name wie unter `textures`,
  z. B. `0015_7fc0`) und `beleuchtet`, die untexturierten Wände, die das Spiel selbst
  beleuchtet. Auf Mice N Easy (RATMAZE1) sind das die Glaswände; es ist dort der einzige Stil.
  Halbtransparente Wände werden nicht angeboten.
  - In Blender: Panel **Wandstil**, Menü mit den Stilen der Strecke; „Automatisch“ nimmt
    den Stil der nächsten Originalwand.
  - In `track.json`: `"style": "…"` beim Hindernis; fehlt es, gilt automatisch.
  - Eine Kachel ist so groß wie die Originalwand, von der der Stil stammt. Längere Wände
    werden gekachelt, kürzere Kanten bekommen eine gekürzte Kachel.
- **Unsichtbar:** in Blender **Sichtbar umschalten** (Drahtgitter = unsichtbar), in
  `track.json` `"visible": false`. Dann gilt Teil 4: nur Kollision.
- **Höhe:** Sichtbare Hindernisse sind höchstens 3000 hoch (bis dahin im Spiel geprüft);
  unsichtbare bis 32767.
- **Vorschau in Blender:** Sichtbare Hindernisse werden beim Import als Klotz in ihrer Höhe
  angezeigt. Für den Build zählt weiter nur die Grundfläche. Die Texturvorschau auf dem Klotz
  ist nur grob.
- **Speicher:** Ein sichtbares Hindernis kostet deutlich mehr als ein unsichtbares. Beispiel:
  drei Hindernisse auf Mice N Easy brauchen sichtbar 3340 Bytes, unsichtbar 608. Die
  Bildrate hat sich im Test nicht verändert, auch mit 800 Klötzen nicht.
- Die Computerfahrer bleiben an Hindernissen hängen, durch die ihre Fahrlinie führt (siehe
  oben und „Fahrlinie“).

### Farbige Hindernisse (Teil 6)

Mit dem Wandstil `farbe:RRGGBB` (Hex wie in Bildprogrammen, z. B. `"style": "farbe:c05030"`)
wird ein Hindernis deckend in dieser Farbe gezeigt. Der Deckel hat die volle Farbe, die
Seiten sind je nach Richtung etwas dunkler, damit der Klotz räumlich wirkt. Das ist der Weg
für massive Klötze auf Strecken, die nur Glaswände haben, wie Mice N Easy.

- In Blender: **Farbe wählen …** im Panel öffnet einen Farbwähler; die Vorschau zeigt den
  Klotz in der Farbe.
- Als Vorlage dient eine einfarbige, deckende Originalfläche der Strecke. 38 von 41 Strecken
  haben eine; auf den anderen gibt es eine Meldung.
- Strecken ganz ohne Originalwand-Stil, aber mit Farbvorlage: Hindernisse ohne `style` werden
  grau (`farbe:a0a0a0`).
- Speicher: weniger als der Glasstil, weil die Kacheln größer sind (Beispiel: zwei farbige
  Klötze auf Mice N Easy 936 Bytes).

| Meldung (Anfang) | Abhilfe |
|---|---|
| „Wandstil … gibt es auf dieser Strecke nicht (vorhanden: …)“ | Einen der genannten Stile nehmen oder `style` weglassen. |
| „Stil … Farbe als farbe:RRGGBB angeben“ | Genau sechs Hex-Ziffern nach `farbe:`. |
| „Die Strecke hat keine Vorlage für farbige Wände“ | Auf dieser Strecke (3 von 41) einen anderen Stil nehmen oder `visible: false`. |
| „Die Strecke hat keine Originalwand als Vorlage“ | Auf dieser Strecke gibt es weder Stil noch Farbvorlage; `visible: false` setzen. |
| „sichtbare Hindernisse sind höchstens 3000 hoch“ | Niedriger bauen oder `visible: false`. |
| „visible muss true oder false sein“ / „mm_visible muss 0 oder 1 sein“ | Wert korrigieren (Blender: Schalter benutzen). |
| „style muss ein Name sein“ / „mm_style …“ | Stil über das Menü wählen. |
| „Polygon … läge zu weit hinter der ersten Liste“ | Zu viele neue Flächen in dieser Sektion (grob 250 KB): weniger oder niedrigere sichtbare Hindernisse, oder einige unsichtbar. |

## Fahrlinie (Teil 7)

Die Computerfahrer fahren eine Linie aus Punkten ab (`mm_racing_line` in Blender,
`racing_line` in `track.json`). Sie steht in Fahrtrichtung; der erste Punkt ist Punkt 0, an ihm
zählt das Spiel die Runden.

**Von Hand:** In Blender die Kurve bearbeiten (Tab): Punkte verschieben, mit Unterteilen
oder Extrudieren hinzufügen, mit X löschen. Der erste Kurvenpunkt bleibt immer Punkt 0;
verschieben darfst du ihn, löschen nicht. Ein neuer Punkt übernimmt die übrigen Werte
(Breite, Richtung) von seinem Vorgänger. Zwischen 3 und 255 Punkte (das Spiel speichert die Punktnummer in einem Byte).

**Automatisch:** Der Knopf **Fahrlinie um Hindernisse legen** (oder
`python3 -m tools.mmtrack line <cue> <ORDNER>`) schreibt erst die Szene in den Ordner und legt
dann die Linie mit 300 Einheiten Abstand um jedes Hindernis: auf der kürzeren Seite, die ganz
auf dem Boden des Hindernisses liegt und keine Originalwand und kein anderes Hindernis
schneidet. Punkte zu nah am Hindernis fallen weg. Dicht beieinanderliegende Hindernisse
werden gemeinsam umfahren. Ein zweiter Druck ändert nichts mehr. Die Kurve in Blender wird
danach neu aufgebaut.

Was im Hintergrund passiert: Das Spiel merkt sich in jeder Bodenzelle, auf welchen
Linienpunkt man dort zufährt; die Computerfahrer kommen nur über diese Nummern weiter.
Werden Punkte hinzugefügt oder gelöscht, beschriftet der Build diese Zellen mit um. Ohne
Änderung an der Punktzahl bleibt die gebaute Strecke bytegleich zum Original.

Ordner aus Teil 1–6 (Linie mit `next`) gehen weiter, solange die Punktzahl gleich bleibt; der
erste Export aus Blender oder `line` schreibt sie im neuen Format.

| Meldung | Was hilft |
|---|---|
| „Hinweis: Die Fahrlinie läuft durch Hindernis N (zwischen Punkt i und j)“ | Knopf **Fahrlinie um Hindernisse legen** oder die Kurve von Hand herumführen. Nur ein Hinweis, der Build geht trotzdem. |
| „Hindernis N blockiert die Fahrlinie, kein Platz zum Ausweichen“ | Auf keiner Seite sind 300 Einheiten Platz bis zur Wand oder zum Bodenrand. Hindernis schmaler machen oder versetzen, oder die Linie von Hand legen. |
| „Punkt 0 … liegt im Hindernis N oder näher als 300 daran“ | Hindernis oder den ersten Kurvenpunkt verschieben. |
| „Punkt 0 … muss als erster Punkt in der Liste stehen“ / „… fehlt“ | In Blender den ersten Kurvenpunkt nicht löschen; in `track.json` den Eintrag mit `id: 0` nach vorn. |
| „… im alten Format (mit next) und hat N Punkte statt M“ | Ordner neu exportieren oder in Blender importieren und wieder exportieren. |
| „Die Linie dieser Strecke hat eine Abzweigung“ | NURSERY und RATMAZE2: nur Punkte verschieben. |
| „Die Linie braucht mindestens 3 und höchstens 255 Punkte“ | Punkte hinzufügen oder löschen. |

Im Test (RATMAZE1, Klotz 400 × 400 auf der Linie): Ohne Umweg bleiben die Computerfahrer am
Klotz hängen; mit Umweg fahren sie drei Runden ins Ziel, keiner berührt den Klotz. Netplay
mit zwei Spielern läuft gleich.

## Startplatz (Teil 8)

Die ganze Startaufstellung hängt an einem Punkt: dem Pfeil `mm_start` in Blender (`start` in
`track.json`: `x`, `y`, `z` und `angle` in Grad, 0 = +x, gegen den Uhrzeigersinn). Verschiebst
du den Pfeil, wandern alle Fahrer mit; drehst du ihn um die Hochachse, dreht sich die Aufstellung
um ihn, und die Fahrer fahren in die neue Richtung los. Die kleinen Kugeln am Pfeil zeigen die
vier vermessenen Plätze (der Spieler steht an Kugel 1); sie werden nicht exportiert. Einzelne
Plätze lassen sich nicht verschieben, die Abstände stehen im Spielprogramm.

- **Fehler** (der Build bricht ab): Ein Platz steht in einem eigenen Hindernis auf derselben
  Ebene oder in einer Wand der Strecke. Blender warnt schon beim Exportieren.
- **Hinweise** (der Build läuft): Der Start liegt mehr als 2048 Einheiten von Punkt 0 der
  Fahrlinie entfernt (dort beginnt die Rundenzählung), oder die Startrichtung weicht mehr als 90°
  von der Fahrlinie ab.
- Ob die Fahrer auf Boden stehen, prüft das Werkzeug nicht: die Bodenerkennung ist dafür nicht
  verlässlich. Die Höhe `z` kommt aus dem Pfeil; setz ihn auf den Boden.
- Unbekannt sind der Platz des 5. Fahrers und die Aufstellung im Vs-Modus mit bis zu 8 Fahrern.
- Bleibt der Pfeil, wo er war, ändert sich an den Startdaten nichts.

## Deko (Teil 9)

Deko ist alles, was man nur sieht: Bögen, Schilder, schräge Bretter, schwebende Platten. Man
fährt hindurch, es gibt keine Kollision (dafür sind die Hindernisse da).

1. Ein beliebiges Mesh in Blender modellieren, auswählen, im Panel „Als Deko markieren“. Es heißt
   dann `mm_decor_<name>`.
2. Das Aussehen kommt aus dem Material jeder Fläche:
   - `mm_tex_<textur>`: eine Textur der Strecke (die Materialien gibt es nach dem Import). Die UVs
     zählen: 0..1 ist die ganze Textur; ohne UVs liegt sie einmal auf der Fläche. UVs außerhalb
     0..1 (Kacheln) gehen nicht: die Fläche dann unterteilen.
   - `mm_farbe_rrggbb`: eine Farbe, zum Licht schattiert (oben hell, Seiten dunkler). „Farbe
     wählen …“ im Panel setzt sie für alle Flächen der ausgewählten Deko.
   - `mm_beleuchtet`: das helle Glas der Strecke.
   - kein Material: wie bei Hindernissen die nächste Originalwand.
3. Exportieren oder „Mod bauen“ wie sonst.

- Jede Fläche wird von beiden Seiten gezeichnet (das Spiel zeigt freie Flächen sonst nur von
  vorn); die Richtung der Flächen ist also egal.
- **Kanten höchstens 1024 Einheiten.** Große Flächen werden zwar gezeichnet, verdecken aber die
  Fahrer, wenn diese darüber fahren (das Spiel sortiert nach der mittleren Tiefe einer Fläche).
  Große Flächen in Blender unterteilen (Subdivide).
- Vielecke und verbogene Vierecke teilt der Export selbst in Dreiecke.
- Fehler (der Build bricht ab): zu lange Kante, UV außerhalb der Textur, Fläche außerhalb der
  Strecke, unbekannte Textur oder Farbe, Fläche ohne Ausdehnung, zu viele Flächen in einer
  Sektion (einige Tausend).
- Ohne Deko bleibt die Strecke bytegleich.

## Eigene Bilder (Teil 10)

Deko und sichtbare Hindernisse können eigene Bilder tragen: Holz, Schilder, Muster.

1. In Blender ein Material `mm_bild_<name>` anlegen (Name nur aus a-z, 0-9 und _, bis 32
   Zeichen) und darin einen Image-Texture-Knoten mit dem Bild (PNG, JPG, was Blender öffnet).
2. **Deko:** das Material auf Flächen der Deko legen. UV 0..1 ist das ganze Bild; ohne UVs liegt
   es einmal auf der Fläche. Kacheln (UV außerhalb 0..1) geht nicht: die Fläche unterteilen.
3. **Hindernisse:** im Panel „Wandstil“ `bild:<name>` wählen. Die Wände zeigen das Bild in Stücken
   von 1024 Einheiten Breite, in der Höhe einmal ganz (Wände über 1024 Einheiten in gleichen
   Teilen); der Deckel in 1024er-Stücken.
4. Exportieren: das Bild landet als PNG unter `textures/eigene/<name>.png`, der Eintrag in
   `track.json` unter `images` (mit der Größe nach dem Verkleinern). Nur Bilder, die Deko oder
   Hindernisse nutzen, werden geschrieben.

Was der Build daraus macht:

- **Größe:** höchstens 256 × 256 Bildpunkte. Größere Bilder werden verkleinert (die längere Seite
  wird 256, Seitenverhältnis bleibt), kleinere bleiben, wie sie sind.
- **Farben:** je nach Stufe (siehe „Farbstufen“) 15 oder 255 Farben plus durchsichtig je Bild.
  Durchsichtig ist, was Alpha unter 128 hat; alles andere wird auf die häufigsten Farbgruppen
  gebracht.
- **Platz:** Die Bilder kommen in VRAM-Stellen, die andere Originalstrecken nutzen und diese frei
  lässt. RATMAZE1 hat 172 freie Kacheln: 8 Bilder 256 × 256, 5 Bilder 256 × 128 und ein kleines
  (128 × 96) passen zusammen hinein. Ein Bild braucht je 128 Bildpunkte Breite und 32 Zeilen eine
  Kachel, die Paletten zusammen eine. SCALECTR hat 8 freie Kacheln in einer Spalte (ein Bild bis
  128 Breite), DOMESTIC keine.
- **Vorlage:** Die Strecke braucht ein deckendes texturiertes Originalpolygon (für Hindernisse ein
  Viereck); fast alle Strecken haben eins.

Fehler (der Build bricht ab), jeweils mit „Bild <name>: …“:

- Bild fehlt oder ist kein lesbares PNG → neu exportieren.
- „hat jetzt … , exportiert war …; neu exportieren“: das PNG wurde nach dem Export ausgetauscht.
- „Bild … gibt es nicht“: ein Stil `bild:<name>` ohne Eintrag in `images` (Material fehlt).
- „UV liegt außerhalb des Bildes“: die Fläche unterteilen statt kacheln.
- „Bilder: n Kacheln fehlen“: kleinere oder weniger Bilder nehmen.
- „keine deckende texturierte Vorlage“: anderen Stil wählen.

Ohne eigene Bilder bleibt die Strecke bytegleich. `pack` lässt zusätzliche VRAM-Kacheln nur an
den freien Stellen zu.

### Farbstufen (Teil 11)

Im Panel steht beim aktiven Objekt mit `mm_bild_`-Material das Feld **Farben**:

| Stufe | Platz (256 × 256) | gut für | in `track.json` |
|---|---|---|---|
| 16 Farben (Vorgabe) | 16 Kacheln | Schilder, Muster, Flächiges | – |
| 16 Farben gerastert | 16 Kacheln | Verläufe, weiche Übergänge | `"raster": true` |
| 16 Farben Blöcke | 16 Kacheln + 16 Paletten | Fotos auf wenig Platz | `"bloecke": true` |
| 16 Farben Blöcke gerastert | 16 Kacheln + 16 Paletten | dasselbe, noch weicher | `"bloecke": true, "raster": true` |
| 256 Farben | 32 Kacheln + Palettenstreifen | Fotos | `"farben": 256` |

- **Gerastert:** Zwischentöne werden beim Build als feines Punktmuster gemischt (Floyd-Steinberg).
  Verläufe haben dann keine Stufen; aus der Nähe sieht man die Punkte. Bei sehr bunten Bildern
  wirkt es körnig.
- **256 Farben:** ein Bildpunkt braucht ein Byte statt eines halben, also je 64 Bildpunkte Breite
  und 32 Zeilen eine Kachel. Die Paletten liegen in Streifen aus 8 freien Kacheln nebeneinander
  (32 Bilder je Streifen). Auf RATMAZE1 passen etwa 4 Bilder 256 × 256 mit 256 Farben, oder
  gemischt (zum Beispiel ein Foto 256 × 128 und drei Bilder 256 × 256 mit 16 Farben). SCALECTR
  hat keinen Streifen frei: dort nur 16 Farben.
- **Bauzeit:** ein 256 × 256-Bild mit 256 Farben braucht einige Sekunden.

Zusätzliche Meldungen:

- „Bild x (256 Farben, w × h) findet keinen Platz; auf 16 Farben stellen oder kleiner machen.“
- „Bilder: keine 8 freien Kacheln nebeneinander für die 256-Farben-Palette; Bilder auf 16 Farben
  stellen.“
- „farben muss 16 oder 256 sein.“ / „raster muss true oder false sein.“ (nur bei von Hand
  bearbeiteter `track.json`).

Ohne `farben` und `raster` baut eine Strecke aus Teil 10 bytegleich.

### Block-Paletten (Teil 12)

Mit **16 Farben Blöcke** wird das Bild in Blöcke von 64 × 64 Bildpunkten geteilt (am rechten und
unteren Rand kleiner); jeder Block bekommt seine eigene Palette mit 15 Farben. Ein Block braucht
nur die Farben seiner Gegend, darum sehen Fotos und bunte Verläufe fast wie 256 Farben aus, belegen
aber nur den Platz eines 16-Farben-Bildes plus eine Palette je Block (64 Paletten passen in eine
Kachel). Das geht auch dort, wo 256 Farben nicht gehen (SCALECTR); DOMESTIC hat weiterhin keinen
Platz für eigene Bilder.

- Benachbarte Blöcke wählen ihre Farben mit einem Rand von 8 Bildpunkten in den Nachbarn, damit an
  den Grenzen keine harten Stufen entstehen; gerastert verwischen die Grenzen zusätzlich.
- Eine Fläche hat auf der PS1 nur eine Palette. Der Build schneidet darum jede Fläche mit einem
  Blockbild (Deko, Wände, Deckel) an den Blockgrenzen in Stücke; in Blender ist nichts zu tun. Ein
  Wandstück mit einem ganzen 256 × 256-Bild wird zu 16 Flächen, Deko zählt doppelt (beide Seiten).
- Mehr Flächen brauchen mehr Speicher der Strecke. Reicht er mit 2 MB nicht, verlangt das Paket
  8 MB RAM; reicht auch das nicht, bricht `pack` ab. In beiden Fällen nennt es zusätzlich: „Bilder
  mit Blöcken brauchen viele Flächen; weniger Blockbilder, kleinere Bilder oder 16 Farben ohne
  Blöcke verwenden.“

Zusätzliche Meldungen (nur bei von Hand bearbeiteter `track.json`): „bloecke muss true oder false
sein.“ / „bloecke geht nur mit 16 Farben.“

Ohne `bloecke` baut eine Strecke aus Teil 10 oder 11 bytegleich.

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
- Fahrlinien mit Abzweigung (NURSERY, RATMAZE2): Punkte lassen sich nur verschieben, nicht
  hinzufügen oder löschen; die Automatik geht dort nicht.
- Größer als das Original wird eine Strecke im Editor nur durch Hindernisse (Teil 4);
  die Grenze prüft `pack`.

Noch nicht möglich, weil die Bedeutung nicht belegt ist:

- befahrbare neue Böden und Rampen (Deko aus Teil 9 ist nur sichtbar);
- Oberflächentypen (Grip, Geräusch).

Belege und offene Fragen: `NOTES.md`, Abschnitt „Strecken-Editor – Belege“.
