# Strecken-Editor: eine Strecke in Blender abwandeln oder neu bauen

Mit dem Strecken-Editor änderst du eine vorhandene Strecke von Micro Maniacs (PAL,
SLES-01921) oder baust eine ganz neue, und spielst sie als Mod. Stand Teil 19:

- Geometrie verschieben: Wände, Boden und Bild bei gleicher Struktur,
- Texturen in den vorhandenen Paletten neu malen,
- die Fahrlinie der Computerfahrer ändern, mit beliebig vielen Punkten, und per Knopf
  um Hindernisse legen (Teil 7),
- Strecken größer machen als das Original (Teil 3),
- neue Wände und Hindernisse einbauen (Teil 4), sichtbar im Stil einer Originalwand
  (Teil 5) oder deckend in einer frei gewählten Farbe (Teil 6),
- den Startplatz verschieben (Teil 8),
- frei modellierte Deko einbauen, nur sichtbar (Teil 9),
- eigene Bilder auf Deko und Hindernisse legen (Teil 10), mit 16 oder 256 Farben (Teil 11) oder
  einer Palette je Bildblock (Teil 12),
- eigene Plateaus und Rampen befahrbar machen, auch als Schanze oder tödlich (Teil 13),
- Brücken bauen: oben fahren, unten hindurch (Teil 14),
- Kreuzungen: Brücken über einen anderen Teil der Strecke (Teil 15),
- Hindernisse und den Start auf Brücken setzen, zwei Brücken übereinander (Teil 16),
- ganz neue Strecken aus einer Linie bauen (Teil 17),
- neue Strecken ohne Blender zeichnen, im eigenen Editor (Teil 18),
- eigener Name, eigenes Bild und eigener Umriss in der Streckenauswahl des Spiels (Teil 19),
- alle 41 Strecken des Spiels ohne Blender umbauen, im eigenen Editor (Teil 24).

Nimm für beides den eigenen Editor im nächsten Abschnitt, für neue Strecken und für Strecken des Spiels. Blender brauchst du nur
noch für Brücken, Rampen und eine Fahrlinie von Hand auf Strecken des Spiels, für frei geformte Deko und Hindernisse und für verschiedene Böden und Wände je Abschnitt.

## Der eigene Editor (Teil 18)

![Der Editor mit dem Beispiel Tortenschlacht: links von oben, daneben in 3D, rechts die Werte](bilder/strecken-editor.png)

### Starten

Im Hauptmenü des Spiels auf „Strecken-Editor“ gehen. Ohne das Spiel:

```bash
python3 -m tools.mmtrack edit
```

Oder im Dateimanager `Strecken-Editor.desktop` doppelklicken (Linux; beim ersten Mal fragt der Dateimanager, ob er sie
ausführen darf). Der Editor öffnet ein Fenster im Browser und läuft nur auf deinem Rechner. Etwa eine halbe Minute nach dem Schließen des Fensters
endet er von selbst. Mit `--kein-browser` zeigt er nur die Adresse an.

Beim ersten Start fragt er nach der `.cue` deiner Disc, dem Ordner des Spiels (`build-release`) und einem Ordner für deine
Strecken. Ändern kannst du das später mit „Ordner“.

### Sprache wählen (Teil 27)

Oben rechts neben „Ordner“ steht die Sprache: Deutsch, English, Français, Español oder Italiano. Beim ersten Start nimmt der
Editor die Sprache deines Browsers, und Englisch, wenn er sie nicht kann. Die Wahl steht auch im ersten Fenster und in der
Streckenliste. Du kannst jederzeit wechseln, auch mitten in der Arbeit: Ungespeichertes und „Rückgängig“ bleiben, und der Editor
merkt sich die Sprache.

Strecken und Pakete sind in jeder Sprache gleich. Namen, die du selbst vergibst, und die Streckennamen des Spiels werden nicht
übersetzt. Blender, die Kommandozeile und diese Anleitung bleiben deutsch.

### Einfach, Normal, Experte

Neben der Sprache wählst du, wie viele Einstellungen zu sehen sind. An der Strecke ändert das nie etwas, und der Editor merkt sich die Wahl.
Beim ersten Einrichten beginnt er mit „Einfach“.

| Modus | Zu sehen |
|---|---|
| Einfach | Punkte mit Breite und Höhe; Hindernisse, Deko und Möbel setzen, schieben, verdoppeln, löschen und ihr Aussehen; ein Boden, eine Wand, Umgebung und fertige Räume; Name und Bild; Fahren und Installieren |
| Normal | dazu Höhenprofil, Kurvenart und Griffe, Belag und Halfpipe „Ab hier“, zweiter Boden und zweite Wand, übliche Breite, Maße, Drehung und Höhe, der eigene Raum, Richtung umkehren, Texturen der Originalstrecken |
| Experte | alles, auch Wandhöhe, Sammelteile, Zielzeit, Fahrlinie, Mod-ID und „Bauen“ |

Die folgenden Abschnitte beschreiben den Modus „Experte“. Ist etwas Verborgenes anders als üblich, steht das unten in der rechten Spalte.
Wechseln sich zwei Böden oder Wände ab, zeigt „Einfach“ beide; was du dort wählst, ersetzt beide.

### Mit einem Beispiel anfangen (Teil 27)

„Öffnen“ zeigt unter deinen eigenen Strecken fertige Beispiele: „Tortenschlacht“ (leicht), „Alpsee-Ring“ (mittel) und
„Drachenschlund“ (schwer) und elf weitere, darunter die „Küstenstraße“ (leicht), der „Dschungeltempel“ (mittel), die „Mondbasis“ (schwer) und die „Palmenbucht“ für Jetskis. Ein Klick legt eine Kopie in deinen Streckenordner. Die kannst du sofort fahren und beliebig umbauen, das
Beispiel selbst bleibt, wie es ist. Alle Bilder darin sind selbst gemacht oder mit einer Bild-KI erzeugt, aus dem Spiel ist nichts dabei.

### Zeichnen

„Neu“ legt ein Oval an. Jede neue Strecke braucht eine Vorlage aus dem Spiel, von der sie Raum, Licht und Musik hat: Mice N Easy, Blade Runners,
All Over The Shop, Blueprint Sprint, Half Pipe Dream (Skateboards), Apiary Japery (Bienen) oder Jet Set Go! (Jetskis). Die Vorlage bleibt erhalten, siehe „Zusätzlich zu den Originalen“.

| Aktion | Bedienung |
|---|---|
| Punkt verschieben | ziehen; mehrere vorher mit Umschalt wählen; Pfeiltasten für kleine Schritte |
| Punkt einfügen, löschen | Doppelklick auf die Straße; Entf |
| Kurve formen | Punkt anklicken und an den beiden gelben Griffen ziehen; rechts „automatisch“, „rund“ oder „Ecke“ |
| Breite | Zahl rechts, oder den Rand der Straße ziehen |
| Höhe | Zahl rechts, oder den Punkt im Höhenprofil unten ziehen |
| Ansicht | leere Fläche ziehen, Mausrad, Taste F passt ein |
| Rückgängig, wiederholen, speichern | Strg+Z, Strg+Umschalt+Z, Strg+S |

Das grüne Feld ist der erlaubte Bereich. Blaue Rauten sind Sammelteile, die gestrichelte Linie ist die Fahrlinie der
Computerfahrer; beide rechnet der Editor selbst. Fehler sind rot und stehen unten, ein Klick springt hin.
Speichern geht auch mit Fehlern, bauen nicht.

### Hindernisse (Teil 21)

![Ein gewähltes Hindernis mit seinen Griffen; die Fahrlinie führt daran vorbei](bilder/strecken-editor-hindernisse.png)

„Hindernis setzen“ oben links (oder Taste H), dann auf die Straße klicken. Ein neues Hindernis ist 200 × 200 groß, 200 hoch und
nach der Straße ausgerichtet.

| Aktion | Bedienung |
|---|---|
| Setzen | Knopf oder Taste H, dann klicken; Esc bricht ab |
| Wählen | anklicken, in 2D oder 3D; mit Umschalt mehrere |
| Verschieben | ziehen; Pfeiltasten für kleine Schritte |
| Drehen | am runden gelben Griff ziehen, mit Umschalt in 15°-Schritten; oder Zahl rechts |
| Größe | an den vier eckigen Griffen ziehen, oder Zahlen rechts. Sieht man die Griffe nicht, heranzoomen |
| Verdoppeln, löschen | Knöpfe rechts, Strg+D und Entf |

- **Gestrichelter Rand:** So weit reicht das Hindernis im Spiel, 60 um das gezeichnete herum. Figuren halten dort an und bleiben
  ganz zu sehen. Der Rand darf über die Straße hinausreichen, das Hindernis selbst nicht.
- **Fahrlinie:** Sie weicht von selbst aus. Das rechnet der Editor nach dem Loslassen, ein bis drei Sekunden lang; so lange steht unten „Die
  Fahrlinie wird berechnet“, und du kannst weiterarbeiten. Neben dem gestrichelten Rand braucht sie auf einer Seite 300 Platz. Auf einer 800 breiten
  Straße muss ein 200 breites Hindernis darum aus der Mitte rücken.
- **Höhe:** Höhere als 200 verdecken mehr von der Straße dahinter. Das Hindernis folgt der Höhe der Straße. Verschiebst du die Straße, bleibt es an seinem Ort.
- **Von Hand gelegte Fahrlinie** (aus Blender): Sie bleibt, wie sie ist. „Fahrlinie und Start automatisch“ macht daraus eine, die ausweicht.
- **Aus Blender:** Hindernisse auf der Straße kannst du hier weiter bearbeiten. Andere Formen als Kästen lassen sich schieben und drehen, ihre Größe bleibt.
  Hindernisse auf Brücken bleiben grau und werden in Blender bearbeitet.

| Meldung | Was hilft |
|---|---|
| „Hindernis N: liegt nicht ganz auf der Straße“ | weiter zur Mitte schieben oder kleiner machen |
| „Hindernis N: steht auf Startplatz M“ | weiter weg vom Start setzen |
| „Hindernis N steht zu nah an der Startlinie“ | mindestens 300 davon weg rücken |
| „Hindernis N blockiert die Fahrlinie, kein Platz zum Ausweichen“ | zur Seite rücken, schmaler machen oder die Straße verbreitern |
| „Hinweis: Neben einem Hindernis, bei …, finden die Computerfahrer vielleicht nicht den richtigen Weg“ | nur ein Hinweis; einmal zur Probe fahren, sonst das Hindernis verschieben |

**Vordere Wand:** Die Wand zwischen Kamera und Straße zeichnet das Spiel höchstens 120 hoch, damit sie keine Figur verdeckt. Anhalten tut sie weiter in ihrer
ganzen Höhe. Neue Strecken, die vor Teil 21 gebaut wurden, bekommen das und die Hindernisse mit Rand erst, wenn du sie einmal neu baust.

**Viele Hindernisse auf sehr langen Strecken** brauchen Platz: Die längste Strecke (152 200) mit 30 Hindernissen verlangt das 8-MB-Paket (Teil 3b). Der Bau sagt es.

### Brücken: die Straße führt über sich selbst (Teil 22)

![Die Brücke im Alpsee-Ring: links von oben, daneben in 3D, rechts die Werte des gewählten Punkts](bilder/strecken-editor-bruecke.png)

Zieh die Straße über einen anderen Teil von sich selbst. Unten steht dann, dass sie sich dort kreuzt, daneben der Knopf **„Brücke bauen“**: Der Editor hebt eine der beiden
Straßen an und legt Rampen davor und dahinter. Strg+Z nimmt das in einem Schritt zurück.

| Aktion | Bedienung |
|---|---|
| Brücke bauen | Knopf neben der Meldung, oder die Kreuzung anklicken und rechts „Brücke bauen“ |
| Kreuzung wählen | auf die Stelle klicken, an der beide Straßen übereinander liegen |
| Oben und unten tauschen | Kreuzung wählen, Knopf rechts. Hindernisse bleiben auf ihrer Straße |
| Höhe selbst bestimmen | die Punkte im Höhenprofil ziehen |
| Hindernis oben oder unten | Hindernis an der Kreuzung wählen, rechts „Steht: oben“ oder „unten“ |

- **Höhe:** Von Straße zu Straße müssen es mindestens **710** sein. Der Knopf nimmt **800**, mit Rampen von höchstens 15°. Rechts steht, wie viel es gerade ist.
- **Höhenprofil:** Ein gestrichelter Strich zeigt jede Kreuzung, der kurze Querstrich die Höhe der anderen Straße. Jede Kreuzung kommt zweimal vor, einmal je Straße.
- **Unter der Brücke** sieht man die Figuren nicht. Kreuzen sich die Straßen sehr schräg, dauert das lange; der Editor weist darauf hin.
- **Hindernisse unten:** Sie sind von oben gestrichelt zu sehen. Es muss Platz zum Springen bleiben, darum ist die Höhe begrenzt: bei 800 Abstand auf 454.
- **Wer herunterfällt,** landet auf der unteren Straße oder daneben und steht kurz darauf wieder oben, an derselben Stelle der Runde. Mit Wänden kommt das kaum vor.
- Start, Sammelteile und Fahrlinie legt der Editor so, dass sie zur richtigen Straße gehören. Höchstens zwei Straßen liegen übereinander.
- **In `track.json`** trägt ein Hindernis auf der unteren Straße `"ebene": "unten"`. Ohne das Feld steht es oben.

| Meldung | Was hilft |
|---|---|
| „Die Straße kreuzt sich hier. Damit eine über die andere führt, fehlen N Höhe.“ | „Brücke bauen“, oder eine der Straßen wegziehen |
| „Hier liegen drei Straßen übereinander, erlaubt sind höchstens zwei.“ | eine davon wegziehen |
| „Für die Rampen fehlen N Länge.“ | die Straße vor oder hinter der Kreuzung verlängern |
| „Die Rampe käme einer anderen Kreuzung in die Quere.“ | die Kreuzungen weiter auseinander legen |
| „Hier geht es nicht höher hinauf.“ | die ganze Straße tiefer legen |
| „Hier gelingt die Brücke nicht.“ | die Straße an der Kreuzung gerader oder schmaler machen |
| „Hindernis N: Unter der Brücke ist es zu hoch, erlaubt sind hier höchstens M.“ | niedriger machen oder wegschieben |
| „Unter der Brücke sieht man die Figuren hier etwa N Sekunden lang nicht.“ | nur ein Hinweis; schmaler machen oder steiler kreuzen |
| „Die Brücke hat keine Wand.“ | nur ein Hinweis; rechts eine Wand einschalten |

### Deko (Teil 23)

![Häuser, Tannen, Laternen und Schneemänner in der Schneekugel](bilder/strecken-editor-deko.png)

„Deko setzen“ oben links (oder Taste D), ein Teil aussuchen, dann klicken. Das nächste Teil derselben Art sieht aus wie das letzte.
Deko ist nur zum Ansehen: Man fährt hindurch. Was aufhalten soll, ist ein Hindernis.

| Teil | Gut zu wissen |
|---|---|
| Laubbaum, Busch | zwei gekreuzte Bilder |
| Nadelbaum, Haus, Kiste, Säule | Körper in der Farbe oder mit dem Bild, das du wählst. Das Haus hat ein spitzes oder flaches Dach |
| Schild | mit oder ohne Pfosten |
| Bogen | springt auf die Straße und richtet sich nach ihr. Unter dem Balken bleiben immer 700 frei |
| Zaun | mit einer Farbe hat er Latten, mit einem Bild ist er eine glatte Fläche |
| Boden | eine Fläche unter der ganzen Strecke, zum Beispiel Wiese. Er liegt von selbst 600 unter der tiefsten Straße, sonst malt ihn das Spiel über die Straße. Was über die Karte hinausragt, entfällt |

Wählen, ziehen, drehen, Größe, verdoppeln und löschen gehen wie bei Hindernissen. Einen Boden musst du erst anklicken, dann lässt er sich ziehen;
in 3D trifft man ihn nur neben der Straße. „Über der Straße“ hebt ein Teil an. Die Höhe folgt der Straße daneben. Höchstens 500 Teile mit
zusammen 2000 Flächen; so viele kosten im Spiel kein messbares Tempo.

| Meldung | Was hilft |
|---|---|
| „… verdeckt die Figuren auf N Länge der Straße“ | nur ein Hinweis; niedriger machen oder auf die andere Seite der Straße |
| „… ist im Spiel nie zu sehen“ | nur ein Hinweis; näher an die Straße. Die Kamera schaut steil nach unten |
| „… ragt in die Fahrbahn“ | nur ein Hinweis; man fährt hindurch |
| „… ragt über den Rand der Karte hinaus“ | näher zur Strecke schieben |
| „Die Deko hat N Flächen, höchstens 2000 gehen“ | Teile löschen oder große Böden kleiner machen |

Nur aus Blender: frei geformte Deko. Der Editor zeigt sie grau und lässt sie stehen.

### Farben, Muster, Bilder und Texturen (Teil 23)

Rechts hat jeder Boden, jede Wand, jedes Hindernis und jedes Teil Deko einen Knopf für sein Aussehen. Er öffnet überall dieselbe Auswahl:

| Reiter | Was es ist |
|---|---|
| Farbe | eine Farbe; die Strecke ändert sich schon beim Aussuchen |
| Muster | 38 fertige Bilder, von Ziegel und Holz über Rennstrecke und Landstraße bis Lava, Schokolade und Neon-Gitter |
| Sammlung | über 200 Bilder von uns, viele wie Fotos: Straßen, Böden, Mauern, Pflanzen, Häuser und Dinge. Oben eine Art anklicken, dann ein Bild |
| Eigenes Bild | „Bild laden“ nimmt, was der Browser öffnen kann, und rechnet es von selbst um. Durchsichtige Stellen bleiben es. „Ränder angleichen“ macht es so, dass es sich ohne Naht wiederholt |
| Aus dem Spiel | die Texturen der Vorlage. Sie liegen nur auf deiner Disc; in den Streckenordner kommt nur ihr Name |

![Die Muster des Editors](bilder/strecken-editor-muster.png)

- **Rennstrecke und Landstraße** sind für den Boden gedacht: Ein Bild liegt immer genau einmal über der Breite der Straße, so sitzen Randsteine
  und Linien an ihrem Platz. Dafür Boden 1 und 2 gleich machen. Wer selbst eine Straße malt: Oben im Bild ist vorn in Fahrtrichtung.
- **Ab hier ein anderer Belag (Teil 25):** Punkt anklicken, rechts unter „Ab hier“ Boden oder Wand wählen. Das gilt, bis ein anderer Punkt etwas
  anderes sagt, auch über den Start hinweg. „Wie davor“ nimmt den Wechsel weg, „Wie ganze Strecke“ beendet den Belag an diesem Punkt.
- **Halfpipe (Teil 33):** Punkt anklicken, unter „Ab hier“ die Form „Halfpipe“ wählen. Beide Seiten der Straße gehen dann nach oben, und man fährt sie hoch
  und wieder herunter. „Steilheit“ (20 bis 55°) und „Höhe der Seiten“ (100 bis 600) stellen sie ein; mit steilen, hohen Seiten wird daraus eine oben offene
  Röhre. Sie gilt bis zum nächsten Wechsel und läuft an beiden Enden sanft aus.
  - Hohe Seiten brauchen eine breite Straße, für 50° und 400 etwa 1620. Ist sie schmaler, werden die Seiten niedriger, und unten steht, welche Breite nötig ist.
  - Flach bleibt es am Start, an Kreuzungen und in einem Streifen in der Mitte, dort fahren die Computerfahrer.
  - Eigene Bilder liegen einmal über der ganzen Breite, auch über den Schrägen. Auf Bienenstrecken gibt es keine Halfpipe.
- **HD (Teil 25):** Bilder, die groß genug sind, tragen das Zeichen „HD“. Am schönsten sind quadratische Bilder ab 512 × 512; der Editor behält bis
  1024 × 1024. Mit eingeschalteten [HD-Texturen](hd-texturen.md) zeigt das Spiel sie in voller Größe. „Fahren“ und „Im Spiel installieren“ bringen
  sie von selbst mit. Die Muster selbst gibt es nur in der normalen Größe.
- **Sammlung (Teil 28):** Ein gewähltes Bild wird in den Streckenordner kopiert und steht danach auch unter „Eigenes Bild“. Im Spiel belegt es wenig Platz
  (Dinge und Pflanzen eine Kachel, die übrigen bis zu vier); mit HD-Texturen ist es trotzdem scharf. Die Bilder gehören zum Editor, nichts davon stammt aus dem
  Spiel. Böden und Mauern wiederholen sich ohne harte Naht.

![Die Sammlung des Editors](bilder/strecken-editor-sammlung.png)

- **Boden 1 und 2, Wände 1 und 2** wechseln sich Stück für Stück ab. „Wie 1“ macht beide gleich.
- **Platz:** Eigene Bilder und Muster teilen sich den freien Bildspeicher der Vorlage. Wie viel belegt ist, steht unten in der Auswahl. Mit den ersten zehn Mustern
  (bis Busch) bleiben auf Mice N Easy 134 Kacheln frei, auf Half Pipe Dream 66, Blade Runners 50, Blueprint Sprint 26 und Toysweep 14.
  Steht „Umgebung“ nicht auf „Wie die Vorlage“, kommt der Platz der alten Texturen dazu: Toysweep 114, Blueprint Sprint 110, Blade Runners 76, Half Pipe Dream 58, Apiary Japery 132 Kacheln.
- **Fliegen (Vorlage Apiary Japery, Teil 30):** Alle Figuren sitzen auf Bienen. Statt Wänden liegen Linien am Boden; wer sich mehr als 700 von der Straße entfernt oder abkürzt,
  scheidet aus. Hindernisse über 700 Höhe umfliegen die Computerfahrer in weiten Bögen, über niedrigere fliegen sie hinweg. Die Straße darf hier nicht über sich selbst führen.
- **Jetski (Vorlage Jet Set Go!, Teil 32):** Alle Figuren fahren Jetski, mit Kielwasser und Spritzern. Eine neue Strecke beginnt als Wasserkanal, Boden und Wände lassen sich
  wie immer ändern. Jetskis rutschen in Kurven und hüpfen auf den Wellen, breite Straßen (ab etwa 1200) und weite Kurven fahren sich besser. Hindernisse umfahren die
  Computerfahrer in weichen Bögen; stehen sie zu eng oder kreuzt sich die Straße, nehmen sie den kurzen Umweg und werden langsamer. Waffen gibt es hier nicht, das Wasser selbst bewegt sich
  nicht (auch im Original nicht), und ohne Wände fällt man über den Rand. Das Feld „Material“ (nur in Blender) muss 0 bleiben, sonst fehlen Kielwasser und Spritzer.
- **Aus dem Spiel** fehlen Schatten und Risse: Das Spiel zieht sie vom Hintergrund ab, als Wand wären sie fast unsichtbar. Für Hindernisse gibt es nur
  Texturen, die im Original auf einer Wand liegen; Mice N Easy hat keine.
- Bilder und Texturen erscheinen im Spiel so hell wie in der Auswahl. Eigene Strecken mit Texturen des Spiels, die vor Teil 23 gebaut wurden, werden
  beim nächsten Bau meist heller.
- **Netplay:** Eine neu gebaute Strecke ist ein anderes Paket als die alte. Gebt nach einem neuen Bau allen Mitspielern dasselbe Paket.
- Fehlt ein Bild im Ordner, sagt es der Editor und baut erst wieder, wenn ein anderes gewählt ist oder die Datei zurück ist.

### Strecken des Spiels umbauen (Teil 24)

„Neu“, dann „Strecke des Spiels umbauen“: Du wählst eine der 41 Strecken und gibst dem Umbau einen Namen. Der Editor liest sie von deiner Disc
und zeigt sie von oben und in 3D, mit Texturen, Raum, Fahrlinie und Start. Ihr Verlauf bleibt, verändern kannst du, was daraufsteht und wie sie aussieht.

- **Hindernisse** (Taste H) und **Deko** (Taste D) wie auf neuen Strecken, nur ohne „Bodenfläche“. Ein Hindernis steht auf dem Boden, der der Fahrlinie am nächsten liegt.
  Fährt man dort in zwei Höhen übereinander, kannst du „oben“ oder „unten“ wählen. Nicht jede Stelle nimmt eins an; der Editor sagt, warum.
- **Computerfahrer weichen aus:** Die Fahrlinie legt sich von selbst um Hindernisse. Findet sie keinen Weg, steht unten „blockiert die Fahrlinie“: Dort laufen
  die anderen gegen das Hindernis. Bauen geht trotzdem. Steht dort „dicht an einer Kante“, fallen sie im Umweg leicht vom Tisch; rücke das Hindernis dann etwas weg. Den Haken kannst du wegnehmen. Eine in Blender von Hand gesetzte Linie bleibt, wie sie ist.
- **Texturen ersetzen:** Klicke in 3D auf eine Fläche oder rechts auf eine Kachel. Alle Flächen mit dieser Textur sind dann hervorgehoben. „Ersetzen“ nimmt ein Muster oder ein eigenes Bild,
  „Original“ stellt sie wieder her. Texturen, die durchscheinen, und Boden und Wände des Raums lassen sich nicht ersetzen. Stark gestreckte Flächen des Originals strecken auch dein Bild.
- **Platz für Bilder** ist je Strecke verschieden: Domestic Blisters nimmt keins an, Bunk Bed Burnout eins, die meisten mindestens neun. Die Auswahl zeigt, was frei ist.
- **Speicher:** Auf manchen Strecken braucht schon ein einziges Hindernis den 8-MB-Modus. Der Editor sagt es, das Paket schaltet ihn von selbst ein.
- **Name und Bild:** In der Streckenauswahl steht der Name deines Umbaus. Das Bild des Originals bleibt, wenn du kein eigenes wählst.

Der Knopf „Fahrt“ fährt die Runde mit der Kamera ab, die das Spiel an jeder Stelle hat.

Noch nicht möglich: Brücken und Rampen, Fahrlinie und Start von Hand, Teile der Strecke verschieben. Das geht weiter in Blender; der Editor zeigt es und lässt es stehen.

### Räume: was um die Strecke herum ist (Teil 31)

Rechts unter „Ganze Strecke“ steht „Umgebung“. Das gilt für neue Strecken; umgebaute behalten den Raum des Spiels.

| Umgebung | Was man sieht |
|---|---|
| Keine | nichts, im Spiel schwarz |
| Wie die Vorlage | den Boden der Vorlage weit unter der Straße |
| Eigener Raum | einen Boden und vier Wände mit Bildern, im Spiel und in beiden Ansichten |

Beim ersten Mal ist der eigene Raum der Garten. Mit einem Klick auf „Küche“ oder „Kinderzimmer“ tauschst du alles aus, das ist ein Schritt für
„Rückgängig“. Danach änderst du, was du möchtest:

- **Boden des Raums:** ein Bild, es liegt gekachelt auf dem ganzen Boden.
- **Wände des Raums:** ein bis zwölf Bilder, sie laufen der Reihe nach um den Raum und fangen dann von vorn an. Ein Klick auf ein Bild ändert es, `×` nimmt es weg, `+` hängt eins an.
- **Zweite Reihe darüber:** macht die Wände doppelt so hoch, zum Beispiel für Himmel.
- **Wandabstand:** so weit stehen die Wände von der Straße weg, 800 bis 6000.
- **Boden tiefer:** so weit liegt der Boden unter der tiefsten Stelle der Straße, 0 bis 3000.
- **Licht und Schatten:** macht es in den Ecken und um die Möbel dunkler. Die fertigen Räume haben das schon an.

Die Bilder zählen bei „Bilder belegen“ mit. Reicht der Platz nicht, nimm weniger verschiedene Bilder; dasselbe Bild mehrmals kostet nur einmal.
Farben und Bilder mit 256 Farben (Block-Paletten) gehen im Raum nicht. Steht Deko hinter der Wand, sagt es ein Hinweis unten.

#### Möbel

Die fertigen Räume sind eingerichtet, in der Küche liegt die Strecke auf einem großen Tisch. Eigene Möbel stellst du mit „Möbel setzen“ oben links
(oder Taste M) auf: ein Stück aussuchen, dann klicken. Dafür braucht die Strecke einen eigenen Raum.

| Aktion | Bedienung |
|---|---|
| Etwas auf ein Möbelstück stellen | beim Setzen darauf klicken (Stücke für die Wand stehen immer auf dem Boden) |
| Wählen | anklicken, auch in 3D; mit Umschalt mehrere |
| Verschieben | ziehen oder Pfeiltasten |
| Drehen | „Drehen“, immer eine Vierteldrehung |
| Verdoppeln, Löschen | Strg+D, Entf |

Rechts stehen Breite, Tiefe, Höhe und die Bilder für vorne, die Seiten und oben; Tische haben kein „vorne“. Eigene Fotos passen quadratisch, 4:3 oder 16:9, bei 3:2 schneide sie vorher zu. „Über dem Boden“ hebt ein Stück an.

- **An der Wand:** Schränke, Betten und Ähnliches stehen mit dem Rücken an der Wand und bleiben dort, wenn der Raum wächst. Ziehst du sie zu einer anderen Wand, drehen sie sich mit.
- **Tisch unter der Strecke:** steht unter der ganzen Strecke und wächst mit ihr. „Boden tiefer“ bestimmt, wie hoch er ist, und was darauf steht, geht mit. Es gibt ihn einmal.
- Möbel sind Kulisse, niemand stößt dagegen. Ragt eins in die Straße, sagt es ein Hinweis unten. Zum Anstoßen nimm ein Hindernis.
- Das Spiel malt die Straße immer über die Möbel. Ein hohes Stück vor der Straße sieht deshalb falsch aus; hinter oder in die Mitte damit.
- Bis zu 100 Stück passen in einen Raum.

### 3D-Vorschau (Teil 20)

![Der Alpsee-Ring in beiden Ansichten: links von oben, rechts in 3D](bilder/strecken-editor-3d.png)

Oben schaltest du zwischen **2D**, **Beides** und **3D** um, oder mit der Taste `3`. Der Editor merkt sich die Wahl. Gezeichnet
wird in der 2D-Ansicht und im Höhenprofil; die 3D-Ansicht bewegt sich dabei mit.

| Aktion in 3D | Bedienung |
|---|---|
| Drehen und neigen | ziehen |
| Schieben | mit der rechten Taste oder mit Umschalt ziehen |
| Zoomen | Mausrad, auf die Stelle unter dem Zeiger zu |
| Punkt, Hindernis, Deko oder Möbel wählen | anklicken, mit Umschalt mehrere |
| Ganze Strecke zeigen | „Einpassen“ oder Taste F (für die Ansicht, die du zuletzt benutzt hast) |
| Runde abfahren | „Fahrt“, dann „Start“; der Regler springt an eine Stelle, `1×` schaltet auf dreifaches Tempo |

**Fahrt** zeigt die Straße so, wie die Kamera des Spiels sie zeigt: steil von oben, immer in dieselbe Himmelsrichtung. Der gelbe
Punkt ist die Stelle, an der die Figur wäre. Du kannst dabei weiter zeichnen. Bewegen lässt sich die Kamera nur bei „Frei“.

Das zeigt die Vorschau nicht:

- Figuren. Bilder und Texturen zeigt nur die 3D-Ansicht, von oben steht dort ihre Durchschnittsfarbe.
- Die Ränder von Brücken tragen kein Bild, nur eine Farbe. Hat eine Wand eine Textur mit Löchern, scheint in der Vorschau auch ihre Rückseite durch.
- Deko und Brücken aus Blender sind graue Körper in ihrer Höhe. Hindernisse sind immer flach oben, auch auf schräger Straße, und reichen bis zu ihrer tiefsten Stelle hinunter, wie im Spiel.
- Auf Hügeln folgt die Kamera im Spiel etwas verzögert, in der Vorschau sofort.

Steht dort „Dieser Browser zeigt hier kein 3D“, geht das Zeichnen in 2D trotzdem. Meist ist dann die Grafikbeschleunigung im Browser aus.

### Name und Bild in der Streckenauswahl (Teil 19)

Rechts unter „Streckenauswahl im Spiel“ siehst du, was das Spiel später zeigt. Du musst nichts einstellen: Ohne Angabe nimmt der
Editor den Namen der Strecke und zeichnet ein Bild deiner Straße. Den kleinen drehenden Umriss daneben rechnet er immer selbst.

- **Zusätzlich zu den Originalen (Teil 28):** Mit diesem Haken, bei neuen Strecken immer gesetzt, steht die Strecke im Spiel auf einer zweiten Seite
  der Streckenwahl. **L1 oder R1** wechselt zwischen Originalen und eigenen Strecken; der Hinweis steht oben rechts im Bild. Das geht im Zeitfahren und
  im Zweikampf, nicht in der Herausforderung. Bis zu 32 eigene Strecken passen, auch mehrere mit derselben Vorlage.
  Die zweite Seite und der Hinweis erscheinen nur, wenn im Hauptmenü unter **Mods** mindestens eine eigene Strecke eingeschaltet ist.
  Rekorde der Originale bleiben unberührt. Eigene Strecken haben eigene Rekorde. Rekord und schnellste Runde (als Geist im freien Zeitfahren) bleiben gespeichert, bis du die Strecke änderst.
  **Bonusstrecken** ersetzen immer das Original: Sie sind keine Rundkurse, und das Spiel hat für sie kein Zeitfahren.
  Kennt das Spiel die zweite Seite noch nicht (ältere Fassung), sagen „Fahren“ und „Installieren“ das.
  Ohne den Haken tritt die Strecke wie früher an die Stelle des Originals. So bleibt es auch bei Strecken, die du vor Teil 28 angelegt hast,
  bis du den Haken setzt und neu baust.

- **Name:** Das Spiel kennt nur Großbuchstaben, Ziffern, Leerzeichen und `! " - . / : ?`. Umlaute werden zu AE, OE, UE und SS, alles
  andere fällt weg. Wie viele Zeichen passen, hängt davon ab, wo die Strecke steht. Auf der zweiten Seite sind es höchstens 19, sonst:

  | Ersetzte Strecke | Zeichen |
  |---|---|
  | Mice N Easy | 14 |
  | Blade Runners, Half Pipe Dream | 18 |
  | All Over The Shop, Blueprint Sprint | 19 |

  Viele breite Buchstaben (M, W) können auch einen kürzeren Namen zu breit machen. Der Editor sagt es unter dem Feld. Ein selbst eingetragener
  Name, der nicht passt, hält das Bauen an; ein vom Streckennamen übernommener wird gekürzt.
- **Eigenes Bild wählen:** Jedes Bild, das der Browser öffnen kann. Im Spiel ist es 128 × 64 Punkte groß, die Mitte im Verhältnis 2:1
  bleibt stehen, der Rand läuft in das Blau des Menüs aus. Der Editor legt eine verkleinerte Fassung als `menue.png` in den
  Streckenordner und überschreibt dabei nichts. Mit „Gezeichnetes Bild nehmen“ gilt wieder das gezeichnete.

Im Streckenordner steht das in `track.json`, alle Angaben sind freiwillig:

```json
"menue": {"name": "BERGTAL", "bild": "menue.png", "zusaetzlich": true}
```

Das geht auch bei umgebauten Strecken des Spiels. Ohne `menue` behalten sie ihr Bild, und ihren Namen, wenn sie nie im Editor gespeichert wurden (`editor.json`).
Ein PNG von Hand darf höchstens so viele Bildpunkte haben wie 2048 × 2048. Pakete, die vor Teil 19 gebaut wurden, zeigen weiter den alten Namen;
einmal neu bauen genügt.

### Bauen, fahren, installieren

- **Bauen** speichert und legt das Paket in den Unterordner `paket` der Strecke.
- **Fahren** baut bei Bedarf und startet das Spiel gleich im Rennen auf dieser Strecke, ohne Vorspann und Menü.
  Mit einer älteren Fassung des Spiels sagt der Editor, wo sie im Menü steht. Deine Mods, Einstellungen und
  Speicherkarten bleiben dabei, wie sie sind; andere eigene Strecken sind für diesen Start aus. Übersetzten Spielcode
  legt das Spiel wie immer in seinem `cache` ab.
- **Im Spiel installieren** kopiert das Paket nach `mods/installed`. Einschalten musst du es im Launcher unter Mods. Große eigene Bilder kommen
  in den Ordner der HD-Texturen, nach `replacements/mmtrack`; deine anderen Bilder dort bleiben unberührt.
- **Als Datei** packt alles in eine Datei `paket/<Name>.psxmod`, mit den großen Bildern. Bei mehreren Strecken fragt der Editor, welche hinein sollen, baut die fehlenden
  und legt `<Paketname>.psxmod` in den Streckenordner: höchstens 32 zusätzliche Strecken, 256 MB und je ersetzter Originalstrecke eine. Im Spiel ist jede einzeln schaltbar. Damit kommt die Strecke auf dein Tablet: dort im Startmenü unter
  „Eigene Strecken“ hinzufügen. Die Datei enthält Daten deiner Disc, sie ist nur für deine eigenen Geräte.
- **Strecke weitergeben:** `python3 -m tools.mmtrack pack` legt neben das Paket einen Ordner `<id>-hd` mit den großen Bildern und einer `LIESMICH.txt`,
  die sagt, wohin sie gehören. Gib nur Bilder weiter, die du weitergeben darfst.

### Editor und Blender

Beide arbeiten mit demselben Streckenordner. Hindernisse auf der Straße bearbeiten beide, ebenso die Deko aus dem Editor. Änderst du ein solches Teil in Blender, bleibt es ab dann so stehen. Andere Deko, Brücken und was auf ihnen steht zeigt
der Editor als graue Umrisse und lässt sie stehen. Hast du die Straße in Blender geändert, setzt der Editor seine Punkte neu und sagt das.

Ändert sich die Datei, während sie im Editor offen ist, fragt er beim Speichern. „Meine behalten“ nimmt den Verlauf der Straße
aus dem Editor und alles, was du dort geändert hast, auch die Hindernisse auf der Straße und die Deko aus dem Editor. Der Rest kommt aus der Datei, auch Fahrlinie, Startplatz und Bilder.

**In der anderen Richtung** fragt Blender, bevor es eine neuere Straße, Fahrlinie oder einen neueren Start überschreibt. Das gilt für
„In Streckenordner schreiben“, „Mod bauen“ und „Fahrlinie um Hindernisse legen“. „Überschreiben“ nimmt die Straße aus Blender. Willst
du die aus dem Editor behalten, brich ab und importiere den Ordner in einer neuen Blender-Datei. Eine `.blend` aus der Zeit vor
dieser Prüfung fragt beim ersten Schreiben immer.

### Wo was liegt

| Was | Ort |
|---|---|
| Punkte und Griffe, Name, Mod-ID | `editor.json` neben `track.json` |
| Ordner-Einstellungen | `~/.config/mmtrack/editor.json` (Windows: `%APPDATA%\mmtrack`) |
| Sicherung nicht gespeicherter Änderungen | `sicherungen/` daneben |
| Testspiel mit eigenen Speicherkarten | `testspiel/` daneben, Karten in `testspiel/karten` |

Unter Windows ist der Editor noch nicht ausprobiert.

## Was du brauchst

- deine eigene Disc als `.cue` + `.bin` (PAL, SLES-01921),
- dieses Repository (Python 3, nur Standardbibliothek),
- Blender 4.2 oder neuer (getestet: 5.2 LTS),
- das gebaute Spiel (`build-release/`).

Streckenordner und Mods enthalten Spieldaten. Lege sie **außerhalb** des Repositorys ab.

## 1. Streckenordner exportieren

```bash
python3 -m tools.mmtrack export <cue> RATMAZE1 ~/strecken/ratmaze1
```

Der Ordner enthält:

- `track.json`: Polygone, Bodenhöhen und Ideallinie, nur ganze Zahlen;
- `textures/*.png`: die bearbeitbaren Texturen.

Mice N Easy ist `RATMAZE1`. `python3 -m tools.mmtrack info <cue> <STRECKE>` zeigt eine Übersicht.

## 2. Add-on installieren

- **Bearbeiten → Einstellungen → Add-ons → Von Datei installieren**: den Ordner
  `tools/blender/mmtrack_blender` als Zip packen und auswählen.
- Alternativ `tools/blender/mmtrack_blender` in den Add-on-Ordner von Blender verlinken.

In den Add-on-Einstellungen eintragen:

| Feld | Inhalt |
|---|---|
| Repo-Ordner | dieses Repository (dort liegt `tools/mmtrack`) |
| Disc (.cue) | deine Disc |
| Mod-Ausgabe | z. B. `<Spielordner>/mods/installed` |
| Mod-ID | z. B. `mmtrack.meinestrecke` |

Die Buttons findest du in der 3D-Ansicht in der Seitenleiste (N) unter dem Reiter **mmtrack**.

## 3. In Blender bearbeiten

**Streckenordner importieren** lädt den Ordner in die Sammlung `mmtrack`:

| Objekt | Bedeutung |
|---|---|
| `mm_list_NNN` | eine Polygonliste. Gleiche Positionen teilen sich einen Eckpunkt; verschiebst du ihn, wandern alle Polygone daran mit. |
| Flächen mit Attribut `mm_wall = 1` | Grundriss einer Wand. Verschiebst du diese Fläche, verschiebt sich die Wandkollision (Quader und Kantenbaum folgen beim Bauen). Die sichtbaren Wandflächen verschiebst du mit. |
| `mm_floor_sS_oO` (Empty) | Bodenebene. Die Höhe steht in der Eigenschaft `mm_floor_z` (Spieleinheiten, kleiner = höher). |
| `mm_racing_line` | Fahrlinie der Computerfahrer, in Fahrtrichtung. Punkte verschieben, hinzufügen und löschen (siehe „Fahrlinie“). |
| Materialien `mm_tex_…` | Texturen als Bilder. Malen, dann das Bild speichern (oder einfach exportieren: geänderte Bilder werden mitgespeichert). |

Maßstab: 1 Blender-Meter = 1000 Spieleinheiten, Blender-Z zeigt nach oben. Beim
Export wird auf ganze Zahlen gerundet; unveränderte Ecken bleiben exakt.

## 4. Exportieren und Mod bauen

- **In Streckenordner schreiben** schreibt `track.json` und geänderte Texturen zurück.
  Passt die Struktur nicht mehr (Fläche gelöscht oder hinzugefügt, Objekt umbenannt,
  Kurve der Fahrlinie umbenannt), bricht der Export mit einer Meldung ab und schreibt nichts.
- **Mod bauen** schreibt den Ordner, prüft alles und baut das Mod-Paket
  `<Mod-Ausgabe>/<Mod-ID>/1.0.0/`. Fehler erscheinen oben in Blender.

Ohne Blender geht dasselbe auf der Kommandozeile:

```bash
python3 -m tools.mmtrack build <cue> ~/strecken/ratmaze1 --out neu.GT
python3 -m tools.mmtrack pack  <cue> RATMAZE1 ~/strecken/ratmaze1 --out <Spielordner>/mods/installed --id mmtrack.meinestrecke
```

## 5. Im Spiel

Im Launcher unter **Mods** das Feature „Circuits“ des Pakets einschalten. Die Strecke
steht auf der zweiten Seite der Streckenwahl (L1 oder R1), oder sie ersetzt das Original, auch im Zweikampf und Teamzweikampf.
`pack --ersetzen` packt sie in jedem Fall als Ersatz, `pack --platz 7` legt sie auf einen bestimmten Punkt der zweiten Seite.

**Netplay:** Alle Spieler brauchen dasselbe Paket. Gib den Streckenordner weiter
(nicht das Paket, es enthält Spieldaten). Jeder baut damit aus seiner eigenen Disc. Der
Build ist bytegleich, Peers mit anderem Inhalt werden abgewiesen.

## Wände und Hindernisse hinzufügen (Teil 4 und 5)

Neue Wände sind Kollisionsblöcke: Die Figuren prallen ab oder gleiten entlang. Seit Teil 5
sind sie im Spiel auch zu sehen (Wände und Deckel im Stil einer Originalwand der Strecke,
siehe „Hindernisse sichtbar machen“). Mit `visible: false` bleiben sie unsichtbar wie in Teil 4.

1. Eine Fläche auf den Boden zeichnen, als eigenes Mesh-Objekt (z. B. Ebene oder Kreis,
   Ecken in der Draufsicht setzen). Jede Fläche des Objekts wird ein Hindernis. Die Höhe der
   Unterkante entscheidet nur, ob es auf einem deiner eigenen Böden steht (siehe „Hindernisse und
   Start auf Brücken (Teil 16)“); auf dem Boden der Strecke zählt nur x/y.
2. Objekt auswählen, **Als Hindernis markieren**. Das setzt die Eigenschaft `mm_block = 1`
   und hängt das Objekt in die Sammlung `mmtrack`.
3. Optional die Höhe über dem Boden: Eigenschaft `mm_height` (ganze Zahl, Spieleinheiten,
   Standard 754 wie die Originalwände).
4. **Mod bauen**. In `track.json` stehen die Hindernisse unter `blocks`
   (`{"polygon": [[x, y], …], "height": …}`); dort kann man sie auch von Hand eintragen.

Regeln:

- Die Form darf beliebig sein (auch L- oder U-förmig), sich aber nicht selbst schneiden.
  Der Build zerlegt sie in konvexe Stücke; jedes Stück ist ein Wand-Quader.
- Auf dem Boden der Strecke liegt ein Hindernis ganz auf **einer** Bodenebene (Sektion). Über eine Sektionsgrenze
  hinweg: in zwei Flächen teilen. Wo sich zwei Bodenebenen überdecken, `section` in
  `track.json` angeben.
- **Die Computerfahrer bleiben daran hängen**, wenn ihre Fahrlinie hindurchführt: Sie fahren
  die Linie ab und stoßen gegen den Klotz. Abhilfe: die Fahrlinie mit **Fahrlinie um
  Hindernisse legen** herumführen (siehe „Fahrlinie“). `build` und `pack` melden jede
  Stelle, an der die Linie durch ein Hindernis läuft.
- Immer vom Streckenordner aus weiterarbeiten, nicht von einer gebauten `.GT`: Der Build
  fügt die Hindernisse jedes Mal neu in die Originalstrecke ein.
- Jedes Hindernis kostet etwas Speicher (gut 150 Bytes je Stück); die Grenze aus Teil 3
  gilt, `pack` meldet, wenn es zu viel wird.

Meldungen und was hilft:

| Meldung (Anfang) | Abhilfe |
|---|---|
| „Weniger als 3 Ecken“ / „Die Fläche ist 0“ | Fläche mit mindestens 3 Ecken zeichnen. |
| „Der Umriss schneidet oder berührt sich selbst“ | Ecken so legen, dass sich keine Kanten kreuzen; sonst in zwei Flächen teilen. |
| „liegt über mehreren Sektionen“ | An der Sektionsgrenze in zwei Flächen teilen. |
| „liegt auf keiner waagrechten Bodenebene“ | Fläche ganz auf einen waagrechten Boden der Strecke legen. Ihre Rampen und schrägen Böden gehen nicht; dort eine eigene befahrbare Fläche darüberlegen und das Hindernis daraufstellen (Teil 16). |
| „liegt auf mehreren Bodenebenen … section angeben“ | In `track.json` beim Hindernis `"section": N` eintragen. |
| „… Objekte (Grenze 1000)“ | Weniger oder größere Hindernisse in dieser Sektion. |
| „Wand-Vorfilter übereinander (Grenze 16)“ | Hindernisse weiter auseinander stellen oder zu größeren Flächen zusammenfassen. |
| „mm_height muss eine ganze Zahl sein“ / „height …“ | Ganze Zahl von 1 bis 32767 eintragen. |
| „Unbekannte Streckenobjekte“ | Für ein neues Hindernis „Als Hindernis markieren“; sonst das Objekt aus `mmtrack` entfernen. |

## Hindernisse sichtbar machen (Teil 5)

Jedes Hindernis ist standardmäßig sichtbar. Der Build setzt Wände rundum vom Boden bis zur
Höhe und einen Deckel darauf, genau auf den Grundriss der Kollision.

- **Wandstil:** Die Wände kopieren eine Originalwand der Strecke, mit Farbe, Licht und
  Textur. Zur Wahl stehen die Texturen texturierter Originalwände (Name wie unter `textures`,
  z. B. `0015_7fc0`) und `beleuchtet`, die untexturierten Wände, die das Spiel selbst
  beleuchtet. Auf Mice N Easy (RATMAZE1) sind das die Glaswände; es ist dort der einzige Stil.
  Halbtransparente Wände werden nicht angeboten.
  - In Blender: Panel **Wandstil**, Menü mit den Stilen der Strecke; „Automatisch“ nimmt
    den Stil der nächsten Originalwand.
  - In `track.json`: `"style": "…"` beim Hindernis; fehlt es, gilt automatisch.
  - Eine Kachel ist so groß wie die Originalwand, von der der Stil stammt. Längere Wände
    werden gekachelt, kürzere Kanten bekommen eine gekürzte Kachel.
- **Unsichtbar:** in Blender **Sichtbar umschalten** (Drahtgitter = unsichtbar), in
  `track.json` `"visible": false`. Dann gilt Teil 4: nur Kollision.
- **Höhe:** Sichtbare Hindernisse sind höchstens 3000 hoch (bis dahin im Spiel geprüft);
  unsichtbare bis 32767.
- **Vorschau in Blender:** Sichtbare Hindernisse werden beim Import als Klotz in ihrer Höhe
  angezeigt. Für den Build zählt weiter nur die Grundfläche. Die Texturvorschau auf dem Klotz
  ist nur grob.
- **Speicher:** Ein sichtbares Hindernis kostet deutlich mehr als ein unsichtbares. Beispiel:
  drei Hindernisse auf Mice N Easy brauchen sichtbar 3340 Bytes, unsichtbar 608. Die
  Bildrate hat sich im Test nicht verändert, auch mit 800 Klötzen nicht.
- Die Computerfahrer bleiben an Hindernissen hängen, durch die ihre Fahrlinie führt (siehe
  oben und „Fahrlinie“).

### Farbige Hindernisse (Teil 6)

Mit dem Wandstil `farbe:RRGGBB` (Hex wie in Bildprogrammen, z. B. `"style": "farbe:c05030"`)
wird ein Hindernis deckend in dieser Farbe gezeigt. Der Deckel hat die volle Farbe, die
Seiten sind je nach Richtung etwas dunkler, damit der Klotz räumlich wirkt. Das ist der Weg
für massive Klötze auf Strecken, die nur Glaswände haben, wie Mice N Easy.

- In Blender: **Farbe wählen …** im Panel öffnet einen Farbwähler; die Vorschau zeigt den
  Klotz in der Farbe.
- Als Vorlage dient eine einfarbige, deckende Originalfläche der Strecke. 38 von 41 Strecken
  haben eine; auf den anderen gibt es eine Meldung.
- Strecken ganz ohne Originalwand-Stil, aber mit Farbvorlage: Hindernisse ohne `style` werden
  grau (`farbe:a0a0a0`).
- Speicher: weniger als der Glasstil, weil die Kacheln größer sind (Beispiel: zwei farbige
  Klötze auf Mice N Easy 936 Bytes).

| Meldung (Anfang) | Abhilfe |
|---|---|
| „Wandstil … gibt es auf dieser Strecke nicht (vorhanden: …)“ | Einen der genannten Stile nehmen oder `style` weglassen. |
| „Stil … Farbe als farbe:RRGGBB angeben“ | Genau sechs Hex-Ziffern nach `farbe:`. |
| „Die Strecke hat keine Vorlage für farbige Wände“ | Auf dieser Strecke (3 von 41) einen anderen Stil nehmen oder `visible: false`. |
| „Die Strecke hat keine Originalwand als Vorlage“ | Auf dieser Strecke gibt es weder Stil noch Farbvorlage; `visible: false` setzen. |
| „sichtbare Hindernisse sind höchstens 3000 hoch“ | Niedriger bauen oder `visible: false`. |
| „visible muss true oder false sein“ / „mm_visible muss 0 oder 1 sein“ | Wert korrigieren (Blender: Schalter benutzen). |
| „style muss ein Name sein“ / „mm_style …“ | Stil über das Menü wählen. |
| „Polygon … läge zu weit hinter der ersten Liste“ | Zu viele neue Flächen in dieser Sektion (grob 250 KB): weniger oder niedrigere sichtbare Hindernisse, oder einige unsichtbar. |

## Fahrlinie (Teil 7)

Die Computerfahrer fahren eine Linie aus Punkten ab (`mm_racing_line` in Blender,
`racing_line` in `track.json`). Sie steht in Fahrtrichtung; der erste Punkt ist Punkt 0, an ihm
zählt das Spiel die Runden.

**Von Hand:** In Blender die Kurve bearbeiten (Tab): Punkte verschieben, mit Unterteilen
oder Extrudieren hinzufügen, mit X löschen. Der erste Kurvenpunkt bleibt immer Punkt 0;
verschieben darfst du ihn, löschen nicht. Ein neuer Punkt übernimmt die übrigen Werte
(Breite, Richtung) von seinem Vorgänger. Zwischen 3 und 255 Punkte (das Spiel speichert die Punktnummer in einem Byte).

**Automatisch:** Der Knopf **Fahrlinie um Hindernisse legen** (oder
`python3 -m tools.mmtrack line <cue> <ORDNER>`) schreibt erst die Szene in den Ordner und legt
dann die Linie mit 300 Einheiten Abstand um jedes Hindernis: auf der kürzeren Seite, die ganz
auf dem Boden des Hindernisses liegt und keine Originalwand und kein anderes Hindernis
schneidet. Auf einer Brücke bleibt der Umweg auf der Brücke (Teil 16). Punkte zu nah am Hindernis fallen weg. Dicht beieinanderliegende Hindernisse
werden gemeinsam umfahren. Ein zweiter Druck ändert nichts mehr. Die Kurve in Blender wird
danach neu aufgebaut.

Auf **ganz neuen Strecken** (Teil 17) brauchst du den Knopf seit Teil 21 nicht mehr: Solange die Fahrlinie automatisch ist, weicht sie beim Bauen
und im eigenen Editor von selbst aus. Der Knopf macht daraus eine eigene Linie, die danach nicht mehr mitgeht, wenn du Hindernisse verschiebst.

**Von der Straße hinunter** führt ein Umweg nur dort, wo auch die Linie vorher in der Nähe schon hinunterfiel, und kaum tiefer. Dann warnt der
Knopf: „Der Umweg um Hindernis N verlässt bei (x, y) die Straße, wie die Fahrlinie dort schon vorher; bitte im Spiel prüfen.“ Das steht **nur
beim Knopf** (und bei `line`), nicht noch einmal beim Bauen. Gibt es keinen solchen Weg, bleibt die Linie, wie sie ist, und die Meldung nennt die Stelle.

Was im Hintergrund passiert: Das Spiel merkt sich in jeder Bodenzelle, auf welchen
Linienpunkt man dort zufährt; die Computerfahrer kommen nur über diese Nummern weiter.
Werden Punkte hinzugefügt oder gelöscht, beschriftet der Build diese Zellen mit um. Auch die Runden
des Spielers zählen über diese Nummern: Er muss jeden Punkt der Reihe nach antreffen. Fehlt an einer
geänderten Stelle einer, etwa weil Punkte dichter liegen als eine Zelle breit ist, verteilt der Build
die Zellen dort neu.
Geht es nicht, sagt ein Hinweis, um welchen Punkt es geht. Der Build prüft die Fahrt auf der Linie und bis zu
100 Einheiten links und rechts davon, an den geänderten Stellen. Lücken, die schon die Originallinie dort hat, meldet er nicht.
Weiter neben der Linie, etwa auf der anderen Seite des Hindernisses, passt der Build die Nummern benachbarter Zellen aneinander
an: So zählt die Runde auch dort, und die Computerfahrer kreisen nicht hinter dem Hindernis. Nicht überall geht das ganz auf.
Bleibt neben einem Hindernis ein Sprung übrig, kommt meist ein Hinweis; einzelne schräge Wege können auch ohne Hinweis einen Punkt verpassen.

**Rücksetzorte:** Wer ausscheidet, kommt an einem festen Ort der Strecke zurück, je nachdem, wie weit er in der Runde
schon war. Änderst du die Fahrlinie, passt der Build diese Orte an: Orte an der neuen Linie bleiben und bekommen nur ihre
neue Entfernung vom Start; Orte an einem Stück, das die Linie nicht mehr benutzt, rücken auf die neue Linie. Dabei meidet er
tödlichen Boden, Lücken, massive Körper, eigene Hindernisse und fremde Straßen. Dünne Originalwände prüft er dort nicht. Führe die Linie deshalb
nur, wo eine Figur stehen kann. Zu tun hast du dafür nichts; ohne geänderte Linie bleiben alle Orte, wie sie waren.

**Ältere Strecken einmal neu bauen:** Hast du vor Teil 15 eine Strecke mit geänderter Fahrlinie gebaut, auch per Knopf, baue sie
einmal neu. Vorher passten die Rücksetzorte nicht zur neuen Linie. Hat sich die **Zahl** der Punkte geändert, konnte die Figur außerdem neben der
Fahrbahn zu Unrecht ausscheiden. Am Ordner musst du nichts ändern. Im Netplay brauchen danach alle das neue Paket.
Dasselbe gilt seit Teil 16 für einige weitere Strecken, siehe „Welche Strecken einmal neu bauen?“.

**Bauzeit:** Nach einer geänderten Linie dauert der Build etwas länger, weil er die Fahrt nachrechnet. Gemessen: gut 1 s auf RATMAZE1,
8 s auf FIGEIGHT, 12 bis 15 s auf ROLLERCO, 20 s auf FROZENPO.

Ordner aus Teil 1–6 (Linie mit `next`) gehen weiter, solange die Punktzahl gleich bleibt; der
erste Export aus Blender oder `line` schreibt sie im neuen Format.

| Meldung | Was hilft |
|---|---|
| „Hinweis: Die Fahrlinie läuft durch Hindernis N (zwischen Punkt i und j)“ | i und j zählen ab 1. Knopf **Fahrlinie um Hindernisse legen** oder die Kurve von Hand herumführen. Nur ein Hinweis, der Build geht trotzdem. |
| „Hindernis N blockiert die Fahrlinie, kein Platz zum Ausweichen“ (auf neuen Strecken hält das den Bau an) | Auf keiner Seite sind 300 Einheiten Platz bis zur Wand oder zum Bodenrand. Hindernis schmaler machen oder versetzen, oder die Linie von Hand legen. Folgt „Daneben geht es bei (x, y) von der Straße hinunter“ oder „Daneben steht bei (x, y) eine Wand“, siehst du dort, woran es liegt. Weitere Meldungen zum Knopf an Brücken stehen in Teil 16. |
| „Punkt 0 … liegt im Hindernis N oder näher als 300 daran“ | Hindernis oder den ersten Kurvenpunkt verschieben. |
| „Punkt 0 … muss als erster Punkt in der Liste stehen“ / „… fehlt“ | In Blender den ersten Kurvenpunkt nicht löschen; in `track.json` den Eintrag mit `id: 0` nach vorn. |
| „… im alten Format (mit next) und hat N Punkte statt M“ | Ordner neu exportieren oder in Blender importieren und wieder exportieren. |
| „Die Linie dieser Strecke hat eine Abzweigung“ | NURSERY und RATMAZE2: nur Punkte verschieben, auch um ein Hindernis herum; der Knopf geht dort nicht. |
| „Hinweis: Fahrlinie, Punkt N (x, y): Das Spiel erkennt diesen Punkt … nicht“ | Die Runden des Spielers zählen nicht. N zählt ab 1 in Fahrtrichtung. Meist liegen dort zu viele Punkte in einer Bodenzelle: weiter auseinander setzen oder den Punkt löschen. Bei mehr als fünf Punkten nennt ein Hinweis alle zusammen. |
| „… nicht überall, wenn man bis zu 100 neben der Linie fährt“ | Auf der Linie zählen die Runden, knapp daneben kann ein Punkt ausfallen. Punkte dort weiter auseinander setzen, oder das Stück gerader führen. |
| „… vielleicht nicht, wenn man weiter neben der Linie fährt, etwa auf der anderen Seite des Hindernisses“ | Entlang der Linie zählen die Runden. Weiter daneben kann auf manchen Wegen ein Punkt ausfallen. Punkte dort weiter auseinander setzen, das Hindernis versetzen oder die andere Seite versperren. |
| „Die Linie braucht mindestens 3 und höchstens 255 Punkte“ | Punkte hinzufügen oder löschen. |
| „Hinweis: Rücksetzort N: An der Fahrlinie um (x, y) ist kein sicherer Platz …“ | Nichts, wenn es dich nicht stört: Wer dort ausscheidet, kommt am Ort davor zurück. Sonst die Linie an dieser Stelle auf festen Boden der eigenen Straße legen. |
| „Hinweis: Rücksetzort N (x, y): Dort oder ein Stück dahinter liegt jetzt tödlicher Boden …“ | Die Fahrlinie ist die originale, der Rücksetzort bleibt also, wo er ist. Dein Hindernis oder deine Fläche liegt darauf oder in Fahrtrichtung dahinter, wo das Spiel die Figur auch hinsetzen kann: verschieben. Unter freiem Himmel wirkt ein Hindernis bis 1960 über seiner Oberkante als Wand; liegt eine Straße oder eigene Fläche darüber, endet es seit Teil 16 darunter. |
| „Hinweis: Für den fliegenden Start im Zeitfahren ist an der neuen Fahrlinie kein sicherer Platz …“ | Die Linie kurz vor dem Start auf festen Boden legen, wenn du die Strecke im Zeitfahren nutzt. |

Im Test (RATMAZE1, Klotz 400 × 400 auf der Linie): Ohne Umweg bleiben die Computerfahrer am
Klotz hängen; mit Umweg fahren sie drei Runden ins Ziel, keiner berührt den Klotz. Netplay
mit zwei Spielern läuft gleich.

## Startplatz (Teil 8)

Die ganze Startaufstellung hängt an einem Punkt: dem Pfeil `mm_start` in Blender (`start` in
`track.json`: `x`, `y`, `z` und `angle` in Grad, 0 = +x, gegen den Uhrzeigersinn). Verschiebst
du den Pfeil, wandern alle Fahrer mit; drehst du ihn um die Hochachse, dreht sich die Aufstellung
um ihn, und die Fahrer fahren in die neue Richtung los. Die kleinen Kugeln am Pfeil zeigen die
vier vermessenen Plätze (der Spieler steht an Kugel 1); sie werden nicht exportiert. Einzelne
Plätze lassen sich nicht verschieben, die Abstände stehen im Spielprogramm.

- **Fehler** (der Build bricht ab): Ein Platz steht in einem eigenen Hindernis auf derselben
  Ebene oder in einer Wand der Strecke. Blender warnt schon beim Exportieren.
- **Hinweise** (der Build läuft): Der Start liegt mehr als 2048 Einheiten von Punkt 0 der
  Fahrlinie entfernt (dort beginnt die Rundenzählung), die Startrichtung weicht mehr als 90°
  von der Fahrlinie ab, oder Rivalen können beim Start eine Runde geschenkt bekommen (siehe
  „Start auf einer Brücke“ in Teil 16; das gilt auch ohne Brücke).
- Ob die Fahrer auf dem Boden der Strecke stehen, prüft das Werkzeug nicht: die Bodenerkennung ist dafür nicht
  verlässlich. Nur beim Start auf einer eigenen Fläche meldet es Plätze, die daneben liegen. Die Höhe `z`
  kommt aus dem Pfeil; setz ihn auf den Boden.
- Unbekannt sind der Platz des 5. Fahrers und die Aufstellung im Vs-Modus mit bis zu 8 Fahrern.
- Bleibt der Pfeil, wo er war, ändert sich an den Startdaten nichts.

## Deko (Teil 9)

Deko ist alles, was man nur sieht: Bögen, Schilder, schräge Bretter, schwebende Platten. Man
fährt hindurch, es gibt keine Kollision (dafür sind die Hindernisse da).

1. Ein beliebiges Mesh in Blender modellieren, auswählen, im Panel „Als Deko markieren“. Es heißt
   dann `mm_decor_<name>`.
2. Das Aussehen kommt aus dem Material jeder Fläche:
   - `mm_tex_<textur>`: eine Textur der Strecke (die Materialien gibt es nach dem Import). Die UVs
     zählen: 0..1 ist die ganze Textur; ohne UVs liegt sie einmal auf der Fläche. UVs außerhalb
     0..1 (Kacheln) gehen nicht: die Fläche dann unterteilen.
   - `mm_farbe_rrggbb`: eine Farbe, zum Licht schattiert (oben hell, Seiten dunkler). „Farbe
     wählen …“ im Panel setzt sie für alle Flächen der ausgewählten Deko.
   - `mm_beleuchtet`: das helle Glas der Strecke.
   - kein Material: wie bei Hindernissen die nächste Originalwand.
3. Exportieren oder „Mod bauen“ wie sonst.

- Jede Fläche wird von beiden Seiten gezeichnet (das Spiel zeigt freie Flächen sonst nur von
  vorn); die Richtung der Flächen ist also egal.
- **Kanten höchstens 1024 Einheiten.** Große Flächen werden zwar gezeichnet, verdecken aber die
  Fahrer, wenn diese darüber fahren (das Spiel sortiert nach der mittleren Tiefe einer Fläche).
  Große Flächen in Blender unterteilen (Subdivide).
- Vielecke und verbogene Vierecke teilt der Export selbst in Dreiecke.
- Jedes Deko-Objekt hat einen eigenen Namen. Heißen zwei Einträge in `track.json` gleich, nummeriert
  Blender sie beim Import (`bogen`, `bogen.001`) und schreibt sie so zurück; verloren geht keiner.
- Fehler (der Build bricht ab): zu lange Kante, UV außerhalb der Textur, Fläche außerhalb der
  Strecke, unbekannte Textur oder Farbe, Fläche ohne Ausdehnung, zu viele Flächen in einer
  Sektion (einige Tausend).
- Ohne Deko bleibt die Strecke bytegleich.

## Eigene Bilder (Teil 10)

Deko und sichtbare Hindernisse können eigene Bilder tragen: Holz, Schilder, Muster.

1. In Blender ein Material `mm_bild_<name>` anlegen (Name nur aus a-z, 0-9 und _, bis 32
   Zeichen) und darin einen Image-Texture-Knoten mit dem Bild (PNG, JPG, was Blender öffnet).
2. **Deko:** das Material auf Flächen der Deko legen. UV 0..1 ist das ganze Bild; ohne UVs liegt
   es einmal auf der Fläche. Kacheln (UV außerhalb 0..1) geht nicht: die Fläche unterteilen.
3. **Hindernisse:** im Panel „Wandstil“ `bild:<name>` wählen. Die Wände zeigen das Bild in Stücken
   von 1024 Einheiten Breite, in der Höhe einmal ganz (Wände über 1024 Einheiten in gleichen
   Teilen); der Deckel in 1024er-Stücken.
4. Exportieren: das Bild landet als PNG unter `textures/eigene/<name>.png`, der Eintrag in
   `track.json` unter `images` (mit der Größe nach dem Verkleinern). Nur Bilder, die Deko oder
   Hindernisse nutzen, werden geschrieben.

Was der Build daraus macht:

- **Größe:** höchstens 256 × 256 Bildpunkte. Größere Bilder werden verkleinert (die längere Seite
  wird 256, Seitenverhältnis bleibt), kleinere bleiben, wie sie sind.
- **Kleiner im Spiel, groß in HD (Teil 25):** `"seite": 128` (oder 64) am Eintrag in `images` nimmt nur ein Viertel (ein Sechzehntel) des Platzes. In HD
  bleibt das Bild so groß, wie es im Ordner liegt, höchstens achtmal so groß wie im Spiel. So passen viele gemalte Bilder auf eine Strecke. Einen Knopf dafür gibt es noch nicht.
- **Farben:** je nach Stufe (siehe „Farbstufen“) 15 oder 255 Farben plus durchsichtig je Bild.
  Durchsichtig ist, was Alpha unter 128 hat; alles andere wird auf die häufigsten Farbgruppen
  gebracht.
- **Platz:** Die Bilder kommen in VRAM-Stellen, die andere Originalstrecken nutzen und diese frei
  lässt. RATMAZE1 hat 172 freie Kacheln: 8 Bilder 256 × 256, 5 Bilder 256 × 128 und ein kleines
  (128 × 96) passen zusammen hinein. Ein Bild braucht je 128 Bildpunkte Breite und 32 Zeilen eine
  Kachel, die Paletten zusammen eine. SCALECTR hat 8 freie Kacheln in einer Spalte (ein Bild bis
  128 Breite), DOMESTIC keine.
- **Vorlage:** Die Strecke braucht ein deckendes texturiertes Originalpolygon (für Hindernisse ein
  Viereck); fast alle Strecken haben eins.

Fehler (der Build bricht ab), jeweils mit „Bild <name>: …“:

- Bild fehlt oder ist kein lesbares PNG → neu exportieren.
- „hat jetzt … , exportiert war …; neu exportieren“: das PNG wurde nach dem Export ausgetauscht.
- „Bild … gibt es nicht“: ein Stil `bild:<name>` ohne Eintrag in `images` (Material fehlt).
- „UV liegt außerhalb des Bildes“: die Fläche unterteilen statt kacheln.
- „Bilder: n Kacheln fehlen“: kleinere oder weniger Bilder nehmen.
- „keine deckende texturierte Vorlage“: anderen Stil wählen.

Ohne eigene Bilder bleibt die Strecke bytegleich. `pack` lässt zusätzliche VRAM-Kacheln nur an
den freien Stellen zu.

### Farbstufen (Teil 11)

Im Panel steht beim aktiven Objekt mit `mm_bild_`-Material das Feld **Farben**:

| Stufe | Platz (256 × 256) | gut für | in `track.json` |
|---|---|---|---|
| 16 Farben (Vorgabe) | 16 Kacheln | Schilder, Muster, Flächiges | – |
| 16 Farben gerastert | 16 Kacheln | Verläufe, weiche Übergänge | `"raster": true` |
| 16 Farben Blöcke | 16 Kacheln + 16 Paletten | Fotos auf wenig Platz | `"bloecke": true` |
| 16 Farben Blöcke gerastert | 16 Kacheln + 16 Paletten | dasselbe, noch weicher | `"bloecke": true, "raster": true` |
| 256 Farben | 32 Kacheln + Palettenstreifen | Fotos | `"farben": 256` |

- **Gerastert:** Zwischentöne werden beim Build als feines Punktmuster gemischt (Floyd-Steinberg).
  Verläufe haben dann keine Stufen; aus der Nähe sieht man die Punkte. Bei sehr bunten Bildern
  wirkt es körnig.
- **256 Farben:** ein Bildpunkt braucht ein Byte statt eines halben, also je 64 Bildpunkte Breite
  und 32 Zeilen eine Kachel. Die Paletten liegen in Streifen aus 8 freien Kacheln nebeneinander
  (32 Bilder je Streifen). Auf RATMAZE1 passen etwa 4 Bilder 256 × 256 mit 256 Farben, oder
  gemischt (zum Beispiel ein Foto 256 × 128 und drei Bilder 256 × 256 mit 16 Farben). SCALECTR
  hat keinen Streifen frei: dort nur 16 Farben.
- **Bauzeit:** ein 256 × 256-Bild mit 256 Farben braucht einige Sekunden.

Zusätzliche Meldungen:

- „Bild x (256 Farben, w × h) findet keinen Platz; auf 16 Farben stellen oder kleiner machen.“
- „Bilder: keine 8 freien Kacheln nebeneinander für die 256-Farben-Palette; Bilder auf 16 Farben
  stellen.“
- „farben muss 16 oder 256 sein.“ / „raster muss true oder false sein.“ (nur bei von Hand
  bearbeiteter `track.json`).

Ohne `farben` und `raster` baut eine Strecke aus Teil 10 bytegleich.

### Block-Paletten (Teil 12)

Mit **16 Farben Blöcke** wird das Bild in Blöcke von 64 × 64 Bildpunkten geteilt (am rechten und
unteren Rand kleiner); jeder Block bekommt seine eigene Palette mit 15 Farben. Ein Block braucht
nur die Farben seiner Gegend, darum sehen Fotos und bunte Verläufe fast wie 256 Farben aus, belegen
aber nur den Platz eines 16-Farben-Bildes plus eine Palette je Block (64 Paletten passen in eine
Kachel). Das geht auch dort, wo 256 Farben nicht gehen (SCALECTR); DOMESTIC hat weiterhin keinen
Platz für eigene Bilder.

- Benachbarte Blöcke wählen ihre Farben mit einem Rand von 8 Bildpunkten in den Nachbarn, damit an
  den Grenzen keine harten Stufen entstehen; gerastert verwischen die Grenzen zusätzlich.
- Eine Fläche hat auf der PS1 nur eine Palette. Der Build schneidet darum jede Fläche mit einem
  Blockbild (Deko, Wände, Deckel) an den Blockgrenzen in Stücke; in Blender ist nichts zu tun. Ein
  Wandstück mit einem ganzen 256 × 256-Bild wird zu 16 Flächen, Deko zählt doppelt (beide Seiten).
- Mehr Flächen brauchen mehr Speicher der Strecke. Reicht er mit 2 MB nicht, verlangt das Paket
  8 MB RAM; reicht auch das nicht, bricht `pack` ab. In beiden Fällen nennt es zusätzlich: „Bilder
  mit Blöcken brauchen viele Flächen; weniger Blockbilder, kleinere Bilder oder 16 Farben ohne
  Blöcke verwenden.“

Zusätzliche Meldungen (nur bei von Hand bearbeiteter `track.json`): „bloecke muss true oder false
sein.“ / „bloecke geht nur mit 16 Farben.“

Ohne `bloecke` baut eine Strecke aus Teil 10 oder 11 bytegleich.

## Befahrbare Böden und Untergrund (Teil 13)

Eigene Plateaus, Rampen, Schanzen und Fallen: Auf diesen Flächen fahren die Figuren. Jede nach oben
zeigende Fläche eines markierten Meshes wird Boden.

### In Blender

1. Ein Mesh modellieren: eine Ebene, einen Keil als Rampe, einen Quader als Podest. Die Unterkante
   einer Rampe bündig auf den Boden der Strecke setzen.
2. Auswählen und im Panel **Als befahrbar markieren** drücken. Es heißt dann `mm_drive_<name>`.
3. Im Panel einstellen (gilt für das ganze Objekt; für einen anderen Untergrund ein eigenes Objekt
   nehmen):
   - **Untergrund:** Normal, Schanze klein, Schanze mittel, Schanze groß oder Tödlich;
   - **Material:** Nummer in der Materialtabelle der Strecke, Standard 0;
   - **Sichtbar:** 1 = gezeichnet, 0 = unsichtbar (befahrbar bleibt der Boden trotzdem);
   - **Sektion:** erscheint nur, wenn eine gesetzt ist, siehe „Welche Sektion?“. Das X daneben entfernt sie.
4. Das Aussehen kommt wie bei Deko aus dem Material jeder Fläche: `mm_tex_…`, `mm_farbe_rrggbb`,
   `mm_beleuchtet` oder ein eigenes Bild `mm_bild_…`.
5. **Mod bauen**. Dabei erscheinen auch die Hinweise aus der Tabelle unten, jeder als eigene Warnung. Die
   Statuszeile zeigt nur die letzte, alle stehen im Info-Editor. **In Streckenordner schreiben** zeigt sie
   nicht.

Jedes Objekt hat einen eigenen Namen. Heißen zwei Einträge in `track.json` gleich, nummeriert Blender sie beim
Import (`rampe`, `rampe.001`) und schreibt sie so zurück; verloren geht keiner. Dasselbe gilt, wenn in Blender ein
Objekt `rampe` neben `mm_drive_rampe` steht: `mm_drive_rampe` behält den Namen. Sehr lange Namen kürzt Blender.

### In `track.json`

```json
"befahrbar": [
  {"name": "rampe", "faces": [
    {"v": [[11000, 9650, -4194], [11000, 10350, -4194], [11700, 10350, -4344], [11700, 9650, -4344]],
     "style": "farbe:c07030"}]},
  {"name": "plateau", "material": 2, "faces": [
    {"v": [[11700, 9650, -4344], [11700, 10350, -4344], [12400, 10350, -4344], [12400, 9650, -4344]],
     "style": "farbe:30a050"}]},
  {"name": "sprung", "visible": false, "spezial": "schanze", "faces": [
    {"v": [[13300, 9560, -4224], [13300, 10900, -4224], [13600, 10900, -4224], [13600, 9560, -4224]]}]}
]
```

Das Beispiel gehört zu Mice N Easy (RATMAZE1, Boden z −4194; kleineres z = höher): eine Rampe auf ein
Plateau 150 über dem Boden, dahinter eine unsichtbare Schanze.

| Feld | Bedeutung |
|---|---|
| `name` | Name in den Meldungen; am besten jeder nur einmal |
| `faces` | Flächen wie bei Deko: `v` mit 3 oder 4 Ecken [x, y, z] in ganzen Zahlen, dazu `style` und `uv` nach Wunsch. Die Reihenfolge der Ecken bestimmt, wo oben ist: wie im Beispiel; andersherum zeigt die Fläche nach unten. |
| `visible` | `true` (Standard) oder `false` |
| `spezial` | `normal` (Standard), `schanze`, `schanze2`, `schanze3` oder `toedlich` |
| `material` | ganze Zahl, Standard 0 |
| `section` | normalerweise weglassen, siehe „Welche Sektion?“ |
| `offen` | `true` = unten offen (Brücke), `false` (Standard) = massiv bis zum Grund; siehe „Brücken (Teil 14)“ |
| `dicke` | ganze Zahl von 20 bis 1000, Standard 100; wirkt nur mit `offen: true` |

Ohne `befahrbar` bleibt die Strecke bytegleich.

### Untergrund und Material

- **Schanze:** wirft die Figur beim Darüberfahren hoch, je schneller, desto höher; sehr langsam wirkt sie
  nicht. Auf RATMAZE1 mit fast vollem Tempo flog die Figur etwa 100 (klein), 210 (mittel) und
  350 (groß) hoch.
- **Tödlich:** Die Figur scheidet bei der Berührung aus und startet kurz darauf neu. Lege tödliche
  Flächen **nicht auf Start- oder Rücksetzpunkte**. Der Build prüft das nur für Rücksetzorte: Bei originaler
  Fahrlinie gibt er einen Hinweis, bei geänderter verlegt er den Ort.
- **Material** ist ein Eintrag aus der Tabelle der Strecke (je nach Strecke 3 bis 25 Einträge). Er bestimmt
  unter anderem das Höchsttempo. „Material 0“ heißt **Eintrag 0 dieser Tabelle**, nicht „wie der Boden
  darunter“. Eine zu große Nummer lehnt der Build ab und nennt dabei die erlaubten. Die meisten Einträge ändern
  das Tempo nicht (auf RATMAZE1 keiner). Diese bremsen (aus den Daten der Disc gerechnet, nicht gefahren):

  | Höchsttempo etwa | Strecke und Material |
  |---|---|
  | 5 % | HANDHURD 17, RAMPSTEP 13, ROLLERCO 14, SK8BOARD 1, TRAIN1 10, WARGAME 13 |
  | 44 % | GREENHOU 12, WEBWARS 2 |
  | 75 % | RESTAURA 4, SCAFFOLD 11, STUDENT 22, TRAIN2 14, WARGAME 9 |
  | 83 % | CROQUET 5, JAP 1 |

- **Bienen-Strecke (FLYONBEE):** Hier braucht ein eigener Boden ein **Material ungleich 0**, sonst fliegt die Biene
  weiter, als wäre er nicht da. Mit Material 3 stieg sie im Test über ein 600 hohes Plateau. Die Höhe hält das Spiel
  selbst, rund 1000 bis 1700 über dem Boden. Geflogen wird nur auf dem Platz dieser Strecke. Nicht geprüft: Rivalen
  über eigenen Böden, Rampen im Flug, unsichtbare Böden, Netplay.
- Neue Materialien gehen noch nicht, Sprungfedern auch nicht: Sie wirken beim Fahren nicht.

### Regeln

- **Was Boden wird:** Flächen, die nach oben zeigen und höchstens 60° steil sind. Alle anderen (Seiten und
  Unterseite eines Quaders) werden nur gezeichnet, nicht befahren.
- **Größe:** Sichtbare Flächen haben höchstens 1024 Einheiten je Kante. **Empfohlen sind höchstens etwa
  700:** Größere können in der hinteren Ecke die Beine der Figur verdecken. Größere Flächen in Blender
  unterteilen. **Verschwindet die Figur an einer Naht** fast ganz hinter der nächsten Fläche, nimm dort Stücke von etwa **300** Länge.
  Auf CROQUET war bei 600 langen Stücken an 2 von 9 Stellen nur noch der Helm zu sehen, bei 300 fehlten nur die Beine. Das gilt für
  Brücken mit und ohne eigenen Abschnitt. Auf FIGEIGHT und RAMPSTEP fiel es nicht auf; vermutlich hängt es an der Kamera.
- **Stufen:** Bis 75 Einheiten fährt die Figur hinauf, ab 90 wirkt die Kante als Wand (dazwischen nicht geprüft).
- **Massiv:** Ohne `offen` ist jeder Boden ein Klotz bis hinunter zum Grund, niemand kann darunter durchfahren.
  Unten offen geht es mit „Brücken (Teil 14)“.
- **Übereinander** dürfen zwei befahrbare Flächen nur liegen, wenn die obere unten offen ist und genug Platz lässt, siehe „Zwei
  Stockwerke“ in Teil 16. An Kanten und Ecken berühren dürfen sie sich immer.
- **Unter dem Boden der Strecke** hat eine Fläche keine Wirkung, und der Build sagt dazu nichts. Genau auf
  Bodenhöhe wirkt sie; so lässt sich ein Stück Boden tödlich machen (belegt auf waagrechten Bodenebenen).
- **Hohe Böden** sind erlaubt; der Build passt die Höhengrenze der Strecke selbst an (3000 über dem Grund
  gefahren).
- **Die Computerfahrer kennen die Böden nicht:** Sie folgen ihrer Fahrlinie und bleiben an Kanten hängen, die
  als Wand wirken.
- Hindernisse und der Startplatz dürfen auf eigenen Böden stehen (Teil 16). Extras der Strecke bleiben auf ihrer
  alten Höhe und können in einem Boden stecken.

### Vorsicht bei großen und langen Böden

Das Spiel merkt sich, an welchem Punkt der Fahrlinie eine Figur ist. Passt die Fahrt über einen Boden nicht
dazu, kann es sie **als Abkürzung werten: Die Figur scheidet dann aus**, auf der Fläche oder beim
Landen dahinter. Der Build vermeidet das, so gut er kann, und warnt in einigen Fällen. **Selten passiert es
trotzdem, oft ohne Hinweis.**

Gerechnet auf geraden Bahnen, nicht gefahren:

| Fläche | Bahnen | Ausscheiden auf der Fläche | danach |
|---|---|---|---|
| 400 × 400 | 1070 | 1 | 3 |
| 1400 × 1400 (nur unsichtbar möglich) | 813 | 5 | 22 |

Was hilft:

- einzelne Flächen klein halten, lange Böden in mehrere Flächen teilen;
- lange Böden immer selbst probefahren, auch das Stück dahinter;
- scheidet die Figur grundlos aus: Fläche verschieben, weiter teilen oder `section` von Hand setzen.

Auch der Hinweis auf tödlichen Boden neben einer Fläche hat Lücken: Schmale tödliche Streifen kann er
übersehen.

**Geänderte Fahrlinie** („Fahrlinie um Hindernisse legen“ oder von Hand): Die Wahl der Sektion rechnet weiter mit
der Fahrlinie der Originalstrecke. Der Hinweis zur Abkürzung und die Prüfung der Brücken rechnen seit Teil 14 mit
der **neuen** Linie. Bei einem älteren Projekt mit eigenen Böden und verlegter Linie können darum Hinweise
dazukommen oder wegfallen; die gebaute Strecke bleibt gleich. Eigene Böden zusammen mit einer verlegten Fahrlinie
sind nicht gefahren: dort besonders gründlich probefahren.

### Welche Sektion?

Eine Strecke besteht aus Abschnitten, den Sektionen, die sich oft überlappen. Jeder Boden gehört zu einer davon,
und das Spiel liest aus ihr, ob die Figur Halt hat, ob der Untergrund tödlich ist und wo auf der Runde sie
ist. **Normalerweise gibst du nichts an.** Der Build wählt für jede Fläche selbst:

1. Es kommen nur Sektionen infrage, in denen die Figur überall auf der Fläche Halt hat und deren Untergrund dort
   nicht tödlich ist. Gibt es keine, bricht er mit einer Meldung ab.
2. Davon nimmt er am liebsten eine, die zum selben Punkt der Fahrlinie gehört wie der echte Boden darunter.
3. Sind danach mehrere gleich gut, gewinnt die, deren Bodenraster am nächsten unter der Fläche liegt.

Bei Brücken zählt statt Punkt 2, woher die Figur kommt, siehe „Brücken (Teil 14)“. Eine Brücke über einen anderen Teil
der Strecke bekommt von selbst eine neue, eigene Sektion, siehe „Kreuzungen (Teil 15)“.

Von Hand geht es mit `"section": N` beim Eintrag; es gilt für alle seine Flächen. Der Build prüft auch
diese Wahl, ersetzt sie aber nie. Die Nummern stehen in den Namen der Bodenebenen: `mm_floor_s4_o0` gehört zu
Sektion 4. Blender behält den Eintrag: Er steht am Objekt als Eigenschaft `mm_section` und im Panel als
**Sektion**. Dort lässt er sich ändern und mit dem X entfernen. Neu setzen kannst du ihn in `track.json` vor dem
Import oder in Blender unter Objekteigenschaften → Benutzerdefinierte Eigenschaften (Name `mm_section`, ganze Zahl).

### Meldungen

Vor jeder Meldung steht „Befahrbar <name>:“, bei einzelnen Flächen „Befahrbar <name>, Fläche <n>:“.
Zahlen und Namen sind Beispiele.

**Fehler** (der Build bricht ab):

| Meldung | Ursache | Abhilfe |
|---|---|---|
| „keine Fläche ist befahrbar (flacher als 60° und nach oben)“ | Alle Flächen sind zu steil oder zeigen nach unten. | Flacher bauen; in Blender die Flächen umdrehen (Normalen nach oben). |
| „Über plateau sind nur 0 Einheiten Platz, nötig sind 246; …“ | Zwei Flächen liegen in der Draufsicht übereinander, und die obere lässt nicht genug Platz. Steht dort der eigene Name, überdeckt das Objekt sich selbst, auch bei eingebuchteten Vielecken mit mehr als 4 Ecken, etwa einem L. | Flächen trennen; Vielecke in Blender in Dreiecke oder Vierecke teilen. Soll es ein zweites Stockwerk sein: siehe Teil 16. |
| „Die Kanten kreuzen sich.“ | Die Ecken eines Vierecks stehen in falscher Reihenfolge. | Ecken der Reihe nach um die Fläche herum angeben. |
| „Der Untergrund der Strecke ist hier tödlich (Sektion 0); Fläche verschieben.“ | In jeder Sektion, die die Fläche tragen könnte, ist der Untergrund darunter tödlich. Eine normale Fläche oder Schanze würde das übernehmen. | Fläche verschieben. |
| „… Fläche verschieben oder andere section angeben.“ | Nur die von Hand gewählte Sektion ist dort tödlich. | `section` weglassen oder ändern. |
| „keine Sektion trägt die ganze Fläche (die Figur hätte keinen Halt); Fläche teilen oder verschieben.“ | Auf einem Teil der Fläche könnte die Figur nicht Gas geben. | Fläche teilen oder verschieben. |
| „Sektion 0 hat hier kein Bodenraster (die Figur hätte keinen Halt); andere section angeben oder Fläche verschieben.“ | Dasselbe für eine Sektion von Hand. | `section` weglassen oder ändern. |
| „ragt über Sektion 1 hinaus; Fläche teilen oder section angeben.“ | Die Fläche reicht zu weit über den Rand der Sektion oder liegt zu tief unter ihr; die Figur fiele hindurch. | Fläche teilen. |
| „ragt über Sektion 1 hinaus; Fläche teilen, andere section angeben oder weglassen.“ | Dasselbe für eine Sektion von Hand. | Fläche teilen; `section` weglassen oder ändern. |
| „liegt außerhalb der Strecke.“ | An der Mitte der Fläche gibt es keine Sektion. | Fläche auf die Strecke schieben. |
| „Sektion 99 gibt es nicht oder sie hat keine Polygone.“ | Falsche Nummer bei `section`. | `section` weglassen oder ändern. |
| „Sektion 1 hätte 1036 Objekte (Grenze 1000).“ | Zu viele Flächen in einer Sektion; Hindernisse und Originalwände zählen mit. | Weniger, dafür größere Flächen. |
| „material 9 gibt es nicht (Strecke hat 0 bis 2).“ | Die Nummer steht nicht in der Tabelle. | Eine der genannten nehmen. |
| „material muss eine ganze Zahl sein (1.5).“ | Falscher Wert in `track.json`. | Ganze Zahl eintragen. |
| „spezial muss normal, schanze, schanze2, schanze3 oder toedlich sein.“ | Tippfehler, auch bei Großschreibung. | Einen der Namen eintragen. |
| „visible muss true oder false sein ('ja').“ | Falscher Wert in `track.json`. | `true` oder `false` ohne Anführungszeichen. |
| „section muss eine ganze Zahl sein ('1').“ | Falscher Wert in `track.json`. | Zahl ohne Anführungszeichen, oder weglassen. |
| „v muss 3 oder 4 Ecken [x, y, z] mit ganzen Zahlen haben.“ | Ecke unvollständig, Kommazahl oder Wert außerhalb −32768..32767. | Ecken korrigieren. |
| „Feld faces (Liste von Flächen) fehlt.“ / „befahrbar muss eine Liste sein.“ | Aufbau in `track.json` falsch. | Aufbau wie im Beispiel. |
| „Befahrbar: Die Strecke hat kein unsichtbares Dreieck als Vorlage.“ | Der Strecke fehlt die Vorlage für neue Böden. | Auf dieser Strecke gehen keine eigenen Böden. |
| „Befahrbar: section 1: polygon at 0x… lies too far behind the polygon base (index over 0xFFFF)“ | Die Sektion hat zu viele Polygone. | Weniger Flächen, Deko oder sichtbare Hindernisse dort. |

Bei sichtbaren Flächen kommen, sobald der Boden stimmt, die Meldungen zum Aussehen dazu, wie bei Deko. Die
häufigste: „Kante 1500 Einheiten lang (Grenze 1024); die Fläche in Blender unterteilen.“
Falsche Werte für `spezial`, `material`, `section`, `offen` und `dicke` meldet Blender schon beim Import. Die
Meldungen nur für Brücken stehen unter „Brücken (Teil 14)“.

**Hinweise** (der Build läuft durch):

| Meldung | Ursache | Abhilfe |
|---|---|---|
| „Kante bei (12050, 9650) liegt 150 über dem Boden und wirkt als Wand.“ | Eine freie Kante liegt mehr als 75 über der Bodenebene. Genannt wird je Eintrag nur die erste. Gemessen wird bis zur waagrechten **Bodenebene**, nicht bis zu Böden aus Polygonen: Auf Strecken mit solchen Böden ist die Zahl oft viel zu groß, ohne Bodenebene fehlt der Hinweis ganz. Unten offene Flächen meldet er nicht. | An den Seiten eines Plateaus normal. Wo man hinauffahren soll: Rampe bündig ansetzen. |
| „Neben der Fläche ist der Untergrund tödlich; die Figur kann beim Herunterfahren ausscheiden.“ | Bis 400 Einheiten neben der Fläche ist der Boden der Strecke tödlich oder fehlt. | Probefahren; Fläche verschieben, wenn die Figur dort herunterfahren soll. Neben Streckenkanten ist der Hinweis normal, auch beim Beispiel oben. |
| „Das Spiel kann die Fahrt über diese Fläche als Abkürzung werten, die Figur scheidet dann aus; Fläche verschieben oder teilen.“ | Der Boden nennt einen anderen Abschnitt der Fahrlinie als der echte Boden darunter. | Ernst nehmen: Im Test schied die Figur wirklich aus. Fläche verschieben oder teilen. |
| „… Fläche verschieben, teilen oder andere section angeben.“ | Dasselbe, aber die von Hand gewählte Sektion ist schuld. | `section` weglassen oder ändern. |
| „Fläche 1 ist nur zum Teil befahrbar (ein Teil ist steiler als 60°).“ | Ein verbogenes Viereck wird in zwei Dreiecke geteilt, eines davon ist zu steil. | Ecken so verschieben, dass die Fläche flacher oder eben wird. |

### Stand Teil 13

Im Spiel gefahren (belegt): Rampen, Plateaus bis 3000 Höhe, alle drei Schanzen, tödliche Flächen und Material
auf RATMAZE1, eine Rampe auf BARBEQUE, dazu einzelne Böden auf 14 weiteren Strecken, darunter 2800 lange
durch Kurven (FROZENPO, TURBOTUR). Zweikampf im Netplay mit zwei Spielern auf RATMAZE1 und GREENHOU: kein Desync.

Nicht gefahren: Netplay mit mehr als zwei Spielern und eigenen Böden, eigene Böden mit verlegter Fahrlinie, die
übrigen Strecken. Einzelheiten:
`NOTES.md`, „Strecken-Editor Teil 13: Belege“.

## Brücken (Teil 14)

Eine Brücke ist ein befahrbarer Boden, der **unten offen** ist: Oben fährt man darüber, unten hindurch. Wer darunter
springt, stößt sich den Kopf und bleibt unten. Alles aus Teil 13 gilt weiter (Untergrund, Material, Aussehen).

### Schritt für Schritt in Blender

1. **Modellieren:** ein Mesh aus Rampe, Platte und Rampe. Ein einziges Objekt genügt. Gut bewährt haben sich 600
   Einheiten Höhe (0,6 m in Blender) und 500 bis 600 Breite. Die Enden der Rampen bündig auf den Boden setzen.
2. **Rampen teilen:** Jede Rampe quer in Stücke von etwa 500 Länge schneiden (Schleifenschnitt), jedes Stück ein
   **ebenes Viereck**. Nicht in Dreiecke teilen. Lange Platten ebenso teilen.
3. Auswählen und **Als befahrbar markieren** drücken.
4. Im Panel **Unten offen (Brücke)** einschalten. Darunter erscheint **Dicke**, Standard 100.
5. **Mod bauen** und die Warnungen im Info-Editor lesen. **In Streckenordner schreiben** prüft die Brücke nicht.
6. Probefahren: hinauf, hinüber, zurück und unten hindurch.

Befahrbar sind nur die Flächen, die nach oben zeigen. Seiten und Unterseite deines Meshes sind **nur Bild**. Wie dick
die Brücke im Spiel ist, sagt allein **Dicke**. Modelliere sie also genauso dick, sonst stößt sich die Figur an etwas
Unsichtbarem.

### Maße

| Maß | Regel |
|---|---|
| Platz darunter | Gemessen vom Boden bis zur Unterseite. **Ab 246** bleibt eine Fläche offen, darunter baut der Editor sie massiv. |
| Höhe | Mit Dicke 100 muss der tiefste Punkt einer Fläche mindestens 346 über dem Boden liegen. **600 hoch** hat sich bewährt. |
| Dicke | 20 bis 1000, Standard 100. Die Unterseite liegt so weit unter dem **tiefsten** Punkt der Fläche. Bei weniger als 100 kann die Figur nach einem Sturz aus großer Höhe durchfallen. |
| Platz darüber | Mindestens 256 bis zu Teilen der Originalstrecke, siehe „Kopfhöhe“. |
| Rampen | Ebene Vierecke, Stücke von etwa 500. |

Der Editor entscheidet für **jede Fläche einzeln**. Darum darf die ganze Brücke ein Objekt sein: Die flachen Enden der
Rampen werden von selbst massiv, die hohen Teile bleiben offen. Eine Rampe aus einem einzigen langen Stück wird ganz
massiv, weil ihr tiefster Punkt am Boden liegt. Auch darum lohnt sich das Teilen.

### Beispiel in `track.json`

```json
"befahrbar": [
  {"name": "bruecke", "offen": true, "dicke": 100, "faces": [
    {"v": [[10000, 9900, -4194], [10000, 10500, -4194], [10500, 10500, -4394], [10500, 9900, -4394]], "style": "farbe:c07030"},
    {"v": [[10500, 9900, -4394], [10500, 10500, -4394], [11000, 10500, -4594], [11000, 9900, -4594]], "style": "farbe:30a050"},
    {"v": [[11000, 9900, -4594], [11000, 10500, -4594], [11500, 10500, -4794], [11500, 9900, -4794]], "style": "farbe:c07030"},
    {"v": [[11500, 9900, -4794], [11500, 10500, -4794], [12200, 10500, -4794], [12200, 9900, -4794]], "style": "farbe:30a050"},
    {"v": [[12200, 9900, -4794], [12200, 10500, -4794], [12700, 10500, -4594], [12700, 9900, -4594]], "style": "farbe:c07030"},
    {"v": [[12700, 9900, -4594], [12700, 10500, -4594], [13200, 10500, -4394], [13200, 9900, -4394]], "style": "farbe:30a050"},
    {"v": [[13200, 9900, -4394], [13200, 10500, -4394], [13700, 10500, -4194], [13700, 9900, -4194]], "style": "farbe:c07030"}]}
]
```

Das Beispiel gehört zu Mice N Easy (RATMAZE1, Boden z −4194; kleineres z = höher) und baut so. Die Brücke ist 600
hoch. Offen sind die Platte und je Rampe das oberste Stück, die übrigen vier Stücke werden massiv. Der Build meldet
nur einen Hinweis: „Kante bei (10750, 9900) liegt 200 über dem Boden und wirkt als Wand.“ Das ist die Seite der
Rampe und hier in Ordnung. Gefahren ist eine fast gleiche Brücke aus Blender an derselben Stelle, nicht genau diese.

### Gut zu wissen

- **Breite Brücken verdecken die Figur.** Wer darunter fährt, sieht sich selbst nicht. Lieber schmal bauen.
- **Figur oben an den Nähten kaum zu sehen?** Stücke von etwa 300 Länge nehmen, siehe „Regeln“ in Teil 13.
- **Sprung genau auf einer Linie (Naht):** Springt man unter der Brücke **genau** auf der Linie zwischen zwei Stücken, landet
  man oben. Eine Einheit daneben passiert das nicht. Dreiecke bringen zusätzliche Linien mit, darum Vierecke.
- **Absprung vor der Brücke:** Wer an der Kante schon hoch genug ist, landet ebenfalls oben.
- **Brücke längs der Fahrbahn:** Wer unter ihr geradeaus fährt, endet am massiven Fuß der Rampe und muss seitlich
  heraus. Rivalen können dort hängen bleiben (im Test 2 von 3, die wir dorthin gesetzt haben). Lass an der Seite
  Platz.
- **Wieder einsetzen:** Nach dem Ausscheiden landet die Figur nie oben auf der Platte, meist unten auf der Fahrbahn
  darunter (20 von 22 im Test). Liegt die Stelle im massiven Rampenfuß, steht sie auf der Rampe und fährt
  weiter (2 von 22).
- **Rivalen** folgen ihrer Fahrlinie. Führt sie über die Brücke, fahren sie hinüber, wenn sie die Rampe treffen. Wie du ihnen
  dabei hilfst, steht unter „Damit Rivalen die Rampe treffen“ in Teil 16.
- **Bündig ansetzen:** Rampe und Platte gelten als verbunden, wenn ihre Kanten höchstens 8 Einheiten auseinander
  liegen und höchstens 75 Höhenunterschied haben. Sie dürfen auch zwei Objekte sein.

### Abkürzung: Warum der Build eine Brücke ablehnt

Das Spiel merkt sich, an welchem Punkt der Runde eine Figur ist. Führt die Brücke über einen **anderen Teil der
Strecke**, hält das Spiel die Figur für einen Abkürzer: Sie scheidet mitten auf der Brücke aus. Auf FIGEIGHT ist das im
Spiel bei drei von drei Fahrten passiert. Darum fährt der Build jede Brücke rechnerisch ab, von jeder Auffahrt und in
beide Richtungen.

**Seit Teil 15** bekommt eine Brücke, auf der die Figur ausscheiden würde, von selbst einen eigenen Abschnitt. Abgelehnt
wird sie nur noch, wenn auch der nicht hilft, vor allem bei echten Abkürzungen. Regeln und Abhilfe stehen unter
„Kreuzungen (Teil 15)“.

**Ausnahme:** Passt der Boden an einer Auffahrt nicht zur Fahrlinie daneben, weiß der Build nicht, mit welchem
Streckenpunkt die Figur dort ankommt. Diese Seite prüft er dann nicht. Er lehnt die Brücke deswegen nicht ab, sondern
gibt den Hinweis „Von einer Seite konnte der Build die Auffahrt nicht prüfen …“. Fahre sie dann von dieser Seite zur Probe.

**Nur den Schalter auszuschalten hilft nicht.** Die Flächen werden dann massiv. Ist kein anderes Objekt unten offen,
baut dieselbe Kreuzung auf FIGEIGHT **ohne jede Warnung**. Oben kann man aber genauso ausscheiden (gerechnet, nicht
gefahren), und die Straße darunter ist zugemauert.

**Nicht geprüft** werden Sprünge über einen Streckenteil hinweg und das Herunterfallen auf eine andere Straße. Sehr
schmale Stellen (unter 50 Einheiten) kann die Prüfung übersehen. Fahre darum jede Brücke selbst zur Probe.

### Kopfhöhe: Teile der Originalstrecke über der Brücke

Die Figur ist 255 Einheiten hoch. Auf FIGEIGHT stieß sie auf einer Brücke an ein Originalteil darüber und schied
aus, bei sieben von sieben Fahrten. Der Build prüft darum den Raum über allen Flächen eines unten offenen Objekts:

- **Hängt** ein Originalteil 255 Einheiten oder weniger über der Fläche, bricht er ab.
- **Steht** dort etwas am Boden, gibt er nur den Hinweis „Auf der Brücke steht ein Hindernis im Weg.“ Im Test traf
  das nur den Rand der Brücke, daneben kam man vorbei.
- Was höchstens 75 über die Fläche ragt, zählt nicht. Darüber fährt die Figur hinweg.

**Nicht erkannt** werden Originalteile, deren Daten keine Unterseite haben, zum Beispiel Gelände, und eigene
Hindernisse mit mehr als vier Ecken nur zum Teil. Objekte ohne den Schalter „Unten offen“ prüft der Build hier gar nicht.

**Manchmal ist er zu streng.** Auf FLUME lehnt er eine Probebrücke zwischen Punkt 9 und 10 der Fahrlinie ab. Im Spiel
kam man dort in der Mitte frei durch, nur an einem Rand lenkte das Originalteil die Figur ab. Auch ein winziger
Überhang genügt für den Fehler. Dann hilft nur, die Brücke zu verschieben, schmaler oder niedriger zu bauen.

### Meldungen zu Brücken

Vor jeder Meldung steht „Befahrbar <name>:“. Auch alle Meldungen aus Teil 13 können vorkommen.

**Fehler** (der Build bricht ab):

| Meldung | Ursache | Abhilfe |
|---|---|---|
| „offen muss true oder false sein.“ | Falscher Wert in `track.json`. | `true` oder `false` ohne Anführungszeichen. |
| „dicke muss eine ganze Zahl von 20 bis 1000 sein.“ | Falscher Wert, auch `100.0` oder `"100"`. Wird auch ohne `offen` geprüft. | Ganze Zahl eintragen oder weglassen (100). |
| „Das Spiel wertet die Fahrt über diese Brücke als Abkürzung und die Figur scheidet aus; meist führt sie über einen anderen Teil der Strecke. Brücke verschieben oder Rampen feiner teilen.“ | Die Figur würde ausscheiden, und ein eigener Abschnitt ist nicht möglich: Der Build findet keine Auffahrt, deren Boden zur Fahrlinie passt. | Rampe bündig auf die Straße setzen, Brücke verschieben. |
| „Über der Brücke ist zu wenig Platz; ein Teil der Strecke hängt 255 Einheiten oder weniger über der Fläche, die Figur bleibt hängen oder scheidet aus. Brücke verschieben oder niedriger bauen.“ | Ein Originalteil hängt zu tief über einer Fläche. | Siehe „Kopfhöhe“ oben. |
| „Die Unterseite läge mit z 32800 außerhalb -32768..32767; Fläche höher legen oder dicke verringern.“ | Die Unterseite läge tiefer, als das Spiel Höhen speichern kann. | Fläche höher legen oder `dicke` verringern. |

**Hinweise** (der Build läuft durch):

| Meldung | Ursache | Abhilfe |
|---|---|---|
| „Unter keiner Fläche sind 246 Einheiten Platz; alles bleibt massiv. Brücke höher legen oder dicke verringern.“ | Die Brücke ist zu niedrig oder zu dick, oder ihre Stücke sind zu lang. | Höher bauen, dünner machen, Rampen teilen. |
| „dicke unter 100; nach einem Sturz aus großer Höhe kann die Figur durchfallen.“ | Eine Fläche ist offen und dünner als 100. | Dicke 100 nehmen, wenn man von weit oben daraufstürzen kann. |
| „Die Brücke hat keine Auffahrt; ob das Spiel sie als Abkürzung wertet, ist nicht geprüft. Lücke zwischen Rampe und Platte schließen oder die Stelle zur Probe fahren.“ | Kein Rand liegt höchstens 75 über oder unter dem Boden, zwischen Rampe und Platte ist eine Lücke, oder der Boden an der Auffahrt ist tödlich. | Kanten bündig setzen; sonst probefahren. |
| „Von einer Seite konnte der Build die Auffahrt nicht prüfen; dort kann die Figur ausscheiden. Die Stelle von dieser Seite zur Probe fahren.“ | Der Boden an einer Auffahrt nennt keinen Punkt der Fahrlinie in der Nähe. Passt der Boden nur an einem Teil einer Auffahrt nicht, kommt kein Hinweis. | Von dieser Seite probefahren; scheidet die Figur aus, Brücke verschieben. |
| „Vor dieser Brücke kann die Figur auf Befahrbar rampe ausscheiden; die Flächen dahinter sind nicht geprüft.“ | Die Rampe ist ein eigenes, massives Objekt, und schon auf ihr würde die Figur ausscheiden. | Zuerst die Rampe verschieben oder teilen. |
| „Auf der Brücke steht ein Hindernis im Weg.“ | Etwas, das am Boden steht, ragt in den Raum über der Fläche. | Brücke verschieben oder schmaler bauen; am Rand oft harmlos. |

Bei massiven Objekten neben einer Brücke kann der Hinweis „Das Spiel kann die Fahrt über diese Fläche als Abkürzung
werten …“ aus Teil 13 dazukommen: Der Build fährt sie zusammen mit der Brücke ab.

Steht in Blender ein falscher Wert am Objekt, heißt es beim Schreiben „mm_drive_bruecke: mm_offen muss 0 oder 1 sein
('ja').“ oder „mm_drive_bruecke: mm_dicke muss eine ganze Zahl von 20 bis 1000 sein (5).“

### Stand Teil 14

Im Spiel gefahren (belegt): eine Brücke aus Blender auf RATMAZE1 mit Rivalen und ganzem Rennen, dazu Brücken auf TURBOTUR,
FIGEIGHT, LASER, CONSOLE und RUNONCAR; Zweikampf im Netplay mit zwei Spielern auf RATMAZE1, einer oben, einer
darunter: kein Desync. Im Netplay baut jeder aus demselben Streckenordner, wie bisher.

Nicht gefahren: Netplay mit mehr als zwei Spielern, Würfe und Extras an einer Brücke, andere Figuren, eine Brücke
bündig an einem Plateau der Originalstrecke. Brücken mit verlegter Fahrlinie sind seit Teil 15 gefahren. Einzelheiten: `NOTES.md`,
„Strecken-Editor Teil 14“.

## Kreuzungen (Teil 15)

Eine Kreuzung ist eine Brücke über einen **anderen Teil der Strecke**. Du baust sie wie jede Brücke aus Teil 14, ohne neuen
Schalter. Der Build merkt selbst, wann sie einen **eigenen Abschnitt** braucht, und legt ihn an. Dann hält das Spiel die
Figur nicht mehr für einen Abkürzer. Die Straße darunter bleibt, wie sie ist.

Es gibt zwei Arten:

| Art | Was sie tut | Fahrlinie |
|---|---|---|
| **Umweg** | Führt über eine andere Straße und zurück auf die eigene. | bleibt |
| **Verbindung** | Führt auf eine **andere** Straße. | musst du über die Brücke legen |

### Umweg, Schritt für Schritt in Blender

1. **Modellieren** wie in Teil 14: Rampe hinauf, Platte über die andere Straße, Rampe zurück auf die eigene Straße.
   600 Einheiten hoch, etwa 600 breit, Rampen in Stücken von etwa 500.
2. **Füße frei setzen:** beide Füße flach auf die eigene Straße. Nicht dorthin, wo zwei Straßen aneinanderstoßen, und nicht
   dicht vor eine enge Kurve.
3. **Als befahrbar markieren** drücken und **Unten offen (Brücke)** einschalten. Sind die Rampen eigene Objekte, schalte es
   auch bei ihnen ein.
4. **Mod bauen.** Im Info-Editor steht der Hinweis „Die Brücke kreuzt einen anderen Teil der Strecke …“. So muss es sein.
5. Probefahren: hin, zurück und unten hindurch.

### Verbindung, Schritt für Schritt in Blender

1. Brücke bauen wie oben, nur endet sie auf der anderen Straße.
2. Die Kurve `mm_racing_line` auswählen und mit Tab bearbeiten (siehe „Fahrlinie (Teil 7)“).
3. **Punkte löschen**, die zwischen den beiden Rampenfüßen liegen und wegfallen sollen. Der erste Punkt der Kurve muss bleiben.
   Auf Strecken mit einer Abzweigung in der Fahrlinie (NURSERY, RATMAZE2) Punkte nur verschieben, nicht löschen.
4. **Neue Punkte setzen**, in Fahrtrichtung: am Fuß der Auffahrt, oben am Ende der Rampe, einen oder mehrere auf der
   Platte, oben am Anfang der Abfahrt, an ihrem Fuß. Immer in der Mitte der Brücke und auf Höhe der Fläche.
5. **Nicht zu eng:** Lass zwischen den neuen Punkten etwa 600 Einheiten oder mehr. Auf einer Probebrücke auf CROQUET baute der
   Build mit 600 Abstand, mit 400 lehnte er ab.
6. **Mod bauen** und ein Rennen fahren.

Rivalen fahren nach der Linie, auch die Runden zählen nach ihr. Das ausgelassene Stück gehört danach nicht mehr zur Runde.

**Der Build prüft nicht, ob die Linie wirklich auf der Brücke liegt**, nur ob die Brücke gegenüber der Linie abkürzt. Eine Linie
knapp neben der Brücke baut ohne Warnung, und die Rivalen fahren dann daneben.

Manche Verbindungen bauen ohne eigenen Abschnitt. Dann fehlt der Hinweis, und das ist in Ordnung. Das passiert zum Beispiel,
wenn die gekreuzte Straße durch die neue Linie wegfällt.

### Beispiel: ein Umweg in `track.json`

```json
"befahrbar": [
  {"name": "bruecke", "offen": true, "faces": [
    {"v": [[9500, 14450, 0], [9500, 15025, -300], [10100, 15025, -300], [10100, 14450, 0]], "style": "farbe:c07030"},
    {"v": [[9500, 15025, -300], [9500, 15600, -600], [10100, 15600, -600], [10100, 15025, -300]], "style": "farbe:30a050"},
    {"v": [[9500, 15600, -600], [9500, 16500, -600], [10100, 16500, -600], [10100, 15600, -600]], "style": "farbe:c07030"},
    {"v": [[10100, 15600, -600], [10100, 16500, -600], [11050, 16500, -600], [11050, 15600, -600]], "style": "farbe:30a050"},
    {"v": [[11050, 15600, -600], [11050, 16500, -600], [11650, 16500, -600], [11650, 15600, -600]], "style": "farbe:c07030"},
    {"v": [[11050, 15025, -300], [11050, 15600, -600], [11650, 15600, -600], [11650, 15025, -300]], "style": "farbe:30a050"},
    {"v": [[11050, 14450, 0], [11050, 15025, -300], [11650, 15025, -300], [11650, 14450, 0]], "style": "farbe:c07030"}]}
]
```

Das Beispiel gehört zu FIGEIGHT (Boden z 0; kleineres z = höher) und baut so. Die Brücke geht von der Straße zwischen Punkt 7
und 8 hinauf, über die Straße zwischen Punkt 9 und 10 und wieder zurück. Offen sind die drei Stücke der Platte, die vier
Rampenstücke werden massiv. Der Build meldet drei Hinweise:

- „Die Brücke kreuzt einen anderen Teil der Strecke …“ und „Neben der Fläche ist der Untergrund tödlich …“: beide hier in Ordnung.
- „Rücksetzort 3 (11239, 14827): Dort oder ein Stück dahinter liegt jetzt …“: Der Fuß der zweiten Rampe steht auf einem Ort, an dem
  Figuren zurückkommen. Im Versuch stand die Figur dann auf der Rampe. Willst du das nicht, verschiebe die Brücke.

### Was als Abkürzung gilt

Der Build vergleicht für je zwei Auffahrten den Weg über die Brücke mit dem Weg auf der Fahrlinie. Die Brücke ist eine
**Abkürzung und damit ein Fehler**, wenn sie

- mehr als **ein Viertel** des Weges spart **und**
- mehr als **500 Einheiten**. Liegen beide Stellen an **derselben** Auffahrt, liegt die Grenze bei **1500** statt 500.

Ein echter Umweg spart nichts. Eine Verbindung spart nichts mehr, sobald die Linie darüberführt. Hat die Brücke eine dritte Auffahrt,
wird auch sie geprüft.

**Ein harmloser Umweg wird abgelehnt?** Das kommt vor: Von 3741 gerechneten Probe-Umwegen traf es 336, also etwa jeden elften.
Meist **streift** die Brücke eine erhöhte Fläche, etwa ein Plateau oder eine höhere Straße. Liegt
der Rand der Brücke dort höchstens 75 höher oder tiefer, zählt die Stelle als Auffahrt. Wer dort hinüberrollt, kann wirklich
ausscheiden. Dann hilft:

1. Sieh dir die beiden Stellen (x, y) aus der Meldung an. Liegt eine davon nicht an einer deiner Rampen, streift die Brücke dort.
2. **Höher bauen oder daneben**, sodass sie die Fläche nicht mehr berührt.
3. Liegen beide Stellen an einem Fuß: Fuß verschieben oder schmaler bauen, weg von der engen Kurve und von Stellen, an denen zwei Straßen
   aneinanderstoßen.

Die Punkte in der Meldung zählen **ab 1** in Fahrtrichtung: Punkt 1 ist der erste Punkt der Kurve, also Punkt 0 aus „Fahrlinie (Teil 7)“.

### Ausscheiden trotz eigenem Abschnitt

Selten hilft auch der eigene Abschnitt nicht (126 von 4067 gerechneten Brücken). Der Build bricht dann ab und sagt es. Ursachen:

- **Zu viele Punkte auf zu kurzer Brücke** (die häufigste Ursache, 96 der 126): Das Spiel zählt auf der Brücke Punkt für Punkt weiter
  und braucht für jeden etwas Platz. Bei einer Verbindung die Punkte weiter auseinander setzen oder einige löschen, bei einem Umweg die
  Füße näher zusammen oder die Brücke länger bauen.
- **Zwei Straßen am selben Fuß** (21 der 126): Dort liegen Punkte der Fahrlinie nebeneinander, die nicht aufeinander folgen. Fuß
  verschieben oder schmaler bauen.
- **Mehr als die halbe Runde** auf der Brücke: Das geht nicht.

### Gut zu wissen

- **Herunterfallen:** Wer von der Brücke auf die andere Straße fällt, scheidet aus (im Versuch 5 von 5) und wird wieder eingesetzt.
  Auf der eigenen Straße passiert nichts (10 von 10).
- **Rampen auch offen:** Nur Objekte mit **Unten offen** kommen in den eigenen Abschnitt. Eine massive Rampe geht nur, solange
  die Figur auf ihr nicht ausscheidet, also ganz über der eigenen Straße. Sonst bricht der Build ab.
- **Füße sperren die Straße:** Das unterste Stück einer Rampe ist immer massiv. Lass daneben Platz.
- **Fuß über den Straßenrand:** Ragt ein massives Stück mehr als 2 Einheiten über den Rand seiner Straße, kann es eine dicht darunter
  liegende Straße sperren, und zwar unter dem **ganzen** Stück. Je größer **Dicke**, desto eher. Teile die Fläche an der Kante und
  halte die Dicke klein.
- **Lücken und Stufen:** Teile mit mehr als 8 Einheiten Lücke oder mehr als 75 Stufe gelten als **zwei Brücken**. Sprünge dazwischen
  rechnet der Build nicht. Die Figur kann danach **ohne Warnung** ausscheiden. Setze die Teile bündig an.
- **`section` weglassen:** Ein eigener Abschnitt entsteht nur ohne `section` von Hand.
- **Nicht über den Rand der Strecke:** Eine Fläche, die „außerhalb der Strecke“ liegt, lehnt der Build weiter ab. Ein eigener Abschnitt
  hilft dort nicht.
- **Höchstens 56 Abschnitte** je Strecke. Jede Kreuzung kostet einen. Eng wird das nur auf LASER: Dort sind es schon 55, also geht genau
  eine. Die nächstgrößte Strecke (NURSERY) hat 41.
- **Bauzeit:** Mit Kreuzungen dauert der Build etwa doppelt so lang, weil er die Strecke noch einmal baut (FIGEIGHT 9,0 statt 4,4 s).
- **Wieder einsetzen:** Liegt die Stelle unter einer Rampe, steht die Figur danach auf der Rampe und fährt von dort weiter. Der Build
  weist darauf hin („Rücksetzort N …“). Bei einer Verbindung rücken die Rücksetzorte des ausgelassenen Stücks von selbst auf die neue
  Linie, siehe „Fahrlinie (Teil 7)“.

### Meldungen zu Kreuzungen

Vor jeder Meldung steht „Befahrbar <name>:“. Alle Meldungen aus Teil 13 und 14 können dazukommen.

**Fehler** (der Build bricht ab):

| Meldung | Ursache | Abhilfe |
|---|---|---|
| „Diese Brücke ist eine Abkürzung: Ihre Auffahrten bei (9850, 13900) und (9850, 18800) verbinden Punkt 8 und Punkt 12 der Fahrlinie und lassen das Stück dazwischen aus. Fahrlinie über die Brücke legen oder die Brücke auf die eigene Straße zurückführen. Streift die Brücke dort nur eine erhöhte Fläche, höher oder daneben bauen.“ | Die Brücke führt auf eine andere Straße, die Linie aber nicht darüber. Oder sie streift eine erhöhte Fläche. | Siehe „Was als Abkürzung gilt“. |
| „Diese Brücke ist eine Abkürzung: Ihre Auffahrten bei (x, y) und (x, y) gehören beide zu Punkt 5 der Fahrlinie, aber über die Brücke ist der Weg viel kürzer als auf der Linie. Fahrlinie über die Brücke legen oder die Brücke verschieben. Streift die Brücke dort nur eine erhöhte Fläche, höher oder daneben bauen.“ | Wie oben, nur liegen beide Stellen am selben Punkt der Linie, etwa bei zwei langen Stücken nebeneinander. | Wie oben. |
| „Die Figur scheidet auf dieser Brücke trotz eigenem Abschnitt aus. Meist hat die Fahrlinie dort zu viele Punkte: weiter auseinander setzen oder einige löschen; bei einem Umweg die Füße näher zusammen. Sonst stoßen an einem Fuß zwei Straßen aneinander: Fuß verschieben oder schmaler bauen.“ | Siehe „Ausscheiden trotz eigenem Abschnitt“. | In dieser Reihenfolge versuchen. |
| „Auf Befahrbar rampe scheidet die Figur aus; für eine Kreuzung müssen auch die Rampen unten offen sein.“ | Die Rampe ist ein eigenes Objekt ohne **Unten offen**. | Dort **Unten offen (Brücke)** einschalten. |
| „Diese Brücke braucht einen eigenen Streckenabschnitt; dafür section weglassen.“ | Am Eintrag steht `section` von Hand, und die Figur scheidet dort aus. | `section` in `track.json` löschen oder im Panel mit dem X entfernen. |
| „Die Strecke hätte mehr als 56 Abschnitte; weniger Kreuzungen bauen.“ | Zu viele Kreuzungen. | Weniger bauen. |

**Hinweis** (der Build läuft durch):

| Meldung | Ursache | Abhilfe |
|---|---|---|
| „Die Brücke kreuzt einen anderen Teil der Strecke und bekommt einen eigenen Abschnitt. Wer von ihr auf die fremde Straße fällt, scheidet aus.“ | Der Build hat einen eigenen Abschnitt angelegt. | Nichts zu tun. |

Liegen beide Stellen einer Abkürzung am selben Fuß, steht am Ende der Meldung noch „Beide Stellen liegen am selben Fuß: Fuß
verschieben oder schmaler bauen.“

Der Hinweis kann auch bei einer Brücke längs der eigenen Straße kommen, wenn sie dort sonst nicht gegangen wäre.

Findet der Build eine Abkürzung, fährt er die Brücken in diesem Lauf nicht mehr ab. Andere Fehler siehst du erst beim nächsten Bauen.

### Noch nicht möglich

- Erlaubte Abkürzungen, also eine Verbindung ohne verlegte Fahrlinie.
- Schutz beim Herunterfallen auf die andere Straße.

### Stand Teil 15

**Im Spiel gefahren (belegt)**, mit fertig gebauten Strecken:

- **Umweg** auf FIGEIGHT, gleiche Form wie im Beispiel, nur die Platte feiner geteilt: hin und zurück je 5 von 5, langsam unten hindurch
  10 von 10. Schnell blieben 6 von 20 an einer Ecke der Originalstrecke hängen. Das passiert dort ohne Brücke genauso oft (je 5 von 64).
- **Verbindungen** auf CROQUET und FIGEIGHT, eine davon in Blender gebaut: hin und zurück ohne Ausscheiden, solange man die Rampe trifft.
  In den Rennen fuhren die vier Rivalen 11- bis 12-mal über die Brücke, keiner schied aus, die Runden zählten.
- **RAMPSTEP** (unebener Boden) und eine **unsichtbare** Kreuzung auf FIGEIGHT: hin und zurück je 5 von 5.
- **Sprung unter massiven Füßen**, die über tieferem Boden enden: Die Figur stößt sich den Kopf und landet nie oben (0 von 93).
- **Zurückkommen nach dem Ausscheiden** auf CROQUET mit Verbindung: 13 von 13 Mal an der neuen Linie, danach fuhr die Figur weiter.
- **Netplay**, zwei Spieler und drei Rivalen im Zweikampf auf CROQUET, mit Fahrten über die Brücke: beide Netzarten (Rollback und
  Delay) ohne Abweichung. Mit den angepassten Rücksetzorten ist nur Rollback gefahren, dort bis zum Ende des Zweikampfs.

**Nachgeholt mit Teil 16:** zwei Kreuzungen auf einer Strecke, Zeitfahren mit fliegendem Start, Zweikampf mit fünf Figuren.

**Nicht geprüft:** Netplay mit mehr als zwei Spielern, Delay mit den angepassten Rücksetzorten. Dass ein Rivale im Rennen von selbst von der Brücke fällt, kam nur einmal
vor; er fuhr danach weiter.

Einzelheiten: `NOTES.md`, „Strecken-Editor Teil 15: Belege“.

## Hindernisse und Start auf Brücken (Teil 16)

Auf eigenen Böden, also auf Brücken, Rampen und Plateaus, dürfen Hindernisse und der Start stehen. Außerdem darf eine Brücke über
eine andere führen. Neue Schalter gibt es nicht.

### Hindernis auf eine Brücke stellen

1. Das Hindernis wie in Teil 4 bauen und **Als Hindernis markieren**.
2. Seine **Unterkante auf die Fläche** setzen. Bis 100 Einheiten (0,1 m in Blender) darüber oder darunter zählt es noch. Achtung beim
   Würfel: Sein Nullpunkt sitzt in der Mitte, nicht unten.
3. Exportieren. Im Info-Editor steht der Boden, zum Beispiel „Cube: steht auf bruecke.“ **Fehlt die Zeile, steht das Hindernis
   auf dem Boden der Strecke**, also unter der Brücke.
4. **Mod bauen** und probefahren.

In `track.json` steht der Boden beim Hindernis als `boden`. Es ist der `name` des Eintrags aus `befahrbar`:

```json
"blocks": [{"polygon": [[11700, 9950], [11900, 9950], [11900, 10150], [11700, 10150]], "height": 300, "boden": "bruecke"}]
```

- **Ein Hindernis, eine Ebene:** Es darf nicht über den Knick zwischen Rampe und Platte ragen. Dort teilen.
- **Auf der Rampe** folgt die Unterkante der Schräge, die Oberkante bleibt waagrecht. Die Höhe zählt ab dem **höchsten** Punkt des Bodens.
- **Platz daneben:** Einer Figur reicht eine Gasse von **150**. Der Knopf **Fahrlinie um Hindernisse legen** braucht **300** auf einer Seite.
  Auf einer 600 breiten Brücke stellst du ein 200 breites Hindernis also an den Rand, nicht in die Mitte.
- **Neue Brücke: zuerst die Linie hinaufheben.** Der Knopf legt die Fahrlinie nur seitlich um das Hindernis. Verläuft sie noch auf der Straße
  darunter, hebe ihre Punkte vorher von Hand auf Rampen und Brücke, auch in der Höhe.
- **Rivalen brauchen die Linie daneben.** Im Versuch kam ohne Umweg einer von vier in 60 Sekunden nie vorbei; mit Umweg fuhren alle vorbei.
- **Überspringen kann man ein Hindernis nicht**, auch kein niedriges: Es sperrt unsichtbar bis 1960 über seiner Oberkante.

### Hindernis oder Originalwand unter einer Brücke

Liegt eine Fläche darüber, endet die Sperre **100 unter dieser Fläche**. Oben fährt man frei, unten hält das Hindernis wie immer. Das gilt
für deine Hindernisse unter eigenen Flächen und unter Straßen der Strecke, und für Originalwände unter eigenen Flächen.

**Ragt es neben der Brücke hervor**, endet die Sperre auch dort so tief. Liegt die Brücke niedrig, kann man es daneben überspringen; eine Figur
springt gut 600 hoch. Der Build sagt es dir. **Teile das Hindernis genau entlang der Brückenkante:** eines darunter, eines daneben. Im Spiel
hielt das äußere Stück danach jeden Sprung auf, und oben blieb es frei, bei gerader wie bei schräger Kante. Eine Originalwand kannst du nicht teilen. Dort
hilft nur eine höhere Brücke.

### Zwei Stockwerke

- Die obere Fläche muss **unten offen** sein. Zwischen ihrer Unterseite und der unteren Fläche müssen überall **mindestens 246** frei sein.
  Mit Dicke 100 liegt sie also mindestens 346 höher. Bei genau diesem Maß kann man unten kaum springen; mit 600 Abstand springt man 245 hoch.
- **Rampen beginnen neben der unteren Fläche**, nicht auf ihr: Das unterste Stück einer Rampe ist massiv.
- Höchstens **zwei** eigene Böden übereinander. Beide dürfen Hindernisse tragen, und beide dürfen eine andere Straße kreuzen.
- Wer oben herunterfällt, landet auf dem unteren Stockwerk oder rollt von dort weiter auf den Boden.

### Start auf einer Brücke

1. Den Pfeil `mm_start` auf die Fläche setzen, auch in der Höhe. Platte, Rampe und oberes Stockwerk gehen.
2. **Alle vier Kugeln** müssen über der Brücke liegen, sonst kommt ein Hinweis.
3. Der Start gehört **vor** Punkt 0 der Fahrlinie, also dorthin, wo man ankommt, bevor man Punkt 0 erreicht.

**Warum vor Punkt 0?** Stehen Rivalen schon dahinter, bekommen sie beim Losfahren eine Runde geschenkt, der Spieler nie. Das Rennen
endet dann für ihn eine Runde zu früh. Das gilt auch ohne Brücke. Im Hinweis dazu heißt der erste Punkt der Kurve „Punkt 0“ und der nächste „Punkt 1“.

### Damit Rivalen die Rampe treffen

Rivalen steuern grob. Auf FIGEIGHT begann eine Auffahrt etwa 300 hinter einer Kurve: In 22 von 41 Durchgängen fuhren sie an der Rampe vorbei,
unter der Brücke weiter und hingen dort meist 4 bis 6 Sekunden. Auf RATMAZE1 hing einer bis zum Ende des Rennens. **Der Build merkt das nicht.** Darum:

- Rampen **nicht direkt hinter eine Kurve** setzen,
- Rampen und Brücken **so breit wie die Straße** bauen, bis an ihre Wände. Auf RATMAZE1 fielen Rivalen in einen Spalt von nur 8 bis 11 Einheiten neben der Brücke
  (8 Stürze in 9 Rennen),
- den **Weg unter der Brücke verschließen**, wenn dort niemand fahren soll, zum Beispiel mit einem Hindernis,
- ein ganzes Rennen mit Rivalen ansehen.

### Welche Strecken einmal neu bauen?

Am Ordner musst du nichts ändern. Baue den Mod einmal neu, wenn auf deiner Strecke

- ein Hindernis unter einer eigenen Fläche oder unter einer Straße der Strecke steht,
- eine eigene Fläche über einer Originalwand liegt, vor allem bei hohen Brücken (gerechnet: bei 600 Höhe kein Fall, bei 1000 schon),
- die Fahrlinie geändert ist, auch per Knopf. Nach manchen Umwegen zählten die Runden des Spielers nie. Wo nichts fehlt, bleibt der Mod gleich.

Alle anderen Strecken bleiben bytegleich. Im Netplay brauchen danach alle das neue Paket.

**Szenen aus einem älteren Import:** Willst du darin Hindernisse auf Brücken stellen, importiere die Strecke neu.

### Meldungen

**Beim Export aus Blender** (vorn steht der Name des Objekts):

| Meldung | Was hilft |
|---|---|
| „… steht auf bruecke.“ | Nichts zu tun, nur zur Kontrolle. |
| „… ragt durch bruecke, steht aber nicht darauf. Unterkante auf bruecke setzen, wenn es darauf stehen soll.“ | Meist sitzt die Mitte des Würfels auf der Brücke. Hochschieben. |
| „… Die Unterkante liegt 512 über dem Boden, auf den der Build das Hindernis stellt (z 0); …“ | Ohne eigene Fläche steht ein Hindernis immer auf dem Boden der Strecke, auf FROZENPO also unter der sichtbaren Straße. Unterkante dorthin setzen und so hoch bauen, dass es durch die Straße ragt, oder eine eigene Fläche darunterlegen. |
| „… hat denselben Umriss in mehreren Höhen; nur das unterste Hindernis bleibt. …“ | Für jedes Stockwerk ein eigenes Objekt nehmen. |
| „Die Szene stammt aus einem älteren Import; die Höhe mancher Hindernisse zählt darum nicht. …“ | Strecke neu importieren. |
| „Der Eintrag boden geht beim nächsten Export verloren, …“ (beim Import) | Der Satz davor nennt den Grund. Hindernis auf seine Fläche stellen. |

**Fehler beim Bauen** (der Build bricht ab):

| Meldung | Was hilft |
|---|---|
| „Hindernis N: Den Boden bruecke gibt es nicht.“ | `boden` muss der `name` eines Eintrags aus `befahrbar` sein. In Blender neu exportieren. |
| „Hindernis N: Der Name bruecke kommt mehrmals vor; Boden umbenennen.“ | Jedem Eintrag in `befahrbar` einen eigenen Namen geben. |
| „Hindernis N: liegt nicht ganz auf bruecke; verschieben oder kleiner machen.“ | Es ragt mehr als 2 Einheiten über den Rand. |
| „Hindernis N: liegt über einem Knick von bruecke; dort teilen.“ | An der Kante zwischen Rampe und Platte in zwei Hindernisse teilen. |
| „Hindernis N: boden und section gehen nicht zusammen; section weglassen.“ | `section` in `track.json` löschen. |
| „Befahrbar oben: Über unten sind nur 212 Einheiten Platz, nötig sind 246; höher legen oder dicke verringern.“ | Obere Fläche höher legen oder dünner machen. Überdecken sich zwei Flächen nur um einen schmalen Streifen: auseinanderrücken. |
| „Befahrbar oben: steht massiv auf unten; Rampe neben der Fläche beginnen lassen oder unten offen setzen.“ | Rampe verschieben, oder **Unten offen** einschalten und genug Platz lassen. |
| „Befahrbar oben: mehr als zwei eigene Böden übereinander gehen nicht.“ | Ein Stockwerk weglassen. |
| „Startplatz: Platz N (x, y) steht in Hindernis M.“ | Start oder Hindernis verschieben. |

**Hinweise beim Bauen** (der Build läuft durch):

| Meldung | Was hilft |
|---|---|
| „Hindernis N ragt durch bruecke und sperrt auch oben.“ | Niedriger machen, wenn man oben frei fahren soll. |
| „Hindernis N ragt unter bruecke hervor: Daneben kann man es überspringen. In zwei Hindernisse teilen, eines darunter und eines daneben.“ | Entlang der Brückenkante teilen, oder das Überspringen hinnehmen. |
| „Originalwand bei (x, y) ragt unter bruecke hervor: Daneben kann man sie überspringen. bruecke mindestens 710 über … legen, wenn das nicht sein soll.“ | Brücke so hoch legen, oder hinnehmen. |
| „Hinweis: Startplatz: Platz N (x, y) steht neben der Brücke.“ | Brücke breiter bauen, oder den Pfeil verschieben. |
| „Hinweis: Startplatz: Platz N (x, y) steht in Hindernis M; auch in der Höhe des Starts sperrt das noch.“ (auch „in einer Wand der Strecke“) | Das Hindernis liegt tiefer oder höher als der Start, sperrt dort aber trotzdem. Verschieben. |
| „Hinweis: Bei N von 4 bekannten Startplätzen ist es zu Punkt 1 der Fahrlinie näher als von Punkt 0 aus; …“ | Start zurückschieben oder Punkt 0 in Fahrtrichtung weiter nach vorn. Knapp an der Grenze kommt der Hinweis etwas zu früh. |

**Beim Knopf „Fahrlinie um Hindernisse legen“** (die Linie bleibt dann, wie sie ist):

| Meldung | Was hilft |
|---|---|
| „Neben Hindernis N ist auf bruecke kein Platz für die Fahrlinie; …“ | Auf einer Seite 300 Platz schaffen: Hindernis an den Rand rücken, schmaler machen, oder Brücke verbreitern. Oder die Linie von Hand legen. |
| „Hindernis N blockiert die Fahrlinie an der Auffahrt von bruecke, …“ | Hindernis vom Fuß der Auffahrt wegschieben. |
| „Hindernis N: Die Fahrlinie läuft bei (x, y) durch bruecke; …“ (auch „über die Kante von“) | Die Linie trifft dort die Brücke von der Seite. Zuerst die Kurve von Hand über die Brücke oder an ihr vorbei legen, dann wieder den Knopf drücken. |
| „Hindernis N ragt durch bruecke und sperrt auch oben. Die Fahrlinie kann dort nicht automatisch umgelegt werden; …“ | Hindernis niedriger machen oder verschieben. |
| „Hinweis: Die Fahrlinie führt unter Hindernis N durch, …“ (auch „über Hindernis N hinweg“) | Ist das so gewollt, nichts tun. Sonst bei „unter“ die Punkte der Linie auf die Brücke heben und den Knopf noch einmal drücken, bei „über“ das Hindernis höher machen. |

Auf RATMAZE2 und NURSERY lassen sich Punkte nur verschieben; der Knopf geht dort nicht. Schiebe vorhandene Punkte von Hand um das Hindernis.

### Seltene Grenzen

- **Naht:** Springt man unter einer Brücke **genau** auf der Kante zweier Stücke, geht man durch die Platte nach oben. Eine Einheit daneben nicht.
- **Kein waagrechter Boden:** Auf 17 Strecken, etwa FIGEIGHT und CROQUET, fand die Prüfung keine Stelle für ein Hindernis unter einer Brücke. Dort hilft
  eine niedrige eigene Fläche als unteres Stockwerk.
- **„Abschnitt N der Strecke kann hier kein Hindernis aufnehmen; Hindernis verschieben.“:** Diesem Teil der Strecke fehlt etwas, das ein
  Hindernis braucht (Stellen auf CONSOLE, JAP und TRAIN2).
- **Dünne Streifen:** Flächen bis etwa 5 Einheiten Breite (Dreiecke bis 8) lassen die Sperre von unten durch.
- **Fläche knapp über dem Boden:** Liegt eine eigene Fläche höchstens 75 über dem Boden, auf dem ein noch niedrigeres Hindernis steht, sperrt es
  darauf weiter. Einen Hinweis gibt es nicht.
- **Eigener Boden genau auf Höhe der Strecke:** Der Export lässt das Hindernis dann auf dem Boden der Strecke.
- **Rampe vom unteren zum oberen Stockwerk:** Der Build hält beide für eine Brücke. Kann man vom unteren aus über eine Wand springen, fehlt der Hinweis.
- **Originalwand im Fuß einer Rampe:** Sie kann ohne Hinweis im Weg stehen (gefunden auf TOYSWEEP).
- **Zwei Wände auf FLYONBEE:** Liegt ein eigener Boden weniger als 100 über ihrer Straße, halten sie dort womöglich nicht mehr. Sie stehen weit
  neben der Fahrlinie.
- **Weit neben der Linie:** Fährt man mehr als 100 neben einer geänderten Fahrlinie, kann ein Punkt ohne Hinweis ausfallen und die Runde nicht zählen.
- **Start weit weg:** Liegt er mehr als 2048 von Punkt 0 entfernt, prüft der Build die geschenkte Runde nicht.
- **Sturz in ein Hindernis:** Wer aus großer Höhe genau in die Mitte fällt, kann stecken bleiben (einer von fünf Versuchen).
- **Nur Bild:** Eine Figur auf dem unteren Stockwerk wird manchmal über die obere Platte gezeichnet. Liegt eine Fläche dicht über einer schrägen Straße,
  scheinen Teile der Straße durch (RAMPSTEP).

### Stand Teil 16

**Im Spiel gefahren (belegt)**, aus Blender gebaut:

- Hindernisse auf Platte und Rampe und unter der Brücke auf RATMAZE1, FIGEIGHT und RAMPSTEP. Eine von 40 Fahrten gegen das Hindernis auf der Platte von RAMPSTEP kam
  vorbei. Sie ließ sich nicht wiederholen und ist nicht erklärt.
- Originalwände unter einer Brücke, **nur auf RATMAZE1**.
- Zwei Stockwerke auf RATMAZE1 und FIGEIGHT, dort beide mit eigenem Abschnitt.
- Start auf Platte und Rampe (RATMAZE1, FIGEIGHT) und auf dem oberen Stockwerk (RATMAZE1): Alle fünf Figuren stehen, die Runden zählen richtig.
- Rennen mit Umweg per Knopf auf RATMAZE1, FROZENPO und FLYONBEE: Die Runden zählen, auf RATMAZE1 auch auf der anderen Seite des Hindernisses. Rivalen kommen vorbei,
  auf RATMAZE1 auch auf einer Brücke. Auf RATMAZE2 und JAP ist das nicht belegt.
- Netplay mit zwei Spielern auf FIGEIGHT, einer oben, einer unten, Rollback und Delay: gleiche Prüfsummen. Im Rollback musste das Spiel dabei nie wirklich
  zurückspulen; dieser Fall ist also nicht belegt.

Einzelheiten: `NOTES.md`, „Strecken-Editor Teil 16“.

## Ganz neue Strecken (Teil 17)

Du ziehst in Blender eine Linie, und der Editor baut daraus eine ganz neue Straße mit Wänden. Alles andere macht er selbst:
Fahrlinie, Start, Rücksetzorte, Runden, Kameraflug, Sammelteile, Zielzeit und Geist.

Die neue Strecke hat keinen eigenen Platz im Menü. Sie **ersetzt eine Strecke des Spiels, die Vorlage**. Von ihr bleiben Fahrzeug,
Klänge, Licht und Hintergrund. Diese sieben gehen:

| Vorlage | Name im Spiel | |
|---|---|---|
| `RATMAZE1` | Mice N Easy | voreingestellt |
| `SLICDICE` | Blade Runners | |
| `TOYSWEEP` | All Over The Shop | |
| `DIY` | Blueprint Sprint | |
| `SK8BOARD` | Half Pipe Dream | Skateboard, ohne Sammelteile |
| `FLYONBEE` | Apiary Japery | Biene, Linien statt Wänden |
| `JETSKI` | Jet Set Go! | Jetski, ohne Sammelteile |

### In fünf Schritten zum ersten Rennen

Das Add-on muss eingerichtet sein (Abschnitt 2). Trage dort am besten eine eigene Mod-ID für die neue Strecke ein.

1. **Anlegen:** Eine leere Blender-Datei öffnen und **Neue Strecke …** drücken. Den Ort wählen, rechts **Vorlage** und **Neuer Ordner**
   (Name des Ordners) einstellen. Es erscheint ein fertiges Oval, das du sofort bauen und fahren kannst.
2. **Verformen:** Die Kurve **Straße** anklicken, Tab drücken, einen Punkt auswählen und mit G verschieben. Nach oben ziehen macht einen Hügel.
   Alt+S macht die Straße an diesem Punkt breiter oder schmaler. Punkte hinzufügen und löschen geht wie bei jeder Kurve.
3. **Ansehen:** **Straße aktualisieren** zeichnet Straße und Wände neu und prüft sie. Stimmt etwas nicht, kommt eine Meldung, und der
   3D-Cursor springt an die erste genannte Stelle.
4. **Bauen:** **Mod bauen** schreibt den Ordner und baut das Paket.
5. **Fahren:** Im Launcher unter **Mods** das Feature „Circuits“ des Pakets einschalten, dann im Spiel die Strecke der Vorlage wählen.

Ohne Blender legst du den Ordner so an. Die Straße änderst du dann in `track.json`:

```bash
python3 -m tools.mmtrack new  <cue> RATMAZE1 ~/strecken/neu
python3 -m tools.mmtrack pack <cue> RATMAZE1 ~/strecken/neu --out <Spielordner>/mods/installed --id mmtrack.neuestrecke
```

`build` prüft und baut nur die `.GT`. Zielzeit und Geist entstehen erst mit `pack`, also auch die Meldungen dazu.

### Was in der Szene steht

| Objekt | Bedeutung |
|---|---|
| `Straße` | die geschlossene Kurve. Nur sie bestimmt die Form. |
| `mm_strasse_vorschau` | Bild von Straße und Wänden. Es lässt sich nicht anklicken und wird nicht exportiert. |
| `mm_racing_line`, `mm_start` | Fahrlinie und Startpfeil, wie in Teil 7 und 8 |
| `mm_teil_NNN` | ein Sammelteil. Verschieben, kopieren und löschen geht. Die Art steht im Panel. |

**Fahrlinie, Start und Sammelteile folgen der Straße**, solange du sie nicht anfasst. Hast du eines davon geändert, bleibt es stehen, wo es ist.
Forme deshalb zuerst die Straße fertig und ändere erst danach die Fahrlinie. Auch **Fahrlinie um Hindernisse legen** zählt als Änderung, sobald ein Umweg
nötig war. **Fahrlinie und Start automatisch** verwirft deine Änderungen an beiden.

**Start:** Der Editor sucht das geradeste Stück von 900 Länge, das mindestens 700 breit ist, und setzt den Start in die Mitte.

**Hindernisse, Deko, eigene Bilder, befahrbare Flächen und Brücken** gehen wie auf den Strecken des Spiels. Ein Hindernis steht von selbst auf der Straße, auch am Hang und
über einem Knick. Es muss ganz auf der Straße liegen. `boden` brauchst du nur, wenn es auf einer eigenen Brücke stehen soll. Eine Brücke quer über die
Straße lässt sich bauen, ist aber nicht gefahren; lege sie mindestens 710 über die Straße, damit die Wände darunter ganz sperren.

### Einstellungen

Die Einstellungen erscheinen im Panel, wenn die Kurve **Straße** angeklickt ist.

| Im Panel | In `strasse` | Bedeutung | Vorgabe | Erlaubt |
|---|---|---|---|---|
| Breite | `breite` je Punkt | Breite dort, wo der Radius des Punktes 1 ist | 800 | 400 bis 3000, am Start mindestens 700 |
| Wandhöhe | `wand.hoehe` | Höhe der Wände über der Straße | 500 | 1 bis 3000 |
| Wand links, Wand rechts | `wand.links`, `wand.rechts` | in Fahrtrichtung gesehen | an | an oder aus |
| Straße, Wand: zwei Farben | `aussehen.boden`, `aussehen.wand` | wechseln sich von Stück zu Stück ab | Brauntöne, Rot und Weiß | jede Farbe |
| Bild | wie oben | statt der Farben ein eigenes Bild (`bild:name`, Material `mm_bild_name`, siehe Teil 10) oder eine Textur der Vorlage | leer | Vorschläge erscheinen beim Tippen |
| Material | `material` | Untergrund aus der Tabelle der Vorlage | −1 = automatisch (im Ordner fehlt das Feld) | RATMAZE1 0 bis 2, SLICDICE 0 bis 14, TOYSWEEP 0 bis 16, DIY 0 bis 17, SK8BOARD 0 bis 12 |
| Zielzeit (s) | `zielzeit` in Hundertstelsekunden | Zeit, die man im Zeitfahren (Turnier) schlagen muss | 0 = automatisch (im Ordner fehlt das Feld) | bis 96 s |
| Sammelteile | `teile` | aus = keine (leere Liste). Aus- und wieder einschalten verteilt sie neu. | an, 10 Stück | höchstens 30 |
| Hintergrund der Vorlage | `hintergrund` | eine Bodenfläche der Vorlage weit unter der Straße; aus = schwarz. Einen eigenen Raum (`raum`) gibt es nur im eigenen Editor. | an | an oder aus |

**Grenzen der Form**, in Spieleinheiten (1000 = 1 m in Blender):

| Was | Erlaubt |
|---|---|
| Ort eines Punktes | x und y 500 bis 32 000, z −20 000 bis 0 (in Blender: Y −0,5 bis −32, Höhe 0 bis 20) |
| Länge der Runde | 12 000 bis 160 000 (das Oval hat rund 27 500) |
| Steigung | höchstens 45°, gemessen an der Fahrbahn; in Kurven zählt der steilere Innenrand |
| Abstand der Punkte in `track.json` | höchstens 1024 von oben gesehen. Blender setzt die Zwischenpunkte selbst. |
| Zahl der Punkte in `track.json` | mindestens 8 |
| zwei Teile der Straße | dürfen sich von oben gesehen nicht berühren, Wände mitgerechnet, auch nicht in verschiedener Höhe |

**Hügel:** Bis 30° fuhren im Test alle Figuren hinauf und hinunter. Über eine scharfe Kuppe hüpfen sie. Ein Knick bis 10° macht
kaum etwas aus. Ab mehr als 15° kommt ein Hinweis. Runde Kurven teilt Blender so fein, dass der Hinweis nicht kommt.

### Beispiel: eine kleine Runde mit Hügel

Die Runde ist rund 14 000 lang. Hinten liegt ein flacher Hügel, oben ist die Straße 1200 statt 800 breit. Ersetze damit den Eintrag `strasse` in
einem Ordner, den `new` angelegt hat. Dieses Beispiel ist gebaut und gepackt, aber nicht gefahren.

```json
"strasse": {
  "punkte": [
    {"x": 6000, "y": 10000, "z": -4000, "breite": 800},
    {"x": 7000, "y": 10000, "z": -4000, "breite": 800},
    {"x": 8000, "y": 10000, "z": -4000, "breite": 800},
    {"x": 9000, "y": 10000, "z": -4000, "breite": 800},
    {"x": 10000, "y": 10000, "z": -4000, "breite": 800},
    {"x": 10707, "y": 10707, "z": -4000, "breite": 800},
    {"x": 10707, "y": 11707, "z": -4000, "breite": 800},
    {"x": 10000, "y": 12414, "z": -4000, "breite": 800},
    {"x": 9000, "y": 12414, "z": -4120, "breite": 800},
    {"x": 8000, "y": 12414, "z": -4240, "breite": 1200},
    {"x": 7000, "y": 12414, "z": -4120, "breite": 800},
    {"x": 6000, "y": 12414, "z": -4000, "breite": 800},
    {"x": 5293, "y": 11707, "z": -4000, "breite": 800},
    {"x": 5293, "y": 10707, "z": -4000, "breite": 800}
  ],
  "wand": {"hoehe": 500, "links": true, "rechts": true},
  "aussehen": {"boden": ["farbe:405060", "farbe:506070"], "wand": ["farbe:c83c32", "farbe:dcdcdc"]},
  "hintergrund": true,
  "zielzeit": 900
}
```

- Die Punkte stehen in Fahrtrichtung. Der letzte ist wieder mit dem ersten verbunden. Kleineres `z` ist höher.
- `punkte` und `wand` müssen da sein, alles andere darf fehlen.
- Ein Sammelteil ist ein Eintrag `{"x": …, "y": …, "z": …, "art": …}` in `teile`. Als `art` gehen nur Zahlen, die auch die Vorlage benutzt; auf RATMAZE1 sind
  das 4097 und 36865. Bei einer falschen Zahl nennt die Meldung die möglichen.
- `lists`, `floors` und `textures` bleiben leer.

### Zielzeit, Geist, Rekorde und Speicherkarte

- **Zeitfahren im Turnier:** Du fährst gegen die Zielzeit deiner Strecke. Ohne eigene Angabe rechnet der Editor Rundenlänge durch 1700 (Skateboard: 1780) in
  Sekunden. Das ist ein Mittelwert der Originalstrecken und kann zu leicht oder zu schwer sein. Ändere ihn dann im Panel.
- **Geist:** Ein erzeugter Geist fährt in genau dieser Zeit die Fahrlinie ab. Eine eigene bessere Runde ersetzt ihn.
- **Zeitfahren im Rennen:** Hier zeigt das Spiel keine Zielzeit, sondern den **gespeicherten Rekord**. Der Geist braucht dort 18 % mehr Zeit als im
  Turnier, höchstens aber 96 s.
- **Rekorde gehören zum Platz im Menü, nicht zu deiner Strecke.** Anfangs steht dort der alte Rekord der Vorlage. Fährst du schneller und
  speicherst, ist der alte Rekord weg. Auch ein geschafftes Turnier zählt für die Vorlage. (Das steht so im Spielcode; das Speichern selbst ist nicht ausprobiert.)

**Nimm für neue Strecken deshalb eine eigene Speicherkarte.** Im Launcher legt **New** beim Steckplatz der Speicherkarte eine leere Karte an. Mit
**Browse** wählst du später wieder deine alte. Das Spiel muss dafür beendet sein.

### Meldungen

Punkte zählen in Meldungen ab 1. Gemeint sind die Punkte in `track.json`, nicht die wenigen Kurvenpunkte in Blender. Richte dich nach dem Ort in
Klammern oder nach dem 3D-Cursor.

**Fehler** (es wird nichts gebaut):

| Meldung | Was hilft |
|---|---|
| „Die Straße ist hier N breit, nötig sind mindestens 400; …“ / „… erlaubt sind höchstens 3000; …“ | Radius des Punktes mit Alt+S ändern, oder **Breite** im Panel. |
| „Der Start braucht ein Stück von 900 Länge, das überall mindestens 700 breit ist; …“ | Ein gerades Stück der Straße breiter machen. |
| „Die acht Startplätze passen hier nicht auf die Straße, …“ | Die Straße am Start gerader ziehen oder breiter machen. |
| „Die Kurve ist zu eng für die Breite N, der Innenrand überschlägt sich. …“ | Die Kurve weiter ziehen oder die Straße dort schmaler machen. |
| „Die Kurve ist zu eng für die Fahrlinie, …“ | Die Kurve weiter und runder ziehen. |
| „… ist die Straße zu steil, erlaubt sind höchstens 45° …“ | Hügel flacher machen oder länger ziehen. |
| „Zwei Teile der Straße kommen sich hier zu nah, …“ | Auseinanderziehen oder schmaler machen. Kreuzen darf sich die Straße nur mit genug Höhe dazwischen, siehe „Brücken: die Straße führt über sich selbst“. |
| „x ist N, erlaubt ist 500 bis 32000; …“ (auch y und z) | Den Punkt in den erlaubten Bereich schieben. |
| „Der Rand der Straße reicht hier bis (x, y), das Spiel kennt nur Orte bis 32767; …“ | Den Punkt weiter nach innen schieben. |
| „Die Runde ist N lang, nötig sind mindestens 12000; …“ / „… erlaubt sind höchstens 160000; …“ | Die Straße größer oder kleiner ziehen. |
| „Von Punkt … bis Punkt … sind es im Grundriss N, erlaubt sind höchstens 1024; …“ | Kommt nur bei Punkten von Hand in `track.json`. Punkte dazwischen einfügen. |
| „Die Straße hat zu viele enge Kurven: …“ / „Die Straße hat zu viele Punkte …“ | Kurven weiter ziehen oder die Runde kürzen. Bei zu vielen Punkten welche löschen. |
| „Die Linie ist nicht geschlossen. …“ | Alle Punkte auswählen und Alt+C drücken. |
| „Die Szene hat N Straßen (…), eine neue Strecke hat genau eine Linie. …“ | Die anderen Kurven löschen. |
| „Die Kurve „Straße“ fehlt. …“ | Rückgängig machen oder den Ordner neu importieren. |
| „Es ist schon eine Strecke geladen …“ | Eine neue Blender-Datei öffnen. |
| „In … liegt schon eine Strecke. …“ | Einen anderen Namen oder Ordner wählen. |
| „Vorlage … gibt es nicht; als Vorlage gehen …“ | Eine der sieben Vorlagen nehmen. |
| „Bei einer neuen Strecke (strasse) muss … leer sein: …“ | `lists`, `floors` und `textures` in `track.json` leeren. Eigene Flächen gehören in `decor` oder `befahrbar`. |
| „strasse: material muss eine ganze Zahl von 0 bis N sein …“ | Kleinere Zahl nehmen, oder −1 im Panel. |
| „strasse: aussehen: … Stil … gibt es auf dieser Vorlage nicht …“ / „… Bild … gibt es nicht …“ | Einen der Namen in Klammern nehmen. |
| „Sammelteil N: art … gibt es in der Vorlage nicht, möglich sind …“ | Eine der genannten Zahlen nehmen. |
| „strasse: N Sammelteile sind zu viele, erlaubt sind höchstens 30.“ | Welche löschen. |
| „strasse: Die Vorlage hat keine Sammelteile; …“ | Auf SK8BOARD gehen keine. Marken löschen. |
| „Die Zielzeit N s ist zu lang: erlaubt sind höchstens 96,00 s. …“ | Kürzere Zielzeit einstellen. |
| „Hindernis N: liegt nicht ganz auf der Straße; verschieben oder kleiner machen.“ | Das Hindernis ragt über den Rand oder in die Wand. |
| „Hindernis N: liegt über mehreren Abschnitten der Straße; in zwei Hindernisse teilen.“ | Es ist zu groß für eine Naht. Teilen. |
| „Die Fahrlinie läuft gegen die Fahrtrichtung der Straße, so zählt keine Runde. …“ | Du hast die Straße umgedreht, nachdem du die Fahrlinie geändert hast. **Fahrlinie und Start automatisch** drücken, oder die Richtung der Kurve wieder umdrehen. |

**Hinweise** (gebaut wird trotzdem):

| Meldung | Was hilft |
|---|---|
| „Die Straße hat eine Kuppe mit einem Knick von mehr als 15°: …“ | Die Kuppe runder ziehen oder flacher machen. |
| „Steiler als 30° ist die Straße von (x, y) bis (x, y). …“ | Flacher machen. Steiler als 30° ist im Spiel nicht gefahren. |
| „Die Fahrlinie führt nicht genau einmal um die Straße herum, …“ | Nur bei einer Fahrlinie von Hand. Ihre Punkte der Reihe nach auf die Straße legen, oder **Fahrlinie und Start automatisch** drücken. |
| „Bei (x, y) kann das Spiel je nach Spur einen Punkt der Fahrlinie auslassen, dann zählt die Runde nicht. …“ | Die Kurve dort weiter ziehen, die Straße schmaler machen oder Punkte der Fahrlinie löschen. |
| „Um (x, y) liegen die Punkte der Fahrlinie zu dicht. …“ | Die Runden zählen, aber die Computerfahrer lenken dort vielleicht ungenau. Punkte weiter auseinander setzen. |
| „Bei (x, y) finden die Computerfahrer vielleicht nicht den richtigen Weg. …“ | Die Kurve dort weiter ziehen oder die Straße schmaler machen. |
| „Die Fahrlinie liegt mit N Punkten neben der Straße, …“ | Du hast die Straße nach der Fahrlinie verschoben. **Fahrlinie und Start automatisch** drücken. Weitere Hinweise zu Punkten und Rücksetzorten verschwinden dann meist mit. |
| „Der Start liegt bei (x, y) neben der Straße. …“ | Ebenso. |
| „N Sammelteile liegen neben der Straße, …“ | Verschieben, oder **Sammelteile** aus- und wieder einschalten. |
| „Rekorde und Turnier dieser Strecke zählt das Spiel für RATMAZE1, …“ | Kommt bei jedem Bau. Siehe oben: eigene Speicherkarte. |

Meldungen zu Hindernissen, Brücken und Fahrlinie stehen in den Abschnitten davor. „Straßenwand“ meint dort die Wand deiner Straße.

### Was eine neue Strecke nicht kann

- einen eigenen Platz, ein eigenes Vorschaubild oder eine eigene Karte im Menü haben. Dort steht weiter die Vorlage.
- eigene Rekorde haben,
- sich auf gleicher Höhe kreuzen oder sich verzweigen. Über sich selbst führen darf sie (Teil 22), aber nie drei Straßen übereinander. Extrabrücken, die nicht zur Runde gehören, gehen nur in Blender.
- quer geneigte Kurven haben. Die Straße ist quer immer waagrecht.
- bewegliche Teile (Ratten, Züge) oder Klangquellen an einem Ort haben,
- eine selbst gefahrene Runde als Geist mitliefern.

**Gut zu wissen:**

- **Rand des Hintergrunds:** Die Hintergrundfläche ist kleiner als eine große Strecke. Dahinter ist das Bild schwarz.
- **Ohne Wand** fällt man hinunter, scheidet aus und steht nach etwa 2 Sekunden wieder auf der Straße.
- **Kleine Bildfehler:** stellenweise eine haarfeine Linie am Wandfuß; einzelne Bodenkacheln am Hang mit leicht anderem Farbton; ein blaues Straßendreieck
  über dem Fuß einer Rampe. Beim Fahren stört das nicht.
- **Sehr lange Strecken** mit dicht gesetzten Punkten können das 8-MB-Paket brauchen (Teil 3b). Das ist nur gebaut, nicht gefahren.
- **Runden in jeder Spur:** Der Editor sorgt dafür, dass die Runde zählt, egal wo auf der Straße du fährst. Schafft er es an einer Stelle nicht, nennt ein
  Hinweis den Ort. Auf eigenen Brücken über der neuen Straße prüft er nur die Spuren neben der Fahrlinie.
- **Viele Punkte von Hand:** Ab etwa 100 Punkten in einer eigenen Fahrlinie dauert ein Bau 15 bis 40 Sekunden, und es kommen eher Hinweise.
- **Netplay:** Wie immer brauchen alle dasselbe Paket. Gib den Streckenordner weiter.

### Stand Teil 17

**Im Spiel gefahren (belegt):**

- Das Oval auf allen fünf Vorlagen, je ein Rennen mit fünf Figuren: Niemand schied aus, die Runden zählten. Auf TOYSWEEP und SK8BOARD wurden je zwei Stürze
  daneben gemessen; nach 2 Sekunden stand die Figur wieder auf der Straße.
- Eine große Strecke (Runde rund 41 400) mit Hügel, zwei Hindernissen am Hang, Brücke und eigenen Bildern: zwei Rennen, alle Rivalen kamen an den Hindernissen
  vorbei. Über die Brücke fuhr nur der Spieler, die Rivalen fahren daneben.
- Eine Strecke ohne rechte Wand mit einem 1800 hohen Hügel: ein Rennen ohne Ausscheiden. Nach Stürzen vom Hügel standen die Figuren wieder richtig auf dem Hang (4 von 4).
- Eine stark verformte Straße in vier Spuren, eine davon auch langsam: Jede Runde zählte (15 von 15). Dazu ein Rennen mit fünf Figuren.
- Zeitfahren: Zielzeit wird angezeigt, der Geist folgt der Fahrlinie auch am Hang (große Strecke und SK8BOARD).
- Zweikampf mit fünf Figuren auf der großen Strecke, bis zum Sieger.
- Netplay mit zwei Teilnehmern auf der großen Strecke, Rollback und Delay: Alle 318 Prüfsummen waren gleich.
- Steigungen bis 30°, auf einer eigenen Testbahn.

**Nur gerechnet:** 2000 zufällige Straßen auf den fünf Vorlagen: 1526 gebaut, 474 mit Meldung abgelehnt, kein Absturz.

**Nicht geprüft:** Bauen über die Blender-Knöpfe mit der Maus und danach fahren, mehr als fünf Figuren, Teams, Netplay mit mehr als zwei Teilnehmern oder über
ein echtes Netz, Strecken mit 8 MB, Rivalen auf einer Brücke über der neuen Straße, Steigungen über 30°.

**Ungeklärt:** In mehreren Rennen fuhr je ein Rivale die ganze Zeit deutlich langsamer als die anderen. Er hing nirgends fest. Der Grund ist nicht bekannt.

Einzelheiten: `NOTES.md`, „Strecken-Editor Teil 17“.

## Größere Strecken (Teil 3a)

`pack` nimmt auch eine `.GT` an, die größer als das Original ist, etwa aus einem anderen
Werkzeug. Der Editor selbst erzeugt solche Dateien erst in einem späteren Teil.

- **Grenze:** Nur der Datenblock darf wachsen; VRAM- und Klang-Teil nicht. Wie viel, steht je
  Strecke in `tools/mmtrack/limits.py`: gemessener freier Speicher im ungünstigsten Modus
  (Netplay mit 8 Spielern), abzüglich dessen, was die schwerste Figurenwahl zusätzlich braucht,
  und 16 KB Reserve. Bunk Bed Burnout (SCALECTR), Hoops-A-Daisy (CROQUET) und Straight N Marrow
  (GREENHOU) dürfen gar nicht wachsen, weil schon das Original die Reserve nicht übrig lässt;
  19 Strecken haben weniger als 32 KB. Viel Luft haben etwa Mice N Easy (RATMAZE1, 278 860)
  und die Bonusstrecken (über 270 000).
  Darüber bricht `pack` mit einer Meldung ab, die Überschuss, Original und Grenze nennt.
- **Spiel-Build:** Eine größere Strecke wird über das Plugin `mmr_tracks` geladen, das fest
  ins Spiel gebaut ist. Du brauchst also einen Spiel-Build ab diesem Stand. Im Netplay
  braucht ihn jeder Spieler, dazu dasselbe Paket; abweichende Peers werden abgewiesen.
- Bis zur Originalgröße bleibt das Paket ein Disc-Overlay wie in Teil 2.
- Sind für dieselbe Strecke ein Overlay-Paket (Originalgröße) und ein Plugin-Paket (größer)
  eingeschaltet, gewinnt das Plugin. Eine Warnung gibt es dafür nicht; schalte nur eines ein.

## Noch größere Strecken mit 8 MB RAM (Teil 3b)

Wächst der Datenblock über die Grenze oben hinaus, baut `pack` ein Paket, das 8 MB RAM
verlangt, und sagt das mit einem Hinweis.

- **Zweite Grenze:** 6 291 456 Bytes mehr als die 2-MB-Grenze (Heap und Stack rücken um genau
  so viel nach oben). Damit dürfen auch Bunk Bed Burnout, Hoops-A-Daisy und Straight N Marrow
  um gut 6 MB wachsen. Darüber bricht `pack` ab; die Meldung endet mit „mit 8 MB RAM“.
- **Was passiert:** Das Paket verlangt das mitgelieferte Paket `mmr.ram8` (versteckt), und das
  schaltet die 8-MB-Erweiterung des Frameworks ein. Du musst nichts von Hand einschalten.
  Ohne ein solches Paket bleibt das Spiel bei 2 MB.
- **Netplay:** Alle Spieler brauchen dasselbe Paket; wer ein anderes (etwa die 2-MB-Fassung
  derselben Strecke) oder keins hat, wird abgewiesen. Spielstände (Savestates) passen nur zur
  selben RAM-Einstellung.
- **Spiel-Build:** ab diesem Stand (Plugin `mmr_ram8`, fest ins Spiel gebaut).

## Grenzen (Teil 2)

Für ganz neue Strecken gilt „Was eine neue Strecke nicht kann“ in Teil 17. Bei Strecken des Spiels
prüft und meldet der Build Folgendes verständlich:

- Koordinaten außerhalb -32768..32767.
- Polygone oder Listen hinzufügen oder entfernen.
- Eine Liste in eine Rasterzelle schieben, in der schon eine andere liegt. Beispiel: Die
  Endwand von Mice N Easy lässt sich um 350 nach innen schieben, um 400 nicht mehr.
- Ein Wand-Grundriss, der nicht mehr konvex ist oder seine Drehrichtung wechselt.
- Grundrisse großer Kantenbäume (BSP): Sie dürfen nur gemeinsam um denselben Vektor
  verschoben werden.
- Texturen:
  - falsche Bildgröße ist ein Fehler;
  - fremde Farben werden auf die nächste Palettenfarbe gesetzt;
  - Texel, die eine andere Textur mit anderer Palette mitbenutzt, dürfen sich nicht ändern;
  - Paletten bleiben unverändert.
- Ein Wand-Quader, der durch das Verschieben aus -32768..32767 herausragen würde.
- Ein Boden, der so weit verschoben wird, dass eine Wand seiner Sektion nicht mehr wirkt.
  Die Wand wirkt von 1960 über bis 245 unter ihrem Quader. Hebst du die Wand-Grundrisse mit
  an, wandert der Quader mit.
- Material oder Textur einer Fläche tauschen. UVs ändern geht; sie zeigen dann auf andere
  Texel derselben Textur, das Bild selbst bleibt unverändert.
- Fahrlinien mit Abzweigung (NURSERY, RATMAZE2): Punkte lassen sich nur verschieben, nicht
  hinzufügen oder löschen; die Automatik geht dort nicht.
- Größer als das Original wird eine Strecke im Editor durch Hindernisse, Deko, eigene Bilder und
  befahrbare Böden; die Grenze prüft `pack`.

Noch nicht möglich:

- mehr als zwei eigene Böden übereinander;
- Hindernisse, auf die man springen kann;
- erlaubte Abkürzungen: Eine Brücke auf eine andere Straße geht nur, wenn die Fahrlinie darüberführt;
- Sprungfedern: Ihr Auslöser ist nicht geklärt;
- neue Materialien (Grip, Geräusch); wählbar sind die Einträge der Strecke;
- anderer Untergrund für die Originalböden (Ausweg: eine befahrbare Fläche darüberlegen).

Belege und offene Fragen: `NOTES.md`, Abschnitt „Strecken-Editor – Belege“.
