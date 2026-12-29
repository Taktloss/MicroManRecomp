// A run through the editor in a real browser, with real mouse and keys. From the root of the repository:
//   node tools/mmtrack/tests/browser_smoke.mjs <cue> [folder for pictures]
// Its seven parts can also run side by side, each with MMTRACK_TEIL=kreuzung, =deko, =umbau, =sprache, =raum, =modi or =rest.
// Last line: BROWSER OK. Without a browser (~/.cache/ms-playwright or $MMTRACK_CHROMIUM): übersprungen.
import { spawn, spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";
import assert from "node:assert/strict";

const [cue, bilder] = process.argv.slice(2);
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

function browser() {
  if (process.env.MMTRACK_CHROMIUM) return process.env.MMTRACK_CHROMIUM;
  const ort = join(homedir(), ".cache/ms-playwright");
  if (!existsSync(ort)) return null;
  return readdirSync(ort).filter((n) => n.startsWith("chromium")).sort().reverse()
    .flatMap((n) => ["chrome-linux/headless_shell", "chrome-linux64/headless_shell", "chrome-headless-shell-linux64/chrome-headless-shell",
      "chrome-linux/chrome", "chrome-linux64/chrome"].map((p) => join(ort, n, p))).find(existsSync) ?? null;
}

/** The first match in what a program prints. */
function erste(prozess, muster) {
  return new Promise((ja, nein) => {
    let text = "";
    const lies = (d) => { text += d; const m = text.match(muster); if (m) ja(m[1]); };
    prozess.stdout.on("data", lies); prozess.stderr.on("data", lies);
    prozess.on("exit", () => nein(new Error("beendet: " + text)));
  });
}

class Seite {
  #n = 0; #offen = new Map(); fehler = [];

  static async an(adresse) {
    const s = new Seite();
    s.ws = new WebSocket(adresse);
    await new Promise((ja, nein) => { s.ws.onopen = ja; s.ws.onerror = nein; });
    s.ws.onmessage = ({ data }) => {
      const m = JSON.parse(data);
      if (m.id) { const [ja, nein] = s.#offen.get(m.id); s.#offen.delete(m.id); m.error ? nein(new Error(m.error.message)) : ja(m.result); }
      if (m.method === "Runtime.exceptionThrown") s.fehler.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
      if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") s.fehler.push(JSON.stringify(m.params.args));
      if (m.method === "Log.entryAdded" && m.params.entry.level === "error") s.fehler.push(m.params.entry.text + " " + (m.params.entry.url ?? ""));
      if (m.method === "Page.javascriptDialogOpening") s.ruf("Page.handleJavaScriptDialog", { accept: true });
    };
    for (const d of ["Runtime", "Log", "Page"]) await s.ruf(d + ".enable");
    return s;
  }

  ruf(method, params = {}) {
    return new Promise((ja, nein) => { this.#offen.set(++this.#n, [ja, nein]); this.ws.send(JSON.stringify({ id: this.#n, method, params })); });
  }

  async js(text) {
    const r = await this.ruf("Runtime.evaluate", { expression: text, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(text + ": " + r.exceptionDetails.exception?.description);
    return r.result.value;
  }

  async bis(text, was = text) {
    for (let i = 0; i < 600; i++) {
      if (await this.js(`(() => { try { return !!(${text}); } catch { return false; } })()`)) return;
      await pause(25);
    }
    throw new Error(["kommt nicht: " + was, ...this.fehler].join("\n") + "\n" + await this.js("document.body.innerText"));
  }

  maus(type, x, y, mehr = {}) { return this.ruf("Input.dispatchMouseEvent", { type, x, y, button: "left", buttons: type === "mouseReleased" ? 0 : 1, clickCount: 1, ...mehr }); }

  async klick(x, y, mehr) { await this.maus("mousePressed", x, y, mehr); await this.maus("mouseReleased", x, y, mehr); }

  async doppelklick(x, y) { await this.klick(x, y); await this.klick(x, y, { clickCount: 2 }); }

  async ziehe([x, y], [u, v]) {
    await this.maus("mousePressed", x, y);
    for (let i = 1; i <= 8; i++) await this.maus("mouseMoved", x + (u - x) * i / 8, y + (v - y) * i / 8);
    await this.maus("mouseReleased", u, v);
    await this.ruhig();
  }

  async auf(wahl) {
    const [x, y] = await this.js(`(() => { const e = document.querySelector(${JSON.stringify(wahl)}); e.scrollIntoView({block: "nearest"});
      const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()`);
    await this.klick(x, y);
  }

  async taste(key, modifiers = 0, code = 0) {
    for (const type of ["rawKeyDown", "keyUp"]) await this.ruf("Input.dispatchKeyEvent", { type, key, modifiers, windowsVirtualKeyCode: code });
  }

  async tippe(wahl, text) {
    await this.auf(wahl);
    await this.js(`document.querySelector(${JSON.stringify(wahl)}).select()`);
    await this.ruf("Input.insertText", { text });
  }

  ruhig() { return this.bis("editor.stand().ruhig", "Ruhe"); }

  punkt(n) { return this.js(`editor.aufBild(editor.zustand().stuetzen[${n}].ort)`); }

  async bild(name) {
    if (!bilder) return;
    await pause(80);
    writeFileSync(join(bilder, name + ".png"), Buffer.from((await this.ruf("Page.captureScreenshot")).data, "base64"));
  }
}

/** Another entry of a list to choose from. */
const waehle = (s, wahl, wert) => s.js(`(() => { const f = document.querySelector(${JSON.stringify(wahl)}); f.value = ${JSON.stringify(wert)}; f.dispatchEvent(new Event("change")); })()`);

/** What does not fit where it stands: texts that are cut off, and what lies outside the window or over its neighbour. */
const zuEng = (s) => s.js(`(() => {
  const da = (e) => e.offsetWidth && getComputedStyle(e).visibility !== "hidden", schlecht = [];
  const wort = (e) => e.tagName + "#" + (e.id || e.parentElement.id) + " " + e.textContent.trim().slice(0, 40);
  const oben = document.querySelector("dialog[open]") ?? document.body;
  const alle = [...oben.querySelectorAll("button, h2, h3, label, p, select, .zeile > *")].filter(da);
  for (const e of alle) {
    if (e.closest(".kacheln")) {
      for (const n of e.querySelectorAll("span")) if (n.scrollHeight > n.clientHeight + 1) schlecht.push("abgekürzt: " + wort(n));
      continue;
    }
    if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== "inline") schlecht.push("abgeschnitten: " + wort(e));
    const r = e.getBoundingClientRect(), k = e.closest("aside, dialog, header, section")?.getBoundingClientRect();
    if (k && (r.left < k.left - 1 || r.right > k.right + 1)) schlecht.push("ragt hinaus: " + wort(e));
  }
  for (const e of oben.querySelectorAll("button.aussehen span")) if (da(e) && e.scrollWidth > e.clientWidth + 1) schlecht.push("abgekürzt: " + wort(e));
  const knoepfe = alle.filter((e) => e.matches("button, select") && !e.closest("ul, .kacheln")).map((e) => [e, e.getBoundingClientRect()]);
  knoepfe.forEach(([a, r], i) => knoepfe.slice(i + 1).forEach(([b, q]) => {
    if (r.left < q.right - 1 && q.left < r.right - 1 && r.top < q.bottom - 1 && q.top < r.bottom - 1 && !a.contains(b) && !b.contains(a)
      && a.closest("aside") === b.closest("aside")) schlecht.push("übereinander: " + wort(a) + " / " + wort(b));
  }));
  return schlecht;
})()`);

/** From the mouse to the drawn answer, in ms: [median, 95 %]. weg: where the mouse is at each step. */
async function reaktion(s, weg = (i) => [6 + i, i % 7]) {
  await s.taste("f", 0, 70);
  const [x, y] = await s.punkt(2);
  await s.maus("mousePressed", x, y);
  await s.maus("mouseMoved", x + 5, y);
  await s.ruhig();
  await s.js(`window.zeiten = []; addEventListener("pointermove", () => {
    const seit = performance.now(), alt = JSON.stringify(editor.form().mitte);
    const schau = () => (JSON.stringify(editor.form().mitte) !== alt ? requestAnimationFrame(() => zeiten.push(performance.now() - seit)) : setTimeout(schau));
    setTimeout(schau);
  }, true)`);
  for (let i = 0; i < 50; i++) { const [u, v] = weg(i); await s.maus("mouseMoved", x + u, y + v); await s.bis(`zeiten.length > ${i}`); }
  await s.maus("mouseReleased", x + weg(49)[0], y + weg(49)[1]);
  await s.ruhig();
  const zeiten = (await s.js("zeiten")).sort((a, b) => a - b);
  return [zeiten[25], zeiten[47]].map((v) => Math.round(v));
}

/** Rows up and down the field, close to the longest lap there may be. */
function lang() {
  const ecken = [], aus = [], punkte = [];
  for (let r = 0; r < 6; r++) { const y = 3000 + r * 3300, x = r % 2 ? [24000, 6000] : [6000, 24000]; ecken.push([x[0], y], [x[1], y]); }
  ecken.push([2500, 19500], [2500, 3000]);
  ecken.forEach(([x, y], i) => {
    for (const [u, v] of [ecken.at(i - 1), ecken[(i + 1) % ecken.length]]) { const d = Math.hypot(u - x, v - y); aus.push([x + (u - x) * 1200 / d, y + (v - y) * 1200 / d]); }
  });
  aus.forEach(([x, y], i) => {
    const [u, v] = aus[(i + 1) % aus.length], n = Math.ceil(Math.hypot(u - x, v - y) / 900);
    for (let k = 0; k < n; k++) punkte.push({ x: Math.round(x + (u - x) * k / n), y: Math.round(y + (v - y) * k / n), z: -4000, breite: 800 });
  });
  return punkte;
}

/** A copy of the track in von, with a road through these places, so high. */
function durch(von, nach, orte, breite, hoch = 4) {
  mkdirSync(nach);
  writeFileSync(join(nach, "track.json"), readFileSync(join(von, "track.json")));
  const { status, stderr } = spawnSync("python3", ["-c", `import json, sys
from tools.mmtrack import store
p, stamp = store.load(sys.argv[1])
s = p.state()
s["stuetzen"] = [{"ort": [x / 1000, -y / 1000, float(sys.argv[4])], "links": [0, 0, 0], "rechts": [0, 0, 0],
                  "radius": float(sys.argv[3]) / s["einstellungen"]["breite"], "art": ["AUTO", "AUTO"]} for x, y in json.loads(sys.argv[2])]
s["hindernisse"] = []
store.save(sys.argv[1], p, s, stamp)`, nach, JSON.stringify(orte), breite, hoch], { encoding: "utf8" });
  assert.equal(status, 0, stderr);
}

const programm = browser();
if (!programm) { console.log("übersprungen: kein Chromium gefunden"); process.exit(0); }
if (!cue) { console.log("Aufruf: browser_smoke.mjs <cue> [Ordner für Bilder]"); process.exit(2); }
if (bilder) mkdirSync(bilder, { recursive: true });
const teil = process.env.MMTRACK_TEIL;
if (!teil) {
  for (const t of ["kreuzung", "deko", "umbau", "sprache", "raum", "modi", "rest"]) {
    const { status } = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, MMTRACK_TEIL: t } });
    if (status) process.exit(status);
  }
  process.exit(0);
}
assert.ok(["kreuzung", "deko", "umbau", "sprache", "raum", "modi", "rest"].includes(teil), teil);
const tmp = mkdtempSync(join(tmpdir(), "mmtrack ü ")), spiel = join(tmp, "spiel"), strecken = join(tmp, "Meine Strecken");
mkdirSync(join(spiel, "mods", "bundled", "mmr.extra"), { recursive: true });
for (const n of ["Micro_Maniacs__Recompiled", "game.toml"]) writeFileSync(join(spiel, n), "");
const server = spawn("python3", ["-m", "tools.mmtrack", "edit", "--kein-browser"], { env: { ...process.env, MMTRACK_CONFIG: join(tmp, "config") } });
let chrom;
try {
  const url = await erste(server, /(http:\/\/127\S+)/);
  chrom = spawn(programm, ["--headless", "--remote-debugging-port=0", "--no-first-run", "--enable-unsafe-swiftshader", "--window-size=1440,900", "--accept-lang=de-DE,de", "--user-data-dir=" + join(tmp, "profil"), url]);
  const port = (await erste(chrom, /ws:\/\/127\.0\.0\.1:(\d+)/));
  let ziel;
  for (let i = 0; i < 100 && !ziel; i++) { ziel = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page"); await pause(50); }
  const s = await Seite.an(ziel.webSocketDebuggerUrl);
  const z = () => s.js("editor.zustand()"), titel = (t) => s.bis(`document.querySelector("dialog[open] h2")?.textContent === ${JSON.stringify(t)}`, t);
  const knopf = (text) => s.js(`[...document.querySelectorAll("dialog button")].find((b) => b.textContent.startsWith(${JSON.stringify(text)})).click()`);

  await titel("Ordner wählen");
  if (teil === "sprache") {
    // the first window has the choice as well: what is typed stays
    await s.tippe("#feld-spiel", "/tmp/hier");
    for (const [sprache, kopf] of [["en", "Choose folders"], ["it", "Scegli le cartelle"], ["de", "Ordner wählen"]]) {
      await waehle(s, "#sprache-dialog", sprache);
      await titel(kopf);
      assert.deepEqual(await s.js("[document.querySelector('#feld-spiel').value, document.documentElement.lang]"), ["/tmp/hier", sprache]);
    }
    await s.js("document.querySelector('#feld-spiel').value = ''");
  }
  // the list opens right below its field, says what it is for, and closes again
  const wo = (wahl) => s.js(`document.querySelector(${JSON.stringify(wahl)}).getBoundingClientRect().top`);
  for (const [feld, unter] of [["cue", "spiel"], ["spiel", "strecken"]]) {
    await s.auf(`#feld-${feld} + button`);
    await s.bis(`document.querySelector("#feld-${feld} + button").getAttribute("aria-expanded") === "true" && document.querySelector(".auswahl li")`);
    assert.ok(await wo("#feld-" + feld) < await wo(".auswahl") && await wo(".auswahl") < await wo("#feld-" + unter));
    assert.ok((await s.js("document.querySelector('.suche').textContent")).includes(feld === "cue" ? ".cue" : "Ordner"));
    assert.equal(await s.js("document.querySelectorAll('dialog [aria-expanded=true]').length"), 1);
  }
  await s.auf("#feld-spiel + button");
  await s.bis("!document.querySelector('.auswahl').offsetHeight && !document.querySelector('.suche').offsetHeight");
  await s.tippe("#feld-cue", cue);
  await s.auf("#feld-cue + button");
  await s.bis("[...document.querySelectorAll('.auswahl li')].some((e) => e.textContent.includes('Disc wählen'))");
  await s.bild("1-einrichten");
  await s.js("(() => { document.querySelector('#feld-cue').value = ''; [...document.querySelectorAll('.auswahl button')].find((b) => b.textContent.includes('Disc wählen')).click(); })()");
  assert.ok((await s.js("document.querySelector('#feld-cue').value")).endsWith(".cue"));
  for (const [feld, wert] of [["cue", cue], ["spiel", spiel], ["strecken", strecken]]) await s.tippe("#feld-" + feld, wert);
  await knopf("Übernehmen");
  await titel("Strecke öffnen");
  await knopf("Neue Strecke");
  await titel("Neue Strecke");
  await knopf("Eigene Straße zeichnen");
  await titel("Eigene Straße zeichnen");
  await s.tippe("#neu-name", "Küchentisch");
  await s.bild("2-neu");
  await knopf("Anlegen");
  await s.bis("editor.form() && !document.querySelector('dialog').open");
  await s.ruhig();
  await s.bild("3-oval");
  assert.equal(await s.js("document.querySelector('#modus').value"), "einfach");       // who begins sees little; the other parts want everything
  if (teil !== "modi") await waehle(s, "#modus", "experte");
  const h = () => s.js("editor.hindernisse()"), umwegDa = () => s.bis("editor.stand().ruhig && !editor.hindernisse().rechnet", "Umweg");
  const hier = (ort) => s.js(`editor.aufBild(${JSON.stringify(ort)})`), stehen = async () => (await z()).hindernisse;
  const gesperrt = () => s.js("document.querySelector('#bauen').disabled");
  const oeffneAndere = async (name) => { await s.auf("#oeffnen"); await titel("Strecke öffnen"); await knopf(name); };
  const ordner = join(strecken, "Küchentisch");
  async function kreuzung() {
    let acht;
    // a road over itself: dragged there, a bridge, its two ways changed, an obstacle below, and all of it back
    await s.ruf("Emulation.setEmulatedMedia", { features: [] });
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    const quelle = readFileSync(join(ordner, "track.json"));
    durch(ordner, join(strecken, "Acht"), [[7000, 7000], [20000, 4000], [26000, 8000], [7000, 24000]], 1000);
    await oeffneAndere("Acht");
    await s.bis("!document.querySelector('dialog').open && document.querySelector('#titel').textContent.startsWith('Acht')");
    await s.ruhig();
    const text = (wahl) => s.js(`document.querySelector(${JSON.stringify(wahl)})?.textContent ?? null`), form = () => s.js("editor.form()");
    const druecke = (wahl) => s.js(`document.querySelector(${JSON.stringify(wahl)}).click()`);
    const vorAcht = await z();
    assert.deepEqual([(await form()).kreuzungen, await text("#kreuzung")], [[], null]);
    await s.ziehe(await s.punkt(1), await hier([26, -24]));
    await umwegDa();
    await s.taste("f", 0, 70);
    await s.bild("10a-kreuzung");
    const gekreuzt = await z(), flach = (await form()).kreuzungen;
    assert.deepEqual([flach.length, flach[0].luft, flach[0].fehlt], [1, 0, 710]);
    assert.ok(await gesperrt() && (await text("#liste .kreuzung span")).includes("kreuzt sich"));
    // the answer to a road that has moved on counts no more: asked for, and dragged at once
    await s.js("window.gefragt = 0; window.fetchEcht = fetch; window.fetch = async (...a) => { const r = await fetchEcht(...a); if (String(a[0]).includes('bruecke')) { await new Promise((ja) => setTimeout(ja, 400)); gefragt++; } return r; }");
    await druecke("#liste .bruecke");
    const p4 = await s.punkt(0);
    await s.ziehe(p4, [p4[0] - 12, p4[1]]);
    const weiter = await z();
    await s.bis("gefragt === 1");
    await s.ruhig();
    assert.deepEqual(await z(), weiter);
    assert.equal((await form()).kreuzungen[0].fehlt, 710);
    await s.js("window.fetch = fetchEcht");
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.deepEqual(await z(), gekreuzt);
    // now without moving: one step
    await s.auf("#liste .stelle");
    assert.deepEqual([await s.js("editor.kreuzung()"), await text("#kreuzung h2"), await text("#kreuzung-luft")], [1, "Kreuzung 1", "0"]);
    await s.taste("f", 0, 70);
    await s.auf("#liste .bruecke");
    await s.bis("editor.form().kreuzungen[0]?.fehlt === 0");
    await umwegDa();
    const bruecke = await z(), hoch1 = (await form()).kreuzungen[0];
    assert.ok(hoch1.luft >= 790 && hoch1.luft <= 810 && !await gesperrt() && await text("#liste .kreuzung") === null, JSON.stringify(hoch1));
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.deepEqual(await z(), gekreuzt);
    await s.taste("Z", 10, 90);
    await s.ruhig();
    assert.deepEqual(await z(), bruecke);
    // chosen with the mouse, and the other way round
    await s.taste("Escape", 0, 27);
    assert.equal(await s.js("editor.kreuzung()"), null);
    const mitteK = hoch1.ort;
    await s.klick(...await hier(mitteK));
    assert.deepEqual([await s.js("editor.kreuzung()"), await text("#kreuzung-tauschen"), await text("#kreuzung-bruecke")], [1, "Oben und unten tauschen", null]);
    await umwegDa();
    await s.bild("10b-bruecke");
    await s.auf("#kreuzung-tauschen");
    await s.bis(`editor.form().kreuzungen[0].oben[0] !== ${hoch1.oben[0]} && editor.stand().ruhig`);
    const getauscht = await z();
    assert.equal((await form()).kreuzungen[0].fehlt, 0);
    assert.equal(await s.js("editor.kreuzung()"), 1);
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.deepEqual(await z(), bruecke);
    // obstacles: above first, then below, where less height is allowed
    await s.js(`editor.naeher(${JSON.stringify(mitteK)}, 110)`);
    await s.taste("Escape", 0, 27);
    for (const [n, um] of [[0, -0.12], [1, 0.12]]) {
      await s.taste("h", 0, 72);
      await s.klick(...await hier([mitteK[0] + um, mitteK[1]]));
      await s.ruhig();
      assert.deepEqual([(await stehen())[n].unten ?? false, (await form()).hindernisse[n].ebenen, await s.js("document.querySelector('#hindernis-ebene').value")], [false, 2, "oben"]);
      if (n) continue;
      await s.js("(() => { const f = document.querySelector('#hindernis-ebene'); f.value = 'unten'; f.dispatchEvent(new Event('change')); })()");
      await s.ruhig();
      const steht = (await form()).hindernisse[0];
      assert.ok((await stehen())[0].unten && steht.darunter && steht.unten < hoch1.ort.length + 4, JSON.stringify(steht));
      await s.tippe("#hindernis-hoehe", "2000");
      await s.taste("Enter", 0, 13);
      await s.ruhig();
      assert.equal((await stehen())[0].hoehe, steht.hoechstens);
      await s.tippe("#hindernis-hoehe", "200");
      await s.taste("Enter", 0, 13);
      await s.ruhig();
      await s.js("document.activeElement.blur()");
    }
    // where both lie, the upper one is hit; beside it the lower one, and nothing makes it jump up
    await s.taste("Escape", 0, 27);
    const [o1, o2] = await stehen();
    await s.klick(...await hier([(o1.mitte[0] + o2.mitte[0]) / 2, mitteK[1]]));
    assert.deepEqual((await h()).auswahl, [1]);
    await s.klick(...await hier([o1.mitte[0] - 0.05, mitteK[1]]));
    assert.deepEqual((await h()).auswahl, [0]);
    await umwegDa();
    await s.bild("10c-hindernisse");
    await s.taste("f", 0, 70);
    await s.bild("10d-ganz");
    await s.ruf("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "dark" }] });
    await s.bild("10e-dunkel");
    await s.ruf("Emulation.setEmulatedMedia", { features: [] });
    const fertigAcht = await z();
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    await s.ruf("Page.reload");
    await titel("Strecke öffnen");
    await knopf("Acht");
    await s.bis("editor.form() && !document.querySelector('dialog').open");
    await s.ruhig();
    const wieder = await z();
    assert.deepEqual(wieder.hindernisse.map((e) => [e.unten, e.hoehe]), [[true, 200], [false, 200]]);
    assert.deepEqual(wieder.stuetzen, fertigAcht.stuetzen);
    await s.js(`editor.naeher(${JSON.stringify(mitteK)}, 110)`);
    await s.klick(...await hier([mitteK[0], mitteK[1] + 0.35]));
    await s.auf("#kreuzung-tauschen");
    await s.bis("!document.querySelector('#zurueck').disabled && editor.stand().ruhig");
    assert.ok((await z()).hindernisse.every((e, i) => e.unten !== wieder.hindernisse[i].unten));      // they keep their road
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.deepEqual(await z(), wieder);
    acht = await reaktion(s);
    await s.taste("z", 2, 90);
    await s.ruhig();
    // no bridge: why not stands at the crossing until something changes
    durch(ordner, join(strecken, "Oben"), [[7000, 7000], [26000, 24000], [26000, 8000], [7000, 24000]], 1000, 19.6);
    await oeffneAndere("Oben");
    await s.bis("!document.querySelector('dialog').open && document.querySelector('#titel').textContent.startsWith('Oben')");
    await s.ruhig();
    const vorAbsage = await z(), absage = "Hier geht es nicht höher hinauf. Zuerst die ganze Straße tiefer legen.";
    await s.auf("#liste .bruecke");
    await s.bis("document.querySelector('#kreuzung-absage')");
    assert.deepEqual([await text("#kreuzung-absage"), await text("#liste li"), await z()], [absage, absage, vorAbsage]);
    await s.bild("10g-absage");
    await s.klick(...await s.punkt(0));
    await s.taste("ArrowUp", 0, 38);
    await s.ruhig();
    assert.ok(!(await text("#liste")).includes(absage));
    await s.taste("z", 2, 90);
    await s.ruhig();
    // about as long as a lap may be, three crossings
    durch(ordner, join(strecken, "Schleifen"), Array.from({ length: 160 }, (_, k) => [16000 + 14000 * Math.cos(Math.PI * k / 80) + (k % 2 ? 80 : -80),
      16000 + 7000 * Math.sin(Math.PI * k / 20)]), 800);
    await oeffneAndere("Schleifen");
    await s.bis("!document.querySelector('dialog').open && document.querySelector('#titel').textContent.startsWith('Schleifen')");
    await s.ruhig();
    await umwegDa();
    await s.taste("f", 0, 70);
    await s.bild("10f-schleifen");
    const viele = await reaktion(s, (i) => [i % 2, i % 3]);
    assert.equal((await form()).kreuzungen.length, 3);
    console.log(`Schleifen: ${(await form()).laenge} lang, ${(await form()).mitte.length} Querschnitte, ${(await form()).kreuzungen.length} Kreuzungen: ${viele[0]} / ${viele[1]} ms`);
    await s.taste("z", 2, 90);
    await s.ruhig();
    await oeffneAndere("Küchentisch");
    await s.bis("!document.querySelector('dialog').open && document.querySelector('#titel').textContent.startsWith('Küchentisch')");
    await s.ruhig();
    assert.ok(quelle.equals(readFileSync(join(ordner, "track.json"))));
    console.log(`Reaktion Acht mit Brücke und zwei Hindernissen: ${acht[0]} / ${acht[1]} ms`);
  }
  /** The window has closed, and what was chosen in it is there: the page hears of the closing a moment later. */
  const zu = async () => {
    await s.bis("!document.querySelector('dialog').open");
    await s.js("new Promise((weiter) => setTimeout(weiter, 50))");
    await s.ruhig();
  };
  /** A colour in the window that the button with this name opens. */
  const faerbe = async (id, hex) => {
    await s.auf("#" + id);
    await s.bis("document.querySelector('#auswahl-flaeche')");
    await s.js("document.querySelector('#reiter-farbe').click()");
    await s.js(`(() => { const f = document.querySelector("#auswahl-farbe"); f.value = "${hex}"; f.dispatchEvent(new Event("input")); })()`);
    await s.ruhig();
    await knopf("Nehmen");
    await zu();
  };
  /** Gives the next file field that is opened a picture of this size, drawn by male(g). */
  const datei = (b, h, name, male) => s.js(`(() => { const echt = HTMLInputElement.prototype.click; HTMLInputElement.prototype.click = function () {
    if (this.type !== "file") return echt.call(this);
    HTMLInputElement.prototype.click = echt;
    const c = document.createElement("canvas"); c.width = ${b}; c.height = ${h};
    const g = c.getContext("2d"); ${male};
    c.toBlob((x) => { const d = new DataTransfer(); d.items.add(new File([x], "${name}", { type: "image/png" })); this.files = d.files; this.onchange(); }, "image/png");
  }; })()`);

  /** Decor and what things look like: MMTRACK_TEIL=deko. */
  async function schmuck() {
    const da = async () => (await z()).deko, d = () => s.js("editor.deko()"), text = (wahl) => s.js(`document.querySelector(${JSON.stringify(wahl)})?.textContent ?? null`);
    const zurueck = async (n) => { for (let i = 0; i < n; i++) { await s.taste("z", 2, 90); await s.ruhig(); } };
    const auf3d = (ort) => s.js(`editor.aufBild3d(${JSON.stringify(ort)})`), anfang = await z();
    assert.deepEqual(await da(), []);
    // every part once; the button stays on until Escape
    const arten = await s.js("[...document.querySelectorAll('#deko-menue button')].map((b) => b.id.slice(5))");
    assert.equal(arten.length, 10);
    await s.taste("d", 0, 68);
    assert.ok(!await s.js("document.querySelector('#deko-menue').hidden"));
    await s.bild("11a-menue");
    await s.taste("Escape", 0, 27);
    assert.ok(await s.js("document.querySelector('#deko-menue').hidden"));
    const mitte = await s.js("(() => { const m = editor.form().mitte; return [0, 1].map((k) => m.reduce((w, p) => w + p[k], 0) / m.length); })()");
    const start = await s.js("editor.form().start.ort");
    for (const [i, art] of arten.entries()) {
      await s.auf("#deko-neu");
      await s.auf("#deko-" + art);
      await s.bis(`editor.deko().setzt === "${art}"`);
      const ort = art === "bogen" ? await s.js("editor.form().mitte[6]") : [mitte[0] - 4.2 + i * 0.95, mitte[1] + (i % 2 ? 0.8 : -0.8)];
      await s.klick(...await hier(ort));
      await s.ruhig();
      assert.deepEqual([(await d()).setzt, (await d()).wahl, (await da()).length], [art, [i], i + 1]);
      await s.taste("Escape", 0, 27);
    }
    assert.equal((await d()).setzt, null);
    await s.bis("['laub', 'busch', 'ziegel', 'holz', 'karo', 'gras'].every((n) => editor.deko().bilder.includes('bild:muster_' + n))");
    assert.equal(await gesperrt(), false);
    await s.bild("11b-alle-teile");
    await zurueck(10);
    assert.deepEqual([await da(), (await z()).stuetzen], [[], anfang.stuetzen]);
    // two houses in a row: the second looks like the first; dragged, turned, an edge pulled, copied, deleted
    await s.auf("#deko-neu");
    await s.auf("#deko-haus");
    await s.bis("editor.deko().setzt === 'haus'");
    const platz = [start[0], start[1] + 2.2];
    await s.klick(...await hier(platz));
    await s.ruhig();
    await s.taste("Escape", 0, 27);
    await s.js(`editor.naeher(${JSON.stringify(platz)}, 90)`);
    await s.klick(...await hier(platz));
    let [e] = await da(), g = (await h()).griffe;
    assert.deepEqual([(await d()).wahl, await text("#deko h2"), Object.keys(g).sort()], [[0], "Haus 1", ["dreh", "hinten", "links", "rechts", "vorn"]]);
    await s.ziehe(await hier(platz), (await hier([platz[0] + 0.5, platz[1]])));
    [e] = await da();
    assert.ok(Math.abs(e.mitte[0] - platz[0] - 0.5) < 0.02 && Math.abs(e.mitte[1] - platz[1]) < 0.02);
    g = (await h()).griffe;
    await s.ziehe(g.dreh, [g.dreh[0] - 40, g.dreh[1] + 50]);
    const gedreht = (await da())[0];
    assert.ok(gedreht.drehung !== e.drehung && Number.isInteger(gedreht.drehung));
    g = (await h()).griffe;
    await s.ziehe(g.vorn, [g.vorn[0] + (g.vorn[0] - g.hinten[0]) / 4, g.vorn[1] + (g.vorn[1] - g.hinten[1]) / 4]);
    assert.deepEqual((await da())[0].masse, { breite: 1200, laenge: 1500, hoehe: 900 });
    await s.bild("11c-haus");
    for (const [feld, wert] of [["hoehe", "1300"], ["ueber", "40"], ["drehung", "15"]]) {
      await s.tippe("#deko-" + feld, wert);
      await s.taste("Enter", 0, 13);
      await s.ruhig();
    }
    await s.js("(() => { const f = document.querySelector('#deko-wahl-dach'); f.value = 'flach'; f.dispatchEvent(new Event('change')); document.activeElement.blur(); })()");
    await s.ruhig();
    [e] = await da();
    assert.deepEqual([e.masse.hoehe, e.ueber, e.drehung, e.wahl], [1300, 40, 15, { dach: "flach" }]);
    await s.taste("d", 2, 68);
    await s.ruhig();
    assert.equal((await da()).length, 2, JSON.stringify([await d(), s.fehler, await text("#liste")]));
    assert.deepEqual([(await da()).length, (await d()).wahl, (await da())[1].masse], [2, [1], e.masse]);
    await s.taste("Delete", 0, 46);
    await s.ruhig();
    assert.deepEqual([(await da()).length, (await d()).wahl], [1, []]);
    // in space, and in the drive
    await s.taste("f", 0, 70);
    await s.js(`editor.naeher(${JSON.stringify(e.mitte)}, 0)`);
    await s.klick(...await auf3d(await s.js("(() => { const v = editor.form().deko[0].flaechen.at(-1).v; return [0, 1, 2].map((k) => v.reduce((w, p) => w + p[k], 0) / v.length); })()")));
    assert.deepEqual([(await d()).wahl, (await h()).auswahl, await s.js("editor.wahl()")], [[0], [], []]);
    await s.bild("11d-haus-3d");
    await s.auf("#fahrt-an");
    await s.bild("11e-fahrt");
    await s.auf("#fahrt-frei");
    // a ground does not catch the mouse: dragging moves the picture, a click chooses it
    await s.taste("Escape", 0, 27);
    await s.auf("#deko-neu");
    await s.auf("#deko-boden");
    await s.bis("editor.deko().setzt === 'boden'");
    const wiese = [e.mitte[0] - 2.5, e.mitte[1]];
    await s.klick(...await hier(wiese));
    await s.ruhig();
    await s.taste("Escape", 0, 27);
    await s.taste("Escape", 0, 27);
    const vorZug = await z(), griffbereit = await hier(wiese);
    await s.ziehe(griffbereit, [griffbereit[0] + 30, griffbereit[1] + 30]);
    assert.deepEqual([await z(), (await d()).wahl], [vorZug, []]);
    assert.ok(Math.abs((await hier(wiese))[0] - griffbereit[0] - 30) < 1);
    await s.klick(...await hier(wiese));
    assert.deepEqual((await d()).wahl, [1]);
    // in the way: a hint that leads there
    await s.auf("#deko-neu");
    await s.auf("#deko-kiste");
    await s.bis("editor.deko().setzt === 'kiste'");
    await s.klick(...await hier(await s.js("editor.form().mitte[3]")));
    await s.taste("Escape", 0, 27);
    await s.bis("document.querySelector('#liste').textContent.includes('Kiste 1 ragt in die Fahrbahn')");
    await s.taste("Escape", 0, 27);
    await s.js("[...document.querySelectorAll('#liste button')].find((b) => b.textContent.startsWith('Kiste 1')).click()");
    assert.deepEqual((await d()).wahl, [2]);
    await s.taste("Delete", 0, 46);
    await s.ruhig();
    // looks: Escape changes nothing, also after trying colours; every choice is one step
    const oval = await z(), stil = async () => { const j = await z(); return [j.einstellungen.wand, j.einstellungen.boden, j.deko[0].stile.dach]; };
    await s.auf("#wand-0");
    await s.bis("document.querySelector('#reiter-farbe')?.getAttribute('aria-selected') === 'true'");
    await s.js("(() => { const f = document.querySelector('#auswahl-farbe'); f.value = '#00ff00'; f.dispatchEvent(new Event('input')); })()");
    await s.ruhig();
    assert.equal((await z()).einstellungen.wand[0], "farbe:00ff00");
    await s.bild("12a-farbe");
    await s.taste("Escape", 0, 27);
    await zu();
    assert.deepEqual(await z(), oval);
    // the keyboard alone: to the patterns, and one of them
    await s.auf("#wand-0");
    await s.bis("document.querySelector('#reiter-farbe')");
    await s.js("document.querySelector('#reiter-farbe').focus()");
    await s.taste("ArrowRight", 0, 39);
    await s.bis("document.querySelectorAll('#auswahl-flaeche .kachel').length === 38");
    await s.bild("12b-muster");
    await s.js("[...document.querySelectorAll('.kachel')].find((k) => k.textContent === 'Ziegel').click()");
    await zu();
    await s.auf("#wand-gleich");
    await s.ruhig();
    // an own picture, made smaller; one that is none
    await s.auf("#boden-0");
    await s.bis("document.querySelector('#reiter-bild')");
    await s.auf("#reiter-bild");
    await s.js(`(() => { const echt = HTMLInputElement.prototype.click; HTMLInputElement.prototype.click = function () { HTMLInputElement.prototype.click = echt;
      const d = new DataTransfer(); d.items.add(new File(["kein Bild"], "brief.txt")); this.files = d.files; this.onchange(); }; })()`);
    await s.auf("#auswahl-laden");
    await s.bis("document.querySelector('dialog .fehler[role=alert]').textContent === 'Diese Datei ist kein Bild, das der Browser öffnen kann.'");
    await datei(400, 200, "Mein Teppich.png", "g.fillStyle = '#8020c0'; g.fillRect(0, 0, 400, 200); g.fillStyle = '#f0e040'; g.fillRect(0, 0, 200, 100)");
    await s.auf("#auswahl-laden");
    await zu();
    const teppich = (await z()).einstellungen.boden[0];
    assert.deepEqual((await z()).bilder[teppich.slice(5)].size, [256, 128]);
    // a large one with its rims made alike: "HD" stands at it, not at the small one, which comes back
    await s.auf("#boden-0");
    await s.bis("document.querySelector('#auswahl-nahtlos')");
    await s.auf("#auswahl-nahtlos");
    await datei(600, 600, "Grosse Wiese.png", "const v = g.createLinearGradient(0, 0, 600, 0); v.addColorStop(0, '#103010'); v.addColorStop(1, '#80f080'); g.fillStyle = v; g.fillRect(0, 0, 600, 600)");
    await s.auf("#auswahl-laden");
    await zu();
    assert.notEqual((await z()).einstellungen.boden[0], teppich);
    await s.ruhig();
    await s.auf("#boden-0");
    await s.bis("document.querySelector('#auswahl-nahtlos')");
    assert.deepEqual(await s.js("[...document.querySelectorAll('#auswahl-flaeche .kachel')].map((k) => [k.textContent.includes('teppich'), !!k.querySelector('.hd')])"), [[false, true], [true, false]]);
    await s.bild("12b-hd");
    await s.js("[...document.querySelectorAll('#auswahl-flaeche .kachel')].find((k) => k.textContent.includes('teppich')).click()");
    await zu();
    assert.equal((await z()).einstellungen.boden[0], teppich);
    // from the collection: only the roads, and one of them
    await s.auf("#boden-0");
    await s.bis("document.querySelector('#reiter-sammlung')");
    await s.auf("#reiter-sammlung");
    await s.bis("document.querySelectorAll('#auswahl-flaeche .kachel').length > 200");
    await s.js("document.querySelector('#auswahl-arten button[value=strasse]').click()");
    await s.bis("(() => { const b = [...document.querySelectorAll('#auswahl-flaeche .kachel img')]; return b.length > 10 && b.length < 40 && b[0].complete && b[0].naturalWidth === 512; })()");
    await s.bild("12b-sammlung");
    await s.js("[...document.querySelectorAll('#auswahl-flaeche .kachel')].find((k) => k.textContent === 'Küstenstraße').click()");
    await zu();
    assert.equal((await z()).einstellungen.boden[0], "bild:kuestenstrasse");
    assert.deepEqual((await z()).bilder.kuestenstrasse, { file: "textures/eigene/kuestenstrasse.png", size: [128, 128], seite: 128 });
    await s.ruhig();
    await s.bild("12b-kueste");
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.equal((await z()).einstellungen.boden[0], teppich);
    // a texture of the game on an obstacle
    await s.taste("h", 0, 72);
    await s.klick(...await hier(await s.js("(() => { const { mitte, links } = editor.form(); return [0, 1].map((k) => mitte[3][k] * 0.55 + links[3][k] * 0.45); })()")));
    await s.ruhig();
    await s.auf("#hindernis-stil");
    await s.bis("document.querySelector('#reiter-spiel')");
    await s.auf("#reiter-spiel");
    await s.bis("document.querySelector('#auswahl-flaeche').textContent.startsWith('Die Texturen dieser Vorlage passen nicht auf Hindernisse.')");
    await s.auf("#reiter-muster");
    await s.bis("document.querySelectorAll('.kachel').length === 38");
    await s.js("[...document.querySelectorAll('.kachel')].find((k) => k.textContent === 'Karo').click()");
    await zu();
    assert.equal((await stehen())[0].stil, "bild:muster_karo");
    // a texture of the game on the roof
    await s.taste("Escape", 0, 27);
    await s.klick(...await hier(e.mitte));
    await s.auf("#deko-stil-dach");
    await s.bis("document.querySelector('#reiter-spiel')");
    await s.auf("#reiter-spiel");
    await s.bis("document.querySelectorAll('.kachel').length === 4");
    assert.equal(await s.js("document.querySelector('.kachel').textContent"), "128 × 128");
    await s.js("document.querySelector('.kachel').click()");
    await zu();
    const textur = (await da())[0].stile.dach;
    assert.ok(/^[0-9a-f]{4}_/.test(textur), JSON.stringify([textur, await d(), await da()]));
    assert.deepEqual(await stil(), [["bild:muster_ziegel", "bild:muster_ziegel"], [teppich, oval.einstellungen.boden[1] ?? oval.einstellungen.boden[0]], textur]);
    await s.bis("editor.deko().platz?.belegt > 0");
    await umwegDa();
    // the pictures are on it in space as well: brick on a wall has light and dark places
    await s.js(`editor.naeher(${JSON.stringify(await s.js("editor.form().mitte[8]"))}, 0)`);
    await s.taste("Escape", 0, 27);
    await s.bild("12c-fertig");
    const punkte = await s.js(`new Promise((fertig) => { const c = document.querySelector("#raum canvas"), g = document.createElement("canvas").getContext("2d");
      Object.assign(g.canvas, { width: c.width, height: c.height }); editor.maleRaum(); g.drawImage(c, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height).data, farben = new Map();
      for (let i = 0; i < d.length; i += 4) { const f = [d[i], d[i + 1], d[i + 2]].join(); farben.set(f, (farben.get(f) ?? 0) + 1); }
      fertig([...farben]); })`);
    const zahl = (f) => new Map(punkte).get(f) ?? 0;
    assert.ok(zahl("128,32,192") > 200 && zahl("240,224,64") > 200, "Teppich auf der Straße: " + JSON.stringify(punkte.sort((a, b) => b[1] - a[1]).slice(0, 12)));
    for (const [name, wie] of [["12d-dunkel", { features: [{ name: "prefers-color-scheme", value: "dark" }] }], ["12e-hell", { features: [] }]]) {
      await s.ruf("Emulation.setEmulatedMedia", wie);
      if (name === "12e-hell") await s.ruf("Emulation.setDeviceMetricsOverride", { width: 900, height: 700, deviceScaleFactor: 1, mobile: false });
      await s.auf("#boden-0");
      await s.bis("document.querySelector('#auswahl-platz') && document.querySelector('.kachel')");
      assert.ok((await text("#auswahl-platz")).startsWith("Bilder belegen "));
      await s.bild(name);
      await s.taste("Escape", 0, 27);
      await s.bis("!document.querySelector('dialog').open");
    }
    await s.ruf("Emulation.clearDeviceMetricsOverride");
    const fertig = await z();
    await zurueck(8);
    assert.deepEqual(await z(), oval);
    for (let i = 0; i < 8; i++) { await s.taste("Z", 10, 90); await s.ruhig(); }
    assert.deepEqual(await z(), fertig);
    // saved: the file names what is used; opened again it is the same
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    const datenSatz = JSON.parse(readFileSync(join(ordner, "track.json")));
    assert.deepEqual(Object.keys(datenSatz.images).sort(), ["muster_gras", "muster_karo", "muster_ziegel", teppich.slice(5)].sort());
    assert.deepEqual(datenSatz.decor.map((t) => t.name), ["haus_1", "boden_1"]);
    await s.ruf("Page.reload");
    await titel("Strecke öffnen");
    await knopf("Küchentisch");
    await s.bis("editor.form() && !document.querySelector('dialog').open");
    await s.ruhig();
    const wieder = await z(), ohne = (l) => l.map(({ eintrag, ...rest }) => rest);
    assert.deepEqual([ohne(wieder.deko), wieder.einstellungen, wieder.hindernisse.map((x) => x.stil)], [ohne(fertig.deko), fertig.einstellungen, ["bild:muster_karo"]]);
    await umwegDa();
    await s.auf("#bauen");
    await s.bis("!document.querySelector('#balken').hidden && document.querySelector('#lage').textContent.startsWith('Die Strecke wird gebaut')");
    await s.bild("12f-balken");
    await s.bis("document.querySelector('#liste').textContent.includes('Gebaut.') || document.querySelector('#liste').textContent.includes('nicht geklappt')");
    assert.ok((await text("#liste")).includes("Gebaut."), await text("#liste"));
    assert.ok(!(await text("#liste")).includes("nicht geklappt"), await text("#liste"));
    assert.ok(await s.js("document.querySelector('#balken').hidden && !editor.stand().holt"));
    // a picture is gone: the button is empty; loaded again it is back at once
    const knopffarbe = () => s.js(`(() => { const c = document.querySelector("#boden-0 canvas"); return [...c.getContext("2d").getImageData(c.width * 3 / 4, c.height / 2, 1, 1).data].join(); })()`);
    const vorher = await knopffarbe(), weg = join(ordner, datenSatz.images[teppich.slice(5)].file);
    assert.equal(vorher, "128,32,192,255");
    rmSync(weg);
    await s.ruf("Page.reload");
    await titel("Strecke öffnen");
    await knopf("Küchentisch");
    await s.bis("editor.form() && !document.querySelector('dialog').open");
    await s.bis("document.querySelector('#liste').textContent.includes('fehlt oder ist beschädigt')");
    assert.notEqual(await knopffarbe(), vorher);
    await s.auf("#boden-0");
    await s.bis("document.querySelector('#reiter-bild')");
    await s.auf("#reiter-bild");
    await datei(400, 200, "Mein Teppich.png", "g.fillStyle = '#8020c0'; g.fillRect(0, 0, 400, 200); g.fillStyle = '#f0e040'; g.fillRect(0, 0, 200, 100)");
    await s.auf("#auswahl-laden");
    await zu();
    await pause(300);
    assert.deepEqual([existsSync(weg), await knopffarbe()], [true, vorher]);
    // how fast with a hundred parts, here and on a long way
    for (const [name, punkte] of [["Hundert", null], ["Weit", lang()]]) {
      const j = JSON.parse(readFileSync(join(ordner, "track.json")));
      if (punkte) { j.strasse.punkte = punkte; j.blocks = []; }
      mkdirSync(join(strecken, name));
      writeFileSync(join(strecken, name, "track.json"), JSON.stringify(j));
      spawnSync("cp", ["-r", join(ordner, "textures"), join(strecken, name)]);
      const { status, stderr } = spawnSync("python3", ["-c", `import sys
from tools.mmtrack import schmuck, store
p, stamp = store.load(sys.argv[1])
s = p.state()
arten = list(schmuck.PARTS)
def teil(i):
    q = schmuck.PARTS[arten[i % 7]]
    return {"art": arten[i % 7], "mitte": [2.0 + i % 20 * 1.4, -4.0 - i // 20 * 5.0], "drehung": 0.0, "ueber": 0, "masse": {k: v[2] for k, v in q.sizes.items()},
            "stile": {k: v if v.startswith("farbe") else "bild:muster_ziegel" for k, v in q.looks.items()}, "wahl": {k: v[0] for k, v in q.options.items()}, "eintrag": None}
s["deko"] = [teil(i) for i in range(100)]
store.save(sys.argv[1], p, s, stamp)`, join(strecken, name)], { encoding: "utf8" });
      assert.equal(status, 0, stderr);
      await oeffneAndere(name);
      await s.bis(`!document.querySelector('dialog').open && document.querySelector('#titel').textContent.startsWith('${name}')`);
      await s.ruhig();
      assert.equal((await da()).length, 100);
      const t = await reaktion(s);
      await s.bild("13-" + name.toLowerCase());
      console.log(`Reaktion mit 100 Teilen, ${await s.js("editor.form().laenge")} lang: ${t[0]} / ${t[1]} ms`);
      await zurueck(1);
      await s.taste("s", 2, 83);
      await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    }
  }
  /** Another language: nothing that is open gets lost, and everything fits: MMTRACK_TEIL=sprache. */
  async function sprachen() {
    const text = (wahl) => s.js(`document.querySelector(${JSON.stringify(wahl)})?.textContent ?? null`), eng = [];
    const gewechselt = async (sprache) => {
      await waehle(s, "#sprache", sprache);
      await s.bis(`document.documentElement.lang === "${sprache}" && !editor.stand().wechselt && editor.stand().ruhig && editor.menue()`, sprache);
    };
    const fotografiere = async (sprache, was) => {
      for (const [breit, hoch] of [[1440, 900], [1100, 700]]) {
        await s.ruf("Emulation.setDeviceMetricsOverride", { width: breit, height: hoch, deviceScaleFactor: 1, mobile: false });
        await pause(120);
        eng.push(...(await zuEng(s)).map((x) => `${sprache} ${was} ${breit}: ${x}`));
        await s.bild(`20-${was}-${sprache}-${breit}`);
      }
      await s.ruf("Emulation.clearDeviceMetricsOverride");
    };
    // two steps, not saved, one of them taken back; an error as well
    const p = await s.punkt(2);
    await s.ziehe(p, [p[0] + 30, p[1]]);
    const eins = await z();
    await s.ziehe(await s.punkt(2), [p[0] + 60, p[1] + 10]);
    const zwei = await z();
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.deepEqual(await z(), eins);
    const kopf = { de: "Punkt 3", en: "Point 3", fr: "Point 3", es: "Punto 3", it: "Punto 3" }, bauen = { de: "Bauen", en: "Build", fr: "Construire", es: "Construir", it: "Costruisci" };
    for (const sprache of ["en", "fr", "es", "it", "de"]) {
      await s.klick(...await s.punkt(2));
      await gewechselt(sprache);
      assert.deepEqual([await z(), await s.js("editor.wahl()"), await text("#panel h2"), await text("#bauen")], [eins, [2], kopf[sprache], bauen[sprache]]);
      assert.ok((await text("#titel")).startsWith("Küchentisch (") && !await s.js("document.querySelector('#vor').disabled"));
      assert.deepEqual(JSON.parse(readFileSync(join(tmp, "config", readdirSync(join(tmp, "config")).find((n) => n.endsWith(".json"))))).sprache, sprache);
    }
    await s.taste("Z", 10, 90);
    await s.ruhig();
    assert.deepEqual(await z(), zwei);
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    // a note of the page itself changes as well
    await gewechselt("es");
    assert.ok((await text("#liste")).includes("Guardado"));
    // things to look at: an obstacle, a house, then a road too narrow
    await s.auf("#hindernis-neu");
    await s.klick(...await hier((await z()).stuetzen[0].ort));
    await s.ruhig();
    await s.auf("#deko-neu");
    await s.auf("#deko-haus");
    await s.bis("editor.deko().setzt === 'haus'");
    await s.klick(...await hier([(await z()).stuetzen[0].ort[0], (await z()).stuetzen[0].ort[1] + 3]));
    await s.ruhig();
    await s.taste("Escape", 0, 27);
    await umwegDa();
    await s.bis("editor.stand().holt === 0");
    const gut = await z();
    const zeige = {
      strecke: async () => { await s.taste("Escape", 0, 27); }, hindernis: async () => { await s.klick(...await hier(gut.hindernisse[0].mitte)); },
      haus: async () => { await s.klick(...await hier(gut.deko[0].mitte)); }, punkt: async () => { await s.klick(...await s.punkt(3)); },
    };
    for (const sprache of ["de", "en", "fr", "es", "it"]) {
      await s.taste("Escape", 0, 27);
      await gewechselt(sprache);
      for (const [was, tu] of Object.entries(zeige)) {
        await s.taste("Escape", 0, 27);
        await tu();
        await s.ruhig();
        await fotografiere(sprache, was);
      }
      await s.taste("Escape", 0, 27);
      await s.taste("d", 0, 68);
      await fotografiere(sprache, "dekomenue");
      await s.taste("Escape", 0, 27);
      await s.js("document.querySelector('#boden-0').click()");
      await s.bis("document.querySelector('dialog').open");
      for (const [reiter, id] of [[0, "farbe"], [1, "muster"], [2, "bild"]]) {
        await s.js(`document.querySelectorAll("dialog [role=tab]")[${reiter}].click()`);
        await pause(400);
        await fotografiere(sprache, "aussehen-" + id);
      }
      await s.taste("Escape", 0, 27);
      await s.bis("!document.querySelector('dialog').open");
      // the error
      await s.klick(...await s.punkt(3));
      await s.tippe("#punkt-hoehe", "30000");
      await s.js("document.activeElement.blur()");
      await s.ruhig();
      assert.ok(await gesperrt(), sprache);
      await fotografiere(sprache, "fehler");
      while (JSON.stringify(await z()) !== JSON.stringify(gut)) { await s.js("document.activeElement.blur()"); await s.taste("z", 2, 90); await s.ruhig(); }
      // questions
      await s.js("document.querySelector('#einrichten').click()");
      await s.bis("document.querySelector('dialog').open");
      await fotografiere(sprache, "ungespeichert");
      await s.taste("Escape", 0, 27);
      await s.bis("!document.querySelector('dialog').open");
    }
    await gewechselt("de");
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    for (const sprache of ["de", "en", "fr", "es", "it"]) {
      await gewechselt(sprache);
      await s.ruf("Page.reload");
      await s.bis(`document.querySelector("dialog[open] h2") && document.documentElement.lang === "${sprache}"`);      // remembered
      await fotografiere(sprache, "oeffnen");
      await s.js("document.querySelector('dialog .fuss .haupt').click()");
      await s.bis("document.querySelector('#neu-eigen')");
      await fotografiere(sprache, "neu");
      await s.js("document.querySelector('#neu-eigen').click()");
      await s.bis("document.querySelector('#neu-name')");
      await fotografiere(sprache, "neu-eigen");
      await s.taste("Escape", 0, 27);
      await s.bis("!document.querySelector('dialog').open");
      await s.bis("!document.querySelector('#einrichten').disabled");
      await s.js("document.querySelector('#einrichten').click()");
      await s.bis("document.querySelector('#feld-cue')");
      await fotografiere(sprache, "ordner");
      await s.taste("Escape", 0, 27);
      await s.bis("!document.querySelector('dialog').open");
      await s.bis("!document.querySelector('#oeffnen').disabled");
      await s.js("document.querySelector('#oeffnen').click()");
      await s.bis("document.querySelector('dialog .auswahl button')");
      await s.js("document.querySelector('dialog .auswahl button').click()");
      await s.bis("editor.form() && !document.querySelector('dialog').open");
      await s.ruhig();
    }
    await gewechselt("de");
    // a track that comes with the editor: a copy of it, and another one the second time
    for (const name of ["Tortenschlacht", "Tortenschlacht 2"]) {
      await s.auf("#oeffnen");
      await titel("Strecke öffnen");
      await s.bis("[...document.querySelectorAll('#beispiele img')].every((b) => b.naturalWidth)");
      await s.auf("#beispiel-tortenschlacht");
      await s.bis(`editor.form() && !document.querySelector('dialog').open && document.querySelector('#titel').textContent.startsWith('${name}')`);
      await s.ruhig();
      assert.ok(existsSync(join(strecken, name, "track.json")) && !(await gesperrt()), name);
    }
    await s.bild("21-beispiel");
    assert.deepEqual(eng, []);
  }

  /** A circuit of the game with things on it and another floor: MMTRACK_TEIL=umbau. */
  async function umbau() {
    const text = (wahl) => s.js(`document.querySelector(${JSON.stringify(wahl)})?.textContent ?? null`), da = (wahl) => s.js(`!!document.querySelector(${JSON.stringify(wahl)})?.offsetWidth`);
    const k = () => s.js("editor.kulisse()"), ohne = (l) => l.map(({ eintrag, unten = null, ...rest }) => ({ unten, ...rest }));
    const WERKZEUG = ["#boden-0", "#wandhoehe", "#umdrehen", "#hoehe"];
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    await s.auf("#neu");
    await titel("Neue Strecke");
    await s.bild("14a-art");
    await knopf("Strecke des Spiels umbauen");
    await titel("Strecke des Spiels umbauen");
    assert.equal(await s.js("document.querySelector('#neu-vorlage').options.length"), 41);
    await s.tippe("#neu-name", "Umbau");
    const heisst = await s.js("(() => { const f = document.querySelector('#neu-vorlage'); f.value = 'SLICDICE'; return f.selectedOptions[0].textContent; })()");
    await s.bild("14b-neu");
    await knopf("Anlegen");
    await s.bis("!document.querySelector('dialog').open && editor.kulisse()", "Kulisse");
    await s.ruhig();
    assert.equal(await text("#titel"), "Umbauumgebaut: " + heisst);
    assert.equal(await text("#lage"), "Bereit zum Bauen.");
    for (const w of WERKZEUG) assert.ok(!await da(w), w);
    assert.ok(!await da("#deko-boden"));
    const anfang = await z(), form = await s.js("editor.form()"), { texturen, blicke } = await k();
    assert.deepEqual([anfang.stuetzen, [form.mitte.length === blicke, blicke > 30, texturen.length > 50, (await s.js("editor.raum()")).dreiecke > 5000]], [[], [true, true, true, true]]);
    await s.bild("14c-strecke");
    // on the line, turned the way it goes; the others go round it
    const stelle = Math.round(form.mitte.length / 3), [a, b] = [form.mitte[stelle], form.mitte[stelle + 1]];
    await s.js(`editor.naeher(${JSON.stringify(a)}, 90)`);
    await s.taste("h", 0, 72);
    await s.klick(...await hier(a));
    await s.ruhig();
    let [kiste] = await stehen();
    const grad = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI;
    assert.ok(Math.abs((kiste.drehung - grad + 540) % 360 - 180) < 40, `${kiste.drehung} / ${grad}`);
    await umwegDa();
    assert.notDeepEqual((await h()).linie, form.mitte);
    await s.bild("14d-hindernis");
    let g = (await h()).griffe;
    await s.ziehe(g.dreh, [g.dreh[0] - 30, g.dreh[1] + 40]);
    assert.notEqual((await stehen())[0].drehung, kiste.drehung);
    const gemalt = (await k()).gemalt;
    await s.ziehe(await hier(kiste.mitte), await hier([kiste.mitte[0] + 0.2, kiste.mitte[1] + 0.1]));
    assert.equal((await k()).gemalt, gemalt, "die Strecke wird beim Ziehen nicht neu gemalt");
    const gezogen = (await stehen())[0];
    assert.ok(Math.abs(gezogen.mitte[0] - kiste.mitte[0] - 0.2) < 0.02);
    // the others drive on as they did, or not
    await s.taste("Escape", 0, 27);
    await s.auf("#linie-weicht");
    await s.ruhig();
    assert.deepEqual([(await z()).einstellungen.linie, (await h()).linie], ["aus", form.mitte]);
    await s.taste("z", 2, 90);
    await umwegDa();
    // a house beside it
    await s.auf("#deko-neu");
    await s.auf("#deko-haus");
    await s.bis("editor.deko().setzt === 'haus'");
    const [u, v] = [b[0] - a[0], b[1] - a[1]], l = Math.hypot(u, v), neben = [a[0] - v / l * 1.6, a[1] + u / l * 1.6];
    await s.klick(...await hier(neben));
    await s.ruhig();
    await s.taste("Escape", 0, 27);
    await s.taste("Escape", 0, 27);
    assert.equal((await z()).deko.length, 1);
    // the floor: a tile of the list, and what one clicks in space, is the same thing in both views
    const boden = texturen.find((t) => t.tauschbar).stil;
    await s.auf(`.texturen [data-stil="${boden}"]`);
    await s.bis(`document.querySelector('#textur-ersetzen') && document.querySelector('.texturen [data-stil="${boden}"]').ariaPressed === "true"`);
    assert.equal((await k()).textur, boden);
    await s.bild("14e-textur");
    await s.taste("Escape", 0, 27);
    assert.equal((await k()).textur, null);
    const flaeche = await s.js("(() => { const r = document.querySelector('#raum canvas').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * 0.6]; })()");
    await s.klick(...flaeche);
    const getroffen = (await k()).textur;
    assert.ok(texturen.some((t) => t.stil === getroffen), "Klick in 3D");
    await s.auf(`.texturen [data-stil="${boden}"]`);
    await s.bis(`document.querySelector('#textur-ersetzen') && document.querySelector('.texturen [data-stil="${boden}"]').ariaPressed === "true"`);
    await s.auf("#textur-ersetzen");
    await titel("Textur ersetzen");
    await s.bis("document.querySelectorAll('dialog .kachel').length === 38");
    assert.deepEqual(await s.js("[...document.querySelectorAll('[role=tab]')].map((t) => t.textContent)"), ["Muster", "Sammlung", "Eigenes Bild"]);
    await s.js("[...document.querySelectorAll('dialog .kachel')].find((e) => e.textContent === 'Gras').click()");
    await zu();
    assert.deepEqual((await z()).tausch, { [boden]: "bild:muster_gras" });
    await s.bis("editor.deko().bilder.includes('bild:muster_gras')");
    await s.taste("Escape", 0, 27);
    await s.taste("f", 0, 70);
    await umwegDa();
    await s.bild("14f-gras");
    const gruen = await s.js(`new Promise((fertig) => { const c = document.querySelector("#raum canvas"), g = document.createElement("canvas").getContext("2d");
      Object.assign(g.canvas, { width: c.width, height: c.height }); editor.maleRaum(); g.drawImage(c, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height).data; let n = 0;
      for (let i = 0; i < d.length; i += 4) n += d[i + 1] > 1.25 * d[i] && d[i + 1] > 1.25 * d[i + 2] && d[i + 1] > 40;
      fertig(n / (d.length / 4)); })`);
    assert.ok(gruen > 0.03, "grüner Boden: " + gruen);
    // back to the beginning and forth again: placed, turned, moved, house, floor, and one more
    await s.auf(`.texturen [data-stil="${boden}"]`);
    await s.bis(`document.querySelector('#textur-original') && document.querySelector('.texturen [data-stil="${boden}"]').ariaPressed === "true"`);
    await s.auf("#textur-original");
    await s.ruhig();
    assert.deepEqual((await z()).tausch, {});
    const fertig = await z();
    for (let i = 0; i < 6; i++) { await s.taste("z", 2, 90); await s.ruhig(); }
    assert.deepEqual(await z(), anfang);
    for (let i = 0; i < 8; i++) { await s.taste("Z", 10, 90); await s.ruhig(); }
    assert.deepEqual(await z(), fertig);
    await s.taste("z", 2, 90);
    await s.ruhig();
    const gras = await z();
    // saved, opened again, built
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    await s.ruf("Page.reload");
    await titel("Strecke öffnen");
    assert.ok((await text("dialog")).includes("umgebaut: " + heisst));
    await s.bild("14g-oeffnen");
    await knopf("Umbau");
    await s.bis("!document.querySelector('dialog').open && editor.kulisse()");
    await s.ruhig();
    const wieder = await z();
    assert.deepEqual([wieder.tausch, wieder.einstellungen, ohne(wieder.hindernisse), ohne(wieder.deko)], [gras.tausch, gras.einstellungen, ohne(gras.hindernisse), ohne(gras.deko)]);
    await umwegDa();
    await s.auf("#bauen");
    await s.bis("document.querySelector('#liste').textContent.includes('Gebaut.') || document.querySelector('#liste').textContent.includes('nicht geklappt')");
    assert.ok((await text("#liste")).includes("Gebaut."), await text("#liste"));
    assert.ok(!(await text("#liste")).includes("nicht geklappt"), await text("#liste"));
    // how fast with twenty obstacles and fifty parts
    const { status, stderr } = spawnSync("python3", ["-c", `import sys
from tools.mmtrack import disc, schmuck, store
p, stamp = store.load(sys.argv[1], lambda t: disc.read_file(sys.argv[2], disc.find(sys.argv[2], t + ".GT")))
s, line = p.state(), p.shape(p.state())["linie"]
arten = [a for a in schmuck.PARTS if a != "boden"]
def teil(i):
    q, (x, y, _) = schmuck.PARTS[arten[i % 7]], line[i * len(line) // 50]
    return {"art": arten[i % 7], "mitte": [x + 1.5, y], "drehung": 0.0, "ueber": 0, "masse": {k: v[2] for k, v in q.sizes.items()},
            "stile": {k: v if v.startswith("farbe") else "farbe:808080" for k, v in q.looks.items()}, "wahl": {k: v[0] for k, v in q.options.items()}, "eintrag": None}
s["deko"] = [teil(i) for i in range(50)]
s["hindernisse"] = [dict(s["hindernisse"][0], mitte=line[(i * 2 + 1) * len(line) // 40][:2], eintrag=None, unten=None) for i in range(20)]
store.save(sys.argv[1], p, s, stamp)`, join(strecken, "Umbau"), cue], { encoding: "utf8" });
    assert.equal(status, 0, stderr);
    await oeffneAndere("Umbau");
    await s.bis("!document.querySelector('dialog').open && editor.kulisse() && editor.zustand().hindernisse.length === 20");
    await s.ruhig();
    const eins = (await stehen())[4].mitte;
    await s.js(`editor.naeher(${JSON.stringify(eins)}, 60)`);
    await s.klick(...await hier(eins));
    assert.deepEqual((await h()).auswahl, [4]);
    const [x, y] = await hier(eins);
    await s.maus("mousePressed", x, y);
    await s.maus("mouseMoved", x + 5, y);
    await s.ruhig();
    await s.js(`window.zeiten = []; addEventListener("pointermove", () => {
      const seit = performance.now(), alt = JSON.stringify(editor.form().hindernisse[4].ring);
      const schau = () => (JSON.stringify(editor.form().hindernisse[4].ring) !== alt ? requestAnimationFrame(() => zeiten.push(performance.now() - seit)) : setTimeout(schau));
      setTimeout(schau);
    }, true)`);
    for (let i = 0; i < 40; i++) { await s.maus("mouseMoved", x + 6 + i, y + i % 7); await s.bis(`zeiten.length > ${i}`); }
    await s.maus("mouseReleased", x + 45, y + 4);
    await s.ruhig();
    const zeiten = (await s.js("zeiten")).sort((p, q) => p - q);
    console.log(`Reaktion auf einer Strecke des Spiels mit 20 Hindernissen und 50 Teilen: ${Math.round(zeiten[20])} / ${Math.round(zeiten[37])} ms`);
    await s.bild("14h-voll");
    await s.taste("z", 2, 90);
    await s.ruhig();
    // an own road has all its tools again
    await oeffneAndere("Küchentisch");
    await s.bis("!document.querySelector('dialog').open && editor.zustand().stuetzen.length");
    await s.ruhig();
    for (const w of WERKZEUG) assert.ok(await da(w), w);
    assert.equal(await k(), null);
    assert.equal(await s.js("document.querySelector('#deko-boden').parentElement.hidden"), false);
    await s.bild("14i-eigene");
  }
  async function umher() {
    // nothing, the ground of the template, or a room of its own: chosen, changed, undone, saved and opened again
    const e = async () => (await z()).einstellungen, art = (wert) => waehle(s, "#umgebung", wert), da = () => s.js("Boolean(document.querySelector('#raum-rand'))");
    const fertig = () => s.bis("editor.zustand().einstellungen.raum && !editor.stand().arbeit && !editor.stand().holt && editor.stand().ruhig", "Raum");
    const vorher = await z();
    assert.equal(await da(), false);
    await art("raum");
    await fertig();
    await s.ruhig();
    const garten = (await e()).raum;
    assert.deepEqual([(await e()).hintergrund, garten.wand.length, garten.wand[0].length, garten.licht, garten.moebel.length > 4, await da()], [false, 1, 4, true, true, true]);
    await s.bis("editor.raum().dreiecke > 400");
    assert.deepEqual(await s.js("[editor.umher().eigen, editor.umher().ohne]"), [true, 0]);
    await s.bild("20a-garten");
    await s.taste("z", 2, 90);                             // one step, with all its pictures
    await s.ruhig();
    assert.deepEqual(await z(), vorher);
    await art("raum");
    await fertig();
    for (const [id, viele] of [["kueche", 3], ["kinderzimmer", 4]]) {
      const alt = JSON.stringify((await e()).raum);
      await s.auf("#raum-" + id);
      await s.bis(`JSON.stringify(editor.zustand().einstellungen.raum) !== ${JSON.stringify(alt)}`);
      await fertig();
      await s.ruhig();
      assert.equal((await e()).raum.wand[0].length, viele);
      await s.bild("20b-" + id);
    }
    // a picture less, and one of the two sliders, with the keyboard
    const voll = (await e()).raum;
    await s.auf("#raum-unten-0-weg");
    await s.ruhig();
    assert.deepEqual((await e()).raum.wand[0], voll.wand[0].slice(1));
    await s.js("document.querySelector('#raum-rand').focus()");
    await s.taste("ArrowRight", 0, 39);
    await s.ruhig();
    assert.equal((await e()).raum.rand, 3100);
    assert.equal(await s.js("document.activeElement.id"), "raum-rand");
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.equal((await e()).raum.rand, 3000);
    // another floor out of the window with the pictures, and a second row
    await s.auf("#raum-boden");
    await s.bis("document.querySelector('#auswahl-flaeche')");
    await knopf("Abbrechen");
    await zu();
    await s.auf("#raum-oben-mehr");
    await s.bis("document.querySelector('#auswahl-flaeche')");
    await s.bild("20d-bilder");
    await knopf("Abbrechen");
    await zu();
    await s.js("document.querySelector('#raum-tiefe').scrollIntoView()");
    await s.bild("20e-feld");
    for (const sprache of ["en", "fr", "es", "it", "de"]) {
      await waehle(s, "#sprache", sprache);
      await s.ruhig();
      assert.deepEqual(await s.js("(() => { const p = document.querySelector('#panel'), r = p.getBoundingClientRect(); return [...p.querySelectorAll('*')].filter((e) => e.offsetWidth && e.getBoundingClientRect().right > r.right + 1).map((e) => e.tagName + '#' + e.id + ' ' + e.textContent.slice(0, 30)); })()"), [], sprache);
      assert.equal(await s.js("(() => { const p = document.querySelector('#panel'), a = p.closest('aside') ?? p; return a.scrollWidth - a.clientWidth; })()"), 0, sprache);
    }
    // furniture: put, on top of each other, pulled, turned, changed, copied, deleted
    const m = async () => (await e()).raum.moebel, wo = () => s.js("editor.moebel()"), viele = (await m()).length;
    const mitteVon = async (n) => { const { ring } = (await wo()).kaesten[n]; return [(ring[0][0] + ring[1][0]) / 2, (ring[0][1] + ring[2][1]) / 2]; };
    const auf2d = async (ort) => s.js(`editor.aufBild(${JSON.stringify(ort)})`);
    // every piece is drawn where the room of the server has it
    assert.ok(await s.js(`(() => { const [[x0, y0], [x1, y1]] = editor.umher().grenzen, k = editor.moebel().kaesten; return k.every(({ ring }) => ring.every(([x, y]) => x > x0 - 0.002 && x < x1 + 0.002 && y > y0 - 0.002 && y < y1 + 0.002)); })()`));
    await s.auf("#moebel-neu");
    await s.bis("document.querySelectorAll('#moebel-menue button').length > 15");
    await s.bild("20f-vorrat");
    await s.auf("#moebel-klotz_b");
    await s.bis("editor.moebel().setzt === 'klotz_b'");
    const frei = await s.js(`(() => { const [[x0, y0], [x1, y1]] = editor.umher().grenzen, k = editor.moebel().kaesten, f = editor.form().mitte;
      for (let x = x0 + 1; x < x1 - 1; x += 0.4) for (let y = y0 + 1; y < y1 - 1; y += 0.4) {
        const r = document.querySelector("#matte canvas").getBoundingClientRect(), [u, v] = editor.aufBild([x, y]);
        if (u > r.left + 40 && u < r.right - 40 && v > r.top + 90 && v < r.bottom - 60 && f.every(([a, b]) => Math.hypot(a - x, b - y) > 1.6)
          && k.every(({ ring }) => x < ring[0][0] - 1 || x > ring[1][0] + 1 || y < ring[0][1] - 1 || y > ring[2][1] + 1)) return [x, y];
      }
      return null; })()`);
    assert.ok(frei, "Platz für ein Möbelstück");
    await s.klick(...await auf2d(frei));
    await s.ruhig();
    await s.klick(...await auf2d(frei));                   // on top of the first
    await s.ruhig();
    assert.deepEqual((await m()).slice(viele).map((p) => p.hoehe), [0, 600]);
    await s.taste("Escape", 0, 27);
    assert.equal((await wo()).setzt, null);
    await s.klick(...await auf2d(frei));
    assert.deepEqual((await wo()).wahl, [viele + 1]);
    const vor = (await m())[viele + 1], [u, v] = await auf2d(frei);
    await s.maus("mousePressed", u, v);
    for (const k of [5, 15, 25]) await s.maus("mouseMoved", u + k, v);
    await s.maus("mouseReleased", u + 25, v);
    await s.ruhig();
    const nach = (await m())[viele + 1];
    assert.ok(nach.ort[0] > vor.ort[0] + 100 && Math.abs(nach.ort[1] - vor.ort[1]) < 60, JSON.stringify([vor, nach]));
    await s.bild("20g-moebel");
    await s.auf("#moebel-drehen");
    await s.ruhig();
    assert.equal((await m())[viele + 1].drehung, 1);
    await s.auf("#moebel-wand");
    await s.ruhig();
    assert.equal((await m())[viele + 1].wand, true);
    await s.auf("#moebel-doppelt");
    await s.ruhig();
    assert.deepEqual([(await m()).length, (await wo()).wahl], [viele + 3, [viele + 2]]);
    await s.taste("Delete", 0, 46);
    await s.ruhig();
    assert.equal((await m()).length, viele + 2);
    // chosen in space as well
    const [px, py] = await s.js(`editor.aufBild3d([${await mitteVon(viele - 1)}, editor.moebel().kaesten[${viele - 1}].oben])`);
    await s.klick(px, py);
    assert.deepEqual((await wo()).wahl, [viele - 1]);
    await s.bild("20h-gewaehlt");
    await s.js("document.querySelector('#raum-licht').click()");
    await s.ruhig();
    assert.equal((await e()).raum.licht, false);
    await s.taste("z", 2, 90);
    await s.ruhig();
    // away and back: the room of before
    const mein = (await e()).raum;
    assert.ok((await wo()).wahl.length);
    await art("nichts");
    await s.ruhig();
    assert.deepEqual((await wo()).wahl, []);
    await s.js("document.querySelector('#ansicht').focus()");
    for (const [name, code] of [["Delete", 46], ["ArrowLeft", 37]]) await s.taste(name, 0, code);      // of what was chosen in the room
    await s.taste("d", 2, 68);
    await s.ruhig();
    assert.deepEqual([(await e()).raum, (await e()).hintergrund, await da()], [null, false, false]);
    await art("vorlage");
    await s.ruhig();
    await s.bild("20c-vorlage");
    assert.deepEqual([(await e()).raum, (await e()).hintergrund], [null, true]);
    await art("raum");
    await s.ruhig();
    assert.deepEqual((await e()).raum, mein);
    // in the file, and there again after another track
    await s.taste("s", 2, 83);
    await s.bis("!editor.stand().arbeit");
    await s.ruhig();
    assert.deepEqual(JSON.parse(readFileSync(join(ordner, "track.json"))).strasse.raum, mein);
    await s.auf("#neu");
    await titel("Neue Strecke");
    await knopf("Eigene Straße zeichnen");
    await titel("Eigene Straße zeichnen");
    await s.tippe("#neu-name", "Leer");
    await knopf("Anlegen");
    await s.bis("!document.querySelector('dialog').open && editor.zustand().einstellungen.raum == null");
    await oeffneAndere("Küchentisch");
    await s.bis("!document.querySelector('dialog').open && editor.zustand().einstellungen.raum");
    await s.ruhig();
    assert.deepEqual((await e()).raum, mein);
    assert.equal(await s.js("document.querySelector('#bauen').disabled"), false);
  }
  /** Simple, normal and expert: what is to be seen in each, and that nothing else changes. MMTRACK_TEIL=modi. */
  async function modi() {
    const MODI = ["einfach", "normal", "experte"], text = (wahl) => s.js(`document.querySelector(${JSON.stringify(wahl)})?.textContent ?? null`);
    const einstellungen = () => JSON.parse(readFileSync(join(tmp, "config", "editor.json"))), modus = async (m) => { await waehle(s, "#modus", m); await s.ruhig(); };
    const da = (wahl) => s.js(`!!document.querySelector(${JSON.stringify(wahl)})?.offsetWidth`), eng = [];
    /** What there is from each mode on, with what is chosen now; and the track, its history and its file stay as they are. */
    const pruefe = async (was, felder) => {
      const lage = async () => [await z(), await s.js("['zurueck', 'vor', 'speichern'].map((id) => document.querySelector('#' + id).disabled)"), await text("#titel"), await s.js("[editor.wahl(), editor.hindernisse().auswahl, editor.deko().wahl, editor.moebel().wahl]"),
        readFileSync(join(strecken, (await text("#titel")).startsWith("Umbau") ? "Umbau" : "Küchentisch", "track.json"), "utf8")];
      const vorher = await lage();
      for (const m of ["experte", "einfach", "normal", "einfach", "experte", "normal"]) {
        await modus(m);
        for (const [ab, liste] of Object.entries(felder)) for (const f of liste) assert.equal(await da(f), MODI.indexOf(m) >= MODI.indexOf(ab), `${was}, ${m}: ${f}`);
        assert.deepEqual(await lage(), vorher, `${was}, ${m}`);
      }
      for (let i = 0; i < 60 && einstellungen().modus !== "normal"; i++) await pause(50);        // it is written after the page has changed
      await pause(50);
      assert.equal(einstellungen().modus, "normal");
    };
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    const neu = await z(), hoch = () => s.js("document.querySelector('#ansichten').offsetHeight");
    assert.equal(await text("#verborgen"), null);
    await pruefe("nichts gewählt", { einfach: ["#boden-0", "#wand-0", "#wand-links", "#wand-rechts", "#umgebung", "#menuname", "#eigenes-bild", "#zusaetzlich", "#fahren", "#installieren", "#datei", "#zurueck", "#ansicht-3d", "#einrichten", "#sprache", "#modus", "#moebel-neu"],
      normal: ["#grundbreite", "#boden-1", "#wand-1", "#umdrehen", "#hoehe"], experte: ["#wandhoehe", "#teile", "#zielzeit-auto", "#bauen"] });
    // the room of the height profile goes to the views
    const mitProfil = await hoch();
    await modus("einfach");
    assert.ok(await hoch() >= mitProfil + 119, `${mitProfil} ${await hoch()}`);
    // a key for the hidden profile does nothing
    await s.klick(...await s.punkt(2));
    await s.js("document.querySelector('#profil').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowUp', bubbles: true }))");
    await s.ruhig();
    assert.deepEqual(await z(), neu);
    await pruefe("Punkt", { einfach: ["#breite", "#punkt-hoehe"], normal: ["#art", "#belag-form", "#belag-boden", "#belag-wand"], experte: [] });
    // with the keyboard, and letters typed there are no shortcuts
    await modus("einfach");
    await s.js("document.querySelector('#modus').focus()");
    await s.taste("ArrowDown", 0, 40);
    await s.bis("document.querySelector('#modus').value === 'normal' && document.querySelector('#hoehe').offsetHeight");
    await s.taste("h", 0, 72);
    assert.equal((await h()).setzt, false);
    await modus("einfach");
    await s.taste("Escape", 0, 27);
    // one floor in place of two: said before, left alone when one thinks better of it, one step to undo
    assert.ok(await da("#boden-wechsel") && await da("#wand-wechsel"));
    await s.auf("#boden-0");
    await titel("Boden: ersetzt beide, die sich abwechseln");
    await knopf("Abbrechen");
    await zu();
    assert.deepEqual(await z(), neu);
    await faerbe("boden-0", "#2f6fb0");
    assert.deepEqual([(await z()).einstellungen.boden, await da("#boden-wechsel"), await da("#wand-wechsel")], [["farbe:2f6fb0", "farbe:2f6fb0"], false, true]);
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.deepEqual([await z(), await da("#boden-wechsel")], [neu, true]);
    // what is hidden and not as usual
    await modus("experte");
    await s.tippe("#wandhoehe", "300");
    await s.taste("Enter", 0, 13);
    await s.ruhig();
    await s.auf("#zielzeit-auto");
    await s.ruhig();
    await s.tippe("#grundbreite", "900");
    await s.taste("Enter", 0, 13);
    await s.ruhig();
    await s.js("document.activeElement.blur()");
    assert.equal(await text("#verborgen"), null);
    await modus("normal");
    assert.equal(await text("#verborgen"), "2 weitere Einstellungen sind in Experte sichtbar: Wandhöhe, Zielzeit");
    await modus("einfach");
    assert.deepEqual(await s.js("[...document.querySelectorAll('#verborgen p')].map((p) => p.textContent)"),
      ["Eine weitere Einstellung ist in Normal sichtbar: Übliche Breite", "2 weitere Einstellungen sind in Experte sichtbar: Wandhöhe, Zielzeit"]);
    assert.ok(await s.js("document.querySelector('#panel').lastElementChild.id === 'verborgen'"));
    // an obstacle: moved, but neither turned nor pulled where the fields for that are hidden
    const ort = await s.js("editor.form().mitte[8]");
    await s.js(`editor.naeher(${JSON.stringify(ort)}, 160)`);
    await s.taste("h", 0, 72);
    await s.klick(...await hier(ort));
    await umwegDa();
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    await pruefe("Hindernis", { einfach: ["#hindernis-stil", "#hindernis-doppelt", "#hindernis-weg"], normal: ["#hindernis-breite", "#hindernis-laenge", "#hindernis-hoehe", "#hindernis-drehung"], experte: [] });
    const { dreh, vorn } = (await h()).griffe, [vorher] = await stehen();
    await modus("einfach");
    assert.equal((await h()).griffe, null);
    for (const g of [dreh, vorn]) {
      await s.klick(...await hier(vorher.mitte));
      await s.ziehe(g, [g[0] + 12, g[1] + 25]);
      const [k] = await stehen();
      assert.deepEqual([k.drehung, k.breite, k.laenge], [vorher.drehung, vorher.breite, vorher.laenge]);
    }
    while (JSON.stringify(await stehen()) !== JSON.stringify([vorher])) { await s.taste("z", 2, 90); await s.ruhig(); }
    // over the edge: the message is there in every mode, and says where the size is
    const quer = await s.js("(() => { const f = editor.form(), l = f.links[8], m = f.mitte[8]; return [l[0] - m[0], l[1] - m[1]]; })()"), mitte = await hier(ort);
    const gut = await z();
    await s.ziehe(mitte, [mitte[0] + quer[0] * 160, mitte[1] - quer[1] * 160]);
    await s.bis("document.querySelector('#lage').className === 'schlecht'");
    for (const m of MODI) {
      await modus(m);
      const liste = await text("#liste");
      assert.ok(liste.includes("verschieben oder kleiner machen."), liste);
      assert.equal(liste.includes("Die Einstellung dafür zeigt der Modus „Normal“."), m === "einfach", liste);
    }
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.deepEqual(await z(), gut);
    // decor and furniture
    await modus("einfach");
    await s.taste("Escape", 0, 27);
    await s.taste("f", 0, 70);
    await s.auf("#deko-neu");
    await s.auf("#deko-haus");
    await s.bis("editor.deko().setzt === 'haus'");
    const [px, py] = (await z()).stuetzen[0].ort;
    await s.klick(...await hier([px, py + 3]));
    await s.ruhig();
    await s.taste("Escape", 0, 27);
    await s.klick(...await hier([px, py + 3]));
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    await pruefe("Haus", { einfach: ["#deko-stil-wand", "#deko-wahl-dach", "#deko-doppelt", "#deko-weg"], normal: ["#deko-breite", "#deko-drehung", "#deko-ueber"], experte: [] });
    await modus("einfach");
    await s.taste("Escape", 0, 27);
    await waehle(s, "#umgebung", "raum");
    await s.bis("editor.zustand().einstellungen.raum && !editor.stand().arbeit && !editor.stand().holt && editor.stand().ruhig", "Raum");
    assert.equal((await text("#verborgen")).includes("Raum"), false);
    await s.auf("#raum-kueche");
    await s.bis("editor.zustand().einstellungen.raum.tiefe === 2200 && !editor.stand().arbeit && !editor.stand().holt && editor.stand().ruhig", "Küche");
    await s.taste("s", 2, 83);
    await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
    assert.deepEqual(await s.js("[...document.querySelectorAll('#verborgen p')].map((p) => p.textContent.split(' ')[0])"), ["Eine", "2"]);
    const FELDER = ["#raum-boden", "#raum-unten-0", "#raum-oben-0", "#raum-rand", "#raum-tiefe", "#raum-licht"];
    await pruefe("Raum", { einfach: ["#umgebung", "#raum-garten"], normal: FELDER, experte: [] });
    const [mx, my] = await s.js("(() => { const k = editor.moebel().kaesten[editor.zustand().einstellungen.raum.moebel.findIndex((p) => p.art === 'toaster')], r = k.ring; return editor.aufBild3d([(r[0][0] + r[1][0]) / 2, (r[0][1] + r[2][1]) / 2, k.oben]); })()");
    await s.klick(mx, my);
    assert.equal((await s.js("editor.moebel().wahl")).length, 1);
    await pruefe("Möbel", { einfach: ["#moebel-stil-vorn", "#moebel-doppelt", "#moebel-weg"], normal: ["#moebel-breite", "#moebel-ueber", "#moebel-wand", "#moebel-drehen"], experte: [] });
    // to look at: every mode, narrow windows and long languages
    for (const sprache of ["de", "en", "fr", "es", "it"]) {
      await waehle(s, "#sprache", sprache);
      await s.bis(`document.documentElement.lang === "${sprache}" && !editor.stand().wechselt && editor.stand().ruhig && editor.menue()`, sprache);
      for (const m of MODI) {
        await modus(m);
        for (const [breit, hoehe] of [[1440, 900], [1100, 700], [700, 900]]) {
          await s.ruf("Emulation.setDeviceMetricsOverride", { width: breit, height: hoehe, deviceScaleFactor: 1, mobile: false });
          for (const was of ["punkt", "strecke"]) {
            if (was === "punkt") await s.klick(...await s.punkt(2)); else await s.taste("Escape", 0, 27);
            await pause(120);
            eng.push(...(await zuEng(s)).filter((x) => !x.endsWith(" kueche_boden")).map((x) => `${sprache} ${m} ${was} ${breit}: ${x}`));       // the name of a file may be cut
            await s.bild(`22-${m}-${was}-${sprache}-${breit}`);
          }
          await s.js("document.querySelector('#panel').lastElementChild.scrollIntoView()");
          await s.bild(`22-${m}-unten-${sprache}-${breit}`);
          await s.js("(() => { document.querySelector('#panel').scrollTop = 0; scrollTo(0, 0); })()");
        }
        await s.ruf("Emulation.clearDeviceMetricsOverride");
      }
    }
    assert.deepEqual(eng, []);
    await waehle(s, "#sprache", "de");
    await s.bis("document.documentElement.lang === 'de' && !editor.stand().wechselt && editor.stand().ruhig");
    // a crossing: the message and its bridge in the simple mode
    await modus("einfach");
    await s.taste("f", 0, 70);
    const ohneKreuzung = await z(), [a, b] = [await s.punkt(2), await s.punkt(5)];
    await s.ziehe(a, [b[0] - 60, b[1] + 160]);
    await s.bis("document.querySelector('#liste .bruecke') && document.querySelector('#liste .stelle')", "Kreuzung");
    for (const m of ["normal", "experte", "einfach"]) { await modus(m); assert.ok(await da("#liste .bruecke") && await da("#lage.schlecht"), m); }
    await s.auf("#liste .stelle");
    assert.ok(await da("#kreuzung-bruecke"));
    await s.taste("z", 2, 90);
    await s.ruhig();
    assert.deepEqual(await z(), ohneKreuzung);
    // the mod id of a new track; a circuit of the game: its textures and its line
    for (const m of MODI) {
      await modus(m);
      await s.auf("#neu");
      await titel("Neue Strecke");
      await knopf("Strecke des Spiels umbauen");
      await titel("Strecke des Spiels umbauen");
      assert.equal(await da("#neu-id"), m === "experte", m);
      if (m === "experte") break;
      await s.taste("Escape", 0, 27);
      await s.bis("!document.querySelector('dialog').open && !document.querySelector('#neu').disabled");
    }
    await s.tippe("#neu-name", "Umbau");
    await knopf("Anlegen");
    await s.bis("!document.querySelector('dialog').open && editor.kulisse()", "Kulisse");
    await s.ruhig();
    await pruefe("Umbau", { einfach: ["#menuname", "#fahren"], normal: ["#texturen"], experte: ["#linie-weicht", "#bauen"] });
    const flaeche = await s.js("(() => { const r = document.querySelector('#raum canvas').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * 0.6]; })()");
    await s.klick(...flaeche);
    assert.ok((await s.js("editor.kulisse()")).textur && await da("#textur"));
    await modus("einfach");
    assert.equal((await s.js("editor.kulisse()")).textur, null);
    await s.klick(...flaeche);
    assert.deepEqual([(await s.js("editor.kulisse()")).textur, await da("#textur")], [null, false]);
    assert.ok(!(await text("#panel")).includes("Textur"));
    await s.bild("22-einfach-umbau");
    // remembered; and somebody who was set up before there were modes sees everything
    const oeffneWieder = async () => { await s.ruf("Page.reload"); await titel("Strecke öffnen"); await knopf("Küchentisch"); await s.bis("editor.form() && !document.querySelector('dialog').open"); await s.ruhig(); };
    for (const m of ["normal", "einfach"]) {
      await modus(m);
      await oeffneWieder();
      assert.deepEqual([await s.js("document.querySelector('#modus').value"), await da("#hoehe")], [m, m === "normal"]);
    }
    for (const alt of [undefined, "profi"]) {
      writeFileSync(join(tmp, "config", "editor.json"), JSON.stringify({ ...einstellungen(), modus: alt }));
      await oeffneWieder();
      assert.deepEqual([await s.js("document.querySelector('#modus').value"), await da("#bauen"), await da("#wandhoehe")], ["experte", true, true], String(alt));
    }
  }
  if (teil === "modi") await modi();
  if (teil === "raum") await umher();
  if (teil === "umbau") await umbau();
  if (teil === "deko") await schmuck();
  if (teil === "sprache") await sprachen();
  if (teil === "kreuzung") await kreuzung();
  if (teil === "rest") {
  const anfang = await z();

  // the preview: both views, the mouse moves the camera and never the track
  const raum = () => s.js("editor.raum()"), mitte3d = () => s.js(`(() => { const r = document.querySelector("#raum canvas").getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * 0.85]; })()`);
  await s.bis("editor.raum().dreiecke > 200");
  assert.deepEqual([(await raum()).ansicht, (await raum()).fehlt], ["beides", false]);
  await s.klick(...await s.js("editor.aufBild3d(editor.zustand().stuetzen[3].ort)"));
  assert.deepEqual(await s.js("editor.wahl()"), [3]);
  const leer3d = await mitte3d();
  let kamera = (await raum()).kamera;
  await s.ziehe(leer3d, [leer3d[0] + 60, leer3d[1] - 20]);
  let danach = (await raum()).kamera;
  assert.ok(danach.drehung !== kamera.drehung && danach.neigung !== kamera.neigung && danach.ziel[0] === kamera.ziel[0]);
  assert.deepEqual(await s.js("editor.wahl()"), [3]);
  for (const mehr of [{ modifiers: 8 }, { button: "right", buttons: 2 }]) {
    kamera = danach;
    await s.maus("mousePressed", ...leer3d, mehr);
    await s.maus("mouseMoved", leer3d[0] + 30, leer3d[1] - 9, mehr);
    await s.maus("mouseReleased", leer3d[0] + 30, leer3d[1] - 9, { ...mehr, buttons: 0 });
    danach = (await raum()).kamera;
    assert.ok(danach.drehung === kamera.drehung && danach.ziel[0] !== kamera.ziel[0]);
  }
  await s.maus("mouseWheel", ...leer3d, { button: "none", buttons: 0, deltaX: 0, deltaY: -300 });
  await s.bis(`editor.raum().kamera.abstand < ${danach.abstand}`);
  await s.taste("f", 0, 70);
  await s.bis(`editor.raum().kamera.abstand > ${danach.abstand} * 0.9`);
  await s.klick(...await mitte3d());
  assert.deepEqual(await s.js("editor.wahl()"), []);
  assert.deepEqual(await z(), anfang);

  // switch
  await s.auf("#ansicht-3d");
  await s.bis("!document.querySelector('#matte').offsetWidth && document.querySelector('#raum').offsetWidth > 800");
  assert.equal(await s.js("document.querySelector('#ansicht-3d').getAttribute('aria-pressed')"), "true");
  await s.bild("3b-nur-3d");
  await s.tippe("#wandhoehe", "500");
  await s.taste("3", 0, 51);
  assert.equal((await raum()).ansicht, "3d");
  await s.js("document.activeElement.blur()");
  await s.ruhig();
  for (const art of ["beides", "2d", "3d", "beides"]) { await s.taste("3", 0, 51); assert.equal((await raum()).ansicht, art); }
  await s.ruhig();
  assert.deepEqual(await z(), anfang);

  // the drive: nothing runs by itself; speed, pause, slider, the free camera comes back
  await pause(100);
  const vorRad = (await raum()).kamera.abstand;
  await s.maus("mouseWheel", ...await mitte3d(), { button: "none", buttons: 0, deltaX: 0, deltaY: -200 });
  await s.bis(`editor.raum().kamera.abstand < ${vorRad}`);
  const frei = (await raum()).kamera, fahrt = async () => (await raum()).fahrt;
  assert.deepEqual(await fahrt(), { an: false, laeuft: false, anteil: 0, tempo: 1 });
  await s.auf("#fahrt-an");
  const steht = (await raum()).gemalt;
  await pause(300);
  assert.deepEqual([(await fahrt()).an, (await fahrt()).anteil], [true, 0]);
  assert.ok((await raum()).gemalt <= steht + 2);
  await s.bild("3c-fahrt-start");
  const laenge = await s.js("editor.form().mitte.reduce((w, p, i, m) => { const q = m[(i + 1) % m.length]; return w + Math.hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2]); }, 0)");
  for (const mal of [1, 3]) {
    if (mal === 3) await s.auf("#fahrt-tempo");
    await s.auf("#fahrt-los");
    const lies = "[performance.now(), editor.raum().fahrt.anteil]", [t0, a0] = await s.js(lies);
    await pause(1000);
    const [t1, a1] = await s.js(lies), soll = 1.7 * mal * (t1 - t0) / 1000 / laenge;
    assert.ok(Math.abs((a1 - a0) / soll - 1) < 0.25, `${mal}x: ${a1 - a0} statt ${soll}`);
    if (mal === 3) {                                 // edited while it runs, also through a shape without a road
      const p = await s.punkt(2), q = await s.punkt(5);
      await s.maus("mousePressed", ...p);
      for (const w of [0.5, 1, 1, 0.5, 0]) { await s.maus("mouseMoved", p[0] + (q[0] - p[0]) * w, p[1] + (q[1] + 100 * w - p[1]) * w); await pause(60); }
      await s.maus("mouseReleased", ...p);
      await s.ruhig();
      assert.ok((await fahrt()).laeuft && (await fahrt()).anteil > a1 && (await raum()).kamera.ziel.every(Number.isFinite));
      await s.taste("z", 2, 90);
      await s.ruhig();
    }
    await s.auf("#fahrt-los");
    const halt = (await fahrt()).anteil;
    await pause(200);
    assert.equal((await fahrt()).anteil, halt);
  }
  await s.js("(() => { const f = document.querySelector('#fahrt-stelle'); f.value = 500; f.dispatchEvent(new Event('input')); })()");
  assert.equal((await fahrt()).anteil, 0.5);
  await s.bild("3d-fahrt-mitte");
  await s.auf("#fahrt-los");
  await s.auf("#fahrt-frei");
  assert.deepEqual([(await fahrt()).an, (await fahrt()).laeuft], [false, false]);
  assert.deepEqual((await raum()).kamera, frei);
  await s.js("document.activeElement.blur()");
  assert.deepEqual(await z(), anfang);

  // the graphics are taken away and come back
  await s.js("window.verlust = document.querySelector('#raum canvas').getContext('webgl').getExtension('WEBGL_lose_context'); verlust.loseContext()");
  await s.bis("editor.raum().fehlt && document.querySelector('#raum-hinweis').textContent.includes('kein 3D')");
  await s.js("verlust.restoreContext()");
  await s.bis("!editor.raum().fehlt && editor.raum().dreiecke > 200 && !document.querySelector('#raum-hinweis').textContent.includes('kein 3D')");

  // drag, insert, delete, undo
  const [x, y] = await s.punkt(2);
  const gemalt = (await raum()).gemalt;
  await s.maus("mousePressed", x, y);
  for (let i = 1; i <= 8; i++) await s.maus("mouseMoved", x + 5 * i, y + 30 * i / 8);
  await s.bis(`editor.raum().gemalt > ${gemalt} + 1`, "3D beim Ziehen");
  await s.maus("mouseReleased", x + 40, y + 30);
  await s.ruhig();
  const gezogen = await z();
  assert.ok(gezogen.stuetzen[2].ort[0] > anfang.stuetzen[2].ort[0] + 0.3 && gezogen.stuetzen[2].ort[1] < anfang.stuetzen[2].ort[1] - 0.3);
  const mitten = await s.js(`(() => { const f = editor.form(), i = f.stuetze.indexOf(3); return editor.aufBild(f.mitte[i + 2]); })()`);
  await s.doppelklick(...mitten);
  await s.ruhig();
  assert.equal((await z()).stuetzen.length, anfang.stuetzen.length + 1);
  assert.deepEqual(await s.js("editor.wahl()"), [4]);
  await s.taste("Delete", 0, 46);
  await s.ruhig();
  assert.equal((await z()).stuetzen.length, anfang.stuetzen.length);
  for (let i = 0; i < 3; i++) { await s.taste("z", 2, 90); await s.ruhig(); }
  assert.deepEqual(await z(), anfang);
  await s.taste("Z", 10, 90);
  await s.ruhig();
  assert.deepEqual(await z(), gezogen);

  // fields
  await s.klick(...await s.punkt(5));
  await s.tippe("#breite", "1000");
  await s.taste("Enter", 0, 13);
  await s.ruhig();
  await s.tippe("#punkt-hoehe", "4900");
  await s.taste("Enter", 0, 13);
  await s.ruhig();
  let jetzt = await z();
  assert.deepEqual([jetzt.stuetzen[5].radius, jetzt.stuetzen[5].ort[2]], [1000 / jetzt.einstellungen.breite, 4.9]);
  const hoch = await s.js("editor.imProfil(1)");
  await s.ziehe(hoch, [hoch[0], hoch[1] - 15]);
  jetzt = await z();
  assert.ok(jetzt.stuetzen[1].ort[2] > gezogen.stuetzen[1].ort[2] + 0.1);
  await faerbe("boden-0", "#2f6fb0");
  assert.equal((await z()).einstellungen.boden[0], "farbe:2f6fb0");
  await s.bild("4-geformt");

  // another surface from a point on: seen in both views, one step to undo, the first change only for its piece
  await s.klick(...await s.punkt(5));
  const ohneBelag = await z();
  await s.auf("#belag-boden");
  await s.bis("document.querySelector('#reiter-muster')");
  await s.auf("#reiter-muster");
  await s.bis("document.querySelectorAll('#auswahl-flaeche .kachel').length === 38");
  await s.js("[...document.querySelectorAll('.kachel')].find((k) => k.textContent === 'Holz').click()");
  await s.bis("!document.querySelector('dialog').open");
  await s.bis("editor.zustand().stuetzen[5].belag", "Belag");
  await s.ruhig();
  const mitBelag = await z(), stile = await s.js("editor.form().stile.boden");
  assert.equal(mitBelag.stuetzen[5].belag.boden, "bild:muster_holz");
  assert.equal(mitBelag.stuetzen[6 % mitBelag.stuetzen.length].belag.boden, "strecke");
  assert.ok(stile.includes("bild:muster_holz") && stile.some((x) => x !== "bild:muster_holz"));
  await s.bild("4b-belag");
  await s.taste("z", 2, 90); await s.ruhig();
  assert.deepEqual(await z(), ohneBelag);
  await s.taste("Z", 10, 90); await s.ruhig();
  assert.deepEqual(await z(), mitBelag);
  await s.auf("#belag-boden-davor"); await s.ruhig();
  assert.ok((await z()).stuetzen.every((p) => !p.belag));
  await s.taste("z", 2, 90); await s.ruhig();
  assert.deepEqual(await z(), mitBelag);

  // a half pipe from a point on: its numbers, both views, one step to undo
  const waehle = (wahl, wert) => s.js(`(() => { const e = document.querySelector("${wahl}"); e.value = "${wert}"; e.dispatchEvent(new Event("change", { bubbles: true })); })()`);
  await waehle("#belag-form", "halfpipe"); await s.ruhig();
  assert.equal((await z()).stuetzen[5].belag.form, "halfpipe:50:400");
  await s.bis("Object.keys(editor.form().quer).length > 0", "Halfpipe");
  await s.tippe("#belag-winkel", "40"); await s.taste("Enter", 0, 13); await s.ruhig();
  await s.tippe("#belag-hoehe", "300"); await s.taste("Enter", 0, 13); await s.ruhig();
  assert.equal((await z()).stuetzen[5].belag.form, "halfpipe:40:300");
  await s.bild("4c-halfpipe");
  await waehle("#belag-form", "flach"); await s.ruhig();
  assert.deepEqual(await s.js("editor.form().quer"), {});
  for (let k = 0; k < 4; k++) await s.taste("z", 2, 90), await s.ruhig();
  assert.deepEqual(await z(), mitBelag);

  // the track selection: name, own picture, the drawn one again
  await s.bis("editor.menue()?.bild && editor.menue().name === 'KUECHENTISCH'", "Streckenauswahl");
  const gezeichnet = await s.js("editor.menue().bild"), vorher = await z();
  await s.tippe("#menuname", "Mein viel zu langer Name");
  await s.bis("document.querySelector('#menue-meldung').className === 'schlecht'");
  assert.equal(await s.js("document.activeElement.id"), "menuname");
  await s.tippe("#menuname", "Übung 1");
  await s.bis("document.querySelector('#menue-name').textContent === 'UEBUNG 1' && document.querySelector('#menue-meldung').textContent === '8 von 19 Zeichen'");
  await s.ruhig();
  await s.js(`(() => { const echt = HTMLInputElement.prototype.click; HTMLInputElement.prototype.click = function () {
    if (this.type !== "file") return echt.call(this);
    HTMLInputElement.prototype.click = echt;
    const c = document.createElement("canvas"); c.width = 1600; c.height = 900;
    const g = c.getContext("2d"); g.fillStyle = "#d02010"; g.fillRect(0, 0, 1600, 900);
    c.toBlob((b) => { const d = new DataTransfer(); d.items.add(new File([b], "foto.jpg", { type: "image/jpeg" })); this.files = d.files; this.onchange(); }, "image/jpeg");
  }; })()`);
  await s.auf("#eigenes-bild");
  await s.bis("(() => { const b = atob(editor.menue().bild), i = 3 * (32 * 128 + 64); return b.charCodeAt(i) > 180 && b.charCodeAt(i + 2) < 60; })()", "eigenes Bild");
  await s.ruhig();
  assert.equal((await z()).einstellungen.menubild, "menue.png");
  assert.ok(await s.js("document.querySelector('#panel').scrollTop > 0"));         // it stays where one works
  await s.bild("4b-streckenauswahl");
  await s.auf("#gezeichnet");
  await s.bis(`editor.menue().bild === ${JSON.stringify(gezeichnet)}`, "gezeichnetes Bild");
  await s.ruhig();
  assert.equal(await s.js("document.querySelector('#gezeichnet')"), null);
  await s.js("document.activeElement.blur()");
  for (let i = 0; i < 3; i++) { await s.taste("z", 2, 90); await s.ruhig(); }
  assert.deepEqual(await z(), vorher);
  await s.taste("Z", 10, 90);
  await s.ruhig();
  assert.equal((await z()).einstellungen.menuname, "Übung 1");
  assert.equal(await s.js("document.querySelector('#menuname').value"), "Übung 1");
  // new tracks go beside the originals; in place of one there is less room for the name
  assert.equal(await s.js("document.querySelector('#titel small').textContent"), "zusätzlich zu den Originalen");
  await s.js("document.querySelector('#zusaetzlich').click()");
  await s.bis("document.querySelector('#menue-meldung').textContent === '8 von 14 Zeichen'", "ersetzt das Original");
  assert.ok((await s.js("document.querySelector('#titel small').textContent")).startsWith("ersetzt "));
  await s.js("document.querySelector('#zusaetzlich').click()");
  await s.bis("document.querySelector('#menue-meldung').textContent === '8 von 19 Zeichen'", "wieder zusätzlich");
  await s.ruhig();

  // a time beyond the limit becomes the longest one; a refused answer brings back the last state that was good
  await s.auf("#zielzeit-auto");
  await s.ruhig();
  await s.tippe("#zielzeit", "120");
  await s.taste("Enter", 0, 13);
  await s.ruhig();
  assert.equal((await z()).einstellungen.zielzeit, 9600);
  const gut = await z();
  await s.js(`(() => { const echt = window.fetch; window.fetch = (weg, was) => {
    if (!weg.endsWith("/form")) return echt(weg, was);
    window.fetch = echt;
    return Promise.resolve(new Response('{"fehler": ["Abgelehnt."]}', { status: 400 }));
  }; })()`);
  await s.tippe("#wandhoehe", "700");
  await s.taste("Enter", 0, 13);
  await s.ruhig();
  assert.deepEqual(await z(), gut);
  assert.ok(await s.js("document.querySelector('#liste').textContent.includes('Abgelehnt.') && document.querySelector('#wandhoehe').value === '500'"));
  await s.auf("#zielzeit-auto");
  await s.ruhig();

  // save, load again
  await s.taste("s", 2, 83);
  await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
  jetzt = await z();
  assert.deepEqual(readdirSync(ordner).sort(), ["editor.json", "menue.png", "textures", "track.json"]);
  await s.auf("#ansicht-3d");
  await s.ruf("Page.reload");
  await titel("Strecke öffnen");
  await knopf("Küchentisch");
  await s.bis("editor.form() && !document.querySelector('dialog').open");
  assert.equal((await raum()).ansicht, "3d");
  await s.auf("#ansicht-beides");
  await s.bis("document.querySelector('#matte').offsetWidth");
  await pause(100);
  await s.ruhig();
  assert.deepEqual(await z(), jetzt);

  // a figure of eight: no build, but it is still there
  const [a, b] = [await s.punkt(2), await s.punkt(5)];
  await s.ziehe(a, [b[0] - 60, b[1] + 160]);
  await s.bis("document.querySelector('#lage').className === 'schlecht'");
  assert.ok(await s.js("document.querySelector('#bauen').disabled && document.querySelector('#fahren').disabled && editor.form().mitte.length > 10"));
  await s.auf("#liste button");
  await s.bild("5-fehler");
  await s.taste("z", 2, 90);
  await s.ruhig();
  assert.deepEqual(await z(), jetzt);

  // obstacles: put, move, turn, pull, fields, copies, delete, and all of it back
  await s.taste("Escape", 0, 27);
  // a wide straight to put them on
  const breit = await s.js("(() => { const f = editor.form(); return f.mitte.map((m, i) => i).filter((i) => f.stuetze[i] === 3)[2]; })()");
  await s.klick(...await s.punkt(3));
  for (const n of [4, 3]) {
    await s.klick(...await s.punkt(n));
    await s.tippe("#breite", "1800");
    await s.taste("Enter", 0, 13);
    await s.ruhig();
  }
  await s.js("document.activeElement.blur()");
  const ohneHindernis = await z(), platz = await s.js(`editor.form().mitte[${breit}]`);
  await s.taste("h", 0, 72);
  assert.ok((await h()).setzt && !await s.js("document.querySelector('#hindernis-hinweis').hidden"));
  await s.taste("Escape", 0, 27);
  assert.ok(!(await h()).setzt);
  await s.taste("h", 0, 72);
  await s.klick(...await hier(platz));
  assert.deepEqual([(await h()).auswahl, (await h()).setzt, (await stehen()).length, await s.js("editor.wahl()")], [[0], false, 1, []]);
  await umwegDa();
  assert.equal(await gesperrt(), false);
  assert.ok((await h()).linie.length > 20, JSON.stringify(await h()));
  const [erstes] = await stehen();
  assert.deepEqual([erstes.breite, erstes.laenge, erstes.hoehe], [200, 200, 200]);
  await s.js(`editor.naeher(${JSON.stringify(platz)}, 160)`);
  let g = (await h()).griffe;
  const gehe = async (von, um) => { await s.ziehe(von, [von[0] + um[0], von[1] + um[1]]); g = (await h()).griffe; return (await stehen())[0]; };
  let k = await gehe(await hier(erstes.mitte), [16, 0]);
  assert.ok(Math.abs(k.mitte[0] - erstes.mitte[0] - 0.1) < 0.01);
  await s.bild("5a-griffe");
  k = await gehe(g.dreh, [30, 30]);
  assert.ok(k.drehung !== erstes.drehung && Number.isInteger(k.drehung), JSON.stringify([erstes, k, g]));
  const vornVorher = k;
  k = await gehe(g.vorn, [g.vorn[0] - g.hinten[0], g.vorn[1] - g.hinten[1]]);
  assert.deepEqual([k.laenge, k.breite, k.drehung], [400, 200, vornVorher.drehung]);
  for (const [feld, wert] of [["hoehe", "260"], ["breite", "180"], ["drehung", "15"]]) {
    await s.tippe("#hindernis-" + feld, wert);
    await s.taste("Enter", 0, 13);
    await s.ruhig();
  }
  await faerbe("hindernis-stil", "#d06020");
  [k] = await stehen();
  assert.deepEqual([k.hoehe, k.breite, k.drehung, k.stil], [260, 180, 15, "farbe:d06020"]);
  await umwegDa();
  await s.bild("5b-hindernis");
  await s.taste("ArrowUp", 0, 38);                   // nothing: no view has the focus
  await s.taste("d", 2, 68);
  await s.ruhig();
  assert.deepEqual([(await stehen()).length, (await h()).auswahl], [2, [1]]);
  await s.taste("Delete", 0, 46);
  await s.ruhig();
  assert.deepEqual([(await stehen()).length, (await h()).auswahl], [1, []]);
  // in space
  await s.taste("f", 0, 70);
  await s.js(`editor.naeher(${JSON.stringify(platz)}, 0)`);
  await s.klick(...await s.js("(() => { const { ring, unten, oben } = editor.form().hindernisse[0], m = [0, 1].map((k) => ring.reduce((w, p) => w + p[k], 0) / ring.length); return editor.aufBild3d([...m, oben]); })()"));
  assert.deepEqual([(await h()).auswahl, await s.js("editor.wahl()")], [[0], []]);
  await s.bild("5c-hindernis-3d");
  await s.klick(...await s.punkt(6));
  assert.deepEqual([(await h()).auswahl, await s.js("editor.wahl()")], [[], [6]]);
  await s.taste("Escape", 0, 27);
  // over the edge: red, no build, the message leads there
  const gutes = await z();
  await s.js(`editor.naeher(${JSON.stringify(platz)}, 100)`);
  const quer = await s.js(`(() => { const f = editor.form(), l = f.links[${breit}], m = f.mitte[${breit}]; return [l[0] - m[0], l[1] - m[1]]; })()`);
  await gehe(await hier(k.mitte), [quer[0] * 100, -quer[1] * 100]);
  await s.bis("document.querySelector('#lage').className === 'schlecht' && document.querySelector('#bauen').disabled");
  await s.taste("Escape", 0, 27);
  await s.auf("#liste button");
  assert.deepEqual((await h()).auswahl, [0]);
  await s.bild("5d-hindernis-fehler");
  await s.taste("z", 2, 90);
  await s.ruhig();
  assert.deepEqual(await z(), gutes);
  // no way round it: the line says so, a little later
  await s.taste("Escape", 0, 27);
  await s.taste("f", 0, 70);
  await s.taste("h", 0, 72);
  await s.klick(...await s.js("editor.aufBild(editor.form().mitte[editor.form().stuetze.indexOf(7) + 2])"));
  await s.bis("editor.hindernisse().rechnet && document.querySelector('#lage').textContent.includes('Fahrlinie wird berechnet')");
  await s.bis("document.querySelector('#lage').className === 'schlecht' && document.querySelector('#liste').textContent.includes('Hindernis 2')");
  assert.equal(await gesperrt(), true);
  await s.bild("5e-kein-weg");
  // undone while it is still computed: the answer that comes late must not stay in the place of the right one
  await s.taste("ArrowLeft", 0, 37);
  await s.bis("editor.stand().ruhig && editor.hindernisse().rechnet");      // quiet: it has been asked for
  await s.taste("z", 2, 90);
  await pause(4000);
  await umwegDa();
  assert.equal(await gesperrt(), true);
  assert.ok(await s.js("document.querySelector('#liste').textContent.includes('Hindernis 2')"));
  await s.taste("Delete", 0, 46);
  await umwegDa();
  assert.ok(!await gesperrt() && !await s.js("document.querySelector('#liste').textContent.includes('Hindernis 2')"));
  // deleted while it is still computed: nothing about it comes any more
  await s.taste("h", 0, 72);
  await s.klick(...await s.js("editor.aufBild(editor.form().mitte[editor.form().stuetze.indexOf(7) + 2])"));
  await s.bis("editor.hindernisse().rechnet");
  await s.taste("Delete", 0, 46);
  for (let i = 0; i < 60; i++) { assert.equal(await s.js("document.querySelector('#lage').className"), ""); await pause(50); }
  await umwegDa();
  const zumBauen = await z();
  for (let i = 0; i < 40 && (await z()).hindernisse.length; i++) { await s.taste("z", 2, 90); await s.ruhig(); }
  assert.deepEqual(await z(), ohneHindernis);
  for (let i = 0; i < 40 && await s.js("!document.querySelector('#vor').disabled"); i++) { await s.taste("Z", 10, 90); await s.ruhig(); }
  assert.deepEqual(await z(), zumBauen);
  // the backup has them as well
  await pause(2300);
  await s.ruf("Page.reload");
  await titel("Strecke öffnen");
  await knopf("Küchentisch");
  await titel("Nicht gespeicherte Änderungen");
  await knopf("Änderungen übernehmen");
  await s.bis("!document.querySelector('dialog').open && document.querySelector('#titel').textContent.includes('nicht gespeichert')");
  await s.ruhig();
  assert.deepEqual(await z(), zumBauen);

  await s.auf("#bauen");
  await s.bis("document.querySelector('#liste').textContent.includes('Gebaut.')");
  assert.ok(existsSync(join(ordner, "paket/mmtrack.kuechentisch/1.0.0/manifest.toml")));
  await s.auf("#installieren");
  await s.bis("document.querySelector('#liste').textContent.includes('Installiert.')");
  // alone it goes into a file at once; with others one chooses, and those that are not built yet get built
  const fertig = (name) => s.bis(`[...document.querySelectorAll('#liste li')].some((x) => x.textContent.includes('Fertig:') && x.textContent.includes(${JSON.stringify(name)}))`);
  await s.auf("#datei");
  await fertig("Küchentisch.psxmod");
  assert.ok(existsSync(join(ordner, "paket/Küchentisch.psxmod")));
  const zweite = join(strecken, "Zweite");
  cpSync(ordner, zweite, { recursive: true, filter: (p) => !p.endsWith("/paket") });
  writeFileSync(join(zweite, "editor.json"), JSON.stringify({ ...JSON.parse(readFileSync(join(ordner, "editor.json"))), name: "Zweite", mod_id: "mmtrack.zweite" }));
  await s.auf("#datei");
  await titel("Als Datei");
  const wahl = () => s.js("[...document.querySelectorAll('#datei-strecken input')].filter((k) => k.checked).map((k) => k.parentElement.textContent)");
  assert.deepEqual([await wahl(), await s.js("document.querySelector('#datei-name').offsetWidth")], [["Küchentisch"], 0]);
  await s.auf("#datei-alle");
  assert.ok((await wahl()).length > 1);
  await s.js("for (const k of document.querySelectorAll('#datei-strecken input')) if (k.checked && !['Küchentisch', 'Zweite'].includes(k.parentElement.textContent)) k.click()");
  await s.bild("6-datei");
  await knopf("Datei mit 2 Strecken");
  await fertig("Meine Strecken.psxmod");
  assert.ok(existsSync(join(strecken, "Meine Strecken.psxmod")) && existsSync(join(zweite, "paket/mmtrack.zweite/1.0.0/manifest.toml")));
  if (process.env.MMTRACK_PAKET) cpSync(join(strecken, "Meine Strecken.psxmod"), process.env.MMTRACK_PAKET);
  rmSync(zweite, { recursive: true });
  await s.taste("f", 0, 70);
  await s.bild("6-gebaut");
  await s.ruf("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "dark" }] });
  await s.bild("7-dunkel");

  // crash: what was not saved is offered again
  jetzt = await z();
  await s.taste("Escape", 0, 27);
  const p1 = await s.punkt(1);
  await s.ziehe(p1, [p1[0], p1[1] - 25]);
  const verloren = await z();
  assert.notDeepEqual(verloren, jetzt);
  await pause(2300);
  await s.ruf("Page.reload");
  await titel("Strecke öffnen");
  await knopf("Küchentisch");
  await titel("Nicht gespeicherte Änderungen");
  await knopf("Änderungen übernehmen");
  await s.bis("!document.querySelector('dialog').open && document.querySelector('#titel').textContent.includes('nicht gespeichert')");
  await s.ruhig();
  assert.deepEqual(await z(), verloren);

  // undecided: what was kept stays, also when another track was edited before
  const kopie = join(strecken, "Zwei"), gesichert = () => readdirSync(join(tmp, "config/sicherungen")).length;
  mkdirSync(kopie);
  writeFileSync(join(kopie, "track.json"), readFileSync(join(ordner, "track.json")));
  await s.taste("s", 2, 83);
  await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
  await oeffneAndere("Zwei");
  await s.bis("!document.querySelector('dialog').open && document.querySelector('#titel').textContent.startsWith('Zwei')");
  await s.ruhig();
  const p2 = await s.punkt(1);
  await s.ziehe(p2, [p2[0], p2[1] - 25]);
  await pause(2300);
  assert.equal(gesichert(), 1);
  await s.ruf("Page.reload");
  await titel("Strecke öffnen");
  await knopf("Küchentisch");
  await s.bis("editor.form() && !document.querySelector('dialog').open");
  await s.ruhig();
  const p3 = await s.punkt(1);
  await s.ziehe(p3, [p3[0], p3[1] - 5]);
  await s.taste("s", 2, 83);
  await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
  await oeffneAndere("Zwei");
  await titel("Nicht gespeicherte Änderungen");
  await s.taste("Escape", 0, 27);
  await s.bis("!document.querySelector('dialog').open && !document.querySelector('#oeffnen').disabled");
  await s.auf("#oeffnen");
  await titel("Strecke öffnen");
  assert.equal(gesichert(), 1);
  await knopf("Küchentisch");
  await s.bis("!document.querySelector('dialog').open && document.querySelector('#titel').textContent.startsWith('Küchentisch')");
  await s.ruhig();

  // how fast
  const kurz = await reaktion(s);
  await s.auf("#ansicht-2d");
  await pause(100);
  const kurz2 = await reaktion(s);
  await s.auf("#ansicht-beides");
  await s.taste("s", 2, 83);
  await s.bis("document.querySelector('#liste').textContent.includes('Gespeichert')");
  // closing the page with a name still being typed asks first
  const vorName = await z(), zu = () => s.js("!dispatchEvent(new Event('beforeunload', { cancelable: true }))");
  assert.equal(await zu(), false);
  await s.tippe("#menuname", "Getippt");
  assert.equal(await zu(), true);
  await s.ruhig();
  assert.equal((await z()).einstellungen.menuname, "Getippt");
  await s.taste("z", 2, 90);
  await s.ruhig();
  assert.deepEqual(await z(), vorName);
  const j = JSON.parse(readFileSync(join(ordner, "track.json")));
  j.strasse.punkte = lang(); delete j.strasse.belag;       // its picture is not copied
  j.blocks = Array.from({ length: 30 }, (_, i) => {   // on the rows, at the edge
    const p = j.strasse.punkte, q = p.filter((e, n) => e.y === p[(n + 1) % p.length].y && e.y === p.at(n - 1).y && e.x > 5000), { x, y } = q[Math.floor((i + 1) * q.length / 31)];
    return { polygon: [[x - 60, y + 180], [x + 60, y + 180], [x + 60, y + 300], [x - 60, y + 300]], height: 200 };
  });
  mkdirSync(join(strecken, "lang"));
  writeFileSync(join(strecken, "lang/track.json"), JSON.stringify(j));
  await s.auf("#fahrt-an");
  await s.auf("#fahrt-los");
  await s.bis("editor.raum().fahrt.anteil > 0.01");
  const vorLang = (await raum()).kamera;
  await s.auf("#oeffnen");
  await titel("Strecke öffnen");
  await knopf("lang");
  await s.bis("editor.form().mitte.length > 100");
  await s.bis(`editor.raum().kamera.abstand !== ${vorLang.abstand}`, "neu eingepasst");
  assert.deepEqual([(await raum()).fahrt.laeuft, (await raum()).fahrt.anteil], [false, 0]);
  await s.auf("#fahrt-frei");
  await s.ruhig();
  assert.equal((await z()).hindernisse.length, 30);
  const seit = Date.now();
  await umwegDa();
  console.log("Umweg um 30 Hindernisse noch " + (Date.now() - seit) + " ms; " + await s.js("document.querySelector('#meldungen').innerText"));
  await s.bild("8-lang");
  const weit = await reaktion(s);
  await s.auf("#ansicht-2d");
  await pause(100);
  const weit2 = await reaktion(s), t = ([a, b]) => `${a} / ${b} ms`;
  console.log(`Reaktion mit Vorschau (Median / 95 %): Oval ${t(kurz)}, ${await s.js("editor.form().laenge")} lang mit 30 Hindernissen ${t(weit)}; nur 2D: ${t(kurz2)}, ${t(weit2)}`);
  await s.auf("#ansicht-beides");

  // a browser without WebGL
  const { identifier } = await s.ruf("Page.addScriptToEvaluateOnNewDocument", { source: `const echt = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (art, ...mehr) { return art.startsWith("webgl") ? null : echt.call(this, art, ...mehr); };` });
  await s.ruf("Page.reload");
  await titel("Strecke öffnen");
  await knopf("Küchentisch");
  await s.bis("editor.form() && !document.querySelector('dialog').open");
  await s.ruhig();
  assert.ok(await s.js("editor.raum().fehlt && document.querySelector('#raum-hinweis').textContent.includes('kein 3D')"));
  const vorOhne = await z(), ohne = await s.punkt(2);
  await s.ziehe(ohne, [ohne[0] + 20, ohne[1]]);
  assert.notDeepEqual(await z(), vorOhne);
  await s.bild("8b-ohne-3d");
  await s.taste("z", 2, 90);
  await s.ruhig();
  await s.ruf("Page.removeScriptToEvaluateOnNewDocument", { identifier });

  }

  // the server goes away
  assert.deepEqual(s.fehler, []);
  server.kill("SIGINT");
  await s.bis("!document.querySelector('#warnung').hidden");
  await s.bild("9-aus");
  console.log("BROWSER OK");
} finally {
  chrom?.kill();
  server.kill();
  await pause(300);
  rmSync(tmp, { recursive: true, force: true, maxRetries: 5 });
}
process.exit(0);
