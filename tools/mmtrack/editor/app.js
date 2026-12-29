// The page: what is open, and what happens when one presses something.
import { ruf, lebe, Neueste } from "./api.js";
import { Verlauf, setzeUmgebung, setzeRaum } from "./modell.js";
import * as hindernisse from "./hindernisse.js";
import * as deko from "./deko.js";
import * as moebel from "./moebel.js";
import { waehleAussehen, hole, MUSTER } from "./auswahl.js";
import { kreuzungBei } from "./kreuzungen.js";
import { lies, alsForm, alsRaum } from "./kulisse.js";
import { Ansicht } from "./ansicht.js";
import { Raumansicht } from "./ansicht3d.js";
import { Profil } from "./profil.js";
import { Panel } from "./panel.js";
import { el, frage, einrichten, neueStrecke, waehleFuerDatei, waehleStrecke, sprachwahl, beiSprache } from "./dialoge.js";
import { mitModus, sieht, woSteht } from "./modus.js";
import { SPRACHEN, passend, satz, sprache, sprich, t, tn, feste } from "./sprache.js";

const $ = (id) => document.getElementById(id);
const SICHERN = 2000, MENUE = 300;  // ms after the last change
const BILD = 512;                   // most pixels of an own picture across; the game shows 128

/** Nothing chosen, nothing about to be put. */
const nichts = () => ({
  wahl: new Set(), auswahl: new Set(), dekowahl: new Set(), moebelwahl: new Set(),   // points, obstacles, decor, furniture; never two kinds at once
  setzt: false,                     // the next click puts a new obstacle
  setztDeko: null,                  // every click puts a part of this kind
  setztMoebel: null,                // every click puts such a piece of furniture: one of the stock
  kreuzung: null,                   // where the chosen crossing is
  textur: null,                     // the chosen texture of a circuit of the game
});

/** What is open; Ansicht, Profil and Panel read it and change it with setze and waehle. */
const offen = {
  strecke: null, zustand: null, form: null, folge: null, fremd: [], stelle: null, eigeneTeile: false, ...nichts(),
  bilder: new Map(),                // {style: {b, h, punkte, farbe} or null} of pictures and textures; a new one with every change
  bildfarben: {},                   // {style: "#rrggbb"} of them
  modus: "einfach", sieht: (ab) => sieht(offen.modus, ab),          // how many settings are to be seen: only that, never the track
  mitModus: (text) => mitModus(text, offen.modus), ueblich: () => start.ueblich,
  muster: [], teil: (art) => start.teile.find((x) => x.art === art),
  nurErsatz: () => !!offen.strecke?.nur_ersatz,
  umbau: () => offen.strecke?.art === "umbau",      // a circuit of the game, of which the road stays
  kulisse: null,                    // Kulisse of it, once it is here
  bildVon: (stil) => offen.bilder.get(offen.zustand.tausch?.[stil]) ?? offen.kulisse.texturen.get(stil),
  raum: null,                       // the same of what is round a new track: its room or the ground of the template
  grundbilder: new Map(),           // {style: picture} on the ground of the template
  raumbild: (stil) => offen.bilder.get(stil) ?? offen.grundbilder.get(stil),
  raeume: null, vorrat: null, letzterRaum: null, nimmRaum,         // rooms and furniture that come with the editor, the last one of this track, and how to take one
  waehleTextur, ersetze, original,
  umweg: null,                      // the line round the obstacles: {schluessel, linie, fehler}
  absagen: null,                    // why there is no bridge: {zustand, ort, text}
  absage: () => (offen.absagen?.zustand === offen.zustand ? offen.absagen.text : ""),
  setze, waehle, waehleHindernisse, waehleDeko, waehleMoebel, waehleKreuzung, setzeDeko, setzeMoebel, aussehen, baueBruecke: (tauschen) => baueBruecke(offen.kreuzung, tauschen), stelleSetzen, verdopple, eigenesBild,
  linie: () => umweg()?.linie ?? offen.folge?.linie ?? [],
  fehler: () => [...(offen.form?.fehler ?? []), ...(offen.folge?.fehler ?? []), ...(offen.umbau() ? [] : umwegfehler())],
  farben: () => ansicht.flaeche.farben,
  zieht: () => !!profil.zug?.gezogen || (!!ansicht.zug?.gezogen && ansicht.zug.art !== "schieben"),
};
const ANSICHTEN = ["beides", "2d", "3d"];
let zuletzt = null;                 // the view one used last: Taste F is for that one
let start, ansicht, raum, profil, panel, verlauf;
let merken = false;                 // a step is done, its settled form still has to come
let gebaut = null;                  // {stand, ok, paket, auftrag, zeilen} of the last build
// arbeit: null or a function that says what is being done, notizen: [{text, art}]; a text of the page itself is a function
let anteil = null;                   // of the work that is done, null: nobody knows
let arbeit = null, tot = false, gesichertUm = null, sicherer = null, zeichner = null, notizen = [];

// ---- the form

const formen = new Neueste((d) => ruf("form", d), (form) => {
  offen.form = alsForm(form);
  if (!formen.wartet) {
    offen.zustand = { ...offen.zustand, stuetzen: form.stuetzen };      // with the handles as the server puts them
    formVon = schluessel(offen.zustand);
    if (merken) halteFest();
    bestelleUmweg();
  }
  zeige();
}, abgelehnt);
const folgen = new Neueste(async (d) => ({ ...await ruf("folgen", d), von: schluessel(d.zustand) }), (folge) => {
  offen.folge = folge;
  offen.raum = alsRaum(folge.raum ?? [], offen.raum);
  bestelleUmweg();
  zeige();
}, melde);

// ---- the line round the obstacles, which takes a second or more

let formVon = null, bestellt = null;    // what the form is of, and what the line was last asked for

/** What the line depends on: with it an answer that comes late is known to be of another road. */
function schluessel(zustand) {
  let s = schluessel.alle.get(zustand);
  if (s === undefined) {
    const { menuname, menubild, boden, wand, hintergrund, raum: umher, zielzeit, ...rest } = zustand.einstellungen;
    s = JSON.stringify([rest, zustand.stuetzen.map(({ ort, links, rechts, radius, art }) => (
      [ort, radius, art, art[0] === "ALIGNED" || art[0] === "FREE" ? links : 0, art[1] === "ALIGNED" || art[1] === "FREE" ? rechts : 0])),
    zustand.hindernisse.map(hindernisse.fuerDieLinie)]);
    schluessel.alle.set(zustand, s);
  }
  return s;
}
schluessel.alle = new WeakMap();

const umwege = new Neueste(async (d) => {
  let a;
  try { a = await ruf("linie", { ordner: d.ordner, zustand: d.zustand }); } catch (e) {
    melde(e);
    a = { linie: [], fehler: [] };
  }
  return { linie: a.linie, fehler: a.fehler, schluessel: d.schluessel, sprache: d.sprache, ordner: d.ordner, nr: d.nr };
}, (a) => {
  if (a.ordner !== offen.strecke?.ordner) return;
  offen.umweg = a;
  bestellt = null;                      // of an older state, after undoing: that of now is asked for again
  bestelleUmweg();
  zeige();
});

/** The answer, if it is of what is open now. */
const umweg = () => (offen.umweg && offen.zustand && offen.umweg.schluessel === schluessel(offen.zustand)
  && offen.umweg.sprache === sprache() ? offen.umweg : null);

/** Where it finds no way. An own road is not built with that, a circuit of the game is. */
const umwegfehler = () => (offen.form?.gueltig ? umweg()?.fehler ?? [] : []);

const umwegFehlt = () => !tot && !!offen.folge?.umweg && !!offen.form?.gueltig && !umweg();

/** Asks for it once form and what follows from it are those of the state. */
function bestelleUmweg() {
  const s = schluessel(offen.zustand);
  if (!umwegFehlt() || formVon !== s || offen.folge.von !== s || bestellt === s) return;
  bestellt = s;
  umwege.stelle({ ordner: offen.strecke.ordner, zustand: offen.zustand, schluessel: s, sprache: sprache() });
}

const menues = new Neueste((d) => ruf("menue", d), (menue) => {
  if (menue.ordner === offen.strecke?.ordner) panel.zeigeMenue(menue);
}, melde);

/** The track selection takes longer than the form: it waits until nothing changes for a moment. */
function menueBald(ms = MENUE) {
  clearTimeout(zeichner);
  zeichner = setTimeout(() => {
    zeichner = null;
    if (offen.strecke && !tot) menues.stelle({ ordner: offen.strecke.ordner, zustand: offen.zustand });
  }, ms);
}

/** A state the server does not take: back to the last one that was good, or nothing would be kept from here on. */
function abgelehnt(e) {
  melde(e);
  if (tot || formen.wartet || !verlauf || offen.zustand === verlauf.jetzt) return;
  merken = false;
  kuerzeWahl(verlauf.jetzt);
  setze(verlauf.jetzt, false);
  panel.zeige(true);
}

/** A new state. fertig: a step that can be undone, not one in the middle of a drag. */
function setze(zustand, fertig) {
  offen.zustand = zustand;
  offen.stelle = null;
  merken ||= fertig;
  formen.stelle({ ordner: offen.strecke.ordner, zustand });
  menueBald();
  zeige();
}

function halteFest() {
  merken = false;
  verlauf.merke(offen.zustand);
  nachher();
}

/** After every step, also undone ones. */
function nachher() {
  folgen.stelle({ ordner: offen.strecke.ordner, zustand: offen.zustand });
  holeBilder();
  haltSicherer();
  sicherer = setTimeout(sichere, SICHERN);
}

/** No backup is due any more. */
function haltSicherer() {
  clearTimeout(sicherer);
  sicherer = null;
}

async function sichere() {
  haltSicherer();
  if (!offen.strecke || tot) return;
  try {
    await ruf("sichern", { ordner: offen.strecke.ordner, zustand: offen.zustand });
    gesichertUm = new Date();
  } catch (e) { melde(e); }
}

function waehle(nummern) {
  Object.assign(offen, nichts(), { wahl: new Set(nummern) });
  zeige();
}

function waehleHindernisse(nummern) {
  Object.assign(offen, nichts(), { auswahl: new Set(nummern) });
  zeige();
}

/** weiter: goes on putting parts */
function waehleDeko(nummern, weiter = null) {
  Object.assign(offen, nichts(), { dekowahl: new Set(nummern), setztDeko: weiter });
  zeige();
}

function waehleMoebel(nummern, weiter = null) {
  Object.assign(offen, nichts(), { moebelwahl: new Set(nummern), setztMoebel: weiter });
  zeige();
}

function waehleKreuzung(ort) {
  Object.assign(offen, nichts(), { kreuzung: ort });
  zeige();
}

/** Lets the server lift one way over the other, or change them. What it says counts only for the road it was asked about. */
async function baueBruecke(ort, tauschen) {
  if (tot || ansicht.zug || profil.zug) return;
  const { ordner } = offen.strecke;
  await formen.ruhig();
  const { zustand } = offen, kreuzung = offen.form && kreuzungBei(offen.form, ort);
  if (!kreuzung || offen.strecke?.ordner !== ordner) return;
  let a;
  try { a = await ruf("bruecke", { ordner, stand: offen.strecke.stand, zustand, nummer: kreuzung.nummer, tauschen }); } catch (e) { return melde(e); }
  if (offen.zustand !== zustand || ansicht.zug || profil.zug) return;
  waehleKreuzung(kreuzung.ort);
  if (a.zustand) return setze(a.zustand, true);
  offen.absagen = { zustand, ort: kreuzung.ort, text: a.fehler.join(" ") };
  zeige();
}

/** Begins or ends putting a new obstacle, which is done from above. */
function stelleSetzen(an) {
  if (!offen.zustand || tot || ansicht.zug) return;
  if (an && art() === "3d") schalteUm("beides");
  Object.assign(offen, { setzt: an, setztDeko: null, setztMoebel: null });
  dekoMenue(false);
  moebelMenue(false);
  zeige();
}

// ---- decor

function dekoMenue(auf) {
  $("deko-menue").hidden = !auf;
  $("deko-neu").setAttribute("aria-expanded", auf);
  if (auf) $("deko-menue").querySelector("button").focus();
}

/** The button: opens the list of parts, or ends putting them. */
function dekoKnopf() {
  if (!offen.zustand || tot || ansicht.zug) return;
  const auf = $("deko-menue").hidden && !offen.setztDeko;
  Object.assign(offen, { setzt: false, setztDeko: null, setztMoebel: null });
  moebelMenue(false);
  if (auf && art() === "3d") schalteUm("beides");
  dekoMenue(auf);
  zeige();
}

/** From here on every click puts such a part. The patterns it shows come into the folder first. */
async function beginneDeko(teil) {
  dekoMenue(false);
  $("ansicht").focus({ preventScroll: true });
  const { ordner } = offen.strecke;
  try {
    for (const stil of new Set(Object.values(teil.stile))) if (stil.startsWith(MUSTER) && !vorrat[stil]) vorrat[stil] = (await nimmMuster(stil.slice(MUSTER.length))).eintrag;
  } catch (e) { return melde(e); }
  if (offen.strecke?.ordner !== ordner || tot) return;
  Object.assign(offen, nichts(), { setztDeko: teil.art });
  zeige();
}
let vorrat = {};                    // {style: entry} of patterns that are in the folder of the track

/** The state with these own pictures as well. */
const mitBildern = (zustand, eintraege) => ({ ...zustand, bilder: { ...Object.fromEntries(Object.entries(eintraege).filter(([, e]) => e).map(([s, e]) => [s.slice(5), e])), ...zustand.bilder } });

const nochPlatz = (mehr) => {
  if (offen.zustand.deko.length + mehr <= start.grenzen.deko) return true;
  sage(() => t("Mehr als {n} Teile Deko hat eine Strecke nicht.", { n: start.grenzen.deko }), "fehler");
  return false;
};

function setzeDeko(ort) {
  if (!nochPlatz(1)) return;
  const teil = offen.teil(offen.setztDeko), { zustand, nummer } = deko.setze(offen.zustand, teil, ort, offen.form);
  setze(mitBildern(zustand, Object.fromEntries(Object.values(zustand.deko[nummer].stile).map((s) => [s, vorrat[s]]))), true);
  waehleDeko([nummer], teil.art);
}

// ---- furniture

function moebelMenue(auf) {
  $("moebel-menue").hidden = !auf;
  $("moebel-neu").setAttribute("aria-expanded", auf);
  if (auf) $("moebel-menue").querySelector("button")?.focus();
}

const moebelListe = () => $("moebel-menue").replaceChildren(...(offen.vorrat ?? []).map((x) => el("li", {}, el("button", { id: "moebel-" + x.id, textContent: x.name[sprache()] ?? x.name.de, onclick: () => beginneMoebel(x) }))));

/** The button: opens the stock, or ends putting furniture. Without a room of its own there is nowhere to put it. */
async function moebelKnopf() {
  if (!offen.zustand || offen.umbau() || tot || ansicht.zug) return;
  const auf = $("moebel-menue").hidden && !offen.setztMoebel;
  Object.assign(offen, { setzt: false, setztDeko: null, setztMoebel: null });
  dekoMenue(false);
  if (auf && !offen.zustand.einstellungen.raum) return sage(() => t("Möbel brauchen einen Raum. Wähle rechts unter „Umgebung“ „Eigener Raum“."), "fehler");
  if (auf && art() === "3d") schalteUm("beides");
  if (auf && !offen.vorrat) try { await holeSammlung(); } catch (e) { return melde(e); }
  moebelListe();
  moebelMenue(auf);
  zeige();
}

/** Pictures of the collection as own ones of the track: {bild: {id: style}, neu: {style: entry}}; nothing of the state is changed. */
async function nimmBilder(namen) {
  const { ordner } = offen.strecke, alle = await holeSammlung(), eintraege = { ...offen.zustand.bilder }, bild = {}, neu = {};
  for (const n of new Set(namen)) {
    const x = alle.find((b) => b.id === n);
    if (!x) throw new Error(t("Die Sammlung der Bilder ist nicht da."));
    const { stil, eintrag } = await ruf("bild", { ordner, ...await hole(x), bilder: eintraege });
    [bild[n], neu[stil], eintraege[stil.slice(5)]] = [stil, eintrag, eintrag];
  }
  return { bild, neu };
}

/** From here on every click puts such a piece. Its pictures come into the folder first. */
async function beginneMoebel(stueck) {
  moebelMenue(false);
  $("ansicht").focus({ preventScroll: true });
  const { ordner } = offen.strecke;
  let bilder;
  try { bilder = await nimmBilder(Object.values(stueck.stile)); } catch (e) { return melde(e); }
  if (offen.strecke?.ordner !== ordner || tot || !offen.zustand.einstellungen.raum) return;
  Object.assign(offen, nichts(), { setztMoebel: { ...stueck, bilder } });
  zeige();
}

const platzFuerMoebel = (mehr) => {
  if (moebel.alle(offen.zustand).length + mehr <= start.grenzen.raum.moebel) return true;
  sage(() => t("Mehr als {n} Möbelstücke hat ein Raum nicht.", { n: start.grenzen.raum.moebel }), "fehler");
  return false;
};

function setzeMoebel(ort) {
  const f = moebel.rahmen(offen.zustand, offen.form), stueck = offen.setztMoebel;
  if (!f || !platzFuerMoebel(1)) return;
  const { zustand, nummer } = moebel.setze(offen.zustand, stueck, ort, f, stueck.bilder.bild);
  setze(mitBildern(zustand, stueck.bilder.neu), true);
  waehleMoebel([nummer], stueck.unter ? null : stueck);
}

// ---- how something looks

const nimmMuster = (name) => ruf("muster", { ordner: offen.strecke.ordner, name, bilder: offen.zustand.bilder });
const texturen = async () => (await ruf("texturen", { ordner: offen.strecke.ordner })).texturen;
const holeSammlung = async () => {
  if (!sammlung) ({ sammlung, raeume: offen.raeume, moebel: offen.vorrat } = await ruf("sammlung"));
  return sammlung;
};
let musterbilder = null, sammlung = null, holtTexturen = false;

const AUF_EINMAL = 3;               // pictures in a request: large ones take a third of a second each
let holt = { ordner: null, stile: new Set(), da: 0, alle: 0 };         // pictures under way

/** Fetches what the pictures of the state look like, each once. */
async function holeBilder() {
  const { ordner } = offen.strecke, da = Object.keys(offen.zustand.bilder).map((n) => "bild:" + n);
  const fehlt = [...new Set([...deko.stile(offen.zustand), ...da])].filter((s) => !offen.bilder.has(s));
  if (holt.ordner !== ordner) holt = { ordner, stile: new Set(), da: 0, alle: 0 };
  const mein = holt;
  const nimm = (neu) => {
    if (offen.strecke?.ordner !== ordner) return;
    offen.bilder = new Map([...offen.bilder, ...neu]);
    offen.bildfarben = Object.fromEntries([...offen.bilder].filter(([, b]) => b).map(([s, b]) => [s, b.farbe]));
    panel.zeige(true);
    zeige();
  };
  const eigene = fehlt.filter((s) => s.startsWith("bild:") && offen.zustand.bilder[s.slice(5)] && !mein.stile.has(s)).map((s) => [s, offen.zustand.bilder[s.slice(5)]]);
  for (const [s] of eigene) mein.stile.add(s);
  mein.alle += eigene.length;
  try {
    while (eigene.length && holt === mein) {
      const teil = eigene.slice(0, AUF_EINMAL);
      const { bilder } = await ruf("bilder", { ordner, bilder: Object.fromEntries(teil.map(([s, e]) => [s.slice(5), e])) });
      eigene.splice(0, teil.length);
      mein.da += teil.length;
      for (const [s] of teil) mein.stile.delete(s);
      if (!mein.stile.size) mein.da = mein.alle = 0;
      nimm(Object.entries(bilder));
    }
    if (fehlt.some((s) => !s.startsWith("bild:")) && holtTexturen !== ordner) {
      holtTexturen = ordner;                        // once: without a disc there are none
      nimm((await texturen()).map((x) => [x.stil, x]));
    }
  } catch (e) {                                     // what is missing is grey; the messages say why
    for (const [s] of eigene) mein.stile.delete(s);
    mein.alle -= eigene.length;
    if (!mein.stile.size) mein.da = mein.alle = 0;
    if (e.status === 0) aus(); else zeige();
  }
}

// ---- the textures of a circuit of the game

let liest = false;                  // it is under way

/** Fetches the circuit to draw, once for every opening. */
async function holeKulisse({ ordner }) {
  liest = true;
  try {
    const kulisse = lies(await ruf("kulisse", { ordner }));
    if (offen.strecke?.ordner !== ordner) return;
    offen.kulisse = kulisse;
    ansicht.einpassen();
    raum.einpassen();
    panel.zeige(true);
  } catch (e) { if (offen.strecke?.ordner === ordner) melde(e); }
  if (offen.strecke?.ordner !== ordner) return;
  liest = false;
  zeige();
}

/** Fetches the pictures on the ground of the template; without the disc it stays plain. */
async function holeGrund({ ordner }) {
  try {
    const { texturen } = await ruf("kulisse", { ordner });
    if (offen.strecke?.ordner !== ordner) return;
    offen.grundbilder = new Map(texturen.map((x) => [x.stil, x]));
    zeige();
  } catch (e) { if (offen.strecke?.ordner === ordner) melde(e); }
}

function waehleTextur(stil) {
  Object.assign(offen, nichts(), { textur: offen.sieht("normal") && offen.kulisse?.texturen.has(stil) ? stil : null });
  zeige();
}

const mitTausch = (zustand, stil, neu) => {
  const { [stil]: weg, ...rest } = zustand.tausch;
  return { ...zustand, tausch: neu ? { ...rest, [stil]: neu } : rest };
};

/** Lets the user choose the picture that is shown instead of a texture. */
function ersetze(stil) {
  return aussehen(t("Textur ersetzen"), offen.zustand.tausch[stil] ?? null, (z, neu) => mitTausch(z, stil, neu), false, true);
}

function original(stil) {
  setze(mitTausch(offen.zustand, stil, null), true);
  panel.zeige(true);
}

/** Lets the user choose how something looks. wende(state, style) -> state; block: it is an obstacle, on which only some of
 *  the textures can lie; nurBilder: only patterns and own pictures. One step, however long one tries colours. */
async function aussehen(titel, stil, wende, block = false, nurBilder = false) {
  if (tot || $("dialog").open) return;
  await formen.ruhig();
  const { ordner } = offen.strecke, basis = offen.zustand, benutzt = [basis.einstellungen.boden, basis.einstellungen.wand, basis.stuetzen.flatMap((p) => [p.belag?.boden, p.belag?.wand].filter(Boolean)),
    ...basis.hindernisse.map((h) => [h.stil]), ...basis.deko.map((e) => Object.values(e.stile))].flat();
  const a = await waehleAussehen({ nurBilder, titel, stil, platz: offen.folge?.platz, voll: (offen.folge?.fehler ?? []).length > 0,
    farben: [...new Set(benutzt.filter(hindernisse.istFarbe))],
    eigene: Object.keys(basis.bilder).map((n) => "bild:" + n).filter((s) => !s.startsWith(MUSTER) && !(nurBilder && basis.bilder[s.slice(5)].bloecke)).map((s) => [s, offen.bilder.get(s)]),
    live: (s) => setze(wende(basis, s), false), nimmMuster, texturen: async () => (await texturen()).filter((x) => !block || x.kachel),
    muster: async () => (musterbilder ??= (await ruf("musterbilder")).muster).map((m) => ({ ...m, name: offen.muster.find((n) => n.id === m.id).name })),
    sammlung: holeSammlung,
    lade: ({ name, png, seite }) => ruf("bild", { ordner, name, png, seite, bilder: basis.bilder }) });
  if (tot || offen.strecke?.ordner !== ordner) return;
  if (a?.eintrag && !offen.bilder.get(a.stil)) offen.bilder = new Map([...offen.bilder].filter(([s]) => s !== a.stil));     // its file was gone
  if (a) setze(mitBildern(wende(basis, a.stil), { [a.stil]: a.eintrag }), true);
  else if (offen.zustand !== basis) setze(basis, false);
  panel.zeige(true);
}

/** Puts a room that comes with the editor, null: the first. All its pictures come first, so that it is one step or none. */
async function nimmRaum(id) {
  if (tot || nimmRaum.laeuft) return;
  nimmRaum.laeuft = true;
  const { ordner } = offen.strecke;
  try {
    await holeSammlung();
    const fertig = offen.raeume.find((r) => r.id === id) ?? offen.raeume[0];
    if (!fertig) throw new Error(t("Die Sammlung der Bilder ist nicht da."));
    arbeit = () => t("Die Bilder des Raums werden geholt.");
    zeige();
    const { reihen = {}, frei = [] } = fertig.moebel ?? {}, ids = new Set([...Object.values(reihen).flat(), ...frei.map((x) => x.id)]);
    const { bild, neu } = await nimmBilder([fertig.boden, ...fertig.wand.flat(), ...offen.vorrat.filter((x) => ids.has(x.id)).flatMap((x) => Object.values(x.stile))]);
    await formen.ruhig();
    if (tot || offen.strecke?.ordner !== ordner) return;
    const leer = setzeUmgebung(offen.zustand, "raum", { boden: bild[fertig.boden], wand: fertig.wand.map((r) => r.map((n) => bild[n])), ...fertig.masse, ...(fertig.licht ? { licht: true } : {}) });
    const f = moebel.rahmen(leer, offen.form), stuecke = f && ids.size ? moebel.einrichtung(fertig.moebel, offen.vorrat, f, bild, fertig.masse.tiefe) : [];
    waehle([]);
    setze(mitBildern(stuecke.length ? setzeRaum(leer, { moebel: stuecke }) : leer, Object.fromEntries(Object.entries(neu).map(([s, e]) => [s, offen.zustand.bilder[s.slice(5)] ?? e]))), true);
    holeBilder();
  } catch (e) { if (offen.strecke?.ordner === ordner) melde(e); } finally {
    [nimmRaum.laeuft, arbeit] = [false, null];
    panel.zeige(true);
    zeige();
  }
}

/** Only what there is in a state can be chosen in it. */
function kuerzeWahl(zustand) {
  const { stuetzen, hindernisse: alle, deko: teile } = zustand, stuecke = moebel.alle(zustand).length;
  offen.moebelwahl = new Set([...offen.moebelwahl].filter((n) => n < stuecke));
  if (!zustand.einstellungen.raum) offen.setztMoebel = null;
  offen.dekowahl = new Set([...offen.dekowahl].filter((n) => n < teile.length));
  offen.wahl = new Set([...offen.wahl].filter((n) => n < stuetzen.length));
  offen.auswahl = new Set([...offen.auswahl].filter((n) => n < alle.length));
}

function verdopple() {
  if (offen.moebelwahl.size) {
    if (!platzFuerMoebel(offen.moebelwahl.size)) return;
    const a = moebel.verdopple(offen.zustand, [...offen.moebelwahl], moebel.rahmen(offen.zustand, offen.form));
    setze(a.zustand, true);
    return waehleMoebel(a.nummern);
  }
  if (offen.dekowahl.size) {
    if (!nochPlatz(offen.dekowahl.size)) return;
    const a = deko.verdopple(offen.zustand, [...offen.dekowahl], offen.form);
    setze(a.zustand, true);
    return waehleDeko(a.nummern);
  }
  const { zustand, nummern } = hindernisse.verdopple(offen.zustand, [...offen.auswahl]);
  setze(zustand, true);
  waehleHindernisse(nummern);
}

/** Lets the user choose a picture and puts it into the folder of the track, small enough for the game. */
function eigenesBild() {
  const feld = el("input", { type: "file", accept: "image/*" }), { ordner } = offen.strecke;
  feld.onchange = () => tu(satz("Das Bild wird übernommen"), async () => {
    let quelle;
    try { quelle = await createImageBitmap(feld.files[0]); } catch { return sage(() => t("Dieses Bild lässt sich nicht lesen."), "fehler"); }
    const k = Math.min(1, BILD / Math.max(quelle.width, quelle.height));
    const flaeche = el("canvas", { width: Math.max(1, Math.round(quelle.width * k)), height: Math.max(1, Math.round(quelle.height * k)) });
    const stift = flaeche.getContext("2d");
    stift.imageSmoothingQuality = "high";
    stift.drawImage(quelle, 0, 0, flaeche.width, flaeche.height);
    const { bild } = await ruf("menuebild", { ordner, png: flaeche.toDataURL("image/png").split(",")[1] });
    setze({ ...offen.zustand, einstellungen: { ...offen.zustand.einstellungen, menubild: bild } }, true);
    panel.zeige(true);
  });
  feld.click();
}

async function schritt(wohin) {
  if (!verlauf || ansicht.zug || profil.zug) return;
  await formen.ruhig();
  const zustand = verlauf[wohin]();
  if (!zustand) return;
  kuerzeWahl(zustand);
  setze(zustand, false);
  panel.zeige(true);
  nachher();
}

// ---- shown

function zeige() {
  if (!start) return;
  ansicht.bitte();
  raum.bitte();
  profil.bitte();
  panel.zeige();
  const s = offen.strecke, da = !!s && !tot, geht = da && !arbeit && baubar();
  const geaendert = da && verlauf.geaendert();
  $("titel").replaceChildren(s ? (geaendert ? t("{name} (nicht gespeichert)", { name: s.name }) : s.name) : t("Strecken-Editor"),
    ...(s ? [el("small", { textContent: offen.umbau() ? t("umgebaut: {strecke}", { strecke: s.strecke })
      : offen.zustand.einstellungen.zusaetzlich ? t("zusätzlich zu den Originalen")
      : t("ersetzt {strecke}", { strecke: start.vorlagen.find((v) => v.id === s.vorlage)?.name }) })] : []));
  Object.assign(document.querySelector("main").dataset, { art: s?.art ?? "neu", modus: offen.modus });
  $("bauen").hidden = !offen.sieht("experte");
  document.title = s ? `${geaendert ? "* " : ""}${s.name} – ${t("Strecken-Editor")}` : t("Strecken-Editor");
  for (const id of ["neu", "oeffnen", "einrichten"]) $(id).disabled = tot || !!arbeit;
  $("sprache").disabled = $("modus").disabled = tot;
  $("speichern").disabled = !da || !!arbeit;
  $("zurueck").disabled = !da || !verlauf.kannZurueck;
  $("vor").disabled = !da || !verlauf.kannVor;
  for (const id of ["bauen", "installieren", "datei", "fahren"]) {
    $(id).disabled = !geht;
    $(id).title = da && offen.form && !baubar() ? t("Erst die Fehler unten beheben") : id === "datei" ? t("Die Strecke als eine Datei, etwa für dein Tablet") : "";
  }
  $("hindernis-neu").disabled = !da;
  $("hindernis-neu").setAttribute("aria-pressed", offen.setzt);
  $("hindernis-hinweis").hidden = !offen.setzt;
  $("deko-neu").disabled = !da;
  $("deko-neu").setAttribute("aria-pressed", !!offen.setztDeko);
  $("deko-hinweis").hidden = !offen.setztDeko;
  if (offen.setztDeko) $("deko-hinweis").textContent = t("{teil}: Klicke, wohin. Esc hört auf.", { teil: offen.teil(offen.setztDeko).name });
  $("moebel-neu").hidden = offen.umbau();
  $("moebel-neu").disabled = !da;
  $("moebel-neu").setAttribute("aria-pressed", !!offen.setztMoebel);
  $("moebel-hinweis").hidden = !offen.setztMoebel;
  if (offen.setztMoebel) $("moebel-hinweis").textContent = t("{teil}: Klicke, wohin. Esc hört auf.", { teil: offen.setztMoebel.name[sprache()] ?? offen.setztMoebel.name.de });
  zeigeMeldungen();
}

const baubar = () => !!offen.form?.gueltig && !offen.fehler().length;

/** What there is to say about the memory of the console, which the more there stands takes the more of. */
const SPEICHER = { "8mb": satz("So viel Neues braucht den 8-MB-Modus. Das Paket schaltet ihn von selbst ein."),
  voll: satz("So viel Neues passt auch mit 8 MB nicht in den Speicher. Nimm etwas weg.") };
const speicher = () => (SPEICHER[offen.folge?.speicher] ? [{ text: t(SPEICHER[offen.folge.speicher]) }] : []);

/** A message that says as well where the setting is that it speaks of, if that is hidden. */
const mitOrt = (m) => (!m.textur || offen.sieht("normal") ? { ...m, text: offen.mitModus(m.text) } : { ...m, textur: null, text: `${m.text} ${woSteht("normal")}` });

let alteListe = "";
function zeigeMeldungen() {
  const f = offen.form, fehler = offen.fehler(), bau = gebaut?.zeilen ?? [];
  let lage = "";
  if (f && fehler.length) lage = tn(fehler.length, "Ein Fehler: So lässt sich die Strecke noch nicht bauen.", "{n} Fehler: So lässt sich die Strecke noch nicht bauen.");
  else if (f && offen.umbau()) lage = !offen.kulisse && liest ? t("Die Strecke wird von der Disc gelesen.") : umwegFehlt() ? t("Die Fahrlinie wird berechnet.") : t("Bereit zum Bauen.");
  else if (f) {
    lage = t("Die Straße ist in Ordnung. Eine Runde ist {n} lang.", { n: f.laenge });
    if (umwegFehlt()) lage += " " + t("Die Fahrlinie wird berechnet.");
  }
  const bilder = !arbeit && holt.alle ? t("Bilder werden geladen, {n} von {alle}.", { n: holt.da, alle: holt.alle }) : "";
  if (arbeit || bilder) lage = arbeit?.() || bilder;
  const balken = $("balken"), stand = arbeit ? anteil : bilder ? holt.da / holt.alle : null;
  balken.hidden = !arbeit && !bilder;
  if (stand === null) balken.removeAttribute("value"); else balken.value = stand;
  $("lage").textContent = lage;
  $("lage").className = !arbeit && !bilder && fehler.length ? "schlecht" : "";
  const absage = offen.absage() ? [{ text: offen.absage(), art: "fehler", orte: [offen.absagen.ort] }] : [];
  const alle = [...absage, ...fehler.map((m) => ({ ...m, art: "fehler" })), ...(offen.umbau() ? umwegfehler() : []), ...(offen.folge?.hinweise ?? []), ...speicher(),
    ...[...notizen, ...bau].map((m) => (typeof m.text === "function" ? { ...m, text: m.text() } : m))].map(mitOrt);
  const neu = JSON.stringify(alle);
  if (neu === alteListe) return;
  alteListe = neu;
  $("liste").replaceChildren(...alle.map((m) => {
    if (m.kreuzung) {
      const { ort } = f.kreuzungen[m.kreuzung - 1];
      return el("li", { className: "fehler kreuzung" }, el("span", { textContent: m.text }),
        el("button", { className: "bruecke", textContent: t("Brücke bauen"), onclick: () => baueBruecke(ort, false) }),
        el("button", { className: "stelle", textContent: t("Zur Stelle"), onclick: () => { waehleKreuzung(ort); zeigeStelle(ort); } }));
    }
    return el("li", { className: m.art ?? "" }, m.orte?.length ? el("button", { textContent: m.text, onclick: () => {
      offen.stelle = m.hindernisse || m.deko || m.moebel ? null : m.orte[0];
      Object.assign(offen, nichts(), { wahl: new Set(m.stuetzen ?? []), auswahl: new Set(m.hindernisse ?? []), dekowahl: new Set(m.deko ?? []), moebelwahl: new Set(m.moebel ?? []) });
      if (offen.auswahl.size || offen.dekowahl.size || offen.moebelwahl.size) offen.wahl.clear();
      kuerzeWahl(offen.zustand);
      zeigeStelle(m.orte[0]);
    } }) : m.textur ? el("button", { textContent: m.text, onclick: () => waehleTextur(m.textur) }) : m.text);
  }));
}

function zeigeStelle(ort) {
  ansicht.zeigeOrt(ort);
  raum.zeigeOrt(ort);
  zeige();
}

const sage = (text, art) => { notizen = [{ text, art }]; zeige(); };

function melde(e) {
  if (e.status === 0) return aus();
  sage(e.message, "fehler");
}

/** The server is gone. */
function aus() {
  if (tot) return;
  tot = true;
  arbeit = null;
  const uhr = gesichertUm?.toLocaleTimeString(sprache());
  $("warnung").hidden = false;
  $("warnung").textContent = offen.strecke && verlauf.geaendert() && uhr
    ? t("Der Editor läuft nicht mehr, hier geht nichts weiter. Starte ihn neu und öffne die Strecke; deine Änderungen bis {uhr} bietet er dann wieder an.", { uhr })
    : t("Der Editor läuft nicht mehr, hier geht nichts weiter. Starte ihn neu und öffne die Strecke.");
  zeige();
}

// ---- open, save

function uebernimm(o) {
  Object.assign(offen, { strecke: o, zustand: o.zustand, form: alsForm(o.form), kulisse: null, raum: null, letzterRaum: null, grundbilder: new Map(), folge: null, fremd: o.fremd, stelle: null, umweg: null, absagen: null, ...nichts(),
    bilder: new Map(), bildfarben: o.farben,
    eigeneTeile: o.zustand.einstellungen.teile === "eigen" });
  verlauf = new Verlauf(o.zustand);
  [formVon, bestellt, vorrat, holtTexturen] = [schluessel(o.zustand), null, {}, false];
  dekoMenue(false);
  moebelMenue(false);
  $("deko-boden").parentElement.hidden = offen.umbau();      // it would lie under the ground that is there
  if (offen.umbau()) holeKulisse(o);
  else holeGrund(o), holeSammlung().then(() => panel.zeige(true), () => {});     // without them there are only the fields
  [merken, gebaut, gesichertUm] = [false, null, null];
  haltSicherer();
  notizen = vomOeffnen(o.notizen);
  ansicht.einpassen();
  raum.neueStrecke();
  zeige();
  folgen.stelle({ ordner: o.ordner, zustand: o.zustand });
  holeBilder();
  panel.zeigeMenue({ name: "", laenge: 0, hoechstens: null, meldungen: [], bild: null });
  menueBald(0);
}

/** What the server said about a track when it was opened: it can be asked again. */
const vomOeffnen = (texte) => texte.map((text) => ({ text, oeffnen: true }));

async function oeffne(ordner) {
  const o = await ruf("oeffnen", { ordner });
  uebernimm(o);
  if (!o.sicherung) return;
  const texte = [t("Beim letzten Mal wurde diese Strecke nicht gespeichert.")];
  if (o.sicherung.stand !== o.stand) texte.push(t("Die Datei wurde danach noch einmal geändert; diese Fassung hier wäre dann überholt."));
  const nimm = await frage(t("Nicht gespeicherte Änderungen"), texte.join(" "),
    [[t("Verwerfen"), false], [t("Änderungen übernehmen"), true]]);
  if (nimm) setze(o.sicherung.zustand, true);
  else if (nimm === false) await ruf("sicherung_weg", { ordner });
}

/** Whether what is open may go. */
async function darfWeg() {
  await formen.ruhig();
  if (!offen.strecke) return true;
  if (!verlauf.geaendert()) {
    if (sicherer) await sichere();                    // a change taken back a moment ago is not offered again
    return true;
  }
  const was = await frage(t("Änderungen speichern?"), t("„{name}“ hat Änderungen, die noch nicht gespeichert sind.", { name: offen.strecke.name }),
    [[t("Abbrechen"), null], [t("Verwerfen"), "weg"], [t("Speichern"), "speichern"]]);
  if (was === "weg") await ruf("sicherung_weg", { ordner: offen.strecke.ordner });
  return was === "weg" || (was === "speichern" && speichere());
}

async function neu() {
  if (!(await darfWeg())) return;
  const o = await neueStrecke(start.vorlagen, offen.sieht("experte"));
  if (o) uebernimm(o);
}

async function auswahl() {
  if (!(await darfWeg())) return;
  const [{ strecken }, { beispiele }] = await Promise.all([ruf("liste"), ruf("beispiele")]);
  const was = await waehleStrecke(strecken, start.vorlagen, !!offen.strecke, beispiele);
  if (was === "neu") {
    const o = await neueStrecke(start.vorlagen, offen.sieht("experte"));
    if (o) uebernimm(o);
  } else if (was?.beispiel) uebernimm(await ruf("beispiel", was));
  else if (was) await oeffne(was);
}

async function ordnerWaehlen(muss = false) {
  if (!muss && !(await darfWeg())) return;
  let gut;
  do { gut = await einrichten(start, !muss); } while (muss && !gut);
  if (!gut) return;
  Object.assign(start, await ruf("start"));
  Object.assign(offen, { strecke: null, zustand: null, form: null, kulisse: null, raum: null, folge: null, fremd: [], umweg: null, absagen: null, ...nichts() });
  dekoMenue(false);
  zeige();
  await auswahl();
}

/** Whether it is saved now. */
async function speichere(trotzdem = false) {
  await formen.ruhig();
  const { ordner, stand } = offen.strecke, zustand = offen.zustand;
  const a = await ruf("speichern", { ordner, zustand, stand, trotzdem });
  if (a.konflikt) {
    const was = await frage(t("Die Strecke wurde außerhalb des Editors geändert"), t("Vielleicht in Blender. „Meine behalten“ nimmt den Verlauf der Straße von hier und alles, was du hier geändert hast. Der Rest kommt aus der Datei. Hast du hier Hindernisse oder Deko geändert, bleiben die von hier, außer Hindernissen auf Brücken."),
      [[t("Abbrechen"), null], [t("Fassung von der Platte laden"), "platte"], [t("Meine behalten"), "meine"]]);
    if (was === "meine") return speichere(true);
    if (was === "platte") {
      await ruf("sicherung_weg", { ordner });
      await oeffne(ordner);
    }
    return false;
  }
  haltSicherer();
  offen.strecke.stand = a.stand;
  verlauf.gesichert(zustand);
  if (trotzdem) uebernimm(await ruf("oeffnen", { ordner }));         // with what came from the file
  if (verlauf.geaendert()) nachher();
  zeige();
  return true;
}

// ---- build, install, drive

const dauer = new Map();                            // {folder: ms that its last build took}
let hdGesagt = false;                               // once is enough

/** What the build itself said. Where the package lies the page says. */
const vomBau = (s) => s.zeilen.filter((m) => !(s.paket && m.text.endsWith(" -> " + s.paket)));

/** Saves, and builds where that is not done yet; whether there is a package. */
async function baue(immer) {
  if (!(await speichere()) || !baubar()) return false;
  const { ordner, stand } = offen.strecke;
  if (!immer && gebaut?.ok && gebaut.stand === stand) return true;
  gebaut = null;
  const { auftrag } = await ruf("bauen", { ordner });
  const seit = Date.now();
  for (;;) {
    const s = await ruf("auftrag", { auftrag });
    if (s.fertig) {
      if (s.ok) dauer.set(ordner, Date.now() - seit);
      anteil = null;
      const zeilen = vomBau(s);
      if (s.paket) zeilen.push({ text: () => t("Gebaut. Das Paket liegt in {ordner}", { ordner: s.paket }) });
      else zeilen.unshift({ text: () => t("Das Bauen hat nicht geklappt."), art: "fehler" });
      if (s.hd_aus && !hdGesagt) {
        hdGesagt = true;
        zeilen.push({ text: () => t("Deine Bilder gibt es auch in HD. Dafür im Startmenü unter Mods „HD Textures“ einschalten.") });
      }
      gebaut = { stand, ok: s.ok, paket: s.paket, auftrag, zeilen };
      return s.ok;
    }
    arbeit = () => t("Die Strecke wird gebaut, {n} s", { n: Math.round((Date.now() - seit) / 1000) });
    if (dauer.has(ordner)) anteil = Math.min(0.97, (Date.now() - seit) / dauer.get(ordner));      // as long as last time
    zeige();
    await new Promise((r) => setTimeout(r, 250));
  }
}

async function installiere() {
  if (!(await baue(false))) return;
  const { ordner } = offen.strecke;
  let a = await ruf("installieren", { ordner });
  if (a.vorhanden) {
    if (!(await frage(t("Installierte Fassung ersetzen?"), t("„{name}“ ist im Spiel schon installiert.", { name: offen.strecke.name }), [[t("Abbrechen"), false], [t("Ersetzen"), true]]))) return;
    a = await ruf("installieren", { ordner, ersetzen: true });
  }
  const dazu = offen.zustand.einstellungen.zusaetzlich;       // what was built; it may be changed while this is read
  sage(() => (a.ersetzt_strecke.length
    ? t("Installiert. Im Launcher unter Mods einschalten und dort ausschalten, weil sie dieselbe Strecke ersetzen: {andere}.", { andere: a.ersetzt_strecke.join(", ") })
    : dazu ? t("Installiert. Im Launcher unter Mods einschalten. Im Spiel steht sie auf der zweiten Seite der Streckenwahl (L1 oder R1).")
      : t("Installiert. Im Launcher unter Mods einschalten.")));
}

/** Builds a track that is not open, as it is saved; whether there is a package now. What went wrong is said with its name. */
async function baueAndere({ ordner, name }) {
  if ((await ruf("gebaut", { ordner })).gebaut) return true;
  const sag = (texte) => { for (const x of texte) sage(`${name}: ${x}`, "fehler"); return false; };
  try {
    const { auftrag } = await ruf("bauen", { ordner });
    for (;;) {
      const s = await ruf("auftrag", { auftrag });
      if (s.fertig) return s.ok || sag([t("Das Bauen hat nicht geklappt."), ...s.zeilen.filter((m) => m.art === "fehler").map((m) => m.text)]);
      await new Promise((r) => setTimeout(r, 250));
    }
  } catch (e) {
    if (!e.status) throw e;                                          // the server is gone
    return sag(e.meldungen);
  }
}

/** One track or several as one file that the game takes on another device. */
async function alsDatei() {
  if (!(await baue(false))) return;
  const hier = offen.strecke.ordner, { strecken } = await ruf("liste");
  const was = strecken.length > 1 ? await waehleFuerDatei(strecken, hier) : { ordner: [hier] };
  if (!was) return;
  const andere = strecken.filter((s) => s.ordner !== hier && was.ordner.includes(s.ordner));
  for (const [i, s] of andere.entries()) {
    arbeit = () => t("„{name}“ wird gebaut, {n} von {alle}", { name: s.name, n: i + 1, alle: andere.length });
    zeige();
    if (!(await baueAndere(s))) return;
  }
  const { datei } = await (was.ordner.length > 1 ? ruf("paket", was) : ruf("datei", { ordner: was.ordner[0] }));
  sage(() => t("Fertig: {datei}. Im Startmenü des anderen Geräts unter „Eigene Strecken“ hinzufügen. Nur für dich: Darin stecken Daten deiner Disc, gib die Datei nicht weiter.", { datei }));
}

async function fahre() {
  if (!(await baue(false))) return;
  arbeit = () => t("Das Spiel startet");
  zeige();
  const { direkt, strecke } = await ruf("fahren", { ordner: offen.strecke.ordner });
  if (direkt) sage(() => t("Das Spiel startet gleich auf deiner Strecke."));
  else sage([strecke, t("Mit einer neueren Fassung des Spiels geht es ohne Umweg.")].join(" "));
}

/** One thing at a time, with its errors in the list. */
async function tu(text, was) {
  if (arbeit || tot) return;
  arbeit = text ? () => t(text) : null;
  notizen = [];
  zeige();
  try { await was(); } catch (e) { melde(e); }
  arbeit = null;
  anteil = null;
  zeige();
}

// ---- the views

const art = () => $("ansichten").dataset.ansicht;

function schalte(neu) {
  $("ansichten").dataset.ansicht = neu;
  for (const a of ANSICHTEN) $("ansicht-" + a).setAttribute("aria-pressed", a === neu);
  zuletzt = null;
}

/** Another view, also for the next time. */
function schalteUm(neu) {
  if (neu === art() || ansicht.zug || raum.zug) return;
  schalte(neu);
  if (!tot) ruf("ansicht", { ansicht: neu }).catch(melde);
}

// ---- how many settings are to be seen

/** Another mode, also for the next time. The track and its history stay as they are. */
function schalteModus(neu) {
  if (ansicht.zug || raum.zug || profil.zug) return void ($("modus").value = offen.modus);
  offen.modus = neu;
  if (!offen.sieht("normal")) offen.textur = null;                 // its fields are gone
  if (!tot) ruf("modus", { modus: neu }).catch(melde);
  panel.zeige(true);
  zeige();
}

function passeEin() {
  for (const a of [ansicht, raum]) if (!zuletzt || a === zuletzt) a.einpassen();
}

// ---- the language

let sageFeste = () => {}, wechselt = false;

const dekoListe = () => $("deko-menue").replaceChildren(...start.teile.map((x) => el("li", {}, el("button", { id: "deko-" + x.art, textContent: x.name, onclick: () => beginneDeko(x) }))));

/** The page itself in another language; false where that cannot be had. */
async function sprichAb(neu) {
  try { await sprich(neu); } catch { return false; }
  document.documentElement.lang = neu;
  sageFeste();
  $("sprache").replaceWith(sprachwahl("sprache"));
  return true;
}

/** Another language, for the next time as well. What is open stays as it is, with its history; what the server has said
 *  about it is asked again. */
async function wechsle(neu) {
  wechselt = true;
  try {
    if (!await sprichAb(neu)) {
      $("sprache").value = sprache();
      return start && !tot && sage(() => t("Diese Sprache lässt sich gerade nicht laden."), "fehler");
    }
    if (!start || tot) return;
    await ruf("sprache", { sprache: neu });
    await fragNeu();
  } catch (e) { melde(e); } finally { wechselt = false; }
}

async function fragNeu() {
  Object.assign(start, await ruf("start"));
  offen.muster = start.muster;
  if (!panel) return;
  dekoListe();
  moebelListe();
  raum.sprich();
  $("massstab").textContent = t(MASSSTAB);
  const vomServer = notizen.some((m) => m.oeffnen), s = offen.strecke;
  notizen = notizen.filter((m) => typeof m.text === "function");
  Object.assign(offen, { umweg: null, absagen: null });
  bestellt = null;
  if (s) {
    formen.stelle({ ordner: s.ordner, zustand: offen.zustand });
    folgen.stelle({ ordner: s.ordner, zustand: offen.zustand });
    menueBald(0);
  }
  panel.sprich();
  zeige();
  if (s && vomServer) {
    const { notizen: texte } = await ruf("notizen", { ordner: s.ordner });
    if (offen.strecke === s) notizen = [...vomOeffnen(texte), ...notizen];
  }
  if (gebaut) {
    const bau = gebaut, neu = vomBau(await ruf("auftrag", { auftrag: bau.auftrag })), eigene = bau.zeilen.filter((m) => typeof m.text === "function");
    bau.zeilen = bau.paket ? [...neu, ...eigene] : [...eigene, ...neu];
  }
  zeige();
}

// ---- begin

const MASSSTAB = satz("1 Kästchen = 1000 Einheiten, eine Figur braucht dafür gut eine halbe Sekunde");

function verbinde() {
  const knoepfe = {
    neu: [satz("Neue Strecke"), neu], oeffnen: [satz("Strecke öffnen"), auswahl], einrichten: [satz("Ordner wählen"), () => ordnerWaehlen()],
    speichern: [satz("Speichern"), speichereMitText], bauen: [satz("Die Strecke wird gebaut"), () => baue(true)],
    installieren: [satz("Die Strecke wird gebaut"), installiere],
    datei: [satz("Die Strecke wird gebaut"), alsDatei], fahren: [satz("Die Strecke wird gebaut"), fahre],
  };
  for (const [id, [text, was]] of Object.entries(knoepfe)) $(id).onclick = () => tu(text, was);
  $("zurueck").onclick = () => schritt("zurueck");
  $("vor").onclick = () => schritt("vor");
  $("hindernis-neu").onclick = () => stelleSetzen(!offen.setzt);
  $("deko-neu").onclick = dekoKnopf;
  $("moebel-neu").onclick = moebelKnopf;
  dekoListe();
  $("einpassen").onclick = () => ansicht.einpassen();
  $("einpassen-3d").onclick = () => raum.einpassen();
  for (const a of ANSICHTEN) $("ansicht-" + a).onclick = () => schalteUm(a);
  $("modus").onchange = () => schalteModus($("modus").value);
  for (const [id, a] of [["matte", ansicht], ["raum", raum]]) {
    for (const was of ["pointerdown", "wheel"]) $(id).addEventListener(was, () => { zuletzt = a; }, { capture: true, passive: true });
  }
  addEventListener("keydown", (e) => {
    if ($("dialog").open || !offen.strecke) return;
    const taste = e.key.toLowerCase(), feld = e.target.matches?.("input[type=number], input[type=text], select");
    if (e.ctrlKey || e.metaKey) {
      if (taste === "s") {
        e.preventDefault();
        document.activeElement?.blur?.();               // takes a number that is being typed
        tu(t("Speichern"), speichereMitText);
      } else if ((taste === "z" || taste === "y") && !feld) {
        e.preventDefault();
        schritt(taste === "y" || e.shiftKey ? "vor" : "zurueck");
      } else if (taste === "d" && !feld) {
        e.preventDefault();                             // no bookmark
        if (offen.auswahl.size + offen.dekowahl.size + offen.moebelwahl.size && !ansicht.zug && !tot) verdopple();
      }
      return;
    }
    if (feld || e.altKey) return;
    if (taste === "f") passeEin();
    else if (taste === "3") schalteUm(ANSICHTEN[(ANSICHTEN.indexOf(art()) + 1) % 3]);
    else if (taste === "h") stelleSetzen(!offen.setzt);
    else if (taste === "d") dekoKnopf();
    else if (taste === "m") moebelKnopf();
    else if (taste === "escape") {
      if (!$("deko-menue").hidden) $("deko-neu").focus();
      if (!$("moebel-menue").hidden) $("moebel-neu").focus();
      offen.setzt || offen.setztDeko || offen.setztMoebel || !$("deko-menue").hidden || !$("moebel-menue").hidden ? stelleSetzen(false) : waehle([]);
    }
    else if ((taste === "delete" || taste === "backspace") && offen.wahl.size + offen.auswahl.size + offen.dekowahl.size + offen.moebelwahl.size && !ansicht.zug && !profil.zug) {
      e.preventDefault();
      panel.loesche();
    }
  });
  addEventListener("beforeunload", (e) => {
    if (!offen.strecke || tot) return;
    document.activeElement?.blur?.();                 // takes what is being typed
    if (!merken && !verlauf.geaendert()) return;
    sichere();
    e.preventDefault();
  });
}

async function speichereMitText() {
  if (await speichere()) sage(() => t("Gespeichert."));
}

async function beginne() {
  sageFeste = feste(document.documentElement);
  beiSprache(wechsle);
  lebe(aus);
  try {
    await sprichAb(passend(navigator.languages));
    try { start = await ruf("start"); } catch (e) { return aus(); }
    if (start.sprache && start.sprache !== sprache() && await sprichAb(start.sprache)) start = await ruf("start");
  } finally { document.body.classList.remove("stumm"); }
  Object.assign(offen, { muster: start.muster, modus: start.modus });
  $("modus").value = start.modus;
  ansicht = new Ansicht($("ansicht"), offen, start.grenzen);
  raum = new Raumansicht(document.querySelector("#raum canvas"), offen, start.grenzen);
  profil = new Profil($("profil"), offen);
  schalte(start.ansicht);
  panel = new Panel($("panel"), offen, start.grenzen);
  $("massstab").textContent = t(MASSSTAB);
  verbinde();
  zeige();
  // to look at, for the check of the page
  window.editor = {
    zustand: () => structuredClone(offen.zustand), form: () => structuredClone(offen.form), wahl: () => [...offen.wahl],
    aufBild: (ort) => { const r = $("ansicht").getBoundingClientRect(), [x, y] = ansicht.aufBild(ort); return [x + r.left, y + r.top]; },
    aufBild3d: (ort) => { const r = document.querySelector("#raum canvas").getBoundingClientRect(), [x, y] = raum.aufBild(ort); return [x + r.left, y + r.top]; },
    naeher: (ort, s) => { ansicht.zeigeOrt(ort, s); raum.zeigeOrt(ort); },
    raum: () => ({ gemalt: raum.gemalt, dreiecke: raum.dreiecke, fehlt: raum.fehlt, ansicht: art(), fahrt: { ...raum.fahrt }, kamera: { ...raum.kamera } }),
    imProfil: (n) => { const r = $("profil").getBoundingClientRect(), [x, y] = profil.punkt(n); return [x + r.left, y + r.top]; },
    stand: () => ({ gemalt: ansicht.flaeche.gemalt, arbeit: arbeit?.() ?? "", holt: holt.stile.size, ruhig: !formen.laeuft && !folgen.laeuft, wechselt }),
    hindernisse: () => ({ auswahl: [...offen.auswahl], setzt: offen.setzt, rechnet: umwegFehlt(), linie: offen.linie(), griffe: ansicht.griffe() && Object.fromEntries(Object.entries(ansicht.griffe()).map(([k, [x, y]]) => {
      const r = $("ansicht").getBoundingClientRect();
      return [k, [x + r.left, y + r.top]];
    })) }),
    umher: () => offen.raum && { eigen: offen.raum.eigen, grenzen: offen.raum.grenzen, stile: offen.raum.stuecke.map((x) => x.stil), ohne: offen.raum.stuecke.filter((x) => !offen.raumbild(x.stil)).length },
    kulisse: () => offen.kulisse && { textur: offen.textur, gemalt: ansicht.hinten?.gemalt ?? 0, texturen: [...offen.kulisse.texturen.values()].map(({ punkte, ...rest }) => rest), blicke: offen.kulisse.blicke.length },
    moebel: () => ({ wahl: [...offen.moebelwahl], setzt: offen.setztMoebel?.id ?? null, kaesten: moebel.kaesten(offen.zustand, moebel.rahmen(offen.zustand, offen.form)) }),
    maleRaum: () => raum.male(),
    deko: () => ({ wahl: [...offen.dekowahl], setzt: offen.setztDeko, platz: offen.folge?.platz ?? null, bilder: [...offen.bilder.keys()] }),
    kreuzung: () => (offen.form && kreuzungBei(offen.form, offen.kreuzung)?.nummer) ?? null,
    menue: () => (menues.laeuft || zeichner ? null : structuredClone(panel.menue)),
  };
  await tu("", async () => {
    if (!start.einstellungen || start.fehler.length) await ordnerWaehlen(true);
    else await auswahl();
  });
}

beginne();
