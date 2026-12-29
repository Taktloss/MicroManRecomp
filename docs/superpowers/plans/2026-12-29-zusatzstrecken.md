# Teil 28: Eigene Strecken auf einer zweiten Seite – Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eigene Strecken stehen zusätzlich zu den 41 Originalen auf einer zweiten Seite der Streckenwahl.

**Architecture:** Ein Plugin hängt jede eigene Strecke hinter das Disc-Ende, tauscht auf Seite 2 Name, Bild und Umriss je Punkt im Arbeitsspeicher und stellt beim
Verlassen des Menüs die Nummer der Vorlage ein. Der Editor packt dafür ein Paket neuer Art mit festem Platz 1 bis 32.

**Tech Stack:** C (`mods/plugins`), `game.toml` + Neugenerierung, Python (`tools/mmtrack`), Editor-Seite (JS).

**Spec:** `docs/superpowers/specs/2026-12-29-zusatzstrecken-design.md`

## Global Constraints
- `psxrecomp/` und `recomp-ui/` bleiben unverändert. Generierter Code wird nie von Hand geändert.
- Ohne aktive eigene Strecke bleibt das Spiel bytegleich im Verhalten: kein Hook aktiv, keine Anzeige.
- Der ganze Zustand (Seite, gewählte Strecke, getauschte Tabelle, Rekorde) liegt im Gastspeicher (`psx_mod_alloc_guest_memory`), damit Speicherstände und Rollback ihn mitnehmen.
- Zeitfahren und Zweikampf; Herausforderung und Turnier zeigen nur Seite 1.
- Plugin-Kennungen sind je Plan einmalig, daher `mmr.extra.01` bis `mmr.extra.32`; der Platz ist auch die Reihenfolge der Punkte.
- Alte Pakete, die ersetzen, laufen weiter. Alle Texte in fünf Sprachen. Keine Spieldaten im Repo.

## Review Focus
- Seite 2 offen, dann „Beenden“ (△): Tabelle, Bilder und Umrisse sind wieder original.
- Speicherstand in Seite 2 oder im Rennen laden, auch mit einem Plan ohne diese Strecke: kein Absturz, verständliche Folge.
- Zwei Pakete mit demselben Platz: klare Meldung, der Editor vergibt beim Installieren von selbst einen freien.
- Rekord des Originals nach Rennen, Abbruch, Neustart und Sichern auf der Karte unverändert.
- Eine Strecke mit 8 MB RAM neben einer ohne.

---

### Task 1: Stellen im Spiel festlegen
**Files:** Modify `NOTES.md`; Hilfen unter `.superpowers/research/teil28/`
**Produces:** Adressen mit Beleg für: Menü betreten, Menü verlassen mit Auswahl, Verlassen ohne Auswahl, Zeichnen des Titels, Modus, wählbare Punkte, Rekord lesen und schreiben, Laden der `.TT`.

- [ ] `0x8008C538` mit Schreibspur prüfen: wird sie mit Auswahl und bei △ erreicht, und mit welchem `$a0`? Erwartet: eine Stelle je Ausgang.
- [ ] Zeigerkette für Bild (`0x8009079C`) und Umriss (`0x80090788`) am laufenden Spiel belegen; Bild eines Punktes im Speicher überschreiben und ansehen.
- [ ] Rekord `0x80065BB4` + 8 · Nummer: alle Schreiber im Zeitfahren finden, Zeitpunkt des Sicherns auf der Karte dazu.
- [ ] L1/R1 im Zweikampf mit zwei Spielern prüfen. In `NOTES.md` eintragen, committen.

### Task 2: Plugin lädt eine zusätzliche Strecke
**Files:** Create `mods/plugins/mmr_extra.c`; Modify `CMakeLists.txt`, `game.toml`
**Consumes:** Adressen aus Task 1.
**Produces:** Plugin `mmr.extra.NN` mit den Ressourcen `gt` (rohe Sektoren zu 2336 Bytes) und `info` (Vorlage, Größe, Name, Bild, Umriss); Tabelle der aktiven Strecken im Gastspeicher.

- [ ] Beim Aktivieren `psx_mod_append_disc_extent("gt", …)`, Ergebnis in der Tabelle merken.
- [ ] Übersteuerung von `0x80046DCC` (Dateisuche): für die gewählte eigene Strecke deren Lage und Größe liefern, sonst ablehnen.
- [ ] Neu generieren, bauen. Prüfen: gewählte Strecke per Debug-Befehl gesetzt, sie lädt; ohne Setzen lädt das Original.
- [ ] Commit.

### Task 3: Zweite Seite
**Files:** Modify `mods/plugins/mmr_extra.c`
**Consumes:** Tabelle aus Task 2. **Produces:** Seite 0/1 und gewählte Strecke im Gastspeicher.

- [ ] L1/R1 wechselt die Seite. Beim Wechsel Tabellenzeilen, Bild und Umriss der Punkte tauschen; Punkte ohne Strecke nicht wählbar, der Zeiger springt auf den ersten.
- [ ] Beim Verlassen mit Auswahl: alles zurücklegen, Nummer der Vorlage setzen, Strecke als gewählt merken. Ohne Auswahl: nur zurücklegen.
- [ ] Titel „Eigene Strecken“ und Hinweis „L1/R1“ mit dem Namen der anderen Seite, mit der Schrift des Spiels (`0x80053780`), in der Sprache des Spiels.
- [ ] Bilder beider Seiten ansehen, 4:3 und Breitbild. Commit.

### Task 4: Rekorde und Zielzeit
**Files:** Modify `mods/plugins/mmr_extra.c`
- [ ] Rekord des Platzes beim Rennstart austauschen, danach und vor dem Sichern zurücklegen; eigener Rekord bleibt bis zum Beenden im Gastspeicher.
- [ ] `.TT` der eigenen Strecke auf demselben Weg wie `gt`.
- [ ] Prüfen: Rekord des Originals nach Rennen, Abbruch und Neustart unverändert. Commit.

### Task 5: Paket und Editor
**Files:** Modify `tools/mmtrack/pack.py`, `job.py`, `store.py`, `server.py`, `play.py`, `editor/app.js`, `editor/sprachen/*.json`; Test `tools/mmtrack/tests/test_pack.py`, `test_job.py`, `test_server.py`
**Produces:** `pack.pack_extra(gt_bytes, original, original_bytes, disc_sha256, out_root, mod_id, version, name, platz, menu=None, ghost=None) -> str` (Ordner des Pakets)

- [ ] Tests zuerst: Ressource ist rohe Mode-2-Form (Kopie des Subheaders gleich, Länge ein Vielfaches von 2336); Kennung `mmr.extra.07` bei Platz 7; Größengrenzen wie beim Ersetzen;
  belegter Platz ergibt den nächsten freien; 33. Strecke wird mit Meldung abgelehnt.
- [ ] Umsetzen. Im Editor „Zusätzlich zu den Originalen“ als Vorgabe, „Original ersetzen“ zur Wahl; gespeichert je Strecke, alte Strecken behalten „ersetzen“.
- [ ] „Fahren“ springt weiter direkt auf die eigene Strecke. Commit.

### Task 6: Prüfung im Spiel, Handbuch
**Files:** Modify `docs/strecken-editor.md`, `TESTS.md`, `NOTES.md`
- [ ] Tortenschlacht und eine zweite Strecke auf derselben Vorlage zusammen installieren; beide und das Original je einmal fahren.
- [ ] Speicherstand auf Seite 2 und im Rennen. Netplay mit zwei Instanzen, eigene Strecke im Zweikampf: `desync 0`.
- [ ] Alle Tests und Browser-Teile, eine Schlussprüfung, Handbuch. Commit, Bericht.
