# Teil 28: Eigene Strecken zusätzlich zu den 41 Originalen

## Ziel
Eigene Strecken ersetzen keine Originalstrecke mehr. Alle 41 bleiben fahrbar, die eigenen kommen dazu, auch mehrere aus derselben Vorlage.

## Was der Versuch gezeigt hat (2026-12-29)
- Name und Dateiname stehen in einer Tabelle im Arbeitsspeicher (`0x8006581C`, 41 × 12 Bytes) und werden erst beim Anzeigen und beim Rennstart gelesen.
- Mitten in der Streckenwahl die Zeile 32 (Mice N Easy) auf eine andere Datei umgebogen: Name wechselt, Strecke wird geladen, Rennen mit fünf Figuren läuft.
  Zurück ins Menü, Zeile wiederhergestellt: Original lädt wieder. Kein Neustart.
- Bild und Umriss gehen nicht mit, sie kommen aus zwei Listen in `TRACKSEL.MNG` (Zeiger `0x8009079C`, `0x80090788`).

## Wege
| | Wie | Vorteil | Nachteil |
|---|---|---|---|
| A | Echte Nummern ab 42 | eigener Punkt im Raster | Raster, Bilder, Bestzeiten, Speicherkarte und viele Stellen, die nach der Nummer entscheiden, kennen nur 41; jede müsste umgebaut werden |
| **B (Vorschlag)** | Der Platz der Vorlage bekommt weitere Strecken, eine Taste schaltet um | im Versuch gelaufen; alles, was an der Nummer hängt (Klang, Kamera, Figuren), passt, weil es die Vorlage ist | kein eigener Punkt im Raster |

## So sieht es für den Spieler aus (Weg B)
- In der Streckenwahl auf einem Platz mit eigenen Strecken: Taste drücken, Name, Bild und Umriss wechseln zur nächsten, am Ende wieder zum Original.
  Ein kleiner Hinweis zeigt, dass es hier mehr gibt. △ ist schon „Beenden“; Vorschlag L1/R1, vorher prüfen, ob das Spiel sie dort nutzt.
- Beliebig viele eigene Strecken je Platz, im Mod-Menü einzeln an- und abschaltbar.
- Es geht im Zeitfahren und im Zweikampf. Herausforderung und Turnier bleiben bei den Originalen, damit Freischaltungen stimmen.

## Technik
- Plugin in unserem Projekt (`mods/plugins`), Framework und `recomp-ui` bleiben unverändert.
- Die Strecke liegt als geprüfte Datei im Paket und wird hinter das Disc-Ende gehängt (`psx_mod_append_disc_extent`, gibt es schon). Die Suche des Spiels nach
  der Datei (`0x80046DCC`) bekommt für die gewählte Strecke deren Lage. Dafür den Einstieg in `game.toml` eintragen und neu generieren.
- Welche gewählt ist, steht im Arbeitsspeicher des Spiels, damit Speicherstände und Netplay sie mitnehmen. Beim Netplay entscheidet der Plan des Hosts.
- Name, Bild, Umriss und Zielzeit/Geist werden mit umgeschaltet.
- Bestzeiten: Eigene Strecken dürfen die Rekorde des Originals nicht überschreiben. Der Rekord des Platzes (`0x80065BB4` + 8 · Nummer) wird für die Dauer
  des Rennens ausgetauscht und vor dem Sichern auf der Karte zurückgelegt. Rekorde eigener Strecken gelten zuerst nur bis zum Beenden.
- Der Editor packt künftig „zusätzlich“ als Voreinstellung; „Original ersetzen“ bleibt möglich. Alte Pakete laufen weiter.

## Offen, vor dem Bau zu klären
- Belegung von L1/R1 in der Streckenwahl; wo der Hinweis Platz hat.
- Ob `.TT` der Vorlage ohne Weiteres je Strecke wechseln kann.
- Netplay: Zwei Spieler schalten in der Streckenwahl um (`desync 0` prüfen).

## Prüfen
- Zwei eigene Strecken auf derselben Vorlage plus Original: jede einmal gefahren. Bestzeit des Originals danach unverändert. Speicherstand in der eigenen Strecke laden.
- Netplay mit zwei Instanzen, eigene Strecke im Zweikampf.
