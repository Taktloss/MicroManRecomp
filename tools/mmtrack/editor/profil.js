// The height along the lap.
import { setzeHoehe } from "./modell.js";
import { Flaeche } from "./ansicht.js";
import { striche } from "./kreuzungen.js";

const RAND = { links: 62, rechts: 16, oben: 14, unten: 14 };

export class Profil {
  /** halter as for Ansicht */
  constructor(canvas, halter) {
    this.h = halter;
    this.zug = null;
    this.flaeche = new Flaeche(canvas, (...a) => this.#male(...a));
    canvas.addEventListener("pointerdown", (e) => this.#runter(e));
    canvas.addEventListener("pointermove", (e) => this.#weiter(e));
    for (const was of ["pointerup", "pointercancel"]) canvas.addEventListener(was, () => this.#los());
    canvas.addEventListener("keydown", (e) => {
      const um = { ArrowUp: 1, ArrowDown: -1 }[e.key];
      if (!um || !this.h.wahl.size || !canvas.clientHeight) return;       // hidden it does nothing
      e.preventDefault();
      this.h.setze(this.#hebe(this.h.zustand, um * (e.shiftKey ? 0.5 : 0.05)), true);
    });
  }

  bitte() { this.flaeche.bitte(); }

  #hebe(zustand, um) {
    return [...this.h.wahl].reduce((z, n) => setzeHoehe(z, [n], Math.max(-100, Math.min(100, z.stuetzen[n].ort[2] + um))), zustand);
  }

  /** Where everything lies: the way of the cross-sections and points, and the heights shown. */
  #masse() {
    const { form, zustand } = this.h, { mitte, stuetze } = form;
    const weg = [0];
    mitte.forEach((a, i) => { const b = mitte[(i + 1) % mitte.length]; weg.push(weg[i] + Math.hypot(b[0] - a[0], b[1] - a[1])); });
    const punkte = zustand.stuetzen.map((p, n) => {
      const i = stuetze.findIndex((k) => k >= n);
      return [i < 0 ? weg.at(-1) : weg[i], p.ort[2]];
    });
    const hoehen = [...mitte.map((p) => p[2]), ...punkte.map((p) => p[1])];
    let [von, bis] = [Math.min(...hoehen), Math.max(...hoehen)];
    const luft = Math.max(0.3, (2.4 - (bis - von)) / 2, (bis - von) * 0.1);
    return { weg, punkte, lang: weg.at(-1) || 1, von: von - luft, bis: bis + luft };
  }

  #aufBild(m, [weg, hoehe]) {
    const c = this.flaeche.canvas;
    return [RAND.links + weg / m.lang * (c.clientWidth - RAND.links - RAND.rechts),
      RAND.oben + (m.bis - hoehe) / (m.bis - m.von) * (c.clientHeight - RAND.oben - RAND.unten)];
  }

  /** For the check of the page. */
  punkt(n) { const m = this.#masse(); return this.#aufBild(m, m.punkte[n]); }

  #treffer(e) {
    if (!this.h.form) return -1;
    const m = this.#masse(), [x, y] = this.flaeche.ort(e);
    let best = -1, weit = 14;
    m.punkte.forEach((p, i) => {
      const [u, v] = this.#aufBild(m, p), d = Math.hypot(u - x, v - y);
      if (d < weit) [best, weit] = [i, d];
    });
    return best;
  }

  #runter(e) {
    if (e.button) return;
    const n = this.#treffer(e);
    if (n < 0) return;
    this.flaeche.canvas.setPointerCapture(e.pointerId);
    if (!this.h.wahl.has(n)) this.h.waehle([n]);
    this.zug = { y: this.flaeche.ort(e)[1], basis: this.h.zustand, masse: this.#masse(), gezogen: false };
  }

  #weiter(e) {
    const z = this.zug, c = this.flaeche.canvas;
    if (!z) { c.style.cursor = this.#treffer(e) < 0 ? "default" : "ns-resize"; return; }
    const dy = z.y - this.flaeche.ort(e)[1];
    if (!z.gezogen && Math.abs(dy) < 3) return;
    z.gezogen = true;
    const je = (z.masse.bis - z.masse.von) / (c.clientHeight - RAND.oben - RAND.unten);
    this.h.setze(this.#hebe(z.basis, Math.round(dy * je * 100) / 100), false);
  }

  #los() {
    const z = this.zug;
    this.zug = null;
    if (z?.gezogen) this.h.setze(this.h.zustand, true);
  }

  #male(g, b, h, t) {
    if (!this.h.form?.mitte.length) return;
    const m = this.#masse(), { form, wahl } = this.h;
    if (this.zug) Object.assign(m, { von: this.zug.masse.von, bis: this.zug.masse.bis });     // stands still while one drags
    const stufe = [0.5, 1, 2, 5, 10, 20, 50].find((s) => (m.bis - m.von) / s <= 4) ?? 100;
    g.font = `12px ${this.flaeche.schrift}`;
    g.textAlign = "right"; g.textBaseline = "middle";
    g.lineWidth = 1;
    for (let k = Math.ceil(m.von / stufe) * stufe; k <= m.bis; k += stufe) {
      const y = Math.round(this.#aufBild(m, [0, k])[1]) + 0.5;
      g.strokeStyle = t.linie; g.fillStyle = t.leise;
      g.beginPath(); g.moveTo(RAND.links, y); g.lineTo(b - RAND.rechts, y); g.stroke();
      g.fillText(Math.round(k * 1000), RAND.links - 8, y);
    }
    for (const { weg, hoehe, andere } of striche(form)) {        // where it crosses itself, and how high the other way is
      const [x, y] = this.#aufBild(m, [weg, hoehe]), v = this.#aufBild(m, [weg, andere])[1];
      g.strokeStyle = t.leise; g.lineWidth = 1.5;
      g.setLineDash([3, 3]);
      g.beginPath(); g.moveTo(x, y); g.lineTo(x, v); g.stroke();
      g.setLineDash([]);
      g.lineWidth = 3;
      g.beginPath(); g.moveTo(x - 9, v); g.lineTo(x + 9, v); g.stroke();
    }
    const zug = [...form.mitte.map((p, i) => [m.weg[i], p[2]]), [m.lang, form.mitte[0][2]]];
    g.beginPath();
    zug.forEach((p, i) => g[i ? "lineTo" : "moveTo"](...this.#aufBild(m, p)));
    g.strokeStyle = t.text; g.lineWidth = 2; g.stroke();
    m.punkte.forEach((p, i) => {
      const [x, y] = this.#aufBild(m, p);
      g.beginPath(); g.arc(x, y, wahl.has(i) ? 10 : 8, 0, 7);
      g.fillStyle = wahl.has(i) ? t.griff : "#fff"; g.fill();
      g.strokeStyle = "#12201c"; g.lineWidth = 1.5; g.stroke();
      g.fillStyle = "#12201c"; g.textAlign = "center"; g.fillText(i + 1, x, y + 0.5);
    });
  }
}
