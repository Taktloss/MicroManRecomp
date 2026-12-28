// The languages of the page. The German text is the key: t("Punkt {n}", { n: 3 }) is that text in the language of the page.
// The dictionaries are sprachen/<language>.json, which the server uses as well (sprache.py); what is missing in one is
// English, and German after that. A sentence is never put together from pieces: other languages have another order.

export const SPRACHEN = [["de", "Deutsch"], ["en", "English"], ["fr", "Français"], ["es", "Español"], ["it", "Italiano"]];

let jetzt = "de", worte = {}, ersatz = {};

export const sprache = () => jetzt;

/** The first of the languages of a browser that we speak, else English. */
export const passend = (wuensche) => wuensche.map((w) => w.toLowerCase().split("-")[0]).find((w) => SPRACHEN.some(([s]) => s === w)) ?? "en";

async function hole(name) {
  const antwort = await fetch(`/sprachen/${name}.json`);
  if (!antwort.ok) throw new Error(name);
  return antwort.json();
}

/** From here on everything is said in this language. Where its dictionary cannot be had nothing changes. */
export async function sprich(neu, lies = hole) {
  const [w, e] = await Promise.all([neu, "en"].map((s) => (s === "de" ? {} : lies(s))));
  [jetzt, worte, ersatz] = [neu, w, neu === "de" ? {} : e];
}

/** A text in the language of the page; {name} in it is a value. */
export function t(text, werte = {}) {
  return (worte[text] || ersatz[text] || text).replace(/\{(\w+)\}/g, (ganz, name) => (name in werte ? werte[name] : ganz));
}

/** One thing or several; n is a value as well. */
export const tn = (n, eins, viele, werte = {}) => t(n === 1 || (n === 0 && jetzt === "fr") ? eins : viele, { n, ...werte });

/** Marks a text that is said later with t: what a file sets up when it is loaded comes before the language. */
export const satz = (text) => text;

const ATTRIBUTE = ["title", "aria-label", "placeholder"];

/** Finds what stands in the page itself and gives a function that says it in the language of the page. */
export function feste(wurzel) {
  const alle = [];
  const gang = wurzel.ownerDocument.createTreeWalker(wurzel, 4 /* texts */);
  while (gang.nextNode()) {
    const { data } = gang.currentNode, text = data.trim(), ort = gang.currentNode;
    if (text) alle.push(() => { ort.data = data.replace(text, () => t(text)); });
  }
  for (const e of wurzel.querySelectorAll("*")) {
    for (const a of ATTRIBUTE) {
      const text = e.getAttribute(a);
      if (text) alle.push(() => e.setAttribute(a, t(text)));
    }
  }
  return () => alle.forEach((sage) => sage());
}
