# Strecken-Editor Teil 7: Fahrlinie der Computergegner – Entwurf

Stand 2026-12-19, Weg B vom Nutzer gewählt („b“, nach „Beides“).

## Absicht

Die Computerfahrer prüfen keine Wände. Sie folgen der Ideallinie (Chunk 9) und fahren deshalb
durch eigene Hindernisse (Teil 4–6). Heute kann man die Linie nur verschieben. Die Punkte liegen
weit auseinander (RATMAZE1: rund 1400 Einheiten), ein Klotz von 400 Einheiten steht meist
zwischen zwei Punkten. Sauber herumführen lässt sich die Linie nur mit zusätzlichen Punkten.

Der Nutzer will beides:
1. Die Linie wird automatisch um die Hindernisse gelegt.
2. Er kann die Linie in Blender frei bearbeiten, mit Punkte hinzufügen und löschen.

## Ziele

- **Punkte hinzufügen und löschen.** `track.json` `racing_line` darf mehr oder weniger Punkte
  haben als das Original; der Build schreibt Chunk 9 mit der neuen Anzahl in beide MUNG-Einträge
  und rechnet `distance` neu (`derive.racing_distances`).
- **Zellraster umbeschriften** (Befund Spike, NOTES „Teil 7: Spike Fahrlinie“): Jede Sektion
  in Chunk 0 hat ein Zellraster, dessen Zellen die Nummer des Punkts tragen, auf den man dort
  zufährt; die KI rückt nur über diese Nummern weiter. Wird die Linie neu nummeriert, beschriftet
  der Build alle Raster beider MUNG-Einträge um: Eine Zelle mit Nummer B (Bit 0 von Byte 0
  frei, Byte 2 ≠ 0xFF) gehörte zum alten Abschnitt „letzter erhaltener Punkt vor B → erster
  erhaltener Punkt ab B“; sie bekommt den Endpunkt des nächstgelegenen neuen Teilstücks dieses
  Abschnitts (Abstand in der Rasterebene der Sektion), dann die neue Nummer. Unveränderte
  Nummerierung → Raster unverändert.
- **Automatik als eigener Schritt (Weg B).** Befehl `python3 -m tools.mmtrack line <ordner>`
  und in Blender der Knopf „Fahrlinie um Hindernisse legen“. Er schreibt Umweg-Punkte in die
  Linie im Ordner (bzw. in die Blender-Kurve). Danach sind es gewöhnliche Punkte: sichtbar,
  verschiebbar, löschbar.
- **Hinweis beim Bauen.** Schneidet die Linie nach dem Bauen noch ein Hindernis, meldet `pack`
  einen Hinweis mit Hindernis-Name und Punktnummern, baut aber trotzdem (der Nutzer kann das
  absichtlich wollen).
- **Blender:** Kurve `mm_racing_line` mit beliebig vielen Punkten. Export übernimmt die Punkte
  in Kurvenreihenfolge. Die Kurve ist geschlossen; der erste Punkt ist Punkt 0.
- Build deterministisch, Netplay wie bisher (die Linie ist Spiellogik, kommt aus dem Mod, der für
  alle Peers gleich ist).

## Nicht-Ziele

- Linien mit Abzweigung (NURSERY, RATMAZE2; Feld `b` ≠ -1) bleiben nicht bearbeitbar.
- Kein Ausweichen der Computerfahrer per Kollision; nur die Linie ändert sich.
- Keine Änderung an Chunk 11 (Rücksetzpunkte?, nicht belegt) und keine Startplätze.
- Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.

## Spike-Ergebnis (2026-12-20)

Mehr und weniger Punkte gehen, **wenn die Zellraster umbeschriftet werden** (ohne: KI hängt am
Start). Umweg 300 neben einem 400er-Klotz: KI fährt ganze Runden, nie im Klotz; Netplay 2 Peers
desync 0. Ohne Umweg bleiben die KI-Fahrer an sichtbaren Klötzen hängen (nicht „hindurch“).
Einzelheiten: NOTES.md.

## Vorab zu belegen (Spike, erster Schritt des Plans)

Ungeprüft ist, ob das Spiel eine Linie mit anderer Punktzahl annimmt. Der Spike prüft auf
RATMAZE1 mit dem Mod-Weg (kein RAM-Patch):
1. **Mehr Punkte:** Linie mit eingefügten Punkten, darunter ein Umweg von Hand um einen Klotz.
   Erwartet: Rennen startet, Computerfahrer folgen dem Umweg (Positionen), Runden werden gezählt,
   das Rennen endet normal.
2. **Weniger Punkte:** einige Punkte auf einer Geraden entfernt. Gleiche Erwartung.
3. **Netplay 2 Peers** mit der Linie aus 1: desync 0, core_desync 0.
4. Beobachten: Platzierungsanzeige plausibel (sie hängt vermutlich an `distance`).

Scheitert 1 oder 2 (Absturz, Fahrer stehen, Runden zählen falsch), stoppt die Arbeit und der
Nutzer bekommt einen Bericht. Punkt 0 und seine Lage bleiben im Spike unverändert.

## Regeln für die Linie im Ordner

- Mindestens 3 Punkte, höchstens 255 (Nachtrag nach Review: die Zellraster speichern die
  Punktnummer in einem Byte, 0xFF = kein Punkt; jeder Punkt kostet zudem 40 Bytes, 20 je MUNG-Eintrag).
- **Reihenfolge = Fahrtrichtung, Kennung je Punkt** (Entscheidung nach Builder-Check: auf 10
  Strecken ohne Abzweigung, z. B. CONSOLE, DOMESTIC, FLUME, ist `next` nicht `i+1`, Punkte wurden
  im Original ans Ende gehängt). `export` schreibt `racing_line` ab Punkt 0 entlang `next` und gibt
  jedem Punkt `"id"` = seine Original-Nummer. Neue Punkte haben kein `id`. `next` entfällt im
  neuen Format.
- Build: Ist die Folge der `id`s genau die Original-Folge und kein Punkt neu, werden die Punkte
  über `id` an ihre Original-Nummern zurückgeschrieben (unverändert durchgereicht = bytegleich).
  Sonst wird die Linie neu nummeriert: Punkte in Listenreihenfolge, `next` = `i+1`, der letzte
  zeigt auf 0.
- Altes Format (Ordner aus Teil 1–6, Punkte mit `next`, ohne `id`): gilt weiter, Listenindex =
  Original-Nummer, gleiche Punktzahl verlangt wie bisher. Für Hinzufügen/Löschen erst neu
  exportieren bzw. in Blender neu importieren (Meldung sagt das).
- Punkt 0 (`id` 0) ist der Start der Distanzzählung und steht in der Liste vorn. Er darf
  verschoben, aber nicht gelöscht werden; fehlt `id` 0 oder steht er nicht vorn → Meldung.
- Felder `a`, `b`, `w1`, `w2`: Punkte mit `id` behalten ihre Originalwerte, neue Punkte
  übernehmen sie vom vorherigen Punkt (in Fahrtrichtung). `id`s dürfen nicht doppelt vorkommen.
- **Blender:** Import baut die Kurve in Fahrtrichtung und merkt sich die Original-Lagen samt
  `id` am Objekt. Export ordnet die `id` über die Lage zu: Ein Kurvenpunkt, der (gerundet)
  genau auf einer gemerkten Lage liegt, bekommt deren `id`; alle anderen gelten als neu. Folge
  (bewusst, Entscheidung): Ein verschobener Punkt gilt als neu und erbt `a`/`w2` vom Vorgänger.
  Punkt 0 wird über seine `id` erkannt, auch wenn er verschoben wurde: der erste Kurvenpunkt
  ist immer Punkt 0 und bekommt `id` 0 (Blender-Kurven haben einen festen Anfang).
- Meldungen auf Deutsch wie bisher; die Meldung „Punkte hinzufügen oder entfernen geht noch
  nicht“ entfällt.

## Automatik („Fahrlinie um Hindernisse legen“)

Eingabe: Linie und `blocks` aus `track.json`, Böden der Strecke. Für jedes Hindernis (sichtbar
und unsichtbar) und jedes Linienstück, das den Hindernis-Umriss schneidet:

1. Umriss: konvexe Hülle des Hindernisses, nach außen um den **Abstand** vergrößert
   (Vorschlag 300 Einheiten; im Spike prüfen, wie weit die Fahrer von der Linie abweichen).
2. Eintritts- und Austrittspunkt des Linienstücks an diesem vergrößerten Umriss.
3. Zwei Umwege entlang des vergrößerten Umrisses (links und rechts herum). Gewählt wird der
   kürzere, der gültig ist. Gültig heißt (Entscheidung nach Builder-Check): jeder neue Punkt
   **und jedes neue Linienstück** liegt ganz auf den Bodenflächen der Sektion des Hindernisses
   (`blocks.floors_xy`, Typ 3) und schneidet weder ein anderes vergrößertes Hindernis noch eine
   Originalwand. Als Originalwand zählen die Quader-Objekte der Strecke
   (`objects.BOX_TYPES`, wie in `blocks.py`), nicht vergrößert. Der Test „Klotz an der Wand“
   nutzt so einen Quader bzw. den Bodenrand.
4. Die Umweg-Punkte (Ecken des vergrößerten Umrisses auf dem gewählten Weg) werden zwischen die
   beiden Linienpunkte eingefügt; z = Bodenhöhe des Hindernisses. Ganze Zahlen.
5. Liegt ein vorhandener Linienpunkt selbst im vergrößerten Umriss, wird er entfernt (außer
   Punkt 0: dann Meldung).
6. Wiederholen, bis kein Stück mehr ein Hindernis schneidet (höchstens so oft wie es Hindernisse
   gibt, dann Meldung).

Gibt es für ein Hindernis keinen gültigen Umweg: Meldung „Hindernis <Name> blockiert die
Fahrlinie, kein Platz zum Ausweichen“, die Linie im Ordner bleibt unverändert (alles oder
nichts). Zweimal ausführen ändert nichts mehr (idempotent). Gleiche Eingabe, gleiche Ausgabe.

## Ansätze (betrachtet)

- **A – Umweg unsichtbar beim Bauen** (`pack` fügt Punkte ein): nie veraltet, aber nicht
  sichtbar und nicht nachbesserbar, kollidiert mit dem Selbst-Zeichnen.
- **B – Knopf schreibt in die Linie (gewählt):** Automatik und Selbst-Zeichnen arbeiten an
  derselben Linie, nichts passiert verdeckt, Build bleibt vorhersagbar. Kosten: Der Nutzer muss
  den Knopf nach dem Verschieben eines Klotzes erneut drücken; der Hinweis beim Bauen fängt das ab.
- **C – Beim Bauen mit Vorschau in Blender:** löst das Sehen, nicht das Nachbessern; doppelte Arbeit.

## Belege für „fertig“

- Unit-Tests für: Punktzahl ändern (Chunk 9 neu, beide Einträge, Distanzen), Regeln und
  Meldungen, Automatik (gerades Stück durch einen Klotz, Klotz an der Wand → andere Seite,
  kein Platz → Meldung, idempotent, deterministisch, L-förmiger Klotz), Hinweis in `pack`.
- Blender: Export mit hinzugefügten und gelöschten Kurvenpunkten, Knopf im Smoke-Test.
- Im Spiel auf RATMAZE1 mit dem Klotz des Nutzers: Computerfahrer fahren um den Klotz
  (Positionen außerhalb des Umrisses), Rennen endet normal; Netplay 2 Peers desync 0.
- Sweep über alle Strecken ohne Abzweigung: Linie unverändert durchreichen ergibt eine
  bytegleiche `.GT` (keine ungewollte Änderung).

## Dem Umsetzer überlassen

- Name und Ort der Hilfsfunktionen (z. B. `tools/mmtrack/line.py`).
- Genaue Abstandszahl nach Spike-Befund (Vorschlag 300).
- Darstellung des Hinweises in Blender (Meldung nach Export reicht).
