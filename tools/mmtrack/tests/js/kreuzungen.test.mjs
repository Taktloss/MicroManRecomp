import test from "node:test";
import assert from "node:assert/strict";
import * as k from "../../editor/kreuzungen.js";

const nah = (a, b, wie = 1e-6) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) <= wie, `${a} / ${b}`));

/** Goes east through (10, 0), round, and south through it, 1 wide; the way south is at height 5, the other at 4. */
function form(mehr = {}) {
  const mitte = [[0, 0, 4], [8, 0, 4], [12, 0, 4], [20, 0, 4], [20, 10, 4], [10, 10, 5], [10, 2, 5], [10, -2, 5], [10, -10, 5], [0, -10, 4]];
  const neben = (seite) => mitte.map(([x, y, z], i) => (i < 4 ? [x, y + seite / 2, z] : i > 4 && i < 9 ? [x + seite / 2, y, z] : [x + seite / 2, y + seite / 2, z]));
  return { mitte, links: neben(1), rechts: neben(-1), hindernisse: [],
    kreuzungen: [{ nummer: 1, ort: [10, 0], oben: [6], unten: [1], luft: 1000, fehlt: 0 }], ...mehr };
}
const kasten = (x, y, unten, mehr = {}) => ({ ring: [[x - .1, y - .1], [x + .1, y - .1], [x + .1, y + .1], [x - .1, y + .1]], unten, oben: unten + .2, darunter: false, ebenen: 1, ...mehr });

test("trifftKreuzung nur, wo beide Straßen liegen", () => {
  assert.equal(k.trifftKreuzung(form(), 10.3, -0.3), 1);
  for (const [x, y] of [[11, 0], [10, 1], [3, 0], [16, 5]]) assert.equal(k.trifftKreuzung(form(), x, y), null);
  assert.equal(k.trifftKreuzung({ ...form(), kreuzungen: [] }, 10, 0), null);
  assert.equal(k.trifftKreuzung({ ...form(), links: [], rechts: [] }, 10, 0), null);
});

test("striche: auf beiden Straßen, mit der Höhe der anderen", () => {
  const [oben, unten] = k.striche(form());
  const weg = 8 + 4 + 8 + 10 + 10 + 8;                          // up to the piece above
  nah([oben.weg, oben.hoehe, oben.andere, oben.nummer], [weg + 2, 5, 4, 1]);
  nah([unten.weg, unten.hoehe, unten.andere, unten.nummer], [10, 4, 5, 1]);
  assert.deepEqual(k.striche({ ...form(), kreuzungen: [] }), []);
});

test("reihenfolge: was unter der Brücke steht, zuerst", () => {
  const hindernisse = [
    kasten(10, 0, 5, { ebenen: 2 }), kasten(10, 0, 4, { ebenen: 2, darunter: true }), kasten(3, 0, 4),
    kasten(9.5, 0, 4),                                          // only partly under it, so there is nothing to choose
    kasten(10, 1, 5)];
  assert.deepEqual(k.reihenfolge(form({ hindernisse })), { unten: [1, 3], oben: [0, 2, 4] });
  assert.deepEqual(k.reihenfolge(form({ hindernisse: hindernisse.slice(2), kreuzungen: [] })), { unten: [], oben: [0, 1, 2] });
  // both at the same height: only what was chosen counts
  const flach = form({ hindernisse: [kasten(10, 0, 4, { ebenen: 2 }), kasten(10, 0, 4, { ebenen: 2, darunter: true })] });
  flach.mitte = flach.mitte.map(([x, y]) => [x, y, 4]);
  assert.deepEqual(k.reihenfolge(flach), { unten: [1], oben: [0] });
});

test("kreuzungBei: die am nächsten liegende, nicht zu weit weg", () => {
  const f = form({ kreuzungen: [{ nummer: 1, ort: [3, 3] }, { nummer: 2, ort: [10, 0] }] });
  assert.equal(k.kreuzungBei(f, [9.8, 0.3]).nummer, 2);
  assert.equal(k.kreuzungBei(f, [20, 0]), null);
  assert.equal(k.kreuzungBei(f, null), null);
});
