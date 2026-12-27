import test from "node:test";
import assert from "node:assert/strict";
import * as m from "../../editor/modell.js";

const punkt = (x, y, art = "AUTO", radius = 1) => ({
  ort: [x, y, 4], links: [x - 1, y, 4], rechts: [x + 1, y, 4], radius, art: [art, art],
});
const quadrat = (art) => ({
  stuetzen: [punkt(8, -8, art), punkt(16, -8, art, 2), punkt(16, -16, art), punkt(8, -16, art)],
  einstellungen: { breite: 800, boden: ["farbe:808080"] },
});
const einfrieren = (o) => { Object.values(o).forEach((v) => v && typeof v === "object" && einfrieren(v)); return Object.freeze(o); };
const z = (art) => einfrieren(quadrat(art));
const nah = (a, b, wie = 1e-9) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) <= wie, `${a} / ${b}`));

test("verschiebe nimmt die Griffe mit und lässt den Rest", () => {
  const vorher = z(), nachher = m.verschiebe(vorher, [1, 2], 0.5, -1);
  assert.deepEqual(nachher.stuetzen[1], { ...vorher.stuetzen[1], ort: [16.5, -9, 4], links: [15.5, -9, 4], rechts: [17.5, -9, 4] });
  assert.deepEqual(nachher.stuetzen[2].ort, [16.5, -17, 4]);
  assert.equal(nachher.stuetzen[0], vorher.stuetzen[0]);
  assert.equal(nachher.einstellungen, vorher.einstellungen);
});

test("setzeHoehe, setzeBreite", () => {
  const hoch = m.setzeHoehe(z(), [0], 6).stuetzen[0];
  assert.deepEqual([hoch.ort[2], hoch.links[2], hoch.rechts[2]], [6, 6, 6]);
  assert.equal(m.setzeBreite(z(), [0, 3], 1000).stuetzen[3].radius, 1.25);
  assert.equal(m.setzeBreite(z(), [0], 1000).stuetzen[1].radius, 2);
});

test("setzeArt", () => {
  assert.deepEqual(m.setzeArt(z(), 0, "ecke").stuetzen[0].art, ["VECTOR", "VECTOR"]);
  assert.deepEqual(m.setzeArt(z("FREE"), 0, "automatisch").stuetzen[0].art, ["AUTO", "AUTO"]);
  const ecke = z("VECTOR");
  const krumm = einfrieren({ ...ecke, stuetzen: [{ ...ecke.stuetzen[0], links: [8, -10, 4], rechts: [11, -8, 4] }, ...ecke.stuetzen.slice(1)] });
  const rund = m.setzeArt(krumm, 0, "rund").stuetzen[0];
  assert.deepEqual(rund.art, ["ALIGNED", "ALIGNED"]);
  const l = rund.links.map((v, i) => v - rund.ort[i]), r = rund.rechts.map((v, i) => v - rund.ort[i]);
  assert.ok(Math.abs(Math.hypot(...l) - 2) < 1e-9 && Math.abs(Math.hypot(...r) - 3) < 1e-9);
  assert.ok(Math.abs(l[0] * r[1] - l[1] * r[0]) < 1e-9 && l[0] * r[0] + l[1] * r[1] < 0);
  assert.equal(m.artVon(rund), "rund");
  assert.equal(m.artVon(z("VECTOR").stuetzen[0]), "ecke");
  assert.equal(m.artVon(z().stuetzen[0]), "automatisch");
});

test("zieheGriff dreht den anderen mit", () => {
  const p = m.zieheGriff(z(), 0, "rechts", [8, -5]).stuetzen[0];
  assert.deepEqual(p.art, ["ALIGNED", "ALIGNED"]);
  assert.deepEqual(p.rechts, [8, -5, 4]);
  nah(p.links, [8, -9, 4]);
  const frei = m.zieheGriff(z("FREE"), 0, "links", [5, 5, 5]).stuetzen[0];
  assert.deepEqual([frei.links, frei.rechts, frei.art], [[5, 5, 5], [9, -8, 4], ["FREE", "FREE"]]);
  assert.deepEqual(m.zieheGriff(z("VECTOR"), 0, "links", [5, 5]).stuetzen[0].art, ["FREE", "VECTOR"]);
  // on the point itself there is no direction: the other one stays
  assert.deepEqual(m.zieheGriff(z("ALIGNED"), 0, "links", [8, -8]).stuetzen[0].rechts, [9, -8, 4]);
});

test("fuegeEin lässt die Form", () => {
  for (const [stueck, t] of [[0, 0.5], [1, 0.3], [3, 0.8]]) {
    const alt = z(), neu = m.fuegeEin(alt, stueck, t);
    assert.equal(neu.stuetzen.length, 5);
    for (let i = 0; i <= 20; i++) {
      const u = i / 20;
      const [k, v] = u <= t ? [stueck, u / t] : [stueck + 1, (u - t) / (1 - t)];
      nah(m.ortAuf(neu, k, v), m.ortAuf(alt, stueck, u));
    }
  }
  const neu = m.fuegeEin(z(), 0, 0.5);
  assert.equal(neu.stuetzen[1].radius, 1.5);
  assert.deepEqual(neu.stuetzen.map((p) => p.art[0]), ["ALIGNED", "ALIGNED", "ALIGNED", "AUTO", "AUTO"]);
  assert.deepEqual(m.fuegeEin(z("VECTOR"), 0, 0.5).stuetzen[1].art, ["VECTOR", "VECTOR"]);
});

test("loesche lässt mindestens drei", () => {
  const alt = z(), drei = m.loesche(alt, [1]);
  assert.deepEqual(drei.stuetzen, [alt.stuetzen[0], alt.stuetzen[2], alt.stuetzen[3]]);
  assert.equal(m.loesche(drei, [0]), drei);
  assert.equal(m.loesche(alt, [0, 1]), alt);
});

test("umdrehen zweimal ist der Anfang", () => {
  const alt = z(), um = m.umdrehen(alt);
  assert.deepEqual(um.stuetzen.map((p) => p.ort), [0, 3, 2, 1].map((i) => alt.stuetzen[i].ort));
  assert.deepEqual(um.stuetzen[0].links, alt.stuetzen[0].rechts);
  assert.deepEqual(m.umdrehen(um), alt);
  const gemischt = einfrieren({ ...alt, stuetzen: [{ ...alt.stuetzen[0], art: ["FREE", "VECTOR"] }, ...alt.stuetzen.slice(1)] });
  assert.deepEqual(m.umdrehen(gemischt).stuetzen[0].art, ["VECTOR", "FREE"]);
});

test("trifft", () => {
  const ecke = [[8, -8], [16, -8], [16, -16], [8, -16]];
  const gerade = quadrat("VECTOR").stuetzen.map((p, i, alle) => {
    const v = alle[(i + 3) % 4].ort, n = alle[(i + 1) % 4].ort;
    return { ...p, radius: 1, links: p.ort.map((c, k) => c + (v[k] - c) / 3), rechts: p.ort.map((c, k) => c + (n[k] - c) / 3) };
  });
  const rand = (d) => [[8 - d, -8 + d, 4], [16 + d, -8 + d, 4], [16 + d, -16 - d, 4], [8 - d, -16 - d, 4]];
  const form = { stuetzen: gerade, mitte: ecke.map((p) => [...p, 4]), links: rand(0.4), rechts: rand(-0.4),
    breiten: [800, 800, 800, 800], stuetze: [0, 1, 2, 3] };
  assert.deepEqual(m.trifft(form, 16.05, -8.05, 0.2), { art: "punkt", nummer: 1 });
  assert.equal(m.trifft(form, 10.67, -8, 0.1).art, "strasse");
  assert.deepEqual(m.trifft(form, 10.67, -8, 0.1, [0]), { art: "griff", nummer: 0, seite: "rechts" });
  assert.deepEqual(m.trifft(form, 14, -7.6, 0.1), { art: "rand", seite: "links", nummer: 1 });
  const mitten = m.trifft(form, 16.2, -12, 0.1);
  assert.deepEqual([mitten.art, mitten.stueck], ["strasse", 1]);
  assert.ok(Math.abs(mitten.t - 0.5) < 0.01);
  assert.equal(m.trifft(form, 12, -12, 0.1), null);
  assert.equal(m.trifft({ ...form, mitte: [], links: [], rechts: [], breiten: [], stuetze: [] }, 12, -12, 0.1), null);
});

test("Verlauf", () => {
  const [a, b, c] = [z(), m.verschiebe(z(), [0], 1, 0), m.verschiebe(z(), [0], 2, 0)];
  const v = new m.Verlauf(a);
  assert.deepEqual([v.geaendert(), v.zurueck(), v.vor()], [false, null, null]);
  v.merke(b); v.merke(structuredClone(b)); v.merke(c);
  assert.ok(v.geaendert());
  assert.equal(v.zurueck(), b);
  assert.equal(v.zurueck(), a);
  assert.ok(!v.geaendert());
  assert.equal(v.vor(), b);
  v.gesichert();
  assert.ok(!v.geaendert());
  assert.equal(v.zurueck(), a);
  assert.ok(v.geaendert());
  v.merke(c);
  assert.equal(v.vor(), null);
  for (let i = 0; i < 300; i++) v.merke(m.verschiebe(a, [0], i + 5, 0));
  let n = 0;
  while (v.zurueck()) n++;
  assert.equal(n, 200);
});
