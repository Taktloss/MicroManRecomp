// The obstacles on the road, edited. As in modell.js a state is never changed, every function gives a new one.
// An obstacle has its middle, its turn in degrees, and a size: laenge along the turn, breite across, in units of the game.

const KLEINSTE = 20, GROESSTE = 32767, NEU = 200, ABSTAND = 300, FARBE = "farbe:2f6fd0";
const SEITEN = { vorn: [1, 0], hinten: [-1, 0], links: [0, 1], rechts: [0, -1] };      // along, across
export const istFarbe = (s) => /^farbe:[0-9a-f]{6}$/i.test(s ?? "");

const mit = (zustand, hindernisse) => ({ ...zustand, hindernisse });

function aendere(zustand, nummern, wie) {
  const wahl = new Set(nummern);
  return mit(zustand, zustand.hindernisse.map((h, i) => (wahl.has(i) ? wie(h) : h)));
}

/** From along and across to the page. */
export function ortVon(h, [u, v]) {
  const w = h.drehung * Math.PI / 180, c = Math.cos(w), s = Math.sin(w);
  return [h.mitte[0] + u * c - v * s, h.mitte[1] + u * s + v * c];
}

export function umriss(h) {
  const a = h.laenge / 2000, b = h.breite / 2000;
  return (h.form ?? [[-a, -b], [a, -b], [a, b], [-a, b]]).map((p) => ortVon(h, p));
}

/** Where it is taken to turn it and, if it is a box, to pull its edges. umkreis: how near a hit counts. */
export function griffe(h, umkreis = 0.1) {
  const a = h.laenge / 2000, b = h.breite / 2000, aus = { dreh: ortVon(h, [a + 2.5 * umkreis, 0]) };
  if (!h.form) for (const [seite, [u, v]] of Object.entries(SEITEN)) aus[seite] = ortVon(h, [u * a, v * b]);
  return aus;
}

/** Whether its edges can be pulled: not where it is so small on the screen that nothing is left to move it by. */
export const ziehbar = (h, umkreis) => !h.form && Math.min(h.breite, h.laenge) / 1000 >= 3 * umkreis;

/** The place on a closed line nearest to this one, and which way it goes there in degrees. */
export function naechste(mitte, [x, y]) {
  let weit = Infinity, drehung = 0, ort = [x, y];
  mitte.forEach((a, i) => {
    const b = mitte[(i + 1) % mitte.length], w = [b[0] - a[0], b[1] - a[1]], lang = w[0] ** 2 + w[1] ** 2;
    if (!lang) return;
    const t = Math.max(0, Math.min(1, ((x - a[0]) * w[0] + (y - a[1]) * w[1]) / lang));
    const hier = [a[0] + w[0] * t, a[1] + w[1] * t], d = Math.hypot(hier[0] - x, hier[1] - y);
    if (d < weit) [weit, drehung, ort] = [d, Math.round(Math.atan2(w[1], w[0]) * 1800 / Math.PI) / 10, hier];
  });
  return { drehung, ort };
}

/** What the line round them depends on. unten: null is the floor at the line, false the upper one. */
export const fuerDieLinie = (h) => [h.mitte, h.drehung, h.breite, h.laenge, h.form, h.hoehe, h.unten ?? null];

/** A new one, along the road. */
export function setze(zustand, form, [x, y]) {
  const { drehung } = naechste(form.mitte, [x, y]);
  const stil = zustand.hindernisse.findLast((h) => istFarbe(h.stil))?.stil ?? FARBE;
  const neu = { mitte: [x, y], drehung, breite: NEU, laenge: NEU, form: null, hoehe: NEU, stil, eintrag: null };
  return { zustand: mit(zustand, [...zustand.hindernisse, neu]), nummer: zustand.hindernisse.length };
}

export const schiebe = (zustand, nummern, dx, dy) =>
  aendere(zustand, nummern, (h) => ({ ...h, mitte: [h.mitte[0] + dx, h.mitte[1] + dy] }));

/** felder: what is new in them, for example { hoehe }. */
export const stelle = (zustand, nummern, felder) => aendere(zustand, nummern, (h) => ({ ...h, ...felder }));

/** To so many degrees; rasten: in steps of 15. */
export const drehe = (zustand, nummer, grad, rasten) => stelle(zustand, [nummer], { drehung: winkel(grad, rasten) });

export function winkel(grad, rasten) {
  const ganz = rasten ? Math.round(grad / 15) * 15 : grad;
  return 180 - ((180 - ganz) % 360 + 360) % 360;
}

/** Pulls an edge to a place; the one across from it stays. */
export function ziehe(zustand, nummer, seite, [x, y]) {
  const [u, v] = SEITEN[seite], mass = u ? "laenge" : "breite";
  return aendere(zustand, [nummer], (h) => {
    const w = h.drehung * Math.PI / 180, dx = x - h.mitte[0], dy = y - h.mitte[1];
    const weg = u * (dx * Math.cos(w) + dy * Math.sin(w)) + v * (dy * Math.cos(w) - dx * Math.sin(w));
    const neu = Math.max(KLEINSTE, Math.min(GROESSTE, Math.round(weg * 100 + h[mass] / 20) * 10)), um = (neu - h[mass]) / 2000;
    return { ...h, [mass]: neu, mitte: ortVon(h, [u * um, v * um]) };
  });
}

/** Copies further along, clear of what they are copies of. */
export function verdopple(zustand, nummern) {
  const alle = zustand.hindernisse, was = nummern.map((n) => alle[n]);
  if (!was.length) return { zustand, nummern };
  const weit = Math.max(ABSTAND, ...was.map((h) => h.laenge + 100)) / 1000, ziel = ortVon(was[0], [weit, 0]);
  const d = ziel.map((v, i) => v - was[0].mitte[i]);
  const neu = was.map((h) => ({ ...h, mitte: [h.mitte[0] + d[0], h.mitte[1] + d[1]] }));
  return { zustand: mit(zustand, [...alle, ...neu]), nummern: neu.map((_, i) => alle.length + i) };
}

export function loesche(zustand, nummern) {
  const weg = new Set(nummern);
  return weg.size ? mit(zustand, zustand.hindernisse.filter((_, i) => !weg.has(i))) : zustand;
}

// ---- what lies under the mouse

/** Whether a place is in a ring, and how far it is from its edge. */
export function lage(ring, x, y) {
  let innen = false, weit = Infinity;
  ring.forEach((a, i) => {
    const b = ring[(i + 1) % ring.length], w = [b[0] - a[0], b[1] - a[1]], lang = w[0] ** 2 + w[1] ** 2;
    if (a[1] > y !== b[1] > y && x < a[0] + (y - a[1]) / w[1] * w[0]) innen = !innen;
    const t = lang ? Math.max(0, Math.min(1, ((x - a[0]) * w[0] + (y - a[1]) * w[1]) / lang)) : 0;
    weit = Math.min(weit, Math.hypot(a[0] + w[0] * t - x, a[1] + w[1] * t - y));
  });
  return { innen, weit };
}

/** What the place hits; handles only if one alone is chosen, since only then they are to be seen. The later ones lie on
 *  top, and unten, the numbers of those under a bridge, below all others. */
export function trifft(zustand, x, y, umkreis, gewaehlt = [], unten = []) {
  const alle = zustand.hindernisse;
  if (gewaehlt.length === 1 && alle[gewaehlt[0]]) {
    const [nummer] = gewaehlt, { dreh, ...kanten } = griffe(alle[nummer], umkreis);
    const nah = (ort) => Math.hypot(ort[0] - x, ort[1] - y) <= umkreis;
    if (nah(dreh)) return { art: "dreh", nummer };
    const seite = ziehbar(alle[nummer], umkreis) && Object.keys(kanten).find((k) => nah(kanten[k]));
    if (seite) return { art: "kante", nummer, seite };
  }
  const lagen = alle.map((h) => lage(umriss(h), x, y));
  const folge = [...unten.filter((n) => n < alle.length), ...[...alle.keys()].filter((n) => !unten.includes(n))];
  const nummer = folge.findLast((n) => lagen[n].innen) ?? folge.findLast((n) => lagen[n].weit <= umkreis);
  return nummer === undefined ? null : { art: "hindernis", nummer };
}
