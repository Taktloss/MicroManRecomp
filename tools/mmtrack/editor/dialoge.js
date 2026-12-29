// Questions in a window of the page. One at a time; Escape is the answer null.
import { ruf } from "./api.js";
import { SPRACHEN, sprache, t } from "./sprache.js";

export function el(name, eigenschaften = {}, ...kinder) {
  const e = Object.assign(document.createElement(name), eigenschaften);
  e.append(...kinder.filter((k) => k != null));
  return e;
}

const kasten = () => document.getElementById("dialog");

let wechsle = async () => {};

/** What a choice of a language does: was(language). */
export const beiSprache = (was) => { wechsle = was; };

/** The choice of the language. Every one is called what its speakers call it. nachher: when the page speaks it. */
export function sprachwahl(id, nachher = () => {}) {
  const wahl = el("select", { id, title: t("Sprache"), ariaLabel: t("Sprache") },
    ...SPRACHEN.map(([k, name]) => el("option", { value: k, textContent: name, lang: k, selected: k === sprache() })));
  wahl.onchange = async () => { await wechsle(wahl.value); nachher(); };
  return wahl;
}

/** baue(fertig) gives the contents; fertig(answer) closes the window. mitSprache: the language can be chosen here as well,
 *  for a window that is there before anything else; what is typed into its fields stays. */
export function zeige(baue, mitSprache = false) {
  const d = kasten();
  return new Promise((antworte) => {
    let ergebnis = null;
    const fuelle = () => {
      d.replaceChildren(...(mitSprache ? [sprachwahl("sprache-dialog", () => {
        const getippt = [...d.querySelectorAll("input[id]")].map((f) => [f.id, f.value]);
        fuelle();
        for (const [id, wert] of getippt) if (document.getElementById(id)) document.getElementById(id).value = wert;
        document.getElementById("sprache-dialog").focus();
      })] : []), ...baue((wert) => { ergebnis = wert; d.close(); }));
    };
    fuelle();
    d.onclose = () => antworte(ergebnis);
    d.showModal();
  });
}

/** knoepfe: [[text, answer]], the last one is the main one. */
export const frage = (titel, text, knoepfe) => zeige((fertig) => [
  el("h2", { textContent: titel }), el("p", { textContent: text }),
  el("div", { className: "fuss" }, ...knoepfe.map(([name, wert], i) => el("button", {
    textContent: name, className: i === knoepfe.length - 1 ? "haupt" : "", autofocus: i === knoepfe.length - 1, onclick: () => fertig(wert),
  }))),
]);

const eintrag = (text, rest, onclick, disabled = false) =>
  el("li", {}, el("button", { type: "button", disabled, onclick }, el("span", { textContent: text }), el("span", { textContent: rest })));

/** The paths of disc, game and tracks. abbrechen: whether one can do without. */
export function einrichten(start, abbrechen) {
  const werte = { ...start.vorschlag, ...start.einstellungen };
  const zeilen = () => [["cue", t("Disc von Micro Maniacs (PAL), die .cue-Datei")], ["spiel", t("Ordner des Spiels")],
    ["strecken", t("Ordner für deine Strecken (wird bei Bedarf angelegt)")]];
  return zeige((fertig) => {
    const fehler = el("p", { className: "fehler", textContent: (start.fehler ?? []).join("\n") });
    const felder = {}, knoepfe = {}, liste = el("ul", { className: "auswahl", hidden: true }), suche = el("p", { className: "suche", hidden: true });
    /** The list belongs to this field; null: closed. */
    function offen(feld) {
      liste.hidden = suche.hidden = !feld;
      for (const [k, b] of Object.entries(knoepfe)) {
        b.setAttribute("aria-expanded", k === feld);
        b.textContent = k === feld ? t("Schließen") : t("Wählen");
      }
      if (feld) knoepfe[feld].parentElement.after(suche, liste);
    }
    async function blaettere(feld, pfad) {
      let o;
      try { o = await ruf("ordner", { pfad }); } catch {
        try { o = await ruf("ordner", { pfad: "" }); } catch (e) { fehler.textContent = e.message; return; }
      }
      const unter = (n) => (o.pfad.endsWith("/") || o.pfad.endsWith("\\") ? o.pfad : o.pfad + (o.pfad.includes("\\") ? "\\" : "/")) + n;
      const nimm = (p) => { felder[feld].value = p; offen(null); knoepfe[feld].focus(); };
      offen(feld);
      suche.replaceChildren(feld === "cue" ? t("Öffne den Ordner deiner Disc und klicke die .cue-Datei an. Du bist hier:") + " "
        : t("Öffne den Ordner und nimm ihn mit der ersten Zeile."), ...(feld === "cue" ? [el("b", { textContent: o.pfad })] : []));
      liste.replaceChildren(
        ...(feld === "cue" ? o.cue.map((n) => eintrag(n, t("Disc wählen"), () => nimm(unter(n))))
          : [eintrag(o.pfad, t("Diesen Ordner nehmen"), () => nimm(o.pfad))]),
        ...(o.eltern ? [eintrag(t("Eine Ebene höher"), "", () => blaettere(feld, o.eltern))] : []),
        ...o.ordner.map((n) => eintrag(n, t("Ordner"), () => blaettere(feld, unter(n)))));
      liste.scrollTop = 0;
      liste.scrollIntoView({ block: "nearest" });
      liste.querySelector("button")?.focus({ preventScroll: true });
    }
    const teile = zeilen().flatMap(([feld, text]) => {
      felder[feld] = el("input", { type: "text", id: "feld-" + feld, value: werte[feld] ?? "", spellcheck: false });
      knoepfe[feld] = el("button", { type: "button", textContent: t("Wählen"), onclick: () => (!liste.hidden && knoepfe[feld].getAttribute("aria-expanded") === "true"
        ? offen(null) : blaettere(feld, feld === "cue" ? felder.cue.value.replace(/[/\\][^/\\]*$/, "") : felder[feld].value)) });
      return [el("label", { htmlFor: "feld-" + feld, textContent: text }), el("div", { className: "pfad" }, felder[feld], knoepfe[feld])];
    });
    const formular = el("form", {
      onsubmit: async (e) => {
        e.preventDefault();
        fehler.textContent = "";
        try {
          await ruf("einrichten", Object.fromEntries(Object.entries(felder).map(([k, f]) => [k, f.value.trim()])));
          fertig(true);
        } catch (err) { fehler.textContent = err.message; }
      },
    }, ...teile, suche, liste, fehler, el("div", { className: "fuss" },
      abbrechen ? el("button", { type: "button", textContent: t("Abbrechen"), onclick: () => fertig(null) }) : null,
      el("button", { className: "haupt", textContent: t("Übernehmen") })));
    return [el("h2", { textContent: t("Ordner wählen") }), el("p", { textContent: t("Der Editor liest nur von der Disc. Diese Angaben bleiben auf deinem Rechner.") }), formular];
  }, true);
}

/** An own road, or a circuit of the game to change: gives the opened new track. mitId: whether its mod id can be chosen. */
export async function neueStrecke(vorlagen, mitId) {
  const art = await zeige((fertig) => {
    const wahl = (id, titel, text) => el("li", {}, el("button", { type: "button", id: "neu-" + id, onclick: () => fertig(id) },
      el("span", {}, el("b", { textContent: titel }), el("small", { textContent: text }))));
    return [el("h2", { textContent: t("Neue Strecke") }), el("ul", { className: "auswahl" },
      wahl("eigen", t("Eigene Straße zeichnen"), t("Du zeichnest Straße, Höhen und Wände selbst.")),
      wahl("umbau", t("Strecke des Spiels umbauen"), t("Hindernisse, Deko und andere Texturen auf einer der 41 Strecken. Der Verlauf bleibt."))),
    el("div", { className: "fuss" }, el("button", { type: "button", textContent: t("Abbrechen"), onclick: () => fertig(null) }))];
  });
  if (!art) return null;
  const umbau = art === "umbau", alle = umbau ? (await ruf("originale")).strecken : vorlagen;
  return zeige((fertig) => {
    const name = el("input", { type: "text", id: "neu-name", required: true, maxLength: 60, autofocus: true });
    const vorlage = el("select", { id: "neu-vorlage" }, ...alle.map((v) => el("option", { value: v.id, textContent: v.name })));
    const id = el("input", { type: "text", id: "neu-id", placeholder: t("entsteht aus dem Namen"), spellcheck: false });
    const fehler = el("p", { className: "fehler" }), text = el("p", { id: "neu-text", role: "status" });
    const erzaehle = () => { text.textContent = alle.find((v) => v.id === vorlage.value)?.text ?? ""; text.hidden = !text.textContent; };
    vorlage.onchange = erzaehle;
    erzaehle();
    return [el("h2", { textContent: umbau ? t("Strecke des Spiels umbauen") : t("Eigene Straße zeichnen") }), el("form", {
      onsubmit: async (e) => {
        e.preventDefault();
        fehler.textContent = "";
        try { fertig(await ruf(umbau ? "umbauen" : "neu", { name: name.value, [umbau ? "track" : "vorlage"]: vorlage.value, mod_id: id.value.trim() })); } catch (err) { fehler.textContent = err.message; }
      },
    }, el("label", { htmlFor: "neu-name", textContent: t("Name") }), name,
    el("label", { htmlFor: "neu-vorlage", textContent: umbau ? t("Diese Strecke umbauen") : t("Ersetzt im Spiel diese Strecke") }), vorlage, text,
    ...(mitId ? [el("label", { htmlFor: "neu-id", textContent: t("Mod-ID (kann leer bleiben)") }), id] : []), fehler,
    el("div", { className: "fuss" }, el("button", { type: "button", textContent: t("Abbrechen"), onclick: () => fertig(null) }),
      el("button", { className: "haupt", textContent: t("Anlegen") })))];
  });
}

/** Gives a folder, "neu", { beispiel: id } or null. */
export function waehleStrecke(strecken, vorlagen, abbrechen, beispiele = []) {
  const karte = (b) => el("li", {}, el("button", { type: "button", id: "beispiel-" + b.id, onclick: () => fertig({ beispiel: b.id }) },
    el("img", { src: b.bild, alt: "" }), el("span", {}, el("b", { textContent: b.name }), el("small", { textContent: b.text[sprache()] ?? b.text.de }))));
  let fertig;
  const name = (id) => vorlagen.find((v) => v.id === id)?.name ?? id ?? "";
  return zeige((ende) => (fertig = ende, [el("h2", { textContent: t("Strecke öffnen") }), el("ul", { className: "auswahl" },
    ...strecken.map((s) => eintrag(s.name, s.art === "umbau" ? t("umgebaut: {strecke}", { strecke: s.strecke ?? t("unbekannt") }) : name(s.vorlage), () => fertig(s.ordner))),
    strecken.length ? null : el("li", {}, el("p", { textContent: t("Hier liegt noch keine Strecke. Lege die erste an.") }))),
  ...(beispiele.length ? [el("h3", { textContent: t("Beispiele") }), el("p", { className: "leise", textContent: t("Du bekommst eine Kopie, die du fahren und umbauen kannst.") }),
    el("ul", { id: "beispiele", className: "auswahl" }, ...beispiele.map(karte))] : []),
  el("div", { className: "fuss" }, abbrechen ? el("button", { textContent: t("Abbrechen"), onclick: () => fertig(null) }) : null,
    el("button", { className: "haupt", textContent: t("Neue Strecke"), onclick: () => fertig("neu") }))]), true);
}

/** Which tracks go into one file: { ordner: [folders], name } or null. hier: the one that is open. */
export const waehleFuerDatei = (strecken, hier) => zeige((fertig) => {
  const name = el("input", { type: "text", id: "datei-name", maxLength: 60, value: t("Meine Strecken") });
  const kasten = strecken.map((s) => el("input", { type: "checkbox", value: s.ordner, checked: s.ordner === hier }));
  const namen = el("div", {}, el("label", { htmlFor: "datei-name", textContent: t("Name des Pakets") }), name);
  const los = el("button", { className: "haupt" });
  const gewaehlt = () => kasten.filter((k) => k.checked).map((k) => k.value);
  const neu = () => {
    const n = gewaehlt().length;
    namen.hidden = n < 2;
    name.required = n > 1;
    los.disabled = !n;
    los.textContent = n > 1 ? t("Datei mit {n} Strecken", { n }) : t("Datei erstellen");
  };
  for (const k of kasten) k.onchange = neu;
  neu();
  return [el("h2", { textContent: t("Als Datei") }), el("p", { textContent: t("Welche Strecken sollen hinein? Im Spiel schaltest du jede einzeln ein.") }),
    el("form", { onsubmit: (e) => { e.preventDefault(); fertig({ ordner: gewaehlt(), name: name.value }); } },
      el("ul", { id: "datei-strecken", className: "auswahl" }, ...strecken.map((s, i) => el("li", {}, el("label", {}, kasten[i], s.name)))),
      el("button", { type: "button", id: "datei-alle", textContent: t("Alle auswählen"), onclick: () => { for (const k of kasten) k.checked = true; neu(); } }),
      namen,
      el("div", { className: "fuss" }, el("button", { type: "button", textContent: t("Abbrechen"), onclick: () => fertig(null) }), los))];
});
