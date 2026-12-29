// The fields beside the track: of the chosen points, and of the whole road.
import { setzeBreite, setzeHoehe, setzeArt, artVon, loesche, umdrehen, belagBei, setzeBelag, GANZ, halfpipe, halfpipeAus, umgebung, setzeUmgebung, setzeRaum, setzeWand, waende, MOST_BILDER } from "./modell.js";
import * as hindernisse from "./hindernisse.js";
import * as deko from "./deko.js";
import * as moebel from "./moebel.js";
import { knopf, name, probe } from "./auswahl.js";
import { kreuzungBei } from "./kreuzungen.js";
import { el, frage } from "./dialoge.js";
import { MODUSNAMEN, verborgen } from "./modus.js";
import { t, tn, satz, sprache } from "./sprache.js";

const MASSE = { breite: satz("Breite"), laenge: satz("Länge"), hoehe: satz("Höhe"), groesse: satz("Größe"), balken: satz("Balken") };
const STILE = { bild: satz("Aussehen"), nadeln: satz("Nadeln"), stamm: satz("Stamm"), wand: satz("Wände"), dach: satz("Dach"), seiten: satz("Seiten"),
  oben: satz("Oben"), pfosten: satz("Pfosten"), balken: satz("Balken") };
const WAHL = { dach: [satz("Dachform"), { spitz: satz("spitz"), flach: satz("flach") }], pfosten: [satz("Pfosten"), { mit: satz("mit"), ohne: satz("ohne") }] };
/** Road or walls from the chosen points on: the label, the title of the choice, what the two buttons do. */
const BELAG = {
  boden: [satz("Boden"), satz("Boden ab hier"), satz("Boden: kein Wechsel an dieser Stelle"), satz("Boden: ab hier wieder wie die ganze Strecke")],
  wand: [satz("Wände"), satz("Wände ab hier"), satz("Wände: kein Wechsel an dieser Stelle"), satz("Wände: ab hier wieder wie die ganze Strecke")],
};
const NEUE_PIPE = [50, 400];
/** The one choice of the simple mode while two take turns. */
const EINER = { boden: satz("Boden: ersetzt beide, die sich abwechseln"), wand: satz("Wände: ersetzt beide, die sich abwechseln") };
const raum = (was) => was.stil.startsWith("raum:");
const gleich = (werte) => (werte.every((w) => w === werte[0]) ? werte[0] : null);

export class Panel {
  /** halter as for Ansicht, with eigenesBild() that lets the user choose a picture, and aussehen(title, style, apply) */
  constructor(ort, halter, grenzen) {
    Object.assign(this, { ort, h: halter, grenzen, bild: "", menue: null, gedrueckt: false, spaeter: false });
    // A button must not be replaced between press and release, or its click never comes.
    ort.addEventListener("pointerdown", (e) => { this.gedrueckt = !!e.target.closest("button, input[type=checkbox], input[type=range]"); });
    const los = () => setTimeout(() => {
      this.gedrueckt = false;
      if (this.spaeter) this.zeige(true);
    });
    for (const art of ["pointerup", "pointercancel", "blur"]) addEventListener(art, los);
  }

  /** Makes the fields anew where something they show has changed. While one types nothing is taken away. */
  zeige(erzwingen = false) {
    const { zustand, wahl, auswahl, dekowahl, moebelwahl } = this.h, umbau = this.h.umbau();
    if (!zustand) return this.ort.replaceChildren();
    if (this.gedrueckt) {
      this.spaeter = true;
      return;
    }
    this.spaeter = false;
    const nummern = [...wahl], punkte = nummern.map((n) => zustand.stuetzen[n]);
    const gewaehlt = [...auswahl], nummer = this.h.form?.hindernisse[gewaehlt[0]]?.nummer ?? gewaehlt[0] + 1, koerper = gewaehlt.map((n) => zustand.hindernisse[n]);
    const lagen = gewaehlt.map((n) => this.h.form?.hindernisse[n] ?? {}), kreuzung = this.h.form && kreuzungBei(this.h.form, this.h.kreuzung);
    const schmuck = [...dekowahl].filter((n) => n < zustand.deko.length), titel = this.h.form?.deko[schmuck[0]]?.titel;
    const stuecke = umbau ? [] : [...moebelwahl].filter((n) => n < moebel.alle(zustand).length);
    const verdeckt = verborgen(zustand, { modus: this.h.modus, umbau, ueblich: this.h.ueblich(), teil: this.h.teil, raeume: this.h.raeume, vorrat: this.h.vorrat });
    const bild = JSON.stringify([this.h.modus, verdeckt, stuecke, stuecke.map((n) => { const { ort, ...rest } = moebel.alle(zustand)[n]; return rest; }), schmuck, titel, schmuck.map((n) => { const { mitte, eintrag, ...rest } = zustand.deko[n]; return rest; }), gewaehlt, nummer, lagen.map((l) => [l.ebenen, l.hoechstens, l.darunter]), koerper.map((h) => h.unten), this.h.textur, zustand.tausch,
      kreuzung && [kreuzung.nummer, kreuzung.luft, kreuzung.fehlt, this.h.absage()], koerper.map((h) => [h.breite, h.laenge, h.hoehe, h.drehung, h.stil, !h.form]), nummern, punkte.map((p) => [p.radius, p.ort[2], p.art, p.belag]), nummern.map((n) => ["boden", "wand", "form"].map((t) => belagBei(zustand, n, t))), zustand.einstellungen]);
    const aktiv = this.ort.contains(document.activeElement) ? document.activeElement : null;
    if (bild === this.bild && this.h.bilder === this.bilder && this.h.kulisse === this.kulisse || ((aktiv?.id === "menuname") && !erzwingen)) return;
    Object.assign(this, { bild, bilder: this.h.bilder, kulisse: this.h.kulisse });
    const id = aktiv?.id, tippt = aktiv?.dataset.neu ? aktiv.value : null;
    const oben = this.ort.scrollTop;
    this.ort.replaceChildren(schmuck.length ? this.#deko(schmuck, zustand, titel) : stuecke.length ? this.#moebel(stuecke, zustand) : gewaehlt.length ? this.#hindernis(gewaehlt, koerper, nummer, lagen)
      : umbau ? this.#textur(zustand) : kreuzung ? this.#kreuzung(kreuzung) : this.#punkt(zustand, nummern, punkte),
    ...(umbau ? [...(this.h.sieht("experte") ? [this.#linie(zustand)] : []), ...(this.h.sieht("normal") ? [this.#texturen(zustand)] : [])] : [this.#strecke(zustand)]),
    this.#auswahl(zustand), ...(verdeckt.length ? [this.#verborgen(verdeckt)] : []));
    this.ort.querySelector(".texturen")?.scrollTo(0, this.gescrollt ?? 0);
    this.zeigeMenue();
    this.ort.scrollTop = oben;
    const wieder = id && document.getElementById(id);
    if (wieder) {
      wieder.focus({ preventScroll: true });
      if (tippt !== null) Object.assign(wieder, { value: tippt }).dataset.neu = "1";
    }
  }

  /** Says again what stands here, in another language. */
  sprich() {
    Object.assign(this, { bild: "", kacheln: null });
    this.zeige(true);
  }

  /** What is not as usual and hidden, so that nobody wonders. */
  #verborgen(verdeckt) {
    return el("section", { id: "verborgen" }, ...verdeckt.map(([ab, namen]) => el("p", { textContent: tn(namen.length, "Eine weitere Einstellung ist in {modus} sichtbar: {liste}",
      "{n} weitere Einstellungen sind in {modus} sichtbar: {liste}", { modus: t(MODUSNAMEN[ab]), liste: namen.map((x) => t(x)).join(", ") }) })));
  }

  #zeile(text, feld, id = feld.id) {
    return el("div", { className: "zeile" }, el("label", { textContent: text, htmlFor: id }), feld);
  }

  /** nimm(number) is called when the user has typed one and goes on. */
  #zahl(id, text, wert, [min, max], nimm, schritt = 10) {
    const feld = el("input", { type: "number", id, step: "any", value: wert ?? "", placeholder: wert === null ? t("gemischt") : "" });
    const fertig = () => {
      if (!feld.dataset.neu) return;
      delete feld.dataset.neu;
      const v = feld.valueAsNumber;
      if (Number.isNaN(v)) { feld.value = wert ?? ""; return; }
      const gut = Math.max(min, Math.min(max, v));
      feld.value = gut;
      if (gut !== wert) nimm(gut);
    };
    feld.oninput = () => { feld.dataset.neu = "1"; };
    feld.onblur = fertig;
    feld.onkeydown = (e) => {
      if (e.key === "Enter") fertig();
      const um = { ArrowUp: schritt, ArrowDown: -schritt }[e.key];
      if (um) {
        e.preventDefault();
        feld.value = (feld.valueAsNumber || 0) + um;
        feld.dataset.neu = "1";
        fertig();
      }
    };
    return this.#zeile(text, feld);
  }

  #haken(id, text, an, nimm) {
    const feld = el("input", { type: "checkbox", id, checked: an });
    feld.onchange = () => nimm(feld.checked);
    return this.#zeile(text, feld);
  }

  #wahl(id, text, wert, moeglich, nimm) {
    const feld = el("select", { id }, ...moeglich.map(([v, text]) => el("option", { value: v, textContent: text, selected: v === wert })));
    feld.onchange = () => nimm(feld.value);
    return this.#zeile(text, feld);
  }

  /** A slider: the track follows while one pulls, and it is one step. */
  #regler(id, text, wert, [min, max], nimm) {
    const feld = el("input", { type: "range", id, min, max, step: 100, value: wert }), zahl = el("output", { htmlFor: id, textContent: wert });
    feld.oninput = () => { zahl.textContent = feld.value; nimm(feld.valueAsNumber, false); };
    feld.onchange = () => nimm(feld.valueAsNumber, true);
    return this.#zeile(text, el("div", { className: "farben" }, feld, zahl), feld.id);
  }

  /** What is round the track. */
  #umgebung(e) {
    const art = umgebung(e), { raum } = e;
    const wahl = this.#wahl("umgebung", t("Umgebung"), art, [["nichts", t("Keine")], ["vorlage", t("Wie die Vorlage")], ["raum", t("Eigener Raum")]], (v) => {
      if (raum) Object.assign(this.h, { letzterRaum: raum, letzteBilder: this.h.zustand.bilder });
      Object.assign(this.h, { moebelwahl: new Set(), setztMoebel: null });
      if (v === "raum" && !this.h.letzterRaum) return this.h.nimmRaum(null);
      const neu = setzeUmgebung(this.h.zustand, v, this.h.letzterRaum);
      this.h.setze(v === "raum" ? { ...neu, bilder: { ...this.h.letzteBilder, ...neu.bilder } } : neu, true);        // its pictures may be gone since, by undoing
      this.zeige(true);
    });
    if (!raum) return [wahl];
    if (typeof raum.boden !== "string" || !Array.isArray(raum.wand) || !raum.wand.length || !raum.wand.every(Array.isArray)) return [wahl];     // of a file made by hand; the message says what is wrong
    const { rand, tiefe } = this.grenzen.raum, { unten, oben } = waende(raum), fertig = this.h.raeume ?? [];
    const stelle = (key) => (v, ganz) => { this.h.setze(setzeRaum(this.h.zustand, { [key]: v }), ganz); };
    return [wahl,
      fertig.length ? this.#zeile(t("Fertige Räume"), el("div", { id: "raeume", className: "umbruch" }, ...fertig.map((r) => el("button", { id: "raum-" + r.id, textContent: r.name[sprache()] ?? r.name.de,
        onclick: () => this.h.nimmRaum(r.id) })))) : "",
      ...(!this.h.sieht("normal") ? [] : [
        this.#aussehen("raum-boden", t("Boden des Raums"), t("Boden des Raums"), raum.boden, (z, stil) => setzeRaum(z, { boden: stil }), false, true),
        this.#wandreihe("unten", t("Wände des Raums"), unten), this.#wandreihe("oben", t("Zweite Reihe darüber"), oben),
        this.#regler("raum-rand", t("Wandabstand"), raum.rand ?? rand[2], rand, stelle("rand")),
        this.#regler("raum-tiefe", t("Boden tiefer"), raum.tiefe ?? tiefe[2], tiefe, (v, ganz) => { this.h.setze(moebel.stelleTiefe(this.h.zustand, v), ganz); if (ganz) this.zeige(true); }),
        this.#haken("raum-licht", t("Licht und Schatten"), !!raum.licht, (an) => { this.h.setze(setzeRaum(this.h.zustand, { licht: an }), true); this.zeige(true); }),
      ])];
  }

  /** The pictures on the walls, one after the other round the room. */
  #wandreihe(reihe, text, stile) {
    const bild = (stil, i) => {
      const titel = t("{was}, Bild {n}", { was: text, n: i + 1 });
      const b = el("button", { id: `raum-${reihe}-${i}`, className: "aussehen", title: name(stil, this.h.muster), onclick: () => this.h.aussehen(titel, stil, (z, neu) => setzeWand(z, reihe, i, neu), false, true) }, probe(stil, this.h.bilder.get(stil), 40));
      b.setAttribute("aria-label", t("{was}: {name}. Ändern", { was: titel, name: name(stil, this.h.muster) }));
      const weg = el("button", { id: `raum-${reihe}-${i}-weg`, className: "weg", textContent: "×", title: t("Bild wegnehmen"), disabled: reihe === "unten" && stile.length === 1,
        onclick: () => { this.h.setze(setzeWand(this.h.zustand, reihe, i, null), true); this.zeige(true); } });
      weg.setAttribute("aria-label", t("{was} wegnehmen", { was: titel }));
      return el("span", { className: "wandbild" }, b, weg);
    };
    const mehr = el("button", { id: `raum-${reihe}-mehr`, textContent: "+", title: t("Bild dazunehmen"), hidden: stile.length >= MOST_BILDER,
      onclick: () => this.h.aussehen(t("Bild dazunehmen"), null, (z, neu) => setzeWand(z, reihe, stile.length, neu), false, true) });
    mehr.setAttribute("aria-label", t("{was}: Bild dazunehmen", { was: text }));
    return el("div", { className: "wandreihe" }, el("p", { textContent: text }), el("div", { className: "umbruch" }, ...stile.map(bild), mehr));
  }

  #punkt(zustand, nummern, punkte) {
    const kasten = el("section");
    if (!nummern.length) {
      kasten.append(el("h2", { textContent: t("Kein Punkt gewählt") }),
        el("p", { textContent: t("Klicke einen Punkt an und ziehe ihn. Ein Doppelklick auf die Straße setzt einen neuen. Mit „Hindernis setzen“ oder Taste H stellst du etwas darauf.") }));
      return kasten;
    }
    const breite = zustand.einstellungen.breite, eins = nummern.length === 1;
    const setze = (neu) => this.h.setze(neu, true);
    kasten.append(el("h2", { textContent: eins ? t("Punkt {n}", { n: nummern[0] + 1 }) : t("{n} Punkte", { n: nummern.length }) }),
      this.#zahl("breite", t("Breite"), gleich(punkte.map((p) => Math.round(p.radius * breite))), this.grenzen.breite,
        (v) => setze(setzeBreite(this.h.zustand, nummern, v))),
      this.#zahl("punkt-hoehe", t("Höhe"), gleich(punkte.map((p) => Math.round(p.ort[2] * 1000))), this.grenzen.z.map((z) => -z).reverse(),
        (v) => setze(setzeHoehe(this.h.zustand, nummern, v / 1000)), 50));
    const art = gleich(punkte.map(artVon)), mehr = this.h.sieht("normal");
    if (mehr) kasten.append(this.#wahl("art", t("Kurve"), art ?? "", [
      ...(art === null ? [["", t("gemischt")]] : art === "frei" ? [["frei", t("frei")]] : []),
      ["automatisch", t("automatisch")], ["rund", t("rund")], ["ecke", t("Ecke")]],
    (v) => { if (v && v !== "frei") setze(nummern.reduce((z, n) => setzeArt(z, n, v), this.h.zustand)); }));
    const weg = el("button", { textContent: eins ? t("Punkt löschen") : t("Punkte löschen"), title: t("Entf"),
      disabled: zustand.stuetzen.length - nummern.length < 3, onclick: () => this.loesche() });
    kasten.append(weg, ...(mehr ? this.#belag(zustand, nummern) : []));
    return kasten;
  }

  /** What the road looks like from the chosen points on. */
  #belag(zustand, nummern) {
    const teile = Object.entries(BELAG).map(([teil, texte]) => {
      const [text, titel, davor, ganz] = texte.map((x) => t(x));
      const hier = nummern.map((n) => belagBei(zustand, n, teil)), stil = gleich(hier), eigen = nummern.some((n) => zustand.stuetzen[n].belag?.[teil]);
      const nimm = (neu) => { this.h.setze(setzeBelag(this.h.zustand, nummern, teil, neu), true); this.zeige(true); };
      const gezeigt = stil === GANZ ? zustand.einstellungen[teil][0] : stil;
      return [this.#aussehen("belag-" + teil, text, titel, gezeigt, (z, neu) => setzeBelag(z, nummern, teil, neu)),
        el("div", { className: "farben belag" },
          el("button", { id: `belag-${teil}-davor`, textContent: t("Wie davor"), title: davor, disabled: !eigen, onclick: () => nimm(null) }),
          el("button", { id: `belag-${teil}-ganz`, textContent: t("Wie ganze Strecke"), title: ganz, disabled: stil === GANZ, onclick: () => nimm(GANZ) }))];
    });
    return [el("h3", { textContent: t("Ab hier") }), el("p", { textContent: t("Gilt in Fahrtrichtung bis zum nächsten Wechsel.") }),
      ...(this.h.form?.halfpipe === false ? [] : this.#form(zustand, nummern)), ...teile.flat()];
  }

  /** Level or a half pipe from the chosen points on. */
  #form(zustand, nummern) {
    const hier = nummern.map((n) => belagBei(zustand, n, "form")), pipes = hier.map(halfpipeAus), alle = pipes.every(Boolean);
    const nimm = (neu) => { this.h.setze(setzeBelag(this.h.zustand, nummern, "form", neu), true); this.zeige(true); };
    const stelle = (mass) => (v) => {               // each point keeps its other number
      const neu = pipes.map((p) => ({ ...p, [mass]: Math.round(v) }));
      this.h.setze(nummern.reduce((z, n, i) => setzeBelag(z, [n], "form", halfpipe(neu[i].winkel, neu[i].hoehe)), this.h.zustand), true); this.zeige(true);
    };
    const { winkel, hoehe } = this.grenzen.halfpipe, art = alle ? "halfpipe" : pipes.some(Boolean) ? "" : "flach";
    const wahl = this.#wahl("belag-form", t("Form"), art, [...(art ? [] : [["", t("gemischt")]]), ["flach", t("flach")], ["halfpipe", t("Halfpipe")]],
      (v) => { if (v) nimm(v === "flach" ? GANZ : halfpipe(...NEUE_PIPE)); });
    if (!alle) return [wahl];
    return [wahl, this.#zahl("belag-winkel", t("Steilheit (°)"), gleich(pipes.map((p) => p.winkel)), winkel, stelle("winkel"), 5),
      this.#zahl("belag-hoehe", t("Höhe der Seiten"), gleich(pipes.map((p) => p.hoehe)), hoehe, stelle("hoehe"), 50),
      el("p", { textContent: t("Am Start und an Kreuzungen bleibt die Straße flach.") })];
  }

  /** Where the road crosses itself: how much room there is, and the button for it. */
  #kreuzung({ nummer, luft, fehlt }) {
    const kasten = el("section", { id: "kreuzung" }), text = this.h.absage();
    kasten.append(el("h2", { textContent: t("Kreuzung {n}", { n: nummer }) }),
      el("div", { className: "zeile" }, el("span", { textContent: t("Höhe dazwischen") }), el("output", { id: "kreuzung-luft", textContent: luft })));
    if (fehlt) kasten.append(el("p", { textContent: t("Damit eine Straße über die andere führt, fehlen {n}.", { n: fehlt }) }));
    if (text) kasten.append(el("p", { id: "kreuzung-absage", className: "schlecht", textContent: text }));
    kasten.append(fehlt ? el("button", { id: "kreuzung-bruecke", textContent: t("Brücke bauen"), onclick: () => this.h.baueBruecke(false) })
      : el("button", { id: "kreuzung-tauschen", textContent: t("Oben und unten tauschen"), onclick: () => this.h.baueBruecke(true) }));
    return kasten;
  }

  /** The chosen texture of a circuit of the game, or what one can do there. */
  #textur(zustand) {
    const { textur, kulisse } = this.h, was = kulisse?.texturen.get(textur), neu = zustand.tausch[textur];
    if (!was) {
      return el("section", {}, el("h2", { textContent: t("Nichts gewählt") }),
        el("p", { textContent: this.h.sieht("normal") ? t("Mit „Hindernis setzen“ (Taste H) und „Deko setzen“ (Taste D) stellst du etwas auf die Strecke. Klicke in 3D auf eine Fläche, um ihre Textur zu ersetzen.")
          : t("Mit „Hindernis setzen“ (Taste H) und „Deko setzen“ (Taste D) stellst du etwas auf die Strecke.") }));
    }
    const kasten = el("section", { id: "textur" }, el("h2", { textContent: t("Textur") }),
      el("div", { className: "zeile" }, el("span", { textContent: tn(was.flaechen, "{b} × {h}, auf {n} Fläche", "{b} × {h}, auf {n} Flächen", { b: was.b, h: was.h }) }), probe(textur, this.h.bildVon(textur), 72)));
    if (!was.tauschbar && !neu) kasten.append(el("p", { id: "textur-fest", textContent: raum(was) ? t("Boden und Wände des Raums lassen sich nicht ersetzen.") : t("Diese Textur lässt sich nicht ersetzen, sie scheint durch.") }));
    else {
      kasten.append(el("p", { textContent: t("Sie ändert sich überall, wo sie vorkommt; diese Flächen sind hervorgehoben.") }),
        el("button", { id: "textur-ersetzen", textContent: t("Ersetzen"), disabled: !was.tauschbar, onclick: () => this.h.ersetze(textur) }),
        el("button", { id: "textur-original", textContent: t("Original"), disabled: !neu, onclick: () => this.h.original(textur) }));
    }
    return kasten;
  }

  /** Whether the others go round what stands on a circuit of the game. */
  #linie(zustand) {
    const { linie } = zustand.einstellungen, fest = linie === "eigen";
    const zeile = this.#haken("linie-weicht", t("Computerfahrer weichen Hindernissen aus"), linie === "auto", (v) => this.#stelle({ linie: v ? "auto" : "aus" }));
    zeile.lastChild.disabled = fest;
    return el("section", {}, el("h2", { textContent: t("Fahrlinie") }), zeile,
      fest ? el("p", { textContent: t("Die Fahrlinie wurde von Hand gesetzt und bleibt so.") }) : null);
  }

  /** All textures of the circuit, those that can be exchanged and cover most first. Made anew only when one looks different. */
  #texturen(zustand) {
    const { kulisse, textur, bilder } = this.h, aus = [kulisse, zustand.tausch, bilder];
    if (!this.kacheln || aus.some((v, i) => v !== this.kacheln.aus[i])) {
      const alle = [...(kulisse?.texturen.values() ?? [])].filter((was) => !raum(was)).map((was, i) => {
        const neu = !!zustand.tausch[was.stil], text = t(neu ? satz("Textur {n}, {b} × {h}, ersetzt")
          : was.tauschbar ? satz("Textur {n}, {b} × {h}") : satz("Textur {n}, {b} × {h}, scheint durch"), { n: i + 1, b: was.b, h: was.h });
        const k = el("button", { type: "button", className: "kachel" + (was.tauschbar ? "" : " fest"), title: text, onclick: () => this.h.waehleTextur(was.stil) }, probe(was.stil, this.h.bildVon(was.stil), 48));
        k.dataset.stil = was.stil;
        k.setAttribute("aria-label", text);
        if (neu) k.append(el("span", { className: "ersetzt", textContent: "✓" }));
        return k;
      });
      const kacheln = el("div", { className: "kacheln texturen" }, ...alle);
      kacheln.addEventListener("scroll", () => { if (kacheln.isConnected) this.gescrollt = kacheln.scrollTop; });
      this.kacheln = { aus, ort: el("section", { id: "texturen" }, el("h2", { textContent: t("Texturen der Strecke") }), kulisse ? kacheln : el("p", { textContent: t("Wird geladen") })) };
    }
    for (const k of this.kacheln.ort.querySelectorAll(".kachel")) k.setAttribute("aria-pressed", k.dataset.stil === textur);
    return this.kacheln.ort;
  }

  #hindernis(nummern, koerper, nummer, lagen) {
    const kasten = el("section", { id: "hindernis" }), eins = nummern.length === 1;
    const stelle = (felder, fertig = true) => this.h.setze(hindernisse.stelle(this.h.zustand, nummern, felder), fertig);
    kasten.append(el("h2", { textContent: eins ? t("Hindernis {n}", { n: nummer }) : t("{n} Hindernisse", { n: nummern.length }) }));
    const mehr = this.h.sieht("normal");
    if (mehr && koerper.every((h) => !h.form)) {
      for (const [mass, text] of [["breite", t("Breite")], ["laenge", t("Länge")]]) {
        kasten.append(this.#zahl("hindernis-" + mass, text, gleich(koerper.map((h) => h[mass])), [20, 10000], (v) => stelle({ [mass]: Math.round(v) })));
      }
    } else if (mehr) kasten.append(el("p", { textContent: t("Die Form kommt aus der Datei. Drehen und schieben geht, die Größe bleibt.") }));
    if (mehr) kasten.append(this.#zahl("hindernis-hoehe", t("Höhe"), gleich(koerper.map((h) => h.hoehe)), this.#hoechstens(lagen), (v) => stelle({ hoehe: Math.round(v) })),
      this.#zahl("hindernis-drehung", t("Drehung (°)"), gleich(koerper.map((h) => Math.round(h.drehung * 10) / 10)), [-360, 360],
        (v) => this.h.setze(nummern.reduce((z, n) => hindernisse.drehe(z, n, v, false), this.h.zustand), true), 1));
    if (mehr && lagen.every((l) => l.ebenen > 1)) {
      const steht = gleich(koerper.map((h, i) => (h.unten ?? lagen[i].darunter ? "unten" : "oben")));
      kasten.append(this.#wahl("hindernis-ebene", t("Steht"), steht ?? "", [...(steht === null ? [["", t("gemischt")]] : []),
        ["oben", t("oben")], ["unten", t("unten")]], (v) => { if (v) stelle({ unten: v === "unten" }); }));
    }
    kasten.append(this.#aussehen("hindernis-stil", t("Aussehen"), eins ? t("Aussehen des Hindernisses") : t("Aussehen der Hindernisse"), gleich(koerper.map((h) => h.stil ?? "")),
      (z, stil) => hindernisse.stelle(z, nummern, { stil }), true), el("button", { id: "hindernis-doppelt", textContent: t("Verdoppeln"), title: t("Strg+D"), onclick: () => this.h.verdopple() }),
      el("button", { id: "hindernis-weg", textContent: t("Löschen"), title: t("Entf"), onclick: () => this.loesche() }));
    return kasten;
  }

  /** A row with the button that opens the choice. wende(state, style) -> state */
  #aussehen(id, text, titel, stil, wende, block, nurBilder) {
    return this.#zeile(text, knopf(id, text, stil, this.h, () => this.h.aussehen(titel, stil, wende, block, nurBilder)));
  }

  /** Ready-made decor: all of one kind has all its fields, else only what every part has. */
  #deko(nummern, zustand, titel) {
    const kasten = el("section", { id: "deko" }), teile = nummern.map((n) => zustand.deko[n]), eins = nummern.length === 1;
    const art = gleich(teile.map((e) => e.art)), teil = art && this.h.teil(art), aller = (was, k) => gleich(teile.map((e) => e[was][k]));
    const stelle = (felder) => this.h.setze(deko.stelle(this.h.zustand, nummern, felder), true);
    kasten.append(el("h2", { textContent: eins ? titel ?? teil.name : `${nummern.length} × ${teil?.name ?? t("Deko")}` }));
    const mehr = this.h.sieht("normal");
    for (const [mass, [von, bis]] of Object.entries(mehr && teil?.masse || {})) {
      kasten.append(this.#zahl("deko-" + mass, t(MASSE[mass]), aller("masse", mass), [von, bis], (v) => stelle({ masse: { [mass]: Math.round(v) } })));
    }
    if (mehr && teile.every((e) => e.art !== "bogen")) {
      kasten.append(this.#zahl("deko-drehung", t("Drehung (°)"), gleich(teile.map((e) => Math.round(e.drehung * 10) / 10)), [-360, 360],
        (v) => this.h.setze(nummern.reduce((z, n) => deko.drehe(z, n, v, false), this.h.zustand), true), 1));
    }
    if (mehr) kasten.append(this.#zahl("deko-ueber", art === "boden" ? t("Höher um") : t("Über der Straße"), gleich(teile.map((e) => e.ueber)), this.grenzen.ueber, (v) => stelle({ ueber: Math.round(v) })));
    for (const wahl of Object.keys(teil?.wahl ?? {})) {
      const wert = aller("wahl", wahl), [text, namen] = WAHL[wahl];
      kasten.append(this.#wahl("deko-wahl-" + wahl, t(text), wert ?? "", [...(wert === null ? [["", t("gemischt")]] : []), ...Object.entries(namen).map(([k, name]) => [k, t(name)])],
        (v) => { if (v) stelle({ wahl: { [wahl]: v } }); }));
    }
    for (const stil of Object.keys(teil?.stile ?? {})) {
      kasten.append(this.#aussehen("deko-stil-" + stil, t(STILE[stil]), `${teil.name}: ${t(STILE[stil])}`, aller("stile", stil),
        (z, s) => deko.stelle(z, nummern, { stile: { [stil]: s } })));
    }
    kasten.append(el("button", { id: "deko-doppelt", textContent: t("Verdoppeln"), title: t("Strg+D"), onclick: () => this.h.verdopple() }),
      el("button", { id: "deko-weg", textContent: t("Löschen"), title: t("Entf"), onclick: () => this.loesche() }));
    return kasten;
  }

  /** Furniture. A table under the whole track has neither sizes nor a turn. */
  #moebel(nummern, zustand) {
    const kasten = el("section", { id: "moebel" }), teile = nummern.map((n) => moebel.alle(zustand)[n]), eins = nummern.length === 1, { masse, hoehe } = this.grenzen.raum;
    const name = (this.h.vorrat ?? []).find((x) => x.id === gleich(teile.map((p) => p.art)))?.name, titel = name ? name[sprache()] ?? name.de : t("Möbel");
    const setze = (neu) => { this.h.setze(neu, true); this.zeige(true); }, stelle = (felder) => setze(moebel.stelle(this.h.zustand, nummern, felder)), f = () => moebel.rahmen(this.h.zustand, this.h.form);
    kasten.append(el("h2", { textContent: eins ? titel : `${nummern.length} × ${titel}` }));
    if (teile.some((p) => p.unter)) {
      kasten.append(el("p", { textContent: this.h.mitModus(t("Der Tisch steht unter der ganzen Strecke und wächst mit ihr. Wie hoch er ist, bestimmt „Boden tiefer“.")) }));
    } else if (this.h.sieht("normal")) {
      [["breite", t("Breite")], ["tiefe", t("Tiefe")], ["hoch", t("Höhe")]].forEach(([id, text], i) => kasten.append(
        this.#zahl("moebel-" + id, text, gleich(teile.map((p) => p.masse[i])), masse, (v) => stelle({ masse: { [i]: Math.round(v) } }))));
      kasten.append(this.#zahl("moebel-ueber", t("Über dem Boden"), gleich(teile.map((p) => p.hoehe)), hoehe, (v) => stelle({ hoehe: Math.round(v) })),
        this.#haken("moebel-wand", t("An der Wand"), teile.every((p) => p.wand), (an) => setze(moebel.anWand(this.h.zustand, nummern, an, f()))),
        el("button", { id: "moebel-drehen", textContent: t("Drehen"), title: t("Eine Vierteldrehung"), onclick: () => setze(moebel.drehe(this.h.zustand, nummern)) }));
    }
    if (gleich(teile.map((p) => p.form))) {
      for (const stil of Object.keys(teile[0].stile)) {
        const text = { vorn: t("Vorne"), seite: t("Seiten"), oben: t("Oben") }[stil];
        kasten.append(this.#aussehen("moebel-stil-" + stil, text, `${titel}: ${text}`, gleich(teile.map((p) => p.stile[stil])), (z, s) => moebel.stelle(z, nummern, { stile: { [stil]: s } }), false, true));
      }
    }
    kasten.append(el("button", { id: "moebel-doppelt", textContent: t("Verdoppeln"), title: t("Strg+D"), disabled: teile.some((p) => p.unter), onclick: () => this.h.verdopple() }),
      el("button", { id: "moebel-weg", textContent: t("Löschen"), title: t("Entf"), onclick: () => this.loesche() }));
    return kasten;
  }

  /** Under a bridge an obstacle may be less high. */
  #hoechstens(lagen) {
    const [von, bis] = this.grenzen.hindernis;
    return [von, Math.max(von, Math.min(bis, ...lagen.map((l) => l.hoechstens ?? bis)))];
  }

  /** What is chosen, points, obstacles or decor. */
  loesche() {
    if (this.h.moebelwahl.size) {
      const ohne = moebel.loesche(this.h.zustand, [...this.h.moebelwahl]);
      this.h.waehle([]);
      return this.h.setze(ohne, true);
    }
    if (this.h.dekowahl.size) {
      const ohne = deko.loesche(this.h.zustand, [...this.h.dekowahl]);
      this.h.waehle([]);
      return this.h.setze(ohne, true);
    }
    if (this.h.auswahl.size) {
      const ohne = hindernisse.loesche(this.h.zustand, [...this.h.auswahl]);
      this.h.waehle([]);
      return this.h.setze(ohne, true);
    }
    const neu = loesche(this.h.zustand, [...this.h.wahl]);
    if (neu === this.h.zustand) return;
    this.h.waehle([]);
    this.h.setze(neu, true);
  }

  /** Road or walls: the pieces take turns between the two. The simple mode has one choice, for both. */
  #abwechselnd(name, text, stile) {
    const beide = [stile[0], stile[1] ?? stile[0]], mit = (z, neu) => ({ ...z, einstellungen: { ...z.einstellungen, [name]: neu } });
    if (!this.h.sieht("normal")) {
      const zwei = beide[0] !== beide[1];
      return [this.#aussehen(`${name}-0`, text, zwei ? t(EINER[name]) : text, beide[0], (z, neu) => mit(z, [neu, neu])),
        ...(zwei ? [el("div", { id: name + "-wechsel", className: "wechsel" }, probe(beide[1], this.h.bilder.get(beide[1]), 28),
          el("p", { textContent: t("Wechselt sich mit diesem zweiten ab. Was du hier wählst, ersetzt beide.") }))] : [])];
    }
    return beide.map((stil, i) => {
      const zeile = this.#aussehen(`${name}-${i}`, `${text} ${i + 1}`, `${text} ${i + 1}`, stil, (z, neu) => mit(z, beide.with(i, neu)));
      if (i) {
        const paar = el("div", { className: "farben" }, el("button", { id: name + "-gleich", textContent: t("Wie 1"), title: t("Genauso wie das erste"),
          disabled: beide[0] === beide[1], onclick: () => { this.h.setze(mit(this.h.zustand, [beide[0], beide[0]]), true); this.zeige(true); } }), zeile.lastChild);
        zeile.append(paar);
      }
      return zeile;
    });
  }

  #stelle(neu, fertig = true) {
    const z = this.h.zustand;
    this.h.setze({ ...z, einstellungen: { ...z.einstellungen, ...neu } }, fertig);
    if (fertig) this.zeige(true);
  }

  /** Name and picture in the track selection of the game. */
  #auswahl(zustand) {
    const e = zustand.einstellungen, kasten = el("section", { id: "auswahl" });
    const feld = el("input", { type: "text", id: "menuname", value: e.menuname ?? "", maxLength: 60, spellcheck: false, autocomplete: "off" });
    const nimm = (fertig) => this.#stelle({ menuname: feld.value.trim() ? feld.value : null }, fertig);
    feld.oninput = () => nimm(false);
    feld.onchange = () => nimm(true);
    feld.onkeydown = (ev) => { if (ev.key === "Enter") feld.blur(); };
    const bild = el("canvas", { id: "menuebild", width: 128, height: 64 });
    bild.setAttribute("role", "img");
    bild.setAttribute("aria-label", t("Bild der Strecke, wie das Spiel es zeigt"));
    kasten.append(el("h2", { textContent: t("Streckenauswahl im Spiel") }), bild, el("p", { id: "menue-name" }),
      this.#zeile(t("Name"), feld), el("p", { id: "menue-meldung", role: "status" }),
      el("button", { id: "eigenes-bild", textContent: t("Eigenes Bild wählen"), onclick: () => this.h.eigenesBild() }));
    if (e.menubild !== null) {
      kasten.append(el("button", { id: "gezeichnet", textContent: this.h.umbau() ? t("Bild des Originals nehmen") : t("Gezeichnetes Bild nehmen"), onclick: () => this.#stelle({ menubild: null }) }));
    }
    if (this.h.nurErsatz()) {
      kasten.append(el("p", { textContent: t("Eine Bonusstrecke kann nur das Original ersetzen.") }));
      return kasten;
    }
    const platz = this.#haken("zusaetzlich", t("Zusätzlich zu den Originalen"), !!e.zusaetzlich, (v) => this.#stelle({ zusaetzlich: v }));
    kasten.append(platz, el("p", { textContent: e.zusaetzlich
      ? t("Im Spiel auf der zweiten Seite der Streckenwahl (L1 oder R1), in Zeitfahren und Zweikampf.")
      : t("Die Strecke tritt im Spiel an die Stelle des Originals.") }));
    return kasten;
  }

  /** menue: what the server says about the track selection; without it the last one again. */
  zeigeMenue(menue = this.menue) {
    this.menue = menue;
    const bild = document.getElementById("menuebild");
    if (!bild || !menue) return;
    const stift = bild.getContext("2d");
    bild.hidden = this.h.umbau() && !menue.bild;            // the game goes on showing its own
    if (menue.bild) {
      const roh = atob(menue.bild), punkte = stift.createImageData(128, 64);
      for (let i = 0; i < 128 * 64; i++) {
        for (let k = 0; k < 3; k++) punkte.data[4 * i + k] = roh.charCodeAt(3 * i + k);
        punkte.data[4 * i + 3] = 255;
      }
      stift.putImageData(punkte, 0, 0);
    }
    document.getElementById("menue-name").textContent = menue.name;
    const zahl = menue.hoechstens ? t("{n} von {alle} Zeichen", { n: menue.laenge, alle: menue.hoechstens }) : "", meldung = document.getElementById("menue-meldung");
    meldung.textContent = [...menue.meldungen, zahl].filter(Boolean).join("\n");
    meldung.className = menue.meldungen.length ? "schlecht" : "";
  }

  #strecke(zustand) {
    const e = zustand.einstellungen, kasten = el("section"), ab = (modus, feld) => (this.h.sieht(modus) ? [feld()] : []);
    kasten.append(el("h2", { textContent: t("Ganze Strecke") }),
      ...ab("normal", () => this.#zahl("grundbreite", t("Übliche Breite"), e.breite, this.grenzen.breite, (v) => this.#stelle({ breite: Math.round(v) }))),
      ...this.#abwechselnd("boden", t("Boden"), e.boden),
      this.#haken("wand-links", t("Wand links"), e.links, (v) => this.#stelle({ links: v })),
      this.#haken("wand-rechts", t("Wand rechts"), e.rechts, (v) => this.#stelle({ rechts: v })),
      ...ab("experte", () => this.#zahl("wandhoehe", t("Wandhöhe"), e.hoehe, [1, 5000], (v) => this.#stelle({ hoehe: Math.round(v) }))),
      ...this.#abwechselnd("wand", t("Wände"), e.wand),
      ...ab("experte", () => this.#wahl("teile", t("Sammelteile"), e.teile, [["auto", t("automatisch")], ["aus", t("keine")],
        ...(this.h.eigeneTeile ? [["eigen", t("von Hand")]] : [])], (v) => this.#stelle({ teile: v }))),
      ...this.#umgebung(e),
      ...ab("experte", () => this.#haken("zielzeit-auto", t("Zielzeit automatisch"), e.zielzeit === null, (v) => this.#stelle({ zielzeit: v ? null : 6000 }))));
    if (this.h.sieht("experte") && e.zielzeit !== null) {
      kasten.append(this.#zahl("zielzeit", t("Zielzeit in Sekunden"), e.zielzeit / 100, this.grenzen.zielzeit.map((v) => v / 100), (v) => this.#stelle({ zielzeit: Math.max(1, Math.round(v * 100)) }), 1));
    }
    if (this.h.sieht("normal")) kasten.append(el("button", { id: "umdrehen", textContent: t("Richtung umkehren"), onclick: () => {
      this.h.waehle([]);
      this.h.setze(umdrehen(this.h.zustand), true);
    } }));
    if (this.h.sieht("experte") && e.linie === "eigen") {
      kasten.append(el("button", { id: "linie-auto", textContent: t("Fahrlinie und Start automatisch"), onclick: async () => {
        if (await frage(t("Fahrlinie und Start neu berechnen?"), t("Die von Hand gesetzte Fahrlinie und der Startplatz fallen weg. Rückgängig geht mit Strg+Z."),
          [[t("Abbrechen"), false], [t("Neu berechnen"), true]])) this.#stelle({ linie: "auto" });
      } }));
    }
    return kasten;
  }
}
