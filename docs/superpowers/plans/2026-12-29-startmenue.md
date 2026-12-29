# Teil 27: Startmenü und Menü im Spiel – Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ein eigenes Menü im Aussehen von Micro Maniacs, vor dem Start und im Spiel, in fünf Sprachen.

**Architecture:** Neuer Ordner `menu/`. Kern (Seiten, Zeiger, Eingabe) ohne ImGui, darüber ein Zeichner mit ImGui. Zwei Anschlüsse nutzen beides: vor dem Start ersetzt `mmr_menu_run` den
Aufruf von `launcher_backend_run`, im Spiel meldet sich ein `PsxMenuProvider` über `psx_menu_set_provider` an.

**Tech Stack:** C++17, Dear ImGui aus `recomp-ui`, SDL3, OpenGL 3.3, CMake; Prüfprogramm über `ctest`.

**Spec:** `docs/superpowers/specs/2026-12-29-startmenue-design.md`. Dieser Plan deckt Schritt 1 und 2 der Reihenfolge ab. Die Android-App (Schritt 3) bekommt danach einen eigenen Plan.

## Global Constraints
- `psxrecomp/` und `recomp-ui/` bleiben unverändert. Generierter Code wird nie von Hand geändert.
- Keine Spieldaten und keine daraus gemachten Bilder im Repo; Figuren nur zur Laufzeit von der Disc.
- Texte in de, en, fr, es, it. Schrift mit OFL samt Lizenztext.
- Ein Zeiger für Maus, Tastatur und Gamepad. Beim Blättern ändert sich kein Wert.
- Maße als Anteil der Bildhöhe, Inhalt im 16:9-Kasten, kleinste Schrift 2,5 % der Bildhöhe, lesbar ab 1280 × 800.
- Im Spiel: F10, Strg+L oder Select + linker Stick. Netplay: keine Pause, nur Bildeinstellungen änderbar, `desync 0`.
- `MMR_ALTES_MENUE=1` zeigt das alte Menü. Scheitert das neue beim Öffnen, kommt das alte von selbst.
- `build-release/mods/state.toml` und die Einstellungen des Nutzers nicht anfassen; geprüft wird in einem eigenen Ordner.

## Review Focus
- Fenster schließen, während eine alte Seite offen ist: Das Programm endet, statt ins neue Menü zurückzufallen.
- Taste gehalten beim Schließen des Menüs im Spiel: Das Spiel sieht sie erst nach dem Loslassen neu gedrückt.
- Gamepad während des Menüs abgezogen und wieder angesteckt; ein klemmender Stick darf nichts auslösen.
- „Hauptmenü“ aus dem Spiel, dann wieder „Spielen“, dreimal hintereinander: kein Absturz, kein schwarzes Bild.
- Einstellung, die das neue Menü nicht kennt, steht nach dem Speichern unverändert in `settings.toml` und `state.toml`.

---

### Task 1: Umlenken und zurück aus den alten Seiten
**Files:** Create `menu/mm_start.cpp`, `menu/mm_start.h`; Modify `CMakeLists.txt`
**Produces:** `extern "C" LngAction mmr_menu_run(LauncherPlatform*, LauncherModel*, const LauncherTheme*)`; `LngAction mm_old_page(LauncherPlatform*, LauncherModel*, const LauncherTheme*, LngView)`, liefert `LNG_ACTION_NONE`, wenn der Nutzer „Zurück“ nahm.

- [ ] In `CMakeLists.txt` per `set_source_files_properties(... PROPERTIES COMPILE_DEFINITIONS ...)`: für `recomp-ui/src/common/launcher_ng_capi.c` `launcher_backend_run=mmr_menu_run`, für `launcher_imgui.cpp` `launcher_platform_present=mmr_old_present`. Am einzelnen Übersetzen geprüft: Der Verweis heißt danach `mmr_menu_run`.
- [ ] `mmr_menu_run` ruft zuerst nur das alte Menü auf. Bauen. Erwartet: Menü wie heute, `nm` zeigt den umgelenkten Verweis.
- [ ] `mmr_old_present` ruft `launcher_platform_present` auf. Steht eine alte Seite offen und ist `m->view` wieder `LNG_VIEW_DASHBOARD`, setzt es ein eigenes Kennzeichen und `p->should_quit`; `mm_old_page` erkennt am Kennzeichen „Zurück“ und nimmt beides zurück. Ohne Kennzeichen war es das Schließen des Fensters.
- [ ] Probe über das Prüfskript des Launchers: Netzwerkseite öffnen, zurück, Einstellungen öffnen, zurück, zehnmal. Erwartet: kein Absturz, Gamepad geht danach noch.
- [ ] Geht das nicht sauber, hier anhalten und berichten: Dann braucht es einen anderen Weg für die alten Seiten.
- [ ] Commit.

### Task 2: Kern
**Files:** Create `menu/mm_core.h`, `menu/mm_core.cpp`, `menu/tests/test_core.cpp`, `menu/tests/CMakeLists.txt`
**Produces:** `enum class Key {Up,Down,Left,Right,Accept,Back,TabPrev,TabNext}`; `struct Row {std::string id, label, help, value; Kind kind; bool enabled, restart;}` mit `Kind {Action, Switch, Choice, Progress, Info}`; `struct Page {std::string id, title; std::vector<Row> rows;}`; `struct Source {virtual Page page(id); virtual void change(row, int dir); virtual void accept(row);}`;
`class Menu {void key(Key); void mouse_move(float,float); void click(float,float); const Cursor& cursor();}`.

- [ ] Tests zuerst, je mit Tastatur, Gamepad und Maus: genau eine Zeile markiert; ruhende Maus holt den Zeiger nicht zurück; Blättern ruft `change` nie auf; nach `change` bleibt der Zeiger auf derselben `id`, auch wenn die Sprache wechselt; Zurück führt eine Ebene hoch; gesperrte Zeilen werden übersprungen; leere Seite stürzt nicht ab.
- [ ] Laufen lassen (rot), bauen, laufen lassen (grün), Commit.

### Task 3: Texte
**Files:** Create `menu/mm_text.h`, `menu/mm_text.cpp`, `menu/tests/test_text.cpp`
**Produces:** `const char* T(TextId)`, `void set_language(Lang)`, `Lang pick_language(const char* saved, const char* game_option, const char* locale)`.

- [ ] Tests: jede `TextId` hat in allen fünf Sprachen einen nicht leeren Text; Platzhalter (`%s`, `%d`) stimmen überein; Reihenfolge gespeichert, dann Spiel, dann System, dann Englisch.
- [ ] Gespeichert wird in `menu.ini` neben dem Programm. Umstellen setzt zugleich die Option `language` von `mmr.direct`, ohne diesen Mod ein- oder auszuschalten.
- [ ] Umsetzen, grün, Commit.

### Task 4: Aussehen
**Files:** Create `menu/mm_draw.h`, `menu/mm_draw.cpp`, `menu/fonts/` (Schrift als `.inc`, `OFL.txt`), `menu/tests/bilder.cpp`
**Consumes:** `Menu`, `Page`. **Produces:** `void mm_draw(const Menu&, const View&, float w, float h)`; `struct View {bool start_page; std::string status; const Figure* figure; float backdrop;}`.

- [ ] Noto Sans mit fonttools auf feste Stärken und die Zeichen der fünf Sprachen verkleinern, in mehreren Größen laden.
- [ ] Hintergrund mit Mikroben, Logo, Kapsel mit Flüssigkeit, Zeiger, Unterseite, Erklärung, Statuszeile und Tastenhinweise wie im Bild `entwurf2.png`. Alles selbst gezeichnet, mit festem Startwert, damit nichts zittert.
- [ ] Hinweise zeigen das zuletzt benutzte Gerät; Pfeile als gezeichnete Formen, nicht als Schriftzeichen.
- [ ] `bilder` zeichnet jede Seite ohne Fenster in 854 × 480, 1280 × 800 und 3440 × 1440 und bricht ab, wenn ein Text breiter ist als sein Platz. Alle fünf Sprachen. Bilder ansehen, Commit.

### Task 5: Einstellungen
**Files:** Create `menu/mm_settings.cpp`, `menu/mm_settings.h`, `menu/tests/test_settings.cpp`
**Consumes:** `LauncherModel` samt `launcher_model_*`, `RecompLauncherCModProvider`. **Produces:** `class SettingsSource : public Source`.

- [ ] Zuerst die Liste aller heutigen Einstellungen aus dem alten Menü ziehen und jeder einen Platz geben (Bild, Ton, Steuerung, Spiel oder „weitere im alten Menü“). Tabelle nach `NOTES.md`.
- [ ] Bild: Sprache, Vollbild, Bildformat, interne Auflösung, HD-Texturen, Texturen vergrößern, Röhrenbild. Werte, die heute ein Mod liefert, laufen über `feature_set_option`.
- [ ] Steuerung: Gerät je Spieler; „Tasten belegen“ öffnet die alte Seite. Spiel: Disc wählen, Speicherkarten, „Alle Einstellungen“ öffnet die alte Seite.
- [ ] Test: dieselbe Änderung über altes Modell und neue Seite ergibt bytegleiche `settings.toml` und `state.toml`; unbekannte Einträge bleiben erhalten.
- [ ] Grün, Commit.

### Task 6: Startseite und Spielen
**Files:** Modify `menu/mm_start.cpp`
**Consumes:** Task 1 bis 5, `LauncherModPreparation` aus `recomp-ui`.

- [ ] Eigene Schleife mit eigenem ImGui-Kontext, Start der Eingabe wie im alten Menü: Gamepad zählt erst ab dem ersten Tastendruck.
- [ ] „Spielen“ nutzt `LauncherModPreparation::launch`; dauert es, erscheint ein Balken mit dem Text des Frameworks in unserer Sprache, B bricht ab. Danach BIOS-Prüfung und `launcher_binds_prepare_psx_launch` wie heute.
- [ ] Ohne Disc oder bei offener Ersteinrichtung (`setup_wizard_open`) übernimmt das alte Menü. „Netzwerkspiel“ öffnet die alte Seite; startet dort ein Spiel, wird es durchgereicht.
- [ ] `MMR_ALTES_MENUE=1` und der Rückfall bei einem Fehler. Zeit bis zum ersten Bild gegen heute messen, höchstens 0,3 s mehr.
- [ ] Im echten Programm: starten, spielen, beenden; Bilder; Commit.

### Task 7: Menü im Spiel
**Files:** Create `menu/mm_game.cpp`; Modify `CMakeLists.txt`
**Consumes:** `Menu`, `mm_draw`, `PsxMenuHost`. **Produces:** `PsxMenuProvider` „micro-maniacs“, angemeldet beim Programmstart.

- [ ] `attach` legt einen eigenen ImGui-Kontext an und stellt nach jedem Zeichnen Kontext und GL-Zustand wieder her. `event` läuft auf dem Hauptfaden, `draw` auf dem Grafikfaden: Zeichnen nur aus einer Kopie unter einer Sperre.
- [ ] Öffnen mit F10, Strg+L, Select + linker Stick. Pause über `set_paused`; abgelehnt (Netplay) heißt offen ohne Pause.
- [ ] Seiten: Weiterspielen, Einstellungen, Mods und Cheats, Neu starten (`PSX_MENU_EXIT_RELAUNCH`), Hauptmenü (`PSX_MENU_EXIT_TO_FRONTEND`), Beenden. Die letzten drei verlangen einen zweiten Druck.
- [ ] Für jede Einstellung im laufenden Spiel prüfen, ob sie wirkt und gespeichert wird. Der Host übernimmt sicher Bild und Mods; bei der Lautstärke ist es unklar. Wirkungslose Zeilen weglassen, die übrigen mit „gilt nach Neustart“ kennzeichnen, soweit nötig.
- [ ] Prüfen mit gehaltener Taste, im Rennen, im Spielmenü, in der Kamerafahrt, bei 4:3 und 16:9; Hauptmenü und zurück dreimal. Zwei Spieler im Netzwerk, einer öffnet das Menü: `desync 0`.
- [ ] Bilder je Sekunde mit geschlossenem Menü gegen vorher: kein messbarer Unterschied. Commit.

### Task 8: Figuren von der Disc
**Files:** Create `menu/mm_figure.h`, `menu/mm_figure.cpp`, `menu/tests/test_figure.cpp`
**Produces:** `bool load_figure(const char* disc_path, int index, Figure& out)`; `struct Figure {int w, h; std::vector<uint8_t> rgba; std::string name;}`.

- [ ] Quelle `CHARSEL.MNG` (160 × 104, 256 Farben, siehe `NOTES.md` Zeile 2367). Ergebnis gegen das Python-Werkzeug vergleichen: alle zwölf Figuren bildpunktgleich.
- [ ] Nur lesen, was gebraucht wird, im Hintergrund. Fehlt die Datei, ist sie gekürzt oder das Format unbekannt, bleibt die Kapsel leer. Tests mit künstlichen Daten dafür.
- [ ] Bei jedem Start eine andere Figur; die geheimen erst, wenn sie freigeschaltet sind. Commit.

### Task 9: Eigene Strecken, Mods und Cheats
**Files:** Create `menu/mm_mods.cpp`, `menu/tests/test_mods.cpp`

- [ ] „Eigene Strecken“: ein Schalter je Merkmal der Pakete mit Plugin `mmr.extra.NN`; Fußzeile „n von 32 eingeschaltet“. Erstes Einschalten aktiviert auch `mmr.extra`, sonst fehlt die zweite Seite im Spiel.
- [ ] „Hinzufügen“: Dateiliste mit Gamepad bedienbar, nur `.psxmod`, dann `install_archive`; Fehler auf derselben Seite in Worten.
- [ ] „Editor“ startet den Strecken-Editor; ist er nicht dabei, fehlt der Eintrag.
- [ ] „Mods und Cheats“: unsere Mods mit übersetzten Namen, darunter die übrigen mit ihrem eigenen Namen. Im Netplay gelten die heutigen Regeln.
- [ ] Tests: ein- und ausschalten ergibt dieselbe `state.toml` wie im alten Menü; 0, 1 und 40 Strecken; sehr langer Name. Commit.

### Task 10: Abschluss
**Files:** Modify `TESTS.md`, `NOTES.md`, `README.md`

- [ ] Abschnitt „Menü“ in `TESTS.md`; `NOTES.md` mit Stand und offenen Fragen.
- [ ] Alle Tests, `TESTS.md` A und die betroffenen Teile, ein Netplay-Rennen mit zwei Spielern.
- [ ] Windows: übersetzt der Kreuzbau noch?
- [ ] Eine Schlussprüfung durch einen frischen Prüfer, Funde beheben, Bilder an den Nutzer, Statusbericht. Mergen nur nach seinem OK.
