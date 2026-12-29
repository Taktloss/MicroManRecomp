// The furniture in the room of a new track, edited. As in modell.js a state is never changed, every function gives a new
// one. A piece is kept as the file has it, in units of the game with y downwards; places here are those of the page.
// Where a piece stands is worked out as room.places does it.
import { setzeRaum } from "./modell.js";
import { lage } from "./hindernisse.js";

export const NEBEN = 1100, TIEFER = 40;     // a table under the whole track: beside the middle of the road, and below its lowest point
const UNTER = 60, TIEF = 2200;              // how deep the floor lies without "tiefe", and at least with such a table
const RAND = 2600, WAND = 2048;             // from the road to the walls without "rand", and the width of a picture on them
const VERSATZ = 200;                        // of a copy beside what it is a copy of

/** Of a file made by hand it may be anything; what is wrong with it the server says. */
export function alle(zustand) {
  const da = zustand?.einstellungen.raum?.moebel;
  return Array.isArray(da) && da.every((p) => p && typeof p === "object") ? da : [];
}
const mit = (zustand, moebel) => (zustand.einstellungen.raum ? setzeRaum(zustand, { moebel }) : zustand);
const halte = (v, von, bis) => Math.max(von, Math.min(bis, v));

function aendere(zustand, nummern, wie) {
  const wahl = new Set(nummern);
  return mit(zustand, alle(zustand).map((p, i) => (wahl.has(i) ? wie(p) : p)));
}

/** The room of a state round the road of its form, as room.bounds has it: {x0, y0, x1, y1, strasse: [x0, y0, x1, y1] of the middle of
 *  the road} in units of the game, boden: how high the floor is. null: there is none. */
export function rahmen(zustand, form) {
  const { raum } = zustand?.einstellungen ?? {};
  if (!raum || !form?.mitte.length) return null;
  const { rand = RAND, tiefe = UNTER } = raum, mal = (v) => Math.round(v * 1000) || 0, xs = form.mitte.map((p) => mal(p[0])), ys = form.mitte.map((p) => mal(-p[1]));
  const strasse = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)], [x0, y0] = [strasse[0] - rand, strasse[1] - rand];
  const bis = (von, hoch) => von + Math.ceil((hoch + rand - von) / WAND) * WAND;
  return { x0, y0, x1: bis(x0, strasse[2]), y1: bis(y0, strasse[3]), strasse, boden: Math.min(...form.mitte.map((p) => p[2])) - tiefe / 1000 };
}

/** [x0, y0, x1, y1, below, above] in units of the game, heights over the floor. */
export function platz(p, f, tiefe = UNTER) {
  if (p.unter) {
    const [a, b, c, d] = f.strasse;
    return [Math.max(f.x0, a - NEBEN), Math.max(f.y0, b - NEBEN), Math.min(f.x1, c + NEBEN), Math.min(f.y1, d + NEBEN), 0, Math.max(1, tiefe - TIEFER)];
  }
  const [breit, tief, hoch] = p.masse, quer = p.drehung % 2;
  const w = Math.min(f.x1 - f.x0, quer ? tief : breit), d = Math.min(f.y1 - f.y0, quer ? breit : tief);
  let x = p.ort[0] - Math.floor(w / 2), y = p.ort[1] - Math.floor(d / 2);
  if (p.wand) [x, y] = [[x, f.y0], [f.x1 - w, y], [x, f.y1 - d], [f.x0, y]][p.drehung];
  [x, y] = [halte(x, f.x0, f.x1 - w), halte(y, f.y0, f.y1 - d)];
  return [x, y, x + w, y + d, p.hoehe, p.hoehe + hoch];
}

const plaetze = (zustand, f) => alle(zustand).map((p) => platz(p, f, zustand.einstellungen.raum.tiefe));

/** The middle of a piece where it stands, as "ort" has it, and a place kept between the walls. */
const mitte = (p, f) => { const [x0, y0, x1, y1] = platz(p, f); return [x0 + Math.floor((x1 - x0) / 2), y0 + Math.floor((y1 - y0) / 2)]; };
const drinnen = ([x, y], f) => [halte(x, f.x0, f.x1), halte(y, f.y0, f.y1)];

/** Every piece as a body like those of the form: {ring, unten, oben}. None of a file made by hand that is wrong. */
export function kaesten(zustand, f) {
  if (!f) return [];
  try {
    return plaetze(zustand, f).map(([x0, y0, x1, y1, unten, oben]) => ({ ring: [[x0, y1], [x1, y1], [x1, y0], [x0, y0]].map(([x, y]) => [x / 1000, -y / 1000]),
      unten: f.boden + unten / 1000, oben: f.boden + oben / 1000 }));
  } catch { return []; }
}

/** The number of the highest piece at a place, null if there is none. */
export function trifft(zustand, f, x, y, umkreis = 0) {
  let best = null, hoch = -Infinity;
  kaesten(zustand, f).forEach(({ ring, oben }, i) => {
    const l = lage(ring, x, y);
    if ((l.innen || l.weit <= umkreis) && oben > hoch) [best, hoch] = [i, oben];
  });
  return best;
}

/** The wall that is nearest: how one with its back to it is turned. */
function naechsteWand([x, y], f) {
  const weit = [y - f.y0, f.x1 - x, f.y1 - y, x - f.x0];
  return weit.indexOf(Math.min(...weit));
}

const insSpiel = ([x, y]) => [Math.round(x * 1000), Math.round(-y * 1000)];

/** A new piece of the stock at a place: on top of what stands there already, with its back to the nearest wall if it is one for walls.
 *  There is one table under the whole track at most. bild: {picture of the collection: style} */
export function setze(zustand, stueck, ort, f, bild) {
  const schon = stueck.unter ? alle(zustand).findIndex((p) => p.unter) : -1;
  if (schon >= 0) return { zustand, nummer: schon };                  // a second table under the track would be the same one again
  const spiel = drinnen(insSpiel(ort), f), da = alle(zustand), unter = trifft(zustand, f, ...ort), wand = !!stueck.wand, wie = da.findLast((p) => p.art === stueck.id);
  const neu = { art: stueck.id, form: stueck.form, ort: spiel, hoehe: wand || stueck.unter || unter === null ? 0 : platz(da[unter], f, zustand.einstellungen.raum.tiefe)[5],
    masse: [...(wie?.masse ?? stueck.masse)], drehung: wand ? naechsteWand(spiel, f) : wie?.drehung ?? 0,
    stile: wie ? { ...wie.stile } : Object.fromEntries(Object.entries(stueck.stile).map(([k, n]) => [k, bild[n]])),
    ...(wand ? { wand } : {}), ...(stueck.unter ? { unter: true } : {}) };
  const { tiefe = UNTER } = zustand.einstellungen.raum;
  return { zustand: setzeRaum(zustand, { moebel: [...da, neu], ...(neu.unter && tiefe < TIEF ? { tiefe: TIEF } : {}) }), nummer: da.length };
}

/** One against a wall goes along it, and over to another one that is nearer. One under the whole track stays. */
export function schiebe(zustand, nummern, dx, dy, f) {
  return aendere(zustand, nummern, (p) => {
    if (p.unter) return p;
    const [x, y] = f ? mitte(p, f) : p.ort, weg = [Math.round(x + dx * 1000), Math.round(y - dy * 1000)], ort = f ? drinnen(weg, f) : weg;
    return p.wand && f ? { ...p, ort, drehung: naechsteWand(ort, f) } : { ...p, ort };
  });
}

/** felder: what is new in them; of masse and stile only what is given. */
export const stelle = (zustand, nummern, felder) => aendere(zustand, nummern, (p) => ({ ...p, ...felder,
  masse: p.masse.map((v, i) => felder.masse?.[i] ?? v), stile: { ...p.stile, ...Object.fromEntries(Object.entries(felder.stile ?? {}).filter(([k]) => k in p.stile)) } }));

/** A quarter further; one against a wall goes to the next wall. */
export const drehe = (zustand, nummern) => aendere(zustand, nummern, (p) => ({ ...p, drehung: (p.drehung + 1) % 4 }));

export function anWand(zustand, nummern, an, f) {
  return aendere(zustand, nummern, ({ wand, ...p }) => {
    const ort = f ? mitte({ ...p, wand }, f) : p.ort;
    return an ? { ...p, ort, wand: true, drehung: f && !wand ? naechsteWand(ort, f) : p.drehung } : { ...p, ort };
  });
}

/** How deep the floor lies. What stands on the table under the track goes up and down with it. */
export function stelleTiefe(zustand, tiefe) {
  const da = alle(zustand), oben = (v) => Math.max(1, v - TIEFER), alt = oben(zustand.einstellungen.raum.tiefe ?? UNTER);
  const moebel = da.some((p) => p.unter) ? da.map((p) => (!p.unter && p.hoehe >= alt ? { ...p, hoehe: p.hoehe - alt + oben(tiefe) } : p)) : da;
  return setzeRaum(zustand, { tiefe, ...(da.length ? { moebel } : {}) });
}

/** Copies beside what they are copies of, along their front: at the first place on that side, else on the other one, that is
 *  free and between the walls. */
export function verdopple(zustand, nummern, f) {
  const da = alle(zustand), was = nummern.map((n) => da[n]).filter((p) => p && !p.unter), voll = f ? da.filter((p) => !p.unter).map((p) => platz(p, f)) : [];
  const neu = was.map((p) => {
    const weit = p.masse[0] + (p.wand ? 0 : VERSATZ), quer = p.drehung % 2;
    const [x, y] = f ? mitte(p, f) : p.ort, neben = (k) => ({ ...p, ort: [x + (quer ? 0 : k * weit), y + (quer ? k * weit : 0)] });
    if (!f) return neben(1);
    const [von, bis, a, b] = quer ? [f.y0, f.y1, 1, 3] : [f.x0, f.x1, 0, 2], viele = Math.ceil((bis - von) / weit);
    const passt = (k) => {
      const q = neben(k), l = platz(q, f), hier = q.ort[a] - Math.floor((l[b] - l[a]) / 2);
      return hier >= von && hier + l[b] - l[a] <= bis && !voll.some((v) => l[0] < v[2] && v[0] < l[2] && l[1] < v[3] && v[1] < l[3] && l[4] < v[5] && v[4] < l[5]);
    };
    const reihe = Array.from({ length: viele }, (_, i) => i + 1), k = [...reihe, ...reihe.map((i) => -i)].find(passt);
    const kopie = k ? neben(k) : { ...neben(1), ort: drinnen(neben(1).ort, f) };
    voll.push(platz(kopie, f));
    return kopie;
  });
  return neu.length ? { zustand: mit(zustand, [...da, ...neu]), nummern: neu.map((_, i) => da.length + i) } : { zustand, nummern };
}

export function loesche(zustand, nummern) {
  const weg = new Set(nummern);
  return weg.size ? mit(zustand, alle(zustand).filter((_, i) => !weg.has(i))) : zustand;
}

/** The furniture of a ready-made room. fertig: {reihen: {"0": [id, ...] along that wall, ...}, frei: [{id, ort: [share of the way
 *  along x, along y between the walls], auf: true for on top of the table}]}; vorrat: the stock, bild as for setze. */
export function einrichtung(fertig, vorrat, f, bild, tiefe = UNTER) {
  const stueck = (id) => vorrat.find((s) => s.id === id), aus = [];
  const nimm = (id, ort, mehr = {}) => {
    const s = stueck(id);
    aus.push({ art: s.id, form: s.form, ort: ort.map(Math.round), hoehe: 0, masse: [...s.masse], drehung: 0,
      stile: Object.fromEntries(Object.entries(s.stile).map(([k, n]) => [k, bild[n]])), ...(s.unter ? { unter: true } : {}), ...mehr });
  };
  for (const [wand, ids] of Object.entries(fertig.reihen ?? {})) {
    const drehung = Number(wand), quer = drehung % 2, [von, bis] = quer ? [f.y0, f.y1] : [f.x0, f.x1], weite = ids.map((id) => stueck(id).masse[0]);
    let hier = (von + bis - weite.reduce((a, b) => a + b, 0)) / 2;
    ids.forEach((id, i) => {
      const m = hier + weite[i] / 2;
      hier += weite[i];
      if (hier - weite[i] >= von && hier <= bis) nimm(id, quer ? [f.x0, m] : [m, f.y0], { drehung, wand: true });
    });
  }
  for (const { id, ort: [u, v], auf, drehung = 0 } of fertig.frei ?? []) {
    nimm(id, [f.x0 + u * (f.x1 - f.x0), f.y0 + v * (f.y1 - f.y0)], { drehung, hoehe: auf ? Math.max(1, tiefe - TIEFER) : 0 });
  }
  return aus;
}
