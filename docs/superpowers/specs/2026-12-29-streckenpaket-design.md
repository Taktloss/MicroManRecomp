# Teil 29: Streckenpaket – mehrere Strecken in einer Datei – Entwurf

Stand 2026-12-29, Entwurf zur Freigabe. Baut auf Teil 28 (zweite Seite) auf.

## Absicht
Wunsch des Nutzers: eine gepackte Datei nehmen, im Hauptmenü laden, sie landet von selbst am richtigen Ort, danach die Strecken einschalten, die man will.

## So sieht es aus
- **Packen, im Editor:** „Streckenpaket erstellen“, eigene Strecken anhaken (1 bis 32), Name und Autor eintragen. Heraus kommt eine Datei, etwa `Meine Strecken.psxmod`.
- **Laden, im Hauptmenü:** Mods, „Install .psxmod“, Datei wählen. Den Knopf gibt es schon.
- **Einschalten:** Das Paket erscheint mit einem Schalter je Strecke, alle zuerst aus. Eingeschaltete stehen auf der zweiten Seite der Streckenwahl.
- Löschen im Hauptmenü entfernt das ganze Paket.

## Was schon da ist (nachgesehen am 2026-12-29)
- Das Hauptmenü entpackt eine `.psxmod` (ein ZIP) geprüft nach `mods/installed`; höchstens 4096 Dateien und 256 MB.
- Eine Datei ist ein Paket, darf aber beliebig viele einzeln schaltbare Merkmale enthalten. Genau das wird das Streckenpaket.
- `psxrecomp` und `recomp-ui` bleiben nach jetzigem Stand unverändert.

## Keine Spieldaten weitergeben
Die fertigen Pakete von heute enthalten die ganze Streckendatei. Gemessen an zehn eigenen Strecken: 100 bis 726 KB davon sind unverändert aus dem Spiel, bei SLICDICE und DIY rund 40 %.

| Weg | Vorteil | Nachteil |
|---|---|---|
| **A (Vorschlag): nur das Eigene einpacken** und beim Einschalten mit der Disc des Spielers zusammensetzen | eine Datei, ein Knopf, kein Python nötig, nichts aus dem Spiel dabei | neuer Programmteil im Spiel, der zusammensetzt |
| B: Projekte einpacken, jeder baut sie im Editor | wenig Neues | nur mit Editor, nicht im Hauptmenü, dauert je Strecke |
| C: fertige Pakete in ein ZIP | sofort möglich | gibt Spieldaten weiter; scheidet zum Weitergeben aus |

Weg A nutzt eine vorhandene Stelle von `psxrecomp`: Ein Programmteil unseres Projekts darf vor dem Start aus der Disc geprüfte Dateien herstellen (`prepare`).
Das Paket enthält je Strecke eine Liste „so viele Bytes ab hier von der Disc, so viele eigene“, dazu Name, Bild, Umriss, Zielzeit und die Prüfsumme des Ergebnisses. Stimmt sie nicht, wird
die Strecke mit klarer Meldung abgelehnt.

## Plätze auf der zweiten Seite
Heute steht der Platz (1 bis 32) fest im Paket und wird beim Installieren vergeben. Pakete aus dem Hauptmenü gehen daran vorbei und würden sich überschneiden.
Neu: Das Spiel verteilt die Plätze beim Start selbst, der Reihe nach über alle eingeschalteten Strecken. Sind es mehr als 32, bleiben die übrigen weg, mit Hinweis. Alte Pakete behalten ihren Platz.

**Hürde:** `psxrecomp` lehnt den Start ab, wenn zwei eingeschaltete Merkmale dieselbe Plugin-Kennung nennen (`MOD_PACKAGES.md`). Heute ist die Kennung der Platz (`mmr.extra.01` bis `.32`),
zwei fremde Pakete mit Platz 1 schließen sich also aus. Lösung im eigenen Projekt: viele Kennungen für dieselbe Funktion anmelden und jeder Strecke eine aus ihrem Namen berechnete geben.
Wie viele es braucht, damit ein Zusammenstoß praktisch nie vorkommt, und ob das den Start bremst, klärt der Versuch.

## Nicht dabei
- Hochladen oder Teilen aus dem Editor heraus, Bewertungen, automatische Aktualisierung.
- Umgebaute Bonusstrecken und Strecken, die das Original ersetzen.
- **HD-Bilder:** Sie liegen in einem anderen Ordner, den der Knopf nicht füllt. Zuerst kommt das Paket mit normaler Auflösung; HD wäre ein zweiter Schritt und braucht vermutlich eine Änderung am Framework.

## Fehlschlag wäre
- Im Streckenpaket stecken längere Stücke aus dem Spiel. Ein Test vergleicht jedes Paket mit allen Streckendateien der Disc.
- Eine Strecke aus dem Paket ist nicht bytegleich mit der direkt gebauten.
- Vorhandene Pakete oder die 41 Originale verhalten sich anders.
- Netplay mit gleichem Paket läuft auseinander.

## Vor dem Bau zu klären (kurzer Versuch)
- Ob `prepare` Dateien liefern kann, die das Spiel danach wie heute hinter das Disc-Ende hängt, und wie lange 10 Strecken dauern.
- Ob viele Kennungen für eine Funktion gehen und die Strecken immer in derselben Reihenfolge kommen, auch im Netplay.
- Ob der Schalter je Strecke im Hauptmenü bei 32 Strecken übersichtlich bleibt.

## Prüfen
Paket mit den fünf fertigen Strecken im Editor packen, im echten Hauptmenü laden, zwei einschalten, je ein Rennen; Prüfsummen gegen die direkt gebauten; zwei Pakete zugleich; Netplay `desync 0`.
