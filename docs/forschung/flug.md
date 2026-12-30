# Fliegen auf FLYONBEE (Bienen-Strecke)

Stand 24.12.2026. Nur Untersuchung, nichts umgesetzt. Skripte, Logs, Bilder: `flug/`. Kleineres z = höher.
Kennzeichnung: **belegt** (gemessen oder Code gelesen und gemessen), **gerechnet** (aus dem Code), **vermutet**.

## Kurz
Das Spiel hält die Höhe selbst, kein Knopf ändert sie. Es misst die Höhe über dem Boden darunter und regelt auf
etwa 1060 bis 1740 darüber (im Mittel gut 1400). Die Fahrlinie spielt für die Höhe keine Rolle. Eigene Böden
aus dem Editor tragen die Biene, aber nur mit `material` ungleich 0.

## 1. Steuerung (belegt, `logs/fly_tasten.json`, `logs/lang_*.json`)
- Im Stand: alle Tasten einzeln je 2 s (Hoch, Runter, X, Quadrat, Dreieck, Kreis, L1, R1, L2, R2, Links, Rechts).
  Mittlere Höhe 1208 bis 1342, ohne Taste 1225 bis 1338: Streuung, kein Einfluss. Nachmessung je 12 s:
  ohne 1232 und 1211, Hoch 1215, Runter 1206.
- X = Gas (Spitze 2836), Links/Rechts = Drehen. Eine Runde (rund 41 s) geht nur mit Gas und Lenken.
- Hoch/Runter wurde nicht zusammen mit Gas gemessen.

## 2. Höhenregler (Code belegt, `0x80097748…0x80097894`, Ende `0x800981D8`)
Je Bild, Fahrer `+0x1DC` = vz (positiv = abwärts), `+0x1B0` = Höhe über dem Boden:
    schub = min(Höhe − 2048 + Welle(x, y), 1024)
    vz = (vz + schub + Zufall 0…614) · 0xDC2/0x1000 (0,86)
- Welle = (|x·32 mod 65536 − 32768| + |y·32 mod 65536 − 32768|) / 96, also 0…682, Periode 2048 in x und y.
- Gleichgewicht (gerechnet) = 1741 − Welle = 1059…1741. Gemessen über 2799 Bilder: Mittel 1448, Median 1423,
  Abweichung von der Formel im Mittel 21 (Streuung 294, Nachlauf an Hängen).
- z ändert sich je Bild um vz · 0,02 (gemessen).
- Reaktion: aus 110 bzw. 300 über Boden in etwa 0,5 s oben, aus 3000 in etwa 0,5 s unten, nach rund 1 s ruhig.
- Boden oder Fahrlinie? Boden. Auf der Runde folgt z dem Boden (Boden 0 bis −8371, z −1066 bis −9838) und liegt
  fernab der Linie genauso darüber (z. B. 14 000 neben der Linie bei Knoten 23: 1253 bis 1723).
- Untergrenze: keine eigene, nur der Boden. Obergrenze: Böden werden nur bis etwa 1960 über der Oberkante ihrer
  Sektion geprüft (`0x80088ED0…`). Darüber bleibt `+0x1B0` auf dem letzten Wert stehen: bei −8100 abgesetzt
  (alter Wert 1289) schwebte die Figur 6 s auf der Stelle. Im normalen Rennen nicht beobachtet.

## 3. Tiefe Stellen und Streckenrand (belegt, `ab.py`)
- Die 7330 tiefe Stelle zwischen Knoten 23 und 24 gibt es für das Spiel nicht. Bei y 22400…21200 liegt ein steiler
  Boden (gemessen −5475 auf −3862 über 891, rund 61 Grad); unser Werkzeug zählt ihn als Wand und meldet
  darunter z 0. Die Biene sinkt am Hang mit, die Höhe über Boden steigt kurz auf 2662.
- Einzelne Bilder lesen an Nähten den Grundboden (Höhe 6230 bis 9198); wegen der Schubgrenze ohne sichtbare Folge.
- Weit neben der Strecke fliegt man normal weiter. Westrand (x 8): Wand, Tempo fällt auf 333, kein Ausscheiden.
- Osten bei Knoten 24 (x 23526): Untergrund A = 1 scheidet aus, obwohl der Boden 1719 tiefer liegt.
  Das passt zum Code: Typ 1 und 8 brauchen dafür keinen Bodenkontakt. Zurückgesetzt nach rund 1,1 s auf der
  Linie in der Luft (1280 über Boden), 1 s später geht es weiter.

## 4. Wände, Überhänge, Bodenkontakt
- Belegt: Das Spiel löscht im Flugzweig jedes Bild das Kontaktbit (`0x80097758`). In normaler Fahrt nie Kontakt.
- Belegt: Wand bei x 4437 (Knoten 11): Tempo 2836 auf rund 700, die Biene rutscht seitlich entlang, kein Ausscheiden.
- Belegt mit eigener Platte (oben −1500, unten −1400, `logs/plattem.txt`): von unten stößt sie an und bleibt bei
  z um −1145 darunter; gegen die Kante prallt sie ab. Mit viel Schwung (aus z −500) kam sie durch die Platte nach oben.
- Belegt: Direkt am Boden abgesetzt steigt sie sofort wieder. Kein Schaden.
- Offen: Überhänge des Originals. Zwei Proben bei (6600,19200) und (5700,18600) klebten an der Fläche z −3311 fest;
  die Stellen liegen abseits, die Figur war per RAM versetzt.

## 5. Woran erkennt das Spiel „hier wird geflogen“ (belegt)
Am oberen Halbbyte der Flags in der Streckentabelle `0x8006581C` (12 Byte je Strecke, Flags bei +8):
- FLYONBEE 0x12, JETSKI 0x42, RAMPSTEP und TURBOTUR 0x32. Unteres Halbbyte (2) = Figurendatei RIDE.GC.
  Nur FLYONBEE hat oben eine 1.
- Weg: `0x8002F774` liest das Halbbyte; ein Overlay ruft es bei `0x800C1F30` auf und maskiert danach Bits 5–8 (`0x800C1F8C`; Zuordnung nicht Zeile für Zeile gelesen), Ziel `0x80065A18` (im RAM gemessen);
  `0x80035994` legt sie je Fahrer nach `+0x17C`. Die Bewegung verzweigt bei `0x80097740` (Wert 1 = Fliegen).
- Gegenprobe, nur dieses Byte im RAM geändert: JETSKI mit 0x12 fliegt (Kontakt 0 %, Höhe 1135 bis 1742);
  JETSKI unverändert: Typ 4, Kontakt 87 %. FLYONBEE mit 0x42 fährt am Boden (Kontakt 94 %).
- Es steht nicht in der .GT. Ein Streckenpaket kann es also nicht ändern: Eigene Flugstrecken gehen nur auf dem
  Platz von FLYONBEE, oder das Flag müsste extra gesetzt werden.

## 6. Flug-Relief und eigene Böden (belegt)
- FLYONBEE hat vier Objekte Typ 7 (Sektionen 8 bis 11, 314 Dreiecke, Raster 2040, Material 0): eine Höhenkarte über
  die ganze Strecke. Im Bild ist sie nicht zu sehen; dort liegt der echte Boden tiefer. Sie gibt die Flughöhe vor.
- Regel (`0x8008A77C…0x8008A7D8`): Jeder Boden, der näher ist als der bisher nächste, setzt die Höhe. Als nächster
  gemerkt wird er nur mit Material B ungleich 0. Böden mit B = 0 überschreibt der nächste geprüfte Boden.
- Versuch, Ordner → `mmtrack build` → `mmtrack pack`, ohne Codeänderung, Plateau 1800 × 1000, 600 hoch, Knoten 6→7:
  - ohne `material` (Standard 0): Das Spiel misst weiter Boden 0, die Biene steigt nicht. Auf einer Platte bei −3000
    abgesetzt sackt sie bis auf die Platte.
  - `material: 3`: misst sofort −600 und steigt von −1470 auf −2302; der Schatten liegt auf dem Plateau.
    Über der Platte bei −3000 schwebt sie stabil auf rund −4600 bis −4800, unter ihr fliegt man normal durch.
- Aufstieg geht nur, wenn die Oberkante unter der Biene liegt (höchstens 80 darüber, gerechnet), also Stufen
  sicher bis etwa 1000. Höhere Böden brauchen eine Rampe (Rampe im Flug nicht gefahren).

## Offen
- KI-Fahrer über eigenen Böden, Rampen im Flug, Mehrspieler und Netplay.
- Unsichtbare eigene Flugböden (`visible: false`) nicht probiert.
- Warum das Relief unsichtbar ist (nicht gezeichnet oder durchsichtige Textur).
- `material` bestimmt auch Geräusch und Fahrwerte; auf FLYONBEE nur Nummer 3 probiert.
