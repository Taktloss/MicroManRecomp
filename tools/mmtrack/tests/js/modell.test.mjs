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

// ---- surfaces that change along the road

const mitBelag = (...belag) => einfrieren({ ...quadrat(), stuetzen: belag.map((b, i) => ({ ...punkt(8 + i, -8), ...(b ? { belag: b } : {}) })) });
const belaege = (zustand) => zustand.stuetzen.map((p) => p.belag ?? null);
/** What lies on every piece, named by its two ends. */
const lagen = (zustand, teil) => {
  const alle = zustand.stuetzen, letzter = alle.findLast((p) => p.belag?.[teil])?.belag[teil] ?? "strecke", aus = {};
  let jetzt = letzter;
  alle.forEach((p, i) => {
    jetzt = p.belag?.[teil] ?? jetzt;
    aus[[p.ort[0], alle[(i + 1) % alle.length].ort[0]].sort((a, b) => a - b)] = jetzt;
  });
  return aus;
};

test("setzeBelag: beim ersten Mal nur das gewählte Stück", () => {
  const eins = m.setzeBelag(mitBelag(null, null, null, null, null), [1, 2], "boden", "bild:a");
  assert.deepEqual(belaege(eins), [null, { boden: "bild:a" }, { boden: "bild:a" }, { boden: "strecke" }, null]);
  const wand = m.setzeBelag(eins, [4], "wand", "bild:b");
  assert.deepEqual(belaege(wand), [{ wand: "strecke" }, { boden: "bild:a" }, { boden: "bild:a" }, { boden: "strecke" }, { wand: "bild:b" }]);
  const zwei = m.setzeBelag(eins, [2], "boden", "bild:b");
  assert.deepEqual(belaege(zwei), [null, { boden: "bild:a" }, { boden: "bild:b" }, { boden: "strecke" }, null]);
});

test("setzeBelag: wegnehmen räumt auf", () => {
  const eins = m.setzeBelag(mitBelag(null, null, null, null), [1], "boden", "bild:a");
  assert.deepEqual(belaege(m.setzeBelag(eins, [1], "boden", null)), [null, null, null, null]);
  assert.ok(!("belag" in m.setzeBelag(eins, [1], "boden", null).stuetzen[1]));
  assert.deepEqual(belaege(m.setzeBelag(eins, [2], "boden", null)), [null, { boden: "bild:a" }, null, null]);
  const ganz = m.setzeBelag(mitBelag(null, null, null), [0, 1, 2], "boden", "bild:a");
  assert.deepEqual(belaege(ganz), [{ boden: "bild:a" }, { boden: "bild:a" }, { boden: "bild:a" }]);
});

test("belagBei nennt, was am Punkt gilt", () => {
  const s = mitBelag(null, { boden: "bild:a" }, null, { boden: "strecke", wand: "bild:w" });
  assert.deepEqual([0, 1, 2, 3].map((i) => m.belagBei(s, i, "boden")), ["strecke", "bild:a", "bild:a", "strecke"]);
  assert.deepEqual([0, 3].map((i) => m.belagBei(s, i, "wand")), ["bild:w", "bild:w"]);
  assert.equal(m.belagBei(mitBelag(null, null, null), 1, "wand"), "strecke");
});

test("umdrehen lässt jedes Stück, wie es ist", () => {
  for (const s of [mitBelag(null, { boden: "bild:a" }, null, { boden: "strecke", wand: "bild:w" }, { boden: "bild:b" }),
    mitBelag({ boden: "bild:a" }, null, null, null), mitBelag(null, null, { boden: "bild:a" }, { boden: "strecke" })]) {
    const um = m.umdrehen(s);
    for (const teil of ["boden", "wand"]) {
      assert.deepEqual(lagen(um, teil), lagen(s, teil));
      assert.deepEqual(lagen(m.umdrehen(um), teil), lagen(s, teil));
    }
  }
  assert.ok(m.umdrehen(mitBelag(null, null, null)).stuetzen.every((p) => !("belag" in p)));
});

test("loesche gibt den Belag weiter", () => {
  const s = mitBelag({ boden: "bild:a" }, null, { boden: "strecke", wand: "bild:w" }, null, { boden: "bild:b" });
  assert.deepEqual(belaege(m.loesche(s, [0])), [{ boden: "bild:a" }, { boden: "strecke", wand: "bild:w" }, null, { boden: "bild:b" }]);
  assert.deepEqual(belaege(m.loesche(s, [2])), [{ boden: "bild:a" }, null, { boden: "strecke", wand: "bild:w" }, { boden: "bild:b" }]);
  assert.deepEqual(belaege(m.loesche(s, [4])), [{ boden: "bild:a" }, null, { boden: "strecke", wand: "bild:w" }, null]);
  assert.deepEqual(belaege(m.loesche(s, [0, 1])), [{ boden: "strecke", wand: "bild:w" }, null, { boden: "bild:b" }]);
  assert.deepEqual(belaege(m.loesche(mitBelag(null, null, null, { wand: "bild:w" }), [3])), [{ wand: "bild:w" }, null, null]);
});

test("ein neuer Punkt ändert den Belag nicht", () => {
  const s = einfrieren({ ...quadrat(), stuetzen: quadrat().stuetzen.map((p, i) => (i === 1 ? { ...p, belag: { boden: "bild:a" } } : p)) });
  const neu = m.fuegeEin(s, 1, 0.5);
  assert.deepEqual(belaege(neu), [null, { boden: "bild:a" }, null, null, null]);
});

test("Umgebung: keine, Vorlage oder eigener Raum", () => {
  const raum = einfrieren({ boden: "bild:a", wand: [["bild:b"]], flecken: [[0, 0, 1, 1, "bild:a"]] });
  const s = einfrieren({ ...quadrat(), einstellungen: { breite: 1, raum: null, hintergrund: true } }), e = (z) => [z.einstellungen.raum, z.einstellungen.hintergrund, z.einstellungen.breite];
  assert.deepEqual(["nichts", "vorlage", "raum"].map((art) => e(m.setzeUmgebung(s, art, raum))), [[null, false, 1], [null, true, 1], [raum, false, 1]]);
  for (const art of ["nichts", "vorlage", "raum"]) assert.equal(m.umgebung(m.setzeUmgebung(s, art, raum).einstellungen), art);
  const da = einfrieren(m.setzeUmgebung(s, "raum", raum)), wand = (z) => z.einstellungen.raum.wand;
  assert.deepEqual(wand(m.setzeWand(da, "unten", 1, "bild:c")), [["bild:b", "bild:c"]]);
  assert.deepEqual(wand(m.setzeWand(da, "unten", 0, "bild:c")), [["bild:c"]]);
  assert.equal(m.setzeWand(da, "unten", 0, null), da);
  const hoch = einfrieren(m.setzeWand(da, "oben", 0, "bild:h"));
  assert.deepEqual(wand(hoch), [["bild:h"], ["bild:b"]]);
  assert.deepEqual(wand(m.setzeWand(hoch, "unten", 1, "bild:c")), [["bild:h"], ["bild:b", "bild:c"]]);
  assert.deepEqual(wand(m.setzeWand(hoch, "oben", 0, null)), [["bild:b"]]);
  let voll = da;
  for (let i = 1; i < 20; i++) voll = m.setzeWand(voll, "unten", i, "bild:c");
  assert.equal(wand(voll)[0].length, m.MOST_BILDER);
  assert.deepEqual(m.setzeRaum(m.setzeWand(hoch, "oben", 0, null), { tiefe: 9 }).einstellungen.raum, { ...raum, tiefe: 9 });
});

test("the shape of the road goes with the surfaces", () => {
  const pipe = m.halfpipe(50, 400);
  assert.equal(pipe, "halfpipe:50:400");
  assert.deepEqual(m.halfpipeAus(pipe), { winkel: 50, hoehe: 400 });
  for (const kein of ["strecke", "", null, undefined]) assert.equal(m.halfpipeAus(kein), null);
  const s = m.setzeBelag(mitBelag(null, null, null, null), [1, 2], "form", pipe);
  assert.deepEqual([0, 1, 2, 3].map((i) => m.belagBei(s, i, "form")), ["strecke", pipe, pipe, "strecke"]);
  assert.deepEqual(lagen(m.umdrehen(s), "form"), lagen(s, "form"));
});
