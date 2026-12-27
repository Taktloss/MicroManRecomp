import test from "node:test";
import assert from "node:assert/strict";
import { ruf, Fehler, Neueste } from "../../editor/api.js";

const warte = () => new Promise((r) => setTimeout(r, 5));

test("aus zehn schnellen Aufrufen werden zwei Anfragen, die letzte gewinnt", async () => {
  const gefragt = [], bekommen = [];
  const n = new Neueste(async (d) => { gefragt.push(d.x); await warte(); return { nr: d.nr, x: d.x }; }, (a) => bekommen.push(a.x));
  for (let x = 0; x < 10; x++) n.stelle({ x });
  await n.ruhig();
  assert.deepEqual([gefragt, bekommen], [[0, 9], [0, 9]]);
  n.stelle({ x: 10 });
  await n.ruhig();
  assert.deepEqual(bekommen, [0, 9, 10]);
});

test("es geht weiter, wenn eine Anfrage scheitert", async () => {
  const bekommen = [], fehler = [];
  const n = new Neueste(async (d) => { await warte(); if (d.x < 2) throw new Error("weg " + d.x); return { nr: d.nr, x: d.x }; },
    (a) => bekommen.push(a.x), (e) => fehler.push(e.message));
  n.stelle({ x: 0 }); n.stelle({ x: 1 });
  await n.ruhig();
  n.stelle({ x: 1 }); n.stelle({ x: 2 });
  await n.ruhig();
  assert.deepEqual([bekommen, fehler], [[2], ["weg 0", "weg 1", "weg 1"]]);
});

test("Antworten auf ältere Fragen fallen weg", async () => {
  const bekommen = [];
  const n = new Neueste(async (d) => ({ nr: d.x === 1 ? 0 : d.nr, x: d.x }), (a) => bekommen.push(a.x));
  n.stelle({ x: 0 }); await n.ruhig();
  n.stelle({ x: 1 }); await n.ruhig();
  assert.deepEqual(bekommen, [0]);
});

test("ruf schickt das Kennwort und wirft die Meldungen des Servers", async (t) => {
  globalThis.location = { hash: "#geheim" };
  t.after(() => { delete globalThis.location; });
  const antwort = (status, j) => ({ ok: status === 200, status, json: async () => j });
  const f = t.mock.method(globalThis, "fetch", async () => antwort(200, { a: 1 }));
  assert.deepEqual(await ruf("liste", { b: 2 }), { a: 1 });
  const [weg, wie] = f.mock.calls[0].arguments;
  assert.deepEqual([weg, wie.method, wie.headers["X-MMTrack"], wie.body], ["/api/liste", "POST", "geheim", '{"b":2}']);
  f.mock.mockImplementation(async () => antwort(400, { fehler: ["eins", "zwei"] }));
  await assert.rejects(ruf("x"), (e) => e instanceof Fehler && e.status === 400 && e.meldungen.length === 2 && e.message === "eins\nzwei");
  f.mock.mockImplementation(async () => { throw new TypeError("failed to fetch"); });
  await assert.rejects(ruf("x"), (e) => e instanceof Fehler && e.status === 0);
});
