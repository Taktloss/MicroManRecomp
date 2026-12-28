// The only way from the page to the computing: today a server on the same computer.

import { t, sprache } from "./sprache.js";

export class Fehler extends Error {
  /** status: 0 when there is no server any more */
  constructor(meldungen, status) {
    super(meldungen.join("\n"));
    this.meldungen = meldungen;
    this.status = status;
  }
}

const kennwort = () => location.hash.slice(1);

export async function ruf(name, daten = {}) {
  let antwort, j;
  try {
    antwort = await fetch("/api/" + name, {
      method: "POST", headers: { "Content-Type": "application/json", "X-MMTrack": kennwort(), "X-MMTrack-Sprache": sprache() }, body: JSON.stringify(daten),
    });
    j = await antwort.json();
  } catch {
    throw new Fehler([t("Der Editor antwortet nicht mehr. Ihn neu starten; nicht Gespeichertes bietet er dann wieder an.")], 0);
  }
  if (!antwort.ok) throw new Fehler(j.fehler ?? [t("Unbekannter Fehler.")], antwort.status);
  return j;
}

/** Keeps the server alive while the page is open; weg is called when it is gone. */
export async function lebe(weg) {
  try {
    const antwort = await fetch("/api/lebt", { headers: { "X-MMTrack": kennwort() } });
    const leser = antwort.body.getReader();
    while (!(await leser.read()).done);
  } catch { /* gone as well */ }
  weg();
}

/** Asks about what changes all the time: one question at a time, and after it only the last one that waits. */
export class Neueste {
  #ruf; #antwort; #fehler; #nr = 0; #gezeigt = 0; #wartet = null; #lauf = null;

  constructor(ruf, antwort, fehler = () => {}) {
    this.#ruf = ruf;
    this.#antwort = antwort;
    this.#fehler = fehler;
  }

  get laeuft() { return !!this.#lauf; }

  /** Whether something newer is asked than what runs. */
  get wartet() { return !!this.#wartet; }

  stelle(daten) {
    this.#wartet = { ...daten, nr: ++this.#nr };
    this.#lauf ??= this.#frage();
  }

  /** When nothing is asked and nothing waits. */
  async ruhig() { while (this.#lauf) await this.#lauf; }

  async #frage() {
    while (this.#wartet) {
      const daten = this.#wartet;
      this.#wartet = null;
      try {
        const a = await this.#ruf(daten);
        if (a.nr > this.#gezeigt) {
          this.#gezeigt = a.nr;
          this.#antwort(a);
        }
      } catch (e) {
        this.#fehler(e);
      }
    }
    this.#lauf = null;
  }
}
