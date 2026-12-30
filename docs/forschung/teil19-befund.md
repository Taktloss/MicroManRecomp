# Name, Bild, Umriss in der Streckenwahl (2026-12-27, im Spiel belegt)
- Tabelle in SLES_019.21 ab 0x8006581c: 41 x {Zeiger Name, Zeiger Dateiname, u32}; Datei = Adresse - 0x80010000 + 0x800. RATMAZE1 = Nr. 32 (0x8006599c).
- Dateiname steht direkt hinter dem Namen. Beide zusammen neu gepackt + Zeiger des Dateinamens verschoben: 14 Zeichen bei RATMAZE1 (Laden geht, belegt);
  gerechnet SLICDICE 18, TOYSWEEP 22, DIY 19, SK8BOARD 18. Laengster Originalname 19.
- MANIACS/DATA/TRACKSEL.MNG, Datenblock: ab 0x25f8 Kopf {1, 41, 0x9674}, dann 41 x {"SPL\0", 0, u32 Anzahl, u32 16, Anzahl x 4 s16}: Umriss, Mitte 0, Radius bis ~8150.
- Ab 0xbc6c Kopf {2, 1, 0x1315c}, dann 41 x {u32 Laenge, MDEC-Bild v3}: 128 x 64, 32 Makrobloecke spaltenweise. Decoder/Encoder: bs.py, spike.py (nur numpy/PIL).
- Probe: Name, Bild (q 8, 1888 Bytes) und Umriss (45 Punkte) per [[patch]] main_exe und [[overlay]] disc_user; Wahl und Ladebild zeigen alles.
- Offen: Nachbarplaetze (SLICDICE/TOYSWEEP) teilen sich Sektoren, zwei Pakete zugleich nicht probiert; Zeichensatz (Umlaute vermutlich keine).
- Zeichen der Menueschrift (im Spiel gezaehlt): A-Z 0-9 Leerzeichen ! " - . / : ? ; kein Komma, Apostroph, &, +, _, Kleinbuchstaben. Breiten: menu.WIDTHS. Breitester Originalname 182 Punkte (YELLOW BONUS TRACK), ab etwa 194 laeuft er links aus dem Bild. TOYSWEEP haette Platz fuer 22 Zeichen.
- Umrisse sind OFFENE Ringe (letzter Punkt != erster); das Spiel zeichnet die beiden Enden nicht (Luecke von 3 Teilstuecken). Letzte 3 Punkte = erste 3: Ring ganz geschlossen (im RAM belegt).
- Im Spiel (5 Pakete zugleich, Geheimoption alle Strecken): alle 5 Vorlagen zeigen Eigenes, Nachbarn SLICDICE/TOYSWEEP zugleich, uebrige 36 original.
