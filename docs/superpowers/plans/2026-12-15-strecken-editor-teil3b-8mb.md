# Strecken-Editor Teil 3b (8 MB) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Strecken, die über die 2-MB-Grenze wachsen, laufen mit 8 MB RAM, das nur solche Pakete verlangen.

**Architecture:** Ein fest gebautes Instruktions-Plugin verlegt beim Start Heap-Ende und Stack um 0x600000 nach oben, wenn 8 MB aktiv sind. Ein vorinstalliertes Paket `mmr.ram8` bündelt das Plugin und verlangt `psx.enhancement.8mb-ram`. `pack` setzt bei Bedarf eine Anforderung auf `mmr.ram8` ins Streckenpaket und prüft gegen eine zweite Grenze.

**Tech Stack:** Python 3 (Standardbibliothek, `unittest`), C (Plugin), `game.toml`, psxrecomp-Mod-Pakete (Format 11).

**Spec:** `docs/superpowers/specs/2026-12-15-strecken-editor-teil3b-8mb-design.md`

## Global Constraints

- Generierten Code nie von Hand ändern; Hook-Stelle nur über `game.toml` `[recompiler] mod_instruction_sites`, dann `psxrecomp_cli.py generate` **und** `rebuild` (rebuild allein generiert nicht neu).
- Keine Änderungen an `psxrecomp/` oder `recomp-ui/`.
- Keine Spieldaten, `.GT`-Dateien oder Disc-Auszüge committen; Testpakete nur in Scratch bzw. `build-release/mods/installed/`.
- Meldungen von `pack` auf Deutsch.
- 8 MB nur bei Bedarf: ohne ein Paket, das es verlangt, bleibt das Spiel bei 2 MB.
- Netplay: Die Anforderung steht im Host-Plan und gilt für alle.
- Werte: Hook `0x80050EEC`, Wort `0x3C018005`; `$sp` 0x801FFFF0 → 0x807FFFF0; Heap-Ende-Wort `0x80050ECC` 0x801FFF00 → 0x807FFF00; Zuwachs 6 291 456 Bytes.
- Commits enden mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Spiel-Testläufe: nach dem Laden sofort Start drücken (Heap stabil), keine langen festen Wartezeiten.

## Review Focus

- **Datei nicht größer als das Original, aber der Datenblock wächst über die 2-MB-Grenze** (Wachstum im Füllbereich). Erwartet: 8-MB-Paket mit Plugin und Anforderung, kein Overlay. Test in Task 2.
- **Wachstum genau an der 2-MB-Grenze bzw. 1 Byte darüber.** Erwartet: ohne Anforderung, bzw. mit Anforderung. Test in Task 2.
- **Wachstum über der 8-MB-Grenze.** Erwartet: deutsche Meldung mit Überschuss, Original und Grenze, nichts auf der Platte. Test in Task 2.
- **8 MB aus, Plugin-Feature trotzdem aktiv** (oder umgekehrt 8 MB an ohne Plugin). Erwartet: Plugin wirkungslos, Heap-Ende bleibt 0x801FFF00, bzw. Spiel wie Original. Prüfung in Task 3.
- **Netplay-Peer mit 2-MB-Paket oder ohne Paket gegen einen 8-MB-Host.** Erwartet: Start verweigert („content differs“), kein Desync. Prüfung in Task 4.

---

### Task 1: Grenze für 8 MB

**Files:**
- Modify: `tools/mmtrack/limits.py`
- Test: `tools/mmtrack/tests/test_pack.py`

**Interfaces:**
- Produces: `limits.EXPANDED_BYTES = 6291456`; `limits.max_data_growth_8mb(track: str) -> int` (KeyError bei unbekannter Strecke).

- [ ] **Step 1: Test** `test_limits_8mb` in `test_pack.py`:

```python
def test_limits_8mb(self):
    self.assertEqual(limits.EXPANDED_BYTES, 6291456)
    self.assertEqual(limits.max_data_growth_8mb("RATMAZE1"),
                     325552 + 6291456 - limits.character_extra("RATMAZE1") - 16384)
    self.assertEqual(limits.max_data_growth_8mb("FLYONBEE"),
                     150636 + 6291456 - limits.character_extra("FLYONBEE") - 1776 - 16384)
    # SCALECTR may not grow with 2 MB, but with 8 MB
    self.assertEqual(limits.max_data_growth("SCALECTR"), 0)
    self.assertGreater(limits.max_data_growth_8mb("SCALECTR"), 6000000)
    with self.assertRaises(KeyError):
        limits.max_data_growth_8mb("A")
```

- [ ] **Step 2:** `python3 -m unittest discover -s tools/mmtrack/tests` → FAIL (`EXPANDED_BYTES` fehlt).
- [ ] **Step 3:** `max_data_growth_8mb` = frei + `EXPANDED_BYTES` − Figuren-Aufschlag − `LAYOUT` − `RESERVE` (ohne `max(0, …)`); Docstring nennt Spike-Beleg (8 Peers, frei 5 086 828, Modell +128).
- [ ] **Step 4:** Testlauf → OK.
- [ ] **Step 5: Commit** „mmtrack: circuit limit with 8 MB RAM“.

### Task 2: `pack` mit 8-MB-Paket

**Files:**
- Modify: `tools/mmtrack/pack.py`, `tools/mmtrack/cli.py` (nur Hilfetext/Ausgabe, falls nötig)
- Test: `tools/mmtrack/tests/test_pack.py`

**Interfaces:**
- Consumes: `limits.max_data_growth`, `limits.max_data_growth_8mb` (Task 1).
- Produces: `pack.pack(..., growth=None, growth8=None)`; `growth8=None` nimmt `limits.max_data_growth_8mb(track)`. `pack.RAM8_PACKAGE = "mmr.ram8"`, `pack.RAM8_FEATURE = "heap8"`. Ein Paket, das 8 MB braucht, hat im Manifest:

```toml
[[requirement]]
feature = "circuit-<track>"
package = "mmr.ram8"
requires_feature = "heap8"
```

- [ ] **Step 1: Tests** (mit `GROWTH`, `grow()`, `run_pack` aus Teil 3a; `run_pack` gibt `growth8` durch):
  - `test_pack_2mb_limit_no_requirement`: Wachstum = `GROWTH` → Manifest ohne `[[requirement]]`.
  - `test_pack_over_2mb_needs_8mb`: Wachstum = `GROWTH + 4`, `growth8 = 3 * GROWTH` → `[[plugin]]` und `[[requirement]]` mit `package = "mmr.ram8"`, `requires_feature = "heap8"`.
  - `test_pack_slack_growth_needs_8mb`: Datei gleich groß wie das Original (Wachstum im Füllbereich, `growth = 0`) → Plugin-Paket mit Anforderung, kein `[[overlay]]`.
  - `test_pack_over_8mb_limit`: Wachstum = `growth8 + 4` → `PackError`, Text enthält „zu groß“, „8 MB“, Überschuss und Grenze; Ausgabeordner existiert nicht.
- [ ] **Step 2:** Testlauf → FAIL.
- [ ] **Step 3:** `_check_blocks` prüft VRAM/Klang wie bisher und den Datenblock gegen `growth8`; `pack` entscheidet `needs8 = Datenblock-Wachstum > growth`. `needs8` → immer `plugin_manifest(..., ram8=True)` (auch bei Datei ≤ Original); sonst wie in Teil 3a. Meldung über der 8-MB-Grenze: „die Strecke ist zu groß: Datenblock N Bytes, X Bytes über der Grenze (Original O + erlaubt G = L Bytes mit 8 MB RAM, gemessen im ungünstigsten Modus)“.
- [ ] **Step 4:** Testlauf → OK (alle Teil-3a-Tests bleiben grün).
- [ ] **Step 5: Commit** „mmtrack: pack circuits that need 8 MB RAM“.

### Task 3: Plugin `mmr.ram8.heap` und Paket `mmr.ram8`

**Files:**
- Create: `mods/plugins/mmr_ram8.c`, `mods/preloaded/packages/mmr.ram8/1.0.0/manifest.toml`
- Modify: `game.toml` (`mod_instruction_sites = ["0x80050EEC"]` unter `[recompiler]`), `CMakeLists.txt` (`target_sources`), `NOTES.md`

**Interfaces:**
- Produces: Plugin-ID `mmr.ram8.heap`; Paket `mmr.ram8` 1.0.0, Feature `heap8` (versteckt, Standard aus, `[[requirement]]` auf `psx.enhancement.8mb-ram`/`8mb-ram`); Zähler `mmr_ram8.applied`.

- [ ] **Step 1:** Spike-Dateien ersetzen: Plugin nur mit Zähler `mmr_ram8.applied` (kein `called`); Kopfkommentar nach Muster `mmr_tracks.c` (Zweck, Adressen, Determinismus, nur bei 8 MB). Manifest nach Muster `mmr.cheats` (Format 11, `game_id = "SLES-01921"`).
- [ ] **Step 2:** `psxrecomp_cli.py generate` und `rebuild` (Befehle aus NOTES.md, `--disc`). Erwartet: `grep -c psx_mod_instruction generated/SLES_019.21_full_19.c` ≥ 1, Build ok.
- [ ] **Step 3: Prüfen im Spiel** (Debug-Server):
  - ohne Mods: Heap-Ende-Wort 0x801FFF00, kein Zähler `mmr_ram8.applied`;
  - nur `mmr.ram8/heap8` per `state.toml` an: 8 MB implizit aktiviert (Log „activated implicitly“), Wort 0x807FFF00, Zähler 1;
  - nur `psx.enhancement.8mb-ram/8mb-ram` an (ohne `heap8`): Wort 0x801FFF00, Spiel bis Rennen normal.
- [ ] **Step 4:** `state.toml` zurücksetzen; NOTES-Beleg; Commit „mods: mmr.ram8 moves heap and stack into 8 MB RAM“.

### Task 4: Belege im Spiel

**Files:**
- Modify: `NOTES.md`

- [ ] **Step 1: Einzelspiel.** Per CLI (`python3 -m tools.mmtrack pack`) ein RATMAZE1 mit +1 500 000 Bytes Datenblock (Marker am Ende) packen → Paket mit Anforderung. Herausforderung: Block 1 686 476 im Heap, Marker im RAM, Runde stabil.
- [ ] **Step 2: Knappe Strecke.** SCALECTR mit +100 000 Bytes: `pack` erzeugt 8-MB-Paket (2-MB-Grenze 0). 8 Peers, schwerste Figurenwahl (`np8pick.sh 0 2 3 4 9 9 9 9`): Marker, desync 0, frei ≈ Modell.
- [ ] **Step 3: Netplay 2 Peers mit Rollback** (`PSX_NET_MODE=rollback`, Gast aus `build-release/peerB`, getrennt gebautes bytegleiches Paket): Marker, desync 0, 50 Ticks/s über eine Runde.
- [ ] **Step 4: Review-Focus-Fälle:** Gast ohne Paket und Gast mit 2-MB-Paket derselben Strecke → Start verweigert, Meldung notieren. `pack` über der 8-MB-Grenze → Meldung notieren.
- [ ] **Step 5:** Aufräumen (`state.toml` beider Kopien, Testpakete); NOTES-Belege; Commit „mmtrack: in-game evidence for 8 MB circuits“.

### Task 5: Abschluss

**Files:**
- Modify: `docs/strecken-editor.md` (Abschnitt „Größere Strecken“), `tools/README.md`, `NOTES.md` (Stand, Offene Fragen, Sitzungsprotokoll)

- [ ] **Step 1: Anleitung:** Zwei Grenzen nennen; über der 2-MB-Grenze verlangt das Paket 8 MB (Launcher, Netplay: alle brauchen es, Spielstände nur mit derselben Einstellung); Spiel-Build ab diesem Stand nötig.
- [ ] **Step 2: NOTES:** Stand Teil 3b; offene Fragen (Rollback über echtes Netz, 2-MB-Spiegelung, libc-Heap-Größe `0x80050F48`); Variante C in „Erkenntnisse“ als gebaut markieren.
- [ ] **Step 3: Prüfen:** mmtrack-Tests und Blender-`test_convert` grün; `git status` sauber bis auf gewollte Änderungen; Commit „mmtrack: part 3b complete (guide, notes)“.
