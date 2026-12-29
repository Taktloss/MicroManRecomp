// The points of the road, edited. A state is never changed: every function gives a new one, or the same if nothing
// happened. Places are those of the server: 1 = 1000 units of the game, y and height upwards.

const WENIGSTE = 3, SCHRITTE = 200;
const ARTEN = { automatisch: "AUTO", rund: "ALIGNED", ecke: "VECTOR" };
const plus = (a, b) => a.map((v, i) => v + b[i]);
const minus = (a, b) => a.map((v, i) => v - b[i]);
const mal = (a, f) => a.map((v) => v * f);
const mitte = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
const laenge = (a) => Math.hypot(...a);

function aendere(zustand, nummern, wie) {
  const wahl = new Set(nummern);
  return { ...zustand, stuetzen: zustand.stuetzen.map((p, i) => (wahl.has(i) ? wie(p) : p)) };
}

const schiebe = (p, d) => ({ ...p, ort: plus(p.ort, d), links: plus(p.links, d), rechts: plus(p.rechts, d) });

export const verschiebe = (zustand, nummern, dx, dy) => aendere(zustand, nummern, (p) => schiebe(p, [dx, dy, 0]));

export const setzeHoehe = (zustand, nummern, z) => aendere(zustand, nummern, (p) => schiebe(p, [0, 0, z - p.ort[2]]));

/** Width in units of the game. */
export const setzeBreite = (zustand, nummern, einheiten) =>
  aendere(zustand, nummern, (p) => ({ ...p, radius: einheiten / zustand.einstellungen.breite }));

export function artVon(p) {
  if (p.art[0] !== p.art[1]) return "frei";
  return Object.keys(ARTEN).find((k) => ARTEN[k] === p.art[0]) ?? "frei";
}

export function setzeArt(zustand, nummer, art) {
  return aendere(zustand, [nummer], (p) => {
    const neu = { ...p, art: [ARTEN[art], ARTEN[art]] };
    if (art !== "rund") return neu;                       // the server puts the handles of the others
    const weg = minus(p.rechts, p.links), l = laenge(weg);
    if (!l) return { ...neu, art: ["AUTO", "AUTO"] };
    neu.links = plus(p.ort, mal(weg, -laenge(minus(p.links, p.ort)) / l));
    neu.rechts = plus(p.ort, mal(weg, laenge(minus(p.rechts, p.ort)) / l));
    return neu;
  });
}

/** ort: [x, y], or with the height. */
export function zieheGriff(zustand, nummer, seite, ort) {
  const andere = seite === "links" ? "rechts" : "links", i = seite === "links" ? 0 : 1;
  return aendere(zustand, [nummer], (p) => {
    const art = p.art.map((a) => (a === "AUTO" ? "ALIGNED" : a));
    if (art[i] === "VECTOR") art[i] = "FREE";
    const neu = { ...p, art, [seite]: ort.length > 2 ? [...ort] : [...ort, p[seite][2]] };
    const weg = minus(neu[seite], p.ort), l = laenge(weg);
    if (l && art[0] === "ALIGNED" && art[1] === "ALIGNED") {
      neu[andere] = plus(p.ort, mal(weg, -laenge(minus(p[andere], p.ort)) / l));
    }
    return neu;
  });
}

function stueckVon(stuetzen, k) {
  const a = stuetzen[k], b = stuetzen[(k + 1) % stuetzen.length];
  return [a.ort, a.rechts, b.links, b.ort];
}

function teile([p, q, r, s], t) {
  const pq = mitte(p, q, t), qr = mitte(q, r, t), rs = mitte(r, s, t);
  const l = mitte(pq, qr, t), n = mitte(qr, rs, t);
  return { pq, l, ort: mitte(l, n, t), n, rs };
}

/** The place at t (0 to 1) of the piece that begins at a point. */
export const ortAuf = (zustand, stueck, t) => teile(stueckVon(zustand.stuetzen, stueck), t).ort;

/** A new point on the curve, which keeps its form. */
export function fuegeEin(zustand, stueck, t) {
  const alle = zustand.stuetzen, naechster = (stueck + 1) % alle.length;
  const a = alle[stueck], b = alle[naechster];
  const { pq, l, ort, n, rs } = teile(stueckVon(alle, stueck), t);
  const gerade = a.art[1] === "VECTOR" && b.art[0] === "VECTOR";
  // handles that the server would put by itself have to stay where the form needs them
  const fest = (art, i) => (gerade ? art : art.map((v, k) => (v === "AUTO" ? "ALIGNED" : v === "VECTOR" && k === i ? "FREE" : v)));
  const neu = alle.map((p, i) => (i === stueck ? { ...a, rechts: pq, art: fest(a.art, 1) }
    : i === naechster ? { ...b, links: rs, art: fest(b.art, 0) } : p));
  const art = gerade ? "VECTOR" : "ALIGNED";
  neu.splice(stueck + 1, 0, { ort, links: l, rechts: n, radius: a.radius + (b.radius - a.radius) * t, art: [art, art] });
  return { ...zustand, stuetzen: neu };
}

/** Deleting a point gives its surface to the next one that stays, if that has none of its own. */
export function loesche(zustand, nummern) {
  const weg = new Set(nummern), alle = zustand.stuetzen, n = alle.length, bleibt = alle.filter((_, i) => !weg.has(i)).length;
  if (bleibt < WENIGSTE || bleibt === n) return zustand;
  const erbt = alle.map((p) => p.belag);
  for (let i = 0; i < 2 * n; i++) {
    const hier = i % n, dann = (i + 1) % n;
    if (!weg.has(hier) || !erbt[hier]) continue;
    erbt[dann] = { ...erbt[hier], ...erbt[dann] };
    erbt[hier] = undefined;
  }
  return { ...zustand, stuetzen: alle.map((p, i) => (erbt[i] === p.belag ? p : { ...p, belag: erbt[i] })).filter((_, i) => !weg.has(i)) };
}

/** The other way round; the first point stays the first. */
export function umdrehen(zustand) {
  const [erster, ...rest] = zustand.stuetzen, n = zustand.stuetzen.length;
  const neu = [erster, ...rest.reverse()].map(({ belag, ...p }) => ({ ...p, links: p.rechts, rechts: p.links, art: [p.art[1], p.art[0]] }));
  for (const teil of TEILE) {                             // piece j is the one that was n - 1 - j
    if (!zustand.stuetzen.some((p) => p.belag?.[teil])) continue;
    const liegt = neu.map((_, j) => belagBei(zustand, n - 1 - j, teil));
    neu.forEach((p, j) => {
      if (liegt[j] !== liegt[(j + n - 1) % n]) p.belag = { ...p.belag, [teil]: liegt[j] };
    });
    if (liegt[0] !== GANZ && liegt.every((s) => s === liegt[0])) neu[0].belag = { ...neu[0].belag, [teil]: liegt[0] };
  }
  return { ...zustand, stuetzen: neu };
}

// ---- surfaces: belag {"boden", "wand"} of a point counts from there to the next change

const TEILE = ["boden", "wand", "form"];

/** The shape of a half pipe as belag.form has it, and back; null for a level road. */
export const halfpipe = (winkel, hoehe) => `halfpipe:${winkel}:${hoehe}`;
export function halfpipeAus(form) {
  const [name, winkel, hoehe] = (form ?? "").split(":");
  return name === "halfpipe" ? { winkel: Number(winkel), hoehe: Number(hoehe) } : null;
}
export const GANZ = "strecke";                            // what the whole road has

/** The style from a point on. */
export function belagBei({ stuetzen }, nummer, teil) {
  for (let i = 0; i < stuetzen.length; i++) {
    const stil = stuetzen.at(nummer - i).belag?.[teil];
    if (stil) return stil;
  }
  return GANZ;
}

/** stil: null for that of the point before. The first change of a road ends at the next point that is not chosen. */
export function setzeBelag(zustand, nummern, teil, stil) {
  const wahl = new Set(nummern), n = zustand.stuetzen.length, erster = !zustand.stuetzen.some((p) => p.belag?.[teil]);
  const alle = zustand.stuetzen.map((p, i) => (wahl.has(i) ? stil : erster && stil && wahl.has((i + n - 1) % n) ? GANZ : p.belag?.[teil]));
  const leer = alle.every((s) => !s || s === GANZ);
  return { ...zustand, stuetzen: zustand.stuetzen.map((p, i) => {
    const neu = leer ? null : alle[i];
    if ((neu ?? undefined) === p.belag?.[teil]) return p;
    const { belag, ...rest } = p, { [teil]: _, ...andere } = belag ?? {};
    if (neu) andere[teil] = neu;
    return Object.keys(andere).length ? { ...rest, belag: andere } : rest;
  }) };
}

// ---- what lies under the mouse

function amStrich(a, b, x, y) {
  const dx = b[0] - a[0], dy = b[1] - a[1], d2 = dx * dx + dy * dy;
  const t = d2 ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / d2)) : 0;
  return { weit: Math.hypot(a[0] + dx * t - x, a[1] + dy * t - y), t };
}

function amZug(punkte, x, y) {
  let best = { weit: Infinity, i: -1, t: 0 };
  punkte.forEach((p, i) => {
    const s = amStrich(p, punkte[(i + 1) % punkte.length], x, y);
    if (s.weit < best.weit) best = { ...s, i };
  });
  return best;
}

function aufKurve(stuetzen, stueck, x, y) {
  const form = stueckVon(stuetzen, stueck);
  const weit = (t) => { const o = teile(form, t).ort; return Math.hypot(o[0] - x, o[1] - y); };
  let best = 0;
  for (let i = 1; i <= 32; i++) if (weit(i / 32) < weit(best)) best = i / 32;
  let von = Math.max(0, best - 1 / 32), bis = Math.min(1, best + 1 / 32);
  for (let i = 0; i < 20; i++) {
    const a = von + (bis - von) / 3, b = bis - (bis - von) / 3;
    if (weit(a) < weit(b)) bis = b; else von = a;
  }
  return (von + bis) / 2;
}

// ---- what is round the track: nothing, the ground of the template, or a room of its own

export const MOST_BILDER = 12;                             // in a row on the walls

export const umgebung = ({ raum, hintergrund }) => (raum ? "raum" : hintergrund ? "vorlage" : "nichts");

const mitRaum = (zustand, raum, hintergrund = false) => ({ ...zustand, einstellungen: { ...zustand.einstellungen, raum, hintergrund } });

/** art: as umgebung gives it; zuletzt: the room to put. */
export const setzeUmgebung = (zustand, art, zuletzt = null) => mitRaum(zustand, art === "raum" ? zuletzt : null, art === "vorlage");

export const setzeRaum = (zustand, aenderung) => mitRaum(zustand, { ...zustand.einstellungen.raum, ...aenderung });

/** The two rows of pictures on the walls; the file has the upper one first, if there is one. */
export const waende = ({ wand }) => ({ unten: wand.at(-1), oben: wand.length > 1 ? wand[0] : [] });

/** A picture on the walls; reihe: "unten" or "oben", stelle: behind the last one adds one, stil: null takes it away. The
 *  last one below stays, or there would be no wall. */
export function setzeWand(zustand, reihe, stelle, stil) {
  const da = waende(zustand.einstellungen.raum), neu = stil === null ? da[reihe].toSpliced(stelle, 1) : da[reihe].toSpliced(stelle, 1, stil);
  if (neu.length > MOST_BILDER || (!neu.length && reihe === "unten")) return zustand;
  const { unten, oben } = { ...da, [reihe]: neu };
  return setzeRaum(zustand, { wand: oben.length ? [oben, unten] : [unten] });
}

/** What the place hits; handles only of the points in gewaehlt, since only theirs are to be seen. */
export function trifft(form, x, y, umkreis, gewaehlt = []) {
  let best = null, weit = umkreis;
  const pruefe = (ort, was) => {
    const d = Math.hypot(ort[0] - x, ort[1] - y);
    if (d <= umkreis && (!best || d < weit)) [best, weit] = [was, d];
  };
  form.stuetzen.forEach((p, nummer) => pruefe(p.ort, { art: "punkt", nummer }));
  for (const nummer of gewaehlt) {
    for (const seite of ["links", "rechts"]) pruefe(form.stuetzen[nummer][seite], { art: "griff", nummer, seite });
  }
  if (best || !form.mitte.length) return best;
  const n = form.stuetzen.length, innen = amZug(form.mitte, x, y), stueck = form.stuetze[innen.i];
  const t = aufKurve(form.stuetzen, stueck, x, y);
  for (const seite of ["links", "rechts"]) {
    if (form[seite].length && amZug(form[seite], x, y).weit <= umkreis) {
      return { art: "rand", seite, nummer: t < 0.5 ? stueck : (stueck + 1) % n };
    }
  }
  return innen.weit <= Math.max(umkreis, form.breiten[innen.i] / 2000) ? { art: "strasse", stueck, t } : null;
}

// ---- undo

export class Verlauf {
  #alle; #hier = 0; #gesichert;

  constructor(zustand) {
    this.#alle = [zustand];
    this.#gesichert = JSON.stringify(zustand);
  }

  get jetzt() { return this.#alle[this.#hier]; }

  get kannZurueck() { return this.#hier > 0; }

  get kannVor() { return this.#hier + 1 < this.#alle.length; }

  /** One step, for example a whole drag. */
  merke(zustand) {
    if (JSON.stringify(zustand) === JSON.stringify(this.jetzt)) return;
    this.#alle = [...this.#alle.slice(0, this.#hier + 1), zustand].slice(-SCHRITTE - 1);
    this.#hier = this.#alle.length - 1;
  }

  zurueck() { return this.#hier ? this.#alle[--this.#hier] : null; }

  vor() { return this.#hier + 1 < this.#alle.length ? this.#alle[++this.#hier] : null; }

  /** Whether it differs from what was saved last. */
  geaendert() { return JSON.stringify(this.jetzt) !== this.#gesichert; }

  gesichert(zustand = this.jetzt) { this.#gesichert = JSON.stringify(zustand); }
}
