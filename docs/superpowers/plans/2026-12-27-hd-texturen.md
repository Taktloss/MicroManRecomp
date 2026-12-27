# HD-Texturen beim Spielen erzeugen – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Das Spiel vergrößert seine Texturen beim Spielen selbst (Off, 2x, 4x), einschaltbar im Launcher, ohne eine Datei zu schreiben.

**Architecture:** Zwei neue, für sich testbare Teile in `psxrecomp`: das Vergrößern (reine Rechnung) und ein Vorrat mit eigenem Thread, der Ausschnitte des Bildspeichers erkennt, wartet bis sie ruhig sind und fertige Bilder liefert. `gpu_hd_textures.cpp` fragt ihn, wenn keine eigene Datei passt, und reicht das Bild auf dem vorhandenen Weg an OpenGL.

**Tech Stack:** C++ wie im Framework, CTest, TOML-Manifest; Probe und Messung mit den vorhandenen Python-Hilfen.

**Spec:** `docs/superpowers/specs/2026-12-27-hd-texturen-design.md`

## Global Constraints

- Nur allgemeiner Code in `psxrecomp`, nichts über Micro Maniacs. `recomp-ui` bleibt unberührt. Generierter Code wird nicht von Hand geändert.
- Arbeit in `psxrecomp` auf einem Zweig `hd-enlarge` ab `micro-maniacs` 8f618226, hier auf `hd-texturen`.
- Off ergibt genau das heutige Bild. Nichts wird auf die Festplatte geschrieben. Keine Spielgrafik ins Repo, Testbilder sind erzeugt.
- Eigene Dateien haben Vorrang. Durchsichtigkeit bleibt in den drei Klassen 0, 128, 255 und wird nie gemischt.
- Der Zeichen-Thread rechnet nie selbst eine Vergrößerung. Smooth-motion-Zwischenbilder stoßen keine an (`gpu_hd_textures_suppress_dumps`).
- Notizen deutsch; Code, Kommentare, Framework-Doku und Launcher-Texte englisch. Commits enden mit `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`. Kein Push, kein Merge ohne den Nutzer.
- Tests zuerst scheitern sehen. Schwere Befehle mit `nice`, höchstens zwei zugleich. Das Spiel läuft unsichtbar im Testordner, nie in `build-release` des Nutzers.

## Review Focus

1. Langsam wechselnde Farben oder Bilder (Laufschrift, blinkende Anzeige): bleiben original, kein Hin und Her zwischen scharf und grob (Task 2).
2. Texturen, die im Bildspeicher dicht nebeneinander liegen: keine fremde Farbe am Rand (Task 1 und 3).
3. Spielstand laden oder Zurückspulen, während noch gerechnet wird: nie ein altes Bild auf neuem Inhalt (Task 2).
4. Streckenwechsel, Beenden oder Umschalten während der Arbeit: kein Hänger, kein Absturz (Task 2 und 4).
5. Durchscheinende Flächen, Schatten und Glas: gleiche Deckkraft wie vorher (Task 1 und 3).

## Dateien

| Datei in `psxrecomp/` | Aufgabe |
|---|---|
| `runtime/include/hd_texture_enlarge.h`, `runtime/src/hd_texture_enlarge.cpp` | neu: ein Bild vergrößern |
| `runtime/include/hd_texture_auto.h`, `runtime/src/hd_texture_auto.cpp` | neu: erkennen, warten, rechnen lassen, aufheben |
| `runtime/src/gpu_hd_textures.cpp`, `runtime/include/gpu_hd_textures.h` | Rückfall auf den Vorrat, Bildtakt, Zähler |
| `runtime/src/gpu_gl_renderer.c` | Bildtakt melden, Hochladen je Bild begrenzen |
| `runtime/src/mod_builtin_hd_textures.c`, `mod_runtime.cpp`, `include/mod_plugins.h`, `debug_server.c` | Wahl des Mods, Testbefehl |
| `mods/builtin/packages/psx.enhancement.hd-textures/1.0.0/manifest.toml` | Option, Netplay-Angabe, Quick Mods |
| `runtime/runtime.cmake`, `runtime/CMakeLists.txt`, `runtime/tests/` | Bau und Tests |

---

### Task 1: Ein Bild vergrößern

**Interfaces – Produces:**

```cpp
/* source: (width + 2*border) x (height + 2*border) RGBA, alpha only 0, 128 or 255.
 * out: width*factor x height*factor RGBA. factor 2 or 4. false on bad arguments. */
constexpr unsigned kHdEnlargeBorder = 4;
bool hd_texture_enlarge(const uint8_t* source, uint32_t width, uint32_t height,
                        unsigned factor, std::vector<uint8_t>& out);
```

- [ ] **Step 1:** `runtime/tests/test_hd_texture_enlarge.cpp` schreiben, als `hd_texture_enlarge_test` bei CTest anmelden. Prüft:
  - Größe genau 2x und 4x; Faktor 3, Breite 0 und Nullzeiger ergeben `false`.
  - Einfarbig bleibt in jedem Punkt gleich, in allen drei Klassen.
  - Alpha enthält nur 0, 128, 255. Ein leeres Feld bleibt leer, ein volles voll. An einer schrägen Kante liegen die Klassen glatter als bei bloßer Wiederholung.
  - Weiß neben Leer (Farbe darunter schwarz): Kein sichtbarer Punkt ist dunkler als 250.
  - Undurchsichtiges Rot neben durchscheinendem Blau: keine Mischfarbe in beiden Klassen.
  - Zwei Hälften eines Bildes, jede mit dem Rand der anderen gerechnet, sind zusammen bytegleich mit dem Ganzen.
  - Gleiche Eingabe, gleiche Ausgabe.
- [ ] **Step 2:** Test bauen und laufen lassen. Expected: Fehler, weil die Funktion fehlt.
- [ ] **Step 3:** Umsetzen nach `enlarge()` aus `~/Projects/MadWorldRecomp/tools/make_hd_textures.py` (bicubisch, weichzeichnen mit Sigma `factor * 0.45`, zwischen kleinstem und größtem Nachbarn nachziehen, nur Kanten von 80 bis 160 Stufen), mit zwei Abweichungen: Die Klasse je Zielpunkt bestimmt die Klasse mit dem größten weich vergrößerten Anteil. Farben kommen je Klasse aus einem Bild, in dem Punkte anderer Klassen vorher die Farbe der nächsten Punkte dieser Klasse bekommen.
- [ ] **Step 4:** Expected: PASS. Dazu die Zeit für 256 × 32 bei 4x ausgeben; Ziel höchstens 5 ms auf einem Kern.
- [ ] **Step 5:** Commit `HD textures: enlarge one texture without mixing alpha classes`.

### Task 2: Vorrat mit eigenem Thread

**Interfaces – Consumes:** `hd_texture_enlarge`, `HdTextureDrawQuery` aus `hd_texture_pack.h`.
**Produces:**

```cpp
struct HdAutoImage { std::shared_ptr<const std::vector<uint8_t>> rgba;
                     uint32_t width, height; int origin_u, origin_v;
                     uint32_t source_width, source_height; uint64_t key; };
class HdTextureAuto {
public:
    HdTextureAuto(unsigned factor, size_t cpu_budget);   /* 64 MiB in the game */
    ~HdTextureAuto();                                    /* joins the worker */
    void frame();                                        /* one real presented frame */
    void invalidate(int x, int y, int w, int h);         /* VRAM words changed */
    void reset();                                        /* all of VRAM changed */
    bool lookup(const HdTextureDrawQuery&, bool may_queue, HdAutoImage& out);
    HdAutoStats stats() const;                           /* queued, enlarged, ready, held_back, bytes */
    void wait_idle();                                    /* tests only */
};
```

Festlegungen:

- Ein Eintrag gehört zu Texturseite, Farbtiefe, Farbtabelle und einem Ausschnitt, nach außen auf 16 Texel gerundet. Der Inhalt wird über Bildpunkte, Rand und Farbtabelle gehasht. `key` hängt am Inhalt und am Ausschnitt, hat Bit 62 gesetzt und Bit 63 nicht (dort liegen die zusammengesetzten Bilder).
- Änderungen zählt ein Raster aus 16 × 16 Worten. Neu gehasht wird nur, wenn sich dort seit der letzten Prüfung etwas geändert hat.
- Vergrößert wird nach 4 Bildern ohne Änderung. Ändert sich ein Eintrag dreimal in 100 Bildern, bleibt er original, bis er 100 Bilder ruhig war.
- Der Auftrag bekommt eine Kopie der Bildpunkte. Warteschlange höchstens 64 Aufträge, sonst später erneut. Wird das CPU-Bild verdrängt, darf es neu gerechnet werden.
- 15-Bit-Texturen und Ausschnitte über den Seitenrand hinaus bleiben original. Videos und Kopien des fertigen Bilds sind 15 Bit.

- [ ] **Step 1:** `runtime/tests/test_hd_texture_auto.cpp` schreiben und als `hd_texture_auto_test` anmelden. Prüft an einem erzeugten Bildspeicher:
  - Bild 1 bis 3 liefern nichts, danach nach `wait_idle()` ein Bild mit richtigem Ausschnitt und Faktor.
  - Zwei Dreiecke derselben Fläche mit leicht anderen Grenzen ergeben denselben `key`.
  - Anderer Inhalt oder andere Farbtabelle: sofort kein Bild mehr. Kommt der alte Inhalt zurück, ist sein Bild ohne neue Rechnung da.
  - Drei Wechsel in 100 Bildern: `held_back` steigt, es wird nichts gerechnet; nach 100 ruhigen Bildern wieder scharf.
  - `reset()` und `invalidate()` während der Rechnung: Das alte Ergebnis wird nie für neuen Inhalt geliefert.
  - Farbtabelle allein geändert (nur ihre Worte gemeldet): wird bemerkt.
  - `may_queue = false` legt nie einen Auftrag an.
  - Kleine Grenze: `bytes` bleibt darunter. Abbau mit voller Warteschlange endet binnen 1 s.
  - 15 Bit: nie ein Bild.
- [ ] **Step 2:** Expected: Fehler, weil die Klasse fehlt.
- [ ] **Step 3:** Umsetzen. **Step 4:** Expected: PASS, auch mit `-fsanitize=thread`.
- [ ] **Step 5:** Commit `HD textures: background store of enlarged textures`.

### Task 3: Ins Zeichnen einhängen und Probe

**Interfaces – Produces:** `int gpu_hd_textures_set_enlarge(int factor)` (0, 2, 4), `void gpu_hd_textures_frame(void)`; Zähler `enlarge`, `auto_queued`, `auto_enlarged`, `auto_ready`, `auto_held_back`, `auto_bytes` in `GpuHdTextureDiag`; TCP `hd_textures` nimmt `enlarge` an.

- [ ] **Step 1:** `test_gl_hd_texture_pack.c` ergänzen: ohne Datei und mit 4x wird nach 4 Bildern vergrößert gezeichnet; mit passender Datei gewinnt die Datei; mit 0 ist das Bild bytegleich mit heute; Halbtransparenz deckt gleich; das native VRAM ist in allen Fällen gleich. Attrappen in `gpu_hd_texture_stubs.inc` und den Mod-Tests nachziehen.
- [ ] **Step 2:** Expected: die neuen Fälle scheitern, die alten laufen.
- [ ] **Step 3:** In `acquire_draw` überall, wo heute keine Datei gefunden wird, den Vorrat fragen (Ausgabe `alpha_mode = 4`). Passt eine Datei und lädt noch, bleibt es beim Original. `invalidate`, `track_upload`, Kopien und `reset_tracking` weitergeben. `gpu_hd_textures_frame` je echtem Bild im Zeichen-Thread. `active` gilt auch, wenn nur vergrößert wird. Neue Texturen höchstens 8 MiB je Bild zur Grafikkarte, der Rest im nächsten.
- [ ] **Step 4:** Expected: PASS, auch `duckstation_texture_pack_test`, `hd_texture_pack_test` und die Mod-Tests.
- [ ] **Step 5:** Commit `HD textures: draw enlarged originals where no file matches`.
- [ ] **Step 6: Probe im Spiel.** Eigener Bauordner, Spiel im Testordner. Zwei Originalstrecken und eine eigene, je mit Off, 2x, 4x:
  - Bilder an denselben Stellen, dazu Menü, Streckenauswahl und Anzeige im Rennen
  - Zeit je Bild (Mittel, schlechtestes Hundertstel), Speicher auf CPU und Grafikkarte, Dauer bis zur letzten scharfen Textur nach dem Start
  - Bestanden: 50 Bilder je Sekunde durchgehend, höchstens 1 ms mehr je Bild im Mittel, nicht mehr Aussetzer als mit Off, höchstens 1 GiB Grafikspeicher zusätzlich, keine Säume, Linien oder fremden Farben
- [ ] **Step 7:** Vergleichsbilder an den Nutzer. Fällt etwas durch: **anhalten und besprechen.** Sonst weiter.

### Task 4: Schalter im Launcher

**Interfaces – Produces:** `int psx_mod_set_hd_texture_enlarge(int factor)` in `mod_plugins.h`; Option `enlarge` (`off`, `2x`, `4x`, Vorgabe `4x`), Beschriftung `Enlarge while playing`.

- [ ] **Step 1:** Tests in `test_mod_runtime.cpp` und `test_netplay_view_mods.cpp`: Jede der drei Angaben kommt als 0, 2, 4 an; eine fehlende Option (fremdes Manifest) bleibt 0; der Mod bleibt im Netplay an und ändert den Fingerabdruck nicht.
- [ ] **Step 2:** Expected: FAIL.
- [ ] **Step 3:** Umsetzen. Im Manifest: Name `HD Textures`, neue Beschreibung, Option, `quick = true` und `netplay = "host_only"` wie beim CRT-Filter (braucht `format_version = 11`). `id` und Ordner bleiben, vorhandene Einstellungen gelten weiter. Der Mod selbst bleibt aus, bis man ihn einschaltet.
- [ ] **Step 4:** Expected: PASS. Prüfen, ob das Umschalten im laufenden Spiel über den Testbefehl ohne Hänger geht (zehnmal).
- [ ] **Step 5:** `docs/HD_TEXTURE_PACKS.md` und `docs/TCP_COMMANDS.md` ergänzen. Commit `HD textures: Off, 2x and 4x in the mod options`.

### Task 5: Dieses Repo und Schlussprüfung

- [ ] **Step 1:** `game.toml`: `[launcher] quick_controls = true`. Submodul auf den neuen Stand. Anleitung `docs/hd-texturen.md`, Verweis in `README.md`, Punkte in `TESTS.md`, Befunde in `NOTES.md`.
- [ ] **Step 2:** Im Launcher ansehen: Schalter auf der Startseite und unter Mods, Wahl bleibt nach Neustart.
- [ ] **Step 3:** Im Spiel: Rennen auf SLICDICE und einer eigenen Strecke, Menüs, Vorspann-Video; Spielstand laden und zurückspulen; eigene Datei in `replacements` gewinnt; Smooth motion an.
- [ ] **Step 4:** Netplay mit zwei Teilnehmern auf diesem Rechner, einer 4x, einer Off: ein Rennen, Prüfsummen gleich.
- [ ] **Step 5:** Alle CTests von `psxrecomp` gegen den Ausgangsstand 8f618226: kein neuer Fehler. Der Ordner `mods/texture-packs` ist nach dem Spielen unverändert.
- [ ] **Step 6:** Commit, eine Schlussprüfung durch einen Agenten über beide Repos, nur Kritisches und Wichtiges beheben. Bericht und auf das OK für Push und Merge warten (zuerst `psxrecomp`, dann dieses Repo, danach `vr` nachziehen).
