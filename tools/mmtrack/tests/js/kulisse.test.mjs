import test from "node:test";
import assert from "node:assert/strict";
import { lies, vonOben, alsForm, alsRaum, Kulissenbild } from "../../editor/kulisse.js";
import { fahrt, aufBild, blickMatrix, strahl } from "../../editor/raum.js";

/** A triangle at a height, seen from above; umgedreht: from below. */
const flaeche = (z, umgedreht = false) => [[0, 0, z], ...(umgedreht ? [[4, 0, z], [0, 4, z]] : [[0, 4, z], [4, 0, z]])]
  .flatMap((p) => [...p, 1, 1, 1, 0, 0]);
const stueck = (stil, ...flaechen) => {
  const zahlen = new Float32Array(flaechen.flat());
  return { stil, halb: false, misch: 0, hoch: false, anzahl: zahlen.length / 8, zahlen: Buffer.from(zahlen.buffer).toString("base64") };
};
const kulisse = (...stuecke) => lies({ stuecke, texturen: [{ stil: "a", b: 1, h: 1 }] });
const UNTEN = [0, 0, -1];

test("trifft: die vordere von zwei Flächen", () => {
  const k = kulisse(stueck("a", flaeche(1)), stueck("b", flaeche(3), flaeche(2)));
  assert.deepEqual(k.trifft([1, 1, 9], UNTEN), { ort: [1, 1, 3], stil: "b" });
  assert.deepEqual(k.trifft([1, 1, 2.5], UNTEN).ort, [1, 1, 2]);
  assert.equal(k.trifft([1, 1, 1.5], UNTEN).stil, "a");
  assert.equal(k.trifft([3, 3, 9], UNTEN), null);
  assert.equal(k.trifft([1, 1, 0], UNTEN), null);
  const schraeg = k.trifft([1, 1, 9], [1, 0, -4]);
  assert.deepEqual(schraeg.ort.map((v) => Math.round(v * 1e6) / 1e6), [2.5, 1, 3]);
});

test("trifft: von hinten zeigt das Spiel eine Fläche nicht", () => {
  const k = kulisse(stueck("b", flaeche(3, true)), stueck("a", flaeche(1)));
  assert.equal(k.trifft([1, 1, 9], UNTEN).stil, "a");
  assert.equal(k.trifft([1, 1, 0], [0, 0, 1]).stil, "b");
});

test("grenzen", () => {
  assert.deepEqual(kulisse(stueck("a", flaeche(1)), stueck("b", flaeche(-3))).grenzen, [[0, 0, -3], [4, 4, 1]]);
  assert.equal(kulisse().grenzen, null);
  assert.equal(kulisse().texturen.get("a").b, 1);
});

test("vonOben: ein Ort liegt da, wo die Draufsicht ihn hat", () => {
  const [b, h, s, x, y] = [811, 603, 37.5, 12.25, -9.75], m = vonOben([x, y], s, b, h);
  for (const ort of [[12.25, -9.75, 0], [3, -20, 5], [20, -1, -30]]) {
    const hier = aufBild(m, ort, b, h), dort = [b / 2 + (ort[0] - x) * s, h / 2 - (ort[1] - y) * s];
    hier.forEach((v, i) => assert.ok(Math.abs(v - dort[i]) < 1e-3, `${hier} / ${dort}`));
  }
  const tiefe = (z) => m[10] * z + m[14];
  assert.ok(tiefe(5) < tiefe(1) && tiefe(32) > -1 && tiefe(-32) < 1);
});

test("alsForm: die Fahrlinie ist die Mitte", () => {
  const linie = [[0, 0, 1], [4, 0, 1], [4, 4, 1]];
  assert.deepEqual(alsForm({ art: "umbau", linie, mitte: [], breiten: [] }), { art: "umbau", linie, mitte: linie, breiten: [600, 600, 600] });
  const neu = { mitte: [[1, 1, 1]] };
  assert.equal(alsForm(neu), neu);
  assert.equal(alsForm(null), null);
});

test("fahrt: jede Stelle hat ihre Kamera", () => {
  const form = { mitte: [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]], start: null }, blicke = [[2, 3, 90], [2, 3, 90], [4, 5, 180], [2, 3, 170]];
  const auge = (anteil) => { const { ziel, auge: a } = fahrt(form, anteil, blicke); return a.map((v, i) => Math.round((v - ziel[i]) * 1e6) / 1e6 + 0); };
  assert.deepEqual(auge(0), [0, -2, 3]);
  assert.deepEqual(auge(0.125), [0, -2, 3]);
  assert.deepEqual(auge(0.5), [4, 0, 5]);
  const [x, , z] = auge(0.375);                                       // half way between the two
  assert.deepEqual([Math.round(x * 1e4), z], [Math.round(3 * Math.SQRT1_2 * 1e4), 4]);
  const drehe = fahrt({ ...form }, 0, [[1, 0, -170], [1, 0, 170], [1, 0, 170], [1, 0, 170]]), mitten = fahrt(form, 0.125, [[1, 0, -170], [1, 0, 170], [1, 0, 170], [1, 0, 170]]);
  assert.ok(drehe && Math.abs(mitten.auge[0] - mitten.ziel[0] - 1) < 1e-6);      // the short way round
});

test("strahl: der Weg zu dem, was man an einer Stelle sieht", () => {
  const auge = [3, -20, 9], ort = [5, -4, 1], [b, h] = [800, 500], m = blickMatrix(auge, [4, -6, 0], 0.8, b / h);
  const s = strahl(m, ...aufBild(m, ort, b, h), b, h), weg = ort.map((v, i) => v - auge[i]), k = Math.hypot(...weg) / Math.hypot(...s);
  s.forEach((v, i) => assert.ok(Math.abs(v * k - weg[i]) < 1e-6));
});

/** A graphics context that only counts what is made and thrown away. */
function zaehler() {
  const z = { createTexture: 0, deleteTexture: 0, mit: [] };
  return [z, new Proxy({}, { get: (_, name) => (/^[A-Z_0-9]+$/.test(name) ? name : (...a) => {
    if (name in z) z[name]++;
    if (name === "getUniformLocation") return a[1];
    if (name === "uniform1f" && a[0] === "mit") z.mit.push(a[1]);
    return {};
  }) })];
}

test("alsRaum: dasselbe bleibt, Neues behält seine Bilder auf der Karte, ohne Bild einfarbig", () => {
  const boden = stueck("bild:a", flaeche(0)), wand = stueck("bild:b", flaeche(1)), k = alsRaum([boden]);
  assert.equal(alsRaum([]), null);
  assert.equal(alsRaum([{ ...boden }], k), k);
  assert.ok(k.eigen && !alsRaum([stueck("raum:x", flaeche(0))]).eigen);
  const [z, gl] = zaehler(), b = new Kulissenbild(gl), punkte = Buffer.from([1, 2, 3, 4]).toString("base64");
  const bilder = { "bild:a": { b: 1, h: 1, punkte } }, bild = (s) => bilder[s];
  b.male(k, null, { bild });
  b.male(alsRaum([boden, wand], k), null, { bild });
  assert.deepEqual([z.createTexture, z.deleteTexture, z.mit], [1, 0, [1, 1, 0]]);
  b.male(alsRaum([wand]), null, { bild });
  assert.equal(z.deleteTexture, 1);
});
