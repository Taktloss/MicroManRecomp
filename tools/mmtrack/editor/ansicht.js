// The track from above.
import * as hindernisse from "./hindernisse.js";
import * as deko from "./deko.js";
import * as moebel from "./moebel.js";
import { trifftKreuzung, kreuzungBei, reihenfolge, stueck, oben } from "./kreuzungen.js";
import { Draufsicht } from "./kulisse.js";
import { trifft, verschiebe, zieheGriff, setzeBreite, fuegeEin, GANZ } from "./modell.js";

const FANG = 9, RUCK = 3;           // pixels: how near counts as hit, how far a click may move
const FELD = { x0: 0.5, y0: -32, x1: 32, y1: -0.5 };        // set from the limits of the server
export const HELL = "#a0a0a0";       // an obstacle without a style, as visual.DEFAULT_COLOR
const farbe = (stil, sonst) => (/^farbe:[0-9a-f]{6}$/i.test(stil ?? "") ? "#" + stil.slice(6) : sonst);

const GEDAEMPFT = 0.45;              // how much of a circuit of the game goes into the ground, so that the rest stands out
const imFeld = (v) => Math.max(-100, Math.min(100, v));

/** Draws at most once per picture of the screen, sharp at every scaling. */
export class Flaeche {
  constructor(canvas, male) {
    this.canvas = canvas;
    this.bild = canvas.getContext("2d");
    this.male = male;
    this.gemalt = 0;
    new ResizeObserver(() => this.bitte()).observe(canvas);
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { this.ton = null; this.bitte(); });
  }

  /** The colours of the page. */
  get farben() {
    if (!this.ton) {
      const s = getComputedStyle(document.documentElement);
      this.ton = Object.fromEntries(["tisch", "matte", "raster", "raster-stark", "druck", "griff", "fehler-bild", "fahrlinie",
        "fremd", "text", "leise", "linie"].map((n) => [n, s.getPropertyValue("--" + n).trim()]));
      this.schrift = getComputedStyle(document.body).fontFamily;
    }
    return this.ton;
  }

  bitte() {
    this.lauf ??= requestAnimationFrame(() => {
      this.lauf = null;
      const f = devicePixelRatio || 1, b = this.canvas.clientWidth, h = this.canvas.clientHeight;
      if (!b || !h) return;
      const [pb, ph] = [Math.round(b * f), Math.round(h * f)];
      if (this.canvas.width !== pb || this.canvas.height !== ph) Object.assign(this.canvas, { width: pb, height: ph });
      this.bild.setTransform(f, 0, 0, f, 0, 0);
      this.bild.clearRect(0, 0, b, h);
      this.male(this.bild, b, h, this.farben);
      this.gemalt++;
    });
  }

  ort(e) {
    const r = this.canvas.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  }
}

const zahlen = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);

export class Ansicht {
  /** halter: {zustand, form, folge, fremd, wahl (Set), stelle, setze(state, done), waehle([numbers])} */
  constructor(canvas, halter, grenzen) {
    this.h = halter;
    this.grenzen = grenzen;
    Object.assign(FELD, { x0: grenzen.xy[0] / 1000, x1: grenzen.xy[1] / 1000, y0: -grenzen.xy[1] / 1000, y1: -grenzen.xy[0] / 1000 });
    this.gross = null;              // the size it was fitted to; "frei" once the user has moved it
    this.blick = null;              // {s: pixels per unit, x, y: place in the middle}
    this.zug = null;
    this.flaeche = new Flaeche(canvas, (...a) => this.#male(...a));
    this.hinten = null;             // Draufsicht, once there is a circuit of the game
    canvas.addEventListener("pointerdown", (e) => this.#runter(e));
    canvas.addEventListener("pointermove", (e) => this.#weiter(e));
    canvas.addEventListener("pointerup", (e) => this.#los(e));
    canvas.addEventListener("pointercancel", (e) => this.#los(e));
    canvas.addEventListener("dblclick", (e) => this.#doppelt(e));
    canvas.addEventListener("wheel", (e) => this.#rad(e), { passive: false });
    canvas.addEventListener("keydown", (e) => this.#taste(e));
  }

  bitte() { this.flaeche.bitte(); }

  // ---- places

  aufBild([x, y]) {
    const c = this.flaeche.canvas, b = this.#sicher();
    return [c.clientWidth / 2 + (x - b.x) * b.s, c.clientHeight / 2 - (y - b.y) * b.s];
  }

  #vomBild([px, py]) {
    const c = this.flaeche.canvas, b = this.#sicher();
    return [b.x + (px - c.clientWidth / 2) / b.s, b.y - (py - c.clientHeight / 2) / b.s];
  }

  #sicher() {
    if (!this.blick) this.einpassen();
    return this.blick;
  }

  /** All of it in the picture, and again when the size changes until one moves it. */
  einpassen() {
    const c = this.flaeche.canvas, f = this.h.form;
    const orte = f ? [...f.mitte, ...f.links, ...f.rechts, ...this.h.zustand.stuetzen.map((p) => p.ort)] : [];
    let [x0, y0, x1, y1] = [FELD.x0, FELD.y0, FELD.x1, FELD.y1];
    if (orte.length) {
      const xs = orte.map((o) => o[0]), ys = orte.map((o) => o[1]);
      const rand = f.art === "umbau" ? 2.5 : 1;     // the line alone, and what lies round it
      [x0, y0, x1, y1] = [Math.min(...xs) - rand, Math.min(...ys) - rand, Math.max(...xs) + rand, Math.max(...ys) + rand];
    }
    this.gross = `${c.clientWidth} ${c.clientHeight}`;
    const s = Math.min(c.clientWidth / (x1 - x0), c.clientHeight / (y1 - y0));
    this.blick = { s: Math.min(400, Math.max(2, s || 20)), x: (x0 + x1) / 2, y: (y0 + y1) / 2 };
    this.bitte();
  }

  /** massstab: at least so many pixels per unit */
  zeigeOrt([x, y], massstab = 45) {
    const b = this.#sicher();
    this.blick = { s: Math.max(b.s, massstab), x, y };
    this.gross = "frei";
    this.bitte();
  }

  // ---- mouse

  #treffer(e) {
    const { form, zustand, wahl, auswahl } = this.h;
    if (!form) return null;
    const umbau = form.art === "umbau", passt = !umbau && form.stuetzen.length === zustand.stuetzen.length;
    const jetzt = { ...form, stuetzen: zustand.stuetzen, ...(passt ? {} : { mitte: [], links: [], rechts: [] }) };
    const [x, y] = this.#vomBild(this.flaeche.ort(e)), umkreis = FANG / this.#sicher().s;
    const was = trifft(jetzt, x, y, umkreis, this.#griffe(zustand, wahl));
    if (was?.art === "punkt" || was?.art === "griff") return was;
    const mitGriffen = this.h.sieht("normal");      // what turns and sizes is hidden like the fields for it
    const griff = mitGriffen && deko.trifftGriff(zustand, x, y, umkreis, [...this.h.dekowahl]);
    if (griff) return griff;
    const koerper = hindernisse.trifft(zustand, x, y, umkreis, mitGriffen ? [...auswahl] : [], reihenfolge(form).unten);
    if (koerper) return koerper;
    const teil = deko.trifft(form, zustand, x, y, umkreis, false);
    if (teil) return teil;
    const nummer = passt ? trifftKreuzung(form, x, y) : null;
    if (nummer !== null) return { ...was, art: "kreuzung", ort: form.kreuzungen[nummer - 1].ort };
    const unten = (umbau ? null : was) ?? deko.trifft(form, zustand, x, y, umkreis, true), stueck = unten || umbau ? null : moebel.trifft(zustand, this.#rahmen(), x, y, umkreis / 2);
    return stueck === null ? unten : { art: "moebel", nummer: stueck, boden: !!moebel.alle(zustand)[stueck].unter };
  }

  /** A ground lies nearly everywhere: only the chosen one is dragged, else one could not move the picture any more. */
  #fest(was) { return was?.boden && (was.art === "moebel" || !this.h.dekowahl.has(was.nummer)); }

  #rahmen() { return moebel.rahmen(this.h.zustand, this.h.form); }

  /** Points whose handles are shown: only one, else they lie all over each other. */
  #griffe(zustand, wahl) { return wahl.size === 1 && this.h.sieht("normal") ? [...wahl].filter((n) => n < zustand.stuetzen.length) : []; }

  #runter(e) {
    if (e.button > 1 || !this.h.form) return;
    this.flaeche.canvas.focus({ preventScroll: true });
    this.flaeche.canvas.setPointerCapture(e.pointerId);
    const start = this.flaeche.ort(e);
    if (this.h.setzt && e.button === 0) {
      const { zustand, nummer } = hindernisse.setze(this.h.zustand, this.h.form, this.#vomBild(start).map(imFeld));
      this.h.setze(zustand, true);
      return this.h.waehleHindernisse([nummer]);
    }
    if (this.h.setztDeko && e.button === 0) return this.h.setzeDeko(this.#vomBild(start).map(imFeld));
    if (this.h.setztMoebel && e.button === 0) return this.h.setzeMoebel(this.#vomBild(start));
    const was = e.button === 1 ? null : this.#treffer(e), { wahl, auswahl } = this.h;
    this.zug = { art: "schieben", start, blick: { ...this.#sicher() }, basis: this.h.zustand, von: this.#vomBild(start), gezogen: false, was };
    if (was?.art === "punkt") {
      if (e.shiftKey) {
        const neu = new Set(wahl);
        if (!neu.delete(was.nummer)) neu.add(was.nummer);
        this.h.waehle([...neu]);
      } else if (!wahl.has(was.nummer)) this.h.waehle([was.nummer]);
      this.zug.art = "punkt";
    } else if (was?.art === "griff" || was?.art === "rand") {
      if (was.art === "rand") this.h.waehle([was.nummer]);
      this.zug.art = was.art;
    } else if (was?.art === "hindernis") {
      if (e.shiftKey) {
        const neu = new Set(auswahl);
        if (!neu.delete(was.nummer)) neu.add(was.nummer);
        this.h.waehleHindernisse([...neu]);
      } else if (!auswahl.has(was.nummer)) this.h.waehleHindernisse([was.nummer]);
      this.zug.art = "hindernis";
    } else if (was?.art === "deko" && !this.#fest(was)) {
      const { dekowahl } = this.h;
      if (e.shiftKey) {
        const neu = new Set(dekowahl);
        if (!neu.delete(was.nummer)) neu.add(was.nummer);
        this.h.waehleDeko([...neu]);
      } else if (!dekowahl.has(was.nummer)) this.h.waehleDeko([was.nummer]);
      this.zug.art = "deko";
    } else if (was?.art === "moebel" && !this.#fest(was)) {
      const { moebelwahl } = this.h;
      if (e.shiftKey) {
        const neu = new Set(moebelwahl);
        if (!neu.delete(was.nummer)) neu.add(was.nummer);
        this.h.waehleMoebel([...neu]);
      } else if (!moebelwahl.has(was.nummer)) this.h.waehleMoebel([was.nummer]);
      this.zug.art = "moebel";
    } else if (["dreh", "kante", "deko-dreh", "deko-kante"].includes(was?.art)) this.zug.art = was.art;
  }

  #weiter(e) {
    const z = this.zug, c = this.flaeche.canvas;
    if (!z) {
      const was = this.h.setzt || this.h.setztDeko || this.h.setztMoebel ? { art: "setzen" } : this.#treffer(e), art = this.#fest(was) ? "boden" : was?.art;
      c.style.cursor = { setzen: "crosshair", hindernis: "move", dreh: "alias", kante: "ew-resize", deko: "move", moebel: "move", boden: "default", "deko-dreh": "alias", "deko-kante": "ew-resize", punkt: "move", griff: "move", kreuzung: "pointer", rand: "ew-resize", strasse: "copy" }[art] ?? "grab";
      return;
    }
    const hier = this.flaeche.ort(e);
    if (!z.gezogen && Math.hypot(hier[0] - z.start[0], hier[1] - z.start[1]) < RUCK) return;
    z.gezogen = true;
    if (z.art === "schieben") {
      this.gross = "frei";
      this.blick = { ...z.blick, x: z.blick.x - (hier[0] - z.start[0]) / z.blick.s, y: z.blick.y + (hier[1] - z.start[1]) / z.blick.s };
      return this.bitte();
    }
    const [x, y] = this.#vomBild(hier).map(imFeld);
    if (z.art === "moebel") {
      const [u, v] = this.#vomBild(hier);           // the room reaches further than the road may
      this.h.setze(moebel.schiebe(z.basis, [...this.h.moebelwahl], u - z.von[0], v - z.von[1], this.#rahmen()), false);
    } else if (z.art === "punkt") {
      this.h.setze(verschiebe(z.basis, [...this.h.wahl], x - z.von[0], y - z.von[1]), false);
    } else if (z.art === "hindernis") {
      this.h.setze(hindernisse.schiebe(z.basis, [...this.h.auswahl], x - z.von[0], y - z.von[1]), false);
    } else if (z.art === "deko") {
      this.h.setze(deko.schiebe(z.basis, [...this.h.dekowahl], x - z.von[0], y - z.von[1], this.h.form), false);
    } else if (z.art === "deko-kante") {
      const e0 = z.basis.deko[z.was.nummer], g = deko.griffe(e0, 0)[z.was.seite];
      this.h.setze(deko.ziehe(z.basis, z.was.nummer, z.was.seite, [g[0] + x - z.von[0], g[1] + y - z.von[1]], this.h.teil(e0.art).masse), false);
    } else if (z.art === "dreh" || z.art === "deko-dreh") {
      const [was, liste] = z.art === "dreh" ? [hindernisse, z.basis.hindernisse] : [deko, z.basis.deko], { mitte, drehung } = liste[z.was.nummer], grad = ([u, v]) => Math.atan2(v - mitte[1], u - mitte[0]) * 180 / Math.PI;
      this.h.setze(was.drehe(z.basis, z.was.nummer, Math.round(drehung + grad([x, y]) - grad(z.von)), e.shiftKey), false);
    } else if (z.art === "kante") {
      const g = hindernisse.griffe(z.basis.hindernisse[z.was.nummer])[z.was.seite];
      this.h.setze(hindernisse.ziehe(z.basis, z.was.nummer, z.was.seite, [g[0] + x - z.von[0], g[1] + y - z.von[1]]), false);
    } else if (z.art === "griff") {
      this.h.setze(zieheGriff(z.basis, z.was.nummer, z.was.seite, [x, y]), false);
    } else {
      const p = z.basis.stuetzen[z.was.nummer], wx = p.rechts[0] - p.links[0], wy = p.rechts[1] - p.links[1];
      const quer = Math.abs((x - p.ort[0]) * wy - (y - p.ort[1]) * wx) / (Math.hypot(wx, wy) || 1);
      const [von, bis] = this.grenzen.breite;
      this.h.setze(setzeBreite(z.basis, [z.was.nummer], Math.max(von, Math.min(bis, Math.round(quer * 200) * 10))), false);
    }
  }

  #los(e) {
    const z = this.zug;
    this.zug = null;
    if (!z) return;
    if (z.gezogen && z.art !== "schieben") this.h.setze(this.h.zustand, true);
    else if (!z.gezogen && z.art === "punkt" && !e.shiftKey) this.h.waehle([z.was.nummer]);
    else if (!z.gezogen && z.art === "hindernis" && !e.shiftKey) this.h.waehleHindernisse([z.was.nummer]);
    else if (!z.gezogen && z.art === "deko" && !e.shiftKey) this.h.waehleDeko([z.was.nummer]);
    else if (!z.gezogen && z.art === "moebel" && !e.shiftKey) this.h.waehleMoebel([z.was.nummer]);
    else if (!z.gezogen && z.art === "schieben" && e.type === "pointerup") {
      if (z.was?.art === "deko") return this.h.waehleDeko(e.shiftKey ? [...this.h.dekowahl, z.was.nummer] : [z.was.nummer]);
      if (z.was?.art === "moebel") return this.h.waehleMoebel(e.shiftKey ? [...this.h.moebelwahl, z.was.nummer] : [z.was.nummer]);
      if (z.was?.art === "kreuzung") this.h.waehleKreuzung(z.was.ort);
      else this.h.waehle([]);
    }
  }

  #doppelt(e) {
    if (this.h.setzt || this.h.setztDeko || this.h.setztMoebel) return;
    const was = this.#treffer(e);
    let { stueck, t } = was ?? {};
    if (was?.art === "rand") {                      // the edge belongs to the road as well
      const [x, y] = this.#vomBild(this.flaeche.ort(e));
      const { form, zustand } = this.h;
      ({ stueck, t } = trifft({ ...form, stuetzen: zustand.stuetzen, links: [], rechts: [] }, x, y, 1e-6) ?? {});
    }
    if (stueck === undefined) return;
    this.h.setze(fuegeEin(this.h.zustand, stueck, Math.max(0.02, Math.min(0.98, t))), true);
    this.h.waehle([stueck + 1]);
  }

  #rad(e) {
    e.preventDefault();
    const hier = this.flaeche.ort(e), [x, y] = this.#vomBild(hier), b = this.blick;
    const s = Math.min(400, Math.max(2, b.s * Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0015))));
    this.gross = "frei";
    this.blick = { s, x: x - (x - b.x) * b.s / s, y: y - (y - b.y) * b.s / s };
    if (this.zug) Object.assign(this.zug, { start: hier, blick: { ...this.blick } });
    this.bitte();
  }

  #taste(e) {
    const weg = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
    const { zustand, wahl, auswahl, dekowahl, moebelwahl } = this.h;
    if (!weg || this.zug || !wahl.size && !auswahl.size && !dekowahl.size && !moebelwahl.size) return;
    e.preventDefault();
    const um = e.shiftKey ? 0.5 : 0.05;
    if (dekowahl.size) return this.h.setze(deko.schiebe(zustand, [...dekowahl], weg[0] * um, weg[1] * um, this.h.form), true);
    if (moebelwahl.size) return this.h.setze(moebel.schiebe(zustand, [...moebelwahl], weg[0] * um, weg[1] * um, this.#rahmen()), true);
    const schiebe = auswahl.size ? hindernisse.schiebe : verschiebe;
    this.h.setze(schiebe(zustand, [...(auswahl.size ? auswahl : wahl)], weg[0] * um, weg[1] * um), true);
  }

  // ---- picture

  #male(g, b, h, t) {
    if (this.gross !== "frei" && this.gross !== `${b} ${h}` && !this.zug) this.einpassen();
    g.fillStyle = t.tisch;
    g.fillRect(0, 0, b, h);
    if (this.h.kulisse) this.#kulisse(g, b, h, t);
    else this.#matte(g, t), this.#raum(g, b, h, t);
    const { form, zustand, folge, fremd, wahl, stelle } = this.h;
    if (!form) return;
    const folgen = reihenfolge(form), koerper = folgen.oben.filter((n) => n < zustand.hindernisse.length);
    const neue = zustand.hindernisse.map((_, n) => n).slice(form.hindernisse.length);       // the form is not here yet
    const ringe = deko.umrisse(form, zustand);
    if (form.art !== "umbau") this.#moebel(g, t, zustand);
    this.#deko(g, t, form, zustand, ringe, true);
    if (form.art !== "umbau") this.#strasse(g, t, form, zustand);
    this.#hindernisse(g, t, form, zustand, folgen.unten, false);
    this.#bruecken(g, t, form, zustand);
    this.#pfeile(g, form);
    this.#ringe(g, fremd, null, t.fremd, 1.5);
    this.#hindernisse(g, t, form, zustand, [...koerper, ...neue], false);
    this.#hindernisse(g, t, form, zustand, folgen.unten, true);
    this.#deko(g, t, form, zustand, ringe, false);
    this.#hindernisgriffe(g, t, zustand);
    if (folge && !(this.zug?.gezogen && this.zug.art !== "schieben")) this.#folge(g, t, folge);
    this.#start(g, t, form);
    this.#punkte(g, t, zustand, wahl);
    // an obstacle is red itself, and a mark would hide it
    const stellen = [...this.h.fehler().filter((m) => !m.hindernisse && !m.deko), ...(folge?.hinweise ?? [])].flatMap((m) => m.orte);
    for (const o of stellen) this.#fehler(g, t, o, 12);
    if (stelle) this.#fehler(g, t, stelle, 20);
  }

  #matte(g, t) {
    const { s } = this.#sicher(), [l, o] = this.aufBild([FELD.x0, FELD.y1]), [r, u] = this.aufBild([FELD.x1, FELD.y0]);
    g.fillStyle = t.matte;
    g.beginPath();
    g.roundRect(l - 14, o - 14, r - l + 28, u - o + 28, 8);
    g.fill();
    g.font = `12px ${this.flaeche.schrift}`;
    g.fillStyle = t.druck;
    for (const [weite, ton] of [[1, t.raster], [5, t["raster-stark"]]]) {
      if (s * weite < 7) continue;
      g.strokeStyle = ton;
      g.lineWidth = 1;
      g.beginPath();
      for (let k = weite; k <= 32; k += weite) {
        const [x, y] = [this.aufBild([k, 0])[0], this.aufBild([0, -k])[1]].map((v) => Math.round(v) + 0.5);
        if (k < FELD.x1) g.moveTo(x, o), g.lineTo(x, u), g.moveTo(l, y), g.lineTo(r, y);
        if (weite === 5 && k < FELD.x1) {
          g.textAlign = "center"; g.textBaseline = "bottom"; g.fillText(k * 1000, x, o - 1);
          g.save(); g.translate(l - 1, y); g.rotate(-Math.PI / 2); g.fillText(k * 1000, 0, 0); g.restore();
        }
      }
      g.stroke();
    }
    g.strokeStyle = t.druck;
    g.lineWidth = 1.5;
    g.strokeRect(l, o, r - l, u - o);
  }

  /** The circuit of the game, dimmed. */
  #kulisse(g, b, h, t) {
    const { kulisse, zustand, textur, bilder } = this.h;
    this.hinten ??= new Draufsicht(() => this.bitte());
    const bild = this.hinten.male(kulisse, this.#sicher(), b, h, devicePixelRatio || 1, zahlen(t.tisch), [zustand.tausch, bilder, textur],
      { bild: this.h.bildVon, betont: textur && { stil: textur, ton: zahlen(t.griff) } });
    if (!bild) return this.#matte(g, t);
    g.drawImage(bild, 0, 0, b, h);
    g.globalAlpha = GEDAEMPFT;
    g.fillStyle = t.tisch;
    g.fillRect(0, 0, b, h);
    g.globalAlpha = 1;
  }

  /** What is round a new track: pale, and the walls of a room of its own as a frame. */
  #raum(g, b, h, t) {
    const { raum, bilder, grundbilder } = this.h;
    if (!raum) return;
    const [[x0, y0], [x1, y1]] = raum.grenzen, [l, o] = this.aufBild([x0, y1]), [r, u] = this.aufBild([x1, y0]);
    this.hinten ??= new Draufsicht(() => this.bitte());
    const bild = this.hinten.male(raum, this.#sicher(), b, h, devicePixelRatio || 1, zahlen(t.tisch), [bilder, grundbilder], { bild: this.h.raumbild });
    if (bild) {
      g.save();
      g.beginPath();
      g.rect(l, o, r - l, u - o);
      g.clip();
      g.globalAlpha = 0.5;
      g.drawImage(bild, 0, 0, b, h);
      g.restore();
    }
    if (!raum.eigen) return;
    g.strokeStyle = t.druck;
    g.lineWidth = 4;
    g.strokeRect(l, o, r - l, u - o);
  }

  #zug(g, orte, zu) {
    g.beginPath();
    orte.forEach((p, i) => g[i ? "lineTo" : "moveTo"](...this.aufBild(p)));
    if (zu) g.closePath();
  }

  #ringe(g, ringe, fuellung, strich, dicke) {
    for (const r of ringe) {
      this.#zug(g, r, true);
      if (fuellung) g.fillStyle = fuellung, g.fill();
      if (strich) g.strokeStyle = strich, g.lineWidth = dicke, g.stroke();
    }
  }

  #strasse(g, t, form, zustand) {
    const { boden } = form.stile ?? zustand.einstellungen, n = form.mitte.length, { s } = this.blick;
    const von = (stile, i, sonst) => farbe(stile[i % stile.length], this.h.bildfarben[stile[i % stile.length]] ?? sonst[i % 2]);
    if (!form.links.length) {                       // no road can be made of it: the middle in its width
      g.lineCap = "round";
      for (let i = 0; i < n; i++) {
        this.#zug(g, [form.mitte[i], form.mitte[(i + 1) % n]]);
        g.strokeStyle = von(boden, i, ["#8a8a8a", "#9b9b9b"]);
        g.lineWidth = Math.max(2, form.breiten[i] / 1000 * s);
        g.stroke();
      }
      g.lineCap = "butt";
      return;
    }
    this.#stuecke(g, form, zustand, [...form.mitte.keys()]);
  }

  /** Pieces of the road with their walls. */
  #stuecke(g, form, zustand, nummern) {
    const { boden, wand, links, rechts } = { ...zustand.einstellungen, ...form.stile }, seiten = links + rechts || 1;
    const von = (stile, i, sonst) => farbe(stile[i % stile.length], this.h.bildfarben[stile[i % stile.length]] ?? sonst[i % 2]);
    for (const i of nummern) {
      const ton = von(boden, i, ["#8a8a8a", "#9b9b9b"]);
      this.#ringe(g, [stueck(form, i)], ton, ton, 0.7);
      const quer = form.quer?.[i];
      if (quer) for (let k = 0; k + 1 < quer[0].length; k++) {         // the sides of a half pipe: the higher the darker
        const ring = [quer[0][k], quer[1][k], quer[1][k + 1], quer[0][k + 1]], mitte = quer[0].length / 2 - 1;
        if (k !== mitte) this.#ringe(g, [ring], `rgb(0 0 0 / ${Math.min(0.32, 0.08 * Math.abs(k - mitte))})`, null);
      }
    }
    for (const i of nummern) this.#ringe(g, form.waende.slice(i * seiten, (i + 1) * seiten), von(wand, i, ["#b0b0b0", "#d0d0d0"]), null);
  }

  /** The pieces that lead over others once more, with a shadow along their edges. */
  #bruecken(g, t, form, zustand) {
    const nummern = form.links.length ? [...oben(form)] : [], n = form.mitte.length, { s } = this.blick;
    if (!nummern.length) return;
    for (const [breit, ton] of [[0.5, "#00000030"], [0.25, "#00000048"]]) {
      g.beginPath();
      for (const i of nummern) {
        for (const seite of [form.links, form.rechts]) g.moveTo(...this.aufBild(seite[i])), g.lineTo(...this.aufBild(seite[(i + 1) % n]));
      }
      g.strokeStyle = ton;
      g.lineWidth = Math.max(4, breit * s) + (form.waende.length ? 0.2 * s : 0);
      g.stroke();
    }
    this.#stuecke(g, form, zustand, nummern);
    const wahl = kreuzungBei(form, this.h.kreuzung);
    if (!wahl) return;
    g.beginPath();
    for (const i of wahl.oben) {
      for (const seite of [form.links, form.rechts]) g.moveTo(...this.aufBild(seite[i])), g.lineTo(...this.aufBild(seite[(i + 1) % n]));
    }
    g.strokeStyle = t.griff; g.lineWidth = 3; g.stroke();
  }

  /** Which way it goes; not where that is under a bridge. */
  #pfeile(g, form) {
    const n = form.mitte.length, { s } = this.blick, unten = new Set(form.kreuzungen.flatMap((k) => k.unten));
    if (s * 0.35 < 4 || !form.links.length) return;
    g.strokeStyle = "#ffffffa0";
    g.lineWidth = 2;
    let weg = 0;
    for (let i = 0; i < n; i++) {
      const a = form.mitte[i], b = form.mitte[(i + 1) % n], lang = Math.hypot(b[0] - a[0], b[1] - a[1]);
      weg += lang;
      if (weg < 2.5 || !lang || unten.has(i)) continue;
      weg = 0;
      const [x, y] = this.aufBild(a), [u, v] = [(b[0] - a[0]) / lang, (a[1] - b[1]) / lang], w = 0.16 * s;
      g.beginPath();
      g.moveTo(x - u * w - v * w, y - v * w + u * w);
      g.lineTo(x, y);
      g.lineTo(x - u * w + v * w, y - v * w - u * w);
      g.stroke();
    }
  }

  /** Ready-made decor: the grounds, or the others, which one sees the road through. */
  #deko(g, t, form, zustand, ringe, boden) {
    const { dekowahl } = this.h, rot = new Set(this.h.fehler().flatMap((m) => m.deko ?? [])), farben = this.h.bildfarben;
    g.lineJoin = "round";
    zustand.deko.forEach((e, i) => {
      if ((e.art === "boden") !== boden) return;
      const stil = Object.values(e.stile)[0], auf = dekowahl.has(i), strich = rot.has(i) ? t["fehler-bild"] : auf ? t.griff : "#12201c";
      g.globalAlpha = boden ? 0.8 : 0.6;
      this.#ringe(g, [ringe[i]], farbe(stil, farben[stil] ?? HELL), null);
      g.globalAlpha = 1;
      this.#ringe(g, [ringe[i]], null, strich, auf || rot.has(i) ? 3 : 1);
    });
  }

  /** The outlines of the furniture; what it looks like from above is in the picture of the room. */
  #moebel(g, t, zustand) {
    const kaesten = moebel.kaesten(zustand, this.#rahmen()), { moebelwahl, bildfarben } = this.h, zieht = this.zug?.gezogen && this.zug.art === "moebel";
    g.lineJoin = "round";
    kaesten.map((k, i) => [k, i]).sort(([a], [b]) => a.oben - b.oben).forEach(([{ ring }, i]) => {
      const auf = moebelwahl.has(i), stil = moebel.alle(zustand)[i].stile?.oben;
      g.globalAlpha = 0.6;
      this.#ringe(g, [ring], auf && zieht ? farbe(stil, bildfarben[stil] ?? HELL) : null, null);
      g.globalAlpha = 1;
      this.#ringe(g, [ring], null, auf ? t.griff : "#12201c", auf ? 3 : 1);
    });
  }

  /** Where the handles of the one chosen obstacle or part are on the screen, null if there is none. */
  griffe() {
    if (!this.h.sieht("normal")) return null;
    const { zustand, auswahl, dekowahl } = this.h, h = auswahl.size === 1 ? zustand?.hindernisse[[...auswahl][0]] : null;
    const umkreis = FANG / this.#sicher().s, teil = dekowahl.size === 1 ? zustand?.deko[[...dekowahl][0]] : null;
    if (teil) return Object.fromEntries(Object.entries(deko.griffe(teil, umkreis)).map(([k, o]) => [k, this.aufBild(o)]));
    if (!h) return null;
    const { dreh, ...kanten } = hindernisse.griffe(h, umkreis);
    return Object.fromEntries(Object.entries({ dreh, ...(hindernisse.ziehbar(h, umkreis) ? kanten : {}) }).map(([k, o]) => [k, this.aufBild(o)]));
  }

  /** Those with these numbers. The body one runs into, dashed, reaches further than what is seen. verdeckt: only the
   *  dashed outline of what stands under a bridge, over everything. */
  #hindernisse(g, t, form, zustand, nummern, verdeckt) {
    const { auswahl } = this.h, rot = new Set(this.h.fehler().flatMap((m) => m.hindernisse ?? [])), farben = this.h.bildfarben;
    g.lineJoin = "round";
    for (const i of nummern) {
      const h = zustand.hindernisse[i];
      if (!h) continue;
      const ring = hindernisse.umriss(h), sperre = form.hindernisse[i]?.sperre, strich = rot.has(i) ? t["fehler-bild"] : auswahl.has(i) ? t.griff : "#12201c";
      if (verdeckt) {
        const auf = auswahl.has(i) || rot.has(i);
        this.#ringe(g, [ring], null, "#12201c", auf ? 4 : 3);
        g.setLineDash([5, 4]);
        this.#ringe(g, [ring], null, auf ? strich : "#fff", auf ? 3 : 1.5);
        g.setLineDash([]);
        continue;
      }
      if (sperre) {
        g.setLineDash([4, 3]);
        this.#ringe(g, [sperre], null, rot.has(i) ? t["fehler-bild"] : "#ffffffb0", 1);
        g.setLineDash([]);
      }
      const zu = h.eintrag?.visible === false ? null : farbe(h.stil, farben?.[h.stil] ?? HELL);
      this.#ringe(g, [ring], zu, strich, auswahl.has(i) || rot.has(i) ? 3 : 1.5);
      if (rot.has(i) && auswahl.has(i)) this.#ringe(g, [ring], null, t.griff, 1);
    }
  }

  #hindernisgriffe(g, t, zustand) {
    const { auswahl, dekowahl } = this.h;
    const orte = this.griffe();
    if (!orte?.dreh) return;                        // an arch has none
    const eins = dekowahl.size ? zustand.deko[[...dekowahl][0]] : zustand.hindernisse[[...auswahl][0]];
    const { dreh, ...kanten } = orte, mitte = this.aufBild(eins.mitte);
    g.strokeStyle = t.griff; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(...mitte); g.lineTo(...dreh); g.stroke();
    g.fillStyle = t.griff; g.strokeStyle = "#12201c";
    g.beginPath(); g.arc(...dreh, 6, 0, 7); g.fill(); g.stroke();
    for (const [x, y] of Object.values(kanten)) g.fillRect(x - 4, y - 4, 8, 8), g.strokeRect(x - 4, y - 4, 8, 8);
  }

  #folge(g, t, folge) {
    const linie = this.h.linie();
    if (linie.length) {
      this.#zug(g, linie, true);
      if (this.h.kulisse) g.strokeStyle = "#12201cb0", g.lineWidth = 4, g.stroke();     // on any texture
      g.strokeStyle = t.fahrlinie;
      g.lineWidth = 1.5;
      g.setLineDash([7, 6]);
      g.stroke();
      g.setLineDash([]);
    }
    for (const o of folge.teile) {
      const [x, y] = this.aufBild(o);
      g.beginPath();
      g.moveTo(x, y - 6); g.lineTo(x + 6, y); g.lineTo(x, y + 6); g.lineTo(x - 6, y); g.closePath();
      g.fillStyle = "#7fd0ff"; g.fill();
      g.strokeStyle = "#0b2a3a"; g.lineWidth = 1; g.stroke();
    }
  }

  #start(g, t, form) {
    if (!form.start) return;
    const { ort, richtung: [u, v] } = form.start, { s } = this.blick, [x, y] = this.aufBild(ort);
    let nah = 0;
    form.mitte.forEach((p, i) => { if (Math.hypot(p[0] - ort[0], p[1] - ort[1]) < Math.hypot(form.mitte[nah][0] - ort[0], form.mitte[nah][1] - ort[1])) nah = i; });
    const halb = form.breiten[nah] / 2000 * s, feld = Math.max(3, 0.08 * s);
    g.save();
    g.translate(x, y);
    g.rotate(Math.atan2(-v, u));
    for (let k = 0, q = -halb; q < halb; q += feld, k++) {
      for (const r of [0, 1]) {
        g.fillStyle = (k + r) % 2 ? "#111" : "#fff";
        g.fillRect((r - 1) * feld, q, feld, Math.min(feld, halb - q));
      }
    }
    g.fillStyle = "#fff";
    g.beginPath();
    g.moveTo(feld + 22, 0); g.lineTo(feld + 8, -8); g.lineTo(feld + 8, 8);
    g.fill();
    g.restore();
  }

  #punkte(g, t, zustand, wahl) {
    g.strokeStyle = "#12201c";
    for (const n of this.#griffe(zustand, wahl)) {
      const p = zustand.stuetzen[n], [x, y] = this.aufBild(p.ort);
      for (const seite of ["links", "rechts"]) {
        const [u, v] = this.aufBild(p[seite]);
        g.strokeStyle = t.griff; g.lineWidth = 1.5;
        g.beginPath(); g.moveTo(x, y); g.lineTo(u, v); g.stroke();
        g.fillStyle = t.griff; g.strokeStyle = "#12201c";
        g.fillRect(u - 5, v - 5, 10, 10); g.strokeRect(u - 5, v - 5, 10, 10);
      }
    }
    g.font = `600 12px ${this.flaeche.schrift}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    zustand.stuetzen.forEach((p, i) => {
      const [x, y] = this.aufBild(p.ort), belag = p.belag?.boden ?? p.belag?.wand;
      if (belag) {                                  // the surface changes here: a ring in its colour
        const { boden, wand } = zustand.einstellungen, stil = belag === GANZ ? (p.belag.boden ? boden : wand)[0] : belag;
        g.beginPath(); g.arc(x, y, wahl.has(i) ? 15 : 13, 0, 7);
        g.fillStyle = farbe(stil, this.h.bildfarben[stil] ?? "#9b9b9b"); g.fill();
        g.strokeStyle = "#12201c"; g.lineWidth = 1.5; g.stroke();
      }
      g.beginPath();
      g.arc(x, y, wahl.has(i) ? 11 : 9, 0, 7);
      g.fillStyle = wahl.has(i) ? t.griff : "#fff"; g.fill();
      g.strokeStyle = "#12201c"; g.lineWidth = 1.5; g.stroke();
      g.fillStyle = "#12201c"; g.fillText(i + 1, x, y + 0.5);
    });
  }

  #fehler(g, t, ort, r) {
    const [x, y] = this.aufBild(ort);
    for (const [ton, dicke] of [["#fff", 6], [t["fehler-bild"], 3]]) {
      g.strokeStyle = ton; g.lineWidth = dicke;
      g.beginPath(); g.arc(x, y, r, 0, 7); g.stroke();
    }
  }
}
