// The track in space: WebGL and mouse. What is shown is worked out in raum.js; nothing is edited here.
import { Kulissenbild } from "./kulisse.js";
import * as moebel from "./moebel.js";
import { strasse, koerper, hindernisse, schmuck, kanten, dekoKanten, trifftDing, trifftMoebel, startlinie, teile, band, matte, hoeheBei, aufBild, treffer, blickMatrix, strahl, runde, fahrt, winkel, TEMPO, BREITE, Kamera } from "./raum.js";
import { t, satz } from "./sprache.js";

const FANG = 12, RUCK = 3;          // pixels: how near counts as hit, how far a click may move
const OHNE = satz("Dieser Browser zeigt hier kein 3D. Zeichnen geht in der 2D-Ansicht weiter.");

const FLAECHEN = [`attribute vec3 ort, normale, farbe; attribute vec2 uv; uniform mat4 blick; uniform vec3 auge; uniform float vor; varying vec3 ton; varying highp vec2 stelle;
void main() {
  gl_Position = blick * vec4(ort + normalize(auge - ort) * vor, 1.0);
  float flach = length(normale.xy), seite = 0.723 + (flach > 0.0 ? 0.176 * dot(normale.xy / flach, vec2(0.6, -0.8)) : 0.0);
  ton = farbe * mix(seite, 1.0, max(normale.z, 0.0));      // decor.shade
  stelle = uv;
}`, `precision highp float; varying vec3 ton; varying highp vec2 stelle; uniform sampler2D bild; uniform bool mit;
void main() {
  vec4 punkt = texture2D(bild, fract(stelle * 0.99999 + 0.000005));
  if (mit && punkt.a < 0.5) discard;                       // the game leaves these out, and lights no pictures
  gl_FragColor = vec4(mit ? punkt.rgb : ton, 1.0);
}`];
const EINFACH = [`attribute vec3 ort; uniform mat4 blick; uniform float groesse;
void main() { gl_Position = blick * vec4(ort, 1.0); gl_PointSize = groesse; }`, `precision mediump float; uniform vec4 ton; uniform float rund;
void main() {
  float weit = length(gl_PointCoord - 0.5) * 2.0;
  if (rund > 0.5 && weit > 1.0) discard;
  gl_FragColor = rund > 0.5 && weit > 0.76 ? vec4(0.07, 0.13, 0.11, 1.0) : ton;
}`];

/** "#rrggbb" or "#rrggbbaa" as four numbers. */
const vier = (hex) => [1, 3, 5, 7].map((i) => (hex.length > i ? parseInt(hex.slice(i, i + 2), 16) / 255 : 1));

export class Raumansicht {
  /** halter as for Ansicht, with farben() of the page's colours, and zieht(): whether the road is being dragged; kulisse, textur,
   *  bildVon(style) and waehleTextur(style) for a circuit of the game. */
  constructor(canvas, halter, grenzen) {
    Object.assign(this, { canvas, h: halter, kamera: new Kamera(), zug: null, gemalt: 0, dreiecke: 0, fehlt: false });
    const [von, bis] = grenzen.xy.map((v) => v / 1000);
    this.feld = { x0: von, x1: bis, y0: -bis, y1: -von };
    this.spiel = grenzen.kamera;
    this.masse = Object.fromEntries(Object.entries(grenzen.kacheln).map(([k, v]) => [k, v / 1000]));
    this.fahrt = { an: false, laeuft: false, anteil: 0, tempo: 1 };
    this.uhr = null;                // when the drive was last drawn
    this.hinweis = canvas.parentElement.querySelector("p");
    this.gl = canvas.getContext("webgl", { antialias: true, alpha: false });
    if (this.gl) this.#ruest();
    this.#sage(!this.gl);
    canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); this.#sage(true); });
    canvas.addEventListener("webglcontextrestored", () => { this.#ruest(); this.#sage(false); this.bitte(); });
    canvas.addEventListener("pointerdown", (e) => this.#runter(e));
    canvas.addEventListener("pointermove", (e) => this.#weiter(e));
    canvas.addEventListener("pointerup", (e) => this.#los(e));
    canvas.addEventListener("pointercancel", (e) => this.#los(e));
    canvas.addEventListener("wheel", (e) => this.#rad(e), { passive: false });
    canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    new ResizeObserver(() => this.bitte()).observe(canvas);
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => this.bitte());
    this.#knoepfe();
    this.neueStrecke();
  }

  // ---- the drive

  #knopf(was) { return this.canvas.parentElement.querySelector("#fahrt-" + was); }

  #knoepfe() {
    this.#knopf("frei").onclick = () => this.fahre({ an: false, laeuft: false });
    this.#knopf("an").onclick = () => this.fahre({ an: true });
    this.#knopf("los").onclick = () => this.fahre({ laeuft: !this.fahrt.laeuft });
    this.#knopf("tempo").onclick = () => this.fahre({ tempo: this.fahrt.tempo === 1 ? 3 : 1 });
    this.#knopf("stelle").oninput = (e) => this.fahre({ anteil: e.target.value / 1000 });
  }

  fahre(neu) {
    if (neu.laeuft) this.uhr = null;
    Object.assign(this.fahrt, neu);
    const { an, laeuft, tempo } = this.fahrt;
    this.#knopf("frei").setAttribute("aria-pressed", !an);
    this.#knopf("an").setAttribute("aria-pressed", an);
    this.#knopf("los").textContent = laeuft ? t("Pause") : t("Start");
    this.#knopf("tempo").textContent = tempo + "×";
    for (const was of ["los", "tempo", "stelle"]) this.#knopf(was).hidden = !an;
    this.canvas.parentElement.querySelector("#einpassen-3d").hidden = an;
    this.#zeigeStelle();
    this.bitte();
  }

  #zeigeStelle() {
    const f = this.#knopf("stelle"), wert = String(Math.round(this.fahrt.anteil * 1000));
    if (f.value !== wert) f.value = wert;
  }

  /** Goes on by the time since the last picture; after a pause of the page not all at once. */
  #weiterfahren() {
    const jetzt = performance.now(), dt = this.uhr === null ? 0 : Math.min(0.1, (jetzt - this.uhr) / 1000), { fahrt: f } = this;
    this.uhr = jetzt;
    const lang = runde(this.h.form.mitte);
    if (lang) f.anteil = (f.anteil + TEMPO * f.tempo * dt / lang) % 1;
    this.#zeigeStelle();
    this.bitte();
  }

  /** Says again what stands here, in another language. */
  sprich() {
    this.fahre({});
    this.#sage(this.fehlt);
  }

  #sage(fehlt) {
    this.fehlt = fehlt;
    const text = fehlt ? t(OHNE) : "";
    if (this.hinweis.textContent !== text) this.hinweis.textContent = text;
    this.hinweis.hidden = !text;
    this.canvas.parentElement.querySelector("#fahrt").hidden = fehlt;
  }

  // ---- what the graphics card holds

  #ruest() {
    const { gl } = this;
    const programm = (texte) => {
      const p = gl.createProgram();
      texte.forEach((text, i) => {
        const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER);
        gl.shaderSource(s, text);
        gl.compileShader(s);
        gl.attachShader(p, s);
      });
      gl.bindAttribLocation(p, 0, "ort");
      gl.linkProgram(p);
      const namen = (art, wo) => Object.fromEntries(Array.from({ length: gl.getProgramParameter(p, art) }, (_, i) => (art === gl.ACTIVE_UNIFORMS ? gl.getActiveUniform(p, i) : gl.getActiveAttrib(p, i)).name).map((n) => [n, gl[wo](p, n)]));
      return { p, u: namen(gl.ACTIVE_UNIFORMS, "getUniformLocation"), a: namen(gl.ACTIVE_ATTRIBUTES, "getAttribLocation") };
    };
    this.flaechen = programm(FLAECHEN);
    this.einfach = programm(EINFACH);
    this.hinten = new Kulissenbild(gl);
    this.lager = {};                // name: {puffer, stuecke: [[style of a picture or "", from, how many]], aus: what it was made of}
    this.karten = new Map();        // {picture from the server: texture}
  }

  /** The triangles or places called name, made anew only when what they are made of has changed. */
  #haben(name, aus, mache, breite = BREITE) {
    const { gl } = this, alt = this.lager[name];
    if (alt && aus.every((v, i) => v === alt.aus[i])) return alt;
    const zahlen = mache(), gruppen = zahlen instanceof Map ? [...zahlen] : [["", zahlen]];
    const teil = { puffer: alt?.puffer ?? gl.createBuffer(), stuecke: [], aus };
    gl.bindBuffer(gl.ARRAY_BUFFER, teil.puffer);
    gl.bufferData(gl.ARRAY_BUFFER, gruppen.reduce((n, [, z]) => n + z.byteLength, 0), gl.DYNAMIC_DRAW);
    let von = 0;
    for (const [stil, z] of gruppen) {
      gl.bufferSubData(gl.ARRAY_BUFFER, von * breite * 4, z);
      teil.stuecke.push([stil, von, z.length / breite]);
      von += z.length / breite;
    }
    return (this.lager[name] = teil);
  }

  /** The picture of a style on the graphics card, null while it is not here. */
  #karte(stil) {
    const { gl, karten } = this, bild = stil && this.h.bilder.get(stil);
    if (!bild) return null;
    if (!karten.has(bild)) {
      const da = new Set(this.h.bilder.values());
      for (const [altes, karte] of karten) if (!da.has(altes)) { gl.deleteTexture(karte); karten.delete(altes); }
      const karte = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, karte);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, bild.b, bild.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, Uint8Array.from(atob(bild.punkte), (z) => z.charCodeAt(0)));
      for (const [was, wie] of [["MIN_FILTER", "NEAREST"], ["MAG_FILTER", "NEAREST"], ["WRAP_S", "CLAMP_TO_EDGE"], ["WRAP_T", "CLAMP_TO_EDGE"]]) gl.texParameteri(gl.TEXTURE_2D, gl["TEXTURE_" + was], gl[wie]);
      karten.set(bild, karte);
    }
    return karten.get(bild);
  }

  // ---- picture

  bitte() {
    this.#sage(this.fehlt);
    if (!this.fehlt) this.lauf ??= requestAnimationFrame(() => { this.lauf = null; this.#male(); });
  }

  /** At once: who looks at the pixels must do so before the browser clears them. */
  male() { this.#male(); }

  #seiten() { return this.canvas.clientWidth / this.canvas.clientHeight || 1; }

  #orte() {
    const f = this.h.form;
    return f ? [...(f.links.length ? [...f.links, ...f.rechts] : f.mitte), ...f.waende.flatMap((ring, i) => ring.map((p) => [...p, Math.max(...f.hoehen[i]) + Math.max(...f.wandhoehen[i])]))] : [];
  }

  /** The whole track in the picture, with the next one that is drawn, and again when the size changes until one moves. */
  einpassen() {
    this.gross = null;
    this.bitte();
  }

  /** Another track is open. */
  neueStrecke() {
    Object.assign(this.kamera, { drehung: Math.PI / 4, neigung: 0.8 });
    this.fahre({ laeuft: false, anteil: 0 });
    this.einpassen();
  }

  zeigeOrt(ort) {
    this.fahre({ an: false, laeuft: false });
    this.#frei();
    if (this.h.form) this.kamera.ziel = hoeheBei(this.h.form, ort);
    this.kamera.abstand = Math.min(this.kamera.abstand, 14);
    this.bitte();
  }

  /** From here on the camera stays where the user puts it. */
  #frei() {
    if (this.gross !== "frei") this.#passe();
    this.gross = "frei";
  }

  #passe() {
    const wie = `${this.canvas.clientWidth} ${this.canvas.clientHeight}`;
    if (!this.canvas.clientWidth || this.gross === "frei" || this.gross === wie) return;
    this.gross = wie;
    this.kamera.einpassen(this.#orte(), this.#seiten());
  }

  aufBild(ort) { return aufBild(this.#blick(), ort, this.canvas.clientWidth, this.canvas.clientHeight); }

  /** Where the drive is, null with the free camera. */
  #unterwegs() {
    const { form, kulisse } = this.h, blicke = kulisse?.blicke;
    return this.fahrt.an && form ? fahrt(form, this.fahrt.anteil, blicke?.length === form.mitte.length ? blicke : this.spiel) : null;
  }

  #blick(dort = this.#unterwegs()) {
    this.#passe();
    const seiten = this.#seiten();
    return dort ? blickMatrix(dort.auge, dort.ziel, winkel(seiten), seiten) : this.kamera.matrix(seiten);
  }

  #male() {
    const { gl, canvas } = this, { form, folge, zustand, wahl, stelle, bilder, bildfarben } = this.h, f = devicePixelRatio || 1;
    if (this.fehlt || !canvas.clientWidth || !canvas.clientHeight) return;
    const [b, h] = [canvas.clientWidth, canvas.clientHeight].map((v) => Math.round(v * f));
    if (canvas.width !== b || canvas.height !== h) Object.assign(canvas, { width: b, height: h });
    if (form && this.fahrt.laeuft) this.#weiterfahren();
    const { auswahl, dekowahl } = this.h, linie = this.h.linie(), toene = this.h.farben(), dort = this.#unterwegs(), blick = this.#blick(dort);
    gl.viewport(0, 0, b, h);
    gl.clearColor(...vier(toene.tisch));
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    this.gemalt++;
    this.dreiecke = 0;
    const { kulisse, textur, raum } = this.h, umbau = form?.art === "umbau";
    if (kulisse) this.dreiecke += this.hinten.male(kulisse, blick, { bild: this.h.bildVon, betont: textur && { stil: textur, ton: vier(toene.griff).slice(0, 3) } });
    else if (raum) this.dreiecke += this.hinten.male(raum, blick, { bild: this.h.raumbild });
    else if (!umbau) this.#matte(toene, blick, form ? matte(form).z : 0);
    if (!form) return;
    gl.useProgram(this.flaechen.p);
    gl.uniformMatrix4fv(this.flaechen.u.blick, false, blick);
    gl.uniform3fv(this.flaechen.u.auge, dort?.auge ?? this.kamera.auge());
    const { einstellungen } = zustand, still = folge && !this.h.zieht();
    if (folge) this.#flaechen(this.#haben("koerper", [folge], () => koerper(folge.koerper)), 0);
    if (!umbau) this.#flaechen(this.#haben("strasse", [form, einstellungen, bildfarben], () => strasse(form, { ...einstellungen, ...form.stile }, bildfarben, this.masse)), 0);
    this.#flaechen(this.#haben("hindernisse", [form, zustand.hindernisse, bildfarben], () => hindernisse(form, zustand, bildfarben, this.masse, (stil) => bilder.get(stil)?.kachel)), 0);
    this.#flaechen(this.#haben("schmuck", [form, zustand.deko, bildfarben], () => schmuck(form, zustand, bildfarben)), 0);
    this.#flaechen(this.#haben("start", [form], () => startlinie(form)), 0.1);
    if (still) this.#flaechen(this.#haben("linie", [linie], () => band(linie, 0.06, "#ffffff")), umbau ? 0.3 : 0.1);     // of the game it runs a little below the floor
    if (still) this.#flaechen(this.#haben("teile", [folge], () => teile(folge.teile)), 0);

    // seen through walls as well
    gl.disable(gl.DEPTH_TEST);
    const punkte = zustand.stuetzen.map((p) => p.ort), fehler = this.h.fehler();
    const stellen = [...fehler.filter((m) => !m.hindernisse && !m.deko), ...(folge?.hinweise ?? [])].flatMap((m) => m.orte);
    const rot = fehler.flatMap((m) => m.hindernisse ?? []);
    if (rot.length) {
      this.#einfach(blick, this.#haben("rot", [form, rot.join()], () => kanten(form, rot), 3), gl.LINES, vier(toene["fehler-bild"]));
      const mitten = zustand.hindernisse.flatMap(({ mitte }, i) => (rot.includes(i) && !auswahl.has(i)
        ? [[...mitte, form.hindernisse[i]?.unten ?? hoeheBei(form, mitte)[2]]] : []));       // it may stand under a bridge
      this.#punkte(blick, mitten, vier(toene["fehler-bild"]), 11 * f);
    }
    const falsch = fehler.flatMap((m) => m.deko ?? []);
    if (falsch.length) {
      this.#einfach(blick, this.#haben("rote deko", [form, falsch.join()], () => dekoKanten(form, falsch), 3), gl.LINES, vier(toene["fehler-bild"]));
      this.#punkte(blick, falsch.filter((n) => form.deko[n] && !dekowahl.has(n)).map((n) => form.deko[n].ort), vier(toene["fehler-bild"]), 11 * f);
    }
    if (dekowahl.size) this.#einfach(blick, this.#haben("dekokanten", [form, dekowahl], () => dekoKanten(form, [...dekowahl]), 3), gl.LINES, vier(toene.griff));
    const { moebelwahl } = this.h;
    if (moebelwahl.size) this.#einfach(blick, this.#haben("moebelkanten", [form, einstellungen, moebelwahl], () => kanten({ hindernisse: this.#kaesten() }, [...moebelwahl]), 3), gl.LINES, vier(toene.griff));
    if (auswahl.size) this.#einfach(blick, this.#haben("kanten", [form, auswahl], () => kanten(form, [...auswahl]), 3), gl.LINES, vier(toene.griff));
    this.#punkte(blick, punkte.filter((_, i) => !wahl.has(i)), [1, 1, 1, 1], 9 * f);
    this.#punkte(blick, stellen.map((o) => hoeheBei(form, o)), vier(toene["fehler-bild"]), 16 * f);
    if (stelle) this.#punkte(blick, [hoeheBei(form, stelle)], vier(toene["fehler-bild"]), 24 * f);
    this.#punkte(blick, punkte.filter((_, i) => wahl.has(i)), vier(toene.griff), 18 * f);
    if (dort) this.#punkte(blick, [dort.ziel], vier(toene.griff), 13 * f);
  }

  #flaechen({ puffer, stuecke }, vor) {
    const { gl, flaechen: { a, u } } = this;
    gl.uniform1f(u.vor, vor);
    gl.bindBuffer(gl.ARRAY_BUFFER, puffer);
    for (const [n, breit, ab] of [["ort", 3, 0], ["normale", 3, 3], ["farbe", 3, 6], ["uv", 2, 9]]) {
      gl.enableVertexAttribArray(a[n]);
      gl.vertexAttribPointer(a[n], breit, gl.FLOAT, false, BREITE * 4, ab * 4);
    }
    for (const [stil, von, anzahl] of stuecke) {
      if (!anzahl) continue;
      const karte = this.#karte(stil);
      gl.uniform1i(u.mit, karte ? 1 : 0);
      gl.bindTexture(gl.TEXTURE_2D, karte);
      gl.drawArrays(gl.TRIANGLES, von, anzahl);
      this.dreiecke += anzahl / 3;
    }
  }

  #einfach(blick, { puffer, stuecke: [[, , anzahl]] }, art, ton, groesse = 1) {
    const { gl, einfach: { p, u }, flaechen: { a } } = this;
    gl.useProgram(p);
    for (const n of [a.normale, a.farbe, a.uv]) gl.disableVertexAttribArray(n);
    gl.uniformMatrix4fv(u.blick, false, blick);
    gl.uniform4fv(u.ton, ton);
    gl.uniform1f(u.groesse, groesse);
    gl.uniform1f(u.rund, art === gl.POINTS ? 1 : 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, puffer);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.drawArrays(art, 0, anzahl);
  }

  #punkte(blick, orte, ton, groesse) {
    if (orte.length) this.#einfach(blick, this.#haben("punkte", [{}], () => new Float32Array(orte.flat()), 3), this.gl.POINTS, ton, groesse);
  }

  /** The mat as from above: its field is the area the game allows, a square 1000 units. */
  #matte(toene, blick, z) {
    const { gl, feld: { x0, y0, x1, y1 } } = this, r = 0.5;
    const flaeche = () => new Float32Array([x0 - r, y0 - r, z, x1 + r, y0 - r, z, x0 - r, y1 + r, z, x1 + r, y1 + r, z]);
    const linien = (weite) => () => {
      const aus = [];
      for (let k = weite; k < x1; k += weite) aus.push(k, y0, z, k, y1, z, x0, -k, z, x1, -k, z);
      return new Float32Array(aus);
    };
    this.#einfach(blick, this.#haben("matte", [z], flaeche, 3), gl.TRIANGLE_STRIP, vier(toene.matte));
    gl.disable(gl.DEPTH_TEST);      // nothing else is there yet, and lines in a plane flicker
    this.#einfach(blick, this.#haben("raster", [z], linien(1), 3), gl.LINES, vier(toene.raster));
    this.#einfach(blick, this.#haben("raster5", [z], linien(5), 3), gl.LINES, vier(toene["raster-stark"]));
    gl.enable(gl.DEPTH_TEST);
  }

  // ---- mouse

  #ort(e) { const r = this.canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }

  #punkt([x, y]) {
    const c = this.canvas;
    return this.h.form ? treffer(this.#blick(), this.h.zustand.stuetzen.map((p) => p.ort), x, y, c.clientWidth, c.clientHeight, FANG) : null;
  }

  #kaesten() { const { zustand, form } = this.h; return moebel.kaesten(zustand, moebel.rahmen(zustand, form)); }

  #ding([x, y]) {
    const c = this.canvas, { form, zustand } = this.h;
    if (!form) return null;
    const ding = trifftDing(this.#blick(), form, zustand, x, y, c.clientWidth, c.clientHeight);
    const nummer = ding || form.art === "umbau" ? null : trifftMoebel(this.#blick(), form, this.#kaesten(), x, y, c.clientWidth, c.clientHeight);
    return nummer === null ? ding : { art: "moebel", nummer };
  }

  /** What the circuit of the game shows at a place of the screen: the style of the face there, "" for a plain one, or null. */
  #textur([x, y]) {
    const c = this.canvas, dort = this.#unterwegs(), hier = strahl(this.#blick(dort), x, y, c.clientWidth, c.clientHeight);
    return this.h.kulisse.trifft(dort?.auge ?? this.kamera.auge(), hier)?.stil ?? null;
  }

  #runter(e) {
    if (this.fehlt || this.zug || !this.h.form) return;
    if (e.button === 1) e.preventDefault();             // no scrolling by itself
    this.canvas.focus({ preventScroll: true });
    this.canvas.setPointerCapture(e.pointerId);
    const hier = this.#ort(e);
    this.zug = { schieben: e.button > 0 || e.shiftKey, waehlt: e.button === 0, anfang: hier, zuletzt: hier, gezogen: false };
  }

  #weiter(e) {
    const z = this.zug, hier = this.#ort(e);
    if (!z) { if (!this.fehlt) this.canvas.style.cursor = this.#punkt(hier) === null && this.#ding(hier) === null ? (this.fahrt.an ? "default" : "grab") : "pointer"; return; }
    if (!z.gezogen && Math.hypot(hier[0] - z.anfang[0], hier[1] - z.anfang[1]) < RUCK) return;
    z.gezogen = true;
    if (this.fahrt.an) return;                      // the drive has its own camera
    this.#frei();
    const dx = hier[0] - z.zuletzt[0], dy = hier[1] - z.zuletzt[1];
    z.zuletzt = hier;
    if (z.schieben) this.kamera.schiebe(dx, dy, this.canvas.clientHeight);
    else this.kamera.drehe(dx, dy);
    this.bitte();
  }

  #los(e) {
    const z = this.zug;
    this.zug = null;
    if (!z || z.gezogen || !z.waehlt || e.type !== "pointerup") return;
    const punkt = this.#punkt(z.anfang), ding = punkt === null ? this.#ding(z.anfang) : { art: "punkt", nummer: punkt };
    if (!ding) return this.h.kulisse ? this.h.waehleTextur(this.#textur(z.anfang)) : this.h.waehle([]);
    const n = ding.nummer, [alt, waehle] = { punkt: [this.h.wahl, this.h.waehle], hindernis: [this.h.auswahl, this.h.waehleHindernisse], deko: [this.h.dekowahl, this.h.waehleDeko], moebel: [this.h.moebelwahl, this.h.waehleMoebel] }[ding.art];
    if (!e.shiftKey) return waehle([n]);
    const wahl = new Set(alt);
    if (!wahl.delete(n)) wahl.add(n);
    waehle([...wahl]);
  }

  #rad(e) {
    e.preventDefault();
    if (this.fehlt || this.fahrt.an) return;
    this.#frei();
    const c = this.canvas, [x, y] = this.#ort(e);
    this.kamera.zoome(Math.exp(e.deltaY * (e.deltaMode ? 0.05 : 0.0015)), this.kamera.ort(x, y, c.clientWidth, c.clientHeight));
    this.bitte();
  }
}
