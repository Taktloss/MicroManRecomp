// The ready-made decor beside the road, edited. As in modell.js a state is never changed, every function gives a new one.
// A part has its middle, its turn in degrees, sizes, looks and options as schmuck.py lists them. What it looks like comes
// from the server; between two answers it is moved along.
import { GANZ } from "./modell.js";
import { istFarbe, lage, naechste, ortVon, winkel } from "./hindernisse.js";

const ABSTAND = 300;                // of a copy, at least
/** The sizes that can be pulled: along the turn, and across. */
const ZIEHBAR = { nadelbaum: ["breite", "breite"], saeule: ["breite", "breite"], haus: ["laenge", "breite"], kiste: ["laenge", "breite"],
  boden: ["laenge", "breite"], zaun: ["laenge", null], schild: ["breite", null] };
const SEITEN = { vorn: [1, 0], hinten: [-1, 0], links: [0, 1], rechts: [0, -1] };

const mit = (zustand, deko) => ({ ...zustand, deko });
const lang = ({ masse: m }) => m.laenge ?? m.breite ?? m.groesse ?? 0;

function aendere(zustand, nummern, wie) {
  const wahl = new Set(nummern);
  return mit(zustand, zustand.deko.map((e, i) => (wahl.has(i) ? wie(e) : e)));
}

/** teil: as the server lists it. A new one looks like the last of its kind. */
export function setze(zustand, teil, ort, form) {
  const wie = zustand.deko.findLast((e) => e.art === teil.art), auf = naechste(form.mitte, ort);
  const erste = (was, k) => Object.fromEntries(Object.entries(was).map(([n, v]) => [n, v[k]]));
  const neu = { art: teil.art, mitte: teil.art === "bogen" ? auf.ort : ort, drehung: teil.drehung ?? auf.drehung, ueber: wie?.ueber ?? 0,
    masse: wie?.masse ?? erste(teil.masse, 2), stile: wie?.stile ?? { ...teil.stile }, wahl: wie?.wahl ?? erste(teil.wahl, 0), eintrag: null };
  return { zustand: mit(zustand, [...zustand.deko, neu]), nummer: zustand.deko.length };
}

/** An arch stays on the road. */
const versetzt = (e, dx, dy, form) => {
  const ort = [e.mitte[0] + dx, e.mitte[1] + dy];
  return { ...e, mitte: e.art === "bogen" ? naechste(form.mitte, ort).ort : ort };
};

export const schiebe = (zustand, nummern, dx, dy, form) => aendere(zustand, nummern, (e) => versetzt(e, dx, dy, form));

/** felder: what is new in them; of masse, stile and wahl only the names that are given, and only where there are such. */
export function stelle(zustand, nummern, felder) {
  return aendere(zustand, nummern, (e) => {
    const neu = { ...e };
    for (const [k, v] of Object.entries(felder)) {
      neu[k] = typeof v === "object" ? { ...e[k], ...Object.fromEntries(Object.entries(v).filter(([n]) => n in e[k])) } : v;
    }
    return neu;
  });
}

/** To so many degrees; rasten: in steps of 15. */
export const drehe = (zustand, nummer, grad, rasten) => stelle(zustand, [nummer], { drehung: winkel(grad, rasten) });

/** Pulls an edge to a place; the one across from it stays. grenzen: {size: [least, most]} */
export function ziehe(zustand, nummer, seite, [x, y], grenzen) {
  const [u, v] = SEITEN[seite];
  return aendere(zustand, [nummer], (e) => {
    const mass = ZIEHBAR[e.art][u ? 0 : 1], [von, bis] = grenzen[mass], w = e.drehung * Math.PI / 180, dx = x - e.mitte[0], dy = y - e.mitte[1];
    const weg = u * (dx * Math.cos(w) + dy * Math.sin(w)) + v * (dy * Math.cos(w) - dx * Math.sin(w));
    const neu = Math.max(von, Math.min(bis, Math.round(weg * 100 + e.masse[mass] / 20) * 10)), um = (neu - e.masse[mass]) / 2000;
    return { ...e, masse: { ...e.masse, [mass]: neu }, mitte: ortVon(e, [u * um, v * um]) };
  });
}

/** Copies further along, clear of what they are copies of. */
export function verdopple(zustand, nummern, form) {
  const alle = zustand.deko, was = nummern.map((n) => alle[n]);
  if (!was.length) return { zustand, nummern };
  const drehung = was[0].art === "bogen" ? naechste(form.mitte, was[0].mitte).drehung : was[0].drehung;
  const weit = Math.max(ABSTAND, ...was.map((e) => lang(e) + 100)) / 1000, ziel = ortVon({ mitte: was[0].mitte, drehung }, [weit, 0]);
  const neu = was.map((e) => ({ ...versetzt(e, ziel[0] - was[0].mitte[0], ziel[1] - was[0].mitte[1], form), eintrag: null }));
  return { zustand: mit(zustand, [...alle, ...neu]), nummern: neu.map((_, i) => alle.length + i) };
}

export function loesche(zustand, nummern) {
  const weg = new Set(nummern);
  return weg.size ? mit(zustand, zustand.deko.filter((_, i) => !weg.has(i))) : zustand;
}

/** The outline of every part, moved to where the state has it now; one the server has not seen yet is a box. */
export function umrisse(form, zustand) {
  return zustand.deko.map((e, i) => {
    const alt = form.deko[i];
    if (!alt) {
      const [l, b] = (ZIEHBAR[e.art] ?? [null, null]).map((k) => (e.masse[k] ?? e.masse.groesse ?? 300) / 2000);
      return [[-l, -b], [l, -b], [l, b], [-l, b]].map((p) => ortVon(e, p));
    }
    if (e.art === "bogen") return alt.umriss;
    const w = (e.drehung - alt.drehung) * Math.PI / 180, c = Math.cos(w), s = Math.sin(w);
    return alt.umriss.map(([x, y]) => {
      const [u, v] = [x - alt.ort[0], y - alt.ort[1]];
      return [e.mitte[0] + u * c - v * s, e.mitte[1] + u * s + v * c];
    });
  });
}

/** Where it is taken to turn it, and to pull its edges. umkreis: how near a hit counts. An arch has neither. */
export function griffe(e, umkreis = 0.1) {
  if (e.art === "bogen") return {};
  const [l, b] = ZIEHBAR[e.art] ?? [null, null], a = lang(e) / 2000, aus = { dreh: ortVon(e, [a + 2.5 * umkreis, 0]) };
  for (const [seite, [u, v]] of Object.entries(SEITEN)) {
    const mass = e.masse[u ? l : b];
    if (mass && mass / 1000 >= 3 * umkreis) aus[seite] = ortVon(e, [u * mass / 2000, v * mass / 2000]);
  }
  return aus;
}

/** Which handle of the one chosen part the place hits. */
export function trifftGriff(zustand, x, y, umkreis, gewaehlt) {
  const nummer = gewaehlt.length === 1 ? gewaehlt[0] : -1, e = zustand.deko[nummer];
  const seite = e && Object.entries(griffe(e, umkreis)).find(([, o]) => Math.hypot(o[0] - x, o[1] - y) <= umkreis)?.[0];
  return !seite ? null : seite === "dreh" ? { art: "deko-dreh", nummer } : { art: "deko-kante", nummer, seite };
}

/** The part at a place, the later ones on top. boden: only the grounds, which lie under everything, or only the others. */
export function trifft(form, zustand, x, y, umkreis, boden) {
  const lagen = umrisse(form, zustand).map((ring, i) => ((zustand.deko[i].art === "boden") === boden ? lage(ring, x, y) : { innen: false, weit: Infinity }));
  const letzte = (gut) => lagen.findLastIndex(gut), innen = letzte((l) => l.innen);
  const nummer = innen >= 0 ? innen : letzte((l) => l.weit <= umkreis);
  return nummer < 0 ? null : { art: "deko", nummer, boden };
}

/** The styles of a state that are own pictures or textures of the game, each once. */
export function stile({ stuetzen = [], einstellungen: { boden = [], wand = [] }, hindernisse, deko }) {
  const belag = stuetzen.flatMap((p) => [p.belag?.boden, p.belag?.wand]).filter((s) => s && s !== GANZ);
  return [...new Set([...boden, ...wand, ...belag, ...hindernisse.map((h) => h.stil), ...deko.flatMap((e) => Object.values(e.stile))])].filter((s) => s && !istFarbe(s));
}
