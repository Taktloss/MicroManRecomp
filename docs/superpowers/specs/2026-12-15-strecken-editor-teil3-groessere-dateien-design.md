# Strecken-Editor Teil 3a: größere Streckendateien – Design

Stand 2026-12-15. Freigegeben im Gespräch:
- Ziel: größere Dateien zuerst.
- Weg 1: Datei hinter das Disc-Ende, Speichertest zuerst.
- Framework-Erweiterung A: Ein Paket darf eine geprüfte Datei selbst mitbringen.

Übergeordnete Spec: `docs/superpowers/specs/2026-12-14-strecken-editor-design.md`
(Schritt 4: neue Geometrie und Assets, am Ende eine ganz neue Strecke).

## Ziel und Warum

Der Nutzer will eigene Strecken bauen, am Ende ganz neue. Daran scheitert es heute
am Platz:
- Eine geänderte `.GT` darf nicht größer als das Original sein. Die Dateien liegen
  lückenlos auf der Disc, und das Spiel nimmt Ort und Größe aus dem ISO-Verzeichnis.
- Am Dateiende sind nur 108–2008 Bytes frei. Eine neue Wand braucht schon über
  100 Bytes, und die Geometrie steht in zwei MUNG-Einträgen.

Teil 3a macht **größere Streckendateien** möglich und belegt, wie groß sie werden
dürfen. Erst darauf baut der nächste Teil auf: neue Wände, Polygone und Texturen.

## Ziele

1. **Speichergrenze belegen.** Wie groß darf eine `.GT` je Strecke werden, ohne dass
   das Spiel abstürzt oder fremden Speicher überschreibt?
   - Zu prüfen in jedem Modus: Challenge/Einzelspieler, Vs bis zur Höchstzahl und
     Netplay.
   - Ungünstigster Fall sind **8 Spieler** (zwei Multitaps). Das Spiel kann 8, und
     laut NOTES.md läuft das seit 2026-12-13.
   - Das Ergebnis ist eine Zahl in Bytes je Strecke oder eine allgemeine Regel,
     belegt am laufenden Spiel und in NOTES.md eingetragen.
2. **Framework:** Ein Mod-Paket darf eine **geprüfte Datei** (`size` + `sha256`)
   selbst mitbringen. Ein Trusted Plugin liest sie mit
   `psx_mod_current_resource_bytes`.
   - Allgemein gehalten, nicht spielspezifisch.
   - Der Plan-Fingerabdruck deckt die Datei weiter ab.
   - Doku (`docs/MOD_PACKAGES.md`) und Tests im Framework werden angepasst.
3. **Spiel-Plugin** `mods/plugins/mmr_tracks.c`: Es ersetzt eine `.GT` mit
   `psx_mod_replace_disc_file` durch die mitgebrachte Datei.
   - Das Framework schreibt die Sektoren hinter das Disc-Ende und passt den
     Verzeichniseintrag an.
4. **`pack`:** Eine Strecke, die größer als das Original ist, wird bis zur belegten
   Grenze angenommen und als Plugin-Paket gebaut.
   - Darüber gibt es eine verständliche deutsche Meldung („Strecke ist 12 KB zu
     groß, Grenze …“), nie einen kaputten Mod.
   - Strecken bis zur Originalgröße bleiben beim belegten Overlay-Weg aus Teil 1/2.
5. **Belegen im Spiel:** Eine vergrößerte Strecke lädt, fährt sich und läuft im
   Netplay ohne Desync.
   - Ein Marker in den Zusatzbytes ist per `read_ram` im Speicher nachgewiesen,
     sofern das Spiel die ganze Datei lädt.

## Nicht-Ziele

- Neue Geometrie, Wände oder Texturen. Das kommt im nächsten Teil auf dieser Grundlage.
- Den Editor (`trackdir`, Blender) auf größere Strecken umbauen. Er bleibt so, wie er
  ist. Nur `pack`/`build` lassen die größere Datei durch.
- `.TT`-Dateien und andere Disc-Dateien.
- 8 MB Hauptspeicher (`psx_mod_set_main_ram_8mb`).
  - Er ist nur ein möglicher Ausweg, falls die Grenze zu klein ist.
  - Er wird untersucht und notiert, aber nicht eingebaut. Ihn einzuschalten wäre
    eine eigene Entscheidung des Nutzers.

## Anti-Ziele (wäre ein Fehlschlag, auch wenn es technisch läuft)

- Eine Grenze, die nur geschätzt ist. Sie muss im laufenden Spiel belegt sein, auch
  im Vs mit den meisten Spielern.
- Ein Mod, der nur auf dem eigenen Rechner gleich gebaut wird oder im Netplay
  desynct.
- Spielspezifischer Code im Framework.
- Ein Hack über fremde Disc-Sektoren, etwa Videos.
- Ein Weg, bei dem der Spieler im Launcher eine Datei auswählen muss.

## Rahmenbedingungen

- **Framework-Änderung** nur für Ziel 2, vom Nutzer freigegeben (2026-12-15).
  - Allgemein formulieren und psxrecomp CLAUDE.md beachten: keine Stubs, kein
    printf/Logging, Tests.
  - Im Submodul auf eigenem Branch, wie bisher bei Framework-Änderungen.
- **Netplay-Grundsatz.** Die Strecke berührt die Spiellogik.
  - Das Plugin braucht deshalb keine `netplay`-Klasse: Der Host-Plan gilt für alle
    (`game.toml [netplay] content_negotiation = true`).
  - Der Mod muss weiter deterministisch und bytegleich gebaut werden.
- Keine Spieldaten committen. Die vergrößerten Testdateien liegen nur lokal
  (Scratch, `build-release/mods/installed/`).
- Nicht raten. Unklares kommt in NOTES.md unter „Offene Fragen“.

## Wege (abgewogen)

1. **Datei hinter das Disc-Ende (gewählt).**
   - Speichertest zuerst, dann Framework-Erweiterung, Plugin und `pack`.
   - Das Framework bringt `psx_mod_replace_disc_file` schon mit. Diese Funktion löst
     Verzeichnis-Patch und LBA-Reihenfolge auch bei mehreren Mods.
2. **Platz in der Datei schaffen**, etwa die zwei MUNG-Einträge teilen lassen.
   - Verworfen: Wann das Spiel welchen Eintrag lädt, ist unbekannt.
   - Der Gewinn ist ungewiss, das Risiko hoch.
   - Bleibt Plan B, falls die Speichergrenze praktisch null ist.
3. **Fremde Disc-Sektoren nutzen.** Verworfen als Hack.

Zur Herkunft der Bytes (für Weg 1):
- **A (gewählt):** Das Paket bringt die geprüfte Datei selbst mit.
- **B:** Der Spieler wählt sie im Launcher aus. Verworfen als umständlich, gerade
  im Netplay.

## Vom Nutzer entschieden

- Reihenfolge: Speichertest vor allem anderen.
- Framework-Erweiterung A ist erlaubt.
- Weitere **allgemeine** Framework-Korrekturen, die sich beim Bauen als nötig zeigen,
  sind erlaubt (2026-12-15). Beispiel: Plugin-Aktivierung im Netplay mit
  `content_negotiation`.
  - Sie kommen auf denselben Submodul-Branch, ohne Spielbezug.
  - Bericht danach.
- Haltegrenze nach dem Speichertest: 32 KB über dem Original.

## Ablauf (jeder Schritt mit Belegen in NOTES.md)

1. **Speichertest.**
   - Statisch:
     - Lade-Weg `0x80028D90` → `0x8002BF70(pfad, 0, 0x8006512C, modus)`,
       Modus 3 = gestreamt.
     - Wohin wird die `.GT` geladen? Woher kommt die Größe des Puffers?
     - Liest das Spiel die ganze Datei, wird sie beim Laden umgebaut, und was liegt
       dahinter?
   - Im Spiel (Debug-Server):
     - Heap bzw. Puffer und freien Platz in jedem Modus messen, auch Vs mit 8 Spielern.
   - Ergebnis:
     - die Grenze, mit Beleg;
     - was jenseits der Grenze passiert;
     - ob 8 MB etwas brächten (nur notieren).
   - **Reihenfolge der Messung** (Nutzer, 2026-12-15):
     1. Zuerst Einzelspieler, der günstigste Fall. Hier werden Ladepuffer und Grenze
        gefunden. Liegt schon diese Grenze unter 32 KB, folgt sofort der Halt.
     2. Dann Vs bis 8 Spieler, dann Netplay.
     - Ist der Puffer laut Analyse unabhängig von der Spielerzahl, reicht dort je ein
       Kontrolllauf.
   - **Halt:** Erlaubt die Grenze im ungünstigsten Modus weniger als **32 KB** über
     der Originalgröße, gibt es einen Statusbericht. Der Nutzer entscheidet dann vor dem
     Weiterbauen über Plan B, 8 MB oder trotzdem weiter.
2. **Framework-Erweiterung** (Ziel 2), mit Tests im Submodul.
3. **Plugin und `pack`** (Ziele 3 und 4), mit Python-Tests.
4. **Belegen im Spiel** (Ziel 5):
   - knapp unter der Grenze offline;
   - im Vs mit der höchsten Spielerzahl;
   - im Netplay mit 2 Peers, Desync 0;
   - Gegenprobe über der Grenze: `pack` lehnt ab.
5. **Abschluss:** Doku (`docs/strecken-editor.md`, „Grenzen“), NOTES.md und
   Statusbericht.

## Entscheidungen des Designers (vom Nutzer prüfbar)

- **Beleg im Entwicklungs-Build.** Das Plugin ist fest ins Spiel gelinkt, also läuft
  ein vergrößerter Mod nur mit einem neuen Spiel-Build. Jeder Netplay-Peer braucht
  denselben Build.
  - Der Beleg läuft im lokalen Build.
  - Ein neues Release-Kit gehört nicht zu Teil 3a; es entsteht wie bisher lokal.
  - Die Anleitung nennt die Build-Voraussetzung.
- **Overlay-Mod und Plugin-Mod für dieselbe Strecke.** Beide Wege bleiben.
  - Sind beide eingeschaltet, gewinnt das Plugin: Der Verzeichniseintrag zeigt auf
    die neuen Sektoren, das Overlay auf den alten wird nie gelesen.
  - Das ist deterministisch, weil alle Peers denselben Plan haben.
  - Die Anleitung weist darauf hin. `pack` erkennt es nicht.

## Was dem Umsetzer überlassen ist

- Wie die Framework-Erweiterung im Detail aussieht.
  - Laut Code (`mod_packages.cpp`, Resource-Parser) ist `default` zusammen mit
    `size`/`sha256` bei `format = "file"` womöglich schon erlaubt; die Doku verbietet
    es.
  - Zuerst prüfen, was wirklich fehlt (Parser, Auflösung, Doku), und nur das
    Nötige ändern.
  - Die Datei soll im Launcher nicht als Auswahl erscheinen (`hidden`) und auch
    ohne Spielerwahl gelten.
- Plugin-IDs:
  - Vorschlag: eine ID je Strecke (`mmr.track.<NAME>`). Dann scheitern zwei Mods für
    dieselbe Strecke schon beim Auflösen, statt sich still zu überlagern.
  - IDs je Feature sind eindeutig, das verlangt das Framework.
- Wie die Testdatei vergrößert wird, etwa Füllbytes mit Marker am Ende. Der Test muss
  zeigen, dass das Spiel die zusätzlichen Bytes wirklich liest.
- Ob die Grenze eine Zahl je Strecke ist (Tabelle in `pack`) oder eine allgemeine.
