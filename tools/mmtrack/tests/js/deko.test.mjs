import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import * as d from "../../editor/deko.js";

const einfrieren = (o) => { Object.values(o).forEach((v) => v && typeof v === "object" && einfrieren(v)); return Object.freeze(o); };
const nah = (a, b, wie = 1e-9) => { assert.equal(a.length, b.length); a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) <= wie, `${a} / ${b}`)); };
/** The parts as the server lists them, and what it says about a state: [{umriss, ort, drehung}]. */
function server(was) {
  const { status, stdout, stderr } = spawnSync("python3", ["-c", `import json, sys
sys.path[:0] = ["tools", "tools/mmtrack/tests"]
from mmtrack import project, road, schmuck
from test_project import track
p = project.Project(track(road.oval()), None)
z = p.state()
out = {"teile": [{"art": k, "name": v.label, "masse": {n: list(q) for n, q in v.sizes.items()}, "stile": v.looks,
                  "wahl": {n: list(q) for n, q in v.options.items()}, "drehung": v.turn} for k, v in schmuck.PARTS.items()]}
z["deko"] = json.loads(sys.argv[1])
f = p.shape(z)
print(json.dumps({**out, "mitte": f["mitte"], "deko": f["deko"]}))`, JSON.stringify(was)], { encoding: "utf8", cwd: new URL("../../../..", import.meta.url).pathname });
  assert.equal(status, 0, stderr);
  return JSON.parse(stdout);
}
const { teile, mitte } = server([]), teil = (art) => teile.find((t) => t.art === art), leer = { mitte, deko: [] };
const neu = (art, ort = [5, -20], mehr = {}) => ({ ...d.setze(z(), teil(art), ort, leer).zustand.deko[0], ...mehr });
const z = (...deko) => einfrieren({ stuetzen: [], einstellungen: { boden: ["farbe:000000"], wand: ["bild:a", "disc:1"] }, hindernisse: [{ stil: "bild:a" }, { stil: null }], deko });

test("setze: Voreinstellung, dann wie das letzte seiner Art; ein Bogen steht auf der Straße", () => {
  const { zustand, nummer } = d.setze(z(), teil("haus"), [5, -20], leer);
  assert.deepEqual([nummer, zustand.deko[0].masse, zustand.deko[0].wahl, zustand.deko[0].ueber], [0, { breite: 1200, laenge: 1200, hoehe: 900 }, { dach: "spitz" }, 0]);
  const zwei = d.setze(z(neu("haus", [1, -1], { masse: { breite: 300, laenge: 400, hoehe: 500 } }), neu("kiste")), teil("haus"), [6, -20], leer);
  assert.deepEqual([zwei.nummer, zwei.zustand.deko[2].masse.hoehe, zwei.zustand.deko[2].eintrag], [2, 500, null]);
  assert.equal(neu("laubbaum").drehung, 0);
  assert.equal(neu("schild").drehung, -45);
  const [a, b] = mitte, m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], quer = Math.hypot(b[0] - a[0], b[1] - a[1]);
  nah(neu("bogen", [m[0] - (b[1] - a[1]) / quer * 0.3, m[1] + (b[0] - a[0]) / quer * 0.3]).mitte, m, 1e-6);
});

test("schiebe, drehe, stelle, loesche lassen den Rest", () => {
  const vorher = z(neu("haus"), neu("bogen", mitte[0]), neu("laubbaum"));
  const weiter = d.schiebe(vorher, [0, 1], 0.5, 0.2, leer).deko;
  nah(weiter[0].mitte, [5.5, -19.8]);
  assert.ok(mitte.some((a, i) => { const b = mitte[(i + 1) % mitte.length], w = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]); return w(a, weiter[1].mitte) + w(weiter[1].mitte, b) - w(a, b) < 1e-6; }));
  assert.equal(weiter[2], vorher.deko[2]);
  assert.equal(d.drehe(vorher, 0, 200, false).deko[0].drehung, -160);
  assert.equal(d.drehe(vorher, 0, 52, true).deko[0].drehung, 45);
  const gestellt = d.stelle(vorher, [0, 2], { ueber: 50, masse: { hoehe: 700 }, stile: { dach: "farbe:010203" } }).deko;
  assert.deepEqual([gestellt[0].masse, gestellt[2].masse, gestellt[2].ueber], [{ breite: 1200, laenge: 1200, hoehe: 700 }, { groesse: 900 }, 50]);
  assert.deepEqual([gestellt[0].stile, gestellt[2].stile], [{ wand: "bild:muster_ziegel", dach: "farbe:010203" }, { bild: "bild:muster_laub" }]);
  assert.deepEqual(d.loesche(vorher, [0, 1]).deko, [vorher.deko[2]]);
  assert.equal(d.loesche(vorher, []), vorher);
});

test("ziehe hält die Kante gegenüber und die Grenzen", () => {
  const vorher = z(neu("haus", [5, -20], { drehung: 0 }), neu("schild", [5, -20], { drehung: 90 })), g = (art) => teil(art).masse;
  let [e] = d.ziehe(vorher, 0, "vorn", [6, -19], g("haus")).deko;
  assert.deepEqual([e.masse, e.mitte], [{ breite: 1200, laenge: 1600, hoehe: 900 }, [5.2, -20]]);
  [e] = d.ziehe(vorher, 0, "rechts", [5, 60], g("haus")).deko;
  assert.equal(e.masse.breite, 200);
  [, e] = d.ziehe(vorher, 1, "hinten", [5, -20.6], g("schild")).deko;
  assert.equal(e.masse.breite, 1000);
  nah(e.mitte, [5, -20.1]);
});

test("verdopple stellt sie frei daneben", () => {
  const vorher = z(neu("haus", [5, -20], { drehung: 0, eintrag: { name: "haus_1", flaechen: "x" } }));
  const { zustand, nummern } = d.verdopple(vorher, [0], leer);
  assert.deepEqual([nummern, zustand.deko[1].mitte, zustand.deko[1].eintrag], [[1], [6.3, -20], null]);
  const bogen = d.verdopple(z(neu("bogen", mitte[0])), [0], leer).zustand.deko;
  assert.ok(Math.hypot(bogen[1].mitte[0] - bogen[0].mitte[0], bogen[1].mitte[1] - bogen[0].mitte[1]) > 0.25);
});

test("umrisse nach Schieben und Drehen wie der Server", () => {
  const vorher = z(...teile.map((t, i) => neu(t.art, [4 + i * 2, -14]))), form = server(vorher.deko);
  let nachher = d.schiebe(vorher, vorher.deko.map((_, i) => i), 0.37, -0.21, leer);
  vorher.deko.forEach((e, i) => { if (e.art !== "bogen") nachher = d.drehe(nachher, i, e.drehung + 37, false); });
  const soll = server(nachher.deko).deko;
  d.umrisse({ ...leer, deko: form.deko }, nachher).forEach((ring, i) => { if (nachher.deko[i].art !== "bogen") ring.forEach((p, k) => nah(p, soll[i].umriss[k], 0.002)); });
  assert.equal(d.umrisse(leer, vorher)[3].length, 4);
});

test("trifft: Griffe nur bei einem, Böden für sich, oben liegt das letzte", () => {
  const zustand = z(neu("boden", [5, -20]), neu("kiste", [5, -20], { drehung: 0 }), neu("kiste", [5.1, -20], { drehung: 0 }), neu("bogen", mitte[0])), t = (x, y, b) => d.trifft(leer, zustand, x, y, 0.05, b);
  assert.deepEqual([t(5, -20, false).nummer, t(4.82, -20, false).nummer, t(6, -21, false), t(6, -21, true).nummer], [2, 1, null, 0]);
  assert.deepEqual(d.trifftGriff(zustand, 5.2, -20, 0.05, [1]), { art: "deko-kante", nummer: 1, seite: "vorn" });
  assert.equal(d.trifftGriff(zustand, 5.2, -20, 0.05, [1, 2]), null);
  assert.equal(d.trifftGriff(zustand, 5.2 + 0.125, -20, 0.05, [1]).art, "deko-dreh");
  assert.deepEqual(d.griffe(zustand.deko[3]), {});
});

test("stile nennt auch den Belag an Punkten", () => {
  const s = { ...z(neu("haus")), stuetzen: [{ belag: { boden: "bild:holz", wand: "strecke" } }, { belag: { boden: "farbe:000000" } }, {}] };
  assert.ok(d.stile(s).includes("bild:holz") && !d.stile(s).includes("strecke") && !d.stile(s).includes("farbe:000000"));
});

test("stile nennt Bilder und Texturen einmal", () => {
  assert.deepEqual(d.stile(z(neu("haus"))), ["bild:a", "disc:1", "bild:muster_ziegel"]);
});
