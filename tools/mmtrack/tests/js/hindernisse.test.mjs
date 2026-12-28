import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as h from "../../editor/hindernisse.js";

const einfrieren = (o) => { Object.values(o).forEach((v) => v && typeof v === "object" && einfrieren(v)); return Object.freeze(o); };
const kasten = (mehr = {}) => ({ mitte: [12, -24], drehung: 0, breite: 200, laenge: 400, form: null, hoehe: 200, stil: null, eintrag: null, ...mehr });
const z = (...liste) => einfrieren({ stuetzen: [], einstellungen: {}, hindernisse: liste });
const nah = (a, b, wie = 1e-9) => { assert.equal(a.length, b.length); a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) <= wie, `${a} / ${b}`)); };
const DREIECK = [[-0.1, -0.1], [0.1, -0.1], [0, 0.1]];

test("umriss wie der Server", () => {
  const faelle = JSON.parse(readFileSync(new URL("../umrisse.json", import.meta.url)));
  assert.equal(faelle.length, 5);
  for (const { hindernis, ring } of faelle) h.umriss(hindernis).forEach((p, i) => nah(p, ring[i], 0.001));
});

test("setze richtet nach der Straße aus und nimmt die letzte Farbe", () => {
  const form = { mitte: [[0, 0], [10, 0], [10, 10], [0, 10]] };
  const eins = h.setze(z(), form, [4, 0.3]);
  assert.equal(eins.nummer, 0);
  assert.deepEqual(eins.zustand.hindernisse[0], { mitte: [4, 0.3], drehung: 0, breite: 200, laenge: 200, form: null, hoehe: 200, stil: "farbe:2f6fd0", eintrag: null });
  const zwei = h.setze(z(kasten({ stil: "farbe:102030" }), kasten({ stil: "disc:3" })), form, [10.2, 5]);
  assert.deepEqual([zwei.nummer, zwei.zustand.hindernisse[2].drehung, zwei.zustand.hindernisse[2].stil], [2, 90, "farbe:102030"]);
});

test("fuerDieLinie: worauf es steht, zählt; die Farbe nicht", () => {
  const wert = (mehr) => JSON.stringify(h.fuerDieLinie(kasten(mehr)));
  assert.equal(wert({}), wert({ unten: null, stil: "farbe:102030" }));
  assert.equal(new Set([wert({}), wert({ unten: false }), wert({ unten: true }), wert({ hoehe: 300 })]).size, 4);
});

test("schiebe, stelle, loesche lassen den Rest", () => {
  const vorher = z(kasten(), kasten(), kasten());
  const nachher = h.schiebe(vorher, [0, 2], 0.5, -1).hindernisse;
  assert.deepEqual([nachher[0].mitte, nachher[2].mitte], [[12.5, -25], [12.5, -25]]);
  assert.equal(nachher[1], vorher.hindernisse[1]);
  assert.deepEqual(h.stelle(vorher, [1], { hoehe: 300 }).hindernisse.map((e) => e.hoehe), [200, 300, 200]);
  assert.deepEqual(h.loesche(vorher, [0, 2]).hindernisse, [vorher.hindernisse[1]]);
  assert.equal(h.loesche(vorher, []), vorher);
});

test("drehe, auch in Schritten", () => {
  const dreh = (...a) => h.drehe(z(kasten()), 0, ...a).hindernisse[0].drehung;
  assert.deepEqual([dreh(37.5, false), dreh(190, false), dreh(-180, false), dreh(37.6, true), dreh(-52, true), dreh(-179, true)], [37.5, -170, 180, 45, -45, 180]);
});

test("ziehe an einer Kante lässt die andere stehen", () => {
  const gegen = { vorn: "hinten", hinten: "vorn", links: "rechts", rechts: "links" };
  for (const seite of Object.keys(gegen)) {
    const vorher = kasten({ drehung: 30 }), g = h.griffe(vorher), weg = g[seite].map((v, i) => v + 0.5 * (g[seite][i] - vorher.mitte[i]));
    const nachher = h.ziehe(z(vorher), 0, seite, weg).hindernisse[0], mass = seite === "vorn" || seite === "hinten" ? "laenge" : "breite";
    nah(h.griffe(nachher)[gegen[seite]], g[gegen[seite]]);
    assert.equal(nachher[mass], vorher[mass] * 1.25);
    const klein = h.ziehe(z(vorher), 0, seite, vorher.mitte.map((v, i) => 3 * v - 2 * g[seite][i])).hindernisse[0];
    assert.equal(klein[mass], 20);
    nah(h.griffe(klein)[gegen[seite]], g[gegen[seite]]);
  }
});

test("verdopple setzt daneben, die Kopien sind gewählt", () => {
  const { zustand, nummern } = h.verdopple(z(kasten({ laenge: 200, drehung: 90 }), kasten()), [0]);
  assert.deepEqual([nummern, zustand.hindernisse.length], [[2], 3]);
  nah(zustand.hindernisse[2].mitte, [12, -23.7]);
  nah(h.verdopple(z(kasten({ laenge: 1000 })), [0]).zustand.hindernisse[1].mitte, [13.1, -24]);     // never one in the other
});

test("trifft: Griffe des einen gewählten, dann das oberste", () => {
  const zustand = z(kasten(), kasten({ mitte: [12.1, -24] }), kasten({ mitte: [14, -24], form: DREIECK }));
  const t = (x, y, umkreis = 0.03, wahl = []) => h.trifft(zustand, x, y, umkreis, wahl);
  assert.deepEqual(t(12, -24), { art: "hindernis", nummer: 1 });
  assert.deepEqual(t(11.85, -24), { art: "hindernis", nummer: 0 });
  assert.equal(t(12, -23.8), null);
  assert.deepEqual(t(12, -23.88), { art: "hindernis", nummer: 1 });
  assert.deepEqual(t(12.2, -24, 0.03, [0]), { art: "kante", nummer: 0, seite: "vorn" });
  assert.deepEqual(t(12, -23.9, 0.03, [0]), { art: "kante", nummer: 0, seite: "links" });
  assert.deepEqual(t(12, -23.9, 0.03, [0, 1]), { art: "hindernis", nummer: 1 });
  assert.deepEqual(t(...h.griffe(kasten(), 0.03).dreh, 0.03, [0]), { art: "dreh", nummer: 0 });
  // so small on the screen that its handles would leave no place to move it
  assert.deepEqual(t(11.8, -24, 0.1, [0]), { art: "hindernis", nummer: 0 });
  // no box: it can be turned, not pulled
  assert.deepEqual(Object.keys(h.griffe(kasten({ form: DREIECK }))), ["dreh"]);
  assert.deepEqual(t(14.09, -24.09, 0.03, [2]), { art: "hindernis", nummer: 2 });
  assert.equal(t(14.09, -23.92, 0.001), null);
});

test("trifft: was unten steht, zuletzt", () => {
  const vorher = z(kasten(), kasten());
  assert.equal(h.trifft(vorher, 12, -24, 0.1).nummer, 1);
  assert.equal(h.trifft(vorher, 12, -24, 0.1, [], [1]).nummer, 0);
  assert.equal(h.trifft(z(kasten()), 12, -24, 0.1, [], [0]).nummer, 0);
});
