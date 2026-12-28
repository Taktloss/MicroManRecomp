import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test, { beforeEach } from "node:test";
import { SPRACHEN, feste, passend, satz, sprache, sprich, t, tn } from "../../editor/sprache.js";

const lies = (name) => JSON.parse(readFileSync(new URL(`../../editor/sprachen/${name}.json`, import.meta.url)));

beforeEach(() => sprich("de", lies));

test("the language of the browser, else English", () => {
  assert.equal(passend(["pl", "it-CH", "de"]), "it");
  assert.equal(passend(["DE-at"]), "de");
  assert.equal(passend(["pl", "ja"]), "en");
  assert.equal(passend([]), "en");
});

test("every language says a text with its value", async () => {
  const gesagt = [];
  for (const [name] of SPRACHEN) {
    await sprich(name, lies);
    assert.equal(sprache(), name);
    gesagt.push(t(satz("Punkt {n}"), { n: 3 }));
  }
  assert.deepEqual(gesagt, ["Punkt 3", "Point 3", "Point 3", "Punto 3", "Punto 3"]);
});

test("what is missing is English, and German after that", async () => {
  await sprich("fr", (name) => ({ fr: { a: "un" }, en: { a: "one", b: "two" } })[name]);
  assert.deepEqual([t("a"), t("b"), t("c {n} {x}", { n: 0 })], ["un", "two", "c 0 {x}"]);
});

test("a value is never taken for a placeholder or a text", () => {
  assert.equal(t("{a} {b}", { a: "{b}", b: "$&" }), "{b} $&");
});

test("a dictionary that cannot be had changes nothing", async () => {
  await sprich("it", lies);
  await assert.rejects(sprich("fr", () => Promise.reject(new Error("weg"))));
  assert.deepEqual([sprache(), t("Speichern")], ["it", "Salva"]);
});

test("one and several; French counts nothing as one", async () => {
  const zahl = (n) => tn(n, "eins", "{n} viele");
  assert.deepEqual([zahl(1), zahl(0), zahl(2)], ["eins", "0 viele", "2 viele"]);
  await sprich("fr", () => ({}));
  assert.deepEqual([zahl(1), zahl(0), zahl(2)], ["eins", "eins", "2 viele"]);
});

test("the fixed texts of the page can be said again and again", async () => {
  const text = { data: "\n  Speichern " }, werte = { title: "Rückgängig (Strg+Z)" };
  const knopf = { getAttribute: (a) => werte[a] ?? null, setAttribute: (a, w) => { werte[a] = w; } };
  let n = 0;
  const gang = { currentNode: text, nextNode: () => n++ < 1 };
  const sage = feste({ ownerDocument: { createTreeWalker: () => gang }, querySelectorAll: () => [knopf] });
  for (const name of ["en", "es", "de"]) {
    await sprich(name, lies);
    sage();
    assert.equal(text.data, `\n  ${t("Speichern")} `);
    assert.equal(werte.title, t("Rückgängig (Strg+Z)"));
  }
  assert.equal(text.data, "\n  Speichern ");
});
