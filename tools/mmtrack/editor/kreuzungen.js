// Where the road leads over itself: what lies on top, what the mouse hits. The server says where that is (form.kreuzungen).

const NAH = 2;                      // units: so far a crossing may move and still be the chosen one
const BRUECKE = 0.1;                // how thick the way above is

const im = (ring, x, y) => {
  let innen = false;
  ring.forEach((a, i) => {
    const b = ring[(i + 1) % ring.length];
    if (a[1] > y !== b[1] > y && x < a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])) innen = !innen;
  });
  return innen;
};

/** The outline of a piece of the road. */
export function stueck(form, i) {
  const k = (i + 1) % form.mitte.length;
  return [form.links[i], form.links[k], form.rechts[k], form.rechts[i]];
}

const auf = (form, stuecke, x, y) => stuecke.find((i) => im(stueck(form, i), x, y));

/** The number of the crossing at a place: where both ways are. */
export function trifftKreuzung(form, x, y) {
  if (!form.links.length) return null;
  return form.kreuzungen.find((k) => auf(form, k.oben, x, y) !== undefined && auf(form, k.unten, x, y) !== undefined)?.nummer ?? null;
}

/** The crossing at a place that was one a moment ago: numbers and places change while one edits. */
export function kreuzungBei(form, ort) {
  if (!ort) return null;
  const weit = form.kreuzungen.map((k) => Math.hypot(k.ort[0] - ort[0], k.ort[1] - ort[1])), i = weit.indexOf(Math.min(...weit));
  return i >= 0 && weit[i] <= NAH ? form.kreuzungen[i] : null;
}

/** All pieces that lead over others. */
export const oben = (form) => new Set((form.kreuzungen ?? []).flatMap((k) => k.oben));

/** For the profile, for each way of every crossing: how far along the lap it is, how high, and how high the other one. */
export function striche(form) {
  const { mitte } = form, weg = [0];
  mitte.forEach((a, i) => { const b = mitte[(i + 1) % mitte.length]; weg.push(weg[i] + Math.hypot(b[0] - a[0], b[1] - a[1])); });
  return form.kreuzungen.flatMap(({ nummer, ort: [x, y], oben: o, unten: u }) => {
    const stellen = [o, u].map((stuecke) => {
      let best = { weit: Infinity };
      for (const i of stuecke) {
        const a = mitte[i], b = mitte[(i + 1) % mitte.length], w = [b[0] - a[0], b[1] - a[1]], lang = w[0] ** 2 + w[1] ** 2;
        const t = lang ? Math.max(0, Math.min(1, ((x - a[0]) * w[0] + (y - a[1]) * w[1]) / lang)) : 0;
        const weit = Math.hypot(a[0] + w[0] * t - x, a[1] + w[1] * t - y);
        if (weit < best.weit) best = { weit, weg: weg[i] + Math.sqrt(lang) * t, hoehe: a[2] + (b[2] - a[2]) * t };
      }
      return best;
    });
    return stellen.map((s, i) => ({ weg: s.weg, hoehe: s.hoehe, andere: stellen[1 - i].hoehe, nummer }));
  });
}

/** The obstacles {unten, oben}: those that stand under a bridge, and the rest. */
export function reihenfolge(form) {
  const aus = { unten: [], oben: [] }, drueber = form.links.length ? [...oben(form)] : [];
  form.hindernisse.forEach((h, n) => {
    let darunter = h.darunter && h.ebenen > 1;
    if (!darunter) {                                    // reaches under it: it stands lower than what is above it
      darunter = h.ring.some(([x, y]) => {
        const i = auf(form, drueber, x, y);
        return i !== undefined && Math.min(form.mitte[i][2], form.mitte[(i + 1) % form.mitte.length][2]) - h.unten > 3 * BRUECKE;
      });
    }
    aus[darunter ? "unten" : "oben"].push(n);
  });
  return aus;
}
