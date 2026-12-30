# Streckeneditor: Entwurf der Oberfläche

Nur ein Entwurf. Am Editor wurde nichts geändert. `mockup.html` im Browser öffnen (doppelt klicken genügt).

## Leitidee
Die Strecke liegt wie bisher auf der Schneidematte. Neu hängen die Teile unten als Bilder in einem **Gussrahmen** wie bei einem Modellbaukasten: Teil herausnehmen, hinstellen, fertig. Alles andere bleibt ruhig. Links wählt man, **was man tut**, rechts steht nur, **was gewählt ist**, unten sieht man die Runde.

## Bestandsaufnahme (Pfade unter tools/mmtrack/editor/)
Schon da, aber schwer zu finden:
- Rückgängig und Wiederholen mit 200 Schritten (`modell.js:5`, `154`; Knöpfe `index.html:17`), ohne Angabe, was zurückgenommen wird.
- Sicherung 2 Sekunden nach jeder Änderung (`app.js:16`, `165`, `174`). Man merkt davon erst beim nächsten Öffnen etwas (`app.js:534`).
- Straßenpunkt einfügen geht nur per Doppelklick (`ansicht.js:245`), ohne Knopf.
- Verdoppeln gibt es für Hindernisse und Deko (Strg+D, `app.js:716`; Knöpfe `panel.js:206`, `239`), nicht für Straßenpunkte.
- Mehrere wählen geht mit Umschalt+Klick (`ansicht.js:162`, `172`, `180`), steht aber nirgends auf der Seite.
- Drehen in 15°-Schritten nur mit Umschalt beim Ziehen (`ansicht.js:216`).

Umständlich:
- Auswahl und ganze Strecke stehen in einer langen Liste untereinander (`panel.js:48-50`).
- Die Seitenleiste läuft waagrecht über: 290 px breit (`stil.css:44`), die Zeile „Boden 2“ trägt Text, „Wie 1“ und Bildknopf (`panel.js:269-279`, `stil.css:76`, `84`).
- Deko wird aus einer reinen Textliste gewählt (`app.js:698`).
- Von oben sehen Bäume, Büsche und Türme fast alle wie grüne oder graue Kästchen aus (`ansicht.js:441`).
- 112 px unten sind immer für Meldungen reserviert, meist mit einer Zeile (`stil.css:44`).
- Acht gleich laute Knöpfe oben; „Ordner“ und „Bauen“ braucht man selten (`index.html:14-30`).
- Hindernis und Deko lassen sich nur von oben setzen; 3D schaltet dafür um (`app.js:223`, `242`). In 3D kann man wählen, aber nichts verschieben (`ansicht3d.js:369`).

Fehlt wirklich (im Code gesucht):
- Verlauf mit Namen der Schritte
- Kopieren und Einfügen
- Auswahlrahmen, Strg+A; Hindernis und Deko zusammen wählen (`app.js:21` schließt es aus)
- Einrasten beim Verschieben
- Rechtsklickmenü. In der Ansicht von oben kommt das Menü des Browsers, 3D unterdrückt es nur (`ansicht3d.js:54`)
- Übersicht der Tasten
- Umbenennen und „Als Kopie speichern“
- Einstieg für die erste Strecke

Lohnt nicht: Ebenen, Gruppen, frei verschiebbare Fenster, einstellbare Tasten. Das macht den Editor schwerer, nicht besser.

## Neuer Aufbau
| Bereich | Inhalt |
|---|---|
| Kopf | Streckenname als Menü (Neu, Öffnen, Umbenennen, Kopie, Ordner), Speichern nur bei Änderungen, Rückgängig, Wiederholen, Verlauf, Ansicht, Fahren mit Menü (Installieren, nur Paket bauen) |
| Links | Auswählen (V), Straße (P), Hindernis (H), Deko (D); unten Einrasten (R) und Hilfe (?) |
| Unten | Umschaltbar: „Höhe und Belag“ oder „Teile“. Einklappbar |
| Rechts | Nichts gewählt: ganze Strecke in fünf Klappen. Etwas gewählt: nur das, mit Weg zurück |
| Oben in der Ansicht | dunkle Leiste mit Drehen, Verdoppeln, Löschen |
| Letzte Zeile | Zustand der Straße, Rundenzeit, Tipp zum Werkzeug |

„Block“, „Balken“ und „Mauer“ sind dasselbe Hindernis mit drei Startgrößen.

## Platz für Künftiges
- **Belag je Abschnitt:** am Straßenpunkt „Belag ab hier“, dazu ein Band unter dem Höhenprofil. Im Mockup klickbar.
- **HD-Bilder:** Schalter unter „Grafik“; im Fenster „Aussehen“ hat jedes Bild eine HD-Fassung daneben.
Beides ist mit „geplant“ markiert. „3 von 12 Bildern“ ist eine erfundene Beispielzahl.

## Reihenfolge und Aufwand
1. Kopf, Werkzeugleiste, getrennte Seitenleiste, eine Statuszeile: mittel
2. Bildpalette: mittel (Bilder als feste SVGs; mit WebGL aus echten Teilen gezeichnet: größer)
3. Hilfe, Rechtsklickmenü, Leiste mit Aktionen: je klein
4. Kopieren und Einfügen, Einrasten: je klein bis mittel
5. Verlauf mit Namen: mittel. `setze()` braucht überall einen Text, `Verlauf` muss ihn behalten
6. Symbole von oben: mittel
7. Auswahlrahmen und gemischte Auswahl: mittel bis groß, weil drei getrennte Mengen verschmelzen
8. Umbenennen, Kopie: mittel, braucht den Server
9. Teile in 3D verschieben und setzen: groß

## Für die Umsetzung wichtig
- Der Server erlaubt nur eigene Dateien (`POLICY` in `tools/mmtrack/server.py`). `style="…"` im HTML und `data:`-Bilder sind gesperrt. Farben und Bilder also per CSS-Klasse, Canvas oder `element.style` setzen; neue Dateien in `FILES` eintragen.
- Schrift: Red Hat Text und Display (Open Font License). Drei kleine Dateien müssten mit ins Projekt. Ohne sie geht Noto Sans.
- Die ids der Knöpfe benutzt der Browser-Test (`tools/mmtrack/tests/browser_smoke.mjs`); behalten oder dort mitändern.
- F5 für „Fahren“ und Strg+O ersetzen Tasten des Browsers. F5 vorher mit dem Nutzer klären.
- Kommt aus dem heutigen Editor dazu, im Mockup nicht gezeigt: Kreuzungen (Brücke bauen, oben und unten tauschen, Strich im Höhenprofil), „Steht oben/unten“ am Hindernis, zweiter Belag im Wechsel, Fehlerliste (klappt aus der Statuszeile auf, bei Fehlern von selbst offen), Strecken des Spiels mit ihren Texturen (eigene Klappe „Texturen“ rechts).
- Der Editor hat heute auch ein dunkles Aussehen. Der Entwurf zeigt nur das helle.

## Was im Mockup echt ist
Geht: wählen, ziehen von oben und im Höhenprofil, Teile setzen, drehen, verdoppeln, löschen, Rückgängig, Verlauf, Regler, Belag, Zoom, Ansichten, Menüs.
Nicht echt: 3D ist ein Standbild des heutigen Editors und ändert sich nicht mit. Kopieren, Öffnen, Fahren und Laden von Bildern tun nichts. Straßenverlauf und Rundenzeit sind angenähert.

Das Mockup selbst liegt nicht im Repo.

## Ziele
- Auch kleine Kinder sollen den Editor bedienen können: große Bilder statt Text, wenig auf einmal, alles rückgängig.
- Drei Modi: Einfach, Normal, Experte.
- Befund zu scharfen Anzeigen im Rennen: Die Namen liegen als 4-Bit-Bilder von etwa 13 Punkten Höhe im Bildspeicher; selbst gezeichnete Bilder können sie ersetzen
  (Dateiname = Prüfsumme).
