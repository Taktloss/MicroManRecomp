# Teil 13 – Versuche im Spiel (Böden/Rampen und Oberflächen), 2026-12-22

Grundlage: `.superpowers/research/teil13-boeden.md` (E1–E10) und `teil13-oberflaechen.md` (Exp. 1–7).
Alles auf RATMAZE1 (PAL SLES-01921), Sektion 1, Einzelrennen offscreen, Figur fährt mit Gas geradeaus
in +x bei y ≈ 9991 (Start x ≈ 9450, Endwand x ≈ 15110, Boden = Typ-3-Ebene z = −4194; kleiner z = höher).
Nichts eingecheckt, keine getrackte Datei geändert, nichts in `psxrecomp/`/`recomp-ui/` angefasst.
`build-release/mods/state.toml` gesichert und wiederhergestellt (identisch), alle `t13.*`-Mods entfernt,
nur selbst gestartete Spiele beendet.

## Werkzeuge (Wegwerf, `.superpowers/research/teil13-versuche/`, per `.git/info/exclude` ignoriert)

- `common.py`: Original-RATMAZE1.GT von der Disc, Polygone (Art 4 Viereck / Art 0 Dreieck, Vorlage = erstes
  Original-Polygon der Art, Oberflächenfeld `+0x1E` = `0xC000 | B<<6 | A`), Träger-Liste über
  `insert.add_polys` (unsichtbar), Objekt wie `objects.add_box`, aber Baum an `+0x3C`:
  - Deckel = Original-Vorlage (CONSOLE S1 O9): Viereck v0 (x0,y0) v1 (x1,y0) v2 (x0,y1) v3 (x1,y1),
    Knoten `(i,0x144,−1,1) (i,0x45,−1,2) (i,0x46,−1,3) (i,0x16F,−1,i)`, Rechteck z-min = Deckel, z-max = Boden.
  - Rampe = Original-Vorlage BARBEQUE S0 O6 (2 Dreiecke, 5 Knoten `0x181/0x104/0x2E/0x104/0x2E`).
  - `save()` schreibt Chunk 0 (und ggf. Chunk 14, Sektionsecken) in beide MUNG-Einträge und packt mit
    `python3 -m tools.mmtrack pack` (Paket `t13.<name>`).
- `gen.py <varianten>`, `run.sh` (Mod installieren, Spiel, Menüweg wie `t10run.sh`), `m13.py` (Fahrer
  finden, Gas halten, alle ~40 ms Felder mitschreiben, Screenshots), `tele.py` (Teleport per
  pause/write_ram/continue), `c14patch.py` (Chunk 14 im RAM), `np13.sh`/`npdrive.py` (2 Peers),
  `summ.py`/`speed.py` (Auswertung). Logs `logs/*.json`, Bilder `shots/*.png`, Bauten `gt/*.GT`.

**Fahrer-Struktur (belegt):** Fahrer = Slot-Tripel − `0x41C` (Einzelrennen: Fahrer `0x80169B30`, Slot
`0x80169F4C`; ohne Mod mal `0x801690E0`). Physikposition s32 `+0x184/+0x188/+0x18C` = Welt × 32 (gefunden
per RAM-Suche; Slot-s16 = Kopie). `+0x1F4` = Bodenpolygon (0 auf der Typ-3-Ebene), `+0x374..+0x377` = A,
B, B2, B3 wie in der Oberflächen-Recherche. Im Zweikampf (Netplay) liegen die zwei Fahrer anders
(`0x8011E46C`/`0x8012F4D8` = `+0x184`), nicht im 0xC38-Raster.

## Ergebnisse Böden (13a)

| Versuch | Aufbau | Ergebnis | Status |
|---|---|---|---|
| E1a | Deckel 1000×1000, 60 hoch, x 11500–12500 | Bei x 11533 z −4194 → −4254 in einem Bild, `+0x1F4` = neues Polygon (`0x8018F510`), B = 0 (aus dem Polygon), Tempo unverändert (vmax 1883 vs 1893). Ab x 12546 `+0x1F4` = 0, fällt in 3 Bildern auf −4194 (x 12838). | **belegt** (`logs/e1a.json`) |
| E1b | dasselbe, 300 hoch | Figur hält an der Kante: x ≈ 11487–11498 (Kante 11500), wippt dort, z bleibt −4194. Kein `+0x40`-Baum nötig – die Deckelkante wirkt als Wand. | **belegt** |
| E1c | Stufe 75 (x 11000–12000), dahinter +90 (12000–13000, gesamt 165) | 75 erklommen (z −4269 ab x 11117), an der 90er-Kante Halt bei x 11984–11997. Schwelle liegt zwischen 75 und 90 → passt zu −80 im Code. | **belegt** (Wert 80 selbst: Code) |
| E2 | Rampe 2 Dreiecke x 11000→13000, z −4194→−4794 (16,7°), dahinter Deckel 600 hoch bis 14000 | z steigt linear (x 11047 → −4207, 11512 → −4340, 11994 → −4478; Soll −4348 bei 11512), Wechsel aufs zweite Dreieck an der Diagonale (x ≈ 12018 bei y 9991; `+0x1F4` `…510` → `…530`). Oben kurzer Hüpfer (bis −4826, 32 über Plateau, x 13054–13409 ohne Boden), dann Plateau −4794, Kante 14000 → Fall auf −4194. Tempo bleibt ≈ 1880. | **belegt** |
| E4n | Deckel 2500 hoch (x 11500–12500) und 3000 hoch (13000–14000), Ecken unverändert; Teleport darüber | 2500 (z −6694): Figur landet und bleibt. 3000 (z −7194): Figur fällt **durch**, wird bei z ≈ −6908…−6944 wieder auf −7194 gehoben und fällt erneut – Endlosschleife („Hüpfen“), Bild `shots/e4n_t1.png`. | **belegt** |
| E4y | dasselbe, Sektion-1-Ecken 0–3 z = −7494 (statt −4948) | 3000 hoch: landet (z −7194) und bleibt; 2500 ebenso. | **belegt** |
| E6 | Ziel-Deckel (60) als erstes Objekt, dahinter 40 Attrappen-Deckel, deren Rechteck das Ziel deckt (Polygon weit weg → nur freie Treffer) | Ziel wirkt unverändert (z −4254 ab x 11543, Abfall ab 12555). 41 überlappende Objekte an einem Punkt, das zuletzt geprüfte geht noch. | **belegt**: keine globale 34er-Grenze; Zählung je Objekt (Code). Dass die freien Treffer der Attrappen mitzählen würden: Vermutung (Code-Lesung) |

Folgerungen für 13a:
- Die Original-Deckel-Vorlage funktioniert 1:1 als neuer befahrbarer Boden (Typ 1, nur `+0x3C`), auch
  als unsichtbare Trägerliste. Keine Normale nötig (Höhe aus v0–v2).
- Stufenregel: Kanten bis 75 werden überfahren, ab 90 sind sie Wand → Editor: Stufen ≤ 75 erlauben (Rampenfuß
  bündig), höhere Kanten sind automatisch Wände, ohne eigenen `+0x40`-Baum.
- Rampen aus 2 Dreiecken nach BARBEQUE-Vorlage gehen; am oberen Knick hebt die Figur kurz ab (≈ 30 bei
  16,7°) – harmlos, für steile Rampen aber zu bedenken.
- **Sektionsecken mitziehen ist Pflicht** über ≈ 2714 (= `+0x60` − 1960 relativ zum Boden): sonst Fehlverhalten.
  Es reicht, die z der oberen Ecken anzupassen (E4y). Formel belegt: Grenze = Ecke-z − 1960.
- Die 34er-Treffergrenze begrenzt nicht die Anzahl Böden/Wände an einer Stelle (NOTES Teil 4 korrigieren).

## Ergebnisse Oberflächen (13b)

| Versuch | Aufbau | Ergebnis | Status |
|---|---|---|---|
| Exp. 3, A = 45 (Schanze) | Deckel 30 hoch, Viereck mit A = 45 in `+0x1E` | Beim Auffahren A = 45, `+0x35C` = −925 bei Tempo 1850 (genau −v/2), Sprung bis 121 über Boden, Landung ≈ 700 weiter (zweiter Lauf: −866 bei v 1732). `+0x35C` bleibt danach stehen (Startwert, keine laufende Geschwindigkeit). | **belegt** |
| Exp. 3, A = 35 (Feder) | Deckel 30 hoch, A = 35; zweiter Lauf: Feder hinter einer Schanze (Landung darauf) | A = 35 wird gelesen (`+0x374` = 35), aber **kein** Sprung, `+0x35C` unverändert. `+0x31C` hat nur 0x08, nie 0x80 gesetzt (Bedingung `(+0x31C & 0x88) == 0x88`). | **belegt** (wirkt nicht beim Fahren); was Bit 0x80 setzt: **offen** |
| Exp. 3, A = 1 (tödlich) | Deckel 30 hoch, A = 1 | `+0x31C` |= 0x8000, dann 0x1000000; Tempo fällt, Figur verschwindet (Bild `shots/surf_3.png`: Figur aufgelöst, Porträt grau), ≈ 1 s später Neustart an anderer Stelle (14117, 9369) mit Tempo 0. `+0x3B4` = 0 (= Code 0, vom Ausgangswert nicht unterscheidbar). | **belegt** (Ausscheiden + Neustart) |
| Exp. 4, B = 2 auf „Schlamm“ | Chunk-14-Eintrag 2 Byte 12–15 = `50 38 28 02`, Deckel mit B = 2 | B = 2 aus dem Viereck gelesen; `+0x377` = 2 bleibt nach dem Verlassen ≈ 3,6 s (Bild 3937–4116) und `+0x320` Bit 9 wird gesetzt. **Spuren im Bild nicht zu sehen** (Vergleich `shots/cmp_mud_vs_e1a.png`, gleiche Rennzeit 05.24). | Lesen/Nachwirken **belegt**; sichtbare Spur: **nicht belegt** (Vermutung: Figur/Fahrzeug oder nur auf gezeichneten Polygonen) |
| Exp. 2, Byte 6 = 0x40 (RAM) | alle 3 Einträge von Chunk 14 | `+0x128` 229 → 114, `+0x144` 122 → 61 (Faktor b/128). Beschleunigung (Bilder v 300→1800: 80 vs 79) und Höchsttempo (1888 vs 1893), Zeit 10000→14000 (123,6 vs 125,4 Bilder) **unverändert**. | Faktor **belegt**; Bedeutung (Lenkung/Grip?) **Vermutung** |
| Exp. 2, Byte 7 = 0xC0 (RAM) | dito | `+0x114` 1920 → 960 (Faktor (256−b)/128), Höchsttempo 1893 → 953, Zeit 10000→14000 219 statt 125 Bilder. | **belegt: Byte 7 = Höchsttempo-Faktor** |

Folgerungen für 13b:
- Das Oberflächenfeld liegt auch bei Vierecken an `+0x1E` (Pad von v3): A = 45/35/1 und B = 2 auf Art-4-
  Vierecken wurden gelesen → **belegt**. `gt.Poly.surface_flags` muss für Vierecke auf `+0x1E` umgestellt werden.
- Freigeben: A = 0, A = 45/46/47 (Schanze; 45 belegt), A = 1 (tödlich; belegt). A = 35 (Feder) nicht anbieten,
  solange unklar ist, wann Bit 0x80 von `+0x31C` gesetzt wird. Übrige tödliche Codes (15/51/53/…) nur mit
  Gegentest.
- B: Wahl aus den Chunk-14-Einträgen der Grundstrecke; neue Einträge sind möglich (Chunk 14 im Paket ändern
  ging, Lesen belegt). Byte 7 = Tempo belegt, Byte 6 = Faktor auf `+0x128/+0x144` ohne Wirkung geradeaus.
- Auf Typ-3-Ebenen (RATMAZE1-Boden) kommen A/B nicht aus Polygonen (`+0x1F4` = 0) → Oberfläche nur auf
  Polygonböden (Deckel/Rampen aus 13a) oder über Raster (späterer Teil).

## Netplay

`np13.sh`: 2 Peers (Host-Hub, beide aus `build-release`), Zweikampf RATMAZE1 mit Paket `t13.np`
(Schlamm B = 2, Rampe 450 + Plateau, Schanze A = 45, tödlich A = 1, je über y 8800–10900). Beide Figuren:
Schlamm (z −4224), Rampe linear bis −4644, Plateau, Schanze, Ausscheiden auf A = 1 und Neustart bei
(13784, 9655)/(13950, 9739) – auf beiden Peers gleich (31 von 45 Abtastungen am selben vblank-Zähler
bytegleich, Rest Lesezeitpunkt). `netplay_status` beider Peers: Tick 6734/6735, `desync 0`, `core_desync 0`,
`core_mismatch_ticks 0`, `stall ok`. **belegt**. Bilder `shots/np_start0.png`, `np_race0/1.png`.

## Offen

- Was setzt Bit 0x80 in `+0x31C` (Feder A = 33/34/35)? Kandidaten: bestimmte Figur/Fahrzeugart oder Zustand.
- Sichtbare Schlammspur (Chunk-14 Byte 15): nicht gesehen; Test mit anderer Figur oder auf einem gezeichneten
  Polygon nötig.
- Byte 6: welche Fahrgröße (Lenkung? Grip?) – Kurventest offen.
- Teleport-Hüpfen bei E4n zeigt, wie der Vorfilter versagt; wie das bei normaler Fahrt (Rampe über die Grenze)
  aussieht, nicht gefahren.
- KI auf Rampen (E7), grid2-Rand (E5), Chunk-11-Rücksetzpunkt (E10), Typ-3-Rampe (E3) und 8 Peers: nicht
  ausgeführt (Kernfragen beantwortet).
- Ob sichtbare (in Rasterzellen eingehängte) Deckel genauso wirken: nicht gefahren; für Wände in Teil 5 belegt,
  gleicher Baum-Mechanismus (Vermutung: ja).

## Empfehlung Umfang Teil 13

- **13a (Kern):** waagrechte Plateaus und Rampen als Typ-1-Objekte mit `+0x3C`-Baum nach Original-Vorlagen
  (Viereck-Kette, 2-Dreiecks-BSP), sichtbar über `add_to_cell` + unsichtbare Variante; Rechteck z-min = höchste
  Stelle, z-max = Boden; Sektionsecken automatisch anheben, wenn Höhe > Ecke − 1960 + Reserve; Prüfung
  Stufe ≤ 75 am Rampenfuß (sonst Meldung „wirkt als Wand“). Werkzeugkette (Start, Linie, Hindernisse) für
  Polygonböden erst in einem Folgeteil.
- **13b (klein, mitnehmen):** je Fläche `surface: {special, material}` → `+0x1E`; Auswahl special = 0, 45/46/47,
  1; material < Chunk-14-Anzahl erzwingen. `surface_flags`-Offset für Vierecke korrigieren. Federn, neue
  Materialien und Raster-Oberflächen später.
