// The fields beside the track: of the chosen points, and of the whole road.
import { setzeBreite, setzeHoehe, setzeArt, artVon, loesche, umdrehen } from "./modell.js";
import { el, frage } from "./dialoge.js";

const istFarbe = (s) => /^farbe:[0-9a-f]{6}$/i.test(s ?? "");
const gleich = (werte) => (werte.every((w) => w === werte[0]) ? werte[0] : null);

export class Panel {
  /** halter as for Ansicht, with eigenesBild() that lets the user choose a picture */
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
    const { zustand, wahl } = this.h;
    if (!zustand) return this.ort.replaceChildren();
    if (this.gedrueckt) {
      this.spaeter = true;
      return;
    }
    this.spaeter = false;
    const nummern = [...wahl], punkte = nummern.map((n) => zustand.stuetzen[n]);
    const bild = JSON.stringify([nummern, punkte.map((p) => [p.radius, p.ort[2], p.art]), zustand.einstellungen]);
    const aktiv = this.ort.contains(document.activeElement) ? document.activeElement : null;
    if (bild === this.bild || ((aktiv?.type === "color" || aktiv?.id === "menuname") && !erzwingen)) return;
    this.bild = bild;
    const id = aktiv?.id, tippt = aktiv?.dataset.neu ? aktiv.value : null;
    const oben = this.ort.scrollTop;
    this.ort.replaceChildren(this.#punkt(zustand, nummern, punkte), this.#strecke(zustand), this.#auswahl(zustand));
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
        el("p", { textContent: "Klicke einen Punkt an und ziehe ihn. Ein Doppelklick auf die Straße setzt einen neuen." }));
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
    kasten.append(weg);
    return kasten;
  }

  loesche() {
    const neu = loesche(this.h.zustand, [...this.h.wahl]);
    if (neu === this.h.zustand) return;
    this.h.waehle([]);
    this.h.setze(neu, true);
  }

  #farben(name, text, stile) {
    const farbig = stile.every(istFarbe), beide = farbig ? [stile[0], stile[1] ?? stile[0]] : ["farbe:808080", "farbe:999999"];
    const kasten = el("div", { className: "farben" });
    beide.forEach((s, i) => {
      const feld = el("input", { type: "color", id: `${name}-${i}`, value: "#" + s.slice(6), ariaLabel: `${text}, Farbe ${i + 1}` });
      const nimm = (fertig) => {
        const neu = [...beide];
        neu[i] = beide[i] = "farbe:" + feld.value.slice(1).toLowerCase();
        this.#stelle({ [name]: neu }, fertig);
      };
      feld.oninput = () => nimm(false);
      feld.onchange = () => nimm(true);
      kasten.append(feld);
    });
    const zeile = el("div", { className: "zeile" }, el("span", { textContent: text }), kasten);
    if (!farbig) zeile.append(el("span", { className: "stil", textContent: `Jetzt: ${stile.join(", ")}. Eine Farbe ersetzt das.` }));
    return zeile;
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
      kasten.append(el("button", { id: "gezeichnet", textContent: "Gezeichnetes Bild nehmen", onclick: () => this.#stelle({ menubild: null }) }));
    }
    return kasten;
  }

  /** menue: what the server says about the track selection; without it the last one again. */
  zeigeMenue(menue = this.menue) {
    this.menue = menue;
    const bild = document.getElementById("menuebild");
    if (!bild || !menue) return;
    const stift = bild.getContext("2d");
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
      this.#farben("boden", "Boden", e.boden),
      this.#haken("wand-links", "Wand links", e.links, (v) => this.#stelle({ links: v })),
      this.#haken("wand-rechts", "Wand rechts", e.rechts, (v) => this.#stelle({ rechts: v })),
      this.#zahl("wandhoehe", "Wandhöhe", e.hoehe, [1, 5000], (v) => this.#stelle({ hoehe: Math.round(v) })),
      this.#farben("wand", "Wände", e.wand),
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
