# Strecken-Editor Teil 8: Startplatz – Entwurf

Stand 2026-12-20, Weg A vom Nutzer gewählt („okay mach erst A“).

## Absicht

Mit eigenen Hindernissen und umgelegter Fahrlinie (Teil 4–7) soll man auch festlegen können, wo
das Rennen startet und in welche Richtung die Fahrer losfahren. Die ganze Startaufstellung wird
als Einheit verschoben und gedreht. Einzelne Startplätze lassen sich nicht setzen; das wäre Weg B
und kommt höchstens später.

## Befund (Spike 2026-12-20, NOTES.md „Startplätze“)

- **Chunk 11 Knoten 0** (20 Bytes: s16 x, y, z, s16 dx, dy, dz als Einheitsvektor mit Länge
  4096, dann u32 und weitere Felder) ist der Anker der Startaufstellung. Verschiebt man ihn,
  verschieben sich alle Plätze gleich. Dreht man die Richtung, dreht sich die Aufstellung um ihn,
  und die Fahrer fahren in die neue Richtung los.
- Die Versätze der Plätze liegen im Programm. RATMAZE1 bei Richtung +x, Spieler zuerst:
  (14, -249), (-145, -70), (-16, -67), (9, 68). Der 5. Fahrer und der Vs-Modus mit 8 Fahrern
  sind nicht vermessen.
- Alle 41 Strecken haben Chunk 11, mit ihm identisch in beiden MUNG-Einträgen. Bei WEBWARS ist
  dz ≠ 0 (geneigter Start).
- Die übrigen Knoten von Chunk 11 liegen entlang der Strecke. Vermutlich sind es Rücksetzpunkte;
  das ist nicht belegt. Teil 8 ändert nur Knoten 0.

## Ziele

- **`track.json`** bekommt `"start": {"x", "y", "z", "angle"}`.
  - `angle` ist in Grad, 0 = +x, gegen den Uhrzeigersinn in Spielkoordinaten, als Zahl mit
    Nachkommastellen.
  - `export` schreibt Knoten 0 von Chunk 11 hinein, `angle` auf 0,1° gerundet.
- **Build:**
  - Fehlt `start` oder ist es unverändert (Lage gleich, Winkel bis auf ±0,05° gleich), bleibt
    Chunk 11 bytegleich.
  - Sonst schreibt der Build Knoten 0 in beide MUNG-Einträge: x, y, z und
    dx = round(h·cos), dy = round(h·sin) mit h = √(4096² − dz²). dz bleibt das Original.
  - Alle übrigen Felder und Knoten bleiben unverändert.
- **Prüfungen beim Bauen:**
  - **Fehler:** Einer der vier vermessenen Startplätze (Anker + gedrehter Versatz) liegt in einem
    eigenen Hindernis (`blocks`) oder in einer Wand-Box der Strecke. Die Meldung nennt den Platz
    und das Hindernis.
  - **Hinweis:** Ein Platz liegt über keiner waagrechten Bodenfläche innerhalb von 500 Einheiten
    Höhe (`blocks.floors_xy`). Das ist nur ein Hinweis, weil Schrägen und Rampen dort nicht
    erfasst sind.
  - **Hinweis:** Der Start liegt mehr als 2048 Einheiten von Punkt 0 der Fahrlinie entfernt, oder
    die Startrichtung weicht mehr als 90° von der Richtung zu Punkt 1 ab. Die Rundenzählung und
    die Computerfahrer richten sich nach der Fahrlinie.
  - Hinweise kommen wie in Teil 7 nach `build`/`pack`; der Build läuft trotzdem.
- **Blender:**
  - Ein Pfeil-Empty `mm_start` steht am Anker; seine Drehung um die Hochachse ist die
    Startrichtung. Verschieben und Drehen ändern den Start.
  - Vier kleine Kind-Empties zeigen die vermessenen Plätze. Sie dienen nur der Ansicht und werden
    nicht exportiert.
  - Der Export schreibt `start`. Blender-y ist gespiegelt, deshalb ist der Winkel in Blender der
    negierte Spielwinkel.
  - Die Fehler der Prüfung zeigt Blender beim Export wie die übrigen Build-Fehler.
- **Netplay:** wie bisher. Der Start steckt im Mod-Paket, das für alle Peers gleich ist.

## Nicht-Ziele

- Keine einzelnen Startplätze und keine Änderung der Versätze im Programm (Weg B).
- Keine Änderung an den übrigen Chunk-11-Knoten.
- Keine automatische Höhenanpassung: z kommt aus `track.json` bzw. aus dem Blender-Pfeil.
- Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.

## Ansätze

- **A (gewählt): ein Startanker.** Knoten 0 von Chunk 11 wird verschoben und gedreht; das ist
  belegt und klein.
- **B: einzelne Plätze.** Die Versätze im Programm per Mod ändern, je Spielerzahl. Das ist groß
  und unbelegt; es berührt Spiellogik im Programm statt in den Streckendaten.
- Verworfen: den Start an Punkt 0 der Fahrlinie zu koppeln. Der Spike zeigt keine Wirkung von
  Chunk 9 auf die Aufstellung.

## Abschlussprüfung im Spiel

RATMAZE1 mit verschobenem und gedrehtem Start wird über den echten Weg gebaut: Export → `start`
ändern → `pack` → Mod. Dann misst `t8start.sh` die vier Plätze und `t8gas.py` die Fahrtrichtung.

Erwartet:
- Plätze = Anker + gedrehte Versätze, Abweichung höchstens ±2.
- Losfahren in die neue Richtung.
- Eine Runde wird gezählt.

Danach den Mod entfernen und die `state.toml` des Nutzers wiederherstellen.

## Dem Umsetzer überlassen

- Wo die Versatz-Tabelle steht (eigenes Modul `start.py` mit `OFFSETS`, `anchor`,
  `slots(anchor)` und `check(...)` passt zu `line.py`).
- Rundung der Plätze; die Fehlermeldungen in der Art von Teil 7.
- Die Form des Pfeils in Blender (Empty-Typ `SINGLE_ARROW`, liegend in +x).

## Offen (NOTES.md)

- Wo der 5. Fahrer steht und wie die Aufstellung im Vs-Modus mit 8 Fahrern aussieht. Die Prüfung
  kennt nur die vier vermessenen Plätze.
- Ob Chunk 11 die Rücksetzpunkte sind, und ob ein verschobener Knoten 0 das Zurücksetzen im
  ersten Streckenabschnitt verändert.
