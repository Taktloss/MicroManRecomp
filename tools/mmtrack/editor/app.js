// The page: what is open, and what happens when one presses something.
import { ruf, lebe, Neueste } from "./api.js";
import { Verlauf } from "./modell.js";
import * as hindernisse from "./hindernisse.js";
import * as deko from "./deko.js";
import { waehleAussehen, MUSTER } from "./auswahl.js";
import { kreuzungBei } from "./kreuzungen.js";
import { lies, alsForm } from "./kulisse.js";
import { Ansicht } from "./ansicht.js";
import { Raumansicht } from "./ansicht3d.js";
import { Profil } from "./profil.js";
import { Panel } from "./panel.js";
import { el, frage, einrichten, neueStrecke, waehleStrecke } from "./dialoge.js";

const $ = (id) => document.getElementById(id);
const SICHERN = 2000, MENUE = 300;  // ms after the last change
const BILD = 512;                   // most pixels of an own picture across; the game shows 128

/** Nothing chosen, nothing about to be put. */
const nichts = () => ({
  wahl: new Set(), auswahl: new Set(), dekowahl: new Set(),   // points, obstacles, decor; never two kinds at once
  setzt: false,                     // the next click puts a new obstacle
  setztDeko: null,                  // every click puts a part of this kind
  kreuzung: null,                   // where the chosen crossing is
  textur: null,                     // the chosen texture of a circuit of the game
});

/** What is open; Ansicht, Profil and Panel read it and change it with setze and waehle. */
const offen = {
  strecke: null, zustand: null, form: null, folge: null, fremd: [], stelle: null, eigeneTeile: false, ...nichts(),
  bilder: new Map(),                // {style: {b, h, punkte, farbe} or null} of pictures and textures; a new one with every change
  bildfarben: {},                   // {style: "#rrggbb"} of them
  muster: [], teil: (art) => start.teile.find((t) => t.art === art),
  umbau: () => offen.strecke?.art === "umbau",      // a circuit of the game, of which the road stays
  kulisse: null,                    // Kulisse of it, once it is here
  bildVon: (stil) => offen.bilder.get(offen.zustand.tausch?.[stil]) ?? offen.kulisse.texturen.get(stil),
  waehleTextur, ersetze, original,
  umweg: null,                      // the line round the obstacles: {schluessel, linie, fehler}
  absagen: null,                    // why there is no bridge: {zustand, ort, text}
  absage: () => (offen.absagen?.zustand === offen.zustand ? offen.absagen.text : ""),
  setze, waehle, waehleHindernisse, waehleDeko, waehleKreuzung, setzeDeko, aussehen, baueBruecke: (tauschen) => baueBruecke(offen.kreuzung, tauschen), stelleSetzen, verdopple, eigenesBild,
  linie: () => umweg()?.linie ?? offen.folge?.linie ?? [],
  fehler: () => [...(offen.form?.fehler ?? []), ...(offen.folge?.fehler ?? []), ...(offen.umbau() ? [] : umwegfehler())],
  farben: () => ansicht.flaeche.farben,
  zieht: () => !!profil.zug?.gezogen || (!!ansicht.zug?.gezogen && ansicht.zug.art !== "schieben"),
};
const ANSICHTEN = ["beides", "2d", "3d"];
let zuletzt = null;                 // the view one used last: Taste F is for that one
let start, ansicht, raum, profil, panel, verlauf;
let merken = false;                 // a step is done, its settled form still has to come
let gebaut = null;                  // {stand, ok, paket, zeilen} of the last build
let anteil = null;                   // of the work that is done, null: nobody knows
let arbeit = "", tot = false, gesichertUm = null, sicherer = null, zeichner = null, notizen = [];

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
  bestelleUmweg();
  zeige();
}, melde);

// ---- the line round the obstacles, which takes a second or more

let formVon = null, bestellt = null;    // what the form is of, and what the line was last asked for

/** What the line depends on: with it an answer that comes late is known to be of another road. */
function schluessel(zustand) {
  let s = schluessel.alle.get(zustand);
  if (s === undefined) {
    const { menuname, menubild, boden, wand, hintergrund, zielzeit, ...rest } = zustand.einstellungen;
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
  return { linie: a.linie, fehler: a.fehler, schluessel: d.schluessel, ordner: d.ordner, nr: d.nr };
}, (a) => {
  if (a.ordner !== offen.strecke?.ordner) return;
  offen.umweg = a;
  bestellt = null;                      // of an older state, after undoing: that of now is asked for again
  bestelleUmweg();
  zeige();
});

/** The answer, if it is of what is open now. */
const umweg = () => (offen.umweg && offen.zustand && offen.umweg.schluessel === schluessel(offen.zustand) ? offen.umweg : null);

/** Where it finds no way. An own road is not built with that, a circuit of the game is. */
const umwegfehler = () => (offen.form?.gueltig ? umweg()?.fehler ?? [] : []);

const umwegFehlt = () => !tot && !!offen.folge?.umweg && !!offen.form?.gueltig && !umweg();

/** Asks for it once form and what follows from it are those of the state. */
function bestelleUmweg() {
  const s = schluessel(offen.zustand);
  if (!umwegFehlt() || formVon !== s || offen.folge.von !== s || bestellt === s) return;
  bestellt = s;
  umwege.stelle({ ordner: offen.strecke.ordner, zustand: offen.zustand, schluessel: s });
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
  Object.assign(offen, { setzt: an, setztDeko: null });
  dekoMenue(false);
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
  Object.assign(offen, { setzt: false, setztDeko: null });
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
  sage(`Mehr als ${start.grenzen.deko} Teile Deko hat eine Strecke nicht.`, "fehler");
  return false;
};

function setzeDeko(ort) {
  if (!nochPlatz(1)) return;
  const teil = offen.teil(offen.setztDeko), { zustand, nummer } = deko.setze(offen.zustand, teil, ort, offen.form);
  setze(mitBildern(zustand, Object.fromEntries(Object.values(zustand.deko[nummer].stile).map((s) => [s, vorrat[s]]))), true);
  waehleDeko([nummer], teil.art);
}

// ---- how something looks

const nimmMuster = (name) => ruf("muster", { ordner: offen.strecke.ordner, name, bilder: offen.zustand.bilder });
const texturen = async () => (await ruf("texturen", { ordner: offen.strecke.ordner })).texturen;
let musterbilder = null, holtTexturen = false;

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
      nimm((await texturen()).map((t) => [t.stil, t]));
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

function waehleTextur(stil) {
  Object.assign(offen, nichts(), { textur: offen.kulisse?.texturen.has(stil) ? stil : null });
  zeige();
}

const mitTausch = (zustand, stil, neu) => {
  const { [stil]: weg, ...rest } = zustand.tausch;
  return { ...zustand, tausch: neu ? { ...rest, [stil]: neu } : rest };
};

/** Lets the user choose the picture that is shown instead of a texture. */
function ersetze(stil) {
  return aussehen("Textur ersetzen", offen.zustand.tausch[stil] ?? null, (z, neu) => mitTausch(z, stil, neu), false, true);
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
  const { ordner } = offen.strecke, basis = offen.zustand, benutzt = [basis.einstellungen.boden, basis.einstellungen.wand, basis.stuetzen.flatMap((p) => Object.values(p.belag ?? {})),
    ...basis.hindernisse.map((h) => [h.stil]), ...basis.deko.map((e) => Object.values(e.stile))].flat();
  const a = await waehleAussehen({ nurBilder, titel, stil, platz: offen.folge?.platz, voll: (offen.folge?.fehler ?? []).length > 0,
    farben: [...new Set(benutzt.filter(hindernisse.istFarbe))],
    eigene: Object.keys(basis.bilder).map((n) => "bild:" + n).filter((s) => !s.startsWith(MUSTER) && !(nurBilder && basis.bilder[s.slice(5)].bloecke)).map((s) => [s, offen.bilder.get(s)]),
    live: (s) => setze(wende(basis, s), false), nimmMuster, texturen: async () => (await texturen()).filter((t) => !block || t.kachel),
    muster: async () => (musterbilder ??= (await ruf("musterbilder")).muster).map((m) => ({ ...m, name: offen.muster.find((n) => n.id === m.id).name })),
    lade: ({ name, png }) => ruf("bild", { ordner, name, png, bilder: basis.bilder }) });
  if (tot || offen.strecke?.ordner !== ordner) return;
  if (a?.eintrag && !offen.bilder.get(a.stil)) offen.bilder = new Map([...offen.bilder].filter(([s]) => s !== a.stil));     // its file was gone
  if (a) setze(mitBildern(wende(basis, a.stil), { [a.stil]: a.eintrag }), true);
  else if (offen.zustand !== basis) setze(basis, false);
  panel.zeige(true);
}

/** Only what there is in a state can be chosen in it. */
function kuerzeWahl({ stuetzen, hindernisse: alle, deko: teile }) {
  offen.dekowahl = new Set([...offen.dekowahl].filter((n) => n < teile.length));
  offen.wahl = new Set([...offen.wahl].filter((n) => n < stuetzen.length));
  offen.auswahl = new Set([...offen.auswahl].filter((n) => n < alle.length));
}

function verdopple() {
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
  feld.onchange = () => tu("Das Bild wird übernommen", async () => {
    let quelle;
    try { quelle = await createImageBitmap(feld.files[0]); } catch { return sage("Dieses Bild lässt sich nicht lesen.", "fehler"); }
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
  $("titel").replaceChildren(s ? s.name + (geaendert ? " (nicht gespeichert)" : "") : "Strecken-Editor",
    ...(s ? [el("small", { textContent: offen.umbau() ? `umgebaut: ${s.strecke}` : `ersetzt ${start.vorlagen.find((v) => v.id === s.vorlage)?.name}` })] : []));
  document.querySelector("main").dataset.art = s?.art ?? "neu";
  document.title = s ? `${geaendert ? "* " : ""}${s.name} – Strecken-Editor` : "Strecken-Editor";
  for (const id of ["neu", "oeffnen", "einrichten"]) $(id).disabled = tot || !!arbeit;
  $("speichern").disabled = !da || !!arbeit;
  $("zurueck").disabled = !da || !verlauf.kannZurueck;
  $("vor").disabled = !da || !verlauf.kannVor;
  for (const id of ["bauen", "installieren", "fahren"]) {
    $(id).disabled = !geht;
    $(id).title = da && offen.form && !baubar() ? "Erst die Fehler unten beheben" : "";
  }
  $("hindernis-neu").disabled = !da;
  $("hindernis-neu").setAttribute("aria-pressed", offen.setzt);
  $("hindernis-hinweis").hidden = !offen.setzt;
  $("deko-neu").disabled = !da;
  $("deko-neu").setAttribute("aria-pressed", !!offen.setztDeko);
  $("deko-hinweis").hidden = !offen.setztDeko;
  if (offen.setztDeko) $("deko-hinweis").textContent = `${offen.teil(offen.setztDeko).name}: Klicke, wohin. Esc hört auf.`;
  zeigeMeldungen();
}

const baubar = () => !!offen.form?.gueltig && !offen.fehler().length;

/** What there is to say about the memory of the console, which the more there stands takes the more of. */
const SPEICHER = { "8mb": "So viel Neues braucht den 8-MB-Modus. Das Paket schaltet ihn von selbst ein.",
  voll: "So viel Neues passt auch mit 8 MB nicht in den Speicher. Nimm etwas weg." };
const speicher = () => (SPEICHER[offen.folge?.speicher] ? [{ text: SPEICHER[offen.folge.speicher] }] : []);

let alteListe = "";
function zeigeMeldungen() {
  const f = offen.form, fehler = offen.fehler(), bau = gebaut?.zeilen ?? [];
  let lage = "";
  if (f && fehler.length) lage = `${fehler.length === 1 ? "Ein Fehler" : fehler.length + " Fehler"}: So lässt sich die Strecke noch nicht bauen.`;
  else if (f && offen.umbau()) lage = !offen.kulisse && liest ? "Die Strecke wird von der Disc gelesen." : umwegFehlt() ? "Die Fahrlinie wird berechnet." : "Bereit zum Bauen.";
  else if (f) lage = `Die Straße ist in Ordnung. Eine Runde ist ${f.laenge} lang.${umwegFehlt() ? " Die Fahrlinie wird berechnet." : ""}`;
  const bilder = !arbeit && holt.alle ? `Bilder werden geladen, ${holt.da} von ${holt.alle}.` : "";
  if (arbeit || bilder) lage = arbeit || bilder;
  const balken = $("balken"), stand = arbeit ? anteil : bilder ? holt.da / holt.alle : null;
  balken.hidden = !arbeit && !bilder;
  if (stand === null) balken.removeAttribute("value"); else balken.value = stand;
  $("lage").textContent = lage;
  $("lage").className = !arbeit && !bilder && fehler.length ? "schlecht" : "";
  const absage = offen.absage() ? [{ text: offen.absage(), art: "fehler", orte: [offen.absagen.ort] }] : [];
  const alle = [...absage, ...fehler.map((m) => ({ ...m, art: "fehler" })), ...(offen.umbau() ? umwegfehler() : []), ...(offen.folge?.hinweise ?? []), ...speicher(), ...notizen, ...bau];
  const neu = JSON.stringify(alle);
  if (neu === alteListe) return;
  alteListe = neu;
  $("liste").replaceChildren(...alle.map((m) => {
    if (m.kreuzung) {
      const { ort } = f.kreuzungen[m.kreuzung - 1];
      return el("li", { className: "fehler kreuzung" }, el("span", { textContent: m.text }),
        el("button", { className: "bruecke", textContent: "Brücke bauen", onclick: () => baueBruecke(ort, false) }),
        el("button", { className: "stelle", textContent: "Zur Stelle", onclick: () => { waehleKreuzung(ort); zeigeStelle(ort); } }));
    }
    return el("li", { className: m.art ?? "" }, m.orte?.length ? el("button", { textContent: m.text, onclick: () => {
      offen.stelle = m.hindernisse || m.deko ? null : m.orte[0];
      Object.assign(offen, nichts(), { wahl: new Set(m.stuetzen ?? []), auswahl: new Set(m.hindernisse ?? []), dekowahl: new Set(m.deko ?? []) });
      if (offen.auswahl.size || offen.dekowahl.size) offen.wahl.clear();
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
  arbeit = "";
  const uhr = gesichertUm?.toLocaleTimeString("de-DE");
  $("warnung").hidden = false;
  $("warnung").textContent = "Der Editor läuft nicht mehr, hier geht nichts weiter. Starte ihn neu und öffne die Strecke"
    + (offen.strecke && verlauf.geaendert() && uhr ? `; deine Änderungen bis ${uhr} bietet er dann wieder an.` : ".");
  zeige();
}

// ---- open, save

function uebernimm(o) {
  Object.assign(offen, { strecke: o, zustand: o.zustand, form: alsForm(o.form), kulisse: null, folge: null, fremd: o.fremd, stelle: null, umweg: null, absagen: null, ...nichts(),
    bilder: new Map(), bildfarben: o.farben,
    eigeneTeile: o.zustand.einstellungen.teile === "eigen" });
  verlauf = new Verlauf(o.zustand);
  [formVon, bestellt, vorrat, holtTexturen] = [schluessel(o.zustand), null, {}, false];
  dekoMenue(false);
  $("deko-boden").parentElement.hidden = offen.umbau();      // it would lie under the ground that is there
  if (offen.umbau()) holeKulisse(o);
  [merken, gebaut, gesichertUm] = [false, null, null];
  haltSicherer();
  notizen = o.notizen.map((text) => ({ text }));
  ansicht.einpassen();
  raum.neueStrecke();
  zeige();
  folgen.stelle({ ordner: o.ordner, zustand: o.zustand });
  holeBilder();
  panel.zeigeMenue({ name: "", laenge: 0, hoechstens: null, meldungen: [], bild: null });
  menueBald(0);
}

async function oeffne(ordner) {
  const o = await ruf("oeffnen", { ordner });
  uebernimm(o);
  if (!o.sicherung) return;
  const spaeter = o.sicherung.stand !== o.stand ? " Die Datei wurde danach noch einmal geändert; diese Fassung hier wäre dann überholt." : "";
  const nimm = await frage("Nicht gespeicherte Änderungen", "Beim letzten Mal wurde diese Strecke nicht gespeichert." + spaeter,
    [["Verwerfen", false], ["Änderungen übernehmen", true]]);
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
  const was = await frage("Änderungen speichern?", `„${offen.strecke.name}“ hat Änderungen, die noch nicht gespeichert sind.`,
    [["Abbrechen", null], ["Verwerfen", "weg"], ["Speichern", "speichern"]]);
  if (was === "weg") await ruf("sicherung_weg", { ordner: offen.strecke.ordner });
  return was === "weg" || (was === "speichern" && speichere());
}

async function neu() {
  if (!(await darfWeg())) return;
  const o = await neueStrecke(start.vorlagen);
  if (o) uebernimm(o);
}

async function auswahl() {
  if (!(await darfWeg())) return;
  const { strecken } = await ruf("liste");
  const was = await waehleStrecke(strecken, start.vorlagen, !!offen.strecke);
  if (was === "neu") {
    const o = await neueStrecke(start.vorlagen);
    if (o) uebernimm(o);
  } else if (was) await oeffne(was);
}

async function ordnerWaehlen(muss = false) {
  if (!muss && !(await darfWeg())) return;
  let gut;
  do { gut = await einrichten(start, !muss); } while (muss && !gut);
  if (!gut) return;
  start = await ruf("start");
  Object.assign(offen, { strecke: null, zustand: null, form: null, kulisse: null, folge: null, fremd: [], umweg: null, absagen: null, ...nichts() });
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
    const was = await frage("Die Strecke wurde außerhalb des Editors geändert", "Vielleicht in Blender. „Meine behalten“ nimmt den Verlauf der Straße von hier und alles, was du hier geändert hast. Der Rest kommt aus der Datei. Hast du hier Hindernisse oder Deko geändert, bleiben die von hier, außer Hindernissen auf Brücken.",
      [["Abbrechen", null], ["Fassung von der Platte laden", "platte"], ["Meine behalten", "meine"]]);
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
      const zeilen = s.zeilen.filter((m) => !(s.paket && m.text.endsWith(" -> " + s.paket)))
        .map((m) => (m.text.startsWith("Fehler: ") ? { ...m, text: m.text.slice(8), art: "fehler" } : m));
      if (s.paket) zeilen.push({ text: "Gebaut. Das Paket liegt in " + s.paket });
      else zeilen.unshift({ text: "Das Bauen hat nicht geklappt.", art: "fehler" });
      if (s.hd_aus && !hdGesagt) {
        hdGesagt = true;
        zeilen.push({ text: "Deine Bilder gibt es auch in HD. Dafür im Startmenü unter Mods „HD Textures“ einschalten." });
      }
      gebaut = { stand, ok: s.ok, paket: s.paket, zeilen };
      return s.ok;
    }
    arbeit = `Die Strecke wird gebaut, ${Math.round((Date.now() - seit) / 1000)} s`;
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
    if (!(await frage("Installierte Fassung ersetzen?", `„${offen.strecke.name}“ ist im Spiel schon installiert.`, [["Abbrechen", false], ["Ersetzen", true]]))) return;
    a = await ruf("installieren", { ordner, ersetzen: true });
  }
  sage("Installiert. Im Launcher unter Mods einschalten" + (a.ersetzt_strecke.length
    ? ` und dort ausschalten, weil sie dieselbe Strecke ersetzen: ${a.ersetzt_strecke.join(", ")}.` : "."));
}

async function fahre() {
  if (!(await baue(false))) return;
  arbeit = "Das Spiel startet";
  zeige();
  const { direkt, strecke } = await ruf("fahren", { ordner: offen.strecke.ordner });
  sage(direkt ? "Das Spiel startet gleich auf deiner Strecke."
    : `${strecke} Mit einer neueren Fassung des Spiels geht es ohne Umweg.`);
}

/** One thing at a time, with its errors in the list. */
async function tu(text, was) {
  if (arbeit || tot) return;
  arbeit = text;
  notizen = [];
  zeige();
  try { await was(); } catch (e) { melde(e); }
  arbeit = "";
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

function passeEin() {
  for (const a of [ansicht, raum]) if (!zuletzt || a === zuletzt) a.einpassen();
}

// ---- begin

function verbinde() {
  const knoepfe = {
    neu: ["Neue Strecke", neu], oeffnen: ["Strecke öffnen", auswahl], einrichten: ["Ordner wählen", () => ordnerWaehlen()],
    speichern: ["Speichern", speichereMitText], bauen: ["Die Strecke wird gebaut", () => baue(true)],
    installieren: ["Die Strecke wird gebaut", installiere], fahren: ["Die Strecke wird gebaut", fahre],
  };
  for (const [id, [text, was]] of Object.entries(knoepfe)) $(id).onclick = () => tu(text, was);
  $("zurueck").onclick = () => schritt("zurueck");
  $("vor").onclick = () => schritt("vor");
  $("hindernis-neu").onclick = () => stelleSetzen(!offen.setzt);
  $("deko-neu").onclick = dekoKnopf;
  $("deko-menue").replaceChildren(...start.teile.map((t) => el("li", {}, el("button", { id: "deko-" + t.art, textContent: t.name, onclick: () => beginneDeko(t) }))));
  $("einpassen").onclick = () => ansicht.einpassen();
  $("einpassen-3d").onclick = () => raum.einpassen();
  for (const a of ANSICHTEN) $("ansicht-" + a).onclick = () => schalteUm(a);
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
        tu("Speichern", speichereMitText);
      } else if ((taste === "z" || taste === "y") && !feld) {
        e.preventDefault();
        schritt(taste === "y" || e.shiftKey ? "vor" : "zurueck");
      } else if (taste === "d" && !feld) {
        e.preventDefault();                             // no bookmark
        if (offen.auswahl.size + offen.dekowahl.size && !ansicht.zug && !tot) verdopple();
      }
      return;
    }
    if (feld || e.altKey) return;
    if (taste === "f") passeEin();
    else if (taste === "3") schalteUm(ANSICHTEN[(ANSICHTEN.indexOf(art()) + 1) % 3]);
    else if (taste === "h") stelleSetzen(!offen.setzt);
    else if (taste === "d") dekoKnopf();
    else if (taste === "escape") {
      if (!$("deko-menue").hidden) $("deko-neu").focus();
      offen.setzt || offen.setztDeko || !$("deko-menue").hidden ? stelleSetzen(false) : waehle([]);
    }
    else if ((taste === "delete" || taste === "backspace") && offen.wahl.size + offen.auswahl.size + offen.dekowahl.size && !ansicht.zug && !profil.zug) {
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
  if (await speichere()) sage("Gespeichert.");
}

async function beginne() {
  lebe(aus);
  try { start = await ruf("start"); } catch (e) { return aus(); }
  offen.muster = start.muster;
  ansicht = new Ansicht($("ansicht"), offen, start.grenzen);
  raum = new Raumansicht(document.querySelector("#raum canvas"), offen, start.grenzen);
  profil = new Profil($("profil"), offen);
  schalte(start.ansicht);
  panel = new Panel($("panel"), offen, start.grenzen);
  $("massstab").textContent = "1 Kästchen = 1000 Einheiten, eine Figur braucht dafür gut eine halbe Sekunde";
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
    stand: () => ({ gemalt: ansicht.flaeche.gemalt, arbeit, holt: holt.stile.size, ruhig: !formen.laeuft && !folgen.laeuft }),
    hindernisse: () => ({ auswahl: [...offen.auswahl], setzt: offen.setzt, rechnet: umwegFehlt(), linie: offen.linie(), griffe: ansicht.griffe() && Object.fromEntries(Object.entries(ansicht.griffe()).map(([k, [x, y]]) => {
      const r = $("ansicht").getBoundingClientRect();
      return [k, [x + r.left, y + r.top]];
    })) }),
    kulisse: () => offen.kulisse && { textur: offen.textur, gemalt: ansicht.hinten?.gemalt ?? 0, texturen: [...offen.kulisse.texturen.values()].map(({ punkte, ...t }) => t), blicke: offen.kulisse.blicke.length },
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
