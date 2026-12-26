# Strecken-Editor Teil 16: Hindernisse, Start und Stockwerke auf Brücken – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hindernisse und Startplatz auf eigenen Böden, zwei eigene Böden übereinander, keine unsichtbaren Wände auf Brücken durch Dinge darunter.

**Architecture:** Ein neues Modul `stand.py` weiß für jedes Hindernis, auf welchem Boden es steht und in welchen Höhen das Spiel es prüft; `blocks`, `line`, `start` und `respawn` fragen nur noch dort. Hindernisse mit `boden` baut `trackdir` nach den Böden. Die Obergrenze ist ein letzter Schritt, der nur einen Wert (`zmin`) in fertigen Quadern ändert, ohne Größen oder Adressen zu verschieben.

**Tech Stack:** Python 3 Standardbibliothek, unittest, Blender-Add-on (bpy), Spieltests über den Debug-Server.

**Spec:** `docs/superpowers/specs/2026-12-25-strecken-editor-teil16-hindernisse-auf-bruecken-design.md`

## Global Constraints

- Was auf `master` (2d4efc8) baut, baut weiter und bytegleich. Ausnahmen nur: (1) eigene Hindernisse, über denen eine eigene Fläche oder Originalstraße liegt, (2) eigene Flächen über Originalwänden, deren Wirkung sie erreicht. Neue Befunde an heute baubaren Projekten sind Hinweise, keine Fehler.
- `python3 -m tools.mmtrack check "$CUE"` bleibt `GT ok 41/41`, `tiles ok 184`.
- Kleineres z ist höher. Das Spiel prüft eine Wand für Füße von `zmin − 1960` bis `zmax + 245`, beide einschließlich.
- Werte: Obergrenze 100 unter der Fläche; Platz zwischen zwei Böden mindestens 246; höchstens 2 eigene Böden übereinander; Start höchstens 110 hinter Punkt 0; Blender-Fangweite 100; Umweg-Abstand 300.
- `boden` ist der `name` eines Eintrags aus `befahrbar`; ohne `boden` gilt alles wie heute.
- Deterministisch: gleiche Eingabe → gleiche Bytes (Netplay); im Bau nur ganze Zahlen/`Fraction`, keine Abhängigkeit von dict-/set-Reihenfolge.
- Nur Standardbibliothek in `tools/mmtrack`. Meldungen deutsch, Wortlaut aus der Tabelle „Meldungen“ des Spec. Kommentare und Docstrings englisch wie im Bestand.
- Nie generierten Code ändern; nichts in `psxrecomp/`/`recomp-ui/`; keine Spieldaten committen; vor jedem Commit `.gitignore` und `git status` prüfen (`.claude/` nie committen). Kein Push, kein Merge ohne den Nutzer.
- Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Tests zuerst schreiben und scheitern sehen. Testbefehle: `python3 -m unittest discover -s tools/mmtrack/tests`, `python3 -m unittest discover -s tools/blender/tests`, `timeout 300 blender -b --factory-startup --python tools/blender/tests/blender_smoke.py` (→ `SMOKE OK`). `CUE="$HOME/dumps/Micro Maniacs(Europe)(En,Fr,De,Es,It)/Micro Maniacs (Europe) (En,Fr,De,Es,It).cue"`. In Worktrees ist `psxrecomp/` leer: `PYTHONPATH=/home/taktloss/Projects/MicroManRecomp/psxrecomp/tools`, Blender zusätzlich `--python-use-system-env`.

## Ablauf und Parallelität

- Zweig `strecken-editor-teil16-bruecken-hindernisse`; erster Commit: Spec, Plan und die offene Änderung an `NOTES.md`.
- **Welle A (parallel, Task 2 und 3 in eigenen Worktrees):** Task 1 (Spiel), Task 2 (Hindernis auf dem Boden), Task 3 (zwei Böden).
- **Tor nach Task 1:** Trägt die gebaute Obergrenze bei Hindernissen nicht, anhalten und den Nutzer nach Ansatz 2 (Deckel) fragen. Trägt sie nur bei Originalwänden nicht, entfällt dieser Teil von Task 4 und wird ein Hinweis.
- **Welle B:** Task 4 (Obergrenze), dazu parallel Task 6 (Blender). Danach Task 5 (Linie, Start, Rücksetzen).
- **Welle C:** Task 7 (Disc), Task 8 (Spiel), Task 9 (Doku), dann Gesamtprüfung.
- Nur ein Agent startet das Spiel (offscreen; `build-release/mods/state.toml` sichern und zurückspielen; nur eigene Prozesse beenden).

## Review Focus

1. Lange Originalwand, die nur zum Teil unter der Brücke liegt: Neben der Brücke hält sie Figuren weiter auf, auch springende (Task 4, 8).
2. Projekt aus Teil 14/15 mit einem Hindernis auf dem Originalboden neben oder unter der Brücke, in Blender neu exportiert: Es bekommt kein `boden` (Task 6).
3. Brücke braucht einen eigenen Abschnitt und trägt ein Hindernis: Der zweite Baulauf setzt es in diesen Abschnitt, in beiden Einträgen der `.GT` (Task 2).
4. Hindernis auf der **unteren** von zwei Ebenen: Es sperrt unten, die obere bleibt frei (Task 4).
5. Umgelegte Linie auf einer Brücke, deren Rampen eigene Objekte sind: Der Umweg läuft nicht durch die Luft und scheitert nicht an der Objektgrenze (Task 5).

---

### Task 1: Obergrenze und Rundenfehler im Spiel klären

**Files:** nur git-ignoriert: Skripte in `.superpowers/research/teil16/`, Ergebnis in `.superpowers/research/teil16-tor.md`

Der Vorversuch (`teil16-versuche.md`, Szenen `a1`, `ow`) setzte die Grenze nur im RAM. Baumeister `bau16.py`, Fahrhilfen `h16.py`.

- [ ] **Step 1: Leser von `zmin` suchen.** Alle Zugriffe des Spiels auf den Kopf der Quader (s16 bei `+0x04` im Objekt, Typ 1 **und** Typ 7) im generierten Code. Bekannt: 0x80088ED8 und 0x8008A270. Je Fundstelle notieren, was ein `zmin` größer als `zmax` dort bewirkt.
- [ ] **Step 2: Hindernis gebaut.** `a1` mit Obergrenze in der `.GT`. Je 5 Fahrten: oben frei, unten hält, unten Sprung dagegen. Erwartet 5/5, 5/5, 5/5 davor.
- [ ] **Step 3: Originalwand gebaut.** `ow` (1000 hoch) mit Grenze auf **allen** Wänden unter der Brücke. 5 oben, 5 unten, 5 neben der Brücke gegen dieselbe Wand, 5 Sprünge dagegen. Dazu ein Rennen mit 4 Rivalen über 90 s und Bilder der Kamera an der Wand mit und ohne Grenze.
- [ ] **Step 4: Fremder Abschnitt.** Hindernis auf einer Platte, deren zwei Hälften in verschiedenen Abschnitten liegen; das Hindernis steht über der Grenze und trägt die kleinere Nummer. Je 5 Fahrten von beiden Seiten.
- [ ] **Step 5: Rundenfehler mit dem echten Werkzeug.** `python3 -m tools.mmtrack build` auf RATMAZE1 mit `start` 110, 200, 300 und 422 hinter Punkt 0, ein Rennen je Wert. Festhalten, ab wann Rivalen sofort eine Runde bekommen. Bleibt 110 sauber und tritt der Fehler bei 422 auf, gilt der Spec; sonst melden.
- [ ] **Step 6:** Aufräumen, Zahlen und Urteil („trägt bei Hindernissen / bei Originalwänden: ja/nein“) in `teil16-tor.md`.

### Task 2: Hindernis auf einem eigenen Boden

**Files:**
- Create: `tools/mmtrack/stand.py`, `tools/mmtrack/tests/test_stand.py`
- Modify: `tools/mmtrack/blocks.py`, `tools/mmtrack/visual.py`, `tools/mmtrack/trackdir.py`
- Test: `test_blocks.py`, `test_visual.py`, `test_trackdir.py`

**Interfaces:**
- Consumes: `drive.faces`, `drive.Floor` (`where`, `ring`, `section`), `sections._all`, `sections._plane`.
- Produces:
  - `stand.On(NamedTuple)`: `name: str`, `faces: list[int]` (Nummern aus `drive.faces`, die der Umriss berührt), `plane: (a, b, c)`, `low: int`, `high: int` (z des tiefsten und höchsten Bodenpunkts unter dem Umriss, `low >= high`).
  - `stand.on_floor(block: dict, drive_entries: list) -> (On | None, str | None)`: Boden des Hindernisses oder die Meldung ohne Präfix.
  - `On.at(x, y) -> int`: Bodenhöhe, abgerundet wie in `drive.clearance`.
  - `blocks.apply(payload, blocks, errors, images=None, floors=None, source=None)`: ohne `floors` wie heute, überspringt aber Hindernisse mit `boden`; mit `floors` (Liste `drive.Floor`) baut es **nur** diese. `source`: `gt.Geometry` vor allen Hindernissen, für die Wandstile. Nummern in Meldungen zählen immer alle Hindernisse.
  - `visual.faces(ring, floor_z, height, tmpl, rgb=None, under=None)`: `under(x, y)` gibt die Unterkante je Ecke; `None` = heutige Bytes.

Regeln: Der Umriss liegt ganz auf den Flächen des Eintrags; alle berührten Flächen liegen in einer Ebene, Abweichung höchstens 1 (wie `drive._pieces`). Oberkante = `high − height`, Quader von dort bis `low`, Trägerpolygone waagrecht bei `low` (so gebaut im Vorversuch). Abschnitt = kleinste Nummer unter den berührten Flächen. Höhenprüfung `MAX_VISIBLE_HEIGHT` gilt für `low − (high − height)`.

- [ ] **Step 1: Tests für `stand.on_floor`.** `test_flat` (On mit `low == high`), `test_ramp` (Rampe 0→−600 auf 1200, Umriss 300 lang: `low − high == 150`), `test_two_faces_one_plane` (zwei Nummern), je ein Test für die Meldungen: unbekannter Name, doppelter Name, nicht ganz drauf (auch: überspannt eine Lücke zwischen zwei Flächen), Knick.
- [ ] **Step 2:** Laufen lassen. Erwartet: FAIL, `stand` fehlt.
- [ ] **Step 3:** `stand.py` schreiben.
- [ ] **Step 4: Tests für `blocks.apply`.** `test_boden_skipped_without_floors` (Payload unverändert, keine Meldung); `test_on_slab` (ein Quader mehr in der Sektion der Fläche, bbox z = `(high − height, low)`); `test_smallest_section`; `test_boden_and_section`; `test_numbers_count_all` (Hindernis 1 ohne, 2 mit falschem `boden` → „Hindernis 2: …“); `test_without_boden_same_bytes` (Vergleich mit einem Aufruf ohne neue Parameter).
- [ ] **Step 5: Test `visual.faces` mit `under`.** Unterkanten der Seiten folgen `under`, Oberkante waagrecht, keine Fläche mit umgekehrter Drehung, UV-Höhe passt zur Wandhöhe; ohne `under` bytegleich.
- [ ] **Step 6:** `blocks.py` und `visual.py` anpassen, Tests grün.
- [ ] **Step 7: Tests für `trackdir.build`.** Hindernis auf einer Brücke mit geerbtem Abschnitt; auf einer Kreuzung (Strecke aus `test_trackdir`, die einen eigenen Abschnitt braucht): der Quader liegt in der neuen Sektion, in beiden Einträgen; Brücke verlangt zweiten Lauf (`lost`): kein doppeltes Hindernis, keine falsche Meldung.
- [ ] **Step 8:** In `trackdir._build` nach `drive.apply` und vor `decor.apply` den zweiten `blocks.apply`-Aufruf einsetzen, nur ohne `errors` und ohne `lost`. `boden` ohne `befahrbar` gibt die Meldung „Den Boden … gibt es nicht“.
- [ ] **Step 9:** Alle Tests, dann Commit `mmtrack: obstacles on own drivable floors`.

### Task 3: Zwei eigene Böden übereinander

**Files:**
- Modify: `tools/mmtrack/drive.py` (`_check_overlaps`, Aufruf in `apply`)
- Test: `tools/mmtrack/tests/test_drive.py`, `test_trackdir.py`

**Interfaces:**
- Produces: `_check_overlaps(floors: list[Floor], thickness: list[int], errors: list) -> None`, aufgerufen nur, wenn der Plan fehlerfrei und vollständig ist (`floors` und `thickness` in der Reihenfolge des Plans).

Regel je Paar mit gemeinsamer Fläche: Welche oben liegt, entscheidet die Höhe über dem gemeinsamen Stück; schneiden sich die Ebenen dort, gilt der Platz als 0. Obere nicht `slab` → „steht massiv auf“. Platz = `_bottom(obere)` bis höchster Punkt der unteren im gemeinsamen Stück; unter 246 → „sind nur <m> Einheiten Platz“, negative Werte als 0. Drei Flächen mit gemeinsamem Stück → „mehr als zwei“. Eine Meldung je Paar von Einträgen, die mit dem kleinsten Platz. Gemeinsame Kanten zählen wie bisher nicht.

- [ ] **Step 1: Tests.** `test_room_246_is_fine` und `test_room_245_is_an_error` (Text enthält „245“); `test_block_over_floor`; `test_slab_over_plateau`; `test_planes_cross`; `test_three_levels`; `test_ramp_starts_at_the_edge` (gemeinsame Kante, kein Fehler); `test_same_entry` (zwei Ebenen in einem Objekt). Bestehende Tests, die „zwei eigene Böden übereinander gehen nicht“ erwarten, auf die neuen Texte umstellen.
- [ ] **Step 2:** Laufen lassen. Erwartet: FAIL mit dem alten Text.
- [ ] **Step 3:** Umsetzen. Der gemeinsame Teil kommt aus `sections._all`, exakt mit `Fraction`.
- [ ] **Step 4: Test über den ganzen Bau** (`test_trackdir`): Brücke über Brücke baut; beide Ebenen haben ihre Körper; `bridge.verdict` lässt auf keiner ausscheiden; die Reihenfolge der Einträge in `track.json` ändert nichts am Ergebnis der Prüfung.
- [ ] **Step 5:** Alle Tests, Commit `drive: two own floors above each other`.

### Task 4: Obergrenze

**Files:**
- Create: `tools/mmtrack/limit.py`, `tools/mmtrack/tests/test_limit.py`
- Modify: `tools/mmtrack/trackdir.py`, `tools/mmtrack/stand.py`
- Test: `test_trackdir.py`

**Interfaces:**
- Consumes: `stand.On`, `drive.faces`, `ground.Ground(payload).over(lo, hi)`, Urteil aus Task 1.
- Produces:
  - `limit.REACH = 1960`, `limit.BELOW = 245`, `limit.GAP = 100`
  - `limit.over(ring, top, base, surfaces) -> (int | None, int | None)`: (höchste Fußhöhe z, bis zu der die Wand noch wirkt; Index der Fläche, durch die sie ragt). `surfaces`: Liste von Ringen `(x, y, z)`.
  - `limit.apply(payload, blocks, drive_entries, count) -> (payload, hints)`: `count` = Objekte je Sektion vor den eigenen Hindernissen, damit Original und Eigenes unterscheidbar sind.
  - `stand.Stand(NamedTuple)`: `number`, `ring`, `section`, `on: On | None`, `low`, `top`, `reach` (z der Obergrenze, ohne Fläche darüber `top − 1960`), mit `touches(z) -> bool`: `reach <= z <= low + 245`.
  - `stand.read(orig_gt: bytes, j: dict) -> list[Stand]`: alle gültigen Hindernisse; `low is None`, wenn der Boden unklar ist, dann gilt `touches` immer (wie `start.rings` heute).

Regel in `over`, je Fläche auf das Stück über dem Umriss beschnitten (Ränder zählen nicht): tiefster Punkt höher als `top` → liegt darüber; sonst höchster Punkt mehr als 75 über `base` → ragt durch; sonst ohne Bedeutung. Ragt es durch eine Fläche, gibt es keine Grenze. Sonst zählt die Fläche mit dem niedrigsten tiefsten Punkt `s`: Grenze = `min(s + 100, top)`, aber nur, wenn `s >= top − 1960`. Geschrieben wird `zmin = Grenze + 1960`, begrenzt auf 32767. Originalwände: nur Quader aus `objects.BOX_TYPES`, die `+0x40` und kein `+0x3C` haben, und nur eigene Flächen. Eigene Hindernisse: eigene Flächen und Originalböden. Der Durchrage-Hinweis nennt nur eigene Flächen.

- [ ] **Step 1: Tests für `over`.** Fläche 600 über dem Boden, Hindernis 300: Grenze 500 über dem Boden; Fläche 50 über der Oberkante: Grenze = `top`; Fläche 1960 darüber: Grenze gesetzt, 1961: `None`; zwei Flächen: die niedrigere; Rampe: der tiefste Punkt über dem Umriss zählt; ragt durch: `(None, 0)`; nur gemeinsame Kante: `(None, None)`.
- [ ] **Step 2: Tests für `apply`.** Nur die zwei Bytes `zmin` ändern sich, Länge gleich; Originalwand unter 1000 hoher Fläche geändert, unter 600 hoher mit Oberkante 754 (ragt durch) nicht; Originalwand ohne eigene Fläche darüber nie; Objekt mit `+0x3C` nie; Hindernis auf der unteren von zwei Ebenen bekommt eine Grenze, das auf der oberen nicht; FROZENPO-Lage (Boden 0, Oberkante −754, Straße −512) unverändert; BATH-Lage (Straße 1570 über dem Boden) begrenzt.
- [ ] **Step 3:** Laufen lassen. Erwartet: FAIL, `limit` fehlt.
- [ ] **Step 4:** `limit.py` und `stand.read` schreiben. In `trackdir._build` als letzter Schritt an Chunk 0 vor `decor.apply`; Hinweise einmal je Text über beide Einträge.
- [ ] **Step 5: Byte-Test** in `test_trackdir`: Projekt mit Hindernis ohne Fläche darüber und Projekt mit Brücke ohne Wand darunter sind gleich wie ohne den Schritt.
- [ ] **Step 6:** Alle Tests, Commit `mmtrack: walls end below the floors above them`.

### Task 5: Fahrlinie, Start und Rücksetzorte nach der Regel des Spiels

**Files:**
- Modify: `tools/mmtrack/line.py`, `start.py`, `respawn.py`, `trackdir.py` (`_apply_respawn`), `cli.py`, `tools/blender/mmtrack_blender/ops.py`
- Test: `test_line.py`, `test_start.py`, `test_respawn.py`, `test_cli.py`

**Interfaces:**
- Consumes: `stand.read`, `Stand.touches`, `limit.over`, `bridge.groups`.
- Produces:
  - `line.route(entries, blocks, floors, walls, margin=MARGIN, stands=None, faces=())`; `faces` = `drive.faces(j["befahrbar"])`.
  - `line.crossings(entries, blocks, stands=None)`; mit `stands` nur Treffer, bei denen die Linie im Hindernis eine Höhe hat, für die `touches` gilt.
  - `line.HEIGHT` und `start.HEIGHT` entfallen dort, wo `stands` vorliegt; alle Aufrufer übergeben sie.
  - `respawn.Places(track, stands)` statt der Tripel aus `start.rings`.

- [ ] **Step 1: Tests Linie.** `test_road_above_floor` (Boden 0, Linie −610, Hindernis 754: Umweg); `test_line_above_limit` (Linie 1570 über dem Boden, Fläche darüber: kein Umweg, kein Hinweis); `test_detour_on_bridge` (Umwegpunkte liegen auf der Platte, z aus der Fläche dort, auch auf der Rampe); `test_detour_crosses_from_ramp_to_slab` (getrennte Einträge einer Brücke); `test_no_room_on_bridge` (Text „Neben Hindernis … kein Platz …“); `test_wall_below_bridge_does_not_block`; `test_no_merge_across_levels` (zwei Hindernisse übereinander).
- [ ] **Step 2: Umsetzen.** Für Hindernisse mit `boden` prüft `_valid` jedes Stück gegen die Vereinigung aller Flächen derselben Brücke (`bridge.groups`): Abschnitte der Strecke je konvexem Ring, Vereinigung muss sie decken. Liegt der Linienpunkt vor oder hinter dem Umweg neben der Brücke, darf nur das zusammenhängende Stück an diesem Punkt ungedeckt sein. Originalwände zählen dort nur, wenn ihre Wirkung samt Grenze die Höhe erreicht. Für Hindernisse ohne `boden` bleibt die Deckungsprüfung wie heute.
- [ ] **Step 3: Tests Start.** Hindernis mit `boden` am Startplatz → Fehler; Fall, den nur die neue Regel findet (Start 700 über dem Boden im Umriss) → Hinweis, nicht Fehler; heutige Fehler bleiben Fehler, außer eine Obergrenze macht den Platz frei; Start auf schmaler Brücke, ein Platz in der Luft → Hinweis „Startplatz: Platz <i> (<x>, <y>) steht neben der Brücke.“; 110 hinter Punkt 0 kein Hinweis, 111 Hinweis mit Zahl; 500 davor kein Hinweis; beide Hinweise auch bei einer verlegten Linie.
- [ ] **Step 4: Umsetzen.** „Hinter Punkt 0“ = Projektion auf Punkt 0 → 1, Seitenabstand ohne Bedeutung, nur wenn der Start höchstens 2048 von Punkt 0 entfernt ist (darüber gilt der vorhandene Hinweis). „Neben der Brücke“ = der Anker liegt höchstens 75 über oder unter einer eigenen Fläche, der Platz aber über keiner eigenen Fläche derselben Brücke und nicht höchstens 75 neben der Höhe eines Originalbodens. Ein unveränderter Start bekommt keinen neuen Hinweis.
- [ ] **Step 5: Tests Rücksetzen.** Hindernis unter der Brücke mit Grenze: Ort oben ist frei; Hindernis auf der Brücke: Ort darin wird verlegt, Ort auf der Straße darunter bleibt. Unveränderte Linie: Chunk 11 bytegleich.
- [ ] **Step 6:** `respawn.py`, `trackdir.py`, `cli.py` und die drei Aufrufe in `ops.py` umstellen. Alle Tests, Commit `mmtrack: line, start and respawn places use the heights the game tests`.

### Task 6: Blender

**Files:**
- Modify: `tools/blender/mmtrack_blender/convert.py`, `ops.py`
- Test: `tools/blender/tests/test_convert.py`, `blender_smoke.py`

**Interfaces:**
- Consumes: Feld `boden` (Task 2).
- Produces: `convert.assign_floors(blocks, feet, drive_entries, floors) -> list[str]`: trägt `boden` ein und gibt die Meldungen „<Objekt>: steht auf <name>.“ zurück; `feet` = z-Werte der Unterkante je Hindernis.

Regel: Umriss ganz auf dem Eintrag; Abstand zwischen dem Bereich der Unterkante und dem Bereich der Bodenhöhe unter dem Umriss höchstens 100. Der nähere gewinnt, bei Gleichstand der Originalboden, dann der frühere Eintrag. `section` von Hand gewinnt: kein `boden`. Eine Höhenangabe fehlt bei keinem Objekt, auch unsichtbare haben eine Fläche.

- [ ] **Step 1: Tests.** Auf der Platte → `boden`; 100 darüber ja, 101 nein; auf dem Originalboden unter der Brücke → kein `boden`; flache Unterkante auf 33°-Rampe → `boden`; 50 hohes Plateau, Hindernis auf Originalhöhe → kein `boden`; `section` gesetzt → kein `boden`; Rundreise `blocks_to_meshes` → `blocks_from_meshes` + `assign_floors` ergibt dieselben Einträge auf Platte und Rampe; umbenannter Boden: der neue Name.
- [ ] **Step 2:** Umsetzen: Import stellt das Hindernis auf seinen Boden, Unterkante je Ecke auf Bodenhöhe, Oberkante waagrecht `height` über dem höchsten Punkt. Meldungen als INFO beim Export.
- [ ] **Step 3:** Rauchtest um ein Hindernis auf einer Brücke und eins darunter erweitern: exportieren, neu laden, exportieren, `track.json` gleich.
- [ ] **Step 4:** Beide Testbefehle, Commit `blender: obstacles stand on own floors`.

### Task 7: Prüfung an der Disc

**Files:** Skripte git-ignoriert im Arbeitsordner des Plans

- [ ] **Step 1: Bytegleich.** Alle vorhandenen Streckenordner und 41 frische Exporte mit `master` und dem Zweig bauen, SHA-256 vergleichen. Erwartet: gleich, außer den zwei gewollten Fällen. Jeden Unterschied mit Ordner, Objekt und Grund auflisten; Unterschiede dürfen nur `zmin` betreffen (bei geänderter Linie auch Chunk 11).
- [ ] **Step 2: Muster auf allen 41 Strecken.** Je Strecke Brücken 400, 600 und 1000 hoch, Hindernis oben, unten, beides, dazu Brücke über Brücke. Zahlen: gebaut, abgelehnt und warum; kein Absturz; nach dem Bau keine Wand mehr, deren Wirkung eine eigene Fläche darüber erreicht, ohne durchzuragen.
- [ ] **Step 3: Umweg** an den 76 Stellen aus `q5.py`: je Stelle Umweg, begrenzt oder „kein Platz“. Erwartet: keine Stelle ohne Umweg und ohne Meldung.
- [ ] **Step 4:** Zweimal bauen, auch mit anderem `PYTHONHASHSEED`: gleiche Bytes. `check`: 41/41, 184. Gefundene Fehler mit Test beheben und committen.

### Task 8: Spieltest

**Files:** git-ignoriert im Arbeitsordner; Messwerte in `task-8-report.md`, Bilder daneben

Alle Strecken über den echten Weg: Szene in Blender (Hintergrund), Export, `pack`, Spiel. Je Aussage mindestens 5 Fahrten; Fahrten ohne Aussage nennen.

- [ ] **Step 1: Hindernisse** auf RATMAZE1, FIGEIGHT und einer dritten Strecke: auf Platte und Rampe hält es beidseitig; vorbei; darunter frei; Hindernis unter der Brücke: oben frei, unten hält; Originalwand unter 1000 hoher Brücke: oben frei, unten und **neben** der Brücke hält sie.
- [ ] **Step 2: Zwei Brücken übereinander**: jede Ebene befahren, Sprung darunter, Sturz von oben nach unten; einmal beide mit eigenem Abschnitt.
- [ ] **Step 3: Start** auf Platte und Rampe: 5 Figuren stehen, Rennen über 3 Runden, Runden zählen für alle gleich.
- [ ] **Step 4: Linie**: Knopf in Blender auf einer Brücke mit Hindernis und auf FROZENPO (13350, 7095); 4 Rivalen, 90 s, keiner hängt.
- [ ] **Step 5: Nachgeholt aus Teil 15**: zwei Kreuzungen auf einer Strecke; Zeitfahren mit fliegendem Start nach verlegter Linie; Zweikampf mit mehr als zwei Figuren.
- [ ] **Step 6: Netplay** auf einer Kreuzung (FIGEIGHT) mit Hindernis auf der Brücke, Delay und Rollback, einer oben, einer unten: Prüfsummen gleich.
- [ ] **Step 7:** Bilder ansehen, `state.toml` zurück und verglichen, Pakete entfernt, eigene Prozesse beendet.

### Task 9: Dokumentation

**Files:** Modify: `docs/strecken-editor.md`, `NOTES.md`, `TESTS.md`, der Spec (Nachträge)

- [ ] **Step 1:** Anleitung: „Noch nicht möglich“ bei Hindernissen, Start und zwei Böden entfernen; Abschnitt „Hindernisse und Start auf Brücken“ (draufstellen, Export meldet den Boden, Platz daneben: 150 für die Figur, 300 für die automatische Linie); neue Meldungen mit Abhilfe; Hinweis, welche Projekte einmal neu gebaut werden sollten; Naht; Startplatz hinter Punkt 0.
- [ ] **Step 2:** NOTES.md: Belege aus `teil16-versuche.md`, `teil16-tor.md` und Task 8 mit Zahlen; Ungeklärtes unter „Offene Fragen“ (Naht, ein Ausreißer von 75 Fahrten, 40 Böden im Abstand 2, Begründung von `MAX_OVERLAP`).
- [ ] **Step 3:** TESTS.md: neue Punkte für Hindernis oben/unten, Start auf der Brücke, zwei Ebenen.
- [ ] **Step 4:** Abweichungen vom Entwurf als Nachträge in den Spec. Commit `docs, notes: part 16`.

## Abschluss

- [ ] Alle vier Prüfbefehle auf dem Zweig, danach Gesamtprüfung durch einen frischen Prüfer mit Spec, Plan, Review Focus und Rulings.
- [ ] Statusbericht an den Nutzer. Mergen, Pushen und Rebase von `vr` erst nach seinem OK.
