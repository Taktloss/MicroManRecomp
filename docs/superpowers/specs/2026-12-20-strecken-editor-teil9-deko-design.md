# Strecken-Editor Teil 9: frei modellierte Deko (Variante B) – Entwurf

Stand 2026-12-20, vom Nutzer so angenommen („okay mach das so“).

## Absicht

Bisher gibt es Sichtbares nur als automatische Hülle eines Hindernisses: senkrechte Wände und
ein Deckel aus dem Grundriss (Teil 5/6). Der Nutzer will in Blender beliebige Formen modellieren
und sie auf der Strecke sehen, etwa Schilder, Bögen, schräge Platten oder schwebende Teile.

## Ziele

- In Blender macht der Knopf **„Als Deko markieren“** ein beliebiges Mesh zur Deko
  (`mm_decor = 1`). Erlaubt sind Dreiecke, Vierecke und Vielecke, jede Lage, auch schräg und
  schwebend.
- **Aussehen je Fläche** über das Material der Fläche:
  - `mm_tex_<name>` ist eine Streckentextur, wie beim Import.
  - `mm_farbe_<rrggbb>` ist eine einfarbige Fläche (Teil 6).
  - Für `beleuchtet` (Glas wie die Originalwände) gibt es ein Material `mm_beleuchtet`.
  - Ohne Material gilt dieselbe Automatik wie bei Hindernissen: die nächste Originalwand, sonst
    grau, sonst `beleuchtet`.
  - Die Blender-Vorschau zeigt das Aussehen.
- **Texturen (Entscheidung nach Builder-Check):** Jede Streckentextur ist erlaubt, nicht nur
  Wandtexturen, also alles, was der Import als `mm_tex_<name>` zeigt. Vorlage ist ein
  Originalpolygon mit dieser Textur (Palette und Texturseite), vorzugsweise ein Viereck
  (Art 12/28), sonst ein Dreieck (Art 8/24). Dreiecke bleiben dann Dreiecke.
- **Texturkoordinaten (Entscheidung nach Builder-Check):** Es gilt derselbe Rahmen wie beim
  Import: UV 0..1 ist das Texturrechteck `textures[name].rect` (`convert._uv_from`). Damit
  zeigt die Blender-Vorschau genau den Ausschnitt, der im Spiel ankommt.
  - Ohne UV-Map liegt das ganze Rechteck einmal auf der Fläche.
  - UVs außerhalb von 0..1 sind ein Fehler (die PS1 kann hier nicht kacheln). Die Meldung
    nennt die Fläche und rät, sie in Blender zu unterteilen.
- **Beide Seiten sichtbar (Entscheidung nach Builder-Check):** Deko soll wie in Blender von
  beiden Seiten zu sehen sein. Der Spike prüft, ob das Spiel bei freien Flächen Rückseiten
  weglässt. Teil 5 sah beide Seiten, Teil 6 sah im Uhrzeigersinn gewundene Deckel verschwinden.
  Wenn ja, schreibt der Build jede Fläche zweimal, einmal in jeder Windung; das verdoppelt
  Daten und Last der Deko.
- **Schattierung schräger Farbflächen (Entscheidung nach Builder-Check):** Teil 6 schattiert
  nur senkrechte Flächen nach Richtung; alles mit Neigung ist voll hell. Neu wird zwischen
  Deckel (256) und senkrechter Wand (140–230 nach Richtung) nach der Neigung gemischt, in
  ganzen Zahlen. Unterseiten werden wie senkrechte Flächen behandelt. Bestehende Hindernisse
  ändern sich dadurch nicht: ihre Wände sind senkrecht, ihre Deckel waagrecht.
- **Deko ist nur sichtbar; man fährt hindurch.** Soll sie blocken, legt der Nutzer ein Hindernis
  aus Teil 4 bis 6 darunter, etwa unsichtbar mit `visible: false`.
- **`track.json`:** Es gibt einen neuen Schlüssel `decor`, eine Liste von Objekten
  `{"name", "faces": [{"v": [[x,y,z], …3 oder 4], "style": …, "uv": [[u,v], …] optional}]}`.
  - Vielecke zerlegt Blender beim Export in Dreiecke.
  - Nicht ebene Vierecke teilt der Export in zwei Dreiecke.
  - Fehlt `decor` oder ist die Liste leer, bleibt die Strecke bytegleich.
- **Build:**
  - Jede Fläche wird ein Polygon nach der Vorlage ihres Stils: Art 12/28 für Texturen, Art 20
    für Farbe, Art 4 für `beleuchtet`. Dreiecke werden Vierecke mit wiederholter Ecke, wie die
    Deckel aus Teil 5.
  - Die Normale wird aus der Fläche berechnet. Farbflächen werden nach Richtung schattiert wie
    in Teil 6.
  - Jede Fläche hängt in der Rasterzelle ihres Mittelpunkts (`insert.add_to_cell`), in beiden
    MUNG-Einträgen und in der Sektion, die diesen Punkt enthält.
- **Prüfungen beim Bauen (Fehler):**
  - Eine Kante ist länger als die im Spike belegte Grenze. Die Meldung rät, die Fläche in
    Blender zu unterteilen.
  - Eine Fläche liegt in keiner Sektion mit Raster.
  - Ein Stil ist unbekannt.
  - Die Formatgrenze der Baumindizes aus Teil 5 wird überschritten.
  - Die Strecke wird zu groß; das prüft wie bisher `pack`.
- Build deterministisch. Netplay wie bisher: Die Deko steckt im Mod-Paket und ist für alle
  Peers gleich.

## Nicht-Ziele

- Keine Kollision aus Deko-Meshes; befahrbare Rampen und Brücken kämen als eigener Teil.
- Keine neuen Texturbilder und keine neuen Paletten (wie Teil 5).
- Keine Animation, keine Durchsichtigkeit außer der des Stils.
- Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.

## Anti-Ziele

- Flackern, Löcher oder am Zellrand verschwindende Deko, die man im Original nicht sieht.
- Fehlende Originalpolygone oder Abstürze durch volle Zeichenpuffer.
- Originalstrecken ändern sich ohne `decor`.

## Ansätze

- **Gewählt:** freie Meshes nur als Bild, Kollision getrennt über die vorhandenen Hindernisse.
  Das ist klein, und die Einhäng-Technik ist aus Teil 5 belegt.
- **Verworfen:** Kollision aus dem Mesh ableiten. Schrägen und Rampen passen nicht in die
  Wand-Kästen und die waagrechten Bodenebenen des Spiels. Das bräuchte eigene Forschung zu den
  Originalrampen und kommt höchstens als eigener Teil.
- **Verworfen:** Deko als Teil von `blocks`. Freie Flächen haben keinen Grundriss und keine
  Höhe; die Daten würden vermischt.

## Spike (erster Schritt des Plans, RATMAZE1, Mod-Weg, von Hand gebaute Flächen)

1. **Schräge und schwebende Flächen:** Werden sie richtig gezeichnet und richtig beleuchtet?
   Stimmen Tiefe und Verdeckung mit Figuren davor und dahinter?
2. **Große Fläche:** Ab welcher Kantenlänge in Welteinheiten verschwindet eine Fläche oder wird
   verzerrt? Teil 5 hat 1024 benutzt und belegt, 3000 hoch bei Wänden. Ergebnis ist die Grenze
   für die Prüfung.
3. **Zellrand:** Eine Form über mehrere Zellen, deren Flächen in verschiedenen Zellen hängen.
   Verschwindet etwas, wenn die Zelle des Mittelpunkts aus dem Bild geht?
4. **UV:** Eine texturierte Fläche mit Teil-UV, etwa die halbe Textur des Krümelbodens von
   RATMAZE1 (eine Bodentextur, Vorlage kein Wandpolygon). Kommt der richtige Ausschnitt an?
5. **Rückseiten:** Eine schräge und eine schwebende Fläche, je in beiden Windungen. Welche
   Seiten zeichnet das Spiel?
6. **Last:** etwa 2000 Deko-Flächen. Bildzeit wie Teil 5 (p50), kein Absturz.

Scheitert 1 oder 3, bekommt der Nutzer einen Bericht und einen Vorschlag, bevor gebaut wird.

## Dem Umsetzer überlassen

- Modul `tools/mmtrack/decor.py` mit `apply(payload, decor, errors)` nach dem Muster von
  `blocks.apply`. Es nutzt die Vorlagen aus `visual` (`wall_styles`, `color_template`,
  `nearest_wall_style`).
- Wie die Sektion eines Punkts gefunden wird (Sektionsgrenzen aus `spatial`).
- Blender: Export der markierten Meshes in Weltkoordinaten (`from_blender`). Import zeigt
  `decor` wieder als Meshes mit Materialien und UVs.
- Reihenfolge im Build: nach `blocks`. Deko verschiebt Polygonindizes genau wie Hindernisse.

## Offen (NOTES.md)

- Die Grenze der Kantenlänge, Verhalten am Zellrand und die Last kommen aus dem Spike.
