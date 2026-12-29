// How many settings there are to see: simple, normal or expert. A mode only hides fields, it never changes the track. So
// what is hidden and not as usual has to be told, and a message has to say where the setting is that it speaks of.
import { t, satz, sprache } from "./sprache.js";

/** Each shows what the one before shows, and more. */
export const MODI = ["einfach", "normal", "experte"];
export const MODUSNAMEN = { einfach: satz("Einfach"), normal: satz("Normal"), experte: satz("Experte") };

/** Whether something that is there from the mode ab on is seen in modus. */
export const sieht = (modus, ab) => MODI.indexOf(modus) >= MODI.indexOf(ab);

const TISCHTIEFE = 2200, NEU = 200;        // a table under the track makes the floor so deep by itself; size of a new obstacle

/** The names of the fields in which a room differs from one that comes with the editor: from the one it is most like. */
function andererRaum(raum, raeume) {
  if (typeof raum.boden !== "string" || !Array.isArray(raum.wand) || !raum.wand.every(Array.isArray)) return [];
  const wie = (stile) => stile.map((s) => String(s).replace(/^bild:/, "").replace(/_\d+$/, "")).join();       // the same picture twice has a number
  const tisch = (raum.moebel ?? []).some((p) => p.unter);
  const anders = raeume.map((r) => [
    [wie([raum.boden]) !== wie([r.boden]), satz("Boden des Raums")],
    [wie(raum.wand.at(-1) ?? []) !== wie(r.wand.at(-1)), satz("Wände des Raums")],
    [wie(raum.wand.length > 1 ? raum.wand[0] : []) !== wie(r.wand.length > 1 ? r.wand[0] : []), satz("Zweite Reihe darüber")],
    [(raum.rand ?? r.masse.rand) !== r.masse.rand, satz("Wandabstand")],
    [(raum.tiefe ?? r.masse.tiefe) !== r.masse.tiefe && !(tisch && raum.tiefe === TISCHTIEFE), satz("Boden tiefer")],
    [!!raum.licht !== !!r.licht, satz("Licht und Schatten")],
  ].filter(([ja]) => ja).map(([, name]) => name));
  return anders.sort((a, b) => a.length - b.length)[0] ?? [];
}

/** [[mode, [names]]] of the settings that are hidden and not as usual. Left out is what comes by itself or is plain to see
 *  on the track: a round curve, how something is turned, how high furniture stands on other furniture.
 *  ueblich: {breite, hoehe} of a new track; teil(kind) of decor; raeume and vorrat: null until they are here. */
export function verborgen(zustand, { modus, umbau, ueblich, teil, raeume, vorrat }) {
  if (modus === MODI.at(-1)) return [];
  const { einstellungen: e, stuetzen, hindernisse, deko, tausch } = zustand, moebel = umbau ? [] : e.raum?.moebel ?? [];
  const belag = (was) => stuetzen.some((p) => p.belag?.[was]);
  const alle = { normal: [
    [!umbau && e.breite !== ueblich.breite, satz("Übliche Breite")],
    [stuetzen.some((p) => p.art.some((a) => a === "VECTOR" || a === "FREE")), satz("Kurve")],
    [belag("boden"), satz("Boden ab hier")],
    [belag("wand"), satz("Wände ab hier")],
    [belag("form"), satz("Form der Straße")],
    [hindernisse.some((h) => h.hoehe !== NEU || !h.form && (h.breite !== NEU || h.laenge !== NEU)), satz("Maße der Hindernisse")],
    [hindernisse.some((h) => h.unten === true), satz("Hindernisse unter einer Brücke")],
    [deko.some((d) => Object.entries(teil(d.art)?.masse ?? {}).some(([k, [, , neu]]) => d.masse[k] !== neu)), satz("Maße der Deko")],
    [deko.some((d) => d.ueber), satz("Höhe der Deko")],
    ...(!umbau && e.raum && raeume ? andererRaum(e.raum, raeume).map((name) => [true, name]) : []),
    [moebel.some((p) => !p.unter && (vorrat?.find((x) => x.id === p.art)?.masse ?? p.masse).some((v, i) => v !== p.masse[i])), satz("Maße der Möbel")],
    [umbau && Object.keys(tausch ?? {}).length, satz("Texturen der Strecke")],
  ], experte: [
    [!umbau && e.hoehe !== ueblich.hoehe, satz("Wandhöhe")],
    [!umbau && e.teile !== "auto", satz("Sammelteile")],
    [!umbau && e.zielzeit !== null, satz("Zielzeit")],
    [e.linie !== "auto", satz("Fahrlinie")],
  ] };
  return Object.entries(alle).filter(([ab]) => !sieht(modus, ab)).map(([ab, liste]) => [ab, liste.filter(([ja]) => ja).map(([, name]) => name)]).filter(([, namen]) => namen.length);
}

/** Messages that speak of a setting, by the mode that shows it. */
const MELDUNGEN = { normal: [
  satz("%s verdeckt die Figuren auf %d Länge der Straße. Niedriger machen oder auf die andere Seite stellen."),
  satz("Das Hindernis verschieben oder schmaler machen oder die Straße verbreitern."),
  satz("Der Umweg um Hindernis %s führt bei (%d, %d) dicht an einer Kante entlang, dort können Computerfahrer hinunterfallen. Das Hindernis verschieben oder schmaler machen."),
  satz("Der Umweg um Hindernis %s macht bei (%d, %d) eine scharfe Kurve vor einer Kante, dort können Computerfahrer hinunterfallen. Das Hindernis verschieben oder schmaler machen."),
  satz("Die Deko hat %d Flächen, höchstens %d gehen; Teile löschen oder große Bodenflächen kleiner machen."),
  satz("Die Fahrlinie führt über Hindernis %s hinweg; es sperrt dort nicht, darum wird sie nicht umgelegt. Soll es sperren, höher machen, bis es durch die Straße der Fahrlinie ragt."),
  satz("Die Fahrlinie kann dort nicht automatisch umgelegt werden; Hindernis niedriger machen oder verschieben."),
  satz("liegt nicht ganz auf %s; verschieben oder kleiner machen."),
  satz("Neben einem Hindernis, bei %s, finden die Computerfahrer vielleicht nicht den richtigen Weg. Das Hindernis dort verschieben oder kleiner machen und einmal zur Probe fahren."),
  satz("Neben Hindernis %s ist auf %s kein Platz für die Fahrlinie; Hindernis schmaler oder Brücke breiter bauen."),
  satz("Neben Hindernis %s ist auf %s kein Platz für die Fahrlinie; Hindernis vom Fuß der Auffahrt weg verschieben, schmaler oder Brücke breiter bauen."),
  satz("%s: Neben dem Hindernis ist beim Fliegen kein Platz mehr. Es kleiner machen, zur Seite schieben oder die Straße dort breiter ziehen."),
  satz("%s: sichtbare Hindernisse sind höchstens %d hoch (height %d); niedriger bauen oder visible: false."),
  satz("%s: sichtbare Hindernisse sind höchstens %d hoch (height %d, an der tiefsten Stelle %d); niedriger bauen oder visible: false."),
  satz("Der Raum wird zu groß für das Spiel. Die Strecke kleiner machen oder die Wände näher heranholen."),
  satz("Raum: %s: Es muss ein eigenes Bild sein (%r)."),
  satz("Raum: %s: Bild %s gibt es nicht."),
  satz("Raum: %s: Bild %s hat Block-Paletten, das geht hier nicht."),
  satz("Raum: %s: Breite und Höhe von Bild %s müssen durch %d teilbar sein."),
  satz("Raum: %s muss eine ganze Zahl von %d bis %d sein (%r)."),
  satz("Der Tisch steht unter der ganzen Strecke und wächst mit ihr. Wie hoch er ist, bestimmt „Boden tiefer“."),
  satz("Textur %s gibt es auf dieser Strecke nicht."),
  satz("Textur %s scheint durch und lässt sich nicht ersetzen."),
  satz("Textur %s: Bild %s gibt es nicht."),
  satz("Textur %s: Bild %s hat bloecke; damit geht das Ersetzen nicht."),
], experte: [
  satz("Fahrlinie oder Start in track.json sind kaputt. „Fahrlinie und Start automatisch“ macht sie neu."),
  satz("Entweder die Straße zurückformen oder den Knopf „Fahrlinie und Start automatisch“ drücken."),
  satz("Die Fahrlinie läuft gegen die Fahrtrichtung der Straße, so zählt keine Runde. Die Richtung der Straße wieder umdrehen oder den Knopf „Fahrlinie und Start automatisch“ drücken."),
  satz("Die Fahrlinie führt nicht genau einmal um die Straße herum, so zählen die Runden nicht. Ihre Punkte der Reihe nach auf die Straße legen oder den Knopf „Fahrlinie und Start automatisch“ drücken."),
  satz("Was von Hand gesetzt war (%s), ist nicht mehr da. Rechts „automatisch“ wählen."),
  satz("Verschieben, oder „Sammelteile“ aus- und wieder einschalten, dann werden sie neu verteilt."),
  satz("strasse: %d Sammelteile sind zu viele, erlaubt sind höchstens %d."),
  satz("strasse: Die Vorlage hat keine Sammelteile; teile leer lassen oder eine andere Vorlage wählen."),
  satz("Die Zielzeit %s s ist zu lang: erlaubt sind höchstens %s s. Die Runde kürzen oder eine kürzere Zielzeit einstellen."),
  satz("Die Zielzeit muss mindestens %s s betragen."),
] };

let muster = { sprache: null, alle: [] };         // [mode, pattern] in the language of the page, the last mode first

/** The pattern of a text of the server with anything in its placeholders. */
const alsMuster = (text) => new RegExp(text.split(/%(?:\d+\$)?[-0-9.]*[sdrxXf]/).map((s) => s.replaceAll("%%", "%").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("[^]*?"));

/** A message, and where the setting is that it speaks of, if this mode hides that. */
export function mitModus(text, modus) {
  if (modus === MODI.at(-1)) return text;
  if (muster.sprache !== sprache()) {
    muster = { sprache: sprache(), alle: [...MODI].reverse().flatMap((ab) => (MELDUNGEN[ab] ?? []).map((m) => [ab, alsMuster(t(m))])) };
  }
  const ab = muster.alle.find(([, m]) => m.test(text))?.[0];
  return ab && !sieht(modus, ab) ? `${text} ${woSteht(ab)}` : text;
}

/** Says which mode shows the setting. */
export const woSteht = (ab) => t("Die Einstellung dafür zeigt der Modus „{modus}“.", { modus: t(MODUSNAMEN[ab]) });
