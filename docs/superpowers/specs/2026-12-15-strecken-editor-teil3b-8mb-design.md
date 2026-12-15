# Strecken-Editor Teil 3b: größere Strecken mit 8 MB RAM

Stand: Entwurf 2026-12-15, nach Spike. Baut auf Teil 3a auf
(`2026-12-15-strecken-editor-teil3-groessere-dateien-design.md`).

## Wozu

Mit 2 MB RAM bleibt für vergrößerte Strecken oft wenig oder gar kein Platz: Drei Strecken
dürfen gar nicht wachsen, 19 haben weniger als 32 KB (`tools/mmtrack/limits.py`). Mit
8 MB RAM soll jede Strecke deutlich wachsen dürfen, ohne dass Spieler ohne solche Mods etwas
davon merken.

## Ziele

- Eine Strecke, die über die 2-MB-Grenze wächst, läuft mit 8 MB RAM: Einzelspiel, Vs bis 8,
  Netplay.
- 8 MB gilt **nur bei Bedarf** (Nutzerentscheidung): Das Streckenpaket verlangt es. Ohne
  solche Pakete bleibt alles beim Original-Speicher, auch im Netplay.
- `pack` entscheidet selbst: bis zur 2-MB-Grenze wie in Teil 3a, darüber 8-MB-Paket, über der
  8-MB-Grenze verständlicher Fehler.

## Nicht-Ziele

- 8 MB immer an.
- Editor (`build`, Blender) ändern; er erzeugt weiterhin keine größeren Strecken.
- Andere Speichernutzer des Spiels (libc-Heap, VRAM, SPU) vergrößern.

## Ansatz (gewählt)

Ein Instruktions-Hook verlegt beim Start Heap-Ende und Stack in die oberen 6 MB; das
Framework-Paket `psx.enhancement.8mb-ram` schaltet die 8-MB-Speicherkarte. Verworfen:
8 MB immer an (größere Netplay-Zustände für alle, ohne Nutzen ohne Mod); Allocator per
Speicheradress-Hook umlenken (mehr Stellen, gleiche Wirkung).

## Entwurf

- **Plugin `mmr.ram8.heap`** (`mods/plugins/mmr_ram8.c`, fest ins Spiel gebaut):
  Instruktions-Hook vor `0x80050EEC` (Startcode, beide Pfade nach dem Setzen von `$sp`
  vereint; `game.toml` `[recompiler] mod_instruction_sites`). Nur wenn 8 MB aktiv:
  `$sp` 0x801FFFF0 → 0x807FFFF0, Heap-Ende-Wort `0x80050ECC` 0x801FFF00 → 0x807FFF00.
  Ohne 8 MB tut es nichts.
- **Paket `mmr.ram8`** (preloaded, verstecktes Feature `heap8`, Plugin oben, `[[requirement]]`
  auf `psx.enhancement.8mb-ram/8mb-ram`).
- **Streckenpaket über der 2-MB-Grenze:** wie das Plugin-Paket aus Teil 3a, zusätzlich
  `[[requirement]]` auf `mmr.ram8/heap8`. Der Launcher zeigt, dass es 8 MB braucht.
- **Grenze 8 MB:** Heap-Ende und Stack wandern um genau 0x600000. Grenze =
  frei(2 MB, gemessen) + 6 291 456 − Figuren-Aufschlag − Lage − 16 KB Reserve
  (`limits.py`, neue Funktion neben `max_data_growth`).
- **Netplay:** Die Anforderung steht im Plan des Hosts und gilt für alle; Peers ohne Paket
  werden wie in Teil 3a abgewiesen. Spielstände merken sich die RAM-Größe (Framework).
- **Anleitung:** Abschnitt „Größere Strecken“ um 8 MB ergänzen.

## Belege aus dem Spike (2026-12-15)

- Hook greift (`mmr_ram8.applied`), Heap-Ende 0x807FFF00.
- Mice N Easy mit +1 500 000 Bytes Datenblock (Datei 3,4 MB), Block reicht über 2 MB hinaus,
  Marker am Blockende im RAM; Einzelspiel: Runde gefahren, stabil, 5,1 MB frei.
- 8 Peers (Delay-Sync), schwerste Figurenwahl: 50 Ticks/s, desync 0, frei 5 086 828
  (Modell: 325 552 + 6 291 456 − 1 500 000 − 30 308 = 5 086 700, +128 wie in Teil 3a).
- 2 Peers mit Rollback, getrennt gebaute bytegleiche Pakete: 50 Ticks/s, desync 0, Marker
  auf beiden Peers.

## Offen / Risiken

- Rollback-Kosten über echtes Netz: lokal gab es kaum Resimulationen; 4× größere Zustände
  sind nicht unter Last gemessen.
- Spiegelung: Menüs, Rennen, Vs 8 und Rollback liefen ohne Auffälligkeit; ein Lesezugriff,
  der auf 2-MB-Spiegelung baut, ist nicht ausgeschlossen. `0x80050F48` rechnet die Größe des
  libc-Heaps mit 2 MB; ob der benutzt wird, ist offen.

## Dem Bauenden überlassen

Testaufbau, genaue Meldungstexte, Reihenfolge der Belege.
