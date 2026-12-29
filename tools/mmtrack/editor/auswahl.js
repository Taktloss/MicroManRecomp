// What something looks like: a colour, a pattern, an own picture or a texture of the game. One button and one window for
// road, walls, obstacles and decor.
import { nahtlos, masse } from "./nahtlos.js";
import { el, zeige } from "./dialoge.js";
import { istFarbe } from "./hindernisse.js";
import { t, satz, sprache } from "./sprache.js";

export const MUSTER = "bild:muster_";
const KEIN_BILD = satz("Diese Datei ist kein Bild, das der Browser öffnen kann.");
/** All kinds of looks; faces of a circuit of the game only show pictures. */
const NAMEN = [["farbe", satz("Farbe")], ["muster", satz("Muster")], ["sammlung", satz("Sammlung")], ["bild", satz("Eigenes Bild")], ["spiel", satz("Aus dem Spiel")]];
/** Kinds of pictures in the collection. */
const ARTEN = [["", satz("Alles")], ["strasse", satz("Straßen")], ["boden", satz("Böden")], ["wand", satz("Mauern und Fronten")], ["pflanze", satz("Pflanzen")], ["haus", satz("Häuser")], ["moebel", satz("Möbel")], ["ding", satz("Dinge")]];
let art = "";                       // the one shown last

const gemalt = new WeakMap();       // {b, h, punkte} from the server: the canvas with it

/** The picture as a canvas of its own size. */
export function leinwand(bild) {
  if (!gemalt.has(bild)) {
    const c = el("canvas", { width: bild.b, height: bild.h }), stift = c.getContext("2d"), punkte = stift.createImageData(bild.b, bild.h);
    punkte.data.set(Uint8Array.from(atob(bild.punkte), (z) => z.charCodeAt(0)));
    stift.putImageData(punkte, 0, 0);
    gemalt.set(bild, c);
  }
  return gemalt.get(bild);
}

/** A small picture of a style; bild: what the server gave of it, nothing for a colour or while it is not here. */
export function probe(stil, bild, seite) {
  const c = el("canvas", { className: "probe", width: seite, height: seite }), g = c.getContext("2d");
  c.setAttribute("aria-hidden", "true");
  if (istFarbe(stil)) {
    g.fillStyle = "#" + stil.slice(6);
    g.fillRect(0, 0, seite, seite);
  } else if (bild) {
    const k = seite / Math.max(bild.b, bild.h), [b, h] = [bild.b * k, bild.h * k];
    g.imageSmoothingEnabled = k < 1;
    g.imageSmoothingQuality = "high";
    g.drawImage(leinwand(bild), (seite - b) / 2, (seite - h) / 2, b, h);
  }
  return c;
}

/** What a style is called. muster: [{id, name}] */
export function name(stil, muster) {
  if (stil === null) return t("Verschiedene");
  if (!stil) return t("Keins");
  if (istFarbe(stil)) return t("Farbe");
  if (stil.startsWith(MUSTER)) return muster.find((m) => MUSTER + m.id === stil)?.name ?? stil.slice(5);
  return stil.startsWith("bild:") ? stil.slice(5) : t("Aus dem Spiel");
}

/** The button that shows a style and opens the choice. */
export function knopf(id, text, stil, { bilder, muster }, onclick) {
  const b = el("button", { id, className: "aussehen", title: name(stil, muster), onclick }, probe(stil, bilder.get(stil), 28), el("span", { textContent: name(stil, muster) }));
  b.setAttribute("aria-label", t("{was}: {name}. Ändern", { was: text, name: name(stil, muster) }));
  return b;
}

function male(bild, width, height) {
  const c = el("canvas", { width, height }), g = c.getContext("2d");
  g.imageSmoothingQuality = "high";
  g.drawImage(bild, 0, 0, width, height);
  return c;
}

/** The chosen file as base64 of a PNG, small enough: {name, png}; an Error with what is wrong. */
async function lies(datei, passend) {
  let quelle;
  try { quelle = await createImageBitmap(datei); } catch { throw new Error(t(KEIN_BILD)); }
  const { vorher, nachher } = masse(quelle.width, quelle.height, passend);
  let c = male(quelle, ...vorher);
  if (passend) {
    const { daten, b, h } = nahtlos({ daten: c.getContext("2d").getImageData(0, 0, c.width, c.height).data, b: c.width, h: c.height });
    Object.assign(c, { width: b, height: h });
    c.getContext("2d").putImageData(new ImageData(daten, b, h), 0, 0);
    const [b2, h2] = nachher(b, h);
    if (b2 !== b || h2 !== h) c = male(c, b2, h2);
  }
  return { name: datei.name.replace(/\.[^.]*$/, ""), png: c.toDataURL("image/png").split(",")[1] };
}

/** A picture of the collection as if the user had loaded it, but small in the memory of the game; in HD it is as sharp. */
export async function hole(x) {
  const antwort = await fetch(x.bild).catch(() => null);
  if (!antwort?.ok) throw new Error(t("Dieses Bild der Sammlung ist nicht da."));
  return { ...await lies(new File([await antwort.blob()], x.id + ".webp"), false), seite: x.seite ?? (x.art === "ding" || x.art === "pflanze" ? 64 : 128) };
}

/** Gives {stil, eintrag: of "bilder", if it is a new picture} or null.
 *  stil: the one now, null for different ones. farben: colours in use. live(stil): shows a colour at once.
 *  eigene: [[stil, picture]] of the track. muster() -> [{id, name, b, h, punkte}], texturen() -> [{stil, b, h, punkte}],
 *  sammlung() -> [{id, art, name: {language: name}, bild: address}], nimmMuster(id) and lade({name, png, seite}) -> {stil, eintrag}: from the server. platz: {belegt, frei} or null, voll: too much. nurBilder: patterns and
 *  own pictures only. */
export function waehleAussehen({ nurBilder = false, titel, stil, farben, eigene, platz, voll, live, muster, sammlung, texturen, nimmMuster, lade }) {
  return zeige((fertig) => {
    const flaeche = el("div", { id: "auswahl-flaeche", role: "tabpanel" }), fehler = el("p", { className: "fehler", role: "alert" });
    const namen = nurBilder ? NAMEN.filter(([id]) => id !== "farbe" && id !== "spiel") : NAMEN;
    const jetzt = nurBilder && !stil ? "muster" : istFarbe(stil) || !stil ? "farbe" : stil.startsWith(MUSTER) ? "muster" : stil.startsWith("bild:") ? "bild" : "spiel";
    let offen = null, beschaeftigt = false;
    /** One thing at a time; what goes wrong is said and the window stays open. */
    const tu = async (was) => {
      if (beschaeftigt) return;
      beschaeftigt = true;
      fehler.textContent = "";
      try { await was(); } catch (e) { fehler.textContent = e.message; }
      beschaeftigt = false;
    };
    const kachel = (s, text, bild, onclick) => {
      const k = el("button", { type: "button", className: "kachel", onclick }, probe(s, bild, 72), el("span", { textContent: text }));
      if (bild?.hd) k.append(el("span", { className: "hd", textContent: "HD", title: t("Mit eingeschalteten HD-Texturen zeigt das Spiel dieses Bild in voller Größe.") }));
      k.setAttribute("aria-pressed", s === stil);
      return k;
    };
    const inhalt = {
      farbe() {
        const feld = el("input", { type: "color", id: "auswahl-farbe", value: istFarbe(stil) ? "#" + stil.slice(6) : "#a0a0a0" });
        const wert = () => "farbe:" + feld.value.slice(1).toLowerCase();
        feld.oninput = () => live(wert());
        return [el("div", { className: "farbwahl" }, el("label", { htmlFor: feld.id, textContent: t("Farbe") }), feld,
          el("button", { type: "button", className: "haupt", textContent: t("Nehmen"), onclick: () => fertig({ stil: wert() }) })),
        farben.length ? el("p", { textContent: t("Farben dieser Strecke") }) : null,
        el("div", { className: "kacheln" }, ...farben.map((s) => kachel(s, s.slice(6), null, () => fertig({ stil: s }))))].filter(Boolean);
      },
      async muster() {
        return [el("div", { className: "kacheln" }, ...(await muster()).map((m) => kachel(MUSTER + m.id, m.name, m,
          () => tu(async () => fertig(await nimmMuster(m.id))))))];
      },
      async sammlung() {
        const alle = await sammlung(), da = el("div", { className: "kacheln" });
        const zeigeArt = (neu) => {
          art = neu;
          for (const b of arten.children) b.setAttribute("aria-pressed", b.value === art);
          da.replaceChildren(...alle.filter((x) => !art || x.art === art).map((x) => {
            const k = el("button", { type: "button", className: "kachel", onclick: () => tu(async () => fertig(await lade(await hole(x)))) },
              el("img", { src: x.bild, alt: "", loading: "lazy", width: 72, height: 72 }), el("span", { textContent: x.name[sprache()] ?? x.name.de }));
            k.setAttribute("aria-pressed", stil === "bild:" + x.id);
            return k;
          }));
        };
        const arten = el("div", { id: "auswahl-arten" }, ...ARTEN.map(([id, text]) => el("button", { type: "button", value: id, textContent: t(text), onclick: () => zeigeArt(id) })));
        zeigeArt(art);
        return [arten, da];
      },
      bild() {
        const passend = el("input", { type: "checkbox", id: "auswahl-nahtlos" });
        const datei = el("input", { type: "file", accept: "image/*", id: "auswahl-datei", hidden: true });
        datei.onchange = () => datei.files[0] && tu(async () => fertig(await lade(await lies(datei.files[0], passend.checked))));
        return [el("button", { type: "button", id: "auswahl-laden", textContent: t("Bild laden"), onclick: () => datei.click() }), datei,
          el("label", { className: "haken" }, passend, el("span", { textContent: t("Ränder angleichen, damit es sich ohne Naht wiederholt") })),
          el("p", { id: "auswahl-vorgaben", textContent: t("Jedes Bild geht, es wird von selbst umgerechnet. Am schönsten sind quadratische Bilder ab 512 × 512. „HD“ steht an Bildern, die groß genug für scharfe Texturen sind.") }),
          eigene.length ? el("div", { className: "kacheln" }, ...eigene.map(([s, b]) => kachel(s, s.slice(5), b, () => fertig({ stil: s }))))
            : el("p", { textContent: t("Diese Strecke hat noch keine eigenen Bilder.") })];
      },
      async spiel() {
        const da = await texturen();
        if (!da.length) return [el("p", { textContent: t("Die Texturen dieser Vorlage passen nicht auf Hindernisse. Nimm ein Muster oder ein eigenes Bild.") })];
        return [el("div", { className: "kacheln" }, ...da.map((x) => kachel(x.stil, `${x.b} × ${x.h}`, x, () => fertig({ stil: x.stil }))))];
      },
    };
    const reiter = namen.map(([id, text]) => {
      const b = el("button", { type: "button", id: "reiter-" + id, role: "tab", textContent: t(text), onclick: () => oeffne(id) });
      b.setAttribute("aria-controls", "auswahl-flaeche");
      return b;
    });
    async function oeffne(id) {
      offen = id;
      fehler.textContent = "";
      for (const b of reiter) {
        b.setAttribute("aria-selected", b.id === "reiter-" + id);
        b.tabIndex = b.id === "reiter-" + id ? 0 : -1;
      }
      flaeche.replaceChildren(el("p", { textContent: t("Wird geladen") }));
      let was;
      try { was = await inhalt[id](); } catch (e) { was = [el("p", { className: "fehler", textContent: e.message })]; }
      if (offen === id) flaeche.replaceChildren(...was);
    }
    const leiste = el("div", { className: "gruppe verbunden", role: "tablist" }, ...reiter);
    leiste.onkeydown = (e) => {
      const um = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!um) return;
      e.preventDefault();
      const i = (namen.findIndex(([id]) => id === offen) + um + namen.length) % namen.length;
      reiter[i].focus();
      oeffne(namen[i][0]);
    };
    oeffne(jetzt);
    return [el("h2", { textContent: titel }), leiste, flaeche, fehler, el("div", { className: "fuss" },
      platz ? el("p", { id: "auswahl-platz", className: voll ? "fehler" : "", textContent: t("Bilder belegen {n} von {alle}", { n: platz.belegt, alle: platz.belegt + platz.frei }) }) : null,
      el("button", { type: "button", textContent: t("Abbrechen"), onclick: () => fertig(null) }))];
  });
}
