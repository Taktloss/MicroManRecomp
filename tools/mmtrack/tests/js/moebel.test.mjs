import test from "node:test";
import assert from "node:assert/strict";
import * as moebel from "../../editor/moebel.js";

// the road and the room of test_room.py: both have to put a piece at the same place
const form = { mitte: [[0, 0, 4], [9, 0, 3.5], [9, -7, 4]] };
const raum = { boden: "bild:gras", wand: [["bild:zaun"]] };
const stile = { vorn: "bild:gras", seite: "bild:zaun", oben: "bild:zaun" };
const stueck = (mehr) => ({ art: "kiste", form: "kasten", ort: [500, 300], hoehe: 0, masse: [1000, 600, 900], drehung: 0, stile, ...mehr });
const zustand = (liste, mehr = {}) => ({ einstellungen: { raum: { ...raum, moebel: liste, ...mehr } } });
const f = moebel.rahmen(zustand([]), form);

test("the room as room.bounds has it", () => {
  assert.deepEqual(f, { x0: -2600, y0: -2600, x1: -2600 + 7 * 2048, y1: -2600 + 6 * 2048, strasse: [0, 0, 9000, 7000], boden: 3.44 });
  assert.equal(moebel.rahmen({ einstellungen: { raum: null } }, form), null);
  assert.equal(moebel.rahmen(zustand([]), { mitte: [] }), null);
});

test("against each wall, and kept inside", () => {
  const { x0, y0, x1, y1 } = f, p = (mehr) => moebel.platz(stueck(mehr), f);
  assert.deepEqual([0, 1, 2, 3].map((drehung) => p({ drehung, wand: true }).slice(0, 4)),
    [[0, y0, 1000, y0 + 600], [x1 - 600, -200, x1, 800], [0, y1 - 600, 1000, y1], [x0, -200, x0 + 600, 800]]);
  assert.deepEqual(p({ ort: [32000, -32000] }), [x1 - 1000, y0, x1, y0 + 600, 0, 900]);
  assert.deepEqual(moebel.platz(stueck({ unter: true }), f, 2200), [-1100, -1100, 10100, 8100, 0, 2160]);
});

test("a click on a piece puts the new one on top of it", () => {
  const vorrat = { id: "kiste", form: "kasten", masse: [400, 400, 500], stile: { vorn: "a", seite: "b", oben: "b" } }, bild = { a: "bild:a", b: "bild:b" };
  const eins = moebel.setze(zustand([]), vorrat, [1, -2], f, bild);
  assert.deepEqual(moebel.alle(eins.zustand), [{ art: "kiste", form: "kasten", ort: [1000, 2000], hoehe: 0, masse: [400, 400, 500], drehung: 0, stile: { vorn: "bild:a", seite: "bild:b", oben: "bild:b" } }]);
  const zwei = moebel.setze(eins.zustand, vorrat, [1.1, -2.1], f, bild);
  assert.deepEqual([zwei.nummer, moebel.alle(zwei.zustand)[1].hoehe], [1, 500]);
  assert.equal(moebel.trifft(zwei.zustand, f, 1.1, -2.1), 1);
  assert.equal(moebel.trifft(zwei.zustand, f, 5, -5), null);
});

test("one for walls takes the nearest one, also when it is pulled", () => {
  const vorrat = { id: "schrank", form: "kasten", masse: [1000, 600, 900], wand: true, stile: {} };
  const { zustand: z } = moebel.setze(zustand([]), vorrat, [4, 2.5], f, {});
  assert.deepEqual([moebel.alle(z)[0].drehung, moebel.alle(z)[0].wand, moebel.alle(z)[0].hoehe], [0, true, 0]);
  const dort = moebel.schiebe(z, [0], 7.5, -5, f);
  assert.equal(moebel.alle(dort)[0].drehung, 1);
  assert.equal(moebel.alle(moebel.anWand(dort, [0], false, f))[0].wand, undefined);
});

test("moved, turned, changed, copied, deleted: a new state each time", () => {
  const z = zustand([stueck(), stueck({ form: "tisch", unter: true, stile: { seite: "x", oben: "x" } })]), alt = JSON.stringify(z);
  assert.deepEqual(moebel.alle(moebel.schiebe(z, [0, 1], 1, 0.5, f)).map((p) => p.ort), [[1500, -200], [500, 300]]);
  assert.equal(moebel.alle(moebel.drehe(moebel.drehe(z, [0]), [0]))[0].drehung, 2);
  const neu = moebel.alle(moebel.stelle(z, [0, 1], { masse: { 2: 50 }, stile: { vorn: "n" } }));
  assert.deepEqual([neu[0].masse, neu[0].stile.vorn, neu[1].stile], [[1000, 600, 50], "n", { seite: "x", oben: "x" }]);
  const kopie = moebel.verdopple(z, [0, 1]);
  assert.deepEqual([kopie.nummern, moebel.alle(kopie.zustand)[2].ort], [[2], [1700, 300]]);
  assert.equal(moebel.alle(moebel.loesche(z, [0])).length, 1);
  assert.equal(JSON.stringify(z), alt);
});

test("a table under the track lowers the floor", () => {
  const tisch = { id: "t", form: "tisch", masse: [4000, 3000, 2000], stile: { seite: "a", oben: "a" }, unter: true };
  const { zustand: z } = moebel.setze(zustand([]), tisch, [1, -1], f, { a: "bild:a" });
  assert.deepEqual([z.einstellungen.raum.tiefe, moebel.alle(z)[0].unter], [2200, true]);
});

test("the furniture of a ready-made room: rows in the middle of their walls, only what fits", () => {
  const vorrat = [{ id: "s", form: "kasten", masse: [4096, 600, 900], stile: {}, wand: true }, { id: "m", form: "kasten", masse: [300, 300, 300], stile: {} }];
  const aus = moebel.einrichtung({ reihen: { 0: ["s", "s"], 1: ["s", "s", "s", "s"] }, frei: [{ id: "m", ort: [0.5, 0.5], auf: true }] }, vorrat, f, {}, 2200);
  assert.deepEqual(aus.map((p) => p.drehung), [0, 0, 1, 1, 0]);
  const mitte = (f.x0 + f.x1) / 2;
  assert.deepEqual(aus.slice(0, 2).map((p) => p.ort[0]), [mitte - 2048, mitte + 2048]);
  assert.equal(aus[4].hoehe, 2160);
});

test("a file made by hand that is wrong shows nothing", () => {
  assert.deepEqual(moebel.kaesten(zustand([{}]), f), []);
  assert.equal(moebel.trifft(zustand([null]), f, 0, 0), null);
});

test("off the wall and back on it: a piece stays where it is", () => {
  const vorrat = [{ id: "s", form: "kasten", masse: [1001, 601, 900], stile: {}, wand: true }], ids = ["s"];
  const z = zustand(moebel.einrichtung({ reihen: { 0: ids, 1: ids, 2: ids, 3: ids } }, vorrat, f, {})), wo = (s) => moebel.alle(s).map((p) => moebel.platz(p, f));
  const frei = moebel.anWand(z, [0, 1, 2, 3], false, f);
  assert.deepEqual(wo(frei), wo(z));
  assert.deepEqual(moebel.alle(moebel.anWand(frei, [0, 1, 2, 3], true, f)), moebel.alle(z).map((p, i) => ({ ...moebel.alle(frei)[i], wand: true, drehung: p.drehung })));
});

test("without a room nothing happens", () => {
  const z = { einstellungen: {} };
  assert.equal(moebel.loesche(z, [0]), z);
  assert.equal(moebel.schiebe(z, [0], 1, 1, null), z);
  assert.deepEqual(moebel.verdopple(z, [0], null), { zustand: z, nummern: [0] });
  assert.deepEqual(moebel.alle({ einstellungen: { raum: { moebel: "x" } } }), []);
  assert.deepEqual(moebel.alle({ einstellungen: { raum: { moebel: [null] } } }), []);
});

test("what stands on the table under the track goes up and down with it", () => {
  const tisch = stueck({ form: "tisch", unter: true }), z = zustand([tisch, stueck({ hoehe: 2160 }), stueck({ hoehe: 3060 }), stueck({ hoehe: 300 })], { tiefe: 2200 });
  const tiefer = moebel.stelleTiefe(z, 1500);
  assert.deepEqual([tiefer.einstellungen.raum.tiefe, moebel.alle(tiefer).map((p) => p.hoehe)], [1500, [0, 1460, 2360, 300]]);
  assert.deepEqual(moebel.alle(moebel.stelleTiefe(zustand([stueck({ hoehe: 2160 })], { tiefe: 2200 }), 1500))[0].hoehe, 2160);
});

test("copies along a wall never lie in each other while there is room", () => {
  let z = zustand([stueck({ wand: true, masse: [2000, 600, 900] })]), nummern = [0];
  for (let i = 0; i < 6; i++) ({ zustand: z, nummern } = moebel.verdopple(z, nummern, f));
  const xs = moebel.alle(z).map((p) => moebel.platz(p, f)[0]).sort((a, b) => a - b);
  assert.equal(xs.length, 7);
  assert.ok(xs.every((x, i) => !i || x - xs[i - 1] >= 2000), xs.join());
  for (let i = 0; i < 30; i++) ({ zustand: z, nummern } = moebel.verdopple(z, nummern, f));
  assert.ok(moebel.alle(z).every((p) => p.ort[0] >= f.x0 && p.ort[0] <= f.x1));
});

test("put or pulled far outside: it stays in the room", () => {
  const vorrat = { id: "k", form: "kasten", masse: [400, 400, 500], stile: {} }, { zustand: z } = moebel.setze(zustand([]), vorrat, [58, 40], f, {});
  assert.deepEqual(moebel.alle(z)[0].ort, [f.x1, f.y0]);
  assert.deepEqual(moebel.alle(moebel.schiebe(z, [0], -90, -90, f))[0].ort, [f.x0, f.y1]);
});

test("there is one table under the track", () => {
  const tisch = { id: "t", form: "tisch", masse: [4000, 3000, 2000], stile: {}, unter: true }, { zustand: z } = moebel.setze(zustand([]), tisch, [1, -1], f, {});
  assert.deepEqual(moebel.setze(z, tisch, [1, -1], f, {}), { zustand: z, nummer: 0 });
});
