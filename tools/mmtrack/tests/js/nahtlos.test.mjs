import test from "node:test";
import assert from "node:assert/strict";
import { nahtlos } from "../../editor/nahtlos.js";

const bild = (b, h, f) => ({ b, h, daten: Uint8ClampedArray.from({ length: b * h * 4 }, (_, i) => f((i >> 2) % b, Math.floor((i >> 2) / b))[i % 4]) });
const an = ({ daten, b }, x, y) => [...daten.slice((y * b + x) * 4, (y * b + x) * 4 + 4)];

test("die Ränder passen danach aneinander", () => {
  const vorher = bild(80, 64, (x, y) => [x * 3, y * 3, 50, 255]), n = nahtlos(vorher);
  assert.deepEqual([n.b, n.h, n.daten.length], [70, 56, 70 * 56 * 4]);
  for (let y = 10; y < 56; y++) assert.ok(Math.abs(an(n, 69, y)[0] - an(n, 0, y)[0]) < 20);     // it was 237 apart
  for (let x = 10; x < 70; x++) assert.ok(Math.abs(an(n, x, 55)[1] - an(n, x, 0)[1]) < 20);
  assert.deepEqual(an(n, 40, 30), an(vorher, 40, 30));
});

test("einfarbig bleibt einfarbig, Durchsichtiges gibt keine Farbe", () => {
  assert.ok(nahtlos(bild(33, 40, () => [9, 8, 7, 255])).daten.every((v, i) => v === [9, 8, 7, 255][i % 4]));
  const n = nahtlos(bild(80, 8, (x) => (x < 40 ? [200, 100, 50, 255] : [0, 0, 0, 0])));
  assert.deepEqual(an(n, 4, 0).slice(0, 3), [200, 100, 50]);
  assert.deepEqual([nahtlos(bild(3, 3, () => [1, 2, 3, 255])).b, nahtlos(bild(1, 1, () => [1, 2, 3, 255])).b], [3, 1]);
});
