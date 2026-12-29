import test from "node:test";
import assert from "node:assert/strict";
import * as r from "../../editor/raum.js";

const nah = (a, b, wie = 1e-6) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) <= wie, `${a} / ${b}`));
const ecken = (f) => (f instanceof Map ? [...f.values()].flatMap(ecken) : Array.from({ length: f.length / 11 }, (_, i) => {
  const [ort, normale, farbe, uv] = [[0, 3], [3, 6], [6, 9], [9, 11]].map(([a, b]) => [...f.slice(i * 11 + a, i * 11 + b)]);
  return { ort, normale, farbe, uv };
}));
const MASSE = { boden: 0.256, wand: 1.024, hinten: 0.4, hintenhoch: 0.09 };
const schau = { boden: ["farbe:ff0000"], wand: ["bild:holz"], links: true, rechts: false };

/** A lap of four pieces with a wall inside, as the server gives it. */
function form(teilung = [0, 0, 0, 0]) {
  const ring = (d) => [[8 + d, -8 - d], [16 - d, -8 - d], [16 - d, -16 + d], [8 + d, -16 + d]];
  const hoch = ([x, y]) => [x, y, 4], [a, m, i, w] = [ring(0), ring(0.5), ring(1), ring(1.1)];
  return {
    links: i.map(hoch), rechts: a.map(hoch), mitte: m.map(hoch), breiten: [1000, 1000, 1000, 1000], teilung,
    waende: i.map((p, k) => [p, i[(k + 1) % 4], w[(k + 1) % 4], w[k]]), hoehen: i.map(() => [4, 4]), wandhoehen: i.map(() => [0.5, 0.5]),
    start: { ort: [12, -8.5, 4], richtung: [1, 0] },
  };
}

test("strasse: Zahl, Farben, Normalen", () => {
  const e = ecken(r.strasse(form(), schau, { "bild:holz": "#00ff00" }));
  const boden = e.filter((q) => q.farbe[0] === 1), wand = e.filter((q) => q.farbe[1] === 1);
  assert.deepEqual([boden.length, wand.length, e.length], [8 * 3, 4 * 10 * 3, 48 * 3]);
  boden.forEach((q) => nah(q.normale, [0, 0, 1]));
  assert.deepEqual([...new Set(wand.map((q) => q.ort[2]))].sort(), [4, 4.5]);
  assert.equal(wand.filter((q) => q.normale[2] > 0.99).length, 4 * 2 * 3);
  // sides look away from the middle of their wall
  const f = form();
  for (let k = 0; k < 4; k++) {
    const mitte = [0, 1].map((a) => f.waende[k].reduce((s, p) => s + p[a], 0) / 4);
    for (const q of wand.slice(k * 30, k * 30 + 30)) {
      if (q.normale[2] < 0.5) assert.ok((q.ort[0] - mitte[0]) * q.normale[0] + (q.ort[1] - mitte[1]) * q.normale[1] > 0);
    }
  }
});

test("strasse: die Teilung legt die Diagonale", () => {
  const orte = (t) => { const e = ecken(r.strasse(form([t, 0, 0, 0]), schau, {})).slice(0, 6).map((q) => q.ort.join()); return e.filter((o, i) => e.indexOf(o) !== i).sort(); };
  const f = form(), [a, b, c, d] = [f.links[0], f.links[1], f.rechts[1], f.rechts[0]].map((o) => o.join());
  assert.deepEqual(orte(1), [a, c].sort());
  assert.deepEqual(orte(2), [b, d].sort());
});

test("strasse: die Wände steigen mit der Straße, ohne Stufen", () => {
  const f = form();
  f.hoehen[1] = [4, 5]; f.hoehen[2] = [5, 4];
  const wand = ecken(r.strasse(f, schau, {})).filter((q) => q.farbe[0] !== 1).map((q) => q.ort);
  for (const [k, z] of [[1, 4], [2, 5], [3, 4]]) {    // both walls that meet at a cross-section are as high there
    const da = wand.filter((o) => Math.abs(o[0] - f.waende[k][0][0]) + Math.abs(o[1] - f.waende[k][0][1]) < 1e-5).map((o) => o[2]);
    assert.deepEqual([...new Set(da)].sort(), [z, z + 0.5]);
  }
});

test("strasse: ohne Farbe grau im Wechsel, ohne Rand ein Band, gleiche Orte ohne NaN", () => {
  const grau = ecken(r.strasse(form(), { boden: ["textur"], wand: ["farbe:112233"] }, {}).get("textur"));
  nah(grau[0].farbe, [0x8a / 255, 0x8a / 255, 0x8a / 255]);
  nah(grau[6].farbe, [0x9b / 255, 0x9b / 255, 0x9b / 255]);
  const leer = { ...form(), links: [], rechts: [], waende: [], hoehen: [], teilung: [] };
  const band = ecken(r.strasse(leer, schau, {}));
  assert.equal(band.length, 24);
  nah([Math.max(...band.slice(0, 6).map((q) => q.ort[1])) - Math.min(...band.slice(0, 6).map((q) => q.ort[1]))], [1]);
  for (const mitte of [[], [[9, -9, 4]], Array(4).fill([9, -9, 4])]) {
    assert.ok([...r.strasse({ ...leer, mitte }, schau, {}).values()].every((f) => f.every(Number.isFinite)));
  }
  const platt = { ...form(), links: form().rechts };
  assert.ok([...r.strasse(platt, schau, {}).values()].every((f) => f.every(Number.isFinite)));
});

test("koerper und matte", () => {
  const k = ecken(r.koerper([{ ring: [[1, -1], [2, -1], [2, -2], [1, -2]], unten: 0, oben: 1 }, { flaeche: [[0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]] }]));
  assert.equal(k.length, (2 + 8 + 2) * 3);
  assert.equal(r.koerper([]).length, 0);
  // an L: its top does not cover the notch
  const l = ecken(r.koerper([{ ring: [[0, 0], [2, 0], [2, 1], [1, 1], [1, 2], [0, 2]], unten: 0, oben: 1 }])).filter((q) => q.normale[2] > 0.5);
  let flaeche = 0;
  for (let i = 0; i < l.length; i += 3) { const [a, b, c] = l.slice(i, i + 3).map((q) => q.ort); flaeche += Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2; }
  nah([flaeche], [3]);
  const f = form();
  f.mitte[2][2] = 1;
  f.deko = [];
  nah([r.matte(f).z], [0.8]);
  f.deko = [{ flaechen: [{ v: [[1, -1, 0.4], [2, -1, 3], [2, -2, 3]] }] }];
  nah([r.matte(f).z], [0.2]);
});

test("Kamera: einpassen", () => {
  const orte = [[1, -1, 0], [31, -1, 0], [31, -31, 8], [1, -31, 0], [16, -16, 12]];
  for (const [b, h] of [[400, 800], [1600, 800]]) {
    for (const neigung of [0.1, 0.9, 1.5]) {
      const k = new r.Kamera();
      k.neigung = neigung;
      k.einpassen(orte, b / h);
      const bild = orte.map((o) => r.aufBild(k.matrix(b / h), o, b, h));
      bild.forEach(([x, y]) => assert.ok(x >= 0 && x <= b && y >= 0 && y <= h, `${x} ${y}`));
      const breit = Math.max(...bild.map((p) => p[0])) - Math.min(...bild.map((p) => p[0])), hoch = Math.max(...bild.map((p) => p[1])) - Math.min(...bild.map((p) => p[1]));
      assert.ok(breit > b / 3 || hoch > h / 3);
    }
  }
  const k = new r.Kamera();
  k.einpassen([], 1);
  k.einpassen([[3, -3, 1]], 1);
  assert.ok(k.matrix(1).every(Number.isFinite));
});

test("Kamera: drehen, schieben, zoomen", () => {
  const k = new r.Kamera(), b = 800, h = 600, s = b / h;
  k.einpassen([[1, -1, 0], [31, -31, 4]], s);
  const wo = (o) => r.aufBild(k.matrix(s), o, b, h), ort = [20, -9, 2], vor = wo(ort);
  k.zoome(0.5, ort);
  nah(wo(ort), vor, 1);
  k.zoome(1e-9, ort);
  assert.ok(k.abstand >= 0.5);
  k.zoome(1e9, ort);
  assert.ok(k.abstand <= 120);
  k.drehe(0, 1e6);
  assert.ok(k.neigung <= 89 * Math.PI / 180 + 1e-9);
  k.drehe(0, -1e6);
  assert.ok(k.neigung >= 5 * Math.PI / 180 - 1e-9 && k.auge()[2] > k.ziel[2]);
  k.neigung = 1;
  k.abstand = 20;
  const m = wo(k.ziel), alt = [...k.ziel];
  nah(m, [400, 300]);
  k.schiebe(30, 12, h);
  nah(wo(alt), [430, 312], 3);
});

test("Kamera: von Norden gesehen liegt Osten links", () => {
  const k = new r.Kamera();
  Object.assign(k, { ziel: [0, 0, 0], drehung: Math.PI / 2, neigung: 1, abstand: 10 });      // looks to the north
  const wo = (o) => r.aufBild(k.matrix(1), o, 100, 100);
  assert.ok(wo([1, 0, 0])[0] > 50 && wo([0, 1, 0])[1] < 50 && wo([0, 0, 1])[1] < 50);
  k.drehung = -Math.PI / 2;
  assert.ok(wo([1, 0, 0])[0] < 50);
  assert.equal(wo([0, 100, 0]), null);
});

test("Kamera: ort unter dem Zeiger, treffer", () => {
  const k = new r.Kamera(), b = 800, h = 600, m = () => k.matrix(b / h);
  Object.assign(k, { ziel: [10, -10, 2], drehung: 1, neigung: 0.8, abstand: 15 });
  const [x, y] = r.aufBild(m(), [12, -9, 2], b, h);
  nah(k.ort(x, y, b, h), [12, -9, 2], 1e-4);
  k.neigung = 0.1;
  assert.ok(k.ort(400, 0, b, h).every(Number.isFinite));            // over the horizon
  k.neigung = 0.8;
  const auge = k.auge(), hinten = k.ziel, vorn = hinten.map((v, i) => (v + auge[i]) / 2);
  assert.equal(r.treffer(m(), [hinten, vorn, [30, -30, 0]], 400, 300, b, h, 9), 1);
  assert.equal(r.treffer(m(), [hinten], 420, 300, b, h, 9), null);
  assert.equal(r.treffer(m(), [], 420, 300, b, h, 9), null);
});

test("startlinie liegt quer auf der Straße, der Pfeil zeigt voraus; teile", () => {
  const f = form();
  f.mitte[1][2] = 5;                                 // uphill to the east
  const e = ecken(r.startlinie(f)), xs = e.slice(0, 6).map((q) => q.ort[0]), ys = e.slice(0, 6).map((q) => q.ort[1]);
  nah([(Math.min(...xs) + Math.max(...xs)) / 2, Math.min(...ys), Math.max(...ys)], [12, -9, -8], 1e-5);
  assert.ok(Math.max(...e.slice(0, 6).map((q) => q.ort[2])) > Math.min(...e.slice(0, 6).map((q) => q.ort[2])) + 0.01);
  assert.ok(Math.max(...e.slice(6).map((q) => q.ort[0])) > 12.5 && Math.min(...e.slice(6).map((q) => q.ort[0])) > 12);
  const w = form();                                  // up to a wall that stands behind the edge
  [w.links, w.rechts] = [w.rechts.map(([x, y, z]) => [x, y + 0.06, z]), w.links];
  nah([Math.max(...ecken(r.startlinie(w)).slice(0, 6).map((q) => q.ort[1]))], [Math.max(...ys) + 0.06], 1e-5);
  assert.equal(r.startlinie({ ...f, start: null }).length, 0);
  assert.ok(r.startlinie({ ...f, mitte: Array(4).fill([9, -9, 4]) }).every(Number.isFinite));
  assert.equal(ecken(r.teile([[1, -1, 4], [2, -2, 4]])).length, 2 * 8 * 3);
});

test("hoeheBei nimmt den nächsten Querschnitt", () => {
  const f = form();
  f.mitte[2][2] = 7;
  assert.deepEqual(r.hoeheBei(f, [15, -15]), [15, -15, 7]);
});

test("band: ein Streifen entlang einer geschlossenen Linie", () => {
  const e = ecken(r.band([[0, 0, 1], [4, 0, 1], [4, 3, 2], [4, 3, 2]], 0.2, "#ffffff"));
  assert.equal(e.length, 3 * 6);                     // the piece without a length is left out
  nah([Math.min(...e.slice(0, 6).map((q) => q.ort[1])), Math.max(...e.slice(0, 6).map((q) => q.ort[1]))], [-0.1, 0.1]);
  assert.equal(r.band([], 0.2, "#ffffff").length, 0);
});

const SPIEL = [2.457, 3.686, 45];

test("fahrt: ab der Startlinie, mit festem Versatz, ohne Sprung", () => {
  const f = form();
  f.mitte[2][2] = 6;                                 // a hill
  const bei = (a) => r.fahrt(f, a, SPIEL);
  nah(bei(0).ziel, [12, -8.5, 4]);
  assert.ok(bei(0.01).ziel[0] > 12);
  nah(bei(1).ziel, bei(0).ziel);
  const lang = r.runde(f.mitte), hoehen = [];
  for (let i = 0; i < 1000; i++) {
    const { auge, ziel } = bei(i / 1000), n = bei((i + 1) / 1000).ziel;
    nah(auge.map((v, k) => v - ziel[k]), [-1.7373614, -1.7373614, 3.686], 1e-5);
    assert.ok(Math.hypot(...n.map((v, k) => v - ziel[k])) < lang / 1000 + 1e-9);
    hoehen.push(ziel[2]);
  }
  assert.ok(Math.max(...hoehen) > 5.9 && Math.min(...hoehen) === 4);
  f.start.richtung = [-1, 0];                        // the other way round
  assert.ok(r.fahrt(f, 0.01, SPIEL).ziel[0] < 12);
});

test("fahrt: ohne Start, ohne Länge, ohne Straße", () => {
  nah(r.fahrt({ ...form(), start: null }, 0, SPIEL).ziel, form().mitte[0]);
  const platt = { ...form(), mitte: Array(4).fill([9, -9, 4]) };
  for (const a of [0, 0.5, 1]) assert.ok(Object.values(r.fahrt(platt, a, SPIEL)).flat().every(Number.isFinite));
  assert.equal(r.fahrt({ ...form(), mitte: [] }, 0.5, SPIEL), null);
});

test("winkel: nie weniger als das Bild des Spiels", () => {
  const breit = (s) => Math.tan(r.winkel(s) / 2) * s, grad = Math.PI / 180;
  nah([r.winkel(4 / 3), r.winkel(2)], [28.07 * grad, 28.07 * grad], 1e-9);
  nah([breit(0.8)], [breit(4 / 3)], 1e-9);
});

const MIT = { deko: [], hindernisse: [{ ring: [[11, -9], [13, -9], [13, -8], [11, -8]], unten: 4, oben: 5 }, { ring: [[11, -8], [13, -8], [12, -7]], unten: 4, oben: 6 }] };
const zwei = (...mehr) => ({ deko: [], hindernisse: [{ stil: "farbe:ff0000", eintrag: null, ...mehr[0] }, { stil: null, eintrag: null, ...mehr[1] }] });

test("hindernisse: ihr Umriss von unten bis oben, in ihrer Farbe", () => {
  const e = ecken(r.hindernisse(MIT, zwei()));
  assert.equal(e.length, 3 * (2 + 8 + 1 + 6));
  const erstes = e.slice(0, 30);
  for (const [k, soll] of [[0, [11, 13]], [1, [-9, -8]], [2, [4, 5]]]) nah([Math.min(...erstes.map((q) => q.ort[k])), Math.max(...erstes.map((q) => q.ort[k]))], soll);
  assert.ok(erstes.slice(0, 6).every((q) => q.ort[2] === 5 && q.normale[2] === 1));
  nah(erstes[0].farbe, [1, 0, 0]);
  nah(e[30].farbe, [160 / 255, 160 / 255, 160 / 255], 1e-6);
  assert.equal(ecken(r.hindernisse(MIT, zwei({}, { eintrag: { visible: false } }))).length, 30);
  assert.equal(ecken(r.hindernisse(MIT, { hindernisse: [] })).length, 0);         // the form is still that of before
  assert.equal(r.kanten(MIT, [0, 7]).length, 3 * 2 * 12);
});

test("trifftDing: das vordere, sonst nichts", () => {
  const m = r.blickMatrix([12, -20, 10], [12, -8, 4], Math.PI / 4, 1), bei = (o) => r.trifftDing(m, MIT, zwei(), ...r.aufBild(m, o, 600, 600), 600, 600)?.nummer ?? null;
  assert.deepEqual([bei([12, -8.5, 5]), bei([12, -7.7, 6]), bei([12, -9, 4.5]), bei([15, -8, 4])], [0, 1, 0, null]);
});

test("strasse: eine Brücke hat eine Unterseite und Kanten", () => {
  const f = form(), ohne = ecken(r.strasse(f, schau, {}));
  const mit = ecken(r.strasse({ ...f, kreuzungen: [{ oben: [1], unten: [3] }] }, schau, {})).slice();
  const dazu = mit.filter((q) => q.normale[2] < -0.9);
  assert.equal(dazu.length, 2 * 3);
  dazu.forEach((q) => assert.ok(Math.abs(q.ort[2] - 3.9) < 1e-6));
  const orte = new Set(dazu.map((q) => q.ort.slice(0, 2).join()));
  assert.deepEqual(orte, new Set([f.links[1], f.links[2], f.rechts[2], f.rechts[1]].map((o) => o.slice(0, 2).join())));
  assert.equal(mit.length - ohne.length, (2 + 4 * 2) * 3);          // below, and four edges 100 high
  assert.deepEqual(ecken(r.strasse({ ...f, kreuzungen: [] }, schau, {})).length, ohne.length);
});

test("strasse: einfarbig nur eine Gruppe, mit Bildern je Stil eine", () => {
  const glatt = r.strasse(form(), { ...schau, wand: ["farbe:112233"] }, {}, MASSE);
  assert.deepEqual([...glatt.keys()], [""]);
  const g = r.strasse(form(), { ...schau, wand: ["bild:ziegel"] }, { "bild:ziegel": "#804020" }, MASSE), ziegel = ecken(g.get("bild:ziegel"));
  assert.deepEqual([[...g.keys()], ziegel.length, ecken(g).length], [["", "bild:ziegel"], 4 * 3 * 6, ecken(glatt).length]);
  nah(ziegel[0].farbe, [128 / 255, 64 / 255, 32 / 255], 1e-6);
  // every side shows the picture once, its lower edge below, not mirrored: seen from outside u runs to the right
  for (let k = 0; k < ziegel.length; k += 6) {
    const f = ziegel.slice(k, k + 6), us = f.map((q) => q.uv[0]);
    assert.deepEqual([Math.min(...us), Math.max(...us)], [0, 1]);
    if (f[0].normale[2] > 0.5) continue;
    f.forEach((q) => assert.equal(q.uv[1], q.ort[2] > 4.4 ? 0 : 1));
    const [l, d] = [f.find((q) => q.uv[0] === 0), f.find((q) => q.uv[0] === 1)], n = f[0].normale;
    assert.ok((d.ort[0] - l.ort[0]) * -n[1] + (d.ort[1] - l.ort[1]) * n[0] > 0);
  }
});

test("strasse: feine Kacheln nur an der Wandseite, die die Kamera des Spiels sieht", () => {
  // it looks towards +x and +y of the page (base._faces_camera), so it sees what looks towards -x or -y
  for (const [[x, y], links, rechts] of [[[1, 0], true, false], [[0, 1], false, true], [[-1, 0], false, true], [[0, -1], true, false]]) {
    for (const [seite, sieht] of [[1, links], [-1, rechts]]) {
      const quer = [-y * seite, x * seite], ort = (l, q) => [10 + x * l + quer[0] * q, -10 + y * l + quer[1] * q];
      const nah_ = [ort(0, 0.5), ort(1, 0.5)], fern = [ort(1, 0.6), ort(0, 0.6)];
      const f = { ...form(), waende: [seite > 0 ? [...nah_, ...fern] : [fern[1], fern[0], nah_[1], nah_[0]]], hoehen: [[4, 4]], wandhoehen: [[0.35, 0.35]] };
      const e = ecken(r.strasse(f, { ...schau, wand: ["0008_1"], links: seite > 0, rechts: seite < 0 }, {}, MASSE).get("0008_1"));
      const innen = e.filter((q) => q.normale[0] * quer[0] + q.normale[1] * quer[1] < -0.9), max = (l, k) => Math.max(...l.map((q) => q.uv[k]));
      assert.deepEqual([max(innen, 0), max(innen, 1)], sieht ? [3, 4] : [1, 1], `${[x, y]} ${seite}`);
    }
  }
});

test("strasse: ein eigenes Bild einmal je Stück, eine Textur je Kachel, beide in Fahrtrichtung", () => {
  const bei = (stil) => ecken(r.strasse(form([1, 0, 0, 0]), { ...schau, boden: [stil, "farbe:000000"] }, {}, MASSE).get(stil));
  const f = form(), [a, b, d] = [f.links[0], f.links[1], f.rechts[0]];
  for (const [stil, laengs, quer] of [["bild:x", 1, 1], ["0008_1", 32, 6]]) {
    const e = bei(stil), uv = (o) => e.find((q) => Math.hypot(q.ort[0] - o[0], q.ort[1] - o[1]) < 1e-5).uv;
    assert.deepEqual([uv(a), uv(d), uv(b)], [[0, laengs], [quer, laengs], [0, 0]]);
    e.forEach((q) => assert.ok(Math.abs(q.ort[2] - 4) < 1e-6 && q.normale[2] === 1));
  }
});

test("hindernisse: Bilder in Stücken wie im Spiel", () => {
  const z = zwei({ stil: "bild:x" }), e = ecken(r.hindernisse(MIT, z, {}, MASSE).get("bild:x")), seiten = e.filter((q) => q.normale[2] === 0);
  assert.equal(seiten.length, (2 + 1 + 2 + 1) * 6);                 // 2 wide: two pieces of 1024 and what is left of them
  seiten.forEach((q) => assert.equal(q.uv[1], q.ort[2] === 5 ? 0 : 1));
  const vorn = seiten.filter((q) => q.normale[1] < -0.9);
  nah([Math.max(...vorn.filter((q) => q.ort[0] < 11 + 1e-6).map((q) => q.uv[0])), Math.max(...vorn.map((q) => q.uv[0]))], [0, 1], 1e-6);
  let deckel = 0;
  const oben = e.filter((q) => q.normale[2] === 1);
  for (let i = 0; i < oben.length; i += 3) { const [a, b, c] = oben.slice(i, i + 3).map((q) => q.ort); deckel += Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2; }
  nah([deckel], [2], 1e-5);
  const klein = ecken(r.hindernisse(MIT, z, {}, MASSE, () => ({ groesse: [0.5, 0.5], ecken: [[1, 1], [0, 1], [1, 0], [0, 0]] })).get("bild:x")).filter((q) => q.normale[2] === 0);
  assert.equal(klein.length, (4 + 2 + 4 + 2) * 2 * 6);
});

const HAUS = { ...form(), hindernisse: [], deko: [
  { ort: [9, -9, 4], flaechen: [{ v: [[9, -9, 4], [10, -9, 4], [10, -9, 5], [9, -9, 5]], stil: "bild:x", uv: [[0, 0.5], [0.25, 0.5], [0.25, 0], [0, 0]] }, { v: [[9, -9, 5], [10, -9, 5], [10, -8, 5]], stil: "farbe:ff0000", uv: null }] },
  { ort: [12, -12, 3], flaechen: [{ v: [[2, -20, 3], [22, -20, 3], [22, -4, 3], [2, -4, 3]], stil: "bild:gras", uv: null }] }] };
const TEILE = { hindernisse: [], deko: [{ art: "haus" }, { art: "boden" }] };

test("schmuck: jede Fläche mit ihrem Bild und dessen Stelle", () => {
  const g = r.schmuck(HAUS, TEILE, {});
  assert.deepEqual([...g].map(([s, f]) => [s, f.length / 33]), [["", 1], ["bild:x", 2], ["bild:gras", 2]]);
  assert.deepEqual(ecken(g.get("bild:x")).map((q) => q.uv), [[0, 0.5], [0.25, 0.5], [0, 0], [0.25, 0.5], [0.25, 0], [0, 0]]);
  assert.deepEqual(ecken(g.get("bild:gras"))[4].uv, [1, 1]);
  assert.equal(ecken(r.schmuck(HAUS, { deko: [] }, {})).length, 0);
  assert.equal(r.dekoKanten(HAUS, [0, 7]).length, (4 + 3) * 6);
});

test("trifftDing: Deko, und den Boden nur neben der Straße", () => {
  const m = r.blickMatrix([12, -30, 14], [12, -12, 3], Math.PI / 3, 1), bei = (o) => r.trifftDing(m, HAUS, TEILE, ...r.aufBild(m, o, 600, 600), 600, 600);
  assert.deepEqual([bei([9.5, -9, 4.5]), bei([12, -12, 3]), bei(HAUS.mitte[2]), bei([12, -28, 3])], [{ art: "deko", nummer: 0 }, { art: "deko", nummer: 1 }, null, null]);
});

test("jedes Stück der Straße hat seinen eigenen Belag", () => {
  const boden = ["bild:holz", "farbe:000000", "farbe:000000", "farbe:000000"];
  const g = r.strasse(form(), { ...schau, boden, wand: ["farbe:112233"] }, { "bild:holz": "#00ff00" }, MASSE);
  assert.ok(ecken(g.get("bild:holz")).length > 0);
  assert.deepEqual(ecken(g.get("bild:holz")).length, ecken(r.strasse(form(), { ...schau, boden: ["bild:holz"], wand: ["farbe:112233"] }, {}, MASSE).get("bild:holz")).length / 4);
});

test("strasse: a piece of a half pipe goes up at the sides, with the picture once across all of it", () => {
  const f = form(), quer = (k) => [0, 0, 1, 1].map((hoch, n) => [0, 1].map((a) => f.links[k][a] + (f.rechts[k][a] - f.links[k][a]) * [0, 0.3, 0.7, 1][n]).concat(4 + (n % 3 ? 0 : 0.5)));
  f.quer = { 0: [quer(0), quer(1)] };
  const glatt = ecken(r.strasse(f, { ...schau, links: true, rechts: true }, {})).filter((q) => q.farbe[0] === 1 && q.farbe[1] === 0);
  assert.equal(glatt.filter((q) => Math.abs(q.ort[2] - 4.5) < 1e-6).length > 0, true);
  assert.ok(glatt.every((q) => q.normale[2] > 0));
  const bild = ecken(r.strasse(f, { ...schau, boden: ["bild:weg"] }, {}, MASSE).get("bild:weg")).filter((q) => q.normale[2] > 0.1);
  const [u] = [bild.map((q) => q.uv[0])];
  assert.deepEqual([Math.min(...u), Math.max(...u)], [0, 1]);
  const an = (o) => bild.filter((q) => Math.hypot(...q.ort.map((v, a) => v - o[a])) < 1e-5).map((q) => q.uv[0]);
  nah([Math.max(...an(quer(0)[1]))], [0.3], 0.01);
});
