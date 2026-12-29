// A circuit of the game, as the server read it from the disc: what one can hit of it, and how it is drawn. It is only
// looked at; what stands on it is drawn by ansicht.js and ansicht3d.js.

const BREIT = 8;                    // numbers per corner: place, colour (1 = as bright as the picture), u and v
const HOCH = 40;                    // further up or down than this nothing lies, 1 = 1000 units
export const DURCH = 0.25;          // how much one sees from above of what hangs over the road

const minus = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const skalar = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const kreuz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

const bytes = (text) => Uint8Array.from(atob(text), (z) => z.charCodeAt(0));

export class Kulisse {
  /** stuecke: [{stil, halb, misch, hoch, zahlen}], texturen: {style: picture}, blicke: the camera at every place of the line */
  constructor(stuecke, texturen, blicke) {
    Object.assign(this, { stuecke, texturen, blicke });
    this.grenzen = null;            // [[x, y, z], [x, y, z]], null for an empty one
    for (const { zahlen } of stuecke) for (let i = 0; i < zahlen.length; i += BREIT) {
      this.grenzen ??= [[Infinity, Infinity, Infinity], [-Infinity, -Infinity, -Infinity]];
      for (let k = 0; k < 3; k++) {
        this.grenzen[0][k] = Math.min(this.grenzen[0][k], zahlen[i + k]);
        this.grenzen[1][k] = Math.max(this.grenzen[1][k], zahlen[i + k]);
      }
    }
  }

  /** The first face that a look from auge into a direction meets, seen from its front: {ort, stil}, or null. */
  trifft(auge, richtung) {
    let bestes = null, weit = Infinity;
    for (const { stil, zahlen: z } of this.stuecke) for (let i = 0; i < z.length; i += 3 * BREIT) {
      const a = [z[i], z[i + 1], z[i + 2]], u = [z[i + 8] - a[0], z[i + 9] - a[1], z[i + 10] - a[2]], v = [z[i + 16] - a[0], z[i + 17] - a[1], z[i + 18] - a[2]];
      const p = kreuz(richtung, v), n = skalar(u, p);
      if (n > -1e-12) continue;     // from behind the game does not show it
      const t = minus(auge, a), s = skalar(t, p) / n;
      if (s < 0 || s > 1) continue;
      const q = kreuz(t, u), r = skalar(richtung, q) / n, w = skalar(v, q) / n;
      if (r >= 0 && s + r <= 1 && w > 0 && w < weit) [bestes, weit] = [stil, w];
    }
    return bestes === null ? null : { ort: auge.map((c, i) => c + richtung[i] * weit), stil: bestes };
  }
}

/** The answer of the server to "kulisse". */
export const lies = ({ stuecke, texturen, blicke = [] }) => new Kulisse(
  stuecke.map((s) => ({ ...s, zahlen: new Float32Array(bytes(s.zahlen).buffer) })), new Map(texturen.map((t) => [t.stil, t])), blicke);

/** What is round a new track, from the answer to "folgen"; alt: what was, which stays when nothing in it is different. */
export function alsRaum(stuecke, alt = null) {
  const was = JSON.stringify(stuecke);
  return !stuecke.length ? null : alt?.was === was ? alt : Object.assign(lies({ stuecke, texturen: [] }), { was, eigen: stuecke.some(({ stil }) => stil.startsWith("bild:")) });
}

/** The form of a circuit of the game with the racing line for the middle of the road, which it has none of. */
export const alsForm = (form) => (form?.art === "umbau" ? { ...form, mitte: form.linie, breiten: form.linie.map(() => 600) } : form);

/** What puts places onto a picture from above, column by column, as Ansicht.aufBild does. massstab: pixels per unit */
export function vonOben([x, y], massstab, b, h) {
  const [u, v] = [2 * massstab / b, 2 * massstab / h];
  return [u, 0, 0, 0, 0, v, 0, 0, 0, 0, -1 / HOCH, 0, -x * u, -y * v, 0, 1];
}

const TEXTE = [`attribute vec3 ort, farbe; attribute vec2 uv; uniform mat4 blick; varying vec3 ton; varying highp vec2 stelle;
void main() { gl_Position = blick * vec4(ort, 1.0); ton = farbe; stelle = uv; }`,
`precision highp float; varying vec3 ton; varying highp vec2 stelle; uniform sampler2D bild; uniform float mit, deckung; uniform vec4 betont;
void main() {
  vec4 punkt = mix(vec4(1.0), texture2D(bild, stelle), mit);
  if (punkt.a < 0.5) discard;
  gl_FragColor = vec4(mix(min(punkt.rgb * ton, 1.0), betont.rgb, betont.a), deckung);
}`];

/** Draws it with one graphics context. */
export class Kulissenbild {
  /** weich: pictures are seen much smaller than they are */
  constructor(gl, weich = false) {
    Object.assign(this, { gl, weich, von: null, lager: [], karten: new Map() });
    this.programm = gl.createProgram();
    TEXTE.forEach((text, i) => {
      const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER);
      gl.shaderSource(s, text);
      gl.compileShader(s);
      gl.attachShader(this.programm, s);
    });
    ["ort", "farbe", "uv"].forEach((n, i) => gl.bindAttribLocation(this.programm, i, n));
    gl.linkProgram(this.programm);
    this.u = Object.fromEntries(["blick", "mit", "deckung", "betont"].map((n) => [n, gl.getUniformLocation(this.programm, n)]));
  }

  #nimm(kulisse, bild) {
    const { gl } = this;
    if (this.von === kulisse) return;
    for (const p of this.lager) gl.deleteBuffer(p);
    const bleibt = new Set(kulisse.stuecke.map(({ stil }) => stil && bild(stil)));     // a room is made anew with every change of the road
    for (const [b, k] of [...this.karten]) if (!bleibt.has(b)) gl.deleteTexture(k), this.karten.delete(b);
    this.lager = kulisse.stuecke.map(({ zahlen }) => {
      const p = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, p);
      gl.bufferData(gl.ARRAY_BUFFER, zahlen, gl.STATIC_DRAW);
      return p;
    });
    this.von = kulisse;
  }

  #karte(bild) {
    const { gl, karten } = this;
    if (!karten.has(bild)) {
      const karte = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, karte);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, bild.b, bild.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, bytes(bild.punkte));
      for (const [was, wie] of [["MIN_FILTER", this.weich ? "LINEAR" : "NEAREST"], ["MAG_FILTER", "NEAREST"], ["WRAP_S", "CLAMP_TO_EDGE"], ["WRAP_T", "CLAMP_TO_EDGE"]]) gl.texParameteri(gl.TEXTURE_2D, gl["TEXTURE_" + was], gl[wie]);
      karten.set(bild, karte);
    }
    return karten.get(bild);
  }

  /** hoch: how much is seen of what hangs over the road. betont: {stil, ton: [r, g, b]} of the texture that stands out.
   *  bild(style): the picture that lies on faces with it, null to leave it plain. Gives how many triangles there were. */
  male(kulisse, matrix, { hoch = 1, betont = null, bild = (stil) => kulisse.texturen.get(stil) } = {}) {
    this.#nimm(kulisse, bild);
    const { gl, u } = this;
    gl.useProgram(this.programm);
    gl.uniformMatrix4fv(u.blick, false, matrix);
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.enable(gl.CULL_FACE);
    gl.frontFace(gl.CW);
    for (const i of [0, 1, 2]) gl.enableVertexAttribArray(i);
    let anzahl = 0;
    const wann = ({ halb, hoch: h }) => (h && hoch < 1 ? 2 : halb ? 1 : 0);
    for (const runde of [0, 1, 2]) kulisse.stuecke.forEach((s, i) => {
      if (wann(s) !== runde) return;
      const viertel = s.halb && s.misch === 3, summe = s.halb && s.misch > 0, da = s.stil ? bild(s.stil) : null;
      gl.depthMask(runde === 0);
      gl.blendEquation(s.halb && s.misch === 2 ? gl.FUNC_REVERSE_SUBTRACT : gl.FUNC_ADD);
      gl.blendFuncSeparate(gl.SRC_ALPHA, summe ? gl.ONE : gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
      gl.uniform1f(u.deckung, (runde === 2 ? hoch : 1) * (viertel ? 0.25 : summe || !s.halb ? 1 : 0.5));
      gl.uniform4f(u.betont, ...(betont?.ton ?? [0, 0, 0]), betont && s.stil === betont.stil ? 0.45 : 0);
      gl.uniform1f(u.mit, da ? 1 : 0);
      if (da) gl.bindTexture(gl.TEXTURE_2D, this.#karte(da));
      gl.bindBuffer(gl.ARRAY_BUFFER, this.lager[i]);
      for (const [ort, breit, ab] of [[0, 3, 0], [1, 3, 3], [2, 2, 6]]) gl.vertexAttribPointer(ort, breit, gl.FLOAT, false, BREIT * 4, ab * 4);
      gl.drawArrays(gl.TRIANGLES, 0, s.anzahl);
      anzahl += s.anzahl / 3;
    });
    gl.depthMask(true);
    gl.disable(gl.CULL_FACE);
    gl.blendEquation(gl.FUNC_ADD);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    for (const i of [1, 2]) gl.disableVertexAttribArray(i);
    return anzahl;
  }
}

/** The circuit from above, under the drawing: made anew only when something in it changes. */
export class Draufsicht {
  constructor(neu) {
    this.canvas = document.createElement("canvas");
    this.gemalt = 0;
    this.neu = neu;                 // called when it has to be drawn once more
    this.gl = this.canvas.getContext("webgl", { antialias: true, alpha: false, preserveDrawingBuffer: true });
    this.fehlt = !this.gl;
    if (this.gl) this.bild = new Kulissenbild(this.gl, true);
    this.canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); this.fehlt = true; });
    this.canvas.addEventListener("webglcontextrestored", () => {
      this.bild = new Kulissenbild(this.gl, true);
      [this.fehlt, this.schon] = [false, null];
      this.neu();
    });
  }

  /** The canvas with it, b by h pixels of the page, f to one. aus: what else it is made of; grund: [r, g, b] beside it */
  male(kulisse, { s, x, y }, b, h, f, grund, aus, was) {
    const { canvas, gl } = this, jetzt = [kulisse, s, x, y, b, h, f, grund.join(), ...aus];
    if (this.fehlt) return null;
    if (this.schon && jetzt.every((v, i) => v === this.schon[i])) return canvas;
    this.schon = jetzt;
    Object.assign(canvas, { width: Math.round(b * f), height: Math.round(h * f) });
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(...grund, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    this.bild.male(kulisse, vonOben([x, y], s, b, h), { ...was, hoch: DURCH });
    this.gemalt++;
    return canvas;
  }
}
