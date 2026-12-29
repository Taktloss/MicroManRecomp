// The track in space as numbers: triangles, cameras, what lies under the mouse. No screen in here.
// Places are those of the page: 1 = 1000 units, y and height upwards. The form comes from the server, nothing is judged.

export const OEFFNUNG = 45 * Math.PI / 180;        // of the free camera, from top to bottom
export const WINKEL = 28.07, TEMPO = 1.7;          // of the game: its camera, degrees; a figure, units per second
const NEIGUNG = [5, 89].map((g) => g * Math.PI / 180), ABSTAND = [0.5, 120];
const GRAU = 0.72, TIEFER = 0.2;                   // of bodies; the mat under the lowest place
const DICKE = 0.1;                                 // of a road that leads over another

const minus = (a, b) => a.map((v, i) => v - b[i]);
const skalar = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const kreuz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const zwischen = (v, [von, bis]) => Math.max(von, Math.min(bis, v));

// ---- triangles: per corner place, normal, colour (0 to 1), and where in the picture (u to the right, v down; whole
// numbers more show it again)

export const BREITE = 11;
const OHNE_BILD = [[0, 0], [0, 0], [0, 0]];

const zahlen = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);

/** The colour of a style: its own, that of a picture, or the substitute. */
function ton(stil, sonst, farben) {
  return zahlen(/^farbe:[0-9a-f]{6}$/i.test(stil ?? "") ? "#" + stil.slice(6) : farben?.[stil] ?? sonst);
}

/** Triangles by what lies on them: {style of a picture, "" for all plain ones: [numbers]}. */
class Gruppen {
  #listen = new Map([["", []]]);

  /** [the list for the style, its colour, whether it is a picture] */
  zu(stil, sonst, farben) {
    const bild = !!stil && !/^farbe:/i.test(stil), name = bild ? stil : "";
    if (!this.#listen.has(name)) this.#listen.set(name, []);
    return [this.#listen.get(name), ton(stil, sonst, farben), bild];
  }

  get glatt() { return this.#listen.get(""); }

  fertig() { return new Map([...this.#listen].map(([stil, zahlen]) => [stil, new Float32Array(zahlen)])); }
}

/** A triangle; aussen: its normal shall look that way. */
function dreieck(aus, a, b, c, aussen, farbe, uv = OHNE_BILD) {
  let n = kreuz(minus(b, a), minus(c, a));
  const lang = Math.hypot(...n);
  n = lang > 1e-12 ? n.map((v) => v / lang) : aussen;
  if (skalar(n, aussen) < 0) n = n.map((v) => 0 - v);
  [a, b, c].forEach((p, i) => aus.push(...p, ...n, ...farbe, ...uv[i]));
}

/** Cuts a ring [[x, y]] into triangles [[i, j, k]], also one with notches. */
function zerlege(ring) {
  const um = ring.reduce((s, p, i) => { const q = ring[(i + 1) % ring.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0) < 0 ? -1 : 1;
  const dreh = (a, b, c) => um * ((ring[b][0] - ring[a][0]) * (ring[c][1] - ring[a][1]) - (ring[b][1] - ring[a][1]) * (ring[c][0] - ring[a][0]));
  const rest = ring.map((_, i) => i), aus = [];
  while (rest.length > 3) {
    const n = rest.length;
    let ohr = rest.findIndex((b, i) => {
      const a = rest[(i + n - 1) % n], c = rest[(i + 1) % n];
      return dreh(a, b, c) > 0 && !rest.some((p) => p !== a && p !== b && p !== c && dreh(a, b, p) >= 0 && dreh(b, c, p) >= 0 && dreh(c, a, p) >= 0);
    });
    if (ohr < 0) ohr = 0;                           // crosses itself: any will do
    aus.push([rest[(ohr + n - 1) % n], rest[ohr], rest[(ohr + 1) % n]]);
    rest.splice(ohr, 1);
  }
  return [...aus, rest];
}

/** A body over a ring, so high at its corners, from the heights of its corners on: its top and its sides. */
function koerperAuf(aus, ring, unten, hoehe, farbe) {
  const n = ring.length, flaeche = ring.reduce((s, p, i) => s + p[0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * p[1], 0);
  for (const ecken of zerlege(ring)) dreieck(aus, ...ecken.map((i) => [...ring[i], unten[i] + hoehe[i]]), [0, 0, 1], farbe);
  ring.forEach((p, i) => {
    const q = ring[(i + 1) % n], lang = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1, um = flaeche < 0 ? -1 : 1;
    const aussen = [um * (q[1] - p[1]) / lang, um * (p[0] - q[0]) / lang, 0], z = [unten[i], unten[(i + 1) % n]];
    const [a, b, c, d] = [[...p, z[0]], [...q, z[1]], [...q, z[1] + hoehe[(i + 1) % n]], [...p, z[0] + hoehe[i]]];
    dreieck(aus, a, b, c, aussen, farbe);
    dreieck(aus, a, c, d, aussen, farbe);
  });
}

/** What one sees from below of the pieces that lead over others: their underside, and edges all round. */
function bruecken(aus, form, farbe) {
  const n = form.mitte.length, oben = new Set((form.kreuzungen ?? []).flatMap((k) => k.oben)), tiefer = ([x, y, z]) => [x, y, z - DICKE];
  for (const i of oben) {
    const k = (i + 1) % n, [a, b, c, d] = [form.links[i], form.links[k], form.rechts[k], form.rechts[i]], ton = farbe(i);
    for (const t of form.teilung[i] === 2 ? [[a, b, d], [b, c, d]] : [[a, b, c], [a, c, d]]) dreieck(aus, ...t.map(tiefer), [0, 0, -1], ton);
    const mitte = [0, 1].map((j) => (a[j] + b[j] + c[j] + d[j]) / 4);
    const kanten = [[a, b], [c, d], ...(oben.has((i + n - 1) % n) ? [] : [[d, a]]), ...(oben.has(k) ? [] : [[b, c]])];
    for (const [p, q] of kanten) {
      const quer = [q[1] - p[1], p[0] - q[0], 0], um = (p[0] - mitte[0]) * quer[0] + (p[1] - mitte[1]) * quer[1] < 0 ? -1 : 1;
      const aussen = quer.map((v) => um * v);
      dreieck(aus, p, q, tiefer(q), aussen, ton);
      dreieck(aus, p, tiefer(q), tiefer(p), aussen, ton);
    }
  }
}

/** How often a texture of the game lies along a length; an own picture lies there once. */
const kacheln = (stil, lang, weite) => (stil.startsWith("bild:") ? 1 : Math.max(1, Math.ceil(lang / weite - 1e-6)));

const weit = (p, q) => Math.hypot(...minus(q, p));

/** The height of a piece of the road at a place, by the triangle that it lies in. */
function hoeheIn(dreiecke, [x, y]) {
  let bestes = null, innen = -Infinity;
  for (const [a, b, c] of dreiecke) {
    const n = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    if (!n) continue;
    const v = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / n, w = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / n;
    const rand = Math.min(v, w, 1 - v - w);
    if (rand > innen) [bestes, innen] = [a[2] + v * (b[2] - a[2]) + w * (c[2] - a[2]), rand];
  }
  return bestes ?? dreiecke[0][0][2];
}

/** A piece of the road with a picture, in tiles as the game has them (base._patch): seen in driving direction. */
function bildAufStrasse(aus, [a, b, c, d], dreiecke, stil, farbe, { boden }, [von, bis] = [0, 1]) {
  const laengs = Math.max(1, Math.ceil(Math.max(weit(a, b), weit(d, c)) / boden - 1e-6)), quer = Math.max(1, Math.ceil(Math.max(weit(a, d), weit(b, c)) / boden - 1e-6));
  const einmal = stil.startsWith("bild:"), uv = (i, j) => (einmal ? [von + (bis - von) * j / quer, 1 - i / laengs] : [j, laengs - i]);
  const ort = (i, j) => {
    const [s, t] = [i / laengs, j / quer], p = [0, 1].map((k) => (a[k] * (1 - s) + b[k] * s) * (1 - t) + (d[k] * (1 - s) + c[k] * s) * t);
    return [...p, hoeheIn(dreiecke, p)];
  };
  for (let i = 0; i < laengs; i++) for (let j = 0; j < quer; j++) {
    const ecken = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]], [p, q, r, s] = ecken.map((e) => ort(...e)), [t, u, v, w] = ecken.map((e) => uv(...e));
    dreieck(aus, p, q, s, [0, 0, 1], farbe, [t, u, w]);
    dreieck(aus, q, r, s, [0, 0, 1], farbe, [u, v, w]);
  }
}

/** A wall with a picture: both its sides and its top; the ends stay plain. innen: the side towards the road, 0 or 2. */
function bildAufWand(aus, glatt, ring, innen, unten, hoehe, stil, farbe, { wand, hinten, hintenhoch }) {
  const fuss = ring.map((p, i) => [...p, unten[i]]), kopf = ring.map((p, i) => [...p, unten[i] + hoehe[i]]);
  const viereck = (liste, [p, q, r, s], aussen, uv) => {
    dreieck(liste, p, q, r, aussen, farbe, uv && [uv[0], uv[1], uv[2]]);
    dreieck(liste, p, r, s, aussen, farbe, uv && [uv[0], uv[2], uv[3]]);
  };
  const um = ring.reduce((s, p, i) => s + p[0] * ring[(i + 1) % 4][1] - ring[(i + 1) % 4][0] * p[1], 0) < 0 ? -1 : 1;
  let vorn = false;
  ring.forEach((p, i) => {
    const k = (i + 1) % 4, q = ring[k], ecken = [fuss[i], fuss[k], kopf[k], kopf[i]], aussen = [um * (q[1] - p[1]), um * (p[0] - q[0]), 0];
    if (i % 2) return viereck(glatt, ecken, aussen);
    // the side of the road that the camera of the game sees comes in smaller tiles (base._back)
    const sieht = aussen[0] + aussen[1] < 0 && i === innen, n = kacheln(stil, weit(fuss[i], fuss[k]), sieht ? hinten : wand);
    const m = kacheln(stil, Math.max(hoehe[i], hoehe[k]), sieht ? hintenhoch : wand), [l, r] = um > 0 ? [0, n] : [n, 0];
    vorn ||= sieht;
    viereck(aus, ecken, aussen, [[l, m], [r, m], [r, 0], [l, 0]]);
  });
  const n = kacheln(stil, Math.max(weit(kopf[0], kopf[1]), weit(kopf[2], kopf[3])), vorn ? hinten : wand);
  viereck(aus, kopf, [0, 0, 1], [[1, n], [1, 0], [0, 0], [0, n]]);
}

/** Road and walls: {style: triangles}, "" for all without a picture. Without edges (no road can be made of the points) a
 *  flat band along the middle. masse: how large the tiles of the game are. */
export function strasse(form, { boden, wand, links, rechts }, farben, masse) {
  const alle = new Gruppen(), n = form.mitte.length, oben = [0, 0, 1], grau = (i) => ["#8a8a8a", "#9b9b9b"][i % 2];
  for (let i = 0; i < n; i++) {
    const k = (i + 1) % n, stil = boden[i % boden.length], [aus, farbe, bild] = alle.zu(stil, grau(i), farben);
    let a, b, c, d;
    if (form.links.length) [a, b, c, d] = [form.links[i], form.links[k], form.rechts[k], form.rechts[i]];
    else {
      const p = form.mitte[i], q = form.mitte[k], lang = Math.hypot(q[0] - p[0], q[1] - p[1]);
      if (!lang) continue;
      const quer = [(p[1] - q[1]) / lang, (q[0] - p[0]) / lang];
      const neben = (o, breite) => [o[0] + quer[0] * breite / 2000, o[1] + quer[1] * breite / 2000, o[2]];
      [a, b, c, d] = [neben(p, form.breiten[i]), neben(q, form.breiten[k]), neben(q, -form.breiten[k]), neben(p, -form.breiten[i])];
    }
    const quer = form.links.length ? form.quer?.[i] : null;
    if (quer) {
      halfpipe(aus, quer, stil, farbe, bild && masse, { links, rechts });
      continue;
    }
    const dreiecke = form.teilung[i] === 2 ? [[a, b, d], [b, c, d]] : [[a, b, c], [a, c, d]];
    if (bild && masse) bildAufStrasse(aus, [a, b, c, d], dreiecke, stil, farbe, masse);
    else for (const t of dreiecke) dreieck(aus, ...t, oben, farbe);
  }
  if (form.links.length) bruecken(alle.glatt, form, (i) => ton(boden[i % boden.length], grau(i), farben));
  const seiten = links + rechts || 1;
  const ecken = (paar) => [0, 1, 1, 0].map((k) => paar[k]);
  form.waende.forEach((ring, j) => {
    const i = Math.floor(j / seiten), stil = wand[i % wand.length], [aus, farbe, bild] = alle.zu(stil, ["#b0b0b0", "#d0d0d0"][i % 2], farben);
    const [unten, hoehe] = [ecken(form.hoehen[j]), ecken(form.wandhoehen[j])];
    if (bild && masse) bildAufWand(aus, alle.glatt, ring, links && j % seiten === 0 ? 0 : 2, unten, hoehe, stil, farbe, masse);
    else koerperAuf(aus, ring, unten, hoehe, farbe);
  });
  return alle.fertig();
}

/** A piece of a half pipe, from side to side, and its back where no wall hides it. quer: the places across the road at both ends. */
function halfpipe(aus, [hier, dort], stil, farbe, masse, waende) {
  const breit = hier.slice(1).map((p, k) => Math.hypot(p[0] - hier[k][0], p[1] - hier[k][1])), ganz = breit.reduce((s, v) => s + v, 0) || 1;
  let bis = 0;
  breit.forEach((b, k) => {
    const von = bis, [p, q, r, s] = [hier[k], dort[k], dort[k + 1], hier[k + 1]], dreiecke = [[p, q, r], [p, r, s]];
    bis += b / ganz;
    if (b < 1e-6) return;
    if (masse) bildAufStrasse(aus, [p, q, r, s], dreiecke, stil, farbe, masse, [von, bis]);
    else for (const t of dreiecke) dreieck(aus, ...t, [0, 0, 1], farbe);
  });
  const fuss = hier.length / 2 - 1;
  for (const [an, k, innen] of [[waende.links, 1, 2], [waende.rechts, hier.length - 2, hier.length - 3]]) {
    if (an) continue;
    const [p, q] = [hier[k], dort[k]], unten = [[p[0], p[1], hier[fuss][2]], [q[0], q[1], dort[fuss][2]]];
    const aussen = [p[0] - hier[innen][0], p[1] - hier[innen][1], 0];
    dreieck(aus, p, q, unten[1], aussen, farbe, [[0, 0], [1, 0], [1, 1]]);
    dreieck(aus, p, unten[1], unten[0], aussen, farbe, [[0, 0], [1, 1], [0, 1]]);
  }
}

/** What was built in Blender, grey. */
export function koerper(liste) {
  const aus = [], grau = [GRAU, GRAU, GRAU];
  for (const { ring, unten, oben, flaeche } of liste) {
    if (ring) koerperAuf(aus, ring, ring.map(() => unten), ring.map(() => oben - unten), grau);
    else for (let i = 2; i < flaeche.length; i++) dreieck(aus, flaeche[0], flaeche[i - 1], flaeche[i], [0, 0, 1], grau);
  }
  return new Float32Array(aus);
}

const sichtbar = (zustand, i) => !!zustand.hindernisse[i] && zustand.hindernisse[i].eintrag?.visible !== false;

/** What of a convex ring lies on one side of a line x = wert or y = wert. */
function schnitt(ring, achse, wert, darunter) {
  const drin = (p) => (darunter ? p[achse] <= wert : p[achse] >= wert), aus = [];
  ring.forEach((b, i) => {
    const a = ring[(i + ring.length - 1) % ring.length], t = (wert - a[achse]) / (b[achse] - a[achse]);
    if (drin(a) !== drin(b)) aus.push(a.map((v, k) => v + (b[k] - v) * t));
    if (drin(b)) aus.push(b);
  });
  return aus.filter((p, i) => { const q = aus[(i + aus.length - 1) % aus.length]; return Math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-6; });
}

/** An obstacle with a picture, in pieces as the game has them (visual.faces). kachel: of a texture how large a piece with it
 *  is, and which of its corners [u, v] lies below left, below right, above left, above right. */
function bildAufBlock(aus, ring, unten, oben, farbe, kachel, { wand }) {
  const hoch = oben - unten, [weite, stufe] = kachel?.groesse ?? [wand, hoch / Math.max(1, Math.ceil(hoch / wand - 1e-6))];
  const ecken = kachel?.ecken ?? [[0, 1], [1, 1], [0, 0], [1, 0]];
  const uv = (s, t) => [0, 1].map((k) => (ecken[0][k] * (1 - s) + ecken[1][k] * s) * (1 - t) + (ecken[2][k] * (1 - s) + ecken[3][k] * s) * t);
  const flaeche = ring.reduce((s, p, i) => { const q = ring[(i + 1) % ring.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0);
  const rund = flaeche < 0 ? ring : [...ring].reverse();          // as the game sees it: its y runs the other way
  rund.forEach((a, i) => {
    const b = rund[(i + 1) % rund.length], lang = Math.hypot(b[0] - a[0], b[1] - a[1]), aussen = [a[1] - b[1], b[0] - a[0], 0];
    if (!lang) return;
    const bei = (s, z) => [a[0] + (b[0] - a[0]) * s / lang, a[1] + (b[1] - a[1]) * s / lang, z];
    for (let s = 0; s < lang - 1e-6; s += weite) for (let z = 0; z < hoch - 1e-6; z += stufe) {
      const s1 = Math.min(lang, s + weite), z1 = Math.min(hoch, z + stufe), [p, q, r, t] = [bei(s1, unten + z), bei(s, unten + z), bei(s, unten + z1), bei(s1, unten + z1)];
      const [f, g] = [(s1 - s) / weite, (z1 - z) / stufe];
      dreieck(aus, p, q, r, aussen, farbe, [uv(0, 0), uv(f, 0), uv(f, g)]);
      dreieck(aus, p, r, t, aussen, farbe, [uv(0, 0), uv(f, g), uv(0, g)]);
    }
  });
  const [xs, ys] = [0, 1].map((k) => rund.map((p) => p[k])), x0 = Math.min(...xs), y1 = Math.max(...ys);
  const konvex = rund.every((p, i) => { const [q, r] = [rund[(i + 1) % rund.length], rund[(i + 2) % rund.length]]; return (q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0]) <= 1e-9; });
  for (const teil of konvex ? [rund] : zerlege(rund).map((t) => t.map((i) => rund[i]))) {
    for (let x = x0; x < Math.max(...xs); x += wand) for (let y = y1; y > Math.min(...ys); y -= wand) {
      const stueck = schnitt(schnitt(schnitt(schnitt(teil, 0, x, false), 0, x + wand, true), 1, y, true), 1, y - wand, false).map((p) => [...p, oben]);
      for (let i = 1; i < stueck.length - 1; i += 2) {
        const [p, q, r, t] = [stueck[0], stueck[i], stueck[i + 1], stueck[Math.min(i + 2, stueck.length - 1)]];
        dreieck(aus, p, q, r, [0, 0, 1], farbe, [uv(0, 0), uv(1, 0), uv(1, 1)]);
        if (t !== r) dreieck(aus, p, r, t, [0, 0, 1], farbe, [uv(0, 0), uv(1, 1), uv(0, 1)]);
      }
    }
  }
}

/** The obstacles on the road, each with its look, as high as they are drawn: {style: triangles} as strasse. kachel(style): of
 *  a texture of the game how it lies on a wall. */
export function hindernisse(form, zustand, farben, masse, kachel = () => null) {
  const alle = new Gruppen();
  form.hindernisse.forEach(({ ring, unten, oben }, i) => {
    if (!sichtbar(zustand, i)) return;
    const { stil } = zustand.hindernisse[i], [aus, farbe, bild] = alle.zu(stil, "#a0a0a0", farben);
    if (bild && masse) bildAufBlock(aus, ring, unten, oben, farbe, kachel(stil), masse);
    else koerperAuf(aus, ring, ring.map(() => unten), ring.map(() => oben - unten), farbe);
  });
  return alle.fertig();
}

const GANZ = [[0, 0], [1, 0], [1, 1], [0, 1]];

/** The two triangles of a face as the game cuts it, or its only one: [[corner numbers]]. */
const geteilt = (v) => (v.length === 3 ? [[0, 1, 2]] : [[0, 1, 3], [1, 2, 3]]);

/** The decor, every face with its look: {style: triangles} as strasse. A face without a picture is lit by its slope. */
export function schmuck(form, zustand, farben) {
  const alle = new Gruppen();
  form.deko.forEach(({ flaechen }, i) => {
    if (!zustand.deko[i]) return;
    for (const { v, stil, uv } of flaechen) {
      const [aus, farbe] = alle.zu(stil, "#a0a0a0", farben), n = kreuz(minus(v[1], v[0]), minus(v[2], v[0]));
      for (const t of geteilt(v)) dreieck(aus, ...t.map((k) => v[k]), n, farbe, t.map((k) => (uv ?? GANZ)[k]));
    }
  });
  return alle.fertig();
}

/** The edges of the parts with these numbers, two places a line. */
export const dekoKanten = (form, nummern) => new Float32Array(nummern.flatMap((n) => form.deko[n]?.flaechen ?? [])
  .flatMap(({ v }) => v.flatMap((p, i) => [...p, ...v[(i + 1) % v.length]])));

/** The edges of those with these numbers, two places a line. */
export function kanten(form, nummern) {
  const aus = [];
  for (const { ring, unten, oben } of nummern.map((n) => form.hindernisse[n]).filter(Boolean)) {
    ring.forEach((p, i) => {
      const q = ring[(i + 1) % ring.length];
      aus.push(...p, unten, ...q, unten, ...p, oben, ...q, oben, ...p, unten, ...p, oben);
    });
  }
  return new Float32Array(aus);
}

/** How far away the nearest of the triangles is at a place of the screen; Infinity beside them. */
function tiefeBei(m, dreiecke, x, y, b, h) {
  let tiefe = Infinity;
  for (let i = 0; i < dreiecke.length; i += 3 * BREITE) {
    const [p, q, r] = [0, 1, 2].map((k) => projiziere(m, dreiecke.slice(i + k * BREITE, i + k * BREITE + 3), b, h));
    if (!p || !q || !r) continue;
    const dreh = (u, v) => (v[0] - u[0]) * (y - u[1]) - (v[1] - u[1]) * (x - u[0]), teil = [dreh(q, r), dreh(r, p), dreh(p, q)];
    const ganz = teil[0] + teil[1] + teil[2];
    if (!ganz || teil.some((t) => t / ganz < 0)) continue;
    tiefe = Math.min(tiefe, ganz / (teil[0] / p[2] + teil[1] / q[2] + teil[2] / r[2]));
  }
  return tiefe;
}

/** What stands at a place of the screen, of several the one in front: {art: "hindernis" or "deko", nummer}, null if there is
 *  nothing. A ground is only hit beside the road. */
export function trifftDing(m, form, zustand, x, y, b, h) {
  let bestes = null, tiefe = Infinity;
  const pruefe = (art, nummer, dreiecke) => {
    const nah = tiefeBei(m, dreiecke, x, y, b, h);
    if (nah < tiefe) [bestes, tiefe] = [{ art, nummer }, nah];
  };
  form.hindernisse.forEach(({ ring, unten, oben }, nummer) => {
    if (!zustand.hindernisse[nummer]) return;
    const aus = [];
    koerperAuf(aus, ring, ring.map(() => unten), ring.map(() => oben - unten), [0, 0, 0]);
    pruefe("hindernis", nummer, aus);
  });
  form.deko.forEach(({ flaechen }, nummer) => {
    const aus = [];
    for (const { v } of flaechen) for (const t of geteilt(v)) dreieck(aus, ...t.map((k) => v[k]), [0, 0, 1], [0, 0, 0]);
    if (zustand.deko[nummer]) pruefe("deko", nummer, aus);
  });
  if (form.art !== "umbau" && bestes?.art === "deko" && zustand.deko[bestes.nummer].art === "boden") {
    const [weg] = strasse(form, { boden: [""], wand: [""], links: true, rechts: true }).values();
    if (tiefeBei(m, weg, x, y, b, h) < tiefe) return null;
  }
  return bestes;
}

/** The furniture at a place of the screen, null where the road is before it or there is none. kaesten: as moebel.js gives them */
export function trifftMoebel(m, form, kaesten, x, y, b, h) {
  let best = null, tiefe = Infinity;
  kaesten.forEach(({ ring, unten, oben }, nummer) => {
    const aus = [];
    koerperAuf(aus, ring, ring.map(() => unten), ring.map(() => oben - unten), [0, 0, 0]);
    const nah = tiefeBei(m, aus, x, y, b, h);
    if (nah < tiefe) [best, tiefe] = [nummer, nah];
  });
  if (best === null) return null;
  const [weg] = strasse(form, { boden: [""], wand: [""], links: true, rechts: true }).values();
  return tiefeBei(m, weg, x, y, b, h) < tiefe ? null : best;
}

/** The mat lies under everything. */
export const matte = (form) => ({ z: Math.min(...form.mitte.map((o) => o[2]), ...form.deko.flatMap((e) => e.flaechen.flatMap(({ v }) => v.map((p) => p[2])))) - TIEFER });

/** A place [x, y] of the page with the height of the cross-section nearest to it. */
export function hoeheBei(form, [x, y]) {
  const weit = form.mitte.map((o) => Math.hypot(o[0] - x, o[1] - y));
  return [x, y, form.mitte[weit.indexOf(Math.min(...weit))][2]];
}

/** The piece of the closed line nearest to a place, how far along it (0 to 1), and whether the way [u, v] goes along it. */
function stelleAuf(mitte, ort, [u, v]) {
  let bestes = { stueck: 0, t: 0, vorwaerts: true }, naechst = Infinity;
  mitte.forEach((a, stueck) => {
    const b = mitte[(stueck + 1) % mitte.length], w = [b[0] - a[0], b[1] - a[1]], lang = w[0] ** 2 + w[1] ** 2;
    const t = lang ? zwischen(((ort[0] - a[0]) * w[0] + (ort[1] - a[1]) * w[1]) / lang, [0, 1]) : 0;
    const weit = Math.hypot(a[0] + w[0] * t - ort[0], a[1] + w[1] * t - ort[1]);
    if (weit < naechst) [bestes, naechst] = [{ stueck, t, vorwaerts: u * w[0] + v * w[1] >= 0 }, weit];
  });
  return bestes;
}

/** The white line across the road and an arrow the way it goes, just above it. */
export function startlinie(form) {
  const aus = [], { mitte, breiten } = form, weiss = [1, 1, 1];
  if (!form.start) return new Float32Array(aus);
  const { ort, richtung: [u, v] } = form.start, n = mitte.length, { stueck, vorwaerts } = stelleAuf(mitte, ort, [u, v]);
  const a = mitte[stueck], b = mitte[(stueck + 1) % n], lang = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const steil = lang ? (b[2] - a[2]) / lang * (vorwaerts ? 1 : -1) : 0, halb = breiten[stueck] / 2000;
  const weit = (rand) => {                                  // it reaches to both edges
    const [c, d] = [rand[stueck], rand[(stueck + 1) % n]], breit = c && Math.hypot(d[0] - c[0], d[1] - c[1]);
    return breit ? Math.abs((d[0] - c[0]) * (ort[1] - c[1]) - (d[1] - c[1]) * (ort[0] - c[0])) / breit : halb;
  };
  const [l, r] = vorwaerts ? [weit(form.links), weit(form.rechts)] : [weit(form.rechts), weit(form.links)];
  const p = (vor, quer) => [ort[0] + u * vor - v * quer, ort[1] + v * vor + u * quer, ort[2] + steil * vor + 0.02];
  const viereck = (vorn, hinten, breit, rechts = breit) => {
    dreieck(aus, p(hinten, -rechts), p(vorn, -rechts), p(vorn, breit), [0, 0, 1], weiss);
    dreieck(aus, p(hinten, -rechts), p(vorn, breit), p(hinten, breit), [0, 0, 1], weiss);
  };
  viereck(0.12, -0.12, l, r);
  viereck(0.75, 0.35, 0.06);
  dreieck(aus, p(0.75, -0.2), p(1.15, 0), p(0.75, 0.2), [0, 0, 1], weiss);
  return new Float32Array(aus);
}

/** A flat strip along a closed line. */
export function band(orte, breite, hex) {
  const aus = [], farbe = zahlen(hex);
  orte.forEach((p, i) => {
    const q = orte[(i + 1) % orte.length], lang = Math.hypot(q[0] - p[0], q[1] - p[1]);
    if (!lang) return;
    const u = (p[1] - q[1]) / lang * breite / 2, v = (q[0] - p[0]) / lang * breite / 2;
    const [a, b, c, d] = [[p, 1], [q, 1], [q, -1], [p, -1]].map(([o, k]) => [o[0] + k * u, o[1] + k * v, o[2]]);
    dreieck(aus, a, b, c, [0, 0, 1], farbe);
    dreieck(aus, a, c, d, [0, 0, 1], farbe);
  });
  return new Float32Array(aus);
}

/** Items: small blue diamonds over the road. */
export function teile(orte) {
  const aus = [], blau = zahlen("#7fd0ff"), g = 0.16;
  for (const [x, y, z] of orte) {
    const m = z + 0.25, rund = [[g, 0], [0, g], [-g, 0], [0, -g]].map(([u, v]) => [x + u, y + v, m]);
    rund.forEach((a, i) => {
      const b = rund[(i + 1) % 4], aussen = [a[0] + b[0] - 2 * x, a[1] + b[1] - 2 * y, 0];
      for (const spitze of [m + 1.4 * g, m - 1.4 * g]) dreieck(aus, a, b, [x, y, spitze], aussen, blau);
    });
  }
  return new Float32Array(aus);
}

// ---- cameras

/** What puts places onto the screen, column by column. */
export function blickMatrix(auge, ziel, oeffnung, seiten) {
  const lang = Math.hypot(...minus(ziel, auge)), f = minus(ziel, auge).map((v) => v / lang);
  const quer = Math.hypot(f[0], f[1]), r = [f[1] / quer, -f[0] / quer, 0], u = kreuz(r, f);
  const t = 1 / Math.tan(oeffnung / 2), nah = 0.05, fern = 400, a = (fern + nah) / (fern - nah), b = 2 * fern * nah / (fern - nah);
  const zeilen = [[...r.map((v) => v * t / seiten), -skalar(r, auge) * t / seiten], [...u.map((v) => v * t), -skalar(u, auge) * t],
    [...f.map((v) => v * a), -skalar(f, auge) * a - b], [...f, -skalar(f, auge)]];
  return [0, 1, 2, 3].flatMap((s) => zeilen.map((z) => z[s]));
}

/** [x, y, depth] in pixels, null behind the camera. */
function projiziere(m, o, b, h) {
  const [x, y, , w] = [0, 1, 2, 3].map((z) => m[z] * o[0] + m[z + 4] * o[1] + m[z + 8] * o[2] + m[z + 12]);
  return w > 0.05 ? [(x / w + 1) * b / 2, (1 - y / w) * h / 2, w] : null;
}

export const aufBild = (m, o, b, h) => projiziere(m, o, b, h)?.slice(0, 2) ?? null;

/** Which way one looks from the camera of a matrix at a place of the screen. */
export function strahl(m, x, y, b, h) {
  const [q, v] = [2 * x / b - 1, 1 - 2 * y / h], zeile = (z) => [m[z], m[z + 4], m[z + 8]];
  // a place that lies there meets both planes (row 0 or 1) - q or v * (row 3), and the way goes along where they cross
  const [l, o, w] = [0, 1, 3].map(zeile), n = kreuz(l.map((c, i) => c - q * w[i]), o.map((c, i) => c - v * w[i]));
  return skalar(n, w) < 0 ? n.map((c) => 0 - c) : n;
}

/** The number of the place within fang pixels, of several the one in front. */
export function treffer(m, orte, x, y, b, h, fang) {
  let bester = null, tiefe = Infinity;
  orte.forEach((o, i) => {
    const p = projiziere(m, o, b, h);
    if (p && Math.hypot(p[0] - x, p[1] - y) <= fang && p[2] < tiefe) [bester, tiefe] = [i, p[2]];
  });
  return bester;
}

/** Turns around ziel. drehung: where it looks to, from the east to the north; neigung: how far down. */
export class Kamera {
  ziel = [16, -16, 4]; drehung = Math.PI / 4; neigung = 0.8; abstand = 40;

  #voraus() { const c = Math.cos(this.neigung); return [Math.cos(this.drehung) * c, Math.sin(this.drehung) * c, -Math.sin(this.neigung)]; }

  auge() { const f = this.#voraus(); return this.ziel.map((v, i) => v - f[i] * this.abstand); }

  matrix(seiten) { return blickMatrix(this.auge(), this.ziel, OEFFNUNG, seiten); }

  /** By so many pixels of the mouse. */
  drehe(dx, dy) {
    this.drehung = (this.drehung - dx * 0.006) % (2 * Math.PI);
    this.neigung = zwischen(this.neigung + dy * 0.006, NEIGUNG);
  }

  /** Along the ground, so that it stays under the mouse; hoehe: of the picture. */
  schiebe(dx, dy, hoehe) {
    const e = 2 * this.abstand * Math.tan(OEFFNUNG / 2) / hoehe, c = Math.cos(this.drehung), s = Math.sin(this.drehung);
    const vor = dy * e / Math.max(0.25, Math.sin(this.neigung));
    this.ziel = [this.ziel[0] - s * dx * e + c * vor, this.ziel[1] + c * dx * e + s * vor, this.ziel[2]];
  }

  /** faktor under 1: nearer; ort stays where it is on the screen. */
  zoome(faktor, ort) {
    const neu = zwischen(this.abstand * faktor, ABSTAND), k = neu / this.abstand;
    this.ziel = this.ziel.map((v, i) => ort[i] + (v - ort[i]) * k);
    this.abstand = neu;
  }

  /** Everything in the picture, from the same side as before. */
  einpassen(orte, seiten) {
    if (!orte.length) return;
    this.ziel = [0, 1, 2].map((i) => (Math.min(...orte.map((o) => o[i])) + Math.max(...orte.map((o) => o[i]))) / 2);
    const f = this.#voraus(), r = [Math.sin(this.drehung), -Math.cos(this.drehung), 0], u = kreuz(r, f), t = Math.tan(OEFFNUNG / 2);
    const noetig = orte.map((o) => { const d = minus(o, this.ziel); return Math.max(Math.abs(skalar(d, r)) / (t * seiten), Math.abs(skalar(d, u)) / t) - skalar(d, f); });
    this.abstand = zwischen(Math.max(3, Math.max(...noetig) * 1.06), ABSTAND);
  }

  /** The place under the mouse at the height of ziel; where there is none near enough, ziel itself. */
  ort(x, y, b, h) {
    const f = this.#voraus(), r = [Math.sin(this.drehung), -Math.cos(this.drehung), 0], u = kreuz(r, f), t = Math.tan(OEFFNUNG / 2), auge = this.auge();
    const [q, v] = [(2 * x / b - 1) * t * b / h, (1 - 2 * y / h) * t], weg = f.map((c, i) => c + r[i] * q + u[i] * v);
    const weit = (this.ziel[2] - auge[2]) / weg[2];
    return weg[2] < 0 && weit < 4 * this.abstand ? auge.map((c, i) => c + weg[i] * weit) : [...this.ziel];
  }
}

// ---- the drive

const strecken = (mitte) => mitte.map((a, i) => Math.hypot(...minus(mitte[(i + 1) % mitte.length], a)));

/** How long the middle of the road is. */
export const runde = (mitte) => strecken(mitte).reduce((a, b) => a + b, 0);

/** Where the camera of the game is once this part of the lap (0 to 1) is done, from the start line on. kamera: [how far
 *  beside, how high above, degrees where it looks to], or a list with one for every place of the middle; between two it
 *  goes over from the one to the other. null without a road. */
export function fahrt(form, anteil, kamera) {
  const { mitte, start } = form, n = mitte.length;
  if (!n) return null;
  const stuecke = strecken(mitte), lang = stuecke.reduce((a, b) => a + b, 0);
  const { stueck, t, vorwaerts } = start ? stelleAuf(mitte, start.ort, start.richtung) : { stueck: 0, t: 0, vorwaerts: true };
  let weg = stuecke.slice(0, stueck).reduce((a, b) => a + b, 0) + t * stuecke[stueck] + (vorwaerts ? 1 : -1) * anteil * lang, i = 0;
  weg = lang ? (weg % lang + lang) % lang : 0;
  while (i < n - 1 && weg > stuecke[i]) weg -= stuecke[i++];
  const a = mitte[i], b = mitte[(i + 1) % n], k = stuecke[i] ? Math.min(1, weg / stuecke[i]) : 0;
  const [von, bis] = Array.isArray(kamera[0]) ? [kamera[i], kamera[(i + 1) % n]] : [kamera, kamera], dreh = ((bis[2] - von[2]) % 360 + 540) % 360 - 180;
  const [abstand, hoehe, grad] = [von[0] + (bis[0] - von[0]) * k, von[1] + (bis[1] - von[1]) * k, von[2] + dreh * k];
  const ziel = a.map((v, j) => v + (b[j] - v) * k), um = grad * Math.PI / 180;
  return { ziel, auge: [ziel[0] - Math.cos(um) * abstand, ziel[1] - Math.sin(um) * abstand, ziel[2] + hoehe] };
}

/** The angle from top to bottom that shows at least what the 4:3 picture of the game does. */
export const winkel = (seiten) => 2 * Math.atan(Math.tan(WINKEL * Math.PI / 360) * Math.max(1, 4 / 3 / seiten));
