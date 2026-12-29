import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test, { beforeEach } from "node:test";
import { MODI, mitModus, sieht, verborgen } from "../../editor/modus.js";
import { SPRACHEN, sprich, t } from "../../editor/sprache.js";

const lies = (name) => JSON.parse(readFileSync(new URL(`../../editor/sprachen/${name}.json`, import.meta.url)));
const raeume = [{ id: "garten", boden: "wiese", wand: [["zaun", "hecke"]], masse: { rand: 3000, tiefe: 300 }, licht: true },
  { id: "kueche", boden: "fliesen", wand: [["borte"], ["kacheln"]], masse: { rand: 3000, tiefe: 2200 }, licht: true }];
const welt = (modus, mehr = {}) => ({ modus, umbau: false, ueblich: { breite: 800, hoehe: 500 }, raeume, vorrat: [{ id: "kiste", masse: [400, 400, 500] }],
  teil: () => ({ masse: { breite: [10, 900, 300] } }), ...mehr });
const punkt = (mehr) => ({ art: ["AUTO", "AUTO"], ...mehr });
const klotz = (mehr) => ({ breite: 200, laenge: 200, hoehe: 200, drehung: 33, form: null, ...mehr });
const zustand = (einstellungen = {}, mehr = {}) => ({ stuetzen: [punkt(), punkt({ art: ["ALIGNED", "ALIGNED"] })], hindernisse: [klotz()], deko: [], tausch: {},
  einstellungen: { breite: 800, hoehe: 500, teile: "auto", linie: "auto", zielzeit: null, raum: null, boden: ["a", "b"], ...einstellungen }, ...mehr });

beforeEach(() => sprich("de", lies));

test("each mode shows what the one before shows", () => {
  assert.deepEqual(MODI.map((m) => MODI.map((ab) => sieht(m, ab))), [[true, false, false], [true, true, false], [true, true, true]]);
});

test("nothing to tell of a usual track, nor of what comes by itself", () => {
  for (const m of MODI) assert.deepEqual(verborgen(zustand(), welt(m)), []);
});

test("what is hidden and not usual is named with the mode that shows it", () => {
  const z = zustand({ breite: 900, hoehe: 300, teile: "aus", zielzeit: 4000 }, {
    stuetzen: [punkt({ art: ["VECTOR", "VECTOR"], belag: { boden: "x" } }), punkt({ art: ["VECTOR", "VECTOR"] })], hindernisse: [klotz({ hoehe: 90, unten: true })] });
  assert.deepEqual(verborgen(z, welt("einfach")), [["normal", ["Übliche Breite", "Kurve", "Boden ab hier", "Maße der Hindernisse", "Hindernisse unter einer Brücke"]],
    ["experte", ["Wandhöhe", "Sammelteile", "Zielzeit"]]]);
  assert.deepEqual(verborgen(z, welt("normal")), [["experte", ["Wandhöhe", "Sammelteile", "Zielzeit"]]]);
  assert.deepEqual(verborgen(z, welt("experte")), []);
});

test("decor and furniture: sizes and height", () => {
  const z = zustand({ raum: { boden: "bild:wiese", wand: [["bild:zaun", "bild:hecke"]], rand: 3000, tiefe: 300, licht: true, moebel: [{ art: "kiste", masse: [400, 400, 600] }] } },
    { deko: [{ art: "busch", masse: { breite: 400 }, ueber: 20 }] });
  assert.deepEqual(verborgen(z, welt("einfach")), [["normal", ["Maße der Deko", "Höhe der Deko", "Maße der Möbel"]]]);
  assert.deepEqual(verborgen(z, welt("einfach", { vorrat: null })), [["normal", ["Maße der Deko", "Höhe der Deko"]]]);
});

test("a room as it comes is usual, a changed one is not", () => {
  const garten = { boden: "bild:wiese_2", wand: [["bild:zaun", "bild:hecke"]], rand: 3000, tiefe: 300, licht: true };
  const sagt = (raum, mehr) => verborgen(zustand({ raum }), welt("einfach", mehr));
  assert.deepEqual(sagt(garten), []);
  assert.deepEqual(sagt({ ...garten, tiefe: 2200, moebel: [{ art: "tisch", unter: true, masse: [1, 1, 1] }] }), []);       // the table makes it deeper
  assert.deepEqual(sagt({ boden: "bild:fliesen", wand: [["bild:borte"], ["bild:kacheln"]], rand: 3000, tiefe: 2200, licht: true }), []);
  assert.deepEqual(sagt({ ...garten, rand: 1000, licht: false }), [["normal", ["Wandabstand", "Licht und Schatten"]]]);
  assert.deepEqual(sagt({ ...garten, wand: [["bild:x"], ["bild:zaun", "bild:hecke"]] }), [["normal", ["Zweite Reihe darüber"]]]);
  assert.deepEqual(sagt({ ...garten, rand: 1000 }, { raeume: null }), []);         // not here yet
  assert.deepEqual(sagt({ boden: 5, wand: "kaputt" }), []);                        // of a file made by hand
});

test("a circuit of the game", () => {
  const z = { stuetzen: [], hindernisse: [], deko: [], einstellungen: { linie: "aus" }, tausch: { a: "bild:b" } };
  assert.deepEqual(verborgen(z, welt("einfach", { umbau: true })), [["normal", ["Texturen der Strecke"]], ["experte", ["Fahrlinie"]]]);
});

test("a message about something hidden says where it is, in every language", async () => {
  const zeit = "Die Zielzeit muss mindestens %s s betragen.", eng = "Der Umweg um Hindernis %s führt bei (%d, %d) dicht an einer Kante entlang, dort können Computerfahrer hinunterfallen. Das Hindernis verschieben oder schmaler machen.";
  for (const [name] of SPRACHEN) {
    await sprich(name, lies);
    const sagt = (key) => "x: " + t(key).replace(/%(\d\$)?[sd]/g, "7") + " y";
    for (const [key, wo] of [[zeit, "Experte"], [eng, "Normal"]]) {
      const neu = mitModus(sagt(key), "einfach");
      assert.ok(neu.startsWith(sagt(key) + " ") && neu.includes(t(wo)), neu);
      assert.equal(mitModus(sagt(key), "experte"), sagt(key));
    }
    assert.equal(mitModus(sagt(eng), "normal"), sagt(eng));
    assert.notEqual(mitModus(sagt(zeit), "normal"), sagt(zeit));
    const steil = t("Bei %s ist die Straße zu steil, erlaubt sind höchstens 45° (in Kurven zählt der Innenrand). Den Höhenunterschied verringern oder über eine längere Strecke verteilen.");
    assert.equal(mitModus(steil, "einfach"), steil);
  }
});

test("a half pipe is named where its choice is hidden", () => {
  const z = zustand({}, { stuetzen: [punkt({ belag: { form: "halfpipe:50:400" } }), punkt()] });
  assert.deepEqual(verborgen(z, welt("einfach")), [["normal", ["Form der Straße"]]]);
  assert.deepEqual(verborgen(z, welt("normal")), []);
});
