// The fields beside the track: of the chosen points, and of the whole road.
import { setzeBreite, setzeHoehe, setzeArt, artVon, loesche, umdrehen, belagBei, setzeBelag, GANZ } from "./modell.js";
import * as hindernisse from "./hindernisse.js";
import * as deko from "./deko.js";
import { knopf, probe } from "./auswahl.js";
import { kreuzungBei } from "./kreuzungen.js";
import { el, frage } from "./dialoge.js";

const MASSE = { breite: "Breite", laenge: "Länge", hoehe: "Höhe", groesse: "Größe", balken: "Balken" };
const STILE = { bild: "Aussehen", nadeln: "Nadeln", stamm: "Stamm", wand: "Wände", dach: "Dach", seiten: "Seiten", oben: "Oben", pfosten: "Pfosten", balken: "Balken" };
const WAHL = { dach: ["Dachform", { spitz: "spitz", flach: "flach" }], pfosten: ["Pfosten", { mit: "mit", ohne: "ohne" }] };
const raum = (t) => t.stil.startsWith("raum:");
const gleich = (werte) => (werte.every((w) => w === werte[0]) ? werte[0] : null);

export class Panel {
  /** halter as for Ansicht, with eigenesBild() that lets the user choose a picture, and aussehen(title, style, apply) */
  constructor(ort, halter, grenzen) {
    Object.assign(this, { ort, h: halter, grenzen, bild: "", menue: null, gedrueckt: false, spaeter: false });
    // A button must not be replaced between press and release, or its click never comes.
    ort.addEventListener("pointerdown", (e) => { this.gedrueckt = !!e.target.closest("button, input[type=checkbox]"); });
    const los = () => setTimeout(() => {
      this.gedrueckt = false;
      if (this.spaeter) this.zeige(true);
    });
    for (const art of ["pointerup", "pointercancel", "blur"]) addEventListener(art, los);
  }

  /** Makes the fields anew where something they show has changed. While one types nothing is taken away. */
  zeige(erzwingen = false) {
    const { zustand, wahl, auswahl, dekowahl } = this.h, umbau = this.h.umbau();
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
    const bild = JSON.stringify([schmuck, titel, schmuck.map((n) => { const { mitte, eintrag, ...rest } = zustand.deko[n]; return rest; }), gewaehlt, nummer, lagen.map((l) => [l.ebenen, l.hoechstens, l.darunter]), koerper.map((h) => h.unten), this.h.textur, zustand.tausch,
      kreuzung && [kreuzung.nummer, kreuzung.luft, kreuzung.fehlt, this.h.absage()], koerper.map((h) => [h.breite, h.laenge, h.hoehe, h.drehung, h.stil, !h.form]), nummern, punkte.map((p) => [p.radius, p.ort[2], p.art, p.belag]), nummern.map((n) => ["boden", "wand"].map((t) => belagBei(zustand, n, t))), zustand.einstellungen]);
    const aktiv = this.ort.contains(document.activeElement) ? document.activeElement : null;
    if (bild === this.bild && this.h.bilder === this.bilder && this.h.kulisse === this.kulisse || ((aktiv?.id === "menuname") && !erzwingen)) return;
    Object.assign(this, { bild, bilder: this.h.bilder, kulisse: this.h.kulisse });
    const id = aktiv?.id, tippt = aktiv?.dataset.neu ? aktiv.value : null;
    const oben = this.ort.scrollTop;
    this.ort.replaceChildren(schmuck.length ? this.#deko(schmuck, zustand, titel) : gewaehlt.length ? this.#hindernis(gewaehlt, koerper, nummer, lagen)
      : umbau ? this.#textur(zustand) : kreuzung ? this.#kreuzung(kreuzung) : this.#punkt(zustand, nummern, punkte),
    ...(umbau ? [this.#linie(zustand), this.#texturen(zustand)] : [this.#strecke(zustand)]), this.#auswahl(zustand));
    this.ort.querySelector(".texturen")?.scrollTo(0, this.gescrollt ?? 0);
    this.zeigeMenue();
    this.ort.scrollTop = oben;
    const wieder = id && document.getElementById(id);
    if (wieder) {
      wieder.focus({ preventScroll: true });
      if (tippt !== null) Object.assign(wieder, { value: tippt }).dataset.neu = "1";
    }
  }

  #zeile(text, feld) {
    return el("div", { className: "zeile" }, el("label", { textContent: text, htmlFor: feld.id }), feld);
  }

  /** nimm(number) is called when the user has typed one and goes on. */
  #zahl(id, text, wert, [min, max], nimm, schritt = 10) {
    const feld = el("input", { type: "number", id, step: "any", value: wert ?? "", placeholder: wert === null ? "gemischt" : "" });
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
    const feld = el("select", { id }, ...moeglich.map(([v, t]) => el("option", { value: v, textContent: t, selected: v === wert })));
    feld.onchange = () => nimm(feld.value);
    return this.#zeile(text, feld);
  }

  #punkt(zustand, nummern, punkte) {
    const kasten = el("section");
    if (!nummern.length) {
      kasten.append(el("h2", { textContent: "Kein Punkt gewählt" }),
        el("p", { textContent: "Klicke einen Punkt an und ziehe ihn. Ein Doppelklick auf die Straße setzt einen neuen. Mit „Hindernis setzen“ oder Taste H stellst du etwas darauf." }));
      return kasten;
    }
    const breite = zustand.einstellungen.breite, eins = nummern.length === 1;
    const setze = (neu) => this.h.setze(neu, true);
    kasten.append(el("h2", { textContent: eins ? `Punkt ${nummern[0] + 1}` : `${nummern.length} Punkte` }),
      this.#zahl("breite", "Breite", gleich(punkte.map((p) => Math.round(p.radius * breite))), this.grenzen.breite,
        (v) => setze(setzeBreite(this.h.zustand, nummern, v))),
      this.#zahl("punkt-hoehe", "Höhe", gleich(punkte.map((p) => Math.round(p.ort[2] * 1000))), this.grenzen.z.map((z) => -z).reverse(),
        (v) => setze(setzeHoehe(this.h.zustand, nummern, v / 1000)), 50));
    const art = gleich(punkte.map(artVon));
    kasten.append(this.#wahl("art", "Kurve", art ?? "", [
      ...(art === null ? [["", "gemischt"]] : art === "frei" ? [["frei", "frei"]] : []),
      ["automatisch", "automatisch"], ["rund", "rund"], ["ecke", "Ecke"]],
    (v) => { if (v && v !== "frei") setze(nummern.reduce((z, n) => setzeArt(z, n, v), this.h.zustand)); }));
    const weg = el("button", { textContent: eins ? "Punkt löschen" : "Punkte löschen", title: "Entf",
      disabled: zustand.stuetzen.length - nummern.length < 3, onclick: () => this.loesche() });
    kasten.append(weg, ...this.#belag(zustand, nummern));
    return kasten;
  }

  /** What the road looks like from the chosen points on. */
  #belag(zustand, nummern) {
    const teile = Object.entries({ boden: "Boden", wand: "Wände" }).map(([teil, text]) => {
      const hier = nummern.map((n) => belagBei(zustand, n, teil)), stil = gleich(hier), eigen = nummern.some((n) => zustand.stuetzen[n].belag?.[teil]);
      const nimm = (neu) => { this.h.setze(setzeBelag(this.h.zustand, nummern, teil, neu), true); this.zeige(true); };
      const gezeigt = stil === GANZ ? zustand.einstellungen[teil][0] : stil;
      return [this.#aussehen("belag-" + teil, text, `${text} ab hier`, gezeigt, (z, neu) => setzeBelag(z, nummern, teil, neu)),
        el("div", { className: "farben belag" },
          el("button", { id: `belag-${teil}-davor`, textContent: "Wie davor", title: `${text}: kein Wechsel an dieser Stelle`, disabled: !eigen, onclick: () => nimm(null) }),
          el("button", { id: `belag-${teil}-ganz`, textContent: "Wie ganze Strecke", title: `${text}: ab hier wieder wie die ganze Strecke`, disabled: stil === GANZ, onclick: () => nimm(GANZ) }))];
    });
    return [el("h3", { textContent: "Ab hier" }), el("p", { textContent: "Gilt in Fahrtrichtung bis zum nächsten Wechsel." }), ...teile.flat()];
  }

  /** Where the road crosses itself: how much room there is, and the button for it. */
  #kreuzung({ nummer, luft, fehlt }) {
    const kasten = el("section", { id: "kreuzung" }), text = this.h.absage();
    kasten.append(el("h2", { textContent: `Kreuzung ${nummer}` }),
      el("div", { className: "zeile" }, el("span", { textContent: "Höhe dazwischen" }), el("output", { id: "kreuzung-luft", textContent: luft })));
    if (fehlt) kasten.append(el("p", { textContent: `Damit eine Straße über die andere führt, fehlen ${fehlt}.` }));
    if (text) kasten.append(el("p", { id: "kreuzung-absage", className: "schlecht", textContent: text }));
    kasten.append(fehlt ? el("button", { id: "kreuzung-bruecke", textContent: "Brücke bauen", onclick: () => this.h.baueBruecke(false) })
      : el("button", { id: "kreuzung-tauschen", textContent: "Oben und unten tauschen", onclick: () => this.h.baueBruecke(true) }));
    return kasten;
  }

  /** The chosen texture of a circuit of the game, or what one can do there. */
  #textur(zustand) {
    const { textur, kulisse } = this.h, t = kulisse?.texturen.get(textur), neu = zustand.tausch[textur];
    if (!t) {
      return el("section", {}, el("h2", { textContent: "Nichts gewählt" }),
        el("p", { textContent: "Mit „Hindernis setzen“ (Taste H) und „Deko setzen“ (Taste D) stellst du etwas auf die Strecke. Klicke in 3D auf eine Fläche, um ihre Textur zu ersetzen." }));
    }
    const kasten = el("section", { id: "textur" }, el("h2", { textContent: "Textur" }),
      el("div", { className: "zeile" }, el("span", { textContent: `${t.b} × ${t.h}, auf ${t.flaechen} ${t.flaechen === 1 ? "Fläche" : "Flächen"}` }), probe(textur, this.h.bildVon(textur), 72)));
    if (!t.tauschbar && !neu) kasten.append(el("p", { id: "textur-fest", textContent: raum(t) ? "Boden und Wände des Raums lassen sich nicht ersetzen." : "Diese Textur lässt sich nicht ersetzen, sie scheint durch." }));
    else {
      kasten.append(el("p", { textContent: "Sie ändert sich überall, wo sie vorkommt; diese Flächen sind hervorgehoben." }),
        el("button", { id: "textur-ersetzen", textContent: "Ersetzen", disabled: !t.tauschbar, onclick: () => this.h.ersetze(textur) }),
        el("button", { id: "textur-original", textContent: "Original", disabled: !neu, onclick: () => this.h.original(textur) }));
    }
    return kasten;
  }

  /** Whether the others go round what stands on a circuit of the game. */
  #linie(zustand) {
    const { linie } = zustand.einstellungen, fest = linie === "eigen";
    const zeile = this.#haken("linie-weicht", "Computerfahrer weichen Hindernissen aus", linie === "auto", (v) => this.#stelle({ linie: v ? "auto" : "aus" }));
    zeile.lastChild.disabled = fest;
    return el("section", {}, el("h2", { textContent: "Fahrlinie" }), zeile,
      fest ? el("p", { textContent: "Die Fahrlinie wurde von Hand gesetzt und bleibt so." }) : null);
  }

  /** All textures of the circuit, those that can be exchanged and cover most first. Made anew only when one looks different. */
  #texturen(zustand) {
    const { kulisse, textur, bilder } = this.h, aus = [kulisse, zustand.tausch, bilder];
    if (!this.kacheln || aus.some((v, i) => v !== this.kacheln.aus[i])) {
      const alle = [...(kulisse?.texturen.values() ?? [])].filter((t) => !raum(t)).map((t, i) => {
        const neu = !!zustand.tausch[t.stil], text = `Textur ${i + 1}, ${t.b} × ${t.h}${neu ? ", ersetzt" : t.tauschbar ? "" : ", scheint durch"}`;
        const k = el("button", { type: "button", className: "kachel" + (t.tauschbar ? "" : " fest"), title: text, onclick: () => this.h.waehleTextur(t.stil) }, probe(t.stil, this.h.bildVon(t.stil), 48));
        k.dataset.stil = t.stil;
        k.setAttribute("aria-label", text);
        if (neu) k.append(el("span", { className: "ersetzt", textContent: "✓" }));
        return k;
      });
      const kacheln = el("div", { className: "kacheln texturen" }, ...alle);
      kacheln.addEventListener("scroll", () => { if (kacheln.isConnected) this.gescrollt = kacheln.scrollTop; });
      this.kacheln = { aus, ort: el("section", { id: "texturen" }, el("h2", { textContent: "Texturen der Strecke" }), kulisse ? kacheln : el("p", { textContent: "Wird geladen" })) };
    }
    for (const k of this.kacheln.ort.querySelectorAll(".kachel")) k.setAttribute("aria-pressed", k.dataset.stil === textur);
    return this.kacheln.ort;
  }

  #hindernis(nummern, koerper, nummer, lagen) {
    const kasten = el("section", { id: "hindernis" }), eins = nummern.length === 1;
    const stelle = (felder, fertig = true) => this.h.setze(hindernisse.stelle(this.h.zustand, nummern, felder), fertig);
    kasten.append(el("h2", { textContent: eins ? `Hindernis ${nummer}` : `${nummern.length} Hindernisse` }));
    if (koerper.every((h) => !h.form)) {
      for (const [mass, text] of [["breite", "Breite"], ["laenge", "Länge"]]) {
        kasten.append(this.#zahl("hindernis-" + mass, text, gleich(koerper.map((h) => h[mass])), [20, 10000], (v) => stelle({ [mass]: Math.round(v) })));
      }
    } else kasten.append(el("p", { textContent: "Die Form kommt aus der Datei. Drehen und schieben geht, die Größe bleibt." }));
    kasten.append(this.#zahl("hindernis-hoehe", "Höhe", gleich(koerper.map((h) => h.hoehe)), this.#hoechstens(lagen), (v) => stelle({ hoehe: Math.round(v) })),
      this.#zahl("hindernis-drehung", "Drehung (°)", gleich(koerper.map((h) => Math.round(h.drehung * 10) / 10)), [-360, 360],
        (v) => this.h.setze(nummern.reduce((z, n) => hindernisse.drehe(z, n, v, false), this.h.zustand), true), 1));
    if (lagen.every((l) => l.ebenen > 1)) {
      const steht = gleich(koerper.map((h, i) => (h.unten ?? lagen[i].darunter ? "unten" : "oben")));
      kasten.append(this.#wahl("hindernis-ebene", "Steht", steht ?? "", [...(steht === null ? [["", "gemischt"]] : []),
        ["oben", "oben"], ["unten", "unten"]], (v) => { if (v) stelle({ unten: v === "unten" }); }));
    }
    kasten.append(this.#aussehen("hindernis-stil", "Aussehen", eins ? "Aussehen des Hindernisses" : "Aussehen der Hindernisse", gleich(koerper.map((h) => h.stil ?? "")),
      (z, stil) => hindernisse.stelle(z, nummern, { stil }), true), el("button", { id: "hindernis-doppelt", textContent: "Verdoppeln", title: "Strg+D", onclick: () => this.h.verdopple() }),
      el("button", { id: "hindernis-weg", textContent: "Löschen", title: "Entf", onclick: () => this.loesche() }));
    return kasten;
  }

  /** A row with the button that opens the choice. wende(state, style) -> state */
  #aussehen(id, text, titel, stil, wende, block) {
    return this.#zeile(text, knopf(id, text, stil, this.h, () => this.h.aussehen(titel, stil, wende, block)));
  }

  /** Ready-made decor: all of one kind has all its fields, else only what every part has. */
  #deko(nummern, zustand, titel) {
    const kasten = el("section", { id: "deko" }), teile = nummern.map((n) => zustand.deko[n]), eins = nummern.length === 1;
    const art = gleich(teile.map((e) => e.art)), teil = art && this.h.teil(art), aller = (was, k) => gleich(teile.map((e) => e[was][k]));
    const stelle = (felder) => this.h.setze(deko.stelle(this.h.zustand, nummern, felder), true);
    kasten.append(el("h2", { textContent: eins ? titel ?? teil.name : `${nummern.length} × ${teil?.name ?? "Deko"}` }));
    for (const [mass, [von, bis]] of Object.entries(teil?.masse ?? {})) {
      kasten.append(this.#zahl("deko-" + mass, MASSE[mass], aller("masse", mass), [von, bis], (v) => stelle({ masse: { [mass]: Math.round(v) } })));
    }
    if (teile.every((e) => e.art !== "bogen")) {
      kasten.append(this.#zahl("deko-drehung", "Drehung (°)", gleich(teile.map((e) => Math.round(e.drehung * 10) / 10)), [-360, 360],
        (v) => this.h.setze(nummern.reduce((z, n) => deko.drehe(z, n, v, false), this.h.zustand), true), 1));
    }
    kasten.append(this.#zahl("deko-ueber", art === "boden" ? "Höher um" : "Über der Straße", gleich(teile.map((e) => e.ueber)), this.grenzen.ueber, (v) => stelle({ ueber: Math.round(v) })));
    for (const wahl of Object.keys(teil?.wahl ?? {})) {
      const wert = aller("wahl", wahl), [text, namen] = WAHL[wahl];
      kasten.append(this.#wahl("deko-wahl-" + wahl, text, wert ?? "", [...(wert === null ? [["", "gemischt"]] : []), ...Object.entries(namen)],
        (v) => { if (v) stelle({ wahl: { [wahl]: v } }); }));
    }
    for (const stil of Object.keys(teil?.stile ?? {})) {
      kasten.append(this.#aussehen("deko-stil-" + stil, STILE[stil], `${teil.name}: ${STILE[stil]}`, aller("stile", stil),
        (z, s) => deko.stelle(z, nummern, { stile: { [stil]: s } })));
    }
    kasten.append(el("button", { id: "deko-doppelt", textContent: "Verdoppeln", title: "Strg+D", onclick: () => this.h.verdopple() }),
      el("button", { id: "deko-weg", textContent: "Löschen", title: "Entf", onclick: () => this.loesche() }));
    return kasten;
  }

  /** Under a bridge an obstacle may be less high. */
  #hoechstens(lagen) {
    const [von, bis] = this.grenzen.hindernis;
    return [von, Math.max(von, Math.min(bis, ...lagen.map((l) => l.hoechstens ?? bis)))];
  }

  /** What is chosen, points, obstacles or decor. */
  loesche() {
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

  /** Road or walls: the pieces take turns between the two. */
  #abwechselnd(name, text, stile) {
    const beide = [stile[0], stile[1] ?? stile[0]], mit = (z, neu) => ({ ...z, einstellungen: { ...z.einstellungen, [name]: neu } });
    return beide.map((stil, i) => {
      const zeile = this.#aussehen(`${name}-${i}`, `${text} ${i + 1}`, `${text} ${i + 1}`, stil, (z, neu) => mit(z, beide.with(i, neu)));
      if (i) {
        const paar = el("div", { className: "farben" }, el("button", { id: name + "-gleich", textContent: "Wie 1", title: "Genauso wie das erste",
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
    bild.setAttribute("aria-label", "Bild der Strecke, wie das Spiel es zeigt");
    kasten.append(el("h2", { textContent: "Streckenauswahl im Spiel" }), bild, el("p", { id: "menue-name" }),
      this.#zeile("Name", feld), el("p", { id: "menue-meldung", role: "status" }),
      el("button", { id: "eigenes-bild", textContent: "Eigenes Bild wählen", onclick: () => this.h.eigenesBild() }));
    if (e.menubild !== null) {
      kasten.append(el("button", { id: "gezeichnet", textContent: this.h.umbau() ? "Bild des Originals nehmen" : "Gezeichnetes Bild nehmen", onclick: () => this.#stelle({ menubild: null }) }));
    }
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
    const zahl = menue.hoechstens ? `${menue.laenge} von ${menue.hoechstens} Zeichen` : "", meldung = document.getElementById("menue-meldung");
    meldung.textContent = [...menue.meldungen, zahl].filter(Boolean).join("\n");
    meldung.className = menue.meldungen.length ? "schlecht" : "";
  }

  #strecke(zustand) {
    const e = zustand.einstellungen, kasten = el("section");
    kasten.append(el("h2", { textContent: "Ganze Strecke" }),
      this.#zahl("grundbreite", "Übliche Breite", e.breite, this.grenzen.breite, (v) => this.#stelle({ breite: Math.round(v) })),
      ...this.#abwechselnd("boden", "Boden", e.boden),
      this.#haken("wand-links", "Wand links", e.links, (v) => this.#stelle({ links: v })),
      this.#haken("wand-rechts", "Wand rechts", e.rechts, (v) => this.#stelle({ rechts: v })),
      this.#zahl("wandhoehe", "Wandhöhe", e.hoehe, [1, 5000], (v) => this.#stelle({ hoehe: Math.round(v) })),
      ...this.#abwechselnd("wand", "Wände", e.wand),
      this.#wahl("teile", "Sammelteile", e.teile, [["auto", "automatisch"], ["aus", "keine"],
        ...(this.h.eigeneTeile ? [["eigen", "von Hand"]] : [])], (v) => this.#stelle({ teile: v })),
      this.#haken("hintergrund", "Umgebung der Vorlage zeigen", e.hintergrund, (v) => this.#stelle({ hintergrund: v })),
      this.#haken("zielzeit-auto", "Zielzeit automatisch", e.zielzeit === null, (v) => this.#stelle({ zielzeit: v ? null : 6000 })));
    if (e.zielzeit !== null) {
      kasten.append(this.#zahl("zielzeit", "Zielzeit in Sekunden", e.zielzeit / 100, this.grenzen.zielzeit.map((v) => v / 100), (v) => this.#stelle({ zielzeit: Math.max(1, Math.round(v * 100)) }), 1));
    }
    kasten.append(el("button", { id: "umdrehen", textContent: "Richtung umkehren", onclick: () => {
      this.h.waehle([]);
      this.h.setze(umdrehen(this.h.zustand), true);
    } }));
    if (e.linie === "eigen") {
      kasten.append(el("button", { id: "linie-auto", textContent: "Fahrlinie und Start automatisch", onclick: async () => {
        if (await frage("Fahrlinie und Start neu berechnen?", "Die von Hand gesetzte Fahrlinie und der Startplatz fallen weg. Rückgängig geht mit Strg+Z.",
          [["Abbrechen", false], ["Neu berechnen", true]])) this.#stelle({ linie: "auto" });
      } }));
    }
    return kasten;
  }
}
