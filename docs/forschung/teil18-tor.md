# Tor Teil 18: Testordner und Streckenwahl (2026-12-27)

**Bestanden.** Das Spiel läuft aus dem Testordner, das eigene Paket ist geladen (Oval auf RATMAZE1 im Zeitfahren gesehen), Einstellungen gelten.
Nach zwei Läufen (Zeitfahren; VS bis zum Ladebildschirm) sind alle 11985 geprüften Dateien von build-release und saves gleich (zwei defekte Dateien im overlay_toolchain sind nicht lesbar, waren es vorher auch nicht).

- Verweisen: alles andere, auch `cache` (1,4 GB, blieb gleich), `bios`, `assets`, `overlay_toolchain`, `mods/bundled`, `mods/texture-packs`, jedes Paket in `mods/installed`.
- Kopieren: settings.toml, input.ini, keybinds.ini, launcher-window.ini. Selbst schreiben: mods/state.toml.
- Weglassen: psx_last_run_report.json, overlay_captures.json(.d), psx_screenshot.png, saves, peerB, Bauordner und -dateien. Das Spiel legt psx_last_run_report.json selbst im Testordner an.
- Start: `./Micro_Maniacs__Recompiled --no-launcher --game game.toml --disc CUE --memcard-dir <testordner>/karten`, Arbeitsordner = Testordner. Karten card1.mcd, card2.mcd entstehen dort.
- Beide Läufe endeten mit SIGTERM (dbg quit: "emu busy"). Offen: Fenster schließen; Aufgabe 9 prüft es. Start mit Launcher nicht geprüft, wird nicht gebraucht.

## Streckenwahl mit leerer Karte
Alle fünf Vorlagen sind im **Zeitfahren (TIME-TRIAL, TT FREE PLAY)** sofort wählbar, ohne Freigabe-Mod. Im **VS** gibt es nur MICE N EASY.
Raster: Start auf MICE N EASY (ganz unten). Reihen darüber, von unten, links nach rechts:
1 SOAP DODGERS, JET SET GO!, PHOTO FINISH, STRAIGHT N MARROW · 2 BEDSIT BLUES, APIARY JAPERY, HANDYMAN HURDLES, HOOPS-A-DAISY ·
3 BLADE RUNNERS, ALL OVER THE SHOP, PARTY POOPERS, BLUEPRINT SPRINT · 4 RETRO BOOST, HALF PIPE DREAM, CAR N EDGE, DOMESTIC BLISTERS
Tasten: Hauptmenü runter, X; Figur X; „another player?“ X (NO); „TT FREE PLAY“ X; Strecke; X.

## Name und Bild
Namen stehen in Großbuchstaben in SLES_019.21: MICE N EASY Datei 0x541f8 (gefolgt vom Dateinamen RATMAZE1), BLUEPRINT SPRINT 0x53fbc. Bilder und Umriss vermutlich in MANIACS/DATA/TRACKSEL.MNG, Code TRACKSEL.BIN: nicht untersucht.
