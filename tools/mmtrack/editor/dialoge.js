// Questions in a window of the page. One at a time; Escape is the answer null.
import { ruf } from "./api.js";

export function el(name, eigenschaften = {}, ...kinder) {
  const e = Object.assign(document.createElement(name), eigenschaften);
  e.append(...kinder.filter((k) => k != null));
  return e;
}

const kasten = () => document.getElementById("dialog");

/** baue(fertig) gives the contents; fertig(answer) closes the window. */
export function zeige(baue) {
  const d = kasten();
  return new Promise((antworte) => {
    let ergebnis = null;
    d.replaceChildren(...baue((wert) => { ergebnis = wert; d.close(); }));
    d.onclose = () => antworte(ergebnis);
    d.showModal();
  });
}

/** knoepfe: [[text, answer]], the last one is the main one. */
export const frage = (titel, text, knoepfe) => zeige((fertig) => [
  el("h2", { textContent: titel }), el("p", { textContent: text }),
  el("div", { className: "fuss" }, ...knoepfe.map(([t, wert], i) => el("button", {
    textContent: t, className: i === knoepfe.length - 1 ? "haupt" : "", autofocus: i === knoepfe.length - 1, onclick: () => fertig(wert),
  }))),
]);

const eintrag = (text, rest, onclick, disabled = false) =>
  el("li", {}, el("button", { type: "button", disabled, onclick }, el("span", { textContent: text }), el("span", { textContent: rest })));

/** The paths of disc, game and tracks. abbrechen: whether one can do without. */
export function einrichten(start, abbrechen) {
  const werte = { ...start.vorschlag, ...start.einstellungen };
  const zeilen = [["cue", "Disc von Micro Maniacs (PAL), die .cue-Datei"], ["spiel", "Ordner des Spiels"],
    ["strecken", "Ordner für deine Strecken (wird bei Bedarf angelegt)"]];
  return zeige((fertig) => {
    const fehler = el("p", { className: "fehler", textContent: (start.fehler ?? []).join("\n") });
    const felder = {}, knoepfe = {}, liste = el("ul", { className: "auswahl", hidden: true }), suche = el("p", { className: "suche", hidden: true });
    /** The list belongs to this field; null: closed. */
    function offen(feld) {
      liste.hidden = suche.hidden = !feld;
      for (const [k, b] of Object.entries(knoepfe)) {
        b.setAttribute("aria-expanded", k === feld);
        b.textContent = k === feld ? "Schließen" : "Wählen";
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
      suche.replaceChildren(feld === "cue" ? "Öffne den Ordner deiner Disc und klicke die .cue-Datei an. Du bist hier: "
        : "Öffne den Ordner und nimm ihn mit der ersten Zeile.", ...(feld === "cue" ? [el("b", { textContent: o.pfad })] : []));
      liste.replaceChildren(
        ...(feld === "cue" ? o.cue.map((n) => eintrag(n, "Disc wählen", () => nimm(unter(n))))
          : [eintrag(o.pfad, "Diesen Ordner nehmen", () => nimm(o.pfad))]),
        ...(o.eltern ? [eintrag("Eine Ebene höher", "", () => blaettere(feld, o.eltern))] : []),
        ...o.ordner.map((n) => eintrag(n, "Ordner", () => blaettere(feld, unter(n)))));
      liste.scrollTop = 0;
      liste.scrollIntoView({ block: "nearest" });
      liste.querySelector("button")?.focus({ preventScroll: true });
    }
    const teile = zeilen.flatMap(([feld, text]) => {
      felder[feld] = el("input", { type: "text", id: "feld-" + feld, value: werte[feld] ?? "", spellcheck: false });
      knoepfe[feld] = el("button", { type: "button", textContent: "Wählen", onclick: () => (!liste.hidden && knoepfe[feld].getAttribute("aria-expanded") === "true"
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
      abbrechen ? el("button", { type: "button", textContent: "Abbrechen", onclick: () => fertig(null) }) : null,
      el("button", { className: "haupt", textContent: "Übernehmen" })));
    return [el("h2", { textContent: "Ordner wählen" }), el("p", { textContent: "Der Editor liest nur von der Disc. Diese Angaben bleiben auf deinem Rechner." }), formular];
  });
}

/** An own road, or a circuit of the game to change: gives the opened new track. */
export async function neueStrecke(vorlagen) {
  const art = await zeige((fertig) => {
    const wahl = (id, titel, text) => el("li", {}, el("button", { type: "button", id: "neu-" + id, onclick: () => fertig(id) },
      el("span", {}, el("b", { textContent: titel }), el("small", { textContent: text }))));
    return [el("h2", { textContent: "Neue Strecke" }), el("ul", { className: "auswahl" },
      wahl("eigen", "Eigene Straße zeichnen", "Du zeichnest Straße, Höhen und Wände selbst."),
      wahl("umbau", "Strecke des Spiels umbauen", "Hindernisse, Deko und andere Texturen auf einer der 41 Strecken. Der Verlauf bleibt.")),
    el("div", { className: "fuss" }, el("button", { type: "button", textContent: "Abbrechen", onclick: () => fertig(null) }))];
  });
  if (!art) return null;
  const umbau = art === "umbau", alle = umbau ? (await ruf("originale")).strecken : vorlagen;
  return zeige((fertig) => {
    const name = el("input", { type: "text", id: "neu-name", required: true, maxLength: 60, autofocus: true });
    const vorlage = el("select", { id: "neu-vorlage" }, ...alle.map((v) => el("option", { value: v.id, textContent: v.name })));
    const id = el("input", { type: "text", id: "neu-id", placeholder: "entsteht aus dem Namen", spellcheck: false });
    const fehler = el("p", { className: "fehler" });
    return [el("h2", { textContent: umbau ? "Strecke des Spiels umbauen" : "Eigene Straße zeichnen" }), el("form", {
      onsubmit: async (e) => {
        e.preventDefault();
        fehler.textContent = "";
        try { fertig(await ruf(umbau ? "umbauen" : "neu", { name: name.value, [umbau ? "track" : "vorlage"]: vorlage.value, mod_id: id.value.trim() })); } catch (err) { fehler.textContent = err.message; }
      },
    }, el("label", { htmlFor: "neu-name", textContent: "Name" }), name,
    el("label", { htmlFor: "neu-vorlage", textContent: umbau ? "Diese Strecke umbauen" : "Ersetzt im Spiel diese Strecke" }), vorlage,
    el("label", { htmlFor: "neu-id", textContent: "Mod-ID (kann leer bleiben)" }), id, fehler,
    el("div", { className: "fuss" }, el("button", { type: "button", textContent: "Abbrechen", onclick: () => fertig(null) }),
      el("button", { className: "haupt", textContent: "Anlegen" })))];
  });
}

/** Gives a folder, "neu" or null. */
export function waehleStrecke(strecken, vorlagen, abbrechen) {
  const name = (id) => vorlagen.find((v) => v.id === id)?.name ?? id ?? "";
  return zeige((fertig) => [el("h2", { textContent: "Strecke öffnen" }), el("ul", { className: "auswahl" },
    ...strecken.map((s) => eintrag(s.name, s.art === "umbau" ? `umgebaut: ${s.strecke ?? "unbekannt"}` : name(s.vorlage), () => fertig(s.ordner))),
    strecken.length ? null : el("li", {}, el("p", { textContent: "Hier liegt noch keine Strecke. Lege die erste an." }))),
  el("div", { className: "fuss" }, abbrechen ? el("button", { textContent: "Abbrechen", onclick: () => fertig(null) }) : null,
    el("button", { className: "haupt", textContent: "Neue Strecke", onclick: () => fertig("neu") }))]);
}
